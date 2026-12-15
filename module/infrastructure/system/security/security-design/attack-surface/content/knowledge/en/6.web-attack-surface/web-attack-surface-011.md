# Upload endpoint

## Learning objectives

After this lesson, you will be able to:

- Explain why file upload endpoints are a critical entry point in the web attack surface.
- Identify assets, data, actors, trust boundaries, and paths arising from an upload flow.
- Design controls for authentication, authorization, file type, content, filename, size, and rate.
- Organize isolated storage, safe scanning, asynchronous processing, and publishing files only after verification completes.
- Mitigate risks of path traversal, active content execution, malware, archive bombs, SSRF, and resource exhaustion.
- Test endpoints within approved scope, track changes, and handle file-related incidents.

## 1. Upload endpoints in the web attack surface

An **upload endpoint** is an HTTP interface or API enabling users or systems to submit files to an application. Files may include avatars, documents, reports, attachments, bulk data imports, configuration packages, or partner-submitted content.

An upload flow typically traverses multiple components: browser or app, reverse proxy, API gateway, web application, authentication service, queues, object storage, malware scanner, parsers, and download services. Each component adds interfaces, privileges, and trust boundaries requiring management.

Upload endpoints carry specialized risks because the system receives structured data and content controlled by the sender. Files can contain malformed data, oversized payloads, active content, abnormal compression structures, or sensitive information. Files may also be stored, processed by parsers, shared with other users, or served by web servers. A defect at ingestion can impact many downstream steps.

The upload attack surface extends beyond the URL receiving multipart requests. It includes:

- Login mechanisms and permissions determining who may upload.
- APIs creating upload sessions, endpoints receiving content, and APIs finalizing uploads.
- Validation of filenames, extensions, MIME types, format signatures, and content.
- Temporary memory buffers, temp directories, object storage, buckets, and access permissions.
- Virus scanners, document conversion services, image processors, and parsers.
- Queues, workers, callbacks, and webhooks used for asynchronous processing.
- Download, preview, export, or file-sharing endpoints.
- Logs, metadata, backups, retention, and deletion workflows.

A secure design must control the entire file lifecycle from upload-request creation until deletion or retention expiry.

## 2. Identifying assets, actors, and trust boundaries

Before designing controls, describe who submits files, what files are used for, and where the system processes them.

### 2.1. Actors and data sources

Common actors:

| Actor | Purpose | Risks to consider |
|---|---|---|
| Authenticated users | Submit images, documents, or attachments | Privilege abuse, submitting inappropriate content, exceeding quotas |
| Anonymous users | Submit public forms or documents | Spam, automation, resource exhaustion |
| Employees or administrators | Import data, upload internal documents | Overly broad privileges, operator mistakes, compromised accounts |
| Integrated systems | Send files from partners or other services | Exposed credentials, untrusted data, duplicate retries |
| Internal workers | Process, convert, or scan files | Parser exploitation, overly broad storage permissions |

Do not assume files sent by employees or internal systems are trustworthy by default. Legitimate accounts can be compromised and integrated systems can transmit malformed or manipulated data.

### 2.2. Assets to protect

- Original files and processed files.
- User data, customer data, and accompanying metadata.
- Storage accounts, buckets, filesystems, databases, and encryption keys.
- Application servers, workers, parsers, and scanners.
- Identities, tokens, service accounts, and read/write/delete permissions.
- Availability of endpoints, storage, and processing services.
- Integrity of upload states and scan verdicts.
- Logs, audit trails, and investigative evidence.

### 2.3. Trust boundaries in an upload flow

A typical flow crosses several boundaries:

1. From sender device or system into reverse proxy/API gateway.
2. From HTTP request into application and untrusted data handling zone.
3. From application into storage or queues.
4. From quarantine area to processing workers.
5. From workers to verified repository.
6. From file repository to users or download services.
7. From application to external scanning or document conversion providers.

At each boundary, define identity, permissions, traversing data, validation checks, and logging. An authenticating API gateway does not guarantee file content is safe. A worker inside a private network must not be permitted to execute every file it receives.

### 2.4. Reference flow diagram

