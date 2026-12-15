# Assessing File Upload Surface

## Practice Objectives

File upload functionality is often treated as a simple form, yet in practice it introduces numerous entry points and processing steps: receiving the request, authenticating the user, validating the file, storing it, scanning contents, decompressing, generating previews, forwarding to other services, and serving downloads. Every step can expand the attack surface or introduce new trust boundaries.

This practice guides mapping the full file upload surface, identifying assets and data flows, assessing risks at each step, and verifying defenses within authorized scope. The output is an upload endpoint inventory, processing diagram, test matrix, and verifiable remediation action list.

After this lesson, learners can:

- Locate file ingestion points across web, APIs, integrations, and import workflows.
- Trace files from submission through storage, processing, sharing, and deletion.
- Identify risks around file types, filenames, contents, sizes, access permissions, and processors.
- Design safe tests using sample data in authorized environments.
- Verify controls and prioritize fixes along attack paths.

## 1. Scope to Survey

Do not limit surveys to the "Upload" button in the UI. Locate every path bringing files or similar payloads into the system:

| Ingestion Point | Examples | Questions to Verify |
|---|---|---|
| Web form | Avatars, documents, image attachments | What are the endpoint, limits, and uploader permissions? |
| API | Multipart upload, raw body, GraphQL upload | Are authentication and object-level authorization enforced? |
| Presigned URL | Client uploads directly to object storage | Are URL expiration, scope, and write permissions exact? |
| Chunked/resumable upload | Large files split into parts | Are total size, part count, and safe reassembly enforced? |
| Import/batch | CSV, XML, backups, or data packages | Do parsers enforce resource limits and schemas? |
| External integrations | Webhooks, email gateways, partners | How are sender identity and access permissions verified? |
| Internal/operations | Support tools, admin consoles, import jobs | Are privileged controls and audit logs enforced? |

Clearly define in-scope systems, environments, endpoints, test accounts, and execution timeframes. Test only systems the team is authorized to assess. In production, prioritize reviewing configs and logs; any test storing files, triggering heavy processing, or altering data requires planning and approval.

## 2. Mapping File Flows

For each ingestion point, trace the file across its entire lifecycle:

```mermaid
flowchart LR
    A[Client / partner] --> B[Upload endpoint]
    B --> C[Authentication and authorization]
    C --> D[Request and quota checks]
    D --> E[Quarantine storage]
    E --> F[Type detection and malware scan]
    F --> G{Result}
    G -->|Pass| H[Processing / preview]
    G -->|Fail| I[Reject or isolate]
    H --> J[Private object storage]
    J --> K[Download / downstream consumer]
    I --> L[Audit and alert handling]
```

Document the components at each step:

- Clients, users, apps, or partners submitting files.
- Gateways, endpoints, methods, protocols, and request limits.
- Authentication mechanisms and permissions to create, replace, read, and delete files.
- Temporary storage, quarantine, object storage, filesystems, and backups.
- File-type detection, antivirus, sandboxing, or content disarm and reconstruction (CDR) services.
- Processors for images, PDFs, office documents, archives, media, or structured data.
- Systems generating thumbnails, previews, OCR, indexing, format conversion, or metadata extraction.
- APIs, users, services, and partners able to download or consume processed files.

Mark trust boundaries. Files from users or partners are untrusted data even when extensions and MIME types appear valid. Post-scan files must still be processed with least privilege because scanners can miss malicious payloads or contain vulnerabilities themselves.

## 3. Inventorying Endpoints and Related Assets

Create a record for each upload path, including:

- ID, hostname, path, method, protocol, and environment.
- Client types and user groups permitted to upload.
- Expected business file types, supported formats, and size limits.
- Authentication, authorization, and object-level permission scopes.
- Temporary storage, final storage, retention periods, and deletion policies.
- Downstream processors and the privileges they execute with.
- Scanning approach, quarantine states, and behavior on scanner failure.
- Download, sharing, URL generation, and cache controls.
- Owners, logs, alerts, verification dates, and supporting evidence.

Reconcile UIs, API docs, source code routes, gateway configs, access logs, storage policies, and background jobs. Locate legacy endpoints, internal imports, or presigned URLs missing from catalogs. Never store real file contents or tokens in the inventory.

## 4. Risk Categories to Assess

### File Type and Content Validation

Client-supplied extensions, filenames, and MIME types can be spoofed. Verify multiple signals such as extension allowlists, MIME types, magic bytes, and structural content using appropriate libraries. Validate schemas or structures against business formats. Never rely on a single header to deem a file safe.

Evaluate whether contents could be interpreted by browsers as HTML/SVG/scripts, or opened by complex parsers in processors. Structurally valid files can still carry unsafe payloads or exploit parser bugs.

