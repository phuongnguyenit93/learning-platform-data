# Label correction — Correcting data classification labels through manual workflows

## 1. What is label correction?

**Label correction** is the process of **reviewing and fixing a classification label currently assigned to data** when evidence shows that the label is wrong, incomplete, or no longer fits the actual content and current processing context. In the **Manual classification** chapter, correction operations require **an accountable owner, classification criteria, evidence, approval authority, and a change trail**—not simply editing a value from `Internal` to `Confidential` in a metadata table.

For example, an automated DLP system labels the `customer_ref` column `Internal` because its values look like random codes. When the data owner checks and confirms this column joins directly to customer profiles and transaction histories, the label must be reassessed—for instance, to `Confidential` or a higher policy-appropriate protection tier. If the catalog label changes while exports, reports, read permissions, and copies stay unchanged, **correction work is incomplete**.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, label correction helps ensure:

- **Classification** accurately reflects data meaning and impact if disclosed or misused.
- **Purpose limitation** remains effective after labels change; new labels never auto-create new processing rights.
- **Minimization** is maintained across sources, ETL, APIs, logs, copies, test data, and recipients.
- **Masking, access permissions, and sharing** are re-evaluated when sensitivity moves higher or lower than before.
- **Retention, deletion, and lineage** help locate copies affected by the label change.

### Learning outcomes

After this lesson, learners can:

1. Recognize classification errors caused by humans, rules/regex, models, metadata, or shifting context.
2. Distinguish **fixing mislabels**, **upgrading labels**, **downgrading labels**, and **changing access permission exceptions**.
3. Design a manual correction workflow with permission checks, criteria alignment, evidence, and approval.
4. Handle uncertain labels or disagreements among data owners, security, and operations.
5. Log change histories, policy versions, and rationales for auditability.
6. Propagate label fixes to derived data, storage environments, logs, backups, vendors, and pipelines.
7. Write remediation plans when overly low prior labels led to out-of-scope permissions or sharing.
8. Design tests and metrics to improve automated classifiers from verified feedback.

## 2. Why is label correction needed when automated classification already exists?

Automated classification typically begins with regexes, structural detectors, column-name rules, metadata, language models, or ML algorithms. These methods help scale, yet cannot reliably understand every nuance.

| Error source | Example | Why human review is needed |
|---|---|---|
| **False negative** | Detector misses a chat snippet disclosing a confidential contract term | Sensitive content lacks fixed formatting |
| **False positive** | A 12-digit string in a guide is mistaken for a personal ID | Syntactic match does not prove meaning |
| **Misleading field name** | `customer_token` labeled Internal yet token resolves back to personal profile | Must understand lookup mechanics and link permissions |
| **Schema change** | Analytics table adds a phone column while policy stays un-updated | Old metadata no longer reflects new data |
| **JOIN / new inference** | Two separate tables joined into a dataset holding identity and purchase history | Output risk differs from individual sources |
| **Stale source label** | Contract enters validly published state yet retains old label | Must verify exact scope permitted for public release |
| **Missing context** | String `ORD-1042` in sample doc and customer record labeled identically | Code can resolve to real info in one context |
| **Destination drops metadata** | CSV export loses label and purpose metadata | Destination data easily falls into overly broad defaults |
| **Rules or policy change** | Organization updates data classification criteria | Labels need review against new rule version |
| **User report** | Staff spots log holding secret labeled `Internal` | Needs fast intake and remediation mechanism |

**Manual correction is not a rejection of automation.** A mature design uses detectors to surface findings and evidence, while authorized humans handle hard cases, weigh impacts, and confirm policy changes.

Conversely, one cannot assume having a human approver guarantees accuracy: reviewers may lack context, face time pressure, or lack access to inspect full data. Workflows need **role separation, supporting evidence, cross-checks for high risk, and audit history**.

## 3. Distinguishing four easily confused operations

| Operation | Goal | Example | Control point |
|---|---|---|---|
| **Correction** | Fix a label wrongly assigned under applicable criteria | File holding identity info labeled Internal; needs Restricted | Basis in evidence and affected copy scope |
| **Reclassification** | Reassess labels when content or context shifts | Post-JOIN dataset has higher identifiability | Assess output and lineage; update permissions |
| **Declassification** | Lower tier after sufficient basis and approval | Aggregated report verified safe, no identifying data per assessment | Prove sensitivity dropped; check inference risk |
| **Access exception** | Grant temporary access for an actor or use case | Investigator views a Restricted file for limited duration | Do not change file label; separate exception workflow |

For example, a manager asks to switch `Restricted` to `Internal` solely so BI can read it easily. That is **not sufficient reason to correct a label**. If data remains sensitive, the right choice may be a field-reduced report, conditional role-specific access, or a decision not to share.

