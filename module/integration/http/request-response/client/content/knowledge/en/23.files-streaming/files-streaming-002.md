# Uploading Files, Form Fields, and Multiple Multipart Parts

## 1. Scenario: One HTTP Request Must Carry Both Data and Multiple Files

An integration application submits a case file to a partner. Within **one logical operation**, the API requires:

- `caseId`: case identifier.
- `description`: UTF-8 text entered by the user.
- `tags`: multiple values; repeating the field name is allowed.
- `metadata`: JSON containing business attributes.
- `documents`: two or more PDF/PNG files with individual filenames.
- A bearer token or mTLS identity scoped specifically to the partner.

If you send only a JSON object containing local file paths, **the partner will not receive the file bytes**. If you convert entire files to Base64 inside JSON, payload size grows and data is easily aggregated into memory. If you use `application/x-www-form-urlencoded`, you lack the multi-part binary framing required by the contract.

In this lesson, we use `multipart/form-data`: a single HTTP request containing **multiple parts**, each with its own headers and body, separated by a `boundary`. This is a very common choice when sending **form fields + files** together.

This lesson belongs to the **Files and streaming** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module covers designing reliable HTTP clients for service integration: URIs, headers, methods, responses, authentication, timeouts, retries, connection pools, observability, and testing abnormal network conditions. The focus here is **uploading files, form fields, and multiple multipart parts**, highlighting differences between synchronous and reactive APIs, memory behavior on large uploads, request body repeatability, and data protection.

### Learning Objectives

After studying this lesson, you can:

1. Read and explain `multipart/form-data` at the HTTP byte level, including `boundary`, `Content-Disposition`, `name`, `filename`, and per-part `Content-Type`.
2. Distinguish `multipart/form-data`, `application/x-www-form-urlencoded`, JSON, raw binary uploads, and presigned uploads.
3. Construct multipart payloads containing text fields, JSON parts, **multiple files under the same field name**, and proper Unicode/encoding per contract.
4. Use Spring `RestClient` + `MultiValueMap`, `Resource`, `HttpEntity`, and `WebClient` + `MultipartBodyBuilder`/`PartEvent`.
5. Use JDK 17 `HttpRequest.BodyPublishers.concat` and Apache HttpClient 5 `MultipartEntityBuilder` when you do not want to rely on Spring.
6. Choose file-backed streaming over `byte[]` for large uploads, and understand backpressure, `Content-Length`, chunked transfer, and `Expect: 100-continue`.
7. Distinguish replayable bodies from one-shot bodies, and design retries/idempotency, timeouts, cancellation, and cleanup.
8. Enforce security checks: file type, filename, path, size, tenant, malware, SSRF, credential scope, and multipart parser limits.
9. Write integration tests verifying **part count, order when required, exact bytes, Content-Type, boundary**, network faults, and memory bounds.

**Example scope:** Java 17, Spring Framework 6.x/Boot 3.x, Project Reactor 3.x, Apache HttpClient 5.x, and OkHttp 4.x/5.x where appropriate. APIs may vary by version; check your BOM and official documentation for the chosen library. Hosts `example.invalid` and test paths are for illustration only.

## 2. Multipart Is One Body Composed of Multiple Small “Envelopes”

A `multipart/form-data` HTTP request has:

- **Request line**: typically `POST /uploads`, occasionally `PUT` per contract.
- **Request-level headers**, notably `Content-Type: multipart/form-data; boundary=...`.
- **Body** consisting of parts.
- Each part starts with the delimiter `--boundary`, followed by **part headers**, a blank line, and then **the part's body bytes**.
- The end of the body is the closing delimiter `--boundary--`.

Conceptual structure:

```text
POST /v1/cases/submit HTTP/1.1
Host: upload.partner.example.invalid
Authorization: Bearer [redacted]
Content-Type: multipart/form-data; boundary=boundary_Example123

--boundary_Example123
Content-Disposition: form-data; name="caseId"
Content-Type: text/plain; charset=UTF-8

case-42
--boundary_Example123
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Case requiring verification
--boundary_Example123
Content-Disposition: form-data; name="documents"; filename="invoice.pdf"
Content-Type: application/pdf

[raw PDF bytes, not text]
--boundary_Example123
Content-Disposition: form-data; name="documents"; filename="photo.png"
Content-Type: image/png

[raw PNG bytes, not text]
--boundary_Example123--
```

**Note:** the representation above omits byte-level CRLFs and uses placeholders for binary files for readability. The actual payload must conform to MIME framing. The literal text `[raw PDF bytes]` must not be sent.

### 2.1. CRLF Is Not a Decorative Detail

In MIME multipart, delimiters are built with CRLF and `--`, such as:

```text
--boundary_Example123\r\n
Content-Disposition: form-data; name="caseId"\r\n
\r\n
case-42\r\n
--boundary_Example123\r\n
...
--boundary_Example123--\r\n
```

The `\r\n` characters above are **notation representing the two bytes CR and LF**, not a literal backslash-r-backslash-n string. Binary body segments must not be decoded into `String` and concatenated, because doing so can alter bytes. A reliable multipart library generates delimiters, escaping, and CRLFs accurately.

### 2.2. Boundary Must Match Between Header and Bytes

If the request `Content-Type` says `boundary=X`, the delimiters in the body **must** use the exact same value `X`. The `boundary` must not appear as a delimiter inside part contents (per MIME rules); libraries typically generate sufficiently random boundaries to minimize collision likelihood.

**Do not** manually write:

```java
request.contentType(
    MediaType.parseMediaType("multipart/form-data; boundary=my-fixed"));
```

while letting `MultipartBodyBuilder`/the converter generate a different boundary. The common approach is to set only `MediaType.MULTIPART_FORM_DATA` (without hardcoding a boundary), letting the **encoder** choose and attach the `boundary` parameter.

## 3. Important Rules of RFC 7578

`RFC 7578` defines `multipart/form-data` for forms. Key points to remember:

1. The `boundary` parameter is mandatory in the top-level `Content-Type`.
2. Every part must have `Content-Disposition: form-data` with a `name` parameter.
3. A file part *should* have `filename` if a filename applies; some use cases have no filename.
4. A file part *may* declare `Content-Type`, typically the actual media type or `application/octet-stream` when unknown.
5. **Multiple files for one field** are transmitted as **multiple top-level parts with the same `name`**, not using nested `multipart/mixed` from legacy RFC 2388 (which is deprecated for new senders).
6. There can be **multiple form fields with the same `name`**; many server frameworks treat them as a list.
7. `Content-Transfer-Encoding` in form-data over HTTP binary transport is a legacy mechanism **that should not be generated for new payloads**.
8. `filename*` from RFC 5987 **must not be used** in `multipart/form-data` per RFC 7578; follow filename/Unicode rules and interoperability contracts.
9. Order and duplicate field names can carry meaning for some APIs; do not collapse a `MultiValueMap` into a lossy `Map<String,String>`.

Source: RFC 7578 sections 4.1–4.8, https://www.rfc-editor.org/rfc/rfc7578.

### 3.1. Form-Data Differs from multipart/mixed

`multipart/mixed` serves a different MIME purpose; nesting multiple files inside a nested `multipart/mixed` was suggested by an older RFC, but RFC 7578 requires sending **each file as a separate part** sharing the same `name`. Do not design new APIs requiring nested `multipart/mixed` when the goal is simply uploading multiple files in one HTML/form-data field.

### 3.2. Part Headers Are Not Request Headers

`Content-Type: multipart/form-data; boundary=...` on the **entire request** is different from `Content-Type: application/pdf` on a **single file part**. `Content-Disposition` inside a part describes the field; `Content-Disposition` on an HTTP response for downloading a file is a different context.

## 4. Comparing Ways to Upload Data over HTTP

| Request body type | Example | Strengths | Limitations |
|---|---|---|---|
| `application/json` | JSON object | Clear schema for metadata | Binary must be encoded or attached separately |
| `application/x-www-form-urlencoded` | `name=An&tag=A&tag=B` | Simple form fields | No per-file binary parts |
| `multipart/form-data` | Multiple fields + files + JSON parts | Single request carries mixed part types | More complex parser and framing |
| Raw `application/octet-stream` | Upload raw file bytes directly | Simple stream, minimal overhead | Metadata requires headers/query/separate request |
| `PUT` presigned object URL | Upload straight to object storage | Avoids proxying whole files through integration server | Token/URL expiry, security, completion workflow |
| Chunked/resumable upload protocol | Multiple upload operations | Can resume after interruptions | Complex upload state and chunk checksums |

### 4.1. Form URL Encoded Is Not Multipart

A `MultiValueMap<String,String>` sent via Spring `RestClient` may be serialized as `application/x-www-form-urlencoded` when it contains only text parts, **not automatically as multipart** unless `Content-Type` or part types specify otherwise. When files are needed, set `MediaType.MULTIPART_FORM_DATA` and use `MultiValueMap<String,Object>` or `MultipartBodyBuilder` appropriately.

### 4.2. Base64 Inside JSON Is an Intentional Trade-off

Base64 expands representation size by roughly one third over raw binary (excluding JSON/metadata overhead) and often requires extra allocations. Some protocols mandate JSON+Base64, but for large files and multiple attachments, consider multipart or direct object-storage upload.

### 4.3. “Multipart” Does Not Guarantee Streaming Every Part

An encoder may stream a file `Resource`, while a JSON POJO part is typically encoded into its own bytes/buffer. Using `bodyToMono` or an outbound body builder does not guarantee low heap usage; examine the lifecycle of **every** part type and backend, not just the media type name.

## 5. Illustrative API Contract for Multiple Form Fields and Files

A hypothetical API:

```text
POST /v1/cases/attachments
Authorization: Bearer [scoped token]
Content-Type: multipart/form-data; boundary=<generated>

Parts:
  caseId       text/plain; charset=UTF-8      exactly 1
  description  text/plain; charset=UTF-8      optional
  tags         text/plain; charset=UTF-8      0..N (repeat name)
  metadata     application/json               exactly 1
  documents    application/pdf|image/png       1..5 (repeat name)
```

Example body fields:

| Illustrative order | `name` | `filename` | `Content-Type` | Content |
|---|---|---|---|---|
| 1 | `caseId` | None | `text/plain; charset=UTF-8` | `case-42` |
| 2 | `description` | None | `text/plain; charset=UTF-8` | `Case requiring verification` |
| 3 | `tags` | None | `text/plain` | `finance` |
| 4 | `tags` | None | `text/plain` | `priority` |
| 5 | `metadata` | None | `application/json` | `{"source":"portal","version":2}` |
| 6 | `documents` | `invoice.pdf` | `application/pdf` | Raw bytes |
| 7 | `documents` | `photo.png` | `image/png` | Raw bytes |

**The contract must specify** whether field names are case-sensitive, whether order matters, whether duplicate singleton fields are allowed, file count/size limits, filename charset, and whether the `application/json` part is required. Do not infer the contract from local file counts; an API might accept only a single part named `file` or require `documents[]` instead of `documents`. Per the RFC, repeating a field name is how multiple files are represented; **the exact field name** still comes from the API.

### 5.1. Distinguishing “a JSON Part” from “an Entire JSON Body”

