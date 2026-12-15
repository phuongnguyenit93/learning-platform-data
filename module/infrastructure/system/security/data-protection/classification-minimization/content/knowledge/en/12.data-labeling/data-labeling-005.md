# Object-level labeling

## 1. Why is object-level labeling needed?

An online learning platform has a bucket storing learning materials and files uploaded by learners. The same bucket may contain published syllabi, personal assignment submissions, grade sheets, certificate verification documents, and temporary exports for troubleshooting. If the organization only classifies the whole bucket as `INTERNAL`, a single blanket rule fails to express actual needs: syllabi need to be published; grade sheets must be restricted by class; identity documents need stricter access scope.

Conversely, relying solely on filenames such as `public-outline.pdf` or `private-score.csv` easily leads to misclassification when files are renamed, copied, or updated with new content. A file named "public" can still contain phone numbers in metadata, comments, or hidden pages.

**Object-level labeling** is attaching and managing **data classification/governance attributes** at **a specific object**, such as a file, blob, record, event, document version, or derived data product. Labels describe how the organization **assesses and must handle** the object's content: sensitivity level, data category, purpose, accountable owner, and related protection constraints.

Labels must lead to verifiable control decisions: where the object may be stored, who may read or write it, whether it may be shared externally, whether masking is needed, how long it is kept, and which copies must be deleted. **Writing a string `classification=RESTRICTED` into metadata does not automatically protect an object** unless access points and operational workflows actually use that value to enforce policy.

This lesson belongs to the **Label** chapter in the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module: *designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scopes; applying masking, collection limitation, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle*.

### Learning objectives

After this lesson, learners can:

1. Explain how object-level labels differ from labels on buckets, tables, folders, fields, and accessing subjects.
2. Design a label schema with classification tier, data category tags, owner, verification source, status, version, and review triggers.
3. Distinguish **label**, **metadata/tag**, **ACL**, **policy**, **encryption**, and **retention**, avoiding conflating them.
4. Apply labels at object creation, external ingestion, copying, transformation, aggregation, and data export.
5. Use labels as inputs to control reading, downloading, sharing, editing, searching, and deletion by context.
6. Analyze risks such as lost labels on copy, unauthorized relabeling, version drift, scanner false negatives, and unenforced labels.
7. Combine labels with minimization, purpose limitation, data lineage, retention, and log/backup/test controls.
8. Build operational workflows and test cases for an object repository holding learning materials.

## 2. What is an object in classification?

The word **object** does not only mean "a file in object storage." It is a unit of data that a system **can identify, authorize, attach attributes to, and manage across its lifecycle**.

| Object type | Example | Feasible labeling granularity |
| --- | --- | --- |
| **Object storage blob** | `submissions/L-101/essay.pdf` | Object, object version, collection by prefix |
| **File share document** | `Scores_2026.xlsx` | File, version; folder as default |
| **Database record** | Profile `learner_id=L-101` | Row/document, field group, or entire dataset |
| **Event/message** | `certificate_issued`, `user_registered` | Event schema, individual message/payload when needed |
| **Data product** | `monthly_completion_report` | Dataset, partition, published artifact |
| **Archive/package** | `verification_bundle.zip` | Package and each file inside if tools/workflows support it |
| **API response artifact** | Certificate PDF generated on demand | Issued file, version, or export copy |
| **Backup/snapshot** | Learning progress snapshot | Whole block copy, scope covering contained data |

Systems must choose a **reasonable granularity**. Labeling a folder is fast yet can hide differences between files; labeling every cell in every spreadsheet can create high overhead. A pragmatic rule is: **classify at sufficient granularity to enforce permissions, manage sharing, and apply retention for the right purpose**, combined with area-wide protections when content cannot be separated.

### 2.1. Mixed-content objects

A document has 12 pages of course introduction and 1 page of personal grades. If permissions or distribution cannot be split per page, **the entire object must be handled commensurately with the most sensitive part**. To publish the first 12 pages, create a **derived object** with sensitive content genuinely removed, inspect comments/metadata, and assign a new label with evidence.

A harmlessly named ZIP file may also contain `RESTRICTED` documents. Scanning only the ZIP filename is insufficient. If content cannot be read due to encryption or unsupported formats, mark its status as **unverified**, never defaulting to `PUBLIC`.

### 2.2. Object ID differs from path

Paths or filenames can change. A good system should use a stable `object_id` (and `version_id` when needed) in the catalog so a renamed object is not mistaken for a new one. Also record `container_id`, current path, and relationship to the original.

Do not use paths containing emails, ID numbers, or customer names as security labels. Metadata and paths can also leak private information via logs, URLs, or notifications.

## 3. Label, tag, metadata, ACL, and policy: five distinct layers

| Concept | Role | Example | Common mistake |
| --- | --- | --- | --- |
| **Classification label** | Expresses assessment of sensitivity/protection requirements | `CONFIDENTIAL` | Treating a label as automatic access permission |
| **Data category tag** | Describes data type/obligations | `personal_data`, `authentication_data` | Treating one tag as a complete classification tier |
| **Object metadata/technical tag** | Where attributes or references are stored | `label_id=LBL-827` | Assuming metadata cannot be modified or is always preserved on copy |
| **ACL/IAM/authorization** | Decides whether an identity may perform an action | Instructor group allowed to read their class's submissions | Assuming folder read permission allows sharing every file |
| **Policy and enforcement point** | Uses label, subject, action, and context to decide | Block downloading `RESTRICTED` outside the organization | Writing policy on paper while APIs/CDNs do not check it |

Additionally, **encryption** protects data via cryptographic mechanisms; **retention/lifecycle** governs storage duration and end-of-life handling. They may use labels as conditions, but are not synonymous with labels.

For example, an object has:

```text
Object ID: obj-417
Label: CONFIDENTIAL
Category: personal_data, assessment_result
Owner: learning-operations
ACL: readers = assigned-instructors
Policy: external_public_link = denied
Retention: assessment-record-policy
```

