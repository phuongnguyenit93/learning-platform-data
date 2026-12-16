# Storing Evidence Paths, Retention Periods, and Access Permissions

Test evidence is only valuable when the team can find the exact artifact, determine which run it belongs to, verify whether it has been altered, and access it for as long as needed. A report stating “screenshot saved” without a stable path, or a log deleted before a defect is investigated, destroys reproducibility and traceability. Conversely, retaining every file indefinitely and granting read access to everyone creates sensitive data exposure risks, storage costs, and unintended access.

Managing evidence requires combining three decisions: **where to store and how to identify it, how long to keep it, and who can view or download it**. These three decisions must align with the evidence type, sensitivity level, testing purpose, audit requirements, and organizational policy. Paths must be stable and resolvable; retention needs a start trigger, expiration time, and exceptions; access control must follow least privilege and maintain an audit trail.

This article explains how to design an evidence store for testing operations, organize paths and manifests, set retention periods, enforce permissions, protect data, verify integrity, integrate with CI/CD, and handle investigation requests or legal holds.

## 1. What Is Execution Evidence?

Execution evidence is data generated or collected during the preparation, execution, verification, and analysis of a test run. It helps prove what happened, in which environment, on which version, and what data determined the outcome.

### 1.1. Common Evidence Types

| Type | Examples | Purpose |
|---|---|---|
| Test result | JUnit XML, test report, pass/fail summary | Record status of each test and assertion. |
| Log | Application log, test runner log, browser console | Investigate sequence and errors. |
| Trace | Distributed trace, span, correlation record | Link requests across multiple services. |
| Screenshot/video | Screenshots, UI test videos | Observe UI state. |
| File artifact | Downloads, upload outputs, exports, generated reports | Verify file content and side effects. |
| Environment manifest | Build ID, browser, runtime, config revision | Recreate the run environment. |
| Test data evidence | Fixture version, seed, dataset identifier | Identify input data. |
| Network evidence | Request/response metadata, redacted HAR | Investigate client/server communication. |
| Security evidence | Scan report, access decision, policy result | Verify security controls. |
| Approval/audit record | Release gate, sign-off, waiver | Prove operational decisions. |

Not every test needs every type of evidence. Choose artifacts based on testing goals and risks; excessive collection increases costs and stores unnecessary data.

### 1.2. Distinguishing Results from Evidence

Test results summarize outcomes such as PASS or FAIL. Evidence artifacts provide the supporting details behind those outcomes. A report can reference screenshots, logs, and traces; each artifact needs its own identity and metadata.

A standalone screenshot should not be treated as complete evidence for a backend workflow. For data defects, supplement with operation IDs, responses, database state, or appropriate traces.

### 1.3. Evidence Must Have Context

Artifacts must answer:

- Which run, test, execution unit, and attempt does it belong to?
- Which worker or service generated it?
- Which commit/build and environment does it correspond to?
- When was it created and according to which clock?
- Does it contain sensitive data or access restrictions?
- Who is permitted to read, download, share, or delete it?
- When does it expire and which policy applies?

A file without context may exist on disk yet no longer be useful for investigation.

## 2. Determining Purpose and Sensitivity Level

Before choosing storage or retention, classify evidence by purpose and contained data.

### 2.1. Grouping by Purpose

Evidence can be divided into:

- **Operational:** needed for pipeline operations and short-term failure triage.
- **Diagnostic:** needed to reproduce defects, flaky tests, or incidents.
- **Compliance/audit:** needed to prove a control, process, or decision took place.
- **Release evidence:** used to prove release conditions were met.
- **Security evidence:** contains scan results or security traces requiring restricted access.
- **Research/debug:** temporary artifacts supporting technical analysis.

Different purposes may have different retention periods and authorized audiences. Do not apply a single retention period across an entire bucket or workspace.

### 2.2. Data Classification

A simple taxonomy:

| Level | Characteristics | Examples |
|---|---|---|
| Public/internal | Contains no sensitive data; shareable within the organization. | Test summary stripped of sensitive internal details. |
| Confidential | Contains system details, configuration, or internal business data. | Traces, internal endpoints, stack traces. |
| Restricted | May contain personal data, credentials, or security details. | Unredacted HARs, tokens, customer data. |
| Regulated/held | Bound by legal policies, contracts, or preservation mandates. | Evidence under audit or legal hold. |

Classification level names must match the organization's actual data policy. Do not place sensitive data into artifacts merely because automated tools can capture it.

### 2.3. Classify Before Uploading

Pipelines should know the artifact type and classification prior to upload. If sensitivity cannot yet be determined, use a quarantine area with restricted permissions and do not auto-publish to the whole team.

## 3. Designing Artifact Paths and Identifiers

Paths should help operators find artifacts without guessing filenames or browsing directory by directory.

### 3.1. Structure by Run and Execution

A reference structure:

~~~text
evidence/
  project/
    service/
      environment/
        run-<run-id>/
          manifest.json
          test-<test-id>/
            execution-<execution-id>/
              attempt-1/
                result.xml
                test.log
                trace.zip
                screenshot.png
              attempt-2/
                result.xml
                test.log
          summary/
            run-report.html
            reconciliation.json
~~~

This structure separates run, test, execution, and attempt. On retries, artifacts from new attempts do not overwrite evidence from prior attempts.

### 3.2. Use Stable Identifiers

Use identifiers free of personal data or secrets:

- Project/service ID.
- Environment ID.
- Run ID.
- Test ID.
- Execution ID.
- Attempt ID.
- Artifact ID.

Usernames, emails, access tokens, or business payloads should not appear in paths. Paths frequently appear in logs, URLs, and reports, so treat them as potentially exposed metadata.

### 3.3. Avoid Colliding Filenames

Do not use generic names like `screenshot.png` or `report.xml` in a directory shared across multiple workers. Include execution/attempt IDs or store under separate prefixes.

If a framework only emits fixed names, workers must move artifacts into dedicated directories before uploading.

### 3.4. Paths Are Not Unique Identities

Files may be moved, renamed, or copied. Use Artifact IDs and manifests for logical references; the path is the current storage location. When storage supports versioning or immutable object IDs, store object version/generation as well.

### 3.5. Path Normalization

Normalization rules should define:

- Separators and encoding.
- Case sensitivity if the storage distinguishes case.
- Unicode characters.
- Escaping rules for spaces and special characters.
- Path/key length limits.
- Disallowing path traversal.
- Preventing user input from directly creating arbitrary prefixes.

When receiving paths from test metadata, normalize and verify the final path stays within the assigned root/prefix.

## 4. Using URIs and Evidence Manifests

Filesystem paths or object keys handle file storage; URIs or Artifact IDs allow other systems to reference artifacts.

### 4.1. Distinguishing Path Types

| Type | Example | Scope |
|---|---|---|
| Local path | `artifacts/run-42/test-a/log.txt` | Exists only on the worker or workspace. |
| Object key | `ci-evidence/project-a/run-42/test-a/log.txt` | Key inside bucket/container. |
| Internal URI | `evidence://project-a/run-42/artifact-123` | Resolved via the evidence service. |
| Signed URL | URL with signature and expiry | Temporary, time-bounded access. |
| UI link | Link to artifact page in CI | Requires login and application policy. |

Do not put worker local paths into reports as if everyone could access them. After uploading, reports must reference URIs or Artifact IDs resolvable within the system.

### 4.2. Manifest Describing Artifacts

Manifests should contain metadata sufficient to identify and verify files:

~~~json
{
  "runId": "ci-8421",
  "executionId": "orders-create-jdk21",
  "attemptId": "attempt-1",
  "artifacts": [
    {
      "artifactId": "art-7f21",
      "kind": "test-log",
      "uri": "evidence://orders/ci-8421/art-7f21",
      "mediaType": "text/plain",
      "sizeBytes": 18342,
      "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "classification": "confidential",
      "createdAt": "2026-12-11T05:00:00Z",
      "retentionClass": "diagnostic-30d",
      "expiresAt": "2027-01-10T05:00:00Z"
    }
  ]
}
~~~