If `metadata` is a JSON part, the top-level request is still `multipart/form-data`. The `metadata` part needs `Content-Type: application/json`, an appropriate serializer, and schema validation. If you pass a `String` containing JSON while forgetting the part `Content-Type`, the backend may treat it as `text/plain` and `@RequestPart MetadataDto` will fail to decode as intended.

### 5.2. When the Server Expects Only String Fields

A text field containing JSON as a `String` can be a valid contract, but it must be stated explicitly that the server parses the string as JSON. Do not assume a Java POJO on the client turns into a JSON part if a Jackson converter is not configured.

## 6. Repeated Form Fields and Multiple Files with the Same Name

A `MultiValueMap` can hold **multiple values for the same key**:

```java
MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("caseId", "case-42");
parts.add("tags", "finance");
parts.add("tags", "priority");
parts.add("documents", new FileSystemResource(firstPdf));
parts.add("documents", new FileSystemResource(secondPdf));
```

The expected result is **two `tags` parts and two `documents` parts**. If you call `parts.set("documents", ...)` the second time, many implementations overwrite the previous value list, leaving only one file.

```text
name="documents"; filename="first.pdf"
name="documents"; filename="second.pdf"
```

Repeating `name` follows the standard. An implementation cannot receive multiple files if it only reads `getFirst("documents")`; the receiving side must read the corresponding list.

### 6.1. Do Not Assume Order Is an Identifier

Servers typically parse by field names and should not rely on order unless confirmed by the contract. If `documents[0]` corresponds to `titles[0]`, reordering can cause a mismatch; it is better to use part metadata with explicit document IDs, or an endpoint schema with explicit correlation.

`MultiValueMap` implementations such as `LinkedMultiValueMap` generally preserve insertion order at the data-structure level, but across proxies/libraries you must test at the byte level if order is genuinely part of the contract.

## 7. Filename, Content-Type, Encoding, and Part Metadata

`name` identifies the **field name**; `filename` is the filename suggested by the sender. `filename` is **neither a safe storage path** nor proof of file type.

Example:

```text
Content-Disposition: form-data; name="documents"; filename="invoice.pdf"
Content-Type: application/pdf

[%PDF... bytes]
```

A receiver may get `filename="../config.yml"`, accented names, encoded names, or filenames containing control chars. RFC 7578 warns against blindly trusting `filename`.

### 7.1. When the Client Uploads User-Selected Files

- Use a filename validated/sanitized per contract or a server-generated name.
- Never take an untrusted filename to construct a local path outside an allowed directory.
- Strip path segments, slashes/backslashes, NUL/control chars, and OS-risky names.
- Never interpolate an unvalidated raw filename into `Content-Disposition` via string concatenation.
- Limit filename length in both characters and encoded bytes.
- Some APIs need to preserve the original display name; store it separately as controlled metadata, not as a filesystem key.

### 7.2. Unicode and RFC 7578

Field names and filenames are not always ASCII. RFC 7578 mentions percent-encoding and real-world implementations use UTF-8, yet **disallows the `filename*` parameter from RFC 5987** when generating form-data. Check whether the partner API supports Unicode or mandates ASCII-only; when unsure, use an ASCII-safe filename for transport and carry the Unicode display name in the JSON part.

**Do not** invent `filename="..."` header escaping with string concatenation; use a multipart library with proper escaping. If a partner requires a specific filename encoding, test against a stub capturing **raw `Content-Disposition` bytes** and confirm the contract with the partner.

### 7.3. Content-Type Does Not Verify the Actual File

`application/pdf` in the part header is chosen by the caller; the server must verify the actual file signature/type, size, parser safety, and malware policy. On the client, check MIME type to build a valid request, but never treat user-supplied metadata as proof.

### 7.4. Part-Specific Headers

Spring `HttpEntity` or `MultipartBodyBuilder.PartBuilder` lets you set `Content-Type`, `Content-Disposition`, and certain per-part headers. Add only headers the API actually requires; RFC 7578 restricts which MIME headers have standard meaning, and unexpected fields may be ignored by the receiver. Never propagate `Authorization`, cookies, or trace secrets inside individual parts.

## 8. Content-Length, Transfer-Encoding, and Boundary

An overall multipart body can have a known `Content-Length` if **all parts** and framing have computable lengths. For streaming sources of unknown length, HTTP/1.1 can use `Transfer-Encoding: chunked`; HTTP/2 uses DATA frames and end-of-stream flags, not HTTP/1.1 chunked transfer coding.

| Case | Is total length knowable? | Consequence |
|---|---|---|
| Text parts + `Path` files with stable sizes | Usually yes | Writer can send `Content-Length` |
| A one-shot `InputStream` of unknown length | Usually no | Chunked/streaming per transport |
| `Flux<DataBuffer>` emitting variable data | Usually no | Requires appropriate streaming framing |
| Whole body materialized into `byte[]` | Length known | Heap grows with total request |
| Payload changes on disk between measuring and sending | Length may become wrong | Race/corruption/retry mismatch |

Do not manually set `Content-Length` to `Files.size(file)` and forget the overhead of boundaries, part headers, CRLFs, and other fields. This header must match the **entire multipart body**, not just the file bytes.

### 8.1. Servers or Proxies May Require Known Length

Some API gateways or legacy upstreams reject chunked uploads or return `411 Length Required`. If paths/sizes are known and the library can compute the length, choose a file-backed repeatable body. If the source has no known length (a live stream), you need a quota-bounded staging spool or a supported resumable/chunked API.

**Never** force a wrong `Content-Length` to bypass `411`; incorrect framing causes request truncation, connection poisoning, or request smuggling along proxy paths.

### 8.2. Expect: 100-continue Does Not Guarantee Zero Upload Bytes Spent

HTTP/1.1 `Expect: 100-continue` lets a client wait for an initial decision from the server before sending a large body, potentially avoiding the upload if the server rejects based on headers/auth/size. However, proxy/server/client behaviors and timeouts vary; the client may proceed sending the body after a wait timeout or receive a final status. It **does not replace** request authentication, size limits, idempotency, or error handling.

## 9. Resources: Why Not Materialize Large Uploads on the Heap?

Suppose 100 concurrent uploads occur, each containing two 20 MiB files and several fields. If the code reads all files into `byte[]`, file bytes alone can occupy around:

\[
100 \times 2 \times 20\ \mathrm{MiB} = 4000\ \mathrm{MiB}
\]

This excludes encoder copies, TLS buffers, object overhead, and response handling. Using `FileSystemResource`, `BodyPublishers.ofFile`, or file-backed streaming reduces the need to **materialize entire files on the heap**, though total resources do not drop to zero: network buffers, file descriptors, disk I/O, CPU, and connections remain.

### 9.1. Limits That Should Be Configured

- Maximum **total bytes** for the entire upload, not just per file.
- Maximum bytes **per file/part**, part count, and file count.
- Maximum **form field length**, field count, and JSON depth.
- Maximum pending/concurrent uploads and per-user/tenant quotas.
- Maximum total upload duration, pool-acquire/connect/TLS/write/read timeouts.
- Temp disk quota/retention, open file handles, and filesystem permissions.
- Server-side multipart parser max headers/boundary size.
- Request cancellation and cleanup when upstream is slow or returns an error status.

### 9.2. Properly Scoped Backpressure

In Reactor, downstream `request(n)` can limit how many `DataBuffer` events are pushed through the pipeline, yet that does not mean the upstream server only accepts n bytes or that no network buffers exist. For uploads, the **request body producer** must emit on demand; a producer that reads an entire file into `List<byte[]>` before emitting is **not truly streaming**.

Do not use `DataBufferUtils.read(...).collectList()` to build a large multipart part; when transferring files, keep `Flux<DataBuffer>` or a file-backed `Resource` per contract.

## 10. Building a Request with curl to Verify the Contract

A curl command for the illustrative API:

```bash
curl --request POST \
  "https://upload.partner.example.invalid/v1/cases/attachments" \
  --header "Authorization: Bearer [test-token]" \
  --form "caseId=case-42" \
  --form "description=Case requiring verification" \
  --form "tags=finance" \
  --form "tags=priority" \
  --form "metadata={\"source\":\"portal\",\"version\":2};type=application/json" \
  --form "documents=@invoice.pdf;type=application/pdf" \
  --form "documents=@photo.png;type=image/png"
```

**This is an illustrative command**; do not run with real tokens in shell history and do not send to endpoints outside your control. `curl -F` generates the multipart boundary and body; manually typing `Content-Type: multipart/form-data` with a mismatched boundary will corrupt the body.

Curl helps verify the contract against a stub, but does not replace Java encoder integration tests: implementations can differ in filename/charset, part types, content length, and request body replay behavior.

### 10.1. Properties to Verify on the Server Stub

- Whether the exact expected number of `tags`/`documents` occurrences arrived.
- Whether `metadata` actually parses as JSON according to its `Content-Type`.
- Whether file bytes match the source checksum with no CRLF/binary alteration.
- Whether part `Content-Disposition` has the exact `name` and `filename`.
- Whether the top-level header boundary matches the body.
- Whether success responses arrive only after the server receives the **complete** body.
- Whether auto-redirects are prevented from sending files/tokens to another URL.

## 11. Spring RestClient: MultiValueMap with String, Resource, and HttpEntity

Spring Framework supports multipart on `RestClient` via `MultiValueMap<String,Object>`. For files on disk, `FileSystemResource` keeps file-backed content for the converter to read/send instead of loading everything into `byte[]`.

```java
public UploadResult uploadCase(
        RestClient uploadClient,
        String caseId,
        String description,
        Path invoice,
        Path photo) {

    MultiValueMap<String, Object> parts =
        new LinkedMultiValueMap<>();

    parts.add("caseId", caseId);
    parts.add("description", description);
    parts.add("tags", "finance");
    parts.add("tags", "priority");

    parts.add("documents", new FileSystemResource(invoice));
    parts.add("documents", new FileSystemResource(photo));

    HttpHeaders metadataHeaders = new HttpHeaders();
    metadataHeaders.setContentType(MediaType.APPLICATION_JSON);

    Map<String, Object> metadata = Map.of(
        "source", "portal", "version", 2
    );

    parts.add("metadata",
        new HttpEntity<>(metadata, metadataHeaders));

    return uploadClient.post()
        .uri("/v1/cases/attachments")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .body(UploadResult.class);
}
```

Assume `uploadClient` has a fixed base URL to the partner, auth/TLS/pool/timeouts are configured, and `UploadResult` is a DTO matching the contract. Imports: `MultiValueMap`, `LinkedMultiValueMap`, `HttpEntity`, `HttpHeaders`, `MediaType`, `FileSystemResource`, `RestClient`, `Path`, `Map`.

**Layer-accurate notes:**

- `.contentType(MediaType.MULTIPART_FORM_DATA)` selects the converter; **it does not attach a boundary itself**.
- `parts.add` preserves duplicate field-name values; using `set` or a `Map` loses files/fields.
- `FileSystemResource` derives its filename from the path; if the contract needs a different transport name, use an appropriate `Resource`/custom metadata.
- JSON objects are serialized by appropriate message converters; with Jackson on the classpath, it can encode to JSON. Do not pass a `String` containing JSON without setting the type when the API expects an `application/json` part.
- Synchronous `RestClient` holds the thread and connection during upload; bound concurrency, disk I/O, timeouts, and response body lifecycle.
- `.body(UploadResult.class)` can return `null` if the response has no body; if the API returns 201/204, choose `toEntity` or `toBodilessEntity` per contract.

