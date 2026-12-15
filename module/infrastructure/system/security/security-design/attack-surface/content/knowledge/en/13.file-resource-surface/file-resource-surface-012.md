# CDR and antivirus boundary: inventorying and protecting file processing boundaries

**Content Disarm and Reconstruction (CDR)** is a file-processing technique that parses structure, strips potentially risky elements, and reconstructs a new file copy in a supported format. **Antivirus (AV) scanning** inspects files for known malware or suspicious indicators using signatures, heuristics, behavioral analysis, or sandboxing. Both mechanisms are frequently combined in file intake pipelines, yet they solve distinct problems.

In attack surface management, the **CDR and antivirus boundary** is the trust boundary separating unverified files from inspected, permitted content. This boundary may sit at upload gateways, quarantine zones, malware scanning services, CDR workers, object storage, document sharing systems, or file-processing pipelines. Inventorying must pinpoint where files enter, who can access each state, which tools inspect files, how verdicts are decided, and which copy reaches downstream systems.

No antivirus result absolutely proves a file is safe. Nor can CDR guarantee removing every risk across every format. Therefore, coordinate file type checks, resource caps, quarantine, AV, content-aware CDR, output validation, access controls, and lifecycle tracking. Only files meeting system policy should move into user-facing or business-processing zones.

## 1. Distinguishing antivirus scanning and CDR

AV scanning searches files for malware indicators or dangerous behaviors. Tools may rely on known signatures, heuristics, reputation, machine learning, emulation, or sandboxing. Results typically indicate whether a file triggered a detection, showed no detection, or could not be concluded under the engine and datasets active at scan time.

CDR focuses on regenerating content under a permitted structure. For example, for an office document, a system may extract essential text and images to construct a fresh document while stripping macros, embedded objects, scripts, links, or disallowed components. For PDFs, a CDR solution may rebuild pages or parsed content per policy. Capabilities depend on format and product.

| Mechanism | Objective | Common Outcomes | Limitations to Understand |
|---|---|---|---|
| Antivirus scan | Detect malware or suspicious indicators | Clean/no detection, detected, suspicious, error, or unknown | Can miss novel malware, variants, or formats unsupported by engine |
| CDR | Strip disallowed elements and rebuild content | A fresh file copy conforming to reconstruction policy | May drop features, alter formatting, or fail to support all structures |
| File type validation | Identify actual format and permitted file types | File type identification result | Does not prove absence of malware |
| Sandbox analysis | Observe behavior when opening/running files in isolation | Behavioral indicators and verdict | May not trigger all behaviors; requires bounding and protecting the sandbox |

AV does not replace CDR when an organization wants active content stripped from documents. CDR does not replace AV when detecting known malware or dangerous payloads in formats that cannot be reconstructed. Depending on sensitivity and file type, use one or both alongside complementary controls.

## 2. Why is a dedicated trust boundary needed for files?

Files sent by users or external systems are untrusted data, even when names, extensions, or senders look legitimate. A document can hold macros, scripts, embedded files, external links, embedded objects, sensitive metadata, or malformed structures. Parsers, previewers, converters, and renderers must all read data that may be intentionally crafted to trigger parser flaws.

If files land in public storage or are processed immediately by business workers upon upload, uninspected content can traverse multiple systems before an issue is noticed. A safe workflow separates states clearly:

- **Untrusted:** newly received file, uninspected.
- **Quarantined:** stored separately, not distributed or processed by business workflows.
- **Under analysis:** AV, parsers, or CDR actively processing inside bounded environments.
- **Rejected/blocked:** policy violation, positive detection, or cannot be safely processed.
- **Released/approved:** specific file version meeting conditions and cleared to move to serving zones.
- **Revoked:** previously released file revoked after a new verdict or incident finding.

Separating states prevents a common race condition where uploaded files can be opened or shared before scanning completes. Simply recording "submitted for scanning" does not mean the file is approved.

## 3. Mapping the file processing flow

