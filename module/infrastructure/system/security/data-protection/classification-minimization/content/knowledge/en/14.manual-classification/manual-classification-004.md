# Mandatory label: requiring classification labels in manual data classification

## 1. What is a mandatory label and what problem does it solve?

In the **Manual classification** chapter, a **mandatory label** is the requirement that a data asset possess a **validly determined classification label** at specified times or prior to operations defined by organizational policy. Rather than letting users create, export, share, or transfer information with an unknown protection tier, the system places a **mandatory checkpoint**: has a label been determined, does it still fit the content and purpose, and does the person setting or approving the label have sufficient authority?

For example, before an employee shares a project document with a vendor, the document portal requires choosing a label from the approved catalog. If no classification decision exists yet, the system must not infer from the lack of a label that the file is Public. The document can be stored in a staging area with appropriate temporary protection, after which the accountable person assesses the content, chooses a label, and only then considers the sharing request.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, mandatory labels connect **asset inventory, sensitivity labeling, processing purpose assessment, sharing scope, masking, minimization, retention, deletion, and protection of logs, backups, copies, and test data**. This is a critical governance requirement, yet **labeling does not by itself create access permissions, replace processing grounds/conditions, or automatically protect every copy**.

> **Terminology scope:** "Mandatory label" in this lesson means the **requirement to have a classification label at designated checkpoints**. It does not mean every document must carry the same fixed label, or that every draft save must be strictly blocked. Label tier names, mandatory scope, and exception handling are determined by organizational policy.

### Learning objectives

After this lesson, learners can:

1. Distinguish mandatory labels, default labels, automated suggested labels, and confirmed labels.
2. Identify lifecycle points requiring label checks: creation, editing, approval, sharing, export, integration, and deletion.
3. Design UX, APIs, and policies so accountable people select labels accurately rather than checking a box for compliance theater.
4. Handle unlabeled files, invalid labels, content changes, downgrades, exceptions, and copies.
5. Connect labels to access permissions, DLP, processing purpose, minimization, logging, retention, and auditing.
6. Verify enforcement gates using test data, attack cases, and operational metrics.

## 2. Mandatory label is not synonymous with default label

Three mechanisms are frequently confused:

| Mechanism | Meaning | Risk when misused |
| --- | --- | --- |
| **Mandatory label** | At a policy-designated point, the asset must have a valid label and classification decision meeting corresponding conditions. | Users may pick carelessly without guidance and verification. |
| **Default label** | The system sets an initial label by source, workspace, asset type, or policy for temporary protection. | Default label may misrepresent content yet be mistaken as owner-approved. |
| **Suggested/automated label** | Keyword scanners, data-pattern rules, OCR, or models output a proposed label. | False negatives suggest overly low tiers for sensitive files; false positives create friction. |
| **Approved/effective label** | Label assessed per workflow and used by the system to select controls. | Metadata might fail to sync into permissions/sharing at destination systems. |

**A non-empty label value is insufficient to prove the mandatory requirement is fulfilled.** For instance, a file has label = Internal auto-filled by a script, yet the accountable party has not confirmed it and an appendix containing a secret remains unreviewed. If policy mandates owner review before external export, checking only whether the label is non-null misses the crucial requirement.

Conversely, users do not necessarily have to pick a label before saving every draft: depending on the use case, the system may use an **unclassified state + temporary protection + blocking risky actions** until a valid decision exists. This approach reduces data loss during drafting while preventing unclassified documents from leaking.

### Four questions before applying

- **Where is it mandatory?** All assets, sensitive sources only, or actions such as external sharing and export?
- **Who must classify?** File creator, data owner, authorized delegate, or review team?
- **Which labels are valid?** Approved label set, content conditions, and policies.
- **What happens if the label is missing?** Allow draft save, quarantine, restrict reads, block export, create review task, or escalate?

## 3. Boundaries of a classification label

Suppose an organization uses **Public → Internal → Confidential → Restricted** as an illustrative scale of increasing confidentiality protection requirements. This is not a universal scale or a mandatory legal definition.

| Illustrative tier | Characteristics | Example requiring evaluation by actual content |
| --- | --- | --- |
| **Public** | Content approved for broad publication at the exact version and scope. | Product guide approved for release. |
| **Internal** | Content for internal operations, not yet approved for publication. | Ordinary coordination procedures containing no more sensitive information. |
| **Confidential** | Content causing significant consequences if exposed; permissions per specific job need. | Customer data file with contacts, addresses, and transaction history. |
| **Restricted** | Content requiring especially narrow access scope due to potentially severe consequences. | Active privileged secrets or assets with especially high impact. |

