# Content-Disposition and File-Serving Layer Responsibilities

## 1. Context: Serving a File Is More Than Sending Bytes

A Spring Security application serves many kinds of resources: public CSS and JavaScript, avatars, PDF contracts, payslips, user-uploaded documents, and system exports. For `GET /api/documents/{id}/download`, the server must not only return the right content; it must also decide:

- Whether the requester **is authorized** to view and download **that exact file**.
- Whether the response is meant for the browser to **display inline** or **handle as a file download**.
- Whether `Content-Type` accurately describes the bytes and `Content-Disposition` suggests safe handling/filename.
- Whether HTTP caches in the browser, reverse proxy, or CDN may store the response.
- Whether large files, streaming, `Range`/`206 Partial Content`, and resumable downloads must be supported.
- When an error occurs or the user logs out, how data could be replayed or linger in client-side storage.

If any step fails, `Content-Disposition: attachment` **cannot by itself prevent data leaks, path traversal, XSS via untrusted files, or cross-account reads**.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. Within HTTP/browser defense layers such as CSRF, CORS, security headers, CSP, HSTS, HTTP firewalls, and session protection, this lesson focuses on **`Content-Disposition` and file-serving layer responsibilities** in both Spring MVC/Servlet and Spring WebFlux/Reactive. Learners will design secure download endpoints, distinguish inline/attachment flows, test headers, authorization, and caching/CDNs, and diagnose deployment issues.

After this lesson, you will be able to:

1. Explain `inline`, `attachment`, `filename`, and `filename*` under HTTP semantics, and distinguish them from multipart uploads.
2. Choose `Content-Type`, `Content-Disposition`, `Cache-Control`, and `X-Content-Type-Options` suited for public documents, private documents, and untrusted files.
3. Build a file-serving layer with **authentication, record-level authorization, safe storage key lookup, download filename normalization, and controlled streaming**.
4. Return `ResponseEntity<Resource>` in Spring MVC and Reactive, understanding the conditions for HTTP Range support.
5. Avoid common flaws such as IDOR, path traversal, header injection, content sniffing, shared caching, and uncontrolled signed URL redirects.
6. Write tests for both authorized and denied paths, from application unit tests to browser/CDN checks.

## 2. What Is `Content-Disposition`?

`Content-Disposition` is an HTTP response header expressing **how the user agent should present or handle the response content**, typically rendered inline (*inline*) or downloaded (*attachment*). It does not replace `Content-Type`, does not verify file format, and does not grant permissions to the caller.

Two examples carrying the same PDF bytes yet expressing **different intent**:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: inline; filename="manual.pdf"
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="manual.pdf"
```

Browsers can display the PDF with `inline` if supported and permitted by policy; with `attachment`, browsers typically treat it as a download and may suggest the filename. Whether a Save As dialog appears or the file saves automatically depends on the browser, user settings, download manager, and OS. **There is no guarantee every browser behaves identically.**

### 2.1. Key Directives and Parameters

| Component | Meaning | Notes |
| --- | --- | --- |
| `inline` | Permits displaying as part of a page/viewer if supported by the user agent | **Does not** make untrusted content safe |
| `attachment` | Instructs the browser to treat the response as an attachment/download | Does not verify the downloader or remove malware in the file |
| `filename="file.pdf"` | Suggested filename, broadly compatible across clients | Must be quoted/escaped and normalized; clients may alter names when saving |
| `filename*=UTF-8''...` | Extended-encoded suggested filename (RFC 8187) | Useful for Vietnamese and Unicode; support depends on user agent |
| Header omitted | Browser decides per MIME, context, and internal policy | Do not rely on defaults when forcing a download matters |

Valid single-line format example:

```http
Content-Disposition: attachment; filename="bao-cao.pdf"
```

Unicode filename example:

```http
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
```

When both parameters are sent, clients supporting `filename*` should prefer that value. ASCII `filename` aids compatibility with older clients. However, **never manually assemble `filename*` from raw input**; use the framework's encoding API and test target browsers.

### 2.2. `Content-Type` Is Not `Content-Disposition`

Suppose the same URL returns a private PDF:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Cache-Control: no-store
X-Content-Type-Options: nosniff
```

Four headers address four responsibilities:

- `Content-Type`: the representation is genuinely a PDF.
- `Content-Disposition`: recommends downloading and suggests a filename.
- `Cache-Control`: prevents compliant HTTP caches from storing the private body.
- `X-Content-Type-Options: nosniff`: restricts browsers from using mismatched MIME responses in spec-defined contexts.

**Authentication and authorization remain separate steps**: even with completely accurate headers, if Bob can swap an ID to download Alice's invoice, the endpoint is still vulnerable.

### 2.3. `Content-Disposition` in Multipart Uploads Is Different

An upload form may send:

```http
POST /api/uploads HTTP/1.1
Content-Type: multipart/form-data; boundary=demo

--demo
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

<bytes>
--demo--
```

`form-data` in a **multipart part** describes the form field and client-side filename; it is **not** a response download directive. The uploaded `filename` is **untrusted input**: never use it as a server storage path, and never use it as a display/download name without sanitization.

In particular, RFC 6266/8187 `filename*` conventions for download responses must not be copied verbatim to multipart `form-data`; RFC 7578 rules differ.

## 3. `inline` vs. `attachment`: Choose by Source and Trust Level

