# Request Size Constraints, Multipart Uploads, and Resource Limits

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security protects applications against many HTTP and browser threats: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. However, **a request that passes authentication and CSRF can still exhaust memory, temporary disk, CPU, threads, connections, or bandwidth** if the application accepts and processes more data than designed for.

This lesson belongs to the **Protection Boundaries** chapter and focuses on **request size limits, multipart uploads, and resource consumption** across Servlet/Spring MVC and Reactive/Spring WebFlux. Our running scenario is a document upload feature:

```text
POST /api/attachments
Content-Type: multipart/form-data; boundary=...

part "file"  : PDF report
part "title" : title
Cookie       : JSESSIONID=...
X-CSRF-TOKEN : ...
```

A user with `ROLE_UPLOADER` and a valid CSRF token can still accidentally or intentionally send huge files, thousands of tiny parts, slow-drip requests, archives with extreme decompression ratios, or endless valid uploads that fill temporary storage. These failures are **not necessarily privilege escalation** in the traditional sense; they are **resource exhaustion** and business-limit failures.

Core principle:

> **Enforce limits at multiple layers and across multiple dimensions:** bytes transferred, total request size, per-file size, part count, headers/fields, decompressed bytes, persistent storage, request rate, concurrency, background jobs, and processing time.

No single setting such as `spring.servlet.multipart.max-file-size` or `spring.codec.max-in-memory-size` covers all of those dimensions. A resilient system knows **which layer can reject early**, which layers may already buffer or parse part of the request, and **what cleans up resources when requests abort**.

Examples use Java 17+, Spring Boot 3.x, and Spring Security 6.x. Units such as `MB`, `MiB`, and byte counts are stated explicitly by context and should be kept consistent in deployment. Configuration properties vary across servlet containers, HTTP servers, Spring Framework/Boot versions, and reactive connectors; verify exact docs for your target version before production rollout.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why HTTP authentication, authorization, CSRF, and HTTP firewall **do not automatically cap memory, disk, or CPU** for permitted requests.
- Distinguish `Content-Length`, chunked transfer encoding, actual bytes received, part size, part count, and post-decompression size.
- Choose appropriate limits for gateways/reverse proxies, servlet containers, multipart parsers, application services, and storage.
- Configure `spring.servlet.multipart.max-file-size`, `max-request-size`, `file-size-threshold`, and `location` in Spring MVC.
- Understand the difference between `server.tomcat.max-http-form-post-size` and **overall upload body limits**.
- Distinguish `spring.codec.max-in-memory-size` from **total request body limits** in WebFlux.
- Design multipart endpoints with authentication, CSRF, validation, quotas, and isolated staging instead of trusting browser metadata.
- Configure and govern temp disks, file handles, concurrency, request timeouts, and error/cancellation cleanup.
- Return HTTP `413 Content Too Large` (historically *Payload Too Large*), `400`, `401`, `403`, `415`, and `429` accurately without leaking sensitive data.
- Write MockMvc/WebTestClient tests for business logic alongside real HTTP tests verifying container/proxy limits.
- Diagnose valid files getting rejected, oversized requests returning wrong status codes, slow uploads, mismatched limits, and leaked temp files.

## 2. Threat Model: Valid Requests Can Still Overwhelm Resources

Consider a user who passes `SecurityFilterChain`:

```mermaid
flowchart TD
    A["Browser / HTTP client"] --> B["Ingress gateway / reverse proxy"]
    B --> C["HTTP server: connector / decoder"]
    C --> D["Multipart parser or body codecs"]
    D --> E["Spring Security: authn, authz, CSRF"]
    E --> F["Controller/service: validation, owner, quota"]
    F --> G["Staging storage / virus scanner / conversion"]
    G --> H["Persistent storage / database"]
    B -. "Body limits, timeouts, rate limits" .-> B
    C -. "HTTP parser, headers, connections" .-> C
    D -. "Part count, RAM, temp disk" .-> D
    F -. "Business quotas" .-> F
    G -. "CPU, expanded bytes, disk quota" .-> G
```

**This diagram illustrates logical responsibilities, not a guaranteed universal order:** in Servlet apps, Spring Security filters usually run before MVC controllers, yet **multipart parsing may occur before or during filtering** depending on `MultipartFilter`, `DispatcherServlet`, and integrations. Reverse proxies and servers may also read or buffer data before requests reach the security chain. In WebFlux, HTTP servers, codecs, WebFilters, and reactive body consumption follow their own lifecycle.

Therefore, never assume "a request rejected by CSRF consumes zero resources." A connection already occupies sockets/bandwidth, proxies may have spooled the body to disk, and a multipart parser may have created temp files before `403` is returned.

### 2.1. Resource Types to Govern Separately

| Resource Type | Exhaustion Scenario | Required Controls |
| --- | --- | --- |
| **Bandwidth / connections** | Huge bodies or slow-drip uploads | Ingress body limits, read timeouts, minimum-rate policies if supported |
| **RAM** | Unbounded `readAllBytes`, `getBytes`, `bodyToMono(byte[])` | Per-request decoded byte caps, bounded buffering, concurrency caps |
| **Temp disk** | Multipart parsers writing many temp files | Dedicated temp directory, disk quotas, cleanup, part/file caps |
| **CPU** | Parsing JSON/XML, malware scans, OCR, PDF rendering, decompression | Input caps, timeouts, worker queues, concurrency caps |
| **File descriptors** | Unclosed streams or channels | Bounded concurrency, try-with-resources, cancellation handling |
| **Thread pools** | Many blocking Servlet uploads or blocking the Reactor event loop | Worker pool caps; never block WebFlux event loops |
| **Persistent storage** | Repeated valid uploads over time | Per-user/tenant capacity quotas and global caps |
| **Database** | Multipart fields triggering huge batch inserts | Max field counts, batch caps, idempotency, transactions |
| **Downstream services** | Single upload fanning out scans/renders/webhooks | Job quotas, retry budgets, backpressure |
| **Responses** | Huge downloads or error payloads | Response caps, content policies, streaming |

### 2.2. Per-File Size Differs from Total Request Size

A multipart request contains boundaries, per-part headers, form fields, and each file's bytes:

```text
HTTP request total
  ├── multipart boundaries
  ├── part headers (name, filename, content type)
  ├── file A data
  ├── file B data
  └── form fields (title, description...)
```

If two files are each under 5 MiB yet total over 8 MiB, `max-file-size=5MB` **is not enough**. You also need `max-request-size` or a total body cap at supporting layers, plus a **part-count cap** to stop thousands of tiny fields.

### 2.3. `Content-Length` Is Not a Trustworthy Cap

A request can:

- Declare `Content-Length` above the limit: reverse proxies or HTTP servers can reject early.
- Omit `Content-Length` using chunked transfer encoding: you must **count actual bytes received**.
- Have mismatched metadata or malformed framing: HTTP servers must enforce protocol rules; never treat the header alone as proof of size.
- Be compressed or wrap a tiny archive: wire bytes differ wildly from decompressed or parsed bytes.

**Never build security checks solely on `request.getContentLengthLong()` and then parse unboundedly.** A negative (unknown) value must never be treated as zero or "no limit needed."

### 2.4. Layers May Interpret Units Differently

`MB` in one setting may be parsed with binary vs. decimal units differently across components, whereas byte quotas require consistent conversion. For example:

- 5 MiB = 5 × 1,048,576 = 5,242,880 bytes.
- 5 decimal MB = 5,000,000 bytes.

When reverse proxies, containers, and applications each enforce limits, **leave headroom for multipart overhead** and verify with real tests so a valid 5 MB file is not blocked by the proxy because the total request exceeds the file size.

## 3. Size Policy Must Be an Explicit Contract Table

Before coding, catalog **every endpoint** and its limits. Illustrative table:

| Endpoint | Purpose | Per-Request Limit | Additional Business Limits |
| --- | --- | --- | --- |
| `POST /api/attachments` | 1 PDF | Max multipart total 8 MiB | File ≤ 5 MiB, 1 file, title ≤ 120 chars |
| `POST /api/profile/avatar` | 1 image | Max total 2 MiB | Image ≤ 1 MiB, pixel dimensions, content signature |
| `POST /api/comments` | Small form | Total ≤ 64 KiB | Text ≤ 4,000 chars |
| `POST /api/search` | JSON search | Total ≤ 32 KiB | Max 20 filters, depth/count caps |
| `POST /api/import` | Archive | Total ≤ 10 MiB | Expanded bytes ≤ 100 MiB, ≤ 100 entries |
| `GET /api/attachments/{id}` | Download | No request body | Owner/tenant, bandwidth quotas, streaming responses |

These are **design budgets**, not universal defaults. Numbers must reflect UX, real payload sizes, processing capacity, concurrency, storage capacity, data sensitivity, and SLOs.

### 3.1. Consider Both **Per-Request** and **Over-Time** Limits

A user uploading one 4 MiB file 1,000 times can still exhaust storage even when every single request is valid. Combine:

- **Per-file / per-request limits:** stop single oversized requests.
- **Rate limits:** requests or upload bytes per time window.
- **Concurrency limits:** active uploads per user, tenant, and globally.
- **Capacity quotas:** cumulative stored bytes per tenant/user and globally.
- **Background-job limits:** queued scans/OCR/conversions and retry budgets.
- **Retention / cleanup:** temp files and failed uploads never linger forever.

Account for **bandwidth and bytes per interval**, not merely requests per second. A 5 MiB upload differs vastly from a tiny GET despite both counting as "1 request."

### 3.2. Partition Endpoints Instead of One Broad App-Wide Limit

If only one import endpoint requires 100 MiB requests, do not raise the cap for **all routes** to 100 MiB when ordinary forms need only a few KiB. Options include:

- Per-route limits at the reverse proxy / API gateway.
- Per-endpoint container config and controller/service validation.
- A dedicated upload service, subdomain, or worker for huge or risky files.
- Direct-to-object-storage uploads via scoped signed URLs with a metadata commit step afterward.

**Avoid setting one giant system-wide "max body" and assuming every route is protected.**

## 4. Multi-Layer Enforcement: Ingress → Parser → Business Logic

A durable policy spans layers:

1. **Ingress / API gateway:** body size caps, connection/read timeouts, rate limits, concurrency caps, TLS/HTTP protocol checks. In many architectures this rejects earliest **before bodies reach the app**.
2. **HTTP server / connector:** header limits, request parsing, form params, connections, and timeouts across Tomcat, Jetty, Undertow, or Reactor Netty.
3. **Multipart / message codecs:** file/request/part caps, RAM vs. disk buffering, field sizes, and aggregate codec budgets.
4. **Controller / service:** per-endpoint validation, actor/tenant quotas, file counts, media types, domain state, side-effect control.
5. **Storage / worker:** temp disk quotas, file-descriptor/CPU caps, malware scanners, decompression/PDF/OCR budgets, cancellation, and cleanup.
6. **Responses / observability:** status mapping, log redaction, cost metrics, and testing on deployed topologies.

Earlier layers can reject sooner, yet **do not always precede all I/O**. Verify how proxies buffer and how filters/parsers order on your real stack.

### 4.1. NGINX Example at Ingress

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    # Example for an upload endpoint; this caps the total HTTP body
    # at NGINX, not individual files inside multipart requests.
    location /api/attachments {
        client_max_body_size 8m;
        client_body_timeout 15s;

        proxy_pass http://spring_backend;
        proxy_read_timeout 30s;
    }
}
```

This illustrative snippet must pair with complete server/TLS, routing, and error-handling setup. `client_max_body_size` caps **total request bodies** at NGINX. It **does not know which multipart part is the "main file,"** track tenant quotas, or inspect decompressed ZIP bytes.

If your app policy allows an 8 MiB multipart total and NGINX is also set to 8 MiB, headers and boundaries can push a max-size file over the edge at NGINX. Calibrate gateway and app limits around **total request bytes including overhead**, not just the file size shown in the UI.

If NGINX **buffers request bodies**, payloads may hit proxy temp disks before reaching Spring. Proxy temp directories, disk quotas, timeouts, and cleanup are separate operational responsibilities.

### 4.2. Proxy 413 Does Not Invoke Spring Controllers

When ingress rejects early, requests may **never reach Spring Security**, and `@RestControllerAdvice` in Spring will not run. That is normal. Configure consistent error pages or API responses at **whichever layer emits the error** so frontends handle them predictably.

Layer matrix:

| Blocking Layer | Example | Where Handled |
| --- | --- | --- |
| Ingress | Body exceeds `client_max_body_size` | Gateway/proxy config, 413, ingress logs |
| Container | Header/form parser exceeds limit | Container/server error mapping |
| Spring multipart | File exceeds `max-file-size` | Multipart resolution/exception, possibly via `ControllerAdvice` |
| Spring service | File/field violates business rules | Controller/service validation, 400/413/415 per contract |
| Scanner / worker | Expanded PDF/ZIP exceeds quota | Job failure state and cleanup |
| Tenant quota | Total storage exceeds allowance | 409/413/429 or domain error per contract |

Never coerce all resource errors into `403 Forbidden`. `403` belongs to authorization/CSRF policy, not byte limits.

## 5. Servlet/Spring MVC: Core Multipart Limits

Spring Boot provides common properties for Servlet multipart handling:

```yaml
spring:
  servlet:
    multipart:
      enabled: true
      max-file-size: 5MB
      max-request-size: 8MB
      file-size-threshold: 0B
      location: /srv/app-upload-tmp
```

Property breakdown:

| Property | Primary Scope | Important Caveats |
| --- | --- | --- |
| `enabled` | Enables multipart support | Does not replace authentication, CSRF, or custom size checks. |
| `max-file-size` | Max size for **a single file** | Does not cap total request size or part count. |
| `max-request-size` | Max size for **the multipart request** | Proxies/containers still enforce independent limits. |
| `file-size-threshold` | Threshold where file parts stay in memory before spilling to disk | Not a max file size; `0B` pushes file data onto disk promptly. |
| `location` | Temp folder for upload processing | Must exist with proper permissions, quotas, and cleanup. |

`0B` does not mean zero RAM usage: parsers, headers, fields, metadata, and application code still consume memory. Nor does it **guarantee the temp disk has space** under concurrent uploads.

In Servlet apps, auto-configuration typically configures servlet multipart support and `StandardServletMultipartResolver`. Limits may trigger **while the container parses the request**, potentially before controller methods run. Spring MVC may wrap errors into `MultipartException` or `MaxUploadSizeExceededException` depending on container and resolution timing.

### 5.1. Do Not Confuse Tomcat Form Limits with Total HTTP Body Limits

You may encounter:

```yaml
server:
  tomcat:
    max-http-form-post-size: 2MB
```

This applies to form-POST parameter parsing handled by Tomcat's corresponding mechanism; **never treat it as a general cap covering all request bodies, JSON, streaming uploads, and multipart limits**. Check your exact Tomcat/Spring Boot version's documentation. Large JSON bodies are not automatically capped just by setting "form-post-size."

Similarly:

```yaml
server:
  max-http-request-header-size: 16KB
```

caps **HTTP request headers**, not file data or bodies. Keeping header sizes small does not limit body parsing or temp disk usage.

### 5.2. Temp Location Must Be Private Storage

The `/srv/app-upload-tmp` folder in the example must:

- Be deployment-managed, outside web roots and public directories.
- Prevent untrusted actors from reading temp files or planting symlinks/hardlinks.
- Have disk and inode quotas sized for real concurrency.
- Clean up after success, errors, timeouts, or worker crashes.
- Never store secrets or data belonging to broader privilege levels than the uploader.
- Have proper OS/container write permissions rather than breaking unexpectedly on read-only container roots.

**Multipart temp files are not permanent storage.** To retain files, copy or move them into private staging with server-generated keys, owner metadata, scanning, and transactional cleanup. Never rely on temp files outliving the HTTP request.


## 6. Servlet: Upload Service Enforcing Actual Bytes Read

Multipart config is the **framework's input limit**, while the service ensures **stored data** honors business rules. Never check only `MultipartFile.getSize()` and then copy unboundedly: custom streams or adapters may omit reliable lengths, so counting bytes **while copying** enforces the boundary at storage time.

### 6.1. Model: Uploaded Filenames Never Dictate Storage Names

```java
import java.util.UUID;

public record StoredAttachment(
        UUID id,
        String ownerUsername,
        String storageKey,
        String title,
        long byteCount) {
}
```

Keep `originalFilename` (if genuinely needed) strictly as **validated display metadata**, never passing it to `Path.resolve(...)`. Use a server-generated internal filename distinct from the client-facing ID.

### 6.2. Sample Service: Bounded Copy and Cleanup

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AttachmentStorageService {

    private static final long MAX_FILE_BYTES = 5L * 1024 * 1024;
    private static final int BUFFER_BYTES = 8192;

    private final Path privateRoot;

    public AttachmentStorageService(
            @Value("${app.upload.private-root}") String rootSetting)
            throws IOException {

        // Root is configured by deployment, never from HTTP requests.
        this.privateRoot = Path.of(rootSetting).toRealPath();

        if (!Files.isDirectory(
                privateRoot, LinkOption.NOFOLLOW_LINKS)) {
            throw new IllegalStateException("Invalid upload root");
        }
    }

    public StoredAttachment store(
            MultipartFile file, String title, String actor)
            throws IOException {

        if (actor == null || actor.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN, "No valid user");
        }
        if (title == null || title.isBlank()
                || title.length() > 120) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid title");
        }
        if (file == null || file.isEmpty()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Missing file");
        }
        if (file.getSize() > MAX_FILE_BYTES) {
            throw tooLarge();
        }

        UUID id = UUID.randomUUID();
        String key = UUID.randomUUID()
                .toString().replace("-", "") + ".blob";

        Path destination = privateRoot.resolve(key).normalize();
        if (!destination.startsWith(privateRoot)
                || destination.equals(privateRoot)) {
            throw new IllegalStateException(
                    "Storage key escapes private root");
        }

        boolean completed = false;
        boolean createdByThisRequest = false;
        long count = 0;

        try {
            // CREATE_NEW: never overwrite, even on collision.
            try (InputStream source = file.getInputStream();
                 OutputStream target = Files.newOutputStream(
                         destination,
                         StandardOpenOption.CREATE_NEW,
                         StandardOpenOption.WRITE,
                         LinkOption.NOFOLLOW_LINKS)) {

                // Clean up only if CREATE_NEW actually created the file.
                createdByThisRequest = true;
                byte[] buffer = new byte[BUFFER_BYTES];
                int n;

                while ((n = source.read(buffer)) != -1) {
                    count += n;
                    if (count > MAX_FILE_BYTES) {
                        throw tooLarge();
                    }
                    target.write(buffer, 0, n);
                }
            }

            if (count == 0) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST, "Empty file");
            }

            // Next steps in a real system:
            // validate file signature/type, scan, commit metadata/owner,
            // reserve/commit quotas, and publish once approved.
            completed = true;
            return new StoredAttachment(
                    id, actor, key, title, count);
        } finally {
            if (!completed && createdByThisRequest) {
                Files.deleteIfExists(destination);
            }
        }
    }

    private static ResponseStatusException tooLarge() {
        return new ResponseStatusException(
                HttpStatus.PAYLOAD_TOO_LARGE,
                "File exceeds limit");
    }
}
```

**Security boundaries of this example:** `privateRoot` is a server-owned directory where actors cannot create, rename, or symlink entries. `CREATE_NEW`, `NOFOLLOW_LINKS`, and random keys mitigate overwrite and path manipulation. Yet this **is not a full production upload pipeline**: it writes to private storage and returns metadata without persisting a catalog record, committing quotas atomically, scanning contents, or ensuring crash recovery. In production, stage into quarantine first and transition to `ACTIVE` only after all checks pass; if metadata persistence fails, delete or reconcile orphaned files.

**Why both check `getSize()` and count bytes?** `getSize()` rejects early when the parser already knows the length, whereas the **byte counter inside the loop** protects at copy time. Never call `MultipartFile.getBytes()` for large uploads, as it allocates a single byte array holding the entire file in memory.

**What to test:** If writing fails mid-stream or the byte counter exceeds the limit, partial files must be deleted. If deletion fails, emit metrics/orphan cleanup rather than swallowing errors and reporting success.

### 6.3. Distinguish Size Checks from Content Verification

A 3 MiB file can still be:

- Active HTML/SVG disguised as `report.pdf`.
- A compressed archive expanding to several GiB.
- A crafted PDF causing parser/thumbnailer CPU spikes.
- Malware or prohibited content.
- The same file uploaded repeatedly to exhaust cumulative quotas.