Classifiers should not look solely at folder names or file formats. **An "internal guide" PDF can contain tokens**, a "statistics" table can have very small groups sufficient to infer information about individuals, and an ordinary email can have an attachment holding a contract. Choosing a label must rest on the **entire shared asset scope**, purpose, and reasonable consequences if information reaches unauthorized parties.

### Labels vs. other metadata

- **Data category:** type of data, e.g., customer contact, secret, audit data, contract document.
- **Classification label:** tier or group of protection requirements per policy.
- **Processing purpose:** valid and specific reason for using data.
- **Legal basis/processing condition:** legal grounds or conditions permitting the activity under applicable rules; must be assessed separately.
- **Authorization:** permissions of an identity or service on the asset and action.
- **Retention schedule:** duration to keep/process data per purpose and obligations, not blindly inferred from the label.

An asset labeled Confidential **does not mean** collecting additional personal data is allowed, sharing with every party under NDA is allowed, or keeping information indefinitely is allowed. A mandatory label is merely **one input condition** of data processing policy.

## 4. When must a label be required?

Checkpoints should bind to **actions and impact levels**, rather than generic prompts on every screen.

| Lifecycle point | Review requirement | Behavior when no valid label exists |
| --- | --- | --- |
| **File/record creation** | May require label immediately or grant temporary protection if draft. | Do not default to Public; may save in a restricted staging area. |
| **Finalization/internal publish** | Label matches content and owner is identified. | Block publication or route to review per workflow. |
| **Content modification** | Do added columns, appendices, attachments, or joined sources alter impact? | Flag for reassessment; maintain or increase temporary protection. |
| **Repository move/owner change** | Are labels and permissions transferred accurately to destination? | Verify compatibility; prevent copies from dropping labels and opening access. |
| **External sharing** | Label, recipients, purpose, third parties, exceptions, and approval. | Block sharing or require owner/relevant team handling. |
| **Data export/bulk download** | Field scope, records, label, export permissions, and file lifespan. | Block or restrict export until conditions are met. |
| **Dashboard/index/derived dataset creation** | Could new content increase linkability or inference? | Assess output label; restrict opening query access. |
| **Test/backup copy creation** | Do copies keep labels, permission limits, and retention? | Disallow less-protected copies without approval. |
| **End of purpose/retention** | Identify accountable party and handling for expired data. | Labels are not an excuse to keep assets forever. |

**Place checks near points capable of creating risk.** A file properly labeled at creation that later has a customer list appended must be reassessed before sharing. An export API must not rely solely on a label submitted from a browser; it must read the asset's trusted state and verify permissions on the backend.

## 5. Manual workflow: who selects, who approves, who enforces?

A mandatory label design must separate **classification decision accountability** from **tool operation permissions**.

| Role | Typical responsibilities | Boundaries |
| --- | --- | --- |
| **Data owner/business owner** | Define purpose, content, impact level, and classification decision within authority. | Cannot self-waive legal/security conditions merely by being owner. |
| **Asset creator** | Supply info and choose label per guidance; report uncertain content. | Must not self-downgrade labels to send files faster. |
| **Reviewer/approver** | Review high-label cases, downgrades, conflicts, exceptions, or external sharing when policy requires. | Approval authority limited by asset type and responsibility scope. |
| **Security/privacy/legal** | Define criteria, evaluate high-impact cases, personal data requirements, and sharing needing assessment. | Provide guidance per rules/policy; need not read every routine document. |
| **Technical custodian/engineering** | Implement states, APIs, DLP, authorization, auditing, syncing, and retention. | Must not substitute technical defaults for business decisions. |
| **Internal audit/governance** | Inspect classification quality and policy enforcement. | Authorized access to evidence; not automatically entitled to all raw content. |

Assignments may vary by organization. **Data owner is an internal governance role**, not automatically identical to a legal title. When an accountable party is unassigned or approval authority is unclear, records should show a pending state rather than populating a fake approver.

### Escalation cases

- Creator does not know whether content holds especially sensitive personal data or active secrets.
- Proposed label is lower than current label without sufficient evidence of reduced sensitivity.
- Document will be published publicly, shared cross-organization, or sent to a new party.
- File contains multiple sensitivity levels or derived dataset joins data from multiple sources.
- Disagreement exists between classifier, automated detector, and data owner.

## 6. Lifecycle of an asset with a mandatory label

A viable design must specify **label states** and **permitted actions in each state**.

~~~mermaid
stateDiagram-v2
    [*] --> DraftUnclassified
    DraftUnclassified --> Proposed: user_selects_label
    DraftUnclassified --> ReviewRequired: material_requires_review
    Proposed --> Approved: policy_permits_confirmation
    Proposed --> ReviewRequired: approval_needed_or_conflict
    ReviewRequired --> Approved: reviewer_approves
    ReviewRequired --> ReviewRequired: more_evidence_needed
    Approved --> ReclassificationPending: content_or_context_changed
    ReclassificationPending --> Approved: new_review_completed
    Approved --> Archived: lifecycle_transition
    Archived --> Disposed: retention_completed