If a direct download URL bypasses the application's authorization step, application-level labels and ACLs do not guarantee the object is protected. Enforcement points must cover **all usable access paths**, including object APIs, web frontends, sharing links, CDN/previews, and exports.

### 3.1. Object labels differ from container labels

A container (bucket, folder, table, workspace) can apply a **default label** to new objects. Yet a default label does not prove every object inside has the same sensitivity.

- Newly uploaded uninspected objects can receive a temporary `UNVERIFIED` label with restricted permissions.
- Objects containing verification documents need a higher label than the folder default.
- Objects approved for public release may carry a label fitting the final published artifact, while unpublished source drafts remain restricted.
- When moving objects between containers, **never auto-downgrade** just because the destination has a lower default.

### 3.2. Field labels differ from object labels

A `learners` table has columns `email`, `course_id`, and `progress`. With column-level controls, each field can carry its own category. If the table is exported to a CSV containing all columns, the CSV is a new object requiring assessment by **actual exported content**, not merely the label of `course_id`.

An aggregation producing `course_id, month, completed_count` may reduce personal data in the output, yet small-group inference risks and related permissions must still be checked before changing protection levels.

## 4. Designing an object-level label taxonomy

An organization may select four illustrative tiers:

| Level | Suggested meaning | Object example | Typical control actions |
| --- | --- | --- | --- |
| `PUBLIC` | Approved for public release | Published, metadata-scrubbed syllabus | Publish via official channel; keep edit rights restricted |
| `INTERNAL` | Defined internal usage scope | Draft training schedule, operational procedures | Avoid public links; grant permissions to needed groups |
| `CONFIDENTIAL` | Personal or business info requiring limits | Learner rosters, grade sheets, support tickets | Specific recipients, purpose checks, restrict exports |
| `RESTRICTED` | High risk if exposed or tampered with; special controls | Verification IDs, auth secrets, sensitive investigation evidence | Approved stores and flows, tight permissions, copy controls |

The level names and measures above **are not universal legal standards**. The organization must approve the taxonomy along with definitions, declassification authority, and corresponding technical requirements.

A single-dimensional label is sometimes insufficient. Additional tags can be attached:

- **Data category:** `personal_data`, `student_assessment`, `credential_material`, `payment_record`.
- **Purpose:** `course_delivery`, `certificate_verification`, `support_investigation`.
- **Sharing context:** `external_transfer_review_required`, `contract_limited`.
- **Lifecycle state:** `retention_hold`, `expires_on_event`, `deletion_pending`.
- **Security impact:** `integrity_critical` for grades/certificates or policies.

**Do not abuse tags as substitutes for legal assessment.** The tag `personal_data` does not itself answer which legal basis supports processing, and `retention_hold` does not itself create a retention obligation without evidence and approval.

### 4.1. Rule for choosing a label with multiple data types

An initial rule can apply: **protection must not be lower than required for the most sensitive component in the object**, when components cannot be separately authorized or distributed. However, final classification still depends on context, linkability, and organizational rules.

For example, a file containing only learner IDs and scores can still be personal data if IDs can link back to individuals; replacing names with pseudonymous IDs does not automatically make the file `PUBLIC`.

### 4.2. When two labels or rules conflict

An object inherits `INTERNAL` from a folder, yet a scanner detects identity verification data; or an owner marks `PUBLIC` while retention policy confirms personal info is present. Do not automatically choose the lowest level.

The workflow should:

1. Mark `CONFLICT` or `NEEDS_REVIEW`.
2. Maintain conservative controls under an interim policy.
3. Record the source and evidence of each assessment.
4. Assign the owner/classification unit to review content and purpose.
5. Approve the final label and verify effectiveness of sharing permissions.

## 5. Label schema and evidence sources

A label is a governed attribute with a lifecycle: **who assigned it, from where, is it verified, and to which version does it apply?**

### 5.1. Illustrative record template

```yaml
object:
  object_id: OBJ-2026-0417
  version_id: ver-3
  storage_ref: learning-submissions/2026/course-07/submission.pdf
  owner: learning-operations
  purpose_id: review_learner_submission
  classification:
    level: CONFIDENTIAL
    categories: [personal_data, learner_assessment]
    integrity_impact: HIGH
    status: OWNER_VERIFIED
    assigned_by: authorized_data_steward
    assigned_at: "2026-11-30"
    taxonomy_version: classification-policy-v2
    evidence_ref: review-case-417
  sharing:
    external_public_link: false
    permitted_roles: [assigned_instructor, authorized_learning_admin]
  retention:
    policy_ref: assessment-record-lifecycle
    trigger: assessment_finalized
  lineage:
    source_ref: learner-upload-417
    transformation: validated_ingest
  review_triggers:
    - content_updated
    - recipient_changed
    - owner_changed
    - policy_updated
    - retention_due
```

This is an **educational** schema, not a format specific to a cloud service. Values `HIGH`, `CONFIDENTIAL`, and policy names must map to the organization's taxonomy. `evidence_ref` points to access-controlled evidence rather than embedding full pages of personal info into the catalog.

### 5.2. Commonly needed fields

| Attribute | Reason |
| --- | --- |
| `object_id` and `version_id` | Bind label to exact object and version |
| `classification_level` | Overall handling tier |
| `data_categories` | Information types and obligations |
| `owner`/`steward` | Who is accountable for meaning and permissions |
| `purpose_id` | Why the object exists and is used |
| `source`/`lineage_ref` | Where data came from and what it derives from |
| `label_status` | Unknown, scanner-suggested, owner-confirmed, pending review |
| `policy_version` | Under which taxonomy the label was assessed |
| `assigned_at`/`reviewed_at` | Time and freshness of decision |
| `retention_policy_ref` | Lifecycle and deletion conditions |
| `sharing_scope` | Recipient scope or boundaries |
| `integrity_impact` if needed | Impact if the object is tampered with |

**Minimization for metadata itself:** store only governance-needed info; never copy raw content, tokens, OTPs, ID images, or secrets into labels or tags. Metadata may be returned to principals differing from those permitted to read content; never assume metadata is a secret channel.

