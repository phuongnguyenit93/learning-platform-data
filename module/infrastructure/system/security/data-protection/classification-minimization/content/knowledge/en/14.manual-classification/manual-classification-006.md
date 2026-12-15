# Label override

In the **Manual classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, a **label override** is a controlled operation allowing an authorized person to **replace an existing classification label or a system-suggested label** with another label after reviewing actual data, purpose, impact level, and evidence. An override may fix automated classification errors, correct an inherited label that no longer fits transformed data, or raise protection when important information was missed.

An override is not a "bypass at all costs" button. Labels determine how assets are protected; sharing permissions, legal conditions, retention, and responsibility for copies must still be verified independently. Data currently labeled **Restricted** cannot automatically become **Public** merely because a user wants to email it externally. Conversely, a public document misclassified as Restricted may need correction to avoid obstructing legitimate work, yet the change must have sufficient basis, an audit trail, and must not disable mandatory controls.

> **Principle:** An override is a **governance decision with scope, rationale, authority, validity, and auditability**, not a single button overriding all policies. One must distinguish model-predicted labels, approved labels, UI-displayed labels, and actual enforcement measures across each system.

This lesson focuses on designing manual override workflows, upgrade/downgrade criteria, approval, handling disagreements with classifiers or DLP, propagating changes to derived data, and managing consequences across logs, backups, test environments, retention, and data deletion.

## 1. Learning objectives

After this lesson, learners can:

1. Define label override and distinguish it from label correction, reclassification, declassification, and sharing exceptions.
2. Identify **when human intervention is needed**, who may propose, who may approve, and who enforces.
3. Separately evaluate **Confidentiality (C), Integrity (I), and Availability (A)** consequences along with obligation tags within applicable scope.
4. Design override requests containing before/after labels, scope, rationale, evidence, approver, timestamp, and review conditions.
5. Handle cases where ML models, inherited labels, actual data, and DLP rules are inconsistent.
6. Avoid using overrides to circumvent policy, erase audit trails, over-broaden permissions, or self-legitimize data processing.
7. Apply changes to the exact scope and verify **propagation, enforcement, and audit**, including in copies, emails, file exports, APIs, ETL, and external systems.
8. Distinguish the effect of a label override from retention, legal hold, masking, minimization, and deletion requests.
9. Build rollback, incident-handling, and reassessment workflows after schema, purpose, recipient, or legal changes.
10. Design tests and monitoring metrics for override quality.

## 2. What does a label override actually change?

An asset may go through multiple states:

- **Original/source label:** label from source data or the asset owner.
- **Inherited label:** label propagated via copy, export, join, email attachment, or pipeline.
- **Suggested label:** label proposed by a rule/ML classifier.
- **Effective label:** label currently used by the system to enforce policy.
- **Approved label:** label decided under organizational authority.
- **Pending override:** proposed change not yet approved or deployed.

A simple case:

~~~text
Source:            orders.delivery_contact
Approved label:    CONFIDENTIAL
ML suggestion:     INTERNAL
User request:      change to PUBLIC to send to partner

Conclusions to review:
  - ML suggestion is not an official label.
  - Sharing with the partner is a separate decision.
  - No basis to downgrade source data merely to send it.
  - Can send a minimal subset over an approved channel
    while keeping the CONFIDENTIAL label.
~~~

If the workflow lets the user select Public in the UI and immediately disables DLP, the system has equated **label**, **permission**, and **exception**. That is a design flaw.

### 2.1. Four concepts that must not be merged into one

| Concept | What changes | Example | Core control |
|---|---|---|---|
| **Label correction** | Fix a label wrong relative to data and rubric | Approved press release labeled Restricted due to false positive | Inspect document, publication source, and approver |
| **Reclassification** | Reassess when data, purpose, scale, or context changes | Table adds health fields | C/I/A, obligation tags, and copy checks |
| **Declassification/downgrade** | Confirm output no longer needs the prior high protection tier | Aggregated report checked for inference and approved | Evidence of reduced info and strict approval |
| **Policy exception/controlled sharing** | Permit a specific conditional action without changing label | Send Confidential record to approved processor partner | Purpose, recipients, fields, duration, audit |

In practice, "override" may cover these label-editing actions in a single UI. Yet **records and workflows must store the exact decision type**. If an exception is stored as a downgrade, the asset continues to be handled at the low tier in unrelated flows.

### 2.2. Overrides do not rewrite historical facts

If a document was shared before a wrong label was noticed, changing the label today neither erases distributed copies nor retroactively makes prior actions valid. History must be kept, the mislabeled window identified, destinations determined, and incident review considered.

## 3. Which labels are permitted to be overridden?

Most organizations maintain an internal label scale, for example:

~~~text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
~~~

This is an **illustrative scale**, not a mandatory legal catalog. A system may use three tiers or multiple distinct dimensions.

### 3.1. C/I/A impact levels must remain separate

A single composite label can obscure individual attribute impacts:

| Data | C | I | A | What override must check |
|---|---|---|---|---|
| Approved public announcement | Low | Potentially high | Depending on need | Lowering read restrictions must not open edit permissions |
| Delivery addresses and contact info | Significant | Significant | By operating hours | Exposure and tampering impacts differ |
| Service admin keys | High/very high | High/very high | Depending on recovery rights | Do not downgrade because string is short or encrypted |
| Aggregated report checked for inference | Potentially lower than source | Potentially high if driving decisions | By frequency | Assess output separately; do not alter source label |
| Full customer backup | Potentially high due to scale | High if used for recovery | Per recovery objectives | Copies carry distinct impact by scope |

Do not average C/I/A to downgrade a label. One severe impact dimension can dictate protection requirements, yet the composite policy must be an approved policy.

### 3.2. Internal labels and legal obligations are two layers

Assets may carry tags such as **personal_data**, **special_category_candidate**, **contractually_restricted**, or **payment_data_candidate**. These tags require verification against law/standards/contracts and actual roles; they are not necessarily tiers on the same scale.

If downgrading Confidential to Internal after transforming data, **never auto-delete legal tags** if outputs remain within obligation scope. Conversely, if data has genuinely been anonymized in the relevant context, adjusting tags requires independent assessment, evidence, and authority.

### 3.3. Do not use overrides as a legal basis for processing

