# Size Limits, Streaming, and Keeping Large Files Out of Memory

An API accepting a 3 GiB file can run out of memory even with abundant free disk space. The culprit is rarely "the file is too big for HTTP," and often code calling `readAllBytes()`, loading the whole body into a `byte[]` or `String`, parsing multipart in memory, decompressing oversized payloads, or holding too many concurrent uploads. A file-download API faces the exact same risk if it materializes an entire `byte[]` before sending the response.

**Streaming** processes data **in small chunks** without requiring the whole payload in RAM at once. Yet streaming **does not replace** byte limits, disk quotas, timeouts, connection caps, security checks, and error handling. Conversely, setting `Content-Length` or `Transfer-Encoding: chunked` **does not magically turn** an application buffering the whole body into streaming.

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module explores the full HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while practicing caching, redirects, content negotiation, and transport errors. The focus here is **designing large file uploads and downloads over HTTP without holding entire files in memory**, covering limits, framing, streaming APIs, testing, and operations.

After this lesson, you will be able to:

- Distinguish **request/response content size**, **post-decompression size**, **disk file size**, and **multipart overhead**.
- Design multi-layer limits across proxies, servers, frameworks, applications, decompressors, storage, tenants, and concurrency.
- Explain `Content-Length`, HTTP/1.1 chunked transfer, HTTP/2–3 DATA frames, and why they do not guarantee application streaming.
- Use fixed buffers and actual read/write byte counters to enforce limits, even when `Content-Length` is missing or untrusted.
- Distinguish multipart payloads **spooled to temp files** by a framework from raw bodies **read incrementally via streams**.
- Build upload/download APIs in Java and Spring MVC; understand trade-offs with Spring WebFlux and backpressure.
- Combine `Range`/`Content-Range` to resume large files without wasteful re-downloads.
- Diagnose OOMs, disk-full failures, partial writes, timeouts, zip bombs, slow clients, and post-commit errors.

## 1. Why Can a 3 GiB File Exhaust Application RAM?

Suppose an upload endpoint contains:

```java
// DO NOT USE for large files.
byte[] allBytes = request.getInputStream().readAllBytes();
storage.save(allBytes);
```

It must hold the entire body in one array. At 3 GiB, a single Java `byte[]` even hits JVM array-index/heap constraints; even with smaller files, concurrent requests and framework byte copies can overwhelm the heap.

A download controller can make the same mistake:

```java
// DO NOT USE when files can be very large.
byte[] file = Files.readAllBytes(path);
return ResponseEntity.ok().body(file);
```

The system may hold the `file` array, socket buffers, serialization buffers, and other concurrent requests' allocations. With 50 concurrent downloads, memory usage scales roughly with request count.

### 1.1. Streaming with a Fixed Buffer

The foundational pattern for **copying bytes without holding the whole file**:

```java
byte[] buffer = new byte[64 * 1024]; // 64 KiB
int n;
while ((n = input.read(buffer)) != -1) {
    if (n == 0) {
        continue;
    }
    output.write(buffer, 0, n);
}
```

A 64 KiB array can be reused to transfer many GiB. RAM used by **this application buffer** stays essentially constant regardless of file size. However, TLS, kernel, servlet container, proxy, and storage layers **maintain their own buffers**; total process memory is never literally just 64 KiB.

### 1.2. Memory Complexity

Let:

- File size: `F` bytes.
- Concurrent upload/download requests: `C`.
- Application buffer per request: `B` bytes.
- Baseline/other buffers: `M_0`.

**Whole-body buffering** needs memory roughly proportional to:

\[
M_\text{buffer-all} \sim C \times F + M_0.
\]

**Fixed-buffer streaming** stays closer to:

\[
M_\text{stream} \sim C \times B + M_0.
\]

For example, **20 requests**, each using a **64 KiB** buffer:

\[
20 \times 64\ \mathrm{KiB}=1\,280\ \mathrm{KiB}\approx 1{,}25\ \mathrm{MiB}.
\]

This measures only the **stated buffer arrays**, not full process heap/RSS prediction. With many streams, you still need caps on **connections, threads, decompressors, queues, framework buffers, and disk I/O**.

### 1.3. "Streaming" Does Not Mean Data Never Touches Disk

Three distinct models:

| Model | Where are bytes held? | Characteristics |
|---|---|---|
| Buffer whole body | `byte[]`/`String` on heap. | Simple, yet high OOM risk on large files. |
| Stream to storage | Read small buffers, write incrementally to file/object store. | App RAM stays bounded; must handle mid-stream errors. |
| Multipart spooling | Servlet/container writes parts to temp files before controller receives `MultipartFile`. | RAM stays small, yet **temp disk** can still fill; upload is read before controller executes. |

**Never treat "no OOM" as sufficient** if large files simply shift exhaustion to `/tmp`, container storage, or object storage.

## 2. Pinpoint Exactly Which "Size" You Are Limiting

A file-upload endpoint involves multiple size numbers. A policy stating "max 100 MiB" is ambiguous without specifying **100 MiB of what**.

### 2.1. Request Content vs. File Inside Multipart

A multipart request may contain:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=Boundary123

--Boundary123
Content-Disposition: form-data; name="description"

Quarterly report
--Boundary123
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[PDF bytes]
--Boundary123--
```

This is a **structural illustration**, not a complete multipart byte stream: bracketed lines are notes, and real multipart requires MIME-compliant boundaries and CRLFs.

The **entire request body** includes file bytes, text fields, MIME boundaries, CRLFs, and part headers. Thus:

```text
multipartRequestBytes
  = filePartBytes
  + fieldBytes
  + multipartHeadersAndBoundaryBytes
  + other parts
```

**Per-file** limits and **total-request** limits must be configured separately. Never set both to exactly 100 MiB and expect a 100 MiB file plus metadata to always succeed.

### 2.2. Wire Payload vs. Post-Decompression Data

HTTP can apply `Content-Encoding: gzip`. If a client sends 10 MiB gzipped that expands to 2 GiB:

- **Content-encoded bytes** may be only 10 MiB.
- **Post-decompression bytes** are 2 GiB.
- Saved file bytes may be compressed or decoded depending on contract.
- RAM/CPU/disk can be exhausted at decompression, **far exceeding** the compressed-byte limit.

Limits must clarify whether they measure **encoded content**, **decoded content**, **file part**, or all three. When the application extracts ZIP/archive containers, enforce **limits on total decoded bytes, entry count, depth, expansion ratio, and time**.

### 2.3. MiB vs. MB

\[
1\ \mathrm{MiB}=1\,048\,576\ \text{bytes};\qquad
1\ \mathrm{MB}=1\,000\,000\ \text{bytes}.
\]

For 100 MiB:

\[
100\times 1\,048\,576=104\,857\,600\ \text{bytes}.
\]

In configs, API docs, and tests, state units explicitly. If a framework accepts values like `100MB`, verify **that framework version's unit parsing rules** rather than guessing from the display string.

### 2.4. Table of Recommended Limits

| Limit | What it controls | What happens if missing? |
|---|---|---|
| **Header size** | URL/request headers/cookies/Range lists. | Header floods, parser abuse. |
| **Total request body size** | All request content. | Bypassing per-file limits via multiple parts. |
| **Per-file size** | Bytes of one file part or raw upload object. | One huge file consumes disk. |
| **Part/field count** | Multipart form fields and files. | Many small parts cause CPU/disk exhaustion. |
| **Decoded-size limit** | Post-gzip/ZIP/decompression bytes. | Zip bombs or compression bombs. |
| **File/path count** | Files created per upload. | Temp-file or inode exhaustion. |
| **Temporary disk quota** | Scratch storage for uploads. | Filling `/tmp` breaks neighboring services. |
| **Stored bytes quota** | Total storage per user/tenant. | One tenant starves storage. |
| **Concurrency cap** | Active uploads/downloads. | Too many buffers, threads, or sockets simultaneously. |
| **Duration/rate limits** | Total duration, idle timeout, and minimum throughput where needed. | Slow uploads pin resources indefinitely. |
| **Download egress/response cap** | Bandwidth and response size per endpoint. | Egress cost spikes or excessive transfer. |
| **Range count/total** | Number of slices and complexity on Range GETs. | Range floods, multipart overhead, random I/O. |

No single max value fits all apps. A 5 MiB avatar, a 2 GiB video, and a 50 GiB snapshot call for different policies.

## 3. At Which Layers Are Limits Enforced?

A request typically traverses multiple hops:

```mermaid
flowchart LR
    A["Client"] --> B["CDN / WAF"]
    B --> C["Reverse proxy / ingress"]
    C --> D["HTTP server / servlet container"]
    D --> E["Multipart parser / decoder"]
    E --> F["Application streaming logic"]
    F --> G["Temporary disk / object storage"]
```

Each hop can:

- **Reject early** based on headers or quotas.
- **Buffer** the body before forwarding to the next hop.
- **Stream** with bounded buffers and backpressure.
- Enforce limits different from neighboring hops.

### 3.1. Distinguish *Hard* Limits from Alert Thresholds

Suppose a service allows **files ≤ 100 MiB**:

| Layer | Illustrative policy (not a default) |
|---|---|
| API contract | Max 100 MiB for **one raw file**. |
| Edge/ingress | Total request limit large enough for endpoint plus multipart overhead. |
| Multipart parser | Per-file, total-request, and field/part-count caps. |
| Application | Counts actual read bytes and halts above 100 MiB. |
| Storage | Per-user/tenant quotas and free-space reservation. |
| Decompression | Decoded byte and expansion-ratio caps if decoding. |
| Monitoring | Alerts near quota, unusual timeouts, or spikes in `413`. |

**Never** accidentally set a proxy limit smaller than your API contract: documenting 100 MiB while an ingress rejects anything over 10 MiB creates inconsistent UX. If an upstream hop must enforce a tighter security cap, **document and test it clearly**.

### 3.2. Early Rejection by `Content-Length`

A client sends:

```http
POST /v1/files/raw HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 209715200

