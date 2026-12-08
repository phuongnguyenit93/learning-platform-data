# Upload Size and Part Count Limits

## 1. Why Do Upload APIs Need Multi-Dimensional Limits?

File upload is an ingress flow for external data and typically consumes significantly more resources than a normal JSON request. A multipart request can contain large files, many small files, many text fields, per-part headers, and boundaries. If an API only checks individual file sizes, an attacker can still send thousands of tiny parts, very long fields, or many concurrent requests to exhaust CPU, memory, disk, and connections.

Common mistakes:

- Setting limits only in the controller after the framework has already parsed and spooled temporary files to disk.
- Limiting only individual file sizes without limiting total request size.
- Not limiting the number of files or total number of parts.
- Allowing too many text fields or fields with very long values.
- Trusting `Content-Length` and missing streaming/chunked requests without a declared length.
- Allowing larger bodies at the gateway than the application limit, or vice versa.
- Having the multipart parser hold too much data in memory or the temporary directory.
- Concurrent uploads filling up the disk even when each individual request stays under the limit.
- Retries or resumable uploads creating many sessions and chunks that are never reclaimed.
- Small compressed files expanding into huge amounts of data upon decompression.

Within the scope of **SECURITY_API_SECURITY**, upload limits are part of validation and resource-consumption control. An API must enforce limits across multiple dimensions: entire request, individual file, part count, individual field, header size, data reception duration, concurrency, and per-principal/tenant quota.

After this lesson, learners will be able to:

1. Distinguish total request size from per-file size and multipart part count.
2. Design limits for file parts, text fields, part headers, and boundaries.
3. Enforce byte limits when requests are transmitted via streaming.
4. Configure limits at the gateway, HTTP server, multipart parser, and application layers.
5. Control memory, temporary disk, concurrency, and tenant quotas.
6. Design chunked/resumable uploads with total limits.
7. Test oversized uploads, excessive part counts, and slow uploads.

## 2. What Does a Multipart Request Contain?

A multipart request typically uses the `multipart/form-data` media type. The body is split into parts; each part has its own headers, a blank line, and content. The boundary is declared in `Content-Type` so the parser can identify boundaries between parts.

Example:

```http
POST /v1/documents HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=----upload-boundary
Content-Length: 348

------upload-boundary
Content-Disposition: form-data; name="title"

Quarterly report
------upload-boundary
Content-Disposition: form-data; name="attachment"; filename="report.pdf"
Content-Type: application/pdf

<file bytes>
------upload-boundary--
```

The request above has two parts: one text field named `title` and one file part named `attachment`. Therefore, when counting parts, both text fields and files must be included, not just the file count.

### 2.1. Components That Require Limits

| Component | Meaning | Risk If Unlimited |
|---|---|---|
| Request body | Total bytes of the multipart request | Consumes bandwidth, memory, disk, and time |
| File part | Content of each file | Large files exhaust disk or overload processing |
| Part count | Total number of file parts and form fields | Parser/CPU exhausts resources due to too many parts |
| Field count | Number of text fields | Creates excessive objects and validation work |
| Field value | Content of each field | Large values cause memory/DB/log amplification |
| Part header | Headers within each part | Parser must process overly long headers or many fields |
| Boundary | Part delimiter | Abnormal values cause parser overhead or errors |
| Concurrent uploads | Number of upload requests processed simultaneously | Exhausts connections, memory, and temporary storage |
| Upload duration | Time taken to send the body | Holds sockets, workers, and upload slots too long |

### 2.2. Multipart Size Does Not Equal the Sum of File Sizes

The total request body includes:

- The contents of all files.
- The values of text fields.
- Boundaries and separating CRLFs.
- Part headers such as `Content-Disposition` and `Content-Type`.
- HTTP request framing bytes.

Therefore, the total request limit must be larger than the allowed total file size by enough margin for multipart overhead. However, do not set the overhead excessively wide or use a huge single request limit just to avoid client errors.

For example, an endpoint accepts at most two files, 10 MiB each, along with several small metadata fields. The request limit might be set around 22 MiB to leave room for overhead and metadata. Actual values must be measured against the contract and parser.

## 3. Defining Per-Endpoint Upload Policies

Each upload endpoint should have an explicit policy rather than relying on a single system-wide threshold.

A policy should define:

- Maximum total request body size.
- Maximum size per file.
- Maximum number of files.
- Maximum total number of multipart parts.
- Maximum number of text fields.
- Maximum size per text field.
- Maximum aggregate text field size.
- Maximum number and total size of part headers.
- Maximum boundary length if the parser allows configuring it.
- Request reception timeout and processing time limit.
- Concurrent upload limits per service, principal, and tenant.
- Storage quota per user/tenant.
- Rules for empty files, duplicate files, and incomplete uploads.

