# Protecting Uploads with Size Limits, Content Type Checks, and Secure Storage

## 1. File Uploads Are Untrusted Data Ingestion Points

Suppose an API allows customers to upload identity documents for profile verification. The client sends `POST /v1/verification-documents` with a file named `identity.pdf` and declares `Content-Type: application/pdf`. If the backend immediately writes the file to a public web directory under its original name and returns the URL, an ordinary-looking request can trigger multiple issues:

- The file is not actually a PDF, having been renamed with a spoofed extension and MIME type.
- The content contains malware, scripts, parser-exploit payloads, or a *polyglot* file.
- The file is small on the wire yet expands massively upon decompression/decoding, exhausting RAM, CPU, or disk.
- The filename contains path segments such as `../../config.json` or control characters.
- High-concurrency uploads fill storage, saturate bandwidth, and starve legitimate requests.
- The file becomes downloadable before scanning finishes, or gets attached to another tenant's case.
- The client times out after the server saved the file and retries, creating uncontrolled duplicates.

No single control solves all of these. Safe uploads require **defense in depth** across the gateway, parser, validator, storage layout, scanner, access policy, and file-serving layer.

This lesson belongs to the chapter **Protecting APIs Against Untrusted Input and Traffic** of the `INTEGRATION_API_FUNDAMENTALS` module. Viewing an API as a communication contract between systems, rules on byte limits, accepted formats, publication timing, and errors must be as explicit as JSON schemas or HTTP methods. Security must also align with **reliability, performance, and consumer compatibility**.

**After this lesson**, you will be able to:

1. Build a threat model for upload endpoints instead of trusting a single `file` field.
2. Define multi-layer size limits and count actual received bytes.
3. Build an **allowlist** policy for file types and inspect real content beyond extensions/MIME.
4. Design **private staging/quarantine → validation → publication** storage, preventing path traversal and unauthorized access.
5. Design scanning workflows, async processing, signed URLs, retries, and cleanup.
6. Specify status/error contracts, abuse telemetry, and end-to-end tests.

## 2. Threat Model: Who Can Send What and What Needs Protection?

An uploaded file crosses an external trust boundary, even when the sender is logged in. Legitimate accounts can be compromised, integration partners can misconfigure clients, and well-intentioned users can upload infected files.

| Asset to Protect | Illustrative Threat | Consequence |
|---|---|---|
| **CPU, RAM, and bandwidth** | Oversized files, ultra-slow streams, ZIP bombs, images with huge pixel dimensions | Denial of service, latency spikes, resource exhaustion |
| **Filesystem / object storage** | Path traversal, filename collisions, overwrites, unscanned objects | Data loss, file leaks, distribution of dangerous content |
| **Parsers and workers** | Crafted PDFs/images/archives exploiting parser bugs | Arbitrary code execution or crashed processes |
| **Browsers and downloaders** | HTML/SVG/scripts served on the same origin as the app | XSS, session hijacking, or unintended actions |
| **Tenant / customer data** | Checking only attachment ID without owner/tenant checks | Broken Object Level Authorization, case exposure |
| **Business integrity** | Duplicate uploads after timeouts, spoofed document types | Wrong case links, corrupted data/reconciliation |
| **Operational cost** | Thousands of abandoned sessions, non-expiring duplicates | Excess storage and job-queue costs |
| **Privacy** | Files with PII; logging raw filenames, signed URLs, or bytes | Data leaks and retention policy violations |

### Do Not Equate "Upload Succeeded" with "File Is Safe"

Separate at least three milestones:

1. **All bytes received** and transfer integrity can be verified.
2. **Upload resource record created** in the system.
3. **Inspection finished and file approved for use/download** per policy.

An API may return `201 Created` at milestone 2 once the attachment resource actually exists while its status field remains `PENDING_SCAN`. Or it may return `202 Accepted` if document processing is incomplete and expose a status tracker. **Never treat an HTTP status as a safety guarantee if the inspection pipeline has not completed.**

## 3. File Path and Boundaries to Control

Consider this architecture:

```text
Client
  → CDN / WAF / API Gateway
  → Upload API
  → Staging area (private)
  → Content scanning / inspection
  → Approved storage (private)
  → Download API or controlled access URL
```

Each layer serves a distinct role:

- **Gateway:** initial auth, connection limits, total byte limits, rate limits, and timeouts. Never rely solely on client-declared `Content-Length`.
- **Upload API:** case/tenant authorization, multipart parsing, metadata checks, business-type quotas, and stream byte counting.
- **Validator:** inspects actual data, file type, structure/complexity, checksums, decoding bounds, and policies.
- **Quarantine:** strictly private storage, never publicly served, never executed or read without authorization.
- **Scanner/processor:** runs with least privilege and CPU/RAM/time caps; defines explicit failure states and retries.
- **Publish/storage:** promotes only after all conditions pass, binds to the right owner/tenant, and verifies access on every read.
- **Download layer:** enforces verified MIME, disposition, caching, signed URLs, versioning, and access control.

```mermaid
flowchart TD
    A[Client sends upload] --> B[Gateway: auth, rate/size/time limits]
    B --> C[API: object authz, parse and validate]
    C --> D[Stream to private quarantine]
    D --> E[Check format, actual size, hash]
    E --> F[Malware scan and policy processing]
    F --> G{Eligible to publish?}
    G -- No --> H[REJECTED / ERROR; block access + cleanup]
    G -- Yes --> I[Commit READY and bind owner/tenant]
    I --> J[Authorized download with safe headers]
```

**Core protection rule:** until reaching `READY`, a file must never appear at a public URL by guessing names or receiving a premature storage link.

## 4. Size Limits Must Span Multiple Layers

Never rely solely on a single `maxFileSize` setting in a controller. Requests can contain multiple parts, huge metadata, or slow-dripped payloads; concurrent uploads can exceed aggregate quotas even if every individual file is below the limit.

### 4.1. Limits to Define

| Limit | Hypothetical Contract Example | Enforcement Layer |
|---|---|---|
| **Primary file** | Max **10 MiB** = `10,485,760` bytes | Parser and streaming validator |
| **Total HTTP body** | Max **12 MiB** including multipart overhead | Gateway and Upload API |
| **Text/JSON metadata** | Max **8 KiB** per field | Parser + schema validation |
| **Part count** | 1 primary file, 0–2 auxiliary images, max 6 parts total | Multipart parser |
| **Declared filename** | Max 255 characters per policy | Filename validation |
| **Files per case** | Max 20 retained attachments | Business/tenant quota |
| **Tenant storage** | Total storage per plan/approval | Quota service / storage |
| **Concurrent requests** | Active uploads capped per user/tenant | Gateway / admission control |
| **Receive duration** | Controlled deadline / idle timeout | Gateway, connection handler |
| **Decoding/decompression** | Total bytes, entries, pixels, and depth bounded | Worker / parser sandbox |

