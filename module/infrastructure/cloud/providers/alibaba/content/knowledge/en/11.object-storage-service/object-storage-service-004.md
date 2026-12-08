# Upload, Download, Multipart Upload, and Resumable Transfer on Alibaba Cloud OSS

## 1. Context and Learning Objectives

**Object Storage Service (OSS)** is Alibaba Cloud's object storage service. A Spring Boot application running on ECS, ACK container clusters, or serverless functions can send images, documents, videos, backups, and data files to OSS instead of keeping everything on local disks. In the **CLOUD_PROVIDERS_ALIBABA** module, proper file transfer also connects to VPC design, RAM authorization, event integration, scalability, monitoring, and cost control.

This lesson in the **Object Storage Service** chapter directly addresses **Upload, download, multipart upload, and resumable file transfer**. The hard part in real systems is not making an API call succeed once: mobile networks can drop mid-way through an 8 GiB transfer; clients can restart; STS credentials can expire; two upload sessions can race for the same object key; or the backend can receive a success result before updating its database.

After this lesson, learners will be able to:

1. Distinguish buckets, object keys, regional endpoints, object metadata, and access permissions.
2. Explain **PutObject**, **GetObject**, **HeadObject**, and **Range GET** operations.
3. Apply the **multipart upload** lifecycle properly: Initiate → UploadPart → Complete or Abort.
4. Design **checkpoints**, **resume**, retries, and idempotency for large file transfers.
5. Choose between proxying uploads/downloads through the backend versus direct access via STS/presigned URLs.
6. Verify integrity using content length, ETag, checksums, versioning, and application hashes.
7. Tune part size, concurrency, networking, request costs, and cleanup of abandoned parts.
8. Design hands-on exercises with interrupted uploads/downloads that never corrupt data.

**Note:** API names describe core OSS operations; actual class names, methods, SDK parameters, part limits, and pricing formulas vary by SDK version, Region, and time. When writing production code, consult official OSS and SDK documentation rather than treating pseudocode here as copy-pasteable code.

## 2. How Do Objects Differ from Files on ECS/NAS?

OSS stores data by **bucket + object key**. A key may contain slashes resembling paths, such as `tenants/t-42/reports/2026/report.pdf`, yet it is an object name rather than full POSIX directory semantics.

Example:

~~~text
Bucket:         shop-uploads-prod
Region:         corresponding-region
Object key:     tenants/t-42/uploads/2026/obj-7f2a/report.pdf
Content-Type:   application/pdf
Content-Length: 8,388,608 bytes
Access:         private
~~~

| Storage Type | Access Model | Commonly Used For |
| --- | --- | --- |
| **OSS** | Object API by bucket/key | Images, documents, backups, log archives, artifacts |
| **ECS cloud disk** | Block device formatted with OS filesystem | OS disks, database volumes, workloads needing block semantics |
| **NAS** | Shared network filesystem | Files shared across hosts, apps needing NFS/SMB per setup |
| **Database** | Queries and transactions | File metadata, upload state, user permissions |

OSS does not inherently support reading/writing at arbitrary offsets of an open POSIX file. **Multipart upload** constructs one complete object from parts; **Range GET** fetches a byte slice from an existing object. Neither turns OSS into a disk that can be modified block-by-block at will.

Applications typically store the **file payload** in OSS while keeping **business metadata** in a database: file ID, tenant ID, object key, hash, size, virus-scan status, and download permissions. This separation keeps multi-GiB binary blobs out of database records.

## 3. Components and Prerequisites Before Transferring Files

### 3.1. Bucket, Endpoint, and Object Name

- **Bucket** is the container holding objects, bound to a Region.
- **Endpoint** determines the OSS URL that clients/SDKs target; use the endpoint matching the Region and network type.
- **Object key** is the logical identifier inside the bucket, generated and scoped per tenant.
- **Metadata** such as Content-Type and Content-Disposition guide client handling, not standalone security proof.
- **Object versions**, when versioning is enabled, track changes, though older versions incur storage costs.

Example naming convention:

~~~text
tenants/{tenantId}/uploads/{yyyy}/{mm}/{serverGeneratedFileId}/{safeFilename}

Avoid:
  tenant A choosing key = tenants/tenantB/private.pdf

Prefer:
  backend authenticates tenant, generates random/UUID file ID,
  stores file ID -> bucket/key mapping in DB.
~~~

Never trust client-supplied paths or filenames. Dots, slashes, control characters, unusual Unicode, overly long filenames, and duplicate names can trigger bugs when mapped to local filesystem paths or rendered in UI.

### 3.2. Access Permissions

Default to **private buckets** and enforce least privilege via RAM/policies:

- Backend ECS instances should use **instance RAM roles** or suitable short-lived credentials.
- Web/mobile clients must never receive permanent organizational AccessKey Secrets.
- For direct uploads, the backend can issue scoped **STS temporary credentials** or a **presigned URL** restricted to one key/method and expiration window.
- Grant only necessary permissions: uploading approved keys, downloading objects belonging to the user, and managing multipart within valid scope.
- Never write credentials, Authorization headers, or full presigned URLs to access logs/analytics, as they can be replayed while still valid.

Cross-check the exact RAM action names required by OSS for Initiate/UploadPart/ListParts/Complete/Abort in your documentation version. Never treat assumed API names as official RAM actions without verifying the permission mapping table.

### 3.3. Connectivity and Cost

ECS instances in the same Region as the bucket can use internal endpoints when topology, permissions, and product rules allow; verify routing and pricing during design. Internet or cross-region transfers have different latency and cost profiles. Browser uploads are also affected by ISPs, mobile networks, NAT, TLS, and browser limits.

Enable TLS, configure sensible timeouts, apply bounded retries, and capture request IDs. Do not assume an endpoint's existence means every VPC or corporate network automatically has a route to it.

## 4. Choosing the Data Path: Via Backend or Direct-to-OSS?

### 4.1. Upload Through the Backend

~~~mermaid
flowchart LR
    User["Browser / Mobile"] --> API["Spring Boot Backend"]
    API --> OSS["OSS private bucket"]
    API --> DB["Metadata DB"]
~~~

The backend receives the file and streams it to OSS. This is convenient when payload inspection must happen in the backend and logic stays centralized, yet it forces the backend to bear **two transfer hops**: client→backend and backend→OSS. For large files, the backend can bottleneck on network, CPU, RAM, and request timeouts.

**Never load multi-GiB files entirely into the JVM heap** just to call PutObject. Stream with bounded buffers; verify upload size and timeout limits across reverse proxies, app servers, and container memory.

### 4.2. Direct Upload with Temporary Authorization

~~~mermaid
sequenceDiagram
    participant C as Browser/Mobile
    participant A as Auth API
    participant O as OSS
    participant D as Metadata DB
    C->>A: Request upload permission with size/type
    A->>A: Check user, tenant, quota, and policy
    A-->>C: Temporary STS or signed PUT URL
    C->>O: Upload exact key, headers, and auth
    O-->>C: Result / ETag
    C->>A: Report upload completion
    A->>O: HeadObject / verify per policy
    A->>D: Transition file status to READY
    A-->>C: File ID for user
~~~

Here, the API avoids proxying all payload bytes. However:

- The backend must **verify with OSS** before accepting the file—never trust a client-reported success status.
- The backend must issue **unique keys** scoped tightly per tenant; never grant write access to an entire bucket.
- Enforce limits on size, content type, expiration, active upload count, and quotas.
- For browser multipart uploads, design permissions or signed URLs **across all multipart steps**, not just a single PutObject signed URL.
- Bucket CORS only governs browser origin rules; **CORS is not an authentication mechanism**.

### 4.3. Downloading via Backend or Signed URL

