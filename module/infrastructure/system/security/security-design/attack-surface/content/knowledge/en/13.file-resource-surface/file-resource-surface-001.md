# File upload

The file upload functionality allows users, applications, or partner systems to bring external content into an organization-managed environment. Files may be avatars, contracts, invoices, records, backups, bulk import data, or deployment packages. Upon receipt, the system typically stores, scans, parses, converts, indexes, or shares the file with other users. Each step creates an interaction point and a trust boundary that must be controlled.

**File upload** is the process of receiving file content from a client or another system, identifying the sender's identity and permissions, validating data, storing the file, and transitioning it to a usable state according to policy. The upload attack surface includes endpoints, transfer protocols, metadata, temporary storage, object storage, processing workers, scanning mechanisms, access controls, and subsequent download flows.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying file uploads helps answer who can upload what file types, into which data scope, through which endpoint or URL, how files are verified, what privileges processing workers use, and when files are published or deleted. The goal is to reduce risks of unauthorized uploads, data overwriting, malicious content execution, resource exhaustion, cross-tenant access, and data leakage.

## 1. How is file upload an attack surface?

An upload flow typically starts from a browser or mobile app, passes through an API or pre-signed URL, is stored in storage, and then is handed off to a scanner or worker. A file may cross multiple boundaries: from a personal device into the application network, from the API to object storage, from a quarantine area to an approved area, and from a worker to business services.

Common interaction points:

- Upload forms in web or mobile applications.
- REST endpoints receiving `multipart/form-data` or binary request bodies.
- APIs creating upload sessions or issuing pre-signed URLs.
- Endpoints completing multi-part (`multipart`/`chunked`) uploads.
- Callbacks or webhooks reporting that an upload has completed.
- Object storage events triggering a scanner or worker.
- Import services receiving files from partners or internal systems.
- SFTP, file transfer gateways, or synchronized directories.
- Administrative tools allowing upload of configuration files, packages, or data.

A successfully received file does not mean the file is safe. Uploads need state and policy to distinguish newly received content, content being scanned, accepted content, and rejected content. If a downstream component can read a file before checks complete, the quarantine boundary is ineffective.

## 2. Classifying uploads by purpose and risk

Upload policies should be defined per function. Do not use the same allowlist, size limit, or processing workflow for every file type.

| Upload Type | Examples | Controls to Focus On |
|---|---|---|
| User images | Avatars, profile photos | Image format, safe decoding, pixel dimensions, metadata |
| Business documents | Contracts, invoices, vouchers | Record-level permissions, malware scan, retention, privacy |
| Data imports | CSV, XLSX, JSON, XML | Schema, record count, formulas, per-record permissions |
| Media | Audio, video | Codec, duration, decoded size, worker isolation |
| Archives | ZIP, TAR, and compressed formats | Entry count, paths, decompressed size, archive nesting |
| Packages or artifacts | Plugins, images, installers | Publishing source, signatures, provenance, scan, and approval |
| Configuration files | YAML, JSON, XML | Schema, secret exposure, permission to change configuration |
| Partner-submitted files | Feeds, reports, statements | Partner authentication, integrity, replay protection, quarantine workflow |
| Support attachments | Error screenshots, logs, documents | Personal data, secrets in logs, support access permissions |

For each function, identify the formats actually needed and the downstream actions. For example, if users only need to upload JPEG or PNG images for an avatar, there is no reason to allow HTML, SVG, scripts, or executable packages.

## 3. Identifying upload flows and trust boundaries

The diagram below illustrates an upload workflow with an isolated zone and pre-publication checks:

~~~~mermaid
flowchart LR
    C["Browser / Mobile / Partner"] --> A["Upload API"]
    A --> I["Identity and authorization"]
    I --> U["Upload session / quota"]
    U --> Q["Quarantine storage"]
    Q --> S["File validation and malware scan"]
    S --> W["Isolated processing worker"]
    W --> F["Approved storage"]
    F --> D["Download / preview service"]
    S -. "Reject / suspicious" .-> R["Reject or incident workflow"]
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class C external
    class A,I,U,Q,S,W,F,D,R internal