### 5.3. Label confidence is not a final decision

Automated scanning can detect emails, ID numbers, or sensitive phrases in content, yet:

- **False positives:** synthetic text or matching patterns get labeled too high.
- **False negatives:** scanned images, handwriting, audio, encrypted archives, or unusual formats get missed.
- **Context errors:** does an ID belong to test data or a real person's record; is content already published or a restricted draft?

Scanner label proposals should carry status and confidence, while high-risk or externally shared objects require owner review per policy. Do not treat `scanner_found_no_PII` as sufficient proof for public release.

## 6. Where are labels stored?

Multiple storage and synchronization models exist; choose based on platform capabilities and consistency needs.

### 6.1. Labels in object metadata/tags

Object storage commonly supports metadata attributes or tags attached to objects. They help filter lifecycles, inventory, or serve as a policy condition if supported by the platform.

Risks to evaluate:

- Who has permission to **edit tags/metadata**? Updating labels may require separate permissions from editing content.
- Are tags preserved during **copy, replicate, restore, rewrite, or new version creation**? Depends on platform and operation.
- Do access policies actually evaluate tags at decision time, or merely display them in the console?
- Could metadata leak via APIs/listings/logs or exports to auxiliary services?
- Are there limits on tag count, length, naming, or propagation delay after updates?

Do not assume every cloud product shares identical object-tag access control capabilities. When using a specific vendor, verify official documentation, API limits, and actually supported policy mechanisms.

### 6.2. Labels in a separate catalog/metadata service

A catalog managing `object_id → classification` bridges multiple stores and policies, recording approval history, owners, purposes, and lineage. However, it introduces **state drift** risks:

- An object uploads successfully while the catalog lacks a label.
- A file is copied or versioned while the label still points to the old version.
- The policy engine fails to reach the catalog or uses a stale label cache.
- An object is deleted while the catalog keeps the reference; conversely, catalog entries are deleted while objects persist.

When authorization depends on labels, design **rules for missing/stale labels**. For sensitive assets, never default to broad access just because the catalog is failing.

### 6.3. Labels inside document content or formats

Some documents carry visible labels, watermarks, or embedded properties. This helps when files are downloaded or moved, yet:

- Watermarks can be edited or removed.
- Embedded labels may not be read and enforced by every app.
- Format conversions can strip labels.
- A visually seen label is not proof of sufficient authorization.

Combine machine-readable labels with **enforced policies at repositories/sharing gateways**, rather than relying solely on "Confidential" text on the cover page.

### 6.4. Combining label sources

A common design uses an **authoritative catalog** alongside object tags/metadata to support enforcement or search. When implementing, define:

- Which source is the **source of truth** for labels?
- Who can update, what are the approval workflow and versioning?
- When two sources conflict, which permissions apply?
- Are there reconciliation, periodic audits, and stale-cache handling?
- How to guarantee labels correspond to the exact content version?

Do not place a client-submitted boolean `isPublic` on an API and treat it as an approved classification decision.

## 7. When are labels assigned and updated?

### 7.1. During ingestion or object creation

For user-uploaded data:

1. **Verify uploader identity and upload purpose**; enforce allowed file types.
2. Create the object in a **non-public intake zone**.
3. Attach source metadata, owner, purpose, and `UNVERIFIED` state.
4. Inspect the file per policy: format, size limits, sensitive content, and technical threats with appropriate tools.
5. Determine labels from category, source, content, and review where needed.
6. Only move the object to serving areas or issue links after **policy allows**.
7. Record events and inspection evidence sufficient for traceability, avoiding unnecessary content in logs.

Avoid **a gap between upload and labeling**: if a newly uploaded file becomes public while scanning is still running, labeling afterward may be too late.

### 7.2. Label lifecycle diagram

```mermaid
flowchart TD
    A["New object / ingested file"] --> B["Quarantine: UNVERIFIED"]
    B --> C["Scan content and read authoritative metadata"]
    C --> D{"Sufficient basis to classify?"}
    D -->|"Not yet"| R["NEEDS_REVIEW; restrict permissions"]
    D -->|"Yes"| E["Assign level, categories, purpose, owner"]
    R --> E
    E --> F["Policy check and publish within appropriate scope"]
    F --> G["Monitor content, ACLs, copies, retention"]
    G --> H{"Changes affecting label?"}
    H -->|"Yes"| C
    H -->|"No"| I{"Purpose/retention ended?"}
    I -->|"Not yet"| G
    I -->|"Yes"| J["Delete, restrict, or handle exception per process"]
```

This diagram illustrates a pipeline; real systems may use asynchronous scans, batch jobs, or reviewers. What matters is that **permissions and sharing remain restricted until label status is verified**.

### 7.3. When object content changes

If `scores.xlsx` is edited to add an identity sheet, the old label may no longer suffice. Content/version changes must be detected and re-evaluated. Do not merely update `modified_at` and retain the old label indefinitely when content or purpose changed.

In versioned systems, each version can hold different content and labels. A sanitized current version does not mean older versions containing sensitive data have vanished.

### 7.4. When recipients or purposes change

If a file meant only for instructors is now sent to an auditor, evaluate the **new purpose and data contract**. A `CONFIDENTIAL` label does not forbid all purposeful processing; check recipients, required fields/pages, agreements, and risks.

If the recipient only needs statistics, generating an aggregated derived object can reduce transmitted data and evaluate a new label for **the derived object**, without downgrading the original.

## 8. Label propagation across copies, transformations, and lineage

### 8.1. Do not lose labels along data paths

An object may be:

- Copied to another bucket or folder.
- Synced to an analytics store, search index, or CDN.
- Converted between formats: PDF → images, CSV → Excel.
- Packaged into ZIP or turned into previews/thumbnails/OCR.
- Column-filtered, masked, pseudonymized, or aggregated.
- Exported to third parties or downloaded by staff.

Each operation can create a **new object** with different owner, permissions, retention, and identifiability. Data lineage should record `derived_from` or `copied_from`, the transformation, and source version.

### 8.2. Propagation rule matrix