[200 MiB content]
```

If policy caps at 100 MiB, the server **can reject early** upon reading headers without consuming the body.

However, `Content-Length` reflects only the **declared body length**, not proof the caller will send that exact count or that decoded/storage sizes stay within bounds. If `Content-Length` is absent or the body arrives via another framing, logic must still **count actual received bytes**.

### 3.3. Enforcing Limits While Reading

Robust raw-upload check:

```text
maxBytes = 100 MiB
received = 0
for each chunk:
    if chunkLength > maxBytes - received:
        reject and stop consuming/processing according to server policy
    process or write chunk
    received += chunkLength
```

Comparing `chunkLength > maxBytes - received` after ensuring `received ≤ maxBytes` prevents integer overflow when computing `received + chunkLength`. Never read the entire file into `byte[]` before checking size.

### 3.4. `413 Content Too Large` and Related Status Codes

| Status | Common scenario | Do NOT confuse with |
|---|---|---|
| **`413 Content Too Large`** | Request content exceeds server limit. | `416` on Range GETs. |
| **`431 Request Header Fields Too Large`** | Total or individual header fields exceed limit. | Upload file body size. |
| **`414 URI Too Long`** | Request-target/URI too long to process. | 1 GiB raw body. |
| **`400 Bad Request`** | Syntactically invalid request or malformed framing. | Every oversized upload returning `400`. |
| **`408 Request Timeout`** | Server did not receive the full request within timeout. | Oversized content by default. |
| **`429 Too Many Requests`** | Rate limit / request quota exceeded. | Single oversized file. |
| **`507 Insufficient Storage`** | Server lacks storage space per appropriate semantics. | Every disk-full condition must return `507`. |
| **`416 Range Not Satisfiable`** | A Range request cannot be served. | Upload request size limits. |

`413` is the standard status for **oversized request content**; RFC 9110 allows servers to close the connection or include retry hints in some cases. Never keep draining bytes forever after exceeding policy; cleanup/draining depends on HTTP version, keep-alive, and framework.

### 3.5. Error Responses May Never Reach the Client

If a client sends a huge body and the server rejects mid-transfer, the client may:

- Receive final HTTP `413`.
- Experience connection close/reset or a write error.
- Receive no complete response due to network/stream abort.

Clients must never fabricate `413` when **no final response arrived**; transport errors and HTTP responses are distinct events.

## 4. HTTP Framing Does Not Imply Application Streaming

### 4.1. HTTP/1.1 with `Content-Length`

```http
POST /v1/files/raw HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[exact 1048576 content bytes in a complete request]
```

`Content-Length` declares the expected request content length, yet **does not require** the app to keep all bytes in RAM. The server can read incrementally in 64 KiB chunks.

### 4.2. HTTP/1.1 Using Chunked Transfer Coding

Example message body sent in chunks:

```http
POST /v1/files/raw HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

This illustrates the payload `Wikipedia` (4 + 5 = 9 bytes), with mandatory CRLF framing **not fully visible**. Chunk sizes `4`, `5`, `0`, and CRLFs belong to **HTTP/1.1 transfer framing**, not to the file bytes after the server decodes transfer coding.

**Chunked is not HTTP `Range`**, is not multipart, and does not guarantee a Java controller is streaming: a proxy or framework might still buffer the entire body despite HTTP/1.1 chunked framing.

**Never send both `Content-Length` and `Transfer-Encoding` in the same message to fabricate conflicting framing.** Use standard HTTP servers/parsers and handle malformed framing safely to prevent request smuggling.

### 4.3. HTTP/2 and HTTP/3

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Header framing | Header lines and HTTP/1.1 message syntax. | HEADERS frames / HPACK. | HEADERS frames / QPACK. |
| Content transmission | HTTP/1.1 body framing; chunked when valid. | DATA frames on streams. | DATA frames on QUIC streams. |
| `Content-Length` | May appear per semantics. | May appear if exact byte length matches. | May appear if exact byte length matches. |
| Chunked transfer coding | Exists in HTTP/1.1. | **Does not use `Transfer-Encoding: chunked`**. | **Does not use `Transfer-Encoding: chunked`**. |
| `Range` and `Content-Range` | Byte offsets of selected representation. | Identical semantics. | Identical semantics. |

**DATA frame ≠ application file chunk.** Protocol-level DATA frames may split at completely different boundaries from application upload chunks, multipart parts, or byte ranges.

### 4.4. `Expect: 100-continue` Avoids Sending Bodies Wastefully

For large requests, an HTTP/1.1 client can send headers containing:

```http
Expect: 100-continue
```

The client pauses briefly before sending the body; the server can reply **`100 Continue`** to proceed or **a final status like `413`/`401`** early when it already knows the request is unacceptable. Keep in mind:

- **`100 Continue` does not confirm upload success**; it is only an informational response.
- The client may proceed to send the body after a wait timeout if neither `100` nor a final response arrives.
- Proxies/frameworks have varying policies, so you must still enforce byte limits while reading.
- `Expect` does not replace authentication, disk quotas, or counting actual bytes.

### 4.5. `Content-Encoding` and Streaming Decompression

`Content-Encoding: gzip` does not mean the app **must hold all decompressed data** in RAM. A decoder can stream incrementally, while still needing:

- Limits on incoming **compressed bytes**.
- Limits on outgoing **decompressed bytes**.
- Limits on **CPU/time** and compression ratio.
- Cleanup of temporary data if decompression fails.
- Clarity on which bytes are hashed/ranged before vs. after content coding.

For ZIP, TAR, or container files, extracting everything into memory or disk before inspecting entries is also dangerous. That belongs to **application content processing**, not merely HTTP message framing.

## 5. Raw Body Uploads in Servlets: Validate as You Read

An API can accept the **entire request body as a file** without `multipart/form-data`:

```http
POST /v1/uploads/raw HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: application/octet-stream
Content-Length: 1048576

[file bytes]
```

With this contract, metadata (suggested filename, media type, checksum, idempotency key, etc.) must arrive via **headers or a separate upload-session creation step** with proper validation. Any client-sent filename header remains **untrusted data** and must never become a filesystem path.

### 5.1. Bounded Raw-Stream Spring MVC Controller

Java 17+ and Spring Boot 3 / Spring MVC example using an **application-provided storage service**:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.Principal;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

record UploadReceipt(String objectId, long sizeBytes) {}

interface UploadStorage {
    void requireUploadPermission(Principal caller);
    UploadReceipt publishValidated(
            Path stagingFile, long size, Principal caller)
            throws IOException;
}

@RestController
class RawUploadController {
    // Example. Directory must be pre-created with strict permissions and quota.
    private static final Path STAGING =
            Path.of("/srv/app-upload-staging");
    private static final long LIMIT = 32L * 1024 * 1024; // 32 MiB
    private final UploadStorage storage;

    RawUploadController(UploadStorage storage) {
        this.storage = storage;
    }