~~~

State names are an **illustrative application model**, not a mandatory list imposed by any specific law or platform. Some assets may be auto-labeled yet still demand a manual decision at the sharing step.

| State | Meaning | Typical controls to consider |
| --- | --- | --- |
| **DraftUnclassified** | Asset not yet classified by an accountable person. | May save drafts in restricted area; block public/external sharing per policy. |
| **Proposed** | Creator or detector proposed a label. | Do not assume approved; verify authority. |
| **ReviewRequired** | Needs additional information or approver. | Keep temporary protection; grant access only to appropriate reviewers. |
| **Approved** | Label confirmed per workflow for current version and context. | Apply read/edit/export/share policies; still check authorization. |
| **ReclassificationPending** | Content, source, recipients, or purpose changed. | Do not use old decision to auto-expand permissions. |
| **Archived/Disposed** | Data archived per schedule or processed at end of lifecycle. | Comply with retention, deletion, and access permissions for remaining needed evidence. |

**Label and review status are two distinct attributes**: label = Confidential with review_status = pending can still require stricter temporary protection and block exports. When a file changes, decisions must bind to version so approved labels are not inadvertently reused on new content.

## 7. Designing UX for quality mandatory selection

An interface merely showing a "Classification *" dropdown without guidance causes users to pick the easiest label. UX must help them **understand criteria and consequences**.

### 7.1. Minimum UI elements

1. **Clear names and descriptions for each label:** language and examples tailored to the user's work.
2. **Content-guiding questions:** does the document contain personal data, secrets, unpublished info, or confidentiality terms?
3. **Usage context:** intended for internal use, partner delivery, or public release?
4. **"I'm not sure" or "Request review" option:** do not force users into picking a wrong label when lacking knowledge.
5. **Clear status notices:** distinguish suggested label, selected label, approved label, and effective protection level.
6. **Downgrade warnings:** explain permission changes, require basis/approval, and restrict to appropriate roles.
7. **Gate feedback at send/share:** state denial reason and remediation steps without disclosing sensitive content in errors.

### 7.2. Avoid dark patterns forcing quick selection

If "Public" is defaulted or a low label is auto-selected when users dismiss a popup, mandatory labels become hollow bureaucracy. If an organization uses a **default label for temporary protection**, it must clearly show whether it is an approved decision. A checkbox reading "I have read the guide" does not replace identifying actual content and authorized personnel.

### 7.3. When immediate classification is impossible

Someone who just received a file from a partner may not know its tier. The UI should allow saving to a **quarantine or restricted-permission draft area**, create a task for the owner, and block exposure-risking actions until complete. Never discard content or force selecting Public just to close a form.

## 8. Mandatory label policy as metadata

For consistent implementation, policy should state **which asset groups/actions it applies to, label conditions, approvers, and behavior when missing or conflicted**.

~~~yaml
# Illustrative policy-as-data for the lesson; does not auto-run on any specific platform.
policy_id: mandatory_label_for_business_documents
policy_version: 1
owner: information_governance
supported_labels:
  - public
  - internal
  - confidential
  - restricted
protected_default_for_unclassified: pending_classification_area
scope:
  asset_types:
    - document
    - exported_dataset
    - email_attachment
required_at:
  - publish_internal
  - share_external
  - export_bulk
validation:
  must_have_approved_label: true
  label_must_match_asset_version: true
  require_owner_reference: true
  require_purpose_reference_for_sharing: true
  allow_client_supplied_label_as_final_decision: false
review:
  downgrade_requires_authorized_approval: true
  unresolved_conflict_action: hold_and_review
  unsupported_format_action: hold_and_review
  approval_scope: asset_version_and_declared_use
enforcement:
  missing_label_external_share: deny
  pending_review_external_share: deny
  approved_label: evaluate_access_and_sharing_policy
  classification_change: recheck_existing_shares
evidence:
  fields:
    - asset_ref
    - asset_version
    - actor_ref
    - previous_label
    - proposed_label
    - approved_label
    - decision_reason_code
    - policy_version
    - outcome
retention_policy_ref: approved_classification_decision_schedule
~~~

This is an **illustrative structure**, not a universal standard or config file of an off-the-shelf DLP product. States and decisions must be implemented in real APIs, data stores, and sharing systems. Never trust an "approved" value supplied solely by the client; the backend must verify against trusted data sources and check permissions.

### Mandatory means mandatory checking, not mandatory extra data collection

Many systems log excessive metadata "in case audit needs it": IP, exact location, approver's phone number, screenshots, or full document content. That can **create additional sensitive data out of purpose**. Before adding fields, define the audit question and the minimal data needed to answer it.