An organizational unit may sign a contract with a partner, yet that does not allow downgrading all information to send it out. Permitted processing and sharing depend on **purpose, applicable conditions, party roles, and data scope**, not solely labels.

## 4. When do users have valid reasons to request an override?

Some valid or investigation-worthy cases:

1. **False positive from rule/ML:** a synthetic pattern resembling an ID number is tagged Restricted.
2. **False negative:** model misses attachments, old email threads, or codes linked to real people; user proposes upgrading.
3. **Inherited label no longer describes output:** Confidential source file is aggregated and checked for inference, yielding a less sensitive product.
4. **Wrong scope:** whole-database label applied to a view containing only approved publishable info.
5. **Business state change:** unpublished document becomes an announcement approved for release.
6. **New source discovery:** file thought Internal actually contains partner data bound by confidentiality commitments.
7. **Periodic review:** new taxonomy or rubric makes the old label unsuitable.
8. **Incident/investigation:** need temporary escalation to halt spread during verification.
9. **Metadata loss on system transfer:** label dropped or mis-mapped between two platforms.
10. **Disagreement between owner and system:** data source holds an official label differing from classifier prediction.

**Insufficient reasons:** "DLP is blocking work," "partner asked," "want fewer alerts," or "data is encrypted." These issues may require fixing the business flow, granting controlled sharing, or tuning config, yet do not prove the label tier is wrong.

## 5. Change direction: upgrade, downgrade, keep, or split scope

| Request type | Primary risk | Typical handling |
|---|---|---|
| **Upgrade:** Internal → Confidential | Delayed enforcement allows continued exposure | Allow time-bounded temporary protection, notify owner, and verify |
| **Downgrade:** Restricted → Internal | Erroneous downgrade widens permissions/exports | Require strong evidence, independent review, and output verification |
| **Same-tier correction:** edit metadata/type/tag | Data may still bear other obligations | Verify change and retain audit |
| **No change:** reject proposal | Users may seek bypasses | Explain with rationale; provide valid handling workflow |
| **Split:** separate dataset into two differently labeled outputs | Confusing split with source; missing remaining data | Assign new asset ID, lineage, and separate label |
| **Temporary protective classification** | Temporary label kept forever or treated as approved | Owner, expiry/review date, temporary controls, and review |
| **Controlled access exception** | Turning an exception into a global downgrade | Permissions per action, recipient, purpose, and duration |

### 5.1. Why can upgrades be fast-tracked?

If an admin discovers a file labeled Public containing large volumes of contact data, continuing publication while awaiting multiple approval rounds increases damage. Systems may immediately apply **temporary sharing restrictions** per incident workflow while opening a formal review record.

This does not mean anyone can permanently alter approved labels. Distinguish **right to report risk**, **authority to apply temporary protection**, and **authority to approve final labels**.

### 5.2. Why do downgrades require stricter scrutiny?

A single erroneous downgrade can automatically widen readers, allow external emails, or suppress DLP alerts. Thus, a downgrade request should include:

- Verified source and label.
- Output asset, fields/records, and copies requested for relabeling.
- Description of transformation or why the prior label was erroneous.
- Assessment of linkability, inference, or data recovery.
- Output C/I/A and remaining applicable obligation tags.
- Purpose, intended recipients, and usage conditions.
- Technical test results, independent approvers, and audit.

### 5.3. When you shouldn't downgrade—keep the label and request sharing permission

For example, Confidential customer records must go to a delivery carrier to fulfill shipments. Create a **minimal payload**, identify the recipient, use an approved API/flow, and keep the proper label on the data. Switching the entire customer store to Public just to pass DLP is fundamentally wrong.

## 6. Override scope must be exact

A label decision may apply at various granularities:

- **Field/column:** a specific field.
- **Row/record:** a record or conditional record set.
- **Dataset/table:** entire set at one version or data scope.
- **View/query result:** output restricted by fields, rows, and permissions.
- **File/document:** object potentially containing hidden parts and metadata.
- **Email/message:** body, quoted history, attachments, accessible links.
- **Pipeline output:** transformed data for a job version.
- **Container:** protection level of a folder, bucket, or storage system.
- **Time-bounded distribution:** a release copy for specific recipients.

**An override on an output does not automatically modify the source label.** If an aggregate report is approved Internal, the underlying transaction table may remain Confidential or Restricted. Create a separate asset ID for the report, storing its lineage and decision.

### 6.1. Multi-part files

An XLSX file has a public sheet and a sheet holding a customer list. Never downgrade the entire workbook just because the first sheet holds summary figures. Inspect hidden sheets, comments, formulas, data ranges, images, and retrievable metadata.

Similarly, a PDF masking text with black rectangles while preserving the text layer is not safely redacted. Viewing only the rendered image is insufficient to decide an override.

### 6.2. Scale and linkability

A seemingly non-identifying customer code can link to CRM. A small-group report can reveal the sole individual in a group. When downgrading, assess linkability against **auxiliary data sources recipients can actually access**, not just the file in isolation.

### 6.3. Container-level permissions

If a file is downgraded yet its containing bucket remains restricted, do not automatically open the bucket. Conversely, placing a Confidential asset into an Internal folder does not make the asset Internal. Destination environments must meet content protection requirements.

## 7. Who may propose, approve, and execute?

Sound governance separates these actions:

| Role | Responsibilities |
|---|---|
| **User/author** | Spot seemingly wrong labels, submit requests, and supply rationale |
| **Data owner** | Confirm purpose, business consequences, and decide within authority |
| **Data steward** | Maintain data dictionary, label taxonomy, lineage, review records |
| **Data custodian** | Implement label/permission changes in systems and verify copies |
| **Security** | Supply C/I/A rubric, check for omissions and DLP controls |
| **Privacy/Legal/Compliance** | Verify applicable obligations, sharing limits, and exception conditions |
| **Independent approver** | Scrutinize downgrade or publication requests by risk tier |
| **ML/Data science** | Analyze false positives/negatives, model drift, and labeling feedback |

**Data owner**, **steward**, and **custodian** are internal governance roles; they do not automatically equate to legal capacities such as controller/processor under applicable law.

### 7.1. Four-eyes principle

For high-impact downgrades, the proposer should not be the sole approver. Policy may require the Data owner alongside Security or an independent authority.

