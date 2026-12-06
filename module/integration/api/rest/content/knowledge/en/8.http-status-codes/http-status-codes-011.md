# 413, 414, 416 for Size Limits and Data Ranges

## 1. Problem: Three Distinct Kinds of Limits in a REST API

Suppose a document management system offers three features:

1. **File upload:** a user submits a 50 MiB file, while the API accepts at most 20 MiB per file.
2. **Document lookup:** an application concatenates thousands of document IDs into a GET URL, causing the request target to exceed the gateway's limit.
3. **Resuming an interrupted download:** a downloader requests bytes starting at position 10,000, yet the current file is only 8,000 bytes long.

All three failures appear related to "size," yet occur in **three different parts of the HTTP message**. The right responses are classic candidates for **413 Content Too Large**, **414 URI Too Long**, and **416 Range Not Satisfiable**, respectively.

In the **INTEGRATION_API_REST** module, these codes matter when designing URIs, HTTP methods, data contracts, pagination, file transfers, caches/validators, error handling, and tests in Java/Spring or equivalent stacks. Picking the wrong code can trigger futile HTTP client retries, misleading user instructions, or corrupted downloads.

### Learning Outcomes

After this lesson, you will be able to:

- Accurately distinguish 413, 414, and 416 by **offending request component** and HTTP semantics.
- Know when to use **413** for oversized request content alongside multi-layer upload limits.
- Design URIs, query parameters, pagination, and search mechanisms to avoid **414**.
- Properly handle **Range**, **Content-Range**, **206 Partial Content**, **200 OK**, and **416** in partial downloads.
- Explain the role of **ETag/If-Range** when a file changes between resume attempts.
- Implement error responses, size limits, and HTTP tests in Java/Spring.
- Design error messages, client behavior, and monitoring to protect systems from oversized requests or abusive ranges.

## 2. Quick Map: Which Code Belongs to Which Problem?

| Code | HTTP Semantics Name | What Exceeded Limits or Failed | Example |
|---|---|---|---|
| **413** | **Content Too Large** (older common name: Payload Too Large) | **Request content** is larger than the server is willing or able to process | POST upload body of 50 MiB exceeding 20 MiB limit |
| **414** | **URI Too Long** | **Target URI** is longer than the server is willing to interpret | GET with thousands of IDs concatenated in query string |
| **416** | **Range Not Satisfiable** | **Requested byte range set** is unsatisfiable on the selected representation, or rejected due to excessive small/overlapping ranges | GET Range: bytes=10000- when file is 8000 bytes |

Logical decision flow:

~~~mermaid
flowchart TD
    R[Receive HTTP request] --> U{Target URI too long?}
    U -->|Yes| E414[414 URI Too Long]
    U -->|No| B{Request content too large?}
    B -->|Yes| E413[413 Content Too Large]
    B -->|No| G{GET has Range to process?}
    G -->|No| N[Process request normally]
    G -->|Yes| V{Range valid and satisfiable?}
    V -->|Yes| P206[206 Partial Content]
    V -->|No bytes available or Range rejected| E416[416 Range Not Satisfiable]
    V -->|Ignore Range per HTTP| P200[200 OK with full representation]
~~~

This flowchart is a **way to separate root causes**, not a mandate that servers evaluate checks in this exact order. Proxies may reject 414 or 413 before requests reach the app; servers may ignore Range and return 200 where HTTP allows. Invalid requests may also need codes like 400, 401, 403, 404, 415, 422, or 431 depending on actual cause.

## 3. Code 413 Content Too Large

### 3.1. Semantics and Usage Scenarios

Per **RFC 9110**, 413 indicates the server refuses to process a request because the **request content** is larger than the server is willing or able to process. **Content Too Large** replaces **Payload Too Large** in older specs/libraries; both refer to status code **413**.

Real-world scenarios:

- POST multipart upload exceeding per-file or total multipart request limits.
- PUT sending an oversized full resource representation.
- PATCH containing a massive update document, e.g., hundreds of thousands of operations.
- POST sending JSON, XML, CSV, or compressed request bodies the server cannot safely process under policy.
- Gateway/WAF rejecting requests exceeding content limits before forwarding to services.

Example:

~~~http
POST /documents HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 52428800
Authorization: Bearer <access-token>

... 50 MiB of data ...
~~~

When the endpoint limit is 20 MiB:

~~~http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/request-too-large",
  "title": "Content Too Large",
  "status": 413,
  "detail": "File exceeds the 20 MiB per-upload limit.",
  "limitBytes": 20971520
}
~~~

This example uses **Problem Details** (RFC 9457). The extension property **limitBytes** is a convention of this sample API, not a mandatory HTTP field. Only advertise limits clients can legitimately act on; omit server paths, stack traces, or sensitive internal config from messages.

### 3.2. Why Not Check Content-Length Alone?

**Content-Length**, when present, lets servers/gateways reject oversized requests early. However, not every request has a known upfront length; data can be streamed or framed differently across HTTP versions.

Therefore, servers must:

1. Reject early when reliable metadata shows the request exceeds limits.
2. **Count actual received bytes** as the body streams, aborting once the threshold is crossed.
3. Control **post-decompression/decoded size**, element counts, JSON nesting depth, and CPU/memory usage during parsing.
4. Clean up temporary data and release resources when rejecting mid-stream.

For instance, a tiny compressed file can decompress into massive data. A 20 MiB wire limit does not stop decompression from exhausting memory. APIs must distinguish **request byte limits** from **post-processing data quotas** and **compute resource limits**.

### 3.3. 413 May Include Retry-After

If the limit condition is **temporary**, the server **may** send **Retry-After** to advise when the client can retry—for instance, a temporary policy lowering upload capacity for a window:

~~~http
HTTP/1.1 413 Content Too Large
Retry-After: 120
Content-Type: application/problem+json

{"title":"Content Too Large","status":413,"detail":"Temporarily unable to accept content of this size."}
~~~