| Action | Initial rule | What must be verified |
| --- | --- | --- |
| Byte-for-byte copy | Keep matching protection obligations/label | Target permissions and retention; whether metadata/tags persist |
| Move without content change | Do not auto-downgrade to target folder | Boundaries, inherited rights, old URLs/links |
| Merge multiple sources | Assess most sensitive component and join risks | Whether new identifying/inferential info emerges |
| Split file | Determine distinct labels for each split part | Whether child objects still hold hidden sensitive data |
| Masking/redaction | Keep source label, re-evaluate derived copy | Whether content was truly removed or only visually masked |
| Tokenization/pseudonymization | Do not auto-default to public | Linkability to mapping vaults/other sources |
| Aggregation | Assess by groups, granularity, inference | Small groups, repeated queries, and metadata |
| Backup/restore | Preserve obligations/metadata per workflow | Label status, permissions, deletions, and holds post-snapshot |

A "take highest source label" rule is a **useful conservative default before evaluating transformations**, yet not the final answer for all aggregated data. Label reduction must rest on actual transformation outcomes and proper approval.

### 8.3. Diagram of two data product flows

```mermaid
flowchart LR
    RAW[("Learner records<br/>CONFIDENTIAL")]
    DOC["Export individual learner files"]
    MIN["Aggregate, strip identifiers"]
    FILE[("Review bundle<br/>protect per purpose")]
    AGG[("Course counts<br/>separately assessed label")]
    BI["Authorized dashboard"]
    RAW -->|"personal records"| DOC
    DOC -->|"only required docs"| FILE
    RAW -->|"process in trusted boundary"| MIN
    MIN -->|"course_id, month, count"| AGG
    AGG --> BI
```

**Two independent questions:** does the output still contain identifying/sensitive info? And what is the consequence if the output is **tampered with**? An aggregate table may have lower confidentiality than sources yet high integrity impact if used to allocate budgets or publish achievements.

### 8.4. Risks of uncatalogued copies

A `COPY object` job may create an untagged copy, or staff may download files to unmanaged devices. The original object's label **does not control an already-completed copy** if the destination does not read/enforce labels. Therefore, combine:

- Restricting who can export/transfer.
- Controlling download links, target zones, and permissions.
- Logging lineage/copy events where feasible.
- Managing backups, exports, tests, and recipient systems.
- Procedures when labels are stripped during transfer.

## 9. Enforcing permissions based on object labels

### 9.1. ABAC and attribute-based policies

**Attribute-Based Access Control (ABAC)** can use:

- **Subject attributes:** role, unit, tenant, task group, authentication status.
- **Object attributes:** label, category, owner, tenant, purpose, status.
- **Action attributes:** read, edit, export, share, delete, relabel.
- **Context attributes:** network boundary, device, auth method, timestamp, recipient type.

Conceptual rule:

```text
ALLOW READ if
  subject.authenticated
  AND subject.assignedCourse contains object.courseId
  AND object.classification <= subject.approvedClearance
  AND purposePermits(subject.requestPurpose, object.purpose)
  AND object.status == VERIFIED
  AND contextMeetsRequirements(subject, object, action)
otherwise DENY or REQUIRE_REVIEW
```

The `<=` comparison only illustrates level ordering if the organization defines an appropriate ordering; it is insufficient for special-requirement tags or compartments. **High clearance does not mean valid purpose or right to read every learner.**

### 9.2. Controls across every access path

A sound model considers:

| Access path | What must be enforced |
| --- | --- |
| API reading object | Authenticate, authorize by owner/tenant, label, and purpose |
| Direct file download | Do not issue wide access URLs pre-check; limit scope and expiry |
| List/search | Do not expose unauthorized filenames, paths, or snippets |
| Preview/thumbnail | Apply permissions equivalent to source; check caches |
| Copy/export | Review recipient, destination, needed fields, label, and retention |
| Update/replace | Verify write rights and reclassify on content change |
| Delete/change retention | Appropriate permissions, obligations, and holds |
| Relabel | Separate approvals for escalation/downgrade, audit, and conditions |

**Labels do not replace per-resource authorization.** An instructor allowed to view `CONFIDENTIAL` files for assigned classes is not automatically allowed to view files with the same label from other classes.

### 9.3. Sharing links and presigned URLs

A link or presigned URL can carry access rights for a defined window. Passing checks at **link creation** does not guarantee subsequent uses re-check label/ACL status; depending on the platform, links may work until expiration or explicit revocation via supported mechanisms.

For sensitive data, weigh:

- Are recipients appropriately identified or constrained?
- Are link lifetimes short enough, scoped to specific objects/actions?
- Is there risk of URLs leaking via URL logs, referrers, emails, or support tools?
- If the label escalates or rights are revoked, will old links still work?
- Can downloaded copies be further copied outside control?

Do not issue long-lived public links to `RESTRICTED` objects merely because filenames look hard to guess.

## 10. Label integrity: protecting the classification record itself

If labels govern permissions and sharing, **unauthorized relabeling** can be an attack on the data protection system.

### 10.1. Common risks

- Uploaders self-submit `classification=PUBLIC` and the app trusts it immediately.
- Processing workers miss a label and the system allows download by default.
- A copy gets tagged lower than its source.
- Catalog label changes while policy cache keeps the old value.
- Users can edit object tags without permission to alter data policies.
- A file's content is modified post-scan while keeping the prior version's scan result.
- Downgrade workflows bypass owners and audits.

**Policy-control data also requires high integrity.** Every assign/edit/downgrade operation must be controlled by identity, accountability, and state.

### 10.2. Separating permissions

| Action | Example assigned role |
| --- | --- |
| Create object | Users/apps within upload scope |
| Initial labeling | Ingestion service per rules or steward |
| Suggest label | Scanner within managed boundary |
| Verify label | Authorized data owner/steward |
| Escalate protection | Can be automatic with risk evidence, per policy |
| Downgrade protection | Proper approval workflow and verification |
| External sharing | Separate decision by label, purpose, and recipient |
| Delete or place hold | Authorized owner/system, constrained by obligations |

