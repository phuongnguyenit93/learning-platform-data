# Handling Untrusted File Uploads and Redirect Links

In an MVC application, uploaded files and redirect URLs are normally received from requests, so both must be treated as untrusted data. A form may submit an avatar, document, or attachment; a parameter such as `returnUrl` may ask the application to redirect the user back to a previous page. Trusting client-supplied filenames, extensions, MIME types, or URLs can open avenues for writing files outside expected directories, uploading malicious content, leaking data, or redirecting users to phishing sites.

In MVC, the Controller receives multipart requests or navigation parameters, checks the input contract, and invokes a dedicated use case. The application service coordinates security policies, storage, and metadata; storage adapters or content scanners handle infrastructure details. When responding, the Controller emits only download links or redirect targets verified by the application. The View may display filenames and links, yet it never decides whether a file is safe or a URL is trustworthy.

## Two Common Attack Surfaces

| Input | Risk of Trusting Client Data | Potential Consequences |
|---|---|---|
| Multipart file | Filename with path segments, content mismatching declared format, oversized payload, or active content | Path traversal, file overwrite, malware, XSS on rendering, resource exhaustion |
| Redirect URL | Absolute URL or `//host` form, dangerous scheme, encoded URL, or path outside allowed scope | Open redirect, phishing, login-flow abuse, and URL data leaks |

Both issues follow the same rule: **never use client-supplied data directly as a filesystem path or navigation target**. Pass it through a narrow contract, validate against an allowlist, and generate safe values server-side.

## Accepting File Uploads in MVC

### How Multipart Requests Work

Browsers normally upload files via `multipart/form-data`. Each part of a request can carry a form field or a file, along with client-declared metadata like field name, filename, and content type. The web framework parses the multipart body and provides a file representation such as `MultipartFile` in Spring MVC.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Security as Security Filter Chain
    participant Controller
    participant Service as Upload Service
    participant Scanner as Content Scanner
    participant Storage as File Storage
    participant DB as Metadata Repository

    User->>Browser: Select file and submit form
    Browser->>Security: POST multipart/form-data
    Security->>Controller: Request passed security checks
    Controller->>Service: upload(file, actor)
    Service->>Service: Validate size, name, and format
    Service->>Storage: Store in quarantine under random key
    Service->>Scanner: Request content scan
    alt Content rejected
        Scanner-->>Service: Unsafe
        Service->>Storage: Delete or keep quarantined per policy
        Service-->>Controller: Upload rejected
    else Content accepted
        Scanner-->>Service: Allowed
        Service->>Storage: Move to approved storage
        Service->>DB: Save metadata and access permissions
        Service-->>Controller: Upload succeeded
    end
    Controller-->>Browser: Appropriate response
