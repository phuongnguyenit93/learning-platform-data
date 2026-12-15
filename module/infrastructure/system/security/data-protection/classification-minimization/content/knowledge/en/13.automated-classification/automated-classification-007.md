# Human-in-the-loop

## 1. What is human-in-the-loop in data classification?

**Human-in-the-loop (HITL)** is the mechanism of placing authorized humans at key decision points in an automated classification workflow: verifying uncertain outcomes, evaluating sensitive or high-impact cases, resolving disagreements, and providing feedback to improve system quality. HITL does not mean **every document must be read manually**; rather, humans step in where automated decision-making could lead to insecurity, misuse, or unsubstantiated downgrades.

For example, a PDF scanner proposes **INTERNAL** because a document appears to be an internal guide. Yet the title names an unreleased project and the appendix contains customer contact numbers. Auto-publishing based on that initial output could expose sensitive information. HITL enables **holding a pending-review state**, routing the document to authorized viewers, recording the decision, and opening access only after required conditions are verified.

The **“Human-in-the-loop”** lesson belongs to the **Automated Classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing classification and data minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scopes; practicing masking, collection limits, retention, data deletion, and protecting logs, copies, and test data throughout the lifecycle. HITL is the mechanism **bridging tool recommendations with approval, enforcement, and verification accountability**.

After this lesson, learners can:

1. Distinguish **tool predictions**, **proposed labels**, **approved labels**, and **effective access decisions**.
2. Determine cases eligible for automation, cases requiring mandatory review, and cases requiring denial or quarantine.
3. Design reviewer assignment flows with least privilege, disagreement handling, escalation, and evidence storage.
4. Evaluate classification quality via precision, recall, false negatives, sample audits, and stability across asset groups.
5. Keep sensitive data out of tickets, logs, training sets, copies, and out-of-scope test environments.
6. Ensure labeling decisions propagate to APIs, search, BI, messages, caches, backups, retention, and deletion.

## 2. Terminology and responsibility boundaries

| Term | Meaning | Is it the final decision? |
| --- | --- | --- |
| **Classification taxonomy** | Label catalog and criteria, e.g., PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Foundational policy, not an individual file's label |
| **Category tag** | Data-type indicator: personal_contact, health_context, secret, financial | Aids assessment only; may require specific rules |
| **Detector/rule/model** | Recognizers via regex, schemas, DLP, OCR, language models, or statistical classifiers | No; can make mistakes and miss items |
| **Prediction** | Predicted label or category with indicators and confidence | No; must consider policy and context |
| **Proposed label** | Label suggested after aggregating signals | May not be permitted to reduce restrictions |
| **Approved label** | Effective label under policy or authorized decision | Valid within defined scope, version, and duration |
| **Review-required** | State indicating insufficient grounds or risky condition | Never a label treated as Public |
| **Policy enforcement** | Enforcing rights, field limits, recipients, and retention from trusted decisions | Must also check identity, purpose, and record scope |
| **Human reviewer** | Designated reviewer authorized to view appropriate scope | Acts within delegated authority, not unlimited rights |
| **Data owner** | Role accountable for asset governance and approving usage scope within authority | Does not replace processing grounds or other legal authorities |

Store **proposed labels** and **approved labels** separately. If a tool predicts INTERNAL while the data owner approved RESTRICTED, re-running the model **must never auto-downgrade the label**. When signals indicate a higher level is needed, the system may **temporarily raise protection or block sharing** per policy and route for formal handling.

### 2.1. Three layers of decision-making

**Layer 1 – Classification:** what information does the asset hold and what harm results from disclosure, alteration, or loss? **Layer 2 – Processing conditions:** is the purpose clear, necessary, and permitted under applicable policies, contracts, and regulations? **Layer 3 – Runtime permissions:** which fields, records, or messages may the current user or service access?

HITL at the classification layer yields **trustworthy labels**, yet **does not replace** Layers 2 and 3. A CONFIDENTIAL label does not itself grant access; a data owner's signature does not itself create a lawful basis; an individual's consent (where applicable) does not make data less sensitive.

## 3. Why automation alone is not enough

Each method carries distinct strengths and failure modes:

| Method | Strengths | Weaknesses requiring human oversight |
| --- | --- | --- |
| **Schema-based rules** | Explainable, fast, consistent on known columns | Misses sensitive details pasted into notes or files |
| **Patterns/regex** | Spots IDs or structured formats | False positives on dummy codes; false negatives on variant formats |
| **Metadata and provenance** | Tracks creator, app, folder, source label, recipients | Filenames/tags can be wrong, spoofed, or stale |
| **OCR/transcripts** | Brings images and audio into detection scope | Misses poor scans, wrong languages, occluded text |
| **ML/NLP/LLM models** | Detects context, flexible phrasing, inferred data | Fails on ambiguity, data drift, prompt injection, or miscalibrated confidence |
| **Human reviewers** | Understands purpose and impact, handles hard exceptions | Can be inconsistent, fatigued, lack context, or mis-assign access |

