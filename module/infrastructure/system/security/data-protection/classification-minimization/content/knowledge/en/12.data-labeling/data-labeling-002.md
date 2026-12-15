# Label hierarchy

## Learning objectives

After this lesson, learners can:

- Explain **label hierarchy** and why a system that only has label names without defined ordering, applicability boundaries, and enforcement rules struggles to protect data consistently.
- Design data protection tiers based on **disclosure impact**; distinguish label levels from **data categories**, **business criticality**, and **handling conditions**.
- Understand **total order**, **partial order**, **compartments**, and label combination rules when data is joined, transformed, or used to create derived data.
- Apply labels at the dataset, record, field, document, and export levels; handle unlabeled data or unapproved labels.
- Apply labels together with **role, resource, action, tenant, purpose, recipient, and context** to decide access rights, masking, redaction, and sharing.
- Build workflows for **label escalation, authorized declassification, label propagation via data lineage**, policy versioning, and testing mis-authorization scenarios.
- Connect label hierarchy with **data minimization, retention, data deletion, log protection, backups, testing, processors, and AI/RAG** across the entire lifecycle.

This lesson belongs to the **Label** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. In this module, classification and labeling form the foundation for organizations to accurately inventory data, define processing purposes and sharing scopes, reduce unnecessary data collection, and then control masking, retention, and deletion from sources to copies.

## 1. What is label hierarchy?

A **label** is a value or set of attributes attached to a data asset to describe **protection requirements**, origin, usage conditions, or assessed status. **Label hierarchy** is how labels are organized by ordering or constraint relationships so systems and users know **which label requires stronger controls** and when a dataset must inherit restrictions from source data.

An easy-to-understand example is four confidentiality tiers defined by the organization itself:

```text
RESTRICTED
    ^
CONFIDENTIAL
    ^
INTERNAL
    ^
PUBLIC
```

The arrows represent **increasing control levels** in this example. A `RESTRICTED` document generally requires tighter controls than `INTERNAL`, but **"higher" does not mean "everyone with high clearance can view everything"**. Viewing must still check duties, tenant, purpose, and assigned permissions.

Naming and number of tiers are **each organization's policy**, not a mandatory scale universally applied across every industry, law, or system. If an organization uses three or five tiers, it must clearly define the objective, boundaries, and permitted actions for each tier.

### Why is hierarchy needed instead of just attaching strings?

If systems separately use `private`, `confidential`, `sensitive`, `secret` without a shared policy dictionary, they may make contradictory decisions:

- Service A treats `sensitive` as higher than `confidential`; Service B treats the two values as equivalent.
- A pipeline joins two tables and picks the lower label because it only inspects the first column's label.
- A file is converted to PDF and loses its label, causing the download endpoint to allow broader export.
- The logging system relies only on the source resource's label without classifying the content of the logged payload.
- A RAG engine stores chunks without labels and then returns content to users who have no permission on the source document.

A shared hierarchy helps design **comparison, inheritance, permission-checking, and auditing rules**, but it must be accompanied by complete metadata and real enforcement points.

## 2. Distinguishing labels from other governance attributes

