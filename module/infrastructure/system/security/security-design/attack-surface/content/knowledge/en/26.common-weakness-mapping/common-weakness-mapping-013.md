# Unrestricted file upload

## Learning objectives

After this lesson, you can:

- Explain unrestricted file upload and identify conditions that turn upload features into dangerous entry points.
- Build threat models for uploads via APIs, browsers, direct-to-object-storage, and integrations.
- Design file-type allowlists based on business needs, extensions, MIME types, magic bytes, and appropriate parsers.
- Control client-supplied filenames, paths, object keys, archive entries, and metadata.
- Bound file sizes, counts, compression ratios, nesting depths, and processing duration.
- Apply quarantine, malware scanning, content disarm and reconstruction (CDR), and parser isolation.
- Protect tenant ownership, upload authorization, download authorization, and signed URLs.
- Manage upload/processing states to prevent race conditions and file usage before checks complete.
- Secure file storage, serving, and sharing against public exposure, content sniffing, and active content.
- Test, monitor, and respond when malicious or invalid files enter the system.

## 1. What is unrestricted file upload?

**Unrestricted file upload** is a weakness occurring when a system lets users or external systems upload files without adequately controlling content types, sizes, structures, storage methods, access rights, or processing workflows. Files may be documents, images, archives, media, spreadsheets, executables, source code, or application-specific formats.

Uploading is often a legitimate feature, yet files are complex external-controlled data. A file can contain malformed structures, active content, macros, scripts, nested archives, malicious metadata, or inputs causing parsers to consume excessive resources. If files are stored in a web root, served directly, or processed by overly privileged services, an upload flaw can become a path to code execution, path traversal, cross-tenant disclosure, or denial of service.

Unrestricted file upload is an important topic in **common weakness mapping** because it combines multiple weakness groups: input validation, authorization, storage configuration, parser security, resource management, and content delivery.

### 1.1. Unsafe uploads go beyond allowing executables

Images, PDFs, office documents, archives, or SVGs can also contain complex structures and active content. A file with a valid extension can still be processed unsafely by a parser. Conversely, a valid MIME type does not guarantee business appropriateness.

### 1.2. Distinguishing upload and file serving

Upload controls incoming data. File serving controls who can read it, how browsers interpret content, and where files are served from. A system may validate uploads well yet still expose files due to public object storage or download endpoints lacking authorization.

### 1.3. Protection goals

- Accept only files required for business purposes.
- Never allow unverified files to be used or served.
- Limit resources a file can consume.
- Isolate parsers and converters.
- Preserve tenant ownership and access policies.
- Protect storage, metadata, and temporary copies.
- Trace uploaders, file hashes, scan results, and consumers.
- Maintain quarantine, revocation, deletion, and incident response processes.

## 2. Threat model for file uploads

Before picking controls, understand who can upload, where files are processed, and what impacts can occur.

### 2.1. Actors and file sources

- Anonymous visitors or logged-in users.
- Tenant members, tenant operators, or administrators.
- Partners, vendors, or external integrations.
- Service accounts, batch imports, and scheduled jobs.
- Devices, agents, or edge gateways.
- Support operators or internal workflows.

Do not assume files from authenticated users are safe. Valid accounts can be compromised or users can upload malformed files.

### 2.2. Related assets and components

- Upload endpoints and API gateways.
- Authentication/authorization services.
- Temporary storage, object storage, and filesystems.
- Metadata databases and file registries.
- Malware scanners, CDR, and parsers.
- Thumbnail, preview, OCR, indexing, and transcoding workers.
- Queues, event buses, and job schedulers.
- Download endpoints, CDNs, and public links.
- Backups, caches, quarantine, and archives.

### 2.3. Threat modeling questions

