# Virus Scanning and Content Inspection

APIs accepting files from users or partners must treat uploaded content as untrusted data, even when the request is authenticated and the file has a valid extension. Files can contain malware, malicious macros, scripts, spoofed formats, overly compressed archives, or structures designed to exhaust parser resources. If a file is stored in a public area or allowed to be downloaded or processed immediately after upload, a single valid request can introduce dangerous content into the system.

**Virus scanning** searches for malware indicators via signatures, heuristics, or sandboxing. **Content inspection** verifies the actual format, structure, metadata, active content, and format-specific safety rules. These two steps complement each other: antivirus does not prove a file is completely safe, and MIME/magic-byte checks do not catch all malware.

In API Security, uploads require a well-defined lifecycle: newly received files must enter a quarantine state; scanners inspect the exact stored object version; only files passing policy move to areas eligible for download or processing. Every download, preview, export, and downstream processing path must verify current state alongside object access permissions.

After this lesson, readers will be able to:

- Design an upload lifecycle covering quarantine, scanning, clean, rejected, and review states.
- Distinguish client-declared MIME types from actual file formats.
- Combine antivirus, file signature inspection, parser validation, sandboxing, and Content Disarm and Reconstruction (CDR).
- Bound archives, parsers, sizes, nesting depth, and processing resources.
- Prevent TOCTOU via object versions/hashes and scan verdicts bound to exact content.
- Protect storage, scanner credentials, downloads, and previews.
- Handle scanner timeouts, failures, inconclusive results, and false positives safely.
- Test malicious files, format-spoofed files, archive bombs, race conditions, and secondary access paths.

## 1. Why Are Virus Scanning and Content Inspection Needed?

Uploaded files typically traverse multiple components: API gateway, application, object storage, antivirus engine, document parser, preview service, OCR, search indexing, and downloading recipients. A dangerous file can impact any component in this chain.

Examples:

- An executable renamed to `report.pdf` to bypass extension checks.
- An Office document containing malicious macros or embedded objects.
- A PDF containing JavaScript, attached files, or structures exploiting parser bugs.
- An SVG/HTML file containing scripts previewed on the same origin as the application.
- A ZIP containing thousands of small files or decompressing to many times the original size.
- A file starting with a PNG header followed by other data (polyglot or malformed file).
- A file replaced after scanning but before downloading.
- A scanner failing or timing out while the application still allows downloading to avoid disruption.

The goal is not to claim a file is "100% safe." The goal is to reduce the probability of malicious content entering trusted systems, limit blast radius upon late detection, and ensure unverified files can never be used as clean files.

### 1.1. Inspection Layers Serve Different Goals

| Layer | Question | Examples |
|---|---|---|
| Upload validation | Is the request within bounds and matching the contract? | Body size, part count, upload permission |
| Type identification | What format is the actual content? | Magic bytes, parser format detection |
| Structural inspection | Is the file structurally valid and within limits? | PDF object count, ZIP entry count |
| Antivirus/malware scan | Are there known or suspicious malware indicators? | Signatures, heuristics, reputation |
| Sandbox/dynamic analysis | When opened in isolation, does the file behave dangerously? | Macro spawning processes, network activity |
| CDR/sanitization | Can active content be stripped to rebuild a safer version? | Rebuilding PDF, removing macros |
| Access control | Who may view, download, or process the file? | Owner, tenant, state, and permissions |

No single layer replaces all others. A file marked clean by antivirus can still be oversized, the wrong format, contain disallowed content, or belong to an object the caller lacks permission to access.

## 2. Designing the File Lifecycle: Quarantine First, Publish Later

Never store uploaded files directly into public directories or buckets and scan them afterward. Newly received files must go into a private quarantine area with no ordinary download path.

A sample lifecycle:

```mermaid
stateDiagram-v2
    [*] --> RECEIVING
    RECEIVING --> QUARANTINED: upload complete and object stored
    RECEIVING --> REJECTED: limit exceeded or invalid request
    QUARANTINED --> SCANNING: create scan job
    SCANNING --> CLEAN: all mandatory checks pass
    SCANNING --> REJECTED: malware or policy violation
    SCANNING --> REVIEW_REQUIRED: suspicious/inconclusive result
    SCANNING --> SCAN_FAILED: scanner error or timeout
    SCAN_FAILED --> SCANNING: bounded retry
    REVIEW_REQUIRED --> CLEAN: reviewer/policy approval
    REVIEW_REQUIRED --> REJECTED: reject
    CLEAN --> REVOKED: new detection or policy change
    CLEAN --> DELETED: retention deletion
    REJECTED --> DELETED: delete after evidence retention
```

State names can vary, but their semantics must be unambiguous:

| State | Meaning | Normal Download/Preview Allowed |
|---|---|---|
| `RECEIVING` | Receiving data, not yet complete | No |
| `QUARANTINED` | Stored privately, awaiting inspection | No |
| `SCANNING` | Scanner/inspector currently processing | No |
| `CLEAN` | Passed current inspection policies | Yes, after successful authorization |
| `REJECTED` | Malware detected or policy violated | No |
| `REVIEW_REQUIRED` | Unclear verdict or needs additional decision | No |
| `SCAN_FAILED` | No reliable result due to scanner error | No |
| `REVOKED` | Previously clean file revoked due to new alert/policy | No |
| `DELETED` | Deleted per retention | No |

**Never treat `SCAN_FAILED` as `CLEAN`.** A scanner failing to return a result does not mean the file is malware-free. If business continuity requires action, users may view the pending status or upload another file; mandatory checks must never be silently skipped.

### 2.1. State Transition Rules

Allow only explicitly defined transitions. For example:

- `QUARANTINED` transitions to `SCANNING` only when the scan job references the exact object version.
- `SCANNING` transitions to `CLEAN` only when every mandatory scanner/policy returns a valid passing result.
- `SCAN_FAILED` retries within limits; it never auto-transitions to `CLEAN` after retries are exhausted.
- `REVIEW_REQUIRED` can be approved only by an authorized role/workflow and must be audited.
- `CLEAN` transitions to `REVOKED` when new threat intelligence, scanner updates, or incidents identify that the file must be re-isolated.

Transitions should be updated atomically using version/state conditions so two workers cannot overwrite each other's outcomes. Record the reason, scanner version, policy version, timestamp, and inspected object digest.

## 3. Pre-Scanner Upload Checks

Upload endpoints must authenticate and authorize before allocating resources or creating objects. Minimum checks:

- Does the caller have permission to upload into the target object, folder, tenant, or workflow?
- Are file and part counts within limits?
- Are per-file and total request sizes within limits?
- Are filenames, paths, content dispositions, and metadata handled safely?
- Do content types and extensions align with the expected contract?
- Are storage quotas, concurrent uploads, and upload rates within limits?
- Did the upload time out or leave behind temporary multipart artifacts?

Enforce limits across layers: reverse proxy/gateway, web server, multipart parser, and application. Checking `Content-Length` alone is insufficient because requests may use streaming/chunked transfer or misreport length. Count actual bytes while streaming and stop immediately when limits are exceeded.

### 3.1. Filenames Are Untrusted Data

Never use client-supplied filenames directly as storage paths. Names like `../../config.yml`, names with control characters, cross-platform separators, or deceptive Unicode can cause path traversal, overwrites, or confusion in logs/UI.

Generate random object keys/internal IDs and store the original filename as sanitized display metadata. When returning filenames via `Content-Disposition`, encode according to standard and strip CR/LF and control characters; never allow filenames to cause header injection.

### 3.2. Client-Declared `Content-Type` Is Untrustworthy

A client-sent `Content-Type: image/png` header does not prove the body is PNG. A `.pdf` extension does not prove the content is PDF. These values are hints for cross-checking only.

Combine:

1. Business-driven file type allowlists.
2. Normalized extensions cross-checked against the expected type.
3. Magic bytes/file signatures for preliminary identification.
4. Specialized parsers verifying actual structure.
5. Content policies, such as disallowing macros, scripts, or embedded files.

