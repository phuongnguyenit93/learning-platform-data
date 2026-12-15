# Default label

## 1. What is a default label and why is it important?

A **default label** is a protection label assigned by a system or workflow **according to a predefined policy** when a new data asset appears, lacks a reliable specific classification result, or requires a consistent starting level of protection. In **manual classification**, default labels help data creators, data owners, and reviewers know how a document must be managed **before a formal classification decision is made**.

For example, an employee uploads an uninspected PDF. Policy may assign a default label of **INTERNAL** or **CONFIDENTIAL** depending on the workspace and document type, while setting status **REVIEW_REQUIRED** if the PDF is going to be shared externally. While unreviewed, the absence of a label must never be automatically interpreted as permission to publish to everyone.

The **"Default label"** lesson belongs to the **Manual classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing classification and data minimization policies from inventory and sensitivity labeling to defining purpose and sharing scope; learners practice masking, collection limits, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle. Consequently, this lesson covers more than picking a label name: the core focus is **choosing sensible defaults, verifying, enforcing, and changing labels under control**.

After this lesson, learners can:

1. Distinguish **default label**, **confirmed label**, **effective protection label**, and **pending-classification status**.
2. Set default labels by **source, data category, environment, purpose, and impact level**, rather than picking the same label for every system.
3. Design rules for **inheritance, escalation, downgrade requests, exceptions, and manual approval**.
4. Use default labels to protect unassessed data without mistaking them for processing grounds or access permissions.
5. Synchronize labels across files, databases, APIs, messages, indexes, logs, copies, backups, and test environments.
6. Design checklists, metadata, tests, and metrics to measure label coverage and drift.

## 2. Four concepts that must be separated

One should not store only a single field `label: INTERNAL` and conclude that the asset has been inspected. In governance, it is necessary to know **where that label came from** and **how far the decision has progressed**.

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Default label** | When not enough is known about content yet, what starting protection does policy require? | CONFIDENTIAL by default for new customer records |
| **Proposed label** | Which label did the creator, tool, or reviewer suggest? | INTERNAL selected by the creator |
| **Approved/confirmed label** | Which label was confirmed by an authorized person or delegated rule? | RESTRICTED for files containing health records |
| **Effective protection label** | When enforcing permissions right now, which protection level must the system apply? | RESTRICTED while a downgrade request is incomplete |
| **Classification status** | Is the classification decision complete or awaiting inspection? | UNCLASSIFIED, DEFAULTED, REVIEW_REQUIRED, APPROVED |

**Default label is not synonymous with approved label.** A new document carrying the default label CONFIDENTIAL may not have had each field or appendix checked. It is protected under initial policy, not yet possessing a final conclusion about all information types inside.

**An "unclassified" status is not a low protection level.** An organization may store `classification_status=UNCLASSIFIED` yet enforce `effective_label=CONFIDENTIAL` and block external exports until reviewed. If UNKNOWN/REVIEW_REQUIRED labels are shown in the UI, clarify that these are **workflow statuses or supplementary flags**, not necessarily positions on the PUBLIC–RESTRICTED scale.

### 2.1. Labels are not data-processing licenses

A label answers **"at what level must the information be protected?"** rather than **"is using the data for this purpose permitted?"** For instance, personal data labeled INTERNAL still requires an appropriate purpose, processing conditions, recipient restrictions, and retention duration. A data owner's signature on a label cannot replace legal obligations or individual consent when those conditions are required.

Similarly, a user permitted to open a RESTRICTED document for a valid task is not allowed to copy it into chat, BI, or AI tools at will. **Classification, processing authorization, and access-time authentication/authorization** are related yet independent decisions.

## 3. Why does a sensible default reduce risk?

In practice, new content appears faster than humans can review every object. Default labels establish an **initial protection tier** so unlabeled files do not fall into a gap:

- **Preventing unintended publication:** new folders, attachments, or exports are not created with public sharing permissions merely because they lack labels.
- **Increasing consistency:** documents of the same business function receive the same temporary protection before accountable personnel verify them.
- **Guiding creators:** UI displays the starting label and warns when selecting external sharing or adding recipients.
- **Triggering controls:** IAM, DLP, download policies, retention, and review workflows can apply right from ingestion.
- **Providing evidence:** records show which policy the asset started with, who changed the label, when, and why.
- **Lowering incident cost:** fewer objects are exported in an unknown-label state; assets pending review are easier to isolate.

However, a default that is **too low** risks data exposure before detection, while a default that is **too high** for everything causes users to constantly request downgrades, look for workarounds, or bypass workflows. The goal is a **well-founded cautious protective default**, paired with inspection and context-based adjustment.

### 3.1. No universal default label

One cannot conclude that every organization must pick INTERNAL or RESTRICTED as default. Content prepared for publication, healthcare repositories, operational logs, aggregate report files, and test data carry **different risks and obligations**.

Policy must specify the **unit of application**: whole organization, data domain, application, workspace, file type, source, or field group. Where multiple rules exist, **precedence order and conflict resolution** must be defined so users cannot exploit channels with weaker defaults.