Byte limits are **necessary**, not proof that content is safe. Follow up with magic-byte/parser verification, threat-model-appropriate scanning, and file-type allowlists; **never trust `getContentType()` or filename extensions alone**.

## 7. Spring MVC Controller: Authorization, Validation, and Small Responses

```java
import java.io.IOException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class AttachmentUploadController {

    private final AttachmentStorageService storage;

    public AttachmentUploadController(
            AttachmentStorageService storage) {
        this.storage = storage;
    }

    @PostMapping(
            value = "/api/attachments",
            consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<AttachmentCreated> upload(
            @RequestPart("file") MultipartFile file,
            @RequestParam("title") String title,
            Authentication actor) throws IOException {

        StoredAttachment saved = storage.store(
                file, title, actor.getName());

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new AttachmentCreated(
                        saved.id(), "PENDING_SCAN", saved.byteCount()));
    }
}
```

This is a **small sample** showing where validation and byte counting live. The controller returns only a public DTO; `StoredAttachment` holds the internal `storageKey` and **must never be returned directly to clients**. In real applications, `PENDING_SCAN` must reflect an actual catalog/staging workflow, not a hardcoded response string.

Safer public DTO:

```java
import java.util.UUID;

public record AttachmentCreated(
        UUID id,
        String state,
        long byteCount) {
}
```

This DTO is returned directly by the controller above. Because this sample omits a catalog and scanner, it **is not yet a complete storage pipeline**, though it properly keeps the storage key out of HTTP responses.

### 7.1. A Single `MultipartFile` Parameter Does Not Cap Part Counts

`@RequestPart("file") MultipartFile` only states that the controller **expects a file under that field name**. It does not stop requests from carrying 1,000 extra parts; the parser/container may already process them before the controller runs.

Enforce caps across layers:

- **Container / parser level:** cap max parts, total headers/fields, and per-part sizes where supported.
- **Contract level:** service expects only 1 file, `title`, allowed file types/sizes, and owner checks.
- **Ingress level:** total HTTP body, rate, and connection quotas.
- **Test level:** send multipart payloads with many tiny parts to confirm parsers actually reject them.

Counting `request.getParts()` inside a controller checks the **contract**, yet runs **too late to prevent parsing costs**. Also remember forms with hidden CSRF tokens or extra fields affect `parts.size()`; distinguish file parts from form fields explicitly.

### 7.2. Never Echo Raw Metadata in Upload Responses

Never echo raw `getOriginalFilename()`, full temp paths, parser exceptions, or scanner internals in HTTP responses. If the UI displays filenames, encode them properly for HTML/DOM output and normalize API fields. Never place files in public static directories before scanning and authorization complete.

## 8. CSRF, Authentication, and Multipart Parsing Order

Spring Security protects unsafe browser requests like POST with CSRF by default (under browser/session setups), yet **multipart parsing can still consume resources before the token is verified**, depending on filter ordering.

### 8.1. Hidden Token in Upload Forms

```html
<form method="post"
      action="/api/attachments"
      enctype="multipart/form-data">
  <label for="title">Title</label>
  <input id="title" name="title" maxlength="120" required>
  <label for="file">Document</label>
  <input id="file" name="file" type="file" accept=".pdf" required>
  <button type="submit">Upload</button>
  <!-- May need a hidden CSRF field depending on template rendering. -->
</form>
```

When using Thymeleaf `th:action="@{/api/attachments}"` with proper integration, the framework automatically inserts the hidden CSRF input. **Inspect the rendered HTML** rather than assuming static forms carry tokens. Browser `accept=".pdf"` is only a UX hint, never a replacement for server validation.

If the CSRF token sits **inside the multipart body**, the container/app may have to parse form parts to read it. Some Servlet setups placing `MultipartFilter` before Spring Security can create temp files even when CSRF ultimately rejects the request. That is why ingress body caps, timeouts, and temp-disk limits must operate independently of CSRF.

### 8.2. Sending the CSRF Token in a Header for JavaScript Uploads

A practical pattern for `fetch + FormData` is exposing the token to JS and **sending it in an HTTP header** so security filters need not parse the multipart body just to read the token.

Thymeleaf metadata tags:

```html
<meta name="_csrf" th:content="${_csrf.token}">
<meta name="_csrf_header" th:content="${_csrf.headerName}">
```

Script loaded from an external JS file (friendly to CSPs without inline scripts):

```javascript
async function uploadAttachment(form) {
    const token = document.querySelector(
        'meta[name="_csrf"]').content;
    const headerName = document.querySelector(
        'meta[name="_csrf_header"]').content;

    const file = form.querySelector(
        'input[name="file"]').files[0];

    if (!file || file.size > 5 * 1024 * 1024) {
        throw new Error("Invalid file or exceeds 5 MiB");
    }

    const body = new FormData(form);
    const response = await fetch("/api/attachments", {
        method: "POST",
        credentials: "same-origin",
        headers: { [headerName]: token },
        body
    });

    if (response.status === 413) {
        throw new Error("File or request exceeds size limit");
    }
    if (response.status === 403) {
        throw new Error("Session, CSRF, or authorization invalid");
    }
    if (!response.ok) {
        throw new Error("Upload failed");
    }

    return response.json();
}
```

**Never manually set `Content-Type: multipart/form-data` when sending `FormData`:** the browser must append the `boundary` parameter automatically, or multipart parsers will fail to read the body.

Header-based CSRF **does not replace** ingress size limits, file limits, virus scanning, or quotas. Moreover, proxies may buffer bodies before Spring Security and other middlewares may parse early; measure actual ordering rather than promising unauthenticated requests never touch disk.

### 8.3. CSRF, CORS, and Cookie Sessions Are Not Rate Limiting

- **CSRF:** verifies unsafe browser requests carry valid tokens per session threat model.
- **Authentication / authorization:** decides who may upload to which document or tenant.
- **CORS:** controls cross-origin browser reads and preflights.
- **Rate / quota:** caps how many uploads, bytes, and jobs one actor may consume.
- **Ingress / multipart limits:** caps request/part bytes and parser memory, disk, and time.

A user holding a valid CSRF token does not get unlimited resources just for passing `CsrfFilter`. Conversely, rate limits never replace authentication/CSRF or validate file contents.

## 9. Handling Upload Errors and Appropriate HTTP Status Codes

### 9.1. `MaxUploadSizeExceededException` in Spring MVC

When the multipart resolver or container flags an oversized upload, Spring MVC may throw `MaxUploadSizeExceededException`; depending on container, timing, and connection termination, errors can also trigger at the parser/connector/ingress **before** controller advice runs.

Sample handler for exceptions **that reach Spring MVC `@RestControllerAdvice`**:

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

@RestControllerAdvice
public class UploadExceptionHandler {

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<Map<String, String>> tooLarge(
            MaxUploadSizeExceededException exception) {

        return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE)
                .body(Map.of(
                        "code", "UPLOAD_TOO_LARGE",
                        "message", "Upload exceeds size limit"));
    }
}
```

Never return `exception.getMessage()`, temp paths, or parser internals to browsers. Handle `MultipartException`, malformed boundaries, missing parts, wrong media types, and storage failures distinctly rather than mapping everything to 500 or 413.

### 9.2. Status Codes and Owning Layers

| Status | Scenario | Notes |
| --- | --- | --- |
| `400 Bad Request` | Missing multipart field, bad boundary, invalid title | Do not conflate with oversized files. |
| `401 Unauthorized` | Unauthenticated (API policy) | Form login may redirect instead of returning 401. |
| `403 Forbidden` | Invalid role, owner, or CSRF | Never use in place of byte limits. |
| `413 Content Too Large` | Total body or file exceeds limit | Can originate from gateway, container, codec, or service. |
| `415 Unsupported Media Type` | Request `Content-Type` or file type rejected per contract | Client MIME alone never proves file signature. |
| `429 Too Many Requests` | Rate or concurrency limit exceeded over time | Optionally include `Retry-After` per policy. |
| `409 Conflict` | Record, quota, or state conflict per domain contract | Avoid using for basic byte-limit errors. |
| `500/502/503` | Disk, scanner, or upstream failure, or overload | Return minimal info and clean up partial files. |

**A 413 from a proxy never hits Spring `@RestControllerAdvice`.** Test that frontends handle status codes and error bodies across layers rather than assuming every 413 shares identical JSON formatting.

### 9.3. Do Not Expect Keep-Alive Reuse After Rejection

When a server or proxy rejects an oversized body, depending on protocol, connector, and swallow/drain config, it may close the TCP connection instead of keeping it alive. Clients should handle HTTP errors or connection resets gracefully rather than infinitely retrying oversized uploads. This is normal operational behavior to measure, not a CSRF/controller bug.

### 9.4. Clean Up Data on Every Failure Path

When uploads abort:

- Parsers/containers must clean up temporary multipart parts per lifecycle.
- Services must delete incomplete staging files via `try/finally` or job states.
- Scanners, thumbnailers, and quarantine jobs need bounded retries and cleanup.
- Failed database transactions need orphan-file/metadata reconciliation.
- Client disconnects must propagate cancellation/close signals in reactive streaming pipelines.

Cleanup must never depend solely on "request succeeded" or frontend timeouts.


## 10. WebFlux/Reactive: Codec Limits Do Not Equal Total Request Limits

In WebFlux apps, requests traverse Reactor Netty, WebFilters, multipart readers, and message codecs before reaching controllers. Using Reactive streams **does not automatically bound large uploads**: you must still configure buffering, part counts, disk usage, and service-level retention caps.

### 10.1. What `spring.codec.max-in-memory-size` Bounds

Example configuration:

```yaml
spring:
  codec:
    max-in-memory-size: 256KB