This is an illustrative structure. Manifest schemas should be versioned, validated, and free of tokens or sensitive data.

### 4.3. Manifests Must Link to Run Identity

Manifests must reference run ID, commit SHA, build ID, environment revision, test suite revision, and execution/attempt ID. If artifacts are generated after tests finish, manifests can be updated by revision or have a separate index; never silently overwrite old metadata.

### 4.4. Maintaining Search Indexes

When artifact volume grows large, index by run ID, test ID, defect ID, service, environment, timestamp, classification, and retention class. Indexes do not replace object storage; they enable locating artifacts without manual path traversal.

## 5. Separating Temporary Workspaces from Durable Evidence Stores

CI worker workspaces are usually wiped when jobs finish. Therefore, never treat local directories as durable evidence stores.

### 5.1. Local Workspace

Used to generate and process artifacts during execution. Can hold temporary files, intermediate reports, or traces. Workspaces must be cleaned up after jobs and never used as shared paths between pipelines.

### 5.2. Durable Evidence Store

Once created, artifacts must be uploaded to a store with proper retention, access control, encryption, auditing, and backups. Upload must finish before the worker terminates or the workspace is wiped.

### 5.3. Uploads Must Be Confirmed

Do not check only that the upload command ran. Verify:

- Object or artifact record exists.
- Size matches.
- Checksum matches.
- Metadata and classification are stored.
- Access permissions are applied.
- Manifest references the correct URI/version.

If upload fails, the report must record `artifact missing` and the reason; never publish dead links or mark evidence complete.

### 5.4. Parallel Uploads and Retries

Uploads can be retried if the operation is idempotent/safe. Use a stable object key or Artifact ID for the same artifact; check checksums to avoid overwriting with different content. When using multipart uploads, clean up incomplete uploads per lifecycle policy.

## 6. Setting Retention by Evidence Type

Retention is the duration an artifact is kept to serve its defined purpose. No single duration fits all evidence types.

### 6.1. Retention Classes

Illustrative examples:

| Retention Class | Evidence Type | Example Duration |
|---|---|---|
| Ephemeral | Temporary debug logs, passing test screenshots | 7 days |
| Diagnostic | Logs, traces, screenshots of failing tests | 30 days |
| Release | Release reports, manifests, and sign-offs | 180 days |
| Audit | Control evidence per audit requirements | Per applicable policy |
| Legal hold | Artifacts under preservation orders | Until hold is released |

These durations are design examples only, not legal mandates or organizational defaults. Actual retention must be approved based on purpose, contracts, laws, and data policy.

### 6.2. Retention Class Must Be Assigned at Creation

Assign the class based on artifact kind, outcome, project policy, and classification. Do not wait until expiration to guess what category a file belongs to.

Failure logs may need longer retention than passing logs. Release reports may need retention alongside manifests and artifact digests to prove the exact binary tested.

### 6.3. Determining the Start Trigger

Retention start triggers can be:

- Artifact `createdAt`.
- Run `completedAt`.
- Release `publishedAt`.
- Defect `closedAt`.
- End of audit period.
- Hold release date.

Choose an explicit trigger for each retention class. Do not rely solely on file modification time because copies or re-uploads can alter timestamps without changing retention purpose.

### 6.4. Expiration Dates Must Be Computed and Stored

Store retention class, policy version, retention start, and `expiresAt`. If a policy changes, determine whether the change applies to existing artifacts or only new ones; record the policy revision used for the decision.

## 7. Evidence Lifecycle

Artifacts typically pass through several states from creation to deletion.

### 7.1. Reference States

~~~text
CREATED
   |
   v
UPLOADED
   |
   v
VALIDATED
   |
   v