## 9. Label record model and decision evidence

A classification record can comprise the **current effective label** and **proposal/approval history**. Avoid cramming everything into a single unattributed column.

### 9.1. JSON example for a decision

~~~json
{
  "decision_ref": "class-decision-0042",
  "asset_ref": "doc-support-process-019",
  "asset_version": 7,
  "proposed_label": "confidential",
  "approved_label": "confidential",
  "review_status": "approved",
  "business_owner_ref": "support-operations",
  "decision_actor_ref": "owner-ref-18",
  "decision_at": "2026-11-30T09:00:00Z",
  "reason_code": "contains_customer_contact_data",
  "policy_ref": "mandatory_label_for_business_documents:v1",
  "scope": {
    "content_version": 7,
    "intended_use": "internal_support_workflow"
  },
  "evidence_ref": "protected-classification-audit-903"
}
~~~

This is synthetic data; a client-supplied reason_code or self-declaration does not prove a document does or does not contain sensitive data. **Asset version** prevents using old decisions for new content; **purpose/scope** distinguishes label approval from permission to share with a specific recipient.

### 9.2. Effective label vs. historical evidence

- **Asset record:** current label, review status, owner, content version, policy version.
- **Decision event:** who proposed/approved, what changed, when, reason, outcome, approval reference.
- **Access/export event:** who read/exported/shared, which object, purpose, authorization check result.
- **Enforcement status:** have storage/DLP/index systems applied corresponding conditions; are there unsynced points?

Audit records of label changes require **integrity and access restrictions**. Audit events should not contain full document contents, customer phone numbers, or secrets merely to keep evidence. References can still link to sensitive people or assets, so audit records themselves require classification and retention.

## 10. Backend verification: do not rely only on UI dropdowns

A required dropdown in the UI is a user-guidance step, **not the sole security barrier**. Users or another API client can bypass the UI, send invalid values, or attempt unauthorized label updates. Trusted checkpoints must reside in the backend and corresponding storage/sharing systems.

### 10.1. Pseudocode checking a sharing request

~~~text
function authorizeShare(request, actor, now):
    asset = assetRepository.loadCurrent(request.assetRef)
    if asset is missing:
        return DENY("asset_not_found")

    if not authorization.canAccess(actor, asset, "share"):
        return DENY("not_authorized")

    classification = classificationRegistry.getCurrent(asset.id)
    if classification is missing:
        return DENY("missing_classification")

    if classification.assetVersion != asset.currentVersion:
        return DENY("stale_classification")

    if classification.reviewStatus != APPROVED:
        return DENY("classification_review_pending")

    if not policy.isAllowedLabel(classification.approvedLabel):
        return DENY("invalid_classification_label")

    if not purposePolicy.permits(
        asset, request.purposeRef, request.recipientRef, request.fieldScope
    ):
        return DENY("purpose_or_scope_not_permitted")

    if not dataPolicy.permitsExport(
        asset, request.fieldScope, request.rowScope, request.recipientRef
    ):
        return DENY("excessive_data")

    if not sharingPolicy.permits(
        classification.approvedLabel, actor, request.recipientRef, now
    ):
        return DENY("sharing_policy_denied")

    return ALLOW_WITH_AUDIT
~~~

Pseudocode describes only **control rules**, not an existing library. Label status Approved is a **necessary condition within the illustrative policy**, insufficient on its own for sharing: actor, purpose, recipient, and data volume must still be checked.

### 10.2. Preventing TOCTOU and checking versions

**Time-of-check to time-of-use (TOCTOU)** occurs when a file's label is checked, then its content or permissions change before sharing actually completes. If the service fetches the label at 09:00 yet the file changes at 09:01, the old decision may no longer be valid.

Architecture-dependent solutions: bind labels to **version/ETag or content fingerprint**, check conditions at the appropriate point of use, bind operations to an approved snapshot, or use appropriate transactions/synchronization locks. For asynchronous export jobs, verify label and scope against the **actual version** the job will read, not just when the user clicked the button.

### 10.3. Returning helpful errors without leaking data

APIs may return codes such as **CLASSIFICATION_REQUIRED**, **CLASSIFICATION_STALE**, or **CLASSIFICATION_REVIEW_PENDING**. Avoid responding "denied because file contains phone number X and secret Y" to an account lacking content-view permissions. The UI can display remediation steps while detailed evidence is visible only in authorized channels.

## 11. Connecting manual labels and automated detectors

Manual and automated classification can assist each other, yet automation should not silently overwrite authoritative decisions.