### 11.1. Setting Content-Type and Filename per File Part

```java
HttpHeaders pdfHeaders = new HttpHeaders();
pdfHeaders.setContentType(
    MediaType.APPLICATION_PDF);
pdfHeaders.setContentDisposition(
    ContentDisposition.formData()
        .name("documents")
        .filename("invoice.pdf")
        .build());

parts.add("documents", new HttpEntity<>(
    new FileSystemResource(invoice), pdfHeaders));
```

When using `HttpEntity` with a custom `Content-Disposition`, verify the converter does not unexpectedly alter `name`/`filename`. Use the `ContentDisposition.formData()` builder rather than manual header concatenation, and test Unicode behavior on your exact Spring version.

### 11.2. Do You Need to Set Content-Type on Every Text Field?

Not necessarily; Spring converters can pick sensible defaults. However, if the partner explicitly requires `text/plain; charset=UTF-8`, wrap the field in an `HttpEntity` with part headers:

```java
HttpHeaders textHeaders = new HttpHeaders();
textHeaders.setContentType(
    new MediaType("text", "plain", StandardCharsets.UTF_8));

parts.add("description", new HttpEntity<>(
    description, textHeaders));
```

**Never** set `Content-Type: application/json` at the **top level** when the body is multipart. Only the metadata part carries the JSON media type, while the overall request is `multipart/form-data`.

## 12. Spring Resource: FileSystemResource, ByteArrayResource, InputStreamResource

Not all `Resource` implementations share the same semantics. A multipart encoder needs **filename**, ability to reopen input, and sometimes part **length**.

| Resource | How data is held | `getFilename()` | Re-readability | When appropriate |
|---|---|---|---|---|
| `FileSystemResource` | File on disk | Usually trailing path filename | Re-openable if file exists/stable | Large file uploads |
| `PathResource` | Path on disk | Usually filename from path | Re-readable if file stable | Large file uploads |
| `ByteArrayResource` | `byte[]` already on heap | Usually `null` by default | Multi-readable | Very small files / tests |
| `InputStreamResource` | InputStream or stream source with specific semantics | Usually `null` | Usually **one-shot**, `isOpen()` | Only when ownership is clearly understood |
| Custom `AbstractResource` | Per implementation | Must define explicitly | Depends on opening fresh per call | Non-file sources |
| `ClassPathResource` | Resource from classpath | Named if path present | Usually multi-readable | Fixtures/tests or static files |

### 12.1. FileSystemResource Is a Good Fit for Staged Large Files

```java
Path staged = Path.of("/var/app/staging/upload-42.pdf");

if (!Files.isRegularFile(staged)
        || Files.size(staged) > MAX_FILE_BYTES) {
    throw new IllegalArgumentException(
        "Invalid staged upload file");
}

Resource file = new FileSystemResource(staged);
parts.add("documents", file);
```

`MAX_FILE_BYTES` is an application-defined business constant. This snippet illustrates only a precheck; between `Files.size` and when the transport opens the file, the file could be replaced or have its bytes altered. Production systems should stage service-owned files in a protected directory, enforce read-only/snapshot policies, and verify checksums.

### 12.2. ByteArrayResource Needs an Explicit Filename

```java
byte[] thumbnail = generateSmallThumbnail();

ByteArrayResource resource = new ByteArrayResource(thumbnail) {
    @Override
    public String getFilename() {
        return "thumbnail.png";
    }
};

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.IMAGE_PNG);
parts.add("documents",
    new HttpEntity<>(resource, headers));
```

This example makes sense if `thumbnail` is small and concurrent uploads are bounded. `ByteArrayResource` typically carries no default filename; when `filename` is missing, servers may treat it as a form field or drop the filename per contract. Never call `Files.readAllBytes(largeFile)` just for the convenience of wrapping in `ByteArrayResource`.

### 12.3. InputStreamResource Is Not a Replayable Resource

`InputStreamResource` usually describes an already-open stream and returns `isOpen()==true`. It is unsuitable when the request may be re-read by an encoder/client, retried, or needs `contentLength`. Spring Javadoc recommends preferring file-based or byte-array resources whenever possible.

A custom `AbstractResource` implementation can open a fresh stream in `getInputStream()`, define `contentLength()`, and return `getFilename()`, but requires a **clear contract** for ownership, exceptions, cancellation, and replayability. When retries are needed, staging to a stable file is usually safer and easier to verify.

### 12.4. Resource Is Not a Security Boundary

`FileSystemResource(Path)` accepts any path readable by the process. If a caller can supply an arbitrary absolute path, the application risks exposing local files, secret mounts, or host-path files via upload. Always validate paths against an approved root, handle symlinks/races, check file permissions and tenant ownership, and audit metadata before creating the resource.

## 13. RestClient with Multiple Files Having Individual Headers

Suppose each file has its own content type:

```java
static HttpEntity<Resource> filePart(
        Path path, String safeFilename, MediaType type) {

    HttpHeaders h = new HttpHeaders();
    h.setContentType(type);
    h.setContentDisposition(
        ContentDisposition.formData()
            .name("documents")
            .filename(safeFilename)
            .build()
    );

    return new HttpEntity<>(
        new FileSystemResource(path), h);
}

MultiValueMap<String, Object> body =
    new LinkedMultiValueMap<>();

body.add("caseId", "case-42");
body.add("documents", filePart(
    firstPdf, "invoice.pdf", MediaType.APPLICATION_PDF));
body.add("documents", filePart(
    secondPng, "photo.png", MediaType.IMAGE_PNG));
```

**Why not build a `MultipartFile[]` on the client?** `MultipartFile` is a Spring abstraction primarily representing an uploaded file received in a **Servlet server request**, not a required object for sending outbound requests. Outbound, `Resource`/`HttpEntity` or `MultipartBodyBuilder` is more appropriate.

### 13.1. The Response Contract Matters as Much as the Request Contract

`RestClient.retrieve()` processes HTTP 4xx/5xx via status handlers and may throw exceptions. However:

- `201 Created` may return an ID in JSON or a `Location` header.
- `202 Accepted` means upload/processing continues asynchronously; you must poll status or receive a callback.
- `204 No Content` has an empty body; `.body(UploadResult.class)` can return `null`.
- `207 Multi-Status` (if used by the API) or a 200 JSON body with `errors[]` may describe partial per-file outcomes.
- `413 Payload Too Large`, `415 Unsupported Media Type`, and `422 Unprocessable Content` are contract errors; do not retry the identical payload.
- `429/503` require quota/backoff and idempotency before retrying.

Do not treat `HTTP status 200` as proof that virus scanning has finished or that all files were durably persisted if the API says only “accepted”.

## 14. Basic WebClient: MultipartBodyBuilder

Spring WebClient is a reactive API supporting multipart via `MultipartBodyBuilder`. Each `part(name, content)` accepts a String, Resource, POJO, or `HttpEntity`, and lets you configure part headers.

```java
public Mono<UploadResult> uploadCaseReactive(
        WebClient webClient,
        Path firstPdf,
        Path secondPng) {

    MultipartBodyBuilder builder =
        new MultipartBodyBuilder();

    builder.part("caseId", "case-42")
        .contentType(MediaType.TEXT_PLAIN);

    builder.part("description",
        "Case requiring verification");

    builder.part("tags", "finance");
    builder.part("tags", "priority");

    builder.part("metadata",
            Map.of("source", "portal", "version", 2))
        .contentType(MediaType.APPLICATION_JSON);

    builder.part("documents",
            new FileSystemResource(firstPdf))
        .filename("invoice.pdf")
        .contentType(MediaType.APPLICATION_PDF);

    builder.part("documents",
            new FileSystemResource(secondPng))
        .filename("photo.png")
        .contentType(MediaType.IMAGE_PNG);

    MultiValueMap<String, HttpEntity<?>> parts =
        builder.build();

    return webClient.post()
        .uri("/v1/cases/attachments")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .bodyValue(parts)
        .retrieve()
        .bodyToMono(UploadResult.class);
}
```

Key imports: `org.springframework.http.client.MultipartBodyBuilder`, `org.springframework.core.io.FileSystemResource`, `HttpEntity`, `MultiValueMap`, `WebClient`, `Mono`.

**Explanation:**

- `.part("documents", ...)` is called **twice** to produce two file parts with the same `name`.
- `.filename(...)` sets the part's filename without renaming the file on disk.
- `.contentType(...)` on `PartBuilder` sets the **per-part** `Content-Type`, distinct from `webClient.post().contentType(...)`.
- `builder.build()` builds the `MultiValueMap` for the encoder; it does not send HTTP by itself.
- `Mono` is lazy: the HTTP request actually begins **on subscription**.
- `bodyValue(parts)` does not prove every part is unbuffered; file `Resource`s and JSON/object converters have different semantics.

Do not call `.block()` on a Netty event loop just to “wait for the upload to finish”. Return the `Mono` or compose it into the running pipeline. Background jobs can subscribe under a clear lifecycle owner with bounded concurrency.

### 14.1. Short Form with BodyInserters.fromMultipartData

```java
Mono<Void> result = webClient.post()
    .uri("/v1/upload")
    .body(
        BodyInserters
            .fromMultipartData("caseId", "case-42")
            .with("documents",
                new FileSystemResource(invoice)))
    .retrieve()
    .bodyToMono(Void.class);
```

Use this when there are few parts. For per-part JSON/media types, custom repeated fields/filenames, and multiple files, `MultipartBodyBuilder` is easier to read and test.

### 14.2. Reactive Requests Do Not Automatically Mean Safe Retries

If you chain `.retryWhen(...)` after `WebClient`:

- The body must be able to re-emit the exact bytes on a new subscription.
- Files must still exist and remain unmodified between attempts.
- The server must have an idempotency contract, especially when uploads create new attachments.
- Fallbacks/cancellations must release `DataBuffer`s.
- Every attempt requires appropriate rate limiters, bulkheads, and deadlines.

An in-flight upload publisher that emits only once will not become replayable merely by wrapping it in `Mono.defer`.

## 15. WebClient: `asyncPart` for Reactive Data Sources

`MultipartBodyBuilder.asyncPart` accepts a `Publisher` for part content along with the element type. When the source is a file on disk and can provide a `Flux<DataBuffer>`, bytes can be emitted on demand.

Example:

```java
Path largeFile = Path.of(
    "/var/app/staging/large-report.bin");

Flux<DataBuffer> fileChunks = DataBufferUtils.read(
    largeFile,
    new DefaultDataBufferFactory(),
    64 * 1024
);

MultipartBodyBuilder builder =
    new MultipartBodyBuilder();

builder.part("caseId", "case-42");

builder.asyncPart(
        "documents", fileChunks, DataBuffer.class)
    .filename("large-report.bin")
    .contentType(MediaType.APPLICATION_OCTET_STREAM);

Mono<UploadResult> upload = webClient.post()
    .uri("/v1/cases/attachments")
    .contentType(MediaType.MULTIPART_FORM_DATA)
    .bodyValue(builder.build())
    .retrieve()
    .bodyToMono(UploadResult.class);
```