**The figures in this table are instructional examples, not universal standards.** Organizations must size them according to document types, system capacity, cost, and real-world needs.

### 4.2. Distinguish MB and MiB

- `10 MB` in decimal is `10,000,000` bytes.
- `10 MiB` in binary is `10 × 1,048,576 = 10,485,760` bytes.

Contracts and error messages must use one consistent unit. If the frontend shows "10 MB" while the gateway enforces 10 MiB, clients face baffling boundary errors.

### 4.3. Quotas Are Not Only Per Request

One account can send 1,000 requests of 9 MiB each: all under the per-file threshold, yet totaling nearly 9 GiB. Therefore enforce **quotas per user, app, tenant, IP/risk signal, and storage lifecycle** at appropriate scopes.

Request-count rate limits alone are also insufficient; large uploads cost far more than tiny JSON calls. Consider limits on **bytes received per interval, concurrent uploads, open sessions, staging volume, and pending scan jobs**.

## 5. Do Not Trust `Content-Length`; Count Actual Received Bytes

A client may declare:

```http
POST /v1/attachments HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 5000

<file bytes>
```

However, the backend must never read `Content-Length` and assume the payload is truly 5,000 bytes. Depending on HTTP version, framing, and proxy behavior, requests may arrive streamed; every layer must guard against framing bugs or streams exceeding limits.

A conceptually sound flow:

```text
maxBytes = limit per resource and policy
receivedBytes = 0

for each chunk from stream validly parsed by HTTP stack:
    receivedBytes += chunk.length
    if receivedBytes > maxBytes:
        safely stop receiving
        mark upload failed
        clean up staging or schedule TTL cleanup
        return error / close connection per protocol

only upon valid EOF and completed validation:
    allow transition to file inspection step
```

This is **architectural pseudocode**, not a ready-made library or endpoint. Use an HTTP server/framework with standards-compliant framing rather than manually interpreting `Transfer-Encoding` and `Content-Length` inconsistently between proxies and backends.

### 5.1. Enforce Before and During Streaming

If `Content-Length` is present and already exceeds the limit, the server can reject early to save resources. If absent or below the limit, **still count actual received bytes**. Never buffer the entire body into RAM before checking size: by then, memory exhaustion has already happened.

### 5.2. Backpressure and Slow-Drip Requests

A client trickling a few bytes per second can tie up connections and upload slots indefinitely. Enforce timeouts, idle timeouts, minimum throughput where suitable, active connection limits, and **backpressure** from storage/workers. Never leave thousands of temporary files open for incomplete connections.

### 5.3. Headers Are Not Proof of Completion

Client-declared `Content-Length`, `filename`, and checksums must all be reconciled against actual bytes. If a request disconnects mid-transfer, never mark the file `READY` or create a representation claiming a complete blob.

## 6. Multipart Uploads Must Validate Both Overall Structure and Individual Parts

An endpoint receiving a file alongside form fields typically uses `multipart/form-data`. A request has a boundary and multiple parts, each with its own headers.

**Illustrative** example:

```http
POST /v1/verification-documents HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: multipart/form-data; boundary=UploadBoundary42

--UploadBoundary42
Content-Disposition: form-data; name="documentType"

IDENTITY_PROOF
--UploadBoundary42
Content-Disposition: form-data; name="caseId"

case_42
--UploadBoundary42
Content-Disposition: form-data; name="file"; filename="identity.pdf"
Content-Type: application/pdf

<binary PDF bytes>
--UploadBoundary42--
```

This example omits MIME CRLF details, and `<binary PDF bytes>` is not a real PDF file. In production, use an RFC 7578-compliant multipart library and let client tools/browsers generate the boundary automatically.

### 6.1. Conditions to Enforce

- The request header must declare the exact `boundary` matching the body.
- Required fields such as `file`, `caseId`, and `documentType` must appear the contracted number of times.
- Bound **part count, header size, text-field size, file size, and total body size**.
- If a field allows only one value, **two parts sharing the same name with different values** must follow an explicit policy: reject rather than letting parsers pick first or last inconsistently.
- Never assume clients send parts in a fixed order; if a streaming parser requires ordering constraints, document or redesign them.
- Never trust a part's `Content-Type` header as proof of real format.
- Never use client-supplied `filename` directly as a filesystem write path.
- Never let undeclared parts bypass limits or get saved to default storage.

### 6.2. Clients Should Not Manually Set Multipart Headers Without a Boundary

With browser `FormData`, normally let the runtime set the header:

```js
const form = new FormData();
form.append("documentType", "IDENTITY_PROOF");
form.append("caseId", "case_42");
form.append("file", selectedFile);

await fetch("/v1/verification-documents", {
  method: "POST",
  body: form
  // Do not manually set Content-Type: multipart/form-data without boundary.
});
```

This illustrates request construction; add authentication/session/CSRF handling per environment. Request `Content-Type` must match the actual encoding produced by the runtime.

### 6.3. Multipart Is Not Multi-Request Chunked Upload

A **multipart body** is a single HTTP request carrying multiple parts. A **resumable/chunked upload protocol** uses multiple requests against an upload session. Do not conflate them; they have distinct limits, recovery models, and state machines.

## 7. Filenames Are Untrusted Metadata

Clients can supply arbitrary `filename` strings, including:

```text
../../config.json
..\..\appsettings.json
C:\Users\somebody\secret.txt
identity.pdf.exe
report<script>.html
..%2F..%2Fprivate.dat
ảnh-gốc.png
```

Never use `filename` directly as a storage path:

```text
UNSAFE:
storageRoot + "/" + clientFilename
```

If the backend decodes, normalizes paths, or transfers across OSes inconsistently, such strings can trigger **path traversal**, object overwrites, unintended deletions, or access outside the intended directory.

### 7.1. Generate Dedicated Storage Keys

A safer design:

```text
attachmentId = server-issued ID
storageKey = "quarantine/" + tenantInternalKey + "/" + attachmentId + "/blob"
originalFilename = validated/bounded metadata
```

- Files are stored under **server-generated keys**, independent of the original filename.
- `originalFilename` is used only for display or suggested download names after safe sanitization.
- Never grant arbitrary write access to client-chosen paths, buckets, or keys.
- Never let uploads overwrite source code, templates, configuration, static assets, or other users' data.
- On filesystems, prevent symlink traversal, enforce canonical path checks, restrict permissions, and use atomic file creation.
- On object storage, restrict prefixes/buckets, IAM policies, and read/write/delete principals.

### 7.2. Handling Unicode and Safe Suggested Names

Vietnamese accented filenames are valid data for many use cases. Still, enforce length limits, strip control characters and path separators, and guard against OS-reserved filenames. Store the sanitized original name as metadata rather than forcing users to rename non-ASCII files.