### Filenames and Storage Paths

User-supplied filenames may contain special characters, path traversals, or confusing names. Generate server-side object IDs, normalize display names, and never use original names as filesystem paths. Verify write operations cannot overwrite other files, escape permitted directories, or write into executable locations.

### Size and Resource Consumption

Oversized files, archives with extreme compression ratios, high entry counts, or payloads causing excessive CPU/memory consumption can cause denial of service. Set limits on request size, decompressed size, entry count, directory depth, processing time, concurrency, and per-user/tenant quotas.

### Malware and Processor Vulnerabilities

Malware scanning, sandboxing, or CDR reduces risk but offers no absolute guarantee. Processors for images, PDFs, office files, archives, and OCR are themselves components requiring patching, isolation, and least privilege. Unscanned files or files uploaded while scanners are unavailable must remain quarantined; never auto-promote them to trusted zones.

### Storage, Downloads, and Sharing

Verify whether buckets/containers allow public access, whether download URLs expire, whether read authorization is checked on every access, and whether caches could retain sensitive data. Private files must not be served from predictable paths. Check owner, tenant, and object permissions to block cross-access.

### Content and Metadata

Images, PDFs, and office documents may carry EXIF data, comments, authors, hidden sheets, revisions, or internal info. Evaluate stripping metadata where business-appropriate. Logs must not capture file contents, secrets, or unnecessary sensitive data.

### Remote Integrations and Fetching

If the system fetches files from user-supplied URLs, assess risks of server-side request forgery and internal network access. Restrict schemes, domains, redirects, DNS resolution, and target addresses; block internal IP ranges and metadata services per policy. For webhooks or partners, verify signatures, sender identities, and replay protections.

## 5. Verifying Controls

Evaluate layer by layer:

| Layer | Controls to Verify |
|---|---|
| Request | Size limits, part counts, timeouts, content length, and quotas |
| Identity | Sender authentication and resource/tenant-scoped upload authorization |
| File validation | Allowlists, MIME/magic-byte detection, schema validation, and canonicalization |
| Storage | Quarantine, private buckets, random object IDs, encryption, and retention |
| Processing | Scanners, sandboxes, patched parsers, least privilege, and resource limits |
| Download | Per-access authorization, content disposition, content type, and cache policy |
| Monitoring | Actor/object audits, scan statuses, errors, quotas, and anomalous behavior |
| Lifecycle | Deletion of files, copies, temporary files, and backup data per policy |

Pay particular attention to intermediate states. A file may transition through states such as `received`, `quarantined`, `scanning`, `approved`, `rejected`, `processing`, and `available`. Only approved states may be downloaded or consumed downstream. Verify that scanner errors, timeouts, or aborted jobs never cause a file to be marked `available`.

## 6. Safe Testing Plan

Prepare benign test data: small text, image, PDF, and archive files crafted by the team; files with disallowed extensions; files whose declared MIME type mismatches content; filenames with special characters; files exceeding published limits; and colliding filenames. Never use live malware, parser exploits, or archive bombs against operational systems. Specialized payloads belong strictly in isolated labs under approved procedures.

Suggested test matrix:

| Code | Scenario | Expected Result |
|---|---|---|
| U01 | Valid file, right format, under limits | Accepted, scanned, and moved to `available` per workflow |
| U02 | Unsupported extension | Rejected with safe error message |
| U03 | Declared MIME mismatches sample content | Rejected or routed to review per policy |
| U04 | Filename contains path characters | Normalized; storage location unchanged |
| U05 | Filename collides with another file | Does not overwrite objects owned by others |
| U06 | File exceeds size limit | Rejected before excessive resource consumption |
| U07 | User A reads User B's object | Denied with audit event logged |
| U08 | Unscanned file or scanner unavailable | Kept in quarantine; download and downstream processing blocked |
| U09 | Expired presigned URL or wrong permissions | Request denied |
| U10 | Valid file containing test metadata | Metadata handled per defined policy |
| U11 | Sample archive with multiple entries within limits | Entry count and decompressed size limits enforced |
| U12 | File deletion on request | Object, copies, and temporary files handled per retention policy |

For each test, record environment, account, object ID, timestamp, request ID, outcome, logs, and verifier. Keep sensitive contents out of reports. If a flaw risking data exposure or service impact is discovered, halt testing and escalate via incident reporting procedures.

## 7. Practical Example: Assessing Customer Document Uploads

An application allows employees to upload PDFs and images to customer profiles. The UI restricts types to PDF/JPEG/PNG and size to 10 MB. Files are saved to object storage, routed to a preview generation service, then displayed in the portal.

