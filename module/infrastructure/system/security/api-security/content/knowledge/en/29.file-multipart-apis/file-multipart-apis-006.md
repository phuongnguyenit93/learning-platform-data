# Download Responses and `Content-Disposition`

Download APIs often appear simple: locate a file, return bytes, and set a filename in the response. Yet a download response can leak another tenant's data, trick browsers into rendering malicious content, overwrite user files, or unintentionally cache private data. A secure download endpoint must verify per-file permissions, determine the proper representation, control filename and MIME type, restrict caching, implement Range/conditional requests per HTTP semantics, and stream data within bounded resources.

`Content-Disposition` is an HTTP response header instructing the user agent how to present content, commonly using `attachment` to suggest downloading and `inline` to suggest displaying inside the browser if the media type is supported. This header is not an authorization mechanism, does not guarantee the browser will always download the file, and does not make content safe.

In the `SECURITY_API_SECURITY` module, file downloads must enforce object-level, tenant-level, and property-level authorization. The server must check which files the caller may download, in which states, and within what scope before emitting any response. This lesson focuses on download responses, `Content-Disposition`, Unicode filenames, MIME types, caching, streaming, Range requests, and Spring implementation examples.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish `Content-Disposition: attachment` from `inline`.
- Construct `filename` and `filename*` compatible with ASCII and Unicode filenames.
- Prevent CRLF/header injection, path traversal, and filename spoofing.
- Select appropriate `Content-Type`, `Content-Length`, `Cache-Control`, and security headers.
- Protect download endpoints against IDOR and cross-tenant access.
- Implement `HEAD`, conditional requests, byte ranges, `206`, and `416` with proper HTTP semantics.
- Stream large files without buffering entire files in RAM.
- Evaluate risks of presigned URLs, browser rendering, and cross-origin downloads.
- Test response headers, access permissions, file contents, and mid-stream failures.

## 1. What Makes Up a Download Response?

A file download HTTP response typically looks like:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-2026-001.pdf"
Content-Length: 48291
X-Content-Type-Options: nosniff
Cache-Control: private, no-store