~~~text
User / integrated system
             |
             v
      Upload API / Gateway
             |
       AuthN + AuthZ
             |
             v
      Upload validation
             |
             v
       Quarantine storage
             |
             v
        Scan / parse
             |
       +-----+------+
       |            |
       v            v
   Rejected      Accepted
                    |
                    v
             Private storage
                    |
                    v
          Authorized download
~~~

Files enter quarantine before publication. Only a verified state authorizes subsequent steps. Concrete implementations may vary, yet the boundary between untrusted content and accepted content must remain explicit.

## 3. Threat model for upload endpoints

Start with key questions:

- Who can invoke the endpoint and which objects may they attach files to?
- Which fields can the sender control: filename, MIME type, size, metadata, content, part count, or callbacks?
- Where are files stored, who can read or write them, and can they be reached via public URLs?
- Which components parse or execute file content?
- Are files shared across tenants or users?
- What happens when the scanner is slow, errors, times out, or returns an unknown result?
- Can a scanned file be overwritten with different content?
- Are size, count, duration, and cost limits enforced?

### 3.1. Threat categories

| Category | Examples | Potential impact |
|---|---|---|
| Authentication / authorization failure | Unauthenticated users upload; users attach files to someone else's profile | Data leakage, unauthorized data modification |
| File type confusion | Extension or MIME does not reflect true content | Parser mishandling, active content served |
| Path / name handling | Names contain paths, control characters, or collisions | Overwrites, misplacement, rendering bugs |
| Malicious content | Documents or images crafted to trigger parser bugs | Code execution in workers, service compromise |
| Active content serving | HTML or SVG served from the application's origin | Scripts executing in trusted context |
| Resource exhaustion | Large files, concurrent uploads, archive bombs | Memory, CPU, disk, quota, or cost exhaustion |
| Cross-tenant access | Tenant A's file read by tenant B | Data leakage |
| State / race condition | File downloaded before scanning finishes or swapped after scanning | Unverified content consumed |
| Storage exposure | Bucket or object ACL unexpectedly public | Out-of-scope data access |
| SSRF through import | Import-from-URL feature fetching internal destinations | Access to internal services or metadata endpoints |

A threat model should link each risk to assets, entry points, trust boundaries, exploitation conditions, impact, and existing controls. Avoid listing vulnerability names without tracing paths to assets.

## 4. Authentication, authorization, and request forgery defenses

### 4.1. Authentication

If uploads are intended for logged-in users, endpoints must verify sessions or tokens per application standards. For integration APIs, use dedicated credentials per client or workload with explicit permission scopes and revocation.

Public upload endpoints require abuse controls such as CAPTCHA or risk-based challenges, rate limits, quotas, email verification, or moderation workflows. CAPTCHA does not replace rate limits or cost controls.

### 4.2. Object-level authorization

User authentication answers only "who is calling?" The application must also verify "which objects is this user permitted to upload into?"

For example, a user may attach files to their own profile but must not attach files to another tenant's profile. The server must derive tenant and permissions from the verified context, never trusting client-sent `tenant_id`, `owner_id`, or `user_id` values without verification.

Enforce server-side authorization for every operation:

- Creating an upload session.
- Submitting parts or completing the upload.
- Canceling the upload.
- Checking scan status.
- Reading or downloading the file.
- Sharing, transferring ownership, or deleting the file.

Every file access must verify object permissions and business relationships. Unguessable IDs do not replace authorization.

### 4.3. CSRF and CORS

If cookie authentication is used, upload requests may face Cross-Site Request Forgery (CSRF) risk. Enforce CSRF tokens or suitable defenses; evaluate `SameSite` cookies and `Origin`/`Referer` checks per policy.

CORS governs whether browsers let JavaScript from other origins read responses. CORS is neither an authentication nor an authorization mechanism and does not prevent non-browser clients from calling APIs. Never rely on CORS configuration as the sole defense.

### 4.4. Tokens and upload sessions

Upload sessions bind a single upload to a user, business object, file type, quota, and lifetime. Sessions should:

- Be created only after permission checks pass.
- Have unpredictable IDs and appropriately short lifetimes.
- Bind to a specific owner, tenant, and purpose.
- Cap part counts, total size, and allowed operations.
- Disallow reuse to overwrite another object.
- Maintain explicit state and cancellation capability.

Never use a long-lived or multi-user shared upload token.