AVAILABLE -----> EXPIRY_PENDING -----> DELETED
   |
   v
 HELD
   |
   +---- release hold and re-evaluate retention ----> AVAILABLE or EXPIRY_PENDING
~~~

There may also be a `QUARANTINED` state when classification or integrity checks fail. The `HELD` state pauses deletion under an approved request.

### 7.2. Separating Availability from Retention

An artifact may remain retained even when no longer surfaced in the standard UI. Conversely, a link may expire while the object remains stored. Reports should distinguish object retention from signed URL expiry.

### 7.3. Do Not Extend Indefinitely on Access

Viewing or downloading an artifact should not automatically reset retention unless explicitly stated by policy. Otherwise, frequently viewed files could remain indefinitely without a retention decision.

### 7.4. Deletions Require Auditing

Upon deletion, record artifact ID, policy, timestamp, actor/system job, and outcome. File contents need not be kept after expiration, but minimal metadata is needed to prove the lifecycle completed per policy.

## 8. Legal Holds and Retention Exceptions

Critical defects, incidents, audits, or investigations may require preserving artifacts longer than standard retention.

### 8.1. Legal Holds or Investigation Holds

Holds must record:

- Hold ID and reason.
- Scope of artifacts/runs/defects.
- Approving person or department.
- Start timestamp.
- Accountable owner.
- Conditions and authority to release the hold.
- Audit records for every change.

Never allow workers or pipelines to create indefinite holds automatically. Hold workflows need owners and periodic review.

### 8.2. Holds Must Block Lifecycle Deletion

Retention jobs must check for holds before deleting. If an artifact is covered by multiple holds, release it for deletion only after all applicable holds have been properly lifted and standard retention has also expired.

### 8.3. Hold Release

When a hold is released, recalculate retention status per the original policy. If `expiresAt` has passed, the artifact can transition to `EXPIRY_PENDING`; do not delete immediately if a review or grace period is required.

### 8.4. Documenting Exceptions

Every exemption or extension requires a reason, approver, and review deadline. Never manually modify `expiresAt` without an audit trail.

## 9. Role-Based and Purpose-Based Access Control

Not everyone permitted to view a test report needs permission to download HARs, database dumps, or files containing sensitive data.

### 9.1. Least Privilege

Grant the minimum permissions needed to complete tasks:

- Developers can view reports and logs for their own projects.
- Test engineers can view traces/screenshots for assigned suites.
- Incident responders get temporary access to incident-related evidence.
- Auditors get read access within audit scope.
- Service accounts can only upload or read required prefixes.
- Retention services can only delete artifacts eligible under policy.

Specific roles must align with organizational structure and IAM.

### 9.2. RBAC and ABAC

RBAC grants permissions by role. ABAC adds conditions based on attributes such as project, environment, classification, owner, tenant, defect ID, or time window.

For example, a QA role may read artifacts only for assigned projects and classifications not exceeding their clearance. A generic user role should never automatically read all evidence across all tenants.

### 9.3. Separating Upload, Read, Download, and Delete Permissions

These are distinct actions. A worker may need to upload artifacts without needing to read other workers' artifacts or delete files after upload.

Separating permissions limits blast radius if a service account or job token is compromised.

### 9.4. Temporary Access

Incident investigations may require granting read access to restricted evidence for a short window. Use time-bounded access grants with an expiry, ticket/incident reference, and audit log. Access must auto-revoke upon expiration.

## 10. Protecting Paths and Access Links

A valid path does not mean the recipient is authorized to access it.

### 10.1. Signed URLs

Signed URLs typically allow short-lived access to an object. Ensure:

- Short expiry matched to the purpose.
- Scoped strictly to the specific object and action.
- Do not grant bucket-listing permissions if only one file needs reading.
- Do not log full URLs in logs or public tickets.
- Support revoking or rotating credentials according to storage capabilities.

A signed URL is a bearer capability: anyone possessing the URL can use it within its signed lifetime and scope. Treat it as a secret.