Examples:

| Endpoint | Max Files | File Size | Request Size | Part Count |
|---|---:|---:|---:|---:|
| Avatar | 1 | 5 MiB | 6 MiB | 3 |
| Attachments | 5 | 10 MiB/file | 52 MiB | 12 |
| CSV import | 1 | 25 MiB | 26 MiB | 4 |
| Bulk document upload | 20 | 20 MiB/file | 405 MiB | 30 |

These are illustrative values, not safe defaults for every application. Choose limits based on data types, user journeys, infrastructure capacity, and SLAs.

### 3.1. Separating File Count and Part Count

A request can contain one file alongside thousands of text fields. If only the file count is limited, the parser still has to process thousands of parts.

Conversely, if part count is set too low without a separate file count limit, an endpoint could accept more large files than intended if the policy is misconfigured.

You should enforce all of:

- Max files.
- Max total parts.
- Max text fields.
- Max file size per part.
- Max aggregate file bytes.
- Max aggregate text bytes.

### 3.2. Aggregate and Individual Rules Must Be Consistent

Suppose an endpoint allows 5 files, up to 10 MiB each; the theoretical maximum total file bytes is 50 MiB. If the request limit is only 20 MiB, the contract cannot practically satisfy 5 maximum-sized files simultaneously.

Calculate the relationship between limits and document the contract clearly. If you want the aggregate file bytes limit to be lower than the sum of per-file maximums, publish it explicitly as a separate limit.

### 3.3. Use Consistent Units

Distinguish clearly:

- 1 MB = 1,000,000 bytes.
- 1 MiB = 1,048,576 bytes.

Many libraries interpret `MB` as decimal or use custom suffixes. Standardize units across API documentation, gateway configs, application configs, quotas, and error responses. Do not let the gateway treat `10 MB` differently from how the application treats `10 MiB` unknowingly.

## 4. Limiting Total Request Body Size

The total request limit is the first line of defense to block requests whose body exceeds the contract. It must be enforced before the application parses multipart data and allocates resources per part.

### 4.1. Enforcing Limits at Ingress/Gateway

A gateway or reverse proxy can reject oversized requests before forwarding them to the application. This reduces server load and protects downstream parsers.

Verify:

- Does the request body limit apply to every upload route?
- Does the limit include multipart boundaries and headers?
- Does the proxy buffer the entire request to disk?
- When the limit is exceeded, what status code does the proxy return?
- Is any partial body forwarded for a rejected request?
- Are limits consistent across gateways/regions?

Do not rely on a single global limit if endpoints have different requirements. Large upload routes need dedicated policies and quotas.

### 4.2. Enforcing Limits at HTTP Server and Application

The gateway can be bypassed via private routes or direct service access. Therefore, the HTTP server and application must also enforce body limits. These layers must have compatible values so one tier does not expose a wider entry point.

If the gateway allows 100 MiB while the application allows only 20 MiB, a client can upload 100 MiB to the gateway before the backend rejects it, wasting bandwidth and buffers. If the gateway allows only 10 MiB while the API contract is 20 MiB, valid requests will be rejected prematurely.

### 4.3. Requests Without `Content-Length`

Not every request has a reliable or known `Content-Length`. HTTP/1.1 can use chunked transfer coding; HTTP/2 and HTTP/3 use their own framing and bodies can be streamed.

Do not use `Content-Length` as the sole enforcement mechanism. An actual byte counter must stop reading as soon as total body bytes exceed the limit. For multipart parsers, configure the parser/container and gateway to enforce limits during reception, before the full body is stored.

### 4.4. Do Not Buffer the Entire Body Before Checking

An anti-pattern is reading the entire request into a byte array and then checking its length. By the time the check runs, memory has already been consumed.

Use a bounded parser or bounded streaming. When the threshold is exceeded, stop reading according to server semantics, clean up temporary resources, and return an appropriate error.

## 5. Limiting Individual File Sizes

Per-file size limits prevent a single part from consuming excessive storage or processing cost.

Define:

- Maximum size per file.
- Whether empty files are allowed.
- Minimum size if required by business logic.
- File size calculated from actual received bytes.
- Behavior when the limit is exceeded mid-stream.
- Whether temporary files on failed uploads are deleted immediately.

### 5.1. Do Not Rely Only on Metadata

Filename, `Content-Type`, and client-provided file size do not prove the actual size. A browser may display a file size before upload, but the server must count the bytes received.