- Who is allowed to upload which file types for which tenant/resource?
- Where are files stored prior to scanning?
- Can files be accessed before scanning finishes?
- How are extensions, MIME types, and magic bytes verified?
- Under what identity and privileges do parsers run?
- Can files trigger archive expansion or parser exhaustion?
- Can filenames or archive paths impact the filesystem?
- Are files served inline inside browsers?
- Can download links be shared or accessed across tenants?
- Who can change a file's state from quarantine to approved?
- If the scanner errors or times out, is the file permitted for use?

### 2.4. Attack surface across the lifecycle

~~~text
Client / Partner
       |
       v
Upload API + authorization
       |
       v
Temporary quarantine storage
       |
       v
Type / size / structure validation
       |
       v
Malware scan / CDR / isolated parser
       |
       v
Approved object storage
       |
       v
Authorized download / preview
~~~

Every step requires an owner, identity, state transitions, auditing, and failure behavior.

## 3. Inventorying the upload surface

The inventory must cover every file ingress path, not only a browser upload form.

### 3.1. Ingress types

- HTTP multipart uploads.
- APIs accepting raw binary or Base64 payloads.
- Direct-to-object-storage uploads via signed URLs.
- Webhooks or partner file transfers.
- SFTP/managed file transfers.
- Shared folders, network shares, or file watchers.
- Email attachment ingestion.
- Batch/ETL imports.
- Admin consoles and support tools.
- Device/agent uploads and backup ingestion.

### 3.2. Metadata to record

For each upload flow, record:

- Endpoint, protocol, and owner.
- Producer identity and authentication.
- Tenant/resource scope and authorization.
- Permitted file types and business purpose.
- Maximum file size, file count, and quotas.
- Storage location, bucket/container, and object key policy.
- Quarantine and processing states.
- Parser, scanner, CDR, and worker identities.
- Download/preview routes and access policies.
- Retention, deletion, backups, and replication.
- Logging, alerts, and incident owner.

### 3.3. Runtime discovery

Cross-check source code against API gateways, object storage policies, presigned URL issuance, queue subscriptions, worker deployments, and CDNs. A client may upload directly to a bucket without passing through application servers, yet it remains an entry point requiring control.

### 3.4. Owners and lifecycle

Every upload flow needs an owner. When retiring a feature, revoke credentials/signed URLs, remove routes and subscriptions, handle remaining files, and audit public access.

## 4. File-type allowlisting by business need

Allowlisting controls which file types are accepted. Do not permit arbitrary formats simply because storage can hold them.

### 4.1. Identify needed file types

- Allow only formats serving the use case.
- Distinguish image, document, archive, and media uploads.
- Disallow executables, scripts, or unneeded formats.
- Determine whether macros, embedded objects, or active content are required.
- Limit supported variants and versions.
- Verify whether suitable parsers or scanners exist for each type.

### 4.2. Allowlists must tie to purpose

An avatar endpoint may need only JPEG, PNG, or WebP. An import endpoint may need CSV without macro-enabled spreadsheets. Never use one broad allowlist across all upload features.

### 4.3. Do not rely on extensions alone

Client-submitted extensions and filenames can be spoofed. Extensions are useful hints, not proof of real content. Combine MIME types, magic bytes, parser validation, and business policies.

### 4.4. Unknown types

If a file is unrecognized or unsupported by parsers, reject or quarantine per policy. Never fall back automatically to a generic high-privilege parser.

## 5. Checking extensions, MIME types, and magic bytes

File-type signals can conflict and must be handled consistently.

### 5.1. Extensions

Extensions help UX and policy routing but can be forged. Normalize casing, handle multiple dots, and reject extensions outside the allowlist. Never make extensions the sole decision factor.

### 5.2. MIME/content types

Request `Content-Type` headers are typically client-declared. Check against an allowlist without treating them as independent proof. Never let arbitrary MIME values dictate parser selection or browser rendering.

### 5.3. Magic bytes and file signatures

Byte-signature detection catches some extension/MIME mismatches. However, magic bytes do not prove the entire file is valid or safe; many formats have complex structures or permit polyglots.

### 5.4. Parser validation

Use appropriate parsers to verify structure and bounds. Parsers must be kept updated, isolated, and run under resource limits. Avoid custom-written or unmaintained parsers when safer options exist.

