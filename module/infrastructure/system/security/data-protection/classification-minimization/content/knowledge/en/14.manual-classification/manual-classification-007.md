# Override approval: approving classification label overrides

**Override approval** is the workflow for **reviewing and approving a request to alter a classification decision or data-handling rule relative to the currently effective outcome/rule**. In **manual classification**, this workflow is especially critical when users want to **fix a label applied by automated tools**, change sensitivity tiers due to new context, or request a controlled exception to complete legitimate work.

This lesson belongs to the **Manual classification** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module aims to design classification and data minimization policies from **inventory, sensitivity labeling, and purpose/sharing limits** to **masking, collection restriction, retention, deletion, and protection of logs, copies, and test data**. An approved override must continue obeying all those principles rather than acting as a "license" to skip controls.

**Learning objectives:** After this lesson, learners can distinguish label overrides from policy exceptions, identify who may request/approve, design evidence and effective scope, implement auditable technical controls, handle revocation/expiration, and test upgrades, downgrades, false positives, or already-shared data.

> **Convention:** The labels `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` and role names below are an **illustrative model**. Organizations must use their actual applicable taxonomy, approval workflows, and legal/contractual requirements. Having an "Approve" button in the UI does not by itself create sharing rights or a legal basis to process data.

## 1. What is an override and how does it differ from ordinary label editing?

A **classification label** describes how the organization assesses data sensitivity. Labels can originate from schemas, DLP rules, classification models, data owners, or authorized reviewers.

**Overrides** arise when there is disagreement or a change requiring an accountable decision, such as:

- A tool labels training material containing dummy account numbers as `RESTRICTED`; a reviewer wants to adjust the outcome.
- A business unit discovers an `INTERNAL` file actually holds an unpublished contract; requests upgrading to `CONFIDENTIAL`.
- A report built from sensitive sources has been aggregated and redacted for publication; the data owner wants to evaluate the **derived copy** as `PUBLIC`, leaving the source label unchanged.
- A contract manager proposes letting a partner view a **trimmed export** instead of the entire restricted-label file.
- Classification policy changes, requiring re-review of labels previously approved manually under old rules.

Changing from `RESTRICTED` to `INTERNAL` can broaden the viewer set, so it must prove the data truly meets downgrade criteria. Conversely, **upgrading** upon discovering sensitive data must apply promptly; necessary protective measures should not be delayed merely because administrative paperwork is unfinished.

### Override does not mean "updating one database column"

If a tool writes `classification='PUBLIC'` and the API starts publishing the file, the system simultaneously performed a **label change** and an **access change**. These are two related decisions that must be evaluated explicitly.

A proper approval must answer:

1. **Which object** is changing: original file, specific version, record, field, or export?
2. **From which label to which label**, based on what evidence?
3. **Who may request, who may approve, and who executes**?
4. Do **access/sharing permissions** change, and how must they be checked separately?
5. **When does the decision take effect and expire**, or when must it be reassessed?
6. Which **copies/derivatives** need updating or restriction?

## 2. Three easily confused decision types

An approval system may process three superficially similar requests that carry **different security meanings**.

| Type | Practical question | Sound outcome | Must not infer |
| --- | --- | --- | --- |
| **Classification override** | Does the current label accurately reflect asset content and risk? | Update label/metadata after review. | Does not automatically grant everyone access or export rights. |
| **Policy/access exception** | Can a specific person, action, and purpose be allowed despite a default policy block? | Scoped, time-bounded exception. | Does not mean data ceased to be sensitive. |
| **False-positive verdict** | Is an automated signal a misdetection for the detected data class? | Fix detector result/route to appropriate review. | Does not prove the entire record is safe or publishable. |

**Example:** A PDF genuinely holds personal financial info and is processed by a partner under valid conditions. Sending it to that **specific partner** is a sharing decision, **not a false positive**, and does not turn the file into `PUBLIC`.

**Another example:** DLP flags dummy card numbers in a lesson. If a reviewer verifies they are synthetic samples, the detector verdict can be fixed; yet the **rest of the document**, metadata, and publication rights must still be checked before downgrading or releasing.

Even if software shares a single "Override" UI, stored data and the policy engine should separate **`classification_change`**, **`access_exception`**, and **`detector_verdict`**.

## 3. Why is override approval needed?

Data classification determines **who may view, which fields are returned, whether exporting, logging, retaining, or moving to test environments is allowed**. Hence, improper overrides can cause:

| Risk | Example | Consequence |
| --- | --- | --- |
| **Downgrade without evidence** | File holding ID numbers flips from `RESTRICTED` to `PUBLIC`. | Data may be improperly published. |
| **Wrong or overly broad upgrade** | All synthetic docs get locked down by one regex. | Work disruption, review backlogs, users seeking workarounds. |
| **Overly long-lived exceptions** | "Temporary" export permission lacks expiration. | Sharing scope quietly expands. |
| **Approving wrong object** | Approve file v3 yet system exports file v4 with added attachment. | Unreviewed content gets shared. |
| **Un-updated copies** | Source label changes yet search preview remains public. | Inconsistent access permissions. |
| **Missing evidence** | Admin edits column manually with no rationale or approver. | Unable to account for actions or investigate incidents. |
| **Override exceeding law/purpose** | Change label to use delivery data for marketing. | Labels cannot create a new processing basis. |
| **Loss of integrity** | Documentary file edited to strip data then overwrites original. | Accurate transaction evidence is lost. |

A sound workflow must reduce the **likelihood of wrong decisions**, limit the **blast radius if wrong**, and enable rapid **recovery/revocation** when issues are spotted.

## 4. Situations requiring an override request