<binary response body>
```

Each component plays a distinct role:

| Header/Status | Role | Key Considerations |
|---|---|---|
| `Content-Type` | Media type of the returned representation | Source from trusted metadata or server-side detection, never client upload claims |
| `Content-Disposition` | Advises the browser on inline display vs. attachment download and suggested filename | Filename must be sanitized and encoded to spec |
| `Content-Length` | Byte length of the response body representation | Send only when the exact transmitted representation length is known |
| `Cache-Control` | Governs caching | Private files typically require `private` and/or `no-store` |
| `ETag`, `Last-Modified` | Validators for conditional requests | Never let validators leak sensitive info or bypass authorization |
| `Accept-Ranges`, `Content-Range` | Supports partial content downloads | Must authorize before returning `206` or `416` |
| `X-Content-Type-Options` | Prevents browser MIME sniffing where applicable | Does not replace content validation or origin isolation |

Response bodies can originate from local disk, object storage, generated reports, or streams from other services. Clearly define data sources, access controls, sizes, lifecycles, and client-disconnect handling.

## 2. `Content-Disposition`: `attachment` vs. `inline`

### 2.1. `attachment`

`attachment` tells the user agent to treat the content as a downloadable file rather than rendering it directly inside the current page. Example:

```http
Content-Disposition: attachment; filename="monthly-report.pdf"
```

This is usually the right choice for:

- PDF/CSV/XLSX reports generated from account data.
- User-uploaded files downloaded back later.
- Archives, backups, or export packages.
- Files whose contents must not render on the application origin.

`attachment` is a hint to the user agent, not an absolute guarantee. Browsers, extensions, mobile WebViews, or user preferences can behave differently. The server must still choose an accurate MIME type, protect files, and avoid relying on this header to prevent all content execution.

### 2.2. `inline`

`inline` suggests displaying the content inside the current window/tab if the browser supports the media type:

```http
Content-Disposition: inline; filename="preview.pdf"
```

Use `inline` only when the application genuinely requires previewing and the content has been vetted as safe to render. HTML, SVG, XML, PDFs containing JavaScript, or active-content formats can introduce risks when served from an origin holding session cookies or application privileges.

For user-controlled files, consider serving from a separate origin that shares no cookies with the main app, defaulting to `attachment` where suitable, and applying sandboxes/security policies for previewed content. Never assume `inline` is safe simply because a file ends in `.pdf` or `.png`.

### 2.3. Never Substitute `Content-Disposition` for Authorization

Switching `inline` to `attachment` does not stop unauthorized users from downloading bytes. Conversely, omitting this header does not protect access if the endpoint returns content without authentication.

Authorization must occur before reading objects or emitting any bytes. If a user is permitted only to view a redacted preview, never expose the original file simply by changing a query parameter or `disposition=attachment`.

## 3. `filename` and `filename*`

### 3.1. `filename`

`filename` is the parameter conveying the suggested filename inside `Content-Disposition`:

```http
Content-Disposition: attachment; filename="report.pdf"
```

This form is broadly compatible for ASCII names. Values with special characters like quotation marks, backslashes, or control characters must follow header grammar; never concatenate raw input strings into response headers.

The header filename is only a suggestion. Clients may rename files when saving. Never use a client-returned filename as proof of a storage path or object identity.

### 3.2. `filename*` for Unicode

Filenames with Vietnamese diacritics or Unicode characters should be sent via the extended parameter `filename*` using RFC 8187 encoding. Example:

```http
Content-Disposition: attachment; filename="bao-cao-2026.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o-2026.pdf
```

In this example:

- `filename` acts as an ASCII fallback for legacy user agents.
- `filename*` specifies the `UTF-8` charset and percent-encodes required octets.
- User agents supporting `filename*` typically prefer its value.

RFC 6266 defines `Content-Disposition` in HTTP; RFC 8187 defines extended parameter encoding for HTTP headers. For compatibility, both an ASCII fallback `filename` and `filename*` may be emitted, but never send duplicate parameters of the same name or double-encode values.

### 3.3. Rules for Generating Filename Fallbacks

Fallbacks should:

- Contain only safe ASCII characters and the server-determined extension.
- Replace Vietnamese diacritics or unrepresentable characters with a readable fallback form.
- Contain no CR, LF, NUL, or control characters.
- Contain no `/`, `\\`, or path segments.
- Stay within bounded length.
- Preserve the safe server-selected extension.

Example:

```text
Display name: báo-cáo-tháng-10.pdf
filename:     bao-cao-thang-10.pdf
filename*:    UTF-8''b%C3%A1o-c%C3%A1o-th%C3%A1ng-10.pdf
```

Perfect transliteration is unnecessary; the goal of the fallback is compatibility. The full Unicode name resides in `filename*`.

## 4. Sanitizing Filenames and Preventing Header Injection

### 4.1. Never Use Raw Request Filenames

Client-uploaded filenames may contain:

- Paths like `../../private/secret.txt` or `C:\\Users\\...`.
- Separators `/`, `\\`, null bytes, and control characters.
- CR/LF attempting to inject new headers.
- Extremely long strings aiming to waste resources or break logs/UI.
- Invisible Unicode, bidi controls, or homoglyphs.
- Spoofed extensions such as `invoice.pdf.exe` or `image.png.html`.

Never use `MultipartFile.getOriginalFilename()` as a filesystem path, object storage key, or trusted filename. Generate separate storage keys using server-generated IDs. If preserving a display name, store it as validated metadata and use it only after sanitization at the output boundary.

### 4.2. CRLF/Header Injection

HTTP headers are delimited by CRLF. If a filename contains `\r\n`, direct string concatenation can let attackers inject unintended headers or corrupt response framing in faulty components.

Never do this:

```java
response.setHeader(
    "Content-Disposition",
    "attachment; filename=\"" + userSuppliedFilename + "\"");
```

Normalize filenames beforehand, reject control characters, and use a builder API that handles quoting/encoding properly. Even when frameworks reject CR/LF, applications should still validate explicitly for predictable behavior and safe logging.

### 4.3. Preventing Path Traversal and Confusing Filenames

Download names must never dictate object locations. The server should:

1. Look up the file via an authorized object ID.
2. Obtain the storage key from server-side metadata.
3. Obtain the display filename from controlled metadata.
4. Strip path separators, control characters, and special segments.
5. Apply the extension matching the allowed content type.
6. Encode into `filename`/`filename*`.

Do not simply run `Path.normalize()` on a filename and use it to access storage. The correct approach completely decouples storage identifiers from display names.

Across target operating systems, you may also strip special names like `.`/`..`, Windows device names, trailing dots/spaces, and characters disallowed by filesystems. This concerns display naming/saving usability; it must never influence storage authorization.

### 4.4. Unicode Bidi and Extension Spoofing

Bidirectional text control characters can alter the visual character order of a filename. A name like `report[RIGHT-TO-LEFT OVERRIDE]gpj.exe` can deceive users inspecting the extension. For sensitive files, strip or escape bidi controls and control characters; keep the server-verified extension at the end of the name.

Never trust extensions to determine `Content-Type`. A file named `.pdf` can still hold HTML or other payloads. Use verified metadata, magic bytes, or proper format analyzers; for untrusted formats, consider converting to safe representations.

## 5. Selecting `Content-Type` and Preventing MIME Sniffing

### 5.1. `Content-Type` Must Reflect the Actual Representation

Common examples:

| Content | Common `Content-Type` |
|---|---|
| PDF | `application/pdf` |
| CSV | `text/csv; charset=UTF-8` |
| JSON | `application/json` |
| ZIP | `application/zip` |
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| XLSX | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` |
| Unknown/opaque binary | `application/octet-stream` |