## 5. Validating file types and content

### 5.1. Do not trust client-supplied metadata

Clients can arbitrarily set:

- Filenames.
- Extensions.
- HTTP `Content-Type`.
- Declared sizes.
- Multipart form metadata.
- Actual content.

Request `Content-Type` and filename extensions do not prove true format. A sender can declare one type while uploading bytes of another. Combine multiple server-side validation layers.

### 5.2. Business-driven allowlists

Identify the exact file types genuinely needed by each feature. For instance, an avatar feature might accept only specific raster image formats; a data-import feature might accept only CSVs matching a strict schema.

Do not share one overly broad allowlist across the entire application. An accounting document endpoint requires different file types than an image upload endpoint. If SVG, HTML, XML, or active-content formats are unneeded, do not enable them merely for convenience.

An allowlist should specify:

- Permitted extensions.
- Expected MIME types.
- Actual format detected from content.
- Parser version and feature restrictions.
- Maximum size and structural limits.
- Policies for macros, scripts, embedded objects, or external references.

### 5.3. Checking format signatures

File signatures or magic bytes help identify actual format. However, signatures alone cannot prove entire contents are safe: files can contain trailing junk, malformed structures, polyglots, or parser-exploiting payloads.

Pipelines should verify extension, MIME type, signature, structure, and parseability using patched libraries. When signals conflict, reject the file or route it to review rather than picking whichever type seems convenient.

### 5.4. Format-specific structural validation

For each format, define appropriate checks:

- Images: pixel dimensions, frame counts, color profiles, and decode success.
- PDFs: structure, embedded files, JavaScript, actions, and external references per policy.
- Office documents: macros, embedded objects, external links, and embedded content.
- CSVs: encoding, delimiter, column count, schema, row count, and formula-injection risk when opened in spreadsheets.
- Archives: entry count, directory depth, uncompressed size, compression ratio, and internal entry paths.
- Audio/video: codecs, duration, frame dimensions, metadata, and processing time.

Support only needed features. Parsers should run in isolated environments with strict CPU, memory, disk, time, and network limits.

### 5.5. Safe filenames

Client filenames should be stored only as normalized metadata and displayed safely. Never concatenate user-supplied filenames directly onto filesystem paths or object keys.

Recommendations:

- Generate random server-side object keys or storage filenames.
- Keep original filenames separately for display or download headers.
- Strip or encode control characters and confusing characters.
- Apply consistent Unicode normalization.
- Prevent path separators or `..` segments from affecting storage placement.
- Escape names when rendering in HTML and protect `Content-Disposition` headers.
- Never use filenames as a basis for authorization.

Display names may collide; storage identifiers must be unique and independent of user-provided strings.

## 6. Isolated storage and file publication

### 6.1. Quarantine before trusting

Newly received files must be treated as untrusted. Store them in a dedicated quarantine or staging area, never serving them directly to users and never letting business applications process them before checks complete.

A quarantine area should enforce:

- Private buckets or containers.
- Write permission restricted to the upload service or dedicated identity.
- Read permission restricted to required scanners and workers.
- No public access or anonymous bucket listing.
- Encryption at rest with policy-compliant key management.
- Lifecycle rules purging rejected files or expired sessions.
- Logs for writes, reads, deletes, and policy modifications.

### 6.2. Separating quarantine and accepted storage

Depending on architecture, use two buckets, two prefixes with distinct policies, or two storage services. What matters is that permissions and state prevent users from accessing files before acceptance.

When promoting a file to accepted storage, bind the scan verdict to the exact object version or checksum. Never rely on object name alone: if contents change post-scan, the old "clean" status is invalid.

### 6.3. Keep uploads outside the web root

When storing files on a filesystem, avoid placing uploaded content inside directories automatically served or executed by web servers. Use isolated storage areas, least-privilege filesystem permissions, and access paths routed through download handlers enforcing authorization.

For object storage, disable public access by default and never grant public ACLs based on client input. Never let uploads create bucket policies or object policies.

### 6.4. Non-sensitive object names

Use random IDs or internal identifiers that cannot expose emails, customer IDs, or record numbers. Never place tokens or personal data in object keys, URLs, or logs. Store business metadata separately under access control.

## 7. Malware scanning and content processing