`DataBufferUtils.read(Path, DataBufferFactory, bufferSize)` reads into a `Flux<DataBuffer>` and closes the underlying channel when the `Flux` completes or is cancelled per Spring's contract. `DefaultDataBufferFactory` creates unpooled buffers; when using Netty pooled buffers, verify ownership and release semantics.

**Things to understand before production:**

1. `64 * 1024` is the target buffer size of **a single read**, not a cap on total upload memory.
2. `asyncPart` with a publisher of unknown length can cause the HTTP encoder to use streaming transfer with an unknown total `Content-Length`.
3. Never call `fileChunks.collectList()` to “wait for the whole file”: that defeats streaming.
4. If the file changes between subscriptions, retries can send inconsistent bytes.
5. Do not assume all reactive codecs, outbound connectors, and proxies support identical streaming mechanics.
6. On cancellation, verify channel closure and zero `DataBuffer` leaks; if using pooled buffers, configure `doOnDiscard` according to ownership and the specific operators used.

### 15.1. Contract of a File-Part Publisher

An upload publisher must:

- Emit bytes **in order**.
- Terminate (complete) at the end of the file.
- Never emit `null` or emit errors after completion.
- Honor demand or enforce bounded buffering.
- Support cancellation without leaking file descriptors.
- Signal an error on read failure instead of silently dropping it and sending a partial request as successful.
- Have a re-subscription policy if retries are enabled.

A live `Flux<DataBuffer>` from an inbound request is **not inherently** replayable. If retries are required, spool/snapshot first or use a resumable/idempotent protocol.

## 16. `PartEvent`: Sequentially Streaming the Entire Multipart Structure

Starting in Spring Framework 6.0, `PartEvent` allows representing multipart as a stream of events. `FormPartEvent.create` creates events for form fields; `FilePartEvent.create` creates a stream of file events from a `Resource` or `Flux<DataBuffer>`.

```java
Resource first = new FileSystemResource(invoice);
Resource second = new FileSystemResource(photo);

Flux<PartEvent> events = Flux.concat(
    FormPartEvent.create("caseId", "case-42"),
    FormPartEvent.create("tags", "finance"),
    FormPartEvent.create("tags", "priority"),
    FilePartEvent.create("documents", first),
    FilePartEvent.create("documents", second)
);

Mono<UploadResult> response = webClient.post()
    .uri("/v1/cases/attachments")
    .body(events, PartEvent.class)
    .retrieve()
    .bodyToMono(UploadResult.class);
```

`FilePartEvent.create` has overloads supporting `Resource`/`Path`, or explicit filename, `Content-Type`, and `Flux<DataBuffer>`. When you need to customize part headers, use the overload accepting `Consumer<HttpHeaders>`, or build via `MultipartBodyBuilder` if clearer.

### 16.1. Do Not Interleave Chunks Across Parts

Multipart relies on delimiters and part headers. If one file spans multiple `DataBuffer`s, **all chunks of that file** must belong to **one contiguous part** up through its final event. Never use an order-agnostic `flatMap` that interleaves chunks from two files; `Flux.concat` preserves part order. `PartEvent.isLast()` indicates the event ending a part.

### 16.2. When You Need to Proxy/Replay an Inbound Multipart

Spring WebFlux can read an inbound multipart into `Flux<PartEvent>` and forward it directly as an outbound request:

```java
@PostMapping(
    path = "/relay",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
public Mono<Void> relay(
        @RequestBody Flux<PartEvent> incoming) {

    return downstreamWebClient.post()
        .uri("/v1/receive")
        .body(incoming, PartEvent.class)
        .retrieve()
        .bodyToMono(Void.class);
}
```

This is a **streaming relay** skeleton when both sides share a trusted contract, matching field structure, and HTTP security context. It is not a recommendation to expose a generic open multipart relay:

- You must authenticate/authorize both the caller and downstream.
- You must validate field names, filenames, part counts, types, total bytes, and nested structures per policy.
- Never blindly relay inbound `Authorization`/`Host`/cookie headers.
- An inbound `Flux<PartEvent>` is typically **one-shot**; do not automatically retry an outbound POST after part of the body has already been sent.
- `PartEvent.content()` can contain a pooled `DataBuffer`; when filtering/discarding/rejecting, you must **consume or release** the buffer. Relying on garbage collection is insufficient.
- If uploads are high-risk files, use quarantine/scanning and a staged workflow before forwarding to a partner instead of raw pass-through streaming.
- If downstream errors mid-upload, propagate/cancel and clean up; do not assume the server rolled back automatically.

## 17. DataBuffer Ownership During Upload and Relay

A `DataBuffer` may wrap a Netty pooled `ByteBuf` with reference counting. Whoever **currently owns** the buffer is responsible for transferring, consuming, or releasing it exactly once per contract.

For example, a pipeline inspecting buffers might need:

```java
Flux<DataBuffer> source =
    incomingFilePart.content();

Flux<DataBuffer> checked =
    source
        .doOnNext(buffer -> {
            // Observe quickly without mutating bytes.
            uploadMetrics.recordBytes(
                buffer.readableByteCount());
        })
        .doOnDiscard(
            DataBuffer.class, DataBufferUtils::release);
```

`doOnDiscard` helps only in operators supporting discard hooks when buffers are **dropped** before reaching the writer, and does not automatically make every case leak-safe. Once a buffer is handed off to the message writer, **do not** release it early and cause use-after-release or double release. With `PartEvent`, if your logic consumes an event without forwarding its content, release `event.content()` per Spring's contract.

### 17.1. Cleanup Scenarios You Must Test

- Caller cancels subscription when 30% of the file has been sent.
- Downstream returns 413 after headers or mid-body.
- TLS connection resets during upload.
- File is deleted or loses permissions while being read.
- Gateway times out between part 2 and part 3.
- JSON metadata part encoder throws an exception before the file part starts.
- Application shuts down while multiple uploads are active.
- HTTP request retries after an attempt already sent part bytes.

Cleanup cannot be proven by testing `Mono.just(ok)`; run integration tests with an HTTP server that holds bodies, reads slowly, or drops connections.

## 18. JDK HttpClient 17: `BodyPublishers.concat` to Construct Multipart Manually

JDK `java.net.http.HttpRequest.BodyPublishers` provides `ofFile`, `ofString`, `ofInputStream`, `ofByteArray`, and `concat` (available since Java 16). **JDK HttpClient does not provide a high-level multipart builder equivalent to `MultipartBodyBuilder`** in standard Java 17 APIs.

A **fixed-schema** example assembling a form field and two files with `BodyPublisher`s:

```java
static HttpRequest.BodyPublisher multipartBody(
        String boundary,
        String caseId,
        Path firstPdf,
        Path secondPng)
        throws FileNotFoundException {

    List<HttpRequest.BodyPublisher> chunks =
        new ArrayList<>();

    chunks.add(HttpRequest.BodyPublishers.ofString(
        "--" + boundary + "\r\n"
        + "Content-Disposition: form-data; "
        + "name=\"caseId\"\r\n"
        + "Content-Type: text/plain; charset=UTF-8\r\n"
        + "\r\n"
        + caseId + "\r\n",
        StandardCharsets.UTF_8));

    addFile(chunks, boundary, firstPdf,
        "invoice.pdf", "application/pdf");

    addFile(chunks, boundary, secondPng,
        "photo.png", "image/png");

    chunks.add(HttpRequest.BodyPublishers.ofString(
        "--" + boundary + "--\r\n",
        StandardCharsets.UTF_8));

    return HttpRequest.BodyPublishers.concat(
        chunks.toArray(new HttpRequest.BodyPublisher[0]));
}

static void addFile(
        List<HttpRequest.BodyPublisher> chunks,
        String boundary,
        Path source,
        String safeName,
        String contentType)
        throws FileNotFoundException {

    // Only server-side chosen names and MIME types.
    if (!safeName.matches("[A-Za-z0-9._-]{1,100}")) {
        throw new IllegalArgumentException("Bad filename");
    }

    chunks.add(HttpRequest.BodyPublishers.ofString(
        "--" + boundary + "\r\n"
        + "Content-Disposition: form-data; "
        + "name=\"documents\"; filename=\""
        + safeName + "\"\r\n"
        + "Content-Type: " + contentType + "\r\n"
        + "\r\n",
        StandardCharsets.UTF_8));

    chunks.add(HttpRequest.BodyPublishers.ofFile(source));

    chunks.add(HttpRequest.BodyPublishers.ofString(
        "\r\n", StandardCharsets.UTF_8));
}
```

Usage:

```java
String boundary =
    "----JavaUpload-" + UUID.randomUUID();

HttpRequest request = HttpRequest.newBuilder(
        URI.create(
            "https://upload.partner.example.invalid/v1/cases/attachments"))
    .header("Content-Type",
        "multipart/form-data; boundary=" + boundary)
    .timeout(Duration.ofSeconds(60))
    .POST(multipartBody(
        boundary, "case-42", invoice, photo))
    .build();

HttpResponse<String> response = httpClient.send(
    request, HttpResponse.BodyHandlers.ofString());
```

**Limitations and safety requirements:**

- This is a **fixed-schema learning example**, not a general-purpose multipart encoder. Field names, filenames, and media types must be strictly validated/escaped; never concatenate raw user input into headers.
- `caseId` is a **text part body**, not a header; still enforce length limits, validation, and ensure it cannot accidentally contain the delimiter string. A random boundary has negligible collision probability, yet RFC requires it not to appear as a delimiter inside bodies; strict production code should use a library that handles MIME framing.
- Body publishers stream file bytes directly without allocating a huge `byte[]`; the encoder builds only small CRLF/header segments.
- `BodyPublishers.concat` has a known length only when **every constituent publisher** has a known length; do not manually set `Content-Length`.
- `ofFile` reads the file at send time; source files must exist and not change between attempts. A `FileNotFoundException`/permission error can also occur while publishing the body.
- `concat` may be subscribed to multiple times, and inner publishers may be resubscribed; accurately replaying bytes still depends on the source and server idempotency.
- Do not supply the same boundary alongside arbitrary user-provided text without understanding collision policy; use a multipart library when dynamic Unicode/special part headers/field counts are needed.

### 18.1. `ofInputStream` and Retries

`BodyPublishers.ofInputStream(Supplier<InputStream>)` is designed to invoke the supplier whenever the request body must be sent again. If the supplier merely returns **the same already-consumed `InputStream`**, subsequent attempts will miss bytes or fail. The supplier must **open a fresh stream from a replayable source**, handle exceptions/closure cleanly, and the request operation must still be idempotent.

### 18.2. Sending a JSON Part in a Custom JDK Body

When `metadata` is needed, add a header segment with `Content-Disposition: form-data; name="metadata"`, `Content-Type: application/json`, and JSON bytes serialized via a safe Jackson/JSON encoder. Never embed raw user JSON directly into headers or allow it to collide with the boundary. With many dynamic fields/files, a custom MIME encoder must solve ordering, Unicode, escaping, exact length, cancellation, and malformed input; prefer Spring/Apache multipart builders.