```

Real workflows can scan synchronously or asynchronously. For large files or slow scanners, the application can store files in quarantine with status `PENDING_SCAN` and return a processing status. Only once the file satisfies policy does the system mark it ready for download or use.

### Enforcing Size Limits Before Processing

Do not wait until saving completes to check file size. The multipart parser may already have read and buffered the request before the Controller runs. Enforce limits at multiple layers:

- limit total request body size;
- limit individual file size;
- limit file count per request;
- limit multipart text field sizes;
- enforce quotas per user, tenant, or feature;
- limit request timeouts and concurrent uploads.

Spring Boot configuration example:

```properties
spring.servlet.multipart.max-file-size=10MB
spring.servlet.multipart.max-request-size=12MB
spring.servlet.multipart.file-size-threshold=1MB
```

These values are illustrative. Select limits based on file types, proxy infrastructure, memory, temporary disk space, and product needs. Reverse proxies or API gateways must enforce matching limits; if a proxy permits much larger bodies than the application, requests can still exhaust resources before reaching the Controller.

The Controller should also check `file.isEmpty()` and `file.getSize()` per use-case policy. However, Controller checks do not replace HTTP/multipart parser limits.

## Never Trust Original Filenames

Client-supplied filenames can contain path segments, control characters, OS-specific separators, deceptive Unicode characters, or excessive length. Examples:

```text
../../../../var/www/app/shell.jsp
..\..\private\config.yml
report.pdf.exe
invoice.pdf%00.jsp
```

Never use `getOriginalFilename()` as a storage path. Never concatenate the original filename onto an upload directory and pass it to `Files.write()` or `new File(...)`. Even after stripping `../`, differences in path normalization, Unicode, and separators can still introduce vulnerabilities.

### Generating Server-Side Storage Names

Generate a random storage key or server-assigned ID, such as a UUID. Keep the original filename strictly as display metadata after bounding its length and stripping control characters. When preserving an extension is necessary, extract only an allowlisted extension; never rely on it alone to determine content type.

```java
String storageKey = UUID.randomUUID().toString();
```

Build storage paths from a trusted configured root directory and the server-generated key. Never take `storageKey` or the root directory from the request.

```java
Path target = storageRoot.resolve(storageKey).normalize();
if (!target.startsWith(storageRoot.normalize())) {
    throw new IllegalStateException("Storage path lies outside permitted directory");
}
```

Checking `startsWith` here acts as defense in depth when constructing the target path from a server-generated key. Never use a similar string check to validate redirect URLs. Normalize the root directory once from trusted configuration, restrict filesystem permissions to the application process, and create files using non-overwriting modes such as `CREATE_NEW`.

### Separating Display Names from Storage Keys

Metadata may store:

| Field | Meaning |
|---|---|
| `fileId` | Public or internal ID of the file record |
| `storageKey` | Random key used to locate content in storage |
| `originalName` | Sanitized original name for display or download |
| `detectedType` | Server-determined content type |
| `size` | Verified actual size |
| `ownerId` / `tenantId` | Owner and data scope |
| `scanStatus` | Content scan status |
| `createdAt` | Server-recorded timestamp |

Never use `originalName` as a key or path. Also avoid exposing `storageKey` if guessing or accessing it directly could bypass authorization checks.

## Verifying File Content Types

### Extensions and MIME Types Are Not Trustworthy Enough

Extensions like `.pdf`, `.png`, or `.jpg` are client-controlled. `MultipartFile.getContentType()` typically reflects the client-sent `Content-Type` header. Users can rename an executable to `report.pdf` or send a spoofed MIME type.

Combine multiple signals instead:

1. **Extension allowlist:** accept only extensions the product genuinely requires, such as `.pdf`, `.png`, `.jpg`.
2. **Declared MIME type:** treat as an initial hint, never final proof.
3. **File signature / magic bytes:** inspect binary signatures or use a trusted content-detection library.
4. **Format-specific parser:** when needed, attempt parsing content with an appropriate library under strict resource limits.
5. **Malware scanning or content inspection:** apply based on risk level and file type.

For instance, a valid PNG starts with a distinct byte signature; PDFs typically begin with `%PDF-`. Checking leading bytes filters simple spoofing, yet does not prove the entire file is safe. Files can still carry trailing payloads, malformed structures, or embedded malicious content.

### Accept Only Needed Formats

Do not enable every format just because a library supports it. If a feature only needs avatars, restrict to JPEG, PNG, or WebP as required; reject HTML, SVG, or executables. SVG is an XML format capable of holding active scripts or external references, so do not treat it like a safe raster image when served directly.

For images, consider decoding and re-encoding into a supported raster format. Re-encoding strips metadata and anomalous structures, though image parsers still require pixel-dimension and memory bounds to prevent decompression bombs.

### Checking Decompressed Sizes

Compressed file size does not reflect resource consumption after decompression. A tiny image file can declare huge width/height dimensions; a small ZIP file can expand to gigabytes or contain millions of entries.

When accepting archives, limit:

- total entry count;
- total decompressed size;
- maximum size per entry;
- maximum compression ratio;
- directory nesting depth and processing time;
- entry names and normalized paths.

When extracting archives, never concatenate entry names directly onto the target directory. Verify the normalized target path stays inside the extraction root, rejecting absolute paths, `..`, symlinks, or entries escaping the extraction directory. This mitigates Zip Slip.

## Storing Files Safely

### Store Outside the Web Root

Never store user-uploaded files inside directories served directly by the web server, such as `static`, `public`, `webroot`, or application directories. If malicious HTML or SVG files are served from the application's own origin, browsers can execute that content within the site's trusted context.

Prefer storing files in:

- a dedicated directory outside the web root with minimal filesystem permissions;
- private object storage with public access disabled by default;
- a separate quarantine zone prior to scanning and approval.

Files should be served through an authorization-checked endpoint or a short-lived signed URL issued by the server after verifying access. Never expose physical filesystem paths as public URLs.

### Example Controller Accepting Uploads and Delegating to a Use Case

```java
@Controller
@RequestMapping("/documents")
public class DocumentUploadController {
    private final UploadDocumentUseCase uploadDocument;