```

This property configures the **in-memory buffering limit when codecs aggregate data into RAM** for supported decoders. Exceeding it during aggregation raises `DataBufferLimitException`.

Distinguish clearly:

- **It does NOT mean "every HTTP request must be under 256 KiB."**
- It does not enforce a **total request body quota** across all streaming paths on its own.
- It does not guarantee a `FilePart` upload is under 256 KiB if the multipart reader spools to disk.
- It does not cap multipart part counts, field headers, or decompressed bytes.
- It does not stop code from collecting buffers into an unbounded collection outside the codec.

A huge file can stream through the server without blowing RAM while **still exhausting bandwidth, disk, or I/O**. Preventing OOM does not prevent exhaustion of other resources.

### 10.2. Configuring Multipart Readers in WebFlux

In Spring Boot versions supporting these properties, you can constrain multipart parsing:

```yaml
spring:
  codec:
    max-in-memory-size: 256KB
  webflux:
    multipart:
      max-in-memory-size: 64KB
      max-disk-usage-per-part: 5MB
      max-parts: 10
      file-storage-directory: /srv/reactive-upload-tmp
```

These multipart properties map to Spring Framework multipart readers such as `DefaultPartHttpMessageReader`. **Exact property names, availability, defaults, and behavior with streaming multipart modes must be verified against your specific Spring Boot/Framework version.**

Layer semantics:

- Multipart `max-in-memory-size`: in-memory buffer threshold for the reader; larger parts may spill to disk.
- `max-disk-usage-per-part`: disk cap **per spooled part**, not a replacement for **total request limits**.
- `max-parts`: caps accepted multipart parts per request, not HTTP request rates.
- `file-storage-directory`: spool directory requiring the same permissions, quotas, and cleanup as Servlet temp directories.
- `spring.codec.max-in-memory-size`: general codec aggregation cap, **not additive with or a substitute for** all multipart settings.

**Important:** These settings may behave differently when using **streaming `PartEvent` readers** or custom codecs. Always test the exact API you use (e.g., `@RequestPart FilePart` vs. `Flux<PartEvent>`) on your exact version and connector.

### 10.3. Differences Between Servlet and Reactive

| Aspect | Servlet MVC | WebFlux |
| --- | --- | --- |
| Multipart model | `MultipartFile`, servlet `Part`, multipart resolver | `FilePart`, `FormFieldPart`, `PartEvent` |
| File reading | Typically blocking `InputStream` | Reactive `Flux<DataBuffer>` or `FilePart.transferTo` |
| Common properties | `spring.servlet.multipart.*` | `spring.webflux.multipart.*` + `spring.codec.*` per version |
| Memory / disk | Container multipart temp storage | Multipart reader buffering + disk spool / streaming |
| Business byte cap | Byte counting in copy loop | Bounded `Flux<DataBuffer>` / `DataBufferUtils.join(..., maxByteCount)` or streaming guard |
| User identity | `Authentication` / Servlet security context | Reactive `Principal` / security context |
| CSRF | `CsrfFilter` | `CsrfWebFilter` |
| Cancellation | Request / thread / stream lifecycle | Publisher cancellation and `DataBuffer` lifecycle |
| Large files | Blocking streaming with worker pools + quotas | Reactive streaming/storage connectors + quotas |

### 10.4. Memory Budgets Must Account for Concurrency

Suppose one request can buffer up to 1 MiB in memory, and 500 concurrent uploads run simultaneously:

\[
500 \times 1\,\text{MiB} = 500\,\text{MiB}
\]

That covers only raw file buffers—before counting object overhead, multipart parsers, TLS/network buffers, JSON metadata, JVM heap overhead, and background jobs. **Per-request memory caps must always pair with concurrency caps**, rather than setting `max-in-memory-size` and ignoring aggregate usage.

## 11. WebFlux: Small-File Upload Example with Explicit Byte Cap

To avoid a complex large-file streaming setup, consider a Reactive endpoint **accepting files up to 1 MiB**. `DataBufferUtils.join(publisher, maxByteCount)` aggregates a `DataBuffer` stream up to a **byte cap**, failing if exceeded. This fits small files, never multi-GiB uploads.

### 11.1. Sample Service Accepting Only Small Byte Arrays

```java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public class ReactiveAttachmentService {

    public record Created(UUID id, String state, long bytes) {}

    public Mono<Created> create(
            String actor, String title, byte[] content) {

        return Mono.fromCallable(() -> {
            if (actor == null || actor.isBlank()
                    || title == null || title.isBlank()
                    || title.length() > 120
                    || content == null || content.length == 0
                    || content.length > 1024 * 1024) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "Invalid upload data");
            }

            // Demo: generates public ID; production must write to
            // server-controlled private storage with owner,
            // scan/quota/state, and cleanup. Never use filename input.
            return new Created(
                    UUID.randomUUID(), "PENDING_SCAN", content.length);
        }).subscribeOn(Schedulers.boundedElastic());
    }
}
```

This service **only illustrates validation and responses** without persisting files. It omits tenant upload authorization and database persistence; implement domain authorization, quotas, and storage persistence for production.

### 11.2. Reactive Controller with `FilePart.content()` and Bounded Join

```java
import java.security.Principal;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.codec.multipart.FilePart;
import org.springframework.http.codec.multipart.FormFieldPart;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveAttachmentController {

    private static final int MAX_FILE_BYTES = 1024 * 1024;

    private final ReactiveAttachmentService service;

    public ReactiveAttachmentController(
            ReactiveAttachmentService service) {
        this.service = service;
    }

    @PostMapping(
            value = "/reactive/api/attachments",
            consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    Mono<ResponseEntity<ReactiveAttachmentService.Created>> upload(
            @RequestPart("file") FilePart file,
            @RequestPart("title") FormFieldPart title,
            Mono<Principal> principal) {

        if (title.value().isBlank()
                || title.value().length() > 120) {
            return Mono.error(new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Invalid title"));
        }

        return principal.flatMap(actor ->
                DataBufferUtils.join(
                            file.content(), MAX_FILE_BYTES)
                        .flatMap(joined -> {
                            // Buffer capped at 1 MiB.
                            // Release exactly once on every path.
                            byte[] content;
                            try {
                                content = new byte[
                                        joined.readableByteCount()];
                                joined.read(content);
                            } finally {
                                DataBufferUtils.release(joined);
                            }

                            return service.create(
                                    actor.getName(),
                                    title.value(), content);
                        }))
                .map(created -> ResponseEntity
                        .status(HttpStatus.CREATED)
                        .body(created))
                .onErrorMap(
                        DataBufferLimitException.class,
                        ex -> new ResponseStatusException(
                                HttpStatus.PAYLOAD_TOO_LARGE,
                                "File exceeds limit"));
    }
}
```

Key verification points:

1. Although the controller injects only `FilePart` and `FormFieldPart`, the multipart reader may already process **other parts**; enforce `max-parts` and ingress body limits.
2. `DataBufferUtils.join(..., MAX_FILE_BYTES)` caps the **joined byte stream of that file**. This adds a business-layer cap rather than replacing reader disk/parsing limits.
3. `DataBufferUtils.release(joined)` frees the joined `DataBuffer` after copying bytes. Never retain or reuse a buffer after releasing it.
4. Exceeding the join limit emits `DataBufferLimitException`, mapped here to `413`. Errors occurring **before the controller method runs** require global advice or HTTP server handling.
5. Using a `byte[]` with a strict 1 MiB cap works for small files, never multi-GiB files.
6. Never use `FilePart.filename()` as a storage path; treat it purely as untrusted metadata requiring validation if displayed.
7. Production still needs quotas/concurrency caps, file signatures, media-type policies, scanning, private storage, ownership, and cancellation handling.

**Resource lifecycle note:** Reactive operators and codecs manage parts of buffer lifecycles, yet **code handling `DataBuffer` directly must obey release ownership**. Never collect `Flux<DataBuffer>` with `collectList()` and forget to release buffers, nor use a `DataBuffer` after handing ownership to another operator.

### 11.3. Never `join` Entire Payloads for Large Files

For files of 100 MiB or more, **stream directly into private storage** with:

- Server-generated destination keys and strict write permissions.
- Streaming byte-counting rather than trusting `Content-Length`.
- Multipart parser/gateway limits on total request size and part counts.
- Backpressure toward the storage sink without buffering the full body.
- Cleanup on client cancel/timeout, full disks, failed scans, or service errors.
- Concurrency caps, tenant/global byte quotas, and disk capacity controls.
- If using `DataBufferUtils.write`, verify the exact overload and `DataBuffer` release semantics for your Spring Framework version.
- If using `FilePart.transferTo(Path)`, never assume it enforces **per-actor quotas, max total request size, or owner authorization**.

"Reactive streaming" that calls `file.content().collectList()` to buffer every chunk is no longer memory-bounded. Non-blocking does not mean memory-bounded.

## 12. Spring Security WebFlux: Uploads and CSRF

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveUploadSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {

        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.POST,
                                "/reactive/api/attachments")
                            .hasRole("UPLOADER")
                        .anyExchange().denyAll())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

When frontends use session cookies, multipart POSTs remain unsafe requests requiring CSRF per policy. For JS clients, passing the CSRF token in a header avoids forcing multipart body parsing just to read the token. Still, **proxies and HTTP decoders can read parts of the request before WebFilters run**, so keep size limits and timeouts independent.

### 12.1. Servlet and Reactive Do Not Share Security Chains

- Servlet: `HttpSecurity` → `SecurityFilterChain`, `CsrfFilter`, servlet multipart resolver.
- Reactive: `ServerHttpSecurity` → `SecurityWebFilterChain`, `CsrfWebFilter`, reactive multipart reader.

Never copy Servlet `MultipartFilter` into WebFlux to "fix CSRF order"—the two models use completely different multipart infrastructures.

### 12.2. Mapping `DataBufferLimitException` in Reactive APIs

`DataBufferLimitException` can arise when codecs aggregate data; to emit a consistent API error payload, add `@RestControllerAdvice`:

```java
import java.util.Map;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ReactiveBodyLimitErrorHandler {

    @ExceptionHandler(DataBufferLimitException.class)
    ResponseEntity<Map<String, String>> bodyLimit() {
        return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE)
                .body(Map.of(
                        "code", "REQUEST_BODY_TOO_LARGE",
                        "message", "Payload exceeds limit"));
    }
}
```

This handles **exceptions routed to controller advice by the framework**. If Netty or ingress rejects earlier, or another decoder raises a different exception, advice will not fire. Test the real path and never assume every 413 returns JSON.

## 13. Per-Actor/Tenant Upload Quotas and Concurrency Limits

Per-request caps ensure only that **a single request stays under threshold**. One caller can still send many valid requests concurrently or across days.

### 13.1. Quotas to Manage Separately

| Quota Type | Illustrative Example | Why Needed |
| --- | --- | --- |
| Per-file | 5 MiB | Keeps individual files manageable for parsers/scanners. |
| Per-multipart-request | 8 MiB | Caps combined files and fields. |
| Parts / fields | 10 parts | Prevents header and object-allocation abuse. |
| Active uploads / user | 2 | Stops one user from monopolizing workers. |
| Active uploads / tenant | 10 | Prevents noisy neighbors in multi-tenant setups. |
| Upload bytes / day / user | 500 MiB | Caps sustained bandwidth and cost. |
| Stored bytes / tenant | 20 GiB | Caps cumulative storage across requests. |
| Scan / convert jobs | 5 concurrent / tenant | Protects CPU and downstream queues. |
| Retry budget | 3 retries / job | Prevents failure amplification and cost spikes. |
| Staging retention | e.g., 24 hours per policy | Cleans up abandoned unpublished uploads. |

**Numbers are purely illustrative.** Tune quotas to real payloads, tiers, peak load, and infrastructure capacity.

### 13.2. Reserve → Commit → Release Instead of Naive `COUNT(*)`

Racy quota check:

```text
Request A: reads storedBytes = 19.9 GiB
Request B: reads storedBytes = 19.9 GiB
Both see 0.1 GiB left, both accept
=> quota exceeded after commit
```

Stronger design:

1. Verify principal/tenant and upload permissions.
2. **Reserve** storage capacity and concurrency slots atomically, accounting for in-flight uploads.
3. Receive and validate the body within limits, writing to private staging.
4. Scan content and re-check owner/quota at commit if needed.
5. **Commit** actual received bytes and metadata, or **release** the reservation on failure/cancel.
6. Use TTLs/reconciliation for orphaned reservations left by crashes.
7. Enforce concurrency across multiple app instances rather than a single-JVM `synchronized` block.

Storage quotas typically need **database transactions/conditional updates** or distributed atomic counters; an in-memory `ConcurrentHashMap` on one server breaks in clustered deployments.

### 13.3. Rate Limits Differ from Concurrency Limits

- **Rate limit:** requests or bytes per time window, e.g., 20 uploads/minute.
- **Concurrency limit:** active simultaneous requests, e.g., 2 uploads/user.
- **Quota:** cumulative stored volume or work consumed.

A slow upload holds a connection open long even at low requests/second. Fast bursts exhaust bandwidth even below concurrency caps. Combine them per threat model.

### 13.4. Estimating Temp Disk Capacity

If one request can occupy up to 8 MiB in multipart staging with 50 concurrent uploads:

\[
8\ \mathrm{MiB/request} \times 50\ \mathrm{requests}
= 400\ \mathrm{MiB}
\]

That is a **theoretical payload floor** excluding overhead, files undergoing scanning, retries, duplicate staging, and inode usage. Provision headroom, quotas, and filesystem/volume alerts. When proxies buffer separately from app temp disks, a single upload can **hit temporary storage in more than one place**.

### 13.5. Do Not Store Everything Before Rejecting by Quota

If quotas are checked only after upload completion, callers can force the server to write 5 MiB to disk thousands of times before getting rejected. Whenever feasible, **reserve quota before reading/writing the body** and adjust to actual bytes afterward—noting that gateways or HTTP servers may still buffer headers or initial chunks first.

That is why you need **quotas at both gateway and backend**, evaluating header/principal checks as early as possible without breaking request body lifecycles.


## 14. Testing Servlet: Service Unit Tests Differ from Container Multipart Tests

A common mistake is creating a 20 MiB `MockMultipartFile`, calling `MockMvcRequestBuilders.multipart(...)`, and assuming the test verifies `spring.servlet.multipart.max-request-size`. **MockMvc constructs a mock servlet request** without sending bytes over a network connector or exercising the real container parser limits. Separate four test levels:

- **Unit tests:** validation, byte counters, cleanup, key/owner storage paths.
- **MockMvc:** Spring Security, CSRF, roles, controller contracts, status codes when the service rejects.
- **Live-server integration:** real Tomcat/Jetty/Undertow, multipart parsers, ingress (if present), chunked/Content-Length/overhead.
- **Deployment tests:** proxy/temp-disk/concurrency quotas, slow clients, job pipelines.

### 14.1. Testing the Storage Service with `MockMultipartFile`

Using Java / JUnit 5 and Spring Test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.web.server.ResponseStatusException;

class AttachmentStorageServiceTests {

    @TempDir
    Path temp;

    @Test
    void writesOnlyServerGeneratedStorageKey() throws Exception {
        Path root = Files.createDirectory(
                temp.resolve("private"));
        var service = new AttachmentStorageService(
                root.toString());

        var file = new MockMultipartFile(
                "file",
                "../outside.pdf",
                "application/pdf",
                "small demo".getBytes(
                        java.nio.charset.StandardCharsets.UTF_8));

        StoredAttachment saved =
                service.store(file, "Report", "alice");

        assertEquals("alice", saved.ownerUsername());
        assertTrue(saved.storageKey()
                .matches("[a-f0-9]{32}\\.blob"));
        assertTrue(Files.exists(
                root.resolve(saved.storageKey())));
        assertFalse(Files.exists(
                temp.resolve("outside.pdf")));
    }

    @Test
    void refusesOversizedFileBeforePersisting() throws Exception {
        Path root = Files.createDirectory(
                temp.resolve("private"));
        var service = new AttachmentStorageService(
                root.toString());

        byte[] bytes = new byte[5 * 1024 * 1024 + 1];
        var file = new MockMultipartFile(
                "file", "big.pdf",
                "application/pdf", bytes);

        var failure = assertThrows(
                ResponseStatusException.class,
                () -> service.store(
                        file, "Report", "alice"));

        assertEquals(HttpStatus.PAYLOAD_TOO_LARGE,
                failure.getStatusCode());

        try (var entries = Files.list(root)) {
            assertEquals(0, entries.count());
        }
    }

    @Test
    void refusesInvalidTitleWithoutWriting() throws Exception {
        Path root = Files.createDirectory(
                temp.resolve("private"));
        var service = new AttachmentStorageService(
                root.toString());

        var file = new MockMultipartFile(
                "file", "small.pdf",
                "application/pdf", new byte[] {1, 2, 3});

        assertThrows(ResponseStatusException.class,
                () -> service.store(
                        file, "x".repeat(121), "alice"));

        try (var entries = Files.list(root)) {
            assertEquals(0, entries.count());
        }
    }
}
```

**Meaning of `../outside.pdf`:** The client sent a dangerous filename, yet the service generated its own key so the name **never became a storage path**. This test does not verify PDF safety; signature checks and malware scanning must still be added for production.

The oversize test exercises the `getSize()` branch. To test the **loop byte-counting branch**, create a test double reporting a small `getSize()` while streaming more bytes from `getInputStream()` (or test a streaming storage adapter). Both branches must delete partial files upon rejection.

### 14.2. `SecurityFilterChain` and MockMvc Multipart

Security chain for the Servlet upload app:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class AttachmentUploadHttpSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.POST,
                                "/api/attachments")
                            .hasRole("UPLOADER")
                        .anyRequest().denyAll())
                .formLogin(login -> login.permitAll())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