### 3.1. Label upgrades and downgrades carry asymmetric risk

**Upgrading** (`Internal → Confidential` or `Confidential → Restricted`) often requires rapid execution to curb ongoing exposure risk. **Temporary protective measures** can apply before records are finalized, per the organization's incident and emergency-privilege procedures.

**Downgrading** (`Restricted → Confidential` or `Confidential → Internal`) can broaden recipients and usage rights. Thus, it generally requires **stronger evidence, authorized approvers, and thorough output checks** before altering permissions.

Do not equate "emergency label upgrade" with "confirmed data breach": mislabeling detection status and incident investigation status must be recorded separately.

## 4. Which data unit gets relabeled?

A label correction decision must specify the **exact object**, not merely a table name.

| Unit | Example | Points to note |
|---|---|---|
| **System/repository** | Attachment bucket | Default protection must suffice for most sensitive data |
| **Dataset/table** | `commerce.orders` | May contain columns at different tiers |
| **Column/field** | `customers.phone` | Useful for masking, projections, data contracts |
| **Row/record** | Records belonging to a case or tenant | Row-level permissions can be complex and must be tested |
| **Document/file** | PDF report, CSV, invoice image | Metadata can drop on download or format conversion |
| **Message/span** | One chat sentence containing a secret | Thread may need protection per most sensitive message |
| **Query/JOIN result** | Combined customer profile | Reassess inference and identifier joinability |
| **Derived dataset** | Summaries, embeddings, model artifacts | Never assume lower label merely due to different representation |

General rule: **fix at the granularity matching where risk resides**, then determine the effective protection level of the enclosing container. If a file has a Restricted paragraph yet the system enforces read rights only at file level, the entire file needs appropriate protection unless verified split-permission tech exists.

A label change on `customers.email` does not automatically alter policy on `orders.order_total`; yet a pipeline exporting emails alongside revenue must be reviewed.

## 5. Criteria for deciding the right label

An illustrative system has four tiers:

~~~text
Public < Internal < Confidential < Restricted
~~~

This ordering represents **increasing protection tiers** in the example policy, not a universal legal standard.

| Tier | Typical content | Questions when correcting |
|---|---|---|
| **Public** | Data approved for publication | Is it genuinely validly published, or merely sitting on an uncontrolled channel? |
| **Internal** | Routine internal information | If received externally, would security or reputational impact be significant? |
| **Confidential** | Commercial terms, detailed transaction data, indirect identifiers | Linkable to specific people, partner constraints, or significant business risk? |
| **Restricted** | Very high-impact data, auth secrets, contact/ID info needing special policy protection | Severe consequences, special processing rights, or heightened protection duties? |

During review, evaluate simultaneously:

1. **Actual content:** what is the data; are there free-text descriptions or attachments?
2. **Business meaning:** which codes can look up records, serve as vouchers, or trigger transactions?
3. **Linkability:** can data JOIN with other sources, reverse-lookup, or infer individuals?
4. **Impact:** consequences of improper reading, editing, disclosure, or misuse.
5. **Collection context:** what was data provided for; what are sharing expectations?
6. **Source and recipients:** who holds actual permissions; are there vendors/onward recipients?
7. **Outputs:** do masking, aggregation, hashing, or encryption alter real risk levels?
8. **Policies and obligations:** specific requirements applying by sector, contract, and jurisdiction.

**Never rely solely on field names, record counts, or "already encrypted" as the single criterion.** Encryption protects transit/storage yet does not remove sensitive nature if decryptable.

## 6. When should a label correction request be opened?

Signals commonly triggering requests:

- An employee notices a label disproportionate to visible data.
- DLP/regex or models output results conflicting with catalog labels.
- A data owner reviews and sees the source schema changed.
- An incident or near-miss occurs from sending wrong data to recipients.
- An audit report discovers overly broad permissions on a low-labeled dataset.
- A derived set or JOIN creates identifiable information.
- An export strips label metadata or the data map omits a destination.
- Organizational regulations, contracts, or classification criteria change.
- A dataset is transformed and the owner requests considering a **downgrade**.
- A data subject or partner submits a request regarding processing, sharing, or deletion.

### 6.1. What must a request state?

Minimum intake record:

| Field | Description |
|---|---|
| `request_id` | Request identifier containing no sensitive data |
| `asset_ref` | Path or ID of asset/field needing correction |
| `current_label` | Effective label currently recorded in catalog |
| `proposed_label` | Suggested label; may be `needs_review` if info insufficient |
| `reason_category` | False positive, false negative, schema change, join inference, policy update… |
| `description` | Explains why old label may be wrong; do not copy raw secrets |
| `evidence_refs` | References to evidence inside protected area |
| `requester` | Requester and role |
| `data_owner` | Owning unit and collaborators |
| `risk_level` | Risk if old label continues being used |
| `affected_flows` | Known downstream flows |
| `status` | Current processing state of request |
| `timestamps` | Time requested, assessed, decided, and applied |