This rule is not merely "two Approve clicks." Approvers must read scope, evidence, inspect transformation outputs, and hold authority to reject. Systems must verify identity, permissions, and prevent one person using two accounts to bypass workflows where applicable.

### 7.2. Illustrative RACI

| Activity | Requester | Data owner | Security | Privacy/Legal | Custodian |
|---|---|---|---|---|---|
| Spot mislabel and create request | R | C | C | C when relevant | I |
| Verify content and purpose | C | A/R | C | C | R for systems |
| Analyze C/I/A impact | I | A | R | C | C |
| Assess obligation tags | I | C | C | A/R per workflow | I |
| Decide downgrade | I | A per authority | C/co-approve when required | C | I |
| Apply label/permissions to systems | I | A for request | C | C | R |
| Check propagation and enforcement | I | A | R verify | C | R deploy |
| Review expiration, rollback | C | A | R consult | C | R operate |

RACI is a template only. Organizations with specific regulations must define one ultimately accountable lead per decision rather than guessing from job titles.

## 8. Label override workflow from request to completion

~~~mermaid
flowchart TD
    A["Potentially wrong label detected"] --> B["Create request + asset ID + scope"]
    B --> C["Gather source label, lineage, permitted data view"]
    C --> D["Assess C/I/A, obligations, purpose, recipients"]
    D --> E{"Change type?"}
    E -->|Raise protection| F["Temporary protection when needed + review"]
    E -->|Downgrade or fix label| G["Verify content and evidence"]
    E -->|Sharing only| H["Keep label; assess sharing exception"]
    F --> I["Approve per authority"]
    G --> I
    H --> I
    I --> J{"Conditions met?"}
    J -->|No| K["Reject / request more info / keep unchanged"]
    J -->|Yes| L["Record versioned and scoped decision"]
    L --> M["Apply change at approved locations"]
    M --> N["Verify permissions, DLP, copies, downstream"]
    N --> O{"Enforced properly?"}
    O -->|No| P["Rollback / temporary protection / handle error"]
    O -->|Yes| Q["Close record, audit, and set review trigger"]
~~~

### Step 1 — Identify asset accurately

Use asset ID, system, data version, object type, and scope. Never allow forms stating just "project file" or "customer letter" when multiple versions may exist.

### Step 2 — Gather current labels and provenance

Inspect source label, inherited label, ML-suggested label, DLP results, and approval state. Store both **policy version** and **model version** if automation participated.

### Step 3 — Describe reason for label change

Require requesters to specify **what facts prove the label is wrong or context changed**, not just "need to send urgently." May attach references to evidence in an access-controlled store.

### Step 4 — Assess impact and obligations

Evaluate C/I/A, inference risk, scale, recipients, party roles, legal/contractual constraints, and remaining fields. Never infer labels from folder names or data length.

### Step 5 — Select the right decision type

If needing to share properly labeled data over an approved channel, use the controlled sharing workflow. For label fixes, downgrades, or reclassification due to transformation, an appropriate decision record is required.

### Step 6 — Approval

Verify authorized approver, four-eyes rule if needed, scope, and effective date. Never allow a technical admin role to substitute for business/legal approval.

### Step 7 — Apply and verify

Custodians update labels on the exact object and check **enforcement**: IAM, exports, DLP, email, APIs, storage, caches, search, downstream. If metadata changed yet permissions did not, status is incomplete.

### Step 8 — Monitor and review

Record reassessment conditions when schema, data, models, recipients, purpose, or policy changes. For temporary overrides, use an **explicit expiry or review deadline**; do not let temporary turn permanent due to forgotten follow-up.

## 9. Distinguishing three states: requested, approved, effective

A workflow system should track at minimum:

~~~text
REQUESTED:
  User submitted request; runtime label unchanged.

APPROVED:
  Authorized person agreed within defined scope.

EFFECTIVE:
  System applied decision accurately, verified in deployment.

EXPIRED/REVOKED/SUPERSEDED:
  Decision is no longer the current controlling source.
~~~

Key point: **approved does not equal effective**. If an API does not support sensitivity labels or a file is exported to a metadata-stripping format, compensating controls are needed or sharing must halt until destination protection meets policy.

### 9.1. Handling state errors

For instance, a label changed in the data catalog yet an old download copy still has public access. Do not mark complete. Reconcile copies, effective permissions, and consider revocation/remediation requests.

### 9.2. Consistency under competing requests

Two users simultaneously request overrides on one asset:

- Request A wants to downgrade Confidential → Internal.
- Request B discovers new fields requiring upgrade → Restricted.

If A was approved on an older version, it must never be applied blindly to the current version. Use **optimistic concurrency/version checks**: decisions apply only to the assessed asset version, source label version, and policy version. When the source changes, prior requests must be reassessed.

## 10. Conditions for downgrade or declassification

A downgrade request may be valid when:

- Old label was misapplied due to false positive with corroborating evidence.
- Source data was transformed into a genuinely less sensitive output.
- Content was validly published within exact scope and no restricted sensitive parts remain.
- A subset of data was separated from sensitive fields, creating a new asset and undergoing reassessment.

The workflow must prove **what changed** and **why consequences decreased**.

### 10.1. UI masking is insufficient

Suppose:

~~~text
Database:
  phone = 0901234567
  label = CONFIDENTIAL

Browser display:
  phone = ******4567

Network response:
  phone = 0901234567
~~~

One cannot downgrade an **API response** based on a masked UI. Data must be reduced at the exact sharing point, verifying responses, logs, and exports. Once an output genuinely restricted by fields is produced, a separate label can be considered for that output.

### 10.2. Tokenization and pseudonymization do not auto-anonymize data

A token can resolve back to the original value via a vault; a user ID can link to CRM. Downgrade evaluations must inspect who holds mapping tables, retrieval rights, and auxiliary data. Personal data obligation tags may still apply.

### 10.3. Aggregation requires inference checks

Reports by day/region may have single-person cells. Recipients holding external data can infer that individual and transaction info. Thus, GROUP BY or dropping name columns **does not prove Public**. Small groups, repeated queries, drill-down permissions, combinability, and recipients must be assessed.

### 10.4. Document redaction must remove real data

