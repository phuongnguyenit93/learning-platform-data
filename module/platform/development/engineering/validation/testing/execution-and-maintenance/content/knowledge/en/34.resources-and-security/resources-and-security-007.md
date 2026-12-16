# Setting Retention Periods and Download Permissions for Test Artifacts

Test artifacts are evidence produced during testing: logs, reports, traces, screenshots, videos, sanitized requests/responses, coverage data, diagnostic dumps, test packages, and run manifests. These artifacts help reproduce failures, analyze defects, prove release readiness, and trace changes. However, they can also contain personal data, tokens, internal information, sensitive payloads, or executable files. Indefinite retention increases costs and exposure risk; overly broad download access can leak data beyond the scope of work.

A sound policy must define **which artifacts are stored, how long they are kept, who can view metadata, who can download contents, how access is logged, and how expired artifacts are deleted**. Retention periods should reflect usage purpose, sensitivity level, release lifecycle, audit requirements, and organizational legal obligations. Download permissions must be enforced at download time, not solely when a user opens the results page.

This article covers classifying artifacts, designing retention policies, managing storage lifecycles, assigning role- and scope-based permissions, protecting download links, encryption, integrity verification, protecting sensitive data, download auditing, and integrating these rules into CI/CD.

## 1. Why Manage Retention and Download Permissions?

Artifacts serve diverse tasks. Developers may need logs to debug a newly failed test; QA engineers need reports to verify regressions; release managers need release evidence; security or auditors may require records for longer durations. Not every artifact carries the same value or warrants the same access permissions.

Without a clear policy, common issues arise:

- Logs and screenshots accumulate indefinitely, inflating storage costs.
- Critical artifacts are deleted too early, leaving no evidence when defects are reported late.
- Download links are shared broadly or never expire.
- Users who only need to check run status can download entire payloads.
- Artifacts from test environments contain tokens or real data.
- There is no visibility into who downloaded or exported data.
- Files are altered or corrupted without checksums to detect tampering.
- Copies remain in backups, caches, or object replicas after the primary copy is deleted.

Retention and access control must be designed together. Keeping files longer does not automatically make evidence more trustworthy; only personnel with valid purposes should gain access, and contents must have clear provenance, integrity, and expiration.

## 2. Identifying Test Artifacts and Their Purpose

Before setting retention limits, inventory the artifact types your system produces. A single test run can emit multiple files with differing sensitivity and value.

| Artifact Group | Examples | Primary Purpose |
|---|---|---|
| Execution summary | Suite outcomes, pass/fail, duration | Track runs and release gates. |
| Test report | JUnit XML, HTML reports, coverage reports | Analyze results and trends. |
| Diagnostic log | Runner logs, application logs, stack traces | Investigate failures. |
| UI evidence | Screenshots, videos, DOM snapshots | Reproduce UI defects. |
| API evidence | Requests/responses, headers, traces | Investigate contracts and service behavior. |
| Event evidence | Message payloads, offsets, consumer traces | Analyze asynchronous processing. |
| Test data evidence | Fixture manifests, seeds, generated inputs | Reproduce preconditions. |
| Build/test package | Binaries, container images, test bundles | Re-run or verify artifacts. |
| Security evidence | Scan reports, access test results | Demonstrate security controls. |
| Run manifest | Commit, environment, versions, checksums | Trace provenance and configuration. |

### 2.1. Raw Artifacts and Metadata

Metadata is typically less sensitive and smaller than artifact contents, yet it can still expose service names, branches, tickets, or system topology. Classify metadata separately from binary/log bodies to grant appropriate access.

### 2.2. Reproducibility Artifacts vs. Diagnostic-Only Artifacts

Run manifests, test versions, and release evidence may require long-term retention to explain historical outcomes. Temporary screenshots or verbose debug logs may only be useful during active triage. Do not apply a single retention period to every file.

### 2.3. Artifacts That May Contain Executable Content

Test packages, scripts, browser recordings, or archives can carry executable payloads. Enforce appropriate download controls and file scanning prior to distribution; never treat every artifact as harmless documentation.

## 3. Classifying Sensitivity Levels