### 5.5. Mismatch policies

If extension, MIME, signature, and parser disagree, reject or quarantine the file. Log mismatch reasons for investigation without logging full file contents.

## 6. Filename, object key, and path safety

Filenames are client-controlled data. Using raw filenames directly can cause path traversal, overwrites, or metadata leaks.

### 6.1. Server-generated identifiers

Generate file IDs and storage keys server-side. Keep sanitized original filenames purely as display metadata if business needs require, never as physical paths or access keys.

### 6.2. Canonicalization

Normalize Unicode, separators, control characters, whitespace, and special characters per policy. Handle path segments, dot segments, and OS-reserved names. Never decode the same input multiple times.

### 6.3. Path containment

If a filesystem must be used, resolve the final path and ensure it stays inside the allowed root directory. Check symlinks and race conditions. Never concatenate input paths assuming they stay inside the upload directory.

### 6.4. Collisions and overwrites

Use unique object keys or versioning. Prevent new uploads from overwriting other users' files or approved files. Handle duplicates per content hash and ownership policies.

### 6.5. Download filenames

When returning `Content-Disposition`, encode filenames properly and reject control characters/header injection. Never reflect raw filenames into headers or HTML.

## 7. Storage architecture and quarantine

Newly uploaded files should remain untrusted until all checks complete.

### 7.1. Quarantine storage

Store new files in a private/quarantine zone isolated from approved files. Deny public reads or direct business-consumer access. Grant read access strictly to scanners/processors needing it.

### 7.2. Approved storage

Once validation and scanning pass policy, promote the file or state to the approved zone. Use a new object key or dedicated storage policy rather than merely renaming files to denote state.

### 7.3. Access control

Separate upload, read, scan, promote, delete, and administer privileges. Scanner workers do not need public-publish rights. Users read only files with valid ownership or sharing permissions.

### 7.4. Encryption and keys

Encrypt files in transit and at rest per classification. Separate keys by environment/tenant where appropriate. Restrict decryption rights and audit sensitive file access.

### 7.5. Temporary copies

Parsers, thumbnailers, and CDR tools can leave copies behind. Inventory temporary directories, worker volumes, caches, queue payloads, backups, and failed jobs. Enforce verified retention and cleanup.

## 8. Size limits and resource exhaustion

Small files can expand or consume heavy resources during processing.

### 8.1. Upload limits

Enforce limits on:

- Per-file size.
- Total size per request/job.
- File count per request.
- Total quota per user/tenant.
- Upload rate and concurrent uploads.
- Upload duration and idle timeouts.
- Retry counts and temporary data retention.

### 8.2. Archive expansion

For ZIP, TAR, or other compressed formats, cap total decompressed size, entry count, compression ratio, nesting depth, and processing time. Never trust sizes declared in archive headers.

### 8.3. Parser resource budgets

Cap CPU, memory, file descriptors, processes, recursion depth, and wall-clock time. Workers need timeouts and safe kill mechanisms when budgets are exceeded.

### 8.4. Decompression bombs and nested archives

Files may contain nested archives or multi-layer compressed data. Define whether nested archives are allowed; if so, limit depth and cumulative expanded size. Never let workers decompress unboundedly.

### 8.5. Backpressure

Cap queue depth, concurrency, and active jobs. When scanners or parsers slow down, apply backpressure or pause uploads rather than letting backlogs exhaust storage.

## 9. Active content, polyglots, and mixed content

A file may be interpreted in multiple ways by browsers or parsers.

### 9.1. Active content

HTML, SVG, XML, macro-enabled office documents, PDFs with actions, or media formats with special scripts/metadata can execute or trigger actions in consumers. Permit them only when required by the use case and paired with appropriate controls.

### 9.2. Polyglot files

One file can satisfy structural rules of multiple formats. Magic bytes or extensions alone may miss them. Use strict parsers, re-encoding, or CDR when needed, and serve files from isolated origins.

