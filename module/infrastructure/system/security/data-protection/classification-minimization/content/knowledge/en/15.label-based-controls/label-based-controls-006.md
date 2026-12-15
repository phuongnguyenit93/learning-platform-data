# Label-Based Export Policy

## 1. The Problem: Permission to View Data Does Not Mean Permission to Export Data

An instructor has permission to view learner grades in their assigned course. They open the **Export CSV** feature, download the entire gradebook, and email the file to an auditor. The export also includes personal emails, phone numbers, support notes, and account identifier columns the auditor does not need. The application still permits the export because the instructor account holds `READ` permission on the gradebook.

This is a common design flaw: **view permission in the UI is not equivalent to permission to create a copy that can be downloaded, forwarded, and stored outside the system**. Once exported, data can pass through browsers, Downloads folders, email, cloud drives, spreadsheet tools, partner systems, malware scanners, logs, and backups. Access controls enforced on the source database do not automatically follow each copy.

A **label-based export policy** is a set of rules and enforcement points deciding **which labeled data may be exported, which fields/records are included, who requests it, for what purpose, where it goes, in what format, for how long, and under which safeguards**. Labels are an important input, yet decisions cannot rest on labels alone.

For example, two files both labeled `CONFIDENTIAL` may carry different export policies: a class roster sent to the assigned instructor for grading versus a verification record file that may only be processed via a dedicated workflow. **Data source, purpose, information category, recipient, authority, and obligations** determine the additional conditions.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this lesson belongs to the **Label-Based Controls** chapter and connects the flow: **inventory -> classification, labeling -> defining purpose, sharing scope -> minimization/masking -> export controls -> retention, deletion, and governing logs, copies, and test data across the lifecycle**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish `READ`, `DOWNLOAD`, `EXPORT`, `SHARE`, `BULK_EXPORT`, and permissions to send data to third parties.
2. Design export policies based on labels, category tags, purposes, owners, subjects, actions, sources/destinations, and context.
3. Apply minimization via record, column, page, and granularity limits plus pre-export transformations.
4. Design approval conditions, recipient checks, expiries, and compensating controls for sensitive data.
5. Place enforcement points across synchronous exports, asynchronous jobs, APIs, dashboards, file shares, and download URLs.
6. Protect derived data, filenames, metadata, logs, export outputs, backups, tests, and partner systems.
7. Build decision metadata, audits, and revocation/deletion workflows when exports reach end of purpose.
8. Write test cases ensuring missing, wrong, stale, or tampered labels never automatically open permissions.

## 2. What Is Export: Not Just a "Download" Button

**Export** is the act of generating or transmitting a representation of data outside its initial processing/control boundary, where recipients can store or process it along separate paths. Technical scope depends on architecture.

| Export Path | Example | Specific Risks |
| --- | --- | --- |
| **UI download** | Grade CSV, certificate PDF, XLSX report | Copy lands on user device; file may hold metadata or hidden content |
| **Bulk list API** | `GET /learners/export`, broad GraphQL query | Bypasses UI limits, scans across tenants, or alters filter params |
| **Scheduled report** | Job emailing spreadsheets to operations | Recipient permissions and configs may change after scheduling |
| **Object storage link** | Presigned URL downloading a data bundle | Link can be forwarded, persists until expiry, hard to revoke instantly |
| **BI/dashboard export** | Exporting tables, charts, underlying data | Exports finer detail than the dashboard visualizes |
| **Bulk copy/ETL** | Pushing data to warehouse, file share, partner | Multiple copies and overly broad query scope |
| **Email/notification attachment** | Sending files to contacts | Hard to control copies and forwarding after delivery |
| **Print/screenshot** | Printing records, screenshotting tables | Can bypass some file download blocks; govern within realistic limits |
| **Support/debug export** | Error log bundles, data snapshots | May include tokens, PII, or out-of-ticket records |
| **Backup/restore/test clone** | Copying DB or bucket to another environment | Not an app export button, yet still a copy path requiring control |

Some capabilities like printing or screenshotting cannot be blocked absolutely in software once content is displayed. Hence, beyond technical controls, policies must govern **purpose, authorized viewers, data volume, and recipient accountability**.

### 2.1. Operations Requiring Separate Authorization

| Action | Scope |
| --- | --- |
| `READ_ONLINE` | View data inside the application under control |
| `DOWNLOAD_SINGLE` | Receive a local copy of one authorized object |
| `EXPORT_SELECTED` | Export selected fields and records |
| `EXPORT_BULK` | Export large volumes or entire datasets |
| `EXPORT_DERIVED` | Generate a filtered, masked, aggregated, or redacted version |
| `SHARE_EXTERNAL` | Provide data or access rights outside the organization/tenant boundary |
| `CREATE_SHARE_LINK` | Issue a file access URL for a time window |
| `SCHEDULE_EXPORT` | Configure automated future export jobs |
| `REEXPORT` | Export from an existing copy or derived data product |

A role with read access does not automatically get bulk export, and internal export rights do not automatically allow **external sharing**. Never infer `EXPORT_BULK` merely because a caller holds UI admin rights without a matching policy.

### 2.2. Distinguishing Data Egress, Export, and Share

**Data egress** is data crossing outward past a technical or trust boundary. **Export** focuses on generating/moving data into a form or place for separate processing. **Share** focuses on recipients and usage scope. One task can involve all three.

For example, returning a PDF via API to a learner is a download; forwarding that file to a partner verification service is external share and data egress; copying data to another bucket within the same organization is still an export/copy flow requiring source-to-destination policy evaluation.

## 3. What Do Labels Provide to Export Decisions?

### 3.1. Three Information Layers

Every dataset/file/object should carry:

1. **Classification level:** protection level such as `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` per organizational taxonomy.
2. **Category tags:** data types such as `personal_data`, `assessment_result`, `authentication_data`, `payment_record`, `identity_document`, `third_party_confidential`.
3. **Governance metadata:** owner, purpose ID, source, tenant/course, legal/contractual obligations, label state/version, retention policy, and lineage.

A sensitivity label answers only part of the question: *what risk arises if the data is disclosed or modified?* It does not replace asking *why the recipient needs this copy and whether they are permitted to receive it.*

### 3.2. Illustrative Taxonomy

| Label | Illustrative Asset | Implications for Export |
| --- | --- | --- |
| `PUBLIC` | Syllabus approved for publication | May be released within official scope; edit rights remain restricted |
| `INTERNAL` | Draft training plan | Internal export per task; not sent externally by default |
| `CONFIDENTIAL` | Gradebooks, support records with PII | Must restrict audience, rows/columns, purpose, action, and duration |
| `RESTRICTED` | ID verification docs, auth secrets, sensitive investigations | Often requires dedicated handling path, strict limits, or standard export denial |

These levels and rules are **training samples**. Organizations must define an active taxonomy, approval conditions, and specific legal/contractual/business requirements.

### 3.3. Labels Are Not Caller Permissions