Retention policies must consider the data inside an artifact, not just its filename.

### 3.1. Suggested Classification Tiers

- **Public:** documentation approved for public release, containing no internal information.
- **Internal:** logs or reports intended only for relevant employees/teams.
- **Confidential:** architecture details, business payloads, protected customer data, or security details.
- **Restricted:** credentials, tokens, keys, sensitive personal data, or content with special access requirements.

Classification tier names must match your organization's security taxonomy. The list above illustrates the concepts and does not replace internal policy.

### 3.2. Classification by Origin

Record which environment produced the artifact: local, CI, staging, pre-production, or production-like. A screenshot from a synthetic test tenant may carry lower sensitivity than a trace containing data copied from live systems.

### 3.3. Classification by Actual Content

A `test.log` file may contain Authorization headers or SQL bind values. Sensitivity cannot be inferred solely from file extensions or folders. Apply secret scanning, pattern detection, and redaction rules prior to upload.

### 3.4. Never Downgrade Classification Because a File Is Compressed

ZIPs, HARs, videos, trace bundles, or database dumps retain the sensitivity of their contents. Archives must be classified by their highest-sensitivity component or per defined aggregate policies.

## 4. Designing Purpose-Driven Retention Policies

Retention defines how long an artifact is preserved and retrievable under policy. Every artifact type requires a stated purpose, owner, duration, and expiration action.

### 4.1. Questions to Answer

- Does the artifact serve debugging, regression, release evidence, or auditing?
- How late after execution might a failure be reported?
- What support or warranty window applies to the release?
- Are there contractual or statutory retention requirements?
- Does the artifact contain sensitive data?
- Is a redacted copy or aggregated summary sufficient?
- Upon expiration, should it be deleted immediately or moved to archive?
- Is there an active legal hold or incident investigation?

### 4.2. Never Use One Number for All Artifacts

Verbose logs, screenshots, summary reports, and release manifests carry different value. Set retention by category, then refine by environment, sensitivity, and criticality.

### 4.3. Example Retention Table

The intervals below are illustrative examples only; organizations must substitute periods approved by Security, Legal, QA, and data owners.

| Type | Example Duration | Action After Expiry |
|---|---:|---|
| PR debug logs | 14 days | Delete automatically. |
| Diagnostic screenshots/videos | 30 days | Delete unless linked to an open defect. |
| Nightly test reports | 90 days | Delete detailed artifacts, retain summary metrics if needed. |
| Release evidence and manifests | Per approved support/audit lifecycle | Archive or retain per policy. |
| Security investigation evidence | Per case and legal/security hold | Delete only after owner confirmation. |

Do not copy these numbers directly into production policies without formal approval. Durations vary by jurisdiction, contracts, products, and data categories.

### 4.4. Minimum and Maximum Retention

A policy may specify a minimum period to ensure investigation capability alongside a maximum period to prevent excessive storage. When obligations conflict, invoke an owner-approved exception/legal hold workflow rather than picking an arbitrary duration.

### 4.5. Retention by Environment and Run Type

PRs, nightly runs, release candidates, production verification, and security tests may require different retention windows. A run designated as release evidence must not be purged on the short schedule meant for PR debug logs.

## 5. Defining the Retention Start Clock

Explicitly define when the retention clock starts ticking.

### 5.1. Common Anchor Events

- Artifact creation time: when the file was generated.
- Upload completion time: when the file was successfully persisted.
- Run completion time: when the test run finished.
- Release publication time: when the release went live.
- Case closure time: when the defect or security case closed.

For attempt-level logs, upload time may differ from creation time. For release evidence, publication date or support end-of-life may be more appropriate.

### 5.2. Use Standardized Timestamps

Store timestamps in UTC, preserving source timezone/offset if needed for display. Synchronize clocks across runners and storage nodes to prevent premature artifact deletion due to clock skew.

### 5.3. Do Not Reset Retention on Download

A download should not automatically extend retention unless policy explicitly specifies it. When extensions are required, create a formal retention extension with justification, approver, and a new expiration date.

### 5.4. Regenerated Artifacts