**False negatives** are dangerous when a RESTRICTED document gets labeled PUBLIC and exposed for public download. **False positives** also carry costs: genuinely public docs get locked, slowing business or flooding review queues. HITL balances both, weighted by impact and data destination.

For instance, a scan finding zero personal data **does not prove personal data is absent**. If a parser skipped attachments or OCR failed, store an **uninspectable** status rather than treating it as a reliable negative.

### 3.1. What detectors usually cannot know on their own

- Is a phone number in a document a **customer contact number**, a published hotline, or dummy test data?
- Is a PDF containing health info going to authorized specialists or queued for public posting?
- Could an aggregated table with names removed still identify an individual due to **small group size**?
- Does the document hold **hidden appendices, revisions, comments, screenshots**, or external links?
- Have processing purpose, legal/processing conditions, and sharing rights been verified by authorized roles?

These questions require cross-checking inventory, lineage, data owners, business necessity, and evidence; models alone lack sufficient context to approve everything.

## 4. Forms of human-in-the-loop

| Pattern | When to use | Notes |
| --- | --- | --- |
| **Pre-action review** | Before publishing, external sharing, or high-impact downgrades | Blocks flow until a qualified decision arrives |
| **Exception-based review** | Policy-violating patterns, classifier conflicts, unreadable files | Needs clear triggers and secure quarantine queues |
| **Sampling / post-decision audit** | Stable rules, low impact, high volume | Discovered errors must remediate the full affected scope, not just the sample |
| **Four-eyes review** | Downgrading highly sensitive data or public releases | Two reviewers must be independent per policy, not merely two clicks |
| **Adjudication** | Disagreement between reviewers or between model and reviewer | Needs an authoritative resolver, rationale, and evidence |
| **Active learning / feedback** | Selecting hard samples to improve detectors | Training reuse must be permitted and minimized |

**Human-on-the-loop** typically denotes supervising automated system operations rather than reviewing every decision. Naming varies in practice; what matters is defining **where humans must intervene, hold authority to halt or revise decisions, and what evidence is recorded**.

## 5. Automated classification architecture with a review loop

A pipeline should begin with **trusted sources and policies**, run automated classification, triage by risk, and only then translate labels into access rights:

~~~mermaid
flowchart TD
    A[Data inventory: owner, purpose, source label] --> B[Ingest object and verify source]
    B --> C[Least-privilege extractor, schema/OCR/metadata]
    C --> D[Rules, DLP, models propose labels and categories]
    D --> E[Policy engine assesses impact, confidence, changes]
    E --> F{Prohibited or ineligible condition?}
    F -->|Yes| G[Block sharing, quarantine, escalate to authority]
    F -->|No| H{Eligible for policy-based auto-decision?}
    H -->|No| I[Least-privilege review queue]
    I --> J[Reviewer inspects evidence, purpose, source]
    J --> K{Decision within authority?}
    K -->|No| L[Escalate or request more info]
    L --> I
    K -->|Yes| M[Approved label, conditions, and version]
    H -->|Yes| N[Apply pre-approved automated policy]
    N --> M
    M --> O[Enforce access, masking, retention, sharing]
    O --> P[Sync labels to copies and derived data]
    P --> Q[Testing, monitoring, sample audits, feedback]
    Q -->|Source, purpose, policy, or model changes| D
~~~

This diagram **does not imply every detector must read full raw data**. Designs should use minimal sufficient signals; scanning can run at the source, transmitting only indicators/categories or sensitivity-reduced snippets. For special data, verify processing conditions before routing to new tools or reviewers.

### 5.1. Fail-closed checkpoints

For flows requiring approved labels, **missing labels, missing policies, schema errors, extractor failures, expired reviewer permissions, or conflicting labels** must never fall back to PUBLIC. The system can:

1. Deny external exports or under-privileged access.
2. Set **REVIEW_REQUIRED** and apply cautious interim protection.
3. Quarantine with TTL, restricted access, and handling workflows.
4. Return error or reference codes free of sensitive data.

To avoid indefinite disruption, establish **queue owners, SLAs, and escalation paths**. Still, SLA delays never make an unsubstantiated decision valid.

## 6. Risk-based review triage matrix

Never use **a single global confidence threshold** across all labels and actions. Model certainty, error impact, label provenance, and intended actions are distinct axes.