### 9.3. Browser rendering

Never serve HTML/SVG or active content from the same origin holding application sessions unless required. Use `Content-Disposition: attachment`, accurate `Content-Type`, `X-Content-Type-Options: nosniff`, and appropriate sandboxing.

### 9.4. Office macros and embedded objects

If macros are unneeded, block macro-enabled formats or strip macros via CDR. Inspect embedded objects, external links, and active content per policy.

### 9.5. Content transformation

Re-encode images/media into safe formats where appropriate. For documents, CDR can reconstruct contents and remove active elements. Transformations may strip features or metadata, so test against business needs.

## 10. Malware scanning and content disarm and reconstruction

Scanning is one layer in file processing, not absolute proof a file is benign.

### 10.1. Malware scanning

- Scan after uploading into quarantine.
- Keep engines/signatures updated.
- Record scanner version, timestamp, and outcome.
- Handle timeouts, errors, and unavailability explicitly.
- Re-scan when threat intelligence or engines update per policy.
- Block consumer reads until scanning finishes.

### 10.2. CDR

Content disarm and reconstruction removes macros, scripts, embedded objects, or active content and rebuilds clean files. Apply equivalent policy checks to outputs and preserve mappings from source files to reconstructed files.

### 10.3. Do not fail open

If the scanner errors or times out, never auto-promote files to approved. Hold in pending/quarantine, retry within bounds, or reject depending on risk level.

### 10.4. Scanner isolation

Scanners and parsers also process untrusted input. Run them in isolated environments without unnecessary data or network access.

### 10.5. Binding scan results

Scan outcomes must bind to specific file hashes/object versions. If a file is replaced post-scan, prior approved states must never apply to the new contents.

## 11. Authentication, authorization, and tenant ownership

Both uploads and downloads require permission checks.

### 11.1. Upload authorization

Verify the principal is permitted to upload for that tenant, resource, and file type. Do not merely check that a user is logged in. Enforce quotas and purposes per tenant.

### 11.2. Object ownership

Bind files to owner, tenant, parent resource, and upload session server-side. Never trust owner IDs or tenant IDs in request bodies. Authorize every file independently on read, metadata edit, delete, or share.

### 11.3. Cross-tenant isolation

Use tenant-scoped storage keys and policies. Check nested objects, previews, thumbnails, exports, and search indexes. Protecting the original file while leaving thumbnails public still leaks data.

### 11.4. Admin and support access

Support operators need scoped access, purpose, approval, and auditing when viewing or exporting files. Never use broad system-wide admin privileges for routine file handling.

### 11.5. Signed URLs

Signed URLs should carry short expirations, specific methods, specific object keys, and appropriate conditions. Never log URLs containing tokens into logs or tickets. Define how credentials/object versions are invalidated when revocation is needed.

## 12. Direct-to-object-storage and presigned uploads

Direct uploads offload application servers while introducing additional trust boundaries.

### 12.1. Direct upload flow

~~~text
Client
  |
  v
Application: authenticate + authorize
  |
  v
Issue scoped upload URL
  |
  v
Private quarantine bucket
  |
  v
Storage event / processing queue
  |
  v
Validate + scan + promote
~~~

### 12.2. Signed upload URLs

Restrict object key, HTTP method, content length, expiration, and required headers. Never grant write access to broad prefixes or public buckets. Issue URLs only after verifying user and resource scope.

### 12.3. Upload completion

Never trust a client claiming an upload succeeded as proof of a valid file. The backend must verify object version, size, hash, and storage state. Proceed to processing only after the object is complete and metadata verified.

### 12.4. Event authenticity

Storage notifications or event brokers must verify source, bucket, object key, and version. Consumers should not process arbitrary events merely because they arrive from an internal queue.

### 12.5. CORS

CORS controls browser cross-origin access, not authorization. Bucket/object policies must still restrict principals, methods, and object scopes.

## 13. State machines and race conditions

Files need explicit states so they cannot be used before verification completes.

### 13.1. Reference states

