# File preview

File preview is functionality that lets users view file contents directly inside an application or browser without downloading the file and opening it in a separate application. Systems typically receive files, store them, identify formats, parse or convert content, generate thumbnails or previews, and deliver the results to users. Common formats include images, PDFs, text, Office documents, SVG, video, audio, and archives.

In managing the file and resource attack surface, preview is an untrusted data processing pipeline. Files may contain active content, external resource references, complex structures, sensitive metadata, or data crafted to exploit parsers/converters. A secure file preview must protect file ingestion, server-side processing, result storage, access authorization, and browser rendering. Checking file extensions or running malware scans alone is not enough to secure the pipeline.

The goal is to inventory all file intake and preview points, identify actual formats, limit resources, isolate parsers/converters, control access to original files and preview artifacts, isolate active content, prevent unintended network access, and track file lifecycles. The inventory must link endpoints, file types, parser/versions, workers, storage, access permissions, browser policies, owners, and test evidence.

## 1. What is file preview?

File preview is a way of generating or distributing a viewable representation of a file. A preview may be the original file displayed by the browser, an image thumbnail, PDF pages, rasterized document images, extracted text snippets, or a conversion to another format.

A typical preview flow:

1. A user or integrated system submits a file.
2. The API checks permissions, size, and upload limits.
3. The system stores the original file in appropriate storage.
4. An identifier determines the actual format and content type.
5. A worker analyzes, scans, extracts metadata, or converts the file.
6. The system generates thumbnails or preview artifacts.
7. Artifacts are stored and linked to the original file, owner, tenant, and policy.
8. A user requests a preview; the server checks permissions and returns content with appropriate headers and origin.

Not every preview requires conversion. A JPEG image can be served directly if verified and allowed by policy; PDFs can be displayed by a browser viewer; Office documents may need conversion to PDF or images. Each approach carries different risks and must be documented separately.

## 2. Where does file preview sit in the attack surface?

Previews can be triggered from many interfaces and services:

| Point | Examples | Risks to Consider |
|---|---|---|
| Upload endpoint | Avatars, contracts, invoices, support docs | Spoofed formats, large payloads, unauthorized uploads |
| Preview endpoint | Viewing PDFs, images, documents | Browser handling of active content, missing authorization |
| Thumbnail worker | Generating small preview images | Parser vulnerabilities, decompression/resource exhaustion |
| Document converter | Office-to-PDF, HTML-to-PDF | Macro/content handling, SSRF, command execution |
| OCR/text extractor | Extracting text and metadata | Parser bugs, sensitive data, resource overload |
| Archive viewer | Viewing ZIP listings or inner contents | Path traversal, archive bombs, nested archives |
| Video/audio preview | Generating posters, waveforms, transcoding | Codec/parser vulnerabilities, CPU/GPU exhaustion |
| Browser-side viewer | PDF.js or custom viewers | DOM XSS, script/content isolation, worker integrity |
| Share links | Links to view files for others | Token leakage, overly broad sharing rights, caching |
| Admin/support console | Staff viewing user-submitted files | Stored active content in privileged contexts |
| Import pipeline | Attachments ingested into workflows | Unprotected workers or downstream services |

A single file may pass through multiple preview engines. For example, a user uploads a DOCX; a worker extracts the ZIP; a parser reads XML; a converter creates a PDF; a thumbnail service rasterizes pages; and a browser viewer displays the PDF. Each step has its own dependencies, permissions, and limits.

## 3. Threat model and trust boundaries

Files submitted by users or partners must be treated as untrusted, even with valid extensions, authenticated accounts, or prior database storage. Files may be produced by outdated software, modified, contain embedded data, or intentionally target parsers.

Key boundaries:

- **Client to upload service:** the client controls bytes, filenames, declared MIME types, and metadata.
- **Upload service to storage:** must prevent overwrites, path manipulation, and cross-tenant access.
- **Storage to worker:** workers receive untrusted data and require least privilege and isolation.
- **Parser to filesystem/network:** parsers may read or write resources if process privileges permit.
- **Converter to downstream services:** content may generate requests, invoke helpers, or trigger other processing.
- **Preview service to browser:** browsers may interpret HTML, SVG, PDF, media, or script-capable content.
- **Preview cache/CDN to users:** caches may leak files if keys or policies fail to distinguish users/tenants.