The backend can stream file contents after authorization, or issue a **presigned GET URL** for direct client download from OSS. Signed URLs carry expiration windows and are bound to signed methods/conditions; anyone holding a valid URL can use it as a bearer capability. Do not log URLs in shared logs, never return another tenant's signed URL, and consider `Content-Disposition` headers for downloadable documents.

## 5. Single-Request Upload: PutObject

**PutObject** writes an object's contents in a single request. It is straightforward when file size fits API/SDK limits and the network link is stable.

### 5.1. Execution Steps

1. Authenticate the user and verify upload permission.
2. Determine bucket/region and generate a server-managed object key.
3. Validate file size, content policy, and quota; record **PENDING** state in DB.
4. Open the data stream and invoke **PutObject** via the SDK.
5. The SDK signs the request with valid credentials and handles configured timeouts/retries.
6. On success, record request ID, object ETag, and necessary metadata.
7. Verify size/checksum as required, then transition business status to **READY**.

~~~text
function uploadSmallFile(user, stream, metadata):
    authorize(user, "upload")
    enforceSizeAndContentPolicy(metadata)
    objectKey = generateUniqueKey(user.tenantId)

    saveUploadRecord(status="PENDING", key=objectKey)

    response = oss.putObject(
        bucket=privateBucket,
        key=objectKey,
        body=stream,
        contentType=metadata.contentType
    )

    objectInfo = oss.headObject(privateBucket, objectKey)
    assert objectInfo.size == metadata.expectedSize
    verifyIntegrityIfRequired(objectInfo)

    markReady(objectKey, response.requestId)
    return opaqueFileId()
~~~

This is **pseudocode**, not exact method signatures of a specific SDK. Production systems must also handle DB write failures after OSS succeeds, version conflicts, ETag-vs-checksum distinctions, overwrite conditions, and recovery from lost responses.

### 5.2. PutObject Interruptions

If the connection drops mid-way through a large PutObject, the typical behavior is retrying **the entire request**. Never assume a fresh TCP connection resumes from the last byte of the previous request.

For example, if a 2 GiB file drops near completion, retrying PutObject may retransmit all 2 GiB. That is why multipart upload should be chosen for large files, lossy networks, or tasks needing pause/resume.

### 5.3. Difference from AppendObject

OSS provides **AppendObject** for supported append use cases. It is not equivalent to multipart upload and comes with specific constraints regarding object type, append position, mutability, and feature compatibility. Never use AppendObject as a substitute for multipart resume merely to tack bytes onto an object.

## 6. Single-Request Download: GetObject

**GetObject** reads an authorized object. Applications can stream the response, write to disk, or return a signed URL for direct client download.

### 6.1. Downloading to a Temporary File

To avoid turning an interrupted download into a "complete file":

1. Call HeadObject if needed to inspect Content-Length, ETag, version/metadata.
2. Create a **temporary file** where sufficient disk space exists.
3. Stream chunks, checking errors and timeouts.
4. Verify total byte count and a trusted checksum if available.
5. Flush writes and rename the temporary file to the final name on the same filesystem, where the platform supports atomic renames.
6. Only upon completion mark the application's file status as **VERIFIED**.

~~~text
report.pdf.part     <- temporary file, never served as complete
report.pdf          <- appears only after verification succeeds
~~~

For large files, stream/chunk rather than loading entirely into memory. When downloading to existing filenames, apply intentional overwrite and versioning rules; never overwrite important files before confirming the exact object.

### 6.2. Downloading via Signed URL

An HTTP client can use a backend-issued GET URL:

~~~bash
# Sandbox example; environment variable holds an authorized signed URL.
# Do not enable debug flags that leak tokens or commit URLs to source control.
curl --fail --location \
     --output report.pdf.part \
     "$SIGNED_GET_URL"
~~~

This command only writes a temporary file to the specified name; it neither verifies hashes nor renames automatically. Never publish live URLs in public examples.

### 6.3. HeadObject and Metadata

HeadObject inspects properties without downloading the body, subject to permissions:

| Attribute | Meaning |
| --- | --- |
| **Content-Length** | Object size, used to plan download ranges |
| **ETag** | Validator/token usable for change detection |
| **Last-Modified** | Service-recorded metadata modification time |
| **Version ID** | Version identifier when bucket versioning and API support it |
| **Content-Type** | Declared content type; does not replace payload inspection |
| **Content-Disposition** | How browsers handle downloads |
| **Checksum/CRC64 or custom metadata** | Integrity reference per configured mechanism |

A successful HEAD **does not lock** the object forever. If a key might be overwritten between HEAD and GET, use conditional requests, version IDs, or immutable object keys to protect downloads.

## 7. Byte-Slice Downloads: Range GET

**Range GET** enables resuming interrupted downloads or fetching multiple segments in parallel. HTTP Range requests a specific byte interval.

Conceptual request fetching the **first 1 MiB**:

~~~http
GET /object-key HTTP/1.1
Host: bucket-endpoint.example.invalid
Range: bytes=0-1048575
Authorization: [OSS signature generated by SDK]
~~~

Supporting servers return **206 Partial Content** with the interval:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1048575/8388608
Content-Length: 1048576
ETag: "[opaque-etag]"
~~~

Both HTTP blocks illustrate protocol shape and **are not valid signed OSS requests**. Use an SDK with proper credentials/signed URLs for your endpoint rather than hand-crafting headers in production.

### 7.1. Range Partitioning Formula

Given object size **S**, chunk size **C**, and 0-based segment index *i*:

\[
start_i=iC,\qquad end_i=\min((i+1)C-1,S-1)
\]

Total segments:

\[
N=\left\lceil\frac{S}{C}\right\rceil
\]

Example for an **8 MiB** object with **1 MiB** chunks:

| Segment | Start Byte | End Byte (inclusive) | Length |
| --- | ---: | ---: | ---: |
| 0 | 0 | 1,048,575 | 1 MiB |
| 1 | 1,048,576 | 2,097,151 | 1 MiB |
| 2 | 2,097,152 | 3,145,727 | 1 MiB |
| 7 | 7,340,032 | 8,388,607 | 1 MiB |

If start ≥ S, that segment does not exist. For large files, use 64-bit integers or wide types to avoid offset overflow.

### 7.2. Never Blindly Append Responses

Clients must verify:

- Response status is **206** for the expected partial range.
- **Content-Range** matches exact start/end/total bytes.
- Bytes received equal the requested range length.
- **ETag/version** stays consistent with the initial object.
- Chunks are written at exact offsets.
- Final assembled file passes size/checksum checks.

**If the server returns 200 OK** instead of the requested range, the body likely contains the **entire object**. Never append that body onto previously downloaded bytes, or you will corrupt the file. Stop, inspect, and restart cleanly.

## 8. What Problem Does Multipart Upload Solve?

**Multipart upload** splits a file into parts, uploads them independently (and optionally in parallel), and asks OSS to assemble them into **one final object**.

~~~mermaid
flowchart LR
    F["Large local file"] --> SPLIT["Split parts & plan"]
    SPLIT --> P1["Part 1"]
    SPLIT --> P2["Part 2"]
    SPLIT --> P3["Part 3"]
    P1 --> OSS["OSS multipart session"]
    P2 --> OSS
    P3 --> OSS
    OSS --> COMPLETE["CompleteMultipartUpload"]
    COMPLETE --> OBJ["Single complete object"]
~~~

**Benefits:**

- If part 7 fails, retry only part 7 instead of re-uploading the whole file.
- Parallel part uploads can raise throughput when bandwidth permits.
- Saving **upload ID + part ETags/checkpoints** enables resuming across restarts.
- Can transfer objects larger than single-PUT limits under OSS rules.

**Trade-offs:**

- Must manage uploadId, part numbers, ETags, retries, and completion.
- More API requests, state tracking, and checkpoint complexity.
- Abandoned parts consume storage and can incur charges.
- If the source file changes mid-upload, old and new parts can mix.
- Higher concurrency does not guarantee faster transfers when client, OSS, or network saturates.