Reruns produce new artifacts with distinct run/attempt identities. Never overwrite files from prior attempts; if an artifact is superseded, preserve the relationship between old and new versions under retention policy.

## 6. Managing the Storage Lifecycle

Artifacts typically transition through creation, upload, active use, archival, and deletion.

### 6.1. Basic Lifecycle

~~~text
Created
   |
   v
Scanned and classified
   |
   v
Uploaded with manifest/checksum
   |
   v
Available under access policy
   |
   +------> Active investigation / legal hold
   |                    |
   |                    v
   |               Retention review
   v
Retention deadline reached
   |
   v
Expired / download disabled
   |
   v
Deletion from primary storage and replicas
   |
   v
Deletion recorded in audit log
~~~

### 6.2. Artifact States

States such as `UPLOADING`, `AVAILABLE`, `QUARANTINED`, `ARCHIVED`, `EXPIRED`, `DELETION_PENDING`, and `DELETED` can be used. States must reflect actual accessibility.

### 6.3. Incomplete Uploads

Never publish an artifact whose upload is incomplete or whose checksum is unverified. Incomplete files should stay in restricted staging areas and be purged under a separate timeout.

### 6.4. Archival

Archival serves long-lived evidence accessed infrequently. Document restore latency, retrieval costs, and who is authorized to request restores. Never use archival as a loophole to evade retention expiration deadlines.

### 6.5. Deleting Across All Copies

Deleting the primary object does not necessarily remove caches, replicas, backups, or exports. Lifecycle policies must specify the lifetime of every copy and how backups behave upon restoration.

## 7. Designing View and Download Permissions

Access permissions should be separated by action. Users checking run status do not necessarily need to download logs or payloads.

### 7.1. Separating Permissions

- View run metadata.
- View test summary/report.
- Download diagnostic logs.
- Download screenshots/videos.
- Download raw requests/responses or payloads.
- Export release evidence bundles.
- Manage retention/holds.
- Delete or restore artifacts.
- Grant/revoke access.

Each permission can be assigned to distinct roles. Never use a single catch-all `artifact_access` permission when data spans different sensitivity levels.

### 7.2. RBAC and ABAC

RBAC assigns permissions by roles such as developer, QA, release manager, security investigator, or storage administrator. ABAC adds conditions based on project, repository, environment, classification, run ownership, and case assignment.

For example: QA for project A can download screenshots from project A runs, but cannot download restricted raw payloads from project B.

### 7.3. Least Privilege and Default Deny

Deny by default unless an explicit allow rule matches. Grant minimum access scoped to project/run/artifact and required duration. Avoid granting bucket-wide or organization-wide access just to satisfy a single file download request.

### 7.4. Separating Owners and Administrators

Artifact owners are accountable for purpose, classification, and retention. Storage administrators operate the infrastructure without automatically holding read access to all contents. Administrative access must be restricted and audited.

### 7.5. Group Permissions vs. Individual Permissions

Prefer centrally managed groups/roles so access is easily revoked when personnel change teams. Direct individual grants require documented justification and an expiration date.

## 8. Enforcing Permissions at Download Time

Seeing a download button does not prove a user still holds download rights. The server must verify authorization when content is requested.

### 8.1. Server-Side Authorization

Upon receiving a download request, verify:

- The user is authenticated.
- The user has permissions for the project/run/artifact.
- The artifact is still `AVAILABLE` and not expired.
- Classification permits that role to download.
- No legal/security hold or access restriction blocks the download.
- The request does not exceed quotas or export policies.

Never rely on client-side JavaScript checks or hiding UI buttons.

### 8.2. Separating Metadata from Content

Many roles may be permitted to view artifact names, timestamps, test IDs, and statuses, while only a narrower group can download raw payloads. Metadata must also be restricted if it discloses sensitive internal structure.

### 8.3. Revoking Access

When a user leaves a project or a case closes, permissions must be revoked per policy. Download endpoints must evaluate current permission state rather than trusting long-lived stale sessions.

### 8.4. Cross-Team Sharing

When sharing evidence with another team, grant explicitly scoped, time-bounded permissions. Never move files to public shares or send uncontrolled links merely to bypass access request workflows.