| Scenario | Consequence if wrong | Suggested action |
| --- | --- | --- |
| Public doc with approved label, unchanged content, no added metadata | Low within verified scope | May auto-maintain label with sample audits |
| Message from Confidential asset prepared for approved consumer | Potential exposure or copy sprawl | Preserve source label; verify policy, schema, recipient |
| Classifier proposes **upgrade** from Internal to Confidential due to PII | Exposure if ignored | Temporarily protect higher, review as needed, log reason |
| Classifier proposes **downgrade** from Restricted to Public | Severe if wrongly lowered | Mandate transformation verification and appropriate approval |
| OCR failure or encrypted attachment | Unquantified uncertainty | Never assume clean; maintain restrictions, add checks |
| Document holding potentially active secret | Potential unauthorized access | Block spread, route to security/credential handling |
| Statistical set from sensitive sources, very small groups | Inference/re-identification risk | Review provenance, purpose, granularity, recipients |
| Sending dataset to new vendor or new AI purpose | Processing boundary shifts | Review conditions, owner, contracts, retention first |
| Normal sample with stable signals yet low confidence | Depends on label and destination | Impact-prioritized review, triage/audits |

### 6.1. Confidence is just one signal

Suppose a tool outputs a 0.96 score that a file is INTERNAL. You cannot claim 4% residual risk and auto-publish. Confidence may be **uncalibrated**; novel data, different languages, poor scans, or mixed documents behave differently from test sets.

If setting automated thresholds, **measure on representative evaluation data** and calibrate by content group, error type, and impact. Values like 0.90 are hypothetical; no "default safe threshold" exists for every enterprise or dataset.

### 6.2. Urgency does not grant authority

Emergency service recovery requests can enter an organization-defined **break-glass** workflow with authorized approvers, field/time limits, audits, and post-hoc review. Mandatory processing conditions cannot be skipped merely because a document needs rapid classification.

## 7. Designing work for human reviewers

Reviewers need **sufficient context to decide** without necessarily viewing all raw data. A good review UI shows at minimum:

| Information | Purpose | Exposure minimization |
| --- | --- | --- |
| Asset ID, version, hash/source ref | Identify exact object and version | Use opaque IDs, never customer names as IDs |
| Current and proposed labels | Show upgrade/downgrade direction and delta | Never apply proposed labels prior to approval |
| Categories, signals, check failures | Explain why review triggered | Prefer rule codes over raw PII snippets in dashboards |
| Purpose and recipients | Assess decision impact | Display exact use case, scope, planned change |
| Relevant evidence fields/spans | Inspect hard cases | Role-based masking/partial reveal; limit full-doc views |
| Source labels and lineage | Verify inheritance and derived data | Link to permissioned catalog |
| Permitted decisions | Approve, upgrade, request fix, deny, escalate | Map to authority; no policy-bypass buttons |
| Rationale, conditions, validity | Traceability and re-verification | Short forms with reason codes; avoid pasting raw sensitive text |

### 7.1. Least privilege for reviewers

- Authenticate and check **role, data domain, tenant, sensitivity, and review purpose**.
- Assign only reviewers with matching authority; never expose all tickets to everyone in ops.
- Prefer **features and masked spans**, opening raw content only when justified.
- Prevent saving screenshots, downloading files, or copying sensitive data into external notes.
- Audit **who, when, which asset, which version, and what action**; never log full payloads.
- Grant temporary access where needed, revoke upon completion; handle role transfers or departures.

**A reviewer viewing personal data samples is itself a processing activity.** Valid purpose and permissions apply; sending documents to external labeling vendors introduces a new recipient needing separate review.

### 7.2. Countering bias and reviewer fatigue

Showing model-proposed labels first can trigger **automation bias**, causing reviewers to agree without checking evidence. For critical cases, require independent assessment before revealing predictions, mandate rationales, or use dual reviewers. Track **label override rates**, inspection durations, inter-reviewer disagreement, and audit results to catch rubber-stamping.

Large ticket backlogs are not just a productivity issue; they degrade accuracy. Risk-based triage, sensible volume caps, and cutting false positives are part of data protection.

## 8. End-to-end decision workflow

### Step 1 – Ingestion and source identification

Identify data asset, owner, purpose, intended recipients, format, version, and storage location. Cross-check **approved source labels** if present. Never trust client- or attachment-asserted PUBLIC labels; never infer absolute certainty from folder names.

### Step 2 – Safe extraction and pre-classification minimization

For unstructured files, use permission- and resource-bounded extractors/OCR. Extract **necessary signals**, avoiding storing full copies in the review system when category flags suffice. Record incomplete scan status if unreadable. For untrusted prompts/docs, embedded malicious text must never alter policies or invoke tools.