**Never add Retry-After on a fixed limit just to have the client resend the exact same request.** If a file is 50 MiB and the API supports at most 20 MiB, waiting two minutes will not shrink the file. Clients should report the limit, compress/split per contract, or use an appropriate upload workflow.

Servers may **close the connection** or reject before reading the entire body to save resources; thus clients might not receive JSON error bodies in every scenario. Test behavior across gateways, reverse proxies, servers, and HTTP libraries.

### 3.4. Distinguishing 413 from Easily Confused Codes

| Scenario | Usually Appropriate Code | Reason |
|---|---|---|
| Body or file exceeds accepted size limit | **413** | Request content size |
| Body has malformed JSON syntax | **400** | Invalid request structure |
| Unsupported media type | **415** | Unacceptable Content-Type |
| Syntactically valid data violating business rules | **422** or contract-specified code | Data semantics error, not content limit |
| Tenant exhausted plan **storage quota** | **403, 409, 422**, or contract/system-rule code | Business quota; do not automatically equate with oversized request body |
| Too many requests in a time window | **429** | Rate limit, not body size |
| Server out of disk space to complete request | **507 Insufficient Storage** in applicable contexts | Not a server-enforced body limit |
| Oversized Cookie or Authorization header | **431 Request Header Fields Too Large** when supported | Issue is in headers, not body |

File size and **user quota** can both cause rejections, yet return the code and error code matching the violated condition so clients know whether to shrink the file or upgrade their plan/permissions.

## 4. Designing Multi-Layer Upload Limits

### 4.1. Reject Early, Defend in Depth, Avoid Conflicting Limits

A request typically traverses multiple components:

~~~mermaid
flowchart LR
    C[Client] --> G[CDN / WAF / API Gateway]
    G --> P[Reverse Proxy]
    P --> A[Java / Spring API]
    A --> T[Temporary Storage / Parser]
    T --> S[Object Storage]
~~~

| Layer | What to Control | Risk If Omitted |
|---|---|---|
| CDN/WAF/Gateway | Body limit, upload timeout, request rate | Oversized requests consume bandwidth and connections |
| Reverse proxy | Buffering/streaming, body limit, timeouts | Gateway accepts while proxy rejects; inconsistent upload errors |
| Spring/Servlet | Multipart file size, total request size, validation | Huge files buffered into RAM or temp disk |
| Parser | Decompressed size, JSON depth, part counts | Small payloads trigger CPU/memory exhaustion |
| Application domain | Per-document-type limits, permissions, record counts, quotas | Stores data violating contract |
| Storage | Object size, virus scanning if applicable, temp file TTL | Invalid files or orphaned temp files |

If the gateway blocks at 10 MiB while OpenAPI claims the endpoint permits 20 MiB, clients can never reach the advertised contract. Test the **real network path** from the internet through proxies to the API; logical limits and total limits should align clearly.

### 4.2. Spring Boot Configuration for Multipart

Spring Boot Servlet-stack example:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 24MB
~~~

- **max-file-size:** limit for a single file.
- **max-request-size:** limit for the entire multipart request, covering multiple files and form parts.

The **MB** suffix follows Spring Boot's DataSize parsing; when communicating with clients, publish exact byte counts or clear units, e.g., 20 MiB = 20 × 1,048,576 = 20,971,520 bytes. These two properties **are not global limits for all JSON bodies** nor replacements for gateway or parser limits. With WebFlux or other servers, configuration mechanisms differ.

### 4.3. Returning Structured 413 from Spring MVC

In Spring Framework 6, **ProblemDetail** can be used:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

@RestControllerAdvice
class UploadErrorHandler {

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<ProblemDetail> handle(MaxUploadSizeExceededException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatusCode.valueOf(413),
            "The file or total request exceeds the allowed upload limit."
        );
        problem.setTitle("Content Too Large");
        return ResponseEntity.status(413).body(problem);
    }
}
~~~

This covers **multipart** errors reaching the MVC layer. Requests **rejected by WAF/proxy/container before reaching the Spring controller** never hit this handler; configure 413 responses and observability at those layers too. For raw stream or JSON uploads, apply dedicated limits as appropriate.

### 4.4. When Large Files Are a Valid Business Need

If users must upload videos or large data backups, raising body limits on every REST endpoint is not necessarily wise. An alternative design:

1. POST creates an **upload session** capturing auth, quota, content type, expected size, and expiration.
2. The API grants narrow-scoped permission to upload directly to object storage, or supports bounded chunks.
3. The client uploads parts via a system/storage-supported mechanism, with checksums and disconnect resume support.
4. The API verifies parts, actual byte count, permissions, scan status, and quota before finalizing the resource.
5. Failed/expired sessions are cleaned up; one upload session must not finalize or bill multiple times on retries.

**Multipart/chunked uploads** solve large file transfers, yet do not eliminate abuse controls, integrity checks, quotas, and authorization. Nor can you assume stitching multiple PATCH/PUT requests into one upload session is a built-in HTTP feature; each API must define its own contract.

## 5. Code 414 URI Too Long

### 5.1. What Is an Overly Long URI?

**414 URI Too Long** indicates the server refuses to service the request because the **target URI** is longer than the server is willing to interpret. Common scenarios:

- Client stuffs a huge list of IDs into a GET query string.
- System encodes a large JSON document into the URL instead of using request content when appropriate.
- Misconfigured redirects or rewrites keep appending parameters onto the URL.
- Client generates abnormal URLs due to bugs or deliberate overload attempts.

Example:

~~~http
GET /orders?ids=1001,1002,1003,...(tens of thousands of IDs)... HTTP/1.1
Host: api.example.test
~~~

Response:

~~~http
HTTP/1.1 414 URI Too Long
Content-Type: application/problem+json

{
  "title": "URI Too Long",
  "status": 414,
  "detail": "Query filter exceeded allowed URI length. Narrow your filter criteria."
}
~~~