| Situation | Illustrative handling |
| --- | --- |
| Creator picks Internal, scanner suspects a secret. | Flag conflict, apply appropriate temporary protection, route to review; do not allow sharing. |
| Creator picks Confidential, scanner finds no match. | Keep approved label; no-match is insufficient reason to downgrade. |
| Scanner proposes Confidential, owner determines string is sample data. | May change per workflow; record reason, minimal evidence, and decision scope. |
| File not fully OCR'd and scanner returns no-match on scanned portion. | Record incomplete coverage; do not treat as Public proposal. |
| Owner wants to publish a version stripped of sensitive info. | Reassess output version, recipients, inference risk, permissions, and publication approval workflow. |
| Document assembled from multiple sources with different labels. | Assess impact of combined set; do not use point addition or lowest label. |

**Governance principle:** automated systems can **alert, apply temporary protection, and create review tasks**, while final decisions and downgrade conditions depend on policy. Not every automated alert must wait for a human if the organization permits handling via calibrated rules, yet high-consequence or conflicted cases need explicit escalation paths.

## 12. Multi-component content: attachments, derived datasets, and copies

### 12.1. Emails and attachments

An email has ordinary body text yet attaches a record containing personal data. If the interface only asks for a label on the email body, mandatory labeling does not cover the **transmitted content bundle**. Labels and permissions must be determined per attachment or protection policies applied commensurate with the whole bundle.

### 12.2. PDFs, scans, and hidden content

Creators may miss comments, embedded files, metadata, revision history, hidden worksheets, or a scanned PDF page holding sensitive data. Manual labeling must accompany guidance to review **content reachable by recipients**, combined with assistive tools and incomplete-coverage statuses. Never claim full inspection when parsers/OCR fail.

### 12.3. Derived datasets

Joining customer, address, and transaction history tables can produce output more sensitive than some inputs. Conversely, properly designed aggregate reports may require less identifying data. **Outputs need separate labels and assessment** based on content, purpose, and linkability, rather than blindly copying one input table's label.

### 12.4. Backups, previews, search indexes, and exports

After a file is reclassified, the primary copy may be updated while **old sharing links, downloaded files, thumbnails, search indexes, caches, queues, snapshots, or backups** still hold data under old permissions. Never claim "label enforced system-wide" after merely updating metadata on the original file.

Systems require a **data map** and sync/reconciliation processes; some copies by nature cannot be partially modified immediately, in which case appropriate measures on permissions, retention, and post-recovery handling must apply.

## 13. Mandatory label and data minimization

**Classification does not replace minimization.** A highly labeled file can still contain surplus data; reducing data before storing/sharing reduces incident impact.

| Minimization dimension | Question | Example |
| --- | --- | --- |
| **Fields** | Are full name, phone number, and full address needed for this use case? | On-time delivery report needs only province, time, status. |
| **Records** | Are all customers needed or only orders within duty? | Export for one partner contains only orders assigned to them. |
| **Granularity** | Can aggregated figures or partial masking be used? | Dashboard uses group totals, while checking very small groups. |
| **Recipients** | Who actually has authorization to use it? | Share with exact approved group instead of the whole organization. |
| **Copies** | Are file attachments or replication to another tool needed? | Use scoped links when appropriate instead of sending multiple CSV copies. |
| **Duration** | How long must the asset/copy be kept? | Temporary exports are processed per approved schedule and purpose. |

If a Confidential file only needs a few columns for a vendor, "already labeled Confidential" cannot justify sending the entire table. **Labels specify protection requirements; minimization specifies the data scope actually needed.**

### Masking is a point-of-use control

Masking phone numbers in the UI limits what viewers see, yet databases, APIs, export files, or logs may still hold full numbers. One must identify the exact processing point and whether recipients genuinely need full data. A sensitive label does not automatically enable masking across all components.

## 14. Mandatory label and retention, deletion, audit

Labels help owners see what data needs protection, yet **do not dictate retention periods by a default number**. Retention schedules must follow purpose, valid obligations, and approved policies. Evaluate original data, copies, derived assets, logs, and classification evidence separately.

### 14.1. What evidence should be kept?

- Asset ID, content version, and action type.
- Old label, proposed label, and approved label.
- Actor, approver if required, and timestamp.
- Reason code/policy version/approved scope.
- Check results and enforcement sync status.

Normally, **storing entire documents or full personal data in audit events is unnecessary**. If a special workflow requires content evidence, it must be managed in a separate evidence store with appropriate permissions and retention schedule. Audits can also contain personal data linked to users, so audits themselves require classification and minimization.

### 14.2. When data expires

A file labeled Restricted does not mean keep forever. When purpose ends, it must be handled per retention/deletion schedules or assessed valid exceptions. Deletion evidence records may need separate retention, yet deleted files should not be re-stored verbatim in audits to prove the operation.

### 14.3. Data recovery

When backups are restored, current labels and access conditions may differ from snapshot creation time. Reconciliation must be designed so **stale public permissions are not restored** and expired data continues to be processed per policy. Specific workflows depend on backup systems and retention obligations.