| Attribute | Question answered | Example | Why not mix them? |
| --- | --- | --- | --- |
| **Data category** | What kind of data is this? | Identity data, transactions, logs, contract documents | Two assets of the same type may have different risks |
| **Confidentiality label** | What is the consequence if information is disclosed out of scope? | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` | A confidentiality scale does not express all purposes and permissions |
| **Business criticality** | If data is lost, corrupted, or unavailable, how is the business impacted? | `MISSION_CRITICAL` | Public data can still be extremely critical for transactions |
| **Processing purpose** | What is the data processed for? | Account verification, delivery, report aggregation | Having clearance does not authorize misuse for another purpose |
| **Access entitlement** | Who can perform which action on the resource? | `read_masked`, `export_original` | Permissions depend on role, relationship, tenant, resource, and context |
| **Compartment / scope** | Within which zone or group is the data restricted? | Project A, customer X, tenant Y | Two assets at the same tier still may not be shareable across each other |
| **Retention policy** | Until when is data kept and how is end-of-life handled? | Record retention policy after business completion | A high label does not automatically carry a fixed retention duration |
| **Review status** | Has label assessment/approval been completed? | `UNASSESSED`, `REVIEW_REQUIRED`, `APPROVED` | "Unassessed" is not a confidentiality tier lower than `PUBLIC` |

For example, a public price list for checkout can be `PUBLIC` yet **mission-critical** for integrity and availability. An identity document image can be `RESTRICTED` yet only need to be kept within the permitted verification scope. The two assets need different controls; they cannot be accurately described by a single ordinal number.

## 3. Designing a confidentiality label scale

In the following example, labels have the order:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

In real interfaces, corresponding localized internal protection tier names may be displayed. What matters is not the numbers, but the **assignment criteria, actions, and decision makers**.

| Tier | Illustrative description | Typical assets encountered | Controls typically considered |
| --- | --- | --- | --- |
| `PUBLIC` | Data approved for public release within a defined scope | Public guide documents, published price lists | Release approval process, integrity, avoiding accidental hidden data |
| `INTERNAL` | Intended for internal operations or designated personnel, not public by default | Operational procedures, ticket IDs, internal notices | Authentication, work-role permission checks, sharing limits |
| `CONFIDENTIAL` | Leakage could significantly impact the organization or individuals | Unpublished contract terms, sensitive support records | Need-to-know, granular access control, export/log protection, recipient restrictions |
| `RESTRICTED` | High risk if exposed, misused, or shared with the wrong party | Identity document images, secrets, high-risk personal data per policy | Tight permissions and purposes, masking/redaction, egress checks, appropriate auditing |

Do not automatically lump all personal data into a single label. A personal email in a ticket, an ID number on a document, and a synthetic ID do not necessarily carry the same risk. Classification depends on content, context, linkability, impact, and applicable regulations.

### Minimum definition for each label

Each label needs a standard definition including:

1. **Stable identifier:** e.g., `C0`–`C3`, separated from display names that may change.
2. **Description and criteria:** which indicators require escalation or review.
3. **Who is authorized to assign, confirm, or change:** data owner, steward, privacy/security reviewer where appropriate.
4. **Default controls:** access mode, sharing, logging, export, test environments, and storage location.
5. **Exception mechanism:** scope, rationale, approver, expiration, and evidence.
6. **Policy versioning:** changes in ordering and rules must have a migration path for existing assets.
7. **Interaction with other attributes:** purpose, tenant, compartment, retention, and data category.

Do not assign `RESTRICTED = 3` and then use `3` as the sole basis for every decision. Ordering only helps handle **one confidentiality axis**; other conditions must be checked separately.

## 4. Total order and partial order

### 4.1. Total order for confidentiality level

A simple scale has a total order: for any two values `A` and `B`, one can always determine `A ≤ B` or `B ≤ A`. This is useful when merging sensitivity levels along **the same axis**.

For example, when combining an `INTERNAL` field with a `RESTRICTED` field into a file where fields cannot be separated, the conservative rule is to label the file with protection at least equivalent to the `RESTRICTED` portion, unless sensitivity reduction and export approval have taken place.

### 4.2. Partial order with compartments

In practice, there are labels that **cannot be compared by confidentiality level alone**. Consider two documents both marked `CONFIDENTIAL`:

- Document A is solely for **Project Alpha**.
- Document B is solely for **Project Beta**.

Someone permitted to view Alpha is not automatically permitted to view Beta. If labels are represented as pairs `(level, compartments)` and the example dominance relation is defined as:

```text
(L1, C1) dominates (L2, C2)
  when L1 >= L2
  and C1 includes all elements of C2
```

then `(CONFIDENTIAL, {Alpha})` and `(CONFIDENTIAL, {Beta})` are **incomparable** under this relation. The pair `(RESTRICTED, {Alpha, Beta})` may dominate both in **level and compartment set**, yet is still insufficient to infer a person's actual permissions: purpose, business relationship, tenant, and action policies must still be verified.

This is a **conceptual model** of attribute-set hierarchies. Not every system is required to use this exact dominance relation or merge compartments and tenants into one set.

### 4.3. Join when merging multiple sources

In an appropriate ordered/lattice structure, the **join** operation finds the combined bound covering the sources. For example:

```text
Input A = (CONFIDENTIAL, {Alpha})
Input B = (RESTRICTED, {Beta})

Combined = (RESTRICTED, {Alpha, Beta})
```

The result here is a **conservative restriction level for continued processing**, not a license to export the union of Alpha and Beta to anyone holding a `RESTRICTED` label. If policy prohibits combining two sources due to purpose or tenant, the operation must **DENY/REVIEW**, rather than simply attaching a higher label and allowing it.

Likewise, do not take `MAX(label)` when labels lie on dimensions without a shared ordering—such as `EMPLOYEE_PRIVACY` and `FINANCIAL_PRIVILEGED` if policy defines them as independent constraints.

## 5. Metadata axes beyond label hierarchy

A practical design should represent multiple dimensions:

```yaml
# Example model: not a configuration for a specific product.
classification:
  level: CONFIDENTIAL
  scheme_version: "CLASSIFICATION-V2"
  status: APPROVED

scope:
  tenant_id: "TENANT-EXAMPLE-A"
  compartments:
    - "PROJECT-ALPHA"

processing:
  permitted_purposes:
    - "resolve_customer_case"
  prohibited_purposes:
    - "unrelated_marketing"
  allowed_actions:
    - "read_masked"
    - "update_status"

governance:
  data_owner_role: "support-data-owner"
  retention_policy_ref: "SUPPORT-RETENTION"
  evidence_ref: "REVIEW-EXAMPLE"