A black shape overlaid on PDF content does not necessarily remove the text layer. Before releasing a "redacted" copy, verify data cannot be extracted from content, comments, metadata, or attachments of that exact copy within reasonable inspection scope. Originals retain full protection.

## 11. When ML classifier and users disagree

Machine learning can predict labels from training samples. This prediction is a **candidate**, never automatically replacing an approved label.

| Situation | Recommended response |
|---|---|
| Model suggests Public, source approved Confidential | Keep source label, inspect model and real data; do not auto-downgrade |
| Model suggests Restricted, owner thinks Internal | Inspect detection evidence, false positives, and rubric; review |
| Unreadable attachment, model suggests Internal | Mark partial/unknown; do not treat entire document as safe |
| Model misses file with token | Raise temporary protection, remediate source, and add test |
| Reviewer confirms ML label is wrong | Log correction with rationale and gold label per workflow |
| User repeatedly overrides all alerts | Audit privilege abuse and alert quality; do not feed directly as training truth |

### 11.1. Feedback loops must not become data poisoning

If every end-user override is automatically fed into the training set, a group could deliberately mark sensitive data Public to corrupt the model. Use only **adjudicated feedback** with authorized reviewers, taxonomy version, scope, and trusted sources for retraining.

### 11.2. Do not measure success by driving overrides to zero

A classifier with few overrides is not necessarily good: users might hesitate to report errors or lack edit rights. Many overrides may reflect a weak model, ambiguous taxonomy, shifting data sources, or overly broad blocking policies. Analyze **reasons and consequences**, not just counts.

### 11.3. Confidence does not replace approval

A model score of 0.99 is not necessarily 99% probability of correctness, especially without calibration or when new data shifts from training distribution. Overrides still require evidence and consequence-based criteria, especially before downgrading/publishing.

## 12. Overrides and label inheritance

An asset can have many copies and derivatives. When labels change, examine source–destination relationships:

~~~mermaid
flowchart LR
    A["orders.delivery_contact\nSource label"] -->|Copy| B["Raw export\nInherited label"]
    A -->|Join| C["Analytics joined\nImpact may increase"]
    A -->|Mask / select| D["Delivery API view\nSeparate output label"]
    A -->|Backup| E["Snapshot\nLabel by content and scale"]
    C -->|Aggregate + review| F["Summary report\nMay reclassify"]
    D -->|Transfer| G["Delivery partner\nContractual controls"]
    B -->|Email| H["Attachment / mailbox\nCopy and label"]
~~~

### 12.1. If upgrading a source label

A previously Internal table is found to hold substantial personal data and upgraded to Confidential. Required steps:

1. Identify exact-content copies.
2. Locate dependent pipelines and outputs via data lineage.
3. Inspect permissions at each destination and block unsuitable sharing when needed.
4. Update metadata/labels/permissions for copies genuinely containing relevant data.
5. Revisit previously downgraded derived reports; do not mechanically escalate if content was genuinely reduced.
6. Record outcomes, unverifiable points, and open exceptions.

### 12.2. If downgrading an output

An inspected report approved Internal does not mean raw staging, snapshots, logs, or source databases are downgraded alongside it. Maintain a separate record for the **output asset** and leave source labels unchanged.

### 12.3. If historical classification is found wrong

With a history of Public on what is actually a Confidential file, identify exports/sharing endpoints active during the mislabeled window. Fixing it now does not undo past actions; incident assessment may be required.

## 13. Metadata and evidence for an override request

A decision record should include:

| Field | Why needed |
|---|---|
| **request_id / asset_id** | Identify request and asset precisely |
| **asset_version / scope** | Prevent applying decisions to other versions |
| **current_label / requested_label** | Record transition explicitly |
| **change_type** | Upgrade, correction, downgrade, reclassification, or sharing exception |
| **original_source / inheritance** | Know label origin and potentially impacted copies |
| **purpose / intended_recipient** | Define context; do not legitimize other purposes |
| **C/I/A assessment** | Per-dimension consequences and rationale |
| **obligation tags** | Remaining applicable laws/contracts and conditions |
| **justification / evidence_refs** | Rationale and evidence free of unnecessary real data |
| **requester / approver** | Authority and separation of duties |
| **approval_state / effective_state** | Avoid confusing approved with deployed |
| **validity / review_trigger** | Expiration or reassessment upon change |
| **policy/model versions** | Verify why the old label was produced |
| **downstream impact** | Copies, permissions, logs, APIs, emails, backups, test |
| **audit_events** | Record change history without overwriting old entries |

### 13.1. Separate records from sensitive content

Never attach real customer emails, card numbers, secrets, or health records to override tickets just to prove "it's sensitive." Reference source assets in access-controlled stores; evidence can be schemas, counts, field types, and test results.

### 13.2. Rationale must be structured and explanatory

Writing just "business need" or "false positive" is insufficient. Better example:

- **reason_code:** REDACTED_OUTPUT_VERIFIED.
- **change_scope:** redacted PDF copy, not source DOCX.
- **evidence_ref:** extraction and metadata verification record.
- **approved_purpose:** send approved public announcement.
- **remaining_conditions:** maintain integrity protection, edit permissions, and original file protection.

## 14. Illustrative YAML of a manual override record

The template below is a **hypothetical governance record**, not a lesson YAML file, and does not itself create an effective decision.

~~~yaml
override_request_id: OVR-DOC-2026-0041
record_type: label_override
status: pending_review

target:
  asset_id: docs.delivery_summary_public_candidate
  asset_version: "v3"
  scope:
    unit: reviewed_pdf_output
    includes: [approved_summary_pages]
    excludes: [raw_order_table, source_document]

source_classification:
  source_asset_id: orders.delivery_contact
  current_effective_label: CONFIDENTIAL
  source_label_version: "12"
  inherited_label: CONFIDENTIAL

proposed_change:
  kind: downgrade_after_verified_transformation
  requested_label: INTERNAL
  reason_code: VERIFIED_DATA_MINIMIZATION
  purpose: internal_operations_reporting
  external_publication_requested: false

impact_review:
  confidentiality: LOW
  integrity: MODERATE
  availability: LOW
  scale: internal_illustrative_scale
  rationale: direct_identifiers_removed_and_output_reviewed
  caveats:
    - small_group_inference_check_required