On download, encode response `Content-Disposition` using a compliant encoder rather than concatenating raw strings into headers. Download filenames must never contain CRLF characters that inject extra headers.

## 8. MIME, Extensions, and Magic Bytes Are Three Distinct Signals

Suppose an API accepts only PDF, JPEG, and PNG. A request can declare:

```text
filename="identity.pdf"
Content-Type: application/pdf
```

while the body actually contains HTML or malformed bytes. Both the extension and part `Content-Type` are **client-supplied** and insufficient to prove format.

| Signal | Example | Value | Limitations |
|---|---|---|---|
| **Extension** | `.pdf` | Helpful for UI and expectations | Trivially renamed, can use double extensions |
| **Declared MIME** | `application/pdf` | Client's stated intent | Easily spoofed |
| **File signature / magic bytes** | Format-specific leading bytes | Filters out many obvious fakes | Does not prove full structural validity or cleanliness |
| **Bounded parser** | Parse PDF/PNG via updated library | Understands real structure and metadata | Parsers can have bugs; needs sandboxing and limits |
| **Malware scan / CDR** | Content scanning, reconstruction | Reduces known malicious content risks | Cannot guarantee detection of every novel payload |
| **Business validation** | Page count, resolution, required fields | Verifies usability for the business flow | Does not replace technical security checks |

### 8.1. Allowlist Over Blocklist

If business logic needs only PDF, JPEG, and PNG, **allow only those three formats**. Blocklisting `.exe`/`.bat` fails against obscure extensions, polyglots, content sniffing, or vulnerable parsers.

In particular, HTML and SVG can carry active content (scripts, external links, referenced resources) and require different policies than bitmap images. Never allow `image/*` broadly and treat SVG the same as PNG.

### 8.2. A Valid Signature Alone Is Insufficient

A file can begin with PDF magic bytes followed by malformed content; a ZIP can hold scripts or malicious entries; some files are crafted to be valid under multiple formats (*polyglots*).

Therefore combine **signatures, parsers, complexity bounds, scanning, and usage policies** rather than treating "first 5 bytes match" as safe.

### 8.3. Download `Content-Type` Must Reflect the Verified Format

After inspection, stored metadata may include:

```json
{
  "attachmentId": "att_501",
  "declaredContentType": "application/pdf",
  "validatedContentType": "application/pdf",
  "sizeBytes": 829440,
  "status": "READY"
}
```

This is an example schema. If declared and validated types differ, the API must explicitly reject or handle conversion according to a documented rule; **never silently label HTML as PDF or serve untrusted active formats from the application's origin**.

## 9. Format-Specific Inspection and Decoding Limits

### 9.1. PDF

PDFs can contain complex structures, JavaScript, embedded actions, file attachments, or parser-exploit payloads. You should:

- Parse with updated libraries/workers bounded by CPU, RAM, and execution time.
- Consider disabling or stripping scripts, external links, or active content per use case.
- Bound page count, object size, nesting depth, and decoding expansion.
- Scan and/or apply **Content Disarm and Reconstruction (CDR)** when appropriate: rebuild an allowed PDF from sanitized content.
- Distinguish the **quarantined original file** from the **published processed file**; the two copies can have different hashes.
- Reject unreadable or unsupported encrypted files per contract rather than assuming they are safe.

### 9.2. JPEG / PNG and Images

Images can have small file sizes yet declare enormous pixel dimensions, forcing decoders to allocate gigabytes of RAM. Bound **width, height, total pixels, frame count, and decode duration**. Consider re-encoding through a safe pipeline to strip unnecessary metadata and trailing payloads.

Images may carry EXIF GPS/device data. Unless required by business rules, consider stripping metadata upon publication to reduce privacy leakage while retaining originals under retention policy if legally or audit-required.

### 9.3. ZIP and Archive Formats

If ZIPs are permitted, account for **decompression bombs**: a few kilobytes compressed can expand to gigabytes. Bound:

- Total uncompressed bytes, per-entry size, and entry count.
- Nesting depth (archives inside archives).
- Path depth, special characters, symlinks/hardlinks, and entries escaping directories.
- Abnormal compression ratios, CPU time, memory, and disk usage.
- Extraction must run in an isolated sandbox unable to write outside staging.

**A 10 MiB limit on the uploaded ZIP never substitutes for post-decompression byte limits.**

### 9.4. CSV, Office, SVG, and HTML

- **CSV:** when exported/downloaded and opened in spreadsheets, user-supplied cell values may be evaluated as formulas; defend against *formula injection* per target format.
- **Office/PDF with macros/active content:** enforce explicit accept/strip policies beyond MIME checks.
- **SVG/HTML:** can execute scripts or fetch external references; reject if unneeded. If required, sanitize and serve from an isolated origin, never treating them like bitmaps.
- **Files with external links:** converters/previewers may fetch embedded URLs, creating SSRF risks. Restrict outbound networking and sandbox appropriately.

**Note:** this list covers typical risks for defensive design, not exploitation instructions. Actual checks must match the formats your API allows.

## 10. Thorough Inspection Without Destroying Performance

A poor design buffers the whole file in RAM, parses it multiple times inside the synchronous request, writes storage, and immediately hands out a public URL. Under hundreds of parallel uploads, memory and latency surge.

A generally sound strategy:

1. **Reject early** at the gateway and admission control.
2. **Stream** bytes to private staging with bounded concurrent connections/streams.
3. Compute hashes and count bytes incrementally without holding the whole file in RAM.
4. Perform necessary structural checks within bounded resources.
5. Offload heavy scanning/transformations to workers backed by bounded queues.
6. Transition to `READY` only after all system policies confirm eligibility.
7. Clean up staging on failure/expiration; count pending and rejected bytes against quotas.

### Trade-Off Comparison

| Approach | Benefits | Risks to Address |
|---|---|---|
| Buffer entire file in RAM | Easy to code for tiny files | Memory spikes, OOM, DoS |
| Stream to staging | Better RAM bounds | Requires cleanup, quotas, state machine |
| Synchronous scan in request | Client gets immediate result if fast | Timeouts, worker saturation, slow requests |
| Asynchronous scan | Isolates heavy work, independent scaling | Requires state tracking, retries, TTLs, observability |
| Direct upload to object storage | Offloads bandwidth from app servers | Presigned URLs/metadata must be constrained; object re-verified |

Not every upload must be asynchronous. Very small files in tightly controlled systems may be inspected synchronously, provided the **contract specifies exactly when a file is accepted and usable**.

## 11. Quarantine Storage: Private to Everyone Externally by Default

An easily verifiable security model separates two storage states:

```text
Quarantine (private, untrusted)
    ├── complete received bytes
    ├── inspection metadata
    ├── status PENDING_SCAN / SCANNING / REJECTED
    └── no public download URL

Published (private, policy-gated access only)
    ├── verified approved object
    ├── status READY
    ├── fixed owner/tenant and version
    └── downloaded via API or controlled signed URL
```