If the parser has already created a `MultipartFile`, its `size` value can be used for business validation, but that check usually runs after the container has already parsed and spooled the content. Therefore, it does not replace parser-level size limits.

### 5.2. Individual File Limit vs. Aggregate File Bytes

A request may contain multiple files each under the per-file limit whose combined size is still too large. An aggregate file bytes limit is needed alongside the request limit.

Example:

- Maximum 5 files.
- Up to 10 MiB per file.
- Maximum aggregate bytes across all files: 30 MiB.
- Maximum total request size: 32 MiB.

With this configuration, five 10 MiB files cannot be accepted together because the aggregate limit is 30 MiB. The contract must state this clearly.

### 5.3. Interrupted File Uploads

If a client disconnects while a file is being written, the server must clean up temporary files and release quota reservations. There must be a mechanism to reclaim expired temporary files after crashes or process restarts.

Do not retain partial files indefinitely. If resume is required, manage upload sessions and chunks with a state machine that has explicit expiry.

## 6. Limiting Part Count and Field Count

Part count is an independent limit from byte size. A small request can contain tens of thousands of empty or tiny parts that still create many objects, parser invocations, and validation work.

### 6.1. Limiting Total Part Count

Set a max total parts limit per request. This total includes:

- File parts.
- Text fields.
- Parts with duplicate names.
- Empty parts if accepted by the parser.

Do not count only file parts. If the API supports nested multipart, limit nesting depth or reject nested multipart if there is no use case.

### 6.2. Limiting Text Fields

Text fields can carry metadata such as `title`, `description`, `category`, or JSON metadata. Set:

- Max field count.
- Max bytes per field.
- Max aggregate field bytes.
- Max field name length.
- Per-endpoint allowlist of field names.
- Rules for duplicate fields.

If an endpoint only needs `title` and `category`, do not accept thousands of arbitrary fields. Do not automatically bind all fields into objects or dynamic maps without limits.

### 6.3. Duplicate Fields and Ambiguity

Multipart requests can contain multiple parts with the same name. For instance, `tenantId` appears twice with different values. Frameworks may return the first value, the last value, or a list depending on the API.

For sensitive fields or authorization controls, ambiguous duplicates must not be allowed. Preferably derive tenant/principal from the authenticated context; if the contract requires the field, validate that there is exactly one value and verify it against authorized permissions.

### 6.4. Limiting Part Headers

Each part can contain `Content-Disposition`, `filename`, `Content-Type`, and additional headers. Limit:

- Number of part headers.
- Total bytes of part headers.
- Field name length.
- Filename length.
- `Content-Type` and parameter lengths.
- Control characters and malformed syntax.

The parser/container must enforce these limits before instantiating part objects. Do not rely on the controller to detect overly long headers after the parser has already processed them.

## 7. Boundary and Multipart Parser Limits

The boundary is sent in `Content-Type` and appears in the body to separate parts. The parser must locate boundaries in the stream and handle CRLFs, final delimiters, and malformed inputs properly.

Enforce limits on:

- Presence and valid syntax of the boundary parameter.
- Boundary length within parser limits.
- Ensuring `Content-Type` does not contain conflicting boundaries.
- Valid opening and closing delimiters in the multipart body.
- Occurrence counts and total part counts within limits.
- Rejecting nested multipart or enforcing a depth limit.
- Ensuring the parser does not scan indefinitely on malformed bodies.

Do not hand-roll a multipart parser using regex or splitting the entire body as a string. Files can contain bytes matching the boundary; the parser must implement proper multipart grammar and streaming semantics.

### 7.1. Parser Limits Must Take Effect Before the Controller

In many frameworks, the multipart body is parsed by the servlet container or framework resolver before the controller is invoked. If the controller is what counts parts, the parser has already created part objects and possibly written temporary files.

Therefore, max part count, part header size, file size, and request size must be configured at the container/parser or supporting gateway layer. The controller only adds contract and business validation.

### 7.2. Disallow Arbitrary Nested Multipart

If the API does not need nested multipart, reject or disable support for it. If there is a valid use case, limit both nesting depth and total part count across the entire tree, not just per level.

## 8. Memory, Disk, and Temporary Storage

Multipart parsers can keep a portion of data in memory and spool the remainder to temporary disk. Thresholds, file counts, and concurrency directly impact resources.

### 8.1. Memory Threshold

Some parsers hold small parts in memory up to a threshold before spilling to disk. If the threshold is too high, many concurrent uploads can sharply spike heap usage.

For example, 100 concurrent requests with 10 parts each where the parser holds up to 1 MiB/part in memory can potentially reach gigabytes of memory if every part hits the threshold. This is only an estimate; actual implementations may buffer differently.