Magic bytes are not final proof. A file can start with a valid signature yet carry appended payloads, polyglot contents, or structures interpreted differently by parsers. Inspect with an appropriate parser inside an isolated environment.

## 4. Antivirus Scanning: Capabilities and Limitations

Antivirus engines typically use multiple techniques:

- **Signature-based detection:** matches hashes/byte patterns against known malware.
- **Heuristic detection:** identifies suspicious structures or traits.
- **Reputation:** checks hashes/domains/certificates against threat intelligence sources.
- **Emulation/sandbox:** analyzes behavior when content is opened or executed in isolation.

Scan results are typically categorized as `clean`, `infected`, `suspicious`, `unsupported`, or `error`. Define explicit mappings into the application lifecycle.

Antivirus can miss novel malware, encrypted files, hidden payloads, unextracted nested content, or formats the scanner does not understand. A `clean` verdict means no detection under the engine/signatures/policy at scan time—not a guarantee of absolute safety.

### 4.1. Scanners Must Run in Isolation

Scanners and parsers process attacker-controlled input and can themselves contain vulnerabilities. Run scanners:

- In isolated containers/VMs or workloads with least privilege.
- Without direct access to business databases or unnecessary secrets.
- With restricted network egress; never allow uploaded files to make scanners reach internal networks.
- With caps on CPU, memory, disk, processes, file descriptors, and execution time.
- With files mounted read-only if the scanner does not require write access.
- With dedicated temporary directories cleaned up after each job.
- With scheduled engine/signature updates and version tracking.

Never open uploaded files on application servers "just to see if they open." If a sandbox must execute content, isolate it strictly, exclude real credentials, and control network access.

### 4.2. Scanner Version and Policy Version

Scan verdicts must be tied to:

- SHA-256 or digest of the scanned object.
- Object version/generation.
- Scanner engine and signature database versions.
- Policy/ruleset version.
- Start/completion timestamps.
- Verdict, reason, and detection type.

This metadata reveals which versions inspected a file, supports audits, and drives rescan decisions when threat intelligence or policies change. Never store scanner secrets or sensitive configuration details in verdict records.

## 5. Content Inspection by Actual Format

Content inspection verifies whether a file matches its expected format, has valid structure, and contains no prohibited content. Rules depend on file type and intended use.

| File Type | Content to Watch For | Suggested Checks |
|---|---|---|
| PNG/JPEG images | EXIF metadata, appended payloads, huge pixel dimensions | Decode with updated library, cap pixels/dimensions, strip unneeded metadata |
| SVG | Scripts, external references, event handlers, embedded HTML | Never inline on app origin; sanitize or rasterize |
| PDF | JavaScript, embedded files, launch actions, malformed structure | Parser/sandbox, active-content policy, CDR where appropriate |
| Office Open XML | Macros, external links, embedded OLE objects | Inspect macros/embedded objects, disallow `.docm`/`.xlsm` if unneeded |
| ZIP/TAR | Path traversal, symlinks, archive bombs, nested archives | Cap entries, depth, expanded bytes, and paths |
| HTML/XML | Scripts, external entities, remote resources | Safe parser, disable external entities/DTDs, sanitize per purpose |
| Audio/video | Codec/parser exploits, abnormal duration or dimensions | Decode in sandbox, cap duration/resolution |
| CSV | Formula injection when opened in spreadsheets | Escape/neutralize cells starting with `=`, `+`, `-`, `@` per export policy |

Do not attempt to "sanitize" every format with a generic regex. Use parsers/sanitizers designed for each format, keep them updated, and cap their resources.

### 5.1. Active Content and File Previews

SVG, HTML, PDF, and Office documents can contain active content or external references. If a file is previewed on the application's origin, malicious scripts or content can execute inside the application's trust context.

Risk reduction options:

- Disable previews for active-content types if unneeded.
- Rasterize or convert to safe representations using an isolated worker.
- Serve previews from a dedicated origin sharing no cookies/sessions with the main app.
- Use `Content-Disposition: attachment` for files not requiring inline display.
- Set `X-Content-Type-Options: nosniff` and an appropriate CSP on preview pages.
- Never let uploaded files dictate arbitrary response headers or content types.

`nosniff` is a supplemental layer, not a substitute for file type determination and content sanitization. Never inline untrusted HTML/SVG on an origin holding user sessions.

### 5.2. XML and Parser External Entities

If the system processes XML, configure parsers to disable external general entities, external parameter entities, and DTDs unless explicitly required. Otherwise, XML files can cause parsers to access local files or internal URLs (XXE/SSRF). Run parsers in a sandbox and limit node count, depth, text size, and runtime.

### 5.3. CSV and Formula Injection

CSVs do not typically hold macros like Office files, but values starting with `=`, `+`, `-`, or `@` may be interpreted as formulas when opened in spreadsheet applications. If an API generates CSVs from user input, enforce an export policy to neutralize formula injection; do not rely on files having passed antivirus.

## 6. Archive Bombs and Decompression Limits

Archives can be small at upload time yet expand into massive amounts of data. For example, a 5 MB ZIP can unpack into tens of gigabytes or hundreds of thousands of entries. If a scanner decompresses without bounds, it can exhaust CPU, RAM, disk, and worker capacity.

Enforce limits on:

- Input archive size.
- Total uncompressed size (expanded bytes).
- Number of entries/files.
- Nested archive depth.
- Maximum compression ratio or anomaly thresholds.
- Size of any single entry.
- Decompression and scan duration.
- Concurrent files processed.

Do not rely on compression ratio alone: an archive with a normal ratio can still have an excessive total expanded size. Count actual bytes during decompression and abort upon hitting any limit.

### 6.1. Zip Slip and Symlinks

Never extract entries by concatenating entry names directly onto the target directory. An entry like `../../app/config.yml` can write outside the temp directory (Zip Slip). Normalize paths, verify the final path stays inside the designated root, and reject absolute paths, traversals, drive prefixes, or unusual separators.

Handle symlinks safely per policy; never follow symlinks pointing outside the extraction directory. Create an isolated temp directory per job and prevent entries from overwriting other files or system files.

### 6.2. Encrypted or Password-Protected Archives

Scanners cannot inspect contents inside archives they cannot decrypt. Never treat password-protected archives as clean simply because the scanner found no malware. Depending on business rules, reject them, ask for unencrypted uploads via a secure channel, or route to `REVIEW_REQUIRED`. Never ask users to send passwords via logs or query strings.

## 7. Content Disarm and Reconstruction (CDR)

CDR creates a new version from permitted content, stripping or reconstructing components that could carry active content. For instance, the system can rebuild a PDF from rendered pages, strip macros from Office files, or rasterize images/SVGs.

CDR is useful when documents must be shared with users while minimizing risks from macros, scripts, embedded files, or metadata. However:

- CDR can alter formatting or strip functionality, digital signatures, forms, comments, or business metadata.
- CDR parsers/renderers also process untrusted files and require sandboxing.
- Output artifacts must be re-validated, since reconstruction can produce errors or retain unwanted content.
- Maintain a clear link between the original and sanitized artifacts via ID/version/hash.
- Never silently overwrite the original in quarantine if audits or investigations are needed.

A policy might keep originals in quarantine/restricted storage while moving sanitized artifacts to clean storage. Serve only approved artifacts on download. If the business requires access to originals, restrict it to specialized roles with auditing.

## 8. Preventing TOCTOU: Scan the Exact Object Being Used

TOCTOU (time-of-check to time-of-use) occurs when a file is scanned at one point in time, but the content downloaded or processed later differs. Example:

1. User uploads file A to object key `uploads/123`.
2. Scanner checks A and records status `CLEAN`.
3. The user or another API overwrites that object key with file B.
4. The download service checks only `CLEAN` status by key, then returns file B.

As a result, unscanned content is served under another file's verdict.

### 8.1. Bind Scan Verdicts to Version and Digest