Quarantine may be a dedicated bucket, a separate prefix with distinct IAM permissions, or separate storage depending on the threat model. **Separating prefixes inside one bucket is insufficient by itself** if IAM policies still allow all apps to read all objects.

### Rules to Verify

- Upload writers may write only into server-controlled staging.
- Scanners may read staging and write scan results within narrow scope.
- Download services have no code path serving files not in `READY` state.
- Clients cannot pick object keys or buckets via arbitrary parameters.
- Storage read/delete permissions are scoped per workload rather than sharing one admin credential across services.
- Metadata records bind `tenantId`, `ownerResourceId`, and `storageKey` set from trusted backend context.
- Publication ensures metadata–object consistency so metadata never says `READY` while bytes are missing or mismatched.

### Never Store Uploads Under the Web Root or Executable Directories

If uploads land in a directory served automatically as static assets by a web server, a URL might expose the file **before API authorization runs**. If the runtime treats that directory as executable scripts, the danger is even greater. Separate file storage from code/config and serve strictly through a controlled access layer.

## 12. Processing States Must Be Distinct from HTTP Statuses

An attachment resource may follow a state machine:

```mermaid
stateDiagram-v2
    [*] --> UPLOADING
    UPLOADING --> RECEIVED: All bytes received, hash valid
    UPLOADING --> ABORTED: Expired or disconnected
    RECEIVED --> SCANNING: Worker starts
    SCANNING --> READY: Passes all checks
    SCANNING --> REJECTED: Malicious/invalid detected
    SCANNING --> ERROR: Transient processing failure
    ERROR --> SCANNING: Controlled retry
    ERROR --> REJECTED: Retries/TTL exhausted per policy
    READY --> DELETED: Retention expired / valid delete
    REJECTED --> DELETED: Cleanup
    ABORTED --> DELETED: Cleanup
```

These states are **illustrative application enums**, not standard HTTP statuses.

### 12.1. `201 Created` Case

If attachment resource `att_501` was created and its bytes stored while scanning is pending:

```http
HTTP/1.1 201 Created
Location: /v1/attachments/att_501
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "att_501",
  "status": "PENDING_SCAN",
  "fileName": "identity.pdf",
  "sizeBytes": 829440,
  "downloadAvailable": false
}
```

`201` **confirms only that the attachment resource was created**, not that the file is safe. The contract must state that the resource is unusable until `READY`.

### 12.2. `202 Accepted` Case

If the API accepted a **file-processing request** without completing the full promised work:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op_901"
}
```

Using `Location` as a polling URL on `202` is a **published application convention**, not mandatory HTTP semantics for all 202 responses. Clients must poll `GET` status per contract rather than assuming the output/file is ready.

### 12.3. Do Not Serve Files Before `READY`

If `GET /v1/attachments/att_501/content` arrives before scanning finishes, the server must respond predictably—for instance `409 Conflict` with error code `FILE_NOT_READY` and status-tracking guidance, or another contracted response. **Never serve unscanned bytes** just because the file already exists on disk.

## 13. Scanners, CDR, and Handling Inspection Failures

Antivirus engines catch many known malicious signatures, yet cannot guarantee every file is benign. CDR strips active content by reconstructing files, though support varies by format and reconstruction can drop certain details.

### Policies Should Distinguish

- **CLEAN / APPROVED:** content passed all mandated checks and is eligible for publication per use case.
- **REJECTED:** failed policy, disallowed format, or dangerous content detected.
- **UNKNOWN / ERROR:** scanner timed out, signature database unavailable, worker crashed, or file unparseable.
- **PENDING:** queued or currently processing.

Never treat `UNKNOWN/ERROR` as `CLEAN` to boost upload success rates. For sensitive data, **fail closed**: keep files in quarantine without publishing when safety evidence is lacking.

### Workers Must Run Sandboxed

- Least system privilege; capped CPU, RAM, disk, and execution time.
- No write access to code/config, secrets, or other tenants' storage.
- Restricted outbound networking to prevent external-link SSRF during previews or OCR.
- Updated parsers/libraries with error monitoring.
- Never execute embedded executables or macros.
- Separate scanner logs and operational privileges from public APIs where possible.

A passing scan at T1 does not allow **overwriting the same object key** while keeping `READY`. Use immutable/versioned objects or force any byte change back into inspection.

## 14. TOCTOU: Inspecting One File and Publishing Another

A subtle bug is **Time-of-Check to Time-of-Use (TOCTOU)**:

1. Upload API stores object at `uploads/att_501`.
2. Scanner inspects content A and marks it `READY`.
3. Later, a client or another service overwrites the same key with content B.
4. Download API serves B even though B was never scanned.

Prevent this by binding the **inspection decision to an immutable byte version**:

- Assign object versions/generations or immutable locks per policy.
- Store cryptographic checksums (e.g., SHA-256) of inspected bytes in published metadata.
- Never grant upload clients overwrite access on published objects.
- Publish conditionally or copy from the inspected object to a read-only destination key.
- Serve downloads strictly by approved version/object reference.
- If transforming images/PDFs, track hashes separately for the **original file** and the **published derivative**.

Object storage `ETag` values are not always SHA-256 hashes of content; behavior depends on multipart uploads, encryption, and providers. Never assume comparing ETags provides cryptographic content integrity.

## 15. Direct Uploads to Object Storage via Signed URLs

To offload bandwidth from application servers, APIs can issue time-limited signed URLs for uploading straight into private staging:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Upload API
    participant S as Private Object Storage
    participant W as Scan Worker
    C->>A: Request upload creation, metadata, expected size
    A->>A: Authenticate/check quota, issue uploadId and staging key
    A-->>C: Time-limited signed URL + signed method/headers/constraints
    C->>S: PUT/POST bytes matching signed conditions
    S-->>C: Byte receipt result
    C->>A: Request completion of uploadId
    A->>S: HEAD/read/verify object/version/bytes/hash
    A->>W: Scan finalized private object
    W-->>A: Result APPROVED or REJECTED
    A-->>C: Attachment READY or corresponding error/status
```

### 15.1. Necessary Constraints

- URL binds strictly to a **server-issued storage key**, never a client-chosen bucket or key.
- Short expiration aligned with use case and policy limits.
- Method (`PUT`/`POST`), headers, and conditions bound within provider capabilities.
- Enforce size constraints in provider/policy **where the signing mechanism supports it**, and **re-verify actual size** server-side after upload.
- Check aggregate limits, tenant quotas, and session caps both when issuing URLs and before publishing.
- Keep staging buckets/prefixes private, blocking anonymous listing and reading.
- On completion, never trust `client says uploaded`; verify the object, version, and contents server-side.
- Signed URLs act as **capabilities**; never log them in full, send them externally, or embed them in analytics.
- On expiration or cancellation, handle lingering objects and run cleanup.