| Trigger event | Handling direction | Approval needed before effective change? |
| --- | --- | --- |
| Classifier mistakes synthetic data for PII | Review basis and fix candidate/verdict. | Risk-dependent; lowering protection rights requires policy approval. |
| Document discovered with sensitive attachment | Upgrade label, restrict access, review content. | May **apply heightened protection immediately**, review afterward per workflow. |
| Inspected/redacted publication copy | Propose new label for the **derived copy**. | Requires publication approval and sanitization results. |
| Need to share with new partner | Assess purpose, minimal data, destination. | Usually needs sharing review; source label need not change. |
| Taxonomy or data policy changes | Revisit old overrides by version. | Needs re-approval if permissions/behavior change significantly. |
| Deletion or processing restriction request | Check retention, obligations, and all copies. | Never use overrides to block valid data subject rights. |
| Owner change or tenant transfer | Check accountability and access scope. | Old overrides may expire and require review. |
| Emergency access needed | Assess **break-glass exception** by risk. | Separate workflow, auditing, and post-review; never self-downgrade. |

Not every request leads to a **classification override**. Reviewers must be allowed to conclude: **"No label change needed; create minimal export," "Policy change needed," "Insufficient evidence,"** or **"Reject request."**

## 5. Separation of duties: who requests, who approves, who executes?

A **maker–checker / separation of duties** model prevents one individual from both proposing and approving a decision that weakens important protections.

| Illustrative role | Responsibilities | Limits to consider |
| --- | --- | --- |
| **Requester** | Identify record, need, current/proposed label, and evidence. | Cannot self-apply new label merely by submitting request. |
| **Data owner** | Confirm purpose, content, business need, risk, and duration. | Not automatically permitted to bypass security/legal rules. |
| **Data steward/classification reviewer** | Reconcile taxonomy, source, actual data, and related labels. | Needs proper permissions; do not guess from a single signal. |
| **Security/privacy/compliance reviewer** | Assess impact of lowering protection, sharing personal/sensitive data, exceptions, and obligations. | Participates per risk level and organizational workflow. |
| **Authorized approver** | Decide approve/reject/request changes per policy. | Must not approve outside delegated scope. |
| **Policy/label service** | Verify conditions, update label, and enforce. | Accepts only authenticated decisions with proper version and state. |
| **Auditor/operations** | Inspect history, expiry, sync errors, drift, and special privileges. | Audits do not themselves grant data processing permission. |

**Do not rigidly mandate two people for every minor change** if policy permits auto-review for low risk. Yet decisions to **downgrade labels, open external sharing, apply bulk overrides, or unblock sensitive data** need commensurate controls, avoiding self-approval and conflicts of interest.

### Risk-tiered approvals

| Change level | Example | Approval approach |
| --- | --- | --- |
| **Increase protection** | `INTERNAL → CONFIDENTIAL` upon finding personal data. | Apply temporary protection immediately; owner/source review follows. |
| **Metadata fix without permission change** | Fix `reason_code` or display typo. | Authorized reviewer, audited; avoid paralyzing operations. |
| **Downgrade** | `RESTRICTED → INTERNAL`. | Content evidence and classification review; approval separate from requester. |
| **Downgrade for publication** | Redacted PDF proposed `PUBLIC`. | Real content review and publication rights **of output version**. |
| **Sharing exception** | Export contract to an approved partner. | Approval by recipient, fields, channel, and duration. |
| **Bulk override** | Downgrade thousands of records with one rule. | Sample testing, scope limits, higher approval, and rollback capability. |

## 6. Mandatory evidence before review

A request lacking evidence forces approvers to guess. Records should hold **sufficient evidence to decide**, without extracting extra sensitive data to easily accessible places.

| Info | Question | Example |
| --- | --- | --- |
| `request_id` | Does the request have a unique ID? | `ovr_2026_0142` |
| `target_asset_id` | Which file/record/dataset? | `doc_8f21` |
| `target_version` | Which content version is under review? | `record_version=17` |
| `request_kind` | Label change, exception, or verdict fix? | `CLASSIFICATION_CHANGE` |
| `current_label` / `proposed_label` | Transition from what to what? | `RESTRICTED → CONFIDENTIAL` |
| `purpose` | Specific business purpose? | Send field-reduced contract to recipient. |
| `justification` | Why is current label unsuitable? | ID-containing section removed in export. |
| `evidence_refs` | Where is inspection evidence? | PDF check ID, review ticket. |
| `impacted_flows` | Which APIs/exports/caches/warehouses affected? | `public_docs_endpoint` |
| `requester` / `owner` | Who proposed, who is accountable? | Authenticated roles. |
| `review_scope` | Whole file or export only? | `derived_asset_v2` |
| `expiry_or_recheck` | When must it be revisited? | On content change or after deadline. |

### Prove content, not just approval signatures

If requesting a downgrade because a PDF is "redacted," prove:

- **Real redaction** removed data in the output copy; not merely black shapes drawn on top.
- Text layers, images, forms, annotations, attachments, and relevant metadata were checked.
- Sensitive original retains proper permissions, not relabeled alongside the export.
- The file **about to be published is the exact reviewed file** (version/ID/hash as appropriate).
- Publication rights and purpose are confirmed.

For data tables, reviewers may require **schema, field sets, transformations, and re-identification risk**, rather than viewing full individual records.

## 7. Scope and validity of an override

An approved decision must be bounded by **scope**. The broader the scope, the greater the caution required.