A system may permit previewing PDFs generated by the application itself while requiring downloads for untrusted uploaded files. Never decide solely based on `.html` or `.pdf` extensions.

| File category | Suggested handling | Rationale |
| --- | --- | --- |
| Public guide PDF with verified content | `application/pdf`; `inline` or `attachment` per product | Safe to preview; publicly cacheable if bytes are public |
| Private PDF invoice, format verified | `application/pdf` + `attachment` + `no-store` | Avoid unnecessary inline preview, protect cache |
| Public product images | `image/png` / `image/jpeg`; usually inline | Suitable for `<img>`; long cache if URL is versioned |
| User data CSV export | `text/csv` + `attachment` + `no-store` | Avoid shared caches, prompt download; also guard against CSV/formula injection |
| Arbitrary/untrusted uploaded file | `application/octet-stream` + `attachment`, consider separate origin | Never let browsers render HTML/SVG under the application origin |
| User-authored HTML needing preview | Preview only in a **sandboxed/isolated origin** with strict rules | `inline` on an origin holding app cookies is dangerous |
| Internal-only uploaded ZIP/images/docs | Verified MIME or `octet-stream`; attachment per intent | Validate file types, permissions, size limits, and malware |

`attachment` is a helpful signal, yet **not a sandbox**: users can still open downloaded files in a browser or another application. For externally supplied SVG/HTML/PDF, validation, malware scanning (where required), and safe origin design remain essential.

## 4. Download Filenames: Display Metadata Is Not a Storage Key

A common design mistake is using the same string for both the **physical storage path** and the **download filename**. This increases the risk of path traversal, exposing directory names, control-character injection, or file overwrites.

Good design separates three concepts:

| Attribute | Example | Source and responsibility |
| --- | --- | --- |
| Public document ID | `bb40ecf4-...` | Path-free identifier; used only to look up metadata |
| Internal storage key | `private/2026/11/7c8e...bin` | Server-generated or verified metadata; **never** taken directly from client filenames |
| Safe display/download name | `bao-cao-thang-11.pdf` | Normalized metadata with safe fallback and length limit |

For example, uploading `../../config/application.yml` must never construct a filesystem path directly from that string. For a filename like `hóa-đơn.pdf`, the challenge is valid Vietnamese encoding in `Content-Disposition`. These two concerns are **distinct**: proper header encoding does not mean a storage path or suggested name is safe.

### 4.1. Risks with Unchecked Filenames

- `../`, `..\\`, slash/backslash characters: can lead to traversal if used in paths or unsafe filenames on client save.
- CR, LF, and control characters: risk breaking response header syntax if concatenated unchecked.
- Double quotes, semicolons, and non-ASCII characters: require proper header encoding/escaping rules.
- Unicode bidirectional controls and homoglyphs: can make a filename **visually disguise** its true extension/order.
- Long names, reserved Windows filenames, or leading dots: can cause client compatibility errors on download.
- Double extensions like `invoice.pdf.html`: can mislead users about the real format.
- `%` characters and escape sequences: different clients may handle them inconsistently.

**Strategy:** Normalize display names against an allowlisted character/Unicode range, strip path segments and control characters, cap length, align extensions with verified formats, and provide a fallback name like `download.bin`. This belongs in the **file metadata/service layer**, not the browser.

### 4.2. Using Spring's `ContentDisposition` Builder

Instead of:

```java
// Wrong: never concatenate client-supplied names directly.
response.setHeader("Content-Disposition",
    "attachment; filename=\"" + untrustedName + "\"");
```

use:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;

String safeName = "bao-cao-thang-11.pdf"; // Normalized by service.
ContentDisposition value = ContentDisposition.attachment()
    .filename(safeName, StandardCharsets.UTF_8)
    .build();

response.setHeader(
    HttpHeaders.CONTENT_DISPOSITION, value.toString());
```

`ContentDisposition` formats and encodes parameter values per Spring's API. It **does not automatically eliminate every filename hazard or enforce product naming rules**. Always pair it with an independent `safeName` sanitizer and test names containing accents, quotes, backslashes, spaces, and control characters. Depending on Spring version, the exact serialized header string may vary; do not write tests matching a guessed encoding byte-for-byte.

### 4.3. Response Filenames vs. Multipart Request Filenames

Per Spring's `ContentDisposition.Builder`, the `filename(name, UTF_8)` overload uses response parameter encoding; do not use this extended encoding when building `Content-Disposition` for a `multipart/form-data` upload part because RFC 7578 rules differ. On the upload-receiving side, validate client-supplied filenames directly rather than treating the download response builder as an input sanitizer.

## 5. True Responsibilities of the File-Serving Layer

A secure download endpoint combines multiple steps, not merely a controller returning a `Resource`:

```mermaid
flowchart TD
    A["GET /api/documents/{id}/download"] --> B["Spring Security authenticates caller"]
    B --> C["Service looks up metadata by ID"]
    C --> D{"Is caller authorized for document + tenant?"}
    D -- "No" --> E["403 or 404 per policy; emit no bytes"]
    D -- "Yes" --> F["Verify file status, type, and storage key"]
    F --> G["Build safe filename and response metadata"]
    G --> H["Content-Type + Content-Disposition + no-store + nosniff"]
    H --> I["Stream Resource / support Range if designed"]
    I --> J["Client receives authorized bytes"]