**Common pitfall:** A presigned `PUT` URL does not universally enforce exact byte caps by itself. Size enforcement depends on the provider, protocol, and signing policy; the server must still verify and refuse to publish oversized files.

### 15.2. Do Not Issue Download URLs Before Scanning

Upload URLs and download URLs serve different purposes. A staging write URL allowing `PUT` must never grant `GET` access to that staging object. Files become readable through appropriate access paths **only after passing inspection policies**.

## 16. Resumable Uploads, Chunks, and Per-Part Limits

Large files may need multi-request uploads so individual parts can retry. An example protocol:

```text
POST /v1/upload-sessions
PUT  /v1/upload-sessions/{id}/parts/{number}
GET  /v1/upload-sessions/{id}
POST /v1/upload-sessions/{id}/completions
```

This is an **illustrative application protocol**, not a universal standard imposed on all APIs. Contracts must specify:

- Expected total size, part size bounds, and maximum part count.
- Part index/order/ID, checksums, and duplicate-part handling.
- Session owner (user/tenant), TTL, and staging quota.
- How the server reports persisted parts if responses are lost.
- Completion criteria: all parts present, ordered, hash-verified, within total limits.
- Scanner inspects the **assembled complete file** or reconstructed version, not just one chunk.
- Concurrent `complete` calls must never yield two published attachments.
- Invalid/expired staging parts must be cleaned up.

### 16.1. Do Not Bound Only Individual Chunk Sizes

If each chunk is capped at 5 MiB yet a client creates one million chunks, total size can reach terabytes. Enforce **cumulative bytes + part count + quota + TTL** at an authoritative source, even for direct storage uploads.

### 16.2. When the Completion Response Is Lost

Suppose a client sends `complete`, the backend assembles the file and creates `att_501`, and the HTTP response drops. The client must not assume completion failed and open a brand-new session. Provide **idempotency by uploadId/business intent**, `GET` session/result lookup, and retained outcomes over the contracted window.

## 17. Data Integrity and Checksums Are Not Security Inspection

Checksums/digests verify **whether received bytes match expected bytes**. For example, the client computes SHA-256 and the server recomputes it after upload; mismatches fail integrity checks.

APIs may use `Content-Digest` (RFC 9530) or session metadata checksums depending on request style and ecosystem. What matters is clearly defining **algorithm, encoding, byte scope, and verification timing**.

| Mechanism | Solves | Does Not Solve |
|---|---|---|
| TLS | Confidentiality/integrity over a connection | Malicious file contents sent by the client |
| SHA-256 / content digest | Detects altered bytes within checked scope | Malicious file whose hash still matches |
| File signature / parser | Checks whether format structure appears valid | Cannot guarantee all malicious payloads are caught |
| Malware scan | Reduces risk of known dangerous content | Does not prove absolute safety |
| Authorization | Caller has rights on the target object | Whether file content is safe to run/display |
| Quarantine / ACL | Blocks access to unapproved files | Does not itself prevent post-scan tampering |

Client-supplied checksums are not **sender digital signatures**. If non-repudiation or origin authenticity is required by business rules, use proper cryptographic signatures and trust models rather than bare hashes.

## 18. Resource-Level Authorization for Uploads and Downloads

A request with a valid access token can still target a case outside the caller's permissions. For example:

```http
POST /v1/cases/case_42/attachments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: multipart/form-data; boundary=...
```

The server must verify the caller **is permitted to add documents to `case_42`** and that the case belongs to the right tenant; never treat the path ID as proof of permission.

Once ready:

```http
GET /v1/attachments/att_501/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

The download API must verify permissions on **the attachment itself**, its parent case relationship, and current policy—not merely whether `att_501` exists.

### 18.1. Every Access Path Must Enforce Policy

- Upload, content replacement, and cancellation.
- `GET` metadata, `GET` bytes, `HEAD`, and byte-`Range` requests.
- Thumbnails, previews, OCR text, and conversion outputs.
- Exports/batches and operation status endpoints.
- Signed URLs, CDNs/caches, and direct storage access.
- Worker tasks or internal services reading files.

Derived artifacts like thumbnails can still contain PII. Never lock down only the original file while leaving previews public.

### 18.2. Do Not Substitute Hard-to-Guess File IDs for Authorization

Random UUIDs/ULIDs hinder guessing, yet URLs leaked in logs or browser history reveal IDs to others. Enforce **BOLA protection** and avoid leaking metadata via error messages, caches, or indexes.

### 18.3. CORS and CSRF Are Separate Concerns

CORS controls browser JavaScript's ability to read responses cross-origin; **it does not replace API authorization**. If uploads authenticate via automatically sent cookies, evaluate **CSRF** defenses appropriately. Allowing an origin in CORS or requiring multipart does not automatically eliminate CSRF in all cases.

## 19. Secure Storage: Permissions, Encryption, Versioning, and Deletion

### 19.1. Private-by-Default

- Buckets/volumes are private by default.
- Public object listing is disabled.
- Separate IAM privileges for upload writers, scanners, and download readers.
- Apply encryption at rest / KMS per policy; only authorized workloads can decrypt.
- Constrain cross-region replication and PII residency per business/compliance requirements.
- Never store secrets, access keys, or long-lived presigned URLs in unprotected metadata.

### 19.2. Protecting Against Overwrites

An object key marked `READY` should be immutable or versioned per policy. To support file replacement, upload a **new version through the full scanning pipeline**, then atomically switch the pointer after approval. Never carry an old `READY` status over to new bytes.

### 19.3. Cleaning Up Orphaned Files and Expired Sessions

If an upload drops after 7 MiB, the server needs expiration cleanup for staging—including direct storage uploads. Avoid unbounded retention of:

- Incomplete multipart chunks.
- Rejected quarantine objects.
- Half-generated thumbnails/previews.
- Expired historical versions beyond retention.
- Obsolete signed URLs and operation statuses.

Cleanup must respect legal-hold, audit, and active deletion policies. Deleting metadata before deleting blobs creates unmanaged data leaks.

### 19.4. Backups and Recovery

Backups also hold sensitive or potentially dangerous bytes and require encryption, access control, and retention policies. During recovery, never promote unapproved staging objects merely because they appear in a backup. Restore the state machine and approval metadata consistently.

## 20. Serving Files After Upload: Avoiding Untrusted Content Execution

Even a scanned file needs safe serving headers. Public reports/images require a different strategy than private identity documents.

Example private PDF download:

```http
GET /v1/attachments/att_501/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="identity.pdf"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
ETag: "att_501-version_3"