Someone approved to access `CONFIDENTIAL` data cannot view **every** file with that label. For instance, instructor A cannot export gradebooks for class B when unassigned to class B. Enforcement points must evaluate **tenant, course, record, role, owner, action, and purpose**, not merely check "clearance >= level."

### 3.4. Source Labels May Not Suffice to Infer Export Labels

An aggregated report from personal records may drop direct identifiers yet still carry small-group inference risks. Conversely, an export joining multiple sources may contain more sensitive data than any individual source.

Therefore, **authorization to export** should use source labels/tags to constrain the operation; **the label of the exported result** must be evaluated from actual content and lineage. Never downgrade the source just to produce a copy for another recipient.

## 4. Label-Based Export Policy Matrix

A starting matrix:

| Source Label | In-App View | Internal Export | External Export | Additional Conditions |
| --- | --- | --- | --- | --- |
| Verified `PUBLIC` | Per feature | May be permitted | Permitted for exact approved release version | Verify version, metadata, publishing rights |
| `INTERNAL` | Per task | Permitted within approved scope | Review separately; no default public links | Owner, purpose, recipient, share expiry |
| `CONFIDENTIAL` | Per assigned record/group | Minimum needed data only; masking may be required | Approval or dedicated channel per policy | Check categories, contracts, DLP, audit |
| `RESTRICTED` | Via task-restricted workflow | Not by default; may use isolated workspace | Generally excluded from standard export; requires authorized decision if appropriate | Very narrow scope, evidence, recipient, expiry, compensating controls |
| `UNKNOWN/UNVERIFIED` | Restricted permissions for classification | Do not open broad export | Do not release while unresolved | Scan/review or deny |

Note: `UNKNOWN` is an **unverified state**, not a "low-sensitivity" label. **No sensitive tags found** and **proven free of sensitive data** are two different things.

### 4.1. Precedence-Ordered Rules

Attaching a label alone is insufficient. When multiple conditions apply, clear precedence is needed:

1. **Legal/contractual obligations or mandatory limits:** cannot be arbitrarily waived by internal approval.
2. **Unknown origin, missing label, or incomplete scan:** restrict/review.
3. **Block by sensitive category:** e.g., credentials or tokens never exported in learning reports.
4. **Record/tenant and action permissions:** only data within granted scope.
5. **Purpose and recipient:** does the activity and recipient genuinely need this data?
6. **Minimization/transformation:** export only permitted subset; mask and aggregate as needed.
7. **Additional safeguards:** approvals, time limits, links, audits, retention.

Never design logic as "allow if any single rule allows" when mandatory blocking rules exist. Special approvals must specify **which exception is granted and within what scope**, not become an `approved=true` flag opening every action.

### 4.2. Higher Labels Do Not Mean Retaining Data Longer

`RESTRICTED` usually implies stricter safeguards, **not permission to retain indefinitely**. A highly labeled export whose purpose has ended must be handled under appropriate retention. Conversely, even if an aggregated report exports under a lower label, source obligations and protections on the originating system remain.

## 5. Dimensions of an Export Request

A request can be represented as:

```text
ExportRequest =
  Subject + Source + RequestedRows + RequestedFields
  + Classification/Categories + Purpose + Action/Format
  + Destination/Recipient + Volume + Time/Context
  + Approval/Obligations + SourceVersion
```

### 5.1. Key Attributes

| Attribute | Question |
| --- | --- |
| **Subject** | Who requests? Authenticated? Role, tenant, course assignment? |
| **Source** | Which dataset/object? Owner, version, label, original purpose? |
| **Rows** | Which records are allowed? Any cross-tenant/class/customer spillover? |
| **Fields** | Which fields are needed? Any unneeded password hashes, tokens, PII? |
| **Action** | View, single download, bulk export, external share, scheduled export? |
| **Format** | CSV, XLSX, PDF, JSON, archive, API response? |
| **Purpose** | Concrete need, output, and corresponding processing basis? |
| **Recipient** | Verified recipient, organization, role, onward-use rights? |
| **Destination** | User device, internal store, bucket, email, or third party? |
| **Volume/frequency** | How many records per run and per period? Signs of anomalous bulk extraction? |
| **Time** | How long usable? When do links/jobs/outputs expire? |
| **Approvals** | Is there an active, properly scoped approval? |
| **Policy/source version** | Which labels and data snapshot drove the decision? Still valid at download time? |

**Purpose must carry real business meaning**, not generic strings like `internal`, `debug`, or `for_future_use`. Merely setting `reason=analytics` does not justify every personal data column.

### 5.2. External Recipients Differ from Internal Recipients

When data moves to another organization or tenant, identify the recipient, permitted purposes, onward-sharing conditions, storage protections, and end-of-task disposal. Having a vendor contract **does not automatically permit sending an entire database table**. Evaluate scope, processing basis, and applicable obligations.

### 5.3. Verifying Owner and Label Version

A file at `version=3` may hold different content than the reviewed `version=2`. Policy must not reuse publication approval from an old version to export a new version. For dynamic data, establish **snapshot timing** or re-verification rules if labels/permissions change between request and execution.

## 6. Export Minimization: Fewer Rows, Fewer Columns, Less Granularity

### 6.1. Reducing Data to Fit Purpose

Suppose `learner_records` contains:

| learner_id | full_name | email | course_id | score | phone | verification_doc_ref |
| --- | --- | --- | --- | --- | --- | --- |
| L-101 | Learner A | learner-a@example.test | C-07 | 86 | 0900000001 | DOC-01 |
| L-102 | Learner B | learner-b@example.test | C-07 | 94 | 0900000002 | DOC-02 |

The auditor only requested **completion counts and average scores per course for a term**. A purpose-fit export could be:

```csv
course_id,period,completed_count,average_score
C-07,2026-Q4,138,87.6
```

Illustrative numbers are not derived from the two-row table above. Aggregated data must also check **group sizes and inference risks**; if a group contains only one person, statistics may expose that individual.

### 6.2. Four Data Reduction Techniques

| Technique | Effect | What to Check |
| --- | --- | --- |
| **Row filtering** | Export only records within scope/batch/class | Filters bound by backend permissions; never trust client |
| **Column projection** | Export only columns serving the purpose | Hidden columns, computed fields, joined tables do not leak extra data |
| **Masking/redaction** | Hide or strip values unneeded by recipient | Redaction must remove data from final file, not merely visually cover it |
| **Aggregation** | Convert per-individual data into group metrics | Metric accuracy, small groups, multi-dimensional queries, re-identification |

A valid export need not use all four techniques. Choose the option emitting **the least data still fulfilling the valid purpose** with sufficient accuracy.

### 6.3. Field-Level Policy

Example:

| Recipient Group | Fields Potentially Needed | Should Not Be Sent by Default |
| --- | --- | --- |
| Learner | Own results and certificates | Gradebooks of everyone else |
| Assigned instructor | Learner IDs, scores, grading status for assigned class | Identity verification docs if outside duties |
| Auditor | Period/course metrics, approved evidence if needed | Emails, phone numbers, tokens, system-wide learner profiles |
| Technical support | Request ID, error code, timestamp, status | Passwords, OTPs, bearer tokens, full request bodies |
| Product analytics | Aggregated metrics or minimal permitted dataset | Raw identity documents, credentials, unrelated notes |