~~~~

The diagram is a reference model. When mapping a real system, document the actual APIs, buckets/containers, queues, scanners, workers, identities, and networks. For direct-to-object-storage uploads, the client may send content after the API issues a URL; in that case, clearly represent the permissions and limits of the pre-signed URL.

At each boundary, determine:

1. Which identity initiates the upload?
2. Which user, tenant, record, or resource does the server verify?
3. Is the file sent through the application or directly to storage?
4. Which components can read the object before scanning?
5. By what operation is the file moved from quarantine to the approved area?
6. What service identity and permissions does the worker use?
7. Which services can generate previews, thumbnails, or converted versions?
8. Who has permission to download, share, replace, or delete the file?
9. How are failed or abandoned uploads cleaned up?

## 4. Designing upload endpoints

An upload endpoint needs a clear contract for method, content type, limits, authentication, authorization, and outcome.

Example multipart request:

~~~~http
POST /api/v1/cases/case-204/attachments HTTP/1.1
Host: app.example.test
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=----upload-boundary

------upload-boundary
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<file bytes>
------upload-boundary--
~~~~

The example only illustrates multipart structure. The filename and `Content-Type` sent by the client are untrusted data; the server must independently verify content, limits, and permissions before publishing.

### Attributes to define

| Attribute | Question |
|---|---|
| Endpoint ID | What is the stable identifier in the inventory? |
| Host/path/method | Which host and environment does the endpoint belong to? |
| Authentication | Cookie session, bearer token, mTLS, or another mechanism? |
| Authorization | Does the caller have permission to upload to the specific resource and tenant? |
| Content type | Does it accept multipart, binary, or an upload session? |
| File count | How many files can be sent in a single request? |
| Size limit | What are the per-file and total request limits? |
| Format policy | Which formats are accepted for this function? |
| Storage target | Which staging area or bucket is the file stored in? |
| Processing | Which scan, OCR, decode, import, or conversion is triggered? |
| Response | Does it return an upload ID, pending status, or completion result? |
| Idempotency | Do retries create duplicate objects or tasks? |
| Owner/evidence | Which team owns it and where is verification evidence? |

Do not use a generic upload endpoint for all document types if each type has different permission, format, and lifecycle requirements. Separating functions by purpose helps enforce clear policies and reduces impact when a parser type has a vulnerability.

## 5. Upload authentication and authorization

Uploads can consume storage, bandwidth, and processing capacity while creating data that others will access. Therefore, authentication and authorization must be performed before granting write access.

### Authentication

- Identify the user, application, or partner sending the file.
- For machine-to-machine integrations, use dedicated identities and credentials with appropriate expiration and scopes.
- Do not treat an internal IP or VPN network as the sole proof of identity.
- Verify token, issuer, audience, expiration, and scope as designed.
- For cookie sessions, apply CSRF protection to upload requests.

### Authorization

Check at least:

- Does the caller have permission to use the upload function?
- Does the caller have permission to write to the specified record, ticket, folder, or resource?
- Does the resource belong to the caller's tenant?
- Are the file type and size within the tenant/service tier policy?
- Does the caller have permission to replace an existing file or only add new files?
- Is approval or step-up authentication required for sensitive document types?

Do not trust client-supplied user ID, tenant ID, owner ID, or folder ID as proof of permission. The server must determine identity from authenticated credentials and check the relationship to the resource server-side.

### Object-level authorization

If an endpoint has the form `/cases/{caseId}/attachments`, guessing or changing `caseId` must not allow uploading files to someone else's case. Similarly, an upload session ID must be bound to the caller, tenant, resource, and server-generated object key. A user must not be able to finalize another account's upload session merely by knowing the ID.