A typical pipeline places incoming files in quarantine, verifies type and size, runs AV, applies CDR for in-scope formats, rescans the reconstructed copy, and then releases. Exact steps may vary by policy, yet there must be an explicit decision gate before files leave the untrusted zone.

```mermaid
flowchart TD
    A[Client / partner / integration] --> B[Upload gateway]
    B --> C[Quarantine storage]
    C --> D[Type, size and archive validation]
    D --> E[Antivirus / sandbox scan]
    E --> F{Verdict and file class}
    F -->|Detected / unsupported / error| X[Block or manual review]
    F -->|Allowed for CDR| G[Isolated CDR worker]
    F -->|No CDR required| H[Policy decision]
    G --> I[Reconstruct output]
    I --> J[Validate output and rescan]
    J --> H
    H -->|Approved| K[Clean storage]
    H -->|Rejected / inconclusive| X
    K --> L[Preview / download / downstream]
    X --> M[Audit, alert and retention cleanup]
```

Every arrow needs a technical identity, access permissions, reference ID, state, and evidence. Quarantine storage and clean storage should have separate permissions, namespaces, or bucket policies. If sharing object storage, separate prefixes, roles, policies, and access paths so applications cannot read unapproved files.

### 3.1. Boundaries to identify

| Boundary | Assets or Components | Control Question |
|---|---|---|
| Client to upload gateway | Browser, mobile app, partner, API | Who can upload and are requests bounded? |
| Gateway to quarantine | Upload service, object storage | Are files stored separately with immutable IDs? |
| Quarantine to AV | Scanner service, scan worker | Which workers read files and do they have egress? |
| AV to CDR | Verdict and file classification | Do only permitted file types enter CDR? |
| CDR to output validation | Parser, converter, reconstructed file | Is output structurally verified and rescanned? |
| Decision to clean storage | Policy engine, release service | Is only the exact hash/version released? |
| Clean storage to consumer | Previewer, downloader, ETL, SaaS | Do consumers read only approved versions? |
| Scanner/CDR to operations | Logs, metrics, audit, alerts | Are outcomes traceable without leaking data? |

## 4. Inventorying file intake points and asset types

The inventory must cover every file source, not only website upload forms. Files can arrive via email gateways, SFTP, object storage events, webhooks, mobile apps, SaaS connectors, batch jobs, or manual admin uploads.

| Source | Examples | Verification Points |
|---|---|---|
| Web/mobile upload | Avatars, records, customer documents | Authentication, authorization, CSRF, quotas, and file types |
| API | Multipart uploads or file bodies | Token scope, tenant, request limits, and idempotency |
| Email | Attachments sent to business mailboxes | Sender trust, mail gateway, archive, and macro policies |
| SFTP/file exchange | Partners submitting statements or contracts | SSH keys, dedicated dirs, file naming, and integrity |
| Cloud storage events | Files written into buckets/containers | Event authenticity, bucket policies, and object versions |
| SaaS connectors | Files synced from CRM or document platforms | OAuth scopes, tenant mapping, and provenance |
| Batch/ETL | Periodically ingested files from other systems | Service identity, schedules, retries, and duplicate handling |
| Admin tooling | Admins uploading templates or configs | Privileged access, approvals, and auditing |

For each source, record accepted formats, data types, sensitivity classifications, expected volumes, senders, tenants, consumers, and processing SLAs. Never use sender trust level to skip file checks; partner or internal accounts can also be compromised.

## 5. Validating file types prior to analysis

Client-sent extensions, filenames, and MIME types can be incorrect or spoofed. They serve as initial hints but cannot determine parsers or processing policies.

Combine:

- **Extension allowlist:** accept only extensions needed by the function.
- **MIME type:** compare declared type against expected type; do not trust client-supplied values.
- **Magic bytes/signatures:** detect formats from content via appropriate libraries.
- **Structural parsing:** verify the file matches the valid structure of the declared format.
- **Business validation:** verify size, page count, resolution, data fields, and intended use.

Do not try to handle every format through one generic parser. Constrain file types to business requirements. For instance, an avatar feature may accept only specific supported raster image formats and re-encode them into a standard format; it never needs office documents, archives, or executables.