## 9. Securing Signed URLs and Temporary Download Links

Signed URLs are commonly used to serve files from object storage without proxying all bytes through the application server. They act as capability URLs: anyone holding a valid URL can perform the signed action within its validity window.

### 9.1. Issue URLs Only After Authorization

The backend must authenticate the user and verify permissions first, then sign a URL for that exact object. Never generate broad URLs covering an entire bucket or prefix.

### 9.2. Constraining URLs

Signed URLs should:

- Apply to a single specific object or action.
- Carry a short TTL suited to the download need.
- Permit only the required HTTP method.
- Disallow writes/deletes when only reads are needed.
- Set appropriate content disposition headers.
- Avoid bypassing expiration or access revocation if architecture supports re-checks.

Exact TTL depends on file size, transfer speed, and policy. Longer links expand the window for unauthorized reuse.

### 9.3. Treating URLs as Bearer Secrets

Never write full signed URLs into application logs, analytics, tickets, or chats. Avoid leaking URLs via referrers or pages running third-party scripts. For auditing, log the object ID and grant ID instead of the signed token.

### 9.4. Limiting Sharing and Reuse

Where supported by the platform, bind URLs to HTTP method, object, content disposition, and network conditions. For restricted data, consider a continuously authenticated download proxy instead of bearer URLs.

### 9.5. Revocation and Expiration

Some signed URLs cannot be individually revoked once issued; in such cases, use short expiries, rotate/revoke signing credentials, or route through a download gateway that checks permissions on every request. Never promise that revoking user access instantly invalidates already-issued URLs if the storage backend does not support it.

## 10. Protecting Content at Rest and in Transit

Download permissions are one layer; encryption and storage partitioning provide additional layers of defense.

### 10.1. Encryption in Transit

Enforce TLS for uploads, downloads, and service-to-object-storage communication. Never disable certificate validation to work around connection errors.

### 10.2. Encryption at Rest

Encrypt objects, metadata stores, and backups. Use centralized key management, restrict key usage permissions, and maintain rotation schedules.

### 10.3. Partitioning Storage Zones

Partition storage by environment, project, or classification where warranted. Restricted artifacts must not share access policies with ordinary public or internal logs.

### 10.4. Tenant Isolation

Ensure object keys, namespaces, and authorization checks prevent ID guessing to access another tenant's or project's artifacts. Verify list, preview, download, and export APIs alike.

### 10.5. Key and Credential Management

Never store storage keys or service credentials inside test artifacts. Use workload identities or short-lived credentials for runners and services. Key rotation must ensure older artifacts remain readable throughout their valid retention window.

## 11. Protecting Sensitive Data Inside Artifacts

Test environments can hold production-like data, so logs and screenshots must be handled as potentially sensitive.

### 11.1. Redact Before Uploading

Mask tokens, passwords, cookies, Authorization headers, private keys, emails/phone numbers, and personal identifiers per policy. Prefer redaction at the log source so secrets never enter storage in the first place.

### 11.2. Never Assume Test Data Is Always Synthetic

Staging may be refreshed from production or rely on real accounts. Classify based on actual content and data provenance, not solely on environment name.

### 11.3. Raw Payloads vs. Sanitized Copies

If raw payloads must be preserved for investigation, store them in a restricted zone with separate permissions and retention. Produce a redacted copy for broader sharing. Maintain distinct links and checksums for both versions.

### 11.4. Secret Scanning

Scan artifacts and archives before transitioning them to `AVAILABLE`. If a credential is detected, keep the file quarantined, block downloads, open an incident, and rotate/revoke the secret per procedure.

### 11.5. Screenshots and Videos

UI artifacts can display names, addresses, accounts, emails, session tokens, or clipboard contents. Mask sensitive fields, constrain viewports, and inspect captures prior to upload.

### 11.6. Never "Redact" by Obfuscating Filenames Only

Renaming a file does not remove data inside it. Redaction must modify actual contents and be verified via appropriate scans or reviews.

## 12. Verifying Artifact Integrity and Provenance

An artifact is only credible evidence if we know which run produced it and that it has not been altered unexpectedly.