| Scope dimension | Example boundary | Risk if missing |
| --- | --- | --- |
| **Asset/record** | Only `doc_8f21`. | Applied to other documents. |
| **Content version** | `version=17`, reviewed artifact hash. | File changes content yet inherits old override. |
| **Tenant/owner** | Approved tenant only. | Leaks to another customer. |
| **Field/segment** | Selected report fields only. | Consumer gets full file or surplus columns. |
| **Purpose** | Transaction reconciliation only. | Reused for advertising or unapproved purposes. |
| **Action** | View trimmed copy only, no original download. | View permission turns into export permission. |
| **Recipient/destination** | One approved partner, endpoint, or channel. | Spread to other groups. |
| **Environment/region** | Production or verified storage region. | Copies to staging/other regions go uncontrolled. |
| **Time** | Start date and expiration when needed. | Exceptions live forever. |
| **Policy version** | Conditions under evaluated policy version. | Taxonomy changes without rechecking override. |

**Not every label-change override needs a hard calendar expiry**: a stable public release may retain a valid label long-term. However, **reassessment triggers** are needed when files, purposes, recipients, laws/policies, or publication rights change. **Access exceptions** generally need explicit deadlines and expire upon task completion.

## 8. Approval lifecycle from request to revocation

A reference workflow:

```mermaid
flowchart TD
    A["User proposes override"] --> B["Verify source, request kind, requester rights"]
    B --> C["Freeze ID/version and review scope"]
    C --> D["Inspect rationale, evidence, and impact"]
    D --> E{"Conditions met and proper authority?"}
    E -- "Not enough" --> F["REQUEST_CHANGES / NEEDS_EVIDENCE"]
    F --> B
    E -- "Invalid" --> G["REJECTED + reason"]
    E -- "Sufficient" --> H["APPROVED per risk tier"]
    H --> I{"Target/version/policy still valid?"}
    I -- "No" --> J["EXPIRED / STALE, needs re-review"]
    I -- "Yes" --> K["Apply atomically and audit"]
    K --> L["Sync policy/cache/index/export"]
    L --> M["Verify outcome and scope"]
    M --> N["ACTIVE / VERIFIED"]
    N --> O{"Expired, record changed, or issue detected?"}
    O -- "Yes" --> P["REVOKE / RECLASSIFY / RECHECK"]
    O -- "No" --> N
```

Statuses should describe **reality**, without confusion:

- `REQUESTED`: user proposed; unapproved.
- `NEEDS_EVIDENCE` or `IN_REVIEW`: supplementing or reviewing.
- `APPROVED`: decision authorized; **not necessarily applied at runtime yet**.
- `APPLYING`: system is enforcing and updating related components.
- `ACTIVE`/`VERIFIED`: verified effective policy state.
- `REJECTED`, `STALE`, `EXPIRED`, `REVOKED`: must not legitimize new actions.

Looking only at a UI showing "Approved" while ignoring DB, API, and copy inconsistencies leaves the workflow incomplete.

## 9. Deep-dive scenario: approving a PDF downgrade

**Context:** An organization has a PDF contract `doc_720` rated `CONFIDENTIAL`. The product team wants to share part of it as a **public contract template**. The source has signer names, addresses, negotiated prices, and internal comments.

### Unsuitable approach

Change `doc_720` directly to `PUBLIC` and make the website download the file. This exposes **all source content** to users, including uninspected text layers, metadata, or appendices.

### Properly scoped approach

1. Keep `doc_720` with the original record's label and retention.
2. Create derived copy `doc_720_template_v1` holding only **template clauses slated for publication**.
3. Perform genuine extraction or redaction; remove inappropriate comments/revisions/metadata/embedded files.
4. Inspect content and publication rights, including linkability/re-identifiability.
5. Open an **override/classification review for the derived copy** with version and evidence.
6. Data owner and authorized approvers decide `PUBLIC` for the **verified derived copy**.
7. Publish only the inspected file/artifact and verify API/CDN/cache never serve the source copy.
8. Monitor review triggers when templates change or residual data is spotted.

| Object | Post-review label | Purpose |
| --- | --- | --- |
| Original contract `doc_720` | `CONFIDENTIAL` | Retain transaction/reconciliation record. |
| Redaction draft | `CONFIDENTIAL` or pending review | Build shared copy; unreleased. |
| `doc_720_template_v1` | `PUBLIC` **after approval/verification** | Contract template for the public. |
| Processing logs and review evidence | Separate label and retention per content | Diagnostics, accountability; no raw PII by default. |

**Scenario conclusion:** Never downgrade a **source record** merely because a **derived record** had data removed. Approval must bind to the exact object and content.

## 10. False-positive scenario: DLP mislabels training material

**Context:** DLP detects a numeric string in technical training docs with dummy payment samples, suggesting `RESTRICTED`. Per review, the file holds no real transaction data and has a controlled test provenance.

A sound workflow:

1. Store detector results alongside `rule_version`, `target_class`, `record_version`, and match reference.
2. Reviewer checks **that exact target class**: is this string genuinely payment data needing protection?
3. If false positive, record `FALSE_POSITIVE` for that **specific signal/version**, without assuming the entire file is safe.
4. Inspect whether other sensitive data, hidden parts, or embedded files exist.
5. If effective label must change, conduct an independent **classification review** per impact scope.
6. Update alerts and controls; **do not create a permanent allowlist for every file in the training folder**.
7. Feed the false positive into rule-evaluation data with minimal metadata; do not copy production files into training stores arbitrarily.

**Distinction:** A file holding **real** sensitive data validly shared within approved scope is a **true positive + policy exception** (if any), not a false positive.

## 11. Auditable override request templates

Requests should use an explicit schema to prevent missing fields or self-granted permissions:

```yaml
override_request_id: ovr_2026_0142
request_kind: CLASSIFICATION_CHANGE
target:
  asset_id: doc_720_template_v1
  asset_type: document
  content_version: 3
  tenant_id: tenant_shop
current_classification: CONFIDENTIAL
requested_classification: PUBLIC
purpose: "Publish contract template stripped of personal data"
reason_code: VERIFIED_PUBLIC_DERIVATIVE
evidence_refs:
  - review_document_structure_203
  - approval_to_publish_118
  - redaction_validation_912
impact:
  fields_removed: "Per output inspection record"
  recipients: [public_website]
  related_source_asset: doc_720
  source_label_unchanged: true
requested_by: content_editor
data_owner: legal_document_owner
approval_policy: public_release_review
state: REQUESTED
review_triggers:
  - content_version_changed
  - publication_scope_changed
  - policy_version_changed
```

This is a **metadata template** in educational docs. Strings `requested_by` and `data_owner` must resolve to authenticated identities/roles in practice. Never let clients fill `state: APPROVED` and trick systems into trusting the request.

### Approval decision template

```json
{
  "decision_id": "dec_98aa",
  "override_request_id": "ovr_2026_0142",
  "decision": "APPROVED",
  "approved_target": {
    "asset_id": "doc_720_template_v1",
    "content_version": 3
  },
  "from_classification": "CONFIDENTIAL",
  "to_classification": "PUBLIC",
  "approver_role": "authorized_data_owner_reviewer",
  "policy_version": 7,
  "evidence_refs": [
    "review_document_structure_203",
    "approval_to_publish_118"
  ],
  "applied_state": "NOT_YET_APPLIED"
}
```

`applied_state` separates **consent** from **completed enforcement**. Reality requires unforgeable actor IDs, timestamps, authority verification, and proper audits. Never permit the requester themselves to alter decision fields via standard APIs.

## 12. Approval policy must follow risk, not just label names

A **suggested design matrix**, adjustable per internal policy:

| Request type | Critical evidence | Recommended minimum authority | Post-decision controls |
| --- | --- | --- | --- |
| Upgrade when PII detected | Data/source/info type, impact. | Service may tighten immediately; reviewer verifies. | Sync caches/indexes; alert if old permissions remain active. |
| Downgrade after redaction | Output copy, removed-info list, inspection method. | Data owner + review per security/privacy impact. | Publish exact verified version/artifact only. |
| Match-level FP fix | Detector evidence, sample data, and guidelines. | Authorized reviewer. | Do not auto-downgrade asset label if other alerts remain. |
| Partner export exception | Purpose, contract, minimal fields, recipient, expiration. | Data owner and authorized unit per risk. | Restrict action/destination, audit, auto-expire. |
| Override across thousands of records | Predicate, record count, label distribution, QA samples, rollback. | Asset owner + bulk-scoped approver. | Canary, batch limits, impact verification, reconcile. |
| Emergency override | Situation, rationale, actor, task, and expiration. | Pre-designed break-glass mechanism, post-review. | Mandatory audit, alerts, early revocation. |

**Approver authority** must be checked by the system based on role, tenant/owner, impact tier, and request type—not an email list in a file anyone can edit.

## 13. Technical architecture for approval and enforcement

A design can decouple **label store**, **approval workflow**, and **policy enforcement** to avoid relying entirely on the UI.

```mermaid
flowchart LR
    U["Requester / Reviewer"] --> W["Approval Workflow API"]
    W --> Q[("Override request + decisions")]
    W --> A["Authorization / SoD checks"]
    A --> W
    W --> E["Label Policy Engine"]
    E --> D[("Record + effective label")]
    E --> O["Outbox / change events"]
    O --> C[("Cache / Search index")]
    O --> X["Export policy gateway"]
    O --> H[("Audit and reconciliation")]
    D --> R["Runtime API / field projection"]
    R --> A
    R --> X
```

### Responsibility boundaries

- **Workflow API** validates request structure, approver, state, evidence, and scope.
- **Authorization/SoD** verifies who may approve or self-request; checks permissions at **decision time**, not just screen load.
- **Policy engine** verifies applicability conditions and version correctness; never trusts client labels.
- **Record store** saves versioned/audited **effective labels**, synced atomically with related data within DB transaction bounds.
- **Outbox/stream** delivers label-change events downstream reliably; consumers verify source and version.
- **Runtime API/export** continues checking action, tenant, purpose, recipients, and other conditions. **Never treat Public as waiving all authorization in every context.**
- **Reconciliation** detects caches/indexes/warehouses holding stale decisions and tracks until resolved.

### Why check source version?

Suppose a reviewer inspects `record_version=17`, yet a customer later uploads a new attachment bumping the record to version 18 containing sensitive data. **Approval for version 17 is no longer sufficient** to downgrade version 18.

Systems must compare `target.content_version`, `label_policy_version`, `tenant`, and **actual content state** right before applying. On mismatch, transition to `STALE` and require re-review; never silently bump the version inside the old request to match.

## 14. SQL data structures and concurrent update checks

The PostgreSQL example below depicts a **request management table**; it is not yet a complete approval system and omits full business rules.

```sql
CREATE TABLE classification_override_requests (
    id UUID PRIMARY KEY,
    asset_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    expected_content_version BIGINT NOT NULL,
    from_classification TEXT NOT NULL,
    to_classification TEXT NOT NULL,
    request_kind TEXT NOT NULL
        CHECK (request_kind IN (
            'CLASSIFICATION_CHANGE',
            'ACCESS_EXCEPTION',
            'DETECTOR_VERDICT'
        )),
    reason_code TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    requester_id UUID NOT NULL,
    approver_id UUID,
    policy_version INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'REQUESTED'
        CHECK (status IN (
            'REQUESTED', 'IN_REVIEW', 'NEEDS_EVIDENCE',
            'APPROVED', 'REJECTED', 'APPLYING',
            'ACTIVE', 'STALE', 'EXPIRED', 'REVOKED'
        )),
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at TIMESTAMPTZ
);

CREATE INDEX classification_override_target_idx
    ON classification_override_requests (tenant_id, asset_id, status);
```