```java
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(AttachmentUploadController.class)
@Import(AttachmentUploadHttpSecurity.class)
class AttachmentUploadHttpTests {

    @Autowired MockMvc mvc;
    @MockitoBean AttachmentStorageService storage;

    private final MockMultipartFile file =
            new MockMultipartFile(
                    "file", "demo.pdf",
                    "application/pdf", new byte[]{1, 2, 3});

    @Test
    void missingCsrfDoesNotReachStorage() throws Exception {
        mvc.perform(multipart("/api/attachments")
                        .file(file)
                        .with(user("alice").roles("UPLOADER"))
                        .param("title", "Report"))
                .andExpect(status().isForbidden());

        verifyNoInteractions(storage);
    }

    @Test
    void missingRoleDoesNotReachStorage() throws Exception {
        mvc.perform(multipart("/api/attachments")
                        .file(file)
                        .with(user("alice").roles("VIEWER"))
                        .with(csrf())
                        .param("title", "Report"))
                .andExpect(status().isForbidden());

        verifyNoInteractions(storage);
    }

    @Test
    void permittedRequestCallsStorage() throws Exception {
        UUID id = UUID.randomUUID();

        when(storage.store(
                any(), eq("Report"), eq("alice")))
                .thenReturn(new StoredAttachment(
                        id, "alice",
                        "0123456789abcdef0123456789abcdef.blob",
                        "Report", 3L));

        mvc.perform(multipart("/api/attachments")
                        .file(file)
                        .with(user("alice").roles("UPLOADER"))
                        .with(csrf())
                        .param("title", "Report"))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id")
                        .value(id.toString()));

        verify(storage).store(
                any(), eq("Report"), eq("alice"));
    }
}
```

Examples use `@MockitoBean` from Spring Framework 6.2+ / Spring Boot 3.4+. On older versions, use your project's supported mock bean annotation. This is an **HTTP Security-focused test suite**; `storage` is mocked and never touches disk.

**Never conclude from these tests that the container blocks uploads > 5 MiB.** Against a real servlet container, oversized requests may be rejected during parsing before the controller or mocked service ever runs. Test multipart requests over a real HTTP port, not MockMvc alone.

### 14.3. Live-Server HTTP Test Matrix

When running `@SpringBootTest(webEnvironment = RANDOM_PORT)` or staging, send requests through a **real HTTP client** with a valid test session/CSRF token. Test around configured limits and record responses from proxy, container, and controller.

| Actual Request | Expected Result |
| --- | --- |
| 1 file 1 MiB, valid title, authorized user/token | Upload accepted per contract; saved to private staging. |
| File just under 5 MiB, small multipart overhead | Typically succeeds when total request < 8 MiB and proxy allows. |
| 1 file exceeding 5 MiB | Rejected by multipart/service; no file committed. |
| Two files, each under 5 MiB yet total > 8 MiB | Rejected by total request limit. |
| Many empty or tiny parts | Blocked by part-count / header limits without unbounded work. |
| Huge `title` field | Blocked by parser/service despite small file. |
| Missing `Content-Length` / oversized chunked upload | Still rejected by actual bytes received without hanging. |
| Invalid boundary or missing part | 400/4xx error; no metadata committed. |
| Missing CSRF or role | 403/401 per security policy; no persistent file created. |
| Client disconnects mid-upload | Temp/staging cleaned up; no incomplete file published. |
| Multiple concurrent valid uploads | Concurrency quotas, temp disk, and worker budgets stay stable. |
| Oversized headers | HTTP parser rejects via header limit independent of body. |