Never let a requester self-grant permissions by submitting `proposed_label: public`. **Proposal** and **decision** are two distinct objects.

## 7. Approved manual correction workflow

### Step 1 — Intake, authentication, and priority triage

Identify requester, asset, and reason. Permit only authorized users to view real data, even if they reported the bug. Assign priority based on consequences if the old label stays in use.

If Restricted data is suspected in a public bucket, apply **access blocking and incident handling per workflow** immediately upon reasonable basis; do not wait for a label-approval meeting.

### Step 2 — Gather minimal evidence

Use authorized samples, schemas, lineage, catalogs, and business context. Where possible, avoid duplicating sensitive data into tickets or emails. Evidence may include:

- Dataset name and schema version.
- Source label and rule/model version that generated the label.
- Detected info categories, e.g., `personal_contact` or `contract_terms`.
- Validator/context results without storing verbatim matches.
- Relevant policies or contracts.
- List of flows currently receiving data.

When plaintext inspection is required to conclude, use restricted interfaces with audited session access and avoid recording raw content in public tickets.

### Step 3 — Compare against policy and context

Reviewers assess content/linkability, purpose, recipients, and impact. If data is transformed, examine **re-identifiability**, small groups, and whether source data/lookup tables still exist.

### Step 4 — Assess consequences of fixing

Before approving, list:

- Which datasets/derivatives/flows are affected?
- Will any users **lose legitimate access** or **gain additional permissions**?
- Did any reports/APIs/BI/ETL previously expose out-of-scope data due to the old label?
- How must data contracts, masking, logging, and DLP change?
- Do purpose, recipients, and retention need separate review workflows?
- Will any tools fail to understand the new label or auto-downgrade it next run?

### Step 5 — Decision by authorized party

Decisions should support outcomes:

| Status | Meaning |
|---|---|
| `approved` | Sufficient evidence; fix label within exact scope |
| `approved_with_conditions` | Approved pending condition completion; do not open access until met |
| `needs_evidence` | Insufficient info; protect cautiously while gathering |
| `escalated` | Route to data owner/security/privacy/legal or higher authority |
| `rejected` | Insufficient basis to fix label; store rationale for traceability |
| `superseded` | Request replaced by a newer referenced decision |

For changes lowering protection, **approval separate from the proposer** is normally required. "Two-person approval" depends on policy and sensitivity, not a blanket rule for every asset.

### Step 6 — Version and update source of truth

Update the organization's recognized label store (**source of truth**), increment version, and log the decision. Never edit/erase history so audits lose sight of prior data labels.

### Step 7 — Propagate changes and enforce controls

Update catalogs, destination metadata, permissions, views, DLP, masking, APIs, ETL, data contracts, exports, and related downstream systems. Reassess retention and sharing permissions if purpose/recipients changed.

### Step 8 — Verify, close request, and monitor

Verify both **metadata** and **enforcement**. If a store cannot yet update labels, explicitly record incomplete status, owner, and temporary restrictions. A request must not be marked "applied everywhere" merely because the source catalog changed.

~~~mermaid
flowchart TD
    A["Suspected mislabel detected"] --> B["Create request<br/>authenticate + scope"]
    B --> C["Gather minimal evidence<br/>lineage + context"]
    C --> D{"Urgent exposure<br/>risk?"}
    D -->|"Yes"| E["Temporary containment<br/>per workflow"]
    D -->|"No"| F["Evaluate against policy"]
    E --> F
    F --> G{"Reviewer decision"}
    G -->|"Needs evidence"| H["needs_evidence<br/>keep cautious protection"]
    G -->|"Reject"| I["Rejected + rationale"]
    G -->|"Approve / conditional"| J["Versioned label decision"]
    J --> K["Update registry + lineage<br/>enforce downstream"]
    K --> L{"Verified?"}
    L -->|"Not yet"| M["Track open items<br/>do not close complete"]
    L -->|"Yes"| N["Closed + audit evidence"]
~~~

## 8. Permissions and roles in manual label correction

| Role | Appropriate responsibilities |
|---|---|
| **Requester** | Report suspicion, name asset and initial evidence; never self-decide permissions |
| **Data owner** | Confirm business meaning, purpose, recipients, and desired label |
| **Data steward** | Maintain taxonomy, data catalog, lineage, and assessment records |
| **Security reviewer** | Assess security impact, authorization, masking, leak potential, and temp measures |
| **Privacy/compliance** | Assess processing conditions, subject protection, obligations, and context-based scope changes |
| **System/DB/platform owner** | Apply labels, fix ACLs, ETL/CI, and enforcement evidence |
| **Authorized approver** | Approve label tiers/exceptions within authority, stating rationale |
| **Auditor** | Check trails and separation of duties; need not view raw data |