~~~text
CREATED
   |
   v
UPLOADING
   |
   v
QUARANTINED
   |
   v
VALIDATING
   |
   +----> REJECTED
   |
   v
SCANNING
   |
   +----> INFECTED / FAILED
   |
   v
APPROVED
   |
   v
AVAILABLE
~~~

Exact states depend on the application. Crucially, files not passing policy must never become available.

### 13.2. Atomic transitions

State transitions must use versioning/compare-and-set or appropriate transactions. Never let clients set file status to approved directly.

### 13.3. TOCTOU

If a scanner inspects object version A while a consumer fetches object version B, the scan result no longer holds. Bind scan outcomes to hashes/versions and promote only the exact scanned content.

### 13.4. Duplicate events and retries

Storage events may be delivered multiple times. Use event IDs, object versions, and idempotency keys. Prevent duplicate approved copies or repeated side effects.

### 13.5. Deletion and revocation

When a file is rejected, deleted, or quarantined, invalidation must propagate to caches, thumbnails, CDNs, search indexes, and signed links per policy.

## 14. Parser and processing worker isolation

Parsers, converters, OCR engines, and thumbnailers process externally controlled content.

### 14.1. Least privilege

Workers need read rights only for the specific file, write rights to an isolated output area, and job status update rights. Never grant broad bucket read, secret access, or admin database permissions.

### 14.2. Sandboxing

Use appropriate containers/VMs or sandboxes, non-root users, restricted filesystems, limited network egress, and resource budgets. Isolate untrusted parsers from services handling transactions or identity controls.

### 14.3. Dependency maintenance

Patch parsers, image libraries, office converters, archive tools, and OCR engines. Monitor CVEs, vendor advisories, and EOL dates. SBOMs help identify which worker images carry vulnerable components.

### 14.4. Output validation

Outputs from parsers or converters also need checks. Thumbnails, extracted text, preview HTML, and converted documents may still hold sensitive data or active content.

### 14.5. No arbitrary execution

Never execute scripts, macros, plugins, or commands from uploaded files. If a business workflow requires running user-supplied code, that is a separate sandboxed feature requiring stronger threat modeling and isolation.

## 15. File serving, previews, and downloads

How files are delivered can create weaknesses even when uploads were thoroughly checked.

### 15.1. Download authorization

Every request must check current permissions against the file and parent resource. Never rely on a user having once received a link or knowing an object key. Verify permissions both when issuing signed URLs and when links are redeemed per architecture.

### 15.2. Content-Disposition

Use `attachment` for files that do not require inline rendering. When previewing is needed, route through an isolated renderer or separate origin. Encode filenames properly and avoid reflecting raw headers.

### 15.3. Content-Type and nosniff

Return accurate `Content-Type` values matching verified content. Use `X-Content-Type-Options: nosniff` to curb MIME sniffing. Never serve unidentified files as `text/html`.

### 15.4. Separate origin

Serve user-generated content from a separate origin that shares no application cookies/sessions. Apply appropriate CSP and sandboxing for previews. Never place upload directories inside executable web roots.

### 15.5. CDNs and caching

Ensure cache keys, authorization, and invalidation respect tenant/file states. Never cache private files in public caches. When a file is revoked or deleted, purge CDNs/caches per policy.

## 16. Metadata, previews, and derivative files

An original file can spawn multiple derivatives, each needing protection.

### 16.1. Metadata

Metadata can contain authors, GPS coordinates, device identifiers, internal paths, or organizational details. Strip unneeded metadata before public sharing.

### 16.2. Thumbnails and previews

Thumbnails/previews must share the same access policy as the original file. Never make thumbnail URLs guessable or public when the original file is private.

### 16.3. OCR and extracted text

Extracted text can contain PII, secrets, or malicious content. Indexing/search pipelines require tenant scoping, retention, and matching access controls.

### 16.4. Derivative lineage

Link original files, hashes, processor versions, and derivative IDs. When an original file is quarantined or deleted, identify and handle all related derivatives.