### 5.1. Polyglot files and ambiguous formats

A file may have mismatched extension, MIME type, and structural content. Some formats also support multiple interpretations or trailing data. If parsers, antivirus, and consumers identify formats differently, one stage might assess the file as low risk while another interprets it differently.

For ambiguously identified files, unsupported formats, or inconclusive parses, policy should reject or route to manual review. Never pick parsers solely by extension, and never release a file merely because one scanner reported no malware.

### 5.2. Filenames and storage paths

Submitter-supplied filenames must not be used directly as storage paths or unique object names. Generate internal IDs, normalize display names, and store metadata separately. Block path traversal, control characters, and confusing names in logs or UIs.

When extracting archives, never trust paths inside the archive. Prevent writes outside the target directory, handle symlinks/hard links per policy, and disallow archives from setting absolute paths. Extracted files must pass through validation and scanning like new objects.

## 6. Antivirus scanning and interpreting verdicts

Antivirus engines detect known malware samples via signatures, heuristic analysis, or behavior. Outcomes depend on engine, version, signature set, configuration, file type, and the scanner's extraction/parsing capability.

Common verdicts:

| Verdict | Operational Meaning | Recommended Action |
|---|---|---|
| Clean / no detection | No threat detected under current engine and config | Proceed only if all other policy checks pass |
| Detected | Malware indicators or prohibited signatures found | Block, quarantine, and handle per incident policy |
| Suspicious / heuristic | Anomalous indicators without definitive match | Hold in quarantine, analyze further, or manual review |
| Unsupported | Engine cannot parse the format or component | Reject or use an approved alternative workflow |
| Error / timeout | Scanner failed to complete inspection | Do not mark clean; hold and bounded-retry or review |
| Password-protected | Encrypted content cannot be inspected without key | Apply dedicated policy; never auto-skip scan |

"No detection" does not mean "free of malware." Files can contain parser exploits, unrecognized payloads, dormant malicious macros, or scanner-unsupported components. Record engine, version, signature timestamp, and scan scope so verdicts are interpreted accurately.

### 6.1. Protecting antivirus services

Scanners also read untrusted data and can contain complex parsers. Therefore:

- Update engines and signatures per patch management workflows.
- Run scanners inside isolated workers/containers without system admin rights.
- Restrict filesystem, network egress, CPU, RAM, duration, and concurrency.
- Deny scanners access to unneeded secrets or production data.
- Authenticate service-to-service calls and restrict who can submit jobs or read verdicts.
- Monitor crashes, timeouts, queue backlogs, signature age, and parser errors.
- Plan for engine failures, license expirations, or update failures.

### 6.2. Sandboxes and behavioral analysis

Sandboxes observe file behavior in controlled environments, yet are not absolute proof. Samples may withhold malicious behavior during observation or when environment checks fail. Sandboxes require network, privilege, duration, and cross-system interaction limits.

Never use sandboxes as an excuse to open suspect files on real workstations. For deep analysis, use dedicated controlled environments and incident response procedures.

## 7. Content Disarm and Reconstruction

CDR parses supported formats, selects permitted content elements, strips disallowed elements, and builds a fresh file. The goal is preserving business utility while reducing active content or unnecessary structures.

### 7.1. Elements that may be stripped

Depending on format and policy, CDR may strip or normalize:

- Macros and document script content.
- Embedded objects, OLE objects, or nested attachments.
- External links or references to unpermitted resources.
- Actions, launch behaviors, forms, or interactive content in PDFs.
- Metadata, comments, revision histories, or hidden content.
- Unsupported components or structures outside permitted profiles.

Not every CDR product handles every element type. The inventory must document file types, profiles, retained features, stripped features, and fallback behavior when full reconstruction fails.

### 7.2. Format examples