## 6. Preventing CSRF and browser-based upload abuse

Web applications using cookies automatically sent with requests can suffer from CSRF if the upload endpoint does not verify the request origin. An external page might attempt to cause a logged-in user's browser to send a request to the application.

Appropriate measures depending on architecture:

- Use CSRF tokens for state-changing requests.
- Configure `SameSite` cookies according to application and SSO flows.
- Check `Origin` or `Referer` where appropriate.
- Do not use `GET` to initiate or finalize uploads.
- Do not rely solely on CORS to prevent CSRF.
- Scope upload permissions to the current session and resource.
- Require re-authentication or step-up authentication for high-impact uploads.

For direct uploads via pre-signed URLs, the URL acts as a bearer-style credential during its validity period. Do not include full URLs in logs, analytics, or publicly shareable content; restrict the method, object key, content length, and lifetime.

## 7. Multipart, binary, and multi-part uploads

### Multipart/form-data

Multipart allows sending multiple parts in one request. Each part may have a field name, `filename`, and `Content-Type`. These metadata values are client-supplied and should not be trusted to determine format or storage path.

The server needs to:

- Limit total request body size and individual part size.
- Limit the number of parts and number of files.
- Handle boundaries and parsing using a supported library.
- Reject duplicate parts or out-of-contract fields when unnecessary.
- Avoid holding the entire request in memory when safe streaming is possible.
- Clearly define behavior when a client disconnects mid-upload.

### Binary upload

An API may directly accept a binary body with a defined `Content-Type`. It must validate the method, content length if present, stream limits, and checksum according to the contract. Do not assume `Content-Length` is always present or trustworthy; proxies and servers must enforce body limits at the appropriate layers.

### Chunked or resumable upload

Large files can be split into parts for retry on failure. This approach requires managing upload session state:

- Generate a random server-issued upload ID.
- Bind the session to the user, tenant, resource, object key, and expiration.
- Limit chunk count, chunk size, and total size.
- Verify sequence numbers, offsets, or part identifiers.
- Reject out-of-session chunks or chunks sent after session expiration.
- Verify per-part and whole-object integrity upon completion.
- Allow only a single valid finalization or handle finalization idempotently.
- Clean up orphaned chunks after timeout or cancellation.

Do not treat successful receipt of individual chunks as proof that the final file is valid. After assembly, still verify size, checksum, format, and scan the entire object.

## 8. Direct upload to object storage

To offload the application server, a system may issue pre-signed URLs or upload tokens so clients upload directly to object storage.

Typical flow:

1. Client calls the API to request upload permission.
2. Server authenticates identity and checks resource permissions.
3. Server generates a server-controlled object key and an upload session with an expiration.
4. Server issues a pre-signed URL with specific method, object, and constraints.
5. Client uploads to storage.
6. Client calls a completion API or storage emits an event.
7. Server verifies the actual object and places it in quarantine for scanning.
8. Only after policy checks pass is the object moved to the approved zone.

### Pre-signed URL controls

- Issue only for a server-generated object key or narrow prefix.
- Allow only the required method, typically `PUT` or a specific multipart operation.
- Set a short expiration aligned with expected upload duration.
- Constrain content length, checksum, or headers if supported by the platform.
- Do not let the client choose an arbitrary bucket, account, or key.
- Do not reuse an upload URL as a download permission.
- Do not expose signatures in logs, tickets, or URL referrers.
- Verify permissions and session state upon finalization.
- Revoke or invalidate permissions when a session is canceled if the platform supports it.

A pre-signed URL does not prove the file is clean. Storage events or callbacks only indicate that an object was written; validation and scanning must still occur before use.

## 9. Format and content validation

Client-sent extensions, MIME types, and filenames can be spoofed. Do not rely on a single signal to accept a file.

### Multi-layer validation