### 16.5. Retention

Set retention across originals, previews, thumbnails, extracted text, temporary files, and failed processing outputs. Do not retain derivatives longer than needed.

## 17. Logging, monitoring, and auditing

### 17.1. Events to record

- Uploader principal, tenant, and resource.
- Upload session ID and file ID.
- Object key/version and content hash.
- Declared type and detected type.
- File size, record count, and upload duration.
- Validation, scanner, and CDR versions/results.
- State transitions and acting actors.
- Downloads, previews, exports, and signed URL issuance.
- Quarantine, deletion, restoration, and policy exceptions.

Never log raw file contents, secrets, or signed URL tokens.

### 17.2. Signals warranting alerts

- Upload bursts or quota breaches.
- Spikes in extension/MIME/magic mismatches.
- Parser crashes, timeouts, or memory spikes.
- Abnormal archive expansion.
- Repeated rejected files from a principal.
- File access attempts prior to approved state.
- Cross-tenant downloads or object-key probing.
- Changes to public ACLs or bucket policies.
- Signed URLs issued with abnormal expiration/scope.
- Files/derivatives persisting after deletion or revocation.

### 17.3. Correlation

Link upload sessions, file hashes, object versions, scan jobs, parser jobs, download requests, and tenants. This clarifies which files were processed and who accessed them.

### 17.4. Audit integrity

Separate audit-writing rights from edit/delete rights. Maintain consistent retention and timestamps. Raw file reads and exports also require auditing.

## 18. Incident response for malicious file uploads

When malicious files, parser compromises, or public exposures are discovered, identify all copies and consumers.

### 18.1. Scoping

- File IDs, hashes, object versions, and uploaders.
- Tenants, parent resources, and upload endpoints.
- Scanner/parser versions and processing states.
- Workers, hosts, containers, and identities that processed the files.
- Original files, thumbnails, previews, extracted text, and backups.
- Users, services, or partners that downloaded the files.
- Signs of execution, parser crashes, or outbound connections.

### 18.2. Response steps

1. Quarantine files and derivatives or revoke access.
2. Stop affected jobs/workers if compromise is indicated.
3. Preserve logs, object versions, hashes, and scanner evidence.
4. Determine who uploaded, read, downloaded, or processed the files.
5. Revoke potentially exposed signed URLs, tokens, and credentials.
6. Isolate workers and inspect network egress/process activity.
7. Delete or retain evidence per incident/legal policy.
8. Patch parsers/scanners and rebuild worker images if needed.
9. Check other files sharing the same uploader, hash, parser version, or campaign.
10. Purge related caches/CDNs/indexes/derivatives.
11. Restore services from verified artifacts and policies.
12. Re-test upload, processing, and download flows.

### 18.3. Do not delete only the original file

Files may have been copied into thumbnails, search indexes, backups, emails, or downstream services. Lineage and inventories are required to determine true scope.

## 19. Scoped testing for unrestricted file upload

Testing must define endpoints, users/tenants, file types, storage, parsers, environments, and limits. Use safe fixture files and synthetic samples; never upload real malware or cause parser exhaustion on production.

| Group | Cases to verify | Expected outcome |
|---|---|---|
| Authentication | Upload without valid identity | Denied |
| Authorization | User uploads into another tenant/resource | Denied |
| Type | Extension outside allowlist | Denied |
| MIME | Spoofed or mismatched Content-Type | Untrusted; rejected/quarantined |
| Signature | Magic bytes mismatch declared type | Rejected/quarantined |
| Parser | Malformed file structure | Parser fails safely without leaking details |
| Filename | Filename with path/control characters | Safe server-generated key |
| Collision | Uploading duplicate names | Does not overwrite other files |
| Size | File exceeds limit | Blocked before heavy processing |
| Archive | Expanded size/depth/entries exceed limits | Worker stops safely |
| Active content | Disallowed HTML/SVG/macros | Rejected, stripped, or CDR-cleaned |
| Polyglot | Multi-format file | Does not rely on a single signature |
| Quarantine | Accessing unscanned file | Denied |
| Scan failure | Scanner timeout/unavailable | Does not fail open |
| TOCTOU | Object swapped post-scan | Prior scan state does not apply to new version |
| Direct upload | Signed URL exceeds scope/expiration | Storage rejects |
| Events | Duplicate storage events | No repeated side effects |
| Parser isolation | Worker tries accessing out-of-scope secrets/network | Blocked |
| Download | User from another tenant downloads file | Denied |
| Serving | Active file previewed | Protected by origin/headers/sandbox |
| CDN | File revoked yet cached | Cache purged/invalidated |
| Deletion | File deleted | Derivatives and references handled per policy |
| Auditing | Upload/scan/download/delete | Actor, file ID, and outcome recorded |