Exact separation of duties depends on organization size, yet letting users **self-assign low labels and self-export externally** is a dangerous shortcut.

### 10.3. Labels and content must bind to the same version

To avoid race conditions:

1. Write new objects into an unserved area or `PENDING` state.
2. Obtain system-managed identifier/version or content digest.
3. Scan and assess **that exact version**.
4. Record the label referencing that version, with source and timestamp.
5. Before release, verify the current version still matches the scanned version.
6. When content changes, re-flag and evaluate re-scanning.

A content hash helps detect changes when stored and compared against a trusted source, yet **does not prove initial content is accurate or approved for sharing**.

## 11. Object storage: technical patterns and illustrative policies

Object storage systems commonly feature buckets/containers, object keys, versions/ETags, metadata/tags, encryption settings, and lifecycle rules. Exact semantics vary across providers.

### 11.1. Ingestion architecture pattern

```mermaid
flowchart LR
    USER["Document submitter"] --> API["Upload API / auth"]
    API --> Q[("Quarantine storage")]
    Q --> SCAN["Scan content & check data category"]
    SCAN --> CAT[("Label catalog")]
    CAT --> OWNER["Owner review if needed"]
    OWNER --> GATE["Policy decision / publish gate"]
    SCAN --> GATE
    GATE -->|"Only after approval"| STORE[("Managed object store")]
    STORE --> READ["Download/preview gateway"]
    READ --> USER2["Authorized recipient"]
    GATE --> AUDIT[("Audit without sensitive payload")]
```

Quarantine should not be a public bucket; the scanner is a least-privilege workload handling only scoped files. Documents may require malware scanning **alongside** sensitivity classification; the two goals are distinct.

### 11.2. Pseudocode for labeling and publishing

```text
function ingestObject(upload, actor, declaredPurpose):
    assertAuthorizedToUpload(actor, declaredPurpose)
    candidate = quarantine.put(
        bytes=upload.stream,
        immutableReference=true,
        initialState="UNVERIFIED"
    )
    result = scanner.classify(candidate.versionId)
    label = buildLabel(
        source=candidate,
        purpose=declaredPurpose,
        categories=result.categories,
        confidence=result.confidence,
        verified=false
    )
    catalog.save(label)

    if needsOwnerReview(label) or result.inconclusive:
        return PENDING_REVIEW

    approved = policyApproveLabelAndPublish(actor, label)
    if not approved:
        return DENIED

    if candidate.currentVersionId != label.versionId:
        return RECLASSIFICATION_REQUIRED

    publishWithConstraints(candidate, label)
    auditWithoutSensitivePayload(candidate.id, label.id, "PUBLISHED")
    return PUBLISHED
```

This is **principle-illustrating pseudocode**, not handling full distributed transactions, network failures, retries, malware scanning, async callbacks, or vendor-specific versioning. Implementations need race protection, idempotency, and object/catalog reconciliation.

### 11.3. Example Java interface for authorization decisions

```java
import java.util.Set;

enum Classification {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
}

enum DataAction {
    READ, WRITE, EXPORT, SHARE, DELETE, RELABEL
}

record DataObjectLabel(
        String objectId,
        String versionId,
        Classification classification,
        Set<String> categories,
        String purposeId,
        String ownerId,
        boolean verified
) {}

record AccessContext(
        String actorId,
        String tenantId,
        String requestedPurpose,
        String recipientId
) {}

interface ObjectPolicy {
    boolean allows(
            DataObjectLabel label,
            DataAction action,
            AccessContext context
    );
}
```

The interface intentionally omits an `allows` implementation because authorization cannot be deduced from the level enum alone. Real enforcement must check identity/tenant, operation rights, recipients, purpose, restriction tags, decision validity, and revocation; missing critical data must be handled safely per policy.

### 11.4. Storing labels in a database

When the catalog is the authoritative source, a table can store history:

```sql
CREATE TABLE object_labels (
    object_id VARCHAR(200) NOT NULL,
    version_id VARCHAR(200) NOT NULL,
    policy_version VARCHAR(80) NOT NULL,
    classification VARCHAR(30) NOT NULL,
    purpose_id VARCHAR(120) NOT NULL,
    label_state VARCHAR(30) NOT NULL,
    reviewed_by VARCHAR(120),
    reviewed_at TIMESTAMP,
    PRIMARY KEY (object_id, version_id)
);
```

This is a minimal schema illustrating version relationships. Add owner, categories, audit/versioning, value constraints, row permissions, hold/deletion states, and other metadata as needed; `reviewed_by` must be authenticated from trusted context, not taken directly from uploader requests.

Do not use the label table as a content dump of files. The catalog itself requires confidentiality and integrity protection with its own retention rules.

## 12. Minimization before and after labeling

### 12.1. Labels do not justify collecting excessive data

Suppose analytics only needs completion counts per course. Slapping `RESTRICTED` onto a file holding emails, birthdates, scores, IPs, and full learner answers **does not explain why that file needs to exist**.

Ask from the start:

- Is exporting the whole table needed, or can counts be computed at the source?
- Does the recipient need aggregate metrics or individual profiles?
- Do emails and identifiers need to be kept long after the report completes?
- Can a verification status replace ID document images?
- Are temporary files deleted once a task completes?

Labels protect still-needed data; **minimization reduces unnecessary data creation, transfer, and storage**.

### 12.2. Creating purpose-specific objects

| Purpose | Created object | Data to exclude |
| --- | --- | --- |
| Publishing syllabus | Approved PDF, public content only | Internal comments, learner info |
| Instructor grading | Submission file and role-appropriate rubric | Out-of-scope identity/activity profiles |
| Course dashboard | Counts by course/term | Emails, phone numbers, submission content |
| Certificate verification | Assessed minimal dossier per request | Full learning history or unrelated metadata |
| Upload error support | Request ID, error code, processing status | File contents and unnecessary secrets in logs |

**Separating objects by purpose** allows attaching distinct labels and retention without granting wide rights to a mixed data bundle.