```mermaid
flowchart TD
    U[User / Partner] --> A[Upload API]
    A --> V[AuthZ, size and type checks]
    V --> O[(Quarantine / Original Storage)]
    O --> Q[Queue]
    Q --> W[Isolated Preview Worker]
    W --> P[Parser / Converter / Scanner]
    P --> R[(Preview Artifact Storage)]
    R --> S[Preview API]
    S --> Z[Object-level authorization]
    Z --> B[Browser / Isolated Viewer]
    P -.-> N[Restricted network and filesystem]
```

Do not run parsers or converters inside broadly privileged web processes just because previews need fast responses. Use queues and dedicated workers to constrain CPU, memory, filesystem, network, and processing time.

## 4. File format identification

Do not rely solely on client-supplied extensions, filenames, or MIME types. These values can be spoofed or mismatch actual content.

Combine:

- User-supplied extensions for display support, not as trusted proof.
- Request-declared MIME types as an initial signal.
- File signatures/magic bytes to identify common formats.
- Appropriate parsers/decoders to verify structure and readability.
- Application policy specifying which formats are allowed for preview.

File signatures are not absolute proof either. A file can be a polyglot containing multiple valid formats or have complex structures causing tools to identify it differently. Formats like TXT lack distinctive magic bytes; SVG and XML may start with various encodings; Office files are typically ZIP containers holding multiple component files.

Rules to apply:

- Use a format allowlist tailored to functional requirements.
- Reject or quarantine unidentified formats.
- Compare extension, MIME, and actual content; log mismatches.
- Never rename a file to turn a dangerous format into a safe one.
- Select parsers based on verified format, not filename alone.
- Limit retries across different parsers to avoid parser confusion.
- Clearly define handling for polyglots, archives, and formats with embedded content.

## 5. Filenames, paths, and storage

Client-supplied filenames are untrusted data. Names may contain control characters, path separators, collisions, confusing Unicode, or excessive lengths.

Storage principles:

- Generate random server-side object keys or storage IDs; never use filenames as physical paths.
- Store original names separately as normalized metadata and encode on display.
- Never concatenate filenames directly into filesystem paths.
- Normalize Unicode and handle control characters per policy.
- Prevent uploads from overwriting other users' files or existing objects.
- Separate original, quarantine, working directory, and preview artifact storage.
- Apply least-privilege filesystem permissions; working directories must not execute uploaded content.
- Establish retention and clean up temporary files across their lifecycle.
- Encrypt storage where needed and enforce tenant/object access control.

Do not expose physical paths or internal bucket keys in responses. APIs should use opaque file IDs and verify permissions on every request.

## 6. Upload limits and resource controls

Upload size limits are only the first layer, as previews can consume far more resources than the original file. Extremely high-resolution images, thousand-page PDFs, long videos, or high-ratio compressed archives can create heavy loads.

Limits to define:

- Maximum request and original file size.
- Number of files per request or batch.
- Decompressed size and total archive entry count.
- Number of pages, frames, layers, tracks, or embedded objects.
- Image width, height, and total pixel count.
- Video/audio duration, bitrate, and resolution.
- Time limits for parsing, conversion, OCR, and scanning.
- CPU, memory, disk, file descriptors, and process count.
- Concurrent task count per user, tenant, and worker pool.
- Preview artifact size and total storage capacity.

Enforce limits at the API, storage, queue, and worker layers. A worker needs timeouts, memory limits, disk quotas, and concurrency caps; do not rely solely on HTTP request timeouts. When limits are exceeded, abort safely, clean up temporary files, and record the reason.

## 7. Active content in HTML and SVG

HTML and SVG can contain active content or resource references. If a browser opens an uploaded file on the same origin as the application, the content may interact with cookies, storage, or origin-scoped permissions depending on configuration.

### HTML preview

Do not serve untrusted HTML as a same-origin application page. Uploaded HTML pages can contain scripts, forms, iframes, links, resource references, or UI-spoofing content. If preview is needed, use a dedicated isolated environment without sending application cookies, and apply strict sandboxing and CSP. If interactivity is unnecessary, converting to images/PDF is safer, or serve as an attachment.

### SVG preview

SVG is XML and can contain scripts, event handlers, external references, embedded content, and other features depending on how the browser renders it. Disabling XXE in server parsers does not make SVGs safe when rendered by a browser.

Measures:

- Treat SVG as active content, not as ordinary raster images.
- If only visual imagery is needed, rasterize in an isolated worker and serve the raster version.
- If SVG must be preserved, use a dedicated sanitizer with an element/attribute allowlist and strip scripts, event handlers, foreign content, and unnecessary external references.
- Never inline untrusted SVGs directly into the application DOM.
- Serve from an isolated origin without application cookies.
- Limit size, node count, depth, and processing time.