obligation_review:
  status: pending_legal_or_privacy_review
  references:
    - controlled_regulatory_assessment
  remaining_restrictions:
    - no_external_publication_without_separate_review

evidence:
  transformation_version: summary-pipeline-v3
  output_schema_ref: controlled_schema_reference
  redaction_test_ref: protected_test_reference
  lineage_ref: controlled_lineage_graph

governance:
  requested_by_role: reporting_author
  data_owner_role: order_data_owner
  security_reviewer_role: security_classifier_reviewer
  privacy_reviewer_role: privacy_when_applicable
  four_eyes_required: true
  approvers: []
  approved_at: null

execution:
  effective: false
  target_policy_version: null
  downstream_verified: false
  rollback_reference: approved_rollback_plan

validity:
  applicable_only_to_asset_version: "v3"
  review_triggers:
    - source_field_change
    - transformation_change
    - new_recipient
    - output_group_granularity_change
    - regulatory_or_policy_change
~~~

In the example, **status: pending_review** and **effective: false** clearly show the request is unapproved. Never auto-transition to approved merely because an approvers field exists in YAML. This record's status is distinct from lesson metadata status fields.

### 14.1. When is the template above no longer valid?

If the PDF adds pages, the report adds drill-down filters, or it is re-extracted from a new source schema, the "v3 only" decision must be reassessed. An override for one version does not automatically apply to future versions.

## 15. Pseudocode for safe override execution

~~~text
function requestLabelOverride(actor, asset, proposedLabel, rationale):
    assert actor.canRequestOverride(asset)
    assert rationale.hasDocumentedReason()
    assert asset.hasStableIdentityAndVersion()

    request = createImmutableRequestRecord(
        assetId = asset.id,
        expectedAssetVersion = asset.version,
        currentEffectiveLabel = asset.effectiveLabel,
        sourceLineageVersion = asset.lineageVersion,
        requestedLabel = proposedLabel,
        reason = rationale.reference,
        state = "REQUESTED"
    )

    if isHigherProtection(proposedLabel, asset.effectiveLabel):
        applyProvisionalProtectionIfPolicyAllows(request)

    return request.id


function approveOverride(approver, requestId):
    request = loadRequest(requestId)
    assert approver.isAuthorizedFor(request.changeType, request.assetId)
    assert request.hasRequiredEvidence()
    assert not violatesSeparationOfDuties(approver, request)
    assert currentAssetVersion(request.assetId) == request.expectedAssetVersion
    assert currentPolicyVersionIsCompatible(request)

    assessment = evaluateCIAObligationsAndOutputScope(request)
    if assessment.requiresMoreEvidence():
        return setReviewState(request, "NEEDS_MORE_EVIDENCE")

    if request.isDowngrade():
        assert assessment.declassificationEvidenceIsValid()
        assert requiredIndependentApprovalsSatisfied(request)

    decision = appendApprovedDecision(request, approver, assessment)
    return decision.id


function applyApprovedOverride(custodian, decisionId):
    decision = loadApprovedDecision(decisionId)
    assert custodian.canApplyInScope(decision.scope)
    assert decision.isCurrentAndNotExpired()
    assert assetAndPolicyVersionsStillMatch(decision)

    applyClassificationToExactScope(decision)
    updatePolicyBindingsAndDownstreamWhereRequired(decision)

    validation = verifyEffectiveLabelAndEnforcement(decision)
    if not validation.passed:
        containOrRollback(decision)
        appendAuditEvent(decision.id, "APPLY_FAILED", validation.reference)
        return "NOT_EFFECTIVE"

    appendAuditEvent(decision.id, "EFFECTIVE", validation.reference)
    return "EFFECTIVE"
~~~

This is educational pseudocode, not production code. Real systems must handle race conditions, retries, idempotency, multi-store sync, API failures, and irreversible sharing actions. **Metadata rollback cannot recall data that has already left governance control**, so copies and recipients must be assessed during incidents.

### 15.1. Disallow "self-approval" via API

Even with a two-step UI approval button, the backend must enforce authority checks. Never trust client-sent `requester_id` or `is_admin` parameters. Identity must be authenticated and decisions recorded in auditable logs.

### 15.2. Verify decision immutability

An approved decision record must preserve traceable history: do not overwrite old labels and rationales so only new values remain. Use append-only audits or protected versioning mechanisms depending on infrastructure and organizational needs.

## 16. Overrides in emails and attachments

Emails have subjects, bodies, quoted history, attachments, links, and recipient metadata. Someone wishing to downgrade an email must inspect **everything capable of reaching recipients**.

Example:

~~~text
Subject:               INTERNAL
Body:                  INTERNAL
Quoted history:        CONFIDENTIAL
Attached spreadsheet:  RESTRICTED
Whole message:         RESTRICTED (per conservative rule)
~~~

One cannot downgrade the entire email to Internal just because the newly written body holds no sensitive content. One can compose a new email, strip quoted history, replace the attachment with a field-reduced copy, and verify links. Then **assess the new output** under its own label without changing the original thread's label.

### 16.1. Links can also transmit access rights

Replacing a Confidential file with an "anyone with link" URL does not reduce risk. Systems must verify scope, who has access, expiration, downloads, logs, and forwarding capability. A URL containing an access-granting token can itself be sensitive information.

### 16.2. DLP override is not synonymous with downgrade

A DLP alert may false-positive on synthetic strings resembling ID numbers. If an authorized person verifies it is synthetic data and permits sending, the decision may be an **override of that specific alert** or fixing the output label. Do not globally downgrade the source data type or disable the pattern for all emails.

## 17. Overrides in databases, APIs, and ETL

### 17.1. Databases and data catalogs

A data catalog may store field-level labels while the database enforces RBAC only at table level. If one field is downgraded while remaining table data is still Confidential, read permissions on the whole table must not be opened. Views, column security, or separation mechanisms are required.

### 17.2. API responses

An endpoint may return different data depending on the user. Do not downgrade an endpoint as a single block if any role receives payloads containing sensitive info. Build response profiles and decide per **field allowlist, row scope, role, and purpose**.

### 17.3. ETL and reporting

A pipeline joining two sources can produce a new dataset more sensitive than either input due to linkability. An owner approving one aggregate report does not mean all staging tables and raw outputs in the pipeline are downgraded. Store transform versions and separate decisions per asset.