Depending on the organization, one person may hold multiple roles. What matters is that **access permissions, metadata editing rights, downgrade approval rights, and sharing-enablement rights** are never unconditionally bundled into one account.

### 8.1. Approval rules by change direction

| Change direction | Primary risk | Measures to consider |
|---|---|---|
| Upgrade label | Old copies keep broad permissions; immediate block disrupts flows | Temporary protection, find downstream, and update plan |
| Downgrade label | Broadens recipients and unprotected data usage | Content/inference review, independent approval, and permission tests |
| Change category/tag | Routes to wrong retention or DLP flow | Check category → policy mapping |
| Shift `unknown` to defined label | Deciding on incomplete evidence | Verify evidence source, confidence, and reviewer |
| Fix labels due to policy change | Wide impact on multi-version assets | Migration plan with rollback and reconciliation |

## 9. Illustrative request and decision record

The record below uses **hypothetical data**, not a standard configuration of a specific system.

~~~yaml
correction_id: label-fix-2026-014
asset:
  id: analytics.customer_activity
  field: customer_ref
  source_classification: internal
  current_effective_label: internal
request:
  requested_by: data-steward
  reason_code: indirect_identifier_misclassified
  proposed_label: confidential
  description: >
    Customer reference can be joined with authorized customer records
    to reveal purchase activity for an identifiable account.
  evidence_refs:
    - protected-review/label-fix-2026-014/lineage
    - protected-review/label-fix-2026-014/authorization-test
assessment:
  business_context_confirmed: true
  linkability_risk: confirmed
  affected_assets:
    - analytics.customer_activity
    - analytics.customer_activity_export
    - analytics.customer_lookup_view
  purpose_review: unchanged_but_verified
  recipient_review: required
  retention_review: required
decision:
  status: approved_with_conditions
  approved_label: confidential
  approver_role: data-owner
  independent_security_review: completed
  conditions:
    - restrict_existing_warehouse_access
    - verify_export_recipients
    - update_downstream_data_contracts
execution:
  label_policy_version: classification-v4
  label_version_before: 3
  label_version_after: 4
  registry_updated: true
  downstream_verified: false
  access_policy_verified: false
  closure_status: remediation_in_progress
~~~

**Note:** `approved_with_conditions` does not mean all permissions are updated. `closure_status: remediation_in_progress` is the truthful state while steps remain unfinished; never issue premature completion confirmations.

A real record should include `created_at`, `reviewed_at`, `effective_at`, decision ID, signatures/audits, completion timestamps for each condition, rejection states, and taxonomy version. Do not store raw personal data or secrets inside descriptions/requests when protected evidence references suffice.

## 10. Metadata and change-history rules

Label changes must be **version-identified and provenance-tracked**. Two layers may be stored:

- **Current effective label:** active state used by APIs/ETL/policy engines.
- **Immutable correction history:** events recording who proposed, rationale, evidence, approval, before/after values, and applicable scope.

Logical table example:

~~~text
data_label_registry(
    asset_id,
    scope_type,             -- dataset / column / record / object
    scope_key,
    effective_label,
    policy_version,
    label_version,
    reviewed_at
)

data_label_corrections(
    correction_id,
    asset_id,
    scope_type,
    scope_key,
    old_label,
    proposed_label,
    approved_label,
    reason_code,
    evidence_refs,
    requested_by,
    approved_by,
    decision_status,
    created_at,
    decided_at,
    applied_at
)

label_propagation_jobs(
    correction_id,
    destination_asset,
    apply_status,
    verify_status,
    last_attempt_at
)
~~~

This is a reference model, not directly deployable DDL. Determine how to protect record IDs, evidence references, and history audits per policy; never let history tables become a new leak source.

### 10.1. Preventing concurrent updates from overwriting

If two reviewers edit one asset simultaneously, require **optimistic concurrency** or suitable locking mechanisms:

~~~text
function approveCorrection(request, reviewer):
    requireAuthorizedReviewer(reviewer, request.asset, request.direction)
    require(request.status == "ready_for_decision")

    current = labelRegistry.get(request.asset, request.scope)
    require(current.version == request.expected_label_version)

    evidence = loadProtectedEvidence(request.evidence_refs)
    decision = evaluateUnderCurrentPolicy(request, evidence)

    if decision.requiresMoreEvidence:
        return markNeedsEvidence(request)

    atomically:
        appendImmutableDecisionEvent(request, reviewer, decision)
        updateLabelIfVersionMatches(
            request.asset,
            request.scope,
            expectedVersion = current.version,
            newVersion = current.version + 1,
            newLabel = decision.approvedLabel
        )
        enqueuePropagationWithIdempotencyKey(request.id)

    return "approved_pending_propagation"