## 19. Apache HttpClient 5: MultipartEntityBuilder

Apache HttpClient 5 provides `org.apache.hc.client5.http.entity.mime.MultipartEntityBuilder` to create multipart form-data supporting text bodies, file/byte bodies, and input streams. With file-backed `FileBody`, the library can serialize multipart without loading the entire file onto the Java heap.

```java
HttpEntity entity = MultipartEntityBuilder.create()
    .addTextBody(
        "caseId", "case-42",
        ContentType.TEXT_PLAIN.withCharset(
            StandardCharsets.UTF_8))
    .addTextBody(
        "tags", "finance",
        ContentType.TEXT_PLAIN.withCharset(
            StandardCharsets.UTF_8))
    .addTextBody(
        "tags", "priority",
        ContentType.TEXT_PLAIN.withCharset(
            StandardCharsets.UTF_8))
    .addTextBody(
        "metadata",
        "{\"source\":\"portal\",\"version\":2}",
        ContentType.APPLICATION_JSON)
    .addBinaryBody(
        "documents",
        invoice.toFile(),
        ContentType.create("application/pdf"),
        "invoice.pdf")
    .addBinaryBody(
        "documents",
        photo.toFile(),
        ContentType.create("image/png"),
        "photo.png")
    .build();

HttpPost post = new HttpPost(
    "https://upload.partner.example.invalid/v1/cases/attachments");
post.setEntity(entity);

int status = apacheHttpClient.execute(
    post, response -> response.getCode());
```

`apacheHttpClient` is an application-managed `CloseableHttpClient` singleton/bean. The response handler returns only status for brevity and **does not** decode the body or verify the upload result; production code must handle success/error payloads, timeouts, request IDs, and cleanup. The JSON part here is a controlled string; for business DTOs use a JSON serializer and schema validation.

**Notes:**

- `MultipartEntityBuilder` generates a boundary matching the entity's `Content-Type`; do not hardcode a separate header.
- Call `addTextBody` and `addBinaryBody` multiple times with the same name to produce repeated parts.
- A `File` body can reopen the file, but replays identical bytes only if the file does not change; `InputStream` bodies are usually **non-repeatable**.
- `MultipartEntityBuilder.addBinaryBody(String, Path)` exists in newer Apache versions (e.g., 5.6); on 5.2–5.5, the `File` overload has broader compatibility.
- API, charset, and escaping differences exist across Apache 5.x versions and multipart modes; choose mode/charset per partner contract and verify with integration tests.
- `HttpEntity.isRepeatable()` indicates capability of the entity implementation, **not** that retrying is side-effect-safe.
- For `CloseableHttpClient.execute`, use a response handler or try-with-resources for `CloseableHttpResponse`; never forget consumption/closure.

### 19.1. `InputStreamBody` Needs Its Own Lifecycle

`MultipartEntityBuilder.addBinaryBody(..., InputStream, ContentType, filename)` takes an already-open stream. After a failed attempt, the stream may be partially consumed and cannot be replayed; ensure clear ownership for closing the stream and handling cancellation. For large uploads from inbound one-shot streams, prefer a non-retrying workflow or quota-bounded file staging before sending.

### 19.2. Pools and Apache Request Config

Multipart does not replace pool/timeout configuration: configure connection manager max total/per-route, acquire/connect/response timeouts, TLS, proxies, and redirect policies separately. A long upload holds a leased connection until the body finishes sending and the response is handled; indiscriminate retries amplify pool contention and server load.

## 20. OkHttp: MultipartBody.Builder

OkHttp also provides a builder for `multipart/form-data`, attaching `name` and `filename` to each `RequestBody`:

```java
MediaType pdf = MediaType.parse("application/pdf");
MediaType png = MediaType.parse("image/png");

RequestBody body = new MultipartBody.Builder()
    .setType(MultipartBody.FORM)
    .addFormDataPart("caseId", "case-42")
    .addFormDataPart("tags", "finance")
    .addFormDataPart("tags", "priority")
    .addFormDataPart(
        "documents", "invoice.pdf",
        RequestBody.create(pdf, invoice.toFile()))
    .addFormDataPart(
        "documents", "photo.png",
        RequestBody.create(png, photo.toFile()))
    .build();

Request request = new Request.Builder()
    .url("https://upload.partner.example.invalid/v1/cases/attachments")
    .post(body)
    .build();

try (Response response =
         okHttpClient.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "Upload HTTP " + response.code());
    }
}
```

This example uses the **Java-facing API of OkHttp 4.x**; some `RequestBody.create(...)` overloads changed parameter order or were deprecated across OkHttp releases. For OkHttp 5.x or Kotlin, consult the actual overloads/BOM. Do not copy legacy OkHttp 3.x snippets without testing.

`OkHttpClient` should be reused with a managed connection pool, dispatcher, and call timeout. `Call.execute()` is blocking; calling it on a Reactor Netty event loop is an anti-pattern.

**Things to verify:** the outbound request carries multiple `documents` parts, form fields have proper encoding, all file bytes are transmitted intact, and the authorization header goes only to the right partner. The client must handle both server errors and local file read errors, not just 2xx responses.

## 21. Server-Side Contract Used to Verify Client Compatibility

This exercise focuses on the **HTTP client**, yet understanding how servers decode multipart helps design tests. For example, a Spring MVC endpoint might accept:

```java
@PostMapping(
    path = "/v1/cases/attachments",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
public ResponseEntity<UploadResult> receive(
        @RequestParam("caseId") String caseId,
        @RequestParam(name = "tags", required = false)
            List<String> tags,
        @RequestPart("metadata") CaseMetadata metadata,
        @RequestPart("documents")
            List<MultipartFile> documents) {

    // Validate count, bytes, type, auth, tenant and quotas.
    // Stage, scan, then commit, returning a typed result.
    return ResponseEntity.status(HttpStatus.CREATED)
        .body(new UploadResult(/* server-defined fields */));
}
```

This is a **contract-checking server-side skeleton** without real validation/implementation; `CaseMetadata` and `UploadResult` are application DTOs. `@RequestPart("metadata")` requires `Content-Type` on the JSON part and a suitable message converter, while `@RequestPart List<MultipartFile>` receives multiple occurrences of the `documents` field.

A WebFlux server can use `FilePart`/`PartEvent`; `MultipartFile` is a Servlet abstraction and cannot be dropped into every reactive upload endpoint.

### 21.1. Receiving Multiple Files Across Different Field Names

Do not confuse:

- `documents` repeated 3 times: three files for **the same field**.
- `frontImage` and `backImage`: two **distinct** field names per API contract.
- `attachments[0]`, `attachments[1]`: a backend framework naming pattern, not required by the RFC.
- Nested `multipart/mixed`: legacy form-data, should not be sent by new clients.
- A ZIP archive containing multiple files inside **one file part**: completely different data structure and extraction risks.

Tests must verify that the server parser actually receives **the exact number of file parts**, not just that the HTTP request returned status 200.

## 22. Retry and Idempotency: A Replayable Body Is Still Not Enough

A **replayable body** means the client can re-emit the same multipart bytes, such as from a file-backed source or a stream-reopening supplier. An **idempotent operation** means retrying the same logical operation creates no extra side effects beyond the contract. These are **two distinct conditions**.

Example of an upload creating attachment records:

```text
Attempt 1:
  Client sends all file bytes.
  Server stores files, commits database.
  Response 201 is lost due to connection reset.

Attempt 2:
  Client sends exactly the same multipart body again.
  Without idempotency: server may create duplicate records/files.
```

A replayable `FileSystemResource` or `BodyPublishers.ofFile` does not tell the server that two attempts are the same business operation.

### 22.1. Idempotency-Key and Business Operation ID

If the partner supports idempotency:

```http
POST /v1/cases/attachments HTTP/1.1
Idempotency-Key: operation-41f6c2
Content-Type: multipart/form-data; boundary=<generated>
Authorization: Bearer [redacted]
```

- The key is generated **once per logical operation** and kept identical across all attempts.
- The server stores outcomes/deduplicates by key, identity/tenant, and request fingerprint.
- If a subsequent attempt reuses the key with different content, the server should handle the conflict per contract.
- Never generate a new key inside the retry loop.
- Never share a key across two distinct uploads; do not log secret-like raw keys unnecessarily.
- Idempotency record retention duration and post-TTL behavior must be defined by the API.

`Idempotency-Key` is an API convention that may be standardized or customized per partner; do not assume every Resource Server supports it automatically just because the header is present. If the server has no deduplication contract, **do not auto-retry when the outcome is `UNKNOWN`**.

### 22.2. Body Bytes Changing Between Attempts

Even with the same source path, the file can be mutated before attempt 2:

- The `Content-Length` header was computed from the old size.
- The new file bytes differ from the previous attempt's checksum.
- The server's idempotency fingerprint may reject it as a conflict.
- Moving/deleting the file causes the second attempt to fail.
- A JSON metadata part contains a timestamp/nonce regenerated on each subscription.

You must **snapshot/stage an immutable file**, compute checksums when needed, keep metadata/field order deterministic, and generate the operation ID before retrying. If the resource cannot be replayed or the business cannot tolerate duplicates, disable automatic retries for the upload.

### 22.3. Classifying Errors Before Retrying

| Error | Retry immediately? | Remarks |
|---|---|---|
| 400 malformed multipart/boundary | No | Fix encoder/schema |
| 401/403 | Do not blindly retry file upload | Check auth/scope, do not bypass |
| 409 idempotency conflict | Never send a different body under the same key | Query/resolve outcome |
| 411 Length Required | Do not retry identical unknown-length body | Switch to known length/staging |
| 413 Payload Too Large | No | Split/fix payload if API supports |
| 415 Unsupported Media Type | No | Fix `Content-Type`/part |
| 422 validation failed | No | Fix data contract |
| 429 rate limited | Possibly with backoff | Follow `Retry-After` and total deadline |
| 502/503/504 | Possibly when idempotent | Bounded attempts, backoff+jitter |
| TCP reset after sending body | Outcome `UNKNOWN` | Reconcile first or rely on idempotency contract |
| Local file read error | Usually no | File/permission/integrity error |
| Bulkhead full | Do not retry immediately | Local overload; admission policy |
| Timeout | Do not assume server did not commit | Check status/reconciliation |

### 22.4. Where Should Resilience Decorators Sit?

An appropriate pipeline for an idempotent/replayable upload might look like:

```text
OverallDeadline(
  CircuitBreaker(
    Retry(bounded, idempotent-only)(
      RateLimiter(per HTTP attempt)(
        Bulkhead(per HTTP attempt)(
          HTTP multipart upload
        )
      )
    )
  )
)
```

- The bulkhead cap applies to concurrently active uploads, not individual file parts.
- The rate limiter counts each outbound HTTP attempt, not each file part.
- The deadline covers pool acquisition, connect/TLS, body transmission, server response wait, and retries/backoff.
- Retry does not blindly loop over `CallNotPermittedException` or `BulkheadFullException`.
- Do not use a per-attempt response timeout as a substitute for a **total upload deadline**.