### 17.4. Message brokers

Events may gain a new schema adding personal data fields. If only the old label is inherited, consumers may receive data disproportionate to their permissions. When schemas change, re-check labels, consumer scope, retention, and dead-letter queues.

### 17.5. External partners

Recipients using different label scales may require mappings and corresponding control agreements. Never turn Restricted into Internal because a partner system supports only up to Internal. If suitable enforcement cannot be achieved, use another channel or halt sharing per policy.

## 18. Connecting overrides to minimization and masking

In many cases, users request a downgrade because an asset is hard to share. The right solution may be **minimization or masking**, not editing the source label.

| Need | Appropriate approach | Must source label downgrade? |
|---|---|---|
| Partner needs only address of assigned orders | Record/field-scoped API matching exact purpose | No |
| Report needs only total transactions | Create aggregate output; check inference | No; may review output label |
| Staff need only last 4 phone digits | Server-side masking by role | No |
| QA needs to reproduce a bug | Synthetic data or approved transformed copy | No |
| Publish customer report | Genuine redaction, verification, and publication approval | No; create separate release copy |
| Email with token blocked by DLP | Do not email tokens; use secret manager | No |
| Data mislabeled by classifier | Evidence-backed review and correction | Fix only the mislabeled asset |

**Transforming data into a lower-information form is a design action.** If output is reduced and receives a valid downgrade decision, the new label applies only to that output and must never propagate backward to the source.

### 18.1. Low labels do not auto-expand purpose

An Internal report may still be used only for approved purposes. Classification never replaces contracts or lawful conditions for using data in advertising, analytics, AI models, or onward sharing.

## 19. Overrides and retention, data deletion

Classification determines **how to protect**; retention determines **why to keep, for how long, start trigger, and end-of-life handling**.

For example, a record has high C because it holds a delivery address and certain fields required under documentary obligations. Downgrading a report stripped of addresses **does not** dictate whether the source database is deleted earlier or kept longer. Keeping/deleting must rest on separate purpose and grounds.

### 19.1. Do not use overrides to extend retention

If an asset shifts from Confidential to Internal, retention does not become "keep forever." Evaluate independently:

- Has the old purpose ended?
- Are any preservation obligations still active?
- Does the retention trigger belong to the original or the export?
- Does data persist in caches, search, logs, export files, or recipients?
- Is there an active valid deletion request or legal hold?

### 19.2. Do not bypass legal holds via low labels

A record held under an approved preservation requirement does not lose that obligation upon relabeling. Releasing a hold requires separate authority and records; labels do not replace that workflow.

### 19.3. When labels are fixed due to missed sensitive data

If review reveals logs or test held Confidential data mislabeled Internal, review retention, permissions, copies, and prior usage. Merely changing the label does not delete improperly exported or expired information.

## 20. Logs, backups, test, and unforgotten copies

### 20.1. Logs and audits

Override audits must suffice to show **who decided what, when, and on what evidence**, without copying raw sensitive content into logs.

Event example:

~~~text
event_id=OVR-EVT-481
override_id=OVR-DOC-2026-0041
asset_ref=DOC-OUTPUT-771
old_label=CONFIDENTIAL
new_label=INTERNAL
decision_type=DOWNGRADE_REVIEWED_OUTPUT
actor_role=approved_reviewer
policy_version=9
state=APPROVED_NOT_YET_EFFECTIVE
evidence_ref=CONTROLLED-REVIEW-REF
~~~

Do not record card numbers, tokens, customer data, or full documents in audits. `asset_ref` or project names can themselves occasionally reveal info, so audits also require classification and proper permissions/retention.

### 20.2. Backups and snapshots

Backups holding sensitive data copies still require protection commensurate with content/scale, even if a separate output was downgraded. When restoring old snapshots, systems may resurrect prior labels or policies; inspect **current label versions, access rules, deletion state, and retention state** before putting data into service.

### 20.3. Test environments

Copying production to test does not turn data Internal. If a team wants to override labels in test for dev convenience, check whether synthetic data or verified data-reducing transformations can substitute. If real data remains necessary, permissions and controls must match.

### 20.4. Export files and devices

Someone may download a file before its label is upgraded. After the new decision takes effect, old files on devices, emails, shared folders, or SaaS may remain stale. Lineage, inspection/revocation policies where authorized, and explicit recognition of uncontrollable gaps are needed.

## 21. Rollback, revocation, and handling errors

Not every override is right on the first try. Prepare ways to halt or reverse decisions within technical feasibility.

### 21.1. When an erroneous downgrade is discovered

1. **Halt further sharing expansion** per incident workflow.
2. **Temporarily raise protection** for identified assets and copies.
3. **Determine when** the low label took effect.
4. **Query audits** for export, download, email, API, or sharing actions that occurred.
5. **Scope recipients and copies** that accessed the data.
6. **Restore right labels/permissions** and verify enforcement.
7. **Assess notification duties or remediation** with authorized Security/Privacy/Legal leads.
8. **Fix root cause:** missing rubric, faulty classifier, uninformed approver, label-sync bug, or human error.
9. **Record evidence and run regression tests.**

**Label rollback does not pull already-distributed data back.** Clearly state what is verified, what depends on external parties, and remaining open tasks.

### 21.2. When an upgrade blocks legitimate work

Resolve via minimal data scope, dedicated views, role-specific access, or controlled sharing workflows—never arbitrarily downgrade the source label. If the upgrade was genuinely wrong, open a correction review and provide evidence.

### 21.3. Decision revocation

Decisions may be revoked upon expiration, new discoveries, or legal/policy changes. History must be retained under appropriate record-keeping rules; never erase past decision trails merely because they are no longer effective.

## 22. Monitoring and override governance quality

A manual classification program can be evaluated via metrics:

| Metric | Question the metric helps answer |
|---|---|
| Override requests by type | Are users mainly fixing false positives, downgrading, or upgrading? |
| Approved/rejected rate by reason | Are rubrics or workflows too ambiguous? |
| Review time by consequence | Are high-tier requests prioritized properly? |
| Rate of requests missing evidence | Are users guided to submit complete requests? |
| Self-approval block rate | Is SoD enforced at the backend? |
| Effective rate after approval | Are catalog and destination systems syncing labels/permissions? |
| Un-updated downstream copies/systems | Are there blind spots in lineage/propagation? |
| Expired overrides still effective | Are temporary labels being forgotten? |
| Rollback or reversed override rate | Does decision quality need improvement? |
| Downgrades preceding incidents | Are downgrades creating data-leak paths? |
| Conflict rate with ML/DLP | Should classifiers, data samples, or rules be improved? |
| Disagreements among reviewers | Are rubric calibration and training needed? |