The team begins by reconciling upload routes, API gateway, storage bucket, preview worker, and download endpoint. Inventory reveals the bucket is private, yet the preview worker runs with a role granted read access to the entire bucket; the scanner runs asynchronously; and the download endpoint verifies login without checking customer-profile authorization.

The team identifies two priority attack paths: authenticated users could guess object IDs to read others' files; and files not yet cleared by the scanner could be processed by the preview worker. The test plan uses two test accounts and benign PDFs/images. The team verifies object-level authorization, quarantine states, and worker privileges.

Proposed actions include enforcing tenant and profile authorization at the download endpoint, gating previews on quarantine clearance, scoping the worker's read permissions to the required prefix, capping CPU/memory, and logging audit events. Post-change, re-run the test matrix, verify bucket policies, and confirm legacy unscanned files are not served.

## 8. Prioritizing Remediation

Prioritize by reachability, data, processing privileges, and impact. An IDOR flaw on the download endpoint can leak data despite strong upload validation. An overprivileged parser can turn input files into code execution or internal network access. A public bucket exposes all documents without needing application exploitation.

Suggested ordering:

1. Vulnerabilities enabling unauthorized access or sensitive file disclosure.
2. File-processing paths enabling code execution, internal network access, or resource exhaustion.
3. Flawed quarantine/scan states allowing unvetted files to be served or processed.
4. File type, filename, overwrite, or storage flaws expanding access privileges.
5. Missing auditing, retention, or metadata hygiene hindering detection and governance.

This is a starting order; adjust for exposure, exploitability, data sensitivity, tenant count, and remediation feasibility. Bind each finding to an owner, deadline, and verification evidence.

## 9. Evidence and Metrics

Preserve the following evidence:

- Inventory of endpoints, storage, workers, and consumers.
- File flow diagrams and trust boundaries.
- Allowlist, quota, storage policy, and IAM role configurations.
- Quarantine states, scan results, and scanner-failure handling.
- Test results for authorization, file types, sizes, and lifecycle.
- Upload/download logs, object IDs, actors, request IDs, and access decisions.
- Issue list, priorities, owners, and retest outcomes.

Useful metrics include percentage of endpoints inventoried; percentage of storage configured private; percentage of files scanned before becoming `available`; authorization error rates; count of overdue undeleted files; percentage of processing jobs with resource caps; and mean time from discovery to remediation. Break metrics down by endpoint and environment to avoid masking an unverified upload path.

## 10. Common Mistakes

- **Checking only extensions:** ignores actual content. Combine allowlists, MIME, magic bytes, and proper parsers.
- **Saving directly under user-supplied filenames:** risks overwrites or path traversal. Use server-generated object IDs and isolated storage paths.
- **Allowing downloads immediately post-upload:** bypasses quarantine and scanning. Transition to `available` only after policy confirmation.
- **Failing open on scanner errors:** turns dependency outages into bypasses. Keep files quarantined when scanners are unavailable.
- **Overprivileged workers:** a single parser flaw can compromise broad datasets. Enforce least-privilege identities and storage scopes.
- **Checking authorization only at upload:** overlooks cross-access at download, preview, or share endpoints. Enforce authorization on every object operation.
- **Unbounded decompression and processing:** invites resource exhaustion. Enforce quotas on decompressed size, entry counts, runtime, and concurrency.
- **Ignoring copies and temporary files:** data lingers after primary object deletion. Manage retention across the entire pipeline.

## 11. File Upload Surface Assessment Checklist

- [ ] Enumerate all upload, import, webhook, and presigned URL endpoints.
- [ ] Diagram flows from client through quarantine, scanner, processor, storage, and download.
- [ ] Record owners, data types, environments, and privileges of each component.
- [ ] Check authentication, tenant/object authorization, and overwrite protections.
- [ ] Check allowlists, MIME, magic bytes, schemas, and filenames.
- [ ] Verify limits on size, archives, processing time, and quotas.
- [ ] Inspect scanner, quarantine, and scanner-failure behavior.
- [ ] Verify parsers/workers run with least privilege and proper sandboxing.
- [ ] Verify private storage, expiring URLs, and per-access download authorization.
- [ ] Inspect logs, metadata, retention, copies, and temporary files.
- [ ] Execute the test matrix using benign sample files within authorized scope.
- [ ] Record findings, owners, priorities, evidence, and retest results.

## Conclusion

Assessing file upload surfaces requires covering the entire file lifecycle—from ingestion through processing, storage, sharing, and deletion. With a complete inventory, clear trust boundaries, per-operation authorization checks, quarantined intake, and constrained processing environments, teams can curb data exposure, parser exploitation, and resource abuse. Every finding should be retested with evidence tied to the specific endpoint and environment.