    @PostMapping(
        path = "/v1/uploads/raw",
        consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE)
    ResponseEntity<UploadReceipt> upload(HttpServletRequest request)
            throws IOException {
        Principal caller = request.getUserPrincipal();
        storage.requireUploadPermission(caller);

        long declared = request.getContentLengthLong();
        if (declared > LIMIT) {
            throw new ResponseStatusException(
                    HttpStatus.valueOf(413), "Upload exceeds limit");
        }

        Path temp = Files.createTempFile(STAGING, "raw-", ".part");
        try {
            long received = 0;
            try (InputStream in = request.getInputStream();
                 OutputStream out = Files.newOutputStream(
                     temp, StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {
                byte[] buffer = new byte[64 * 1024];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n == 0) continue;
                    // Guard against exceeding limit even if Content-Length is absent.
                    if (n > LIMIT - received) {
                        throw new ResponseStatusException(
                            HttpStatus.valueOf(413),
                            "Upload exceeds limit");
                    }
                    out.write(buffer, 0, n);
                    received += n;
                }
            }

            if (declared >= 0 && declared != received) {
                throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Body length mismatch");
            }

            // Service must validate content, quota, and publish safely.
            UploadReceipt result =
                    storage.publishValidated(temp, received, caller);
            return ResponseEntity.status(HttpStatus.CREATED).body(result);
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

This **sample illustrates policy and byte counting**, not a complete production endpoint. `UploadStorage` is a hypothetical interface that must handle virus/content checks, quotas, object-level authorization, durable/atomic publication, metadata, and auditing. Configure the staging directory with tight permissions, bounded capacity, and crash-cleanup jobs.

**Key technical details:**

- `request.getContentLengthLong()` can return **-1** when length is unknown; the loop still counts actual received bytes.
- `n > LIMIT - received` stops over-limit uploads while avoiding overflow from pre-addition.
- `Files.createTempFile` creates an isolated temp file per request; never use original filenames as paths.
- Disk-full errors or stream read failures throw `IOException`; the temp file must still be cleaned up.
- Throwing `ResponseStatusException(413)` mid-body does not guarantee the client sees the status; servers/proxies may reset the stream/connection.
- Layers ahead of the controller (ingress, HTTP server) may already buffer part or all of the body. **A streaming controller does not prove end-to-end streaming.**
- To accept files larger than 32 MiB, adjust the **limit contract across all layers**; never remove limits hoping small buffers solve everything.

### 5.2. Avoid `InputStream.readAllBytes()` and `byte[]`

Compare:

```java
// High OOM risk: holds every byte of the request in RAM.
byte[] payload = request.getInputStream().readAllBytes();

// Better for large files: read and process with a fixed buffer,
// alongside byte counter, deadline, quota, and cleanup.
byte[] buffer = new byte[64 * 1024];
int n;
while ((n = input.read(buffer)) != -1) {
    if (n == 0) continue;
    // validate quota; then write exactly n bytes
    output.write(buffer, 0, n);
}
```

In real code, **check the byte limit before `output.write`**, as shown in the controller above. The second snippet only illustrates the read/write loop without full policy enforcement.

### 5.3. Never Trust `Content-Length` as "Actual Received File"

| Scenario | Required handling |
|---|---|
| `Content-Length` exceeds policy | Reject early with `413` where appropriate. |
| `Content-Length` absent | Count bytes while reading; never assume body is 0. |
| Read interrupted before completion | Never publish a truncated object. |
| Actual bytes exceed policy | Halt and discard temp file; respond per connection state. |
| Body ends yet metadata/length mismatches | Handle malformed/truncated request or framing error appropriately. |
| HTTP parser detected conflicting framing | Rely on standard container/parser behavior; never hand-roll HTTP framing in controllers. |

### 5.4. Return `201` Only After Valid Object Storage

If the API follows "POST creates a resource," return `201 Created` only once resource-creation conditions finish per contract—not merely when the socket reads the last byte. If the upload is queued for scanning/processing, `202 Accepted` may fit better alongside a status resource. A raw upload **is not automatically `201`**; business contracts dictate status.

### 5.5. Client Cancels Mid-Upload

A user closes the browser after sending 70% of the body. The server must not retain that 70% as a finished file or mark `status=READY`. Clean it up, or maintain an **upload session** with `IN_PROGRESS` status, timeouts, and a dedicated resume contract. **GET's HTTP `Range` does not define upload resumption**; resumable uploads need dedicated offset/session/chunk APIs.

## 6. Multipart: Frameworks May Buffer/Spool Before Controller Execution

`multipart/form-data` suits files **accompanied by form metadata**. In Spring MVC, `MultipartFile` is convenient, yet the controller receiving it does not mean the file "is being read byte-by-byte straight off the network" when the method executes.

### 6.1. Example Spring Boot Multipart Limit Config

```yaml
spring:
  servlet:
    multipart:
      enabled: true
      max-file-size: 100MB
      max-request-size: 110MB
      file-size-threshold: 0B
      location: /srv/app-upload-staging
```

**This is an example configuration, not a description of Spring Boot defaults.** Verify unit syntax, framework version, active resolver, and actual container config. Key settings:

- `max-file-size`: limit for **a single file**.
- `max-request-size`: limit for the **entire multipart request**, including file(s) and form overhead.
- `file-size-threshold`: threshold beyond which multipart file content is spooled to disk instead of held in memory per servlet/container mechanisms.
- `location`: directory for temporary multipart files; must exist, be writable, and have disk quotas.

Ingress/proxy limits, servlet container limits, user quotas, and storage limits **still need consistent configuration**. Never treat two Spring properties as full-system protection.

### 6.2. Upload Controller with `MultipartFile`

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@RestController
class MultipartUploadController {
    private static final long FILE_LIMIT = 32L * 1024 * 1024;
    private final ValidatedFileStorage storage;

    MultipartUploadController(ValidatedFileStorage storage) {
        this.storage = storage;
    }

    @PostMapping(
        path = "/v1/uploads/form",
        consumes = "multipart/form-data")
    ResponseEntity<String> upload(
            @RequestParam("file") MultipartFile file)
            throws IOException {
        if (file.isEmpty()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Missing or empty file");
        }
        if (file.getSize() > FILE_LIMIT) {
            throw new ResponseStatusException(
                    HttpStatus.valueOf(413), "File exceeds limit");
        }
        try (InputStream in = file.getInputStream()) {
            String id = storage.storeBoundedAndAuthorized(
                    in, FILE_LIMIT);
            return ResponseEntity.status(HttpStatus.CREATED).body(id);
        }
    }
}
```

`ValidatedFileStorage` is a **hypothetical dependency** handling auth/quotas, bounded reads, content validation, and safe storage. This controller demonstrates **avoiding `file.getBytes()`**. For brevity, it chooses a **policy rejecting empty files with `400`**; real APIs may allow empty files per contract. `413` is strictly for exceeding size limits, not missing files.

Important: **`MultipartFile.getInputStream()` only streams reading the parsed file part.** The servlet multipart resolver may have already parsed and spooled the entire part to disk **before the controller method runs**. Hence, **upload sizes must be blocked at the resolver and ingress**, not solely inside the controller.

### 6.3. How `file.getBytes()` Differs from `transferTo()`

```java
// Avoid for large files: allocates byte[] for the whole file part.
byte[] bytes = file.getBytes();
```

Whereas:

```java
// Can move/copy a MultipartFile already received by the framework.
file.transferTo(serverControlledTarget);
```

`transferTo` may move or copy depending on implementation and container. It **does not replace** authentication, real file-type validation, quotas, format/virus scans, object identity, or cleanup; nor does it prove the request streamed directly off the network to the target.

Never write:

```java
// UNSAFE: original filename is sent by caller.
Path target = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(target);
```

Original filenames can contain path separators, confusable Unicode, colliding names, or illegal characters. Generate a server-controlled storage key and keep the filename only as **normalized metadata**.

### 6.4. Small Multipart with Huge Part Counts

A request carrying 10,000 tiny parts can overwhelm parsers and metadata handling even when every part is below `max-file-size`. Beyond byte limits, also cap:

- Number of form fields and file parts.
- Lengths of field names, filenames, and part headers.
- Total request body size.
- Parsing CPU/time and metadata size.
- Temporary file/inode counts.

How each limit is configured varies across servlet containers and multipart libraries. Verify against **your exact deployed stack**; never invent a single Spring property expecting it to govern everything.

### 6.5. Multipart vs. Raw Streaming: Choosing by Problem

| Criterion | Raw `application/octet-stream` | `multipart/form-data` |
|---|---|---|
| Primary data | One file body directly. | One or more parts with form metadata. |
| Metadata | Headers or separate API/session. | Form fields, part headers. |
| Streaming | Can read `ServletInputStream` directly in controller. | May already be spooled before controller depending on resolver. |
| Limits | App raw byte counter + ingress/container. | Multipart parser limits + ingress + app/storage quotas. |
| Main risks | Unbounded reads, cut streams, slow requests. | Temp disk exhaustion, part floods, parser overhead. |
| Best fit | Large object uploads with an explicit protocol. | Traditional form uploads, files alongside small fields. |

For very large files, consider **direct-to-object-storage uploads** using signed URLs or part-based upload sessions. That keeps the app server from proxying multi-GiB payloads, while the API still enforces **permissions, quotas, sessions, completion checks, and lifecycle**.

## 7. Large File Downloads: Never Materialize `byte[]` for the Full Response

Downloads also require streaming. The server must:

1. Authenticate the caller and authorize access to the file.
2. Select a **stable object/version**.
3. Set verified media type, content coding, and ETag/Last-Modified as appropriate.
4. Stream exact bytes from storage to response using a bounded buffer.
5. Handle timeouts/client disconnects and never pretend full delivery when streams drop.

### 7.1. Spring MVC `ResponseEntity<Resource>`

For a stable file on the filesystem:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record DownloadAsset(Path immutablePath, String safeFilename,
                     String strongEtag, MediaType mediaType) {}

@RestController
@RequestMapping("/v1/files")
class FileDownloadController {
    private final DownloadCatalog catalog;

    FileDownloadController(DownloadCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Catalog authenticates principal, checks permissions, returns immutable object.
        DownloadAsset asset = catalog.findReadable(id);
        Resource resource =
                new FileSystemResource(asset.immutablePath());
        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.mediaType())
                .eTag(asset.strongEtag())
                .header("Content-Disposition", disposition.toString())
                .header("Accept-Ranges", "bytes")
                .body(resource);
    }
}
```

`DownloadCatalog` is a **hypothetical service**, not a built-in Spring class. Ensure server-controlled immutable/snapshot paths, accurate metadata, and authorization. With appropriate `Resource` types, Spring MVC's converter **may** support byte ranges, yet you must test your **exact Spring/container version** including preconditions and `If-Range`. Adding `Accept-Ranges: bytes` alone **does not guarantee** the controller actually serves `206` properly.

### 7.2. `StreamingResponseBody` for Explicit Streaming Output

Example for **full-file** downloads without Range implementation:

```java
import java.io.InputStream;
import java.nio.file.Files;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
class FullFileStreamController {
    private final DownloadCatalog catalog;

    FullFileStreamController(DownloadCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/v1/files/current/full")
    ResponseEntity<StreamingResponseBody> download() {
        DownloadAsset asset = catalog.currentReadableImmutable();

        StreamingResponseBody stream = output -> {
            try (InputStream in =
                         Files.newInputStream(asset.immutablePath())) {
                byte[] buffer = new byte[64 * 1024];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n > 0) output.write(buffer, 0, n);
                }
            }
        };

        return ResponseEntity.ok()
                .contentType(asset.mediaType())
                .eTag(asset.strongEtag())
                .body(stream);
    }
}
```

This is **illustrative code** assuming `DownloadCatalog`/`DownloadAsset` as application domain types. Files should be immutable or snapshot-backed. **`StreamingResponseBody` does not automatically produce `206`/`Content-Range` for `Range`**; if the endpoint needs resumption, use a verified Range mechanism or implement compliant partial responses.

In Spring MVC, asynchronous streaming may require tuning **task executors and async timeouts**; many long-running streams pinning worker threads can still exhaust threads even when heap stays flat.

### 7.3. When Should `Content-Length` Be Sent?

When the server knows the exact representation byte count it will transmit, `Content-Length` helps clients track progress and detect truncated responses. Yet if content will be transformed/encoded/compressed en route, or total length is unknown, **never attach a stale `Content-Length`**.

In HTTP/1.1, servers can use appropriate framing when length is unknown upfront. In HTTP/2/3, bodies travel in DATA frames. Either way, **the application must track actually written bytes**, and clients must detect incomplete responses.

### 7.4. "Zero-Copy" Is an Optimization, Not an HTTP Contract

Some servers/OSes provide `sendfile`/zero-copy, cutting copies between user space and kernel for static files. This optimization depends on container, TLS, filesystem, and config; never rely on it as a guarantee that any controller uses 0 bytes of RAM. Bounded-buffer streaming remains the right memory model even without zero-copy.

### 7.5. Never Leak Files via `Range` or HEAD

`Range: bytes=0-0` requests 1 byte, yet still requires **object-level authorization**. `HEAD` or `416 Content-Range: bytes */N` can also disclose file length; metadata must share the exact same access policy as full downloads.

## 8. Java `HttpClient`: Downloading Large Responses Without Buffering in RAM

Java 11+ provides `java.net.http.HttpClient` with several `BodyHandler` options. Choosing the handler directly impacts memory, disk I/O, and when response status is inspected.

### 8.1. Comparing `BodyHandlers`

| Handler | Typical behavior | Key caveats |
|---|---|---|
| `ofByteArray()` | Collects all response content into `byte[]`. | **Unsuitable** for potentially large files. |
| `ofString()` | Builds a `String` from response content. | For small text only; adds decoding/memory cost. |
| `ofFile(path)` | Writes response content to a handler-managed file. | Must verify status and avoid overwriting partial temp data with error/`200` bodies. |
| `ofInputStream()` | Exposes an `InputStream` for incremental reads. | Lets app inspect status/headers before choosing where to write, yet you must **close the stream**. |
| `ofPublisher()` | Exposes a publisher of byte buffers. | Useful with backpressure subscribers; requires managing subscriptions and errors. |
| `discarding()` | Discards response content. | Good when body is unwanted; still check status. |

Never choose a handler just for concise sample code. A `Range: bytes=N-` request can receive **`200 OK` with the whole file** if the server ignores Range or `If-Range` mismatches. `ofByteArray()` can cause a "resume request" to suddenly allocate RAM for the **full file**.

### 8.2. Client Example Downloading a Full Response to a Temp File with a Byte Limit

Java 17+ example:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class BoundedFileDownload {
    private static final long MAX_BYTES = 256L * 1024 * 1024;

    public static long downloadFull(URI uri, Path stagingFile)
            throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream in = response.body()) {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Expected full 200; got " + response.statusCode());
            }

            long declared = response.headers()
                    .firstValueAsLong("Content-Length")
                    .orElse(-1L);
            if (declared > MAX_BYTES) {
                throw new IllegalStateException("Response too large");
            }

            long written = 0;
            try (OutputStream out = Files.newOutputStream(
                    stagingFile,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {
                byte[] buffer = new byte[64 * 1024];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n == 0) continue;
                    if (n > MAX_BYTES - written) {
                        throw new IllegalStateException(
                                "Response exceeded byte limit");
                    }
                    out.write(buffer, 0, n);
                    written += n;
                }
            }

            if (declared >= 0 && declared != written) {
                throw new IllegalStateException("Truncated response");
            }
            return written;
        }
    }
}
```

**Intentional limitations of this example:** this is a **full download**, lacking resume, redirects, checksums, error cleanup, and verification that the response truly used identity coding. `stagingFile` must be an **application-generated and controlled** path, never a header filename. Publish only after hash/format/quota/integrity checks pass.

`ofInputStream()` lets the application inspect status before copying. Yet it does not automatically solve timeouts, idle connections, cancellation, disk quotas, checksums, or intermediary transformations.

### 8.3. Streaming Does Not Eliminate Disk-Full Failures

`Files.newOutputStream` can fail when the disk fills up, write permissions change, or storage hardware fails. When that happens:

1. Close the input/body stream to release HTTP connection resources.
2. Close the file stream.
3. Delete or mark the failed temp file.
4. Never record "download completed" metadata.
5. On retry, recompute state from **verified bytes**, not HTTP bytes received.

### 8.4. Resuming with `Range` Must Never Append Based on `2xx` Status

With a temp file holding `N` bytes, request:

```http
GET /files/large.bin HTTP/1.1
Host: api.example.test
Range: bytes=104857600-
If-Range: "large-file-v3"
Accept-Encoding: identity