### 7.1. Role of antivirus and scanners

Scanners detect known malware, malicious file patterns, and suspicious behaviors. They serve as one control layer, not absolute proof that a file is benign.

Depending on file type, workflows may combine:

- Antivirus or malware scanning.
- Content Disarm and Reconstruction (CDR) for suitable document formats.
- Re-decoding and re-encoding images into supported formats.
- Sandboxed parser validation.
- Checking macros, embedded objects, and external references.
- Content policy and DLP checks if required.

Never open untrusted files directly on an analyst's workstation just to inspect them. Use isolated analysis environments per procedure.

### 7.2. Handling scanner errors

Clearly distinguish states:

- Clean: scanner finished and detected no policy violations.
- Malicious: scanner detected prohibited or malicious content.
- Error: scanner could not finish.
- Timeout: processing exceeded time limit.
- Unsupported: format or feature unsupported.
- Manual review: requires human reviewer evaluation.

Never convert Error or Timeout into Clean. For sensitive data or critical workflows, hold files in quarantine until a valid verdict or policy decision occurs.

### 7.3. Asynchronous scanning

Large files or complex parsers should run via queues and workers. The upload API can return a `pending` status alongside an upload ID. Users gain access only after the backend confirms an `accepted` state.

Workers should enforce:

- Dedicated identities with least privilege.
- Authenticated queues with producer/consumer access controls.
- CPU, memory, disk, and time limits.
- Restricted network egress per need.
- Logging and tracing tied to upload ID.
- Bounded retries and dead-letter queues.
- Deduplication and atomic state transitions.

### 7.4. Preventing race conditions

A major risk is a file being scanned and then swapped before publication. Bind the scan verdict to the exact object version, checksum, or immutable identifier. Publish only the exact verified bytes.

State transitions must be controlled server-side. Clients must never send `status=clean` or call an endpoint to skip scanning. The upload-completion API must verify session, object, size, checksum, and processing state.

## 8. Controlling size and resources

Uploads can exhaust resources even without malware. Limits must span multiple layers: CDN, reverse proxy, API gateway, application server, storage, and workers.

### 8.1. Size limits

Define maximum sizes per feature. Check `Content-Length` if supplied, while still counting actual streamed bytes because clients can omit or falsify headers.

Avoid buffering entire files in RAM unnecessarily. Use streaming or bounded multipart uploads to reduce memory pressure. Also cap uncompressed total sizes and entry counts.

### 8.2. Count and rate limits

Enforce quotas per user, tenant, IP, or client depending on the auth model. Track:

- Concurrent active uploads.
- Total uploaded volume over time windows.
- Incomplete upload sessions.
- Session-creation requests and part upload counts.
- Retry counts and upload throughput.
- Storage footprint and processing cost.

Rate limits should accommodate legitimate users uploading multiple files in one session. Service-tier quotas and burst limits can help.

### 8.3. Timeouts and abandoned uploads

Enforce timeouts per request, per part, and for the entire session. Abandoned multipart uploads must be aborted or cleaned up via lifecycle rules. Cap part counts, per-part sizes, and session durations.

Do not let connections or workers hold resources indefinitely when clients stall.

### 8.4. Archive bombs and complex documents

Compressed files can expand massively, hold numerous entries, or nest deeply. During extraction:

- Cap total uncompressed size.
- Cap compression ratio, entry count, and nesting depth.
- Cap CPU, memory, and execution time.
- Never write entries outside the designated working directory.
- Reject absolute paths, path traversal, and unauthorized symlinks.
- Never unpack recursively without depth bounds or process unbounded nested archives.

Do not judge processing cost solely from compressed file size.

## 9. Upload API design and lifecycle state

### 9.1. Reference API flow

Uploads can be split into three phases:

1. Create an upload session after authentication and authorization.
2. Upload content into quarantine.
3. Finalize upload, verify object, and enqueue for inspection.

Illustrative endpoint design:

| Endpoint | Purpose | Controls |
|---|---|---|
| `POST /api/uploads` | Create session | AuthN, object-level AuthZ, quota, allowlist, size limit |
| `PUT /api/uploads/{id}/content` | Upload content | Session owner, expiry, byte limit, checksum, rate limit |
| `POST /api/uploads/{id}/complete` | Finalize upload | Verify object/version, size, checksum, and state |
| `GET /api/uploads/{id}` | Check status | Ownership and tenant checks |
| `DELETE /api/uploads/{id}` | Cancel or delete | Authorization, cleanup, and audit |
| `GET /api/files/{id}` | Download accepted file | Object-level authorization and download policy |

Not every app needs all these endpoints. The goal is separating privileges to create, upload, finalize, inspect status, and access files.

### 9.2. State machine

A state machine might look like:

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
SCANNING
   |       \
   v        v
ACCEPTED  REJECTED
             |
             v
          DELETED

ERROR / EXPIRED states require dedicated handling policies.
~~~

Only the backend may transition states. Transitions must be idempotent so retries never create duplicate records or double publication. Rejected or expired states must never revert to accepted without a formal re-inspection workflow.

### 9.3. Idempotency and retries

Clients or gateways may retry requests after timeouts. Use idempotency keys or upload session IDs bound to the principal and matching payload. Retries must not create extra resources or overwrite already accepted content.

Queue consumers must likewise handle duplicate messages. Processing states must update atomically when multiple workers receive the same job.

### 9.4. Direct-to-object-storage uploads

For large files, the backend can issue short-lived pre-signed URLs or temporary credentials letting clients upload straight to object storage. This offloads application servers while introducing another interface requiring control.

Pre-signed URLs should:

- Have short lifetimes and bind to one specific object key/session.
- Restrict HTTP method and operation scope.
- Grant no rights to list buckets, read other objects, or delete unrelated resources.
- Constrain content length, checksum, or headers where supported by the platform.
- Disallow overwriting existing objects when unneeded.
- Write solely to quarantine locations.
- Never be treated as proof that a file is clean.

After direct upload completes, the client calls the completion API. The backend verifies the actual stored object, version, size, and checksum before dispatching to the scanner. Never trust client assertions that upload succeeded or scanning finished.

## 10. Serving and downloading files safely

File downloads are also part of the attack surface. A safely uploaded file can still pose risks if served from the wrong origin, MIME type, or permission context.

- Enforce authorization on every download.
- Avoid long-lived public object URLs for private data.
- Use short-lived signed URLs when sharing is needed, bound to exact object and permissions.
- Serve active file types like HTML or SVG from an isolated origin or force download per policy.
- Set `Content-Disposition` appropriately, usually `attachment` for documents not needing inline rendering.
- Set `Content-Type` from server-verified results; consider `X-Content-Type-Options: nosniff`.
- Never reflect unescaped filenames into HTML or HTTP headers.
- Never allow uploaded files to execute scripts on an origin holding main application cookies or privileges.
- Verify tenant and business-relationship permissions before returning metadata or bytes.

If a preview feature renders PDFs, images, or documents, isolate the parser and sandbox. Never assume previews are safe simply because a file passed antivirus.

## 11. SSRF and import-from-URL features

Some products support "import from URL" or let the server fetch files from user-supplied addresses. This differs from browser uploads and introduces Server-Side Request Forgery (SSRF) risk.

When this feature is required:

- Prefer an allowlist of supported domains or providers.
- Permit only required protocols, typically HTTPS.
- Inspect DNS and resolved IP addresses; block loopback, link-local, private networks, and metadata addresses per architecture.
- Handle redirects safely; re-verify destinations on every hop.
- Cap size, timeout, redirect count, and content type.
- Never send internal credentials or application cookies to external URLs.
- Use egress proxies or network policies to constrain destinations.
- Place fetched bytes into quarantine and apply the exact same validation and scanning pipeline as normal uploads.

Never let the server fetch arbitrary URLs without constraints. If the product does not need URL import, omit it from upload endpoints.

## 12. Logging, monitoring, and incident response

### 12.1. Events to record

Every upload should carry an end-to-end tracking identifier. Logs can capture:

- Upload ID, file ID, and request/correlation ID.
- Verified actor or client ID.
- Related tenant and business object.
- Timestamps for session creation, byte receipt, completion, and processing.
- Size, detected format, and checksum.
- Inspection results, scanner version, and status.
- Decisions: accepted, rejected, expired, or deleted.
- Owner, policy version, and change/ticket reference if applicable.