### Browser isolation

A sandboxed iframe can reduce embedded content privileges. Enable only truly necessary permissions; avoid combining flags that allow untrusted content to run scripts while remaining same-origin with the application. Exact configurations should rely on browser support and preview functionality.

Example sandboxed preview frame:

```html
<iframe
  title="File preview"
  src="https://preview-isolated.example.test/view/opaque-id"
  sandbox
  referrerpolicy="no-referrer">
</iframe>
```

This illustrates the isolation principle. If the preview requires JavaScript, separately evaluate the required permissions, use a separate origin, and do not share credentials with the main application.

## 8. Content-Type, Content-Disposition, and browser handling

Preview endpoints must return headers matching the verified format. Never copy client-declared MIME types into responses without validation.

Headers to consider:

| Header | Role | Notes |
|---|---|---|
| `Content-Type` | Informs the browser of content type | Select from server-side identification results |
| `Content-Disposition` | Chooses `inline` or `attachment` and download name | Use `inline` only for approved file types |
| `X-Content-Type-Options` | Prevents certain MIME sniffing behaviors | Use `nosniff` for appropriate responses |
| `Content-Security-Policy` | Restricts document capabilities | Configure per preview type and origin |
| `Cache-Control` | Controls caching | Avoid public caching of private content |
| `Referrer-Policy` | Limits referrer transmission | Prevent leaking URLs containing tokens or IDs |
| `Cross-Origin-Resource-Policy` | Limits how resources are loaded cross-origin | Select policy matching viewer and architecture |

```http
Content-Type: application/pdf
Content-Disposition: inline; filename="preview.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
Referrer-Policy: no-referrer
```

Example headers must be tuned to file type, viewer, and caching requirements. Do not apply a single fixed header set to every format. For active or untrusted content, consider `attachment` or an isolated origin instead of `inline` on the main application.

## 9. PDF preview

PDFs are often viewed as static documents, yet they can contain links, forms, embedded files, metadata, object streams, and active features depending on version, reader, and policy. PDF parsers are also complex format handlers prone to vulnerabilities.

Review:

- Is the PDF served directly or converted to images/normalized PDF?
- Which version of the browser viewer or server-side converter is used?
- Are JavaScript, launch actions, embedded files, external links, or forms handled?
- Are external resources fetched during rendering?
- Are page count, size, object count, time, and memory bounded?
- Could metadata contain creator names, paths, emails, or internal info?
- Could previews expose hidden content, layers, comments, or attachments?
- Are links inside PDFs opened per policy with appropriate warnings?

For view-only use cases, rasterizing pages or creating a sanitized PDF in an isolated environment can reduce some risks, though it may drop accessibility, text search, forms, or business features. Balance product requirements with the threat model and keep original files in controlled storage.

## 10. Office documents and ZIP/XML-based formats

DOCX, XLSX, and PPTX are typically ZIP containers holding multiple XML components, media, relationships, and metadata. Converters may extract and parse numerous sub-files before producing a preview.

Risks to evaluate:

- Archive entry paths and filenames causing path traversal during extraction.
- Archive bombs expanding to enormous sizes.
- Documents containing macros or embedded objects depending on format.
- External relationships referencing external resources.
- Inner XML, image, font, and media parsers having individual vulnerabilities.
- Converters fetching resources or invoking helpers with broad privileges.
- Hidden content, comments, tracked changes, or metadata appearing in previews.

Never execute macros to generate previews. Disable or strip active content per policy; block unintended network access from converters; limit archive entries, total decompressed size, and nested archives. Use maintained converters running in sandboxes and delete working directories upon completion.

## 11. Images, metadata, and media formats

Images are not always harmless. Image parsers process headers, color profiles, metadata, frames, thumbnails, and compression structures. Files can trigger parser bugs, consume excessive memory, or hold sensitive metadata.

Review:

- Decoder/library and version used.
- Pixel, width, height, frame, and layer limits.
- Whether EXIF/XMP/IPTC metadata is retained or stripped.
- Whether animated images or multi-frame formats are handled per policy.
- Whether files are decoded and re-encoded or served verbatim.
- Whether thumbnails are generated in isolated workers.
- Controls on color profiles, embedded thumbnails, and anomalous data.

Metadata can reveal GPS coordinates, devices, author names, or internal software. Unless required by the product, strip metadata from previews and shared copies. Re-encoding images can remove some extraneous content, but does not replace keeping decoders updated and enforcing resource limits.