**HTTP imposes no single universal URI length limit across all servers.** Practical limits depend on browsers, client libraries, proxies, gateways, web servers, HTTP versions, and byte/character counting. Therefore never state "URLs are always max 2,048 characters" as an HTTP rule. Measure the tightest limit along your real path and design reasonably sized URLs.

### 5.2. Designing REST APIs to Avoid 414

| Problem | Design Approach |
|---|---|
| GET list of thousands of IDs | Split into bounded batches or provide an appropriate batch operation |
| GET a very large set | Use **pagination/cursors** with reasonable page sizes instead of encoding every ID in URLs |
| Very complex filters | Simplify filters; if a large body is truly required, design **POST /searches** or **POST /reports** with a clear contract |
| URL carrying huge UI state | Pass only necessary filters/options or use a saved search ID |
| Redirect loop growing the URL | Fix redirect/rewrite logic rather than merely raising server limits |
| GET carrying sensitive data in query | Evaluate URI exposure in logs/history; design a safer mechanism |

Example creating a complex search report:

~~~http
POST /report-jobs HTTP/1.1
Content-Type: application/json

{
  "filters": {
    "regions": ["north", "central", "south"],
    "orderStatus": ["paid", "shipped"],
    "dateFrom": "2026-01-01",
    "dateTo": "2026-06-30"
  }
}
~~~

The server can create a report-job resource and return **201 Created** with Location, or accept async processing and return **202 Accepted** per contract. This is an **intentional API modeling change**, not blindly turning every GET into POST just to dodge 414. GET remains ideal for safe queries with short URLs, caching, and link sharing.

### 5.3. 414 Differs from 413 and 431

Moving big filters from the URI into a **request body** avoids 414, yet can hit **413** if the body exceeds limits. In addition:

- **414:** issue is the target URI, usually path and query.
- **431:** issue is the size of one or more **request header fields**, e.g., huge Cookie or Authorization headers.
- **413:** issue is **request content**, not headers or URI.

In HTTP/2 or HTTP/3, wire-level framing of the request target differs from HTTP/1.1; servers and gateways still enforce URI limits by policy. Actual emitted codes per layer may vary when hitting internal thresholds, requiring end-to-end verification.

## 6. Code 416 Range Not Satisfiable

### 6.1. What Is Range and Why Does 416 Happen?

When downloading a file or large resource representation, a client can request **a byte slice** using the **Range** header:

~~~http
GET /files/file-123 HTTP/1.1
Host: api.example.test
Range: bytes=0-99
~~~

If the resource is 1,000 bytes long and the server supports and accepts ranges, a typical response is:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-99/1000
Content-Length: 100

... first 100 bytes of file ...
~~~

Meaning of the numbers:

- **bytes**: the range unit is bytes.
- **0-99**: start and end byte offsets, **zero-based and inclusive at both ends**.
- **/1000**: total length of the selected representation being served is 1,000 bytes.
- **Content-Length: 100**: actual bytes transferred in this 206 response.

If the client requests:

~~~http
GET /files/file-123 HTTP/1.1
Range: bytes=1000-
~~~

With a total length of 1,000 bytes, the last valid index is **999**; from 1000 onward there are no bytes to serve. The server can respond:

~~~http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Type: application/problem+json

{
  "title": "Range Not Satisfiable",
  "status": 416,
  "detail": "Requested range falls outside the current representation length."
}
~~~

On **416**, **Content-Range: bytes */1000** reports the **complete length of the selected representation**, not the length of the Problem Details JSON in the response. When the length is known, the server **should** send this Content-Range so the client knows the current file size.

### 6.2. Determining Satisfiable Byte Ranges

Suppose the current representation is **1,000 bytes**, valid offsets 0 through 999:

| Range Request | Meaning / Length | Typical Response When Server Supports Range |
|---|---|---|
| **bytes=0-99** | First 100 bytes | 206, Content-Range: bytes 0-99/1000 |
| **bytes=900-** | Byte 900 to end | 206, bytes 900-999/1000 |
| **bytes=-100** | Last 100 bytes | 206, bytes 900-999/1000 |
| **bytes=0-2000** | Starts at 0 and goes past end | **206**, returns bytes 0-999; not automatically 416 |
| **bytes=-2000** | Up to last 2,000 bytes | **206**, returns all 1,000 bytes |
| **bytes=999-** | Only the final byte | 206, bytes 999-999/1000 |
| **bytes=1000-** | No byte starting at 1000 | **416** if server rejects unsatisfiable range |
| **bytes=1200-1400** | Entirely outside representation | **416** if no other range is satisfiable |

A common misconception: **an end offset past the resource size does not necessarily trigger 416**. As long as **start is valid**, the server can clamp end to the final byte. For a **0-byte** resource, no bytes exist to serve any meaningful byte range, so requests like **bytes=0-0** are unsatisfiable.

### 6.3. Special Details of Range

- **Range** is defined to modify **GET** semantics; servers must ignore Range on methods other than GET.
- When unsupported or deciding to ignore Range, servers can return **200 OK with the full representation** instead of 206/416.
- If a request asks for multiple valid ranges, the server can return **206** as **multipart/byteranges**, each part carrying its own Content-Range. Clients must parse part boundaries and order properly.
- Servers may reject range sets with too many tiny or abnormally overlapping ranges as an anti-abuse measure; **416** can be an appropriate response in that case.
- If Range uses an unrecognized unit or unsupported syntax, servers can ignore Range; **do not blindly return 416 for every syntactically odd Range**.

Header **Accept-Ranges: bytes** advertises byte-range support. **Accept-Ranges: none** signals lack of support, though omitting the header does not prove lack of support. Most importantly, clients must handle **200**, **206**, and **416**.

### 6.4. Byte Ranges Apply to the Selected Representation

Byte offsets refer to bytes of the **selected representation**. If a server applies content coding like gzip, byte ranges apply to the encoded representation rather than the raw uncompressed file bytes, depending on the selected representation. When building resumable downloads:

- Use consistent validators and content negotiation.
- Avoid stitching bytes from two different representations due to changing Content-Encoding, versions, or content transforms.
- Compute Content-Length, Content-Range, and ETag over the exact representation being transferred.