## 4. Sample label scale and the place of default labels

An organization may select the illustrative scale below. Names and tiers are **internal conventions for learning**, not default legal categories.

| Tier | Label | Short description | Example | Typical protective behavior |
| --- | --- | --- | --- | --- |
| **L0** | PUBLIC | Content approved for publication | Approved public user guide | Control publication permissions and integrity |
| **L1** | INTERNAL | Internal operations only; limited disclosure impact | Ordinary procedure docs | Organization accounts, internal permissions |
| **L2** | CONFIDENTIAL | Could cause significant harm if exposed/altered/misused | Unpublished contracts, customer contact data | Task-based permissions, export and sharing restrictions |
| **L3** | RESTRICTED | Likely to cause very severe consequences | Active secrets, many especially sensitive records | Strict least privilege, copy controls |

**PUBLIC should not mean "no protection needed."** An already public product announcement still needs protection against unauthorized edits and publication permission management. Meanwhile, INTERNAL does not imply data is not personal data. Supplementary data-category labels such as `personal_data`, `secret`, `health_context`, or `financial` may be needed to trigger controls independent of the L0–L3 scale.

### 4.1. Context-based default policy examples

| Source/activity | Illustrative default label | Initial status | Conditions before expanding sharing |
| --- | --- | --- | --- |
| **Document draft in internal workspace** | INTERNAL | DEFAULTED | Review content and metadata if moving externally |
| **Customer support ticket** | CONFIDENTIAL | DEFAULTED or REVIEW_REQUIRED | Inspect personal data, attachments, and exact recipients |
| **Medical record linked to individual** | RESTRICTED | DEFAULTED | Meet processing conditions and per-record permissions; review on purpose change |
| **Production transaction data store** | CONFIDENTIAL, upgradable by integrity/availability impact | DEFAULTED | Granular field classification, access flows, and source labels |
| **Secret records or credential vault** | RESTRICTED per sample policy | DEFAULTED | Access only via approved secret-management workflows |
| **Uninspected externally uploaded document** | Temporary CONFIDENTIAL, no public sharing | REVIEW_REQUIRED if release needed | Inspect file, content/metadata, and authority |
| **Redacted and approved release copy** | PUBLIC for the **approved derived copy** | APPROVED | Test that no sensitive info/unneeded metadata remains |
| **Synthetic test data with clear provenance** | INTERNAL or level appropriate to environment | DEFAULTED | Verify no live secrets or real data exist |

These are **examples**, not automatic mandatory floors for every data type at every company. If a record carries legal/contractual constraints or greater consequences, the policy approved for that case must apply. Nor should data labeled "synthetic" automatically be deemed safe if actually drawn from production records.

### 4.2. Default labels must accompany safe actions

If the system cannot determine a label due to registry loss, missing policy, or untrusted source, proper handling is not "let it through because it's unknown." One can apply **effective protection matching temporary risk, block external exports, require review, and record rationale**. Yet a processing deadline is needed so queues do not become indefinite sensitive data stores.

## 5. Which sources have authority to decide default labels?

Label sources can include organizational policy, business-domain policy, data catalogs, source labels, and creator selections. They hold **different levels of reliability and authority**.

| Source | What can it be used for? | What must not be auto-inferred? |
| --- | --- | --- |
| **Approved policy registry** | Define floor tier, default label, permitted actions | That an old policy still applies after data/purpose changes |
| **Data owner of source asset** | Approve labels and scope within delegated authority | That owner can waive legal obligations or accept all risks |
| **Verified source label** | Supply starting label for copies/inherited flows | That derived copy auto-downgrades because format changed |
| **File or message creator** | Declare purpose, propose label, recognize content | That client-sent `public` is an effective publication right |
| **Automated classifier** | Propose categories, detect signals needing escalation | That high confidence is sufficient evidence to downgrade or publish Public |
| **Folder/bucket/topic** | Provide context and storage boundaries | That channel name always reflects inner content |
| **Authorized reviewer** | Confirm labels, handle exceptions per workflow | Authority to downgrade any asset, for any recipient, for any purpose |

### 5.1. Separating UI suggestions from real decisions

When a UI creating a new document pre-fills `INTERNAL`, that may simply be an **input suggestion**. Before writing to the catalog and granting permissions, the system must attach source `default_policy`, `user_proposed`, or `owner_approved`, record policy version, and apply corresponding controls. Users must not type the string `RESTRICTED` into metadata to self-prove access to that tier.

### 5.2. Resolving conflicts between defaults

If a workspace defaults to INTERNAL while a copy is created from a RESTRICTED source asset, **never let the destination's default weaken the source label**. When the system receives a file of unknown origin and the UI suggests PUBLIC, the unknown-content policy must still apply until a valid assessment occurs.