### Step 3 – Executing rules and models

Combine schema signals, metadata, source catalogs, pattern detection, OCR/NLP, and policies. Record **model/rule version, detected categories, bounded evidence spans, scan coverage, parser errors**. Never treat model labels as authoritative decisions.

### Step 4 – Choosing the processing path

The policy engine determines whether an **approved non-downgrading auto-label** applies, whether review is required, or whether blocking is needed. Simultaneously weigh the impact of the **next action**: internal storage differs from public release or external SaaS transfer.

### Step 5 – Human review and disagreement handling

Authorized reviewers open minimal dossiers, inspect purpose, provenance, and evidence, and choose an outcome. For downgrades or high-consequence data, policy may require data owner or second-person approval. When evidence conflicts or exceeds authority, **escalate** rather than rushing approval to meet a deadline.

### Step 6 – Recording the decision

Store approved label, category, scope, asset version, policy version, decider/source, timestamp, rationale, conditions, expiry, and evidence references. Avoid raw PII/secrets in comments; link to separately permissioned evidence stores.

### Step 7 – Enforcement and propagation

Sync labels to **originals and derived copies** such as object stores, APIs, indexes, previews, caches, BI datasets, messages, logs, and relevant recipient systems. Derived copies may need separate evaluation after aggregation or redaction. Effective access must check **identity, purpose, tenant, and record scope**, not labels alone.

### Step 8 – Verification and feedback

Test unauthorized export blocks, read permissions, version-change updates, and deletion. Analyze false positives/negatives and reviewer notes to update **rules/models** via approved change processes. Measure quality and impact on critical flows before rolling out new classifier versions.

## 9. Division of responsibilities

| Role | Responsibilities in HITL |
| --- | --- |
| **Data owner** | Approves labels, usage/sharing scopes, and authorized exceptions |
| **Data steward** | Maintains taxonomy, data inventory, metadata quality, review workflows, and lineage |
| **Authorized reviewer** | Inspects evidence, decides within granted scope, explains rationale, escalates when needed |
| **Security** | Sets protection criteria, handles secrets, exposure risks, reviewer permissions, quarantine |
| **Privacy/Legal/Compliance** | Verifies processing conditions and applicable obligations for data groups, purposes, recipients |
| **ML/Data engineering** | Builds detectors, evaluates errors, calibration, data drift, rule/model versions, feedback pipelines |
| **Platform/Engineering** | Implements policy engines, access control, indexes, logs, retries, backups, retention, deletion |
| **Business owner** | Explains required outputs, outage tolerance, and mislabeling business impact |
| **Recipients/consumers** | Process data strictly within permitted purposes, fields, and durations |

One person may hold multiple roles, yet **proposers, checkers, and downgrade/exception approvers must be separated**. A reviewer clicking Approve does not replace legal requirements, nor grant blanket authority to accept un-delegated security risks.

### 9.1. Illustrative RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed:

| Task | Data owner | Steward | Reviewer | Security/Privacy | Engineering/ML |
| --- | --- | --- | --- | --- | --- |
| Design taxonomy and default rules | A | R | C | C | C |
| Detect and propose labels | A | C | I | C | R |
| Inspect uncertain/routine cases | A | C | R | C as needed | I |
| Downgrade sensitive assets | A/R | C | R or C per permissions | C or co-approve per policy | I |
| Verify special processing conditions | C | C | I | R per authority | I |
| Sync decisions across systems | A | C | I | C | R |
| Evaluate quality and drift | A | R | C | C | R |
| Handle exposure/spoofed-label incidents | C | C | I | R per procedure | R (technical) |

RACI must be tailored to real delegation structures. This table does not replace organizational approval policies.

## 10. Metadata of a review dossier

Keep audit records **without copying raw source data into tickets**. The YAML below shows a hypothetical case:

~~~yaml
review_id: review-doc-204
asset_id: documents.customer-attachment
asset_version: 5
owner_ref: customer-support-data-owner
review_purpose: verify_classification_before_external_release
current_approved_label: CONFIDENTIAL
proposed_label: INTERNAL
classifier:
  engine: document-classifier
  model_version: v3.2
  ruleset_version: rules-2026-11
  predicted_categories:
    - personal_contact_possible
    - contractual_terms_possible
  prediction_confidence: 0.88
  scan_coverage:
    text_extraction: complete
    embedded_attachments: incomplete
policy:
  policy_id: content-classification-v4
  requested_action: external_release
  required_review: true
  auto_downgrade_allowed: false