### 22.1. Alerting on suspicious behavior

A team repeatedly downgrading Confidential → Public right before external export is a signal to inspect; so is an account approving many after-hours requests or downgrading without evidence. Do not conclude malicious intent from counts alone, yet audit and review are warranted.

### 22.2. Do not use low override counts as the sole KPI

If requests are hard to submit or users fear rejection, low override counts may merely mean **no one reports mislabels**. More important are error detection and proper remediation rates, label trustworthiness, destination enforcement, and prevented consequences.

## 23. Test suite for label override workflows

| Test case | Expected outcome |
|---|---|
| Unauthorized user submits request | May flag suspicion if policy allows, yet cannot directly edit labels |
| Proposer self-approves high-impact downgrade | Self-approval denied |
| Authorized approver lacks evidence | Placed in NEEDS_MORE_EVIDENCE |
| Confidential file copied to new location | Does not auto-downgrade if metadata drops |
| Model predicts Public against source label | Does not auto-override; creates conflict review |
| Unscannable attachment | Do not approve downgrade just because no sensitive data was seen |
| Aggregate report with single-person group | Does not auto-publish Public |
| Redacted PDF still has text layer | Test catches flaw and rejects downgrade |
| Validly transformed sample | Applies label only to approved output; preserves source label |
| Approved request yet asset changes version | Does not apply old decision; requires new review |
| Downgrade requested to send to partner | Routes to controlled sharing if downgrade lacks basis |
| Temporary override expires | Triggers review or reverts to appropriate protection policy; audited |
| Label changed in catalog, bucket still public | Marks deployment failed; remediates permissions |
| Source override affects downstream | Inspects lineage and updates/assesses each copy |
| Two orgs have differently defined "Restricted" | Do not map by name alone |
| User edits label to evade DLP | Checks authority, logs audit, denies if invalid |
| Email body Internal, attachment Restricted | Does not downgrade whole message while attachment remains |
| Backup restore carries old label | Checks current label/policy before serving |
| Test data copied from production | Retains protection requirements per real data |
| Downgrade does not alter retention | Preserves separate lifecycle policy; no auto-extension |
| Override revocation | Preserves history; updates current labels/permissions |
| Request fails mid-way across systems | Supports retry/idempotency and detects partial state |
| User changes display label only | Checks enforcement; does not falsely mark effective |
| Model retrained from unreviewed overrides | Rejected from official ground truth |
| Label fixed after mis-sending | Identifies recipients/copies and considers incident workflow |

### 23.1. Role-based permission tests

Tests must include direct API calls, not just UI actions. For instance, a requester tampering with request JSON to `role=approver` must be rejected by backend identity controls; users must not swap `asset_id` to another asset and inherit out-of-scope approval rights.

### 23.2. Propagation tests

Verify whether a label change on a file reflects in search indexes, DLP, email gateways, and label-supporting destinations. If propagation is unsupported, policy must state compensating measures and enforcement status.

## 24. End-to-end scenario: support reports and delivery data

An ordering platform has an **orders.delivery_contact** table labeled Confidential, used for delivery and support. The reporting team wants a dashboard tracking late deliveries by day and region.

### 24.1. Initial request

A data analyst exports a table containing name, phone number, address, and order ID, then uses GROUP BY to build a report. Automation inherits Confidential on the report. The analyst argues the result contains only date, region, and order count and wants to switch it to Internal.

**Never auto-approve immediately.** Verify:

- Does output truly hold only approved summary groups?
- Does the dashboard allow drilling down to individual orders or exporting raw rows?
- Do any region/date cells hold only one or very few people?
- Can any recipient combine with auxiliary data to infer individuals?
- Does the report store hidden fields, caches, query results, or other export files?
- Do Data owner and Security agree on the new C/I/A impact?
- Are output obligation tags and retention defined separately?

### 24.2. Right-scoped decision

If the report is minimized and verified with basis, the organization may approve **Internal for a specific output ID/version**, without altering the source table. Lacking small-group evidence, keep provisional Confidential or require data adjustments.

### 24.3. Copies requiring separate management

- **Raw staging:** still holds delivery details; keep commensurate label.
- **Dashboard summary:** approved label for specific output.
- **Summary CSV export:** verify fields and output label; do not auto-tag Public.
- **BI logs:** check for SQL statements, parameters, order IDs, or sensitive payloads.
- **Backups/raw snapshots:** continue protecting per contained data.
- **Dev/test:** use synthetic data or verified reduced copies.

### 24.4. If the dashboard changes three months later

The BI team adds a drill-down feature showing recipient names. The old Internal decision may no longer hold. Schema/view change triggers must route the output into review and restrict sharing when needed. Continuing to use the old override indefinitely is **label drift**.

## 25. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Override merely to send an email | DLP and purpose controls bypassed | Keep label, use controlled sharing |
| Proposer self-approves | Lacks separation of duties | SoD and independent review by consequence |
| Downgrade whole database for one low-sensitivity view | Opens raw data permissions | Create output asset and separate label |
| Public auto-assigned when scan fails | Uninspected file may hold sensitive data | Unknown/needs_review and temporary protection |
| Treat high ML score as authority | Model can be confidently wrong | Ground truth, review, and rubric |
| Hashed, tokenized, or encrypted means Public | Data can still be linked/decrypted | Real assessment prior to declassification |
| Combine C/I/A by averaging | Masks severe consequences | Maintain vector and approved rules |
| Downgrade with comment "false positive" | Lacks evidence | Reason codes, evidence, and adjudication |
| Override without asset version | Old decision misapplied to new data | Version checks and re-review triggers |
| Metadata changes yet permissions do not | Labels become cosmetic | Verify destination enforcement |
| Alter source label due to aggregate output | Downgrades all raw copies | Preserve lineage and exact scope |
| Override without expiry/review | Temporary labels persist indefinitely | Review deadlines and change triggers |
| Delete audits on rollback | Loses accountability | Protected history records |
| DLP audit logs hold raw real data | Protection tool creates leak copy | Minimize data and restrict audit permissions |
| Downgrade to shorten retention | Confuses classification with lifecycle | Retention per purpose/obligations |
| Ignore already-sent copies | Data remains downstream | Data map and scoped incident handling |
| Override production test data to Internal | Test environment lacks protection | Synthetic data or controlled exceptions |
| Auto-retrain model from every override | Accumulates mislabels and poisoning | Adjudicated feedback only |