Never take MIME types from the `Content-Type` declared by the client at upload without verification. If the type cannot be determined reliably, fall back to `application/octet-stream` and typically serve as an attachment.

### 5.2. `X-Content-Type-Options: nosniff`

Include:

```http
X-Content-Type-Options: nosniff
```

This header instructs browsers not to MIME-sniff in specified contexts, which is particularly important for script/style resources. It does not replace setting accurate `Content-Type` values, does not neutralize malicious HTML files, and does not guarantee uniform handling across all browsers and file types.

### 5.3. Serving Untrusted Content from a Separate Origin

If the product must preview HTML, SVG, or potentially active formats, consider:

- Using a dedicated origin that never sends session cookies for the main application.
- Not sharing credentials via broad parent-domain cookies unless required.
- Using `Content-Disposition: attachment` if previews are unneeded.
- Applying CSP sandboxing or sandboxed viewers suited to the use case.
- Never letting uploaded files execute inside the web root.
- Restricting CORS and never exposing private files to arbitrary origins.

A separate subdomain may still share cookies if cookies are scoped with an overly broad `Domain`. When strong isolation is required, use a distinct registrable domain without shared cookies.

## 6. Common Headers for Downloads

### 6.1. `Content-Length`

`Content-Length` is the byte length of the message body representation being transmitted. Set it only when the exact length after any transformations or content encodings is known.

Never rely on stale file metadata if the object could have changed. When responses are compressed, encrypted, or transformed, the length must match the actual wire representation per HTTP semantics. If unknown upfront, stream without setting `Content-Length` and let the transport select appropriate framing.

### 6.2. `Cache-Control`

Files containing personal data, invoices, reports, or tenant information should typically use:

```http
Cache-Control: private, no-store
```

`private` prevents shared caches from storing responses; `no-store` instructs caches not to retain responses. This is the conservative default for sensitive data. For public assets or cacheable files, other policies such as `public, max-age=...` may apply, provided CDN/shared cache keys and revocation are evaluated.

Do not assume `Vary: Authorization` automatically makes every shared cache safe. A simpler approach for private downloads is disallowing shared caching and verifying permissions on each download.

### 6.3. `ETag` and `Last-Modified`

Validators allow clients to send conditional requests:

```http
If-None-Match: "file-v17"
If-Modified-Since: Tue, 17 Nov 2026 10:00:00 GMT
```

The server may respond with `304 Not Modified` when the representation is unchanged and conditions match. `ETag` should represent the representation version; never embed tokens or internal details in this value.

For private data, authorization must still run before returning `304`. Checking permissions only when returning a `200` body lets a `304` confirm file existence or resource version to an unauthorized caller.

### 6.4. `Accept-Ranges`

If the server supports byte ranges, advertise:

```http
Accept-Ranges: bytes
```

Do not advertise this header if the implementation does not support ranges or cannot serve them accurately. Ranges refer to byte offsets of the selected representation, not offsets of an original file prior to arbitrary server transformations.

## 7. Complete `Content-Disposition` Example

PDF download response with a Vietnamese filename:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao-thang-10.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o-th%C3%A1ng-10.pdf
Content-Length: 48291
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
ETag: "report-v17"