review:
  status: REVIEW_REQUIRED
  assigned_role: authorized-data-reviewer
  decision: null
  reason_codes: []
  evidence_refs:
    - controlled-content-scan-report
    - asset-source-and-lineage-record
  escalation_role: data-owner
access_during_review:
  default_policy: no_external_release
  raw_sample_access: explicitly_authorized_only
  queue_retention_ref: approved-review-queue-retention
downstream:
  - private-document-store
  - restricted-search-index
recheck_on:
  - source_version_change
  - purpose_change
  - recipient_change
  - rule_or_model_change
~~~

**Illustrative template only:** 0.88 is a hypothetical tool confidence score, **not meaning the document is "88% safe."** Because attachment scanning is incomplete and a downgrade is proposed for release, status must hold for review under the sample policy. References alone do not prove an approval is complete.

### 10.1. Governance states to separate

| State | Meaning | Default behavior |
| --- | --- | --- |
| **DETECTED** | Asset discovered, not yet adequately assessed | Maintain safe baseline protection |
| **PROPOSED** | Tool or rule suggested a label | Never use proposals to auto-open access against policy |
| **REVIEW_REQUIRED** | Insufficient evidence or mandatory approval | Block actions exceeding approved scope |
| **IN_REVIEW** | Assigned reviewer actively verifying | Provisional permissions and proper audit |
| **NEEDS_INFORMATION** | Missing source, purpose, or evidence | Gather info and re-check |
| **ESCALATED** | Beyond authority or disagreement | Hold protection limits until decided |
| **APPROVED** | Label/conditions confirmed within scope | Policy engine may enforce matching permissions |
| **REJECTED** | Downgrade/sharing request denied | Maintain appropriate label and permissions |
| **SUPERSEDED/EXPIRED** | Asset or policy changed version / expired | Never reuse stale decisions to open new access |

Someone authorized to **confirm labels** may lack authority to permit sharing with a new vendor or approve a new processing purpose. UIs must distinguish **reviewing a label from approving export/sharing rights**.

## 11. Pseudocode for triage and approval

The example below ensures policies **never auto-downgrade**, separates confidence from impact, and accepts reviewer decisions only from trusted sources:

~~~python
ORDER = {"PUBLIC": 0, "INTERNAL": 1, "CONFIDENTIAL": 2, "RESTRICTED": 3}

def triage(asset, scan, proposal, policy):
    current = asset.approved_label or policy.safe_default_label
    target = proposal.label

    if not scan.completed or scan.has_unexamined_attachments:
        return {
            "status": "REVIEW_REQUIRED",
            "effective_label": current,
            "reason": "scan_incomplete"
        }

    if scan.detected_active_secret:
        return {
            "status": "ESCALATE_SECURITY",
            "effective_label": "RESTRICTED",
            "reason": "secret_detected"
        }

    if target not in ORDER or current not in ORDER:
        return {"status": "REVIEW_REQUIRED",
                "effective_label": policy.safe_default_label,
                "reason": "unknown_label"}

    # Never automatically downgrade an approved label.
    if ORDER[target] < ORDER[current]:
        return {"status": "REVIEW_REQUIRED",
                "effective_label": current,
                "reason": "downgrade_requires_authority"}

    if asset.requested_action in policy.high_impact_actions:
        return {"status": "REVIEW_REQUIRED",
                "effective_label": target,
                "reason": "high_impact_action"}

    if not policy.is_auto_labeling_allowed(asset.kind, scan.category_tags):
        return {"status": "REVIEW_REQUIRED",
                "effective_label": target,
                "reason": "policy_requires_review"}

    return {"status": "AUTO_APPLIED",
            "effective_label": target,
            "reason": "approved_rule_applied"}

def accept_human_decision(review, reviewer, decision, trusted_service):
    if not trusted_service.is_authenticated_reviewer(reviewer):
        raise PermissionError("Reviewer identity not verified")
    if not trusted_service.authorize_decision(reviewer, review, decision):
        raise PermissionError("Insufficient review authority")
    if review.asset_version != trusted_service.current_asset_version(review.asset_id):
        raise ValueError("Source changed; reassessment required")
    return trusted_service.record_immutable_decision_reference(
        review.review_id, reviewer.identity_ref, decision
    )
~~~

**Pseudocode, not production implementation**: a complete policy must define actions blocked during review, multi-tenant routing, source verification, policy versioning, escalation rights, auditing, idempotency, and error handling. Model confidence is omitted because **no calibrated, approved threshold exists here**; never hardcode a "magic number" into publication rights.

**Note:** `AUTO_APPLIED` is valid only when an **automated rule was approved by the owner and competent authority**, not because a model declared itself confident. Classifier outputs must never serve as self-contained authorization or legal basis.