```

In this template, `level` specifies position on the confidentiality scale; `compartments` limits sharing scope by project; `tenant_id` prevents data crossing between customers; `permitted_purposes` restricts purpose; `allowed_actions` restricts actions. The values are **illustrative** and only take technical effect when connected to an enforcement engine.

**Do not use a single label to subsume all legal obligations or consent status.** Specific rules on data categories, relevant data subjects, processing locations, and lawful bases must be evaluated under applicable law/policy.

## 6. At which level should labels be attached?

| Object | Advantages | Risks/limitations | Recommendation |
| --- | --- | --- | --- |
| **Dataset/table** | Easy bulk management, supports default policy | All fields/records treated alike | Use conservative overall label, add field-level when needed |
| **Column/field** | Minimize fields on export; accurate masking | New fields may remain unlabeled | Maintain data dictionary, schema checks |
| **Row/record** | Classification varies per profile or tenant | Policy complexity, performance, and caching | Attach resource/owner and tenant metadata from trusted source |
| **Document/file** | Suitable for PDFs, images, contracts, emails | Mixed content in one file, hidden layers/attachments | Inspect text layer, metadata, embedded objects |
| **Fields inside documents** | Enables tailored redacted versions | OCR errors, incomplete redaction | Test exported outputs; keep original file at source label |
| **Object/event/message** | Controllable at APIs, queues, webhooks | New payloads, headers, and retries may carry different data | Contract tests and schema allowlists |
| **Chunk/embedding/summary** | Suitable for search, RAG, and derived data | Loss of source metadata; inference or cache risks | Attach lineage, source ACL, tenant, purpose |
| **Export output** | Can assign distinct label and rights to minimized version | Confusing approved output with other versions | Attach output ID/version and downgrade evidence |

A document containing a `RESTRICTED` page cannot have the whole file treated as `PUBLIC` just because its title is public. A **redacted export version** can be produced and evaluated separately, rather than downgrading the original file.

### Source label and display/output label

Distinguish between:

- **Source asset label:** defines protection requirements for stored content.
- **View/output label:** may differ after verified masking, redaction, or aggregation.
- **Provisional job label:** conservative label when a pipeline newly generates output not yet reviewed.

A user with `read_masked` permission does not automatically gain `read_original` or `export_original`. The UI may display a simplified label to users, while the backend must still use **trusted metadata** and authorize per action.

## 7. Label inheritance from sources to derived data

When a transformation takes data from multiple sources, the output is a new asset with **lineage**. The output may retain, reduce, or increase sensitive information compared to the sources.

```mermaid
flowchart TD
    A["Source A: INTERNAL"] --> JOB["Join / OCR / Summary / Aggregation"]
    B["Source B: RESTRICTED"] --> JOB
    JOB --> PROV["Provisional output: conservative protection, record lineage"]
    PROV --> DEC{"Assess content and context"}
    DEC -- "Insufficient" --> HOLD["REVIEW_REQUIRED / do not open sharing"]
    DEC -- "Same or increased risk" --> HIGH["Assign corresponding label/constraints"]
    DEC -- "Reduced with evidence" --> REVIEW["Propose export label"]
    REVIEW --> APPROVE{"Approved with proper authority?"}
    APPROVE -- "No" --> HOLD
    APPROVE -- "Yes" --> OUT["Classify export per approved scope"]
```

### Practical principles

1. **Copy, OCR, ASR, translation, or format conversion:** usually preserves source sensitivity; do not auto-downgrade.
2. **JOIN/enrichment:** may increase identifiability or inference; output may require stronger controls than each individual source.
3. **AI summary:** shorter does not mean less sensitive; summaries may reproduce data or create sensitive inferences.
4. **Embedding/chunk:** cannot be assumed anonymous by default. Attach source ID, tenant, ACL, and usage conditions.
5. **Aggregation:** may reduce identifiability, but small groups, successive filters, reference data, and individual inference must be assessed.
6. **Masked/redacted version:** should only receive a different label after checking content, metadata, and recoverability from the export.
7. **New output from unlabeled source:** do not auto-assign `PUBLIC`; mark as needing review or apply appropriate interim protection.

### Protection when sources belong to different tenants

If a job JOINs `TENANT-A` data with `TENANT-B`, it is not sufficient to conclude the output is `RESTRICTED` and display it. It must be confirmed **whether the combination is valid under purpose, contracts, and permissions**. Policy may forbid combining altogether, or only allow generating verified aggregate statistics no longer tied to individual tenants/persons. Raising the label does not solve tenant boundary issues.

## 8. Declassification: when may a label be downgraded?

**Declassification** is the decision allowing **a specific asset or export** to be handled at a lower restriction level, based on content assessment and approval conditions. It must differ from someone directly editing `classification: PUBLIC` in metadata for easier sharing.

For example, a `RESTRICTED` report containing personal records transformed into **aggregate statistics** may be considered for broader sharing if the aggregation level sufficiently reduces re-identification risk and meets policy. However, downgrading does not happen automatically: small-group results or query conditions can still expose information.

### Controlled declassification process

1. **Identify the exact output:** `asset_id`, `version`, sources, recipients, purpose.
2. **Describe the transformation:** field removal, redaction, aggregation, or other measures; record code/config version.
3. **Assess residual risk:** recoverability from PDF text layer, metadata, mapping tables, external data, repeated queries, AI inference.
4. **Test with appropriate data:** use synthetic data or valid verification methods; do not let testing create extra exposure points for real data.
5. **Approve by authorized role:** per policy and data type; record conditions and expiration if applicable.
6. **Assign a new label to the export, without altering source labels:** store evidence, scope, and sharing locations.
7. **Monitor changes:** re-issued outputs, new sources/schemas/models, or updated transformations must be re-evaluated when decisions are affected.

If a PDF only places a rectangle over an ID number while readers can still select/copy underlying text, **redaction fails**, so it does not qualify for declassification. If a report can be filtered down to a single person's data, removing the name alone is not enough to prove safety.

### Escalation (reclassification) and error correction

Escalation may be needed when missed sensitive data is discovered, a new source carries high risk, or a JOIN creates identifiability. When escalating:

- Update metadata of the exact asset/field and version.
- Identify downstream assets via lineage; assess labels of derived versions and exports.
- Revoke permissions/links/caches that are no longer appropriate and review sharing history.
- Review purposes, recipients, processing locations, logs, and already generated copies.
- Record approver, rationale, timestamp, and remediation actions.

Do not downgrade a label to "match the target system's permissions"; adjust the target system or restrict output data instead.

## 9. Label hierarchy and access control

A common misconception is that "someone with `RESTRICTED` clearance can read all lower-tier data". A hierarchy model can use ordering to check **one necessary condition**, but actual usage rights must examine multiple components:

```text
ALLOW(subject, resource, action, context) only when:
  1) subject is authenticated and in valid status;
  2) level/compartment is satisfied per policy;
  3) tenant, business relationship, record scope are satisfied;
  4) action is permitted: read, export, edit, delete, restore...;
  5) purpose/workflow is approved;
  6) destination/processor is permitted if data leaves the system;
  7) any additional conditions (MFA, approval, time...) are met.