### 8.1. Multipart Differs from Storing Multiple Separate Objects

~~~text
OSS-managed multipart:
  one bucket + key + uploadId
  part 1 + part 2 + part 3
  CompleteMultipartUpload
  => single object named reports/big.zip

Manually splitting into separate objects:
  reports/big.zip.part1
  reports/big.zip.part2
  reports/big.zip.part3
  => three separate objects; app must track manifest and reassemble
~~~

These two designs are not interchangeable. In multipart upload, OSS produces one unified object under the chosen key when completion succeeds.

## 9. Multipart Upload APIs and Lifecycle

Core operations:

1. **InitiateMultipartUpload:** starts an upload for bucket/key; returns **uploadId**.
2. **UploadPart:** sends a data slice tagged with **partNumber** and uploadId; returns the part's **ETag**.
3. **ListParts:** queries parts already received by the server, helpful for resuming.
4. **CompleteMultipartUpload:** submits the list of confirmed partNumbers/ETags in ascending order per OSS rules.
5. **AbortMultipartUpload:** cancels an incomplete session and tells OSS to discard its parts.
6. **ListMultipartUploads:** inspects in-progress sessions per permissions and API capabilities.

~~~mermaid
sequenceDiagram
    participant C as Client/OSS SDK
    participant O as OSS
    C->>O: InitiateMultipartUpload(bucket,key)
    O-->>C: uploadId
    par Parallel upload
      C->>O: UploadPart(1,uploadId,bytes1)
      O-->>C: ETag1
    and
      C->>O: UploadPart(2,uploadId,bytes2)
      O-->>C: ETag2
    and
      C->>O: UploadPart(3,uploadId,bytes3)
      O-->>C: ETag3
    end
    C->>O: CompleteMultipartUpload([1,e1],[2,e2],[3,e3])
    O-->>C: Completed object
~~~

| Identifier | Purpose |
| --- | --- |
| Bucket | Target object store |
| Object key | Name of the final object to create |
| uploadId | Multipart session ID, distinct from object key |
| partNumber | Logical sequence index of a part |
| Part ETag | Token returned when a part upload succeeds |
| Local checksum/fingerprint | Ensures parts come from the exact same source version |
| Object version/ETag | Metadata of the completed object |

### 9.1. Parts May Arrive Out of Order

Workers may finish part 3 before part 1. However, the list submitted to **CompleteMultipartUpload** must be sorted by **ascending partNumber** with matching ETags:

~~~text
Completion arrival order:  3, 1, 2
Complete request:          (1,etag1), (2,etag2), (3,etag3)
~~~

When re-uploading the same partNumber within a session, the later upload replaces the earlier part per OSS semantics. Persist the latest ETag matching the exact bytes to be assembled.

### 9.2. Distinguish Complete from Abort

- **Complete** finalizes the object from valid parts.
- **Abort** terminates an unfinished multipart session and frees its parts per OSS mechanics.
- **DeleteObject** removes/marks an already finalized object; it does not replace Abort.
- If a Complete request times out, the final object **may already exist** even if the client missed the response. Inspect the target object and session state instead of blindly calling Abort.

Parts still in flight during an Abort can race; stop workers, drain in-flight requests, and verify session state via API.

## 10. Choosing Part Size and Concurrency

Multipart enforces limits on **part count**, **minimum/maximum part size**, and **final object size** in OSS. Consult current documentation/SDKs because invalid parameters cause Complete to fail.

### 10.1. Calculating Part Count

An **8 GiB** file with **16 MiB** parts:

\[
S=8\times1024=8192\ \text{MiB},\quad N=\left\lceil\frac{8192}{16}\right\rceil=512
\]

If **64 MiB** parts are chosen:

\[
N=\left\lceil\frac{8192}{64}\right\rceil=128
\]

Larger parts cut request counts and checkpoint overhead, but a failure near the end of a part forces more bytes to be retried. The last part may be smaller than the others per supported API rules; verify the minimum size required for non-final parts.

### 10.2. Higher Concurrency Is Not Always Better

| Concurrency | Possible Effect | Trade-off |
| --- | --- | --- |
| 1 | Simple, easy to debug | Underutilizes TCP pipes on high-RTT links |
| 2–4 | Reasonable starting point for testing | Extra connections and buffers |
| 8–16 | Can boost throughput on huge files | Can hit network/CPU caps, rate limits, or memory limits |
| Very high | Not inherently faster | Increases timeouts, contention, requests, and cost |

Uploading 10 GiB at a sustained 40 MiB/s yields an ideal payload transfer time of:

\[
T_{\text{ideal}}=\frac{10\times1024}{40}=256\ \text{seconds}
\]

This is theoretical, excluding initiation, completion, TLS, RTT, retries, checksums, OSS throttling, and client overhead.

### 10.3. Buffers and Memory

If each worker buffers a 64 MiB part across 8 workers, payload buffers alone consume roughly **512 MiB**, excluding SDK, TLS, OS, and application overhead. SDKs that stream per-part reduce buffer footprint; measure real memory usage.

Especially in Spring Boot or memory-constrained containers, never design multipart uploads that pull the entire file and all parts onto the heap.

## 11. Data Integrity: ETag Is Not a Universal Checksum

### 11.1. Part ETag vs. Object ETag

A **part ETag** is the token OSS returns when UploadPart succeeds; you submit it during Complete. The **final object ETag** must not be assumed to equal the **MD5 of the whole file**, especially for multipart uploads, encrypted objects, or across SDK variations.

Distinguish:

- **Content-Length:** byte size of an object or part.
- **Content-MD5:** request-level integrity check supported on specific APIs.
- **CRC64/SDK checksum:** integrity verification supported by OSS APIs and SDKs.
- **ETag:** service-defined identifier/validator, not a substitute for end-to-end SHA-256 in every scenario.
- **Application SHA-256:** computed independently by producers and trusted verifiers to confirm bit-exact content.
- **Version ID:** pins a specific object version when versioning is enabled and used consistently.

### 11.2. Rigorous Verification Workflow

1. Record source length and **fingerprint** before upload; compute SHA-256 when high assurance is needed.
2. Ensure every part is read from that exact source version.
3. Verify each UploadPart response and persist its part ETag.
4. After Complete, HEAD the object to confirm size, metadata/version.
5. For **bit-for-bit** assurance, use a reliable checksum: recompute on download or verify using OSS/SDK checksum mechanisms actually supported.
6. Expose the file to users or downstream systems only once business state reaches **VERIFIED**.

Client-supplied custom metadata (e.g., `x-oss-meta-sha256`) **does not prove payload integrity** unless verified by a trusted party. A malicious uploader can attach a forged hash alongside bad bytes.

### 11.3. Overwrites and Versioning

If users A and B upload to the same key, the newly completed object can be overwritten by the second write. Resilient practices:

- Assign an **immutable key** or server-generated ID per session/file.
- Enable **versioning** when retaining multiple revisions fits product requirements.
- Use conditional operations if supported by SDK/API and business rules.
- Enforce state machines and uniqueness constraints for file IDs in the metadata DB.
- Restrict prefix access strictly to authorized backends/tenants.

Never treat a user-supplied original filename as a unique content identifier.

## 12. Resumable Upload: Checkpointing and Continuing

**Resumable upload** builds on multipart upload and **durable state**: if some parts succeed before a drop, the client uploads only missing parts instead of restarting from scratch.

### 12.1. What Should a Checkpoint Store?

| Field | Purpose |
| --- | --- |
| Bucket, region, endpoint | Prevent resuming against the wrong target |
| Object key | Pin exact destination |
| uploadId | Identify the incomplete multipart session |
| Total file size | Detect source length changes |
| Part size and offset mapping | Compute part numbers, ranges, and upload plan |
| Completed partNumber → ETag | Know which parts OSS already persisted |
| Local fingerprint | Detect if the source file changed |
| State, timestamps, owner | Govern resume validity, TTL, and authorization |
| Business file ID | Tie OSS progress to application workflow state |