### 12.3. Masking/redaction and export labels

A PDF holding contact info might have a viewing copy leaving only the last few digits. Yet if original text remains in the text layer, the export is not truly redacted. Verify the final file for:

1. Displayed content.
2. Selectable/searchable/copyable text.
3. Comments, change history, attachments, form fields, and metadata.
4. Previews and post-release search indexes.
5. Linkability with other data to re-identify.

Only after verifying transformation results should the **new object's** label be re-evaluated; the original object retains its protection obligations.

## 13. Retention and deletion at the object level

### 13.1. Labels and retention periods are two distinct attributes

Two `CONFIDENTIAL` files can have different retention: a temporary reconciliation export versus academic records retained under specific obligations. One cannot infer "all CONFIDENTIAL kept 3 years" from the label unless policy evaluated purposes and obligations.

A lifecycle record needs:

- `retention_policy_ref` and accountable party.
- **Start trigger for countdown:** file creation, course completion, order closure, contract termination...
- **Expiration** conditions, deletion/anonymization events, or archiving.
- Authorized exceptions and review milestones such as holds.
- Related copies/versions/previews/backups.

### 13.2. Object versioning and delete markers

When platforms use versioning, "deleting the current file" may only hide it from listings or add a delete marker; prior versions remain per configuration. Trash bins, snapshots, and backups can also keep old data.

For valid deletion requests, verify **how the platform truly deletes every version**, object lock/hold conditions, retention, and executor permissions. Do not claim data vanished from all copies if only the current object state changed.

### 13.3. Holds and exception decisions

An object may be retained for a specific case or substantiated obligation. Attaching a `legal_hold` tag does not itself prove a basis; records need rationale, record scope, authorized decision-maker, review timestamp, and release conditions.

Do not set `never_delete=true` on every file "just in case." When a hold expires, evaluate remaining retention and process related versions/copies.

### 13.4. Object deletion is not only removing bytes in primary storage

```mermaid
flowchart TD
    REQ["Retention expired / valid deletion request"]
    CHECK["Verify basis, object_id, version"]
    LINEAGE["Trace copies and derived destinations"]
    PRIMARY["Original object and versions"]
    DERIVED["Previews, search, exports, caches"]
    REMOTE["Guests, partners, transferred copies"]
    BACKUP["Snapshots and backups"]
    VERIFY["Reconcile actual state and evidence"]
    REQ --> CHECK --> LINEAGE
    LINEAGE --> PRIMARY --> VERIFY
    LINEAGE --> DERIVED --> VERIFY
    LINEAGE --> REMOTE --> VERIFY
    LINEAGE --> BACKUP --> VERIFY
```

For downloaded or externally sent copies, handling depends on agreements, obligations, and actual control. For backups unable to delete individual records, rely on expiration mechanisms and re-applying deletion/revocation requests on restore. **Status reporting must be honest**—never treat closing a ticket as proof all copies are gone.

## 14. Logs, indexes, backups, and test environments

### 14.1. Copies holding content or data traces

| Location | Data that may be retained | Questions to check |
| --- | --- | --- |
| Application logs | Object ID, path, requester, sometimes URLs/tokens or content | Are excess secrets/payloads logged? |
| Audit | Who changed labels, edited permissions, exported, and deleted objects | Protected against unauthorized modification/deletion? |
| Search index | OCR, snippets, filenames, embedded text | When label/ACL changes, do search permissions update? |
| Preview/thumbnail | First-page image or truncated content | Does it leak images/PII even after source restrictions? |
| Cache/CDN | Previously served content | Can it be invalidated when permissions/labels change? |
| Version history | Content of prior versions | Who can view/restore, and how long kept? |
| Backup/replica | Objects and metadata per snapshot | How are labels, holds, revocations, and deletions handled post-restore? |
| Test/dev | Production copies or sample documents | Can synthetic data replace them? |
| Third-party scan/OCR | Content sent for classification | What does the vendor retain and reuse? |

### 14.2. Structured logs without raw data

Do not log full object metadata if it contains presigned URLs, credentials, personal data, or sensitive paths. An audit event can look like:

```json
{
  "eventType": "object_label_changed",
  "objectId": "OBJ-2026-0417",
  "versionId": "ver-3",
  "previousLevel": "CONFIDENTIAL",
  "newLevel": "RESTRICTED",
  "actorRef": "authorized-steward-ref",
  "decisionRef": "review-case-417",
  "outcome": "approved",
  "requestId": "req-987"
}
```

The example omits timestamps to avoid implying a fixed format; real systems need controlled timestamps, event sources, and sufficient audit details for investigation. References may still need protection when linkable to users. Logs require separate retention and proper access control.

### 14.3. When restoring from old backups

A backup created before an object had permissions tightened, links revoked, labels changed, or was deleted may hold stale state. After restore, reconcile:

1. Object ID and version against the authoritative catalog.
2. Label escalations/downgrades, owner changes, and permission updates.
3. Expiration events, deletion/hold requests, and updated policies.
4. Revoked sharing links or tokens.
5. Whether search indexes/previews need rebuilding and re-authorizing.

Do not expose un-reconciled restored objects to broad serving zones. Having a valid checksum only proves content integrity against a trusted snapshot, **not that the copy matches current security status**.

### 14.4. Classification in testing

If test files are derived from real data, source labels and obligations do not vanish inside a `test` folder. Prefer synthetic mock data for classification and permission-flow tests.

If real samples are needed to test special features, require documented purpose, scope, approval/conditions, data reduction, secure environments, and retention limits. Avoid copying an entire production bucket to developer laptops just to test object labeling.

## 15. End-to-end scenario: learning platform document bucket

### 15.1. Context

A platform stores these objects:

| Object | Source and purpose | Data context |
| --- | --- | --- |
| `courses/C07/overview.pdf` | Published syllabus | Can be public after review |
| `courses/C07/draft-exam.docx` | Unpublished exam | Requires integrity/confidentiality protection |
| `submissions/C07/L101/answer.pdf` | Individual learner submission | Contains personal info and assignment content |
| `grades/C07/scores.xlsx` | Internal gradebook | Personal assessment data, possibly hidden sheets |
| `certificates/L101/verification.zip` | Certificate verification docs | May contain sensitive identity data |
| `exports/monthly-report.csv` | Completion report | May only need aggregate metrics |
| `debug/failed-upload.zip` | Error investigation bundle | Risks containing payloads or tokens |

The app wants download URLs for instructors to grade; marketing wants to distribute syllabi publicly; auditors need aggregate results; SREs need to debug upload errors. Different purposes **must not share a blanket "bucket read permission" policy**.

### 15.2. Proposed label assessment

| Object | Reference label | Reasonable recipients | What needs verification |
| --- | --- | --- | --- |
| `overview.pdf` | `PUBLIC` after approval | Course readers | No remaining internal comments/metadata, exact version |
| `draft-exam.docx` | `INTERNAL` or higher | Exam authoring team | No public links, restricted edits |
| `answer.pdf` | `CONFIDENTIAL`, `personal_data` | Submitting learner and assigned instructors | Scope by learner/course, version, and retention |
| `scores.xlsx` | `CONFIDENTIAL`, `assessment_result`, `integrity_critical` | Class leads | Hidden sheets, excess exports, grade-edit audit |
| `verification.zip` | `RESTRICTED` once confirmed to hold matching data | Authorized verification team | Archive contents, retention, scans, partners |
| `monthly-report.csv` | Assessed separately after aggregation | Authorized analysts | Small groups, inference risk, metric accuracy |
| `failed-upload.zip` | `NEEDS_REVIEW` until verified | SREs per ticket | Secrets/tokens in logs, short expiration |

These labels are **provisional targets for assessment practice**, not substitutes for inspecting real files. `overview.pdf` does not become PUBLIC just because its path contains `courses`. `monthly-report.csv` is not automatically anonymous because it has a `count` column.

### 15.3. Designing access rules

**Submissions:** a learner sees only their own submission; assigned instructors see submissions for their assigned class. Sharing the `CONFIDENTIAL` label does not allow instructors to view all courses.

**Gradebooks:** the backend checks role, course assignment, and operation type. Permission to view grades does not automatically include editing grades or bulk exporting.

**Verification docs:** do not issue public URLs; view within authenticated workflows limiting data to needed items. Partners receiving docs require explicit purpose and conditions.

**Public syllabi:** published objects are generated from approved versions with sensitive metadata stripped. Only the publishing team can update published versions.

**Debug:** produce bundles containing minimal technical data, protect them as objects risking sensitive content, and delete them per investigation deadlines.

### 15.4. Incident A: new object becomes public before scanner finishes

A learner uploads `answer.pdf`. The default workflow immediately copies the file into a serving folder and returns a broadly accessible download URL; the scanner marks it `CONFIDENTIAL` minutes later.

**Problem:** sharing happened **before classification**. Corrective actions should include:

1. Block public serving before labeling checks.
2. Route newly uploaded objects into narrow-access quarantine.
3. Bind labels to the exact scanned version.
4. Open appropriate access only after policy engine approval.
5. Audit existing objects and issued links; remediate impacts based on facts.

Do not declare "safe now" just because the file currently carries `CONFIDENTIAL`: inspect permissions and sharing history.

### 15.5. Incident B: export created without a label

A job generates `monthly-report.csv` from progress data. The new file lacks classification metadata; the analytics environment defaults to treating unlabeled objects as globally readable.

**Problem:** copy/transform flow lacks labeling and uses an unsafe default policy.

Solution:

- Block release when labels or review evidence are missing per policy.
- Record `derived_from`, reporting purpose, input datasets, and aggregation logic.
- Verify the file contains only needed fields and groups pose no inference risk exceeding thresholds.
- Attach owner/policy-confirmed labels to the derived version.
- Inspect downstream previews, indexes, URLs, and created copies.

### 15.6. Incident C: editing label to export verification files

A staff member has permission to edit object tags yet is barred from sharing `RESTRICTED` documents. They change `classification=INTERNAL` and generate an external link.

Measures:

- Separate `RECLASSIFY` and `SHARE` permissions from content editing.
- Use trusted label sources, control roles, and require downgrade approvals.
- Audit label modifications and alert on anomalies.
- At sharing points, validate active labels, owners, and purposes rather than trusting a tag editable by any actor.
- Revoke rights/links, investigate access scope, and handle copies per incident procedures if it occurred.

### 15.7. Incident D: restore resurrects deleted file

A learner completed a valid deletion request; submission versions were processed in primary storage. An old backup is restored during storage repair, causing the old object and label to reappear in the serving bucket.

Reconcile post-snapshot deletion/retention lists, update catalog and permissions, invalidate old sharing links, and verify the object is not served out of scope. **An accurate label inside a backup does not mean restoring it meets current obligations.**

## 16. Metrics, testing, and operational quality

### 16.1. Suggested metrics

| Metric | Used to evaluate |
| --- | --- |
| Percentage of objects with verified owner, purpose, and label | Governance coverage |
| Percentage of objects whose label matches content version | Preventing stale scans/labels |
| Count of `UNVERIFIED` objects with public paths | Detecting publishing gaps |
| Count of unapproved downgrades | Detecting label abuse |
| Count of `CONFIDENTIAL/RESTRICTED` objects with out-of-scope links | Policy enforcement impact |
| Count of derived objects missing tags/lineage | Propagation gaps |
| Percentage of objects with retention policies and deletion triggers | Lifecycle control capability |
| Count of copies in test/preview/index lacking matching protection | Downstream blind spots |
| Review turnaround time for `NEEDS_REVIEW` status | Exception handling capacity |
| Restore test pass rate reconciling labels/permissions/deletions | Ability to recover cleanly |
| Count of confirmed scanner false positives/negatives | Data detection quality |

A single metric like "99% of objects tagged" does not prove safety. Tags may be wrong, stale, or unenforced. Measure **effective access** and evidence quality.

### 16.2. Test matrix