| Format | Retainable Content | Elements to Consider Stripping or Normalizing |
|---|---|---|
| DOCX/XLSX/PPTX | Text, tables, images, and essential layout | Macros, embedded objects, external links, comments, revisions, and hidden content |
| PDF | Text, pages, and images | JavaScript, actions, launch, embedded files, forms, or interactive features per policy |
| RTF | Text and basic formatting | Embedded objects, unnecessary control words, and unsupported content |
| Email attachment | Permitted document content | Nested attachments, macros, links, and metadata per policy |
| Image | Decoded pixels or imagery | Sensitive metadata, profiles, or unnecessary appended data |

For images, re-encoding through an updated library strips some metadata and ancillary structures. However, image decoders remain parsers handling untrusted data and must be isolated with size, resolution, and duration limits.

### 7.3. Impact on business integrity

CDR can alter layouts, fonts, formulas, digital signatures, comments, links, form fields, or dynamic content. A reconstructed document may lose digital signatures or legal evidentiary properties of the original. Therefore, distinguish:

- Originals retained for evidence, reconciliation, or compliance storage.
- Processed copies used for previews, sharing, or business workflows.
- Metadata recording relationships between originals and reconstructed copies.

Never silently overwrite originals in processes requiring legal retention or integrity. When users receive sanitized copies, the UI should indicate the content may have been reconstructed and certain features may have been removed.

## 8. AV and CDR ordering, and output validation

There is no single order fitting all formats and products. A common pattern scans the original, runs CDR on supported formats, inspects output structure, and rescans the reconstructed copy. Policies may require extra scans after extraction or conversion.

Key assurances:

1. Original file is identified and saved to quarantine.
2. AV scans the original under the matching profile.
3. If verdict is `detected`, `suspicious`, or `error`, never release automatically.
4. Route only eligible formats to isolated CDR workers.
5. CDR writes a new output object; never overwrite the original.
6. Inspect output type, structure, size, and metadata.
7. Rescan the output via AV or appropriate verification steps.
8. Policy engine decides release based on the hash/version of the exact inspected object.
9. Only clean storage or download services may serve approved copies.

CDR does not guarantee malware-free outputs. Parser bugs, misconfigurations, or retained components can still pose risks. Output AV scanning adds another layer, while output validation and policy gating remain essential.

### 8.1. Do not confuse verdicts between original and reconstructed copies

Each file copy must carry a distinct identifier and hash. A `clean` verdict on the original does not automatically transfer to the CDR output; conversely, a clean output does not mean the original can be released. Record object ID, SHA-256 or suitable digest, scanner version, CDR profile, and inspection timestamp.

### 8.2. Handling formats unsupported by CDR

If a format is unsupported, do not default to passing it straight into clean storage. Depending on risk level and purpose, reject it, hold in quarantine, request an alternative format, or route to controlled manual review. Exempting CDR requires explicit policy approval and defined compensating controls.

## 9. Archives, nested files, and resource limits

Archives like ZIP or other compressed formats can hold many files, nested archives, or decompressed sizes vastly exceeding original size. Scanners may fail to analyze fully when hitting limits or encountering encrypted entries.

Limits to document:

- Maximum upload size.
- Total decompressed size.
- Entry count and nested archive depth.
- Maximum size per entry.
- Compression ratio and extraction duration.
- Number of files routed to scanners/CDR.
- Worker CPU, RAM, timeouts, and concurrency.
- Rules for encrypted archives or unreadable entries.

Never extract into shared directories or archive-chosen paths. Use dedicated temporary directories, enforce quotas, check normalized paths, and block symlinks from writing outside permitted zones. Every extracted entry must undergo identification and scanning per policy; an archive verdict does not automatically cover all entries unless the scanner confirms full analysis.

For password-protected archives, never pass passwords via logs or unprotected channels. Support password submission workflows only with business justification and approved mechanisms. If contents cannot be inspected, mark status as `unknown`/`unsupported` rather than `clean`.

## 10. Quarantine, states, and access permissions

Quarantine holds unapproved files. Files here must never be previewed by production parsers, shared via public URLs, emailed, or processed by ordinary business workflows.

### 10.1. Permissions by state