**Never store AccessKey Secrets or long-lived presigned URLs inside checkpoints.** Protect checkpoint/uploadId records as well, since they could be abused alongside valid credentials.

### 12.2. Suggested State Machine

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> INITIATED: Initiate
    INITIATED --> UPLOADING: Send parts
    UPLOADING --> PAUSED: Network or process error
    PAUSED --> RECONCILING: Load checkpoint + ListParts
    RECONCILING --> UPLOADING: Send missing parts
    UPLOADING --> COMPLETING: All parts valid
    COMPLETING --> COMPLETE: Complete + verify
    INITIATED --> ABORTED: Cancel
    UPLOADING --> ABORTED: Stop workers & Abort
    PAUSED --> ABORTED: Abort
    COMPLETE --> [*]
    ABORTED --> [*]
~~~

These are **application-defined states**, not official OSS enums. The `COMPLETING` state is critical: a Complete request may succeed on the server while the client loses the response.

### 12.3. Logical Resume Algorithm

~~~text
function resumeUpload(localFile, checkpoint, authorizedUser):
    authorizeUserOwnsCheckpoint(authorizedUser, checkpoint)
    assert fingerprint(localFile) matches checkpoint.sourceFingerprint
    assert checkpoint.bucket and checkpoint.key are approved

    remoteParts = oss.listParts(bucket, key, checkpoint.uploadId)
    plan = splitIntoParts(localFile.size, checkpoint.partSize)

    for part in plan:
        if remoteParts contains validPart(part)
           and localCheckpointConfirmsSourceVersion(part):
            use remote ETag
        else:
            data = readExactRange(localFile, part.start, part.end)
            result = uploadPartWithBoundedRetry(
                key, uploadId, part.number, data
            )
            saveCheckpointAtomically(part.number, result.ETag)

    orderedParts = sortByPartNumber(allVerifiedParts)
    result = oss.completeMultipartUpload(key, uploadId, orderedParts)
    verifyFinalObjectAndContent(result, localFile, checkpoint)
    setBusinessStatus("READY")
~~~

This is pseudocode; real calls depend on your SDK. Never treat a `partNumber` appearing in ListParts as sufficient proof that it belongs to the **current source file**. Verify length, fingerprint, and related validators; if the source changed, abort or start a fresh session per policy.

### 12.4. What If Checkpoint and OSS Disagree?

Scenarios include:

- OSS persisted a part, yet the client crashed **before saving its ETag**.
- A checkpoint marked a part done, yet got corrupted or wasn't durably flushed.
- The `uploadId` was aborted or expired.
- Another worker re-uploaded the same `partNumber`.
- Complete succeeded while the client timed out and still thinks it is UPLOADING.

The safe response is **reconcile**: inspect ListParts, source metadata, `uploadId`, and the final object before deciding next steps. If consistency cannot be proven, start a fresh session and clean up the old one per permissions rather than assembling ambiguous data.

### 12.5. Resuming in Container/Serverless Environments

Checkpoints written to an ECS local disk survive an app restart but not instance replacement. In ACK pods or serverless functions, local filesystems are generally not durable across invocations.

Design for:

- Upload session records in durable DB/Redis or persistent storage.
- Clients holding an opaque backend-issued upload session ID rather than deriving permissions from `uploadId`.
- ListParts checks for server-side truth when reconciling.
- Leases/locks/idempotency so two workers never Complete concurrently or clobber parts.
- Cleanup TTLs and Abort for stale uploads.
- Refreshing STS/signed URLs upon credential expiration **without losing the active `uploadId`**.

## 13. Resumable Download: Resuming Without Mixing Versions

Unlike multipart uploads (which assemble uploaded parts on OSS), **resumable download** can use **Range GET** to fetch only missing bytes of a completed object.

### 13.1. Example: Client Downloaded 600 MiB of a 1 GiB File

Suppose:

~~~text
Remote object size: 1,073,741,824 bytes (1 GiB)
Local temp size:      629,145,600 bytes (600 MiB)

Remaining range needed:
Range: bytes=629145600-1073741823
Expected remaining: 444,596,224 bytes (424 MiB)
~~~

Never auto-append if the local file hasn't been validated—for instance, if the temp file got truncated/corrupted or belongs to an earlier download.

### 13.2. Verifying Object Stability Before Resuming

A safe plan:

1. At start, fetch metadata via HeadObject: size, ETag, Last-Modified, version ID if used.
2. Save a checkpoint holding bucket, key, object identity/version, size, temp file path, and completed chunks.
3. On resume, re-HEAD or use version ID/conditional reads to confirm you are still reading the **same logical content**.
4. If the object changed, abort resuming or start a new temp file; never splice bytes from two versions.
5. Issue Range GETs for missing bytes with `ETag`/`If-Match` or versioning conditions where SDK/API supports them.
6. Confirm HTTP **206**, Content-Range, total size, and byte count.
7. Write at exact offsets; persist checkpoint updates after durable writes as required.
8. Once all bytes arrive, verify checksum and rename temp file to target path.

**TOCTOU pitfall (time-of-check/time-of-use):** an object can change between HEAD and GET. Using immutable keys or fetching a pinned version ID mitigates this. Where conditional GET is supported by API/SDK, rely on it so the server rejects mismatched validators.

### 13.3. Parallel Range Downloads

Different chunks can download concurrently, provided **two workers never overwrite overlapping offsets**. An implementation can:

- Partition non-overlapping `[start, end]` intervals.
- Have each worker fetch one range and validate Content-Range.
- Use a preallocated temp file with offset writes (e.g., random-access file or `pwrite` equivalent).
- Maintain a checkpoint/bitmap of completed chunks.
- Publish the final file only when all chunks pass and the whole-file checksum matches.

~~~text
8 MiB object, 1 MiB chunks:

Worker 1: bytes 0-1048575        -> file.tmp offset 0
Worker 2: bytes 1048576-2097151  -> file.tmp offset 1048576
Worker 3: bytes 2097152-3145727  -> file.tmp offset 2097152
...
Worker 8: bytes 7340032-8388607  -> file.tmp offset 7340032

One chunk fails -> retry that chunk alone.
Never write report.pdf until every chunk is VERIFIED.
~~~

### 13.4. Resumable Download Pseudocode

~~~text
function resumeDownload(bucket, key, localTemp, checkpoint):
    remote = oss.headObject(bucket, key)
    assert remote.size == checkpoint.expectedSize

    if versionOrValidatorChanged(remote, checkpoint):
        failSafely("Remote object changed; start new download")

    for range in missingRanges(checkpoint.chunkBitmap):
        response = oss.getObject(
            bucket, key,
            range = (range.start, range.end),
            versionOrConditionalValidator = checkpoint.objectIdentity
        )
        assert response.status == 206
        assert response.contentRange == range.expectedContentRange
        data = readExactBytes(response.stream, range.length)
        writeAtOffset(localTemp, range.start, data)
        persistCheckpointAfterDurableWrite(range)

    verifyTotalSizeAndContentChecksum(localTemp)
    atomicRename(localTemp, finalPath)
    markDownloadVerified()
~~~

Pseudocode is not directly runnable. Official SDKs with resumable download helpers typically already handle basic range/checkpoint logic; prefer stable SDK APIs over building custom download managers unless special requirements dictate otherwise.

### 13.5. When Ranges Cannot Be Satisfied

An HTTP server may return an invalid-range error (typically **416 Range Not Satisfiable**), or return 200 instead of partial content in edge cases. Cold storage classes or unrestored states also impose reading preconditions.