```

On `206`, parse `Content-Range`, confirm `first == N`, total, validator, and body. On `200`, **restart/re-download the whole representation**; never append to the old file. `416` never proves completion on its own. Inspect headers before choosing write, append, or truncate.

### 8.5. HTTP Error Bodies Can Also Be Large

Even on `400`/`413`/`500` responses, never read an unbounded error body into RAM just for logging. Read at most a few KiB for error diagnostics, then close the stream. Redact tokens, PII, signed URLs, and file bytes from logs.

## 9. Spring WebFlux: Backpressure, `DataBuffer`, and Codec Limits

Spring WebFlux uses reactive streams, fitting workloads with many concurrent I/O streams where you want to avoid **pinning one blocking thread per stream**. However, reactive does not automatically mean "zero buffering."

### 9.1. Why Can `Mono<byte[]>` / `Mono<String>` Still OOM?

If a controller aggregates the entire body with `collectList()`, `DataBufferUtils.join(...)`, or decodes into a giant object, it still holds all bytes in RAM. Returning `Mono` or `Flux` does not change the reality of **buffering the full body**.

Some codecs enforce in-memory buffer limits and throw `DataBufferLimitException` when exceeded. `maxInMemorySize` configures **those codec/buffering operations**, not a universal cap for all raw streaming routes.

### 9.2. `Flux<DataBuffer>` Streams Must Be Consumed Under Control

Conceptual diagram:

```mermaid
flowchart LR
    A["Network DATA/body bytes"] --> B["Flux<DataBuffer>"]
    B --> C["Check accumulated byte limit"]
    C --> D["Backpressure-aware file/storage writer"]
    D --> E["Finalize, validate, commit"]
```

A proper reactive pipeline must:

- Check **total bytes read**, not just `Content-Length`.
- Stream to disk/object storage at actual consumer pace.
- Never `collectList` whole files or build unbounded queues.
- Manage **`DataBuffer` release/retain** per API contract, including errors, cancellation, and discards.
- Never block the Netty event loop with `Files.write`, virus scanning, JDBC, or heavy CPU work.
- Clean up temp files when the publisher cancels or errors.

### 9.3. `DataBufferUtils.write` Does Not Complete Your Upload Policy

Spring provides `DataBufferUtils.write(...)` to drain a publisher into a file/stream. Still, implementers must design:

1. Limits on total bytes **flowing through** the pipeline.
2. Proper `DataBuffer` ownership and release.
3. Cancellation/error handling and temp-file cleanup.
4. Writes bounded by quotas, timeouts, and backpressure.
5. Checksum/content-type/virus checks, permissions, and safe object publication.

Something like `request.getBody().collectList()` is never safe streaming just because the source is `Flux<DataBuffer>`.

### 9.4. What Is Backpressure?

If a writer persists to disk at 10 MiB/s while the inbound stream pushes at 100 MiB/s, the system must **slow down upstream** or bound queues so data does not pile up in memory.

Backpressure lets downstream signal consumption capacity, yet:

- It does not replace disk quotas.
- It does not stop malicious clients from sending very slowly (*slow uploads*).
- It does not automatically limit object size.
- It does not guarantee every upstream connector/proxy propagates backpressure end-to-end.
- It does not remove cleanup duties when clients disconnect.

### 9.5. Know Where Work Is **Blocking**

| Task | Risk on reactive event loop | Mitigation |
|---|---|---|
| Reading/writing files with blocking streams | Event loop stalls. | Use appropriate APIs or a dedicated blocking-I/O scheduler. |
| CPU-heavy virus scanning | Starves other active streams. | Offload to bounded worker/resource pool. |
| Whole-file SHA-256 hashing | CPU cost scales with bytes, though RAM stays small. | Limit concurrency; compute incrementally while streaming. |
| Synchronous database calls | Blocks request path. | Use reactive drivers/adapters or isolate appropriately. |
| Materializing `byte[]`/`String` from body | RAM still grows with file size. | Stream and bound aggregate sizes. |

Choose Spring MVC or WebFlux based on infrastructure, storage type, thread/concurrency strategy, and operational skills. There is no blanket requirement to rewrite a system as reactive solely to transfer large files; properly bounded Servlet streaming works well too.

## 10. Range, `206`, and Resumption Cut Bandwidth on Large Downloads

For interrupted large downloads, `Range` avoids re-fetching verified bytes. Yet it does not **eliminate memory limits** if the client still uses `BodyHandlers.ofByteArray()` or the server buffers whole responses.

### 10.1. Calculating a Realistic Slice

Suppose a selected representation is **1,048,576,000 bytes** (1,000 MiB). The client already persisted the first **524,288,000 bytes** (500 MiB). The first missing byte sits at offset 524,288,000.

```http
GET /files/big.iso HTTP/1.1
Host: api.example.test
Range: bytes=524288000-
If-Range: "iso-v4"
Accept-Encoding: identity

```

If the validator matches, a range-capable server can return:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 524288000-1048575999/1048576000
Content-Length: 524288000
ETag: "iso-v4"

[524288000 bytes of the same selected representation]
```

The client must **stream the remaining 500 MiB straight to the exact offset**, never holding all 500 MiB in RAM. `Content-Length` reflects the **current response content** length; `Content-Range` reflects total representation length.

### 10.2. When the File Changes Between Requests

When `If-Range` mismatches, the server ignores Range and typically returns full `200`. The client **must not append the full response to the old file**; it must create a fresh temp file for the new representation. Strong ETags must reflect the exact selected representation, never merely filename or size when bytes can change.

### 10.3. When the Server Returns `416`

For an `N`-byte file, `Range: bytes=N-` has no bytes left to serve. `416` may carry `Content-Range: bytes */N`. The client must not immediately declare the download complete solely because local file length also equals `N`; the file might hold gaps, duplicate bytes, or another version's data. Verify **validator, byte coverage, and integrity**.

### 10.4. A `206` Can Still Break Mid-Transfer

Headers may advertise 500 MiB, yet the connection drops after 300 MiB arrive. Never advance checkpoints by **expected** bytes. Keep only persisted and verified slices, and resume from the actual missing offset. An already-committed `206` cannot switch to `500` mid-body.

### 10.5. Multiple Intervals and `multipart/byteranges`

```http
Range: bytes=0-99,100000-100099
```

The server may return `206` with `Content-Type: multipart/byteranges; boundary=...`, each part carrying `Content-Range`. The body includes **MIME boundaries/headers**, not merely 200 payload bytes. If a downloader only handles one contiguous prefix, request **a single range** instead of complicating it with multipart.

### 10.6. Streaming Through Object Storage and CDNs