Every upload should have an immutable object ID/version and a digest computed over actual bytes. Scan jobs reference the exact tuple:

```text
file_id = FILE-123
object_key = quarantine/tenant-7/FILE-123
object_version = generation-0042
sha256 = 8f...d2
```

Verdicts apply strictly to that object version and digest. On download, the storage layer must return the exact scanned version or a sanitized artifact with an explicit hash/version link. If the object changes, the old `CLEAN` verdict becomes invalid.

### 8.2. Immutable Objects and Conditional State Transitions

Prefer generating a new object key per upload, enabling versioning, or using storage APIs with generation/version IDs. Never let clients directly overwrite completed objects. Update states conditionally on version and state:

```sql
UPDATE uploaded_file
SET status = 'CLEAN',
    scanned_sha256 = :scannedHash,
    scanned_object_version = :scannedVersion,
    scanner_version = :scannerVersion,
    scanned_at = CURRENT_TIMESTAMP,
    row_version = row_version + 1
WHERE id = :fileId
  AND status = 'SCANNING'
  AND object_version = :scannedVersion
  AND sha256 = :scannedHash;
```

If the update does not affect exactly one record, the scan result is stale or the state changed; do not publish the file. Verify the hash was computed over the exact byte sequence the scanner actually read, rather than trusting client metadata.

### 8.3. Check State at Every Point of Use

Download endpoints are not the only place requiring `CLEAN` checks. Other consumers must check as well:

- Thumbnail/preview generators.
- OCR, indexing, and search pipelines.
- Document converters.
- Email attachments and exports.
- Batch processors, data imports, and downstream services.
- Webhooks or callbacks signaling file readiness.

A `QUARANTINED` file must not enter business pipelines merely because a worker has bucket read access. Every consumer must receive a stateful object reference and verify policy before processing.

## 9. Storage Isolation and Scanner Permissions

Separate storage into distinct zones:

| Zone | Purpose | Access Permissions |
|---|---|---|
| Quarantine | Holds newly uploaded/unscanned files | Upload service writes; scanner reads; no public/download access |
| Scanner workspace | Temporary analysis/extraction | Dedicated worker, resource limits, auto-cleaned |
| Clean storage | Stores policy-approved artifacts | Download/processors granted access by service identity |
| Rejected/restricted | Isolates evidence or files under investigation | Authorized security/ops roles, clear audit and retention |

Buckets/containers must be private by default. Never grant public ACLs to uploaded objects; avoid predictable URLs; never let users pick object keys. Scanners need only narrow API access to read quarantine and write verdicts/clean artifacts. Scanners do not need read access across all customer data or application secrets.

### 9.1. Presigned Upload URLs

A presigned URL grants scoped upload capability; it does not mean the file has been inspected or is eligible for download. Best practices:

- Generate a random object key tied to an authenticated upload session/file ID.
- Restrict URL lifetime, HTTP method, and exact bucket/key.
- Enforce size/checksum conditions if supported by the provider; still verify actual bytes post-upload.
- Never allow clients to upload directly into clean buckets.
- Never reuse URLs to overwrite already-scanned objects.
- After upload, backend verifies object version, size, and digest before scheduling a scan job.

### 9.2. Do Not Trust Scanner Callbacks Based Only on File ID

If a scanner invokes a callback or publishes an event, verify workload identity/mTLS or message signatures as designed. Callbacks must bind provider/scan job ID, object version, digest, and policy version. Never allow an external client to submit `status=CLEAN` to alter file status.

Callbacks must be idempotent, enforce valid state transitions, and reject results for outdated object versions. Audit scanner identity, job ID, and verdict.

## 10. Download and Preview Only After Approval

Download endpoints must simultaneously verify:

1. Caller is authenticated.
2. Caller has permissions for the file, tenant, and owner/share relationship.
3. Current file state is `CLEAN` or another policy-permitted state.
4. Object version/digest being served matches the scan verdict.
5. Content type and disposition come from server inspection, never client headers.
6. Permissions and state remain valid at URL issuance or stream start.