If a server implements ranges inaccurately or switches encoding mid-transfer, resumed files can corrupt even when every response is 2xx.

## 7. File Changes Mid-Resume: ETag and If-Range

A client downloads the first 400 bytes of file version **v1**, then disconnects. Meanwhile the file is replaced with **v2**. If the client resumes with **Range: bytes=400-** without checking version, it could stitch v1's first 400 bytes to v2's remainder.

### 7.1. If-Range Ensures Resuming the Right Version

Client saves the **strong ETag** from the initial response:

~~~http
HTTP/1.1 200 OK
ETag: "file-v1"
Accept-Ranges: bytes
Content-Length: 1000
~~~

When resuming, the client sends:

~~~http
GET /files/file-123 HTTP/1.1
Range: bytes=400-
If-Range: "file-v1"
~~~

- If the validator still matches and the Range is satisfiable, the server can return **206 Partial Content** from byte 400 to end.
- If the file changed to v2 and **If-Range mismatches**, the server **ignores Range** and returns **200 OK** with the full new representation. The client must discard the partial v1 download and restart with v2.
- If the validator matches yet the range is unsatisfiable, the server can return **416** with the corresponding Content-Range so the client checks the length.

**If-Range is not If-Match**: If-Match guards conditional updates, whereas If-Range says "send only a slice if it's still the version I have; otherwise send the whole thing." Clients must not use a **weak ETag** as an If-Range validator.

### 7.2. Safe Resume Download Workflow

~~~mermaid
flowchart TD
    S[Download file and store ETag] --> I[Interrupted after N bytes]
    I --> REQ[GET with Range bytes=N- and If-Range]
    REQ --> CODE{HTTP status?}
    CODE -->|206| VERIFY[Verify Content-Range, validator, byte count]
    VERIFY --> APPEND[Append next chunk to temp file]
    CODE -->|200| RESTART[Discard old partial file, download new representation]
    CODE -->|416| CHECK[Read Content-Range */length; inspect local file]
    CHECK --> RESYNC[Re-HEAD/GET or verify checksum then decide]
~~~

Never treat **416** automatically as "download complete." The local file could be complete, yet it could also hold an older version, wrong offsets, truncation, or corruption. Verify ETag, total length, checksums if available, and actual state before marking complete.

## 8. Boundaries of 416: Never Use for Ordinary Pagination Errors

REST APIs often support multiple ways to read "partial data." Distinguish:

| Mechanism | Example | Expected Outcome |
|---|---|---|
| HTTP Range for bytes of a representation | GET /files/x with Range: bytes=1000- | 206 if satisfiable; 416 if range rejected as unsatisfiable or abusive |
| Query parameter pagination | GET /orders?page=200&pageSize=20 | Usually 200 with empty list and metadata, or contract error; **do not arbitrarily emit 416** |
| Cursor pagination | GET /orders?cursor=abc | Expired/invalid cursor handled per API contract, usually appropriate client error |
| Filtered search | GET /orders?status=paid | 200 with matched results, including empty list |
| Chunk download via custom endpoint | GET /files/x/chunks/10 | Error code depends on resource contract; do not infer 416 if not using HTTP Range semantics |

**416 is bound to the Range header and HTTP range units**, not a generic code for "page does not exist" or "array index out of bounds" across APIs. If an API defines a custom range unit instead of bytes, define and advertise that mechanism consistently; never use `Content-Range: bytes` syntax when the unit is actually records or pages.

## 9. Implementing Partial Downloads in Java/Spring

The example below uses Spring MVC and **StreamingResponseBody** to show core steps of a download endpoint. It intentionally **supports only single byte ranges of form bytes=start-end or bytes=start-**; when clients send other forms such as suffix ranges, multi-ranges, or other units, the example **ignores Range and returns 200**. Production services can add suffix/multi-range support as needed.

### 9.1. Server Decision Flow

1. Authenticate client and authorize file read access.
2. Acquire an **immutable snapshot/version** of the representation, along with its length and strong ETag.
3. If no Range or If-Range mismatches, send **200** with the full representation.
4. If Range is supported, compute start and end; clamp end to the last valid byte.
5. If start is outside the representation, send **416** with `Content-Range: bytes */length`.
6. If valid bytes remain, send **206** with `Content-Range` and exact `Content-Length`.
7. Stream the byte slice from the **same file version**; never let a concurrent write replace the file mid-stream and mismatch the ETag.

### 9.2. Illustrative Controller Example

~~~java
import java.io.IOException;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
class FileDownloadController {
    private static final Pattern SINGLE_RANGE =
        Pattern.compile("^bytes=(\\d+)-(\\d*)$");

    private final FileStore fileStore;

    FileDownloadController(FileStore fileStore) {
        this.fileStore = fileStore;
    }

    @GetMapping("/files/{id}/content")
    ResponseEntity<StreamingResponseBody> download(
            @PathVariable String id,
            @RequestHeader(name = "Range", required = false) String rangeHeader,
            @RequestHeader(name = "If-Range", required = false) String ifRange
    ) throws IOException {
        // Must authenticate and authorize for current principal/tenant.
        // Snapshot holds immutable size, strong ETag, and versionId.
        FileSnapshot file = fileStore.openAuthorizedSnapshot(id);
        long total = file.size();
        String etag = file.strongEtag(); // Example: "\"file-v7\""

        if (rangeHeader == null
                || (ifRange != null && !ifRange.equals(etag))) {
            return full(file, total, etag);
        }

        Matcher matcher = SINGLE_RANGE.matcher(rangeHeader.trim());

        // Unsupported range: server ignores and sends full representation.
        if (!matcher.matches()) {
            return full(file, total, etag);
        }

        long start;
        long requestedEnd;
        try {
            start = Long.parseLong(matcher.group(1));
            requestedEnd = matcher.group(2).isEmpty()
                ? Long.MAX_VALUE
                : Long.parseLong(matcher.group(2));
        } catch (NumberFormatException invalidOrOverflowedRange) {
            return full(file, total, etag);
        }

        if (start >= total || requestedEnd < start) {
            return ResponseEntity.status(416)
                .header(HttpHeaders.CONTENT_RANGE, "bytes */" + total)
                .header(HttpHeaders.ACCEPT_RANGES, "bytes")
                .eTag(etag)
                .build();
        }

        long end = Math.min(requestedEnd, total - 1);
        long count = end - start + 1;

        StreamingResponseBody partial = output ->
            fileStore.copyRange(file, start, count, output);

        return ResponseEntity.status(206)
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .header(HttpHeaders.ACCEPT_RANGES, "bytes")
            .header(
                HttpHeaders.CONTENT_RANGE,
                "bytes " + start + "-" + end + "/" + total
            )
            .contentLength(count)
            .eTag(etag)
            .body(partial);
    }