`evidence_ref` points only to evidence in an appropriate store; **never store ID photos, PANs, or PDF contents directly in request tables**. For multiple pieces of evidence, split out a child table. `request_kind` must route to **distinct workflows and controls**, never a single generic label-setting statement for all kinds.

### Safe decision pseudocode

```text
function approveClassificationOverride(requestId, reviewer):
    request = loadRequestForUpdate(requestId)

    require request.kind == CLASSIFICATION_CHANGE
    require request.status in {REQUESTED, IN_REVIEW}
    require reviewer.isAuthenticated
    require reviewer.canApprove(request.tenant, request.toLabel, request.scope)
    require reviewer.id != request.requesterId
    require evidenceIsSufficient(request)
    require changeIsAllowedByApprovedPolicy(request)

    asset = loadAssetForUpdate(request.assetId)
    require asset.tenant == request.tenant
    require asset.contentVersion == request.expectedContentVersion
    require asset.classification == request.fromClassification
    require currentPolicyVersionCompatible(request.policyVersion)

    decision = persistApprovedDecision(request, reviewer)
    applyEffectiveLabel(asset, request.toClassification)
    persistAuditMinimal(decision, asset.version)
    publishSignedChangeEventAfterCommit(decision)
    return APPROVED_AND_APPLYING
```

**Note:** `publishSignedChangeEventAfterCommit` is conceptual notation for an authenticated event source; use a **transactional outbox** or equivalent to avoid DB commits succeeding while events get lost. Nor can one DB transaction guarantee instantaneous cache/warehouse updates; **reconciliation and protective policies while downstream is unsynced** are required.

### Preventing stale approvals from overwriting new labels

A conditional update:

```sql
UPDATE document_records
SET classification = :approved_to_label,
    label_policy_version = :approved_policy_version,
    record_version = record_version + 1,
    updated_at = now()
WHERE id = :asset_id
  AND tenant_id = :authorized_tenant_id
  AND record_version = :expected_record_version
  AND classification = :approved_from_label;
```

If **0 rows** update, never auto-retry with the new version. Verify whether the record changed, permissions/labels changed, or scope became invalid; request re-review if needed. This SQL is **only part of the write operation**, not a substitute for approval/authorization checks, transactions, and proper logging.

## 15. Approved does not mean access is permitted

Scenario: a reviewer approves `INTERNAL` for a file. A user in another tenant calls the download API. Even with the new `INTERNAL` label, the request must still be denied for **wrong tenant, wrong owner, or missing purpose**.

Runtime decisions must weigh multiple factors:

```text
canAccess =
    authenticatedSubject
    AND authorizedTenant
    AND permittedAction
    AND approvedBusinessPurpose
    AND effectiveClassificationPolicyAllows
    AND objectSpecificPermissionAllows
    AND lifecycleStateAllows
    AND noBlockingLegalOrSecurityRestriction
```

This is a logical model, not a complete code clause. Actual conditions depend on the system. **Override approval does not by default alter every condition**; changing any condition requires explicit declaration and separate verification.

### Granting for a specific purpose: data remains sensitive

An exception letting Finance download a **field-reduced reconciliation table** does not make the source transaction table Public. Policy may allow `EXPORT_AGGREGATE` while still blocking `DOWNLOAD_RAW`.

To satisfy minimization, APIs/exports must build **purpose-scoped projections/DTOs**; never send raw records and hide columns via CSS or client display state.

## 16. Bulk overrides: preventing widespread impact

A request to relabel 10,000 documents may stem from a detector false positive. Yet bulk overrides are dangerous because one buggy rule can drop protection across the entire store.

Recommended workflow:

1. **Define explicit predicates:** asset type, tenant, source, policy version, and record bounds—never arbitrary `WHERE 1=1`.
2. **Dry-run:** output **counts, label distributions, purposes, and risk tiers**, without dumping raw PII.
3. **Multi-tiered sampling:** inspect records across sources/formats and high-consequence groups.
4. **Batch approval:** approver inspects clear scope, conditions, and rollback capability.
5. **Canary:** apply to a small controlled group, monitoring permissions and downstream.
6. **Idempotency/version checks:** prevent stale batches from overwriting modified records.
7. **Track outcomes:** expected total, applied, stale, rejected, needing review.
8. **Controlled rollback:** restore **accurate rules and states**, rather than blindly reassigning old labels to every record since some legitimately changed content.

A batch report might contain:

```json
{
  "batch_id": "batch_6d20",
  "approved_scope_ref": "scope_review_17",
  "target_count": 10000,
  "applied_count": 9820,
  "stale_record_count": 140,
  "rejected_count": 40,
  "verification_state": "PARTIAL",
  "next_action": "REVIEW_STALE_AND_REJECTED"
}
```

Numbers are illustrative. Never treat `PARTIAL` as full success or ignore stale records.

## 17. Break-glass: emergency exceptions are not label downgrades

During severe incidents, staff may need data access beyond normal permissions—e.g., to restore service or investigate abuse. **Break-glass** mechanisms must be designed separately from classification overrides.

| Element | Recommended requirement |
| --- | --- |
| **Trigger** | Genuine incident, rationale, and ticket/incident ID. |
| **Identity** | Strong authentication, clearly identified actor. |
| **Action/scope** | Minimum permissions needed for specific actions and assets. |
| **Expiry** | Short lifespan, auto-expires; extensions require new decision. |
| **Audit/alert** | Timely recording and alerts to appropriate leads. |
| **Post-review** | Authorized post-incident review checking accessed/exported data. |
| **Revocation** | Revoke related privileges, sessions, or tokens as needed. |
| **Data handling** | Never turn emergency environments into indefinite PII stores. |