1. Extension allowlist by purpose.
2. Check `Content-Type` while treating it as untrusted metadata.
3. Identify file signature or magic bytes server-side.
4. Parse structure using an appropriate, up-to-date library.
5. Validate schema, page count, sheets, records, or codecs according to function.
6. Scan for malware and handle active content when needed.
7. Verify source or digital signatures for packages/artifacts requiring integrity.

A file with a valid signature can still contain malformed structures or parser exploits. A file that passes antivirus is also not automatically safe to execute or render within the application's origin.

### Formats and policies

| Format | Specific Checks |
|---|---|
| JPEG/PNG/WebP | Decoding, pixel dimensions, metadata, color profiles, and anomalous content |
| PDF | Structure, JavaScript/actions, embedded files, links, and parser version |
| Office documents | Macros, embedded objects, external links, formulas, and embedded content |
| CSV | Encoding, delimiter, column count, row count, and formula injection on re-export |
| ZIP/TAR | Entry count, paths, decompressed size, nesting, and symlinks |
| JSON/XML | Schema, depth, node count, external entities, and size |
| Audio/video | Container, codec, duration, frames, and resource cost |
| Package/artifact | Signatures, provenance, dependencies, hashes, and publishing source |

Only enable parsers or features that the business needs. If PDF preview or archive extraction is not needed, do not expand workers to perform those operations.

## 10. Filenames, metadata, and object keys

Original filenames may contain control characters, difficult-to-normalize Unicode, path separators, or misleading names. Do not use this name directly as a physical path or object key.

Principles:

- Generate random object keys or server-managed internal identifiers.
- Store the original filename as normalized metadata if display is needed.
- Strip control characters and limit display name length.
- Do not concatenate filenames into shell commands or filesystem paths.
- Do not allow uploads to overwrite another user's or tenant's objects.
- Do not use file extensions or filenames to make access control decisions.
- Keep metadata minimal and avoid storing unnecessary personal information.
- Inspect metadata that may contain GPS, author, comments, device identifiers, or internal information.

For images, documents, or media files, consider stripping unnecessary metadata before external sharing. However, if the business must preserve original metadata for verification or compliance, define separate access permissions and retention.

## 11. Size limits and resource exhaustion prevention

Uploads can exhaust bandwidth, memory, disk, workers, or cloud costs. Limits must be enforced across multiple layers, not only in the UI.

Limits to define:

- Maximum size per file.
- Total size per request or per upload session.
- Number of files in a request and number of concurrent uploads.
- Number of chunks and size of each chunk.
- Number of open uploads per user, tenant, or client.
- Transfer rate and maximum duration.
- Storage quota by tenant and period.
- Page count, pixels, records, archive entries, or media duration.
- Decompressed size and archive nesting depth.
- Worker CPU, memory, disk, and processing time.

### Preventing upload abuse

- Rate-limit upload session creation and upload finalization.
- Enforce total quotas per tenant and user.
- Limit the number of pending/quarantined objects.
- Cancel inactive upload sessions after a TTL.
- Clean up abandoned chunks and temporary objects.
- Monitor storage, scanning, and egress costs.
- Alert on abnormal spikes in volume or count.
- Do not allow a single user to exhaust shared workers or queues.

Do not limit solely by IP. Many users may share NAT, while an attacker may distribute sources. Combine limits by identity, tenant, client, and appropriate network signals.

## 12. Quarantine, scanning, and file states

Newly received files should be treated as untrusted until they pass mandatory checks. Quarantine helps prevent unverified files from being served, previewed, or processed unintentionally.

| State | Meaning | Permitted Actions |
|---|---|---|
| Created | Upload session created | Only the caller bound to the session may proceed |
| Uploading | Content is being transferred | Write to the designated object within session limits |
| Uploaded | Storage received complete content | Awaiting validation and scanning |
| Quarantined | File held in isolation zone | Readable only by scanners/workers with required permissions |
| Scanning | Format and malware checks in progress | Not yet published |
| Approved | Passed mandatory policy checks | Eligible to move to usable zone |
| Rejected | Failed policy or showed malicious indicators | Do not serve; handle per workflow |
| Processing | Undergoing OCR, decoding, conversion, or import | Worker runs with restricted privileges and resources |
| Failed | Could not be verified or processed | Do not automatically treat as approved |
| Expired | Session or temporary object expired | Clean up per lifecycle |
| Deleted | Deleted per policy | Verify replicas and associated URLs |