Numerical priority `max(label)` should not be used blindly in every case: certain **category tags** may mandate specific measures (e.g., secrets never enter logs) even when the overall label matches another asset. Furthermore, a transformed copy may be considered for **separate downgrading** when sufficient evidence and proper authority exist, rather than being locked forever at the original's tier.

## 6. Label inheritance, escalation, and downgrading

To design consistent rules, events creating new objects must be described:

| Situation | Default behavior | Conditions to change label |
| --- | --- | --- |
| **Create brand-new file** | Assign default per space/content type | Review per actual purpose and data categories |
| **Exact copy of file or record** | Inherit source label at least until assessed | Do not auto-downgrade for changing bucket/name/format |
| **Put data into message/API** | Retain label matching source payload and field tags | Producer picks minimal DTO; consumer verifies scope |
| **Join multiple sources** | Consider most severe impact and new inference potential | Data owner/reviewer assesses combined asset |
| **Split document or fields** | Keep cautious label for split copy | Inspect remainder, metadata, lineage |
| **Redaction or aggregation** | Create derived asset with temporary inherited label | Prove sensitive info was appropriately removed and approve new label |
| **Change content/version** | Do not assume old decision applies to all versions | Re-scan/reassess if change is meaningful |
| **Transfer to third party** | Block if sharing conditions or permissions are missing | Review purpose, recipients, duration, and applicable obligations |
| **Detect secret or special data** | Temporarily raise protection, limit sharing | Verify impact; handle incident/conditions per policy |

### 6.1. Distinguishing "temporary protection escalation" from "final label"

A sensitive-info detector can immediately **block exports and raise the effective label** per policy to reduce risk. Yet if the detection is wrong, a reviewer workflow is needed to confirm and adjust it. Automated detector outputs should not make legal decisions, nor should an unauthorized person's "false positive" feedback open public access.

### 6.2. Approved downgrades require exact unit and scope

Suppose a RESTRICTED document has a release copy produced with customer info deleted. If inspecting the release copy shows it no longer discloses protected information and the data owner or authorized person permits sharing, **only that specific derived copy** may carry a lower label. The original and other copies retain their respective labels, permissions, and retention.

Verification conditions may cover text layers, comments, hidden properties, OCR, images, embedded files, small statistical groups, and external data linkage potential. **UI masking or pseudonymization alone is insufficient to deem data anonymous.**

## 7. Manual classification workflow starting from a default label

A practical flow requires points for **identification, temporary labeling, verification, approval, enforcement, and review**.

~~~mermaid
flowchart TD
    A[Create or receive data asset] --> B[Identify owner, source, purpose, and asset type]
    B --> C[Apply default label from trusted policy]
    C --> D[Apply temporary protection permissions and log provenance]
    D --> E{Content/purpose basis sufficient?}
    E -->|Not yet| F[REVIEW_REQUIRED, limit sharing]
    F --> G[Reviewer inspects data and minimal metadata]
    E -->|Clear| H[Reconcile label, impact, and scope]
    G --> H
    H --> I{Keep, escalate, or request downgrade?}
    I -->|Keep or escalate per policy| J[Confirm or apply delegated rule]
    I -->|Downgrade or external share| K[Verify transformation and authorized approval]
    K --> L{Mandatory conditions met?}
    L -->|No| F
    L -->|Yes| J
    J --> M[Record approved label, version, and rationale]
    M --> N[Sync IAM, API, index, message, retention]
    N --> O[Verify permissions, logs, and copies]
    O --> P[Reassess when content/purpose/recipients change]
~~~

### Step 1 – Identify asset and assign default

The data steward or inventory system captures asset ID, data category, source, environment, owner, intended recipients, and purpose. Policy can auto-assign a default label. If info is missing or source is unclear, set a **verification needed** flag and do not grant permissions beyond safe bounds.

### Step 2 – Let data creator verify

The UI should display readable label names, e.g., "Confidential: viewable only by assigned personnel," alongside the **reason for the default**. The creator can propose a stricter label or report that the data contains additional sensitive fields. To downgrade, the UI requires purpose, recipients, and appropriate evidence; never place a "Make Public" button that lets users skip the workflow.

### Step 3 – Review by need and risk

Daily manual review for every record is unnecessary if an approved policy permits a steady flow. Yet **new purposes, uncheckable files, downgrades, external sharing, emerging sensitive data, or source conflicts** require review per rules. Reviewers may only view data needed for the decision within permission bounds.

### Step 4 – Record traceable decision

Outputs include **asset ID/version, before/after labels, default label and source, decision maker, role, rationale, purpose, scope, timestamp, conditions, and evidence references**. For changes restricting sharing, note which channels/recipients are affected. Never copy raw sensitive data into tickets as proof.

### Step 5 – Enforce before opening permissions

When an authorized party approves a new label, engineering must verify that ACLs, field projections, search/indexes, file links, queues, and consumers are synced. **A catalog record saying PUBLIC while object storage still publicly exposes the original file holding sensitive data** is a governance failure, even though Approve was clicked properly.

### Step 6 – Reassess upon change