```

These checks can be enforced by a **PDP (Policy Decision Point)**, **PEP (Policy Enforcement Point)**, and trusted metadata/IAM services. No specific framework is required to apply these principles.

| Requester/action | Data | Illustrative decision |
| --- | --- | --- |
| Support staff assigned to view ticket status | `INTERNAL`, matching tenant | May `ALLOW` per workflow |
| Staff assigned to view masked identity image | `RESTRICTED`, masked version | May `ALLOW_MASKED` with right permission and purpose |
| Staff viewing masked version wants to download original | `RESTRICTED` | `DENY` if lacking `export_original` |
| Backup ops admin wants to read customer records | `RESTRICTED` | Do not auto-`ALLOW`; must check duties and content permissions |
| Project Alpha staff requests `CONFIDENTIAL` file of Beta | Same level, different compartment | `DENY` if not granted Beta access |
| Account from tenant A calls tenant B API | Any level | `DENY` on wrong tenant/relationship |
| Approved stats job exports monthly counts | Source data `CONFIDENTIAL` | Send only evaluated aggregate, matching purpose |
| New processor receives unassessed sensitive documents | `RESTRICTED` | `DENY/REVIEW` before opening flow |

### MAC theory does not replace business logic

Traditional **mandatory access control (MAC)** models can use clearance levels and compartments to restrict information flow. For example, Bell–LaPadula uses read/write rules to protect confidentiality within its model. However, business policies typically require **ABAC/RBAC, purpose, record relationships, and export permissions**; do not mechanically copy a theoretical rule into an API system and assume tenant isolation or consent is solved.

For data with high **integrity** and **mission-critical** requirements, write/edit constraints, approvals, transactions, and reconciliation are also needed. Sensitivity hierarchy is one axis; it does not solve every data risk.

## 10. Metadata and labeling policy examples

A data catalog record needs to separate **label definitions** from **decisions applying labels to assets**.

### Hierarchy definition (illustrative YAML)

```yaml
classification_scheme:
  scheme_id: CONFIDENTIALITY-V1
  axis: confidentiality
  version: 1
  labels:
    - code: PUBLIC
      rank: 0
      name: "Công khai"
    - code: INTERNAL
      rank: 1
      name: "Nội bộ"
    - code: CONFIDENTIAL
      rank: 2
      name: "Bí mật"
    - code: RESTRICTED
      rank: 3
      name: "Hạn chế cao"
  unknown_status_action: REVIEW_REQUIRED
  label_change_requires_evidence: true

dimensions:
  compartments: "separate_authorization_check"
  tenant_scope: "separate_authorization_check"
  processing_purpose: "separate_authorization_check"
  action_and_destination: "separate_authorization_check"
  retention: "independent_governance_policy"
```

The `rank` field is only an ordering **on the confidentiality axis**. `unknown_status_action` expresses the idea of protecting data when labels are undetermined; actual handling depends on risk level and business policy.

### Labeled record for an asset

```yaml
asset_id: SUPPORT-IDENTITY-IMAGE-001
asset_type: document
owner_team: support-data-owner
processing_activity_id: ACT-VERIFY-IDENTITY
source_system: support-portal

classification:
  scheme_id: CONFIDENTIALITY-V1
  level: RESTRICTED
  status: REVIEW_REQUIRED
  reason: "identity_document_with_direct_identifiers"
  assessed_by_role: "privacy-reviewer"
  last_assessed_ref: null

scope:
  tenant_id: TENANT-EXAMPLE-A
  compartments: [CUSTOMER-IDENTITY]
  allowed_purposes: [verify_sensitive_case]
  prohibited_reuses: [marketing, general_model_training]

access:
  masked_view_roles: [assigned_support_agent]
  original_view_roles: [authorized_identity_reviewer]
  original_export: separate_approval_required
  service_readers: [approved_verification_service]
  audit_payload: forbidden

lineage:
  source_asset_refs: [CASE-UPLOAD-ORIGINAL]
  derived_asset_refs: [OCR-TEXT, MASKED-PREVIEW, VERIFICATION-STATUS]
  propagate_changes: true

sharing:
  approved_processors_ref: "PROCESSOR-REVIEW-PENDING"
  external_destinations: []
  region_review_ref: "REGION-REVIEW-PENDING"

lifecycle:
  retention_policy_ref: "SUPPORT-IDENTITY-RETENTION"
  end_trigger: "case_completion_subject_to_policy"
  derived_copy_review_required: true

review:
  status: PENDING
  evidence_ref: null