### Fail-safe on scanner failure

If the scanner times out, is unavailable, or returns an indeterminate result, do not automatically mark the file clean. Depending on availability requirements, keep it in quarantine, reject the upload, or place it in a controlled retry queue. Exceptions must have an owner, justification, expiration, and compensating controls.

### Malware scanning and CDR

Antivirus, sandboxing, or Content Disarm and Reconstruction (CDR) may be used depending on file type. CDR produces a version with active content removed for certain formats, though it may alter the document. Record the relationship between the original and processed versions; do not lose traceability if the business requires evidence.

## 13. File processing workers and sandboxing

Parsers, OCR, thumbnail generators, document converters, archive extractors, and scanners all process untrusted data. A vulnerability in a library may allow compromising the worker and the resources it accesses.

Measures:

- Run workers with dedicated identities, not application admin privileges.
- Grant read access only to the specific object and write access only to the designated output prefix.
- Isolate processes/containers or sandbox according to risk level.
- Restrict filesystem mounts and do not mount unnecessary secrets.
- Block unnecessary network egress.
- Enforce CPU, memory, disk, process, concurrency, and timeout limits.
- Keep parsers, codecs, antivirus engines, and supported libraries updated.
- Do not execute macros, scripts, or embedded content unnecessarily.
- Use server-generated paths; never pass filenames into shell commands.
- Clean up temporary directories and child processes upon success, error, or timeout.

A worker should not have permission to read an entire bucket or access the control plane just to process a single file. Separate workers by task type if privileges and risks differ significantly.

## 14. Storage and encryption

Files may contain personal data, financial records, credentials, or corporate secrets. Storage must be designed according to data classification and lifecycle.

### Storage controls

- Use private buckets/containers by default.
- Separate quarantine and approved storage.
- Separate production, staging, and development environments.
- Apply IAM policies scoped to required object prefixes or resources.
- Encrypt in transit and at rest per policy.
- Manage encryption keys and key usage permissions separately.
- Enable versioning or object lock when business requirements demand overwrite/deletion protection.
- Disallow public listing unless required.
- Apply lifecycle and retention policies to temporary objects, originals, and converted versions.

### Integrity

Hashes/checksums help detect transmission errors or unexpected modifications. For multipart uploads, verify per-part and whole-object checksums as supported by the platform. For packages or artifacts requiring source verification, use signatures and provenance; a hash alone only confirms content matches a reference value and does not prove a trustworthy publishing source.

## 15. Upload finalization and race condition handling

Multipart or direct uploads typically have a finalize/complete step. This is sensitive because the application must verify that the object exists, has the right size and key, and belongs to the current session.

Errors to prevent:

- Client calling finalize before all chunks are written.
- Storage events arriving late or duplicated.
- Concurrent finalize requests creating duplicate processing jobs.
- Object being replaced between scanning and transitioning to approved.
- Database metadata mismatching the actual object.
- Upload session expiring while an old URL remains valid.
- Worker processing a different object from the one scanned.

Measures:

- Use controlled state transitions and atomic update operations where appropriate.
- Bind object version, generation, or checksum to the upload record.
- Create only one processing job for the same object/version.
- Re-verify object identity before publishing.
- Do not rely solely on key names if an object can be overwritten.
- Make event consumers and finalize handlers idempotent.
- Delete or invalidate URLs/sessions when uploads are canceled or expire, as supported by the platform.

This is a consistency problem across storage, database, and queue. A scanned file must not be replaceable with different content while retaining `Approved` status.

## 16. Post-upload download, preview, and sharing