Labels are confirmed per **version and scope**. When documents alter content, add attachments, join sources, add recipients, move to SaaS, or change retention, one must check whether the old decision still applies. Do not rely on "already reviewed once" to skip new data.

## 8. Decision matrix for manual classifiers

| Situation | Current label | User proposes | Safe decision |
| --- | --- | --- | --- |
| New document in ordinary internal workspace | Default INTERNAL | Keep INTERNAL | Confirm once sufficient basis exists; continue internal permissions |
| Ticket holding customer contact numbers | Default CONFIDENTIAL | INTERNAL | Keep protection; require rationale and review if wanting to downgrade |
| Unreadable PDF prepared for public release | Default CONFIDENTIAL | PUBLIC | Block release; require additional inspection |
| Photo prepared for posting yet still has GPS EXIF | Default INTERNAL | PUBLIC | Create release copy stripped of GPS; inspect and approve separately |
| Aggregate table from sensitive records | Inherited temporary RESTRICTED | INTERNAL | Verify small groups, re-identifiability, recipient scope |
| Secret store/file with active API token | Default RESTRICTED or detection-escalated | INTERNAL | Do not downgrade via normal proposal; handle secret and permissions |
| Guide having passed publication workflow | Approved PUBLIC for release copy | Keep PUBLIC | Maintain integrity; reassess on version change |
| Event from Confidential data system to default-INTERNAL broker | Source CONFIDENTIAL | Topic's INTERNAL | Keep protection per source/payload; inspect schema and consumers |

**A default label is a starting point, not a ceiling.** When a data type proves more sensitive than expected, policy must enable timely protection escalation. When evidence shows data is genuinely less sensitive, policy must provide a valid downgrade path so unreasonable barriers are avoided.

## 9. Metadata record describing a default label

An illustrative YAML example helps separate **default, proposed, confirmed, and effective permissions**. Real customer content should not be stored inside governance metadata.

~~~yaml
asset_id: support.attachment-204
asset_version: 3
source_system: customer-support-platform
content_kind: user_uploaded_pdf
data_owner: customer-support-data-owner
data_steward: support-domain-steward
technical_owner: support-engineering
purpose_id: resolve_support_case
classification:
  policy_id: support-content-classification-v2
  taxonomy_version: 3
  default_label: CONFIDENTIAL
  default_source: approved-support-ingestion-policy
  inherited_label: null
  proposed_label: INTERNAL
  proposed_by: uploader
  approved_label: null
  status: REVIEW_REQUIRED
  effective_protection_label: CONFIDENTIAL
  reason_codes:
    - external_release_requested
    - attachment_metadata_not_fully_verified
  evidence_refs:
    - support-attachment-scan-ref
    - support-data-purpose-review-ref
review:
  assigned_role: authorized-document-reviewer
  decision: null
  approval_ref: null
  restrict_external_sharing_until_approved: true
access_scope:
  tenant_ref: customer-support-tenant
  permitted_roles:
    - assigned-support-agent
  allowed_operations:
    - view_for_case_resolution
  bulk_export: false
storage_locations:
  - private-support-object-store
  - access-controlled-preview-store
  - approved-support-backup
log_policy: metadata_only
test_data_policy: synthetic_by_default
retention_rule_ref: approved-support-retention
deletion_workflow_ref: support-attachment-deletion
reassessment_triggers:
  - content_version_changed
  - new_recipient
  - public_release_requested
  - data_category_changed
  - retention_policy_changed
~~~

Identifiers such as `approved-support-retention` or `support-attachment-scan-ref` are merely **hypothetical references for learning**. `approved_label: null` means this asset **does not yet have a specific confirmed label** in the illustrative record; `proposed_label: INTERNAL` must not become public download permission. `effective_protection_label` expresses temporary protection, not a claim that all lawful processing conditions have been satisfied.

### 9.1. Minimum fields for audit

| Field | Meaning |
| --- | --- |
| `asset_id` + `asset_version` | Prevent applying old file's label decision to new version content |
| `default_label` + `default_source` | Know which policy applied the starting label |
| `proposed_label` + `proposed_by` | Distinguish user/model proposal from decision |
| `approved_label` + `approved_by_ref` | Trace person or rule authorized to confirm |
| `classification_status` | Know whether flow is pending, approved, or expired |
| `effective_label` | Protection level enforcement must apply at that point |
| `purpose_id` + `recipient_scope` | Avoid using labels instead of purpose and recipient limits |
| `retention_rule_ref` + `deletion_workflow_ref` | Bind lifecycle from the start |
| `evidence_refs` + `review_triggers` | View basis and reassessment conditions |

## 10. Pseudocode: applying defaults and handling label-change requests

The snippet below illustrates **separating labeling logic from downgrade authority**. It is not a production classifier or a source determining legal conditions.

~~~python
ORDER = {"PUBLIC": 0, "INTERNAL": 1, "CONFIDENTIAL": 2, "RESTRICTED": 3}