<binary PDF bytes>
```

Note: this example uses placeholders, not a real PDF. `Content-Type` must reflect the verified format of the **published artifact**, never raw client-declared MIME.

### 20.1. `Content-Disposition`

`attachment` instructs browsers to download rather than render inline. `filename` is only a **suggested name** and must safely sanitize special characters. For internationalized filenames, responses can use `filename*` per RFC 6266/8187, distinct from `filename*` semantics in multipart requests under RFC 7578.

### 20.2. Never Serve Active Content from the Application Origin

HTML, SVG, or active-content files can execute inside browsers under the origin holding application cookies/sessions. When supporting such formats is genuinely necessary, consider a separate cookieless sandbox domain/origin, strict CSP, and appropriate `Content-Disposition`/`nosniff`. Never rely on `nosniff` alone to neutralize all active content execution.

### 20.3. Caching and Signed URLs

For sensitive documents, `Cache-Control: private, no-store` is often suitable. If issuing time-limited signed URLs via CDN/storage, protect signing keys, TTLs, and cache keys; never create a shared cache serving the same content to another user after permissions change.

## 21. HTTP Status and Error Contracts for Upload Rejections

HTTP statuses help clients distinguish **syntax errors, policy errors, quota limits, and processing failures**. Choose statuses consistently and document them in the contract.

| Status | Illustrative Scenario | Appropriate Behavior |
|---|---|---|
| `201 Created` | Attachment resource created | Return `Location` of attachment and scan status if not yet `READY` |
| `202 Accepted` | Processing request accepted but incomplete | Provide tracking mechanism; never claim file is clean |
| `400 Bad Request` | Bad multipart boundary, missing required field per syntax policy | Fix request; do not blindly retry |
| `401 Unauthorized` | Missing/invalid credentials | Handle authentication with appropriate challenge |
| `403 Forbidden` | Lacks permission to upload into case/tenant | Do not retry to bypass permissions |
| `404 Not Found` | Target resource missing or concealed | Avoid leaking existence of other tenants' resources |
| `409 Conflict` | Session already completed, object not `READY`, or disallowed state | Follow error code and business conditions |
| `412 Precondition Failed` | `If-Match`/`If-None-Match` failed | Refresh version and reconcile |
| `413 Content Too Large` | Body/file exceeds limit | Reduce file size or use supported flow |
| `415 Unsupported Media Type` | Media type rejected | Choose an allowed format |
| `422 Unprocessable Content` | Parsed successfully but content/schema violates policy | Fix file/metadata |
| `429 Too Many Requests` | Rate/byte/concurrency quota exceeded per policy | Back off and honor `Retry-After` if present |
| `503 Service Unavailable` | Scanner/storage temporarily unavailable | Bounded retry or poll created resource status |

`413` may be detected mid-stream or immediately from headers. When detected mid-stream, connections may reset before the client reads a neat JSON error body; **never promise every upload rejection delivers complete JSON**.

### Problem Details for Size Errors

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/upload-too-large",
  "title": "Uploaded content exceeds the limit",
  "status": 413,
  "detail": "The primary file must not exceed 10 MiB.",
  "maxFileBytes": 10485760,
  "maxRequestBytes": 12582912
}
```

`maxFileBytes` and `maxRequestBytes` are **API-defined extension members**, not required fields of RFC 9457.

### Malware Detected After Acceptance

Never issue `201` or `202` and expect to retroactively change that HTTP status when an async scanner flags a file later. For async scanning, **record the outcome in the attachment/operation state**, such as `REJECTED` with a safely disclosable reason. Never expose scanner signatures, engine internals, or details that help evade detection.

## 22. Retries, Timeouts, and Upload Idempotency

Suppose the Upload API saves a file and creates attachment `att_501`, but the `201` response is lost. The client sees only a timeout.

**A timeout does not prove the upload failed.** If the client sends a new `POST` with a new identifier, it may create a duplicate attachment, waste storage, and attach two identical files to the business case.

A reliable contract requires:

1. Client generates an `Idempotency-Key` before the first request and keeps it identical for the same upload intent.
2. Server scopes keys to client/tenant/operation and metadata/content rules, guarding against races on concurrent same-key requests.
3. Within the contracted window, same-key retries produce no duplicate effects and can replay the prior attachment/operation result per contract.
4. Same key with materially different payload is rejected with an appropriate conflict error.
5. Provide an upload/session lookup endpoint or `clientRequestId` query so clients can recover the ID after a lost response.
6. When outcome remains indeterminate, clients reconcile rather than issuing fresh intents blindly.
7. Set TTLs on keys, sessions, and staging; clean up incomplete files without deleting committed outcomes prematurely.

`Idempotency-Key` in this example is an **application mechanism when published by the server**, not an automatic feature of every `POST`. Because multipart/direct uploads can be large, the server needs a clear fingerprint/checksum and payload-matching rule rather than buffering full bytes in RAM.

### Separating Identical Hashes from Identical Intent

Two different users can upload byte-identical files for **two distinct cases**. Using SHA-256 alone as a global deduplication key can mix owners, leak file existence, or delete permissions mistakenly. Hashes verify integrity or controlled deduplication; idempotency must bind **intent, target object, and permission scope**.

## 23. OpenAPI: Describing Contracts and Complementing Security Policies

An abbreviated **OpenAPI 3.1** spec for the upload endpoint:

```yaml
openapi: 3.1.0
info:
  title: Document Upload API
  version: 1.0.0
paths:
  /v1/verification-documents:
    post:
      summary: Ingest verification document into quarantine
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              required: [caseId, documentType, file]
              properties:
                caseId:
                  type: string
                  minLength: 1
                documentType:
                  type: string
                  enum: [IDENTITY_PROOF, ADDRESS_PROOF]
                file:
                  type: string
                  format: binary
            encoding:
              file:
                contentType: application/pdf, image/jpeg, image/png
      responses:
        "201":
          description: Attachment created; may still be awaiting scan
          headers:
            Location:
              description: Attachment resource URI
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [PENDING_SCAN, SCANNING, READY, REJECTED]
        "400":
          description: Invalid multipart or metadata
        "401":
          description: Missing or invalid authentication
        "403":
          description: Unauthorized for case
        "413":
          description: Size limit exceeded
        "415":
          description: Unsupported content type
        "422":
          description: Content parsed but violates policy
        "429":
          description: Upload quota exceeded
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Notes:

- `format: binary` in OpenAPI denotes binary file bytes in multipart; it does not replace actual validation.
- `encoding.file.contentType` documents permitted media types; the server must still inspect bytes and enforce policies.
- **The 10 MiB file limit, 12 MiB request limit, part limits, quotas, scanning, and storage rules** must be documented additionally in the API contract and enforced at gateway/server/storage.
- If the API uses `202`/operations, document those responses and status schemas explicitly instead of assuming every upload returns `201`.
- `requestBody.required` differs from `schema.required`: the body must be present, and every listed part must also appear.
- OpenAPI documents security schemes, yet **does not replace object-level authorization** on `caseId` or tenant.

## 24. Observing Abuse and Incident Response

An upload API needs logs/metrics capable of spotting:

- Spikes in upload counts or received bytes within a tenant.
- Unusual increases in `413`, `415`, `422`, and `429` rates.
- High volumes of incomplete or ultra-slow requests holding connections open.
- Growing quarantine counts, cleanup backlogs, or staging near capacity.
- Long scanner queues, timeouts, or engine/signature update failures.
- Abnormal `REJECTED` ratios by file type or integration source.
- Many signed URLs issued without completion, or unexpected access spikes.
- Cross-tenant access denials or probing of other attachment IDs.
- Discrepancies between declared bytes, actual received bytes, hashes, and object metadata.
- Failed `PENDING_SCAN` → `READY` transitions or orphaned objects after crashes.

### Safe Logging

Sample log record:

```json
{
  "requestId": "req_901",
  "tenantId": "tenant_9",
  "uploadId": "up_71",
  "attachmentId": "att_501",
  "declaredType": "application/pdf",
  "validatedType": "application/pdf",
  "sizeBytes": 829440,
  "decision": "QUARANTINED",
  "reasonCode": "PENDING_SCAN",
  "durationMs": 128
}
```

This is an illustrative log schema. Never log **raw file bytes, tokens, private keys, full signed URLs, personal data, or sensitive filenames** unless genuinely required and protected. Consider pseudonymizing tenant IDs or restricting log access per policy.

### Responding to Discovered Vulnerabilities

If a parser exploit or unsafe published batch is discovered:

1. Temporarily restrict the risky file type or upload path where feasible.
2. Isolate affected objects and revoke public/signed download links appropriately.
3. Reconcile byte versions/hashes to identify which files passed the old scanner.
4. Patch parsers/scan policies and re-scan affected files.
5. Audit access logs and rotate compromised keys/tokens if needed.
6. Notify stakeholders per incident-response and data-protection obligations.

Never manually flip `READY` status without inspection evidence; every publish/unpublish decision should leave an audit trail.

## 25. End-to-End Security Test Matrix

Tests must traverse **public endpoints and real infrastructure**, not call controller methods directly. A single test sending "a small PDF and expecting 201" is insufficient.

| Scenario | Outcome to Verify |
|---|---|
| Valid PDF below limits | Accepted, staged, scanned, `READY`, and downloadable with proper permissions. |
| Body exceeds 12 MiB with small declared `Content-Length` | Actual byte limit enforced; no OOM or unbounded writes. |
| Missing `Content-Length` | Server still enforces real byte limits and timeouts. |
| 10 MiB file + metadata exceeding total request limit | Rejected at total request cap, not only per-file cap. |
| Files/parts exceeding allowed count | Limits enforced; extra parts never saved. |
| Missing or ambiguously duplicated `file` part | Consistent error returned rather than parser arbitrarily picking first/last. |
| Malformed multipart boundary | No `READY` attachment created; partial data cleaned up. |
| `filename=../../config.json` | Nothing written outside staging or overwritten. |
| Filename with Unicode/CRLF | No header injection, path unbroken, safe download name suggested. |
| `.pdf` extension with HTML bytes | Rejected by content-inspecting allowlist. |
| Part `Content-Type: image/png` with non-PNG bytes | Client MIME distrusted; never published. |
| Valid magic bytes with corrupted structure | Parser/validator handles safely; never casually marked clean. |
| ZIP bomb / extreme pixel-dimension image | Post-decode byte, CPU, RAM, and disk bounds hold; worker stays healthy. |
| File triggers scanner timeout | Held as `UNKNOWN`/`ERROR`/quarantined; never fails open. |
| Object overwritten after approval | Unscanned bytes never served; version/hash binding enforced. |
| Concurrent uploads with identical filename | No collision/overwrite; server-generated storage keys used. |
| 1,000 concurrent small uploads | Concurrency/rate/byte quotas hold; service remains controlled. |
| Ultra-slow byte-by-byte trickle request | Timeout/idle guards terminate without starving slots. |
| Expired direct-upload signed URL | Write rejected outside conditions; partial objects cleaned up. |
| Signed URL targeted outside issued key | Denied; client cannot choose arbitrary buckets/keys. |
| Resumable upload session with 1,000 chunks | Cumulative bytes, part count, and quotas bounded. |
| Lost response after server commit | Same-key retry creates no second attachment. |
| Two concurrent session completion requests | Only one business outcome committed. |
| Tenant A user downloads Tenant B attachment | Denied, even with exact ID or metadata URL. |
| Unscanned preview/thumbnail | No public staging access path exists. |
| HTML/SVG uploaded masquerading as image | Rejected or sandboxed per policy; no same-origin XSS. |
| Private file fetched through CDN / shared cache | Zero cross-user/tenant data leakage. |
| Deleted / expired attachment | Blobs, previews, and backups/retention handled per policy. |
| Scanner service outage | Upload status reflects pending/error state, never auto-promoted to `READY`. |
| Gateway and backend have mismatched limits | Behavior stays consistent; clients get predictable errors. |

### 25.1. Testing Multipart Requests with curl

```bash
curl -i --max-time 60 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Idempotency-Key: demo-upload-intent-001' \
  -F 'caseId=case_42' \
  -F 'documentType=IDENTITY_PROOF' \
  -F 'file=@./identity.pdf;type=application/pdf' \
  'https://api.example.test/v1/verification-documents'
```

`-F` instructs curl to build the multipart body and boundary. Never manually set `Content-Type: multipart/form-data` without a boundary. `example.test` is a reserved example domain; use non-sensitive test files and valid test credentials. **This command does not test malicious content handling**; test dangerous payloads separately in an isolated environment under approved procedures.

### 25.2. Checking Status and Download Permissions

```bash
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token>' \
  'https://api.example.test/v1/attachments/att_501'

curl -I --max-time 10 \
  -H 'Authorization: Bearer <test_token>' \
  'https://api.example.test/v1/attachments/att_501/content'