Upload permission does not equate to download permission. Every read operation must check permissions on the object and business resource.

Checks:

- Which user, tenant, record, or project does the file belong to?
- Who is permitted to view metadata, previews, and the original?
- Do share links have clear recipients, scope, and expiration?
- Can pre-signed URLs be reused after permissions are revoked?
- Do thumbnails, OCR outputs, and converted versions share the same authorization as the original?
- Does the download endpoint reject files that are quarantined or deleted?
- Can IDs or object keys be guessed to access another tenant's files?

### Secure file serving

- Use verified `Content-Type`, not client-supplied headers.
- Use appropriate `Content-Disposition`; consider `attachment` for untrusted content.
- Add `X-Content-Type-Options: nosniff` where appropriate.
- Serve active content from an isolated origin if preview is required.
- Do not render untrusted HTML/SVG or documents directly in an origin with sensitive sessions without proper sandboxing.
- Set appropriate `Cache-Control` for private data.
- Generate download URLs with short lifetimes and narrow scope when using signed URLs.

## 17. Uploads into data import systems

File imports can modify thousands of records. Risk lies not only in parsers but also in permissions and business integrity.

The workflow should include:

1. Verify the uploader and the data scope permitted for modification.
2. Validate format, schema, and file contract version.
3. Limit row count, column count, sheets, nodes, and size.
4. Parse inside a resource-constrained worker.
5. Check authorization per record or dataset.
6. Generate a preview and report counts of added/modified/deleted records.
7. Support dry-run mode where appropriate.
8. Require confirmation or approval for high-impact changes.
9. Commit in batches with transactions or appropriate rollback capability.
10. Record per-record results and errors without exposing sensitive data.

For CSV/spreadsheets, watch for formula injection when data is re-exported for others to open. For XML, disable external entities and unnecessary parser features. For JSON, limit depth and element count.

## 18. Retention management and file deletion

Each upload type requires an appropriate retention period and deletion workflow. A file may exist in multiple forms: original, chunks, temporary objects, thumbnails, previews, OCR outputs, converted versions, caches, and backups.

Policy must define:

- Purpose and retention period.
- Retention time for quarantined objects and incomplete upload sessions.
- Retention time for originals and processed versions.
- Soft delete versus hard delete.
- Revocation of pre-signed URLs and sharing permissions.
- Deletion of metadata, caches, thumbnails, and worker outputs.
- Handling of versioning, backups, and legal hold.
- Deletion evidence and accountable owner.

Do not assume deleting a database record means object storage has been deleted. Synchronization, retry, and orphaned object reconciliation processes are needed.

## 19. Logging, monitoring, and alerting

Uploads need end-to-end tracking from session creation through finalization, scanning, publishing, and deletion.

Useful log fields:

- Upload ID and internal object ID.
- Identity ID, tenant ID, and business resource.
- Endpoint, client, and environment.
- Size, verified format, and checksum where appropriate.
- Timestamps for start, completion, scan, processing, and publish.
- Scanner/parser version and status.
- Worker/job ID, duration, and resource consumption.
- Policy decision, rejection reason, and correlation ID.
- Approver of exceptions or administrative actions.

Do not log file contents, tokens, cookies, or full pre-signed URLs in standard logs. Metadata may contain personal information; restrict fields, access permissions, and retention.

### Alerts

- Sudden upload spikes by user, tenant, client, or IP.
- Continuous growth in pending/quarantined objects.
- Scanner errors, timeouts, or rising suspicious rates.
- Abnormal CPU, memory, or disk usage by workers.
- Finalize requests arriving for expired upload sessions.
- An object modified after scanning or failing checksum verification.
- Files downloaded before approval.
- A tenant nearing quota or queue exhaustion.
- Pre-signed URLs used outside validity period or scope.
- Uncleaned temporary objects or orphaned chunks.

## 20. Controlled upload review and testing