## 23. Upload Is a Two-Way Transaction: Incomplete Request Status May Not Tell the Whole Story

An HTTP client can fail at various milestones:

```mermaid
flowchart TD
    A["Acquire connection"] --> B["DNS/TCP/TLS"]
    B --> C["Send request headers"]
    C --> D["Send part 1: form fields"]
    D --> E["Send file chunks"]
    E --> F["Send closing boundary"]
    F --> G["Wait response headers"]
    G --> H["Read/validate result body"]
    H --> I["Business commit observed"]
    B --> X["Network failure"]
    D --> X
    E --> X
    F --> X
    G --> X
    X --> Y{"Server side effect known?"}
    Y -->|"No, or unknown"| Z["Status query/reconciliation"]
    Y -->|"Idempotent retry supported"| R["Retry within budget"]
```

A connection reset in `E` can happen after the server has received some bytes; a reset in `G` can happen after the server has already committed. **Do not** return “upload definitely failed” merely because the client hit a timeout. Use `PENDING`/`UNKNOWN` states and a lookup endpoint if supported by the contract.

### 23.1. Separating File Ingestion from File Processing

A well-designed API for large files typically:

1. Receives bytes, validates, and enforces limits.
2. Writes to a staging/temp object.
3. Verifies checksum/size/schema.
4. Scans/transforms per policy.
5. Commits metadata and file ownership.
6. Returns a queryable upload ID/status.

If the service returns `202 Accepted` for asynchronous scanning, the client must track completion status rather than treating “accepted” as “successfully processed”.

### 23.2. Partial Success and Compensation

If a request carries 5 file parts, the server might:

- Atomically commit all 5 or roll back all 5.
- Persist 3 out of 5 and return a list of per-file outcomes.
- Create an upload session with individual file statuses.

The contract must state atomicity, per-file errors, part cleanup, and how to retry **only the failed files** without duplicating side effects. Do not rely on a generic 200/207 status to infer that every part succeeded.

## 24. Cancellation, Resource Cleanup, and “Interrupted Uploads”

Cancellation can originate from the caller, gateway timeout, shutdown, or Reactor `timeout()`:

- The body publisher must stop reading files and release handles.
- The HTTP client must release the connection or reset the stream per backend.
- Discarded `DataBuffer`s must be released if pooled.
- Local temp files must have an owner and be cleaned up when no longer needed or past TTL.
- The remote server **may** continue processing already-received bytes; reconcile if side-effecting.
- Bulkhead permits are released only when the corresponding logical execution/lifecycle terminates.
- Metrics distinguish `completed`, `failed`, `cancelled`, and `unknown outcome`.

Do not manually `subscribe()` inside a helper and return success before the `Mono` finishes. In WebFlux, return the publisher so the framework coordinates cancellation and response lifecycle.

### 24.1. Limiting Upload Time Is Not Just Response Timeout

A 2 GiB file over a slow network can take minutes to send its body. Transport `responseTimeout` does not always cover **the entire duration from starting the upload until receiving the full response**. Enforce an overall deadline scoped to the logical operation, monitor upload throughput/idle writes if supported by the backend, and configure pool-acquire, connect, TLS, and server-response timeouts separately.

### 24.2. Temp Files Must Have Lifecycle State

A staged file belonging to a logical upload operation should track: owner/tenant, ID, path, size, checksum, createdAt/expiry, and state `READY/IN_FLIGHT/COMPLETED/FAILED/UNKNOWN`. Clean up only per policy; do not delete the staged file immediately on request timeout if reconciliation or valid retry is needed. Conversely, do not retain indefinitely and fill the disk.

## 25. Security: Outbound Uploads Can Leak Local Files or Credentials

Multipart uploads carry risks not only for the **receiving server**; an HTTP client can also be abused to **read local files or exfiltrate sensitive documents to unauthorized destinations**.

### 25.1. Path Traversal and Local File Exfiltration

Wrong:

```java
Path chosen = Path.of(request.getParameter("filePath"));
parts.add("documents", new FileSystemResource(chosen));
```

If user input is passed directly as a local path, an attacker can read config files, secret mounts, or another tenant's files. Better:

- Accept a server-issued **file ID** or staged upload ID.
- Look up owner/tenant in the database.
- Resolve the path inside an approved storage root, checking symlinks and file types.
- Never follow arbitrary absolute paths from users.
- Use a dedicated file service with least-privilege filesystem permissions.

### 25.2. Outbound Destination / SSRF

Never send files or `Authorization` to a user-supplied URL without validating scheme, exact hostname, port, IP/connect-time allowlists, and redirects. Even if the file comes from a safe source, the **destination** could be malicious. Isolate `RestClient`/`WebClient` instances per partner with fixed base URLs/trust boundaries and dedicated TLS/credential policies.

### 25.3. Content Validation and Malware

The OWASP File Upload Cheat Sheet recommends multiple defensive layers on the receiving side:

- Allowlist file extensions/types per business domain.
- Do not trust client-supplied `Content-Type` as proof of the real file.
- Verify file signatures/content while recognizing signatures alone do not defeat all attacks.
- Bound file size, count, compressed/uncompressed ratio, and parser resources.
- Rename stored files, keep them out of the public webroot, and enforce authorization/tenant isolation.
- Run antivirus/sandboxing/CDR where applicable, and never treat uploaded files as executables.
- Defend against archive bombs, XSS in rendered documents, and unsafe parsers.

On the sending side, protect confidential data, encryption/TLS, checksums, and partner targeting; **never** inject attacker-controlled multipart boundaries or filenames straight into raw HTTP headers.

### 25.4. Limits Before Sending Requests

| Limit | If omitted |
|---|---|
| File count and part count | Too many parts, parser/memory exhaustion |
| Per-file and total bytes | Disk/network/heap abuse |
| Text field length | JSON/converter memory exhaustion |
| Filename and headers length | Header injection / parser overload |
| Concurrent uploads | Pool/socket/thread starvation |
| Allowed destinations and methods | Exfiltration / SSRF |
| Token scopes and mTLS identity | Credential leakage / cross-tenant access |
| Retry count and business deadline | Duplicate files, cascading upstream overload |

## 26. Uploading via Presigned URL or Resumable Protocol

When files are hundreds of MiB or GiB, routing multipart through an integration server is not always optimal.

### 26.1. Presigned Direct Upload

An alternative approach:

1. Backend authenticates the user/tenant and requests a **narrowly scoped, short-lived** upload URL/token from object storage.
2. Client sends raw bytes directly to object storage.
3. App receives the object ID/checksum and verifies completion/ownership.
4. App attaches metadata or notifies the partner that the object is ready.
5. Expired/unused uploads are cleaned up.

A presigned URL is a bearer capability; never log full URLs/query tokens and never allow callers to alter the object key arbitrarily. Do not treat a presigned upload URL as a generic SSRF fetch primitive. If the partner requires `multipart/form-data` directly, you still must follow their contract.

### 26.2. Object Storage “Multipart Upload” Is a Different Concept

S3 and object stores have a **multipart upload API** that splits one object into multiple **upload session parts** with part numbers/ETags; it is **not the same as** MIME `multipart/form-data` with `Content-Disposition` and boundaries. A system may use both at different layers, so keep the terminology distinct during design.

### 26.3. Resumable Upload Is Not Retrying a Single POST

Chunk/resume protocols such as tus or custom upload sessions track upload offsets, chunk checksums, commit/abort actions, and server state. They allow resuming cleanly after network drops rather than re-sending an entire 2 GiB payload. The trade-off is state/protocol complexity requiring per-session idempotency, expiry, and access controls.

## 27. How Do TLS, Proxies, and Auth Affect Uploads?

- **TLS/mTLS:** protects the channel/identity, but does not make uploads inherently idempotent.
- **Proxies:** may impose body size limits, buffering, chunked support, idle timeouts, and `100-continue` quirks; test through the real proxy path.
- **Authorization:** select tokens scoped to the specific partner/tenant, and never forward tokens on cross-origin redirects.
- **Server API gateway:** may return `413` before the backend app sees the request; clients must distinguish gateway body limits from business validation.
- **Connection pool:** large uploads hold leased connections for long periods; concurrent uploads need a dedicated bulkhead.
- **HTTP/2:** multiple streams can share one TLS connection; do not confuse connection count with active upload count.
- **Timeouts:** connect and read timeouts do not necessarily bound total body transmission time; enforce an explicit overall deadline.
- **Request signing:** signing HTTP headers/body digests may require exact bytes, boundary, and `Content-Length`. If a signature depends on a randomly generated boundary, sign the **exact bytes to be transmitted**, rather than signing JSON metadata and hoping it suffices.

### 27.1. Do Not Accidentally Turn One Request into Many Operations

If an interceptor auto-retries, a gateway auto-retries, and the application also uses `retryWhen`, one logical upload can trigger an unintended flood of requests. Audit HTTP client transport auto-retries, redirects, and failover. For non-idempotent file uploads, disable automatic retries or strictly gate replay conditions.

### 27.2. Multipart and 100-continue

With supportive backends, `Expect: 100-continue` can save bandwidth when the server rejects an upload from headers alone (such as unauthorized or oversized). It does not replace body size validation, does not prevent all body bytes from ever being in flight, and does not prove the server skipped processing if the client times out. Through proxies, test `100 Continue`, final 4xx responses, timeouts, and body-send fallbacks against the real transport.

## 28. Observing Uploads: Separating Logical Operation, HTTP Attempt, and File Part

Uploads have multiple measurement scopes:

| Scope | Unit | What to observe |
|---|---|---|
| Logical upload | One case/business submission | Started, completed, failed, unknown, duration |
| HTTP attempt | One actual request sent to server | Status, bytes sent, retry number, network error |
| Multipart part | One field/file in request | Controlled field name, size, content type, checksum |
| Connection | TLS/HTTP transport | Pool acquire, connect, TLS, write stall, reuse |
| Staging file | Local disk/object | Size, checksum, owner, TTL, lifecycle |
| Remote processing | Receiving API/worker | Accepted, scanned, committed, partial failure |

### 28.1. Suggested Metrics

| Suggested metric | Interpretation |
|---|---|
| `upload.operations.total{outcome}` | Success, failure, unknown |
| `upload.operations.duration` | Duration of the entire logical upload |
| `upload.http.attempts.total{status}` | Actual attempts sent to upstream |
| `upload.bytes.sent` | Request bytes written to transport per instrumented backend |
| `upload.files.count` | Number of file parts per operation |
| `upload.file.bytes` | Size of staged files |
| `upload.request.bytes.total` | Total body bytes (including form fields/framing) if measurable |
| `upload.inflight` | Active uploads |
| `upload.retries.total{reason}` | Retry classification |
| `upload.cancellations.total` | Caller cancel/shutdown/deadline |
| `upload.staging.orphans` | Temp files without an owner or past TTL |
| `upload.validation.rejected{reason}` | Oversize, wrong MIME, unknown field |
| `upload.remote.pending.age` | Time waiting for remote scan/commit |

These are **suggested metric names**; do not assume Spring/Apache/JDK emit all of them automatically. An `uploaded_bytes_sent` counter measured at the publisher does not prove the server **received and persisted** every byte: bytes may still sit in TLS/socket buffers or fail before server parsing. Distinguish `attempt bytes written`, `remote acknowledged result`, and `business committed`.