Applications must handle these intentionally:
- Re-check size and version.
- If local size equals remote size, **still verify**—do not assume the file is valid.
- If local size exceeds remote size, discard the stale checkpoint or run recovery.
- If an object is in an archive tier requiring restore, complete the restore workflow per service policy before downloading.
- Never blindly append when the server rejects Range or returns the full body.

## 14. Use the OSS SDK or Build a Custom Multipart Orchestrator?

Official SDKs for supported languages provide upload/download, multipart, and **resumable transfer** helpers. Exact helper names and settings such as multipart threshold, part size, checkpoint store, or worker count vary by SDK version.

### 14.1. When to Use SDK Resumable Transfer

Prefer the SDK when:
- You want to avoid implementing signing, retries, part splitting, ETags, and checkpointing yourself.
- The backend or client platform is supported by the SDK.
- Local checkpoints suffice, or the SDK supports plugging in a durable checkpoint store.
- The feature has been tested across your file types, endpoints, credentials, and target OS.

However, **SDK resumable helpers do not replace business governance**: you still need tenant authorization, file IDs, quotas, object verification, DB state tracking, duplicate-upload guards, and cleanup of abandoned records.

### 14.2. When to Build a Custom Multipart Orchestrator

A custom orchestrator may be needed if:
- Browsers/mobile clients upload directly using per-part signed URLs.
- Transfers must pause/resume across multiple devices or login sessions.
- The backend enforces per-session quotas and permissions.
- You want to fan parts out across multiple workers with DB-backed state.
- You integrate malware scanning, user-content moderation, and approval workflows.
- Huge files must upload over flaky networks under a persistent business session.

In those cases, use the **OSS SDK for individual API calls** and manage the state machine yourself rather than hand-rolling request signing when the SDK already provides it.

### 14.3. Example Configuration Spec

~~~yaml
# DESIGN SPEC - NOT YAML FOR DIRECT IMPORT INTO OSS.
transfer:
  bucket: shop-uploads-prod
  region: appropriate-region
  key_prefix: tenants/{tenantId}/uploads/{fileId}/
  access: private
  use_temporary_credentials: true
  use_tls: true

upload:
  single_put_threshold_mib: 32
  multipart_part_size_mib: 16
  max_parallel_parts: 4
  retry_limit_per_part: 5
  checkpoint_location: durable-session-store
  verify_source_fingerprint: true
  verify_final_object: true

download:
  range_chunk_size_mib: 8
  max_parallel_chunks: 4
  temp_file_suffix: .part
  pin_version_or_validator: true
  verify_checksum_before_publish: true

cleanup:
  abandoned_session_ttl_hours: 24
  abort_incomplete_multipart: true
  retention_policy: reviewed
~~~

All thresholds, part sizes, and concurrency numbers here are **hypothetical discussion values**; check OSS limits and app constraints before adopting. Retention and cleanup settings should align with bucket lifecycle rules.

### 14.4. Spring Boot Responsibility Breakdown

A Spring Boot design might split responsibilities as:

~~~text
UploadController
  - Authenticate user, accept metadata, create upload session
  - Never expose full bucket access to clients

TransferService
  - Choose single PUT vs. multipart
  - Generate short-lived credentials or signed URLs
  - Orchestrate uploadId, part status, Complete/Abort
  - Verify final object and update business state

UploadSessionRepository
  - Persist owner, key, uploadId, partSize, state, version, timestamps
  - Enforce idempotency and valid transactions/leases

ObjectValidationWorker
  - Verify checksum, MIME/magic bytes, malware scan if needed
  - Mark object usable only once verified

CleanupWorker
  - Expire abandoned sessions, abort multipart uploads, check orphan data
~~~

Production systems also need APIs for polling upload/download status and returning actionable errors to clients.

## 15. Network Failures, Retries, and Idempotency

A timed-out request **does not prove the server never executed the operation**. In multipart uploads, an `UploadPart` may succeed at OSS while the client drops before seeing the response. On `Complete`, the final object may already exist before the client times out.

### 15.1. Error Classification

| Symptom | Possible Cause | Handling |
| --- | --- | --- |
| Connection drop mid-UploadPart | Network drop, client shutdown | Retry that part with identical bytes after checking state |
| HTTP 429 or throttling message | Request rate or service/account limit exceeded | Exponential backoff + jitter, lower concurrency, check quotas |
| HTTP 5xx | Transient service or network error | Bounded retries, honor retry guidance if provided |
| HTTP 403 | Missing permission, expired token, policy mismatch | Inspect RAM/STS/URL; never retry infinitely |
| SignatureDoesNotMatch | Bad signature, headers, method, endpoint, or modified signed URL | Regenerate valid request/signature; check clock skew |
| RequestTimeTooSkewed | Client clock skewed too far | Sync system clock and verify credential lifetime |
| NoSuchUpload / invalid uploadId | Session aborted/completed or wrong ID | Reconcile, check final object, start fresh session if needed |
| InvalidPart / InvalidPartOrder | Missing part / wrong ETag / wrong order | ListParts, sort properly, re-upload needed parts |
| HeadObject 404 | Wrong bucket/key/version or object doesn't exist yet | Verify endpoint, permissions, and completion status |
| Range 416 or unexpected 200 | Invalid range or object changed | Re-check size/version; never blindly append |
| Client OOM | Buffering too many parts/chunks | Lower concurrency/part size, use streaming |
| Local disk full | Large temporary download file | Check free space/quota before starting |
| Complete timeout | Lost response, object may already be finalized | HEAD by key/version/manifest; don't blindly Complete/Abort |

This table is directional. HTTP statuses may be altered by proxies, SDKs, policies, or targets; inspect **OSS error codes, request IDs, and logs** when investigating.

### 15.2. Safe Retries

A retry policy should specify:
- **Max attempts** or total time budget per part/chunk.
- **Exponential backoff** and **jitter** to prevent synchronized client thundering herds against OSS.
- Separating retryable failures from permanent errors like missing permissions or bad parameters.
- Connect, read, write, and overall timeouts scaled to file size.
- Cancellation hooks on user abort to release connections/buffers.
- Logging of request IDs, partNumber, upload session ID, attempt counts, and latency without leaking tokens.

Illustrative backoff formula:

\[
delay_k=\min(D_{\max},D_0\times2^k)+jitter_k
\]

With \(D_0=0.5s\), \(D_{\max}=8s\), and bounded jitter, retries space out progressively to reduce pressure on the service. These parameters are examples, not OSS SLA recommendations. If a response includes `Retry-After` or equivalent signals, follow SDK/service rules first.

### 15.3. Multi-Layer Idempotency

**Retrying `UploadPart` with the same `partNumber` and identical bytes** within a session is generally safe under part-update semantics, provided ETags and source data stay consistent. **`CompleteMultipartUpload`** requires care because a successful Complete can invalidate the `uploadId`; blindly retrying after a timeout can return `NoSuchUpload` even though the object was already created.

At the business layer:

- Clients pass an **idempotency key** or the backend issues session IDs.
- Database constraints allow a session to transition to READY only once.
- Before creating a new `uploadId` on a retried session-creation call, check for an existing session.
- For same-key uploads, use unique keys and versions/conditions to prevent concurrent session overwrites.
- If OSS succeeds while DB fails, run a **reconciliation job** to confirm valid objects or clean orphans safely.

Never assume a DB transaction and an OSS API call share an ACID transaction.

## 16. Security: STS, Presigned URLs, CORS, and Untrusted Inputs

### 16.1. STS Temporary Credentials

**Security Token Service (STS)** issues short-lived credentials scoped to authorized permissions. Direct-upload applications should constrain:

- Allowed buckets and prefixes/keys.
- Credential lifetime tailored to need, with refresh support.
- Only required multipart actions—never let clients delete arbitrary objects.
- Ownership/tenant, file size/quotas, and concurrent session limits at the backend.
- Session tracking and revocation mechanisms via supported controls when abuse occurs.