**Never share one generic `UserFullExport` DTO across all roles.** Design purpose-specific data contracts with backend-enforced field allowlists.

### 6.4. SQL Constraining Rows and Columns

Example for gradebooks:

```sql
SELECT r.learner_id,
       r.course_id,
       r.score,
       r.assessment_status
FROM assessment_results AS r
WHERE r.course_id IN (:authorized_course_ids)
  AND r.term_id = :requested_term_id
  AND r.assessment_status = 'FINALIZED';
```

In this example, `authorized_course_ids` must be **computed by the server from verified permissions**, not taken raw from a client-supplied ID list. SQL alone does not replace purpose, format, recipient, quota, retention, source asset, and export-permission checks. Use controlled pagination/streaming for large datasets to prevent unbounded export queries from causing overload or out-of-scope leakage.

## 7. Multi-Layer Export Control Architecture

### 7.1. Decision and Enforcement Points

```mermaid
flowchart LR
    USER["Export requester"] --> API["Export API / identity"]
    API --> PDP["Policy decision: label + category + purpose + recipient"]
    PDP --> APPROVAL{"Approval needed?"}
    APPROVAL -->|"Yes"| REVIEW["Owner / privacy / security review as appropriate"]
    REVIEW --> JOB["Export orchestrator"]
    APPROVAL -->|"No"| JOB
    JOB --> QUERY["Enforce row scope / field projection"]
    QUERY --> SOURCE[("Authorized source")]
    SOURCE --> TRANSFORM["Masking / redaction / aggregation"]
    TRANSFORM --> SCAN["Inspect content and output label"]
    SCAN --> STORE[("Restricted export artifact")]
    STORE --> DELIVERY["Download/share gateway with permissions and expiry"]
    DELIVERY --> RECIPIENT["Verified recipient"]
    API --> AUDIT[("Structured audit")]
    JOB --> AUDIT
    DELIVERY --> AUDIT
```

The diagram presents a conceptual pattern. Systems may use batch services, warehouses, object stores, or direct streaming. The common rule is that **policy is never bypassed on any export branch**, especially at artifact download time after creation.

### 7.2. Architectural Principles

1. **Policy Decision Point (PDP)** evaluates requests using trusted attributes and returns `ALLOW`, `DENY`, or `REQUIRE_APPROVAL/TRANSFORM` with constraints.
2. **Policy Enforcement Point (PEP)** enforces decisions on queries, artifact generation, download APIs, and sharing paths.
3. **Data owner/source of truth** supplies governed, versioned labels, purposes, and metadata.
4. **Identity/authorization service** supplies actual identity and scope, rejecting client-asserted roles.
5. **Export worker** must not hold global read permissions to export arbitrarily using unverified client filters.
6. **Artifact store** keeps exports in restricted zones with explicit lifecycles.
7. **Audit/monitoring** records decisions and outcomes without copying sensitive content into logs.

**Do not confuse "PDP returned ALLOW" with "the whole workflow is safe."** If a job exports cleanly yet the download URL has public permissions, the output can still leak.

### 7.3. Fail Closed and Business Continuity

If the label catalog, policy service, or approval store is unreachable, systems should not automatically permit sensitive exports just to "avoid keeping users waiting." Return `RETRY_LATER`, `NEEDS_REVIEW`, or deny per policy; operationally critical flows need pre-designed controlled fallbacks.

Systems with emergency procedures may use a pre-approved, resource/time-bounded, post-audited `break-glass` workflow. Never treat every service outage as an emergency permitting unrestricted export.

## 8. Synchronous vs. Asynchronous Export

### 8.1. Synchronous Export

Suited for small, bounded outputs:

1. Authenticate caller.
2. Verify export permission for the specific scope.
3. Apply row/field constraints.
4. Serialize file safely for the target format.
5. Return data over a protected channel without logging payloads.
6. Write policy-compliant audit records.

The risk is that streaming responses can run long while roles, labels, or scopes change. Define **point-in-time permission semantics**: where snapshots/permissions lock, revocation conditions, and handling of critical mid-stream changes. Avoid assuming a single controller check covers everything.

### 8.2. Asynchronous Export

Suited for large reports or flows needing approval/transformation. Unlike synchronous export, it creates an **intermediate asset with its own lifecycle**.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Export API
    participant P as Policy/Approval
    participant W as Export Worker
    participant S as Restricted Storage
    participant D as Download Gateway
    U->>API: Create export request
    API->>P: Check scope, label, purpose, recipient
    P-->>API: Decision and constraints
    API-->>U: Job ID, status PENDING/APPROVED
    API->>W: Job with signed/trusted-lookup constraints
    W->>P: Re-verify permissions and label at execution
    P-->>W: Constraints still valid
    W->>W: Scoped query, transform, validate
    W->>S: Write artifact with label and TTL
    W-->>API: Completed / denied / failed
    U->>D: Request artifact download
    D->>P: Check permissions, recipient, expiry, revocation
    P-->>D: Allow or deny
    D->>S: Fetch artifact if allowed
    S-->>D: Content
    D-->>U: Deliver over protected channel
```

### 8.3. Three Checkpoints Requiring Control

**T1 — Request:** is the requester permitted to create a job for this data?

**T2 — Execution:** when the worker runs, are permissions, labels, purpose, recipient, and version still valid? Would output differ from approval time?

**T3 — Download/share:** at download time, is the subject still permitted to receive the artifact? Has the link expired, been revoked, or has the object's label changed?

This addresses **TOCTOU (time-of-check to time-of-use)**: decisions happen at one moment while actions execute later. Not every change demands aborting the job; define which snapshots are allowed, validity windows, and invalidating triggers.

### 8.4. Temporary Artifacts Also Need Labels and Retention

Exported files should carry:

- `artifact_id` and `source_version/snapshot_ref`.
- Evaluated label/categories for the output.
- Owner, requester, purpose, recipient, and approval reference.
- Row/column constraints, format, and transforms.
- Creation time, expiration, and disposal/revocation rules.
- Controlled events for creation, download, and deletion.

Artifacts deleted by TTL do not automatically revoke already-downloaded copies. Govern **recipient boundaries and handling accountability** rather than promising absolute revocation of local copies.

## 9. Illustrative Export Policy Configuration

### 9.1. Policy Schema

```yaml
export_policy:
  policy_id: DATA-EXPORT-LABEL-V1
  version: "1"
  owner: data-governance
  default_decision: DENY
  prerequisites:
    - authenticated_subject
    - authorized_export_action
    - verified_source_label
    - permitted_purpose
    - validated_recipient_and_destination
    - current_policy_version
  restricted_categories:
    authentication_secret:
      standard_export: DENY
      approved_path: security_incident_evidence_workflow
    identity_document:
      standard_export: DENY
      approved_path: restricted_verification_workflow
  labels:
    PUBLIC:
      external_export: REQUIRE_PUBLICATION_APPROVAL
      constraints: [approved_version_only, sanitize_metadata]
    INTERNAL:
      internal_export: ALLOW_WITH_SCOPE
      external_export: REQUIRE_OWNER_REVIEW
      constraints: [minimal_fields, time_bounded_share]
    CONFIDENTIAL:
      internal_export: REQUIRE_PURPOSE_AND_SCOPE
      external_export: REQUIRE_PRIVACY_AND_OWNER_REVIEW
      constraints:
        - row_level_scope
        - field_allowlist
        - minimize_or_mask
        - recipient_specific_access
        - artifact_expiry
        - audit
    RESTRICTED:
      standard_export: DENY
      alternate_path: APPROVED_RESTRICTED_WORKFLOW
      constraints: [case_specific_scope, restricted_delivery, audit]
  unknown_label: RESTRICT_AND_REVIEW
  partial_scan: RESTRICT_AND_REVIEW
  scheduled_job_revalidation: REQUIRED
  artifact_download_revalidation: REQUIRED
  artifact_retention_ref: export-artifact-lifecycle