### 10.2. Authenticated UI Links

Links through internal portals must enforce authorization checks on the server for every access. Never rely on hard-to-guess URLs as an authorization mechanism.

### 10.3. Path Traversal and Object Keys

Never let clients pass arbitrary object keys. The server must verify the Artifact ID belongs to a project/run the user is authorized to access. Normalize paths and block `../`, slashes/backslashes, or similar characters.

### 10.4. Do Not Embed Secrets in Query Strings

Tokens or signed URLs can persist in browser history, proxy logs, referrers, or tickets. Use short lifetimes, redaction, and secure platform transmission mechanisms.

## 11. Encryption and Data Protection

Evidence can contain system architecture, production-like test data, or credentials. Protect it both in transit and at rest.

### 11.1. Encryption in Transit

Use TLS for uploads, downloads, and evidence access APIs. Verify certificates and correct endpoints; never disable verification to work around CI errors.

### 11.2. Encryption at Rest

Use storage encryption per policy. For restricted data, dedicated keys or keys scoped by project/tenant may be required. Manage key rotation and separate key-usage permissions from object-read permissions where supported by the platform.

### 11.3. Backups and Replicas Are Also Data Copies

Retention and deletion policies must account for backups, replicas, caches, and archives. Deleting the primary object does not necessarily delete replicas immediately. Document backup retention periods and expiration rules for each tier.

### 11.4. Do Not Substitute Encryption for Authorization

Users with valid access to keys and objects can still read data. Combine encryption, IAM, auditing, and data minimization.

## 12. Redaction and Sensitive Data Minimization

The best approach is not collecting secrets or real data when tests do not need them.

### 12.1. Potential Data Exposure Sources

- Authorization headers and cookies.
- Query parameters containing tokens.
- Request/response bodies.
- Database dumps and SQL bind parameters.
- Screenshots containing emails, addresses, or personal data.
- Browser storage and HAR files.
- Environment variables or command lines.
- Stack traces containing connection strings.

### 12.2. Redact Before Durable Storage

Prefer redaction at the source or prior to upload. Keep raw artifacts in a tightly restricted quarantine only when justified and permitted by policy. Never upload raw secrets into a broad bucket hoping UI filters will hide them.

### 12.3. Use Synthetic or Mock Data

Test data should be synthetic or approved. If production-like data is required, apply masking/tokenization and restrict permissions. Never copy a production database into evidence artifacts merely for debugging convenience.

### 12.4. Redaction Must Be Auditable

Record the redaction policy/version, processed field types, and scan results. Post-redaction artifacts can be scanned for token, credential, or personal data patterns. Redaction must not strip fields needed for investigation; balance data protection with evidence value.

## 13. Integrity and Chain of Custody

Evidence must prove files were not unexpectedly modified after creation.

### 13.1. Checksums

Compute checksums such as SHA-256 at artifact creation and re-verify after upload/download. Checksums detect corruption or altered contents.

Checksums do not prove who created a file or that its business content is accurate. They only verify that the byte sequence matches the recorded value.

### 13.2. Immutable Storage and Object Versioning

For release/audit evidence, consider object locks, retention locks, or versioning depending on storage capabilities. Published artifacts must not be overwritten under the same key.

If additional information is needed, create a new metadata revision or a new artifact linked to the prior one.

### 13.3. Chain of Custody

Record the following steps:

- Which user or service created the artifact.
- Creation and upload timestamps.
- Checksums at creation and receipt.
- Classification and retention policy.
- Who accessed/downloaded it.
- Any copies, exports, redactions, or transformations performed.
- Who approved deletion or hold release.

For formal audit or investigation evidence, chain of custody must adhere to organizational procedures and applicable requirements; ordinary logs alone may not suffice.

### 13.4. Signing Manifests When Required

Manifests can be signed with a managed key to verify origin and metadata integrity. Signing procedures must define key ownership, rotation, verification, and key compromise handling.

Do not treat a manifest signature as proof that test contents are correct; it proves the manifest has not changed since signing under that key.