def stricter(*labels):
    valid = [x for x in labels if x in ORDER]
    if not valid:
        raise ValueError("No trusted classification label")
    return max(valid, key=lambda x: ORDER[x])

def start_classification(asset, context, trusted_policy):
    default = trusted_policy.default_for(
        data_domain=asset.domain,
        source=context.source,
        environment=context.environment,
    )
    if default not in ORDER:
        return {"status": "REVIEW_REQUIRED",
                "share_externally": False,
                "reason": "unknown_default"}

    inherited = asset.verified_source_label
    effective = stricter(default, inherited) if inherited else default
    return {
        "status": "DEFAULTED",
        "default_label": default,
        "default_policy_id": trusted_policy.id,
        "effective_label": effective,
        "share_externally": False,
    }

def request_label_change(asset, proposed, actor, policy):
    if proposed not in ORDER:
        return {"status": "REVIEW_REQUIRED", "reason": "unknown_label"}

    current = asset.effective_label
    if ORDER[proposed] >= ORDER[current]:
        # Protection can tighten immediately per approved rules;
        # final confirmation depends on policy and actual data.
        return policy.queue_or_apply_tightening(asset, proposed, actor)

    # Proposal to reduce protection does not self-grant permission.
    return {
        "status": "REVIEW_REQUIRED",
        "effective_label": current,
        "proposed_label": proposed,
        "requires": [
            "valid_authority",
            "current_asset_version",
            "scope_and_purpose_review",
            "evidence_for_downgrade_or_derivation",
        ],
    }

def activate_approved_label(asset, decision, trusted_review_service):
    if not trusted_review_service.is_authorized_decision(decision, asset):
        raise PermissionError("Invalid or out-of-scope approval")
    if decision.asset_version != asset.current_version:
        raise ValueError("Asset changed; reassessment required")
    if not trusted_review_service.required_conditions_met(decision):
        raise ValueError("Conditions not verified")
    return trusted_review_service.publish_policy_update(decision)
~~~

**Limitations of the example:** `start_classification` sets `share_externally: False` as a **temporary protective default of the example policy**, which does not mean every environment must forbid releasing every data type. For approved PUBLIC documents, publication flows can be automated per policy. Handling registry outages, multi-dimensional source labels, tenant changes, broker permissions, and propagation states must be implemented separately.

Moreover, **a higher label does not automatically allow recipients to process data**. Every access decision must still verify identity, purpose, tenant, record scope, and granted permissions. Never use a self-declared `label` value in a request as grounds to downgrade or grant access.

## 11. Where must default labels be enforced?

| Processing point | What can go wrong | Controls and verification |
| --- | --- | --- |
| **Document creation app** | User saves unlabeled file, later shares under open default | Auto-apply context default; UI displays status and share limits |
| **Database/schema** | New column holds personal info yet catalog lacks label | Domain default, schema review, permissions, and data queries |
| **Object storage** | New bucket has public permissions or weaker label than content | Bucket policies, trusted-source tags, download permission tests |
| **API/DTO** | Returns whole entity even though consumer needs only a few fields | Field scope, record scope, server-side permissions, contract tests |
| **Message/broker** | Label header dropped; consumer trusts client label | Trusted schema/policy references, ACLs, and propagation tests |
| **BI/warehouse** | Copies sensitive columns into reports, forgets source label | Aggregate at source, lineage, review before downgrading |
| **Search/preview/OCR** | Indexes and thumbnails still show under old labels | Sync ACL/labels, test permissions after label change/deletion |
| **Logs/traces/error tracking** | Logs raw payloads, filenames, tokens, or sensitive info | Minimal event logging, proper masking/redaction, error-path checks |
| **Cache/queue/DLQ** | Temporary copies exceed permissions or live indefinitely | TTL/retention, reader limits, redrive under current policy |
| **Backup/snapshot** | Restores data with old labels/permissions or deleted data | Restore tests, re-apply permission changes and deletion requests |
| **Staging/test** | Copies production then labels INTERNAL because "just for testing" | Synthetic data by default, approved exceptions with expiration |
| **SaaS/partners** | Fails to carry labels or retention schedules to recipient | Data agreements, purpose, fields, permissions, retention schedules, and evidence |

### 11.1. Labels need not reside in the same field across all systems

A database may tag at catalog/schema level, files hold metadata/tags, messages carry headers or policy IDs, and APIs decide via data contracts. What matters is **a trusted linking mechanism enforcing consistent semantics**, not forcing every asset into identical technical attributes.

If a consumer does not support labels, **equivalent protection** must be defined (e.g., data partitioning, strict ACLs, and sharing agreements) or sensitive data must not flow through that path. Never treat a dropped header as a signal permitting unrestricted processing.

## 12. Default labels and data minimization

A RESTRICTED label does not itself solve over-collection or over-copying. Default labels must accompany design questions:

| Dimension | Question | Appropriate action |
| --- | --- | --- |
| **Collection** | Is purpose defined? Is full content needed? | Do not collect unneeded fields; accept only data serving the function |
| **Detail** | Need only result/boolean or raw value? | Return minimal attributes, reduce granularity |
| **Subjects** | Need all customers or only orders being handled? | Scope record permissions by task, tenant, time |
| **Recipients** | Do BI, logs, support, partners need raw data? | Aggregate, opaque references, masking, or split DTOs |
| **Copies** | Need extra file exports, search indexes, staging snapshots? | Block surplus copies; label and control necessary ones |
| **Lifecycle** | When do purpose and retention obligations end? | Specific retention, TTL, deletion/de-identification, and evidence |

### 12.1. Example: support system receiving ID document photos

A customer sends an ID photo to resolve a specific request. The workspace defaults to INTERNAL, yet the photo content may hold identity data needing higher protection. A proper workflow:

1. **Apply cautious temporary protection** upon upload; do not let the file share under general chat channel defaults.
2. Check **purpose, permissions, and data level truly needed**: perhaps only verifying one attribute is needed without keeping the whole photo afterward.
3. Review to upgrade label upon identifying info type; only assigned staff can view.
4. Do not send photos to BI reports or logs; test data uses fake files.
5. Define retention/deletion schedules; handle thumbnails, OCR, search, temp files, and backups per policy.

**Example takeaway:** a workspace's default label is only a starting point, never an excuse to ignore actual content type and copy locations.

### 12.2. Overly strict defaults may not reduce collection

An application assigning RESTRICTED to all records yet still collecting addresses, dates of birth, chat logs, and full transaction histories "just in case" still carries large risk. Classification guides control selection; **business necessity and data minimization** decide which data **should not exist from the start**.

## 13. Retention and deletion when labels change

Labels can influence permission and protection requirements, yet **must not be used as the sole formula deciding retention duration**. CONFIDENTIAL data does not inherently need to be kept longer than INTERNAL; retention must follow purpose, record category, applicable obligations, and approved operational/recovery objectives.

| Location/copy | Issue when changing label | Control measure |
| --- | --- | --- |
| **Source file** | Label increased yet old links remain valid | Revoke/expire links and update effective permissions |
| **Search index/preview** | Snippets still visible to former viewers | Sync ACLs, delete/invalidate caches |
| **Analytics/AI/embeddings** | Summaries or vectors retain source info | Assess derived label, purpose, recipients, and lifecycle |
| **Downloaded export files** | Files left central control | Record recipient scope, apply policy, and handle incidents if needed |
| **Queue/DLQ** | Old messages keep expired label/policy | Retention, redrive checking current policy |
| **Logs** | Sensitive values inside error metadata | Stop surplus logging; handle emitted copies per workflow |
| **Backup/version history** | Restore can resurrect old labels and permissions | Check/re-apply label changes, deletions, permission revocations |
| **Staging/test** | Old production copies improperly labeled | Synthetic data, inventory exceptions, and TTL |

### 13.1. Data deletion does not mean deleting only the label

Upon a valid deletion request or retention expiration, changing a label to `DELETED` without processing actual records/files **is not data deletion**. Sources, copies, caches, indexes, derived files, queues, exports, and partners must be identified. Where immutable backups do not permit immediate individual deletion, apply expiration policies, restrict restore permissions, and run workflows preventing resurrection of deleted data post-restore.

### 13.2. Do not downgrade labels merely because files are old

A document's age does not automatically reduce disclosure risk or protection obligations. A document may be declassified or approved for release per workflow, yet decisions must rely on **content, impact, recipients, timing, and applicable obligations**, rather than auto-switching to PUBLIC after one year.

## 14. Enforcing and testing default label policies

To verify the workflow does not exist only on paper, build **positive-path and negative-path test cases**:

| Case | Expected outcome |
| --- | --- |
| New unlabeled document in internal workspace | Receives policy default, records source, and applies appropriate ACL |
| User edits default label to PUBLIC | Does not auto-open permissions without sufficient approval |
| Copy RESTRICTED file to default-INTERNAL workspace | Source label and permissions are not auto-downgraded |
| Document has sensitive embedded parts/scan error | Needs review; not treated as "nothing detected" |
| Tool detects secret inside content | Temporary protection at appropriate tier; escalate for security handling as needed |
| Data owner approves separate redacted copy | Only inspected derived copy receives new label/scope |
| Policy registry unreachable | Does not default to external release or PUBLIC |
| Message through broker loses label header | Consumer uses trusted policy or rejects per rules |
| API returns cross-tenant data despite matching label | Denied by record- and tenant-level checks |
| Source label upgraded from INTERNAL to RESTRICTED | Search, preview, API, exports, and recipients handled per policy |
| Retention expires or valid deletion request arrives | Process source and derived copies; note valid backup exceptions explicitly |
| Restore backup predating label change | Re-apply new label, revoke permissions, and re-apply deletion requests before opening |
| Staging data labeled "test" yet holds live secrets | Identified and handled; test is not exempt from controls |

### 14.1. Governance metrics