```

This is a **simulated configuration** expressing policy intent, not a file ready to load directly into AWS IAM, Azure, GCP, or other systems. To implement it, define exact `REQUIRE_*` actions, integrate PDP/PEP, build approval models, and enforce real export constraints. Never accept `PUBLIC` simply because a creator self-tagged the file.

### 9.2. Sample Export Request

```json
{
  "source": {
    "datasetId": "assessment-results",
    "snapshotRef": "term-2026-Q4-approved"
  },
  "action": "EXPORT_DERIVED",
  "purposeId": "external_course_completion_review",
  "selectedFields": [
    "course_id",
    "term_id",
    "completed_count"
  ],
  "requestedRecipientRef": "approved-auditor-org-01",
  "destinationType": "managed_external_portal",
  "format": "CSV",
  "requestedExpiry": "2026-12-15",
  "requestRef": "EXPORT-REQ-0142"
}
```

User-supplied parameters are merely **requests**. The server must verify real session identity, dataset permissions, purpose, recipient, label sources, and maximum allowed expiry under policy; reject `selectedFields` or `requestedExpiry` if out of bounds.

### 9.3. Sample Decision Output

```json
{
  "requestRef": "EXPORT-REQ-0142",
  "decision": "ALLOW_WITH_CONSTRAINTS",
  "policyVersion": "DATA-EXPORT-LABEL-V1:1",
  "authorizedSourceRef": "assessment-results",
  "authorizedProjection": [
    "course_id",
    "term_id",
    "completed_count"
  ],
  "rowScopeRef": "approved-external-review-scope",
  "minimumGroupSizePolicyRef": "aggregation-disclosure-control",
  "recipientRef": "approved-auditor-org-01",
  "artifactProtection": "CONFIDENTIAL_REVIEW",
  "delivery": "recipient_specific_portal",
  "artifactRetentionRef": "export-artifact-lifecycle",
  "auditRef": "EXPAUD-0142"
}
```

This output represents the state **after conditions have been verified**; never allow clients to craft `rowScopeRef` or `authorizedProjection` directly. An `ALLOW_WITH_CONSTRAINTS` decision only holds meaning if workers and download gateways enforce every constraint.

## 10. Pseudocode and Java Illustration of Control Points

### 10.1. Pseudocode from Request to Artifact

```text
function requestExport(authenticatedActor, requestedExport):
    source = loadSourceFromTrustedCatalog(requestedExport.sourceId)
    if source is UNKNOWN or source.labelState != VERIFIED:
        return REQUIRE_REVIEW

    actorScope = loadAuthorizedScope(authenticatedActor, source)
    if actorScope.isEmpty:
        return DENY

    purpose = validatePurposeForActorAndSource(
        authenticatedActor, source, requestedExport.purposeId
    )
    recipient = verifyRecipientAndDestination(
        requestedExport.recipientRef, requestedExport.destination
    )
    if purpose is INVALID or recipient is INVALID:
        return DENY

    proposedFields = intersect(
        requestedExport.requestedFields,
        allowedFieldsForPurpose(source, purpose)
    )
    if proposedFields is EMPTY:
        return DENY

    decision = policy.evaluate(
        actor=authenticatedActor,
        source=source,
        action=EXPORT,
        purpose=purpose,
        recipient=recipient,
        authorizedRowScope=actorScope,
        fields=proposedFields
    )
    if decision == DENY:
        return DENY
    if decision requires approval:
        return PENDING_APPROVAL

    job = persistConstrainedExportJob(decision, source.version)
    return job.id

function executeExport(job):
    current = revalidateJobAndPolicy(job)
    if current not permitted:
        return CANCEL_OR_REVIEW
    rows = readRowsWithServerEnforcedScope(current)
    output = transformAndSerialize(rows, current.allowedFields)
    if not outputMeetsOutputControls(output, current):
        return QUARANTINE_AND_REVIEW
    artifact = storeProtectedArtifactWithLabelAndTTL(output, current)
    auditExportResultWithoutPayload(job, artifact)
    return artifact.id

function downloadExport(actor, artifactId):
    artifact = loadArtifact(artifactId)
    if not authorizeDownloadNow(actor, artifact):
        return DENY
    auditDownloadWithoutSecrets(actor, artifact)
    return controlledDelivery(artifact)
```

The crux is that exported data is **read using a server-determined scope**. A field allowlist fails if queries still return other tenants' rows, and tenant filters fail if files still include tokens or disallowed columns.

### 10.2. Java Type Model for Export Decisions

```java
import java.time.Instant;
import java.util.Set;

enum ExportDecisionType {
    DENY,
    REQUIRE_REVIEW,
    REQUIRE_APPROVAL,
    ALLOW_WITH_CONSTRAINTS
}

enum ExportAction {
    DOWNLOAD_SINGLE,
    EXPORT_SELECTED,
    EXPORT_BULK,
    SHARE_EXTERNAL
}

record ExportPrincipal(
        String subjectId,
        String tenantId,
        Set<String> roles
) {}

record ExportSource(
        String datasetId,
        String versionRef,
        String classification,
        Set<String> categories,
        String ownerId,
        boolean labelVerified
) {}

record ExportRequest(
        String sourceId,
        ExportAction action,
        String purposeId,
        Set<String> requestedFields,
        String recipientRef
) {}

record ExportConstraints(
        String rowScopeRef,
        Set<String> allowedFields,
        String recipientRef,
        Instant expiresAt,
        String exportPolicyVersion
) {}

record ExportDecision(
        ExportDecisionType type,
        ExportConstraints constraints,
        String reasonCode
) {}