**Key testing caveat:** Depending on proxy/container and drain settings, rejections can return `413`, close connections, or produce network errors; never hardcode that every layer emits JSON `413` from controller advice. Monitor whether requests reach the app, temp-disk peaks, active connections, and cleanup.

## 15. Testing WebFlux: Reactive Body Caps and HTTP Security

Similarly, separate **DataBuffer quotas** from **HTTP security** and **Reactor Netty/multipart reader limits**.

### 15.1. Unit Testing `DataBufferUtils.join` Limits

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactiveBufferLimitTests {

    @Test
    void rejectsMoreBytesThanJoinLimit() {
        var factory = new DefaultDataBufferFactory();

        var source = Flux.just(
                factory.wrap(new byte[] {1, 2, 3, 4}),
                factory.wrap(new byte[] {5, 6, 7, 8, 9}));

        StepVerifier.create(
                DataBufferUtils.join(source, 8))
                .expectError(DataBufferLimitException.class)
                .verify();
    }

    @Test
    void smallContentCanBeJoinedAndReleased() {
        var factory = new DefaultDataBufferFactory();
        var source = Flux.just(
                factory.wrap(new byte[] {1, 2, 3}));

        StepVerifier.create(
                DataBufferUtils.join(source, 8))
                .assertNext(joined -> {
                    try {
                        assertEquals(3, joined.readableByteCount());
                    } finally {
                        DataBufferUtils.release(joined);
                    }
                })
                .verifyComplete();
    }
}
```

This verifies the **operator cap in a Reactive service**; it does not send real multipart payloads or exercise reader temp disks. `DataBufferUtils.join` releases accumulated buffers on error; on success, the consumer receiving the joined buffer owns releasing it.

### 15.2. `WebTestClient` Verifying Roles/CSRF with Multipart

Assuming Spring Boot 3.4+ and the Reactive controller and security chain from Sections 11–12:

```java
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Mono;

@WebFluxTest(ReactiveAttachmentController.class)
@Import(ReactiveUploadSecurity.class)
class ReactiveAttachmentHttpTests {

    @Autowired ApplicationContext context;
    @MockitoBean ReactiveAttachmentService service;

    private WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    private MultipartBodyBuilder requestBody() {
        var form = new MultipartBodyBuilder();
        form.part("title", "Report");
        form.part("file", new ByteArrayResource(
                new byte[]{1, 2, 3}) {
            @Override
            public String getFilename() {
                return "demo.pdf";
            }
        });
        return form;
    }

    @Test
    void noCsrfDoesNotInvokeStorage() {
        var form = requestBody();

        client.mutateWith(mockUser("alice").roles("UPLOADER"))
                .post()
                .uri("/reactive/api/attachments")
                .contentType(MediaType.MULTIPART_FORM_DATA)
                .body(BodyInserters.fromMultipartData(form.build()))
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(service);
    }

    @Test
    void rightRoleAndCsrfCanUpload() {
        var form = requestBody();
        var id = UUID.randomUUID();

        when(service.create(
                eq("alice"), eq("Report"), any()))
                .thenReturn(Mono.just(
                        new ReactiveAttachmentService.Created(
                                id, "PENDING_SCAN", 3L)));

        client.mutateWith(mockUser("alice").roles("UPLOADER"))
                .mutateWith(csrf())
                .post()
                .uri("/reactive/api/attachments")
                .contentType(MediaType.MULTIPART_FORM_DATA)
                .body(BodyInserters.fromMultipartData(form.build()))
                .exchange()
                .expectStatus().isCreated()
                .expectBody()
                .jsonPath("$.id").isEqualTo(id.toString());

        verify(service).create(
                eq("alice"), eq("Report"), any());
    }
}
```

`springSecurity()` and `mockUser` apply to a `WebTestClient` **bound directly to the application context**. Against `RANDOM_PORT` / real HTTP servers, mock principals do not cross the network; use real authentication/sessions.

**What this test proves:** role/CSRF rules and controller-to-service contracts. It **does not replace** live Reactor Netty integration tests for total bytes, part counts, staging disks, chunked transfers, or client cancellations. Never let a mocked-service test pass and declare the upload subsystem verified.

### 15.3. Live-Server WebFlux Tests Must Cover Both Codecs and Readers

| Scenario | What to Observe |
| --- | --- |
| Valid 1 MiB file part | No over-buffering beyond design; returns created/accepted. |
| File exceeding `join` threshold | `DataBufferLimitException` / 413 per error contract; nothing committed. |
| Part exceeding `max-disk-usage-per-part` | Multipart reader rejects when property applies to active mode. |
| More parts than `max-parts` | Multipart parser rejects before business logic runs. |
| JSON `@RequestBody` exceeding codec budget | Decoder cap fires; do not confuse with multipart file cap. |
| Oversized request through NGINX | Proxy blocks before Reactive controller per policy. |
| Client cancels mid-stream | Buffers, streams, and staging cleaned up. |
| Dozens of concurrent requests | CPU, RAM, and temp disk stay bounded; quotas hold. |
| Invalid role or CSRF | No file committed even if ingress buffered initial bytes. |

Never assume `spring.codec.max-in-memory-size` caps **max multipart total bytes** merely because a large JSON test throws `DataBufferLimitException`. Each decoder and reader has distinct boundaries that must be tested on production code paths.


## 16. Small Content Can Still Trigger Massive Work

Request and file caps bound **input bytes**, not every resource consumed while processing content. A 2 MiB upload can still make an app decompress, decode, or render huge amounts of data.

### 16.1. ZIP/TAR Archives and Decompression Bombs

Suppose an app allows importing a 5 MiB ZIP containing:

- 10,000 tiny entries, triggering thousands of file operations.
- One highly compressible entry expanding to gigabytes.
- Deeply nested archives (ZIP inside ZIP).
- Traversal filenames or symlink entries (in supporting archive formats).
- A validly sized file crafted to spike scanner/parser CPU.

Enforce **multiple independent caps**:

| Limit | Illustrative Example |
| --- | --- |
| HTTP request body | ≤ 8 MiB |
| Compressed ZIP file | ≤ 5 MiB |
| Entry count | ≤ 100 |
| Uncompressed bytes per entry | ≤ 20 MiB |
| Total uncompressed bytes | ≤ 100 MiB |
| Nested archive depth | Disallowed, or tiny depth cap |
| Parse / scan time | Worker timeout and cancellation |
| Published files | Only after validation, scanning, and owner checks |

**Never rely solely on `ZipEntry.getSize()`:** declared sizes can be missing, spoofed, or unknown until streamed. Count **actual decompressed bytes** per entry and globally while reading, aborting immediately if exceeded.

### 16.2. Post-Decompression Byte Counter Example

This is a **helper capping bytes copied from a decompressed stream**, not a full archive extractor (it omits entry paths, symlinks, and malware checks):

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class BoundedCopy {

    private BoundedCopy() {}

    public static long copyAtMost(
            InputStream input, OutputStream output, long maxBytes)
            throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("Negative maxBytes");
        }

        byte[] buffer = new byte[8192];
        long seen = 0;
        int n;

        while ((n = input.read(buffer)) != -1) {
            // Subtract rather than add to prevent overflow on huge maxBytes.
            if (n > maxBytes - seen) {
                throw new IOException(
                        "Expanded content exceeds limit");
            }

            seen += n;
            output.write(buffer, 0, n);
        }

        return seen;
    }
}
```

When extracting ZIPs:

- Maintain a **global expanded byte counter** across all entries, not just per entry.
- Cap entry counts and depth, and prevent paths from escaping the extraction root.
- Write to private staging using exclusive creation without overwriting production files.
- Clean up every extracted entry if the import fails.
- Track CPU time and enforce job budgets; a byte counter alone does not stop parsers burning CPU before emitting bytes.

### 16.3. JSON, XML, Images, and PDFs Need Their Own Limits

- **JSON:** cap HTTP body, nesting depth, list lengths, string sizes, and validation/mapping complexity.
- **XML:** disable external entities per threat model, and cap entity expansion, depth, and parsed size. XXE and entity expansion are distinct bugs that also cause resource exhaustion.
- **Images:** small compressed bytes can hide huge pixel dimensions; check width, height, total pixels, supported formats, and decode memory.
- **PDFs:** cap page counts, embedded image sizes, fonts, render duration, and job concurrency.
- **Video:** cap duration, frame dimensions, transcoding CPU/GPU, temp storage, and queue budgets.
- **CSVs:** cap rows, columns, cell lengths, formula injection on export, and DB rows created.

**Never declare input safe just because `MultipartFile.getSize() <= 5 MiB`.** Enforce limits matching the **resources consumed by downstream processing**.

### 16.4. Never Parse Risky Files Directly in Request Threads

Malware scanning, thumbnailing, OCR, PDF rendering, and decompression can demand heavy CPU/disk. Under load:

1. Ingress and multipart parsers block out-of-bounds payloads.
2. Service checks role, owner, and quota, writing to **quarantine**.
3. Create a `PENDING_SCAN` job subject to queue quotas.
4. A separate low-privilege worker runs scanners/converters under CPU, memory, and time caps.
5. If checks pass, transition state to `ACTIVE` and publish.
6. On failure, record generic errors, reject/quarantine, and clean up per retention.

Never let clients download or preview unvetted files when scanning is required. Use durable states and idempotency to handle retries, crashes, and duplicates.

## 17. Chunked Uploads, Resumable Uploads, and Aggregate Quotas

A chunked upload protocol may cap each chunk at 8 MiB, yet if the server accepts unlimited chunks, **total upload size remains unbounded**. Track an explicit **upload session**.

### 17.1. Recommended State Machine

```mermaid
stateDiagram-v2
    [*] --> INITIATED
    INITIATED --> RECEIVING: Reserve tenant quota
    RECEIVING --> RECEIVING: Append chunk within bounds
    RECEIVING --> VERIFYING: Finalize and check total bytes
    VERIFYING --> ACTIVE: Scan + commit metadata
    VERIFYING --> REJECTED: Invalid/over-limit
    RECEIVING --> EXPIRED: TTL or cancel
    REJECTED --> [*]: Cleanup/release
    EXPIRED --> [*]: Cleanup/release
    ACTIVE --> [*]: Retention policy
```