```

Verify `status`, `Content-Type`, `Content-Disposition`, and cache policy, remembering that **a successful `HEAD` does not replace testing `GET` bytes and authorization**. In cross-tenant tests, use genuinely distinct test users/tenants and verify both downloads and previews are blocked.

## 26. Case Study: Customer Document Intake Portal

A company builds a case-verification API:

```text
POST /v1/cases/{caseId}/attachments
GET  /v1/attachments/{attachmentId}
GET  /v1/attachments/{attachmentId}/content
```

Requirements:

- Accept only PDF/JPEG/PNG up to **10 MiB/file**, max request **12 MiB**.
- Users may upload/download documents only for their own or assigned `caseId`.
- Files stay in private staging until inspection finishes; scanning sometimes takes 30 seconds.
- PDFs may contain embedded content; the system generates separate preview images.
- One team wants to use `filename` as the object key for "easier debugging."
- The gateway enforces 12 MiB, yet the Upload API checks only `Content-Length`; staging has no quota.
- Presigned PUT URLs are issued for object storage, and the backend trusts the client's "upload complete" message without verifying the object.
- When the server creates an attachment and the response drops, the mobile app retries `POST` with a new key.
- A staff member wants to enable public-read on the staging bucket for quick previews.
- Compliance requires deleting documents upon retention expiry, yet old thumbnails have no cleanup mechanism.

**Questions:**

1. List at least **six risks** in the current design, grouped by size, content, storage, access, and reliability.
2. Design **multi-layer limits**: per-file, total request, part count, concurrent uploads, tenant quotas, and post-decode bounds.
3. Why are `Content-Length` and `Content-Type: application/pdf` insufficient to verify a file?
4. Propose how to generate `storageKey`, store filenames, and protect paths and owner/tenant binding.
5. Design a state machine preventing publication while `PENDING_SCAN` or `UNKNOWN`.
6. How do you prevent TOCTOU if an object could be overwritten after scanning?
7. In the presigned URL flow, why must the server `HEAD`/validate the object rather than trusting the client?
8. If a request created an attachment before the response dropped, what must client and server do to avoid duplicates?
9. For previews and downloads, how must permissions, headers, and caching be enforced?
10. List at least **eight contract tests** verifying defenses and error handling.

### Solution Hints

- **(1)** Risks include OOM/stalled requests, spoofed MIME, parser exploits/ZIP bombs, path traversal/overwrites, public staging, cross-tenant downloads, TOCTOU, post-timeout duplicates, unbounded storage quotas, and orphaned previews.
- **(2)** Limit 10 MiB/file and 12 MiB body, plus part/text/filename bounds, per-tenant byte budgets, concurrency/rate caps, timeouts, and post-decode CPU/RAM limits.
- **(3)** `Content-Length` can be missing or spoofed; `Content-Type` is client-declared. Stream-count bytes, verify signatures/structure, and scan by type.
- **(4)** Server issues attachment ID and private keys independent of filenames; sanitized original names stay metadata; owner/tenant come from verified context.
- **(5)** `UPLOADING → RECEIVED → SCANNING → READY/REJECTED`, keeping scanner errors in quarantine; only `READY` is downloadable.
- **(6)** Immutable/versioned objects, hashes bound to scanned bytes, conditional publication, no overwrites on `READY` keys.
- **(7)** Clients are not authoritative over storage. Server must verify object presence, byte count, checksum/version, permissions, and policy.
- **(8)** Client preserves idempotency key; server deduplicates and provides lookup/reconciliation endpoints when responses drop.
- **(9)** Authorize on the attachment, tenant, case, and policy; protect previews identically; use safe `Content-Disposition`, verified `Content-Type`, and `no-store` for PII.
- **(10)** Test oversized files without `Content-Length`, spoofed MIME, duplicate multipart fields, traversal filenames, scanner timeouts, post-scan overwrites, public access denial, cross-tenant denial, lost responses, and cleanup.

**Extended Exercise:** Draft a contract containing OpenAPI `201`/`202`/`413`/`415`/`422` responses, a state-machine table, and a permission matrix for the three workloads `upload-api`, `scanner`, and `download-api` over `quarantine` and `published` zones. Explain why `application/pdf` in the schema alone does not make a file safe.

## 27. Pre-Release Checklist for Upload Endpoints

- [ ] Built a threat model covering DoS, parsers, active content, storage, tenancy, and privacy.
- [ ] Enforced limits on **file size, body size, part count, field size, timeouts, concurrency, and quotas** at appropriate layers.
- [ ] Backend **counts actual received bytes** rather than trusting `Content-Length`.
- [ ] Allowed file types via an **allowlist** matching the use case rather than blocklisting dangerous extensions.
- [ ] Verified declared MIME, file signatures, parsers, and content risks without treating magic bytes as a safety guarantee.
- [ ] Complex formats have **post-decode byte, pixel, CPU, RAM, and depth** limits.
- [ ] `filename` is treated as untrusted metadata; storage keys are server-generated without path traversal.
- [ ] Files land in **private quarantine**, never public or executable before `READY`.
- [ ] Scanners/CDR run sandboxed with timeouts and fail-closed policies; `ERROR`/`UNKNOWN` are never published.
- [ ] Scan decisions bind to **immutable object versions/hashes**, preventing TOCTOU.
- [ ] Presigned URLs constrain method, key, TTL, and conditions where supported; server re-verifies bytes.
- [ ] Resumable/chunked sessions enforce cumulative quotas, TTLs, checksums, cleanup, and idempotent completion.
- [ ] Explicit state and HTTP contract: `201`/`202` distinct from `READY`, consistent `413`/`415`/`422`/`429` errors.
- [ ] Post-timeout retries create no duplicate files; idempotency and lookup endpoints are tested.
- [ ] All read paths—previews, downloads, `HEAD`, exports, and caches—enforce resource/tenant authorization.
- [ ] Downloads return verified MIME, safe `Content-Disposition`, and appropriate cache headers; active content is not served arbitrarily on the app origin.
- [ ] Logs/metrics omit raw bytes, tokens, signed URLs, and unnecessary PII.
- [ ] Lifecycle cleanup handles staging, rejected files, previews, versions, and backups per retention.
- [ ] End-to-end tests span gateway to storage/scanner and verify state after every failure mode.

## 28. Remember

**Secure upload is a controlled verification and publication pipeline, not a simple byte-write call.** Size limits must apply to actual received bytes, part counts, timeouts, concurrency, quotas, and decoding cost. File types must be evaluated using multiple signals—declared MIME, extension, signatures, parsers, and content scanning—instead of trusting a `.pdf` filename.

Storage must be **private-by-default** with server-generated keys, holding files in **quarantine** until `READY`. Scanners can fail; whenever safety evidence is incomplete, withhold publication. Approved files must remain bound to exact byte versions to prevent TOCTOU, and downloaders must be authorized per tenant/resource. For direct uploads, resumable sessions, retries, and timeouts, APIs need idempotency, inspectable state, and cleanup. These rules are core to the **HTTP integration contract and operational policy** because they protect data, users, and system availability alike.

**References:** [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) (threats, validation, storage, and scanning); [OWASP API Security Top 10](https://owasp.org/API-Security/) (object authorization, resource consumption); [RFC 7578 — multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578) (multipart/filename syntax); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (statuses, headers, representations); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 6266 — HTTP Content-Disposition](https://www.rfc-editor.org/rfc/rfc6266) (download filenames); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) (integrity); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (errors); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (request/response schema documentation).