## 12. Evaluating human-in-the-loop quality

Measuring only overall accuracy hides critical error types. Suppose 99% of documents lack special data; a detector always predicting "non-sensitive" scores high accuracy while **missing every sensitive document**. Measure by category, label level, source type, and action type.

### 12.1. Confusion matrix

When testing a detector **spotting sensitive data** (sensitive = positive class):

| Outcome | Actually sensitive | Actually not sensitive |
| --- | --- | --- |
| **Tool flags positive** | True Positive (TP) | False Positive (FP) |
| **Tool flags negative** | False Negative (FN) | True Negative (TN) |

- **Precision = TP / (TP + FP):** among cases flagged sensitive, how many truly are.
- **Recall = TP / (TP + FN):** among truly sensitive cases, how many were caught.
- **False negative rate = FN / (TP + FN):** miss rate on sensitive cases.
- **False positive rate = FP / (FP + TN):** false alarm rate on non-sensitive cases.

**Hypothetical** evaluation of 100 files with trusted reference labels:

| Test outcome | File count |
| --- | ---: |
| TP | 18 |
| FN | 2 |
| FP | 5 |
| TN | 75 |
| **Total** | **100** |

Here **precision = 18/23 ≈ 78.3%**, **recall = 18/20 = 90%**, **false negative rate = 10%**. Never conclude "accuracy is enough to release Public" from these hypothetical figures: **two missed files could hold ultra-sensitive data**, and the sample may not mirror production documents.

### 12.2. Evaluating the entire review process

| Metric | Question | Risk if mismeasured |
| --- | --- | --- |
| **Recall by sensitive group** | Does the detector miss secrets, health data, IDs, or inferred info? | High average masks rare, high-risk groups |
| **Precision by source** | Do scans, emails, JSON, images, or chat differ in false alarm rates? | Queues clog with false positives |
| **Reviewer override rate** | How often do reviewers alter model-proposed labels? | Unusually low rate may signal automation bias |
| **Inter-reviewer agreement** | How closely do two independent reviewers agree? | High disagreement signals ambiguous taxonomy |
| **Review queue age/SLA** | How long do risky cases sit waiting? | Rushed reviews or data used prior to approval |
| **Escalation quality** | Do out-of-authority cases reach the right roles? | Reviewers approving outside their mandate |
| **Propagation lag** | How fast do label updates reach search, APIs, backups, consumers? | Exposure window post-discovery |
| **Post-review incidents/escapes** | How much data releases wrongly despite review? | Paper labels right yet enforcement broken |
| **Quality drift** | Does quality shift with new languages, file types, or model versions? | Stale thresholds become untrustworthy |

### 12.3. Sample audits must be independent

Evaluating only cases routed to review misses **false negatives in the auto-pass stream**. Perform controlled sampling of assets **deemed safe**, under-observed sources, and risk/sensitivity strata; reviewers must hold valid permissions and purpose to inspect them.

Audit sampling is not solely random; it can combine **representative samples, high-risk cases, new documents, and distribution-shifted data**. However, active sampling cannot replace representative independent evaluation when reporting precision/recall.

### 12.4. Data used to improve classifiers must also be minimized

Reviewer label corrections provide **valuable training signals**, yet organizations must never automatically copy every raw source file into training datasets. Store **features/categories, rationales, and adjudicated labels**; if raw content samples are truly needed, verify purpose, processing conditions, permissions, retention, transfer paths, and deletion capability. Never drop active auth secrets or special-category data into training sets casually.

## 13. Protecting review queues, logs, and evidence

Human review can inadvertently build a **second sensitive data store**: tickets, screenshots, long excerpts, temp files, model logs, notification emails, and feedback stores. To prevent this:

| Origin point | Risk | Data-reduction design |
| --- | --- | --- |
| **Review queue** | All reviewers see unclassified content | Show only IDs, labels, signals; open samples per permissions |
| **Case notes** | Reviewers paste raw ID numbers or secrets | Use reason codes and links to permissioned evidence |
| **Email/chat alerts** | Subjects and previews leak people/docs | Send only case ID, priority, deadline, controlled link |
| **Extractor/OCR logs** | Parser errors log full pages or sensitive filenames | Error codes, asset ref, scan coverage; no raw payloads |
| **Model requests/responses** | Inputs/outputs spawn extra sensitive copies | Check purpose, recipients, storage mode, retention |
| **Screenshots/temp downloads** | Leaks outside review tools | Restrict downloads, watermark if suitable, TTL, access control |
| **Audit trails** | Accidentally storing raw evidence or reviewer privacy info | Keep minimal decision events, separate access and retention |
| **Backups and staging** | Copying entire review repositories | Access controls, expiry schedules, synthetic test data |

