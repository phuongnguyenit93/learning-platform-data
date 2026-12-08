# Content-Type and Extension Are Not Trustworthy

When receiving files through an API, the server usually sees the filename, extension, and `Content-Type` header sent by the client. These values are merely declared metadata; the sender can alter them freely. An executable file can be named `.jpg`, an HTML file can claim `image/png`, or the actual content may match neither the filename nor the MIME type.

Therefore, file safety must never be decided based solely on extension or `Content-Type`. Upload APIs require multi-layered checks: business-aligned file type allowlists, size and count limits, format signatures (magic bytes), structural validation using an appropriate parser, malware scanning/CDR policies, tenant/object authorization, and secure storage/serving practices. Each layer addresses a distinct class of risk; no single MIME check proves a file is completely safe.

In API Security, file upload is an ingress path for untrusted data into the system. Uploaded files may be downloaded, previewed, parsed, extracted, OCR'd, indexed, or forwarded to other services. A file that only causes harm when opened or processed can still exhaust CPU/RAM, exploit a parser, or leak another tenant's data. Validation must therefore be tied to the entire file lifecycle, from ingestion to deletion.

## 1. Why Can Extensions and `Content-Type` Be Spoofed?

An extension is the suffix after the dot, such as `.png`, `.pdf`, or `.docx`. It is not proof of the actual format. A user can rename arbitrary bytes to `invoice.pdf` without converting the content.

In multipart requests, `Content-Type` typically appears in each part's headers:

```http
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

...file bytes...
```

The client controls `filename` and usually controls `Content-Type` as well. The top-level request `Content-Type` header only describes the request body format (for example `multipart/form-data`), whereas the part-level `Content-Type` is metadata for each file. Neither validates the file content.

Cases that can occur:

- An executable file renamed to `photo.jpg`.
- An HTML/JavaScript file declared as `image/png`.
- A valid PDF file with a `.txt` extension, or vice versa.
- A file with multiple extensions such as `report.pdf.exe`.
- A polyglot file that can be interpreted as multiple formats by different parsers.
- A compressed archive containing dangerous content or expanding far beyond the upload size.
- An image file with a valid header whose trailing data is malformed or crafted to exploit a parser.

Accordingly, `MultipartFile.getContentType()`, `getOriginalFilename()`, and the file extension are merely input signals for cross-checking; they are not sufficient grounds to store or serve a file.

## 2. Risks of Trusting File Metadata

| Risk | Example | Potential Impact |
|---|---|---|
| MIME spoofing | HTML content declared as `image/png` | Browser or downstream parser acts on false assumptions |
| Extension spoofing | Executable renamed to `.jpg` | Dangerous file bypasses extension-based allowlists |
| Stored XSS | Uploading HTML/SVG and serving it on the same origin as the app | Script executes in the downloading user's browser |
| Parser exploit | Crafted image/PDF/Office file exploiting parser bugs | RCE, crash, or reading memory/data inside the worker process |
| Archive bomb | Small compressed file expanding into huge data or many entries | Exhausts CPU, memory, disk, or workers |
| Path traversal | Filename containing `../` or an absolute path | Overwrites files or writes outside intended directory if filename is used as path |
| Zip Slip | Archive entry containing paths escaping the extraction directory | Writes files outside the staging directory |
| Data leakage | File stored under a public URL or predictable object key | Unauthorized parties download data |
| Cross-tenant access | Valid object ID without tenant verification | Tenant A user reads/deletes Tenant B's file |
| Resource exhaustion | Uploading many large files or many parts | Exhausts bandwidth, disk, memory, and connections |

A file that passes extension/MIME checks can still contain malicious payloads or trigger flaws in processing software. Format validation is a risk-reduction layer, not complete malware detection.

## 3. Building a Business-Driven Allowlist

Do not allow all formats and try to blocklist dangerous ones individually. Explicitly define which file types each feature requires and reject everything else.

Examples:

| Feature | Formats to Consider Allowing | Formats to Consider Rejecting |
|---|---|---|
| User avatar | JPEG, PNG, WebP | SVG, HTML, executables, archives |
| Invoice document | PDF | HTML, scripts, executables, unnecessary archives |
| Data import | CSV or XLSX matching schema | Macro-enabled Office formats if unneeded |
| Support attachments | PDF, JPEG, PNG, TXT per policy | HTML, SVG, executables, unnecessary compressed files |
| Video | Explicitly supported containers/codecs | Formats not controlled by parser/transcoder |

Allowlists should be defined per endpoint and purpose. Do not share one broad allowlist across all features. For example, an avatar endpoint does not need to accept PDF or ZIP files.

If the product requires SVG, HTML, Office documents, or archives, dedicated handling is mandatory because these formats can contain scripts, macros, external references, embedded objects, or nested files. Consider converting to safer raster/PDF formats, applying Content Disarm and Reconstruction (CDR), or allowing downloads only as attachments from an isolated origin.

## 4. Checking Extensions Without Trusting Them

Extensions can be used for consistency checks and policy selection, but cannot confirm file contents. When checking:

- Normalize extensions using clear rules and compare case-insensitively.
- Accept only extensions present on the endpoint's allowlist.
- Reject filenames without extensions if the business flow requires a specific format.
- Handle multi-dot filenames according to policy; do not just extract the substring after the last dot and trust it.
- Disallow ambiguous double extensions such as `.jpg.exe`.
- Never use the original filename as a storage path.
- Do not attempt to "fix" an extension by renaming the file and assuming the content is safe.

For example, `invoice.pdf.exe` must not be accepted merely because the filename contains `.pdf`. If the policy allows only PDF, both the final extension and the content format must match PDF; better yet, store objects under server-generated IDs and retain the original filename only as sanitized display metadata.

## 5. Checking Magic Bytes and File Signatures

Many formats have byte signatures at the start of the file, commonly called magic bytes or file signatures. Examples of common formats:

| Format | Common Byte Signature | Notes |
|---|---|---|
| PNG | `89 50 4E 47 0D 0A 1A 0A` | Must parse PNG structure, not just check the first 8 bytes |
| JPEG | Typically starts with `FF D8 FF` | Contains multiple markers/segments; requires full decoder validation |
| PDF | Typically starts with `%PDF-` | Header alone does not prove a safe PDF structure |
| ZIP | `50 4B 03 04` or valid ZIP variants | DOCX/XLSX/JAR are also ZIP containers; inspect archive contents |
| GIF | `GIF87a` or `GIF89a` | Still requires a decoder and dimension/frame limits |
| WebP | `RIFF....WEBP` | Verify RIFF length and chunk structure |

Magic bytes are useful for detecting mismatches between declared metadata and actual contents. However:

- Some formats have multiple signature variants or complex containers.
- Polyglot files can carry a valid signature while being interpreted differently by another parser.
- Headers may be valid while the remainder of the file is corrupt or malicious.
- Compressed files and Office documents require inspecting internal structure.
- Do not write custom complex binary parsers when well-maintained libraries exist.

Use signature detection as one step in the pipeline. Afterward, an appropriate parser/decoder must read the structure and enforce resource limits. If the MIME detector returns `application/octet-stream` or unknown, do not assume the file is safe; reject it or route it to a dedicated business review flow.

## 6. Cross-Checking Multiple Signals: Extension, MIME, and Parser

An upload decision can combine independent signals:

1. Extension is on the endpoint's allowlist.
2. Server-side MIME detector identifies the format from contents.
3. Magic bytes match the expected format.
4. Parser/decoder reads the file and validates its basic structure.
5. Malware scan/CDR policies pass.
6. Size, counts, dimensions, archive expansion, and parse time remain within limits.

Example for a PNG avatar:

```text
Endpoint policy: avatar allows PNG/JPEG/WebP only
Filename extension: .png
Client Content-Type: image/png
Server detector: image/png
PNG signature: valid
Image decoder: decoded successfully within pixel/frame limits
Malware/policy scan: PASS
=> File may transition to AVAILABLE state
```

If the client claims `image/png` while the detector sees `text/html`, reject it. If the extension is `.png` but the parser cannot read it, reject or quarantine according to policy; do not merely rename it. When signals conflict, do not pick the most convenient signal to allow the file.

Not every format has a single unique MIME type or signature. For complex formats, clearly define accepted parsers/versions and policies. Avoid deriving `Content-Type` from the extension and then treating that derived value as an independent verification.

## 7. Using Server-Side MIME Detectors Safely

Libraries like Apache Tika can detect content types from bytes and metadata. Conceptual example:

```java
Tika tika = new Tika();
String detectedType = tika.detect(inputStream, safeFilename);
```

Do not treat the detector's result as final proof. Detectors may rely on magic bytes, heuristics, or parsers; polyglot files and complex formats still require dedicated policies. Set size, time, and memory limits during detection; keep libraries updated with security patches.

Never pass client-supplied URLs to a detector or parser so the library fetches content itself. That can introduce SSRF. Analyze only bytes already received into server-controlled quarantine or storage.

When serving downloads, take the MIME type from server-side verification and the allowlist. Never echo back the raw `Content-Type` declared by the client.

## 8. Structural Validation with Appropriate Parsers

Magic bytes check only an initial marker. Specialized parsers verify deeper format structure and can catch truncated, malformed, or policy-violating files.

Examples:

- **Images:** decode using an imaging library; verify width, height, total pixels, frame count, color profile, and metadata; consider re-encoding into a standard raster image.
- **PDF:** parse in an isolated process/container; verify structure, object count, size, and active-content features per policy; consider CDR.
- **Office:** inspect ZIP entries, macros/VBA, embedded objects, external relationships, and decompressed size; allow only required formats.
- **CSV:** limit row/column counts and cell lengths; when re-exporting, handle CSV formula injection for values starting with `=`, `+`, `-`, or `@` per consumer policy.
- **Audio/video:** limit duration, codec, resolution, frame rate, and track count; run transcoders in an isolated environment.
- **Archives:** inspect entry counts, paths, nested archives, compression ratios, and total decompressed size.

Parsers are an attack surface. Use updated library versions, run with least privilege, cap CPU/RAM/time, and block parsers from arbitrary network or filesystem access.

## 9. Never Use Original Filenames as Storage Paths

`getOriginalFilename()` is client-controlled data. Filenames may contain path traversal sequences, control characters, deceptive Unicode, cross-OS separators, or confusing names.

Dangerous examples:

```text
../../../../var/www/html/shell.jsp
C:\\Windows\\System32\\file.dll
report.pdf.exe
invoice\u0000.pdf
```

Never concatenate the filename directly into a filesystem path:

```java
// Unsafe
Path destination = uploadDir.resolve(file.getOriginalFilename());
```

Instead:

- Generate a random object ID or storage key on the server.
- Store files in a dedicated staging/quarantine area outside the web root.
- Store the sanitized original filename only as display metadata, never as a path.
- Normalize Unicode/control characters and bound filename length.
- Never let the filename determine the bucket, tenant, directory, or access permissions.
- When extracting archives, normalize each entry and ensure the resolved path stays inside the target directory.

Example:

```java
String objectId = UUID.randomUUID().toString();
Path destination = quarantineRoot.resolve(objectId).normalize();

if (!destination.startsWith(quarantineRoot.normalize())) {
    throw new InvalidUploadException();
}
```

In practice, `quarantineRoot` must be a trusted configured path with proper symlink and race-condition controls. For object storage, use server-generated keys and private buckets; never use the client filename as the object key.

## 10. Limiting Multipart Size, Counts, and Resources

Multipart uploads can consume resources before contents are validated. Apply limits across multiple layers:

- Total request body size.
- Individual file/part size.
- Part count and file count per request.
- Text field size and multipart header size.
- Upload duration and minimum transfer rate if supported by infrastructure.
- Disk quotas for the temporary directory and quarantine area.
- Concurrent uploads per user/tenant/IP/API key.
- Total storage allowed per tenant.
- Post-upload limits for parsers, antivirus, and CDR.

Application-level limits may fire too late if a reverse proxy buffers the entire request first. Align configurations across CDN/load balancer/API gateway, web server, servlet container, and Spring application. Avoid letting the gateway accept huge payloads while the application has tight memory/disk budgets.

Do not read an entire file into a `byte[]` just to check its MIME type if files can be large. Use streaming or quota-bounded temporary files, compute hashes while streaming, and abort immediately upon exceeding limits. Ensure temporary files are deleted when requests abort or validation fails.

## 11. Archive Bombs, Nested Archives, and Zip Slip

A ZIP file can be tiny on upload yet expand into massive data, hundreds of thousands of entries, or deeply nested archives. Upload size limits alone do not protect extraction resources.

When processing archives, enforce limits on:

- Total entry count.
- Total uncompressed bytes.
- Maximum size per entry.
- Compression ratio per policy.
- Nested archive depth.
- CPU time and extraction duration.
- Entry paths after normalization.
- Symlinks, absolute paths, and path traversal entries.

Zip Slip occurs when an entry name like `../../outside.txt` is used directly to write files outside the extraction directory. Each entry must be resolved and verified to remain within the destination root before writing. Never trust paths inside an archive simply because the file has a valid ZIP signature.

If the product does not need to accept archives, rejecting ZIP/TAR/7z significantly reduces complexity. If required, process them in an isolated worker/container without sensitive mounts or network access.

## 12. SVG, HTML, and Executable Content

Some formats look like documents or images yet can carry active content:

- SVG can contain scripts, event handlers, external references, or embedded content depending on how it is served and browser behavior.
- HTML can execute JavaScript and load external resources.
- PDF can contain actions, embedded files, or active content depending on the viewer.
- Office files can contain macros, embedded objects, and external relationships.

If a feature only needs display images, prefer JPEG/PNG/WebP and decode/re-encode to supported raster formats. If SVG is required, sanitize it with a specialized parser and serve it from an origin isolated from the application; never just rename its extension to `.png`.

For content executable in browsers:

- Host on a separate domain that shares no cookies with the main application.
- Serve with `Content-Disposition: attachment` if inline display is unnecessary.
- Send `X-Content-Type-Options: nosniff`.
- Never trust client-declared MIME types; use verified MIME types.
- Consider CSP sandboxing or isolated viewer mechanisms when rendering is required.
- Never allow uploaded files to become same-origin content capable of reading application sessions/tokens.

## 13. Malware Scanning and Content Disarm and Reconstruction

For files uploaded by users or partners, an antivirus/malware scanner provides an additional control layer. A pipeline may include:

1. Receive the file and store it in private quarantine.
2. Compute its hash and record upload metadata.
3. Verify extension/MIME/signature/parser against the allowlist.
4. Submit the file to the scanner in an isolated environment.
5. Where appropriate, run CDR to reconstruct documents without active content or disallowed components.
6. Re-verify CDR output using parsers and policies.
7. Promote the file to `AVAILABLE` only when all checks pass.
8. On error, timeout, or inconclusive results, keep `QUARANTINED` or reject; never treat errors as clean.

Scanners do not guarantee detection of all malware. A file clean at upload time can also exploit an outdated parser when opened later. Keep scanners/parsers updated, sandboxed, least-privileged, and monitored.

CDR can alter document contents/formatting and strip certain document features. Inform users clearly, retain hashes of both source and output, and validate output before publishing. Never silently overwrite the quarantined original with unverified output.

## 14. Designing Upload States