A CDN might pull the whole object from origin before serving Range to clients; a reverse proxy might buffer responses; object storage may serve Range natively. To see where memory and egress actually flow:

- Check proxy **request/response buffering** configuration.
- Inspect final response headers and actual transmitted bytes.
- Verify HTTP caching, ETags, `Vary`, and content coding when caching partials.
- Measure disk/network I/O at both origin and edge.
- Test end-to-end rather than only calling controllers directly.

### 10.7. Never Mistake a Tiny Range for Tiny System Cost

`Range: bytes=0-0` returns 1 byte yet still incurs authentication, rate limiting, cache lookup, TLS/connection setup, and potentially random I/O on a huge object. Thousands of 1-byte ranges constitute a **range flood**. Servers must limit request/range counts and resource cost, not just response `Content-Length`.

## 11. Budgeting RAM, Temp Disk, Bandwidth, and Concurrency

Streaming removes linear memory scaling by **file size**, yet leaves concurrency and resource-hold duration to manage.

### 11.1. Capacity Example for 100 Concurrent Uploads

Suppose a system permits:

- Max upload file: **100 MiB**.
- Max **100 concurrent uploads**.
- **64 KiB** app buffer per upload.
- Multipart spooling or raw upload staging on temp disk.

**Memory for just those 100 buffers:**

\[
100\times 64\ \mathrm{KiB} = 6\,400\ \mathrm{KiB}
\approx 6{,}25\ \mathrm{MiB}.
\]

**Temp disk space if all 100 uploads approach the limit simultaneously:**

\[
100\times 100\ \mathrm{MiB}=10\,000\ \mathrm{MiB}
\approx 9{,}77\ \mathrm{GiB}.
\]

Thus, RAM for those buffers is only a few MiB, while temp disk can require **nearly 10 GiB plus overhead**—on top of server buffers, TLS, threads, metadata, pending uploads, and staging.

If `/tmp` has only 4 GiB, the system runs out of disk **even though the endpoint never called `readAllBytes()`**.

### 11.2. Concurrency Limits Are More Than Thread Limits

In a blocking model, one upload worker thread can pin:

- A long-lived client connection for minutes or hours.
- Socket buffers and TLS state.
- A file descriptor.
- A temporary file and inode.
- A virus-scan or decompression session.
- A DB connection if transactions are held open improperly.
- A thread-pool or queue slot.

Even WebFlux—without one thread per connection—still pins all those remaining resources. **Never hold a database transaction open while a client uploads gigabytes** when you can decouple object storage from committing metadata afterward.

### 11.3. Bandwidth and Upload Duration

At a sustained **5 MiB/s**, a **100 MiB** file ideally takes:

\[
100\ \mathrm{MiB} / (5\ \mathrm{MiB/s})=20\ \mathrm{s}.
\]

That is **pure transfer time at constant throughput**, excluding RTT, TLS, retransmissions, congestion, scanning, and storage I/O. If a client trickles at **10 KiB/s**, the same file takes hundreds of times longer, pinning resources.

Configure **idle timeouts**, **total duration budgets**, and where suitable **minimum sustained throughput** or slow-client policies—while avoiding unfairly kicking legitimate users on slow mobile links. No single threshold fits all regions and networks.

### 11.4. Four Complementary Quota Types

| Quota type | Example policy | Target |
|---|---|---|
| Per-object | Max 100 MiB per file. | Blocks single oversized files. |
| Per-request | Max 110 MiB total multipart body. | Blocks accumulated parts. |
| Per-tenant | Max 10 GiB stored total. | Prevents one tenant exhausting storage. |
| In-flight | Max 4 active uploads per user. | Keeps concurrency within budget. |

Add egress quotas, requests/sec limits, timeouts, decoded-byte caps, and part-count caps as needed. The numbers above are **illustrative policies**, not defaults or universal recommendations.

### 11.5. Preflight Reservation and Cleanup

For large uploads, use an upload-session setup step:

```text
POST /v1/upload-sessions               → check auth/quota, issue upload ID
PUT  /v1/upload-sessions/{id}          → stream bytes/chunks into staging
POST /v1/upload-sessions/{id}/complete → verify checksum, commit
DELETE /v1/upload-sessions/{id}        → cancel and clean up
```

This is an **illustrative application contract**, not a mandatory HTTP resumable-upload standard. Sessions require expiration, idempotency, permissions, storage quotas, and verification that all chunks match one object/version.

### 11.6. Direct-to-Object-Storage Uploads

An effective architecture:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application API
    participant S as Object storage
    C->>A: Request upload session / auth & quota
    A-->>C: Session + upload URL / part spec
    C->>S: Upload bytes directly per session
    S-->>C: Storage response / part identifiers
    C->>A: Request complete with manifest
    A->>S: Verify object / parts / size / checksum
    S-->>A: Metadata verified
    A-->>C: Committed object ID / status