| Scenario | Expected outcome |
| --- | --- |
| Upload object missing label | Not auto-published |
| Scanner cannot read archive | `NEEDS_REVIEW`, conservative permissions |
| File changes post-scan | Label requires re-evaluation or exact version binding |
| Copy object to another bucket | Obligations/labels and access policies applied appropriately |
| Copy drops tags | Detected, does not default to lower protection |
| Client submits `classification=PUBLIC` | Untrusted without proper authority |
| Reader lacks course/tenant permission | Denied despite high clearance |
| User with read access requests share/export | Separate check for action and recipient |
| Download URL created before label escalation | Revocation/expiration mechanisms tested |
| Preview/search of sensitive object | No unauthorized content/snippet leakage |
| Downgrade after masking | Redaction evidence, review, and policy exist |
| Retention due yet valid hold exists | Handled via scoped, reviewed exception |
| Delete current version | Check old versions, trash, backups, indexes |
| Restore old snapshot | Re-apply current label/permission/deletion state |
| Test copy of production | Proper review exists or replaced with synthetic data |

Tests should use **synthetic objects and authorized test accounts**. Real sensitive data does not need to be exported to prove policies work properly.

### 16.3. Handling incorrect labels

When an object is discovered labeled too low or shared out of scope:

1. **Contain:** restrict further permissions/links commensurate with risk; preserve necessary evidence.
2. **Identify:** identify exact object/version, actual data, and who had potential access.
3. **Trace:** inspect logs, copies, indexes, exports, CDNs, and downstream lineage.
4. **Correct:** apply proper label via authorized role, fix policy/ACL, handle copies and retention.
5. **Verify:** check effective access, old links, versions, and alerts.
6. **Improve:** fix root causes such as tag-dropping pipelines or policies allowing unclassified objects.

**Potential accessibility** does not prove someone downloaded data; conversely, **absence of logs** does not prove no access happened. Impact reports must separate verified facts from unknowns.

## 17. Practice exercise

An organization deploys object storage for a learning system and certificate issuance workflow. There are four object groups:

- Public syllabi.
- Assignments and grade sheets containing learner data.
- Personal verification documents.
- Temporary export files for reporting and support.

Each group may generate previews, versions, backup copies, and items transferred to partners. The dev team proposes putting `classification` in object tags without a catalog or approval step, issuing URLs immediately after upload.

**Practical tasks:**

1. Define a four-tier taxonomy and tags `personal_data`, `assessment`, `verification`, `integrity_critical` fitting the context.
2. Specify minimal metadata fields an object needs: ID, version, owner, purpose, label, status, source, and retention.
3. Diagram the flow upload → quarantine → scan → owner review → label → policy → publish.
4. Explain why object tags alone are insufficient to protect files, especially with direct URLs, guests, and copies.
5. Write rules allowing instructors to view assigned-class submissions while blocking other classes.
6. Handle a scenario where a scanner misclassifies an ID document image as `PUBLIC`.
7. Design version updates preventing modified files from continuing to use old-version labels.
8. Describe propagation when producing a redacted PDF or aggregate count table from identifiable data.
9. Propose how to manage deleted objects, version history, search indexes, and backup copies.
10. Define how to test when a user has permission to edit tags but not to downgrade labels.
11. Design an alert report for sensitive objects with inappropriate external links and remediation records.
12. Explain how test data is generated without copying the entire production bucket.

**Reference comparison hints:** prioritize a workflow that never makes objects public before labels are verified. Labels must bind to the exact version and authoritative source; sharing rights must be decided by policy engines/enforcement points based on identity, data, purpose, and action. When reducing content to create exports, assess labels for **derived objects** without downgrading originals. Inspect all related copies and retention.

### Object-level labeling implementation checklist

- [ ] Defined object units, stable IDs, versions, and storage locations.
- [ ] Have taxonomy levels, category tags, and integrity criteria where needed.
- [ ] Every object has clear owner, purpose, and source/lineage.
- [ ] Distinguished label, metadata/tag, ACL, policy, encryption, and retention.
- [ ] Objects lacking valid labels are never released broadly by default.
- [ ] Mechanisms exist for unscannable content and uncertain scanner findings.
- [ ] Labels bind to content versions and re-evaluate when files change.
- [ ] Copy, move, transform, masking, and export have propagation rules.
- [ ] Downgrades/purpose changes require appropriate permissions and evidence.
- [ ] Read, write, list, search, preview, download, export, share, and delete all have enforcement points.
- [ ] Checks evaluate owner, tenant/course, purpose, recipient, and context—not clearance alone.
- [ ] Temporary links, guests, CDN/caches, and downloaded copies assessed for risk.
- [ ] Catalog, object tags, and policy caches synchronized/reconciled.
- [ ] Audits of relabeling, permission edits, and sharing suffice for investigation without logging excess payloads.
- [ ] Retention and holds tied to real basis/events; versions/trash accounted for.
- [ ] Backups/restores, search indexes, previews, logs, exports, and tests inventoried.
- [ ] Owners and processes exist to measure label quality and handle conflicts/incidents.

## 18. Key takeaways

**Object-level labeling brings classification decisions down to the exact data unit stored, accessed, and shared.** It delivers value when labels carry **clear semantics, owners, evidence sources, versions, and enforced policies**. Tags and metadata are merely representations; they do not replace authorization, recipient controls, lifecycle management, or data necessity assessments.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, follow the chain **inventory objects and sources → define purpose → classify content and labels → verify access across all paths → minimize/mask before sharing → propagate labels through copies and transforms → retention, deletion, logs, backups, and verifiable tests**. Every copy, version, and derived product must be treated as an asset requiring governance accountability, not an automatically safe byproduct of the original object.

**Directional references:** NIST SP 800-53 on access control, auditing, and information protection; NIST Privacy Framework on personal data risk governance; ABAC, data catalog, and data lineage concepts; official documentation of the used object storage or file share platform to verify tag/metadata limits, IAM, versioning, and lifecycle semantics. Examples in this lesson serve educational purposes and do not replace organizational policies and applicable obligations.