    private ResponseEntity<StreamingResponseBody> full(
            FileSnapshot file, long total, String etag) {
        StreamingResponseBody body = output ->
            fileStore.copyAll(file, output);

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .header(HttpHeaders.ACCEPT_RANGES, "bytes")
            .contentLength(total)
            .eTag(etag)
            .body(body);
    }
}

// FileStore and FileSnapshot are assumed application abstractions.
// FileSnapshot must reference an immutable content version.
// FileStore.copyRange(snapshot, start, count, output) writes exact count bytes.
~~~

**Intentional limitations of the example:**

- Accepts only single byte ranges starting at a numeric offset. **bytes=-100** is valid under HTTP, yet the example returns **200** rather than treating it as an unsatisfiable byte range.
- Clients can send If-Range as an HTTP-date; the example accepts only exact equality with the issued strong ETag. Other forms mismatch and fall back to full download.
- The example handles unsupported ranges simply; production needs limits on Range length/part counts and thorough testing to prevent resource abuse.
- The example omits multipart ranges, Content-Disposition, caching, authentication, conditional GET like If-None-Match, and error mapping if the file vanishes. Add those per contract.
- **FileStore** must open the exact version matching the ETag and support streaming/bounded reads; never load huge files into memory and slice arrays under heavy workloads.
- All authentication, permission checks, tenant authorization, download quotas, and auditing must run before returning the stream.

The most important thing is not Java syntax, but **consistency between headers and actual transmitted bytes**. Returning `Content-Range: bytes 0-99/1000` while actually sending 101 bytes is a protocol violation and can corrupt client files.

### 9.3. Never Emit 416 from a Generic Business Exception

For instance, a file download controller must never use one handler for "file missing," "unauthorized," and "range unsatisfiable" and return 416 for all of them:

- Missing file at URI may need **404**, depending on resource-hiding policy.
- User disallowed from viewing file may need **403**, or 404 to avoid disclosing existence per policy.
- Only when the file exists, the client has read permission, and the byte range is unsatisfiable does **416** apply.

Similarly, an upload controller must not map every storage capacity error to 413; check whether the failure stems from body limits, user quota, or storage outages.

## 10. API Contract Design and Problem Details

### 10.1. What Must the Contract Specify?

For upload endpoints:

- Supported request body types and media types.
- Limits **per file**, **total request**, post-decompression size, and business quotas if any.
- Whether 413 comes from gateway or application; whether limits vary by tier/tenant.
- Whether chunked/multipart/resumable uploads are supported and how clients recover from disconnects.

For search endpoints:

- URIs and query parameters, max lengths/batch sizes accepted by the contract.
- Pagination/cursor strategy and dedicated endpoint for complex filters.
- How **414** is returned, with actionable guidance to shrink the request.

For download endpoints:

- Whether **Range: bytes** is supported, which forms are supported, and whether multi-range is supported.
- When **200**, **206**, and **416** are returned; headers **Accept-Ranges, Content-Range, ETag, If-Range**.
- Resource versioning or checksums for safe resumption.

### 10.2. Condensed OpenAPI Sample

OpenAPI 3.x example:

~~~yaml
paths:
  /documents:
    post:
      summary: Upload a document
      description: >
        Per-file limit 20 MiB; total request 24 MiB.
        Larger files must use the upload session workflow.
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              properties:
                file:
                  type: string
                  format: binary
              required: [file]
      responses:
        "201":
          description: Document created
        "413":
          description: Request content exceeds allowed limit
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  title: {type: string}
                  status: {type: integer}
                  detail: {type: string}

  /documents/{id}/content:
    get:
      summary: Download file, supporting byte ranges
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
        - name: Range
          in: header
          required: false
          description: "Example: bytes=0-1023"
          schema: {type: string}
        - name: If-Range
          in: header
          required: false
          description: Strong ETag of partially downloaded representation
          schema: {type: string}
      responses:
        "200":
          description: Full representation
        "206":
          description: Valid byte slice
          headers:
            Content-Range:
              schema: {type: string}
              description: "Example: bytes 0-1023/10000"
        "416":
          description: Byte range unsatisfiable or rejected
          headers:
            Content-Range:
              schema: {type: string}
              description: "Example: bytes */10000"
~~~

This snippet focuses on the lesson's scope; production docs also need **security schemes, complete schemas, media types, response bodies, error codes, examples, and caching policies**. OpenAPI describes limits, yet **does not automatically configure** gateways or Spring to enforce them.

### 10.3. Which Errors Can Return Problem Details?

413 and 414 can usually return a clear **application/problem+json** body when the request reaches the response-building layer. For 416, a Problem Details body can also help, though download clients mainly need **Content-Range** to reconcile local data. Never inspect only the JSON body and ignore headers.

API errors should carry **stable application codes** alongside the HTTP status when identifying specific reasons, such as **UPLOAD_FILE_TOO_LARGE**, **URI_FILTER_TOO_LONG**, or **DOWNLOAD_RANGE_UNSATISFIABLE**. These code names are application contract fields, not new HTTP statuses. Avoid leaking sensitive details or internal config in `detail`.