Set the threshold low enough and verify container behavior. Do not assume `file-size-threshold` means every byte below the threshold stays in heap without overhead.

### 8.2. Temporary Disk

Temporary files must be written to a dedicated area:

- Outside the web root.
- Never publicly served.
- Permissions restricted to only the required process.
- Protected by storage quotas and capacity monitoring.
- Cleaned up on success, failure, timeout, and process restart.
- Never using client-supplied filenames as paths.
- Appropriately encrypted or storage-controlled for sensitive data.

The temporary directory should reside on a bounded volume. If disk is shared with logs or databases, an upload storm can disrupt other workloads.

### 8.3. Disk Quota and Inodes

Do not monitor byte capacity alone. Millions of tiny temporary files can exhaust inodes or filesystem metadata before byte capacity runs out. Limiting part count, upload concurrency, and cleanup frequency helps mitigate this risk.

### 8.4. Cleanup on Error

When a request is rejected mid-flight:

- Abort the parser/stream if supported by the framework.
- Delete any temporary files created.
- Release quota/reservations.
- Close file descriptors.
- Prevent workers from continuing to scan partial files.
- Record a reason code without logging file contents.

Test cleanup across client disconnects, timeouts, process restarts, and parser exceptions.

## 9. Concurrency Limits and Per-Principal/Tenant Quotas

A user can send many concurrent requests where each request is individually under the limit. Total system resources can still be exhausted.

Apply layered quotas:

| Scope | Example Limits |
|---|---|
| Global service | Total active uploads and total bytes currently being received |
| Instance/pod | Concurrent parsers, temp disk, and file descriptors |
| Tenant | Total bytes/day, file count, and storage quota |
| User/principal | Concurrent uploads and request rate |
| API key/client | Integration quota and burst limit |
| Upload session | Chunk count, total size, expiry, and active sessions |
| Destination bucket | Storage quota and object count |

### 9.1. Pre-Upload Reservation

For large or resumable uploads, create an upload session before transferring bytes. The server authenticates the principal, checks quota, and reserves the expected capacity.

Reservations must:

- Be bound to a verified user/tenant.
- Have an expiry.
- Have a limit on the number of active sessions.
- Not allow arbitrarily increasing total size after creation.
- Be released on cancel, timeout, or completion.
- Be reconciled if a process crashes.

Do not trust a tenant ID declared in a form field. Derive the tenant from the authenticated principal and check permissions on the destination object.

### 9.2. Quotas Must Prevent Race Conditions

Two concurrent requests can both read available quota and both be accepted, pushing the total past the limit. Reservation and usage updates must be atomic or use appropriate locking/transactions.

Do not calculate quota only by summing files after upload completes if the system needs to protect capacity while receiving data.

### 9.3. Fairness and Noisy Tenants

One tenant can monopolize upload slots or temporary disk. Use per-tenant concurrency, rate limits, and storage quotas so one tenant cannot disrupt others.

If a tenant exceeds quota, return an actionable error and safe quota information. Do not disclose another tenant's usage.

## 10. Streaming and Byte Counting

Streaming processes data incrementally instead of holding the entire body in memory. However, streaming is safe only when every stage enforces byte limits and backpressure.

### 10.1. Counting Actual Bytes

While reading a stream, increment the counter by the actual bytes received. If the limit is exceeded, stop reading and abort the operation.

Pseudo-code:

```java
long copied = 0;
byte[] buffer = new byte[8192];

while (true) {
    int count = input.read(buffer);
    if (count == -1) {
        break;
    }

    copied += count;
    if (copied > maxBytes) {
        throw new UploadTooLargeException();
    }

    output.write(buffer, 0, count);
}
```

This is an example for a stream already cleanly separated by the multipart parser. For multipart requests, limit total request size at the parser/container and limit each file part while the parser writes the part. Do not use the loop above to manually parse a raw multipart body.

### 10.2. Backpressure

If downstream storage is slow, the upload reader must not buffer indefinitely. Use bounded buffers, async backpressure, or concurrency limits. When downstream cannot accept data, stop or pause reading as supported by the server.

### 10.3. Streaming Does Not Mean Zero Disk Usage

A framework may stream the request into a temporary file before the controller runs. You must know where data is buffered across the proxy, HTTP server, multipart parser, and application. Inspect the entire pipeline, not just controller APIs.

### 10.4. Count Bytes After Content Decoding If Applicable

If the system accepts compressed request bodies, limit both incoming compressed bytes and decompressed bytes. A small compressed payload can expand into a huge body. If not needed, reject unsupported `Content-Encoding` requests.