### 28.2. Never Log Multipart Bodies

Multipart payloads may contain passports, invoices, photos, API tokens, and personal data. Never enable full-body request logging in `RestClient`/`WebClient`/OkHttp interceptors, reverse proxies, or tracing. Metric labels should include only upstream name, operation type, allowlisted part name, and status class; exclude user-provided filenames, raw content, tokens, request URL queries, or sensitive checksums unless permitted by policy.

### 28.3. Upload Progress Must Be Meaningful

If the UI shows 100% as soon as the client finishes writing bytes while the server is still virus-scanning or committing, users may mistakenly believe processing is finished. Suggested states:

```text
PREPARING -> UPLOADING -> REMOTE_RECEIVED
          -> VALIDATING/SCANNING -> COMPLETED

          -> FAILED / CANCELLED / UNKNOWN
```

A server returning `202` should be represented as `REMOTE_RECEIVED` or `PROCESSING` per contract, never immediately as `COMPLETED`.

## 29. Testing Multipart Must Be Based on Actual HTTP Bytes

A good integration test uses an **HTTP server stub** and a request parser (MockWebServer, WireMock, or a test server with multipart support), rather than merely mocking `RestClient`/`WebClient` to return `Mono.just(result)`.

### 29.1. Evidence to Collect

1. Exact HTTP method and URI.
2. Top-level `Content-Type` is `multipart/form-data` with a valid `boundary`.
3. Delimiters in the body match the header boundary, including the closing delimiter.
4. Each part's `Content-Disposition` is `form-data` with the exact `name`.
5. File parts have exact `filename`, `Content-Type`, and raw bytes.
6. Repeated fields: two occurrences of `tags`, two occurrences of `documents`.
7. JSON part `metadata` has `application/json` and parses into the expected DTO.
8. UTF-8 text fields decode accurately.
9. No wrong `Content-Length`, header-injected MIME fields, or truncated body.
10. HTTP response status/body parses properly after the upload completes.

### 29.2. Do Not Test Binary Files Using `contains(String)`

A test like:

```java
String raw = recorded.getBody().readUtf8();
assertTrue(raw.contains("invoice.pdf"));
```

can help inspect text headers on **small ASCII fixtures**, yet **does not prove binary integrity** and can corrupt checks when files contain non-UTF-8 byte sequences. For real PDF/PNG files, parse MIME parts into **raw byte arrays or streams** and verify SHA-256 or byte-for-byte equality against fixtures.

### 29.3. MockWebServer: Skeleton for Receiving a POST

```java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
        .setResponseCode(201)
        .setHeader(
            "Content-Type", "application/json")
        .setBody("{\"uploadId\":\"up-42\"}"));
    server.start();

    RestClient client = RestClient.builder()
        .baseUrl(server.url("/").toString())
        .build();

    MultiValueMap<String, Object> parts =
        new LinkedMultiValueMap<>();

    parts.add("caseId", "case-42");
    parts.add("tags", "finance");
    parts.add("tags", "priority");
    parts.add("documents",
        new FileSystemResource(testPdfPath));
    parts.add("documents",
        new FileSystemResource(testPngPath));

    ResponseEntity<String> response = client.post()
        .uri("/v1/cases/attachments")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .toEntity(String.class);

    assertEquals(201,
        response.getStatusCode().value());

    RecordedRequest request =
        server.takeRequest(5, TimeUnit.SECONDS);

    assertNotNull(request);
    assertEquals("POST", request.getMethod());

    String contentType =
        request.getHeader("Content-Type");

    assertNotNull(contentType);
    assertTrue(contentType.startsWith(
        "multipart/form-data;"));

    // Parse request.getBody().readByteArray()
    // using your test fixture multipart parser,
    // then assert every field/file and checksum.
}
```

This `MockWebServer`/`MockResponse`/`RecordedRequest` setup illustrates common OkHttp MockWebServer APIs; version 5.x uses different artifacts/packages—check your BOM. `testPdfPath` and `testPngPath` are test fixtures in a controlled workspace, not arbitrary files.

Importantly, `MockWebServer` generally exposes raw request body bytes rather than acting as a complete multipart parser in every version. Use a reliable test MIME parser or an actual Spring test server endpoint. **Never** assert that the boundary string is fixed; each invocation can generate a different boundary.

## 30. Test Matrix Across Network, Data, and Concurrency Scenarios

| Scenario | What to verify |
|---|---|
| One text field and one file | Exact `Content-Disposition`/bytes/type |
| Two files under field `documents` | Exactly two parts with the same `name` |
| Two text `tags` with same name | Prior value is not overwritten |
| JSON DTO `metadata` | `application/json` part and successful parse |
| Unicode filename | Encoding per contract; no header injection |
| Filename with CRLF/quotes/path separators | Sanitized/rejected; does not break MIME framing |
| Empty file | Part sent with 0 file bytes per contract |
| Optional field missing | Only allowed part omitted; no literal `"null"` sent |
| 20 files when max is 5 | Client pre-validation fails before network |
| File exceeds size cap | Not uploaded; properly audited |
| Total parts exceed cap | Does not exhaust parser |
| Binary file containing CR/LF or `0x00` bytes | Bytes not decoded or altered |
| File modified between retries | Checksum / immutable snapshot policy enforced |
| File deleted after precheck | Error reported; not treated as upload success |
| JSON converter throws error | No handle/pool leak; no partial success sent |
| Upstream returns 400/415/422 | Does not retry indefinitely |
| Upstream returns 413 | Stops upload, cleans up; does not resend identical payload |
| Gateway returns 411 | Selects suitable protocol, never fakes `Content-Length` |
| Proxy does not support chunked | Falls back to staging/known length per contract |
| `100-continue` followed by 417/final rejection | Do not assume body was/wasn't sent without evidence |
| Server reads very slowly | Bounded buffers, write deadline, concurrency cap |
| Server resets after 50% upload | Cancellation, unknown outcome, cleanup |
| Server commits then response is lost | Idempotency / reconciliation |
| Caller cancels `Mono` | File channel/connection/buffers cleaned up |
| 302 redirect to another origin | Does not forward `Authorization`/file outside allowlist |
| TLS/mTLS handshake error | Not misclassified as file validation failure |
| 100 concurrent uploads | Bulkhead cap, pool pending, memory/disk bounds |
| Two pods retry same upload | Logical operation ID and dedup contract |
| HTTP/2 many streams | Logical upload concurrency not confused with socket count |
| Multipart body with field injection | Safe parse/encode, schema validated |
| Remote returns 202 processing | Does not show `completed` status prematurely |

Do not rely on fixed `Thread.sleep` calls to prove concurrency. Use a test server with latches/schedulers to hold two HTTP uploads in flight and assert that the client's bulkhead blocks a third attempt from starting; use test deadlines so CI never hangs.

### 30.1. Testing Repeatability Across Two Subscriptions/Attempts

For a retryable body:

1. Snapshot two source files and metadata/operation ID.
2. Stub server receives attempt 1, reads the full multipart body, and intentionally drops the response.
3. Client retries **only if** the idempotency contract is active.
4. Server receives attempt 2.
5. Parse both attempts; assert **identical field values and file checksums**, allowing boundaries to differ if semantic content matches.
6. Assert only one business commit occurred for the operation ID.
7. For `InputStreamResource`/one-shot inbound bodies, tests must prove the adapter **does not retry** or properly spooled/snapshotted first.

**Do not** make “byte-for-byte identical HTTP request body including boundary” a default requirement. Encoders may generate a new boundary per attempt; logical equality covers values, filenames, metadata, and file bytes per contract.

### 30.2. Testing Byte Count Alone Is Insufficient for Integrity

Two files with different bytes can have identical sizes. With fixtures, compute SHA-256 on raw file contents before and after the MIME parser extracts the part. If the API includes checksum headers/part metadata, reconcile on the server; avoid hashing framing when the contract hashes only file bytes.

### 30.3. Meaningful Memory Tests

Uploading a 500 MiB file on a heap-constrained JVM must not require allocating a `byte[500 MiB]`. Track heap/direct memory, live `DataBuffer` count, file descriptors, upload throughput, pool active connections, and cancellation. Never call `getBody().readByteArray()` in **real large-file load tests**, because the test stub itself will load the body into RAM and skew measurements; use a streaming server sink that computes an incremental hash/byte count.

## 31. Common Incident Analysis

### 31.1. Server Receives 1 File Instead of 3

**Symptom:** multipart request has three file paths in code, yet the API receives only one attachment.

**Cause:** used `Map.put` or `MultiValueMap.set` instead of `add`; or sent nested `multipart/mixed` unsupported by the server.

**Fix:** add each file as a top-level part with the same `name="documents"`, and assert part occurrences after parsing.

### 31.2. JSON Metadata Turns into Plain Text

**Symptom:** server returns 415/422 or `@RequestPart MetadataDto` fails to parse.

**Cause:** client sent `metadata` as a `String` with `text/plain` or wrong top-level `application/json`.

**Fix:** wrap the DTO in `HttpEntity`/`MultipartBodyBuilder.part(...).contentType(application/json)` with a Jackson converter, and verify raw part `Content-Type`.

### 31.3. File Upload Fails on Second Retry

**Symptom:** attempt 1 sends part of the file; attempt 2 receives an empty stream or throws `IOException`.

**Cause:** one-shot `InputStreamResource`/hot publisher was already consumed; source file was deleted; or retry did not recreate the body.

**Fix:** disable retries for non-replayable sources; if business requires retry, stage/snapshot the file, preserve the operation idempotency key, and test two-attempt parity.

### 31.4. 1 GiB Upload Triggers JVM OOM

**Symptom:** application uses `byte[]`/`collectList()` or `ByteArrayResource` from `Files.readAllBytes`.

**Cause:** materialized the whole file with multiple concurrent uploads.

**Fix:** use file-backed `Resource`/`ofFile` or bounded `Flux<DataBuffer>`, global bulkhead, byte/part caps, and disk staging quotas.

### 31.5. Upload Through Proxy Returns 411 or 413

**Symptom:** direct local calls work; production gateway rejects the body.

**Cause:** chunked uploads are unsupported or the gateway has a lower max body size than the application server.

**Fix:** verify per-hop contracts, compute length accurately via the encoder, check proxy policy; use known-length/file-backed bodies or a chunked/resumable protocol if supported. Never fake `Content-Length`.

### 31.6. Returns 201 Yet Only Two of Three Files Exist

**Symptom:** UI shows success while the server response contains `failedFiles` or an incomplete async status.

**Cause:** client checked only the status code and ignored response schema/partial outcomes.

**Fix:** parse a typed `UploadResult`, validate per-file status, and reconcile per contract; never assume 201/202 means an atomic commit of all parts unless promised by the API.

### 31.7. Files Sent to the Wrong Partner

**Symptom:** a shared `WebClient` accepts absolute URLs, attaches a default bearer token, and redirects to a new origin.

**Cause:** missing destination allowlist/SSRF defense and improper credential scoping.

**Fix:** use a dedicated client/adapter per partner, validate URLs, disable cross-origin redirects, and enforce TLS hostname verification and network egress controls.