## 14. Audit Logs for Access and Administrative Actions

Every sensitive action on evidence needs an audit record.

### 14.1. Events to Log

- Artifact created/uploaded.
- Metadata/classification changed.
- Read/download/export.
- Access denied.
- Permission granted/revoked.
- Signed URL issued.
- Retention extended.
- Hold created/released.
- Artifact deleted.
- Integrity verification failed.

### 14.2. Fields in Audit Events

Record actor/service identity, action, artifact ID, project/run scope, timestamp, source IP or workload identity where policy allows, decision, reason/ticket ID, and correlation ID.

Do not write tokens or artifact contents into audit logs.

### 14.3. Protecting Audit Logs

Audit logs need restricted write access, tamper/deletion detection, and appropriate retention. Anyone permitted to read artifacts should not necessarily have permission to delete audit records.

### 14.4. Reviewing Anomalous Access

Monitor bulk downloads, unusual off-hours access, overly broad signed URLs, spikes in access-denied events, or service accounts reading outside assigned prefixes.

## 15. Integrating Evidence Storage into CI/CD

CI/CD must generate, upload, and publish evidence through a consistent workflow.

### 15.1. Artifact Flow

~~~text
Test runner
    |
    v
Local artifact directory
    |
    v
Redaction and classification
    |
    v
Checksum and manifest
    |
    v
Upload to evidence store
    |
    v
Verify object and metadata
    |
    v
Publish report with Artifact IDs/URIs
    |
    v
Apply retention and access policy
~~~

If redaction or upload validation fails, the report must show `evidence incomplete` and the reason. Never mark evidence complete simply because test results were generated.

### 15.2. Uploading on Test Failure and Pass

Summaries can be kept for all runs, while detailed traces/videos are kept only for failures or samples per policy. This reduces costs while retaining necessary evidence.

For release gates, keep manifests, test reports, artifact digests, and sign-offs under the release retention class.

### 15.3. Cancelled Workers

Use appropriate post-job hooks or sidecars/collectors to upload artifacts before workspaces are wiped. Set dedicated upload timeouts and ensure cancellation does not kill collectors prematurely.

If a worker disappears abruptly before upload, record `evidence missing`; never assume an artifact was saved merely because the file once existed on disk.

### 15.4. Do Not Rely on Ephemeral Job Links

Some CI systems create artifact links tied to the job or workspace lifetime. If longer storage is required, copy to the durable evidence store and update the manifest with the long-lived URI.

### 15.5. Upload Worker Secrets

Service accounts should only have permission to upload into the assigned run prefix. Use short-lived credentials or workload identity whenever possible. Never place long-lived keys inside test source code or artifacts.

## 16. Searching, Accessing, and Sharing Evidence

Evidence is only helpful when authorized users can locate and open it.

### 16.1. Evidence Index

An index can support queries by:

- Run ID or build ID.
- Test ID, execution ID, and attempt.
- Service/project/environment.
- Defect/incident ID.
- Provider/consumer version.
- Artifact kind and classification.
- `createdAt`, `expiresAt`, and retention class.
- Outcome and failure category.

The index should return Artifact IDs or internal URIs; access controls must still be enforced when a user opens the artifact.

### 16.2. Sharing in Defects or Incidents

Tickets should contain Artifact IDs or authenticated internal links, along with a brief description of evidence type and relevant attempt. Never copy restricted files into broader-access locations.

If sharing with a vendor or external party is required, generate a redacted export with separate expiry and approval. Record recipient, purpose, expiry, and checksum of the shared copy.

### 16.3. Expired Links

When a signed URL expires, authorized users can request the system to issue a new link after re-checking authorization. Never extend old URLs indefinitely or paste signed URLs into shared documents.

### 16.4. Access Denied Messages Should Be Informative

Messages should tell the user they lack permission or the artifact has expired, without leaking sensitive object names or metadata from other projects. Internal logs can record reason codes for administrators to troubleshoot.