interface ExportPolicyService {
    ExportDecision evaluate(
            ExportPrincipal principal,
            ExportSource source,
            ExportRequest request
    );
}
```

This is an **interface model**, not a complete implementation. `rowScopeRef` must bind on the server to protected filters/conditions; `ExportPrincipal` must come from a trusted identity context; downstream services must enforce constraints. Real systems must guard against nulls, changing data, approvals, result tokenization, and policy engine errors/timeouts.

### 10.3. Controls That Cannot Rely on UI Alone

- Hiding an "Export" button does not stop direct API calls.
- Blocking a URL in the frontend does not prevent users with broad bucket rights from downloading via storage APIs.
- Holding an `ADMIN` role does not replace policy on special export actions.
- Checking classification in the controller without checking in the worker permits authorization bypasses.
- Blocking parameter edits in the UI does not replace backend validation.
- Download links issued at job completion do not guarantee the recipient still holds permissions at download time.

## 11. Format-Specific Technical Export Controls

### 11.1. CSV and Spreadsheets

CSV looks simple yet carries distinct risks:

- **CSV/Formula injection:** cells starting with characters or patterns treated as formulas by spreadsheet tools can trigger unintended behavior when opened. Apply safe serialization suited to target tools and organizational standards—never trust arbitrary input values.
- **Delimiter/escaping/encoding:** data containing delimiters, newlines, or quotes must serialize cleanly to prevent row/column splitting and data leakage.
- **Header/column drift:** newly added schema columns must never sneak into exports via `SELECT *`.
- **Spreadsheet metadata:** sheet names, hidden sheets, formulas, external links, comments, or pivot caches can leak extra data.
- **Size limits:** spreadsheets should not serve as unbounded dumps of millions of records without proper approval and safeguards.

**Do not treat standard CSV escaping as sufficient against formula injection.** Design cell handling per target software, import workflows, and test against formula-triggering patterns. Also preserve data accuracy: any escaping modifications must be communicated or safely reversible if business workflows require exact values.

### 11.2. PDF

A PDF document can contain:

- Text layers even where content is covered by drawn rectangles.
- Author, title, or software metadata.
- Attachments, annotations, form fields, or hidden content layers.
- Unapproved draft versions.

If policy requires **redaction**, strip data from the actual output file and verify it; a "Confidential" watermark or visual overlay is insufficient. Separate public PDF releases from unpublished source versions.

### 11.3. JSON/API Export

APIs easily serialize full entities accidentally, leaking new fields after code changes. Use DTOs/projections with purpose- and version-scoped field allowlists; enforce row authorization, scope, pagination, and rate/volume limits.

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedLearners": 138
}
```

Never return the entire `LearnerRecord` entity containing email, password verifier, phone, notes, and verification metadata just so a client can read `completedLearners`.

### 11.4. Archive/ZIP and Mixed Files

ZIP packages may contain unclassified files, duplicates, failed artifacts, credentials, or directory structures leaking information. Inspect **manifest and contents** before permitting release where supported. Treat encrypted or unreadable archives as unverified and route to review.

A package's label must not fall below the protection required for the most sensitive file inside when separate permissions cannot be enforced. Labeling a ZIP `INTERNAL` does not legitimize bundling `RESTRICTED` documents inside.

### 11.5. Charts and Dashboard Snapshots

Aggregated tables or charts can leak data via tooltips, underlying data exports, small groups, or metadata attributes. Separate exporting **underlying data** from exporting visual images. Users permitted to view an aggregate chart should not automatically download the full raw backing table.

## 12. Distribution Channels and Download Controls

### 12.1. Artifact Protection

Export artifacts containing sensitive data should sit in storage with:

- Least privilege; never public by default.
- Architecture-appropriate encryption in transit and at rest.
- Protected labels and recipient/purpose metadata.
- Artifact-specific TTLs or lifecycle policies.
- Auditing for creation, reads, downloads, shares, and deletion.
- Revocation mechanisms where platform-supported.
- Version controls and object keys that do not leak PII.

Encryption **does not** replace deciding whether to export and to whom. Recipients able to decrypt can still misuse or copy data out of purpose.

### 12.2. Presigned Links and Download Paths

A presigned URL can assist file downloads from object storage, provided it is governed:

- Expiry aligned with label and task.
- Scoped to **the exact object and action**, not a broad prefix/bucket.
- Controlled link issuance and transmission, avoiding logs or unneeded channels.
- Recipient verification or authenticated download gateways when risk warrants it.
- Invalidation mechanisms when recipient permissions change or objects revoke; never assume every URL revokes instantaneously.
- Binding to the specific artifact version to avoid serving altered content.

A 15-minute link can still be forwarded by the recipient during those 15 minutes. Link expiry narrows the risk window but **does not turn a bearer URL into identity-bound authorization**.

### 12.3. Email, Partners, and Third Parties

When sending files externally, evaluate recipient identity, channel, processing terms, allowed data, duration, copy storage, and end-of-purpose disposal.

When emailing distribution lists, verify actual recipients to avoid blasting full tables to broad groups. For sensitive files, an authenticated portal with download tracking and matching expiry often fits better than email attachments.

### 12.4. Downloads Are Auditable Security Events

Audits should record **subject, action, resource, timestamp, count, outcome, policy version, verified recipient/destination, and request ID**—never raw files or download tokens. For view/preview paths, design purpose-bound logging and retention to avoid excessive monitoring.

## 13. DLP, Volume Monitoring, and Abuse Limits

### 13.1. DLP Before and After Transformation

DLP mechanisms can catch PII or secrets in exports. However:

- Detectors can err or fail to read archives.
- Masked/aggregated data must still be checked for purpose fit and inference risk.
- Scanners do not decide whether an operation holds a legal or contractual basis.
- Sending content to a scanner is itself a **data processing activity** requiring governance.

If scanning fails or coverage is incomplete, never assume "safe to share." Provide a risk-based review or denial path.

### 13.2. Monitoring Export Anomalies

Useful signals:

| Signal | Question to Investigate |
| --- | --- |
| Spike in hourly exports | Valid business event or anomalous extraction? |
| Exporting across many courses/tenants | Overly broad actor scope or filter bug? |
| Sudden recipient/destination change | Approved purpose shift or compromised account? |
| Repeated denied exports followed by retries | User needing guidance or probing permissions? |
| Excessive links created or overdue links | Are lifecycle and permission reviews enforced? |
| Credentials/secrets appearing in logs/debug | Excess capture or handling path? |
| Job outputs far exceeding approved scope | Query, join, row-scope, or config bug? |

Volume limits and rate limits do not solely protect availability; they curb mass exfiltration risk. However, **small volume does not prove legitimacy**: a single token or identity document can still be highly sensitive.

### 13.3. Do Not Create New Privacy Risks from Monitoring

Export telemetry should not store full email lists or complete file contents in logs just to spot anomalies. Prefer event IDs, data categories, row/column counts, volume bands, actor/recipient references, and policy outcomes with segregated access controls.

Where content is needed for investigation, use a purpose-governed, time-bounded, tightly controlled evidence store rather than pushing payloads into broad observability tools.