### 19.1. Post-change testing

Re-evaluate when:

- Adding file types or upload endpoints.
- Changing storage buckets, filesystems, or signed URLs.
- Changing parsers, scanners, CDR, or worker images.
- Adjusting size, quota, archive limits, or timeouts.
- Changing authorization, tenant models, or sharing features.
- Changing download/preview/CDN configurations.
- Changing lifecycle states, retries, or queues.
- Changing retention, backup, or deletion policies.
- New CVEs affect parsers or scanners.
- An incident occurs or unintended public file exposure is discovered.

Attach endpoint, file type, file hash, tenant, parser version, storage object, state, evidence, and retest results to every finding.

## 20. Example: document upload for a SaaS tenant

A SaaS platform allows users to upload PDFs and images to attach to records. Files are stored in object storage, workers generate previews, and authorized users can download them.

### 20.1. Risky design

- Endpoint checks only file extensions.
- Client filenames are used directly as object keys.
- Files are saved into a public bucket.
- Preview workers run with read/write access across the entire bucket.
- Files can be previewed before scanning finishes.
- Tenant ID is read from the request body.
- Signed URLs lack short expirations.
- Thumbnails lack authorization checks.
- Scanner failures automatically mark files approved.

These issues can lead to active content execution, overwrites, cross-tenant disclosure, parser compromise, and public exposure.

### 20.2. Safer design

1. Authenticate the user and verify upload rights on the tenant's record.
2. Allowlist strictly needed PDF and image formats.
3. Verify size, extension, MIME, signature, and parser structure.
4. Generate file IDs/object keys server-side.
5. Store files in a private quarantine bucket.
6. Bind object version/hash to the upload session.
7. Run malware scanning and CDR as appropriate; hold files in pending/quarantine on scanner errors.
8. Run preview workers non-root, sandboxed, without broad bucket access, and with restricted egress.
9. Promote only the exact scanned object version.
10. Store approved files with trusted tenant/resource metadata.
11. Check current authorization on download/preview and issue short-lived signed URLs.
12. Apply equivalent policies to thumbnails, extracted text, and caches.
13. Audit uploads, scans, promotions, downloads, and deletions.

### 20.3. Reference flow

~~~text
Authenticated tenant user
          |
          v
Upload authorization + quota
          |
          v
Private quarantine object
          |
          v
Type / signature / size validation
          |
          v
Isolated scan + parser / CDR
          |
          v
Promote verified object version
          |
          v
Private approved storage
          |
          v
Authorized preview / download
~~~

### 20.4. Layered controls

| Layer | Control |
|---|---|
| Identity | User/service authentication |
| Authorization | Tenant, parent resource, and action scope |
| Ingress | Allowlists, size, quota, and type verification |
| Storage | Server keys, private quarantine, and encryption |
| Processing | Scanners, CDR, sandboxes, and resource limits |
| State | Object version, hash, and atomic promotion |
| Delivery | Authorization, short-lived URLs, and separate origins |
| Operations | Auditing, alerts, retention, and incident response |

## 21. Common mistakes