| Metric | How to measure | Misinterpretation to avoid |
| --- | --- | --- |
| **Default coverage** | New assets with policy protective label / total newly discovered assets | Does not prove the label matches content |
| **Pending classification rate** | Assets overdue in DEFAULTED/REVIEW_REQUIRED / total objects needing review | Must split by risk tier, not just count |
| **Source label divergence** | Copies having weaker label than source without evidence | Must check whether derived copy was separately approved |
| **Unauthorized downgrade attempts** | Downgrade proposals lacking authority or unmet conditions | Do not assume all proposals are malicious; inspect UX and policy |
| **Propagation latency** | From label-change decision to downstream enforcement | High latency can create exposure windows |
| **Mislabeled releases** | Assets published despite unmet label/sharing conditions | Prioritize investigating failure path, not just fixing metadata |
| **Review override rate** | Rate of authorized personnel changing default/suggested labels | High rate may signal unsuitable defaults |
| **Verified deletion rate** | Verified requests at deletion-supporting points / total valid requests | Distinguish backups with expiration schedules or hold obligations |

100% default coverage can **mask risk** if every file gets labeled INTERNAL regardless of content, or labels are recorded yet unenforced in object storage. Metrics should accompany sample audits, negative authorization tests, and checks for out-of-catalog files/flows.

## 15. Roles and authority in manual classification

| Role | Typical responsibilities |
| --- | --- |
| **Data owner** | Confirm asset classification policy; approve downgrades/sharing within authority |
| **Data steward** | Manage inventory, taxonomy, domain defaults, evidence, and label quality |
| **Data creator** | Describe purpose, recognize content, propose label upgrades or fixes with basis |
| **Authorized reviewer** | Verify labels within asset scope, request additions, and escalate when needed |
| **Security** | Assess impact, detect secrets, control permissions, and risk exceptions |
| **Privacy/Legal** | Check processing conditions, purpose/sharing limits, and related obligations |
| **Engineering/Custodian** | Enforce policies, update labels, ACLs, logs, backups, tests, and deletion flows |
| **Business/Product owner** | Define needed outputs, minimal data, and outage impacts of protection |
| **Recipient/partner** | Respect usage scope, retention limits, and copy-handling requirements |

### 15.1. When is escalation required?

- User wants to **downgrade a label** to share publicly or send to a new partner.
- Asset shows signs of special personal data, secrets, merged datasets, or inference risk.
- Multiple owners hold conflicting requirements for source data/derived outputs.
- Policies or label classifications conflict; unclear who has approval authority.
- Flow is already running in production yet **label source is unknown**, or label is discovered wrong.
- Exception requires lowering control levels or changing retention beyond creator's scope.

No response from an owner within the SLA **is not implied consent**. Queues need accountable owners, SLAs, and escalation paths while keeping temporary protection while waiting.

## 16. Common mistakes with default labels

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "No label means Public" | Sensitive files can be published before inspection | Apply safe default and review-needed status |
| "Default INTERNAL suffices for all sources" | Misses secrets, personal records, or sensitive data in free-form files | Domain/environment defaults, content inspection |
| "Everything must stay RESTRICTED forever" | Approval overload, hard to find valid info, encourages workarounds | Classify by impact; provide verified downgrade workflow |
| "Uploader choosing a label is enough" | Users may err or intentionally pick a low tier | Separate proposal and approval; weigh source/policy |
| "Public folder means every file inside is Public" | Files moved or pasted by mistake can leak | Check at sharing boundaries and label inheritance |
| "OCR/summaries are always less sensitive than originals" | Derived data still exposes info | Keep lineage; review output labels |
| "Screen masking downgraded the data" | Originals, indexes, and logs still store values | Separate derived copies; verify redaction and storage points |
| "Label is permission" | System skips checking recipient, tenant, purpose | IAM/ABAC per record and purpose |
| "Having backups allows keeping files indefinitely" | Copies increase exposure and hinder deletion handling | RPO/RTO, retention, and restore permissions per policy |
| "Test files need no labels" | Production snapshots can leak from staging | Synthetic data and explicit exception handling |
| "One-time label decision applies to all versions" | New content or embedded metadata gets missed | Reassess on version, source, purpose, and recipient changes |
| "Just showing the label in the catalog is enough" | APIs, search, or download links stay misconfigured | End-to-end enforcement testing and synchronization |

## 17. Case study exercise: designing default labels for a document system

**Context:** A company uses a shared document storage service for Marketing, Support, and Finance. All new files default to INTERNAL. The service also auto-generates thumbnails and OCR, pushes content into a search index, and keeps backups. Creators can change the label to PUBLIC right before sharing. Recently, these incidents occurred:

- **Document A:** product photo prepared for posting, containing GPS EXIF and employee name in metadata.
- **Document B:** PDF uploaded by a customer in a support ticket, containing ID photos and contact info.
- **Document C:** unpublished financial report moved from the Finance workspace to Marketing.
- **Document D:** monthly order-count statistics file aggregated from customer data; BI team wants to export it to SaaS.
- **Document E:** redacted release copy approved by the data owner; next time, staff replace the appendix and reuse the old public link.