## 11. `Content-Length`, Chunked Transfer, and HTTP Protocols

`Content-Length` is useful for early rejection of oversized requests, but it cannot be the only control.

### 11.1. `Content-Length`

If `Content-Length` exceeds the request limit, the gateway/server can reject early. However, actual byte counting is still required because:

- The header may not exist in streaming requests.
- Requests may use different framing.
- Clients may disconnect mid-stream.
- Multi-hop paths may buffer differently.

The HTTP parser must handle framing according to specification. Do not hand-write `Content-Length` vs. `Transfer-Encoding` precedence logic in controllers.

### 11.2. Chunked Requests and HTTP/2/3

HTTP/1.1 can use `Transfer-Encoding: chunked`. HTTP/2 and HTTP/3 use their own framing and do not use HTTP/1.1 chunked transfer coding.

Body limits must be enforced based on the actual byte stream regardless of protocol version. Tests should cover all protocol versions supported in production and any proxy paths that translate protocols.

### 11.3. `Expect: 100-continue`

Clients may send `Expect: 100-continue` to check with the server before transmitting a large body. The server/proxy can evaluate preliminary conditions and reject early. This is a bandwidth optimization, not a replacement for body byte limits once data transmission begins.

## 12. Slow Uploads and Timeouts

Attackers do not need to send large files. A small request transmitted extremely slowly can tie up connections, upload slots, and state for a long time.

Limit:

- Header reception timeout.
- Time waiting for body start.
- Total body reception duration.
- Idle timeout between received byte chunks.
- Minimum data rate if supported by infrastructure.
- Per-part parser processing time.
- Storage write timeout.
- Total upload deadline.

Do not rely solely on a single very long timeout for the entire upload. When allowing large files, base the deadline on size and a reasonable minimum rate, while still keeping a hard upper bound.

### 12.1. Distinguish Idle Timeout from Total Deadline

Idle timeout prevents a client from holding an open connection without sending data. Total deadline prevents a client from trickling single bytes fast enough to reset the idle timer while holding the request open too long.

If the proxy, load balancer, and application have different timeouts, understand which layer closes the connection first and whether the application cleans up temporary resources.

### 12.2. Storage Write Timeouts

Slow storage can cause uploads to hold buffers and slots. Set deadlines for object/file writes, cap retries, and cancel streams when operations expire.

Do not endlessly retry writing a file from the beginning. For object storage multipart or resumable uploads, manage each part by upload ID and enforce lifecycle cleanup on abandoned sessions.

## 13. Spring Boot and Servlet Container Configuration

Spring Boot provides basic multipart configuration. Illustrative example:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 22MB
      file-size-threshold: 1MB
      location: /var/app/upload-tmp