<PDF bytes>
```

This response suggests downloading with both an ASCII fallback and a UTF-8 filename. Browsers may still apply their own behaviors, yet the server provides compliant metadata without relying on raw client filenames.

For public files, cache policies may differ. For sensitive files, never skip authorization merely because the URL contains a UUID or is signed.

## 8. Authorization for Download Endpoints

### 8.1. Object-Level Authorization

A route like:

```http
GET /api/files/{fileId}/download
```

must verify that the file exists, which tenant/owner/principal it belongs to, whether its state permits downloading, and whether the caller holds download permission.

Do not check only whether `fileId` exists. UUIDs or unguessable IDs merely reduce enumeration; they are not permissions. Allowing User A to swap their file ID for User B's file ID and retrieve bytes is an IDOR/BOLA vulnerability.

Query by both object ID and tenant scope:

```sql
SELECT id, storage_key, display_name, media_type, size_bytes, version
FROM files
WHERE id = :file_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'READY';
```

`:authorized_tenant_id` must originate from a verified security context or policy decision, never directly from client query parameters or request bodies. Where sharing/delegation exists, verify the explicit share relationship.

### 8.2. Authorize Before Opening Streams

The processing order should be:

1. Authenticate the caller.
2. Look up metadata by object ID and appropriate scope.
3. Verify `file:download` permission on the file and tenant.
4. Check file status, retention, and legal hold if applicable.
5. Resolve server-controlled media type, filename, and version.
6. Open the stream or issue a narrowly scoped signed URL.
7. Record appropriate audit logs and transmit the response.

Never open object storage streams before authorization finishes. Never expose `Content-Length`, filenames, or sensitive `ETag` values for unauthorized objects if those metadata fields reveal existence or size.

### 8.3. Choosing `403` vs. `404`

If the API contract requires concealing file existence, return `404` for both nonexistent files and files outside the caller's access. If the contract permits distinguishing them, return `403` when a resource exists without caller permission. Maintain consistency across metadata, download, Range, and conditional endpoints to prevent enumeration oracles.

### 8.4. Auditing Downloads

For sensitive files, emit audit events capturing actor, tenant, file ID, action, timestamp, request ID, outcome, and delivery mode (proxy vs. signed URL). Never log raw bytes, tokens, cookies, or full presigned URLs.

Audits should distinguish permitted requests, denied requests, and signed URL issuance from actual URL usage where storage access logs exist. Issuing a signed URL does not prove the download completed.

## 9. Presigned URLs and Object Storage Downloads

### 9.1. Presigned URLs Are Bearer Capabilities

A presigned URL typically grants whoever possesses it permission to perform a specific action on an object within a time window. It acts as a bearer capability: recipients can use it within signed limits without authenticating to the application.

When issuing URLs:

- Verify file permissions before signing.
- Scope tightly to object key, method, and expiration.
- Never sign broad privileges like bucket listing or unneeded prefixes.
- Never let clients pick arbitrary storage keys.
- Never log or send full URLs to analytics since query strings contain signatures.
- Use short TTLs balancing UX and retry needs.
- Consider signing response header overrides such as `Content-Disposition`/`Content-Type` if supported and needed.
- Revoke by deleting/rotating objects, changing policies, or rotating signing credentials when necessary; never assume individual URLs are independently revocable.

### 9.2. Metadata Overrides in Signed URLs

Some object stores permit query parameters overriding `Content-Disposition` or `Content-Type`. These values must be server-generated and covered by the signature. Never let callers alter response headers after signing if the provider fails to bind those parameters to the signature.

If a client can switch `response-content-disposition` to `inline`, active content might render unexpectedly in browsers. Verify exact provider behavior, signing coverage, and CORS before using response overrides.

### 9.3. Proxy Download vs. Redirect to Storage?

| Approach | Advantages | Risks / Controls Needed |
|---|---|---|
| API proxy stream | Centralized authorization; easy header control and auditing | Consumes API bandwidth, connections, and workers |
| Redirect/presigned URL | Offloads API; storage serves files directly | URL is a bearer secret; requires TTL, scope, response metadata, and storage access logs |
| CDN signed cookie/URL | Efficient distribution for large files | Complex cache keys, invalidation, tenant isolation, and key rotation |

Regardless of approach, the API must authorize access grants. On storage redirects, issuing a `302`/`303` itself grants a capability; never redirect simply because a client provided an object key.

## 10. Range Requests and Resumable Downloads

### 10.1. `Range: bytes=...`

Clients may request a slice of a representation:

```http
GET /api/files/file-123/download HTTP/1.1
Range: bytes=0-999
```

If supported and valid, the response may be:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Range: bytes 0-999/48291
Content-Length: 1000
Accept-Ranges: bytes
Content-Disposition: attachment; filename="report.pdf"

<first 1000 bytes>
```

`Content-Range` states the transmitted byte range and total representation length. `Content-Length` reflects the body bytes in this partial response, not the whole file.

### 10.2. Invalid or Unsatisfiable Ranges