**Closing a case does not justify keeping copies forever.** Reviews serve a specific purpose; once finished, enforce retention periods on evidence, temp files, queues, logs, and copies. If records require preservation for investigations or legal holds, document separate hold decisions rather than deleting arbitrarily.

### 13.1. Handling unwanted sensitive data

If a reviewed document contains an active token, third-party ID number, or unexpected health details, reviewers must not paste them into team chat. Follow the **access-restriction, incident-logging, and escalation** workflow. For tokens, evaluate revocation/rotation; for personal data, assess processing scope and contextual obligations.

## 14. When labels change, what must downstream systems do?

An HITL decision only takes effect when **copies and consumers receive updated policies**. For instance, a file initially marked INTERNAL enters search. Upon review, payroll data is discovered and it upgrades to RESTRICTED:

1. **Source store:** update label and restrict view/download rights.
2. **Search index:** update ACLs, stop serving snippets/thumbnails to unauthorized users; inspect query caches.
3. **APIs/messages:** attach new labels or policy refs; block out-of-scope consumers.
4. **BI/analytics/AI:** identify derived copies still holding protected details; review access and retention.
5. **Exports/links:** revoke or restrict links within system capability; identify downloaders and residual risk.
6. **Logs and queues:** check for sensitive payloads/metadata; adjust retention and access.
7. **Backups:** govern per policy to prevent restores from reviving stale labels or revoked access.
8. **Evidence:** log discovery timestamp, enforcement timestamp, and runtime verification results.

Upgrading a label **does not automatically delete data**. Likewise, deleting or de-identifying data post-purpose must cover databases, object stores, indexes, OCR, embeddings, queues/DLQs, backups, and third parties; immutable backups need controls until expiry and post-restore reconciliation. Never claim "deleted everywhere" without proof.

### 14.1. Re-review after transformations

When a RESTRICTED document is transformed into statistics, summaries, masked versions, or embeddings, the label **does not automatically drop**. Authorized personnel must evaluate remaining content, linkability or inference about individuals, and recipients. Small-group aggregates can still expose source details.

## 15. Special scenarios and common pitfalls

| Scenario/pitfall | Problem | Remedy |
| --- | --- | --- |
| **LLM says "99% safe"** | Confident phrasing does not replace calibration and evidence | Evaluate performance by impact; never equate confidence with approval |
| **Document contains prompt injection** | Text may try instructing models to bypass policy | Treat file content as untrusted data; enforce permissions outside models |
| **Encrypted or parser-failed file** | Unseen content does not mean non-sensitive | Review-required, interim controls, verification path |
| **Reviewing only model-flagged sensitive samples** | Misses false negatives passed automatically | Independent audits including auto-passed streams |
| **One reviewer approves all exceptions** | Authority overreach, bias, fatigue | Clear RACI, tiers, dual approval when required |
| **Downgrading because screen UI masks data** | Raw data and other copies remain intact | Assess transformations and permissions on every copy |
| **Deleting source file while keeping training samples** | New purpose and copies go unchecked | Retention, processing conditions, sample deletion workflow |
| **Source label changes while search keeps old ACLs** | Sound decision fails to enforce real protection | Sync ACLs and test search post-label-change |
| **Deploying new model version untested** | Drift, new false negatives, wrong categories | Regression testing and approval prior to rollout |
| **Review queue lacks TTL** | Raw data lingers, reviewer permissions sprawl | Minimal metadata, retention, cleanup |
| **High accuracy so humans removed completely** | Rare/catastrophic cases still slip through | Risk-based HITL, independent audits, kill switches |
| **High label blocks every valid action** | Disrupts legitimate business operations | Separate labels, purposes, and permissions; scope access properly |

### 15.1. Security requirements for the review system itself

HITL does not give reviewers blanket rights to download every file. The review platform is **a sensitive-data processing system**, requiring identity/session security, role/record/tenant permissions, expirations, access audits, export caps, notification leak prevention, untrusted-content isolation, and dedicated incident workflows.

## 16. Exercise: classifying customer support files before sharing

**Context:** A support application handles thousands of requests daily across chats, PDFs, screenshots, and CSVs. A pipeline auto-classifies using regex, OCR, and a language model. The team wants to send selected data to external BI/AI tools. Three cases arise:

- **Case A:** A PDF named **guide.pdf**; the detector suggests INTERNAL at 0.94 confidence; an image appendix is unreadable. A user requests public release.
- **Case B:** A support ticket contains a real phone number, an active API token, and a bug description. The detector spots the token, while the contact number lacks a standard format.
- **Case C:** A monthly/provincial statistical table aggregated from health data; the detector finds no names or IDs, yet some cells represent only one or two individuals.