An STS credential can expire mid-upload on a large file. **Token expiration does not necessarily erase the `uploadId`**; the client can obtain refreshed credentials to continue parts while still authorized on the session and before Abort/Complete.

### 16.2. Presigned URLs as Temporary Access

The backend can sign GET or PUT URLs bound to specific keys, methods, and headers. Browsers then talk directly to OSS.

Limitations:
- If leaked, anyone can use the URL within its validity window and signed scope.
- A single full-file PUT URL **does not grant** URLs for `InitiateMultipartUpload`, `UploadPart`, and `Complete`.
- Altering signed headers, method, query parameters, or required `Content-Type` breaks the signature.
- Short-lived URLs must be refreshed on expiration rather than cached across days in a browser.
- The backend must still validate the object before exposing it to users or triggering downstream jobs.

For direct browser multipart uploads, the backend must sign/authorize each multipart step per SDK, policy, and architecture—not issue one generic URL for the entire session.

### 16.3. CORS Does Not Open OSS Permissions

**Cross-Origin Resource Sharing (CORS)** governs whether browsers permit cross-origin calls or reading responses under web security rules. CORS **does not replace RAM policies, bucket ACLs, or signatures**. Never set CORS to allow every origin/method/header just to silence a 403 without knowing why the request was rejected.

Restrict allowed origins to real frontends, required methods, signed request headers, and response headers needed by JavaScript (such as `ETag`) where supported. Direct browser multipart uploads often require exposing part `ETag` headers via CORS.

### 16.4. Guarding Against Malicious Files

`Content-Type` and file extensions can be spoofed by clients. When accepting files from untrusted users:

1. Never serve freshly uploaded objects directly as approved assets.
2. Land unverified objects in a **quarantine/private** prefix or bucket.
3. Verify real size, file magic bytes, format, and malware scan per policy.
4. Guard against zip bombs, parser vulnerabilities, and hazardous document payloads.
5. Transition to VERIFIED/PUBLISHED only after passing checks.
6. Set appropriate `Content-Disposition`, MIME types, download domains, and browser security headers.

### 16.5. Preventing Cost Abuse

A user allowed to initiate unlimited multipart uploads without completing them can inflate temporary storage and request bills. Enforce limits on:
- Daily bytes or object count per tenant.
- Open concurrent upload sessions.
- Maximum file size.
- Idle duration before automatic Abort.
- Concurrency and request rates.
- Alerts when incomplete multipart storage spikes abnormally.

## 17. Business State Machine and Event Processing

An upload pipeline typically tracks two distinct states:

- **OSS state:** an active multipart session holding parts, completed, or aborted.
- **Application state:** file requested, uploaded, scanning, approved for viewing, or rejected.

A sample business state table:

| State | Meaning | Transition Condition |
| --- | --- | --- |
| **REQUESTED** | User requested upload, passed pre-checks | Create key and session |
| **UPLOADING** | Transferring or retrying parts | Client continues or expires |
| **UPLOADED** | Complete/Put succeeded, needs verification | HEAD/checksum/scan |
| **VERIFYING** | Asynchronous verification/scanning running | Passes/fails policy |
| **READY** | Downloadable by authorized users | Verified and DB updated |
| **FAILED** | Violates policy, checksum mismatch, or unrecoverable error | Needs handling/cleanup |
| **ABORTED** | User/system canceled session | Abort multipart and clean up |
| **EXPIRED** | Exceeded session TTL | Cleanup/reconcile |

~~~mermaid
flowchart TD
    R["REQUESTED"] --> U["UPLOADING"]
    U --> UP["UPLOADED"]
    U --> F["FAILED or ABORTED"]
    UP --> V["VERIFYING"]
    V -->|Pass| RD["READY"]
    V -->|Fail| F
    U --> E["EXPIRED"]
    E --> C["Cleanup / Abort"]
    F --> C
~~~

### 17.1. Handling Failures Between OSS and DB

Example: OSS Complete succeeds, yet the API times out before committing to DB:

- Do not create a second business file record on client retry.
- Look up the upload session by idempotency key.
- HEAD the exact object key/version and reconcile against manifest/size/checksum.
- Update DB state if valid; otherwise quarantine or clean up.
- Use a retry worker/outbox to emit post-commit file-processing events.

**Do not expect OSS and DB to commit in a single ACID transaction**; design eventual consistency with explicit reconciliation.

### 17.2. Integrating OSS Events

OSS can emit event notifications under supported triggers/configurations. A workflow can detect new objects and dispatch jobs to queues or functions for thumbnailing/scanning.

~~~mermaid
flowchart LR
    C["Client finishes upload"] --> O["OSS private bucket"]
    O --> EVENT["OSS event/notification per config"]
    EVENT --> WORKER["Worker / Function Compute"]
    WORKER --> SCAN["Validate + scan + transform"]
    SCAN --> DB["Update metadata/status"]
~~~

Handle **duplicate or delayed** events via idempotency, verify exact object key/version, and never assume a file is valid just because an object-created event fired. Review exact event sources, delivery semantics, and permissions for the chosen services.

### 17.3. Blocking Pre-Verification Access

When listing files in the frontend, issue signed download URLs only for authorized **READY** records. Never make a bucket public just so the frontend can read newly uploaded objects while scans are still running.

## 18. Transfer Performance, Cost, and Monitoring

### 18.1. Key Metrics to Track

| Metric | Meaning |
| --- | --- |
| Upload/download throughput | Actual MiB/s observed at client/backend |
| Part average and p95/p99 latency | Health of individual part requests |
| Time to first byte | Startup latency for downloads/responses |
| Retry rate by error code | Poor network, auth bugs, or throttling |
| Concurrent uploads | Active session count |
| Upload success/completion rate | Share of sessions yielding valid objects |
| Bytes retransmitted | Overhead from retries |
| Incomplete multipart bytes/count | Uncleaned staging data |
| Download 206/416/200 anomalies | Range/resume issues |
| Hash validation failures | Corruption or coordination bugs |
| Backend memory/CPU/network | Proxy resource cost and bottlenecks |
| OSS requests/traffic/billing | Request, storage, and transfer charges |

Collect data via SDK telemetry, application logs, CloudMonitor, or observability tools as available. Do not assume identical metric names or granularities across all OSS Regions.

### 18.2. Multipart Cost Breakdown

Account for:

- Storage of **completed objects**.
- Storage and requests for **incomplete multipart uploads**.
- Calls to Initiate, UploadPart, Complete, ListParts, Abort, and other billed APIs.
- Internet or cross-region data transfer.
- Retried parts, download egress, and CDN traffic if used.
- Old object versions, lifecycle actions, logging, scanning, and DB session metadata.
- ECS/backend compute costs if proxying files.
- Storage class and retrieval/restore fees if objects live in cold tiers.

Splitting an 8 GiB file into 512 parts generates more API requests than a single PUT. **That does not automatically make multipart costlier overall**: it can save retransmitted bytes on errors and improve completion times. Model costs using actual workload rates and current OSS pricing.

### 18.3. Quantifying Retry Bytes

Suppose an 8 GiB file uses 16 MiB parts, and **20 parts** require one retry during upload:

\[
RetryBytes=20\times16=320\ \text{MiB}
\]

Relative to the 8 GiB file:

\[
RetryRatio=\frac{320}{8192}\times100\%\approx3.91\%
\]

If a single 8 GiB PUT drops near the end and restarts from byte 0, retransmitted bytes would be far larger. Still, compare options using realistic failure rates, transfer duration, and billing rules rather than assuming one method wins universally.

### 18.4. Parameters to Benchmark