Testing must only be conducted on approved endpoints, tenants, accounts, file types, and environments. Use harmless sample files, synthetic data, and agreed load limits. Never upload real malware or other people's data to production.

Steps:

1. Cross-check upload endpoints and storage flows against the inventory.
2. Verify authentication, object authorization, and tenant binding.
3. Test limits on file count, size, content type, and upload concurrency.
4. Verify extension, MIME, and signature checks are enforced server-side.
5. Verify upload sessions and pre-signed URLs permit only the issued object/method.
6. Test chunk order, finalization, checksums, and retry handling.
7. Verify files remain in quarantine until scanning completes.
8. Verify scanner timeouts/failures do not automatically transition to `Approved`.
9. Verify workers have restricted permissions and resources.
10. Test download/preview isolation between two test accounts or tenants.
11. Verify cleanup of abandoned uploads, orphaned chunks, and rejected objects.
12. Cross-check audit logs, alerts, retention, and final state.

### Completion criteria

- Every upload entry point has an owner, purpose, and policy.
- Write permissions are verified across user, tenant, and resource.
- Limits are enforced at server and storage layers.
- Unverified files cannot be published or processed outside policy.
- Workers hold no permissions broader than their tasks.
- Finalization and event handling are consistent and idempotent.
- Downloads and previews enforce object-level permissions.
- Upload, scan, publish, and deletion are traceable without exposing secrets.

## 21. Common design mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Trusting client-sent extensions or `Content-Type` | Spoofed file formats accepted | Verify signatures and parse structure server-side |
| Enforcing permissions only in the UI | Callers can invoke APIs directly | Server-side authorization on every resource |
| Using filename as object key/path | Overwrites, path traversal, or collisions | Server-generated keys; filename as metadata only |
| Uploading directly to a public bucket | Unscanned files can be accessed | Private quarantine and post-check publication |
| Pre-signed URLs with overly broad scope or long TTL | Leaked URLs can write/read many objects | Scope object/method/size and use short TTLs |
| Approving uploads when scanner fails | Unverified content gets used | Quarantine, retry, or reject per policy |
| Workers using shared admin privileges | Malicious files can impact multiple resources | Dedicated workload identities and least privilege |
| No limits on decompression or processing | Resource exhaustion | Limit size, entries, pixels, time, and concurrency |
| Non-idempotent finalization | Duplicate objects/jobs or invalid state | Atomic state transitions and idempotency |
| Missing tenant checks on download | Cross-tenant data access | Object-level authorization |
| Not cleaning up incomplete uploads | Wastes storage and expands storage surface | TTL, lifecycle policies, and orphan cleanup |
| Deleting database records while keeping objects | Data persists outside inventory | Reconciliation and deletion workflows |

## 22. Prioritizing risk reduction

Prioritize by reachability, content type, worker privileges, data sensitivity, and exposure.

| Scenario | Potential Impact | Priority |
|---|---|---|
| Unauthenticated uploads or missing resource owner checks | Writing files into another record or tenant | High |
| Files published immediately upon upload | Malicious content can be served or processed | High |
| Workers with full storage read and broad network access | Parser vulnerabilities can pivot to other resources | High |
| Long-lived signed URLs allowing arbitrary object writes | Overly broad bearer credentials | High |
| Unbounded archive extraction or media decoding | Potential resource exhaustion | High |
| Downloads relying on object ID without permission checks | Cross-user/tenant file leakage | High |
| Quarantine with clear TTL and cleanup | Retention risk is bounded | Monitor |
| Uploads restricted to simple formats in narrow contexts | Smaller parser surface | Periodic review |

Do not rank solely on whether an endpoint is public. An internal upload endpoint called by many broadly privileged workloads can still pose significant risk.

## 23. Lifecycle and change management

Upload flows change when adding formats, increasing limits, migrating to direct-to-storage, swapping scanners, upgrading parsers, or altering bucket policies. Each change must be reviewed and reflected in the inventory.