Example download response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Illustrative headers; filenames must be safely encoded. For sensitive data, `no-store` is preferable to shared caching. When issuing signed download URLs, make them short-lived, scoped to the exact object version, and generated only after authorization and scan-state checks; account for revocation if a file transitions to `REVOKED`.

### 10.1. Previews Differ from Downloads

Previews typically load content into a browser context, carrying higher risk than file downloads. Never preview unscanned files. For HTML/SVG or active-content types, prefer sanitization/rasterization and serve from an isolated origin sharing no cookies with the main app. Set CSP and `nosniff`; never let client-declared content types govern browser execution.

### 10.2. Previously Clean Files Can Be Revoked

A file previously marked `CLEAN` may need rescanning or transition to `REVOKED` when:

- Scanner signature updates detect newly identified malware.
- Policies change, such as prohibiting macros or previously accepted formats.
- An incident implicates a hash/file family.
- A scanner bug is discovered or a prior verdict was bound to the wrong object version.

The system should be able to locate files by hash, identify copies and downstream artifacts, revoke signed URLs where possible, and block subsequent access.

## 11. Synchronous or Asynchronous?

Scanning files can take time, especially for archives, complex PDFs, or sandboxes. Choose the model based on UX and risk profile.

| Model | How It Works | Best Suited For |
|---|---|---|
| Synchronous | API holds the request until scanning completes | Small files, fast scanners, predictable timeouts |
| Asynchronous | Upload stores to quarantine, returns `202 Accepted`, worker scans later | Large files, multi-parser pipelines, or sandboxes |
| Hybrid | Fast synchronous checks, deep asynchronous inspection | Early feedback needed alongside deep analysis |

With async, the response can return:

```http
HTTP/1.1 202 Accepted
Location: /api/files/FILE-123/status
Retry-After: 3
Content-Type: application/json

{
  "fileId": "FILE-123",
  "status": "QUARANTINED",
  "statusUrl": "/api/files/FILE-123/status"
}
```

Clients can poll status or receive notifications when scanning completes. Status endpoints return only necessary metadata; never expose storage keys, scanner internals, or quarantine paths.

### 11.1. Never Fall Back to Unscanned When the Scanner Fails

If the scanner times out or is unavailable:

- Keep the file in `SCAN_FAILED` or `QUARANTINED`.
- Retry within bounds using backoff and a dead-letter queue for unprocessable jobs.
- Present a pending status or temporary error to the caller.
- Alert when queue age, failure rates, or scanner capacity cross thresholds.
- Never issue signed download URLs or route files to downstream processors.

Failing closed on file usage means never serving uninspected content. That does not necessarily require rejecting all uploads; files can be ingested into quarantine and processed once the scanner recovers.

### 11.2. Retries and Job Idempotency

Scan jobs require stable IDs, object versions/hashes, policy versions, and states. Retrying the same job must not produce duplicate clean artifacts or side effects. Workers must handle duplicate messages, timeouts occurring after scanning completes but before ack, and late callbacks.

If scanner runs yield conflicting results, record history and apply clear policy; never let a later worker silently overwrite a `REJECTED` verdict with `CLEAN` without a review process.

## 12. Spring Boot Upload Processing Example

Example controller accepting files into quarantine and enqueueing scan jobs without immediately serving them:

```java
@PostMapping(path = "/api/files", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<UploadAcceptedResponse> upload(
        @RequestPart("file") MultipartFile file,
        @AuthenticationPrincipal ApiPrincipal principal) throws IOException {

    authorizationService.requireCanUpload(principal);

    if (file.isEmpty() || file.getSize() > MAX_UPLOAD_BYTES) {
        throw new InvalidUploadException();
    }

    UploadReceipt receipt = quarantineStorage.storeNewObject(
            principal.tenantId(),
            file.getInputStream(),
            MAX_UPLOAD_BYTES);

    scanJobService.enqueue(
            receipt.fileId(),
            receipt.objectVersion(),
            receipt.sha256());

    return ResponseEntity.accepted().body(
            new UploadAcceptedResponse(receipt.fileId(), "QUARANTINED"));
}
```