If a range is syntactically valid yet has no satisfiable bytes, the server may return:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */48291
```

If the server does not support ranges, it may ignore `Range` and return the full `200 OK` representation per HTTP semantics. Never return `206` if the body does not match `Content-Range`.

### 10.3. Multiple Ranges

A request may ask for multiple ranges. Servers can respond with `multipart/byteranges`, or ignore `Range` and return `200`. If policy disallows overly complex range requests, reject with an appropriate client error; reserve `416` for unsatisfiable byte ranges. Multiple ranges complicate responses and can be abused to amplify CPU/header overhead. Cap range counts and handle overlaps/coalescing per spec.

Never implement a `Range` parser by naively splitting strings and trusting offsets. Handle negative numbers, integer overflows, suffix ranges, open-ended ranges, multi-ranges, whitespace, and out-of-bounds ranges according to HTTP semantics.

### 10.4. `If-Range`

Clients can pair `If-Range` with `Range`. If the validator matches the current representation, return the requested byte range; if mismatched, return the full current representation (`200 OK`) so the client never splices bytes across two versions.

With `ETag`, `If-Range` requires a strong validator; weak ETags are unsuitable here. With date validators, use only when `Last-Modified` granularity and semantics fit.

### 10.5. Authorize Before Range and Conditional Responses

Order matters:

1. Authenticate caller.
2. Verify permissions on the current file.
3. Resolve the version/representation the caller may download.
4. Only then process `If-None-Match`, `If-Modified-Since`, `Range`, and `If-Range`.

Never let `304` or `416` leak ETags, sizes, or existence of files the caller cannot access. Never let Range requests bypass tenant checks simply because the client already knows the URL.

## 11. Conditional Requests and `HEAD`

### 11.1. `If-None-Match` and `304`

For `GET`/`HEAD`, if `If-None-Match` matches the current validator, the server may return `304 Not Modified` with no body. For private files, authorization must still pass before returning `304`.

Never derive ETags directly from secrets or hashes that could act as oracles for low-entropy data. Use opaque version identifiers or HMACs of internal metadata when unguessable validators are needed; choose based on your caching model.

### 11.2. `If-Modified-Since`

`Last-Modified` has one-second resolution in HTTP-date format. If a file changes multiple times within the same second, date validators cannot distinguish versions. For critical downloads or `Range`, `ETag` is generally more reliable.

### 11.3. `HEAD`

`HEAD` returns the same headers as `GET` without a response body. It can be used to inspect size or metadata before downloading. Because headers can disclose filename, size, ETag, and state, `HEAD` must pass the exact same authentication and authorization as `GET`.

Never implement `HEAD` by fetching the entire file and discarding the body. Read metadata from storage/indexes and return required headers. If `GET` supports conditional/range requests, keep `HEAD` semantics consistent per HTTP specification and framework behavior.

## 12. Streaming Large Files

### 12.1. Avoid Loading Entire Files into RAM

Avoid:

```java
byte[] bytes = storageClient.download(objectKey);
return ResponseEntity.ok().body(bytes);
```

for large files or high-concurrency traffic when the storage client buffers the whole file. Memory consumption scales roughly as `file size × concurrent downloads`, excluding buffer copies and object overhead.

Instead, stream with backpressure and bounded buffers. When a client disconnects, cancel upstream reads and close streams to free connections. Limit concurrent downloads per user/tenant and storage capacity.

### 12.2. `Content-Length` and Streaming

If object storage provides a verified length for the exact version, set `Content-Length`. If unknown, do not guess. The HTTP server/container selects appropriate framing.

If the server compresses or transforms content, the original file size is no longer the transmitted representation length. Compute the actual representation length or omit `Content-Length`.

### 12.3. Client Disconnects and Mid-Stream Failures

Once headers or partial body bytes have been sent, the server usually cannot cleanly switch the response to a `500` JSON error. When upstream storage fails mid-stream:

- Close streams and connections cleanly.
- Log the request ID/file ID and bytes sent.
- Cancel upstream reads if the client disconnected.
- Never log raw bytes or signed URLs.
- Never silently retry from byte zero after partial body transmission unless the client supports resume/`Range`.

Where retry/resume is needed, use `Range` requests pinned to a fixed validator/version. Never splice bytes from different file versions.

### 12.4. Timeouts and Concurrency

Configure connect/read/idle timeouts for storage, set overall deadlines, and limit concurrent downloads and bandwidth/quotas per tenant. Large exports may need async job queues instead of long-lived HTTP requests. For very large files, consider direct object storage or CDNs with signed capabilities.

## 13. Cross-Origin Downloads and JavaScript Clients

### 13.1. Browser Navigation Differs from `fetch()`

When a user navigates directly to a download URL or clicks a link, the browser handles `Content-Disposition` automatically. When JavaScript calls `fetch()` to read a blob, code must handle the blob and filename explicitly; `Content-Disposition` does not trigger a browser download inside `fetch()`.

For cross-origin `fetch`, browsers block JavaScript from reading most response headers by default. If the client needs `Content-Disposition`, the server must expose it via CORS:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: Content-Disposition, ETag, X-Request-ID
```

If requests send credentials, specify an exact origin and `Access-Control-Allow-Credentials: true`; wildcards cannot be used with credentialed CORS. CORS controls header visibility in browsers, not file download authorization.

### 13.2. JavaScript Download with `Blob`

Simple example:

```javascript
const response = await fetch(downloadUrl, {
  credentials: "include"
});

if (!response.ok) {
  throw new Error("Download failed");
}

const blob = await response.blob();
const objectUrl = URL.createObjectURL(blob);
const link = document.createElement("a");
link.href = objectUrl;
link.download = safeClientFilename;
document.body.appendChild(link);
link.click();
link.remove();
setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
```