Never log file contents, passwords, tokens, pre-signed URLs, or unnecessary personal data. When storing hashes or sensitive metadata, apply appropriate access and retention policies.

### 12.2. Alerts

Signals worth monitoring:

- Uploads exceeding quotas or spiking per user, tenant, or IP.
- Repeated submissions of rejected file types.
- Scanner detections of malware or elevated parser failures.
- Long-lived upload sessions or abnormal retry spikes.
- Attempts to access files before reaching accepted state.
- Object overwrite attempts or invalid state transitions.
- Bucket or object policies switching to public.
- Workers initiating unexpected network connections or abnormal resource usage.
- Files downloaded by principals or tenants without valid relationships.

### 12.3. Incident response

When a malicious file or leakage is discovered:

1. Preserve logs, checksums, object versions, scanner verdicts, and timestamps.
2. Isolate affected files or storage zones; block downloads and further processing.
3. Identify the actor, tenant, upload session, and objects that received the file.
4. Inspect workers, parsers, service accounts, and network connections for impact.
5. Revoke credentials if compromise or abuse is suspected.
6. Assess scope of data read, modified, downloaded, or shared.
7. Restore from clean sources and patch affected parsers or configurations.
8. Update rules, inventories, and detection logic; verify remediation.

Never delete logs or evidence before satisfying investigative and retention requirements.

## 13. Scoped upload endpoint testing

Testing must explicitly specify permitted endpoints, environments, accounts, tenants, account roles, file types, and resource limits. Never upload to third-party systems or touch real out-of-scope data.

### 13.1. Test matrix

| Group | Cases to verify | Expected outcome |
|---|---|---|
| Authentication | Call endpoint without session or token | Denied per policy |
| Authorization | User attaches file to unauthorized profile or tenant | Denied with audit event |
| CSRF | Cookie-based request from unauthorized origin | Unauthorized upload prevented |
| File allowlist | Unsupported format or metadata mismatching content | Rejected or routed to review |
| Content validation | Malformed structure, unsupported parser feature, or disallowed active content | Never published |
| Filename | Names containing control characters, separators, or unusual Unicode | Normalized/escaped; no path impact |
| Size and quota | Files exceeding limits or quotas | Rejected cleanly |
| Archive | Archives with excessive entries, deep nesting, or huge expansion | Bounded or safely rejected |
| Malware scan | Scanner returns malicious, error, or timeout | Never marked clean |
| Race condition | Object swapped post-scan or completion retried | Only verified version accepted |
| Storage | Bucket/object policies and public access | No unintended exposure |
| Download | Cross-tenant user downloads file | Denied |
| Direct upload | Expired signed URL, wrong key, or wrong method | Unable to write/read outside session |
| Resource exhaustion | Concurrent uploads, abandoned sessions, and retries | Resource caps and cleanup work |
| Logging | Upload, scan, reject, publish, and download | Traceable events without secret leaks |

### 13.2. Post-change testing

When modifying upload endpoints, re-evaluate:

- Adding new file formats or parsers.
- Changing storage providers, bucket policies, or encryption keys.
- Switching from proxied upload to direct upload.
- Adding workers, queues, scanners, or conversion services.
- Altering service account permissions or network egress.
- Enabling sharing, preview, or URL import features.
- Changing quotas, max sizes, retention, or deletion workflows.

Link findings to code versions, configurations, owners, and re-verification evidence.

## 14. Design example: uploading documents to a customer profile

Suppose an application allows logged-in users to attach PDFs or images to their own profile.

Proposed flow:

1. Client requests creating an upload session for the profile.
2. API authenticates session, checks profile permissions, format allowlist, quota, and max size.
3. Backend generates an upload ID and random object key; session binds to user, tenant, profile, and expiry.
4. Client uploads file to quarantine via API or restricted pre-signed URL.
5. Backend verifies object existence, size, and checksum, then marks it quarantined.
6. Worker consumes job, validates format, scans, and parses in a sandbox.
7. If policy passes, backend binds verdict to exact object version and promotes to accepted storage.
8. Download API checks user/tenant/profile permissions before returning bytes.
9. Logs capture states, checksums, scanner verdicts, and actors.
10. Expired sessions, rejected files, or expired retention items are purged via lifecycle rules.