## 14. Label Propagation, Copies, and Data Lineage

### 14.1. Creating an Export Artifact Creates a New Data Object

An `assessment-report.csv` generated from a database must record:

- Source and snapshot/version.
- Row filters, column projections, masking/aggregations applied.
- Independently assessed label/categories of the output.
- Requester, recipient, and purpose.
- Artifact retention policy.
- Where it may have been copied, downloaded, or forwarded.

**Never strip labels merely because a file sits in a `downloads` folder**, nor claim anonymity simply by swapping email for `learner_id`.

### 14.2. Export Data Path Diagram

```mermaid
flowchart TD
    SOURCE[("Source data with labels and owner")]
    QUERY["Row/column filter by purpose and rights"]
    TRANS["Mask / redact / aggregate"]
    ART[("Export artifact with its own label")]
    LINK["Download portal / expiring link"]
    CLIENT[("Device download")]
    EMAIL[("Email / partner copy")]
    PREVIEW[("Preview / search index")]
    BACKUP[("Backup / version / snapshot")]
    SOURCE --> QUERY --> TRANS --> ART
    ART --> LINK --> CLIENT
    CLIENT --> EMAIL
    ART --> PREVIEW
    ART --> BACKUP
```

When sources receive deletion requests or label upgrades due to newly discovered sensitivity, data maps/lineage must trace related exports. Organizations may not be able to delete screenshots taken by others; honestly report actual control scope and handle corresponding obligations.

### 14.3. Source and Artifact Labels May Differ

| Transformation | What to Evaluate |
| --- | --- |
| Verbatim copy | Must not drop source protection obligations |
| Stripping personal data | Is the final file truly free of sensitive content and metadata? |
| Group statistics | Can individuals be inferred via small groups or cross-referencing other reports? |
| Multi-source join | Does it create new sensitive attributes or stronger inference? |
| OCR/parsing | New text indexes may expose PII previously hidden in images |
| Format conversion | Were labels lost, or comments, formulas, attachments, or metadata added? |

Downgrading requires content-based justification, authority, and proper review. Do not make "max label" the sole inflexible rule for every transform, though it works well as a conservative default until derived outputs are proven safe.

## 15. Retention, Revocation, and Deletion of Export Artifacts

### 15.1. Four Distinct Timeframes

**Source retention:** how long original data stays per purpose/obligations.

**Artifact retention:** how long generated CSVs/PDFs persist in temporary storage.

**Link/access duration:** how long recipients can download from the portal.

**Recipient processing duration:** governed by purpose, contracts/regulations, and procedures; may differ from link duration.

Do not conflate these four clocks. Link expiration does not mean the stored file was deleted. Deleting the artifact from export storage does not erase copies already downloaded by recipients.

### 15.2. Export Lifecycle

```text
REQUESTED -> POLICY_CHECK -> APPROVAL_IF_REQUIRED
          -> RUNNING -> VALIDATING_OUTPUT -> READY
          -> DELIVERED / PARTIALLY_DELIVERED
          -> EXPIRED / REVOKED -> RETENTION_PROCESSING
          -> VERIFIED_CLOSED
```

Not every system uses all of these states. What matters is distinguishing **approved**, **artifact created**, **downloaded**, **access revoked**, and **disposed per retention**.

### 15.3. When an Export Must Be Cancelled/Disposed

1. Identify artifact ID and source lineage.
2. Check for evidence-preservation obligations or scoped exceptions.
3. Stop recurring scheduled jobs and revoke links/access once purpose ends.
4. Dispose of primary artifacts, versions, caches, previews, indexes, and logs per policy.
5. Review copies transferred to internal or external systems.
6. Assess backups and post-restore reconciliation workflows.
7. Record actual status with evidence—never merely mark a ticket `CLOSED`.

When an export contains data subject to a valid deletion request, verify derived outputs and applicable retention exceptions. Never use `RESTRICTED` as an excuse to retain indefinitely.

### 15.4. Restore Must Not Re-Publish Old Data

A backup taken before a link was revoked or an account was deleted can restore both artifacts and old ACLs/links. Restore workflows must reconcile post-snapshot events: label updates, approvals, permissions, expiries, deletions, and recipient states.

Restore into an **isolated controlled zone** before exposing artifacts on download paths; check consistency, labels, and retention. A matching backup hash does not prove the artifact is still allowed to be shared under today's purpose.

## 16. Approvals, Exceptions, and Accountability

### 16.1. When Is Authorized Review Needed?

Cases typically requiring policy review:

- Exporting sensitive documents outside the organization.
- Exporting large volumes of personal data or multi-tenant data.
- Downgrading labels prior to sharing.
- Using data outside its original purpose.
- Creating test datasets from production data.
- Retaining exports past standard limits.
- Tooling unable to enforce masking, access limits, or recipient constraints.

This is not an automatic list of approved exceptions. Assess legal/policy basis, necessity, alternatives, and applicable regulations.

### 16.2. Special Export Request Form

| Field | Content |
| --- | --- |
| `request_id` | Unique identifier |
| `requester/owner` | Requester and data owner |
| `source_id/label/version` | Source and classification state |
| `business_purpose` | Specific target outcome |
| `recipient/destination` | Verified recipient and receiving region |
| `rows/fields/period` | Exact scope |
| `alternatives_assessed` | Why projection, masking, or aggregation fell short if raw data is requested |
| `risk/legal_review` | Appropriate scoped assessment outcome |
| `compensating_controls` | Safeguards where standard controls cannot apply |
| `approval/validity` | Authorized approver and expiration |
| `delivery_and_closure` | Delivery method, monitoring, revocation, copy disposal, closure evidence |

Never paste raw personal data, passwords, or secrets into ticket descriptions. Link to access-controlled objects/evidence stores. A caller-submitted `legal_approved=true` flag is never trustworthy verification.

### 16.3. Separation of Duties

| Role | Responsibility |
| --- | --- |
| Requester | Describes purpose and minimal data needs |
| Data owner | Verifies dataset, recipients, and limits |
| Privacy/legal in scope | Evaluates processing conditions and obligations |
| Security/risk | Assesses egress, links, categories, technical safeguards |
| Approver | Grants or denies within delegated authority |
| Implementer / export worker owner | Enforces constraints and artifact lifecycle |
| Reviewer/auditor | Reconciles request, config, outcomes, and closure evidence |

One person should not propose, approve, grant export access, and verify completion in high-risk cases. Separate duties proportionate to organizational scale and sensitivity.

## 17. End-to-End Scenario: Auditor Needs a Completion Report

### 17.1. Context

A learning platform has three sources:

| Source | Content | Illustrative Label/Tags |
| --- | --- | --- |
| `learners` | ID, email, phone, account info | `CONFIDENTIAL`, `personal_data` |
| `assessment_results` | Learner, course, score, completion status | `CONFIDENTIAL`, `assessment_result`, `integrity_critical` |
| `verification_documents` | Scanned certification documents | `RESTRICTED`, `identity_document` |