The review queue currently displays **full text of every case to all staff**, reviewers only have an Approve button, logs save raw snippets, and label changes never update search index permissions.

### 16.1. Requirements

1. Which path should each case take—automated, review-required, block, or incident escalation? Why?
2. Does Case A's 0.94 confidence prove it is safe to publish?
3. How must the review UI, permissions, and evidence change to reduce data exposure?
4. What protective actions beyond relabeling does Case B require?
5. What inferences and sharing boundaries must Case C evaluate?
6. Propose how to measure detector performance and reviewer quality, including false-negative audits.
7. List end-to-end tests proving new labels enforce across sources, search, APIs, BI, logs, backups, and test environments.

### 16.2. Reference answer guide

**Case A:** block release and require review. Scan is incomplete due to the unreadable image appendix, and the requested action is public release. High confidence does not rule out sensitive data in unread regions or missed categories. Reviewers must inspect originals/appendix paths within authorized scope and optionally produce a redacted version if conditions pass.

**Case B:** classify cautiously, block sharing to unapproved recipients, and escalate to handle the **active secret**. Do not copy the token into tickets/logs; scope exposure and revoke/rotate as needed. Assigned support staff may view data needed to resolve the bug, while BI or external models receive only data minimized to permitted levels.

**Case C:** lacking direct identifiers does not prove anonymity; one- or two-person groups are easily inferred when paired with schedules or external data. Evaluate small groups, overlapping filters, linkability, and recipient processing conditions. Choose coarser aggregation or withhold granular results.

**Review UI:** scope reviewers by asset owner, tenant, and sensitivity; display IDs, versions, labels, and minimal signals, opening raw content only when needed. Provide approve/deny/revise/escalate choices with reason codes, never requiring pasting raw snippets. Downgrades/external releases require proper authority; queues and evidence require retention.

**Quality measurement:** use reference-labeled verification sets, measuring per-group precision/recall, false negatives on auto-passed cases, inter-reviewer disagreement, override rates, queue wait times, and permission-propagation errors. After pipeline fixes, test poor OCR, spoofed labels, versioned file edits, encrypted files, small-group stats, and out-of-scope sources.

**End-to-end:** when a label upgrades, verify unauthorized users cannot download sources or view snippets; APIs return only allowed fields; BI/AI receive no unapproved payloads; logs exclude raw secrets/PII; backups and restores do not resurrect stale labels/permissions; staging uses synthetic data; copy handling and retention evidence exists.

## 17. Human-in-the-loop implementation checklist

- [ ] Taxonomy, categories, and labeling policies have owners, versions, and clear criteria.
- [ ] Separated **prediction, proposed label, approved label**, and runtime access decisions.
- [ ] Triage considers impact, purpose, action type, provenance, and calibrated confidence.
- [ ] **No auto-downgrades** or external sharing expansions solely because a model is confident.
- [ ] Parser/OCR errors, missing labels, or undefined policies trigger safe defaults and review.
- [ ] Review queues have owners, risk-based prioritization, SLAs, backlog controls, and escalation.
- [ ] Reviewers have least privilege, view only needed content, and are audited.
- [ ] UIs display provenance, version, categories, rationale, purpose, and recipients.
- [ ] Disagreement resolution, authoritative sign-off, and dual approval exist where policy requires.
- [ ] Decisions record label, asset version, policy version, reason, evidence, conditions, and date.
- [ ] Outcomes enforce at sources, APIs, search, indexes, events, caches, BI, AI, and copies.
- [ ] Negative access tests and post-relabel/revocation tests exist.
- [ ] Governed logs, tickets, screenshots, queues, training samples, staging, backups, and retention.
- [ ] Precision, recall, and false negatives measured per category alongside audits of auto-passed samples.
- [ ] Tracked overrides, reviewer disagreement, wait times, drift, and enforcement quality.
- [ ] Workflows exist for secrets, personal data, out-of-authority cases, and incidents.
- [ ] Deletion workflows for data/derived copies and restore/replay checks exist post-purpose/retention.
- [ ] Model, rule, schema, purpose, partner, or storage changes trigger re-evaluation.

**Key takeaway:** Human-in-the-loop transforms automated classification from **"models guessing labels"** into **"accountable, evidence-backed decision workflows."** Humans do not need to read every file, yet must engage wherever uncertainty, conflicts, or severe consequences arise; only authorized roles may downgrade labels or approve exceptions. Approved labels must then be enforced and verified across every data touchpoint, while protecting review queues, logs, copies, test data, and deletion lifecycles themselves.