~~~

`atomically` is a design goal, not language syntax. In distributed systems, updating the registry and publishing messages may require a **transactional outbox**, retries, and idempotency; never assume two services commit in one transaction.

Also check the **current effective policy version**: a request opened before a taxonomy update may need reassessment rather than applying under obsolete criteria.

## 11. Handling disagreements and insufficient evidence

One of the hardest parts of manual classification is when parties **read the same data yet reach different conclusions**.

Example:

- Data owner proposes Internal because the field only holds `customer_ref`.
- Security reviewer proposes Confidential because the field joins directly to transactions.
- Analytics owner proposes Public because they use the dataset only in an aggregate dashboard.

The solution is not voting for a middle tier. Identify the **classified object**:

1. `customer_ref` in a lookupable dataset still carries identification risk.
2. The aggregate dashboard is a **separate output asset**, eligible for its own label assessment once sensitivity reduction is evidenced.
3. Analytics access and processing purpose are not automatically valid merely because content has a low label.
4. Any downgrade decision must verify whether the exported copy retains re-identifiability.

### 11.1. Path when disagreement persists

- Record all viewpoints and evidence; avoid "I'm the owner so I decide."
- Pinpoint which classification criterion is disputed.
- Require checking lineage, joinability, source data, actual permissions, and query outputs.
- Apply **cautious temporary protection** on uncertain parts, especially prior to export.
- Escalate to the policy-designated authority/department.
- Record the conclusion and why alternatives were rejected for future audits and reviews.

States `needs_evidence` or `escalated` must be real workflow states, never auto-flipped to "approved" after a timeout.

## 12. Propagating label corrections to downstream systems

Fixing one label **does not automatically fix copied data**. Rely on data inventory and lineage to trace impact.

~~~mermaid
flowchart LR
    A[("Source<br/>customer_ref<br/>Internal -> Confidential")] --> B["Label registry<br/>versioned decision"]
    B --> C["Data lineage<br/>impact analysis"]
    C --> D[("Warehouse / BI<br/>ACL, view, schema")]
    C --> E[("API / cache<br/>DTO, masking, TTL")]
    C --> F[("Exports / partner<br/>recipient + contract")]
    C --> G[("Logs / index / QA<br/>copies + retention")]
    C --> H[("Backup / restore<br/>re-apply policy")]
    D --> I["Verification + audit"]
    E --> I
    F --> I
    G --> I
    H --> I
~~~

### 12.1. Impact assessment table when labels increase

| Location | Verification question | Measure |
|---|---|---|
| **Database/view** | Who holds table/column privileges? | Audit `GRANT`, row/column policies, and service accounts |
| **API** | Does DTO return unneeded fields? | Trim columns, check tenant/record permissions, masking |
| **BI/warehouse** | Can users query directly or export? | Dedicated views, schema allowlist and permission checks |
| **ETL/staging** | Do jobs save sensitive data in temp files? | ACLs, encryption, TTL, and cleanup |
| **Queue/DLQ** | Do payloads carry IDs while lacking label metadata? | Contracts, consumer permissions, DLQ retention |
| **Search/vector index** | Can data or IDs be reverse-looked up? | Access filters, index audit, and reindex if needed |
| **Log/APM** | Are real values or data samples present? | Omit/redact at source; handle old data per policy |
| **QA/test** | Are real data clones present? | Prefer synthetic data, control exceptions, and delete copies |
| **Backup/replica** | Do labels/ACLs and deletion requests survive restore? | Lifecycle, re-apply policies, and restore tests |
| **Vendor/export** | Did any recipients hold access under the old label? | Review contracts, scope, onward transfer, and copy handling |

### 12.2. Downgrading does not mean stripping all controls

When an aggregate report is approved to drop from Confidential to Internal, policy may still require:

- Usage strictly within the **approved reporting purpose**.
- No external sharing without separate review.
- Maintaining retention limits, integrity protection, and audits.
- Providing no source data or JOIN keys.
- Blocking users from querying tiny groups or differencing calculations that enable inference.

**Classification level** and **usage permissions** are two separate dimensions. Downgrading does not automatically make data Public.

### 12.3. Fixing labels on derived data

If a source was under-labeled, products built from it may have inherited wrong labels. Yet never raise or lower **blindly**:

- Exact copy: normally retains source protection tier.
- Projection leaving only non-sensitive fields: evaluate actual remaining content.
- JOIN increasing linkability: may require upgrading above source label.
- Aggregation: check small groups, inference, and cross-report combination.
- Tokenization/hashing/encryption: never auto-downgrades labels.
- LLM summaries/embeddings: assess disclosure or retrieval risk.

Perform **lineage-edge impact analysis** before writing destination labels, storing evidence/exceptions whenever conclusions diverge from default inheritance rules.

## 13. Correction and processing purpose, retention, deletion

Misclassification can cause data to be used or stored out of scope. Post-correction, separate three assessments:

| Dimension | Question | Possible action needed |
|---|---|---|
| **Purpose** | Is data used strictly for approved purposes? | Purpose-change review if new purpose exists |
| **Recipient** | Which recipients/subprocessors can still read and use it? | Revoke permissions, review sharing flows, or update contracts |
| **Retention/deletion** | Are copies kept longer than needed or past end of purpose? | Adjust TTL, delete/hide per policy, and track destinations |

For example, a phone number field labeled Internal flowed into analytics. After fixing it to Restricted, do not merely raise the catalog label—also examine **whether analytics even needs phone numbers**. If not, **removing the field from the pipeline and handling unneeded copies** can be safer than merely tightening access.

### 13.1. Do not use fixed retention periods by label name

A `Restricted` label does not mean all data is kept the same number of days. Durations stem from purpose, contracts, obligations, policies, and real circumstances. Correction may expose surplus copies needing handling, yet must not auto-delete data required under valid obligations.

When deleting information, track **primaries, replicas, caches, search indexes, vector stores, ETL staging, logs, exports, vendors, and backups**. Where backups do not support immediate single-record deletion, apply lifecycle rules and **re-apply deletion/label requests upon recovery**.

## 14. Label correction and security incident risk

A **wrong label** does not by itself prove data was accessed without authorization. However, if a low label led to overly broad permissions or sharing, an investigation may be needed.

### 14.1. Three states to distinguish

| State | Example | Handling |
|---|---|---|
| **Metadata error, no confirmed exposure** | Sensitive column labeled low yet DB permissions stayed tight | Fix label, verify permissions, log evidence |
| **Potential exposure, unconfirmed access** | Low-labeled file sat in bucket with improper ACL; readers unknown | Containment, log investigation; do not assume zero access |
| **Confirmed unauthorized access/disclosure** | Audit confirms unauthorized account downloaded data | Execute incident response and applicable obligations alongside correction |

Never report "nobody viewed the data" merely because logs show nothing if logging coverage is incomplete. Conversely, never assert "data was stolen" solely from seeing a wrong label.

### 14.2. Containment principles when upgrading labels

- Temporarily restrict export paths/ACLs suspected of causing risk.
- Preserve appropriate evidence; avoid deleting investigation logs.
- Identify affected fields, records, timeframe, and copies.
- Coordinate security/privacy/legal when personal data or obligations apply.
- Apply source and downstream controls, then run regression tests.
- Update conclusions as new evidence arrives and state confidence clearly.

Specific notification duties and deadlines depend on applicable regulations/relationships, never inferred from label tier alone.

## 15. Testing label correction workflows

A system testing only that a database label column flips successfully can still fail security. Test **workflow, authorization, propagation, and enforcement**.

| Test | Condition | Expectation |
|---|---|---|
| **Requester lacks approval rights** | User proposes Restricted → Internal | Cannot self-update label or open permissions |
| **Reviewer lacks authority** | Reviewer authorized up to Internal yet request is Restricted | Blocked or escalated to authorized tier |
| **Urgent upgrade** | DLP finds secret in Internal file | Applies appropriate temp protection, opens review, and handles secret |
| **Downgrade lacks evidence** | States only "for reporting convenience" | `needs_evidence` or rejected |
| **Reviewers disagree** | Data owner and security evaluate differently | Escalated; holds safe label until decided |
| **Concurrent update** | Two corrections on same asset/version | No silent overwrite; conflict detected |
| **Policy update** | Request uses old taxonomy | Revalidates under current policy version |
| **Post-upgrade propagation** | Source moves to Restricted; warehouse still Internal | Drift detected and improper permissions blocked |
| **Derived data** | Summary dropped emails | Does not auto-downgrade if IDs/linkability remain |
| **Export drops metadata** | CSV downloaded from object store | Registry/manifest and export permissions remain effective |
| **API response** | Client lacks Restricted permissions | Receives no plaintext payload despite UI masking |
| **QA clone** | Production snapshot gets new label | No broad permissions opened in test |
| **Log/APM** | Correction from Internal to Restricted | Inspect historical logs and prevent new writes |
| **Restore backup** | Restores snapshot containing old label | Re-applies current label/policy and deletion requests |
| **Propagation retry** | Consumer times out mid-way | Idempotent job; status never reports verified prematurely |
| **Audit immutability** | Reviewer edits rationale post-approval | Stores amendment/version without erasing history |
| **New recipient** | New vendor appears after label fix | Triggers purpose/recipient review |
| **Close request** | Destination still `pending` | Never marks completed everywhere |