An external auditor requests quarterly completion counts by course. An academic staff member with permission to view learner profiles proposes exporting all three tables and emailing them so the auditor can aggregate them directly.

### 17.2. Requirement Analysis

| Question | Initial Conclusion |
| --- | --- |
| Purpose | Reconcile course/period completion statistics |
| Recipient | Specific verified auditor within contracted scope of work |
| Required data | Course ID, period, completed count, possibly metric definitions |
| Data unneeded by default | Email, phone, passwords, ID documents, full submissions |
| Integrity risks | Double counting, wrong period, wrong completion definition, duplicate events |
| Confidentiality risks | Identifiable small groups, detailed raw exports sent externally |
| Channel | Recipient-specific sharing portal with expiry and audit |
| Endpoint | When reconciliation completes per policy and recipient terms |

### 17.3. Designing the Data Contract

An output could be:

```json
{
  "reportType": "course_completion_summary",
  "period": "2026-Q4",
  "metricDefinitionVersion": "completion-rule-v2",
  "rows": [
    {
      "courseId": "C-07",
      "completedLearners": 138
    },
    {
      "courseId": "C-12",
      "completedLearners": 92
    }
  ]
}
```

Numbers are **synthetic**, not production figures. Reconcile at source, check small groups, release conditions, and confirm statistics truly satisfy audit needs. If the engagement requires inspecting individual certificates by record, **assess and approve a separate data contract** rather than using an aggregated contract to justify sending raw documents.

### 17.4. Policy-Compliant Export Flow

1. Requester selects purpose `external_course_completion_review`, recipient, and reporting period.
2. Backend verifies requester permissions and source ownership.
3. Policy recognizes source contains personal data while output requires statistics only.
4. Query constrains period and completion rules; deduplicates by the right business unit.
5. Aggregation executes inside a trusted zone; avoid sending PII to unnecessary distributed workers.
6. Verify counts and small-group inference risk.
7. Review/approve recipient, purpose, and output artifact label.
8. Store artifact in a protected zone with time-bounded access for the exact recipient.
9. Audit records decision, row counts/volume, release version, and downloads—without logging individual emails.
10. When purpose ends, revoke links and process exports, copies, and backups per policy.

### 17.5. Flaws to Catch with Tests

- Changing `courseId` in the request to retrieve an unauthorized class's data.
- Injecting an `email` column via query parameters disallowed by policy.
- Using an `INSTRUCTOR` role to export all courses instead of assigned ones.
- Re-running a job after approval expired or the recipient was revoked.
- Downloading an artifact using another user who possesses the URL without authorization.
- Skipping small-group checks in aggregation.
- Exporting `verification_documents` simply because they share an owner with gradebooks.
- Placing files in a public bucket or issuing URLs outliving the approved window.
- Restoring a snapshot that revives revoked links.

### 17.6. Exception Case: Individual Records Needed

If the auditor demonstrates needing to inspect a specific set of certificates, propose a constrained package:

- Selected list of cases/certificates and rationale.
- Minimal fields; never include credentials or unrelated details.
- Verified recipient and processing conditions.
- Masked/redacted copies if they satisfy the purpose.
- Approval workflow aligned with sensitivity, basis, and obligations.
- Access window, non-onward-sharing obligations, and copy disposal.

Never treat "for audit" as a default reason to open all personal records.

## 18. Responding to Improper Exports

### 18.1. Scenario: Download Link Leaks to an Unsuitable Channel

A `CONFIDENTIAL` export job generates an overly permissive download URL, which gets logged in APM. Upon detection:

1. **Contain:** restrict/revoke the download path, stop the job, or move the artifact to a secure zone per runbook.
2. **Preserve evidence:** retain minimal evidence of request, policy, link, downloads, and timestamps; do not replay the URL inside tickets.
3. **Assess:** identify data types, potential accessors, observed downloads, and log/index/cache scope.
4. **Remediate:** fix link generation policies, scrub/rotate logs, and handle copies within control boundaries.
5. **Notify/escalate:** evaluate notification or affected-individual support duties under applicable obligations.
6. **Verify:** confirm old URLs no longer grant out-of-scope access, add regression tests, and capture closure evidence.

**Accessibility does not prove downloading occurred**; yet **lacking access logs does not prove no access occurred**. Clearly distinguish verified facts from unknowns.

### 18.2. Scenario: Label Lost When Copying to Analytics Warehouse

A batch job exports learner tables to a warehouse without propagating the `personal_data` tag, causing the target warehouse to apply broad default permissions.

Actions:

- Restrict read/export access on the target store pending assessment.
- Trace origin and list affected tables, partitions, and exported/cached queries.
- Fix data contracts and versioned label propagation.
- Enforce `REVIEW/RESTRICT` as default when tags are missing—never `PUBLIC`.
- Verify effective permissions across tables, BI exports, APIs, and downloads.
- Audit, re-test, and review outputs created during the defect window.

## 19. Acceptance Testing for Export Policy

### 19.1. Test Cases

| Case | Expectation |
| --- | --- |
| Missing or `UNVERIFIED` source label | No broad export; review or deny |
| User sends `classification=PUBLIC` | Never overrides trusted label or skips checks |
| Instructor exports another class | Denied via row/course scope |
| User with read access lacks `EXPORT_BULK` | Bulk export denied |
| Object tagged `authentication_secret` | Excluded from standard report exports |
| `personal_data` category with external recipient | Enforces purpose, recipient, approval, and minimization |
| Request adds column outside allowlist | Column omitted from artifact |
| CSV contains formula-like strings | Safely handled per target format without breaking business accuracy uncontrolled |
| PDF hides text only with drawn shapes | Fails redaction validation |
| ZIP scan fails | `NEEDS_REVIEW` or deny; never released |
| Job pending approval; label escalates before execution | Re-evaluates; does not honor stale ALLOW blindly |
| Account revoked after job completion | Gateway blocks artifact download |
| Link forwarded to another user | Cannot bypass identity checks when recipient-specific policy applies |
| Artifact expired while file remains in storage | Lifecycle deletes/reviews; not merely UI-blocked |
| Old backup restored | Does not reopen revoked permissions or versions |
| Export misses small-group review | Does not auto-downgrade or emit inferable counts |
| Repeated huge export requests | Enforces quotas, audits, and abuse controls per policy |
| Logs/Audit | Excludes raw files, tokens, OTPs, sensitive URLs |
| Test environment receives production copy | Requires scope/minimization/approval or synthetic replacement |
| Policy service unavailable | Never fails open for sensitive data |

Test suites should use synthetic data and test identities with representative permissions rather than exporting real learner tables "for quick verification."

### 19.2. Operational Metrics