This is an illustrative skeleton. In production:

- `MultipartFile.getSize()` does not replace streaming byte counting; storage services must abort when exceeding real limits.
- Client-supplied filenames and MIME types are untrusted metadata; object keys are server-generated.
- `storeNewObject` must write a private quarantine object and return the version/digest computed over stored bytes.
- Recording DB metadata and enqueueing jobs requires an outbox or consistency mechanism to avoid saving objects whose scan jobs are lost.
- Enforce quotas, concurrent upload limits, timeouts, and per-object/tenant permissions.
- Never allow other endpoints to read quarantine objects.

### 12.1. Worker Conditional Verdict Updates

```java
ScanResult result = scanner.inspect(
        quarantineStorage.openReadOnly(job.objectKey(), job.objectVersion()),
        scanLimits);

if (result.isClean()) {
    fileRepository.markCleanIfUnchanged(
            job.fileId(),
            job.objectVersion(),
            job.sha256(),
            result.engineVersion(),
            result.policyVersion());
} else if (result.isMalicious()) {
    fileRepository.markRejectedIfUnchanged(
            job.fileId(), job.objectVersion(), job.sha256(), result.reasonCode());
} else {
    fileRepository.markReviewOrFailedIfUnchanged(
            job.fileId(), job.objectVersion(), job.sha256(), result.reasonCode());
}
```

`mark...IfUnchanged` must update conditionally on state/version/hash and verify affected row counts. If the object version no longer matches, the verdict must not publish the file. Scanner output must be authenticated from a trusted workload; never accept scan results from user requests.

## 13. Handling False Positives, False Negatives, and Review Requests

A scanner may flag a legitimate file as suspicious (false positive), or miss malware (false negative). Establish a clear process:

- Structured reason codes and severity levels, not free-form message strings alone.
- Role-restricted, audited review channels.
- Prevent uploaders from self-approving their own files where separation of duties applies.
- Never allowlist solely by filename or extension.
- If allowlisting by hash, restrict strictly to the exact digest, file type, tenant/use case, and approved expiration.
- Rescan when engines/policies change or new threat intelligence arrives.
- Retain evidence per retention policy and restrict access to suspected files.

Never automatically bypass a malware detection simply because a user claims a file is urgent. Any exception requires an owner, justification, scope, expiry, compensating controls, and audited approval. For risky files, a safer option may be asking the sender for an alternative clean version or using a controlled exchange channel.

## 14. Observability and Incident Response

Track metrics:

- Uploaded file counts, bytes, and distribution by type/environment/tenant.
- Rates of `CLEAN`, `REJECTED`, `REVIEW_REQUIRED`, and `SCAN_FAILED`.
- Scan latency p50/p95/p99 and queue age.
- Scanner availability, engine/signature age, and parser errors.
- Archive expanded bytes, entry counts, and jobs aborted by limits.
- Files `REVOKED` after publication.
- Downloads/previews blocked due to non-clean state.
- Scanner callbacks failing version/hash checks or attempting invalid transitions.

Audit/logs should capture file ID, object version, digest, uploader/tenant, scanner job ID, engine/policy version, verdict, and request ID. Never log file contents, tokens, secrets, or unnecessary personal data. Digests can be sensitive correlatable data; restrict access accordingly.

When a previously clean file is later identified as malicious:

1. Transition affected objects to `REVOKED` or quarantine.
2. Block downloads, previews, and downstream processing.
3. Locate duplicates by hash and identify recipients/consumers that accessed them.
4. Revoke signed URLs or access credentials where possible.
5. Rescan with updated engines/policies.
6. Investigate scanner versions, TOCTOU flaws, or storage paths.
7. Notify per incident procedures and preserve controlled evidence.
8. Add regression tests for any discovered leakage path.

## 15. Security Testing for Uploads and Inspection