### 12.1. Checksums

Compute SHA-256 or an organizationally approved digest upon upload. Store the checksum in the manifest and verify it after download or restore.

### 12.2. Manifests

A manifest should contain:

- Artifact ID and object key.
- Run ID, test ID, and attempt ID.
- Repository, commit, and build digest.
- Environment and runner image.
- Test suite/config/data revision.
- Created/uploaded timestamps.
- File size, media type, and checksum.
- Classification, retention policy, and expiry.
- Upload/scanning status.

### 12.3. Provenance

Record the originating source and actor/service identity. Artifacts must tie to an actual test execution rather than relying solely on potentially colliding filenames.

### 12.4. Immutable Release Evidence

For release evidence, use storage retention locks or immutable object versioning per policy. If corrections are needed, create a new artifact revision linked to the prior one; never silently alter contents.

### 12.5. Integrity on Download

Clients or gateways can verify checksums post-download. On mismatch, flag a download integrity failure, reject the file as evidence, and raise a technical incident.

## 13. Audit Logs for Viewing, Downloading, Sharing, and Deletion

Maintain visibility into who accessed artifacts, what action was taken, and in what context.

### 13.1. Events to Record

- Metadata views.
- Previews or streams.
- Download start/completion.
- Bundle exports.
- Signed URL grants.
- Access denied events.
- Permission grants/revocations.
- Retention extensions or legal holds.
- Archival, restores, and deletions.

### 13.2. Audit Fields

Record user/service identity, action, artifact/run ID, project, timestamp, outcome, grant ID, source context, and policy revision. Never write secrets, full signed URLs, or sensitive payloads into audit events.

### 13.3. Protecting Audit Logs

Users authorized to download artifacts must not have permissions to modify or delete corresponding audit logs. Use append-only or tamper-evident mechanisms per organizational requirements.

### 13.4. Monitoring Anomalous Behavior

Alert on bulk downloads, unusual off-hours downloads, repeated access denials, exports of restricted artifacts, or signed URLs redeemed from unexpected contexts.

### 13.5. Separate Audit Retention

Audit logs may require different retention durations than the artifacts themselves. Define separate policies for access logs and content logs; deleting an artifact must not delete the audit record proving deletion occurred.

## 14. Legal Holds, Defect Investigations, and Retention Exceptions

An artifact reaching its expiration date may need to be preserved if tied to an incident, critical defect, audit, or legal obligation.

### 14.1. Legal/Security Holds

Holds must record a case ID, object scope, approver, justification, start time, and release conditions. Retain only artifacts relevant to the case.

### 14.2. Open Defects

If an artifact supports an open defect, retention may be extended per policy. Extensions require an owner and a review date; never let every test failure retain artifacts indefinitely by default.

### 14.3. Holds Do Not Broaden Download Permissions

Keeping an artifact longer does not mean more users gain access. Access policies remain in force and may need tighter restrictions during active investigations.

### 14.4. Release and Audit Evidence

When release evidence must be retained for a support/audit window, bind retention to the release record. Superseding a release must not automatically delete prior evidence while retention obligations remain active.

### 14.5. Releasing Holds

Once a case closes, the owner confirms the hold can be lifted. The artifact returns to its original retention schedule or is deleted if already past expiry with no remaining retention basis.

## 15. Securely Deleting Artifacts Upon Expiration

Expiration must be a verifiable workflow, not merely hiding files in the UI.

### 15.1. Disable Downloads Before Deletion

Once an artifact expires, transition it to `EXPIRED` and deny new downloads. Then execute the deletion workflow per policy unless an active hold applies.

### 15.2. Deleting Objects and Replicas

Define deletion across primary storage, replicas, caches, CDNs, exports, backups, and archives. Backups may carry separate expiration cycles; policies must clarify the final deadline by which all data disappears.

### 15.3. Idempotent Deletion

Deletion jobs may retry after failures. They must handle already-deleted objects gracefully, perform bounded retries, and log per-step state to avoid inconsistent reporting.

### 15.4. Tombstones and Audits

