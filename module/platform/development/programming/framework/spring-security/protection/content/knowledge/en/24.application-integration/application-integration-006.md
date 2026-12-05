# Upload, Download, and Layer-by-Layer Data Control Responsibilities

## Learning Objectives

After completing this lesson in the **Application Integration** chapter, learners can:

- Describe the **upload/download** flow across client, reverse proxy, Spring Security, multipart parser, controller, service, scanner, metadata database, and storage; identify each layer's responsibilities.
- Distinguish **authentication, CSRF, CORS, object-level authorization, content validation, malware scanning, resource quotas**, and browser response protections.
- Design a **quarantine → scanning → available/rejected** file lifecycle with server-generated storage keys, verified content, tenant-scoped metadata, and failure cleanup.
- Prevent **path traversal, BOLA/IDOR, ZIP bombs, Zip Slip, MIME spoofing, stored XSS, SSRF in file ingestion, symlink/TOCTOU** vulnerabilities, and leaks via CDNs/caches or presigned URLs.
- Implement **Spring Servlet/Spring MVC** and **Reactive/WebFlux** patterns for multipart uploads and streaming downloads, handling large files without buffering entire payloads in heap or blocking the event loop.
- Use **`Content-Disposition`, `Content-Type`, `X-Content-Type-Options`, CSP, HSTS, `Content-Length`, `Range`, `Cache-Control`**, cookie security, and TLS accurately per endpoint contract.
- Test with **`MockMvc`**, **`WebTestClient`**, integration tests, and browser E2E: valid/invalid files, missing CSRF, wrong principal/tenant, unscanned files, response headers, multipart limits, and multiple users.
- Diagnose `401`, `403`, `404`, `413`, `415`, `422`, `429`, and `502` responses according to the HTTP layer that produced them.

## 1. Why Are Upload and Download Security Problems?

An HTTP POST receiving a file is not merely "calling `MultipartFile.transferTo`," and an HTTP GET download is not merely "reading a file path passed in the URL." Uploaded data is **controlled by an untrusted party**, persisted durably, parsed or unpacked by the application, and eventually opened by browsers or external software.

Example upload request from an authenticated browser:

~~~http
POST /api/files HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=opaque-session-id
X-CSRF-TOKEN: token-issued-for-session
Content-Type: multipart/form-data; boundary=----example

------example
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

<bytes-of-file>
------example--
~~~

**All three values**—`filename="report.pdf"`, the part's `Content-Type: application/pdf`, and the **bytes**—can be forged by an attacker. Authentication only proves who sent the request; it **never proves** the file matches its claimed type, is safe for parsers, fits within quotas, or is authorized to attach to another user's record.

Example download:

~~~http
GET /api/files/9f93c766-138b-4440-a344-9f6d94114ca3/download HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=opaque-session-id
~~~

The server must verify **whether the principal has permission to read this file ID**, whether the file passed processing, whether it may be cached, and whether browsers should render it inline or force a download.

### 1.1. Core Security Requirements

| Property | On upload | On download |
|---|---|---|
| **Authentication** | Who is sending the file? | Who is requesting the bytes? |
| **Authorization** | Permitted to create files under this resource/tenant? | Permitted to read this specific file and version? |
| **Integrity** | Content matches allowed format/size, plus digest if required? | Content matches the approved version? |
| **Data isolation** | Cannot overwrite another user's file or become public before scanning | No BOLA/IDOR or leaks via URLs, caches, or logs |
| **Browser safety** | Do not serve HTML/SVG as application-origin scripts | Prevent untrusted content from executing on the app origin |
| **Availability** | Defend against oversized bodies, part floods, ZIP bombs, scanner DoS | Bound concurrent downloads, `Range` abuse, and bandwidth |
| **Lifecycle** | Quarantine, scan, publish, retention, cleanup | ACL, revocation, expiry, HTTP caching, and URL tokens |

### 1.2. Layered Responsibility Diagram

~~~mermaid
flowchart LR
    C[Browser or M2M client] --> E[HTTPS edge and reverse proxy]
    E --> F[Spring Security filters]
    F --> H[HTTP multipart/controller]
    H --> V[Service: validate, ACL, quota]
    V --> Q[(Private quarantine)]
    Q --> SC[Scanner and sandboxed processor]
    SC --> DB[(Metadata DB)]
    SC --> OBJ[(Approved private storage)]
    C -->|GET download| E
    F -->|authorize file ID| V
    V --> DB
    V --> OBJ
~~~

Not every product needs a dedicated AV scanner, CDN, or separate object storage; this model illustrates **separation of responsibilities**, especially when files uploaded by one party are downloaded by others.

## 2. Threat Model for Upload and Download

### 2.1. Untrusted Inputs

During upload, every one of these fields can be manipulated:

- Filenames and path sequences like `../../secrets.txt`, Windows/Unix separators, Unicode confusables, control characters, and excessive lengths.
- Client-declared `.pdf`/`.png` extensions and MIME types—none verify actual file contents.
- Binary payloads containing malware, macros, polyglots, SVG/HTML scripts, or parser exploits.
- Client-claimed metadata (`folderId`, `ownerId`, `tenantId`, access level), part counts, and declared sizes.
- Archives with entry path traversal, nested archives, extreme compression ratios, or unbounded file/pixel counts.
- "Import from URL" links or callbacks fetched by the server: introduces **SSRF** risk if targets and redirects are unchecked.
- Malformed request bodies or transfer encodings inflating parsing cost, RAM, disk usage, or timeouts.

During download, attackers can tamper with `fileId`, filenames, `Range` headers, signed URLs, `Host`/`Origin` headers, and version parameters. Moreover, an already-uploaded file is **not automatically safe for browsers to render**.

### 2.2. Threat and Defense Matrix

| Threat | Scenario | Layer responsible |
|---|---|---|
| CSRF upload | External site triggers POST using user's cookie | Spring Security CSRF on unsafe browser requests |
| BOLA/IDOR | User A downloads user B's file ID | Service enforces file/tenant ACL after auth |
| Path traversal | `../../...` in filename or path | Server-generated object keys; never concatenate client paths |
| Stored XSS | HTML/SVG served inline on the app origin | Origin isolation, `Content-Disposition`, CSP, `nosniff` |
| MIME spoofing | `image/png` header wrapping HTML bytes | Content detection + format parser, fail closed |
| Malware | Malicious file reaches readers via upload | Quarantine, scanner/CDR, controlled release |
| ZIP bomb | Small archive expands into many GB | Decompressed bytes, entry count, nesting depth, and time quotas |
| Zip Slip | Archive entry writes outside extraction root | Entry path/symlink checks and sandboxing |
| DoS | Part floods, oversized files, or slowloris uploads | Edge/container/app limits, quotas, concurrency caps |
| TOCTOU | File or symlink swapped after inspection | Immutable object keys, atomic publish, safe file handles |
| CDN data leak | Private responses cached under shared URL | `no-store`/`private`, signed access, proper cache keys |
| Signed URL leak | Active URL token leaked via logs or sharing | Short TTL, tight scope, HTTPS, log redaction |
| SSRF | API fetches file from client-supplied URL | Egress/scheme/IP allowlists, DNS/redirect validation, sandbox |
| Parser exploit | Attacker crafts malicious image/PDF/Office file | Patched parsers, resource bounds, worker sandboxes |

**No single extension check or antivirus engine covers everything.** Combine defense-in-depth layers suited to your file types and sharing scope.

## 3. Data Control Responsibility Map

| Layer | What should it enforce? | What is it NOT sufficient for? |
|---|---|---|
| Browser/client | File picker UI, progress, actively sending valid CSRF/Bearer tokens | `accept=.pdf` never stops clients from sending other files |
| HTTPS edge/proxy | TLS, body size limits, timeouts, rate limits, header trust | Does not know which tenant owns a file |
| Container/multipart parser | Bounded parsing, temp storage, cleanup | Does not scan malware or check business ACLs |
| Spring Security filters | Authentication, CSRF, CORS, security headers, route policy | Does not inspect file bytes or per-object ownership |
| Controller | HTTP contract, preliminary request validation, status codes | Should not build client paths or hold all domain policies |
| Domain/storage service | Object-level ACLs, quotas, content policy, scan status, retention | Does not replace WAF/TLS or cookie CSRF |
| Quarantine storage | Private object keys, zero public read, capacity caps | Does not know by itself if bytes are clean |
| Scanner/processor | Malware/format analysis, sandbox/CPU budgets | Does not enforce user permissions |
| Approved storage | Immutable versions, access policies, encryption/retention | Does not prove an HTTP caller is allowed to download |
| Download response/CDN | Disposition, `Content-Type`, `nosniff`, CSP, cache/`Range` | Does not compensate for missing service authorization |
| Logs/monitoring | Audit user/tenant/file ID without secrets or PII | Never log raw file bytes, cookies, or presigned URLs |

### 3.1. Desired Defense Order

~~~text
TLS + edge limits
  -> Bounded HTTP/multipart parsing
  -> Spring Security: authentication + CSRF if cookie-based
  -> Controller + object/tenant authorization
  -> Extension/content/signature/quota validation
  -> Write to private quarantine
  -> Sandboxed scan/CDR with timeouts
  -> Write approved metadata and publish atomically
  -> Download: auth + file ACL/status + safe response headers
~~~

**Never assume the parser always runs after CSRF.** In Servlet, multipart bodies/temp files may be parsed early depending on filter/container ordering because CSRF tokens can reside inside multipart form fields. Therefore, edge size limits, temp disk budgets, and cleanup are still needed even on `401`/`403` rejections.

### 3.2. File Size Is Not the Only Cost Metric

A 10 MiB file can decompress to 10 GiB, a tiny image can expand to hundreds of millions of pixels, or a multipart request can pack thousands of parts. Even 1,000 concurrent valid uploads can exhaust temp disk. Enforce bounds on **body size, per-file size, part count, uncompressed bytes, image dimensions, CPU/memory/time, scan job queues, and per-user/tenant quotas**—not just a single `max-file-size`.

## 4. Authentication and CSRF: Browsers vs. Machine-to-Machine

### 4.1. Browser Session Cookies: CSRF Still Required

In a session-based app, browsers attach `JSESSIONID`/`SESSION` automatically per cookie policy. Therefore, upload `POST /api/files`, delete `DELETE /api/files/{id}`, and other unsafe operations must carry a **CSRF token** verified by the server.

SSR forms submit a `_csrf` hidden field while SPAs send `X-CSRF-TOKEN`; how clients fetch the token must align with `CsrfTokenRepository` and the request handler (accounting for deferred loading and XOR masking in Servlet).