This suits moderate-sized files because `response.blob()` buffers the payload in browser memory. Object URL revocation is delayed so the browser can start the download; real apps should manage URL lifecycles and revoke once unneeded. For large files, prefer browser navigation to an authorized URL or appropriate streaming/download mechanisms. `safeClientFilename` should come from trusted, sanitized metadata; never inject raw header values into the DOM or attributes without parsing/validating.

### 13.3. Parsing `Content-Disposition` Client-Side

If JavaScript parses filenames from responses, use a well-tested `Content-Disposition` parser rather than splitting on `;` or `=`. Quoting, escaped quotes, and `filename*` can break naive parsers. Servers must still produce valid headers; clients need a safe fallback name when headers are missing or malformed.

## 14. Spring Boot: Building Download Responses

### 14.1. Building `Content-Disposition` with a Builder

With Spring Framework's `ContentDisposition` builder, construct headers safely instead of concatenating strings:

```java
String downloadName = "báo-cáo-tháng-10.pdf";

ContentDisposition disposition = ContentDisposition.attachment()
    .filename(downloadName, StandardCharsets.UTF_8)
    .build();
```

The builder quotes and encodes according to the Spring version's implementation. Depending on version and overload, it may emit `filename` or `filename*`; do not assume one call always emits both parameters. If the API contract requires an ASCII fallback alongside UTF-8, use a tested RFC 6266/8187 helper/library or custom formatter verified against parsers and browsers; never concatenate raw input into headers. Never pre-percent-encode strings passed to a builder that encodes them again.

### 14.2. `ResponseEntity` with `Resource`

Example for small files or safely managed resources:

```java
ResponseEntity<Resource> download(FileRecord file, Principal principal) {
    AuthorizedFile authorized = fileService.authorizeDownload(
        principal, file.id());

    Resource resource = storageService.openResource(authorized.storageKey());
    ContentDisposition disposition = ContentDisposition.attachment()
        .filename(authorized.safeDownloadName(), StandardCharsets.UTF_8)
        .build();

    return ResponseEntity.ok()
        .contentType(authorized.mediaType())
        .contentLength(authorized.sizeBytes())
        .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
        .header("X-Content-Type-Options", "nosniff")
        .cacheControl(CacheControl.noStore().cachePrivate())
        .body(resource);
}
```

This is an illustrative example. `authorizeDownload` must verify tenant/object permissions and file state before opening streams. `storageKey`, media type, length, and safe filename must come from verified server-side metadata. `Resource` lifecycles must be explicit; never return a stream closed before the framework writes the body.

With `InputStreamResource`, determining content length may consume the stream or fail depending on implementation. Set length only when metadata is trusted and the representation is untransformed. Never call `getInputStream()` repeatedly on a one-shot resource.

### 14.3. `StreamingResponseBody`

For large files, use `StreamingResponseBody` to copy streams in chunks:

```java
ResponseEntity<StreamingResponseBody> downloadLarge(
        UUID fileId, Principal principal) {

    AuthorizedFile file = fileService.authorizeDownload(principal, fileId);
    ContentDisposition disposition = ContentDisposition.attachment()
        .filename(file.safeDownloadName(), StandardCharsets.UTF_8)
        .build();

    StreamingResponseBody body = output -> {
        try (InputStream input = storageService.openStream(file.storageKey())) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
            }
            output.flush();
        }
    };

    return ResponseEntity.ok()
        .contentType(file.mediaType())
        .contentLength(file.sizeBytes())
        .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
        .header("X-Content-Type-Options", "nosniff")
        .cacheControl(CacheControl.noStore().cachePrivate())
        .body(body);
}
```

Production implementations must add cancellation handling, timeouts, exception logging, and concurrency bounds matching infrastructure limits. `StreamingResponseBody` runs on an async executor; configure bounded threads/queues to avoid unbounded work. Client disconnects can cause `write` to throw `IOException`; close streams cleanly via try-with-resources and avoid blind retries.

With object storage, stream/download against a pinned version or generation ID so metadata and bytes match the exact same object version. If objects can mutate between authorization and stream open, use immutable keys/versions or conditional reads to defeat TOCTOU.

### 14.4. Error Mapping

Pre-body errors can be mapped per contract:

| Scenario | Typical Status |
|---|---|
| Unauthenticated | `401 Unauthorized` |
| No file permission | `403 Forbidden` or `404` per anti-enumeration policy |
| File nonexistent/deleted | `404 Not Found` |
| File not ready or state blocks download | `409 Conflict` or contract-defined status |
| Unsatisfiable range | `416 Range Not Satisfiable` |
| Storage temporarily unavailable before streaming | `503 Service Unavailable` |