Bind each upload session with:

- An unpredictable upload ID and **owner/tenant** verified on every chunk request.
- `maxTotalBytes` and `maxChunks`; never trust client-declared total sizes without measuring actual bytes received.
- Ordering, offsets, or checksums as required so arbitrary overlapping chunks cannot corrupt data.
- Session expiration TTLs and cleanup for abandoned uploads.
- Idempotency against duplicate/replayed chunks so retries do not double-count quotas.
- Concurrency budgets per upload session and per tenant.
- Quota reservation before creating many temporary parts.
- `ACTIVE` state granted only after finalization and full content checks.

**Per-chunk limits do not replace whole-document quotas.** Gateways see small individual chunks while backend services must track cumulative session totals.

### 17.2. Direct-to-Object-Storage Uploads

For large files, browsers can upload **directly to object storage** using a backend-issued signed upload policy so bytes bypass application servers.

You still need:

- Authentication, authorization, and quota checks before issuing upload grants.
- Signed policies constraining object key/bucket, operation, expiry, and max size where supported by the provider.
- Server-generated object keys, never raw filenames allowing overwrites or cross-tenant writes.
- Private staging/quarantine storage, unpublished and non-`ACTIVE` until verified.
- Post-upload verification of **actual stored size**, checksum, content type, and malware scan.
- Quota commit/release and cleanup for unfinalized objects.
- Minimal IAM/bucket policies preventing clients from targeting arbitrary objects.
- Controls on storage-provider multipart uploads: cap part counts and total object size.

Never assume every signed PUT URL enforces **max bytes** the way signed POST policies can; enforcement varies by provider and grant style. Always verify actual stored size and metadata before publishing.

## 18. Coordination with HTTP and Browser Protection Layers

Size and resource limits govern the **availability and resource boundary**. Spring Security layers remain necessary while serving different goals.

| Layer | Primary Protection | What It Does Not Guarantee Automatically |
| --- | --- | --- |
| Authentication | Identifies who is calling | That valid users consume bounded RAM/CPU/disk. |
| Role/owner authorization | Who may upload to a record/tenant | Total byte quotas or job counts. |
| CSRF | Blocks forged unsafe browser requests per threat model | Does not stop huge uploads from users with valid tokens. |
| CORS | Cross-origin browser read/preflight rules | Does not limit request bodies from cURL, Java clients, or same-origin calls. |
| CSP | Restricts browser script/resource loading | Does not bound server-side multipart parsers. |
| HSTS/HTTPS | Protects transport and prevents downgrade per host | Does not replace traffic shaping or disk quotas. |
| HTTP firewall | Rejects malformed Servlet URLs/methods | Is not a general-purpose body limiter. |
| Session management | Session lifecycle and cookie attributes | Does not enforce per-tenant storage quotas. |
| Ingress / API gateway | Rejects huge bodies/connections and rates early | Does not understand file types, scanners, or domain owners. |
| Multipart reader | Bounds file/request/part sizes and buffering | Does not enforce storage ownership or cumulative tenant quotas. |
| Application service | Business validation, reservations, quotas | Cannot undo gateway/connector buffering that already occurred. |
| OS / storage | Disk quotas, file permissions, worker limits | Has no knowledge of HTTP principals allowed to upload. |

### 18.1. CSRF Can Reject After Body Costs Were Already Paid

In Servlet apps, if the CSRF token sits inside a hidden multipart field, the parser may have to read part of the body to extract it. If `MultipartFilter` runs before security, temp files may be created before `CsrfFilter` rejects. Using header tokens avoids that in many setups, yet **ingress proxies can still buffer bodies before requests reach the app**.

Effective policy combines:

- Gateway request-body limits and timeouts regardless of tokens.
- CSRF headers for JS uploads where appropriate.
- Security chains and owner checks as early as possible.
- Per-actor quotas and concurrency limits.
- Dedicated temp storage quotas and cleanup tests.

**Never disable CSRF to "speed up uploads";** fix token transport, filter ordering, and parser/ingress limits per threat model.

### 18.2. HTTP 413 and Spring Security 403 Are Different Stories

- `403` from roles/CSRF means **the caller or request is unauthorized**.
- `413` means **the request exceeded a size limit enforced at some layer**.
- `429` means **the caller exceeded rate or time-window quotas**.
- `503` can signal **temporary system overload** even when individual requests are properly sized.

Never "fix" `413` by raising all limits blindly without identifying which layer blocked. Never convert all upload errors to `403` to hide enforcement points; frontends and operators need clear distinctions.

### 18.3. Downloads Consume Resources Too

An authorized reader can still download thousands of large files continuously, saturating bandwidth, egress, file handles, and compute (for generated exports). Enforce:

- Per-user/tenant download rate and byte quotas when needed.
- Streaming responses rather than `readAllBytes` for large files.
- Permission- and retention-aligned signed URLs/CDNs for direct downloads.
- File-handle cleanup when clients disconnect.
- Appropriate cache headers and `Content-Disposition` for sensitive files.
- Limits on report generation, PDF conversions, and export jobs.

Resource exhaustion applies to **both uploads and downloads**.

## 19. Troubleshooting Multipart and Resource Limit Issues

| Symptom | Likely Cause | How to Verify and Fix |
| --- | --- | --- |
| Valid 5 MiB file gets 413 | Total multipart including headers/boundaries exceeds proxy/app limit | Compare **total request bytes** against per-file and total caps; leave overhead margin. |
| Client sees 413 with no controller logs | Proxy or container blocked before Spring | Check ingress/container metrics and error mappings. |
| `ControllerAdvice` misses limit exceptions | Connector or proxy threw before MVC | Test over live HTTP; handle errors at the emitting layer. |
| `spring.servlet.multipart.max-file-size` ignores huge JSON | Property applies only to multipart files | Add body, codec, or gateway caps for JSON. |
| `server.tomcat.max-http-form-post-size` doesn't cap uploads | Confused form-parsing limit with total request size | Use multipart settings and ingress total body caps. |
| Low `spring.codec.max-in-memory-size` still writes big uploads to disk | Codec memory cap differs from disk/total request caps | Check multipart `max-disk-usage-per-part`, `max-parts`, temp dir, and ingress. |
| WebFlux throws `DataBufferLimitException` on JSON | Codec aggregation exceeded memory budget | Reduce payload or stream boundedly; map errors cleanly. |
| Many 0-byte parts spike memory/CPU | Missing part-count or field-header caps | Enforce parser part/header caps and gateway quotas. |
| Request missing CSRF still creates temp files | Multipart parsing or proxy buffering ran before CSRF | Check filter order; use CSRF headers and temp disk caps. |
| Temp disk fills despite small files | High concurrency, orphan/temp cleanup broken | Enforce quotas/cleanup/reconciliation and temp disk/inode alerts. |
| Service checked `Content-Length`, yet huge payload arrived | Chunked upload or missing/untrusted header | Count actual bytes while streaming; enforce ingress limits. |
| `MultipartFile.getBytes()` causes OOM | Loads whole file into RAM | Switch to bounded streaming copy, file caps, and concurrency limits. |
| WebFlux event loop stalls | Blocking file I/O inside Reactor pipeline | Use `boundedElastic` or async storage connectors; measure latency. |
| File under `max-file-size` makes scanner crawl | High-complexity PDF, image, or ZIP | Enforce CPU/time/pixel/expanded-byte budgets and isolated workers. |
| Upload succeeds while tenant exceeds storage quota | Per-request checks without atomic reservation | Use atomic reserve/commit/release across users/tenants and nodes. |
| Retried request creates duplicate files | Missing idempotency or cleanup | Add idempotency keys, upload session state, and orphan cleanup. |
| Upload resets connection instead of returning JSON 413 | Proxy/container closed socket on body rejection | Test real HTTP behavior; handle network resets and 413 safely in UI. |
| Browser multipart fails with missing boundary | JS manually set `Content-Type` | Never set `Content-Type` manually with `FormData`. |
| Valid uploads return 415 | MIME/schema policy or wrong content type | Separate request-level types from file-content verification. |
| App returns 200 after scanner fails | Metadata published before scanning finished | Stage in quarantine with explicit `PENDING_SCAN`/`ACTIVE` states. |
| Client cancels upload, yet staging files linger | Missing cancel/disconnect cleanup | Test cancellation, `finally`/`doFinally`, and TTL cleanup jobs. |
| Many tiny requests overload DB | Capped bytes without capping request/part/job counts | Add rate, concurrency, part-count, and batch quotas. |
| WebFlux 403 upload differs from Servlet | Different CSRF repo/session/header behavior | Inspect Reactive `CsrfWebFilter`, token lifecycle, and credentials. |

### 19.1. Layer-by-Layer Investigation Workflow

When investigating upload failures or overload:

1. **Identify path, method, and body type:** JSON, form-urlencoded, multipart, or streaming.
2. **Pinpoint which layer rejected:** ingress, connector, multipart parser, controller/service, storage, or worker.
3. **Audit all limits:** body, file, total request, part count, headers, codec memory, temp disk, and actor quotas.
4. **Measure bytes at each layer:** `Content-Length` if present, actual bytes received, spooled bytes, decoded/expanded bytes, and committed bytes.
5. **Check auth/CSRF/body-parsing order:** were temp files created before `403`, or did any business side effect occur?
6. **Observe concurrency:** active uploads, tenant rates, memory/temp-disk peaks, and queued jobs.
7. **Verify cleanup:** temp files, reservations, partial writes, orphan metadata, and scan jobs.
8. **Compare with deployment topology:** proxy buffering, HTTP/2, Netty/Tomcat, container filesystems, and disk quotas.
9. **Add a regression test** at the layer that actually failed, not merely another HTTP status assertion.

Never judge capacity from one successful single-request test. Know how the system behaves under **concurrent valid requests**, and ensure graceful rejection and cleanup before resources run dry.


## 20. Production Deployment Checklist

### 20.1. Size and Schema Contracts