```

**Important note:** in the sample, `classification.status: REVIEW_REQUIRED` and `review.status: PENDING` indicate **there is no final approval yet**. Role, policy, or processor values must not be treated as proof that the system has granted access or deployed controls. Metadata, configuration, contracts, and tests of the exact version must be verified.

`retention_policy_ref` only references a policy; do not set retention duration solely because the data label is `RESTRICTED`.

## 11. Pseudocode: combining labels and checking sharing

The pseudocode below illustrates **two separate stages**: generating an output label and deciding whether the output may be released.

```python
# Illustrative pseudocode, not for direct production use.
RANK = {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3,
}

def provisional_classification(source_metadata):
    if not source_metadata:
        return {"status": "REVIEW_REQUIRED"}

    if any(s.classification_status != "APPROVED" for s in source_metadata):
        return {"status": "REVIEW_REQUIRED"}

    # Only take the highest rank within the same confidentiality scale.
    level = max(source_metadata, key=lambda s: RANK[s.level]).level

    # Do not merge only level; preserve source restrictions.
    compartments = set().union(*(s.compartments for s in source_metadata))
    tenant_ids = {s.tenant_id for s in source_metadata}
    allowed_purposes = set.intersection(
        *(set(s.allowed_purposes) for s in source_metadata)
    )

    # Cross-tenant combination is not valid by default.
    if len(tenant_ids) != 1 or not allowed_purposes:
        return {"status": "REVIEW_REQUIRED"}

    return {
        "status": "PROVISIONAL",
        "level": level,
        "compartments": compartments,
        "tenant_id": next(iter(tenant_ids)),
        "allowed_purposes": allowed_purposes,
    }


def can_release(subject, asset, action, destination, purpose):
    if not subject.authenticated:
        return False

    if asset.classification_status != "APPROVED":
        return False

    if not clearance_policy.permits(subject, asset.level, asset.compartments):
        return False

    if not tenant_policy.permits(subject, asset.tenant_id):
        return False

    if purpose not in asset.allowed_purposes:
        return False

    if not resource_policy.permits(subject, asset, action):
        return False

    if not recipient_policy.permits(asset, destination, action, purpose):
        return False

    return True
```

### Limitations of the example

- `max(...)` applies only to **the same confidentiality hierarchy** and does not account for new sensitivity from inference; the output may need **escalation** after review.
- `set.intersection(...)` is a conservative example for purposes across multiple sources. Proper rules must reflect policy and legal relationships, not necessarily simple set intersection in every system.
- Merged `compartments` do not mean everyone authorized in both projects is allowed to JOIN the two sources. Combination policies must be explicitly checked before producing output.
- A `PROVISIONAL` label **is not an approved state for broad sharing**. Only after assessment/approval is `APPROVED` granted for a specific scope.
- Attributes `tenant_id`, `classification`, and `purpose` must come from authoritative sources; never trust values submitted by clients.
- Production must also handle permission changes between check and use, cache limits, metadata/PDP failures, auditing, and direct object access paths.

## 12. How do labels flow through data maps and egress points?

Label hierarchy must appear at **every place that can change recipients or access scope**: UI, APIs, file exports, webhooks, message brokers, ETL, analytics, AI, logs, and backups.

```mermaid
flowchart LR
  SRC["Labeled data source / record / field"] --> MIN["Minimize / filter / project"]
  MIN --> TRANS["Transform / derive"]
  TRANS --> META["Attach source lineage and output label"]
  META --> PDP{"PDP: label + scope + purpose + action + destination?"}
  PDP -- "Deny / review" --> STOP["Block export or maintain controls"]
  PDP -- "Allow" --> PEP["PEP at API/job/event/export"]
  PEP --> DEST["Approved recipient / processor"]
  PEP -. "Minimal audit metadata" .-> LOG["Sanitized logs and traces"]
  DEST --> LIFE["Retention, permissions, copies, and deletion"]