### 15.1. Truthful status checks

Separate:

- `decision_status = approved`: decision was approved.
- `registry_status = updated`: primary catalog updated.
- `propagation_status = partial`: some destinations unsynced.
- `enforcement_status = unverified`: permissions or masking not yet proven effective.
- `closure_status = open`: record not yet closed complete.

Separating statuses prevents dashboards showing "100% labels corrected" merely because a metadata row was written while destinations still grant wrong access.

## 16. Turning corrections into an automation improvement loop

Manual corrections generate useful feedback to improve detectors/ML, yet **feedback sources and usage permissions** must be governed.

### 16.1. Root-cause analysis of errors

| Root cause | Improvement action |
|---|---|
| Regex misses new format | Add patterns, validators, and positive/negative tests |
| Regex false-matches business codes | Strengthen context, schema, and source checks |
| Model misunderstands internal jargon | Update taxonomy and authorized evaluation sets |
| Inaccurate column mappings | Fix lineage, catalog, and transform rules |
| Overly lax downgrade workflow | Tighten evidence criteria and split approval rights |
| New data auto-exported via `SELECT *` | Schema allowlists, contract tests, and CI |
| Labels lost across queues/exports | Metadata envelopes, registry, and consumer checks |

### 16.2. Do not blindly use raw sensitive data as training sets

A correction decision may reference real chats, contracts, or secrets. Reusing such material for model training **is a separate processing activity requiring assessment of purpose, permissions, recipients, and retention**.

Safer alternatives:

- Store **error categories, abstract context, and rule/model versions** without copying sensitive values.
- Create synthetic test cases preserving format traits.
- Use transformed, minimized, approved datasets.
- Restrict who can view real evidence when strictly necessary.
- Assess leak risks via embeddings, checkpoints, logs, and model outputs.
- Maintain mechanisms to remove/update evaluation data when processing scope ends.

### 16.3. Appropriate measurement metrics

Track:

- Correction rate by error type and data source.
- Count of **upgrade** vs. **downgrade** corrections by impact tier.
- Time from detection to containment for high-risk cases.
- Rate of records missing evidence, escalated, or rejected.
- Percentage of propagation completed and verified per destination.
- Recurrence count of the same error type after rule updates.
- Detector precision/recall by data category and representative test sets.

Do not use declining correction counts as sole proof that classification improved: counts also reflect scanned volume, detection capability, and user reporting willingness.

## 17. Practice scenario: label correction for commerce data

A commerce platform stores:

~~~text
customers(
    customer_id, full_name, email, phone
)
orders(
    order_id, customer_id, order_total, status, placed_at
)
partner_terms(
    partner_id, negotiated_discount, contract_end
)
analytics_exports(
    export_id, dataset_ref, recipient_ref, created_at
)
~~~

Actual data may have flowed to warehouse, customer support, notification providers, and backup stores.

### 17.1. Four correction requests

**Scenario A — Downgrade customer code:** a detector tagged `customer_id` Restricted because the string resembles a special identifier. The data owner proposes Confidential since it is just an internal code. However, the code resolves via the `customers` table.

**Scenario B — Upgrade partner terms:** the `negotiated_discount` field is Internal in the data catalog. The contract states these terms are non-disclosable; several BI reports already include this column.

**Scenario C — Downgrade aggregated report:** `monthly_revenue_by_region` contains no names/emails—only month, region, order count, and total revenue. A few regions had only one order in a month.

**Scenario D — Fix support chat label:** a message holds contact data and an invoice photo, yet the automated classifier labeled it Internal because image text extraction failed. The transcript was sent to an AI summarization service.

### 17.2. Learner tasks

1. For each scenario, specify exact **asset/scope**, current label, proposed label, and why evidence is needed.
2. Distinguish which request is an **error fix**, which is a **conditional downgrade**, and which needs **reclassification based on output data**.
3. Identify participating roles and approval conditions, especially for downgrade proposals.
4. Assess impact on recipients, purpose, read permissions, masking, and retention.
5. Write one `correction_request` YAML for one scenario using only hypothetical IDs/metadata.
6. Diagram or list lineage to at least five destination types: API, warehouse, logs, backups, vendors.
7. Propose three tests confirming the new label **has been enforced**, not merely recorded in the catalog.
8. Describe cases requiring containment/incident assessment and how to distinguish confirmed incidents from suspicions.
9. Propose a plan avoiding excessive real data in regression test suites.
10. Specify conditions under which a request can be closed as **verified**.