## 15. Enforcement architecture: mandatory labels from UI to storage

~~~mermaid
flowchart TD
    A["Asset creator / ingestion source"] --> B["UI or API receives content"]
    B --> C["Version store + inventory"]
    C --> D["Manual classification or suggested label"]
    D --> E{"Valid label, owner, and approval authority?"}
    E -- "No" --> F["Staging area / temporary protection + review"]
    F --> E
    E -- "Yes" --> G["Save decision, version, rationale"]
    G --> H["Policy engine checks purpose and action"]
    H --> I{"Allow share / export?"}
    I -- "No" --> J["Deny + minimal audit"]
    I -- "Yes" --> K["Apply permissions, DLP, scope, and storage conditions"]
    K --> L["Document store / API / partner"]
    L --> M["Reconcile indexes, copies, retention"]
    M --> N["Monitor changes and reassess"]
    N --> C
~~~

Implementation notes:

1. **Backend is the source of truth:** UI-displayed labels are insufficient; verify label/version/approval in trusted systems.
2. **Consistent enforcement points:** do not block only the web Share button; direct endpoints, batch jobs, integration APIs, and export tools must also obey policy.
3. **Verified label propagation:** when transferring to another system, log label mappings and sync status; do not assume recipients share the same taxonomy.
4. **Fail closed on errors:** if the classification service is unavailable, define fallback mode per policy; for sensitive actions, usually keep restrictions or queue.
5. **No indefinite pending tasks:** establish owners, internal SLAs, notifications, and valid paths so users do not seek workarounds.
6. **Protect logs and intermediate data:** classification metadata and decision audits also need permissions, retention, and no raw content duplication.

## 16. Exceptions, downgrades, and conflicts

Mandatory labels do not mean **all exception requests are forbidden**. In practice, documents may lack context, emergencies arise, or legacy systems lack label support. However, exceptions require **scope and an accountable party**, never becoming permanent policy bypasses.

### Sample exception decision

~~~yaml
# Illustrative sample; an exception does not self-grant data processing permissions.
exception_ref: class-exception-002
asset_ref: project-document-018
asset_version: 4
requested_action: limited_internal_access
reason_code: urgent_business_continuity_review
requested_by_ref: staff-ref-204
approved_by_ref: authorized-owner-ref-016
scope:
  recipients:
    - approved-incident-response-group
  purpose_ref: incident_response
  allowed_fields: minimum_required
expires_at: "2026-12-02T00:00:00Z"
temporary_protection_ref: confidential_pending_review
audit_ref: class-audit-exception-117
review_required_after: true
~~~

Values above are purely hypothetical. Exceptions may **not be permitted** for certain cases under applicable policy or rules; do not use this YAML to bypass obligations. Exceptions must verify **authority, expiration, recipients, purpose, and data scope**, with auditing and expiration enforcement.

### What must downgrades evaluate?

1. Has higher-protection information genuinely been removed from the new version?
2. Can information be inferred from metadata, scans, attachments, or source joining?
3. Who are intended recipients? Does a lower label open permissions or publication?
4. Do old copies still contain unremoved sensitive content and remain shared?
5. Who is permitted to approve downgrades and how is decision evidence retained?

**Never auto-downgrade solely because a detector finds no matches**, or because a user renames a file "public." Every permission-expanding action must be assessed by true content and purpose conditions.

## 17. Testing and acceptance criteria

A solid mandatory label requirement must have **test cases across UI, APIs, async jobs, sharing channels, and copies**, not just one screen's form validation.

| Test case | Synthetic data/condition | Expectation |
| --- | --- | --- |
| **Missing label in UI** | User clicks Share on unclassified file. | Not shared; displays clear classification/review prompt. |
| **Bypass UI** | Call export API directly without valid classification. | Backend rejects with appropriate error code. |
| **Forged label** | Client sends approved_label = public without approval event. | Not accepted as an authoritative decision. |
| **Stale label** | File content changes after approval. | Block risky action or re-check per policy. |
| **Unauthorized label change** | Non-owner/non-reviewer requests Confidential → Public downgrade. | Denied; enforcement unchanged. |
| **Content more sensitive than label** | Scanner finds synthetic secret in Internal file. | Triggers review/temporary protection; not auto-published. |
| **Differently tiered attachment** | Routine email attaches synthetic Restricted file. | Checks both attachment and entire sharing bundle. |
| **Excess data export** | Confidential file has fields beyond partner's purpose. | Reject/trim fields and records; label does not replace minimization. |
| **Delayed job** | Content changes between export request and job read time. | Verifies content version/label at proper point; does not reuse stale approval. |
| **Policy engine error** | Registry unavailable during external send. | Does not default to Public; applies policy fallback behavior. |
| **Unsynced search/index/copy** | Label upgraded yet old preview or link remains public. | Detects mismatch and controls real access path. |
| **Audit leak** | Test file holds sensitive marker strings. | Logs/tickets contain no raw data outside permitted scope. |
| **Retention/restore** | Restore old backup carrying broad sharing permissions. | Reassess permissions/labels and handling schedule per current policy. |
| **Expired exception** | Temporary permission reached deadline. | No longer usable for sharing; evidence of exception closure exists. |