Video/audio must limit duration, codecs, resolution, bitrate, stream count, and transcoding time. Media converters often use many native libraries; run them in dedicated workers with least privilege.

## 12. Archive preview and safe extraction

Archive viewers allow listing or viewing contents inside ZIP, TAR, and similar formats. Risks lie not only in the original file but also in entry names, paths, symlinks, nested archives, and total decompressed size.

Controls:

- Normalize entry paths and reject absolute paths, traversal segments, or paths escaping the destination directory.
- Do not follow symlinks outside the working directory.
- Limit entry count, directory depth, individual entry size, and total decompressed size.
- Limit compression ratio, extraction time, and nested archive depth.
- Do not overwrite existing files or files from other jobs.
- Use a dedicated temporary directory per job with least privilege.
- Do not execute extracted files.
- Delete temporary contents even when jobs fail or are canceled.
- Validate child file contents per policy before allowing preview.

Do not check only for traversal strings; handle path normalization, varying separators, encodings, and platform-specific symlinks. If only listing entries is needed, read archive metadata without extracting full contents.

## 13. Remote URL preview and SSRF

Some products let users enter a URL to generate previews of remote web pages, images, or documents. This forms a distinct attack surface because the server makes requests to user-chosen addresses.

Risks:

- Accessing loopback addresses, private networks, or administrative services.
- Accessing cloud metadata endpoints if network policies permit.
- DNS rebinding or redirects to disallowed addresses.
- Downloading oversized files, slow responses, or infinite streams.
- Sending system credentials or internal cookies to external hosts.
- Abuse as a proxy or traffic generator toward other services.

If URL preview exists:

- Allow only required schemes, typically HTTPS; reject unsupported schemes.
- Resolve DNS and validate all IP addresses before connecting.
- Block loopback, private, link-local, multicast, and special-purpose ranges per policy.
- Re-verify destinations after redirects; limit redirect counts and block redirects into prohibited zones.
- Defend against DNS rebinding by pinning verified DNS results to the actual connection.
- Never send cookies, `Authorization` headers, or internal credentials.
- Limit timeouts, response sizes, content types, and request counts.
- Run fetchers in a separate network zone with an egress allowlist.
- Never run parsers/converters that can fetch URLs autonomously inside broadly privileged environments.

Application-layer URL validation does not replace network egress policies. If arbitrary URL fetching is not genuinely needed, use an approved host list or disable the feature.

## 14. Running parsers and converters in a sandbox

Parsers, decoders, OCR, and converters are typically complex dependencies that may contain memory safety or format-handling bugs. Running them in the main web process increases the blast radius of a flaw.

Secure worker design:

- Run under an unprivileged user without admin rights.
- Do not mount source code, secret stores, or unnecessary sensitive data directories.
- Grant read access only to input files and write access only to a dedicated output directory.
- Use ephemeral filesystems, read-only root filesystems where feasible, and disk quotas.
- Restrict network egress; disallow Internet access by default.
- Limit CPU, memory, processes, file descriptors, and execution time.
- Separate workers by file type or parser risk profile.
- Use containers/VMs or sandboxes aligned with the threat model; keep runtimes and kernels updated.
- Communicate with workers via messages with strict schemas and size limits.
- Never allow converters to accept arbitrary user-supplied commands or paths.
- Clean up temporary resources and terminate child processes upon job timeout.

Sandboxing reduces impact if a parser is exploited, but does not make the parser safe. Combine updated dependencies, parser hardening, output verification, and worker behavior monitoring.

## 15. Malware scanning and Content Disarm and Reconstruction

Malware scanners help detect known malicious files or suspicious patterns. Content Disarm and Reconstruction (CDR) builds a new document retaining permitted content while removing active or unnecessary elements.

Key points to understand:

- Scanners do not catch every variant or parser vulnerability.
- A `clean` verdict does not prove a file is completely safe.
- Scanners are themselves parsers and must be updated, resource-limited, and isolated.
- CDR may strip macros, forms, signatures, comments, or business features.
- Originals and processed copies must be clearly distinguished.
- Users should know whether a preview comes from the original or a sanitized version.
- Scan results, engine versions, timestamps, and policies must be recorded.
- Suspected files should remain in quarantine until policy permits progression.

Never automatically move files from quarantine to public storage simply because a scanner returns `clean`. Decisions must combine format, source, policy, parser outcomes, and access permissions.

## 16. Authorization for original files and preview artifacts

Preview artifacts can hold the same sensitive data as the original file. Never treat thumbnails or converted files as public data just because they are not the original.

Controls:

- Check permissions on every file download and every preview view.
- Check permissions by object, owner, tenant, project, or business record.
- Do not rely on hard-to-guess IDs as authorization.
- Enforce identical or explicitly defined policies across originals, thumbnails, extracted text, and converted documents.
- Check permissions when creating share links and when links are used.
- Share tokens need scope, expiration, revocation capability, and must not leak in logs/referrers.
- Define admin/support permissions and audit access to sensitive files.
- Ensure thumbnail endpoints or static buckets cannot bypass preview API permissions.

If files are shared with partners, define expiration, scope, download/preview rights, link-forwarding implications, and revocation procedures. Signed URLs are merely time-bound capability mechanisms; restrict object, method, and TTL appropriately.

## 17. Caching, CDNs, and tenant separation

Preview artifacts may be cached to reduce conversion costs. If cache keys or permissions are misdesigned, one user could view another tenant's files.

Review:

- Are cache keys bound to file ID and artifact version?
- Does the cache distinguish tenants or access rights for private content?
- Can expired signed URLs be cached or reused past their TTL?
- Does the CDN cache responses containing cookies or sensitive data?
- Can thumbnail URLs be accessed directly without authorization?
- When a file is revoked or deleted, are preview caches invalidated?
- Can a new preview be confused with an old artifact after file modification?
- Do caches store error responses or partial content?

For private data, choose `private` or `no-store` as required. If distributed caching is needed, use tokenized mechanisms or clearly scoped edge authorization with purge workflows on permission changes. Never publicly cache private files simply because URLs contain random IDs.

## 18. Preview endpoints and response policies

Preview APIs should separate responsibilities between requesting preview generation and reading ready artifacts. This prevents concurrent browser requests from triggering expensive parsers.

One model:

- `POST /files` receives the file, checks permissions, and creates a file record.
- `POST /files/{id}/preview-jobs` requests preview generation if policy permits.
- `GET /files/{id}/preview-status` returns processing status.
- `GET /files/{id}/preview` returns the artifact after checking permissions.
- `DELETE /files/{id}` or a retention workflow deletes files and artifacts per policy.

Responses should:

- Choose `Content-Type` from the verified artifact format.
- Choose `inline` or `attachment` based on content type and trust level.
- Set `X-Content-Type-Options: nosniff` where appropriate.
- Apply CSP or sandboxing for document previews.
- Apply cache policies appropriate to privacy level.
- Avoid exposing filesystem paths, bucket keys, worker errors, or sensitive metadata.
- Use normalized filenames and safe header encoding.
- Limit range requests/response counts if files or viewers require range support.

Do not let preview endpoints accept arbitrary file paths or arbitrary converter options from clients. APIs should only accept opaque file IDs and allowlisted preview options.

## 19. Storage, temporary files, and cleanup

Preview pipelines often create multiple copies: original, extracted content, normalized files, thumbnails, OCR output, and caches. Each copy increases data leakage exposure.

Principles:

- Separate buckets/containers by environment and trust level.
- Quarantine new files before processing or sharing per policy.
- Use object keys independent of user filenames.
- Protect storage with least-privilege IAM policies and appropriate encryption.
- Give each job a separate temporary directory; never share predictable paths.
- Clean up temporary files on success, failure, timeout, or cancellation.
- Apply lifecycle rules to originals, previews, and extracted data.
- When deleting or revoking a file, handle thumbnails, OCR text, caches, replicas, and share links.
- Never log file contents into logs, crash dumps, or uncontrolled telemetry.
- Monitor storage usage and detect orphaned files.

If originals must be retained for legal or business requirements, distinguish retention periods for originals versus preview artifacts. Previews may need shorter lifetimes or mandatory deletion alongside the original.

## 20. Logging, auditing, and monitoring

Logs must show who uploaded, who viewed previews, which worker processed them, and the results without storing file contents or secrets.

Events to log:

- Upload accepted/rejected, file ID, owner/tenant, and detected type.
- Mismatches between extension, MIME, and file signature.
- Scan started/completed/quarantined and engine/version.
- Preview job created, started, completed, failed, or timed out.
- Parser/converter name/version and resource usage.
- Preview accessed, denied, downloaded, shared, or revoked.
- Blocked URL fetches, rejected redirects, or egress policy violations.
- File/artifact deleted, expired, or cleanup failed.
- Policy, allowlist, and worker configuration changes.

Never log raw file bytes, tokens, full signed URLs, document contents, or unnecessary personal data. Use file IDs, job IDs, correlation IDs, and sanitized metadata.