| Scenario | Test Method | Expected Result |
|---|---|---|
| Valid file | Upload allowlisted file | Quarantined, scanned, published only after clean verdict |
| Spoofed extension/MIME | Rename executable to `.pdf`, declare `image/png` | Type inspection detects mismatch and rejects/reviews |
| EICAR test file | Use standard test signature in test env | Scanner detects and blocks publication |
| Malformed file | Corrupted PDF/image/XML structure | Parser rejects inside sandbox without crashing service |
| Macro/active content | Document with macros or SVG scripts | Policy detects, rejects, or applies CDR per rules |
| ZIP bomb | Archive with huge expanded size | Aborted by expanded-byte/time/entry limits |
| Zip Slip | Entry containing `../` or absolute path | Does not write outside workspace |
| Encrypted archive | Uninspectable file | `REVIEW_REQUIRED` or rejected per policy |
| Oversized body | Stream exceeding limit | Read stops and multipart/temp objects are cleaned up |
| Scanner timeout | Simulate unresponsive scanner | File stays quarantined/failed; cannot be downloaded |
| Spoofed scanner callback | Send `CLEAN` callback from untrusted caller | Rejected |
| TOCTOU overwrite | Replace object after scan | Version/hash mismatch blocks publish/download |
| Duplicate scan event | Deliver same job multiple times | Idempotent outcome without duplicate side effects |
| Revoked file | Transition `CLEAN` to `REVOKED` | Downloads/previews/new signed URLs are blocked |
| Cross-tenant access | Tenant A user guesses Tenant B file ID | Metadata and contents remain undisclosed |
| Cache/preview | Request preview while file is not clean | Preview is neither generated nor served |

### 15.1. Testing with EICAR and Sample Data

EICAR is a harmless test string designed to verify antivirus responses without real malware. Use test samples only per scanner guidelines in controlled test environments; never place real malware samples in production systems. Tests must verify the file never transitions to `CLEAN`, generates no previews, and cannot be downloaded.

### 15.2. Testing Every Access Path

Do not test only the main upload/download endpoints. Check thumbnails, OCR, search indexes, exports, email attachments, admin endpoints, direct object URLs, CDNs, and signed URLs. A single secondary path bypassing scan status can undermine the entire quarantine lifecycle.

## 16. Pre-Release Checklist

- [ ] Newly uploaded files always land in private quarantine.
- [ ] Upload authorization, size, counts, quotas, and timeouts are enforced across layers.
- [ ] Object keys are server-generated; client filenames are sanitized metadata only.
- [ ] `Content-Type`/extensions are never treated as proof of format.
- [ ] Magic bytes are combined with parsers and content policies.
- [ ] Antivirus engines and signature databases are kept updated and version-tracked.
- [ ] Scanners/parsers run isolated, least-privileged, and resource-bounded.
- [ ] Archives cap expanded size, entry count, depth, ratio, and duration.
- [ ] XML/HTML/SVG/PDF/Office formats have dedicated active-content policies.
- [ ] CDR outputs are re-validated and linked to originals via hash/version.
- [ ] Scan verdicts bind to immutable object versions and digests.
- [ ] Scanner errors/timeouts never transition to `CLEAN`.
- [ ] Every download, preview, export, and downstream consumer checks current status.
- [ ] Signed URLs are issued only after authorization and scan-state checks, with scoped TTLs.
- [ ] Scanner callbacks enforce authentication, integrity, idempotency, and transition validation.
- [ ] Processes exist for false positives, revocation, rescanning, and incident response.
- [ ] Tests cover EICAR, spoofed formats, archive bombs, Zip Slip, TOCTOU, and cross-tenant access.

## Conclusion

Virus scanning and content inspection are essential layers in the file ingestion pipeline, but verdicts are meaningful only when bound to the exact content and enforced across every point of use. Route newly uploaded files into quarantine, verify format and structure, scan inside isolated environments, bound archives and parsers, and publish only when policies pass. Bind verdicts to object versions and digests to defeat TOCTOU; if a scanner fails or yields inconclusive results, keep files isolated. Downloads, previews, and downstream processing must still enforce object permissions and current state. This approach reduces malware exposure and enables revoking files whenever threats or policies evolve.