When prior approval cannot wait per defined workflow, a **pre-designed, pre-authorized** emergency access mechanism with post-review may exist. Never permit staff to edit `classification='PUBLIC'` themselves to bypass protection and "report later."

## 18. Propagation: decisions must reach data maps and copies

A record can live in databases, APIs, caches, indexes, queues, warehouses, exports, logs, backups, and vendors. When labels or permissions change, build an **impact map**:

```mermaid
sequenceDiagram
    participant Reviewer as Approver
    participant WF as Approval Workflow
    participant Store as Source Record Store
    participant Bus as Outbox/Event
    participant Search as Search/Cache
    participant Export as Export Gateway
    participant Audit as Audit/Reconciler
    Reviewer->>WF: Approve exact asset/version/scope
    WF->>Store: Apply checking version and permissions
    Store-->>WF: Commit + new state
    WF->>Bus: Publish managed change event
    Bus->>Search: Invalidate/relabel/reindex
    Bus->>Export: Update enforced policy
    Bus->>Audit: Reconcile downstream/receipts
    Audit-->>WF: VERIFIED or DRIFT to handle
```

Not every copy updates instantaneously:

- **Cache/search:** must invalidate or reindex; until finished, endpoints need suitable permission controls.
- **Queue/DLQ:** old messages may carry old labels/versions; consumers check source state if decisions depend on current permissions.
- **Warehouse/analytics:** derived data must be assessed by content, combinability, and purpose; never blindly inherit downgraded copies.
- **Downloaded exports:** may sit outside central control; limit access lifespan, contracts, recipients, and revocation workflows within practical feasibility.
- **Backup/snapshot:** retains data and labels as of backup time; restores must re-apply label changes, permissions, and deletions post-snapshot.
- **Log/audit:** never copy full payloads into logs to "track overrides," nor delete validly retained evidence merely because labels changed.

### Rules when synchronization is incomplete

If a downgrade is approved yet the search index holds old permissions, the consequence is merely delayed publication; record pending state and resolve. If an **upgrade** happens yet caches still allow public download, the consequence is data exposure; prioritize **immediate blocking at serving points** and emergency sync.

This is why changing one database column must not be treated as the entire override approval.

## 19. Revocation, expiration, and detecting stale decisions

An override can lose validity when:

- Asset/record alters content or version, adding sensitive fields/attachments.
- Purpose or recipients diverge from the original decision.
- Staff change roles, depart, or reviewers lose authority.
- Taxonomy, policy engine, or legal/contractual obligations change.
- Old evidence proves wrong or prior scans missed data.
- Exception duration ends or task completes.
- Data must be deleted/restricted per lifecycle.

**Revocation is not merely setting `status=REVOKED`.** Runtime effects must be invalidated, related sessions/permissions refreshed, caches/indexes/exports updated, copies inspected, and evidence recorded.

A state table:

| Situation | Appropriate action | What must be verified |
| --- | --- | --- |
| Exception expired | Stop allowing new actions; move to `EXPIRED`. | APIs/download tokens no longer remain valid. |
| Content version changed | Mark `STALE`; require re-review. | New version is not downgraded by old approval. |
| Redaction evidence wrong | Halt sharing, assess incident, and raise protection. | Were public copies, caches, and recipients handled as feasible? |
| Reviewer lost authority | Check related decisions per policy. | Do not extend validity beyond former authority. |
| Policy changed | Revisit overrides by risk tier. | Do not accept all old decisions by default. |
| Faulty bulk override | Halt batch, isolate affected group, and review. | Do not overwrite legitimate subsequent changes. |

## 20. Audit and accountability: store right evidence without duplicating data

To inspect and investigate decisions, audits should record:

```json
{
  "audit_event": "classification_override_applied",
  "request_ref": "ovr_2026_0142",
  "target_asset_ref": "doc_720_template_v1",
  "target_content_version": 3,
  "from_label": "CONFIDENTIAL",
  "to_label": "PUBLIC",
  "requester_ref": "user_ref_18",
  "approver_ref": "user_ref_27",
  "decision_ref": "dec_98aa",
  "reason_code": "VERIFIED_PUBLIC_DERIVATIVE",
  "policy_version": 7,
  "outcome": "APPLIED",
  "occurred_at": "2026-11-30T08:00:00Z"
}
```

Sample uses fake IDs and illustrates audit content. **Never store real contracts, ID docs, passwords, tokens, or financial data inside audit events**. If evidence is needed, use `evidence_ref` pointing to an access-controlled store with its own expiration and deletion/usage-restriction policies.

### Accountability includes rejected decisions

A denied approval also needs **reason codes and status** sufficient for the requester to know the next step, without sending sensitive content into email/chat notices. Examples:

- `INSUFFICIENT_EVIDENCE`
- `UNAUTHORIZED_REQUESTER`
- `SCOPE_TOO_BROAD`
- `STALE_CONTENT_VERSION`
- `POLICY_CONFLICT`
- `NOT_A_CLASSIFICATION_CHANGE`

**Never use audit logs as a full backup store for sensitive content.** Integrity, access permissions, and retention of audits must also be defined.

## 21. Integrating minimization, lawful basis, and retention

Override approval **is not a tool granting lawful basis**, altering legal obligations, or permitting indefinite data storage.

### 21.1. Before permitting export

Instead of "changing label to export the whole dataset," ask:

1. Which **purpose** does the recipient need and do valid processing/sharing conditions exist?
2. Can **selected fields/records**, aggregate reports, or redacted copies be sent instead?
3. Must personal identifiers, financial info, or raw secrets be sent?
4. Must new third-party access, storage areas, or copies be created?
5. How are retention and deletion managed at the recipient?