```

The advantage is keeping the app server out of multi-GiB proxying, yet **never let the client self-assert "upload finished"** based solely on parts it claims to have sent. The API must verify what object storage actually holds, enforce upload permissions, bucket/key containment, content type, total bytes, and checksums. Never log active signed upload URLs.

### 11.7. Every Queue Must Be Bounded

A server might read a stream into an `ArrayBlockingQueue` with bounded capacity while a writer drains it. Using an unbounded queue when the producer outpaces the consumer still balloons memory even in 64 KiB chunks.

Likewise, a reactive stream using an unbounded `onBackpressureBuffer` simply becomes a **fragmented whole-upload buffer in RAM**. Safe streaming demands **bounded buffering + flow control + cancellation + cleanup**.

## 12. Timeouts and Partial Failures Are Part of the API

### 12.1. Three Failure Phases to Distinguish

1. **Before reading the request body:** server detects oversized `Content-Length`, bad auth, or malformed headers. Can return final `413`/`401`/`400` early.
2. **While reading the request body:** actual bytes exceed limit, client disconnects, disk fills, or proxy closes connection. Must discard temp files and roll back metadata.
3. **While sending the response body:** download client disconnects or storage fails after response headers committed. Cannot rewrite the sent status into a fresh JSON error on the same stream.

### 12.2. Never Promise Every Error Becomes an HTTP Status

Suppose the server emits `HTTP/1.1 200 OK` + `Content-Length: 104857600`, streams 20 MiB, and then the source disk fails. The server **cannot rewind and turn the committed response into `500`**. The client observes a truncated body or stream reset and must treat the download as incomplete.

Conversely, if failure happens **before the response starts**, the server can return `500`/`503` or another appropriate status. Logs and correlation IDs should distinguish **pre-commit errors** from **post-commit errors**.

### 12.3. Slowloris, Slow Uploads, and Idle Timeouts

A client dripping headers or body bytes very slowly can pin connections for a long time. Servers/proxies should enforce:

- Header read timeouts.
- Request body idle timeouts.
- Reasonable total request duration or throughput policies.
- Concurrency caps.
- Per-client/per-tenant rate limits.
- Circuit breaking/load shedding when storage overloads.

Tune thresholds on real networks with legitimate users rather than blocking slow mobile networks at arbitrary cutoffs.

### 12.4. Client Cancellation and Cleanup

When a user cancels:

- Stop reading more body bytes and halt decompression CPU work.
- Close network and file streams.
- Cancel or transition the upload session.
- Delete unretained temp files; if resumable, keep `IN_PROGRESS` state with clear TTL/quotas.
- Never publish completed objects or return `READY` metadata until all checks pass.

### 12.5. Retries: GET and POST Have Different Semantics

GET is safe and generally supports bounded retries on network errors. POST uploads can create resources; if the client loses connection after sending all bytes without receiving a response, it **does not know whether the server committed**. Never retry blindly creating duplicate files. Use **idempotency keys**, upload session IDs, status-query endpoints, and idempotent completion contracts.

### 12.6. Byte-Accurate Resumption Depends on Storage State

Suppose a client uploads a file via application-defined chunks. It must know **which parts and checksums** the session persisted, not just how many bytes the socket wrote. For downloads, it must know **which bytes** the local file persisted and verified, not merely the server's `Content-Length`. Both directions need durable state, yet **do not share a single standard `Range` mechanism**.

## 13. Security for Large Files: Beyond Size, Check Content

### 13.1. Filenames Are Untrusted Metadata

A multipart request may attach filenames like:

```text
../../config.yml
C:\Windows\system.ini
report.pdf.exe
file-with-control-characters
```

Never write directly to a filename-derived storage path. Generate a server-controlled object ID or storage key, normalize display metadata, and protect against path traversal, symlink/hardlink races, collisions, and Unicode confusables as needed.

### 13.2. Client-Declared Media Types Can Be Wrong

`Content-Type: image/png` or `filename="photo.png"` **does not prove the bytes are a valid PNG**. Depending on risk level, verify file signatures/formats with safe parsers, run bounded decompression, scan for malware, and enforce format allowlists. Never treat uploads as trusted merely because `Content-Type` looks benign.

### 13.3. Zip Bombs and Decompression Limits

An archive of a few MiB can decompress to GiB/TiB or millions of tiny files. Limiting network body size is not enough; bound:

1. Total decoded bytes.
2. Entry count.
3. Individual entry size.
4. Directory/nested-archive depth.
5. Nested decompression passes.
6. CPU/wall-clock time.
7. Extracted entry paths against **Zip Slip / path traversal**.

Never extract an untrusted archive directly into an application directory with broad write permissions without enforcing these constraints.

### 13.4. Multipart Parsers, Request Smuggling, and Framing

Never parse raw HTTP/1.1 with `split("\\r\\n")` or mix `Content-Length` and `Transfer-Encoding` improperly. Use maintained HTTP servers/parsers, bound headers, and keep proxy/origin framing consistent to prevent request desynchronization/smuggling.

Crafted multipart boundaries/part headers can also overload parsers. Limit **both request size and metadata/part counts**, and rely on maintained libraries.

### 13.5. Sensitive Information and Caching

Downloaded files can hold customer data. `Content-Disposition: attachment` does not prevent caching. Choose appropriate `Cache-Control: private`/`no-store`, keep CDN cache keys/authorization accurate, and never stream bytes before authorization.

Even `Range: bytes=0-0` or `HEAD` can leak sensitive bytes or `Content-Length`/ETags. Size limits are not authorization.

### 13.6. Integrity and Source Trust

When protecting files from corruption:

- Compute SHA-256 over the whole file or per chunk **on the exact specified byte representation**.
- Obtain expected digests from trusted manifests/channels.
- Verify digital signatures or publisher authenticity when anti-tampering is required.
- Never assume an opaque ETag equals MD5/SHA-256.
- Never treat byte count/`Content-Length` as proof of integrity.

In HTTP, RFC 9530 defines `Content-Digest` and `Repr-Digest`, yet you must distinguish **message content** digests from **selected representation** digests. On `206`, a response's digest may cover only the **partial content**, not the full file.

### 13.7. Quotas and Multi-Tenant Fairness

One user could open 100 upload sessions dripping a few bytes per second each, tying up resources without hitting file-size caps. Enforce quotas and rate limits per user/IP/tenant across open sessions, reserved storage, TTLs, and concurrent requests. Never rely on `413` alone to stop DoS.

## 14. Troubleshooting Large File Transfers

### 14.1. Root-Cause Matrix

| Symptom | Likely causes | Inspection / fix |
|---|---|---|
| JVM `OutOfMemoryError` uploading 2 GiB | `readAllBytes()`, `MultipartFile.getBytes()`, body aggregation, or excess buffer copies. | Profile heap; switch to bounded streaming and cap concurrency. |
| Heap looks fine yet pod is OOMKilled | Native memory, direct buffers, thread stacks, container limits, or tmpfs counted in memory limit. | Inspect RSS/container metrics; check whether `/tmp` is disk or memory-backed. |
| Upload gets `413` despite fitting API contract | Ingress/proxy limit lower than app limit, or multipart overhead pushed total over limit. | Find which hop emitted `413`; compare per-file vs. total caps. |
| Upload gets `431` | Request header fields, cookies, or header metadata too large. | Shrink headers, inspect limits; do not confuse with body size. |
| Upload gets `400` on request body | Malformed framing, wrong multipart boundary, truncated request. | Check parser errors and `Content-Length`/`Transfer-Encoding`. |
| Upload gets `408`/timeout | Slow client, idle timeout, reverse proxy/gateway timeout. | Review per-hop timeouts and throughput; consider upload sessions. |
| Client gets no HTTP status | TLS/connection reset mid-upload or before response. | Distinguish transport error from `413`/`500`. |
| Controller never ran yet temp disk grew | Multipart resolver/servlet spooled before controller execution. | Inspect temp directory, multipart parser, and cleanup. |
| Disk full despite small requests | Many concurrent uploads, leaked temp files, multipart part flood. | Quotas, TTL cleanup, session/inode metrics. |
| `MultipartFile.getSize()` small yet disk full | Many parts, concurrent requests, or uncleaned temp files. | Total request/concurrency/storage quotas. |
| Raw streaming endpoint exceeds limit | Checked only `Content-Length`, didn't count actual bytes. | Count inside read loop and abort before writing past cap. |
| Small compressed upload blows up disk | Compression bomb or multi-entry ZIP. | Limit decoded bytes, ratio, entries, recursion/time. |
| Download returns `200` yet file is short | Truncated response stream, client disconnect, post-commit storage error. | Check byte count, `Content-Length`, checksum, transport logs. |
| Download RAM scales with file size | `Files.readAllBytes()` or `ofByteArray()`. | Use `Resource`/`StreamingResponseBody`/`ofInputStream()`. |
| Resumed download corrupted | Appended `200`, shifted `Content-Range`, or switched ETag/coding. | Branch on status; validate offset/validator/hash. |
| `206 multipart` saved as binary file | Failed to parse MIME parts. | Check `Content-Type: multipart/byteranges`. |
| `Range` GET returns `200` | Server ignored Range, `If-Range` mismatched, or edge policy. | Treat as full response; trace responding hop. |
| `416` on resume | Offset past resource length or range set rejected. | Inspect `Content-Range: bytes */N`, validator/coverage. |
| Spring WebFlux throws `DataBufferLimitException` | Codec buffered/deserialized too many bytes in memory. | Stream `DataBuffer`s; check `maxInMemorySize`/body handling. |
| WebFlux leaks memory after cancel | `DataBuffer` not released/discarded properly. | Check buffer ownership/cancellation and run leak detection. |
| High CPU on small multipart | Excessive parts, boundary/metadata parsing, or antivirus. | Cap part count; profile parser and concurrency. |
| Temp file written yet no valid object exists | Commit/scan error or inconsistent cleanup. | Separate `STAGING` vs. `READY`; transactional metadata/publish. |
| No origin logs yet client sees `413` | WAF, gateway, or CDN rejected upstream. | Trace edge/proxy logs and correlation IDs. |
| File stored accurately yet unauthorized user can access | Missing authorization before read/write. | Check ACLs, tenant/object authorization, and audit logs. |

### 14.2. Systematic Debugging Sequence

1. **Identify direction:** upload request content or download response content?
2. **Map hops:** client → CDN/WAF → ingress → servlet/Netty → controller → storage.
3. **Inspect actual final status**; if absent, mark as transport failure.
4. **Check `Content-Length`/framing**, without trusting headers as true byte counts.
5. **Inspect byte counters:** inbound bytes, decoded bytes, stored bytes, outbound bytes.
6. **Check RAM/RSS, native buffers, disk space/inodes, and concurrency.**
7. **Trace framework path:** multipart resolver, Spring MVC converter, or WebFlux codec?
8. **Verify auth/quotas** at request start and during streaming.
9. **Verify object lifecycle:** were temp files leaked or published prematurely?
10. **Verify integrity:** checksum, validator, coding, and partial coverage if resumed.

### 14.3. What Should Structured Logs Capture?

Example **application-defined log**:

```text
requestId=req-1011
method=POST
route=/v1/uploads/raw
principalBucket=tenant-7
declaredContentLength=104857600
actualBytesRead=83886080
decodedBytes=83886080
temporaryStorageKey=redacted-id
uploadLimitBytes=104857600
outcome=CLIENT_DISCONNECTED
stagingCleanup=SUCCESS
requestDurationMs=18432
responseStatus=NONE
```

`responseStatus=NONE` is an **application log marker** indicating no final status was observed, **not a standard HTTP status**. Record `actualBytesRead` only when measured; never copy tokens, file contents, signed URLs, or sensitive raw filenames into logs.

### 14.4. Suggested Metrics

| Metric | Meaning |
|---|---|
| `uploads_in_flight` | Active uploads. |
| `upload_bytes_received_total` | Total actual request body bytes read. |
| `upload_rejected_total{reason=...}` | Breakdown by `413`, auth, quota, parser, storage failures. |
| `staging_disk_bytes` | Scratch disk space currently occupied. |
| `staging_file_count` | Temp file/inode count. |
| `upload_duration_seconds` | Distribution of completion or failure durations. |
| `download_bytes_sent_total` | Bytes actually transmitted (at the observable hop). |
| `download_aborted_total` | Interrupted streams or client cancellations. |
| `multipart_parse_failures_total` | Multipart parsing/limit failures. |
| `decompression_rejected_total` | Rejected due to decoded bytes/ratio/entries/time. |

These metric names are suggestions, **not mandatory Spring or Prometheus names**. Never put high-cardinality user IDs or filenames in metric labels; place correlation IDs in protected tracing/logs instead.

## 15. Testing Boundaries and Mid-Stream Failures

Testing with one small file returning `201` is insufficient. Memory and disk bugs usually surface only under **concurrency**, right at **size-limit boundaries**, or when **networks/disks fail mid-stream**.

### 15.1. Upload Test Suite

| Test | Input | What to confirm |
|---|---|---|
| Empty file | 0 bytes | Accepted or rejected per contract, never defaulting to `413`. |
| Under limit | Limit - 1 byte | Processed per policy, no OOM. |
| Exact limit | Limit bytes | Accepted if contract uses `≤`. |
| 1 byte over limit | Limit + 1 byte | Rejected; object not published. |
| `Content-Length` over limit | Early header | Caught early; response/connection handled cleanly. |
| Missing `Content-Length` | Body sent with valid framing | Byte counter still blocks over-limit payload. |
| Low declared length, malformed body | Framing conflict | Standard parser rejects/closes safely; no bypass. |
| Interrupted body | Client closes stream early | Temp cleanup or partial session per policy. |
| Multipart file at limit + fields | Body exceeds per-request limit | Distinguishes per-file from total multipart caps. |
| Multipart with thousands of fields | Many tiny parts | Part count/metadata/time limits trigger. |
| High-ratio ZIP | Few compressed bytes, huge decoded output | Blocks decoded size/time/entry count. |
| Disk full mid-upload | Storage write fails | Does not publish; cleans up and logs error. |
| 100 parallel uploads | At concurrency quota | No RAM/disk exhaustion; backpressure/rate limits hold. |
| Unauthorized caller | Bad token or wrong tenant | No unauthorized writes/commits. |
| Path traversal filename | `../...` | Never writes outside storage root. |
| Duplicate upload retry | Client loses response after complete | Idempotency/session prevents duplicate objects. |

### 15.2. Download Test Suite

| Test | Input | What to confirm |
|---|---|---|
| Full GET on large file | Multi-GiB file | RAM does not scale linearly with file size. |
| HEAD | Metadata only | Accurate headers, zero body bytes sent. |
| Slow download client | Client reads very slowly | Bounded buffers; no unbounded memory buildup. |
| Client disconnects mid-stream | Closes socket after N bytes | Server cleans up, logs real bytes, never fabricates new status. |
| `Range: bytes=0-99` | 1,000-byte file | If supported, `206` with exact 100 bytes and `Content-Range`. |
| `Range: bytes=900-1200` | 1,000-byte file | Clamped to 999; no out-of-bounds read. |
| `Range: bytes=1000-` | 1,000-byte file | `416` or fallback per semantics. |
| `If-Range` matching strong ETag | Resume | Partial of the exact same version. |
| Stale `If-Range` | File updated | Full `200`; client does not append. |
| Gzip vs. identity | Same URL, differing byte lengths | Never splices different selected representations. |
| Multi-range | Two non-contiguous intervals | Valid MIME parts/overhead if supported. |
| Disk/network failure post-headers | Stream cut | Client detects error/truncated body; never commits. |
| CDN/proxy buffering enabled | Large file through edge | Inspect per-hop disk/RAM, latency, headers. |
| Private file + Range | Caller lacks ACL | Leaks neither bytes, ETag, nor length. |

### 15.3. Testing Uploads with `curl`

Example hypothetical endpoint at `localhost:8080` and self-owned test file:

```bash
curl --http1.1 \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @./sample.bin \
  -D - \
  'http://localhost:8080/v1/uploads/raw'