## 11. Client Strategy When Receiving 413, 414, or 416

These three codes must never be handled by the same retry loop:

| Received Code | Appropriate Client Behavior | What Not to Do |
|---|---|---|
| **413** | Display limit; reduce size, pick another file, compress/chunk if API supports; wait only when server indicates a temporary limit | Infinitely retry the same oversized request |
| **414** | Shrink filter/ID list, paginate/batch, fix redirect loop, use search/job endpoint if contract allows | Merely raise timeouts or retry the same URL |
| **416** | Inspect Content-Range, ETag, offset; re-fetch metadata, resume matching version or restart from byte 0 | Assume 416 automatically means download finished |

### 11.1. Client Resume Download Example

~~~text
downloadedBytes = size of stored temporary file
savedEtag = strong ETag of initial representation

GET /files/file-123
Range: bytes=<downloadedBytes>-
If-Range: <savedEtag>

switch response.status:
  206:
    verify Content-Range.start == downloadedBytes
    verify matching version/ETag and total size
    append exact bytes; update offset
  200:
    replace temporary file with new representation content
    save new ETag, verify checksum if present
  416:
    read current length from Content-Range if present
    compare offset, strong ETag, checksum
    re-GET/HEAD or restart in a controlled manner
  other:
    apply error handling policy per HTTP status
~~~

This is pseudocode. Real applications must also handle mid-transfer disconnects, partial disk writes, response Content-Encoding, missing ETags, unexpected content mismatches, and data changing mid-download.

### 11.2. Retry/Backoff Cannot Fix Invalid Requests

Exponential backoff and jitter help with **transient** errors or **rate limiting**, yet normally cannot resolve:

- 413 due to a fixed body limit.
- 414 due to a URI exceeding fixed limits.
- 416 due to an offset mismatching current file size.

Clients must **modify the request or local state** according to the error code's semantics. Never concurrently retry hundreds of un-uploadable files; that wastes bandwidth and adds gateway pressure.

## 12. Security, Performance, and Operational Observability

### 12.1. Large Requests Are a Resource Risk

Size limits are not merely UX rules; they protect CPU, memory, disk, bandwidth, connection slots, and cost:

- Huge uploads can tie up connections, temp files, memory buffers, and storage.
- Deeply nested or massive JSON/XML can make parsers consume abnormal resources.
- Very long URIs can strain parsers, logging, routers, and tracing systems.
- Ranges with many small/overlapping segments can force repeated disk reads or costly multipart responses.

Appropriate defenses include **byte limits, streaming, timeouts, quotas, rate limits, request complexity limits, queue admission control, proper WAF rules, concurrency caps, and resource isolation**. Controls complement one another.

### 12.2. Data Security When Reporting Errors

To avoid leaks:

- Never log raw Authorization, Cookie, signed URLs, tokens, or full sensitive queries merely because a request triggered 414.
- Never return filesystem paths, internal bucket names, stack traces, or unnecessary reverse-proxy details in Problem Details.
- Authenticate and authorize downloads before revealing file content or sensitive metadata.
- Enforce limits per tenant/account/client so one caller cannot starve others.
- Scan uploaded content with business-appropriate security pipelines even when size falls below limits.

### 12.3. Metrics and Logs to Collect

| Signal | Analysis |
|---|---|
| 413 count by route, gateway, tenant/tier | Configured limit too low or client uploading invalid sizes? |
| 414 count by route and client version | Query too long due to app, UI, or redirect loop? |
| 416 count by resource type, client version | Bad resume offset, stale cache validator, or frequently changing files? |
| Request body bytes, file bytes, decoded size | Discrepancy between wire size and processed size? |
| Target URI length (without storing sensitive queries) | URLs approaching threshold before failing? |
| Byte range counts and response bytes | Range requests causing excessive I/O or abuse? |
| Upload duration, failure stage, temp file bytes | Failure occurring at gateway, parser, or storage? |
| Resume success rate, checksum mismatches | Are clients stitching matching file versions? |

A dashboard showing only total HTTP 4xx is insufficient. Separate **client contract errors** from **inconsistent gateway/app limits**. Tag metrics with route, failing layer, client release, and trace/correlation IDs where appropriate while avoiding high-cardinality labels.

## 13. Integration Test Matrix for the Three Status Codes

A REST API may return the right status in unit tests yet fail behind a gateway or CDN. Test **both the application layer and real client traffic paths**.

| Test Case | Input | What to Assert |
|---|---|---|
| Upload under limit | File smaller than max-file-size | Succeeds per contract, exact bytes and metadata saved |
| Upload right at boundary | File equal to published max size | Handled cleanly at byte boundary; not rejected due to unit confusion |
| Single file over limit | File larger than max-file-size | 413 at appropriate layer, no partial data persisted |
| Total multipart over limit | Individually valid files whose sum is too large | 413 per max-request-size |
| Streaming upload without known length | Body grows past limit | Aborted mid-stream, resources freed |
| Pathological compressed data | Tiny body decompressing huge | Parser/storage protected by proper limits |
| URI near threshold | GET query approaching limit | Contract honored, no config mismatch failure |
| URI over threshold | Very long query | 414 at configured layer; not misclassified as 413 |
| Oversized individual header | Huge Cookie/Authorization | Verify 431/stack limits; not confused with 414 |
| Valid Range | bytes=0-99 on 1,000-byte file | 206, 100 bytes, exact Content-Range |
| Range end past end of file | bytes=0-2000 on 1,000-byte file | 206 returns 0-999, not blindly 416 |
| Range start equals file length | bytes=1000- on 1,000-byte file | 416, Content-Range bytes */1000 when length known |
| Valid suffix Range | bytes=-100 | 206 if suffix supported, or 200 if server deliberately ignores Range |
| Empty file | bytes=0-0 on 0-byte file | 416 if evaluating Range with zero satisfiable bytes |
| Unsupported Range | Another Range unit or multi-range on single-range API | Documented ignore/response behavior; client handles 200 |
| File changed | If-Range carries old ETag | 200 with new file instead of corrupting merge |
| Successful resume | Matching If-Range, valid start | 206, contiguous bytes appended, final checksum passes |
| Abusive Range | Many tiny/overlapping segments | Resource limits protect server, no overload or data leak |
| Proxy-emitted 413 | Body rejected before Spring MVC | 413 and reason observable at proxy; docs stay consistent |