```

Meaning:

- `max-file-size`: maximum size of a single file.
- `max-request-size`: maximum size of the entire multipart request.
- `file-size-threshold`: threshold the parser uses to decide buffering/spooling per implementation.
- `location`: temporary directory for multipart processing.

The values above are examples only. Choose thresholds and directories based on memory/disk budgets, container, and deployment. Ensure the directory exists, has appropriate permissions, is non-public, and resides on a quota-enforced volume.

### 13.1. Controller Validation Is an Additional Layer

Example:

```java
@PostMapping(
    path = "/v1/documents",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
public ResponseEntity<Void> upload(
        @RequestPart("files") List<MultipartFile> files
) {
    if (files.size() > 5) {
        throw new TooManyFilesException();
    }

    long totalBytes = 0;
    for (MultipartFile file : files) {
        if (file.getSize() > MAX_FILE_BYTES) {
            throw new UploadTooLargeException();
        }
        totalBytes += file.getSize();
    }

    if (totalBytes > MAX_TOTAL_FILE_BYTES) {
        throw new UploadTooLargeException();
    }

    documentService.store(files);
    return ResponseEntity.accepted().build();
}
```

This snippet demonstrates contract validation after the framework has already parsed the multipart request. It does not replace max part count, header size, request body, and per-file size limits at the parser/container/gateway. For requests with excessive parts, the controller might never be invoked or resources may already be exhausted before entering the method.

In production code, handle empty files, field names, duplicate parts, tenant-based authorization, cleanup, and storage failures. Avoid loading files into byte arrays with `getBytes()` if files can be large.

### 13.2. Container-Specific Part Count Limits

Not every Servlet container or framework version shares a single standard property to limit total multipart part count. Check documentation for the exact container version in use and configure corresponding parser limits, such as max part count and part header size if supported by the container.

Do not assume `max-file-size` also limits part count. If the container lacks appropriate limits, use a gateway/parser that supports them or design an upload protocol with explicit bounds.

### 13.3. Gateway and Container Limits Must Align

Example:

| Layer | Illustrative Limit |
|---|---:|
| API gateway request body | 22 MiB |
| Servlet multipart max request | 22 MiB |
| Per-file parser limit | 10 MiB |
| Part count | 12 |
| Controller max files | 5 |
| Aggregate file bytes | 20 MiB |
| Tenant concurrent uploads | 3 |

These limits must be synchronized with the API contract. The gateway may have different overhead/buffering than the parser; test empirically rather than comparing config numbers alone.

## 14. Direct Uploads to Object Storage

For large files, the system can issue an upload session or signed URL so the client sends bytes directly to object storage. This offloads the application data plane but does not eliminate security requirements.

Control:

- Only authorized principals/tenants may create upload sessions.
- Object keys are server-generated or bound to the tenant.
- Signed URLs have short TTLs and permissions scoped only to uploading one object/session.
- Content length/range or upload policy conditions are constrained if supported by the provider.
- Multipart object uploads enforce provider part count and part size limits.
- Total object size is verified after upload completion.
- Incomplete upload sessions are aborted/cleaned up after expiry.
- Clients cannot overwrite another tenant's objects.
- Unvalidated/unscanned files are never made public or used in business workflows.

### 14.1. Do Not Trust Client Upload Completion Claims

A client can report upload success even if parts are missing, the size is wrong, or the storage multipart upload is incomplete. The server must verify object metadata, size, checksum, or provider completion results before transitioning to `available`.

### 14.2. Quotas Must Count In-Progress Uploads

If quota only increments upon upload completion, a user can open many sessions and consume temporary storage beyond their limit. Reserve quota upon session creation and release it on abort/expiry. Run periodic reconciliation for abandoned sessions.

## 15. Resumable/Chunked Uploads

Chunked uploads split a file into multiple segments so transfers can resume across network interruptions. This introduces state and requires dedicated limits.

An upload session should track:

- A random, unguessable upload ID.
- Verified principal and tenant owner.
- Maximum total file size.
- Maximum and (if needed) minimum chunk size.
- Maximum total chunk count.
- Total bytes received so far.
- List of received chunk IDs/indices.
- Expiry and cleanup policy.
- Checksum or integrity validation.
- States: `created`, `uploading`, `completed`, `aborted`, `expired`.

### 15.1. Verify Total Bytes

Do not limit individual chunks only. Total bytes summed across all chunks must not exceed the declared total or the server-side maximum. Upon completion, verify chunk count, ordering or offsets, total bytes, and checksum per the protocol.

### 15.2. Prevent Duplicates and Chunk Overwrites

Chunk retries may resend the same index. Define clear semantics: idempotent replacement with matching checksum, or reject duplicates. Do not allow a client to overwrite an already confirmed chunk with different bytes without version/authorization checks.

### 15.3. Clean Up Expired Sessions

Abandoned upload sessions must expire automatically. Cleanup jobs must delete chunks and release quota reservations safely. Cleanup jobs must check owner/state so active sessions are never deleted by mistake.

## 16. Post-Upload Resource Limits

File size on the wire does not reflect the full post-upload processing cost.

Examples:

- A small ZIP file can decompress into tens of gigabytes.
- A PDF can contain vast page counts or complex objects.
- An image can have a small compressed size but enormous pixel dimensions.
- A CSV can contain millions of rows or one huge line.
- An Office document can contain many embedded objects.
- A media file can cause a decoder to consume excessive CPU and memory.

Enforce dedicated limits for scanning, parsing, preview generation, thumbnailing, OCR, and archive extraction. Consider processing asynchronously in worker pools with quotas, timeouts, and concurrency limits.

### 16.1. Archive Expansion

If archives are permitted, limit:

- Compressed input size.
- Total decompressed size.
- Entry count.
- Size per entry.
- Directory nesting depth.
- Expansion ratio.
- Extraction duration.
- Path traversal and symlink behavior.

Never extract archives directly into the web root or client-controlled paths.

### 16.2. Quarantine Before Processing

Newly uploaded files should enter a `pending`/`quarantine` state. Only after size, type, signature, malware scan, and policy checks pass should they transition to usable status. Never allow other users to download or process unverified files simply because the upload request succeeded.

## 17. HTTP Status and Error Contracts for Upload Limits

Responses should safely inform the client which limit caused a rejection.

| Scenario | Typical Status | Meaning |
|---|---|---|
| Total request body too large | `413 Content Too Large` | Request exceeded total limit |
| File part too large | `413 Content Too Large` | A single file exceeded per-file limit |
| Part count exceeded | `400 Bad Request` or `413` per contract/parser | Multipart violated part count limit |
| Invalid multipart syntax | `400 Bad Request` | Malformed boundary/part |
| Unsupported media type | `415 Unsupported Media Type` | Endpoint does not accept this format |
| Tenant/user exceeded quota | `413` or `429` per published semantics | Insufficient quota or rate exceeded |
| Too many concurrent uploads | `429 Too Many Requests` or `503` | Backpressure/capacity limit |
| Upload session expired | `410 Gone` or `404` per contract | Session is no longer valid |
| User lacks upload permission | `403 Forbidden` | Authorization failed |

Do not use `413` for every error if clients need to distinguish quota, concurrency, and malformed requests. Error codes in the body can be more specific than the HTTP status.

Example response:

```json
{
  "type": "about:blank",
  "title": "Content Too Large",
  "status": 413,
  "code": "FILE_SIZE_LIMIT_EXCEEDED",
  "detail": "A file exceeds the maximum allowed size.",
  "maxFileBytes": 10485760,
  "traceId": "req-7f31"
}
```

Never include temporary file paths, stack traces, internal storage buckets, or file contents in error responses.

## 18. Upload Logging and Monitoring

Monitor uploads to detect abuse and capacity issues, without logging file contents or credentials.

Useful metrics:

- Request bytes received.
- File count and total part count.
- Per-file size and aggregate file bytes.
- Rejected requests grouped by limit code.
- Upload duration and byte reception rate.
- Concurrent uploads by service/tenant.
- Temporary disk bytes and inode usage.
- Multipart parser errors and cleanup failures.
- Upload sessions active/expired/aborted.
- Quota reserved, consumed, and released.
- Incomplete object storage multipart uploads.
- Worker queue depth and processing duration.

### 18.1. Avoid High-Cardinality Metrics

Do not use raw user IDs, API keys, or tenant IDs as unbounded metric labels. Use aggregated metrics by endpoint, policy, status, and tier; use controlled logs to investigate specific principals.

### 18.2. Do Not Log File Contents or Secrets

Do not log raw multipart bodies, file bytes, `Authorization` headers, signed URLs, or credentials. You may log:

- Request ID.
- Verified principal/client ID.
- Tenant ID per policy.
- Endpoint and result code.
- Byte count and part count.
- Upload session ID.
- Non-sensitive storage object reference.
- Processing duration and cleanup outcome.

Filenames can also contain personal data or control characters. Redact/normalize them when logging and escape them when displaying.

## 19. Testing Upload Limits

Tests must cover valid requests as well as boundaries immediately below, exactly at, and above the thresholds.

### 19.1. Request and File Size

- Request smaller than the limit.
- Request exactly at the limit.
- Request exceeding the limit by one byte.
- Single file exactly at per-file maximum.
- Single file exceeding per-file maximum.
- Multiple files each valid individually, but aggregate exceeds limit.
- `Content-Length` exceeding limit rejected early.
- Streaming request without `Content-Length` still bounded.
- Client disconnecting mid-upload.
- Multipart overhead pushing total request past limit even when file bytes are within limit.

### 19.2. Part and Field Counts

- File count exactly at maximum and exceeding maximum.
- Total part count exactly at maximum and exceeding maximum.
- Many small text fields.
- Single text field exceeding byte limit.
- Aggregate text bytes exceeding limit.
- Duplicate sensitive fields.
- Empty parts.
- Very long filename/header.
- Part header count or bytes exceeding limit.
- Missing, malformed, or overly long boundary.
- Nested multipart when unsupported.

### 19.3. Resources and Concurrency

- Many concurrent uploads by the same user.
- Many users within the same tenant.
- Many tenants concurrently.
- Temporary disk nearly full.
- High inode usage.
- Slow or failing storage.
- Parser timeout.
- Slow upload trickling bytes.
- Cleanup after timeout, disconnect, and process restart.
- Quota reservation race across concurrent requests.

### 19.4. Chunked and Resumable Uploads

- Chunk at exact size and exceeding size.
- Total chunk bytes exceeding declared total.
- Too many chunks.
- Duplicate chunk with matching checksum.
- Duplicate chunk with different checksum.
- Expired session.
- Client resuming after disconnect.
- Two clients operating on the same upload ID.
- Abort and cleanup.
- Final object size/checksum mismatch.

### 19.5. End-to-End Pipeline Testing

Run tests across the gateway/reverse proxy, HTTP server, multipart parser, and application. Controller unit tests will not catch limits applied too late or proxies buffering oversized bodies.

Test browsers/clients, direct object storage uploads if applicable, and private/internal routes. Verify rejected requests leave behind no temporary files, quota reservations, or orphaned objects.

## 20. Common Design Pitfalls

1. **Limiting only file size.** Thousands of small parts still overload the parser.
2. **Limiting only request size.** One file can consume nearly the whole body, or part counts remain unbounded.
3. **Limiting only file count.** Text fields and part headers remain uncontrolled.
4. **Checking inside the controller.** The parser may already have written temp files before the controller executes.
5. **Trusting `Content-Length`.** Streaming/chunked bodies still require real byte counting.
6. **Buffering the whole body in memory.** Valid requests under high concurrency can cause OOM.
7. **Not limiting temporary disk.** Concurrent uploads exhaust volume space or inodes.
8. **Not cleaning up partial files.** Disconnects and parser exceptions leave orphaned files behind.
9. **No upload duration limits.** Slow uploads hold connections and workers.
10. **No per-tenant quotas.** One tenant can consume all capacity.
11. **Non-atomic quotas.** Concurrent requests overshoot allocated limits.
12. **Not limiting multipart headers/boundaries.** The parser must process abnormal metadata.
13. **Confusing `max-file-size` with `max-part-count`.** These are independent limits.
14. **Ignoring multipart overhead.** Clients send valid file bytes yet the request exceeds the total limit.
15. **Allowing unbounded resumable sessions.** Chunks and reservations remain abandoned.
16. **Trusting client completion notifications.** Object storage may not have all bytes yet.
17. **Not limiting decompression and post-upload processing.** Small files trigger massive processing costs.
18. **Mismatched gateway and application limits.** Causes hard-to-diagnose errors or wasted buffering.
19. **Testing only one browser or route.** Misses private paths and alternative upload clients.
20. **Logging raw multipart bodies.** Can expose sensitive data and credentials.

## 21. Design and Implementation Checklist

Before releasing an upload endpoint, verify:

- [ ] Request body maximum is enforced.
- [ ] Per-file maximum is enforced.
- [ ] Aggregate file bytes maximum is enforced.
- [ ] Max file count and max total part count are enforced.
- [ ] Max text field count, bytes per field, and aggregate field bytes are enforced.
- [ ] Part header count/size and filename length limits are enforced.
- [ ] Boundaries are parsed with a standard multipart parser with bounds.
- [ ] Gateway, HTTP server, and multipart parser have compatible limits.
- [ ] Requests without `Content-Length` are still bounded via byte counting.
- [ ] Bodies are never fully buffered into memory before checking.
- [ ] Memory thresholds, temporary directories, disk quotas, and inodes are managed.
- [ ] Partial files are cleaned up on error, timeout, or disconnect.
- [ ] Body reception timeout, idle timeout, and total upload deadline are enforced.
- [ ] Global, per-instance, per-user, and per-tenant concurrency/quotas exist.
- [ ] Quota reservation and usage updates have appropriate atomicity.
- [ ] Upload/resumable sessions enforce size, chunk count, expiry, and cleanup.
- [ ] Object storage uploads verify size/checksum upon finalization.
- [ ] Archive extraction and post-processing have dedicated resource limits.
- [ ] New files remain quarantined/pending until validation finishes.
- [ ] Error statuses/codes distinguish request too large, malformed, quota, and concurrency errors.
- [ ] Logs contain no file contents, raw credentials, or signed URLs.
- [ ] Metrics cover bytes, parts, duration, disk, concurrency, and cleanup.
- [ ] Tests cover boundary values, malformed multipart, slow uploads, and concurrent uploads.
- [ ] Tests run through the actual gateway, server, parser, and storage paths.

## 22. Conclusion

Safe upload limits must cover both size and counts. Total request size protects the whole body; per-file size protects individual files; part count, field count, and part header limits protect the multipart parser from requests with too many small structures or abnormal metadata. These limits must be enforced before the parser consumes memory or temporary disk.

A sound design combines gateway/server/parser limits, streaming byte counting, per-principal/tenant quotas and concurrency, timeouts, and cleanup. For direct object storage or resumable uploads, the server must still govern sessions, total bytes, chunk counts, expiry, and finalization checks. Post-upload files also require processing limits for extraction, scanning, and previewing.

Testing must span the full pipeline, including at-limit, over-limit, multi-part, slow upload, concurrent upload, and cleanup cases. When limits are clearly defined per endpoint and monitored in production, the API can accept files as required while keeping memory, disk, network, and processing costs under control.