```

### 5.1. Per-Object Authorization, Not Just `authenticated()`

The rule:

```java
.requestMatchers("/api/documents/**").authenticated()
```

only requires the request to be logged in. It **does not prove** the caller is allowed to download any given `documentId`. If Alice owns document `D1` and Bob can send `GET /api/documents/D1/download` and receive the body, that is an **IDOR / Broken Object Level Authorization** flaw even though Spring Security's filter chain ran properly.

The service must check owner/tenant/permissions on the requested record **before opening the file or signing a URL**, and enforce explicit policies for admins, shared documents, or public documents.

### 5.2. Safely Mapping IDs to Storage Keys

Never design like this:

```java
// Wrong: user can manipulate the path directly.
Path requested = Path.of("/data/uploads", userProvidedPath);
return new FileSystemResource(requested);
```

Better design: clients know only a `UUID` or opaque document identifier; the service looks up stored metadata and retrieves a server-controlled storage key. On a filesystem, verify the resolved path stays inside the allowed root directory after proper normalization/canonicalization, guarding against symbolic links and race conditions. On object storage, restrict buckets/prefixes and IAM rather than using raw user-chosen object keys.

### 5.3. Format and Content Trustworthiness

An upload claiming `Content-Type: application/pdf` **does not prove the bytes are PDF**. Enforce upload validation policies (file magic/signature, parser or scanner, size limits, allowed file types). If untrusted content must be served, never render arbitrary HTML/SVG on an origin holding system login cookies.

If the service confirms the file is a valid PDF, it may set `application/pdf`. If the goal is **downloading untrusted bytes** without a verified MIME type, use `application/octet-stream` with `attachment`. This guides the client; it does not eliminate the risk of a user opening the file later.

### 5.4. Stream and Resource Management

For large files, avoid reading all bytes into a `byte[]` or `ByteArrayResource` unless explicitly needed and bounded. Prefer `Resource`/streaming mechanisms with proper concurrency limits and timeouts; when a read source fails, ensure file handles and storage connections are released per lifecycle.

Operational points:

- Emit `Content-Length` **only when the exact byte size** of the body is known; never guess and never drain a stream just to compute size.
- Reading from network/object stores can block; in WebFlux, avoid blocking the event loop.
- Handle client disconnects, aborted downloads, mid-stream errors, and resource limits.
- `HEAD` may return metadata, yet must enforce the **same authorization checks** as GET.
- `Range` support must never relax authorization; every partial request must be authenticated and authorized.

### 5.5. Controlling Information Disclosure on Denial

If a file does not exist, was deleted, is quarantined, or the user lacks permission, the endpoint must return an appropriate status without **leaking physical paths, internal buckets, secrets, or another user's details**. Depending on your threat model, unauthorized documents may return `404 Not Found` to avoid confirming existence, or `403 Forbidden` to reflect API policy. Consistency and testing matter; never load file bytes before checking permissions.

## 6. Spring Security Servlet: Protecting the Route Before Loading the File

Example app with public assets at `/assets/**`, authenticated document downloads at `/api/documents/**`, and authentication required elsewhere.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .requestMatchers("/api/documents/**").authenticated()
                .anyRequest().authenticated())
            .build();
    }
}
```

This example keeps default security headers, typically including `X-Content-Type-Options: nosniff` and anti-HTTP-caching headers. Never disable `http.headers(...)` to work around download issues. In practice, add form login/sessions or bearer tokens, CSRF, CORS, method security, and logout per deployment requirements.

### 6.1. Document Download Service Contract

Decouple the service from the HTTP controller:

```java
import org.springframework.core.io.Resource;
import java.util.UUID;

record AuthorizedFile(
    Resource resource,
    String safeDownloadName,
    long contentLength,
    boolean verifiedPdf
) {}

interface AuthorizedFileService {
    AuthorizedFile loadAuthorized(UUID documentId, String username);
}
```

`AuthorizedFileService` is an illustrative interface. Real implementations must verify document ownership/tenant, file status, storage location, normalized download filename, and accuracy of `contentLength`. When length is unknown, adapt the contract to represent an unknown size and **omit `Content-Length`**.

### 6.2. Returning `ResponseEntity<Resource>` with Full Headers

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrivateDownloadController {

    private final AuthorizedFileService files;

    PrivateDownloadController(AuthorizedFileService files) {
        this.files = files;
    }

    @GetMapping("/api/documents/{id}/download")
    ResponseEntity<Resource> download(
            @PathVariable UUID id,
            Authentication authentication) {

        AuthorizedFile file =
            files.loadAuthorized(id, authentication.getName());

        ContentDisposition disposition = ContentDisposition.attachment()
            .filename(file.safeDownloadName(), StandardCharsets.UTF_8)
            .build();

        MediaType mediaType = file.verifiedPdf()
            ? MediaType.APPLICATION_PDF
            : MediaType.APPLICATION_OCTET_STREAM;

        return ResponseEntity.ok()
            .contentType(mediaType)
            .header(HttpHeaders.CONTENT_DISPOSITION,
                    disposition.toString())
            .cacheControl(CacheControl.noStore())
            .contentLength(file.contentLength())
            .body(file.resource());
    }
}
```

A response for a private PDF might look like:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Cache-Control: no-store
X-Content-Type-Options: nosniff
Content-Length: 20480
```

Actual `Content-Length`, filename, and Spring header encoding depend on metadata; the response above is illustrative. `nosniff` comes from Spring Security when the request's filter chain includes the default header writer. `Cache-Control: no-store` is explicitly set by the controller for private files.

For single-use input streams, inspect the `Resource` type and Spring's handling capabilities; `InputStreamResource` has limitations around length calculation and HTTP Range requests. Never do `new InputStreamResource(alreadyReadStream())` and consume the entire input stream just to measure length before sending.

### 6.3. Why Should Controllers Never Know Physical Paths?

The controller above accepts only `UUID` and `Authentication`, then delegates to the service. The service handles querying the record, verifying permissions, and obtaining the `Resource` from a controlled store. This separation is beneficial:

- The HTTP layer manages statuses, headers, and content negotiation.
- The domain/service layer enforces **who may download what**.
- The storage layer opens files/objects by internal key, respecting resource policies.

Layer separation lets you swap the filesystem for S3-compatible object storage or database blobs without pushing access checks into URL names or query strings.

## 7. Spring WebFlux (Reactive): Same Policies, Different Delivery Model

In WebFlux, use `SecurityWebFilterChain` and `ServerHttpSecurity`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/assets/**").permitAll()
                .pathMatchers("/api/documents/**").authenticated()
                .anyExchange().authenticated())
            .build();
    }
}
```

### 7.1. Reactive Service and Controller

This is a **standalone alternative**—do not register alongside the Servlet controller in Section 6 on the same endpoint.

```java
import java.util.UUID;
import org.springframework.core.io.Resource;
import reactor.core.publisher.Mono;

record ReactiveAuthorizedFile(
    Resource resource,
    String safeDownloadName,
    long contentLength,
    boolean verifiedPdf
) {}

interface ReactiveAuthorizedFileService {
    Mono<ReactiveAuthorizedFile> loadAuthorized(
        UUID documentId, String username);
}
```

```java
import java.nio.charset.StandardCharsets;
import java.security.Principal;
import java.util.UUID;

import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveDownloadController {

    private final ReactiveAuthorizedFileService files;

    ReactiveDownloadController(ReactiveAuthorizedFileService files) {
        this.files = files;
    }

    @GetMapping("/api/documents/{id}/download")
    Mono<ResponseEntity<Resource>> download(
            @PathVariable UUID id, Mono<Principal> principal) {

        return principal.flatMap(p ->
            files.loadAuthorized(id, p.getName())
        ).map(file -> {
            ContentDisposition disposition = ContentDisposition.attachment()
                .filename(file.safeDownloadName(), StandardCharsets.UTF_8)
                .build();

            MediaType mediaType = file.verifiedPdf()
                ? MediaType.APPLICATION_PDF
                : MediaType.APPLICATION_OCTET_STREAM;

            return ResponseEntity.ok()
                .contentType(mediaType)
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .cacheControl(CacheControl.noStore())
                .contentLength(file.contentLength())
                .body(file.resource());
        });
    }
}
```

Security requirements **do not change**: callers must be authorized for the specific file before opening or streaming bytes; display filenames and storage keys stay separate; use `no-store` for private data, trustworthy MIME types, and `attachment` when downloading.

### 7.2. `Mono` Does Not Automatically Make File Reads Non-Blocking

If `loadAuthorized(...)` uses synchronous JDBC, calls filesystem/blocking object-storage SDKs, or opens streams directly on the event loop wrapped in `Mono.just(...)`, the app can still **block the event loop**. Services must use genuinely reactive storage/drivers or offload blocking work to a scheduler built for blocking I/O (such as bounded elastic) with proper resource cleanup.

For very large files or object-store streams, consider `Flux<DataBuffer>` and `DataBufferUtils`, managing backpressure, timeouts, and cancellation. Never materialize large files into `byte[]` just because an API returns `Mono`.

### 7.3. Setting Headers Before Response Commit

WebFlux `ServerHttpResponse` and `ServerResponse` allow modifying headers only **before the response is committed**. Once streaming starts, modifying `Content-Disposition`, `Content-Type`, or `Cache-Control` cannot be guaranteed to take effect. `ResponseEntity` provides a clean way to declare status/headers/body before the write phase.

## 8. HTTP Range, 206, Resumable Downloads, and Large Files

Many clients download videos, PDFs, or large files in chunks. HTTP allows requests to send:

```http
GET /api/documents/<id>/download HTTP/1.1
Range: bytes=0-1023
```

The server may reply:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Range: bytes 0-1023/65536
Content-Length: 1024
Cache-Control: no-store
```

This is an illustrative response, not proof an app automatically supports all range forms. If ranges are unsupported, servers may ignore `Range` and return the full representation with `200` per HTTP rules; invalid range requests may yield `416 Range Not Satisfiable`.

### 8.1. Conditions for Automatic Support in Spring MVC/WebFlux

Per Spring Framework documentation, when an annotated controller returns `Resource` or `ResponseEntity<Resource>`, Spring can handle `Range` transparently under certain conditions:

- The `Resource` **is not an `InputStreamResource`**.
- For `ResponseEntity<Resource>`, the initial status must be **`200 OK`**.
- The resource must support byte-range access (such as file resources supporting re-reads).
- An appropriate converter/writer is present and the app does not bypass support with custom manual response writing.

With `InputStreamResource` wrapping a single-read stream, automatic HTTP Range is not supported by default. If your app needs resumable downloads from object storage, you may need to map ranges onto storage requests manually and build compliant `206` responses; never assume every stream is random-access.

### 8.2. Every Range Request Still Requires Authorization

If Alice had download permission yet logged out between two resume requests:

```http
GET /api/documents/<id>/download
Range: bytes=8192-16383
Cookie: JSESSIONID=<invalidated-session>
```

the server must evaluate the new request under **current permissions**. Never return `206` merely because the client knows a `Range`, `ETag`, or previously used URL. Likewise, if a CDN sits in front, ensure **ranges of private documents are never shared-cached**.

### 8.3. `HEAD`, `ETag`, and `If-Range`

- `HEAD` can supply bodyless metadata, yet must enforce the same authorization rules as `GET`.
- `ETag` and `Last-Modified` help clients revalidate or verify representation consistency.
- `If-Range` asks the server for a partial response **only if the validator matches**, otherwise returning the full representation per HTTP semantics.
- For sensitive documents, `no-store` keeps bodies out of HTTP caches; validators are not authorization tools.
- When returning `206`, `Content-Range` and `Content-Length` must describe **the actual byte slice sent**, rather than blindly using the total file size.

To test, send a real `Range` GET rather than only a `HEAD` request; observe status, headers, and body byte count.

## 9. Direct Serving, Gateway Acceleration, or Signed URLs?

Three common delivery architectures:

| Byte delivery approach | Benefits | Security checks required |
| --- | --- | --- |
| Spring controller returns `ResponseEntity<Resource>` | Easy control of headers, permissions, and app logging | Streaming, timeouts, connection limits, and blocking I/O |
| Reverse proxy uses authorized internal mechanism (e.g., internal redirect/acceleration) | Offloads byte transfer from the app | Serve only after permission checks; block direct external access to internal paths, pass metadata safely |
| Redirect or issue time-limited **signed URL** to object store/CDN | Offloads large bytes, scales bandwidth | A signed URL is a capability and can be shared; restrict object/method/TTL, logging, and cache policy |

### 9.1. Signed URLs Do Not Eliminate Authorization Responsibility

Before generating a signed URL, Spring Security must still authenticate the caller and authorize access to the document. Signed URLs should:

- Scope strictly to the **exact object** and download operation; avoid granting bucket-listing rights.
- Use short lifetimes tailored to data sensitivity and product needs; plan early revocation if required.
- Stay out of unsafe referrers/logs, public emails, or analytics.
- Enforce HTTPS and appropriate bucket/storage policies.
- Ensure final `Content-Type`/`Content-Disposition` at storage/CDN are set correctly; controller headers **do not follow redirects to another origin automatically**.
- Never shared-cache private files under a cache key that can be mis-shared.

A signed URL remains usable until expiration even if the Spring session logs out. If policy demands immediate revocation, the architecture needs suitable controls (short TTLs, authorizing proxy, or revocation/denylist if supported).

### 9.2. Never Forward Unchecked Client Download Parameters

If clients can pass query parameters like `?filename=...&contentType=...`, **never** pass those raw values directly into `Content-Disposition` and `Content-Type` for an object. Use only server-verified metadata or an allowlist of safe media types, and control how storage/CDN applies response-override parameters.

## 10. `Content-Disposition`, `nosniff`, CSRF, CORS, and CSP

Defense mechanisms address distinct threats:

| Mechanism | Primary purpose | What it cannot replace |
| --- | --- | --- |
| `Content-Disposition: attachment` | Guides browsers to treat response as a download | Does not authenticate users or scan malware |
| `Content-Type` | Declares media type of bytes | Does not guarantee bytes match format if metadata is wrong |
| `X-Content-Type-Options: nosniff` | Restricts MIME misuse on requests like script/style | Does not sanitize HTML/SVG served with an allowed MIME |
| `Cache-Control: no-store` | Stops compliant HTTP caches from storing sensitive responses | Does not delete downloaded files from Downloads |
| CSRF protection | Blocks unwanted state-changing actions via ambient credentials | Not a file-formatting mechanism |
| CORS / same-origin policy | Controls how cross-origin JavaScript reads responses | Does not govern navigation download links or file authorization |
| CSP, sandbox, isolated origin | Reduces risk of executing/embedding untrusted active content | Does not replace filename normalization or permission checks |
| Session/bearer authorization | Controls who may download bytes | Does not fix wrong `Content-Disposition` or MIME |

### 10.1. When JavaScript Uses `fetch()` to Download a File

`Content-Disposition: attachment` is especially effective when the browser **navigates** to a download URL or a user clicks a link. However, if code runs:

```javascript
const response = await fetch("/api/documents/123/download");
```

the browser **does not automatically open a Save As dialog just because `attachment` is present**. `fetch()` hands the `Response` object to JavaScript, and the app must handle bytes explicitly (e.g., building a `Blob`/download link) or use another download approach.

For very large files, buffering the entire body into a `Blob` consumes heavy memory. When secure cookies/sessions work on the download route, `<a href="/api/documents/.../download">` may be preferable; with JS-only bearer tokens, design credential passing safely without putting tokens into query strings.

The HTML `download` attribute on `<a>` does not apply identically across cross-origin URLs; server-sent `Content-Disposition` remains critical for navigation downloads.

### 10.2. Reading `Content-Disposition` from Cross-Origin JavaScript

When a frontend at `https://app.example.com` calls a download API at `https://api.example.net` via `fetch()`, CORS must allow the appropriate origin/credentials. If the frontend needs to **read the filename from the header**:

```http
Access-Control-Expose-Headers: Content-Disposition
```

This header specifies that `Content-Disposition` may be accessed by cross-origin JavaScript once CORS succeeds, since it is not CORS-safelisted by default. Do not confuse `Access-Control-Expose-Headers` with `Access-Control-Allow-Headers` (which permits request headers).

With CORS credentials, configure explicit allowed origins per policy; never blindly combine `Access-Control-Allow-Origin: *` with credentials. Moreover, **exposing a header does not authorize downloading a document**: the origin must still enforce per-file authentication/authorization.

## 11. Browser, Reverse Proxy, and CDN Caching for Downloads

A personal PDF can be cached if a CDN "caches every GET ending in `.pdf`" even though the route is a private document API. This is a severe flaw if the same URL ID is shared across accounts or the cache key ignores sessions.

| Content category | Recommended `Cache-Control` | Rationale |
| --- | --- | --- |
| Payslips, invoices, per-user data exports | `no-store` | Prevent HTTP caches from storing private bodies |
| Per-tenant private uploaded files | `no-store` | Block shared caching and limit browser storage |
| Public documents with content-hashed URLs | `public, max-age=31536000` *(example)* | All clients may receive identical bytes; updates use new URLs |
| Public documents at stable URLs | `public, max-age=300` or `no-cache` | Bound staleness, revalidate when needed |
| Files shared via signed URLs | Depends on threat model; usually avoid shared caches if private | URL is a capability; evaluate TTL, keys, edge rules, and revocation |

Spring Security provides anti-HTTP-cache headers and `nosniff` by default. Once a controller explicitly sets `Cache-Control: no-store`, `Pragma`/`Expires` may not appear because the writer treats caching as application-managed. Verify that **the final header contains `no-store` and the edge does not override it**.

**Note:** `no-store` does not erase PDFs users already saved to Downloads. You cannot promise "revoking already-downloaded files" via logout or later response headers.

### 11.1. Never Cache Blindly by File Extension

A rule like "`*.pdf` → `public, max-age=3600`" cannot tell public PDFs apart from private payslips. At the CDN, use a **public route allowlist** and bypass `/api/documents/**`, `/api/account/**`, and `/exports/**` when tied to permissions; never rely on `.pdf`/`.zip`/`.csv` as proof of public content.

### 11.2. Error Responses Need Policies Too

`401`, `403`, `404`, `302`, and `416` can all occur during download flows. Proxies may cache errors under custom rules; never let a login redirect or an error payload holding private info stay cached longer than intended. Check headers/cache policies on **both success and denial branches** and behind gateways.

## 12. Testing with HTTP Clients and Browsers

### 12.1. Test Real GET Requests Instead of Only HEAD

Example with test credentials:

```bash
curl -sS -D - -o /dev/null \
  -H 'Authorization: Bearer <test-token>' \
  'https://app.example.com/api/documents/00000000-0000-0000-0000-000000000001/download'
```

Expected for an authorized private file:

- Status `200` (or `206` if a supported `Range` header was sent).
- Accurate `Content-Type` for the file, or `application/octet-stream` when deliberately serving untrusted bytes.
- `Content-Disposition` with `attachment` and a safely encoded/normalized filename.
- `Cache-Control` containing `no-store`, and `X-Content-Type-Options: nosniff` when security headers apply.
- No `public`/`s-maxage` injected by a misconfigured CDN.

`curl -I` sends HEAD, which sometimes takes a different code path; HEAD is useful for checking metadata, yet **insufficient** to prove GET and streaming work properly. With `curl -D - -o /dev/null`, the method remains GET while discarding the body without writing a file.

### 12.2. Testing Unicode Filenames

Use a test document named `hóa-đơn tháng 11.pdf` and verify the `Content-Disposition` response decodes sensibly in browsers. Do not assume the header string must equal a hand-built string; different Spring/client versions may emit different fallbacks and encodings.

Test names containing quotes, semicolons, spaces, control characters, and path-like strings in a **test environment** to ensure the system normalizes or rejects them before emitting headers. Never send intentional payload filenames against systems you are not authorized to test.

### 12.3. Testing Range Requests

```bash
curl -sS -i \
  -H 'Authorization: Bearer <test-token>' \
  -H 'Range: bytes=0-31' \
  'https://app.example.com/api/documents/00000000-0000-0000-0000-000000000001/download'
```

If the app and resource support ranges, you should receive `206` with `Content-Range: bytes 0-31/<total>` and a 32-byte body. If unsupported, you may receive `200` with the full body; verify against your contract. Also test `416` for invalid ranges and authorization checks prior to range handling.

### 12.4. Testing Downloads in Browsers

- Use an actual link/navigation to the download URL, not solely `fetch()`.
- Inspect DevTools Network: status, redirects, `Content-Type`, `Content-Disposition`, `Cache-Control`, `X-Content-Type-Options`.
- Verify suggested filenames across Chrome/Edge, Firefox, Safari, and mobile if supported.
- Log out, switch accounts, try an unauthorized ID, and verify neither browser nor CDN replays private bodies.
- If using signed URLs, inspect the response **at the target object storage/CDN**, not just Spring's `302` response.
- For large files, test network interruption/abort/resume and watch for leaked file handles or stream errors.

## 13. Testing Spring MVC with MockMvc

The tests below illustrate `MockMvc` with the Spring Security filter chain, a download service fixture, and a test file authorized for Alice. They **do not create** services/resources automatically; configure an appropriate test double or fixture set.

```java
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.startsWith;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PrivateDownloadMvcTest {

    @Autowired MockMvc mvc;

    private static final String FILE_URL =
        "/api/documents/00000000-0000-0000-0000-000000000001/download";

    @Test
    void attachmentHasSafeHeaders() throws Exception {
        mvc.perform(get(FILE_URL).with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CONTENT_DISPOSITION,
                startsWith("attachment")))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PDF));
    }

    @Test
    void unauthenticatedRequestMustNotReturnFile() throws Exception {
        mvc.perform(get(FILE_URL))
            .andExpect(result -> {
                int status = result.getResponse().getStatus();
                if (status == 200 || status == 206) {
                    throw new AssertionError(
                        "Private files must not be returned when unauthenticated");
                }
            });
    }
}
```

The second example **does not hardcode `401`** because form login may redirect `302` instead of returning `401` JSON. On bearer-token API endpoints configured with an entry point, you can assert `401` directly. Add a test for an **authenticated yet unauthorized** user to catch IDORs.

### 13.1. Per-File Authorization Testing

Create fixtures with two accounts, Alice and Bob, each owning a separate document. When Bob sends Alice's ID, expect `403` or `404` per API contract; **zero bytes of Alice's document** may appear.

Download authorization belongs in the service, so tests should assert that **the service checks user ID/tenant** or uses properly scoped queries, rather than testing only the `authenticated()` security matcher. If your system supports admins or document sharing, add tests for those roles too.

### 13.2. Testing Filenames and Content-Length

- Vietnamese filenames are validly encoded/escaped by the builder and decoded properly by browsers.
- Names containing path separators/CRLF are never passed through raw.
- `Content-Length`, when sent on a `200` response, matches the actual full body size.
- For `206`, `Content-Range` and `Content-Length` match the slice.
- A missing/deleted file in storage never returns `200` with an HTML error body wearing `Content-Type: application/pdf`.
- Converters never drain a single-use stream just to measure length before sending.

## 14. Testing WebFlux with WebTestClient

With a WebFlux application context wired with Spring Security test support, use `WebTestClient` and `mockUser`:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

// client bound via bindToApplicationContext(context).apply(springSecurity())
// .configureClient().build() or configured equivalently.

client.mutateWith(mockUser("alice"))
    .get().uri("/api/documents/00000000-0000-0000-0000-000000000001/download")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        "Content-Disposition", "attachment.*")
    .expectHeader().valueMatches(
        "Cache-Control", ".*no-store.*")
    .expectHeader().valueEquals(
        "X-Content-Type-Options", "nosniff");
```

This is a **test snippet**, requiring `ReactiveAuthorizedFileService` and accurate content/metadata fixtures. Header tests do not replace large-file streaming, backpressure, or owner-authorization tests; separately test expired WebSession/tokens and `Range` requests if supported.

## 15. Troubleshooting File-Serving Issues

| Symptom | Possible causes | Remediation |
| --- | --- | --- |
| PDF opens in a tab even though download was intended | Missing `attachment`, or custom browser/plugin handling | Check `Content-Disposition` on the final response and test target browsers |
| Downloaded file has garbled name or broken Vietnamese accents | Improper encoding; incompatible fallback `filename`/`filename*` | Use `ContentDisposition` builder, test Unicode names |
| Response has `Content-Disposition` yet `fetch()` does not open Save As | `fetch()` returns a `Response` object to JS | Use direct navigation/link download or handle `Blob`/stream explicitly |
| Bob downloads Alice's file by changing ID | Missing service-layer permission check (IDOR) | Authorize by document + tenant + principal before opening |
| Filename with `../` reads unintended file | Raw request filename/path concatenated into filesystem path | Resolve storage key from server metadata; constrain root and block symlinks/traversal |
| Uploaded HTML runs under app origin | Untrusted content served `inline`/`text/html` | Use `attachment`/`octet-stream`, sandbox/isolate origin as needed |
| JS/CSS blocked when served through download handler | Wrong MIME/`Content-Disposition` for script/style | Separate public asset and download routes; keep `nosniff` |
| Controller returns `no-store` yet CDN still gets HITs on private files | Edge rule forces caching or wrong cache key | Bypass, fix policy, and purge stale cached entries |
| `206` has wrong length | Total file size used as range `Content-Length` | Compute exact slice byte count; test Range responses |
| Range requests do not work | Using `InputStreamResource`, status not `200`, or storage lacks random access | Choose proper `Resource`/streaming and verify Spring range support |
| Large downloads spike RAM usage | Whole file buffered into `byte[]`, `Blob`, or memory buffer | Use streaming, cap concurrency, and handle cancellation |
| WebFlux shows high latency during downloads | Blocking I/O on event loop | Use non-blocking resources/services or offload blocking work properly |
| Browser shows clean name yet header holds suspicious characters | Builder encodes, yet filename was not sanitized | Sanitize filename in service before formatting header |
| Signed URL still downloads after logout | URL is an unexpired capability | Use short TTLs, revocation, or authorizing proxy per policy |
| Cross-origin frontend cannot read `Content-Disposition` | Header not exposed via CORS | Add `Access-Control-Expose-Headers: Content-Disposition` with safe allowed origins |
| `HEAD` succeeds while `GET` fails | Underlying file/storage stream or real path unreadable | Test real GETs, release resources, and log errors safely |

Isolation workflow:

1. Identify the **route** and protection target: public file, private file, or untrusted upload.
2. Check **authentication/authorization**: who owns the file, and does the service check before reading?
3. Inspect the **origin** response: status, `Content-Type`, `Content-Disposition`, `Cache-Control`, `Content-Length`, and body.
4. Compare with **CDN/proxy**: redirects, cache hits, header changes, signed URLs, or internal redirects.
5. Check **browser/client**: link navigation vs. `fetch()`, filename, inline rendering vs. download.
6. For large files, test **Range/interrupt/resume** and confirm zero resource leaks.
7. Re-run negative tests: another user's ID, unauthenticated, revoked token, bad filenames, deleted files, storage errors.

Never record real bearer tokens/cookies, sensitive internal paths, or customer contents in test reports.

## 16. Comprehensive Hands-on Exercise

A Spring Security application serves:

- `GET /public/guides/setup.pdf`: format-verified public user guide.
- `GET /api/payroll/slips/{id}/download`: per-employee PDF payslip.
- `GET /api/uploads/{id}/download`: user-uploaded file, potentially HTML/SVG/ZIP depending on rules.
- `GET /exports/{id}`: CSV query export with sensitive data, potentially several GB.
- A CDN currently configured with a rule caching every path ending in `.pdf` for one hour.

Observed issues: employee Bob alters the payslip ID in the URL and downloads Alice's PDF; downloaded files named `hóa đơn.pdf` render broken accents in several browsers; after logout, a signed URL still downloads files from the object store.

### Tasks

1. Identify the flaws that `Content-Disposition: attachment` **cannot prevent** in this scenario.
2. Design security rules and a download service; distinguish `authenticated()` from document ownership checks.
3. Assign `Content-Type`, `Content-Disposition`, and `Cache-Control` for all four resource groups and justify your choices.
4. Use Spring's `ContentDisposition` builder to produce safe UTF-8 download names without using raw client paths/filenames.
5. Explain why CDN caching of all `*.pdf` is dangerous and how to replace it with a public-route allowlist.
6. For large files, select an appropriate `Resource`/streaming approach and explain `InputStreamResource` limitations in Spring Range support.
7. Design scenarios for `GET`, `HEAD`, `Range`, `401`/`403`/`404`, and account-switching tests.
8. If a frontend `fetch()`es documents from another origin, explain when `Access-Control-Expose-Headers: Content-Disposition` is needed and why no Save As dialog appears automatically.
9. Propose a signed URL policy to limit continued downloads after logout while noting revocation limitations.
10. Explain how to handle user-uploaded HTML/SVG if the product wants in-browser previews.

### Solution Hints

- Payslips and per-user exports are **private data**: enforce per-record permissions, `no-store`, CDN bypass, `attachment`, and MIME matching verified formats.
- Untrusted uploaded files can return `application/octet-stream` + `attachment`; if HTML/SVG preview is required, use an isolated origin/sandbox and proper sanitization.
- Public guide PDFs can use `application/pdf` with `inline` or `attachment` per product; allow shared caching if genuinely public and cache keys are accurate.
- `authenticated()` does not prevent IDOR; the service must scope by owner/tenant/permissions before serving a `Resource` or signing a URL.
- Filenames must be sanitized in the service layer and formatted via `ContentDisposition.attachment().filename(safeName, UTF_8)`; the builder does not replace sanitization.
- For large files, use controlled `Resource`/streaming, verify Range support, and never guess content length; avoid `InputStreamResource` if relying on auto-range.
- CDNs should cache only allowlisted public URLs, never by file extension. Signed URLs require tight scoping, short TTLs, and revocation considerations; issued URLs typically remain valid until expiry.
- Tests must verify **status, headers, body, and owner**, not stop at observing a Save As dialog.

## References

- [RFC 6266 — Use of the Content-Disposition Header Field in HTTP](https://www.rfc-editor.org/rfc/rfc6266.html): `inline`, `attachment`, `filename`, and safe handling.
- [RFC 8187 — Character Set and Language Encoding for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc8187.html): encoding Unicode filename parameters.
- [RFC 7578 — multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html): `Content-Disposition: form-data` in uploads vs. downloads.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): representation metadata, conditional requests, `Range`, `206`, and `416`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): shared/private caches and `Cache-Control: no-store`.
- [Spring Framework — ResponseEntity (Spring MVC)](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responseentity.html): returning `ResponseEntity<Resource>`, metadata, and streaming.
- [Spring Framework — Range Requests (Spring MVC)](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-range.html): conditions for automatic `Range` handling with `Resource`.
- [Spring Framework — Range Requests (Spring WebFlux)](https://docs.spring.io/spring-framework/reference/web/webflux/range.html): `Range` support and `InputStreamResource` limits in Reactive.
- [Spring Framework Javadoc — ContentDisposition.Builder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ContentDisposition.Builder.html): `attachment()`, `filename(String, Charset)`, and parameters.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): `nosniff`, cache headers, and Servlet configuration.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): HTTP response headers in WebFlux.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): HTTP-level authorization and matcher limitations.
- [MDN — Content-Disposition](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Disposition): how browsers handle attachment/inline, filename, and form-data.
- [MDN — The `<a>` element and download](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): differences between direct navigation, the `download` attribute, and cross-origin sources.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): header exposure, credentials, and cross-origin response access.