| Phase | Activities |
|---|---|
| Design | Define purpose, callers, formats, quotas, and storage |
| Review | Evaluate permissions, parsers, scanning, workers, downloads, and retention |
| Deployment | Update endpoint catalog, bucket policies, identities, and alerts |
| Operations | Monitor uploads, scanning, processing, quotas, and errors |
| Change | Evaluate new formats, limits, workers, and direct flows |
| Decommission | Disable endpoints/URLs, remove credentials, and clean objects per policy |

Exceptions such as allowing special formats or increasing quotas must have an owner, justification, scope, compensating controls, and expiration. Never leave temporary configurations in buckets, API gateways, or workers indefinitely.

## 24. Applied example: invoice upload for a procurement system

A procurement application lets employees upload PDF or image invoices to payment request records. The system uses an API to create an upload session, issues a pre-signed URL for object storage, receives a completion event, and sends the file through a scan/OCR pipeline.

The team defines the steps:

| Component | Responsibility | Controls |
|---|---|---|
| Upload API | Verify user and payment request record | Object authorization, tenant binding, quota |
| Upload session | Bind caller to object key and TTL | Random ID, narrow scope, expiration |
| Object storage | Receive content directly | Private bucket, size/checksum constraints |
| Quarantine | Hold unverified files | Non-public, readable only by scanner |
| Scanner | Validate format and malware | Fail-safe, timeouts, and clear states |
| OCR worker | Extract invoice number and total | Dedicated identity, sandbox, CPU/memory limits |
| Approved storage | Store accepted files | Encryption, retention, and record-level permissions |
| Download API | Allow viewing/downloading | Owner/tenant checks, short-lived URLs |

During review, the team found pre-signed URLs had overly long lifetimes and allowed writing to a broad prefix. They switched to server-generated object keys, restricted the method and expiration, and required finalization to verify the exact object version and checksum. The team also kept files in quarantine until scanning completed, separated OCR worker permissions from storage admin privileges, and capped PDF page counts.

Staging tests used two tenants and harmless sample files. The team verified that tenant A could not finalize tenant B's session, expired URLs could not continue uploading, objects modified after scanning were not published, and the download API rejected out-of-permission records. Incomplete uploads were cleaned up by TTL; audit logs recorded session, scan, publish, and delete events without storing full pre-signed URLs.

The example demonstrates that secure upload is a controlled state chain. Verifying only the initial request is insufficient if storage URLs, finalization, workers, and downloads still retain overly broad permissions.

## 25. Self-check list

Before considering file uploads managed, verify:

1. Have web, mobile, API, multipart, direct-to-storage, SFTP, and partner uploads been listed?
2. Does every upload have a clear purpose, owner, environment, and data type?
3. Do authentication and authorization check user, tenant, and resource server-side?
4. Do multipart, binary, and chunked uploads enforce request, file count, and session limits?
5. Are upload sessions bound to caller, object key, TTL, and quota?
6. Are pre-signed URLs narrowly scoped by object, method, size, and lifetime?
7. Are extension, MIME, signature, and structure verified across multiple layers?
8. Is filename separated from storage keys and physical paths?
9. Are size, archive entries, decoded pixels, duration, and processing time bounded?
10. Do newly uploaded files stay in quarantine until scanning completes?
11. Are files prevented from transitioning to `Approved` when the scanner errors or times out?
12. Do workers have dedicated identities, least privilege, sandboxing, and egress controls?
13. Are finalization, storage events, and worker jobs idempotent and race-condition resistant?
14. Do downloads, previews, and shares enforce object-level authorization and tenant isolation?
15. Are retention, orphan cleanup, logs, alerts, and deletion evidence managed?

If any answer is missing, document the endpoint, storage, worker, file state, and accountable verifier. A well-managed file upload flow must prove who has permission to write what where, how content is checked, when files are published, who can read them, and how the system revokes or deletes all copies when no longer needed.