**CORS and `SameSite` do not replace CSRF:** CORS mainly governs response visibility in browsers, while browsers can still attach cookies automatically in certain cross-origin/same-site scenarios.

### 4.2. M2M Bearer-Only Uploads

A worker may send:

~~~http
POST /integrations/files HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_VALID
Content-Type: multipart/form-data; boundary=...
~~~

If `/integrations/**` is proven to **accept only client-placed Bearer headers**, with zero cookie, HTTP Basic, or gateway session fallback, cookie-style CSRF can be exempted on that chain. **However**, JWT/opaque token validation, issuer/audience/expiry checks, `files:write` scopes, tenant ACLs, content validation, and resource limits remain mandatory.

If an API also reads JWTs from cookies—even if stateless—it is **no longer purely bearer-only**. Never disable CSRF globally merely because M2M clients exist.

### 4.3. Cross-Origin Uploads from an SPA

When the frontend is on `https://spa.example.com` and the API is on `https://api.example.com`:

- With session cookies, configure `credentials: "include"` and proper `SameSite`/`Secure` attributes; custom CSRF headers trigger preflight.
- With Bearer-only, the frontend explicitly sets `Authorization: Bearer ...`; this header triggers preflight without turning the API into cookie auth.
- `OPTIONS` preflight typically carries no actual-request credentials; **CORS must run before authentication**.
- CORS allowlists must permit only trusted origins; never return `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`.
- The actual POST must still pass authentication, authorization, CSRF (if cookie-based), and file validation.

### 4.4. Never Use GET for State-Changing Actions

**GET downloads** can be triggered by browser navigation or prefetching; never implement `GET /api/files/delete?id=...`. Deletions and ACL changes are unsafe operations requiring POST/DELETE, authentication, CSRF (for browser cookies), and file-level authorization.

## 5. Designing the API and File Lifecycle

### 5.1. Route Contract

| Route | Method | Action | Protection |
|---|---|---|---|
| `/api/files` | POST multipart | Stage into quarantine | Cookie session + CSRF + quota/validation |
| `/api/files/{id}` | GET | Return metadata/scan status | Auth + file/tenant ACL |
| `/api/files/{id}/download` | GET | Stream approved bytes | Auth + ACL + safe response headers |
| `/api/files/{id}` | DELETE | Revoke/delete file | Auth + CSRF + ACL |
| `/integrations/files` | POST | M2M upload | Bearer-only scope/tenant/quota |
| `/integrations/files/{id}` | GET | M2M download | Bearer-only + resource ACL |

For newly accepted uploads, `POST` can return **`202 Accepted`** with a file ID. That means the server accepted the upload job, **not yet that the file is safe to download**.

### 5.2. File Metadata

~~~text
id:              9f93c766-138b-4440-a344-9f6d94114ca3
ownerId:         alice
tenantId:        tenant-a
originalName:    report.pdf                # untrusted display metadata
storageKey:      approved/9f93.../v1       # server-generated
declaredMime:    application/pdf           # from client
detectedMime:    application/pdf           # from controlled validation
sizeBytes:       184320
sha256:          ...
scanStatus:      CLEAN
visibility:      PRIVATE
version:         v1
createdAt:       ...
expiresAt:       ...
~~~

Never turn `originalName` into a storage path or key. Metadata must bind the file to **owner/tenant and parent resource**, optionally tracking ACLs, retention/legal hold, and version. Clients must **never** supply `ownerId` and have the server accept it without authorization checks.

### 5.3. Quarantine State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVING
    RECEIVING --> QUARANTINED: accepted bytes
    RECEIVING --> REJECTED: size/quota/type fail
    QUARANTINED --> SCANNING: worker claims
    SCANNING --> AVAILABLE: scan and policy passed
    SCANNING --> REJECTED: malware or invalid format
    SCANNING --> SCAN_FAILED: scanner timeout/error
    SCAN_FAILED --> SCANNING: bounded retry
    AVAILABLE --> REVOKED: owner/admin action
    REJECTED --> DELETED: cleanup
    REVOKED --> DELETED: retention policy
    AVAILABLE --> DELETED: delete request
~~~

These statuses are **application design**, not built into Spring Security. Files in `QUARANTINED`/`SCANNING`/`SCAN_FAILED`/`REJECTED` **must never serve bytes publicly**.

### 5.4. Sample Upload Response

~~~http
HTTP/1.1 202 Accepted
Location: /api/files/9f93c766-138b-4440-a344-9f6d94114ca3
Cache-Control: no-store
Content-Type: application/json

{"id":"9f93c766-138b-4440-a344-9f6d94114ca3","status":"QUARANTINED"}
~~~

`GET /api/files/{id}` can report progress/status to authorized callers. Never expose a quarantine storage URL to clients prior to approval.

## 6. Validation: Do Not Trust Extensions, Filenames, or Content-Type

### 6.1. Never Use Client-Supplied Names to Write to the Filesystem

**Avoid:**

~~~java
Path destination = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(destination);
~~~

`getOriginalFilename()` is **untrusted metadata**. It can contain `../../private.txt`, Windows path separators, reserved system filenames, or control characters. Calling `Path.normalize()` to "clean" a path is only one technical step and **does not guarantee** safety against symlinks or TOCTOU races.

**Instead:**

- Generate a UUID/random object key **server-side**; clients never choose storage paths.
- Store uploads in a private directory or object bucket **outside any static web root**, with least-privilege OS/service permissions.
- Keep the original filename strictly as **display metadata**, bounding length and stripping path separators/control characters before emitting it in responses.
- Read/write files strictly via database-resolved IDs **after authorization**, never `root.resolve(request.getParameter("path"))`.
- Prevent filename collisions from overwriting existing objects; use versioning or immutable object keys.

### 6.2. Extensions and MIME Headers Are Only Hints

An endpoint accepting only PDFs might enforce:

~~~text
Allowed extension: .pdf
Max upload bytes: 20 MiB
Declared Content-Type: application/pdf (untrusted)
Detected format: PDF verified via byte/parser inspection
Policy: disallow macros/scripts/embedded attachments per policy
Scan: AV or CDR worker with timeouts and resource bounds
Download: attachment; private origin/authorization
~~~

`filename.endsWith(".pdf")` and multipart `Content-Type: application/pdf` prove nothing about actual file contents. Polyglot files can even fool naive magic-byte checks. Inspect contents with an up-to-date, vetted format library alongside sandboxing and resource caps for complex parsers.

### 6.3. Distinguishing Archive and Media Risks

**ZIP bomb:** tiny compressed payload expanding into excessive uncompressed bytes, entry counts, nesting depth, or CPU cost.

**Zip Slip:** archive entry names containing `../` or symlinks causing extractors to write outside the extraction root.

**Decompression-bomb images:** small payloads declaring huge pixel dimensions or frame counts that exhaust memory during decode.

**PDF/Office/SVG:** can embed active content, macros, external URLs, or parser/viewer exploits. Changing MIME to `application/octet-stream` alone does not make malicious documents safe for end-user viewers.

If your product unpacks archives or transforms media, run processors under strict **CPU, memory, time, output-size, entry-count, and egress limits**; validate paths before every write; and never run extractors with write access to application binaries or secrets.

### 6.4. Supporting Upload-by-URL Requires SSRF Controls

An API letting users tell the server to fetch `https://some-site/file.pdf` opens a **Server-Side Request Forgery** surface:

- Disallow non-HTTPS schemes when unneeded, reject URLs with embedded credentials, and block redirects to internal addresses.
- Resolve and check DNS/IPs against private, link-local, and cloud metadata ranges, re-validating across every redirect to mitigate DNS rebinding.
- Enforce egress allowlists and network-level controls rather than relying solely on hostname regexes.
- Cap maximum downloaded bytes and transfer duration; never stream unbounded responses.
- Route fetched bytes through **quarantine, scanning, and ACLs** identically to direct uploads.
- Never redirect clients back to an arbitrary supplied URL if that leaks credentials or targets dangerous content.

## 7. Limits at Proxy, Container, Application, and Storage Layers

### 7.1. Nginx Can Reject Before Spring Sees the Request

**Illustrative** HTTPS edge configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/ssl/example/app.crt;
    ssl_certificate_key /etc/ssl/example/app.key;

    client_max_body_size 24m;
    client_body_timeout 30s;

    location /api/ {
        proxy_pass http://spring-backend:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
    }
}
~~~

`client_max_body_size` bounds **total HTTP request body size**, not decompressed size or user storage quotas. Because multipart framing adds overhead, set request limits slightly above single-file limits and account for multi-part requests per API contract.

If the edge returns `413 Content Too Large` (often called Payload Too Large), the request may **never reach Spring controllers**. Never disable Spring Security CSRF when the culprit is an Nginx size limit.

Proxies may **buffer multipart bodies to disk** before forwarding upstream; bound and monitor edge disk usage and timeouts. Configure TLS termination and forwarded headers strictly within your trust boundary, rejecting spoofed `X-Forwarded-*` headers from Internet clients.

### 7.2. Spring Boot Servlet Multipart Limits

~~~yaml
# application.yml — example for Spring MVC / Servlet
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 24MB
      file-size-threshold: 0B
      location: /srv/app-private/tmp-upload
~~~

These properties are enforced by **Servlet multipart configuration** when properly wired. The temp directory must exist, be writable by the app user, be monitored for disk space, stay isolated from web roots, and be cleaned up reliably.

**Important:** `spring.servlet.multipart.*` applies to **Servlet** only—never assume it configures WebFlux automatically. WebFlux uses its own multipart codec/reader and data-buffer limits.

### 7.3. Domain Service and Scanner Quotas

Example policy:

| Limit | Illustrative value | Layer |
|---|---|---|
| Request body | 24 MiB | Proxy |
| Single file | 20 MiB | Container + service |
| Files per request | 1 | API/controller |
| Files per tenant | 10,000 files | DB/domain service |
| Total tenant bytes | 5 GiB | Quota service |
| Concurrent uploads/user | 3 | Rate/concurrency limiter |
| File type policy | Approved PDF or image formats | Validation service |
| Total decompressed bytes | 100 MiB | Processing worker |
| CPU/scan timeout | Sized to workload and infra | Scanner sandbox |
| Quarantine TTL | Per retry/retention policy | Lifecycle worker |
| Download concurrency | Per principal/bandwidth policy | Edge/service |

These numbers are **illustrative of layered controls**, not Spring Security defaults.

### 7.4. Failure Rollback and Cleanup

If copying the upload succeeds yet metadata persistence fails or the scanner crashes:

- Delete orphaned temp/quarantine objects lacking valid references.
- Release quota reservations or record safe retry states.
- Run garbage-collection/reconciliation workers to clean orphaned objects.
- Never mark status `AVAILABLE` until the scanner confirms policy compliance.
- Use atomic state transitions and idempotent jobs so worker retries cannot simultaneously publish and reject a file.
- Emit sufficient audit trails without logging raw file bytes, cookies, or tokens.

## 8. Multipart Uploads and CSRF: Middleware Ordering Matters

### 8.1. Tokens Inside Multipart Bodies May Need Early Parsing

For HTML forms:

~~~html
<form action="/api/files" method="post"
      enctype="multipart/form-data">
  <input type="file" name="file" accept=".pdf,application/pdf">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Upload</button>
</form>
~~~

`accept` is only a file-picker hint, **not server-side validation**. `_csrf` is the submitted token populated by Spring Security integration.

Depending on your Servlet container, `MultipartFilter`, and `DispatcherServlet` configuration, the CSRF filter may need the multipart body parsed to read the form field token. **Placing `MultipartFilter` before Security** lets it read the form token, yet risks writing temp files for unauthenticated callers; **placing it after Security** avoids unauthenticated parsing, yet can hide multipart form fields from `CsrfFilter` (tempting insecure workarounds like putting CSRF tokens in query strings, which leaks them in URLs and logs).

Verify the exact behavior **on your target Spring Boot, Spring Security, and container versions**, and enforce edge size limits plus temp disk quotas regardless.

### 8.2. SPAs Should Send the CSRF Token in a Header

Once a session-cookie SPA fetches a token from a protected `GET /api/csrf` endpoint:

~~~javascript
const data = new FormData();
data.append("file", selectedFile); // Do not set multipart boundary manually.

const response = await fetch("/api/files", {
  method: "POST",
  credentials: "same-origin",
  headers: { "X-CSRF-TOKEN": csrfToken },
  body: data
});
~~~

Never manually hardcode `Content-Type: multipart/form-data` when passing `FormData`: the browser must generate the matching `boundary` for the body. On same-origin calls, `X-CSRF-TOKEN` triggers no CORS preflight; for cross-origin SPAs, configure trusted-origin CORS for `X-CSRF-TOKEN` alongside credentials/cookie policies.

**Never pass session IDs or CSRF tokens in URL query strings**, where they leak via access logs, browser history, referrers, and analytics.

### 8.3. M2M Multipart Uploads with Bearer

Machine-to-machine clients can call `POST /integrations/files` with a Bearer header and no `JSESSIONID`. CSRF can be exempted only on a chain proven to **accept zero ambient credentials**. File uploads still require size, type, quota, scanning, and authorization checks just like browser routes.

## 9. Servlet: Separating SecurityFilterChains for Browsers and M2M