| Metric | Meaning |
| --- | --- |
| Percentage of exports with valid labels and purposes | Governance coverage |
| Percentage of exports using projection/masking/aggregation | Minimization practice |
| Count of out-of-scope bulk exports blocked | Exposure and excess-access detection |
| Count of expired artifacts still present | Lifecycle gap |
| Count of external links still valid post-project | Revocation gap |
| Percentage of downloads re-checking permissions | T3 control effectiveness |
| Count of missing/stale labels triggering reviews | Catalog and propagation quality |
| Count of DLP secret detections in exports | Improper payload detection |
| Row/column count variance vs. approved scope | Out-of-scope query or serializer detection |
| Percentage of incidents closed with copy verification | Actual remediation quality |

A rise in blocked exports does not necessarily mean more attackers; new policies often surface previously unchecked flaws. Analyze root causes and real impact.

## 20. Common Misconceptions

| Misconception | Why It Is Wrong | Proper Understanding |
| --- | --- | --- |
| "If you can view it, you can download it." | Export creates copies able to leave the system | Authorize read/download/export independently |
| "Checking the label alone is enough." | Purpose, recipient, row scope, category, and context also matter | ABAC and business conditions |
| "Unlabeled file means public." | May be unscanned or stripped of tags | Default restrict/review |
| "Masked means definitely free of PII." | Linkability, hidden columns, or originals may persist | Verify transforms and final files |
| "Encrypted means it can be sent to anyone." | Recipients with keys can still use data | Verify permissions and sharing conditions |
| "Expiring signed URL means only the grantee can download." | Bearer URLs can be forwarded | Enforce recipient controls and risk-based expiry |
| "Approving export at job creation is enough." | Permissions/labels may change before execution | Revalidate at execution and download |
| "CSV export carries no risk." | Formula injection, delimiters, extra columns, encoding | Safe serializers and field allowlists |
| "BI dashboard shows aggregates, so raw download is fine." | Underlying data may hold personal records | Separate visualization view from raw export |
| "`RESTRICTED` label means keep forever." | Retention depends on purpose/obligations | Lifecycles and authorized exceptions |
| "Revoking a link deletes downloaded files." | Local copies may remain | Govern recipients/copies and track real state |
| "Jobs run under admin service accounts, so skip row scope." | Service accounts can read past requester rights | Bind constraints to workers and queries |
| "With DLP, skip recipient review." | DLP inspects content, not every legal basis or purpose | DLP complements policy and owners |
| "Just log entire exports for auditing." | Creates a new sensitive store in logs | Audit metadata, link to access-controlled evidence |

## 21. Applied Exercise

A learning platform exposes an API letting instructors download grade CSVs for assigned classes. Support wants to export app logs; analytics wants learning histories for dashboards; an external auditor needs completion evidence. Datasets carry `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED` labels and `personal_data`, `assessment_result`, `authentication_secret`, `identity_document` category tags.

**Requirements:**

1. Build a `label x action x recipient x purpose` matrix with `ALLOW/DENY/REVIEW/ALLOW_WITH_CONSTRAINTS` decisions.
2. Explain why `READ` does not implicitly grant `EXPORT_BULK`.
3. Define minimal fields for three outputs: instructors, course statistics, and auditors.
4. Propose row scoping so instructors cannot export other classes' data.
5. Explain how the backend prevents clients from injecting `email`, `phone`, or `password_verifier` into exports.
6. Design an asynchronous job flow enforcing checks at request, execution, and download.
7. Contrast risks and limits of presigned URLs versus recipient-authenticated download portals.
8. Create sample CSV input containing formula-injection risks and describe safe handling aligned with target software.
9. Analyze post-masking/aggregation output labels, including very small statistical groups.
10. Design an artifact schema with source ref, output label, purpose, owner, recipient, TTL, and audit.
11. Outline procedures for closing an export, revoking links, deleting artifacts, and checking backups.
12. Describe handling when the policy service loses connectivity before a worker runs.
13. Write a test case where a label upgrades from `INTERNAL` to `RESTRICTED` while a job awaits execution.
14. List where data can persist post-export and the certainty level of revoking each location.
15. Design metrics detecting out-of-scope exports and conditions triggering investigations.

**Grading hints:** A strong answer does not simply state "CONFIDENTIAL needs approval." It specifies **purpose, required data, recipient, action, backend constraints, protection of generated files, and end-of-life events**. Exceptions must carry evidence and expiration without erasing source labels or opening permanent permissions.

### Label-Based Export Policy Implementation Checklist

- [ ] All export paths identified: UI, API, BI, batch, email, links, file shares, ETL, tests/backups.
- [ ] `READ`, `DOWNLOAD`, `EXPORT`, `EXPORT_BULK`, and `SHARE_EXTERNAL` evaluated separately.
- [ ] Source labels, categories, and metadata have owners, versions, and trusted states.
- [ ] Missing labels or insufficient scans never default to public export.
- [ ] Clear policies handle mixed-label datasets, derived data, and multi-source exports.
- [ ] Tenant, course, user, and record permissions enforced server-side.
- [ ] Purpose-scoped column/field allowlists used; full entities never exported by default.
- [ ] Row filtering, masking, redaction, or aggregation evaluated pre-export.
- [ ] CSV/XLSX/PDF/API formats serialized and validated for format-specific risks.
- [ ] Recipients, target channels, expirations, and onward-sharing limits enforced.
- [ ] Authorized approvals required for sensitive cases and valid exceptions.
- [ ] Async jobs revalidate permissions/labels before running.
- [ ] Download gateways verify recipient, expiry, and revocation status.
- [ ] Temporary artifacts carry labels, owners, purposes, lineage, and retention.
- [ ] Links/buckets never public by default; audited with appropriate expiry.
- [ ] Raw files, tokens, OTPs, and sensitive URLs excluded from logs/telemetry.
- [ ] DLP, small groups, data quality, and integrity of aggregated reports reviewed.
- [ ] Downloads, emails, caches, previews, indexes, versions, backups, tests, and partners inventoried.
- [ ] Revocation, deletion execution, and evidenced completion workflows established.
- [ ] Regression tests cover missing labels, cross-tenant checks, stale approvals, TOCTOU, and service outages.

## 22. Key Takeaways

**Label-based export policy does not merely decide whether a "Download" button is enabled.** It governs transforming labeled data into new copies capable of leaving management boundaries. To stay both secure and useful, policies must evaluate **data labels and categories + record-level permissions + purpose + recipient and destination + data reduction + safeguards + retention and traceability**.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the practice sequence is **inventory, classify -> define purpose and scope -> decide export -> filter/mask/aggregate -> verify output content and labels -> authorized distribution -> audit, revoke, retain/delete, and manage copies**. Never downgrade labels or over-grant access simply to unblock users; design **the smallest export, to the right recipient, at the right time, with enforced and verified obligations**.

**Guidance references:** NIST SP 800-53 for access control, information protection, auditing, and data transmission; NIST Privacy Framework for minimization and data risk governance; OWASP Authorization Cheat Sheet and CSV Injection guidance for authorization and exported files; official documentation of your storage, BI, or API platforms to verify IAM, presigned link, versioning, and lifecycle semantics. Matrices, schemas, snippets, and scenarios in this lesson are for learning only; real deployments must align with applicable policies, contracts, and obligations.