Files should not become downloadable immediately when the multipart request completes. A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> RECEIVING
    RECEIVING --> QUARANTINED: upload complete
    RECEIVING --> REJECTED: size/transport failure
    QUARANTINED --> VALIDATING
    VALIDATING --> SCANNING: type/parser checks pass
    VALIDATING --> REJECTED: invalid format/policy
    SCANNING --> AVAILABLE: scan/CDR pass
    SCANNING --> REJECTED: malware detected
    SCANNING --> QUARANTINED: scanner unavailable / retry pending
    AVAILABLE --> DELETED: retention/user action
    REJECTED --> DELETED: cleanup
```

The API can return `202 Accepted` with the file ID and `QUARANTINED` status during asynchronous inspection. Download endpoints must reject any file not in the `AVAILABLE` state. Prevent clients from guessing file IDs to download another tenant's files; every read/download requires object authorization.

A scanner timeout or unavailable status is not `CLEAN`. Retry within bounds or require manual handling, keep the file quarantined, and alert if backlogs grow.

## 15. Spring Boot Multipart Configuration Example

Spring Boot provides configuration to cap multipart request and per-file sizes:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
      file-size-threshold: 0B
      location: /var/app/upload-tmp
```

These values are illustrative. The temporary directory must have quotas, minimal filesystem permissions, lie outside the web root, and be cleaned up safely. Align limits with upstream proxies/gateways.

The controller should check authorization and limits before moving files into quarantine:

```java
@RestController
@RequestMapping("/api/files")
@RequiredArgsConstructor
class FileUploadController {
    private final FileUploadService uploadService;

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @PreAuthorize("hasAuthority('SCOPE_files:upload')")
    ResponseEntity<UploadAccepted> upload(
            @AuthenticationPrincipal Jwt jwt,
            @RequestPart("file") MultipartFile file) {

        UUID tenantId = UUID.fromString(
                jwt.getClaimAsString("tenant_id"));
        UploadAccepted result = uploadService.accept(
                tenantId, jwt.getSubject(), file);
        return ResponseEntity.accepted().body(result);
    }
}
```

The service must enforce real checks rather than trusting the part's MIME/filename:

```java
UploadAccepted accept(
        UUID tenantId, String subject, MultipartFile file) {

    authorization.requireUploadPermission(subject, tenantId);
    if (file == null || file.isEmpty()) {
        throw new InvalidUploadException();
    }
    if (file.getSize() > MAX_FILE_BYTES) {
        throw new UploadTooLargeException();
    }

    String safeDisplayName = filenamePolicy.sanitize(
            file.getOriginalFilename());
    String extension = extensionPolicy.requireAllowed(
            safeDisplayName, UploadPurpose.ATTACHMENT);

    UUID fileId = UUID.randomUUID();
    QuarantineObject stored = quarantineStorage.store(
            tenantId, fileId, file.getInputStream(), MAX_FILE_BYTES);

    uploadJobService.enqueueValidation(
            tenantId, fileId, stored.sha256(), extension);

    return new UploadAccepted(fileId, "QUARANTINED");
}
```

This is a skeleton example. `quarantineStorage.store` must stream and abort when exceeding limits, compute a hash, write a private object under a server-generated key, and clean up on errors. `filenamePolicy` produces only a safe display name; never use that name as a storage key. `extensionPolicy` is an initial screen; workers must still detect MIME, verify signatures, parse, and scan.

In real deployments, handle exceptions from `getInputStream()`, enforce total request limits at the proxy/container, check tenant quotas, prevent duplicate uploads per idempotency policy, and record metadata using appropriate transactions/outbox patterns. For direct object storage uploads via pre-signed URLs, grant `PUT` permission only for a specific quarantine object key, use short TTLs, enforce content-length/checksum constraints where supported, and never expose the object publicly before scanning.

## 16. Worker Content Inspection

A validation worker can execute independent checks:

```java
void validateAndScan(QuarantinedFile file) {
    byte[] prefix = storage.readPrefix(file.objectKey(), 8192);
    DetectedType type = typeDetector.detect(prefix, file.safeName());

    filePolicy.requireAllowed(type, file.expectedPurpose());
    parserValidator.validateWithinLimits(file.objectKey(), type);
    malwareScanner.requireClean(file.objectKey());

    storage.promoteToAvailable(
            file.tenantId(), file.fileId(), file.sha256(), type);
}
```

The pseudocode above is not a complete parser/scanner implementation. For large files, the detector/parser must stream or read from private object storage inside a sandbox. The worker must verify tenant, file ID, current status, and hash before promoting. Never accept arbitrary object keys or tenant IDs from queue messages without cross-checking a trusted job record.

Before promotion, verify that the stored file still has the same hash that was scanned. This prevents the file from being replaced between scanning and publishing (*time-of-check to time-of-use*). Use immutable object/version IDs or copy to a new object key after scanning passes.

## 17. Downloads Also Require Protection

Upload validation does not replace download authorization. Every download requires:

- Authenticating the caller and checking permissions on the file/object.
- Verifying the file belongs to the current tenant and is `AVAILABLE`.
- Not treating guessable or unguessable object IDs as proof of authorization.
- Selecting `Content-Type` from server-side verification results.
- Using `Content-Disposition: attachment` when inline display is unneeded.
- Sending `X-Content-Type-Options: nosniff`.
- Setting appropriate cache policies, typically `private, no-store` for sensitive files.
- Restricting signed URLs with narrow scopes, short TTLs, and auditing.
- Ensuring responses never include filenames/headers with CRLF or control characters.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

If inline preview is required, prefer an isolated viewer or separate origin. Never serve unsanitized HTML/SVG from an origin that holds session cookies. Filenames in `Content-Disposition` must be encoded/sanitized per HTTP standards rather than concatenated directly from client input.

## 18. Tenant Isolation and File Metadata

Files are objects with distinct ownership and lifecycles. Metadata should record tenant, owner, purpose, verified type, size, hash, scan status, server-generated storage key, and retention. Never take tenant from filenames, form fields, or client-supplied object keys.

Rules:

- Storage buckets/prefixes must be private; never enable public access by default.
- Object keys must be random and not derived from tenant names or filenames.
- Every file query must enforce tenant filtering and object authorization.
- Queue jobs, scanners, and download workers must verify tenant/file relationships.
- Cache keys must include tenant/security context; never key solely by file ID when responses depend on permissions.
- When a tenant is offboarded, process quarantined, available, exported, and backed-up files per retention policy.
- Signed URLs may be issued only after authorization and must not outlive desired revocation bounds.

A file uploaded by Alice is not automatically shared with everyone in Alice's tenant. Read access may depend on owner, project, ticket, or explicit grants.

## 19. Testing File Upload Security

Tests must verify spoofed metadata, malformed content, resource limits, storage isolation, and download behavior.

| Scenario | Expected Outcome to Verify |
|---|---|
| Valid PNG with matching extension/MIME/signature | Accepted and transitions to `AVAILABLE` after parser/scan |
| Executable renamed `.jpg`, declared `image/jpeg` | Rejected by signature/parser/policy |
| HTML declared `image/png` | Rejected; never served inline |
| Extension not on allowlist | Rejected before storing/publishing |
| Spoofed MIME header | Decision made using server-side detector/parser |
| Valid magic bytes with malformed structure | Parser validation fails; does not become `AVAILABLE` |
| Polyglot file or SVG with active content | Rejected, sanitized/CDR, or served in isolation per policy |
| File exceeding max size/request size | Rejected; no orphaned temporary/quarantine files left behind |
| Excessive multipart parts | Rejected per server/proxy limits |
| ZIP bomb / deeply nested archive | Worker stops on uncompressed size/entry/depth/time limits |
| Zip Slip `../` entry | Does not write outside staging root |
| Filename with paths, CRLF, null/control, or unusual Unicode | Does not affect storage path/headers/logs |
| Scanner timeout/unavailable | File remains `QUARANTINED`; cannot be downloaded |
| Malware scanner reports infected | File `REJECTED`/isolated; not promoted |
| File modified after scan | Hash/version mismatch blocks promotion or download |
| Tenant A user guesses Tenant B file ID | Rejected by object/tenant authorization |
| Download called on unscanned file | Rejected |
| Download of HTML/SVG/PDF | MIME, disposition, `nosniff`, and origin policy headers correct |
| Upload aborted mid-stream | Temporary files and quota are released |
| Concurrent uploads exceeding quota | Atomic reservation/quota handling; limits not exceeded |