After deleting content, minimal tombstone metadata—such as artifact ID, deletion timestamp, policy, and checksum—may be retained if permitted by policy. Tombstones must never retain sensitive payloads.

### 15.5. Verifying Deletion

Confirm objects are no longer reachable via APIs, direct URLs, replicas, or export paths. Report deletion completion and any remaining exceptions.

### 15.6. Accidental Deletion

If an artifact must be recovered and an unexpired backup exists, execute an approved, audited restore and verify permissions before re-enabling downloads.

## 16. Integrating Retention and Access Control into CI/CD

Do not rely on uploaders remembering to set expirations or pick the right permissions. Pipelines should enforce policy defaults.

### 16.1. Upload Pipeline

1. Runner produces artifacts and a manifest.
2. Redaction/secret scanning runs before upload or publication.
3. Artifacts upload to a staging/quarantine zone.
4. Checksum, file size, and media type are verified.
5. Classification and retention policy are attached.
6. Only artifacts passing all checks transition to `AVAILABLE`.
7. Access policies are bound by project/run/classification.

### 16.2. CI Runner Permissions

Runners should only hold upload permissions scoped to their assigned run/project prefix. They must not be able to read all artifacts, alter retention locks, or delete evidence from other runs.

### 16.3. Artifacts from Untrusted Pull Requests

Code in pull requests can generate malicious files or embed secrets. Isolate credentials for untrusted jobs, restrict upload permissions, scan archives, and never automatically execute artifact contents when users download them.

### 16.4. Release Evidence

Release pipelines may generate bundles containing reports, manifests, checksums, and approval records. These bundles need dedicated retention policies and download permissions scoped to release/audit roles.

### 16.5. Job Lifecycle

CI jobs should pass run ID, commit, project, environment, artifact type, and classification. If mandatory metadata is missing, do not publish artifacts into broadly accessible zones.

### 16.6. Do Not Use Artifact Storage as an Ad-Hoc File Share

Artifact stores exist for test evidence and workflows. Sharing unrelated files must go through approved systems governed by corresponding data policies.

## 17. Example Retention and Access Policy Configuration

The YAML snippet below illustrates how policies can be expressed. It is not a vendor-specific schema; adapt it to your platform's actual format and roles.

~~~yaml
artifactPolicies:
  pr-diagnostics:
    classification: INTERNAL
    retention:
      startFrom: upload_completed_at
      duration: 14d
      onExpiry: DELETE
    access:
      metadata:
        - project_member
      download:
        - project_developer
        - project_qa
      default: DENY

  release-evidence:
    classification: CONFIDENTIAL
    retention:
      startFrom: release_published_at
      duration: approved_release_evidence_period
      onExpiry: ARCHIVE_OR_DELETE
    access:
      metadata:
        - project_member
        - release_manager
      download:
        - release_manager
        - approved_auditor
      default: DENY

download:
  signedUrl:
    enabled: true
    maxTtl: short_lived
    scope: single_object
    methods:
      - GET
  audit:
    recordGrant: true
    recordDownload: true
    redactSignedUrl: true
~~~

### 17.1. Why Separate Policies by Type?

PR diagnostics and release evidence serve different purposes, lifetimes, and audiences. Sharing one broad bucket policy makes enforcing least privilege and timely deletion extremely difficult.

### 17.2. Never Hardcode Roles by Display Name

Roles in this example must map to your identity provider or authorization service. Validate group membership and project scope server-side.

### 17.3. Policies Must Be Versioned

Record the policy revision applied to each artifact. When durations or permissions change, you can trace which rules governed older artifacts and whether migration is needed.

## 18. Investigating Artifact Access and Download Failures

A download failure can stem from permissions, retention, signed URLs, storage, or integrity. Reports must distinguish the causes.

| Scenario | Possible Cause | How to Check |
|---|---|---|
| 401 Unauthorized | Expired session or unauthenticated request | Re-authenticate and verify identity. |
| 403 Forbidden | Missing project/artifact permission or disallowed classification | Check roles, scopes, and policy decision logs. |
| 404 Not Found | Wrong ID, deleted artifact, or existence hiding | Check run manifest and lifecycle state per permissions. |
| 410 Gone | Artifact expired under policy | Check expiry and archive/restore eligibility. |
| 403/expired signature | Signed URL expired or method/object mismatch | Request a fresh link from backend after authorization. |
| 5xx/storage timeout | Storage or network failure | Check service health and perform bounded retry. |
| Checksum mismatch | Corrupted or tampered file | Quarantine file, do not use, and investigate integrity. |