### 17.3. Answer hints

| Scenario | Evidence-backed handling | Points to verify |
|---|---|---|
| **A** | Evaluate lookupable tokens, recipient permissions, and join risk; do not downgrade solely as "internal code" | Linkability, who has lookup-table access, derived data |
| **B** | Strong basis to upgrade to Confidential or policy-appropriate tier; audit BI flows and exports | Contracts, active permissions, whether already distributed, masking/retention |
| **C** | May propose downgrade for **output report** after small-group inference and purpose review | Low-order cells, differencing queries, join keys, storage locations |
| **D** | Keep cautious protection, assess photo and actual content, consider upgrade, check AI recipient | Unscanned files, prompt/response logs, provider, permissions, and deletion |

In **B**, carefully distinguish "BI was configured to read it" from "someone actually read/downloaded it": the latter requires evidence. In **C**, lacking names or emails does not guarantee the report avoids exposing info of a sole individual in a group. In **D**, OCR failure can never serve as evidence that an image is safe.

A strong solution must cover: **label tier, criteria-based rationale, approver, evidence source, version, downstream scope, active permissions, remediation status, and verification tests**.

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Fix labels to make access convenient | Broadens permissions out of purpose | Separate label correction from access exceptions |
| Downgrade based on field names | Indirect identifiers can still join | Check context, JOINs, and lookup rights |
| Assume human-fixed labels are always right | Subjective or uninformed decisions | Authorized reviewers, evidence, and audits |
| Treat classifier evidence as final conclusion | False positives/negatives persist | Verify information and business context |
| Approve downgrade then auto-open access | Purpose, recipients, and output unverified | Independent policy checks, verify conditions |
| Upgrade label without checking old permissions | Copies remain read out of scope | Impact analysis, containment, downstream remediation |
| Update only the catalog | APIs/warehouses/exports keep old policies | Propagation jobs and enforcement tests |
| No versioning/concurrency controls | New labels overwritten by stale requests | Expected version, immutable logs, idempotency |
| Delete history after fixing mistakes | Cannot audit past actions | Keep event history and add amendments |
| Store raw PII/secrets in tickets | Creates a new sensitive copy | Evidence references, masking, access limits |
| Treat hashing/encryption as downgrade reason | Re-identification or decryption remains possible | Assess threat model and linkability |
| Downgrade entire table for one safe view | Source still contains sensitive data | Separate label for evaluated output |
| Ignore QA/backup copies | Old data resurfaces on restore | Lifecycle and re-apply current label/deletion |
| Equate wrong label with confirmed incident | Reports exceed evidence | Separate metadata error, potential exposure, confirmed access |
| Close request immediately when reviewer clicks Approve | Conditions/destinations un-updated | Separate decision, propagation, enforcement, closure states |
| Use every correction as training data | Exceeds purpose, leaks via training sets | Purpose review and minimal test data |

## 19. Checklist before closing a label correction request

- [ ] Asset, scope, current label version, and proposed label clearly identified.
- [ ] Rationale and minimal evidence exist per organizational classification criteria.
- [ ] Correction, reclassification, declassification, and permission exceptions distinguished.
- [ ] Linkability, inference, derived data, and business context examined.
- [ ] Reviewer and approver hold proper authority, especially for downgrades.
- [ ] Urgent risk cases have temporary protection measures and coordinated handling.
- [ ] No raw secrets or unnecessary PII copied into ticket/evidence metadata.
- [ ] Decision, approver, rationale, timestamp, and policy/label versions stored.
- [ ] Concurrent changes or proposals resting on old versions handled safely.
- [ ] Inventory and lineage suffice to find related APIs, ETL, warehouses, files, logs, queues, backups, QA, and vendors.
- [ ] Permissions, views, masking, DLP, and schema allowlists reviewed and applied.
- [ ] Downgrades do not automatically open unapproved purposes or recipients.
- [ ] Retention and deletion re-evaluated for sources and spawned copies.
- [ ] Derived data assessed by actual content, not merely copying tiers.
- [ ] Record distinguishes confirmed incidents from unverified exposure risks.
- [ ] Each destination has its own application status and verification result.
- [ ] Tests exist for access permissions, exports, logs, and backup restore where relevant.
- [ ] Root causes tracked and lessons fed back into classification rules/tests.
- [ ] Closed as `verified` only when essential conditions/remediations complete or residual exceptions are explicitly governed.

**Key takeaway:** *Label correction* is not swapping one word in a data catalog. It is an **accountable decision about data protection tier**, grounded in criteria and evidence, versioned and enforced across every affected flow. Only when **labels are right, permissions are right, purpose is right, and copies are governed right** does correction genuinely reduce risk.