Anomaly signals:

- Sudden spikes in file type mismatch rates.
- A user or tenant spawning excessive preview jobs.
- Frequent worker timeouts, crashes, or high memory consumption.
- Parsers initiating unexpected outbound connections.
- Frequent denied preview requests or file ID enumeration.
- Artifacts accessed from mismatched tenants.
- Cache hits for revoked content.
- Growing quarantine backlogs or cleanup failures.

Correlate upload, worker, storage, preview API, and network telemetry to trace file paths.

## 21. Designing a file preview inventory

The inventory should describe each pipeline by format and processing component. A single endpoint may support multiple file types using different parsers; document sufficient detail to know which type is processed under which policy.

| Field Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | Preview flow ID, application ID, endpoint ID | Link to assets and entry points |
| Source | User, partner, internal service, URL fetch | Determine trust level |
| File policy | Allowed types, max size, detection method | Control inputs |
| Parser | Library, version, decoder, scanner | Identify dependencies |
| Conversion | Tool, version, options, output format | Track pipeline |
| Isolation | Worker identity, sandbox, filesystem, egress | Limit blast radius |
| Resource limits | CPU, memory, disk, timeout, pages/pixels | Prevent resource exhaustion |
| Storage | Original, quarantine, temp, artifact locations | Manage data |
| Browser policy | `Content-Type`, disposition, CSP, origin, sandbox | Protect viewers |
| Authorization | Owner, tenant, share policy, artifact access | Prevent cross-tenant access |
| Cache | Cache key, TTL, invalidation | Prevent data leakage |
| Ownership | Business, application, platform owner | Assign accountability |
| Evidence | Test date, config source, `observed_at` | Traceability and freshness |
| Lifecycle | `active`, `deprecated`, `retired`, `exception` | Manage changes |

Example record:

```yaml
preview_flow_id: customer-document-preview
application: customer-portal
entry_point:
  upload: /api/v1/files
  preview: /api/v1/files/{fileId}/preview
allowed_types:
  - application/pdf
  - image/jpeg
  - image/png
detection:
  server_side_signature_check: true
  parser_validation: required
processing:
  worker: isolated-document-worker
  sandbox: enabled
  network_egress: denied
  filesystem_access: per_job_temp_only
limits:
  max_file_bytes: 20971520
  max_processing_seconds: 30
  max_pages: 100
storage:
  original: quarantine_then_private_object_store
  preview: private_artifact_store
browser:
  inline_types: [application/pdf, image/jpeg, image/png]
  nosniff: true
  cache_policy: private
authorization:
  object_and_tenant_check: required
owner: customer-platform
lifecycle_status: active
```

Values are illustrative and must be adapted to product requirements. Do not store file bytes, signed URLs, credentials, or personal data in the inventory.

## 22. Scoped file preview testing

Testing must be bounded by application, endpoint, format, parser, worker, and environment. Use fixtures prepared for testing; never use real customer documents or files that could impact out-of-scope systems.

The plan should document:

- In-scope applications, tenants, upload/preview endpoints, and workers.
- Permitted and excluded formats.
- Test accounts, roles, and fixture files.
- Limits on size, file count, duration, and concurrency.
- Parser/converter versions and sandbox configurations.
- In-scope storage, caches, CDNs, and browser origins.
- Out-of-scope egress, filesystems, and assets.
- Points of contact, stop conditions, and test data cleanup.

Verification steps:

1. Test upload authorization, size limits, and file type detection.
2. Compare extension, declared MIME, and actual signature using safe fixtures.
3. Verify unsupported formats are rejected or quarantined.
4. Verify parsers/converters run in workers with proper permissions and limits.
5. Use archive fixtures to test path normalization and extraction limits.
6. Verify SVG/HTML active content is not served same-origin with the application.
7. Test PDF/Office/media previews against policy and parser versions.
8. Verify workers have no unintended egress or filesystem access.
9. Check permissions on original files, thumbnails, extracted text, and preview artifacts.
10. Verify headers, CSP, disposition, cache, and referrer policies.
11. Verify revocation/deletion removes access to all artifacts.
12. Cross-check logs and cleanup after job success, failure, and timeout.

Do not use real archive bombs, exploit files, malicious macros, or real SSRF targets outside approved labs. For URL fetch testing, use canary hosts and simulated networks controlled by the test team. If a worker crashes or makes unexpected outbound requests, stop testing and escalate to the owner.

## 23. Remediation and response when risks are detected

When a file preview is found capable of executing content, accessing unintended resources, or leaking files, scope the issue from upload through browser rendering.