| State | End Users | Scanner/CDR | Operations/Security |
|---|---|---|---|
| Untrusted/quarantined | Cannot download or preview | Read access per authenticated job | Can view metadata and handle per privileges |
| Under analysis | Not yet usable | Access strictly to specific object/version | Track status and errors |
| Rejected | Unusable | Read-only during controlled investigations | Can review, handle incidents, and manage retention |
| Approved/clean | Accessible per business ACL | No write access needed | Can revoke or rescan per policy |
| Revoked | No new downloads or shares | Can rescan if needed | Investigated and revocation managed |

Download applications must check current server-side state. Never rely solely on previously issued URLs; signed URLs must be short-lived, revocable by design, and point only to approved objects. If a file is revoked after link issuance, block new link generation and minimize remaining lifetime of existing links.

### 10.2. Never preview unverified files

Previewers, thumbnail generators, PDF renderers, and document converters all parse files. If run before AV/CDR or using broadly privileged shared workers, they become parser-attack vectors. Preview only approved versions or use isolated, restricted preview environments per policy.

### 10.3. Quarantine retention and privacy

Quarantined files can hold personal data or confidential info. Restrict human access, encrypt at rest, audit access, set retention windows, and delete securely. When suspect files must be kept as evidence, use separate incident/legal-hold workflows rather than extending default retention for all files.

## 11. Fail-open vs. fail-closed decisions

When AV/CDR is unavailable, systems need explicit policy. If a scanner times out yet the application still permits downloads, the inspection boundary is bypassed.

| Scenario | Common Safe Behavior | Exception Requiring Approval |
|---|---|---|
| AV detects malware | Block and quarantine | Never release in normal flows |
| AV timeout or error | Hold in quarantine, bounded retry | Never auto-mark clean |
| CDR fails on CDR-mandatory format | Do not release original; hold or reject | Exempt only with explicit alternative controls |
| Unsupported format | Reject or manual review | Exception workflow per data type and consumer |
| Prolonged scanner outage | Pause processing or accept into quota-limited quarantine | Communicate SLA and bound queue depth |
| Clean storage unavailable | Do not release from quarantine | Can hold jobs queued and retry |

Fail-closed behavior for unverified file release suits sensitive data and high-impact actions. To preserve availability, systems may continue accepting uploads into quota-capped quarantine while reporting a pending status. This is not fail-open, because files remain unusable.

If business requires exceptions, define file type, approver, consumer, expiration, compensating controls, and audits. Never create a global "skip scan" flag shared across all users or integrations.

## 12. Preventing TOCTOU and ensuring the exact tested version is released

TOCTOU (time-of-check to time-of-use) occurs when the inspected object differs from the object later consumed. For example, a scanner checks an object at a key, then a new upload overwrites that key before download. The old verdict no longer matches the served content.

Measures to consider:

- Generate immutable object IDs or enable object versioning; never reuse keys to swap content.
- Compute hashes over actual received bytes and record hashes for every CDR output.
- Bind verdicts to object ID, version ID, hash, scanner version, and policy version.
- At release, verify object version/hash still matches the approved copy.
- Separate upload, scan, CDR, approval, and download permissions; prevent clients from altering verdict metadata.
- Allow only the policy/release service to transition state to `approved`.
- Disallow overwriting clean objects under existing published IDs or URLs.
- If an object changes or is re-converted, require a fresh scan and approval cycle.

Never rely solely on filename, timestamp, or client-provided checksums. Compute hashes server-side from actual content, and protect verdict metadata from unauthorized edits.

## 13. Logging, auditing, and operational monitoring

Audits must show which file arrived, who sent it, which tool versions processed it, the verdict, and which version was released. Do not store full file contents in logs.

Information to record:

- File/object ID, hash, version, and intake source.
- User/service identity, tenant, and upload timestamp.
- Detected file type, size, page count, or entry count per format.
- Scanner engine/version, signature timestamp, and scan profile.
- Verdict, error codes, processing time, and applied limits.
- CDR engine/version, profile, reconstruction outcome, and output hash.
- Output validation and rescan outcomes.
- Policy version, release/reject decision, and exception approver.
- Consumers or workflows receiving the approved copy.