```

An API may fetch a `RESTRICTED` object, build a response containing only `verification_status`, and deliver it to an authorized partner. The **response** and purpose must be assessed; do not send the full ID image hoping the partner ignores the extra part. Conversely, if the backend returns full identity info and the frontend merely hides it visually, **the egress point has already been bypassed with original data**.

### Encryption does not replace labels and purpose

HTTPS/TLS or encryption at rest protects data in certain stages, but does not answer who may decrypt, whether it may be used for a new purpose, or whether a copy may be kept in a BI system. Label hierarchy must tie into **authorization decisions and data minimization measures**.

## 13. Label hierarchy and data minimization

**Raising a label** is not the only way to reduce risk. If a receiving team only needs two fields, **minimize the data** instead of requesting broader permissions across the entire source.

| Purpose | Available data | Reasonable minimal output | Role of label |
| --- | --- | --- | --- |
| Send delivery notification | Full customer profile | Appropriate delivery address, order ID, message content | Prevent sending ID documents to notification provider |
| View verification status | Scan file, OCR text, and status | Case ID, verified status | Scan keeps high label; status version assessed separately |
| Support performance report | Tickets, files, contact info | Ticket counts by time/group | Check aggregation, small groups, and export rights |
| Application error diagnostics | Request body, token, user ID | Correlation ID, error code, timestamp | Do not log raw sensitive data; protect logs by content |
| RAG returning help answers | Thousands of documents across tenants | Authorized chunks needed for the question | Filter source permissions before retrieval and keep chunk labels |
| Authorization testing | Production records | Synthetic identities, low-risk synthetic data | Do not downgrade production copies just because environment changed |

Minimization must happen **before data leaves the trust boundary**. Masking in the destination UI does not erase raw input already received by a processor. Redaction must genuinely remove content from the export, including text layers, metadata, and embedded objects where relevant.

### When combining data increases risk

An aggregation report may reduce detail, yet JOINing an identity table can increase risk. Therefore:

- Inspect **actual source fields**, not just dataset names.
- Verify constraints on purpose, tenant, and consent/lawful basis under applicable rules.
- Evaluate output content and inferences possible from the output.
- Restrict filters/exports and combined queries that can reveal small groups.
- Record transform/model versions to re-evaluate when outputs change.

## 14. Labels, retention, and data deletion

A common misconception is "`RESTRICTED` must be kept the longest" or "`PUBLIC` can be kept indefinitely." **Confidentiality labels do not determine retention.** Retention periods depend on purpose, obligations, defined business needs, end triggers, and approved policies.

A governance record should track:

- **Active purpose and contact points:** activity ID, business owner, data owner.
- **Start and end triggers:** request completion, transaction closure, end of relevant obligations.
- **Retention policy reference:** which rule applies to source data and each derived copy.
- **Related copies:** logs, caches, OCR, search indexes, reports, backups, processors/subprocessors.
- **Deletion and restore permissions:** who can execute, verification mechanism, valid exceptions.
- **Impact of label changes:** permission shifts, export limits, recipient changes; retention only changes with corresponding rationale/policy.

When source data is deleted or modified, systems must trace lineage to identify derived assets to delete, update, restrict, or continue retaining under valid obligations. Do not claim all copies are deleted immediately if backups have separate schedules or downloaded files are outside direct recall capability.

### Post-restore mechanism

Backups can restore original data or old labels. Restore runbooks must **re-apply classification, permission, deletion, and retention decisions** that changed after the snapshot timestamp. Data that was revoked or validly deleted per policy must not reappear on a public endpoint just because of a backup restore.

## 15. Label hierarchy for logs, backups, and test environments

### Logs and telemetry

Logs may contain IDs, queries, cookies, tokens, file paths, OCR text, request bodies, or prompts. An `INTERNAL` log must not keep a low label if its actual content contains `RESTRICTED` data. Best practices:

- Strip payloads/secrets at the source before sending to collectors.
- Record sufficient audit metadata, such as protected actor ID, resource ID, action, policy version, decision, and timestamp.
- Classify logs by potentially present content, recipients, and linkability.
- Restrict operations team access, log retention, and export capabilities of monitoring providers.
- Test error paths, debug mode, retries, and tracing because they commonly capture overlooked data.

### Backups, snapshots, and archives

Backups are **copies** and must carry controls commensurate with source content. Encryption, key management, restore/download rights, storage region, retention, and policy-driven deletion capabilities must be checked. A label only has value if there are **enforced permissions** on the backup store, not merely a catalog tag.

### Test/staging and synthetic data

Moving a `RESTRICTED` table from production to staging does not make the data `INTERNAL`. The environment may involve different staff and vendors, so purpose and egress points must be evaluated separately. Prefer **synthetic data** with appropriate schema, business conditions, and distributions; if using transformed production versions, assess re-identifiability and remaining mapping tables.

### Processors/subprocessors

When sharing data with SaaS, OCR, AI, or monitoring tools, link labels and purposes with **actual recipients, minimal data, processing region, support access, retention, logs, and deletion**. Vendor certifications do not prove every flow is approved; contracts and technical evidence must match the specific processing activity.

## 16. Labels in RAG, embeddings, and AI-generated content

A RAG application may turn `RESTRICTED` documents into chunks and embeddings. If chunks lose their labels, the retrieval engine may return content even though the user lacks permission on the original document.

### Label propagation and pre-retrieval filtering

```mermaid
flowchart TD
  DOC["Source document: label, owner, tenant, ACL, purpose"] --> CHUNK["Chunking / embedding"]
  CHUNK --> INDEX["Index: source ID, version, label, ACL, and scope"]
  USER["User + workflow"] --> QUERY["Query / retrieval request"]
  QUERY --> CHECK["Authenticate and check tenant/purpose"]
  INDEX --> FILTER["Filter chunks and verify source permissions"]
  CHECK --> FILTER
  FILTER --> CONTEXT["Only authorized content enters prompt"]
  CONTEXT --> MODEL["Model generates answer"]
  MODEL --> OUTPUT["Assess output, citations, and cache"]
  OUTPUT --> AUDIT["Audit metadata / retention / deletion handling"]