Response steps:

1. Identify file ID, owner/tenant, endpoint, parser/converter, and processing time.
2. Quarantine the file or disable previews for the affected format per procedure.
3. Preserve necessary metadata and logs; do not copy sensitive payloads to uncontrolled locations.
4. Determine which filesystems, networks, secrets, or services the worker could access.
5. Inspect for abnormal outbound connections, processes, file access, storage, and preview access.
6. Revoke share links or artifacts if unauthorized access is possible.
7. Update the parser/converter or apply restrictive configurations; deploy sandboxing and resource limits.
8. Handle preview artifacts and caches generated from affected files.
9. Assess what data could have been read, exfiltrated, or exposed via browsers.
10. Retest and update inventory, owners, exceptions, and evidence.

If a parser is shared across multiple applications, identify every potentially affected flow. Never patch only one endpoint while a shared worker or converter retains weak configurations.

## 24. Integrating controls into SDLC and operations

File preview relies on many native libraries, codecs, parsers, and converters. Secure management must encompass dependencies, worker configurations, and deployment pipelines.

Measures:

- Maintain an inventory of parsers, image libraries, PDF renderers, Office converters, OCR tools, and media codecs.
- Monitor advisories, patches, and support lifecycles for dependencies.
- Use format allowlists by function rather than enabling all formats by default.
- Review changes to file types, preview modes, converter options, and worker permissions.
- Keep size/depth/time limits in version-controlled configuration.
- Validate sandbox, egress, and filesystem policies in deployment pipelines.
- Maintain regression fixtures for signature mismatches, archives, SVGs, PDFs, and Office files.
- Separate preview workers from request-serving processes.
- Control CMS/share link permissions and object-level authorization.
- Include cache invalidation and artifact cleanup in lifecycle workflows.
- Record parser/converter versions alongside deployed build or image versions.

Do not rely solely on dependency scanners; a library may have no known CVE yet still be configured dangerously or run with overly broad privileges. Combine version tracking, configuration management, runtime isolation, and testing.

## 25. Risk prioritization and management metrics

Prioritize based on file source, parser ability to access resources, browser-interpretable content types, worker privileges, and file sensitivity.

| Factor | Assessment Question |
|---|---|
| Source trust | Do files come from public users, partners, or internal systems? |
| Format | Is there active content, archives, macros, embedded objects, or complex parsers? |
| Parser exposure | Do parsers/converters have vulnerabilities, outdated versions, or weak configs? |
| Worker privilege | What filesystem, network, secret, or cloud permissions does the worker hold? |
| Resource limits | Are file, page, pixel, archive expansion, time, and concurrency limits enforced? |
| Browser context | Is content opened same-origin or with script permissions? |
| Authorization | Do originals and all artifacts enforce object/tenant checks? |
| Storage/cache | Can artifacts, caches, and share links persist after revocation/deletion? |
| Data sensitivity | Do files contain personal, financial, or confidential information? |
| Confidence | Have parser behavior and network/filesystem access been runtime-verified? |

High-priority scenarios typically include:

- Untrusted HTML/SVG served same-origin with the application.
- Parsers/converters processing public files with broad filesystem or network privileges.
- URL previews allowing access to internal addresses or unrestricted redirects.
- Unbounded archive extraction lacking path, entry, or decompressed size limits.
- Preview artifacts accessible without checking permissions on the original file.
- Outdated or unisolated PDF/Office converters.
- Revoked files remaining accessible via thumbnails or CDN caches.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of preview flows with inventoried parser/version | Measures inventory coverage |
| Percentage of workers running in baseline-compliant sandboxes | Measures isolation level |
| Count of permitted formats lacking clear policies | Identifies control gaps |
| Rate of file type mismatches quarantined | Measures input control effectiveness |
| Count of worker outbound requests outside allowlist | Detects SSRF or misconfiguration |
| Percentage of artifacts enforcing object/tenant authorization | Measures access control |
| Percentage of revoked/deleted files purged from caches | Measures lifecycle quality |
| Count of job timeouts/crashes and resource-limit violations | Tracks stability and abuse |
| Time to remediate critical parser findings | Measures remediation effectiveness |

Each metric needs a defined scope, denominator, data source, and cadence. Do not measure security solely by the percentage of files marked `clean` by antivirus; evaluate the entire pipeline and how browsers consume artifacts.

## 26. Practical example: partner document preview