### 14.1. Controls by layer

| Layer | Controls |
|---|---|
| API | Authentication, object-level authorization, CSRF, quota, rate limiting |
| Upload session | Owner, tenant, object binding, expiry, idempotency |
| Content | Allowlist, signature, parser validation, malware scan |
| Storage | Private quarantine, random keys, encryption, least privilege |
| Worker | Dedicated identity, sandbox, resource limits, egress restrictions |
| State | Server-side state machine, object version/checksum binding |
| Download | Authorization, private access, safe headers, origin isolation |
| Operations | Audit logging, alerts, retention, cleanup, and incident response |

### 14.2. Decisions to document

Design records should answer:

- Why are only PDF and selected image formats supported?
- Which business requirement sets the maximum file size?
- Who is permitted to attach files to which profile types?
- How long are files retained and who can delete them?
- Which upload state applies when the scanner fails?
- Who can download or share files?
- Do workers need Internet access or only internal scanner access?
- How are files detected if altered after scanning?
- How does the system behave when bucket policies drift or scanners go unavailable?

These decisions let reviewers evaluate boundaries and controls rather than merely checking whether the endpoint returns HTTP 200.

## 15. Common mistakes

- **Checking file extensions only:** ignores MIME types, signatures, and actual structure.
- **Trusting client Content-Type:** lets spoofed metadata dictate server handling.
- **Storing files directly in the web root:** allows content to execute or be served from the trusted origin.
- **Using sender filenames as paths:** creates path traversal, overwrite, and Unicode handling bugs.
- **Scanning after publication:** lets users access files before scanning finishes.
- **Treating scanner errors as clean:** lets uninspected files advance.
- **Scanning one object and serving another:** lacks version or checksum binding, causing race conditions.
- **Using public buckets for convenience:** exposes private files or creates hard-to-revoke URLs.
- **Omitting object-level authorization:** logged-in users can access another tenant's files.
- **Omitting archive limits:** lets parsers exhaust resources or write files outside intended directories.
- **Using overly broad storage credentials:** compromised workers or upload services affect unrelated data.
- **Failing to clean abandoned sessions:** storage and multipart uploads accumulate, inflating costs.
- **Not tracking downloads:** leaves no record of who accessed files post-publication.

## 16. Upload endpoint review checklist

- [ ] Endpoint has an owner, purpose, and list of permitted formats.
- [ ] Authentication and authorization are enforced server-side.
- [ ] Upload and download permissions are verified per user, tenant, and object.
- [ ] CSRF is addressed when cookie authentication is used.
- [ ] CORS is not used as a replacement for authentication or authorization.
- [ ] Filenames, extensions, MIME types, and content are validated against allowlists.
- [ ] Files are stored under server-generated object keys outside the web root without execute permissions.
- [ ] Private quarantine storage is isolated from accepted storage.
- [ ] Scanners/parsers run with bounded permissions and resources.
- [ ] Errors, timeouts, and unsupported results never transition to clean.
- [ ] Scan results bind to exact object versions or checksums.
- [ ] Size, quota, rate, concurrency, timeout, and archive-expansion limits exist.
- [ ] Upload sessions have owners, expirations, idempotency, and cleanup.
- [ ] Pre-signed URLs are restricted by key, method, lifetime, and permissions.
- [ ] Download handlers check authorization and emit safe headers.
- [ ] Import-from-URL features enforce SSRF and dedicated egress controls if supported.
- [ ] Logs capture upload ID, actor, tenant, checksum, verdict, and state transitions.
- [ ] Alerts exist for anomalies, scanner errors, and public storage exposure.
- [ ] Procedures exist for quarantine, credential revocation, investigation, and recovery.
- [ ] Changes to parsers, storage, workers, policies, and quotas are re-assessed.

## Conclusion

Upload endpoints connect untrusted external data to storage, parsers, workers, and other users. Protecting them requires combining authentication, object-level authorization, content inspection, resource bounds, isolated storage, constrained scanning, and permission-checked delivery. File states must be managed server-side and bound to exact inspected bytes. When the entire upload lifecycle is covered in inventories, threat models, logging, and scoped testing, organizations reduce risks of malicious content, data exposure, and resource exhaustion in the web attack surface.