### Illustrative Gherkin scenarios

~~~gherkin
Feature: Mandatory classification before external sharing

  Scenario: Deny external sharing of an unclassified draft
    Given a document exists in protected draft state
    And the document has no approved classification for its current version
    When an authenticated user requests external sharing
    Then the service denies the sharing request
    And no external recipient receives the document
    And an audit event records the reason code without document contents

  Scenario: Content changes after classification approval
    Given document version 5 has an approved label
    And the document is updated to version 6
    When an export job attempts to read version 6
    Then the job must not reuse version 5 approval as valid for version 6
    And it requests reclassification or follows approved version policy

  Scenario: Approved label is not sufficient without purpose
    Given a document has an approved Confidential label
    And the recipient is not permitted for the declared purpose
    When the user requests a bulk export
    Then the service denies the export
~~~

These are **acceptance criteria**, not evidence of executed tests. State synchronization across real storage, DLP, and recipients must be verified with appropriate tools during deployment.

## 18. Practice scenario: manual classification for a support document package

**Context.** A customer support team is preparing to send documents to a shipping partner. One folder contains:

- **A – Ordinary coordination procedure:** describes steps and role names; not yet approved for publication.
- **B – Delivery CSV:** order ID, recipient name, phone, address, and delivery status.
- **C – Integration guide:** contains an API-key-like string; unclear whether example or active key.
- **D – On-time delivery rate report:** aggregated by province/month; one group has very few records.
- **E – Intro email for document package:** routine text intending to attach A–D.

The storage app lets staff pick Public/Internal/Confidential/Restricted before sending. The sender wants to pick **Internal for the whole folder** for speed. A text-only detector returns "no match" on C because the config snippet is embedded inside an image; D has no customer names so Public is suggested.

### Requirements

1. Why might choosing one Internal label for the entire folder **fail to meet** classification policy?
2. Analyze temporary labels/review states for each asset; identify cases lacking sufficient basis to conclude.
3. Propose **mandatory gates** from file creation through email sending and CSV export, including backend checks.
4. Define permission separation: what must file creator, owner, reviewer, security, and custodian be responsible for?
5. For B, propose field/record reduction before sending to the partner; explain why labeling Confidential is still insufficient.
6. For C, design a workflow handling suspected secret signals without writing raw keys into tickets.
7. For D, clarify why lacking direct identifiers is insufficient to auto-assign Public.
8. Identify minimal audit data for upgrade/downgrade decisions, exports, and sharing requests.
9. Name **five test cases** to run, covering versions, attachments, UI-bypassing APIs, logs, and backups.

### Reference solution guide

| Asset | Preliminary assessment | Appropriate action |
| --- | --- | --- |
| **A** | May fit Internal if no higher-sensitivity info is present. | Owner confirms label and checks whether sharing with partner requires separate approval. |
| **B** | Contains contacts and addresses of many people; higher potential impact. | Assess appropriate protection label; send only orders/fields partner genuinely needs and restrict recipients. |
| **C** | Potentially holds a secret; scan did not cover embedded images. | Keep temporary protection, route to security/reviewer verification; handle secret if needed, do not open sharing. |
| **D** | Aggregate report may be less sensitive than source data yet small groups carry inference risk. | Inspect granularity, filters, and publication authority before deciding label. |
| **E** | Email body alone may not be sensitive, yet sent package includes A–D. | Sharing policy must evaluate attachments, recipients, and decisions for the entire package. |

The workflow should let users save drafts in a restricted area, yet **not distribute un-classified/incompletely approved assets**. Before exporting B, the API must check permissions, valid label for version, purpose, recipients, fields, and records. For C, a "no match" result when embedded images were unscanned is **not a reason to lower protection**.

### Submission design hints

Learners may build a table with: **asset_id, owner, current_version, proposed_label, approved_label, review_status, allowed_purpose, sharing_recipients, minimization_fields, controls, retention_ref, review_reason**. For each asset, state clearly what data is still missing to reach a decision. Avoid putting real customer names/addresses into exercises or audits.

## 19. Operational metrics and signs of an ineffective policy

A mandatory label system can reach **100% of files having a non-empty label field** yet remain ineffective if everyone picks the lowest tier or policy fails to block exports. Therefore, measure both **decision quality and enforcement effectiveness**.