Once the body begins streaming, switching cleanly to Problem Details is not guaranteed. Log internally and terminate the stream safely. Never expose exception messages or storage URLs in responses.

## 15. Recommended Download Processing Architecture

A testable download service separates responsibilities:

| Component | Responsibility |
|---|---|
| `FileAccessPolicy` | Evaluates actor, tenant, action, and sharing rules |
| `FileMetadataService` | Provides trusted version, length, media type, and display name |
| `FilenamePolicy` | Sanitizes, builds ASCII fallbacks, and handles Unicode extended parameters |
| `RepresentationResolver` | Selects original, preview, or transformed representation |
| `RangeProcessor` | Parses `Range`, `If-Range`, and produces version-pinned byte intervals |
| `StorageReader` | Opens streams against immutable object keys/versions |
| `DownloadResponseFactory` | Produces consistent statuses and headers |
| `AuditService` | Records actor, file, tenant, outcome, and delivery mode |

Overall flow:

```mermaid
flowchart TD
    R[GET /files/{id}/download] --> A[Authenticate]
    A --> M[Load metadata by ID + authorized scope]
    M --> Z{Can download?}
    Z -- No --> D[Deny without leaking metadata]
    Z -- Yes --> V[Resolve immutable version and representation]
    V --> H[Build safe Content-Disposition and headers]
    H --> C[Evaluate conditional and Range headers]
    C --> S[Open bounded storage stream]
    S --> T[Stream with timeout/backpressure]
    T --> L[Audit outcome and release resources]
```

Authorization must occur before processing conditional/range responses that might disclose metadata. `Open bounded storage stream` happens only after resolving a valid object version and permissions.

## 16. Testing Download Responses

### 16.1. `Content-Disposition` and Filenames

| Test Group | Input/Scenario | Expected Outcome |
|---|---|---|
| Attachment | Normal PDF/CSV download | Includes `attachment` and safe filename |
| Inline | Preview of allowed type | `inline` only per policy and verified media type |
| Unicode | Vietnamese diacritic filename | Valid `filename*` UTF-8; optional ASCII fallback |
| Quotes/semicolons | Filename containing `"`, `;` | Properly encoded/quoted without breaking header grammar |
| CRLF | Filename with CR/LF/controls | Rejected or stripped before header construction; no injected headers |
| Path traversal | `../../secret`, `C:\\temp\\x` | Never affects storage key; display name sanitized |
| Long name | Extremely long filename | Truncated/rejected per policy |
| Bidi/controls | Filename with bidi override or invisible chars | Stripped or safely represented per policy |
| Extension spoof | `report.pdf.exe` or MIME mismatch | Media type and extension follow verified metadata |
| Duplicate parameters | Header with multiple `filename`/`filename*` | Server never emits duplicate or ambiguous parameters |

### 16.2. MIME Types and Browser Handling

- MIME type matches verified content.
- Unknown file formats use `application/octet-stream` and `attachment` per policy.
- `X-Content-Type-Options: nosniff` is present on applicable responses.
- HTML/SVG/uploaded active content never renders on origins holding session cookies without isolation.
- Preview endpoints never return original files when the user is authorized only for redacted versions.
- `Cache-Control` fits sensitive data; CDNs never cache across tenants.

### 16.3. Authorization and Tenant Isolation

| Principal | Own File | Other Tenant's File | Deleted/Expired File |
|---|---|---|---|
| Anonymous | `401` | Undisclosed | Undisclosed |
| User A | Per permission | `403` or `404` per policy | Denied |
| User B (same tenant) | Per share/role | Per share/role | Denied |
| User (other tenant) | Denied by default | Denied | Undisclosed |
| Operator | Per privileged policy/audit | Per privileged policy/audit | Per retention/legal hold |

Test `GET`, `HEAD`, `Range`, `If-None-Match`, `If-Modified-Since`, presigned URL issuance, and actual downloads. Do not test only `GET 200`.

### 16.4. Range and Conditional Requests

| Request | Expected Outcome |
|---|---|
| No `Range` | `200` with full representation |
| `Range: bytes=0-99` | `206`, `Content-Range: bytes 0-99/total`, body exactly 100 bytes |
| Valid suffix range | `206` with trailing bytes per semantics |
| Open-ended range | `206` through end of representation |
| Out-of-bounds range | `416` and `Content-Range: bytes */total` if permitted to disclose |
| `If-Range` matching strong ETag | Returns `206` for range |
| `If-Range` mismatch | Returns full `200` |
| `If-None-Match` match | `304` after authorization succeeds |
| `HEAD` | Matching headers, empty body |
| Multiple ranges | Proper `multipart/byteranges` or policy ignore/reject |
| Object version change | Never splices bytes across versions; validator/version checked |

### 16.5. Streaming and Failures