- [ ] Every endpoint has a clear contract: small JSON, form, multipart, streaming upload, or download.
- [ ] Appropriate limits exist for **total request**, **each file**, **file/part counts**, **field sizes**, and **header sizes**.
- [ ] Security never relies solely on `Content-Length` or client-declared filenames/`Content-Type`.
- [ ] Thresholds specify explicit units (`bytes`, `MB`, `MiB`) with multipart overhead accounted for.
- [ ] In-memory codec limits are kept distinct from temp-disk limits and persistent storage quotas.
- [ ] ZIP, PDF, image, XML, and JSON handlers enforce parser-level depth, count, expanded-byte, CPU, and time limits.
- [ ] Chunked uploads enforce max total bytes, chunk counts, TTLs, idempotency, and finalize/cleanup policies.

### 20.2. Ingress, Container, and Multipart Parsing

- [ ] Reverse proxies / API gateways set per-route body limits and timeouts rather than one huge global default.
- [ ] Proxy temp folders have disk/inode monitoring, cleanup, and isolation from other users.
- [ ] HTTP servers configure header, form, and connection limits matched to Servlet containers or Reactor Netty.
- [ ] Servlet multipart configures appropriate `max-file-size`, `max-request-size`, `file-size-threshold`, and `location`.
- [ ] `server.tomcat.max-http-form-post-size` is not mistaken for a universal body cap across all request types.
- [ ] WebFlux codecs and multipart readers set memory/disk/part caps matching the active mode and version.
- [ ] Chunked uploads, missing `Content-Length`, malformed boundaries, and many-small-part payloads are tested on a **real HTTP server**.
- [ ] Both pre-Spring gateway 413s and in-Spring parser 413s are tested without expecting identical response bodies.
- [ ] File/part/header limits are re-verified whenever upgrading Spring Boot, servers, or connectors.

### 20.3. Spring Security and Business Logic

- [ ] Upload routes permit only authorized users/roles/tenants; target record permissions are checked before committing.
- [ ] Browser cookie-session POSTs enforce CSRF; frontends send valid tokens (preferring headers for JS uploads).
- [ ] CSRF is never disabled globally to work around multipart 403s.
- [ ] CORS, CSP, HSTS, and HTTP firewall are never treated as rate or memory limiters.
- [ ] Only approved file types are accepted, verified via signatures/content rather than MIME/extension alone.
- [ ] Client-supplied filenames serve solely as display metadata; storage keys and paths are server-generated and controlled.
- [ ] Files land in private staging/quarantine and publish only after scanning and validation succeed.
- [ ] Byte/time/concurrency quotas apply per actor, per tenant, and globally with atomic reserve/commit/release.
- [ ] Scanners, transcoders, OCR, and background jobs enforce queue, timeout, CPU/RAM/disk, and retry budgets.
- [ ] Responses never expose storage keys, dangerous raw filenames, absolute temp paths, or sensitive parser errors.

### 20.4. Availability, Cleanup, and Observability

- [ ] Worst-case temp disk usage is calculated: concurrent requests × max request size plus overhead/staging.
- [ ] Disk-space and inode alarms exist; uploads cannot fill volumes shared with logs or databases.
- [ ] Every I/O stream properly closes/releases/cancels; WebFlux `DataBuffer` ownership is tested.
- [ ] Cleanup runs on request timeouts, client disconnects, scan failures, quota rejections, and process crashes.
- [ ] TTLs and reconciliation clean up orphaned files, metadata, and reservations.
- [ ] Error mapping separates 400/401/403/413/415/429/503 by root cause.
- [ ] Logs/metrics record actor/tenant IDs per policy, request sizes, rejection reasons, latencies, and peak resources without logging file bodies, secrets, or CSRF tokens.
- [ ] Load tests run concurrent valid uploads rather than testing only one oversized file.
- [ ] Runbooks cover tuning limits, clearing temp files, and draining worker backlogs without blindly dropping all caps.

## 21. Practice Exercise: Building Multi-Layer PDF Upload Limits

**Context:** A business app uses Spring Security with browser cookie sessions. Users with `ROLE_UPLOADER` upload a PDF with a title into their tenant's private document store. Originally, the app checked only `file.isEmpty()` and called `file.getBytes()`. After deployment, concurrent uploads caused an OOM crash, and requests missing CSRF still left temporary files behind before returning 403.

### 21.1. Tasks

1. **Map the request path:** browser → ingress proxy → Tomcat or Reactor Netty → multipart reader → Spring Security → controller → storage/worker.
2. **Define budgets:** file ≤ 5 MiB, total multipart ≤ 8 MiB, 1 file, title ≤ 120 chars, ≤ 10 parts, concurrent uploads/tenant ≤ 10; specify which layer enforces each budget.
3. **Configure ingress** with body timeouts and per-route body caps; explain why multipart overhead differs from file size.
4. **Configure Servlet multipart** via `spring.servlet.multipart.max-file-size`, `max-request-size`, `file-size-threshold`, and `location`.
5. **Implement MVC controller/service** taking `MultipartFile`, checking actor/owner/title, generating a server-side storage key, copying with a byte counter, and cleaning up on failure.
6. **Update frontend** to send `FormData` with the CSRF token in an HTTP header without manually setting multipart `Content-Type`.
7. **Define error contracts** for 400/403/413/415/429; demonstrate `MaxUploadSizeExceededException` when handled by MVC advice.
8. **Write unit tests** using `MockMultipartFile` for valid files, oversized files, invalid titles, and server-generated keys; verify no files remain on rejection.
9. **Write MockMvc tests** for missing CSRF, missing role, and happy path; explain why MockMvc does not test container upload caps.
10. **Write live-server tests** for files just below/above `max-file-size`, total multipart exceeding `max-request-size`, and many empty parts; observe temp-disk peaks.
11. **Implement a separate WebFlux version** with `SecurityWebFilterChain`, codec/multipart reader config, and `DataBufferUtils.join(..., maxByteCount)` for small files.
12. **Write WebTestClient tests** for roles/CSRF and `DataBufferLimitException`; run live Netty tests verifying part-count and disk limits.
13. **Design tenant quotas:** atomic reserve/commit/release for bytes, concurrency slots, and incomplete-upload TTLs.
14. **Simulate failures:** client cancel mid-upload, disk full, or scanner timeout; verify temp files, quota reservations, and orphan metadata are cleaned up.
15. **Add ZIP import:** track total expanded bytes and entry counts independently of compressed ZIP size; block traversal and scan before publishing.
16. **Run concurrent load tests:** simulate many users uploading valid files, measure memory/CPU/temp disk/threads, and tune limits without OOM.

### 21.2. Grading Matrix

| Scenario | Passing Outcome |
| --- | --- |
| 1 valid file, valid token/role, within all limits | Endpoint returns created/accepted; saved in private staging with owner. |
| File larger than `max-file-size` | Blocked per policy; nothing committed. |
| Total multipart exceeds `max-request-size` | Blocked at supporting layer even if individual files fit under per-file cap. |
| Multipart exceeds part limit | Rejected by parser/controller without exhausting resources. |
| Missing CSRF or role | Rejected with zero persistent storage side effects. |
| Unknown `Content-Length` | Byte-counting and ingress caps still hold. |
| Spoofed `.pdf` file type | Caught by signature/parser checks before publishing. |
| WebFlux file stream exceeds `maxByteCount` | Join rejects and releases buffers, returning 413 per mapped contract. |
| Chunked upload exceeds total quota | Never finalized; reservation released and staging cleaned up. |
| Concurrent valid requests | Rate/concurrency/quota caps keep resource usage within budget. |
| Small compressed ZIP with huge expanded bytes | Blocked in worker by expanded-byte/entry/time budgets. |
| Client cancels or server restarts | No orphaned files, metadata, or quotas linger indefinitely. |
| Proxy returns 413 before Spring | Frontend handles error cleanly even without controller JSON body. |
| Temp disk nears critical threshold | Fail/reject/alert mechanisms trigger without crashing shared volumes. |

**Passing criteria:** you can explain *where each limit is enforced*, and when a test fails, pinpoint **the responsible layer** rather than merely raising `max-file-size` until uploads pass.

## 22. Summary

Five core principles:

1. **A valid HTTP request does not imply valid resource cost.** CSRF, authentication, and authorization verify permissions—they never automatically bound RAM, disk, CPU, or job counts.
2. **Limits must be multi-layered and multi-dimensional.** Total requests differ from individual files; multipart overhead, part counts, codecs, temp disks, and post-parse/decompression bytes each need explicit policies.
3. **Servlet and WebFlux have different APIs yet identical responsibilities.** `spring.servlet.multipart.*` and `spring.webflux.multipart.*`/`spring.codec.*` do not replace ingress caps, quotas, or service-layer bounds.
4. **Every upload needs a lifecycle.** Validate → reserve → stage → scan → commit/publish, or reject/cancel → cleanup/release. Never trust raw filenames/`Content-Length` or read huge files unboundedly into RAM.
5. **Test at the right boundary.** MockMvc/WebTestClient test security/controllers; unit tests verify byte-counting and cleanup; only live-server, ingress, integration, and load tests validate network, connector, multipart, and temp-disk quotas.

A useful review question for any large-payload API is:

> **"If 100 legitimate users simultaneously send the largest request our policy allows, how many buffers do those bytes cross, how much RAM/disk/CPU do they consume, and is everything cleaned up if all 100 abort mid-upload?"**

## References

- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `spring.servlet.multipart.*`, `spring.webflux.multipart.*`, `spring.codec.max-in-memory-size`, and server properties by version.
- [Spring Framework — Multipart Forms in Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/multipart.html): servlet multipart configuration, resolvers, and form handling.
- [Spring Framework — Multipart Forms in WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/multipart-forms.html): `FilePart`, `PartEvent`, and multipart processing.
- [Spring Framework — WebFlux Codecs](https://docs.spring.io/spring-framework/reference/web/webflux/config.html#webflux-config-message-codecs): codec configuration and memory limits.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): bounded join, streaming/write, and buffer release.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens, multipart forms, and JavaScript header transport.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and token lifecycle.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): route role/method security.
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain`.
- [NGINX — ngx_http_core_module: client_max_body_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size): ingress request body limit.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file type validation, size limits, storage, malware, and quotas.
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): request/resource exhaustion and layered mitigations.
- [OWASP — Unrestricted Resource Consumption (API4:2023)](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/): quotas, CPU/memory/storage limits, and abuse cases.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): path restrictions when saving/extracting files.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): storage file I/O, options, and resource cleanup.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): backpressure, cancellation, and resource management in Reactive streams.