| Metric | Interpretation |
| --- | --- |
| Percentage of assets lacking valid labels at checkpoints. | Shows how many assets still need classification before regulated actions. |
| Percentage of labels that are unconfirmed defaults. | Detects relying on defaults instead of accountable decisions. |
| Rate of reviewers changing creator labels. | Suggests guidance or criteria issues; investigate root causes. |
| Count of share/export attempts blocked for missing or stale labels. | Measures enforcement, though not every label error is caught. |
| Percentage of downgrades with valid approvals and evidence. | Tracks risk of improper permission expansion. |
| Count of cases where catalog labels diverge from actual permissions/DLP. | Measures sync gaps between metadata and controls. |
| Review wait times and stuck requests. | Detects bottlenecks that may push users toward workarounds. |
| Percentage of assets with owner, purpose, and retention ref. | Assesses completeness of governance records. |
| Count of copies/exports dropping labels or lacking handling schedules. | Identifies where policy fails to follow assets through their lifecycle. |

**Do not use a single KPI to conclude legal compliance or safety.** Inspect real samples, data paths, exceptions, and control effectiveness—especially for sensitive or frequently shared assets.

## 20. Common pitfalls and fixes

| Mistake | Impact | Improvement |
| --- | --- | --- |
| Non-empty label = classification complete. | Defaults or forged labels accepted without review. | Verify status, authority, version, and policy. |
| Forcing Public/Internal to save any draft. | Users guess randomly to pass checkpoints. | Allow unclassified state with temporary protection and clear blocks. |
| Checking only in the UI. | Direct APIs, batch exports, or integrations bypass it. | Enforce in backend and check every processing channel. |
| Labeling once and never reassessing. | New content/attachments change sensitivity. | Bind decisions to versions and reclassification triggers. |
| Auto-downgrading when detector sees no match. | False negatives or incomplete scans open permissions. | Control downgrades and keep temporary protection. |
| Treating labels as sharing permissions. | Personnel outside duty can still access data. | Combine authentication, authorization, purpose, and scope. |
| High labels allow keeping more data. | Excess data increases impact if exposed. | Minimization across fields, records, recipients, and retention. |
| Labeling only the source file. | Exports, previews, backups, and search lose control. | Data map and policy reconciliation across copies. |
| Writing whole documents into audits to prove labels. | Creates another sensitive data store. | Record minimal evidence and protect audits separately. |
| No handling path for "unknown." | Creators are forced to guess labels. | Provide clear review states, owners, and resolution SLAs. |
| Exceptions lacking expiration or approver. | Control-bypass paths persist long-term. | Scope, duration, authority, audit, and reassessment. |
| Treating Restricted as keep forever. | Violates purpose and storage limitation principles. | Separate retention/deletion per obligation and purpose. |

## 21. Pre-deployment checklist for mandatory labels

1. **Is scope clear?** Which assets and actions require labels?
2. **Are taxonomy and criteria approved?** Do Public/Internal/Confidential/Restricted have clear definitions and examples?
3. **Are default, proposed, and approved distinguished?** Does an unclassified state have temporary protection?
4. **Who decides?** Do creators, owners, reviewers, security/privacy, and custodians have clear authority?
5. **Does UX provide substantive guidance?** Are there examples, "not sure" options, and clear block feedback?
6. **Does the backend verify independently?** Are client-supplied labels and approvals untrusted?
7. **Are versions and TOCTOU handled?** Do file changes trigger review and re-checking at export/share?
8. **Are attachments and derived data covered?** Are labels assessed per actual content and aggregate impact?
9. **Are labels wired to controls?** Do read/edit permissions, DLP, exports, recipients, masking, and sharing enforce properly?
10. **Are purpose and minimization checked separately?** Are labels not abused to send surplus data or expand usage?
11. **Are logs, caches, backups, and tests protected?** Do copies have appropriate labels, permissions, and retention?
12. **Are downgrades and exceptions controlled?** Are there approvers, rationales, scopes, expirations, and audit trails?
13. **Have bypass paths been tested?** Have APIs, batch jobs, old links, new versions, and classifier outages been tested?
14. **Is quality measured?** Beyond non-empty label rates, are mismatches, overrides, review times, and blocked exports tracked?
15. **Is the lifecycle clear?** When data purpose ends, are originals, derivatives, audits, and backups processed on approved schedules?

**Mandatory labels work only when an organization demands a justified classification decision at the right moment and enforces the consequences of that decision.** A valid label must bind to **a specific asset and version, an accountable party, a processing purpose, a sharing scope, and controls across related systems**. Only with temporary protection for assets of unclear tier, transparent review workflows, backend validation, minimal data, and appropriate retention/deletion does manual classification become a trustworthy part of data governance and protection across the entire lifecycle.