## 26. Case study exercises

### Case A — DLP falsely blocks dummy string

An email describing test data contains a string resembling an ID number, yet holds no real people's info. DLP flags it Restricted; staff want to send the technical doc to an approved partner.

**Question:** Should system-wide policy be changed to delete the detection rule?

**Hint:** No. Verify synthetic sample, scope, and recipients. Create an asset correction or time-bounded specific DLP exception; do not remove rules protecting real content elsewhere. Save verified feedback to improve the classifier.

### Case B — Changing label due to encryption

A table holding personal info is encrypted. An admin wants to switch Confidential → Internal because "no one can read it without keys."

**Question:** Is this sufficient basis?

**Hint:** No. Encryption is a control; it does not reduce consequences if data is decrypted without authorization. Assess content, keys, permissions, and purpose; never use protective tech as a reason to downgrade.

### Case C — Obscured PDF content

A Restricted report becomes a PDF with black boxes covering names and phone numbers. The creator wants Public release. Technical inspection shows the text layer still holds original info.

**Question:** Which decision fits?

**Hint:** Deny downgrade. Perform real redaction removing actual data; inspect metadata/attachments and extractable content. Approve the new output copy only after verification and content publication review.

### Case D — Aggregate report with small groups

A report aggregates by day and region; most groups are large, yet one cell holds one customer. Model proposes Internal. Analyst requests Confidential → Public downgrade because names are gone.

**Question:** Why is the model insufficient to approve?

**Hint:** Evaluate inference and recipients, filters/drill-downs, auxiliary data, purpose, impact, and obligations. May need cell grouping, suppression, coarsening granularity, and output approval.

### Case E — Expired override

A sharing exception for Confidential data with a vendor was approved for one month. After two months, export rights remain open; ops claims "the label override was approved."

**Question:** What went wrong?

**Hint:** Sharing exceptions differ from label downgrades. Scope by recipient/purpose/duration and automated expiry checks are needed. Revoke overdue permissions, identify exports that occurred, and review for incident if warranted.

### Case F — Source label changes after approval

A downgrade request was approved for dataset v2. Before the custodian applied changes, v3 added health-info fields.

**Question:** Can the old approval be applied?

**Hint:** No. Decisions must check asset/source/policy versions; schema changes invalidate prior assessment bases. Keep appropriate protection and require re-review.

### Case G — Production copied to QA

A Restricted production table is copied to QA. QA wants to switch the label to Internal so more people can debug easily.

**Question:** Which solution should be chosen?

**Hint:** Never downgrade due to environment change. Prefer synthetic data or verified transformed copies; if real data is needed, require separate approval, commensurate protection, retention, snapshot/log controls, and deletion.

### Case H — Abused ML overrides

A team repeatedly edits model-proposed Confidential labels to Public, citing "customer needs data." These edits automatically enter the training set.

**Question:** Biggest risk?

**Hint:** Control bypass and data poisoning. Separate request, approve, and effective permissions; fulfill sharing needs per proper purpose and admit only adjudicated reviews into training data.

### Case I — Label fixed yet old copy still downloadable

A Public document was found to hold sensitive data and upgraded to Confidential. Catalog updated, yet old files in shared drives and email attachments remain accessible.

**Question:** Can this be marked complete?

**Hint:** Not yet. Lineage, copy scoping, permission revocation/adjustment where controllable, recipient checks, and incident workflow consideration are required. Source labels and permissions do not alter already distributed copies.

## 27. Checklist before completing an override

- [ ] Exact asset ID, version, and field/record/dataset/output scope identified.
- [ ] Current label, source label, ML-suggested label, and relevant lineage present.
- [ ] Correct type identified: correction, upgrade, downgrade, reclassification, or controlled sharing.
- [ ] C/I/A and consequences, scale, and linkability assessed.
- [ ] Obligation tags and legal/contractual scope to review recorded where relevant.
- [ ] Specific rationale and evidence stored via access-controlled references.
- [ ] Requester, reviewer, and approver properly authorized, with SoD when needed.
- [ ] Urgent upgrades have temporary protection measures and review deadlines.
- [ ] Downgrades have evidence of information reduction or proof the prior label was erroneous.
- [ ] No downgrading merely for encryption, UI masking, pseudonymization, or bypassing DLP.
- [ ] Source asset retains proper label if override applies only to a separate output.
- [ ] Hidden fields, quoted history, attachments, metadata, and links checked where relevant.
- [ ] Source/asset/policy versions verified before approval and application.
- [ ] Explicit states present: REQUESTED, APPROVED, EFFECTIVE, and REVOKED/EXPIRED.
- [ ] Label changes propagated or mapped properly where needed; runtime permissions verified.
- [ ] Data map reflects copies, exports, emails, SaaS, APIs, logs, backups, and test.
- [ ] Retention, legal hold, deletion, and purpose assessed **separately**, not inferred from labels.
- [ ] Audit history, rollback/containment, and partial-deployment handling plans exist.
- [ ] Temporary overrides have expiry or review deadlines; cannot silently become permanent.
- [ ] ML feedback is adjudicated, never pulled automatically from every override.
- [ ] Regression tests and evidence of functioning policies exist.
- [ ] Re-review triggers exist when content, scale, schema, recipients, or rules change.

---

**Key takeaway:** A **label override** is an **authorized, evidence-backed decision** to fix or change a label on the **exact asset and version**, not a way to skip controls. Upgrades need prompt response when sensitive data is discovered; downgrades must prove content, consequences, or context genuinely changed. Always separate **labels**, **sharing permissions**, **processing obligations**, and **retention**, maintain approval history, enforce at destination systems, and check copies across data lineage. Only when a decision is actually applied and verified in practice can an override be considered operationally complete.