Do not return verbose errors that disclose the existence of restricted artifacts to unauthorized users. Internal logs can retain detailed reason codes while external responses stay minimal.

## 19. Metrics and Policy Reviews

Monitor retention and access policies to confirm they operate as designed.

### 19.1. Storage Metrics

- Storage volume by project, artifact type, and classification.
- Percentage of artifacts expiring on schedule.
- Count of past-due objects not yet deleted.
- Archive/restore costs.
- Failed uploads or orphaned artifacts.
- Deletion workflow completion times.

### 19.2. Access Metrics

- Downloads by role/project/classification.
- Access denied events and expired signed URLs.
- Temporary grants and overdue grants.
- Bulk downloads or anomalous exports.
- Percentage of artifacts with complete audit records.

### 19.3. Data Protection Metrics

- Secret scan findings.
- Quarantined artifacts.
- PII detections requiring redaction.
- Checksum mismatches.
- Exception/legal hold counts and ages.

### 19.4. Periodic Reviews

Data owners, QA, Security, and Storage Platform teams should review policies on schedule or whenever legal, contractual, product, or architectural changes occur. Sample artifacts to verify actual retention, permissions, and deletion behavior.

### 19.5. Never Optimize Storage by Deleting Needed Evidence

Reducing storage footprint is an operational goal, yet it must never delete release or incident evidence while retention obligations stand. Summary reports and manifests may be kept longer than verbose logs when permitted by policy.

## 20. Implementation Checklist

### 20.1. Before Enabling Policy

- [ ] Artifact types and generating sources are inventoried.
- [ ] Classification reflects actual contents and environment.
- [ ] Purpose, owner, and retention start event are defined.
- [ ] Retention periods are approved by QA, Security, and relevant owners.
- [ ] Legal hold and exception workflows are defined.
- [ ] Metadata and download permissions are separated.
- [ ] RBAC/ABAC enforces least privilege and default deny.
- [ ] Signed URLs have appropriate scopes and expiries.
- [ ] Encryption and key management are configured.
- [ ] Secret/PII scanning and redaction are verified.

### 20.2. During Storage and Download

- [ ] Artifacts carry manifests and run/test/attempt identities.
- [ ] Checksums are generated and verified.
- [ ] Artifacts reach `AVAILABLE` only after scanning and upload completion.
- [ ] Server enforces permissions at download time.
- [ ] Signed URLs are never written to logs.
- [ ] Downloads, exports, and access denials are audited.
- [ ] Restricted artifacts are never shared via public links.
- [ ] Executables/archives are handled under safe policies.

### 20.3. Upon Expiration

- [ ] Downloads are blocked when artifacts become `EXPIRED`.
- [ ] Legal/security holds are checked.
- [ ] Primary storage, replicas, caches, and backups have clear lifecycles.
- [ ] Deletion jobs are idempotent with bounded retries.
- [ ] Deletion completion is verified.
- [ ] Tombstones/audits retain no sensitive payloads.
- [ ] Exceptions and orphaned objects are reported.

## Conclusion

Setting retention periods and download permissions for test artifacts starts with purpose, content type, and sensitivity. Every artifact group needs a defined retention start event, approved duration, owner, expiration action, and legal/security hold workflow. Metadata, reports, and raw payloads often require different permissions; downloads must always be authorized server-side by project, run, classification, and current state.

Signed URLs must be short-lived, scoped to single objects, and handled like bearer secrets. Artifacts must be scanned, redacted, encrypted, tracked with manifests/checksums, and audited. Upon expiration, systems must disable downloads, purge copies per lifecycle policy, and retain appropriate deletion proof. Embedding these controls into CI/CD keeps artifacts valuable for reproduction and auditing without turning them into unmanaged pools of sensitive data.