If purpose needs only **daily transaction counts**, an override permitting **summary-table export** fits better than downgrading the entire transaction table.

### 21.2. Labels and retention periods are two distinct dimensions

`CONFIDENTIAL` does not mean "keep 7 years" or "delete immediately." One record may serve an accounting purpose requiring retention under applicable obligations; temporary error logs or export files of that same record can have different retention.

| Situation | Label | Lifecycle decision |
| --- | --- | --- |
| Source contract | Confidential per policy | Keep per original record's purpose/obligations. |
| Sanitized contract template | Public after review | Update/remove per publication policy. |
| Partner export file | Per content and receiving scope | Sharing duration and recipient handling. |
| Approval evidence | Separately classified metadata/audit | Keep enough for accountability; do not copy payloads. |
| Cache/CDN | Export content, version, and permissions | Invalidate/remove upon revocation or change. |
| Backup | Policy-bound snapshot | Re-apply labels/permissions/deletions post-restore. |

### 21.3. Handling deleted or restricted data

Never allow an old approval to **restore usage rights** for data whose grounds expired, or that was deleted or restricted. When restoring backups or replaying events, check current state and conditions applied after the snapshot.

## 22. Testing override approval workflows

Testing must cover **both happy paths and rejection cases**. Checking only "click Approve and see label change" is insufficient.

| Test case | Condition | Expectation |
| --- | --- | --- |
| Requester self-approves | Same identity requests and approves for SoD-required risk type. | Denied, audited. |
| Wrong-tenant approver | Tenant A approver approves tenant B record. | Rejected immediately server-side. |
| Client sets `state=APPROVED` | Payload self-assigns status. | Server distrusts; keeps workflow state. |
| Content version changes post-review | File v3 approved yet v4 adds new data. | `STALE`; v4 not downgraded. |
| Policy version obsolete | Taxonomy changes while pending. | Re-review under effective rules. |
| Missing evidence | Public request lacks redaction check. | `NEEDS_EVIDENCE` or `REJECTED`. |
| Match-level false positive | One false match yet file holds other sensitive info. | Does not auto-label entire asset Public. |
| Expired exception | Export file still has old URL. | New access blocked; tokens/caches handled. |
| Upgrade while cache stale | Record moved to Restricted yet old preview displays. | Not served against permissions; drift alert raised. |
| Bulk override hits stale records | 5% of records changed content. | Processes only version-matched records; stale routed to review. |
| Reviewer privilege revoked | Approves after role changed. | Denied under current permissions. |
| Restore old backup | Snapshot holds lower label and revoked approval. | Re-applies label/permission state and checks before opening service. |
| Field-reduced export | Permits only `SUMMARY_EXPORT`. | Blocks downloading raw file or unlisted fields. |
| Duplicate approve/retry | Request sent multiple times. | Idempotent; creates no conflicting decisions. |
| Evidence log holds PII | Exception message contains source file. | Redacted, field-limited, no raw data logged. |

Test data should use **synthetic records** covering all labels, versions, and overlapping scenarios; never load real contracts, IDs, or financial data into staging by default.

## 23. KPIs and signs of workflow drift

| Metric | Meaning | Interpretation notes |
| --- | --- | --- |
| **Requests by type** | Demand for label changes, exceptions, and FP fixes. | Do not lump all types into "false positive." |
| **Approval/rejection rate** | Decision distribution by source/team. | High approval rate does not guarantee a healthy workflow. |
| **Time to decision** | Review wait times impacting business. | Measure against risk tier and right SLAs. |
| **Self-approval violations** | Detects separation-of-duties breaches. | Must enforce permissions server-side, not just UI. |
| **Overrides without evidence** | Completeness of decision records. | Standardize required evidence per risk tier. |
| **Expired exceptions still active** | Overdue exceptions still allowed at runtime. | High-priority metric; needs automated checks. |
| **Stale-version attempts** | Approvals applied to modified data. | Signals latency or race conditions. |
| **Downstream label drift** | Cache/index/warehouse differs from source state. | Weigh dangerous direction: high label unenforced. |
| **Revocation propagation time** | From revocation until checkpoints reflect it. | Crucial for exports/public content. |
| **Bulk override rollback rate** | Batches halted/reverted. | Analyze root causes; do not hide numbers. |
| **Overdue review backlog** | Requests and records held too long. | Never widen temporary permissions just to shrink backlog. |

Metrics need owners, data sources, thresholds, and response playbooks. **Counting Approved requests** does not prove systems enforce labels right: measure **enforcement state and verify outcomes**.

## 24. Common mistakes

**"Data owner wants Public, so switch immediately."** Data owners confirm purpose yet must still meet classification, publication authority, legal conditions, and real content checks.

**"Overriding a label also grants permission to send to partners."** Classification and sharing rights are two separate decisions; one can keep Confidential and let an authorized party view strictly the needed portion.

**"Just having the approver click is done."** Real systems may not yet have synced caches, search indexes, and gateways; applied status must be verified.

**"One match false positive makes the whole file Public."** The file may hold other sensitive data. Verdicts must bind to the exact layer and version.

**"Approved applies to all future versions."** New documents can add attachments or new fields; old approvals do not prove new content is safe.

**"Downgrade by painting black boxes over PDF text."** Black shapes do not guarantee removal of text layers and metadata. Real redaction and output inspection are needed.

**"All overrides must last forever to avoid hassle."** Access exceptions need time bounds; even long-term labels require review when content/purpose changes.

**"System admins can self-approve anything."** Technical privileges are not automatically business/legal authority; separation of duties and audit are needed.

**"Rollback by resetting old labels on the entire batch."** Records may have legitimately changed while the batch ran; rollback must inspect versions and states.