The application stores only `label` and `updated_at`; it lacks approver info, purpose, lineage, or retention schedules for OCR/indexes.

### 17.1. Practice questions

1. Why is a service-wide default of INTERNAL insufficient? How can starting policies be configured per space/source?
2. How should Documents A–E be handled across default state, pending review, keep/upgrade/downgrade, or publication blocking?
3. Design at minimum **one metadata schema** separating default, proposed, approved, and effective labels.
4. Which cases require data owner, security, or privacy/legal? Why must creators not self-grant PUBLIC permissions?
5. Propose data-reduction measures for BI, search, thumbnails, OCR, logs, staging, and exports.
6. Upon label change or deletion request, which systems must receive updates and verify them?
7. Name at least five negative test cases and required evidence before reopening release links.

### 17.2. Directional answers

**Question 1:** A generic default fails to reflect differences among photos slated for publication, support records, financial reports, and statistics. Defaults can be set by domain, source policy, and environment, combined with floor tiers and inheritance rules; never let a low-label destination workspace auto-downgrade an asset approved at the source.

**Question 2:** Document A needs EXIF inspection and creation of a release copy stripped of unneeded metadata; B must be protected as sensitive personal-context data and reviewed under proper authority; C inherits financial protection level from source rather than Marketing's default; D needs small-group, joining, and sharing purpose/condition checks before downgrading; E must **reassess the version** because the appendix changed—never treat an old link as permission to publish a new version.

**Question 3:** Store asset/version, default label + policy source, proposed + proposer, approved + authority, effective protection, status, category, purpose, recipient, evidence, retention, and downstream references. If approved label is absent, pending state and temporary protection must be visible.

**Question 4:** Data owner confirms label/scope; security handles secret, sharing, or incident risks; privacy/legal assess processing conditions and applicable obligations when personal data is involved. Creators may know business needs, yet lack authority to waive all conditions and rights of affected subjects.

**Question 5:** BI receives only reviewed aggregate metrics; search syncs ACLs and excludes unneeded fields from indexing; OCR/thumbnails serve only justified functions and have TTL/lifecycle; logs exclude sensitive payloads; tests use synthetic data; exports limit recipients and duration.

**Question 6:** Source repositories, APIs, object stores, sharing links, search/previews, OCR, caches, BI, messages, queues/DLQs, backups, partners, and test environments must be reviewed via the data map. Upon valid deletion, handle copies/recovery per retention and applicable obligations; never claim "deleted everywhere" if valid backups have not expired.

**Question 7:** Attempt sender self-setting PUBLIC on sensitive file; copy Finance file to Marketing; Document E link pointing to modified version; index still showing snippets after label upgrade; API viewing cross-tenant file; parser missing attachments; backup restore resurrecting old permissions. Evidence includes label/authority history, permission tests, release inspection results, data map, lifecycle policy, and owner confirmation.

## 18. Default label design checklist

- [ ] Approved label scale, impact descriptions, and category tags exist.
- [ ] Defaults are defined by **context, source, asset type, environment, and purpose** as appropriate.
- [ ] Unlabeled assets are not treated as PUBLIC; pending status and temporary protection exist.
- [ ] System separately stores **default, proposed, approved, effective label, and classification status**.
- [ ] Inheritance rules exist from source assets and copies, resolving conflicting labels.
- [ ] Newly discovered sensitive information can escalate protection promptly.
- [ ] Downgrades, external sharing, and derived copies have appropriately authorized review/evidence.
- [ ] Users cannot alter headers/tags or UI labels to bypass policy.
- [ ] Labels do not replace purpose, processing basis/conditions, or request-time permissions.
- [ ] Data owners, stewards, security/privacy, and reviewers hold appropriate roles.
- [ ] APIs, databases, object storage, messages, search/indexes, BI, and recipient systems enforce labels appropriately.
- [ ] Temporary copies, caches, logs, queues/DLQs, backups, and tests do not lose classification context.
- [ ] Data for reporting, AI, and testing is minimized; raw payloads are not copied gratuitously.
- [ ] Retention and deletion are determined by purpose/obligations, not solely by label name.
- [ ] Tests exist for negative authorization, new versions, changed source labels, missing policy, and backup restores.
- [ ] Audit trail, provenance, approvers, evidence refs, and review schedules exist.
- [ ] Metrics track coverage, drift, downgrade requests, and propagation latency.
- [ ] Changing source, content, fields, recipients, purpose, or storage triggers reassessment.

**Takeaway:** A default label is a **controlled starting level of protection**, neither an assertion that all data is understood nor a license to use data. Sound design must clearly indicate **which policy set the default, which label is currently effective, who may confirm or change it, and which versions/copies changes apply to**. When manual classification workflows are combined with purpose, minimization, access control, retention, and deletion, an organization both prevents exposing uninspected information and maintains legitimate business flows.