## 17. Recovery, Retention Audits, and Handling Store Failures

The evidence store is part of operations; verify readability and incident handling.

### 17.1. Read-Back Verification

Periodically sample unexpired artifacts and verify:

- URIs/Artifact IDs resolve.
- Policy-authorized users/service accounts can read them.
- Checksums match.
- Manifests and metadata are intact.
- UI links work.
- Object version is correct.

Do not verify only upload success; verify read-back throughout the retention window.

### 17.2. Backup and Restore

Define what data needs backups, RPO/RTO, and restore procedures according to criticality. Backups must preserve metadata, manifests, object versions, and policy references sufficiently for artifacts to remain traceable after restore.

Test restores periodically, not just whether backup jobs completed.

### 17.3. Retention Jobs

A retention worker should:

1. Select artifacts that have reached `expiresAt`.
2. Check holds and exemptions.
3. Check classification/policy revision.
4. Execute deletion per storage lifecycle.
5. Verify objects are no longer accessible per policy.
6. Record audit events and final state.
7. Handle retries safely if deletion or metadata updates fail.

Jobs must be idempotent so re-running does not fail or accidentally delete newer artifacts.

### 17.4. Orphans and Dangling References

Orphans are objects with no manifest/index referencing them. Dangling references are manifests pointing to missing or out-of-policy expired objects. Scan periodically for both, then resolve via an owner-led workflow; never auto-delete before checking whether an artifact is under a hold.

### 17.5. Storage Quotas and Costs

Track storage usage by project, artifact kind, retention class, and age. When quotas are exceeded, prioritize approved cleanup policies; never arbitrarily delete release/audit evidence to free space.

## 18. Operational Checklist

### Before Collection

- [ ] Artifact kind and purpose are defined.
- [ ] Classification and retention class are assigned.
- [ ] Paths/Artifact IDs contain no secrets or personal data.
- [ ] Run, test, execution, and attempt identities are recorded.
- [ ] Temporary workspace is separated from durable evidence store.
- [ ] Redaction policy is applied before upload.
- [ ] Service account has only necessary permissions.

### During Upload and Publication

- [ ] Upload is confirmed by object/record existence.
- [ ] Size and checksum are verified.
- [ ] Manifest includes URI, media type, classification, and `expiresAt`.
- [ ] Artifact ID is not overwritten by another attempt.
- [ ] Report links to the correct run/test/attempt.
- [ ] Links require authorization or use scoped, expiring signed URLs.
- [ ] Audit logs record uploads and metadata changes.

### During Retention

- [ ] Access controls are reviewed periodically.
- [ ] Downloads/exports are audited.
- [ ] Legal/investigation holds block deletion.
- [ ] Backups and restores are tested.
- [ ] Retention jobs are idempotent and audited.
- [ ] Orphans/dangling references are detected.
- [ ] Storage quotas and costs are monitored.

### On Expiration or Sharing

- [ ] `expiresAt` and policy revisions are verified.
- [ ] Holds/exemptions have been checked.
- [ ] Deletions are audited and verified.
- [ ] External exports have redaction and approval.
- [ ] Shared links have scope and expiry.
- [ ] Manifests and release evidence are retained per corresponding policy.

## Conclusion

Execution evidence must be managed as an asset with clear identity, ownership, classification, storage location, and lifecycle. Local paths serve workers only; long-term reports must reference resolvable Artifact IDs or URIs. Manifests link artifacts to runs, tests, attempts, builds, and environments, while checksums and audit trails support integrity verification and access history.

Retention must be assigned by purpose and evidence type, with explicit start triggers, `expiresAt`, and legal hold mechanisms. Read, download, upload, and delete permissions must be separated under least privilege; signed URLs must be scoped and time-limited; sensitive data must be minimized, redacted, and encrypted. When CI/CD confirms uploads, checks read-back, maintains manifests, and enforces audited retention, the team can retrieve exact evidence during investigations while controlling data risk and storage costs.