**Architectural example** with browser session APIs at `/api/files/**` and an M2M API at `/integrations/files/**`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FilesServletSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain integrations(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/integrations/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/integrations/files")
                    .hasAuthority("SCOPE_files:write")
                .requestMatchers(HttpMethod.GET, "/integrations/files/**")
                    .hasAuthority("SCOPE_files:read")
                .anyRequest().denyAll()
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .logout(AbstractHttpConfigurer::disable)
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/login").permitAll()
                .requestMatchers("/api/files", "/api/files/**")
                    .authenticated()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

**Reading the contract accurately:**

- M2M `/integrations/**` matches `@Order(1)` via **`securityMatcher`**, accepting only Bearer JWTs; `csrf.disable()` applies conditionally there.
- Browser chain `@Order(2)` keeps CSRF enabled on unsafe methods. An SPA may need a `401` entry point instead of an HTML login redirect.
- Authorization `requestMatchers` **never replace `securityMatcher`**. Only the first matching chain runs.
- If any endpoint reads JWTs from cookies, **never place it inside the bearer-only chain**.
- Having upload scope does not authorize attaching files to arbitrary tenants; the service must check resource ownership.
- For cross-origin browser SPAs calling `/api/**`, configure a CORS source + `http.cors(...)` on the browser chain so preflights run before auth. Never enable broad credentialed CORS on M2M routes.
- The Resource Server needs a `JwtDecoder` enforcing issuer, **audience validation**, expiry/signature, scopes, and client identity. These chains **do not provide** the token-issuing Authorization Server.

## 10. Servlet Controller: Receiving Files, Issuing Receipts, and Returning Status

### 10.1. Controller Contract Does Not Automatically "Publish Clean"

~~~java
import java.net.URI;
import java.security.Principal;
import java.util.UUID;

import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/files")
class ServletFileUploadController {

    private final FileIngestionService ingestion;

    ServletFileUploadController(FileIngestionService ingestion) {
        this.ingestion = ingestion;
    }

    record UploadReceipt(UUID id, String status) {}

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadReceipt> upload(
            @RequestPart("file") MultipartFile file,
            Authentication authentication) throws Exception {

        // Service enforces size/quota, tenant, content, staging, metadata.
        UUID id = ingestion.stageForUser(authentication, file);

        return ResponseEntity.accepted()
            .location(URI.create("/api/files/" + id))
            .cacheControl(CacheControl.noStore())
            .body(new UploadReceipt(id, "QUARANTINED"));
    }
}
~~~

`FileIngestionService` is an **application service you must implement**. This sample controller alone does not prove a scanner ran; without service-side validation and quotas, the controller alone is **not secure**.

### 10.2. Bounded Copy to a Temp File with a Server-Generated Name

This **service-layer illustration** streams bytes instead of calling `file.getBytes()`:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

class BoundedQuarantineWriter {

    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private final Path quarantineRoot =
        Path.of("/srv/app-private/quarantine");

    Path copyIncoming(InputStream source) throws IOException {
        Files.createDirectories(quarantineRoot);
        Path tmp = Files.createTempFile(
            quarantineRoot, "pending-", ".bin");

        boolean success = false;
        try (InputStream in = source;
             OutputStream out = Files.newOutputStream(tmp)) {
            byte[] buffer = new byte[8192];
            long count = 0;
            int n;

            while ((n = in.read(buffer)) != -1) {
                count += n;
                if (count > MAX_BYTES) {
                    throw new IOException("File exceeds size limit");
                }
                out.write(buffer, 0, n);
            }

            success = true;
            return tmp;
        } finally {
            if (!success) {
                Files.deleteIfExists(tmp);
            }
        }
    }
}
~~~

Callers can pass `file.getInputStream()`, managing stream ownership cleanly; the sample closes the passed stream. Once copied, the file **stays in quarantine** tracked by metadata/TTL—never downloadable yet. This snippet **omits** content validation, hashing, tenant quotas, AV scanning, orphaned-object cleanup, and transactional/retry logic—all of which belong in the domain service.

**Never place temp upload directories inside a statically served web root.** Enforce strict filesystem permissions and adapt root paths for your Linux/Windows infrastructure.

### 10.3. Enforce Limits Both Before and After Parsing

`MultipartFile.getSize()` enables early rejection, yet the multipart resolver may already have spooled bytes to temp disk. Bounded stream copying is an **additional** safeguard, not a replacement for edge/container caps. Never call `file.getBytes()` on large files because it allocates the entire byte array on the heap.

Reject empty files (`isEmpty()`); if parts exceed limits or bytes exceed 20 MiB, return `400`/`413` per contract and **clean up temp artifacts**. Do not expect your controller to execute if the container already rejected the request earlier.

## 11. Servlet Download: Authorize Before Reading Storage

### 11.1. Never Accept a Filesystem Path Directly from a Query Parameter

**Avoid:**

~~~java
@GetMapping("/download")
byte[] download(@RequestParam String path) throws IOException {
    return Files.readAllBytes(Path.of("/srv/data").resolve(path));
}
~~~

This snippet suffers from at least four flaws: path traversal, zero per-file authorization, loading the entire file into heap, and omitting safe response headers.

**Proper design:** The client passes only an **opaque file ID**. The service looks up stored metadata, verifies principal/tenant/object ACLs, confirms `status=AVAILABLE`, and resolves the **server-generated storage key**. It returns a streaming `Resource` or streams bytes safely from object storage.

### 11.2. Controller Using Resource and Content-Disposition

~~~java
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
class ServletFileDownloadController {

    private final FileAccessService files;

    ServletFileDownloadController(FileAccessService files) {
        this.files = files;
    }

    @GetMapping("/api/files/{id}/download")
    ResponseEntity<Resource> download(
            @PathVariable UUID id,
            Authentication authentication) {

        // Service: auth, tenant/ACL, status=AVAILABLE, trusted key.
        DownloadDescriptor target =
            files.openAuthorized(authentication, id);

        String disposition = ContentDisposition.attachment()
            .filename(target.safeDownloadName(), StandardCharsets.UTF_8)
            .build()
            .toString();

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .header(HttpHeaders.CONTENT_DISPOSITION, disposition)
            .cacheControl(CacheControl.noStore())
            .body(target.resource());
    }
}
~~~

`FileAccessService` and `DownloadDescriptor` are **application components you must implement**. Reference interface:

~~~java
import org.springframework.core.io.Resource;
import org.springframework.security.core.Authentication;
import java.util.UUID;

record DownloadDescriptor(
    Resource resource,
    String safeDownloadName) {}

interface FileAccessService {
    DownloadDescriptor openAuthorized(
        Authentication authentication, UUID id);
}
~~~

In the implementation:

1. Query metadata by file ID, principal, and tenant; verify read access on the file/parent resource **before opening bytes**.
2. Permit only `AVAILABLE`, cleanly scanned, non-revoked/non-deleted files on the approved version.
3. Resolve the server-generated storage key from trusted metadata—never from client filenames or paths.
4. On local disks, guard against traversal, symlinks, and file swaps; on object stores, verify object version/permissions.
5. Produce `safeDownloadName()` by stripping control chars and path separators, capping length, and guarding against Unicode confusables where appropriate.
6. Use streaming `Resource` implementations rather than `Files.readAllBytes()` for large files.
7. Handle cleanup and errors cleanly if the client disconnects mid-stream.

### 11.3. When to Return 401, 403, 404, or 409?

- **`401 Unauthorized`:** unauthenticated (API contract); browser navigations may redirect to login per chain.
- **`403 Forbidden`:** authenticated yet unauthorized to read.
- **`404 Not Found`:** missing file or intentionally **hiding existence** from unauthorized callers per policy.
- **`409 Conflict`:** after confirming the caller is authorized to view metadata, the file is still `SCANNING` or otherwise not ready for download (or another contract-defined status).
- **`410 Gone`:** appropriate only when signaling a deleted file to callers permitted to know it once existed.

Never leak filename, `Content-Length`, hash, scan findings, or `ETag` **before** authorization succeeds. `HEAD`, `Range`, and conditional requests must enforce the exact same boundary.

### 11.4. Streaming, Resource, and Content-Length

`ResponseEntity<Resource>` lets Spring stream the body through a resource message converter without allocating giant byte arrays. For trusted local paths, use `FileSystemResource`; for remote objects, use a proper streaming adapter.

**Never set an inaccurate `Content-Length`** (especially if compression or transcoding alters bytes). With single-read `InputStreamResource`, beware of layers calling `contentLength()` and inadvertently exhausting the stream; read trusted sizes from immutable object metadata instead.

Once headers have flushed and a mid-stream failure occurs, the server cannot rewrite the response into a clean JSON `500`; monitor connection/stream error metrics and log non-sensitive metadata.

## 12. Serving Untrusted Files: Content-Type, Disposition, and CSP

### 12.1. Why Never Place Uploads Under a Static Web Root?

If a user uploads `page.html` or `image.svg` and the server serves it from `https://app.example.com/uploads/page.html`, browsers can execute active content under the **application's own origin**. Malicious JavaScript can then call same-origin endpoints using ambient session cookies and steal DOM data.

Never expose quarantine or approved upload directories via unauthenticated static mappings. If previewing content is required, serve it from an **isolated origin that shares no app session cookies** (ideally a separate registrable domain), paired with strict CSP and safe format conversion.

### 12.2. Sample Download Headers

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
Cache-Control: no-store
~~~

- Derive `Content-Type` from policy/detected format—**never** blindly echo multipart `file.getContentType()`.
- `Content-Disposition: attachment` instructs browsers to download rather than render inline. It is vital, yet does not make local viewers/clients immune to malformed files.
- `X-Content-Type-Options: nosniff` curbs MIME sniffing in script/style contexts; it **does not** replace origin isolation or content validation.
- `Cache-Control: no-store` is a safe conservative default for private files; if caching is needed, design authorization and revocation explicitly.
- Malicious PDF/Office/image files can still exploit desktop viewers after download; use scanning/CDR/sandboxing per business risk.

### 12.3. Download Filenames and Header Injection

**Never concatenate directly:**

~~~java
String disposition = "attachment; filename=" + originalFilename;
~~~

Client-supplied names can contain quotes, CR/LF, path separators, bidi/control characters, or absurd lengths. Sanitize display names and use `ContentDisposition.attachment().filename(safeName, UTF_8)` for standard encoding. You can add ASCII fallbacks for legacy user agents, testing real Unicode edge cases.

### 12.4. Active-Content Previews Require a Dedicated Policy

If the product must preview certain formats:

- Prefer **transcoded** outputs (such as sandbox-rasterized images) rather than rendering user-supplied HTML/SVG on the app origin.
- Use an isolated origin with strict cookie isolation; never share authentication cookies between the app host and the content host.
- Emit CSP on the **actual rendered document response**, not just JSON metadata; consider `sandbox` and script restrictions where appropriate.
- Restrict iframe embedding with `frame-ancestors` to prevent document leakage inside browsers.
- Never preview `QUARANTINED`, `SCAN_FAILED`, or `REVOKED` files.
- "AV scan CLEAN" never proves immunity to XSS, polyglots, or parser vulnerabilities.

## 13. HEAD, Range, Caching, ETag, and CDNs

### 13.1. Range Requests for Large Files

Clients may request:

~~~http
GET /api/files/9f93c766-138b-4440-a344-9f6d94114ca3/download HTTP/1.1
Range: bytes=0-1048575
Cookie: JSESSIONID=SESSION_ALICE
~~~

When supported, the server can return `206 Partial Content` with accurate `Content-Range`/`Content-Length`, or `416 Range Not Satisfiable`. Exact behavior depends on `ResourceHttpMessageConverter`/`ResourceHttpMessageWriter`, the `Resource` type, and the reverse proxy—**test on your real stack/version**.

**Every `Range` request must pass authentication, file-level ACLs, and `status=AVAILABLE`**; never skip checks on subsequent ranges because "range 0 was allowed." For mutable objects, bind `ETag`/version so bytes from two versions never mix.

### 13.2. HEAD and Conditional GET Can Leak Metadata

`HEAD` returns metadata headers without a body; `If-None-Match`/`If-Modified-Since` can yield `304 Not Modified`.

- Never allow `HEAD`/`304` to bypass ACLs or scan status.
- Never expose filename, size, hash, or `ETag` to unauthorized users.
- If permissions were revoked, revalidation must reflect the revocation.
- A `304` must not imply continued read access if authorization changed since the prior download.

### 13.3. Private Caches and CDNs

For sensitive files, default to `Cache-Control: no-store` on downloads. If using a CDN, ensure it **enforces authorization** or caches only behind short-lived signed URLs with cache keys scoped by object version/capability.

`Vary: Cookie` or `Vary: Authorization` **never guarantees** shared caches will avoid mixing data across users or tenants. Never make private files public just to "improve cache hit rates."

### 13.4. Signed URLs Act as Bearer Capabilities

A signed download URL usually grants **anyone holding the unexpired URL** read access to that object. It can leak into access logs, support tickets, copied links, browser history, or analytics.

When using presigned URLs, tightly bound **method, object key/version, TTL, response headers, and permissions**, enforce HTTPS, redact signed query strings from logs, and recognize revocation is rarely instant. When instant revocation is mandatory, stream through an authorizing API per request or use edge authorization.

## 14. Object Storage and Presigned Upload/Download

### 14.1. Direct-to-Storage Uploads Still Require Authorization

Some architectures avoid routing large file bytes through Spring APIs by issuing **presigned POST/PUT** URLs to object storage, yet authorization must still pass through the API:

~~~mermaid
sequenceDiagram
    actor C as Browser
    participant API as Spring API
    participant DB as Metadata/Quota
    participant O as Private quarantine bucket
    participant S as Scanner

    C->>API: POST request upload slot + CSRF
    API->>API: Check auth, tenant, quota, policy
    API->>DB: Record PENDING + server-generated object key
    API-->>C: Short-lived presigned upload capability
    C->>O: PUT or POST bytes to exact key
    O-->>C: Acknowledge
    C->>API: POST complete + CSRF
    API->>O: HEAD/verify object size, checksum, version
    API->>DB: Mark QUARANTINED
    API->>S: Queue scan
    S->>DB: SCANNING -> AVAILABLE/REJECTED
~~~

**Rules:**

- Quarantine buckets/prefixes must be **private** with **server-generated keys**; never let clients pick `public-read` ACLs or arbitrary object keys.
- Constrain presigned capabilities by method, key, TTL, size, content type/checksum **within what the storage engine truly enforces**. Presigned PUT and presigned POST policies differ in enforceable constraints.
- For direct browser uploads to a different storage origin, configure CORS on the **storage origin** for trusted frontends; CORS **never replaces signatures, quotas, or scanning**.
- A client `complete` callback is only a claim: the server must independently verify the object exists, matches the upload record, has expected size/digest/version, and arrived within TTL.
- Publish only after scanning and metadata transitions succeed; worker retries must be idempotent.
- Clean up abandoned, expired, or orphaned upload slots and quarantine objects, releasing reserved quotas.

### 14.2. Integrity Hashes Are Not Malware Scans

SHA-256 checksums detect corruption, truncation, and byte tampering—**they never prove a file is malware-free**. Scanners must inspect the **exact immutable object version** that will be published; without immutable keys/versions, TOCTOU swaps can occur between scan and publish.

### 14.3. Signed Download Links Can Be Forwarded

After verifying user/tenant/scan status, Spring may mint a **presigned GET** for the exact object version with a short TTL and attachment headers. Because the URL is a **bearer capability**, anyone possessing it can typically download until expiry—even if app permissions change—unless an explicit revocation mechanism exists.

Never log full query strings of signed URLs, discourage sharing links via email/support tickets, and keep TTL/method/object scopes tight. When **instant** per-download revocation is required, stream through an authorizing API or dedicated edge auth.

## 15. Reactive/WebFlux: FilePart and Streaming Downloads

### 15.1. Reactive Differs from Servlet in APIs, Not Threat Model

Spring WebFlux uses `FilePart`/reactive publishers instead of `MultipartFile`, `SecurityWebFilterChain`/`ServerHttpSecurity` instead of `SecurityFilterChain`/`HttpSecurity`, and `WebSession` instead of `HttpSession`.

| Task | Servlet/MVC | Reactive/WebFlux |
|---|---|---|
| Multipart | `MultipartFile` | `FilePart` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| CSRF | `CsrfFilter` | `CsrfWebFilter` |
| Session repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Download | `ResponseEntity<Resource>` | `Mono<ResponseEntity<Resource>>` |
| Testing | `MockMvc` | `WebTestClient` |

`spring.servlet.multipart.*` **does not apply automatically** to WebFlux. WebFlux configures multipart reader/codec/temp-storage limits independently (often under `spring.webflux.multipart.*` depending on Boot/Framework version); verify exact property names and bounds for your version.

### 15.2. Reactive Security Chains for Both Client Types

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
@EnableWebFluxSecurity
class FileWebFluxSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain machineFiles(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/integrations/**"))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.POST, "/integrations/files")
                    .hasAuthority("SCOPE_files:write")
                .pathMatchers(HttpMethod.GET, "/integrations/files/**")
                    .hasAuthority("SCOPE_files:read")
                .anyExchange().denyAll()
            )
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
            .logout(ServerHttpSecurity.LogoutSpec::disable)
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browserFiles(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/files", "/api/files/**")
                    .authenticated()
                .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

**Explanation:** Only the proven Bearer-only M2M chain may disable CSRF; the browser `WebSession` chain retains CSRF. JWTs need a decoder enforcing issuer/audience/expiry/scopes. For a cross-origin cookie SPA, add a Reactive CORS source and `http.cors(...)` to the browser chain so preflights run before authentication.

### 15.3. Controller Accepting FilePart

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.codec.multipart.FilePart;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveUploadController {

    private final ReactiveFileIngestionService ingestion;

    ReactiveUploadController(ReactiveFileIngestionService ingestion) {
        this.ingestion = ingestion;
    }

    @PostMapping(path = "/api/files",
                 consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    Mono<ResponseEntity<Map<String, String>>> upload(
            @RequestPart("file") FilePart file,
            ServerWebExchange exchange) {

        return exchange.getPrincipal()
            .flatMap(principal ->
                ingestion.stageForUser(principal, file))
            .map(id -> ResponseEntity.accepted()
                .cacheControl(CacheControl.noStore())
                .body(Map.of(
                    "id", id.toString(),
                    "status", "QUARANTINED")));
    }
}
~~~

`ReactiveFileIngestionService` is a **hypothetical service** returning `Mono<UUID>` and enforcing tenant rights, quotas, private quarantine, scanning, and cleanup. **Never use `file.filename()` as a storage path.**

### 15.4. FilePart.transferTo Must Be Subscribed and Have Cleanup

Core snippet inside the reactive service, where `tempPath` is created under a private root with a server-generated name:

~~~java
Mono<Void> copy = filePart.transferTo(tempPath);

return copy
    .then(validateAndRegisterPending(tempPath, principal))
    .onErrorResume(error ->
        deleteTempFileNonBlocking(tempPath)
            .then(Mono.error(error)));
~~~

`validateAndRegisterPending` and `deleteTempFileNonBlocking` are **hypothetical helpers**, not built-in Spring APIs. Because `transferTo` returns a publisher, you must **return/compose it** so the reactive runtime subscribes.

Avoid unbounded `DataBufferUtils.join(filePart.content())`, `collectList()` across buffers, or `Files.readAllBytes` on large files. When handling `DataBuffer`s directly, respect backpressure and buffer release. Run blocking file I/O, parsers, or AV scanners on `Schedulers.boundedElastic()` or dedicated workers—**never block the Reactor event loop**.

### 15.5. Reactive Download Enforcing ACL Before Resource Access

~~~java
import java.nio.charset.StandardCharsets;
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
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveDownloadController {

    private final ReactiveFileAccessService access;

    ReactiveDownloadController(ReactiveFileAccessService access) {
        this.access = access;
    }

    @GetMapping("/api/files/{id}/download")
    Mono<ResponseEntity<Resource>> download(
            @PathVariable UUID id,
            ServerWebExchange exchange) {

        return exchange.getPrincipal()
            .flatMap(principal -> access.openAuthorized(principal, id))
            .map(target -> ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .header(HttpHeaders.CONTENT_DISPOSITION,
                    ContentDisposition.attachment()
                        .filename(target.safeDownloadName(),
                                  StandardCharsets.UTF_8)
                        .build().toString())
                .cacheControl(CacheControl.noStore())
                .body(target.resource()));
    }
}
~~~

`ReactiveFileAccessService` is a hypothetical service returning `Mono<DownloadDescriptor>` **after** checking auth, tenant, ACL, `AVAILABLE`, and object version. With remote storage, use a reactive streaming SDK or properly managed `Flux<DataBuffer>` instead of returning `Mono<byte[]>` for large files.

**`Range` and `HEAD` must still be authorized** and tested on your real framework/storage/proxy stack. If the reactive service calls blocking DB or storage adapters, offload to an appropriate scheduler or migrate to non-blocking implementations.

## 16. HTTP Header Policies by Response Producer

### 16.1. Every Response Has a Distinct Owner

| Response | Producer | Controls needed |
|---|---|---|
| HTML upload form / SPA shell | Spring MVC, proxy, or CDN | CSP, HSTS, `frame-ancestors`, `nosniff`, HTML caching |
| JSON upload receipt `202` | Spring API | `no-store`; expose only permitted ID/status |
| File metadata/status | Spring API | Auth, ACL, tenant, `no-store` if private |
| Streamed download | Spring API or object store | Attachment, `Content-Type`, `nosniff`, private cache, ACL/`Range` |
| Untrusted content preview | Isolated content domain | CSP/`sandbox`, cookie isolation, zero app-origin privileges |
| Presigned upload object | Object storage | Signed key/method/TTL/size, storage CORS for browsers |
| M2M upload/download | OAuth2 Resource Server | Bearer validation/scope/tenant, `401`/`403`, zero token logging |
| `413` from reverse proxy | Nginx/gateway | Body limits, accurate error status (never masked as `200`) |
| `403` from CSRF/security | Spring Security | No public writes, zero side effects |
| `502`/`504` from gateway | Reverse proxy | Accurate status without leaking upstream topology |

**CSP on a JSON API never protects HTML served by a CDN.** Likewise, Spring Security headers on your API do not follow object responses downloaded directly from storage via presigned URLs.

### 16.2. CSP, HSTS, and nosniff Serve Different Roles

- **CSP** constrains scripts, network destinations, and framing on browser documents; emit it on real HTML/previews alongside output encoding and DOM XSS defenses.
- **HSTS** tells browsers to enforce HTTPS for the host within the declared duration/scope; verify `includeSubDomains`/preload and TLS readiness carefully.
- **`X-Content-Type-Options: nosniff`** curbs certain MIME sniffing; it never replaces malware scans, origin isolation, or `Content-Disposition`.
- **`Secure; HttpOnly; SameSite` cookies** protect browser sessions; CSRF tokens remain required on cookie-authenticated uploads/deletions.
- **HTTP firewalls** and reverse proxies normalize URLs without replacing file-level ACLs or path confinement.
- **`Content-Disposition`** guides browsers to save files as attachments without guaranteeing desktop viewers have zero vulnerabilities.
- **`Cache-Control`** preserves privacy and revocation; never let shared CDNs cache private responses accidentally.

## 17. Test Matrix: Upload, Download, and Access Boundaries

| ID | Scenario | Expected outcome |
|---|---|---|
| **FL-01** | Browser POST upload with valid session & CSRF, valid PDF | `202` + file ID, status `QUARANTINED` |
| **FL-02** | Browser POST with session, missing CSRF | `403`, zero new metadata or objects |
| **FL-03** | Browser POST with wrong CSRF token | `403`, zero files written |
| **FL-04** | Unauthenticated browser POST | `401`/redirect per API contract, zero files created |
| **FL-05** | M2M Bearer token with `files:write` | Upload staged per partner policy |
| **FL-06** | M2M call with browser cookie only, no Bearer | Must not authenticate M2M; zero files created |
| **FL-07** | M2M Bearer with wrong issuer/audience or expired | `401`, zero files created |
| **FL-08** | Valid M2M token lacking write scope | `403`, zero files created |
| **FL-09** | Filename `../../other.txt` | Never used as storage path; nothing written outside quarantine |
| **FL-10** | `image/png` header with HTML bytes | Rejected or sanitized into safe format per policy |
| **FL-11** | File exceeds max size | `413`/error at right layer; temp files cleaned |
| **FL-12** | Excessive parts or file count | Rejected per container/service policy |
| **FL-13** | ZIP bomb or archive path traversal | Bounded extraction; nothing written outside extraction root |
| **FL-14** | Scanner timeout | `SCAN_FAILED`/`QUARANTINED`; never published |
| **FL-15** | Scanner flags malware | `REJECTED`; cannot download |
| **FL-16** | Scanner `CLEAN` and metadata published | Only the scanned object version becomes `AVAILABLE` |
| **FL-17** | Alice downloads Alice's `AVAILABLE` file | `200`/`206` per contract, `attachment`/`nosniff` |
| **FL-18** | Bob/other tenant GETs Alice's file | `403` or `404`, **zero bytes returned** |
| **FL-19** | GET `QUARANTINED`/`SCAN_FAILED` file | Zero bytes returned; status per contract |
| **FL-20** | GET `REVOKED`/`DELETED` file | Zero bytes returned |
| **FL-21** | Unauthorized `HEAD`/`Range` | Zero size, hash, or byte disclosure |
| **FL-22** | `Content-Disposition` for name with CR/LF/Unicode | Safe header, zero header injection |
| **FL-23** | Stored HTML/SVG under public URL | Cannot execute scripts on app origin |
| **FL-24** | CDN caches Alice's file | Never served to Bob |
| **FL-25** | Expired/revoked presigned URL | Behaves per verified TTL/revocation policy |
| **FL-26** | Abandoned direct-to-storage upload | Object/slot cleaned up; quota released |
| **FL-27** | Client aborts download mid-stream | Resource/stream closed; metrics and cleanup accurate |
| **FL-28** | Concurrent uploads exceeding quota | Rejected; storage never oversubscribed |
| **FL-29** | Download GET with strange path encoding/slashes | Firewall/matchers prevent traversal or bypass |
| **FL-30** | Proxy returns `413` before Spring | Client receives real error rather than mistaking for CSRF/CORS |
| **FL-31** | Delete file POST missing CSRF | Not deleted; expected rejection status |
| **FL-32** | Signed query/token strings in logs | Redacted/masked per log policy |

**For every negative test, assert zero side effects:** no new objects in approved storage, no `AVAILABLE` DB records, no unintended publish/download events, and quotas properly released.

## 18. Servlet MockMvc: Testing Uploads and CSRF

### 18.1. Browser Upload: Valid vs. Missing/Invalid Token

Assuming `POST /api/files` is wired to a test fake `FileIngestionService` returning a fixed ID without actually scanning:

~~~java
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletUploadSecurityTests {

    @Autowired MockMvc mvc;

    MockMultipartFile pdf() {
        return new MockMultipartFile(
            "file",
            "report.pdf",
            "application/pdf",
            "%PDF-1.7\nfixture".getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void browserUploadWithCsrfCanBeAccepted() throws Exception {
        mvc.perform(multipart("/api/files")
                .file(pdf())
                .with(user("alice"))
                .with(csrf().asHeader()))
            .andExpect(status().isAccepted());
    }

    @Test
    void browserUploadMissingCsrfIsRejected() throws Exception {
        mvc.perform(multipart("/api/files")
                .file(pdf())
                .with(user("alice")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserUploadInvalidCsrfIsRejected() throws Exception {
        mvc.perform(multipart("/api/files")
                .file(pdf())
                .with(user("alice"))
                .with(csrf().asHeader().useInvalidToken()))
            .andExpect(status().isForbidden());
    }
}
~~~

**Conditions:** This is a **security-chain test template** requiring a fake ingestion service, because `%PDF-1.7\nfixture` is **not a complete PDF document**. When running real parsers or AV scanners, use real test fixtures in the test environment and assert pipeline statuses.

`with(user())` creates mock authentication and `with(csrf())` simulates a valid token. They do not prove real login/session cookies, multipart parser bounds, or reverse proxy settings. Add **HTTP integration tests** for real form tokens and `413` limits.

### 18.2. M2M Upload with Scope and Without CSRF

On `/integrations/**`, using the `jwt()` mock principal:

~~~java
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

@Test
void m2mUploadWithWriteScopeCanPassWithoutCsrf() throws Exception {
    mvc.perform(multipart("/integrations/files")
            .file(pdf())
            .with(jwt()
                .jwt(j -> j
                    .subject("machine-partner")
                    .claim("client_id", "partner-42"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_files:write"))))
        .andExpect(status().isAccepted());
}
~~~

Place this method in a test class with `mvc` and `pdf()`; `/integrations/files` must be implemented by the app (mirroring the browser controller using M2M identity). `jwt()` **does not verify real signatures/issuers/audiences**; pair with signed-token/test-decoder integration tests.

### 18.3. Verifying Cookie-Only Calls Cannot Invoke M2M Upload

~~~java
import jakarta.servlet.http.Cookie;

@Test
void cookieWithoutBearerCannotUploadToM2M() throws Exception {
    mvc.perform(multipart("/integrations/files")
            .file(pdf())
            .cookie(new Cookie("JSESSIONID", "dummy-id")))
        .andExpect(status().isUnauthorized());
}
~~~

A fake cookie is only the first step. The stronger test establishes a **real logged-in browser session**, sends that real cookie to `/integrations/files` **without Bearer**, and confirms no file is staged. If accepted, the M2M chain has an unintended session/gateway fallback and is ineligible for CSRF exemption.

## 19. Servlet MockMvc: Testing Resource-Level Downloads

### 19.1. Testing Download Headers When Authorized

Assuming Alice owns an `AVAILABLE` file `id` and a test `FileAccessService` returns a `Resource` with bytes and sanitized name:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.startsWith;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletFileDownloadTests {

    @Autowired MockMvc mvc;

    private final UUID fileId = UUID.fromString(
        "9f93c766-138b-4440-a344-9f6d94114ca3");

    @Test
    void ownerCanDownloadWithAttachmentHeader() throws Exception {
        mvc.perform(get("/api/files/{id}/download", fileId)
                .with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Disposition", startsWith("attachment;")))
            .andExpect(header().string(
                "Cache-Control", "no-store"));
    }

    @Test
    void otherUserCannotReadFileBytes() throws Exception {
        mvc.perform(get("/api/files/{id}/download", fileId)
                .with(user("bob")))
            .andExpect(status().isNotFound());
    }
}
~~~

Returning `404` on the negative case is an **illustrative policy** hiding file existence; adjust to `403` if your contract prefers it. More importantly, assert **zero file bytes or metadata in the body** and zero unauthorized storage reads. Never use an `alwaysAllow()` stub when testing authorization.

### 19.2. Testing File States, Range, and HEAD

With a fixture in `QUARANTINED` status:

~~~text
GET /api/files/{id}/download as owner
  -> status per contract (e.g., 409), zero bytes returned.

GET /api/files/{id}/download as cross-tenant user
  -> 404/403, zero status or file-size disclosure.

HEAD /api/files/{id}/download as cross-tenant user
  -> still authorized; zero Content-Length/ETag disclosure.

GET ... Range: bytes=0-99 as owner
  -> 206 if Range supported; bytes from approved version.

GET ... Range: bytes=0-99 as cross-tenant user
  -> zero bytes, zero metadata disclosure.
~~~

Test with **real `Resource` types, Spring converters, and proxies** because `Range` handling depends on the stack—never assume every `ResponseEntity<Resource>` supports `206` automatically.

### 19.3. Testing Path Traversal and Header Injection

- Upload names like `../../config.yml` and Windows paths `..\..\other.txt`: verify storage keys stay server-generated and nothing writes outside quarantine.
- Test long names with CR/LF, Unicode bidi, quotes, and control chars: verify `Content-Disposition` stays valid with zero injected headers.
- Test URLs like `/api/files/../...`, encoded traversals, and double slashes: verify matchers, firewalls, and storage cannot be bypassed.
- Upload files with valid extensions yet mismatched bytes or test malware signatures in an **authorized scanner environment**: verify rejection/quarantine and zero publication.
- Test scanner races: `AVAILABLE` transitions apply only to the exact scanned version, and nothing downloads while `SCANNING`.

## 20. Reactive WebTestClient: CSRF Uploads and ACL Downloads

### 20.1. Using Multipart Builders and Security Test Configurers

`WebTestClient` with `spring-security-test` exercises `SecurityWebFilterChain`, though it is **not a real browser**.

~~~java
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.reactive.function.BodyInserters;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveFileUploadSecurityTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    private MultipartBodyBuilder parts() {
        byte[] bytes =
            "%PDF-1.7\nfixture".getBytes(StandardCharsets.UTF_8);

        ByteArrayResource resource = new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                return "report.pdf";
            }
        };

        MultipartBodyBuilder body = new MultipartBodyBuilder();
        body.part("file", resource)
            .contentType(MediaType.APPLICATION_PDF);
        return body;
    }

    @Test
    void uploadWithCsrfCanBeAccepted() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/api/files")
            .body(BodyInserters.fromMultipartData(parts().build()))
            .exchange()
            .expectStatus().isAccepted();
    }

    @Test
    void uploadMissingCsrfIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/api/files")
            .body(BodyInserters.fromMultipartData(parts().build()))
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

These tests require a fake `ReactiveFileIngestionService` accepting the PDF fixture and returning a UUID; `%PDF-1.7\nfixture` is **not a complete PDF** and should not be used for real parser/AV integration. The goal here is testing the CSRF filter, not signature/malware checks.

### 20.2. Scoped M2M Bearer on WebFlux

Once `POST /integrations/files` is implemented with staging policies:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void m2mBearerCanUploadWithoutCsrf() {
    client().mutateWith(mockJwt()
            .jwt(jwt -> jwt
                .subject("partner-service")
                .claim("client_id", "partner-42"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_files:write")))
        .post().uri("/integrations/files")
        .body(BodyInserters.fromMultipartData(parts().build()))
        .exchange()
        .expectStatus().isAccepted();
}
~~~

Place inside a class defining `client()` and `parts()`. `mockJwt()` tests only web security authorities; it **never proves the JWT decoder validates real signatures/issuers/audiences**. Run separate integration tests with signed tokens or a test issuer.

### 20.3. Reactive Download: Wrong Owner and Status

~~~text
A. GET /api/files/{id}/download with mockUser("alice"),
   fixture owned by Alice and AVAILABLE:
      -> 200, Content-Disposition attachment,
         Cache-Control no-store, matching version bytes.

B. GET same ID with mockUser("bob") or different tenant:
      -> 403 or 404, zero bytes, size, or filename leaked.

C. GET as owner while status SCANNING:
      -> zero bytes, status per contract.

D. HEAD or Range on same ID as unauthorized user:
      -> still authorized; zero metadata or bytes leaked.

E. GET streaming resource with cancelled subscription:
      -> stream closed, DataBuffers released, resources cleaned.
~~~

Never use `mockUser()` to draw conclusions about real `WebSession` cookies or CSRF tokens: multi-request HTTP tests with isolated cookie jars are a separate step. And a stub service returning files to everyone **never tests object-level authorization**.

### 20.4. Testing Real-World WebFlux Limits

Unit/`WebTestClient` tests with a few kilobytes never verify:

- Multipart reader part-count and temp-disk bounds;
- Concurrent 20 MiB uploads under load;
- Blocking parsers/scanners not starving the Reactor event loop;
- Backpressure with slow downstream consumers;
- Cleanup when clients abort mid-upload;
- Proper `DataBuffer` release on errors and cancellations;
- `Range`/streaming behavior via object-store SDKs.

Run integration/load tests against a real embedded server with timeout-simulating scanners, small storage quotas, and resource metrics. Enforce large-request caps at the edge and reactive decoder, not merely in controllers.

## 21. Browser and HTTP End-to-End Integration

### 21.1. Browser Flow with Session Cookies

On a public HTTPS origin with test accounts and resettable data:

1. Open the real upload page and inspect the file picker/multipart form; check `_csrf` or the SPA token endpoint.
2. Sign in and verify the cookie carries `Secure; HttpOnly; SameSite` and isn't blocked by the browser.
3. POST a small valid file with the same session cookie and **valid CSRF token**; expect `202` and `QUARANTINED` metadata.
4. Poll status using the returned ID; verify the file **cannot be downloaded** while `SCANNING`.
5. Simulate scanner returning `CLEAN` and publishing the **exact object version**; owner downloads with `Content-Disposition: attachment`, `nosniff`, and cache headers.
6. From browser context B (Bob / another tenant), GET the same ID; verify rejection with zero bytes, names, or sensitive hashes.
7. As Alice, repeat POST **without CSRF**; verify rejection and zero new DB/quarantine records.
8. As Alice, send a forged token or session B's token; verify rejection and zero files created.
9. Upload mismatched MIME/extension, SVG/HTML fixtures, traversal filenames, and oversized files; verify layer rejections and cleanup.
10. DELETE the file with/without CSRF, verify post-deletion downloads fail, and verify signed URLs obey documented revocation rules.
11. Open two tabs, log out in tab A, and upload from tab B; verify old sessions/tokens are safely rejected.
12. Repeat across supported browsers and through the real reverse proxy, not only `localhost` Spring.

### 21.2. Cross-Origin Browser: Checking Preflight and Cookies

When an SPA on `https://spa.example.com` calls the upload API on `https://api.example.com`:

~~~http
OPTIONS /api/files HTTP/1.1
Origin: https://spa.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: x-csrf-token
~~~

`OPTIONS` preflights **must not require a session cookie**. Once CORS approves, the browser sends the POST with cookies per `credentials: "include"`, `SameSite`/`Secure`/`Domain`/`Path`, and third-party cookie rules. If the API host uses `CookieCsrfTokenRepository`, SPA JS may be unable to read host-only cookies—design a JSON token endpoint or explicit transport instead.

**Distinction:** Preflight failures usually prevent the browser from **sending the actual POST**; CSRF failures occur **after the real POST reaches Spring**. Never lump every `"Failed to fetch"` error under CSRF.

### 21.3. M2M Bearer Integration

1. Obtain an access token from a **test Authorization Server/issuer** with the right issuer, audience, and `files:write` scope.
2. POST multipart to `/integrations/files` using a Bearer header and no cookies; confirm the file enters quarantine and scanning just like browser uploads.
3. Test missing tokens, bad signatures, wrong `iss`, wrong `aud`, expired tokens, and missing scopes; verify rejection before staging.
4. Send a **real logged-in browser cookie** to the M2M endpoint without Bearer; confirm no authentication occurs.
5. Attempt writing to tenant B using partner A's token; confirm service rejection.
6. GET files using `files:read`, verifying ACLs, response headers, and bytes.
7. Attempt passing the token via URL query parameters instead of headers; confirm rejection when header-only.
8. Inspect logs to ensure zero tokens, sessions, or signed query URLs are recorded.

### 21.4. Concrete BOLA Test Pair

~~~text
Alice, tenant-A:
  POST /api/files -> id=F1
  scanner marks F1 AVAILABLE
  GET /api/files/F1/download -> 200

Bob, tenant-B:
  GET /api/files/F1 -> 403/404
  HEAD /api/files/F1/download -> 403/404
  GET /api/files/F1/download (Range: bytes=0-10) -> 403/404
  None of these requests leak F1's bytes, filename, length, or ETag.
~~~

Asserting merely that file IDs are unguessable UUIDs does not test authorization. **Giving Bob the known ID `F1`** properly tests BOLA: authorization must never depend on ID secrecy.

## 22. Diagnosing Common Implementation Failures

| Symptom | Likely cause | Diagnostic step |
|---|---|---|
| Upload returns `413` before controller | Nginx `client_max_body_size` or container multipart cap | Compare edge vs. Spring responses and sanitized proxy logs |
| Cookie-session upload gets `403` | Missing/wrong CSRF, pre-login token, missing role, or policy block | Inspect Security exception, cookies, CSRF header/handler |
| Upload returns `401` | Unauthenticated or browser withheld session cookie | Inspect `Cookie`/`Set-Cookie`, `Secure`/`SameSite`/`Path`, chain |
| Upload returns `415` | Multipart `Content-Type`/`consumes` mismatch or media policy | Check boundary, part MIME types, and endpoint contract |
| `FormData` upload gets `400` | JS manually set `Content-Type` without boundary | Let browser set `Content-Type` automatically for `FormData` |
| POST to `/integrations` returns HTML login | Wrong security chain or form entry point | Check `@Order`, `securityMatcher`, and proxy rewrites |
| Scoped M2M Bearer gets `403` | Partner/tenant ACL denial or wrong authority mapping | Inspect client identity, scopes, and resource binding |
| Cookie-only M2M upload succeeds | Session or gateway auth fallback | Remove fallback or enforce CSRF; run cookie-only test |
| File named `../...` writes outside root | Using `originalFilename` as filesystem path | Switch to server-generated object keys and path confinement |
| HTML renamed `.png` renders inline | Trusted extension/client MIME; missing attachment/`nosniff` | Inspect content, quarantine, and use isolated preview origin |
| Downloaded file executes JS on app origin | Untrusted active content served on app host | Move to isolated origin; enforce attachment, CSP, and scanning |
| Scanner reported `CLEAN` yet bytes changed | TOCTOU or mutable object version | Scan immutable versions and publish atomic pointers |
| Upload succeeds yet download fails | File still `QUARANTINED`/`SCANNING` or missing ACL | Query metadata state and policy; never bypass scanning |
| Other users can download someone else's file | BOLA/IDOR: checked auth without checking file ownership | Query by ID + tenant/ACL; test Bob with Alice's known ID |
| Intermittent `404` across nodes on download | Metadata/storage propagation lag or node-local disk | Use shared storage/versioning and handle eventual consistency |
| Browser receives garbled/wrong filename | Unencoded or unescaped `Content-Disposition` | Use Spring `ContentDisposition` builder with sanitized names |
| `HEAD` returns `200` metadata while `GET` is `403` | Auth bypassed on `HEAD`/static path | Enforce identical file ACL across `HEAD`, `Range`, and `GET` |
| `Range` `206` has wrong `Content-Length` | Converter/object/proxy compression or range-math bug | Test byte offsets, `Content-Range`, and immutable versions |
| CDN serves Alice's file to Bob | Public/shared cache key ignores auth scope | Use `no-store`/`private` or signed edge authorization |
| Signed URL still works after revocation | Unexpired TTL with no revocation mechanism | Shorten TTLs, invalidate versions, or proxy auth |
| Object store CORS error | Direct browser upload lacks storage-origin allowlist | Inspect storage preflight, signed policy, and `Origin` |
| Large uploads fill temp disk | Proxy/container buffers pre-auth without quotas/cleanup | Track temp disk metrics; cap body/parts/time and concurrency |
| Tiny ZIP exhausts RAM | ZIP bomb or missing decoder pixel limits | Cap uncompressed bytes, pixel counts, and sandbox timeouts |
| Extracted ZIP writes outside root | Zip Slip or symlink escape | Validate entry paths, check symlinks, and sandbox |
| Reactive upload stalls event loop | Blocking parser/filesystem/storage call in reactive pipeline | Trace schedulers; move blocking work to `boundedElastic`/workers |
| Reactive stream leaks memory | Unreleased `DataBuffer`s or missing cancel handling | Enable leak detection; test abort/cancel and backpressure |
| Download GET returns `200 index.html` | Proxy SPA fallback catches API route | Exclude API routes from fallback; preserve backend status/type |
| CORS error appears only on `413`/`403` | Proxy/filter error path omits CORS headers | Inspect `OPTIONS` and error responses; avoid wildcards |
| Session expires during slow upload | Session TTL/cookie change or app timeout | Provide clean re-auth/retry UX without duplicate uploads |
| Signed upload "complete" has wrong object | Client reported success; server skipped `HEAD`/verification | Verify size/digest/key/version in storage before scanning |
| Orphaned files accumulate after scanner timeouts | Missing compensating cleanup or retry TTL | Add outbox, idempotent workers, and reconciliation jobs |
| Tokens/cookies appear in logs | Overly verbose multipart/header debug logging | Redact `Authorization`, `Cookie`, CSRF, and signed URLs |

### 22.1. Distinguishing 401, 403, 413, 415, and 502

- **401:** missing or invalid authentication; unrelated to file type if auth failed first.
- **403:** CSRF rejection, missing route permission, missing object ACL, or WAF block; inspect chain and exception.
- **413:** body exceeded edge/container limits; controller likely never executed.
- **415:** media type violates endpoint `consumes` or application media-type policy.
- **422:** sometimes chosen by apps for syntactically valid HTTP payloads failing domain/format checks (not a universal default).
- **429:** request/concurrency rate or quota limit reached; apply retry/backoff policy.
- **502/504:** proxy/upstream or timeout error—not evidence of CSRF.
- **CORS error:** browser may block JS from reading status/body even when the server returned `403` or `413`.

### 22.2. Order for Inspecting Network and Backend Evidence

~~~text
1. Are the public URL, method, Origin, and headers accurate?
2. Did CORS preflight run and succeed?
3. Did the body pass edge size/timeout limits without 413?
4. Which security chain matched?
5. Was the browser cookie or M2M Bearer accepted as expected?
6. For unsafe browser requests, was CSRF verified?
7. Does the principal have upload or read permissions for that file/tenant?
8. Did multipart/file validation or quotas reject anything?
9. What quarantine/scan/approved state is the file in?
10. Are download headers, caching, and Range behavior right?
11. Did DB/object storage stay unchanged on failed requests?
12. Did logs redact tokens, cookies, signed URLs, and file payloads?
~~~

Never mask a failure on one layer by disabling `csrf`, opening CORS to all origins, or making storage buckets public.

## 23. Architecture and Implementation Checklist

| Item | Acceptance criterion |
|---|---|
| **Public URLs** | Upload/download routes and API statuses separated from SPA fallback |
| **TLS/edge** | HTTPS, valid certificates, policy-aligned HSTS, body/time caps |
| **Multipart** | Per-file, total request, part-count, temp-disk, and concurrency limits |
| **Authentication** | Browser session or M2M Bearer on isolated chains; zero unintended fallbacks |
| **CSRF** | Browser POST/DELETE validate tokens; M2M exempted only on tested bearer-only chain |
| **CORS** | Trusted origins only; preflight runs before auth for cross-origin browsers |
| **Object-level ACL** | Query ID + principal/tenant/resource rights before exposing metadata/bytes |
| **Filenames** | Original names treated as untrusted metadata; server-generated storage keys |
| **Storage root** | Private, outside static web roots; path confinement and symlink/TOCTOU defenses |
| **File types** | Business allowlist; inspect bytes/structure, not merely extension/MIME |
| **Quarantine** | Unreadable/private until scanned; private temp/buckets |
| **Scanner** | AV/CDR/sandbox with CPU/memory/time caps and idempotent retries |
| **State machine** | Explicit `RECEIVING`/`QUARANTINED`/`SCANNING`/`AVAILABLE`/`REJECTED`/`REVOKED` states |
| **Atomic publish** | Only the exact scanned object version becomes `AVAILABLE` |
| **Quotas** | Per-user/tenant byte counts, file counts, concurrent uploads, cleanup |
| **Resource streaming** | Never load large files fully into heap; never block WebFlux event loop |
| **Download headers** | `attachment` + policy-derived `Content-Type` + `nosniff` + private caching |
| **Browser isolation** | Untrusted active content never rendered inline on the app origin |
| **Range/HEAD** | Enforce identical file-level authorization and object version checks |
| **Signed URLs** | Tight TTL/method/key/version, signatures scrubbed from logs, clear revocation |
| **CDN/cache** | Private files never served across users or tenants |
| **Error semantics** | Consistent `401`/`403`/`404`/`409`/`413`/`415`/`422`/`429` without data leaks |
| **Reverse proxy** | Preserves headers/cookies, avoids bad URI rewrites, preserves status codes |
| **Logging** | Never logs file payloads or raw Bearer/session/CSRF/presigned URLs |
| **Regression tests** | Valid/invalid upload tokens, cross-tenant reads, malware rejections, `Range`, headers, cleanup |
| **Operations** | Temp/storage metrics, AV queue alerts, orphan cleanup, incident runbooks |
| **Lifecycle** | Deletion, revocation, retention, and legal holds per data policy |

## 24. Practice Exercises

### Exercise 1 — Avatar Upload Skips Format Verification

An endpoint allows `.png` extensions up to 5 MiB. A user renames HTML containing JavaScript to `avatar.png` and uploads it; the app serves it inline at `/uploads/avatar.png` on the same origin.

**Task:** Identify at least three missing defense layers.

**Suggested solution:** Verify actual image bytes/format rather than trusting extension/MIME; hold in private quarantine and scan or rasterize in a sandboxed worker; never serve untrusted active content inline on the app origin—use `Content-Disposition`, `nosniff`, CSP/isolated content origin, and file-level ACLs.

### Exercise 2 — If IDs Are UUIDs, Do We Still Need ACLs?

Alice owns a random file ID. Bob obtains the ID from a shared link without Alice granting him access; `GET /api/files/{id}/download` checks only whether the caller is logged in.

**Suggested solution:** This is BOLA/IDOR. Unguessable IDs are not authorization. Query metadata by ID + owner/tenant/permission, returning zero bytes, filenames, sizes, or `ETag`s when Bob lacks permission.

### Exercise 3 — Upload Gets 413 at Nginx

A browser uploads a 30 MiB file; Spring Boot sets `spring.servlet.multipart.max-file-size: 50MB`, yet the client still gets `413`.

**Suggested solution:** Check edge `client_max_body_size`, gateway/container body limits, and which layer returned the `413`. Never disable CSRF; the Spring controller may never have been reached.

### Exercise 4 — M2M Has Bearer, So Skip Scanning?

A worker sends a test malware payload with a JWT carrying valid signature, issuer, audience, and `files:write`.

**Suggested solution:** Authentication/authorization establishes **who may upload**, not **that the bytes are safe**. Size/type/quota checks, quarantine, scanning/processing, and tenant ACLs remain mandatory. CSRF is a browser concern unrelated to malware.

### Exercise 5 — Can an Unscanned File Be Downloaded?

An upload returns `202` with ID `F1`. The download GET endpoint checks only that the caller is the owner and reads the object immediately even though state is still `SCANNING`.

**Suggested solution:** Require `AVAILABLE`/approved object version before serving bytes; owners may read metadata status, yet bytes must remain locked until scanning finishes. Test for race conditions between scanning, publishing, and downloading.

### Exercise 6 — Direct Upload via Presigned URL

An API returns a presigned PUT URL to a public bucket letting the client choose the object key and ACL. Afterward, the client POSTs `complete` declaring the file safe.

**Suggested solution:** This risks public exposure, object overwrites, quota/scan bypasses, and trusting client metadata. The server must issue a scoped, short-TTL private quarantine key, verify object size/hash/version via storage APIs, scan before atomic publish, and clean up expired slots.

### Exercise 7 — Range Request Bypasses Access Control

Whole-file GET enforces ACLs, while a separate `Range` endpoint fetches storage directly by file ID, letting Bob download chunks and reconstruct Alice's file.

**Suggested solution:** Every `Range`, `HEAD`, and conditional path must enforce the exact same file authorization and approved object version before returning any bytes or metadata.

### Exercise 8 — ZIP Bomb and Zip Slip

A 2 MiB ZIP archive holds hundreds of thousands of entries named `../../config` expanding to multiple GB.

**Suggested solution:** Enforce caps on total decompressed bytes, entry counts, nesting depth, and CPU/memory; check path confinement after normalization and inspect symlinks inside a sandboxed worker. Never extract untrusted archives with write access to core app filesystems.

### Exercise 9 — WebFlux Upload Slows Down the Entire App

A controller accepts `FilePart`, calls `DataBufferUtils.join` on all bytes, parses the PDF, and runs virus scanning inside the reactive pipeline on the event loop.

**Suggested solution:** Avoid buffering entire files in memory; stream/`transferTo` a bounded private quarantine, offload blocking parsing/AV work to `boundedElastic` or dedicated workers, and enforce backpressure and cancellation cleanup.

### Exercise 10 — Signed URL Still Works After Logout

Alice obtains a presigned GET URL with a 24-hour TTL. After an admin revokes Alice's access, the URL still downloads the file.

**Suggested solution:** Issued signed URLs act as bearer capabilities; app-level logout or permission revocation does not automatically invalidate them. Shorten TTLs, use object-version invalidation or edge auth, or stream through an authorizing API per request when instant revocation is required. Never log or share signed links carelessly.

## 25. Self-Assessment Questions

**1.** If Spring Security successfully authenticates an upload POST, does that guarantee the uploaded file is safe?

**Answer:** No. Authentication only identifies the caller; you still need file-level authorization, size/quota limits, format detection, quarantine, scanning/processing, and safe download response headers.

**2.** Why should `getOriginalFilename()` never be used as a storage path?

**Answer:** Client-supplied names can contain traversal sequences, separators, control characters, absolute paths, or collisions. Servers must generate storage keys/paths, keeping the original name strictly as display metadata.

**3.** Can you trust a client's `Content-Type: image/png` header to decide to serve an upload inline?

**Answer:** No. Client-declared MIME types do not verify file bytes. Perform byte/parser content detection and enforce server-side attachment/isolated-preview policies.

**4.** Does permission to upload into tenant A automatically grant permission to download every file in tenant A?

**Answer:** Not automatically. Downloads require read permissions on that specific file/resource per business ACLs; upload rights do not imply tenant-wide read access.

**5.** If an SPA uses session cookies, do upload POSTs still need CSRF tokens?

**Answer:** Yes. Browsers attach eligible cookies automatically, and neither CORS nor `SameSite` replaces anti-CSRF on unsafe operations. Spring Security must verify the CSRF token.

**6.** Can an M2M API accepting solely Bearer headers be exempted from CSRF?

**Answer:** Yes, **once proven bearer-only** with zero cookie, Basic, or gateway fallbacks; issuer/audience/scope validation, object ACLs, quotas, and scanning remain mandatory.

**7.** Does a `413` from the reverse proxy mean Spring Security rejected CSRF?

**Answer:** No. The edge likely rejected an oversized body before the request ever reached Spring Security filters; verify which layer emitted the status and check each layer's limits.

**8.** How does a ZIP bomb differ from Zip Slip?

**Answer:** A ZIP bomb exhausts compute/storage/memory during decompression, whereas Zip Slip exploits entry paths or symlinks to write outside the extraction root. Defend with resource limits plus path confinement/sandboxing.

**9.** Why should even a `CLEAN`-scanned file be downloaded with `attachment`/`nosniff` or from an isolated content origin?

**Answer:** An AV `CLEAN` verdict never guarantees absence of active content, XSS, polyglots, or viewer bugs. Download headers and origin isolation form an independent defense layer.

**10.** `GET /api/files/{id}/download` already checks ACLs—can `HEAD` and `Range` skip ACLs for performance?

**Answer:** No. `HEAD` and `Range` still expose file size, `ETag`s, or bytes; apply identical ACLs and approved-version checks.

**11.** Why can't a UUID file ID replace read authorization?

**Answer:** IDs can leak via links or logs, and obscurity is never authorization. The server must enforce principal/tenant/file ACLs.

**12.** Can a presigned URL keep working after a user's access is revoked?

**Answer:** Yes, until its TTL expires unless a revocation mechanism exists. Presigned URLs are possession-based capabilities requiring short TTLs/scopes or per-request authorization when instant revocation matters.

**13.** Should you use `Files.readAllBytes` when serving multi-gigabyte downloads?

**Answer:** No, because it buffers the entire file in heap memory. Stream via `Resource` adapters and handle client cancellations/aborts cleanly.

**14.** In WebFlux, why must blocking parsers or scanners stay off the event loop?

**Answer:** Blocking calls stall event-loop threads and degrade throughput across unrelated requests. Offload to dedicated workers/schedulers with CPU/memory/time limits and streaming/backpressure.

**15.** Does object storage CORS replace presigned PUT signatures or user authorization?

**Answer:** No. CORS governs cross-origin browser access; write authorization must be enforced by signed capabilities, bucket policies, and backend authorization before issuing the URL.

**16.** If download responses return `Content-Disposition: attachment`, can you skip scanning and ACLs?

**Answer:** No. `Content-Disposition` only hints how browsers handle the response; it neither checks malware nor authorizes access.

**17.** When a scanner times out after an upload, should the file transition to `AVAILABLE` since no malware was found?

**Answer:** No. A timeout is not a `CLEAN` verdict. Keep it in `SCAN_FAILED`/`QUARANTINED` for bounded retries and alerts, never publishing it.

**18.** Does `CsrfFilter` always run before any multipart temp bytes hit disk in Servlet?

**Answer:** Not guaranteed; it depends on multipart parsers, filter ordering, and container settings. Always combine edge size/part limits, temp quotas, and cleanup.

**19.** Does an HTTP `403` during upload always mean the CSRF token is wrong?

**Answer:** No. It could come from CSRF, route authorization, object ACLs, a WAF, or another security rule; inspect the chain, exception, and request state at each layer.

**20.** Which layer bears final responsibility for stopping Bob from reading Alice's file?

**Answer:** The application/domain service must enforce **object-level authorization** before opening or streaming bytes; security chains ensure caller identity and route-level roles/scopes, and storage/caches must respect that boundary.

## Conclusion

**Upload and download are multi-layer data pipelines** spanning client/browser policies, TLS edges and reverse proxies, HTTP multipart parsers, Spring Security authentication/CSRF/CORS, domain authorization, private storage, sandboxed scanners/processors, and response headers. Skipping any boundary risks CSRF, BOLA/IDOR, path traversal, malware distribution, stored XSS, DoS, or data leaks through caches and signed URLs.

In **Servlet/Spring MVC**, use `HttpSecurity`/`SecurityFilterChain`, `MultipartFile`, and `ResponseEntity<Resource>`; in **Reactive/WebFlux**, use `ServerHttpSecurity`/`SecurityWebFilterChain`, `FilePart`, and streaming publishers. Session-cookie browsers require CSRF tokens on POST/DELETE; M2M Bearer-only routes may exempt CSRF only once zero ambient-credential fallbacks are proven. Both paths must enforce quotas, content inspection, quarantine/scan states, and **per-file/tenant authorization**.

Response headers such as **`Content-Disposition`, `Content-Type`, `nosniff`, CSP, HSTS, and `Cache-Control`** make browser handling safer without replacing access control or scanning. With direct object storage, issue short-lived presigned capabilities, verify object versions/checksums, keep quarantine private, and design around signed-URL revocation limits.

This lesson in the **SPRING_SECURITY_HTTP_PROTECTION** module and **Application Integration** chapter underscores one core rule: **publish only verified bytes and serve them only to authorized principals**, backed by resource bounds, negative/positive tests, and reliable cleanup across your target Spring Security/Boot version, infrastructure, and data policies.

## References

- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens, `multipart/form-data`, deferred tokens, and SPAs.
- [Spring Security — CSRF Protection (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and `WebSession`.
- [Spring Security — Servlet Request Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request authorization and security matchers.
- [Spring Security — Reactive Request Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `SecurityWebFilterChain` and authorization.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): browser preflights and filter ordering.
- [Spring Security — HTTP Security Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP, HSTS, and `nosniff`.
- [Spring Framework — Multipart Requests (MVC)](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/multipart-forms.html): `MultipartFile` and multipart controllers.
- [Spring Framework — Multipart Content (WebFlux)](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/multipart-forms.html): `FilePart` and multipart processing.
- [Spring Framework — HTTP Range Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responseentity.html): `ResponseEntity<Resource>` and range support.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file validation, malware, storage isolation, filenames, and limits.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): attacker-controlled paths.
- [OWASP — Insecure Direct Object Reference Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html): per-object authorization.
- [MDN — Content-Disposition](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Disposition): `attachment` and `filename`.
- [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options): `nosniff` and MIME sniffing limits.
- [MDN — HTTP Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests): `206`, `Content-Range`, and `416`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics, headers, and status codes.