- Large files stream with bounded memory.
- Client disconnects close upstream streams and release connections.
- Storage timeouts and mid-stream errors are logged without leaking exceptions.
- Concurrency limits and tenant quotas take effect.
- `Content-Length` matches the exact body representation.
- When length is unknown, the response omits guessed lengths.
- File version is pinned between metadata lookup and stream open.
- Presigned URLs enforce TTL, scope, and response overrides; URLs never appear in logs.

## 17. Logging, Monitoring, and Incident Response

### 17.1. Logs/Audits

Record fields needed for investigation:

- Request ID/trace ID.
- Verified actor, tenant, and authorization outcome.
- File ID, version/generation, and action.
- Response status, bytes sent, range vs. full response, and delivery mode.
- Logical storage provider, latency, and failure category.
- Presigned URL issuance events, TTL, and scope—without full URLs/signatures.
- Client disconnects, timeouts, cancellations, and stream errors.

Never log bearer tokens, cookies, signed URL queries, raw file bytes, or sensitive content. Never log unsanitized client-sent filenames directly as raw fields due to log injection risks.

### 17.2. Metrics

Monitor:

- Download counts/bytes by route, tenant tier, and media type.
- Authorization denials and cross-tenant attempts.
- `Range`/`206`/`416` ratios and conditional `304` ratios.
- Stream duration, throughput, active streams, and disconnect rates.
- Storage latencies/errors, retries, and connection pool saturation.
- Presigned URL issuances/expirations/accesses if storage logs are available.
- Cache hit/miss rates and cache policy mismatches.
- Previews/downloads broken down by content type.

Never attach raw file IDs, user IDs, or filenames as unbounded-cardinality metric labels. Use route templates, media types, and error categories.

### 17.3. When Download Leakage Is Suspected

1. Identify the file/object version, tenant, actor, and delivery path (proxy, CDN, or signed URL).
2. Revoke revocable capabilities; rotate signing keys or adjust policies if signing credentials leaked.
3. Invalidate exposed URLs or object versions as supported by the provider.
4. Audit CDN/shared caches and purge mis-scoped cached representations.
5. Inspect access logs to determine which byte ranges were downloaded.
6. If the file contained credentials/secrets, treat as a secret compromise and rotate them.
7. Fix authorization/caching/response policies and add regression tests.

## 18. Pre-Release Checklist

- [ ] Download endpoints authenticate callers and verify object/tenant permissions before opening streams.
- [ ] `GET`, `HEAD`, `Range`, conditional requests, and signed URL issuance share consistent authorization.
- [ ] Storage keys come from server-side metadata, never client filenames or paths.
- [ ] `Content-Disposition` chooses `attachment`/`inline` according to content type and use case.
- [ ] Filenames are sanitized, length-bounded, and stripped of dangerous controls/CRLF/path separators/bidi chars.
- [ ] Unicode names use UTF-8 `filename*` with valid ASCII `filename` fallbacks where needed.
- [ ] Headers are constructed via builders/libraries, never raw string concatenation.
- [ ] `Content-Type` comes from verified content/metadata, never upload-time client MIME claims.
- [ ] `X-Content-Type-Options: nosniff` and browser origin isolation are appropriately applied.
- [ ] Active/untrusted files never render on origins holding session cookies without sandboxing/isolation.
- [ ] `Content-Length` matches the representation; lengths are never guessed when streaming/transforming.
- [ ] Private files use appropriate `Cache-Control`; shared caches never share responses across tenants.
- [ ] `ETag`/`Last-Modified` do not leak metadata and authorization runs before `304`/`416`.
- [ ] `Range`/`If-Range` are handled properly, multi-ranges bounded, and file versions never mixed.
- [ ] Streaming uses bounded buffers/concurrency/timeouts; client disconnects close upstream reads.
- [ ] Presigned URLs are scoped capabilities with short TTLs and are excluded from logs.
- [ ] Cross-origin JavaScript can read `Content-Disposition` only when intentionally exposed via CORS.
- [ ] Tests cover Unicode filenames, CRLF, traversal, MIME, IDOR, tenants, `Range`, `HEAD`, `304`, and streaming failures.
- [ ] Audits/metrics support investigation while excluding tokens, signed URLs, and file contents.

## Conclusion

Secure download responses combine object authorization, trusted metadata, standard-compliant `Content-Disposition` encoding, appropriate MIME/cache policies, and bounded streaming. `attachment`/`inline` merely guide user agents; `filename`/`filename*` merely suggest filenames. They never replace access controls, content validation, or origin isolation. When supporting `Range`, conditional requests, or presigned URLs, pin the exact file version and verify permissions before disclosing metadata or transmitting bytes. This approach keeps download APIs browser-compatible while protecting data and system resources.