### 31.8. DataBuffer Leak After Caller Cancels

**Symptom:** off-heap/direct buffer memory climbs across cancelled uploads.

**Cause:** `PartEvent.content()` was discarded without release, or `DataBuffer`s were held in queues outside Reactor.

**Fix:** verify ownership/discard and cancellation via integration tests; do not prematurely release buffers handed to the writer and avoid double-releases.

## 32. Practical Comparison of HTTP Clients

| Client | Multipart API | File-backed upload | Streaming/Publisher | Critical caveat |
|---|---|---|---|---|
| Spring RestClient | `MultiValueMap` + `HttpEntity` | `FileSystemResource`/`PathResource` | Blocking request factory semantics | Do not lose repeated parts; configure timeouts/pool |
| Spring WebClient | `MultipartBodyBuilder` | `Resource` | `asyncPart`, `PartEvent` | Subscription/cancellation, `DataBuffer` lifecycle |
| JDK HttpClient 17 | Manually compose `BodyPublishers.concat` | `BodyPublishers.ofFile` | `ofInputStream`, `fromPublisher` | No high-level multipart builder or escaping |
| Apache HttpClient 5 | `MultipartEntityBuilder` | `FileBody` | `InputStreamBody` | Repeatability, version-specific overloads |
| OkHttp | `MultipartBody.Builder` | File-backed `RequestBody` | Custom `RequestBody`/duplex per version | Do not confuse sync/async Dispatcher and retries |
| Raw HTTP transport | Manual MIME encoding | Implementation-dependent | Implementation-dependent | Risk of boundary/CRLF/header injection |

**There is no single “best client for every workload”.** Prefer a library matching your execution model (sync/reactive) that properly handles connection pools, TLS/auth, multipart encoding, timeouts, cancellation, and observability. For extremely large or resumable files, consider a dedicated protocol rather than forcing a single multipart POST.

## 33. Pre-Production Checklist

- [ ] Exact contract documented: method, path, field names, optional/required, max files, sizes, and outcomes.
- [ ] Top-level request `Content-Type` is `multipart/form-data` with encoder-managed boundary.
- [ ] No hardcoded boundary conflicting with the body.
- [ ] Each file has `Content-Disposition` with `name` and `filename` per contract.
- [ ] Multiple files for the same field are sent as **multiple top-level parts with the same `name`**.
- [ ] Repeated text fields use `add`/builder rather than accidentally overwriting.
- [ ] JSON metadata part has `application/json` and an appropriate converter.
- [ ] Text field charset and Unicode filenames tested with the partner.
- [ ] No `filename*` generated for RFC 7578 form-data.
- [ ] No arbitrary user text concatenated into MIME headers.
- [ ] File paths and tenant ownership validated; no arbitrary filesystem reads allowed.
- [ ] Clear policies for file content type, extension, signature, and malware scanning.
- [ ] Caps enforced on file count, part count, per-file bytes, total bytes, field sizes, and headers.
- [ ] Large files use file-backed/streaming sources, avoiding `readAllBytes` and `collectList`.
- [ ] Explicit resource filename provided when using `ByteArrayResource` or custom resources.
- [ ] One-shot `InputStreamResource`/`Flux` are not mistakenly retried.
- [ ] Source files are snapshotted/immutable whenever retries are enabled.
- [ ] HTTP client has appropriate pool, connect/TLS/write/read/overall deadlines.
- [ ] Bulkhead configured for concurrent uploads along with per-tenant quotas.
- [ ] Retry budget, backoff+jitter, and per-HTTP-attempt `RateLimiter` configured.
- [ ] Side-effecting uploads are retried only when the API supports idempotency/reconciliation.
- [ ] `Idempotency-Key` stays constant across attempts; server fingerprint contract is clear.
- [ ] 413/415/422 treated as contract errors and never retried identically.
- [ ] 429/503 honor quotas, `Retry-After`, and remaining deadline.
- [ ] 201/202/204 and partial per-file results handled accurately.
- [ ] Temp staging has disk quotas, retention/cleanup, and an owner.
- [ ] Cancellation releases file channels, `DataBuffer`s, and pooled connections.
- [ ] Redirects to origins outside the allowlist are blocked; credentials properly scoped.
- [ ] TLS/mTLS, OAuth, and destination IP/SSRF policies enforced for uploads.
- [ ] Logs exclude multipart bodies, file bytes, tokens, filenames, and unnecessary user data.
- [ ] Metrics distinguish logical operations, HTTP attempts, bytes written, and remote commits.
- [ ] HTTP server stub tests verify real part parsing, exact bytes, headers, and repetitions.
- [ ] Tests cover slow servers, network resets, cut bodies, redirects, 100-continue, and retries.
- [ ] Tests run through the proxy/gateway path, not just direct localhost.
- [ ] Stress/load tests run for large files and high upload concurrency.
- [ ] Runbook exists for `UNKNOWN` states and remote partial commits.

## 34. Self-Check Questions and Exercises

1. When should you choose `multipart/form-data` instead of JSON or a raw file upload?
2. What role does the boundary play, and why must the header match the delimiter bytes?
3. How do CRLFs in MIME multipart affect parsers?
4. How does request-level `Content-Type` differ from a file part's `Content-Type`?
5. Why are `name` and `filename` two separate parameters?
6. How does RFC 7578 require sending multiple files for the same form field?
7. Why should nested `multipart/mixed` not be the default format for uploading multiple files?
8. How does `MultiValueMap.add` differ from `set`?
9. What configuration does a metadata POJO need to become a JSON part instead of `text/plain`?
10. Why might `ByteArrayResource` need to override `getFilename()`?
11. What limitation does `InputStreamResource` have with retries?
12. `FileSystemResource` helps avoid OOM, yet what risks remain regarding source paths and file mutation?
13. What types of inputs does WebClient `MultipartBodyBuilder.asyncPart` accept?
14. How does `PartEvent` differ from `MultiValueMap` in streaming multipart?
15. Why should you not use `flatMap` to mix `DataBuffer` events from two file parts?
16. When relaying inbound multipart, who is responsible for releasing a discarded event?
17. Does JDK 17 include a high-level multipart builder? How does `BodyPublishers.concat` help?
18. When `BodyPublishers.concat` can be resubscribed, under what conditions are the bytes identical to the first attempt?
19. How does file-based Apache `MultipartEntityBuilder` differ from `InputStreamBody` in repeatability?
20. Why is a replayable body insufficient to retry a side-effecting POST upload?
21. Should `Idempotency-Key` be generated at the HTTP attempt scope or the logical operation scope?
22. If the client encounters a reset after the server commits the upload, how should the state be handled?
23. Should 411, 413, 415, or 422 be retried with the exact same request?
24. Why does multipart `Content-Length` not equal the sum of file sizes?
25. Does HTTP/2 upload use HTTP/1.1 chunked transfer coding?
26. Does `Expect: 100-continue` replace validation or idempotency requirements?
27. Why can a large file upload fail behind a reverse proxy even when direct local tests succeed?
28. When an endpoint takes 5 files in one multipart request, what contract should cover partial success?
29. Why can file uploads cause SSRF or local file exfiltration?
30. How do you measure upload progress separately from remote file commit progress?
31. Design an integration test proving there are exactly two `documents` parts and two `tags` parts.
32. For binary PDFs, why is `getBody().readUtf8().contains(...)` inadequate for testing integrity?
33. Design a retry test using a file snapshot and a stable idempotency key.
34. With 100 concurrent uploads × 2 files × 20 MiB, how much file byte memory is used if everything is read onto the heap?
35. Write a `RestClient` or `WebClient` adapter for the case upload API with file count/size limits, JSON metadata, typed response, and safe cancellation.

## 35. Official Documentation and Standards

- **RFC 7578 — Returning Values from Forms: multipart/form-data:** boundary, `Content-Disposition`, filename, repeated fields, multiple files with same name, and encoding. https://www.rfc-editor.org/rfc/rfc7578
- **RFC 2046 — MIME Part Two: Media Types:** multipart framing, boundary, and CRLF rules. https://www.rfc-editor.org/rfc/rfc2046
- **RFC 9110 — HTTP Semantics:** POST/PUT, status codes, representation metadata, 100-continue. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9112 — HTTP/1.1:** message framing / Transfer-Encoding. https://www.rfc-editor.org/rfc/rfc9112
- **RFC 9113 — HTTP/2:** DATA frames, stream lifecycles, and flow control. https://www.rfc-editor.org/rfc/rfc9113
- **Spring Framework 6.x — Rest Clients, Multipart:** `MultiValueMap<String,Object>`, Resource, HttpEntity, and converters. https://docs.spring.io/spring-framework/reference/6.2/integration/rest-clients.html
- **Spring Framework 6.x — WebClient Request Body:** `MultipartBodyBuilder`, `BodyInserters.fromMultipartData`, `PartEvent`. https://docs.spring.io/spring-framework/reference/6.2/web/webflux-webclient/client-body.html
- **Spring Framework 6.2 — MultipartBodyBuilder Javadoc:** `part`, `asyncPart`, filename/contentType. https://docs.spring.io/spring-framework/docs/6.2.4/javadoc-api/org/springframework/http/client/MultipartBodyBuilder.html
- **Spring Framework 6.2 — FilePartEvent Javadoc:** creating multipart events from Resource/Path/`Flux<DataBuffer>`. https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/http/codec/multipart/FilePartEvent.html
- **Spring Framework 6.2 — DataBufferUtils Javadoc:** `read(Path,...)`, ownership, and resource cleanup. https://docs.spring.io/spring-framework/docs/6.2.7/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html
- **Spring Framework 6.2 — InputStreamResource Javadoc:** one-shot behavior and repeatable resource caveats. https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/core/io/InputStreamResource.html
- **Java SE 17 — HttpRequest.BodyPublishers:** `concat`, `ofFile`, `ofInputStream`, known length. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html
- **Apache HttpClient 5.6 — MultipartEntityBuilder:** `addTextBody`, `addBinaryBody`, and entity API. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/entity/mime/MultipartEntityBuilder.html
- **OkHttp — Recipes, PostMultipart:** `MultipartBody.Builder` and `addFormDataPart`. https://square.github.io/okhttp/recipes/
- **OWASP — File Upload Cheat Sheet:** file size/type/extension, storage, malware, filename, and parser security. https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- **OWASP — SSRF Prevention Cheat Sheet:** destination allowlists and network egress when outbound URLs can be controlled. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

**Key takeaway:** `multipart/form-data` is **a single HTTP body containing multiple parts** with an encoder-managed boundary, not multiple HTTP requests. Files and form fields use `Content-Disposition: form-data; name="..."`; multiple files for one field must use **multiple parts with the same `name`**. With Spring, use `RestClient + MultiValueMap/Resource/HttpEntity` or `WebClient + MultipartBodyBuilder/PartEvent`; with JDK 17 you can assemble `BodyPublishers.concat` while ensuring MIME framing yourself. Large uploads require file-backed streaming, capacity limits, cleanup, and network tests; **a replayable body does not mean an idempotent POST**. If a request fails after the server may have received bytes, handle `UNKNOWN` via idempotency/reconciliation instead of blind retries.