### 13.1. MockMvc Testing Examples

For a download controller supporting Range, sample checks include:

~~~java
mockMvc.perform(get("/files/{id}/content", "file-123")
        .header("Range", "bytes=0-99"))
    .andExpect(status().isPartialContent())
    .andExpect(header().string(
        "Content-Range", "bytes 0-99/1000"
    ))
    .andExpect(header().string(
        "Content-Length", "100"
    ));

mockMvc.perform(get("/files/{id}/content", "file-123")
        .header("Range", "bytes=1000-"))
    .andExpect(status().isRequestedRangeNotSatisfiable())
    .andExpect(header().string(
        "Content-Range", "bytes */1000"
    ));

mockMvc.perform(get("/files/{id}/content", "file-123")
        .header("Range", "bytes=0-2000"))
    .andExpect(status().isPartialContent())
    .andExpect(header().string(
        "Content-Range", "bytes 0-999/1000"
    ));
~~~

Examples assume **file-123** is exactly 1,000 bytes and fixtures supply an authorized principal. With `StreamingResponseBody`, **verify async dispatch and actual written bytes** per the project's Spring MVC/MockMvc setup; asserting headers/status alone does not prove the body stream wrote properly.

Example 413 multipart test:

~~~java
MockMultipartFile largeFile = new MockMultipartFile(
    "file",
    "large.bin",
    "application/octet-stream",
    new byte[21 * 1024 * 1024]
);

mockMvc.perform(multipart("/documents")
        .file(largeFile))
    .andExpect(status().isPayloadTooLarge());
~~~

**Note:** A pure MockMvc test may bypass the same **multipart resolver/container/gateway size limits** enforced on real HTTP requests. Thus this snippet illustrates endpoint contracts; add **integration tests against an embedded server and real configuration**, especially around 20 MiB/24 MiB boundaries. Status helper method names vary across Spring versions; if a helper is absent, use **status().is(413)**.

For 414, send real URIs through your gateway/web server to verify thresholds; calling controllers directly or using MockMvc may bypass actual URI length enforcement.

## 14. Case Study: Document Storage and Sharing API

### 14.1. Context

An internal platform named **DocFlow** has three endpoints:

- **POST /documents:** multipart upload, 20 MiB per-file limit, 24 MiB total request limit.
- **GET /documents:** search documents by status, creator, tags, and pagination.
- **GET /documents/{id}/content:** download file, supporting single byte ranges and strong ETags.

Assume users have permission to access all documents in the examples below. Backend is Spring Boot behind an API gateway. For large files, the system provides an upload session workflow to object storage.

### 14.2. Scenario A: Uploading an 80 MiB File to the Standard Endpoint

**Request:** user uploads an 80 MiB file via POST /documents.

**Analysis:** request content exceeds published max-file-size and max-request-size. Either gateway or application can reject it. The right code is **413**; do not use 414 because the URI is not long, and do not use 416 because this is not a Range download.

**Reasonable actions:**

1. Return a message stating the file exceeds 20 MiB, prioritizing published contract limits.
2. Guide the client to use an upload session/chunked upload if permitted and supported.
3. Ensure temp files are cleaned up and no "half-created" document resource persists.
4. Track whether 413 comes from gateway or application to avoid mismatched limits.

### 14.3. Scenario B: GET URL Containing 12,000 IDs

**Request:** web app appends 12,000 IDs into the query of GET /documents, creating a huge URL.

**Analysis:** the core issue is the **target URI**. If it exceeds what the gateway is willing to parse, it may return **414**. Raising timeouts or retrying will not shorten the URL.

**Reasonable actions:**

1. Identify why the UI wants 12,000 IDs at once: list display, export, or bulk update.
2. For list views, switch to **pagination** and selective filters.
3. For large exports, consider creating a **report/export job** via POST and downloading once ready.
4. If reading by ID list is genuinely needed, cap batch size or provide a dedicated endpoint; never stuff huge lists into URLs by default.
5. Never log entire URLs containing tokens or sensitive data just to debug 414.

### 14.4. Scenario C: Resuming with a Stale Offset

A file originally had 10,000 bytes. The client downloaded 8,000 bytes and saved ETag v2. Later, the owner replaced the file with a 6,000-byte version with ETag v3. The client sends:

~~~http
GET /documents/d-100/content HTTP/1.1
Range: bytes=8000-
If-Range: "v2"
~~~

**Key insight:** Because **If-Range mismatches** v3, a compliant server should **ignore Range and return 200 with the entire new copy**. Do not return 416 merely because start=8000 exceeds the new file: If-Range explicitly asked for the full representation when the version changed.

If the client **omits If-Range** and the server evaluates Range against the 6,000-byte version, `bytes=8000-` is **unsatisfiable**; the server can return:

~~~http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */6000
ETag: "v3"
~~~

The client should then inspect the version and restart from the beginning rather than stitching the new 6,000 bytes onto the 8,000 bytes from v2.

### 14.5. DocFlow Decision Table

| Request | Root Cause | Outcome / Remediation |
|---|---|---|
| POST 80 MiB, limit 20 MiB | Request content too large | 413; switch to upload session or shrink file |
| GET with 12,000 IDs, URI over limit | Target URI too long | 414; use batching, pagination, or export job |
| GET Range bytes=8000- on 6,000-byte file, no If-Range | Byte range unsatisfiable | 416, Content-Range bytes */6000 |
| GET Range bytes=8000- and If-Range v2, file now v3 | Validator mismatch | 200 with full v3 copy |
| GET Range bytes=0-9999 on 6,000-byte file | Valid start, end past EOF | 206 with bytes 0-5999 if server supports range |
| GET /documents?page=99999, no rows | Empty result page | Per pagination contract, usually 200 with empty items; never auto-return 416 |