**"Add PII to tickets so reviewers can check easily."** Evidence must be sufficient yet minimal; use references to authorized stores instead of copying sensitive data.

## 25. Case study: request to unblock documents and export partner data

**Context:** A commerce platform has a document system containing:

- `contract_original_17.pdf`: original contract with names, addresses, and payment amounts; labeled `CONFIDENTIAL`.
- `contract_summary_17.pdf`: trimmed export; DLP still alerts due to dummy account number patterns.
- `invoice_records`: invoice table potentially holding financial info, recipients, and vouchers.
- `analytics_report`: daily total revenue report; customer IDs supposedly removed, yet small groups uninspected.

The product team wants to **change all four assets to `PUBLIC`** so support, partners, and customers have "easy access," proposing the admin approve a single batch. A vendor also demands downloading the entire invoice table for reconciliation, even though business needs only reference IDs and amounts.

### Learner tasks

1. Classify each request as **classification override**, **policy/access exception**, **false-positive verdict**, or **data design change**.
2. Propose who holds request, review, and approve authority, and where separation of duties is required.
3. Identify required evidence to consider `contract_summary_17.pdf` a publishable copy.
4. Design **scope, version, recipients, purposes, and expiry** for exporting reconciliation data.
5. Name records/copies needing evaluation: source, cache, index, queue, export, backup, test.
6. If a new contract appears while the batch runs, what must happen to prevent applying old labels wrongly?
7. Design at least five negative tests and three post-deployment tracking KPIs.

### Reference solution guide

| Asset or request | Appropriate decision | Explanation |
| --- | --- | --- |
| Original contract | **Do not downgrade** merely for convenience. | Holds personal data and transaction terms needing protection. |
| Summary copy | Review **false-positive verdict** on numeric pattern, then assess label for exact **output copy**. | One dummy match does not prove the whole PDF holds no sensitive data. |
| `invoice_records` | Keep classification per real data; create projection and **sharing exception** if needed. | Partner needs only essential reconciliation info, not full table. |
| Aggregate report | Review re-identifiability, publication rights, derived label. | Removing `customer_id` alone does not prove all groups are safe. |
| Public batch for all four | **Reject overly broad scope**. | Each asset has distinct data, purpose, source, and conditions. |

- Reviewer and data owner gather redaction evidence, inspect text/metadata, check publication rights, and issue approval **specifically for the summary's version**.
- Reconciliation partner receives `invoice_ref`, `amount`, `currency`, `status` per obligations and purpose; if exports expire, manage recipients, download paths, and deadlines.
- If a new version appears, the system marks approval **`STALE`** rather than silently applying it to the new copy.
- Negative tests include self-approval, cross-tenant, stale content, missing evidence, over-field exports, expired exceptions, stale cached labels.
- Track review time, un-evidenced overrides, cache/export drift, and active expired exceptions.

**Follow-up question:** If the summary is approved for publication yet a user requests deleting personal data in the original contract, does the summary's Public approval eliminate the need to assess the deletion request? **No.** Requests must be handled according to actual data, purpose, and copies; publication approval of a derived copy does not cancel processing obligations on source assets.

## 26. Pre-launch checklist for override approval workflows

- [ ] **Classification override, policy exception, and detector false positive** separated via explicit request types.
- [ ] Label taxonomy and **upgrade/downgrade rules** exist; no Public default when data is missing.
- [ ] Requests accurately specify asset, tenant, version, fields/derived copies, purpose, and recipients.
- [ ] Reason codes and **appropriate evidence** exist; no raw PII sent to tickets, chats, or logs.
- [ ] Requesters, approvers, and implementers hold authority per **risk tier**; self-approval blocked where needed.
- [ ] Authority verified on the **backend**, never trusting UI buttons or client payloads.
- [ ] **Purpose and processing grounds/conditions** assessed; overrides never used to legitimize new sharing.
- [ ] Redacted-file downgrades occur only after inspecting **actual output content**, metadata, and embedded objects.
- [ ] Decisions bind to **record/content version, policy version, and scope**; old approvals never apply to new content.
- [ ] States **`APPROVED` vs. `ACTIVE/VERIFIED`** separated; enforcement outcomes verified.
- [ ] Transactions/optimistic concurrency handle idempotency, retries, and partial failures.
- [ ] Paths exist for **revoke, expiry, stale/re-review** and alerts for overdue exceptions.
- [ ] **Caches, search, queues/DLQs, warehouses, exports, partners, logs, backups, and restores** evaluated in impact scope.
- [ ] Protective policies exist when downstream retains old labels, especially on **upgrades** or privilege revocation.
- [ ] Bulk overrides have dry-runs, sampling, canaries, versioning, rollbacks, and proper approvers.
- [ ] Emergency exceptions use separate **break-glass** mechanisms with deadlines and post-review.
- [ ] Testing covers denials, wrong tenant, wrong scope, expiration, and stale versions.
- [ ] Audits store decisions and minimal metadata with separate ownership/retention and access controls.
- [ ] KPIs track review time, missing evidence, drift, revocations, and exception validity.
- [ ] Review triggers exist when policies, data sources, recipients, content, or retention change.

## 27. Summary

**Override approval** is a governance and technical mechanism deciding **when an existing classification assessment may change**, not a universal "unblock" button for all data.

A sound decision must identify the **exact object, exact version, exact purpose, sufficient evidence, authorized approver, and effective scope**, while distinguishing **relabeling** from **granting access/sharing** or **fixing a false-positive alert**. After approval, systems must **apply, synchronize, verify, monitor, and revoke** decisions when conditions change.

Combining manual override workflows with **data inventory, data maps, record-level labels, data minimization, retention, data deletion, and copy protection** helps organizations avoid business disruption from mislabels without lowering protection on truly sensitive data.