| Parameter | Suggested Experiments |
| --- | --- |
| Part size | 8 MiB, 16 MiB, 64 MiB within limits/SDK support |
| Worker count | 1, 2, 4, 8 on test clients |
| Network path | Same-Region ECS via proper endpoint vs. external paths |
| Retry policy | Bounded retries, exponential backoff, jitter |
| File sizes | Small, medium, very large, and 0-byte files if supported |
| Source disk read speed | Fast enough not to starve uploads? |
| Client memory | How buffering and workers affect RSS? |
| Checkpoint store | Local, DB, or durable store speed and reliability |
| Download ranges | Small vs. large chunks and caching |
| TLS/client CPU | Do connection count and crypto bottleneck CPU? |

Never run disruptive load tests in production; use approved sandbox buckets/prefixes, quotas, and budgets.

### 18.5. Lifecycle for Abandoned Multipart Uploads

When apps allow resuming within a bounded window, enforce cleanup rules:

- Active uploads stay alive for the business TTL.
- Canceled uploads → stop workers and call **AbortMultipartUpload**.
- Idle uploads past TTL → background job inspects session and aborts safely.
- Configure **bucket lifecycle** rules to clean up incomplete multipart uploads per product capabilities.
- Track cleanup timestamps, Abort failures, and lingering incomplete bytes.
- Never delete DB records before resolving OSS state or retaining a reconciliation hook.

Lifecycle does not replace explicit app cancellation when a user hits Cancel, and must be tuned so it does not wipe out sessions a client is still permitted to resume.

## 19. Three Typical Architectural Scenarios

### 19.1. 2 MiB Profile Avatar

**Requirement:** Users upload PNG/JPEG avatars of a few MiB; the app validates format and generates thumbnails.

**Reference design:**

1. Client requests upload permission; backend creates a dedicated file ID/key.
2. Use a single PutObject or direct signed PUT/STS within configured limits.
3. Backend HEADs the object and checks size, content type, and magic bytes.
4. Worker/Function Compute generates thumbnails if authorized.
5. Backend enables GET only after the file reaches READY.

Do not build custom multipart orchestration for tiny avatars—checkpoint and request overhead yield no benefit.

### 19.2. 8 GiB Video Over Mobile Networks

**Requirement:** Users may lose signal, close the app, reopen later, and resume uploading.

**Reference design:** Multipart upload with benchmarked 16–64 MiB parts, durable checkpoints, session-linked `uploadId`, ListParts on resume, SHA-256 or suitable integrity verification, STS refresh on expiration, and Abort past TTL.

**Mandatory test:** upload partial progress, cut connectivity, restart the app, verify earlier bytes are not resent, and verify final object checksum. After Complete, publish only once DB metadata and scans pass.

### 19.3. 12 GiB Report Download for Authenticated Users

**Requirement:** Users download a large file once over weak links, supporting byte-range resumption.

**Reference design:** Backend verifies permission and issues a valid signed GET URL; client performs resumable Range GET, pins ETag/version where supported, writes a temp file, verifies checksum, and renames. When the URL expires, reauthorize and issue a new one—never stitch chunks from a changed object version.

If the bucket stores objects in a class requiring prior restore, the backend must manage the restore workflow, states, and fees—never assume Range GET always reads immediately.

## 20. Lab: Resumable OSS Upload and Download

**Goal:** Upload a test file to a private bucket, intentionally interrupt mid-transfer, and resume without losing confirmed parts. Then perform a Range download, interrupt, resume, and verify hashes.

**Prerequisites:** Dedicated sandbox bucket, authorized RAM role/STS or temporary credentials, budget, and required multipart permissions. Never use production buckets with important data; never make policies public for testing.

### 20.1. Preparation

- Create a test file large enough for the SDK to choose multipart; if smaller than threshold, adjust test threshold accordingly.
- Identify the dedicated lab bucket, regional endpoint, and key.
- Record initial file size and checksum.
- Configure the official SDK with temporary credentials and bounded retries.
- Enable logging of request IDs, error codes, and part numbers **without leaking tokens**.
- Choose a checkpoint store and temp file path free of sensitive data.

Bash example just to measure the local file:

~~~bash
# Use only with your dedicated test file.
ls -lh ./oss-transfer-test.bin
sha256sum ./oss-transfer-test.bin

# Check free disk space before downloading
df -h .
~~~

Commands fail if the test file does not exist; generate the test file in your sandbox via approved steps. Never generate multi-GiB dummy files on production disks.

### 20.2. Part A — Single PUT and GET

1. Upload a small test file via SDK PutObject.
2. HEAD the object to verify size and metadata.
3. Download to a temp file and compare SHA-256 against the source.
4. Record duration, throughput, request count, and memory.
5. Check permissions: a user outside the tenant must be denied.

**Success criteria:** Object resides in a private bucket, upload and download succeed under valid permissions, and source and downloaded hashes match.

### 20.3. Part B — Resumable Multipart

1. InitiateMultipartUpload, saving `uploadId` with file fingerprint and part size.
2. Upload several parts, recording each part's ETag.
3. Intentionally stop the client while parts remain—**do not Abort**.
4. Restart the app, load the checkpoint, and call ListParts.
5. Upload only missing or unconfirmed parts.
6. Complete with ordered part ETags.
7. HEAD/verify the object and re-verify hash if possible.
8. Measure retransmitted bytes, request counts, and total time.

Result log table:

| Measurement Field | Value to Fill |
| --- | --- |
| File size | ... MiB |
| Part size | ... MiB |
| Total parts | ... |
| Parts succeeded before stop | ... |
| Remaining parts on resume | ... |
| Upload ID reused | Yes/No |
| Parts re-sent | ... |
| Total transferred bytes | ... |
| Complete succeeded | Yes/No |
| Post-download hash vs. source | Match/Mismatch |

Never fabricate numbers as real benchmark results. If OSS access is unavailable, complete the exercise by simulating the state machine and clearly note no live service test was run.

### 20.4. Part C — Range Download and Resume

1. HEAD the object to capture size, validator, and version if any.
2. Partition into non-overlapping ranges.
3. Download several chunks into a temp file.
4. Interrupt and restart the client, persisting checkpoint state.
5. Download remaining chunks using conditional/version checks.
6. Confirm HTTP 206 and Content-Range per chunk.
7. Verify full SHA-256 and rename the temp file once complete.

**Negative test:** Change the object key/version in the sandbox between downloads; the client must detect the mismatch and **refuse to stitch** bytes from two objects into one file.

### 20.5. Part D — Permissions and Lifecycle

- Verify expired signed URLs are rejected.
- Verify other prefixes/tenants cannot upload or download.
- Confirm signed URLs and STS secrets are never logged.
- Abort an abandoned test multipart session and inspect post-abort state.
- Confirm lifecycle cleanup does not prematurely wipe sessions still within resume TTL.
- Delete test objects/files per sandbox policy at completion and note any incurred costs.

### 20.6. Completion Deliverables

Learners should submit:

- Client/backend/OSS data flow diagram.
- Description of single PUT, GET, multipart lifecycle, and Range download.
- Table of file ID/key, `uploadId`, part size, and ETags/checkpoints **containing no credentials**.
- Upload and download resume results after interruption.
- Proof of integrity via valid checksums, without mistaking multipart ETag for file MD5.
- Checklist of RAM/STS/CORS permissions, tenant/quota limits, cost tracking, and orphan cleanup.
- Log of pass and failure test cases and recovery steps for each failure.

## 21. Troubleshooting: Pinpointing the Failing Layer