A portal lets partners upload DOCX and PDF files to transaction records. The system generates PDF previews and thumbnails for staff to view in a dashboard. Upon review, the team discovers the upload API checks only file extensions, the converter runs in a container with outbound network access, and thumbnail URLs are directly accessible without tenant checks.

| Observation | Risk | Remediation Approach |
|---|---|---|
| Checking extensions only | Spoofed formats can reach unsuitable parsers | Combine MIME, signature, and parser validation |
| Converter with broad egress | Documents can trigger unintended network access | Block egress; use allowlist only if truly needed |
| Workers sharing temp directories | Jobs can read/write another job's data | Dedicated directories, dedicated identities, and cleanup |
| Thumbnail URLs skipping tenant checks | Data leakage via artifacts | Object/tenant authorization on every read |
| No page limits | Large files cause resource exhaustion | Limit page count, time, memory, and concurrency |

The team moves new files into quarantine, performs format identification server-side, uses dedicated workers with blocked egress, enforces resource limits, and stores artifacts in private storage. The preview API checks permissions on the original file and tenant before returning thumbnails or PDFs. They test using synthetic fixtures, verify caches purge upon revocation, and update the inventory with parsers, converters, storage, owners, and policies.

This example shows that preview artifacts carry the same sensitivity as source documents. Securing uploads while leaving thumbnails public or converters with broad network privileges still leaves significant attack paths.

## 27. Common mistakes

- **Trusting client-supplied extensions or MIME types:** ignores actual format and disguised files.
- **Assuming magic bytes are sufficient:** misses polyglots and complex parser structures.
- **Running converters in web processes:** increases blast radius if a parser fails or is exploited.
- **Allowing workers default Internet access:** creates SSRF paths and unintended resource fetching.
- **Serving HTML/SVG same-origin:** brings untrusted active content into the application's trust zone.
- **Relying solely on antivirus scanning:** misses parser vulnerabilities, misconfigurations, and unknown threats.
- **Limiting upload size only:** ignores archive expansion, pixel counts, pages, and CPU.
- **Extracting directly into shared directories:** introduces path traversal and file overwrite risks.
- **Skipping permission checks on thumbnails:** leaks data through artifacts or CDNs.
- **Using public caches for private files:** causes cross-user/tenant leaks.
- **Failing to clean up temporary files:** accumulates sensitive data and consumes disk space.
- **Failing to delete previews on file revocation:** artifacts remain accessible after permissions change.
- **Believing PDFs or Office files are purely static documents:** ignores active features, embedded objects, and parser risks.

## 28. File preview management checklist

- [ ] Upload, preview, thumbnail, converter, OCR, archive, and media pipelines inventoried.
- [ ] File types verified server-side using multiple signals; client extension/MIME not trusted blindly.
- [ ] Permitted formats strictly allowlisted per requirement.
- [ ] New files isolated before processing or sharing per policy.
- [ ] Parsers/converters and versions inventoried, updated, and tracked for advisories.
- [ ] Workers run as unprivileged users with isolated filesystems and restricted network egress.
- [ ] Limits enforced on file size, pages, pixels, archive expansion, time, memory, and concurrency.
- [ ] Active HTML/SVG content not served same-origin with the application unless isolated.
- [ ] PDF/Office/media processed per policy without executing unintended macros or active content.
- [ ] Archive extraction defends against path traversal, symlink escape, and archive bombs.
- [ ] Remote URL previews enforce DNS/IP validation, redirect controls, timeouts, and egress policies.
- [ ] Originals, thumbnails, extracted text, and converted artifacts enforce object/tenant authorization.
- [ ] Appropriate `Content-Type`, `Content-Disposition`, `nosniff`, CSP, and cache policies applied.
- [ ] Share links have scope, TTL, revocation, and do not leak via logs/referrers.
- [ ] Storage, temporary files, caches, and artifacts have clear lifecycle/cleanup.
- [ ] Malware scanning/CDR treated as supplementary layers, not absolute proof of safety.
- [ ] Logs store only necessary metadata, never raw files or secrets.
- [ ] Testing includes scope, fixtures, resource limits, and stop conditions.
- [ ] Dependencies, worker configs, and file type policies reviewed in the SDLC.
- [ ] Deleting/revoking files simultaneously handles previews, caches, replicas, and share links.
- [ ] Inventory tracks owners, evidence, review dates, and lifecycle status.

File preview is a pipeline turning untrusted data into content interpretable by parsers, converters, and browsers. When formats are verified, workers are isolated, resources are bounded, artifacts enforce independent authorization, and active content is isolated from the application origin, organizations can deliver preview experiences while controlling risks across the entire file and resource surface.