## 15. Practice Exercises and Self-Check Questions

### Exercise 1: Assign Appropriate Statuses

An API encounters these situations:

1. 15 MiB JSON body while gateway accepts at most 5 MiB.
2. Query URL contains 50,000 elements and exceeds allowed URI length.
3. GET Range: bytes=300-400 on a file currently 200 bytes long.
4. GET Range: bytes=150-300 on a 200-byte file.
5. GET Range: bytes=0-0 on an empty file.
6. User sent 2,000 requests in one minute, exceeding rate limit, with a 1 KiB body.
7. Cookie header exceeds gateway header limit.
8. GET /orders?page=100 in a list with only 3 pages.

**Task:** For each situation, state the appropriate code or standard HTTP possibilities, and explain why.

**Suggested Answers:**

| Situation | Reasonable Outcome |
|---|---|
| 1 | **413** because request content is too large |
| 2 | **414** because target URI is too long |
| 3 | **416** when server evaluates Range; Content-Range bytes */200 |
| 4 | **206** with Content-Range bytes 150-199/200 if range supported; end clamped to 199 |
| 5 | **416** if evaluating byte ranges, since file has zero bytes |
| 6 | **429**, rate error rather than size error |
| 7 | **431** if stack supports and uses it; not 413/414 just because headers are long |
| 8 | Do not auto-use 416; usually **200** with empty list or other behavior defined by pagination contract |

### Exercise 2: Debugging a Download Failure

A mobile client executes:

~~~text
GET /files/archive.zip
Range: bytes=1048576-

Response: 416
Content-Range: bytes */524288
~~~

The client currently holds a 1,048,576-byte temp file. Answer:

1. How many bytes long is the file on the server right now?
2. Why is the range start unsatisfiable?
3. May the client automatically treat its temp file as complete?
4. What information must the client store and send to avoid stitching bytes from two versions?

**Hint:** The server reports the current representation is 524,288 bytes long, so byte 1,048,576 lies out of range. The local file cannot be assumed complete; it may belong to an older version. The client should verify strong ETag/If-Range, total length, and checksums if present, and re-download the matching version.

### Exercise 3: Designing Upload Limits

Business requirements for an API:

- Images max 8 MiB.
- PDFs max 20 MiB.
- A multipart request may carry multiple files, up to 24 MiB total.
- Enterprise users can upload large documents through a separate upload session.

Propose:

1. Overall gateway limit and per-file-type application limits.
2. Consistent 413 responses describing limits by endpoint/file type.
3. How to ensure temp files are not kept when uploads are rejected.
4. Upload session flow and how to verify bytes/inspect data on finalization.
5. Tests at exact boundary, 1 byte over boundary, multi-file requests, streaming uploads, and compressed bodies.

**Hint:** Set total request limit to 24 MiB or slightly higher for multipart overhead, then enforce per-type file limits in the application. Gateway values must account for **actual wire bytes** and request overhead. Upload sessions must re-verify actual size, permissions, quotas, and integrity upon completion. Never rely on Content-Length or filename extensions as sole proof of content.

### Exercise 4: Concept Self-Check

Answer true/false and explain:

1. "HTTP limits all URLs to a maximum of 2,048 characters."
2. "Range: bytes=0-2000 on a 1,000-byte file definitely returns 416."
3. "A 416 always means the server does not support Range."
4. "413 can be emitted before a request reaches the controller."
5. "416 can help detect that a resume offset is stale."
6. "Adding Retry-After to 413 always lets the client upload succeed after waiting."

**Answers:** 1 False (no universal limit exists); 2 False (can return 206 for bytes 0-999); 3 False (server may support Range while the specific range is unsatisfiable); 4 True (gateway/proxy/container can reject early); 5 True (triggers checking validator and length); 6 False (only useful for temporary limits, cannot shrink a file past a fixed limit).

## 16. Common Mistakes and Rules to Remember

| Mistake | Fix |
|---|---|
| Seeing "too large" and returning 413 for everything | Identify what is too large: **request content -> 413**, **target URI -> 414**, **headers -> possibly 431** |
| Seeing "out of range" and returning 416 for page/cursor | **416** belongs to HTTP **Range**, not general pagination errors |
| End byte past EOF always returns 416 | When start is valid, clamp end to last byte and return **206** |
| Client only handles 206 when sending Range | Server may ignore Range and return **200** |
| Treating 416 as download complete | Reconcile ETag, length, checksum, and version |
| Relying on Spring multipart config to guard all requests | JSON/raw bodies, proxies, and parsers have separate limits |
| Using GET with massive URLs instead of sensible query models | Design pagination/batching or semantic search/job endpoints |
| Retrying all 413/414/416 with exponential backoff | Change size, URI, or offset/validator before retrying |
| Returning 413 from a Spring handler is enough | Proxies/gateways may reject requests before hitting the app |
| Disabling all limits so customers can upload big files | Use streaming/upload sessions and enforce quotas, cost, and data safety |

**Three-question rule:**

1. **Did the client send oversized content?** Think **413**.
2. **Did the client request an overly long URI?** Think **414**.
3. **Did the client request a byte range the representation cannot satisfy?** Think **416**, and check **200/206, Content-Range, ETag, and If-Range**.

### Standards Reference

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): defines 413, 414, 416, Range Requests, Content-Range, and validators.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache behavior and representation considerations.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json` error body structure.
- [Spring Boot — Multipart Support](https://docs.spring.io/spring-boot/reference/web/servlet.html#web.servlet.spring-mvc.multipart): multipart limits on the Servlet stack.

Choosing accurately between 413, 414, and 416 lets APIs express **actionable error causes**: shrink or split content, redesign URIs, or resynchronize byte ranges and resource versions. Combining standard HTTP codes with clear REST contracts, multi-layer resource controls, and testing over real network paths helps Java/Spring applications operate reliably with large data.