```

`--data-binary @...` sends file bytes as request content. It **does not force chunked transfer** or bypass server quotas. Note that shell commands adding `Authorization` can expose tokens; never share tokens in outputs/logs.

Multipart:

```bash
curl --http1.1 \
  -F 'description=Quarterly report' \
  -F 'file=@./sample.bin;type=application/octet-stream' \
  -D - \
  'http://localhost:8080/v1/uploads/form'
```

`-F` builds a multipart form body, so **total request body exceeds file size**. Never manually set `Content-Type: multipart/form-data` omitting the boundary; let curl supply matching header and boundary.

### 15.4. Generating Test Files of Exact Known Size

On systems with `dd` and appropriate byte sources:

```bash
dd if=/dev/zero of=./sample-1mib.bin bs=1048576 count=1
```

This creates **1 MiB of zero bytes**, handy for size-limit tests, though **not representative of high-entropy files or valid PDF/PNG structures**. Use varied fixtures when testing compression/format checks.

On PowerShell, you can use test code to stream bounded bytes, though never generate multi-GiB files on production machines or shared temp disks. Run near-quota tests in an **isolated resource-bounded environment**.

### 15.5. Boundary Testing Around Exact Byte Caps

For a 32 MiB policy:

```text
N = 33554432 bytes
Case A: N - 1 = 33554431 bytes → valid size
Case B: N     = 33554432 bytes → valid if policy uses <= N
Case C: N + 1 = 33554433 bytes → exceeds limit
```

For multipart, verify whether the test targets the **file part limit** or **total request body limit**. A 32 MiB file part plus part headers will exceed a **32 MiB total request limit**; that is not a math bug in `MultipartFile`, but a quota design omitting multipart overhead.

### 15.6. Observing Streaming Memory Usage

Measure heap/RSS while:

1. Uploading a 1 MiB file.
2. Uploading a 100 MiB file.
3. Uploading a 1 GiB file in a permitted environment.
4. Running multiple concurrent uploads.

If memory scales nearly linearly with file size, whole-body buffering still exists at some layer. Yet never rely on Java heap alone: **tmpfs, native buffers, socket buffers, and mapped files** consume memory outside the JVM heap.

### 15.7. Testing Early `413` with `Expect: 100-continue`

Where the HTTP stack/client supports it, test large requests with `Expect: 100-continue` to confirm the server rejects from headers before body transfer. Still test the case where the client **sends the body anyway after its wait timeout**, and never rely solely on `100` to protect the service.

### 15.8. Testing Failures After Headers Commit

Configure a test download server to send `200` and intentionally abort the stream mid-transfer. The client must recognize the **incomplete file**, rather than trusting `Content-Length` or `200` alone. The server must clean up and never inject JSON `500` inside the binary response.

## 16. Practice Scenarios with Answers

### Exercise 1 — Why Is `readAllBytes()` Dangerous?

A controller calls `request.getInputStream().readAllBytes()` on a 2 GiB upload. What issues arise?

**Answer:** The entire body is loaded into one `byte[]`, scaling heap usage with file size and risking OOMs or Java array limits. Use fixed buffers, streaming, and bounded byte counters.

### Exercise 2 — 64 KiB Buffer for a 3 GiB File

A program uses a 64 KiB buffer, reading until EOF and writing incrementally. Does it need a 3 GiB array?

**Answer:** No. The 64 KiB array is reused; RAM for that buffer stays constant regardless of file size. Still, buffers in other layers plus storage and concurrency costs remain.

### Exercise 3 — Concurrency and RAM

20 concurrent uploads each use a 64 KiB buffer. How much RAM do those buffers occupy?

**Answer:** **1,280 KiB ≈ 1.25 MiB**, excluding native memory, TLS, threads, framework overhead, and storage buffers.

### Exercise 4 — Temp Disk Quota Across 100 Uploads

Each upload can spool 100 MiB to temp disk, up to 100 concurrent uploads. Roughly how much worst-case file space is needed?

**Answer:** **10,000 MiB ≈ 9.77 GiB**, before metadata and overhead. Streaming does not eliminate disk quotas.

### Exercise 5 — MiB vs. MB

A limit states "100 MiB." Exactly how many bytes is that?

**Answer:** **104,857,600 bytes**. Never confuse with 100 MB = 100,000,000 bytes.

### Exercise 6 — File Part vs. Total Multipart Request

A file part is exactly 100 MiB, and the form adds description, headers, and boundaries. Is the total multipart request 100 MiB?

**Answer:** Usually **more than 100 MiB**. Maintain separate per-file and total-request limits accounting for overhead.

### Exercise 7 — Small Enough `Content-Length`

A request declares `Content-Length: 10 MiB` on an endpoint capped at 20 MiB. May runtime byte checks while reading be skipped?

**Answer:** No. Always verify actual bytes read, framing, decoded size, and storage quotas; headers never replace runtime limits.

### Exercise 8 — Missing `Content-Length`

A valid HTTP request does not declare content length upfront. Can the server still stream safely?

**Answer:** Yes, if the parser resolves framing and the app **counts bytes per chunk**, aborting if the cap is exceeded, alongside timeouts and quotas.

### Exercise 9 — `413` vs. `416`

A POST upload exceeds a 100 MiB body limit. Think `413` or `416`?

**Answer:** **`413 Content Too Large`** for oversized request content. `416` belongs to GET byte-range requests that cannot be satisfied.

### Exercise 10 — What Does `431` Mean?

A request carries 500 very long header fields with a 1 KiB body. Which status fits?

**Answer:** **`431 Request Header Fields Too Large`** when header fields exceed limits, not because the file body is large.

### Exercise 11 — Does Chunked Mean the App Streams?

An HTTP/1.1 client sends `Transfer-Encoding: chunked`. Is the Spring controller guaranteed not to buffer the whole request?

**Answer:** No. Chunked is only transfer framing; a proxy, multipart parser, or framework may buffer upstream of the controller.

### Exercise 12 — HTTP/2 DATA Frames

HTTP/2 delivers 20 DATA frames for a file. Does that mean the app handled exactly 20 chunks or ranges?

**Answer:** No. DATA frames are transport framing, independent of application chunks, multipart parts, or HTTP byte ranges.

### Exercise 13 — `Expect: 100-continue`

A client sends large headers with `Expect: 100-continue` and the server returns `100 Continue`. Has the upload succeeded?

**Answer:** Not yet. `100` only permits sending the request content; a final response still follows body processing, auth, and storage.

### Exercise 14 — Decompression Blowup

A client sends a 10 MiB gzip body that expands to 2 GiB. Does a 100 MiB request-byte limit protect storage?

**Answer:** Not enough. You also need caps on **decoded bytes**, expansion ratio, CPU/time, and output storage.

### Exercise 15 — ZIP Bomb

A 5 MiB ZIP contains 1 million entries upon extraction. Even if decoded byte count stays under limit, what else is at risk?

**Answer:** File/inode counts, CPU, path traversal, nested archives, and metadata overhead. Bound **entry count, depth, and time** and guard against Zip Slip.

### Exercise 16 — `MultipartFile.getBytes()`

A Spring MVC controller receives `MultipartFile` and calls `getBytes()` on a 500 MiB file. Why is this risky?

**Answer:** It materializes the entire file part in a single heap array, even if the multipart parser spooled it to disk. Stream it or transfer safely with size/quota checks.

### Exercise 17 — Already Spooled `MultipartFile`

The controller receives `MultipartFile` with flat RAM usage. Can you conclude the upload used zero disk space before the controller?

**Answer:** No. The servlet/container may have spooled the part to **temporary disk**, which requires monitoring and quotas.

### Exercise 18 — `file-size-threshold`

A configuration sets a tiny multipart threshold. That saves RAM, yet increases what?

**Answer:** Increases **disk spooling**, I/O, temp-file counts, and scratch quota usage. Does not replace max-file or max-request limits.

### Exercise 19 — Does `transferTo()` Protect Paths?

Code calls `file.transferTo(uploadRoot.resolve(file.getOriginalFilename()))`. Is that safe?

**Answer:** No. Original filenames are untrusted and risk path traversal/collisions. Generate server-controlled storage keys and validate metadata.

### Exercise 20 — Controller Bypassed on Failed Upload

Spring MVC controller logs show nothing, yet temp disk spiked before the request failed. Where did it happen?

**Answer:** The multipart resolver/servlet, ingress, or proxy may have read/spooled before the controller method executed. Inspect every hop.

### Exercise 21 — `BodyHandlers.ofByteArray()`

A Java client tries to fetch the remaining 10 MiB, yet the server ignores `Range` and returns 5 GiB in full. What risk does `ofByteArray()` pose?

**Answer:** High OOM risk because the client tries to buffer the full response in RAM. Use a streaming handler, branch on `200`/`206`, and enforce quotas.

### Exercise 22 — `ofInputStream()` and Status

A Java `HttpClient` uses `ofInputStream()`. What is its main benefit for resumable downloads?

**Answer:** It allows inspecting status/headers before choosing to stream to a fresh file or write at an offset, instead of buffering whole bodies in RAM. Still requires closing streams and checking integrity.

### Exercise 23 — `ResponseEntity<Resource>`

Spring MVC returns `FileSystemResource`. Is every Spring version guaranteed to handle `If-Range` and multi-range identically?

**Answer:** Never assume so. Test against your exact Spring/container/proxy versions and resource types for status, validators, and headers.

### Exercise 24 — `StreamingResponseBody` and `Range`

A controller uses `StreamingResponseBody` to stream the full file. A client sends `Range: bytes=400-`. Does the controller automatically return `206`?

**Answer:** Not automatically just because it streams. Supporting partial downloads requires explicit Range handling or a Range-capable endpoint.

### Exercise 25 — Failure After Response Commit

A server emits `200 OK` and then hits an I/O error after 20 MiB of a 100 MiB file. Can it change the status to `500` mid-body?

**Answer:** No. Status is already committed. The client must detect a truncated stream; the server logs and cleans up per transport failure.

### Exercise 26 — `Range` Does Not Fix Buffer-All

A client sends `Range` to fetch the remaining 500 MiB and uses `BodyHandlers.ofByteArray()`. Is memory guaranteed bounded?

**Answer:** No. Even a `206` response can still buffer 500 MiB into an array. Read and write incrementally via streams.

### Exercise 27 — Range Starting at the Last Byte

A 1,000-byte file; client sends `Range: bytes=999-`. If served, how many bytes are in the slice?

**Answer:** **One byte**, at offset 999.

### Exercise 28 — Range Starting at Total

A 1,000-byte file; client sends `Range: bytes=1000-`. What response fits if the server rejects unsatisfiable ranges?

**Answer:** `416 Range Not Satisfiable`, typically with `Content-Range: bytes */1000` if total is known. The server may also ignore Range and return full `200`.

### Exercise 29 — `206` with `Content-Length` Smaller Than Total

A `206` carries `Content-Range: bytes 400-999/1000` and `Content-Length: 600`. Is that wrong for a 1,000-byte file?

**Answer:** No. `Content-Length` measures the 600-byte **response body**; total representation length is 1,000.

### Exercise 30 — `200` on Resume

A client saved 400 bytes of v7 and receives `200` full v8 after an `If-Range` mismatch. May it append onto v7?

**Answer:** No. Replace the temp file with the new full representation; never splice two versions.

### Exercise 31 — Content Coding and Offsets

Byte range `400-` is applied to a gzip representation while the client saved decompressed bytes. Can decompressed offsets resume gzip?

**Answer:** No. Ranges apply to the content-encoded selected representation; offsets must match the exact byte representation.

### Exercise 32 — Sparse File

A parallel downloader fetches the final chunk first so file length hits total while a middle chunk is missing. May it publish as complete?

**Answer:** No. Verify **range coverage** or chunk manifests, never total file length alone.

### Exercise 33 — WebFlux `collectList()`

A WebFlux controller takes `Flux<DataBuffer>` and calls `collectList()` on a 3 GiB body. Is that truly bounded streaming?

**Answer:** No. It collects all buffers before processing; RAM grows with body size.

### Exercise 34 — Does Backpressure Replace Disk Quotas?

A writer is slow and the reactive pipeline supports backpressure. Can the system drop file-size and temp-disk limits?

**Answer:** False. Backpressure regulates flow rate and queues; it does not bound total bytes, duration, or disk capacity.

### Exercise 35 — Buffer Count Does Not Tell the Whole RSS Story

An app holds 100 buffers of 64 KiB yet the pod gets OOMKilled. Was the 6.25 MiB math wrong?

**Answer:** Not necessarily. 6.25 MiB covers only those buffer arrays; native/direct buffers, threads, TLS, tmpfs, frameworks, and other allocations also consume memory.

### Exercise 36 — Request with Many Parts

A multipart request has 10,000 file parts of 1 KiB each. Does `max-file-size=10MB` stop abuse?

**Answer:** No. You also need limits on **part count, total request, temp files, metadata, and CPU/time**.

### Exercise 37 — Disk Full Mid-Upload

A server receives all 100 MiB off the network yet only writes 90 MiB before disk fills. May it return `201 Created`?

**Answer:** No, when the contract requires creating a complete object. Handle storage failures, clean up, and never publish incomplete files.

### Exercise 38 — Upload Retry After Lost Response

A client POSTs a file, the server saves it, and the response is lost. What is the risk of blindly retrying POST?

**Answer:** Creating duplicate resources or repeated side effects. Use idempotency keys, upload sessions/status queries, or safe retry contracts.

### Exercise 39 — Private File and HEAD

An unauthorized caller sends HEAD and receives `Content-Length`/ETag. Is there an issue?

**Answer:** It can leak sensitive metadata. Enforce object-level authorization consistently on GET, HEAD, and Range.

### Exercise 40 — Hash Differs from ETag

A server returns `ETag: "object-version-123"`. Can the client treat that string as the whole-file SHA-256 for integrity verification?

**Answer:** No. ETags are opaque validators, not automatically hashes. Use a clearly defined checksum/digest from a trusted source.

## 17. Checklist for Streaming and Size-Limit Implementation

| Question to answer | Desired state |
|---|---|
| Does the endpoint accept raw body or multipart? | Clear contract and byte boundaries defined. |
| Are per-file and total-request limits distinct? | Yes, accounting for multipart overhead. |
| Are MiB/MB units consistent? | Consistent across API docs, config, and tests. |
| Do ingress/WAF/CDN have aligned body/header limits? | No unexpected rejections ahead of the contract. |
| Do Servlet/Netty/multipart parsers enforce limits? | Yes, not checked solely inside the controller. |
| Checked `Content-Length` early when present? | Yes, while **never trusting headers over byte counters**. |
| Is there a byte counter during streaming? | Yes, preventing cap bypass and integer overflow. |
| Avoided reading whole bodies into `byte[]`/`String`? | Never done for potentially large files. |
| Removed or strictly bounded `getBytes()`/`readAllBytes()`? | Eliminated on large-file code paths. |
| Are buffer sizes bounded? | Yes, e.g., 64 KiB tuned via I/O profiling. |
| Are producer/consumer queues bounded? | Yes, with flow control/backpressure. |
| Is concurrency capped? | Capped per user/tenant/service and storage capability. |
| Are temp disk quotas enforced? | Yes, monitoring bytes and inodes. |
| Does temp directory enforce permissions and cleanup? | Yes, including crashes, timeouts, and cancellations. |
| Checked decoded sizes for gzip/ZIP? | Yes, plus ratio, depth, entries, and CPU limits. |
| Validated content type/format safely? | Yes, matched to trust/risk profile. |
| Avoided using original filenames as paths? | Server-generated storage keys only. |
| Enforced request duration and idle timeouts? | Tuned for real networks and workloads. |
| Avoided holding DB transactions open during huge uploads? | Decoupled where design permits. |
| Distinguished `413`/`431`/`408`/`429`/`416`? | Yes, never guessing status codes. |
| Distinguished missing final HTTP status? | Yes, handling transport errors separately. |
| Handled disk-full failures mid-body? | Never publishes incomplete objects. |
| Clear status/metadata while upload processes? | `STAGING`/`READY` or session lifecycle. |
| Idempotency for upload retries? | Yes, whenever POST/complete may be retried. |
| Verified Spring multipart config on deployed version? | Tested size, part count, and temp disk. |
| Managed WebFlux `DataBuffer` release/cancel cleanly? | Yes, without aggregating entire bodies. |
| Downloads use `Resource`/streaming instead of `byte[]`? | Yes for large files. |
| Do downloads need `Range`? | If so, tested `206`/`416`/`If-Range` per spec. |
| Clients use streaming/file handlers for large downloads? | Yes, never unbounded `ofByteArray()`. |
| Clients branch on `200`/`206`/`416` on resume? | Yes, never appending full `200`. |
| Accurate response `Content-Length`/`Content-Range`/coding? | Matches selected representation. |
| Verifies byte count/integrity after transport failures? | Yes, never trusting headers alone for delivery. |
| Verifies checksums when required by contract? | Yes, from trusted sources over exact bytes. |
| Object-level authorization before bytes/metadata? | Enforced on GET/HEAD/Range and uploads. |
| Proper cache policies for private files? | Zero leaks through CDNs/proxies. |
| Validated redirects and signed URLs? | Never forwards secrets to untrusted hosts. |
| Tested concurrency, OOM, temp disk, and duration? | Tested in resource-constrained environments. |
| Observability for real bytes, RSS, disk, and status? | Metrics/traces/logs without leaking sensitive data. |

## Summary

**Streaming handles files in small slices rather than holding whole files in RAM.** Yet it solves only part of the problem: systems must also bound **total bytes, concurrent requests, duration, decoded sizes, temp disk usage, and parser abuse**. `Content-Length`, chunked transfer, and HTTP/2 DATA frames are framing/transport details, **not proof that an application is streaming**.

On the **upload** side, distinguish raw bodies from `multipart/form-data`: Servlet multipart parsers may spool files to disk **before the controller executes**. On the **download** side, pick an appropriate `Resource` or streaming output; **never assume full-file streaming automatically handles `Range`**. During resumption, `206`/`Content-Range` with validators puts bytes at the right offsets; `200` must be treated as a full response; `416` does not prove completion by itself.

**A safe file-transfer system must bound, observe, verify, and clean up:** count actual bytes, never trust headers alone, cap RAM/disk/concurrency, enforce permissions before reading bytes or leaking metadata, validate formats/integrity as needed, and publish only complete objects. When a stream breaks after headers commit, handle the **transport failure** rather than fabricating a new HTTP status mid-body.

**Reference standards:** RFC 9110 (*HTTP Semantics*: message content, `Content-Length`, `Range`/`Content-Range`, `Expect`, `413`/`416`); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*, chunked transfer framing); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 7578 (*multipart/form-data*); RFC 9530 (*Digest Fields*, `Content-Digest` and `Repr-Digest`); RFC 9457 (*Problem Details for HTTP APIs*). For Spring MVC, Spring WebFlux, Servlet containers, Java `HttpClient`, reverse proxies, CDNs, and object storage, test against the **exact deployed versions, limit configs, and actual selected representations**.