```

A user with `RESTRICTED` clearance who is not assigned to a ticket must still not see chunks from that ticket. **Filter by tenant/ACL/purpose before putting content into the prompt**; prompt instructions cannot replace access control.

### Labels for answers and caches

AI answers can retain or infer sensitive information from multiple sources. Do not auto-assign `PUBLIC` because the content was rewritten by a model. When caching outputs, bind user/tenant scope, sources, policy version, and expiration conditions; a cache key based solely on the question could expose Person A's content to Person B.

When a document is relabeled, has permissions revoked, or is deleted, related chunks, embeddings, snippets, summaries, and caches must be invalidated/reindexed via lineage. Vectors are not automatically anonymous data and must be assessed for inference, querying, or re-identification in context.

### Data sent to AI providers

A model call can be an **egress point** to a processor or external recipient. Before sending, verify purpose, input types, storage and training/service-improvement terms, subprocessors, processing regions, and deletion capability. Labels are only **one condition** of the decision; minimization and recipient policies must be applied.

## 17. Process for building and operating label hierarchy

A feasible implementation process includes:

1. **Define scope:** data groups, processes, systems, legal and business boundaries that apply.
2. **Define tiers:** recognition criteria, exposure impact, controls, and clear examples; avoid ambiguous names.
3. **Design additional attributes:** tenant, compartments, data category, purpose, action, processing location, retention.
4. **Assign authority:** who labels, reviews, downgrades, approves exports, and handles exceptions.
5. **Register taxonomy versions:** stable label codes, migration, and cross-system compatibility.
6. **Populate labels in inventory:** attach source, owner, fields/documents, label, and assessment state.
7. **Connect lineage/data map:** source → transform → output → egress points → processors/copies.
8. **Deploy PEPs:** APIs, jobs, queues, data warehouses, search, and file serving points must enforce permissions.
9. **Establish minimization:** field selection, masking/redaction, and export approval conditions.
10. **Test:** synthetic data with mixed labels/tenants, escalation/declassification cases, direct object access, and logs.
11. **Monitor:** mislabeling, missing labels, outputs lacking ACLs, schema/provider changes, data leaking into logs.
12. **Re-evaluate:** when purpose, data category, recipients, laws/policies, or technology change.

### Workflow for handling unlabeled data

Example governance states:

| Status | Meaning | Recommended handling |
| --- | --- | --- |
| `UNASSESSED` | Label not yet determined | Restrict sensitive sharing; schedule assessment |
| `DETECTED` | Scanner suggested data category/label | Verify context, confidence, source |
| `REVIEW_REQUIRED` | Conflict, missing evidence, or high risk | Do not auto-downgrade; require authorized reviewer |
| `APPROVED` | Valid labeling decision within scope | Enforce corresponding policy version |
| `DISPUTED` | Objection/discrepancy over label | Apply conservative interim controls and resolve conflict |
| `SUPERSEDED` | Old decision/version replaced | Migrate assets and update downstream |

These statuses are **not** tiers in the hierarchy, and one cannot order `REVIEW_REQUIRED < PUBLIC`. They form an independent assessment-state dimension.

## 18. Testing for label hierarchy

Test suites must combine allow and deny cases, rather than merely checking that a label appears in the UI.

| Scenario | Expected result |
| --- | --- |
| `CONFIDENTIAL` data bound to tenant A read by tenant B account | `DENY`, even with equivalent clearance |
| Project Alpha user reads same-tier Beta document | `DENY` if lacking Beta compartment |
| File combining `INTERNAL` and `RESTRICTED` without verified sensitivity reduction | Output does not auto-drop below `RESTRICTED` and other constraints must be assessed |
| JOIN two sources with different purpose/tenant | `DENY/REVIEW` if no combined processing basis exists |
| OCR output from ID document image | Maintain commensurate protection, do not auto-become `PUBLIC` |
| Short summary containing sensitive personal info | Evaluate actual content; label may remain high |
| PDF covered with drawn shapes while text layer retains ID number | Redaction test fails; do not downgrade |
| Aggregated report filterable down to a single-person group | Do not auto-publish; assess inference risk |
| Assigned user views masked version | `ALLOW_MASKED` if all conditions are met |
| Same user downloads raw file without export permission | `DENY` despite having viewed masked version |
| Missing label or unreadable source metadata | `REVIEW_REQUIRED/DENY` on risky channels, do not default to `PUBLIC` |
| API adds a sensitive field after schema upgrade | Contract test catches it; review label/field allowlist |
| Job sends logs containing tokens or identity documents | Sanitizer/log policy catches and blocks raw content from propagating |
| RAG returns chunk outside user's permissions | Blocked before prompt, do not leak snippet/citation |
| Source escalated while cache/downstream still serves old version | Invalidation/review policy, enforce proper access restrictions |
| New processor/subprocessor receives sensitive documents | Review data, contract, purpose, and destination before opening egress |
| Properly redacted report of approved version | `ALLOW` to right recipients and sharing scope |
| Backup restore revives old labels/ACLs | Must re-apply current classification/permissions and process deletions |
| Data past retention yet at high tier | Process retention/deletion per policy, do not keep forever because of label |
| Public yet mission-critical data tampered with | Detected via separate integrity/write-audit controls, not confidentiality alone |

### Policy quality metrics

- Percentage of assets with level, version, owner, review state, and assignment rationale.
- Percentage of sensitive schemas/fields labeled and checked on change.
- Percentage of derived assets with lineage and inheritance/re-evaluation policies.
- Number of egress points, queries, or jobs using labels while ignoring purpose/tenant.
- Percentage of `REVIEW_REQUIRED` data resolved and turnaround time.
- Number of unapproved downgrades or missing export verification evidence.
- Percentage of logs/backups/tests/AI indexes inventoried and classified accordingly.
- Number of test runs catching wrong labels or ACLs returned.

Measurements help track coverage but **do not replace actual content verification** and risk evaluation. Populating `APPROVED` in the catalog does not prove permissions are enforced at APIs or storage.

## 19. Common pitfalls

1. **Creating only a label enum:** lacking descriptions, criteria, owners, and unified enforcement policy.
2. **Using numeric rank for all conditions:** ignoring compartments, tenants, purposes, and recipient constraints.
3. **Letting high-clearance users read everything:** forgetting need-to-know, business relationships, and action permissions.
4. **Treating unlabeled as `PUBLIC`:** metadata loss opens wider sharing.
5. **Auto-downgrading after OCR, translation, summary, or embedding:** outputs can still retain and infer source info.
6. **Downgrading the original when only a redacted copy is safe:** breaks protection on the source and other copies.
7. **Masking only in the frontend:** API responses, other exports, and logs still contain raw data.
8. **Forgetting file metadata:** comments, text layers, thumbnails, or embedded files contain uncleaned data.
9. **Using labels as retention:** keeping data too long or improperly deleting data still needed for purposes/obligations.
10. **Failing to propagate labels through ETL, events, and RAG:** outputs lose ACLs and become leak paths.
11. **Ignoring labels in backups/tests:** restores or staging copies expose data improperly.
12. **Merging multiple projects/tenants by raising the label:** still violates sharing scope and purpose.
13. **Trusting client-supplied metadata:** callers alter `classification`, `tenant_id`, or `purpose` to bypass access control.
14. **Lacking version management:** data was labeled under an old scale whose meaning changed in a new policy.
15. **Using vendor certifications instead of flow checks:** not knowing what the processor receives, logs, retains, or sends to subprocessors.
16. **Calling security labels criticality levels:** missing integrity, availability, and recovery controls.

## 20. Comprehensive practical exercise

A company builds a support and sales platform with these assets:

- **A — Public guide documents:** content approved for publication.
- **B — Support tickets:** contains case ID, status, and customer conversation content.
- **C — Identity document images:** collected only during a special verification process.
- **D — OCR text:** extracted from C for staff review.
- **E — `verification_status`:** reflects only the verification outcome for business systems.
- **F — Ticket count report:** aggregated weekly; supports filtering by customer.
- **G — `rag_chunks` and `embeddings`:** created from B/C, currently missing labels and tenant metadata.
- **H — Logs and test environment:** currently storing raw API payloads and a copy of the production database.

The system uses two projects, Alpha/Beta, and has multiple tenants. Alpha staff are assigned Alpha tickets. A partner needs only the verification status, while the BI team needs weekly ticket counts.

### Tasks

1. Propose a label scale and assign **provisional labels** to A–H, explaining where evaluation is needed instead of picking a low tier.
2. Explain how to propagate level, compartment, tenant, purpose, and permissions when creating D, E, F, G.
3. Design **minimal egress points** for the partner receiving E and dashboard F.
4. Describe when an export copy may be considered for downgrade after redaction or aggregation, along with required evidence.
5. Write at least three negative tests and two positive tests; define handling when source C is escalated or deleted.
6. Explain why C's label and `MISSION_CRITICAL` cannot be collapsed into a single rank.

### Suggested answer key

| Asset | Proposed assessment direction | Controls to implement |
| --- | --- | --- |
| **A** | `PUBLIC` if exact approved release version | Release governance, avoid hidden internal metadata |
| **B** | Usually needs internal/more restricted scope depending on ticket content | Authorize by ticket, tenant, purpose, minimize fields |
| **C** | Potentially `RESTRICTED` due to sensitive identifiers | Original view permission, separate export, OCR processor, retention |
| **D** | Keep protection commensurate with C since OCR retains identifiers | Attach source ID, tenant, ACL, delete outputs and logs |
| **E** | Lower-detail output yet still case-related | Share only request ID and status; review export rights/labels |
| **F** | May suit a lower label if safely aggregated and approved | Block small-group/re-identification filters, control recipients |
| **G** | Do not auto-downgrade since chunks/vectors; missing ACLs is a risk | `REVIEW_REQUIRED`, attach source, tenant, label; filter before RAG |
| **H** | Logs/tests may hold high-tier data/secrets | Prevent raw logs, remediate existing data, prefer synthetic tests |

**Negative tests:** Alpha staff reading Beta ticket; masked-view user downloading raw C; RAG injecting cross-tenant chunk into prompt; logs sending tokens to monitoring. **Positive tests:** assigned staff viewing permitted ticket fields; approved partner receiving E without document numbers; aggregated F report released only after inference checks and approval.

When C is escalated or deleted, trace lineage to D, E, G, caches, logs, processors, and backups. Do not assume all derived items are deleted immediately or all must be kept: evaluate individual purpose/retention and applicable obligations. Do not allow data to remain retrievable via chunks or old exports if current permissions forbid it.

**Why separate mission-critical?** A dataset can be public yet critical for checkout; an identity file can be highly sensitive yet not a real-time transaction input. Confidentiality labels and criticality serve **different protection decisions**.

## Key takeaways

**Label hierarchy is a system of relationships and rules among data protection levels, not merely a list of label names.** A confidentiality scale may follow an order such as `PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED`, yet with compartments, tenants, purposes, and sharing conditions, the relation may be a **partial order** and permissions cannot be decided by a single rank. Source assets, derived copies, egress points, logs, backups, tests, and AI/RAG data all require labels, lineage, and enforced controls. Only downgrade exports after verified transformation and evidence-backed approval; retention and deletion must follow separately defined purposes, obligations, and lifecycles.