| Symptom | Possible Cause | Checks |
| --- | --- | --- |
| Upload returns 403 | Wrong creds, RAM, bucket policy, expired STS | Permission scope and token expiry |
| Browser CORS error | Missing origin/method/header/expose header | Bucket CORS and actual request; don't confuse with auth |
| SignatureDoesNotMatch | Modified URL/header/method/endpoint | Signed headers, clock, endpoint, SDK |
| Repeated UploadPart timeouts | Unstable network, oversized parts, excessive concurrency | RTT, timeouts, retry metrics, part size |
| Complete returns InvalidPart | Missing part or wrong ETag/part number | ListParts and checkpoint |
| Complete returns InvalidPartOrder | Out-of-order part list | Sort by partNumber |
| NoSuchUpload on resume | UploadId aborted/completed or wrong scope | Check uploadId and final object |
| Upload finished yet object missing | Complete never ran, wrong key/bucket/region, bad DB state | HEAD exact bucket/key, lifecycle |
| Wrong object checksum | Source changed, bad offset, mixed parts/chunks | Source fingerprint, offsets, server validators |
| Resumed download corrupted | Got HTTP 200 instead of 206, object version changed | Content-Range, size, ETag/version |
| Range GET returns 416 | Offset past size, object altered | HEAD size, checkpoint |
| Many temp/orphan files | Missing cleanup and DB reconciliation | Session TTL, Abort, lifecycle |
| Java backend OOM | Buffering whole file or too many parallel parts | Heap/RSS, streaming, concurrency |
| Slow upload despite healthy OSS | Network, source disk, RTT, TLS, part size | Client bandwidth, logs, benchmarks |
| Rising costs | Incomplete parts, retries, versions, cross-region, requests | Billing + storage/request metrics |
| Error converting storage class | Object needs restore or tier read restrictions | Class/restore status and access policy |

### 21.1. Error Triage Flowchart

~~~mermaid
flowchart TD
    A["File transfer failed"] --> B{"Request properly authorized?"}
    B -->|No| C["RAM/STS, signed headers, bucket policy, CORS"]
    B -->|Yes| D{"Single PUT or Multipart/Range?"}
    D -->|Single| E["Check timeout, size, retry whole request"]
    D -->|Multipart| F{"uploadId and part state valid?"}
    F -->|No| G["Reconcile ListParts, source, final object"]
    F -->|Yes| H["Retry failed parts, ordered Complete, verify"]
    D -->|Range download| I["HEAD/version, HTTP 206/Content-Range, offset"]
    E --> J["Verify checksum and business state"]
    G --> J
    H --> J
    I --> J
~~~

Never switch policies to public or disable TLS just to work around an upload error. Inspect **OSS error codes, request IDs, signed request conditions, SDK logs, and business states** to fix the right layer.

## 22. Design Pitfalls to Avoid

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Uploading all huge files via single PutObject | Late disconnects force full restarts | Use multipart/resumable where fitting |
| Skipping ETag/checkpoint saves after UploadPart | Cannot resume or Complete reliably | Persist versioned checkpoints |
| Submitting unordered parts to Complete | Object fails or API errors | Sort and reconcile against ListParts |
| Assuming multipart ETag equals file MD5 | False integrity validation | Use trusted SHA-256/CRC64 |
| Range downloading without checking HTTP 206 | Offset corruption or appending full object | Validate Content-Range |
| Resuming after source file or object changed | Splices bytes from two versions | Checkpoints, fingerprints, version/If-Match |
| Giving clients full bucket permissions | Data leaks or cross-tenant overwrites | RAM/STS least privilege, server-generated keys |
| Opening bucket public to fix CORS | Unintended data exposure | Configure CORS and signatures/permissions properly |
| Storing secrets in checkpoints | Long-lived credential leaks | Store session state only, use temporary tokens |
| Never aborting abandoned multipart sessions | Bloated storage and cost | Cleanup jobs + lifecycle |
| Maximizing concurrency blindly | OOM, throttling, timeouts | Benchmark and cap concurrency |
| Trusting client claims of upload success | DB metadata points to missing/wrong objects | Server-side HEAD/checksum validation |
| Reusing one key across all uploads | Overwrite races, hard recovery | Unique keys, versioning/idempotency |
| Downloading straight to final filename | Readers see partial files | Temp file + verify + atomic rename |
| Infinite retries on 403 | Wasted requests without fixing auth | Classify errors, refresh tokens properly |
| Treating OSS as a POSIX database disk | Broken semantics and poor performance | Use cloud disk/NAS when filesystem needed |

## 23. Pre-Production Checklist

- [ ] Bucket, region, endpoint, and storage class match data requirements.
- [ ] Bucket is private; users/tenants restricted to their exact prefixes/keys.
- [ ] Credentials use RAM roles, STS, or signed URLs; no hardcoded AccessKeys.
- [ ] Quotas enforce file size, session count, total storage, and upload TTL.
- [ ] Large files / flaky networks use multipart/resumable SDKs or proper state machines.
- [ ] Part size, part count, and concurrency fit OSS limits and memory budgets.
- [ ] Persist `uploadId`, `partNumber`, ETag, file fingerprint, progress, and expiration.
- [ ] Bounded retries use error classification with exponential backoff and jitter.
- [ ] Completed uploads verify object validity before transitioning to READY.
- [ ] Range downloads validate HTTP 206, Content-Range, and object version/ETag.
- [ ] Downloads write to temp files, verify checksums, and publish only once verified.
- [ ] Multipart ETags are never assumed to be full-file MD5s without proof.
- [ ] Backend handles DB-OSS consistency via idempotency and reconciliation.
- [ ] CORS specifies exact origins/methods/headers and never substitutes for auth.
- [ ] Untrusted user uploads undergo scanning/validation.
- [ ] Canceled multipart uploads are aborted and lifecycle cleans incomplete parts.
- [ ] Tests cover STS expiration, timeouts, process restarts, version changes, and failed parts.
- [ ] Dashboards track success rate, p95 latency, retries, retransmitted bytes, and cost.
- [ ] Rollback runbook, owners, and test-data cleanup procedures documented.

## 24. Alibaba Cloud References to Consult

Official documentation is available in the **Alibaba Cloud Help Center: https://www.alibabacloud.com/help/en/oss/**. Before implementation, check the exact OSS product, SDK, and version in use, prioritizing:

1. **OSS overview / Basic concepts:** buckets, objects, keys, endpoints, and regions.
2. **Upload objects / PutObject:** single-request limits, headers, metadata, and pricing.
3. **Download objects / GetObject / HeadObject:** object access, response headers, and conditional requests.
4. **Range download:** HTTP 206, Content-Range, and supported conditions.
5. **Multipart upload:** InitiateMultipartUpload, UploadPart, ListParts, CompleteMultipartUpload, AbortMultipartUpload, ListMultipartUploads; part size/count and object limits.
6. **Resumable upload and download:** helper APIs in Java, Python, JavaScript, or other SDKs; checkpoint stores and non-resumable edge cases.
7. **Data integrity verification:** CRC64, Content-MD5, ETag semantics, and SDK checksum options.
8. **RAM/STS/security:** temporary credentials, policy scoping, presigned URLs, bucket policies, encryption, and CORS.
9. **Lifecycle management:** cleaning incomplete multipart uploads, object versioning, and retention.
10. **OSS error codes / troubleshooting:** retryable errors, RequestTimeTooSkewed, InvalidPart, NoSuchUpload.
11. **Monitoring and billing:** request counts, storage classes, data transfer, incomplete multipart storage, cross-region transfer, and ancillary charges.
12. **OSS events and Function Compute:** object-creation notifications, business validation, and event-driven processing.

Parameters such as **maximum object size, min/max part size, max part count, token TTL, CRC support, regional availability, PUT/GET/LIST pricing, and transfer pricing** must be confirmed against current documentation at deployment time. Part sizes, concurrency, and timing numbers in this lesson are **illustrative design figures**.

**Conclusion:** PutObject and GetObject handle simple transfers; multipart upload splits an object into parts for efficient retries and resumption; Range GET fetches missing byte slices. Making these flows production-safe requires combining **least-privilege access, stable checkpoints/identities, integrity checks, idempotency, orphan cleanup, monitoring, and cost controls**. This foundation enables ECS, containers, serverless, and other Alibaba Cloud services to rely on OSS even for huge files over unreliable networks.