Standard harmless EICAR test files may be used in scanner test environments if supported by tooling; never use real malware. Tests should run across reverse proxy, multipart parser, application, quarantine storage, scanner worker, and download API to verify limits end-to-end.

## 20. Logging and Monitoring

Record necessary investigative metadata without storing files or sensitive payloads in logs:

- Upload ID/file ID, tenant reference, and principal reference.
- Size, hash, declared extension, and detected MIME.
- Signature/parser/scan/CDR outcomes and policy version.
- Processing duration, scanner queue age, retries, and quarantine state.
- Rejected uploads grouped by reason code.
- Quarantine/available capacity, disk pressure, and worker saturation.
- Download authorization decisions and safe object references.

Do not log raw file bytes, secrets, full signed URLs, unsanitized filenames, or payloads with unnecessary personal data. File hashes can be sensitive in some contexts (such as identifying known files); apply appropriate access controls and retention.

Alert on unusually large uploads, spikes in MIME mismatches, prolonged scanner backlogs, near-full quarantine storage, rising parser timeouts, repeated attempts with disallowed extensions, or cross-tenant file access patterns.

## 21. Implementation Checklist

- [ ] Each endpoint enforces a business-purpose file allowlist.
- [ ] Client-supplied `Content-Type`, extension, filename, and form fields are never trusted.
- [ ] Extension, MIME detector, magic bytes, and parser checks are cross-verified by format.
- [ ] Dedicated policies exist for SVG, HTML, PDF, Office, archives, and active content.
- [ ] Filenames are display metadata only; storage keys are server-generated.
- [ ] Uploads land in private quarantine outside the web root prior to scanning/publishing.
- [ ] Request/file/part counts, timeouts, concurrency, disk, quotas, and parser resources are bounded.
- [ ] Archives enforce entry count, expansion size, compression ratio, nesting depth, and Zip Slip defenses.
- [ ] Malware scan/CDR run in isolated environments; scanner errors are never treated as clean.
- [ ] Hashes/versions are verified to prevent file modification between scan and promotion.
- [ ] Files reach `AVAILABLE` only after all policies pass.
- [ ] Downloads enforce authentication, object/tenant authorization, and file state checks.
- [ ] Downloads use verified MIME types, appropriate `Content-Disposition`, and `nosniff`.
- [ ] Clear policies exist for caching, signed URLs, buckets, and tenant offboarding.
- [ ] Tests cover MIME spoofing, malformed/polyglot files, oversized uploads, archive bombs, path traversal, and cross-tenant access.
- [ ] Monitoring excludes raw files and credentials, and alerts on scanner/quarantine/resource pressure.

## Conclusion

Extensions and `Content-Type` headers are client-declared metadata and cannot prove a file's format or safety. Upload APIs require business allowlists, signature/magic-byte verification, server-side MIME detection, resource-bounded structural parsing, and malware scanning/CDR where appropriate. Files should be stored in private quarantine under server-generated object keys and transition to `AVAILABLE` only after all checks succeed. Downloads must continue enforcing object and tenant authorization using verified MIME types and safe headers. When validation, storage, scanning, authorization, and monitoring operate as a unified pipeline, multipart files cease to be an unverified ingress vector into the system.