    public DocumentUploadController(UploadDocumentUseCase uploadDocument) {
        this.uploadDocument = uploadDocument;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public String upload(
            @RequestParam("file") MultipartFile file,
            @AuthenticationPrincipal AppPrincipal principal,
            RedirectAttributes redirectAttributes) {

        UploadResult result = uploadDocument.handle(
                new UploadDocumentCommand(
                        file,
                        principal.userId()));

        redirectAttributes.addFlashAttribute(
                "message", "Accepted file " + result.fileId());
        return "redirect:/documents";
    }
}
```

This snippet illustrates MVC boundaries. In a stricter design, the application layer should not depend on `MultipartFile`; the Controller can pass a stream, required metadata, or an `UploadedContent` abstraction to the use case. For large files, avoid reading the entire payload into `byte[]` unnecessarily.

### Example Service Storing with Server-Generated Keys

```java
public UploadResult store(
        InputStream content,
        long size,
        DetectedFileType detectedType,
        UserId ownerId) throws IOException {

    String storageKey = UUID.randomUUID().toString();
    Path root = storageRoot.toAbsolutePath().normalize();
    Files.createDirectories(root);

    Path target = root.resolve(storageKey).normalize();
    if (!target.startsWith(root)) {
        throw new IllegalStateException("Invalid storage path");
    }

    try (InputStream input = content) {
        // Do not overwrite if storage key already exists.
        Files.copy(input, target);
    }

    metadataRepository.save(new StoredFile(
            storageKey, ownerId, detectedType, size, ScanStatus.PENDING));

    return new UploadResult(storageKey, ScanStatus.PENDING);
}
```

This is skeletal code; `Files.copy(InputStream, Path)` fails if the destination already exists, preventing accidental overwrites. Production code must enforce actual size limits while streaming, clean up files if metadata persistence fails, restrict file permissions, and coordinate consistency between filesystem/object storage and the database. Key points: the storage name is server-generated, the storage root comes from trusted configuration, and files remain unpublished while pending scan.

### Keeping Files and Metadata Synchronized

Filesystems and object stores rarely share transactions with databases. If writing the file succeeds while saving metadata fails, orphaned files occur. If metadata is saved first and upload fails, dangling records point to nonexistent content.

Design a recoverable workflow:

- create metadata in `PENDING` or `UPLOADING` state;
- stream content to temporary storage under a random key;
- verify size and content;
- promote to final storage or update state;
- mark `AVAILABLE` only after all required checks complete;
- clean up temporary files and orphaned metadata via controlled scheduled jobs.

With object storage, multipart uploads and finalize/complete steps can help. Ensure users cannot download files while status is `PENDING_SCAN`, `REJECTED`, or `FAILED`.

## Malware Scanning and Active Content Handling

No single simple check proves all files safe. Depending on features, combine antivirus scanners, sandboxes, Content Disarm and Reconstruction (CDR), or specialized parsers. External files must be treated as untrusted passive data until they clear policy.

Key practices:

- scan files before allowing downloads or downstream system processing;
- isolate files pending scan;
- cap scanner execution time and resources;
- treat unavailable scanners as unapproved rather than defaulting to safe;
- record engine version, result, and scan timestamp if auditing is required;
- re-scan when malware signatures update where appropriate;
- never open Office documents, PDFs, or HTML directly on the server merely to inspect them.

If the system needs to extract content from PDFs, Office files, or archives, use updated libraries running in a least-privilege environment with CPU, memory, and time limits. Structurally valid documents can still exploit parser bugs.

## Serving and Downloading Files

Safe uploading alone is insufficient; download endpoints must also enforce authorization and emit proper headers.

- verify the user has permission to access the exact file record and tenant;
- serve only files in `AVAILABLE` status;
- set `Content-Type` from server-detected types, never trusting the client's original header;
- prefer `Content-Disposition: attachment` for documents that do not need inline rendering;
- set `X-Content-Type-Options: nosniff`;
- encode filenames in `Content-Disposition` per standards to avoid header injection;
- never expose internal filesystem paths or storage keys;
- never serve executable content such as HTML/SVG from the trusted application origin without proper isolation.

If images must render inline, permit only verified formats and consider serving from a separate origin that shares no cookies with the main application. Never let a client-supplied `Content-Type` dictate how browsers execute or render a file.

## Untrusted Redirect Links

### What Is Open Redirect?

Open redirect occurs when an application accepts a URL from a user and redirects the browser to it without verifying the destination. An attacker can craft a link beginning with the application's legitimate domain that sends users to a spoofed page after opening.

Login endpoint example:

```text
/login?returnUrl=https://attacker.example/fake-login
```

If the application issues `redirect:` with the raw `returnUrl` after login, the user sees the legitimate domain before being sent elsewhere. Open redirects can also be abused in emails, OAuth callbacks, password reset flows, or shared links.

### URL Variants to Watch Out For

```text
https://attacker.example/path
//attacker.example/path
\\attacker.example\path
javascript:alert(1)
data:text/html,...
/%2f%2fattacker.example/path
/\attacker.example/path
```

Do not check merely whether a URL starts with `/`. URLs can embed schemes, authorities, backslashes, control characters, or encodings that bypass naive string checks. Even relative URLs can be interpreted differently by browsers than expected when `//`, backslashes, or inconsistent canonicalization appear.

## Safest Approach: Select Targets from a Server-Side Allowlist

When an application only needs to return users to a few known pages, accept a destination key rather than an arbitrary URL:

```java
public enum ReturnDestination {
    TASKS,
    PROFILE,
    DASHBOARD
}
```

```java
private static final Map<ReturnDestination, String> RETURN_PATHS = Map.of(
        ReturnDestination.TASKS, "/tasks",
        ReturnDestination.PROFILE, "/profile",
        ReturnDestination.DASHBOARD, "/dashboard");

public String resolveReturnPath(ReturnDestination destination) {
    return RETURN_PATHS.getOrDefault(destination, "/");
}
```

The client sends `destination=TASKS`; the server maps it to a fixed path. The client cannot specify an arbitrary host or scheme. This suits logins, form completions, and flows with a small set of valid redirect targets.

If the application genuinely needs to preserve a prior internal path, use a centralized validator that strictly constrains accepted paths and builds the redirect only after verification.

### Strict Internal Path Validation Example

The example below permits only an exact set of paths, rejecting queries, fragments, or absolute URLs:

```java
private static final Set<String> SAFE_RETURN_PATHS = Set.of(
        "/tasks",
        "/profile",
        "/dashboard");

public String safeInternalReturnPath(String candidate) {
    if (candidate == null || candidate.isBlank()) {
        return "/";
    }

    if (candidate.length() > 200
            || candidate.contains("\\")
            || candidate.contains("//")
            || candidate.chars().anyMatch(Character::isISOControl)) {
        return "/";
    }

    try {
        URI uri = new URI(candidate);
        if (uri.isAbsolute()
                || uri.getRawAuthority() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null) {
            return "/";
        }

        String path = uri.getRawPath();
        return SAFE_RETURN_PATHS.contains(path) ? path : "/";
    } catch (URISyntaxException ex) {
        return "/";
    }
}
```

This exact allowlist is intentionally restrictive. If dynamic paths such as `/tasks/42` are needed, prefer accepting a typed ID and assembling the path from a fixed route. If multiple dynamic paths must be supported, parse the URI, decode/normalize under one consistent rule, reject `.`/`..` segments and encoded slashes/backslashes, and allow only routes matching predefined patterns. Never widen checks with a naive `startsWith("/tasks")`, which could match `/tasks-evil` or unintended variants.

Example building a path from an ID:

```java
public String taskReturnPath(TaskId taskId) {
    return "/tasks/" + taskId.value();
}
```

`TaskId` must be parsed and validated first; the path is constructed server-side from a fixed route rather than taken directly from a client `returnUrl`.

## When Redirecting to External Hosts Is Required

Some products must redirect to a partner system or payment gateway. Use a server-configured origin allowlist. Check scheme, host, and port via a URI parser; compare hosts strictly after normalization. Never use string checks like `url.contains("trusted.example")` or `url.endsWith("trusted.example")`, which can be bypassed using hosts like `trusted.example.attacker.test` or userinfo segments.

```java
private static final Set<String> ALLOWED_HOSTS = Set.of(
        "payments.example.com",
        "identity.example.com");

public URI safeExternalRedirect(String candidate) {
    try {
        URI uri = new URI(candidate);
        String scheme = uri.getScheme();
        String host = uri.getHost();
        int port = uri.getPort();

        if (!"https".equalsIgnoreCase(scheme)
                || host == null
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || !(port == -1 || port == 443)) {
            throw new IllegalArgumentException("Invalid redirect destination");
        }

        String normalizedHost = IDN.toASCII(host).toLowerCase(Locale.ROOT);
        if (!ALLOWED_HOSTS.contains(normalizedHost)) {
            throw new IllegalArgumentException("Host not permitted");
        }

        return uri;
    } catch (URISyntaxException ex) {
        throw new IllegalArgumentException("Invalid URL", ex);
    }
}
```

This example assumes imports for `java.net.URI`, `java.net.URISyntaxException`, `java.net.IDN`, `java.util.Locale`, and `java.util.Set`. In production, also verify allowed paths per host, sensitive query parameters, and provider redirect policies. Permit `https` only; if custom ports are needed, explicitly allow each permitted origin instead of opening all ports.

Exact host matching is essential. Do not allow arbitrary subdomains via suffix checks unless policy tightly controls domain boundaries. For IDNs, normalize hostnames consistently and consider punycode checks to prevent Unicode lookalike spoofing.

Whenever possible, avoid accepting external URLs from clients. Accept a `provider` or `destination` enum and look up the configured partner URL server-side. This reduces attack surface significantly.

## Protecting Redirects in Login and OAuth Flows

Login flows often include `returnUrl`, `continue`, `next`, or `redirect_uri` parameters. Open redirects frequently appear here.

- For internal logins, redirect only to allowlisted internal routes or use a destination key.
- For OAuth2/OIDC, `redirect_uri` must match a pre-registered URI on the authorization server/client registration; never forward arbitrary query-string URLs automatically.
- Use `state` to bind callbacks to the initiating login request and prevent CSRF in authorization flows; verify `state` before using associated navigation data.
- Never embed tokens, authorization codes, or sensitive data into redirect URLs outside defined protocol and policy boundaries.
- Never treat redirect URL validation as authorization. A valid destination does not prove the user may access that resource.

If you need to save a pre-login destination, store a route key or verified path in the server-side session tied to the login attempt with a short lifetime. After authentication succeeds, retrieve the verified value rather than reading an unchecked parameter from a new request.

## Integrating Redirects with Controllers and Post/Redirect/Get

After handling a form successfully, Controllers normally redirect to prevent duplicate POSTs on browser refresh. Build destinations from internal routes or use-case outputs:

```java
@PostMapping("/tasks")
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        return "tasks/new";
    }

    TaskId id = createTask.handle(toCommand(form));
    redirectAttributes.addFlashAttribute("message", "Task created");
    return "redirect:/tasks/" + id.value();
}
```

Here, the ID is generated and validated by the application while `/tasks/` is a fixed route. Never replace this with `return "redirect:" + request.getParameter("returnUrl")`.

`RedirectAttributes` passes flash attributes or query parameters per framework contract. Never place sensitive data in query strings since URLs appear in browser history, access logs, analytics, or `Referer` headers.

## Headers and Responses When Serving Files

When returning files to browsers, pay attention to both authorization and response headers:

| Header / Attribute | Purpose |
|---|---|
| `Content-Type` | Server-determined content type |
| `Content-Disposition: attachment` | Instructs download rather than inline rendering |
| `X-Content-Type-Options: nosniff` | Prevents browser MIME-type sniffing in certain contexts |
| `Cache-Control` | Controls caching, especially for private content |
| Filename in `Content-Disposition` | Standards-encoded download filename |

Never concatenate raw original filenames into headers. Newlines or quotes can cause header errors or injection unless properly encoded. Use framework `ContentDisposition` APIs or RFC-compliant libraries.

For private files, commonly set `Cache-Control: private, no-store` or an explicit caching policy. Never grant access merely because someone knows the URL; the endpoint must check permissions on the file record on every download unless using short-lived, tightly scoped signed URLs.

## Security Testing for Uploads and Redirects

Tests must cover valid data, malformed inputs, and paths bypassing the UI.

### Upload Tests

| Input / Scenario | Expected Outcome |
|---|---|
| Valid file within limits | Accepted and moved to pending/scanned state |
| Empty file | Rejected per contract |
| Size exceeding limits | Rejected before or at multipart/server layer |
| Valid extension but wrong magic bytes | Rejected |
| Spoofed MIME type | Not treated as verified content type |
| Filename with `../` or backslashes | Does not affect storage path; display name sanitized |
| Overly long filename or control characters | Bounded or safely normalized |
| Unscanned or scanner-rejected file | Cannot be downloaded as available |
| Another user accessing file ID | Denied by authorization check |
| Archive with Zip Slip or decompression bomb | Rejected; writes nothing outside extraction root and respects quotas |

Also inspect the filesystem/object storage to confirm no files were created outside permitted locations. Checking HTTP status codes alone is insufficient; an error response could still leave a file written prematurely.

### Redirect Tests

| `returnUrl` Value | Expected Outcome |
|---|---|
| `/tasks` in allowlist | Accepted |
| `https://attacker.example/` | Rejected or falls back to default page |
| `//attacker.example/` | Rejected |
| `\\attacker.example\` | Rejected |
| `javascript:alert(1)` | Rejected |
| `/\attacker.example/` | Rejected |
| `/%2f%2fattacker.example/` | Rejected after safe normalization |
| `https://trusted.example.attacker.test/` | Rejected if not an exact allowlisted host |
| URL with userinfo or disallowed port | Rejected |
| Overly long URL or control characters | Rejected |

For external redirects, test scheme, hostname, port, userinfo, path, and encoding variants. For login flows, verify callbacks and `state` checks, not just the final redirect page.

### Multi-Layer Testing

- **Controller tests:** send multipart requests and malicious `returnUrl` values via `MockMvc`; verify the Controller delegates properly or rejects beforehand.
- **Service tests:** verify format allowlists, quotas, ownership, scan state, and redirect destination policies.
- **Adapter tests:** verify non-overwriting writes, paths staying within storage root, scanner timeouts, and storage failures.
- **Integration tests:** verify multipart limits, download permissions, response headers, `Location` redirect headers, and orphan cleanup.
- **Security tests:** issue direct requests bypassing the UI, swap user file IDs, and probe open-redirect variants.

## Common Mistakes

- **Using original filenames as paths:** creates path traversal and overwrite risks. Use server-generated storage keys.
- **Checking only extensions:** files can spoof formats. Combine allowlists, magic bytes, and proper parsers.
- **Trusting the request MIME type:** headers are client-supplied. Detect content types on the server.
- **Storing files in the web root:** active content can execute on the same origin. Store outside the web root or in private object storage.
- **Allowing immediate downloads on upload:** unscanned files could be opened. Use quarantine/pending states.
- **Failing to bound archive extraction:** archives can exhaust CPU, memory, or disk. Enforce quotas and entry limits.
- **Using raw `returnUrl` values:** causes open redirects. Select targets from allowlists or route keys.
- **Checking hosts with substrings:** can accept spoofed domains. Parse URIs and compare origins strictly.
- **Allowing any URL starting with `/`:** `//host` or backslash variants can escape the origin. Parse and constrain paths strictly.
- **Hiding only the download button in the View:** users can call the endpoint directly. Enforce permissions on every download request.
- **Treating hard-to-guess URLs as access control:** random IDs do not replace authorization and access expirations.

## Safe Design Workflow

When adding an upload or redirect feature, clarify:

1. **Purpose:** which file types must the feature accept or which pages must it redirect to?
2. **Input contract:** accepted multipart fields, counts, sizes, types, and redirect parameters.
3. **Allowlists:** permitted extensions, content formats, internal routes, or external origins.
4. **Trusted sources:** storage root, storage key, detected type, owner, tenant, and redirect destination must be determined or verified by the server.
5. **Storage and inspection:** quarantine, scanning, quotas, error handling, and metadata synchronization.
6. **Access control:** who may upload, view, download, delete, or redirect in each use case?
7. **Safe responses:** content type, disposition, caching, redirect status, and `Location` header.
8. **Resilience:** handling orphaned files, scanner errors, aborted uploads, and retries.
9. **Abuse testing:** path traversal, spoofed MIME, archive bombs, open redirects, cross-user access, and direct requests.

## Self-Review Questions

1. Is the original filename ever used as a filesystem path or storage key?
2. Are multipart limits enforced at both the proxy and the application?
3. Is file type determined from server-side content inspection rather than extension/MIME headers alone?
4. Are files quarantined and scanned before downloads are permitted?
5. Are files stored outside the web root with minimal filesystem permissions?
6. Does the download endpoint verify permissions on file ID and tenant?
7. Is `returnUrl` mapped from a route key/allowlist rather than used directly from the client?
8. Are external URLs validated strictly for scheme, host, and port?
9. Have `//host`, backslash, encoded slash, and control-character variants been tested?
10. Do files and metadata remain consistent or recover cleanly if an upload step fails?

In MVC, the Controller acts as the boundary receiving inputs and handling navigation; the application service enforces upload policies or redirect use cases; and adapters handle filesystems, object storage, scanners, and external integrations. Filenames, multipart payloads, and client-supplied URLs are untrusted input. When the server generates storage keys, verifies content types, enforces permissions, and picks redirect targets from allowlists, applications mitigate path traversal, malicious uploads, and open redirects.