Never log tokens, archive passwords, document contents, or full personal data in regular logs. Apply minimal metadata, redaction, access control, retention, and integrity protection. When originals or excerpts must be kept for investigations, use dedicated repositories and approval workflows.

Useful metrics and alerts:

- Percentage of uploads in `pending`/`quarantine` and age of oldest job.
- Counts of `detected`, `suspicious`, `unsupported`, and scanner error verdicts.
- Scan/CDR p95/p99 latency and queue backlogs.
- Signature age and engine update timestamps.
- Count of files unsupported by CDR or unextractable.
- Release rejections caused by hash/version mismatches.
- Count and expirations of AV/CDR-skip exceptions.
- Files revoked after prior release.
- Percentage of files processed under profiles matching their data classification.

## 14. Scoped CDR and antivirus boundary testing

Testing must use approved environments, tenants, file classes, and accounts. Never upload real malware into production or send suspect files to users. Prefer vendor test suites, harmless test files, and organization-managed fixtures.

Appropriate verification steps:

1. Verify uploads always land in quarantine with no public download path prior to approval.
2. Confirm file types are detected from content rather than client extension or MIME alone.
3. Test AV verdicts (`clean`, `detected`, `unsupported`, `error`, `timeout`) using approved fixtures.
4. Confirm CDR runs strictly on configured file types and profiles.
5. Compare originals with reconstructed outputs to confirm disallowed items are stripped while needed content remains usable.
6. Verify output validation and AV rescanning target the exact CDR output hash.
7. Simulate scanner/CDR unavailability to confirm files stay in quarantine.
8. Test archive limits, nested files, password-protected archives, and decompressed size in a lab.
9. Verify object versions/hashes cannot be swapped post-verdict while retaining `approved` state.
10. Verify preview/download permissions and link revocation when files are revoked.
11. Audit logs and alerts to ensure no content or secrets leak.
12. Test cleanup, retention, and false-positive handling workflows.

Vendor standard test files or harmless AV test strings like EICAR may be used in controlled lab environments to verify verdict routing. Never use real malware or exceed scanner limits in production. For CDR, use fixture documents holding harmless sample elements and verify reconstructed outputs against policy profiles.

## 15. Prioritizing findings and remediation

| Finding | Potential Impact | Initial Remediation |
|---|---|---|
| Files downloadable before scan finishes | Unverified content gets used | Hold in quarantine until policy decides release |
| Scanner errors treated as `clean` | Uninspected files get released | Separate `error`/`unknown` from `clean` and hold |
| CDR applied only by extension | Real format may mismatch expected parser | Combine signatures, structural parsing, and allowlist |
| CDR output not re-verified | Reconstruction bugs or leftover items enter clean zone | Validate and rescan output copy |
| Scanner and consumer handle different object versions | Verdict decoupled from consumed content | Immutable object versions, hashes, and release checks |
| Unbounded archive extraction | Resource exhaustion or file traversal | Cap entries, depth, expanded size, and paths |
| Password-protected files marked `clean` | Uninspectable content bypassed | Mark `unknown` and apply separate policy |
| Previewers open quarantined files | Untrusted parsers run prior to checks | Block previews or use isolated environments |
| Quarantine and clean storage share broad rights | Users or services read unapproved files | Separate buckets/prefixes, IAM roles, and download policy |
| AV/CDR workers hold broad network or filesystem rights | Parser flaws compromise other systems | Sandboxing, least privilege, egress caps, and resource limits |
| Missing scanner/profile/version records | Cannot explain or reproduce verdicts | Record inspection metadata and policy version |
| Scan-skip exceptions lack owners/expirations | Bypasses become permanent defaults | Approval, scope, expiry, and auditing per exception |

Prioritize high for files capable of triggering parsers, documents carrying macros or active content, archives from unclear sources, files consumed by privileged workflows, and any path releasing files before verdicts. Risk also depends on consumers: a file auto-opened on a server has a different impact profile than one merely stored and manually downloaded.

## 16. Example CDR and antivirus boundary record