- **Checking only extensions:** files can spoof extensions or carry other contents.
- **Trusting client-sent MIME types:** `Content-Type` does not prove file type.
- **Relying on magic bytes alone:** signatures do not prove the entire structure is safe.
- **Storing files in web roots:** files may be served or executed unexpectedly.
- **Using filenames as paths/object keys:** enables path traversal, collisions, or overwrites.
- **Scanning after files become available:** consumers can read before checks finish.
- **Allowing files when scanners fail:** creates fail-open paths.
- **Not binding scan results to hash/version:** files can be swapped after scanning.
- **Not bounding decompressed size:** archives can exhaust resources.
- **Running parsers with broad privileges:** one parser flaw can cause wide compromise.
- **Using public buckets for preview convenience:** private files become directly accessible.
- **Overly long or broad signed URLs:** leaked links remain usable too long.
- **Protecting originals while neglecting derivatives:** thumbnails/indexes still leak data.
- **Treating CORS as access control:** object policies must still enforce restrictions.
- **Deleting originals while leaving copies:** caches, backups, and queues retain data.
- **Lacking state machines:** unchecked files can be consumed prematurely.
- **Omitting tenant checks on download:** knowing object keys leads to IDOR.
- **Not tracking parser CVEs:** workers keep running vulnerable dependencies.

## 22. Unrestricted file upload review checklist

- [ ] All upload ingresses including APIs, browsers, direct storage, partners, batches, and admins are inventoried.
- [ ] Every flow has an owner, purpose, producer, tenant, and consumer.
- [ ] Only file types required by the use case are permitted.
- [ ] Extensions, MIME types, magic bytes, and parser outcomes are cross-checked.
- [ ] Unknown/mismatched types are rejected or quarantined.
- [ ] Filenames are normalized and storage keys are server-generated.
- [ ] Path containment, symlinks, and overwrites/collisions are controlled.
- [ ] File sizes, counts, quotas, rates, and timeouts are bounded.
- [ ] Archives cap expanded size, ratio, entry counts, and nesting depth.
- [ ] Newly uploaded files land in private quarantine.
- [ ] Unapproved files cannot be previewed, downloaded, or processed by business flows.
- [ ] Malware scanning/CDR records versions, results, and enforces fail-closed behavior.
- [ ] Scan outcomes bind to object hashes/versions.
- [ ] Parsers/workers are isolated, non-root, and resource/egress-limited.
- [ ] Worker identities hold permissions strictly for needed files/jobs.
- [ ] Upload authorization checks tenant and parent resource.
- [ ] Download/preview checks current permissions.
- [ ] Signed URLs have appropriate scope and expiration.
- [ ] Buckets/object storage are not public outside policy.
- [ ] Active files are served from separate origins or with proper attachments/sandboxing.
- [ ] `Content-Type` and `nosniff` are configured accurately.
- [ ] Thumbnails, previews, OCR, indexes, and derivatives enforce access/retention policies.
- [ ] Caches/CDNs are invalidated when files are revoked or deleted.
- [ ] Temporary files, backups, queues, and failed jobs have retention/cleanup.
- [ ] Audits capture uploader, file ID/hash, scans, state transitions, downloads, and deletions.
- [ ] Alerts trigger on parser failures, mismatches, upload spikes, and public ACL changes.
- [ ] Incident response covers quarantining, revoking links, isolating workers, and preserving evidence.
- [ ] Testing runs within approved scope and after changes.

## Conclusion

Unrestricted file upload is a weakness at the intersection of input validation, storage, parsers, identity, authorization, and file delivery. Effective protection requires business-driven allowlists, verifying multiple file-type signals, bounding resources, generating storage keys server-side, and holding new files in quarantine until checks complete. Parsers and scanners must be isolated, least-privileged, and fail-closed; scan results must bind to exact object versions. Downloads, previews, thumbnails, CDNs, and backups must all preserve tenant scope, classification, and retention. When state machines, auditing, monitoring, and incident response span the full lifecycle, organizations reduce the risk of file uploads becoming paths for code execution, data leaks, or resource exhaustion.