The example below describes an office document intake flow using AV scanning, CDR reconstruction, and releasing a fresh copy. Values illustrate inventory structure only.

```yaml
file_security_boundary:
  id: FILE-CDR-AV-001
  service: customer-document-service
  source:
    channel: authenticated-web-upload
    accepted_types:
      - application/pdf
      - application/vnd.openxmlformats-officedocument.wordprocessingml.document
  storage:
    quarantine: isolated-quarantine-bucket
    clean: approved-document-bucket
    object_versioning: enabled
    overwrite: prohibited
  validation:
    extension_allowlist: enabled
    content_signature: required
    structural_parse: required
    max_file_size: policy-defined
    archive_limits: policy-defined
  antivirus:
    engine: managed-av-service
    signature_freshness: policy-defined
    verdicts:
      detected: block
      suspicious: quarantine-review
      unsupported: reject-or-review
      error: hold-and-retry
  cdr:
    enabled_for:
      - application/pdf
      - office-open-xml
    profile: document-safe-reconstruction
    worker_isolation: restricted-container
    network_egress: disabled-by-default
  output_validation:
    type_and_structure: required
    antivirus_rescan: required
    hash_binding: required
  release:
    decision_service: file-policy-engine
    require_approved_state: true
    download_checks_current_version: true
  audit:
    record_hash_and_tool_version: true
    record_verdict_and_profile: true
    file_content_in_logs: prohibited
  ownership:
    owner_team: document-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: upload-config-scan-policy-and-storage-iam
    validation_status: owner-confirmed
```

During verification, confirm quarantine and clean buckets enforce distinct policies, scanner/CDR workers cannot publish directly, output copies carry unique hashes, rescanning targets the exact object version, and the download service checks current `approved` status. All `policy-defined` values must map to real configured thresholds.

## 17. CDR and antivirus boundary inventory checklist

- [ ] All file intake channels listed: web, API, email, SFTP, cloud events, SaaS, and batch.
- [ ] Permitted file types defined by business purpose.
- [ ] Extension, MIME, magic bytes, and file structure verified in combination.
- [ ] Newly received files stored in quarantine and unpreviewable/undownloadable before approval.
- [ ] Quarantine and clean storage enforce separated access permissions.
- [ ] AV verdicts distinguish `clean`, `detected`, `suspicious`, `unsupported`, and `error`.
- [ ] Scanner engine, signature version, and update timestamps recorded.
- [ ] CDR profiles specify retained content and stripped elements.
- [ ] CDR workers run isolated with least privilege, resource caps, and appropriate networking.
- [ ] CDR outputs structurally validated and rescanned per policy.
- [ ] Verdicts bound to exact object ID, version, and hash.
- [ ] Archives cap entries, depth, expanded size, timeouts, and path traversal.
- [ ] Encrypted or unsupported files marked `unknown`/`unsupported`, never auto-`clean`.
- [ ] Previewers, converters, and downstream consumers receive only permitted copies.
- [ ] Fail-open/fail-closed behavior defined by file type and business impact.
- [ ] Signed URLs and download endpoints check current state and support revocation.
- [ ] Logs exclude file contents, archive passwords, and unneeded secrets.
- [ ] Explicit workflows exist for false positives, incidents, retention, and cleanup.
- [ ] Scan/CDR exceptions carry owner, scope, expiration, and audit records.
- [ ] Testing uses harmless fixtures, approved environments, and bounded limits.

## Conclusion

CDR and antivirus form complementary control layers at file intake and processing boundaries. Antivirus searches for malware indicators within engine capabilities; CDR reconstructs content per profile to strip disallowed elements. Both belong inside a pipeline enforcing quarantine, file type validation, resource caps, isolated workers, output verification, and explicit release decisions. Binding verdicts to hashes and object versions guarantees only inspected copies are used; failing closed on scan errors, securing previews/downloads, and tracking exceptions prevent unverified files from crossing the trust boundary. When every intake channel, tool, state, and consumer carries clear ownership and evidence, organizations reduce risks from malicious content and file-processing flaws throughout the lifecycle.
