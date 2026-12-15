# Review classification result: Reviewing automated data classification results

> **Chapter:** Automated Classification  
> **Scope:** Verifying, approving, correcting, and validating data labels proposed by automated rules or models; linking with inventory, processing purpose, minimization, masking, sharing rights, retention, deletion, and protection of logs, copies, and test data.

## Learning objectives

After this lesson, learners can:

1. Distinguish **automated classification results** from **approved classification decisions**, and identify when human review is required.
2. Design result records capturing **asset identity, taxonomy version, model/rule version, evidence, confidence, coverage, and state** for traceability.
3. Build **risk-based review queues**, conditional auto-acceptance policies, and rules routing uncertain or protection-lowering cases to authorized personnel.
4. Assess label correctness using **business context, sensitivity, accuracy, provenance, transformations, and purpose**, not merely a model probability.
5. Distinguish **false positives** from **false negatives**, and understand precision, recall, sampling, calibration, drift, and metric limitations.
6. Execute the **review → adjudication → approval → policy update → runtime verification** workflow with auditing and change governance.
7. Verify label impact across APIs, events, logs, files, OCR, backups, test data, retention, and data recipients.
8. Design test suites and operational checklists preventing unreviewed or wrong labels from serving as valid processing evidence.

## 1. What is reviewing classification results?

**Reviewing classification results** is the process of **verifying, confirming, or modifying classification outcomes proposed by automated systems** before relying on them to determine protection levels, access scopes, processing activities, or risky lifecycle actions.

An automated classification system may analyze:

- Table names, columns, JSON fields, schemas, and asset types.
- Content samples from data permitted for inspection.
- PDFs, images, OCR text, chat content, or unstructured documents.
- Source lineage, transformations, consumers, and storage locations.
- Format rules, keywords, business dictionaries, or ML models.

Outputs may propose **data categories** (email, financial, health, identifiers), **classification levels** (e.g., Confidential/Restricted), identifiability flags, or re-evaluation triggers. Yet these proposals can still be **wrong, incomplete, or devoid of context**.

Examples:

- A scanner spots a citizen-ID-like string inside a product-SKU column and proposes Restricted. This may be a **false positive** needing review.
- A scanner misses sensitive details in a handwritten ID photo and proposes Public. This could be a dangerous **false negative**.
- A field holds only a verified-status flag yet pairs with a patient ID; that derived output can still disclose health information.
- A shipping-address column is accurately labeled Confidential, yet business users want to stream raw values to analytics. **An accurate label does not legitimize a new purpose.**

This is why **automated classification and result approval must be separated into two verifiable governance steps**.

### 1.1. Goals of review

The goal is not forcing humans to read every data row. Instead:

1. Prevent erroneously low labels from weakening protection.
2. Reduce erroneously high labels that impede operations needlessly.
3. Confirm **accurate data category, scope, and context** beyond mere regex matches.
4. Record decision evidence, uncertainty, and observation limits.
5. Bind decisions to real controls and downstream systems.
6. Improve classifiers **without turning reviews into a new source of sensitive data copies**.

## 2. Distinguishing four entities in the workflow

Never collapse everything into one "classification" field.

| Entity | Meaning | Example |
|---|---|---|
| **Observed signal** | Technical indicator detected | Phone-number-like string pattern in a column |
| **Proposed label** | Label inferred by model/rule | data_category = personal.contact.phone |
| **Approved classification** | Conclusion confirmed by accountable authority per policy | classification = Confidential |
| **Effective protection** | Control actually enforced by systems at runtime | Raw phone omitted; only authorized services read it |

A scanner can propose the right label while **effective protection** fails if an API emits phone numbers into events and logs. Conversely, while deciding between Confidential and Restricted, an organization can apply stricter interim controls **aligned with taxonomy and risk**, without marking the review complete.

### 2.1. Labels are multi-dimensional data

**Health** or **identity document** is an *information category*; **Restricted** is a *protection level*; **delivery_notification** is a *purpose*; **retention_policy_ref** is a *lifecycle rule*. These dimensions coexist.

When reviewing a proposal, check which dimension the system predicted. Classifying a **data category** never proves **processing basis**, **sharing rights**, or **retention periods**.

## 3. Review based on asset context, not just field names

Names like "id", "code", "number", "location", "metrics", and "status" are highly ambiguous. Identically named fields across different systems, workflows, and transformations can need vastly different controls.

Reviewers should receive minimal information about:

| Attribute | Question |
|---|---|
| **Asset identity** | Which system, environment, object, and column/path holds the data? |
| **Version and timestamp** | Which schema/model/policy version applied, and when was it scanned? |
| **Data lineage** | Where did data come from, and how was it transformed? |
| **Data category** | What is the actual content type? Can it link to individuals? |
| **Processing purpose** | Which specific purpose does it serve? |
| **Consumers** | Who or which services receive it, under what rights and duties? |
| **Granularity** | Does the label cover a table, column, record, file, image region, API, or derived output? |
| **Copies** | Does data flow through events, logs, caches, analytics, backups, or tests? |
| **Current policy** | Are approved labels or active exceptions already in force? |
| **Coverage** | Did the scanner inspect real content, metadata only, or partial samples? |

**Matching field names do not mean identical assets.** Reconcile using composite keys (environment, system, namespace/object, field path, asset version); if aliases remain unmapped, review identity first.

## 4. What must an automated classification result contain?

Results need a reproducible, suitably explainable structure—not a standalone label string.

~~~yaml
result_id: CLS-DEMO-011
asset:
  id: prod/commerce/orders/recipient_phone
  version: schema-v5
  environment: production
classification_task:
  dimension: data_category
  taxonomy_ref: company-data-categories-v2
prediction:
  proposed_labels:
    - personal.contact.phone
  confidence_score: 0.91
  confidence_semantics: model_specific_score
engine:
  type: rules_and_model
  rule_set_version: pii-rules-v6
  model_version: category-classifier-v4
evidence:
  signals:
    - schema_name_match
    - format_pattern_match
  sampling_scope: approved_sample
  raw_value_in_result: false
coverage:
  status: partial
  reason: not_all_partitions_scanned
review:
  state: pending
  assigned_owner: commerce_data_owner
  approval_ref: null
~~~

All IDs and versions are **synthetic**, representing no real product or scan output.

Especially critical fields:

- **Source and versions:** identify which rule/model produced the label for re-evaluation when algorithms change.
- **Taxonomy version:** prevent comparing sensitivity across systems with incompatible definitions.
- **Confidence semantics:** 0.91 may be a model-specific score, not automatically a 91% true probability.
- **Coverage:** incomplete scan scopes cannot prove an entire asset lacks sensitive data.
- **Provenance:** track whether results stem from rules, models, lineage, or approvers.
- **Evidence minimization:** retain just enough proof for accountability without copying raw personal data into queues.

## 5. Lifecycle of results and review decisions

Illustrative workflow:

~~~mermaid
flowchart TD
    A[Classifier generates proposed result] --> B[Normalize asset, taxonomy, version]
    B --> C[Assess risk and coverage]
    C --> D{Eligible for policy auto-accept?}
    D -->|Yes| E[Record auditable decision]
    D -->|No| F[Permissioned review queue]
    F --> G[Reviewer inspects evidence and context]
    G --> H{Conclusion}
    H -->|Agree| I[Approve proposed label]
    H -->|Modify| J[Correct label and rationale]
    H -->|Insufficient| K[Needs evidence / defer]
    H -->|Conflict| L[Adjudication / second review]
    K --> F
    L --> I
    L --> J
    E --> M[Sync policy and metadata]
    I --> M
    J --> M
    M --> N[Reconcile runtime and copies]
    N --> O{Verification passed?}
    O -->|Yes| P[Closed + evidence]
    O -->|No| Q[Remediation / reopen]
    Q --> N
~~~

States to consider:

| State | Meaning | Transition condition |
|---|---|---|
| DETECTED | Automated result generated | Has result ID, asset, and version |
| NORMALIZED | Dimension/taxonomy standardized | Verifiable asset identity and label mapping |
| TRIAGED | Risk and priority evaluated | Accountable person/group assigned |
| PENDING_REVIEW | Awaiting evidence inspection | Never presented as an approved label |
| NEEDS_EVIDENCE | Missing data, coverage, or context | Gather evidence within permissions |
| IN_REVIEW | Authorized reviewer actively inspecting | Fixed ownership and result version |
| ESCALATED | Requires second review or specialist | Recorded rationale and adjudication path |
| APPROVED / CORRECTED | Conclusion formally verified | Has reviewer, rationale, and version |
| REMEDIATION_PENDING | Runtime path needs fixing | Has owned remediation tasks |
| REVERIFIED | Policies and live paths re-checked | Has testing evidence |
| CLOSED | Conclusion and related fixes complete | Zero blockers inside evaluated scope |

An **approved** result does not mean every system has synced labels and controls. Separate **review decision** from **remediation completion**.

## 6. Which cases require mandatory review?

Never apply a single confidence threshold across all data types.

Triggers to route into queues:

1. **Proposed classification downgrade** relative to an approved label.
2. **Conflicts between scanner and owner**, source and derived, or source/target taxonomies.
3. **High-sensitivity content or significant security risks**, even with high scores.
4. **Images/PDFs/OCR or free text** showing personal-data cues where tools scanned partially.
5. **Coverage gaps**, connector failures, tiny samples, or unrepresentative data.
6. **Newly combined multi-source data** elevating inference/identification risk.
7. **Proposals to add new purposes, consumers, or exports**.
8. **Labels impacting retention/deletion**, especially active legal holds or exceptions.
9. **Near-threshold or uncalibrated outputs**, or rule–model disagreements.
10. **Schema, model, policy, or data-distribution shifts**, suggesting stale prior labels.

Even auto-accepted cases require **periodic audit sampling**, preserved provenance, and revocation on drift. Never run automation without re-evaluation mechanisms.

### 6.1. Conditional auto-acceptance

A policy may permit auto-acceptance only when **all** conditions hold:

- Asset and data types sit within tested domains.
- Patterns/rules passed quality evaluation for that data category and impact level.
- Provenance, taxonomy, model version, and scan coverage are established.
- No downgrade of approved labels and no expansion of recipients/purposes.
- No conflicts, ambiguities, or special sensitive data needing specialists.
- Monitoring, post-audit sampling, rollback, and auditing are active.

**Auto-acceptance is not a default privilege for high scores.**

## 7. Confidence scores: interpret properly and do not equate with quality

A classifier may return 0.92 for Health data. That may reflect only relative class preference inside the model, never guaranteeing 92% of 0.92-scored predictions are correct.

Distinguish:

- **Classification confidence:** score emitted by a model or rule for a prediction.
- **Calibration:** alignment between predicted scores and empirical accuracy on suitable data.
- **Accuracy:** fraction of correct predictions on a ground-truth set within defined bounds.
- **Precision:** among sensitive predictions, the fraction that are true.
- **Recall:** among truly sensitive items, the fraction detected.
- **Coverage:** share of systems and data successfully scanned/evaluated.

A model with high accuracy on routine data can still miss **rare sensitive cases** when labels are imbalanced.

### 7.1. Thresholds must tie to error consequences

Both error types carry distinct impacts:

- **False negative:** truly sensitive data under-labeled or missed, risking improper access/sharing.
- **False positive:** ordinary data over-labeled, blocking workflows, inflating reviews, and hindering legitimate access.

For high-risk data, minimizing false negatives may take priority. Yet operational safety, availability, and accountability matter too; never choose policies that block everything without evaluating practical impact.

No universal threshold like 0.7, 0.8, or 0.95 suits every classifier. Any chosen value must bind to **model, evaluation set, data category, impact level, and policy decisions**.

## 8. Computing precision, recall, and reviewing an example

Suppose we review a synthetic test dataset where **positive** means "contains personal data in the target detection group."

| Ground truth / Prediction | Predicted positive | Predicted negative |
|---|---|---|
| Actually positive | TP = 72 | FN = 18 |
| Actually negative | FP = 12 | TN = 98 |

Metrics:

~~~text
Precision = TP / (TP + FP) = 72 / 84  ≈ 85.7%
Recall    = TP / (TP + FN) = 72 / 90  = 80.0%
Accuracy  = (TP + TN) / (TP + FP + FN + TN)
          = 170 / 200 = 85.0%
F1        = 2 × Precision × Recall / (Precision + Recall)
          ≈ 82.8%
~~~

Here, **18 positive cases were missed**. 85% accuracy hides whether those misses were health records, ID numbers, or sensitive images. Reviewers must **break down errors by label, format, source, language, and impact**.

### 8.1. Review sets must match evaluation objectives

Sampling only scanner-flagged positives measures precision on reviewed alerts yet **cannot estimate recall** overall, because false negatives sit inside unflagged items.

Include **negative samples**, per-source samples, rare cases, and independent checks; document inference limits for every metric. When real sensitive prevalence is tiny, precision shifts sharply with prevalence. Never copy benchmarks from one environment as direct proof for another.

### 8.2. Macro/micro and per-group errors

In multi-label settings, analyze each category separately—contact, financial, health, ID docs, access secrets, and combined risks. Rare categories can suffer low recall despite strong micro averages. State formulas and datasets explicitly rather than claiming a single "95% good classifier."

## 9. Sampling strategies for review

You need not inspect every record, yet bad sampling skews assessments badly.

A blended design:

1. **Risk-based sampling:** prioritize potential downgrades, external shares, or high-impact data.
2. **Stratified sampling:** sample across formats (tables, JSON, images, PDFs, OCR, logs), sources, languages, taxonomies, model versions, and sensitivity tiers.
3. **Random audit samples:** draw randomly inside each group to spot unexpected failures.
4. **Uncertain samples:** inspect borderline scores or model disagreements.
5. **Negative samples:** intentionally review items predicted non-sensitive to measure misses.
6. **Change-triggered samples:** increase audits when schemas, models, pipelines, sources, or recipients change.
7. **Adversarial/edge cases:** blurry images, accented text, polysemous terms, multi-category items, dummy codes prone to confusion.

### 9.1. Example sampling plan table

| Stratum | Rationale | Review path |
|---|---|---|
| New field introduced into events | Risk of sharing unapproved labels | Inspect every high-risk new field |
| Images/OCR recognizing docs | False negatives on handwriting and backgrounds | Permitted image samples, multimodal review |
| Column named "metrics" from health source | Field name may mask true content | Inspect lineage and suitable samples |
| Logs with debug newly enabled | Risk of duplicating raw data | Inspect schemas and error-path outputs |
| Aggregated data | Potential small-group inference | Assess aggregates before downgrading |
| Fields predicted negative | Catch missed sensitive data | Random sampling by source/format |

**Never pick arbitrary sample counts and call them statistically guaranteed.** Sample sizes depend on purpose (catching rare bugs, estimating precision, verifying changes), expected error rates, and desired confidence. With unequal sampling rates, re-weight global estimates properly rather than comparing raw error counts across strata.

## 10. What evidence should reviewers see?

Evidence must enable sound decisions **without opening new data-leak paths**.

| Evidence type | Example | Protection principle |
|---|---|---|
| Schema metadata | Field path, data type, constraints | Usually best primary evidence |
| Policy/provenance | Catalog approvals, taxonomy, versions | Contains no raw personal values |
| Permitted sample content | Reduced-info sample values or authorized view | Use few samples; hide details irrelevant to review |
| Lineage | Source, transforms, sinks, linkability | Defines observability scope |
| OCR/CV findings | Sensitive region type, coordinates, uncertainty | Never expose raw images to unauthorized reviewers |
| Business context | Purpose, actors, consumers, workflow state | Confirmed by business owner |
| Runtime evidence | API fields, log schemas, sample event payloads | Test with synthetic data; avoid copying prod payloads |
| Review history | Prior decisions and rationales | Record reviewer, version, change conditions |

When raw data must be inspected, use a **controlled viewer** with per-asset/case authorization and proper auditing; tickets hold only references and conclusions. Dumping hundreds of raw sensitive values into review tables is never harmless.

### 10.1. Designing the review screen

A helpful UI displays:

- Asset, field path, environment, and version.
- Current approved label, proposed label, dimension, and taxonomy.
- Explanatory signals and coverage limits.
- Expected impact of approving or downgrading.
- Related purpose, recipients, and key copies.
- Decision actions: approve, correct, request evidence, escalate.
- Mandatory rationale when overriding automation or lowering protection.
- Reviewer history and re-check schedule.

Omit unchecked **"approve all"** buttons on high-risk batches. Enforce approval rights server-side, never via hidden UI buttons.

## 11. Roles, authority, and dual review

**Reviewers** need not be the engineers who built the classifier. Business-context experts recognize real purposes; data stewards understand taxonomies; security/privacy assess downgrade/sharing harm.

| Role | Responsibilities |
|---|---|
| **Data owner** | Confirms purpose, data necessity, and final label within authority |
| **Data steward** | Ensures asset identity, taxonomy, catalog, history, and workflow |
| **Classifier engineer** | Explains model/rule versions, confidence, errors, and coverage |
| **Security/privacy reviewer** | Assesses protection level, access, masking, and misuse risks |
| **Service owner** | Describes runtime APIs, events, logs, caches, and real sinks |
| **Legal/compliance specialist** | Evaluates obligations/legal bases/retention when needed |
| **Second reviewer/adjudicator** | Resolves disagreements or high-impact decisions per policy |

Certain decisions—such as **downgrading Restricted to Public**, adding external recipients, or altering sensitive retention/deletion—may require dual review or separation of duties depending on organizational policy.

Never let high model confidence override reviewer authority. Equally, never assume manual reviews are error-free: reviewers need training, reference examples, audits, and disagreement workflows.

## 12. Handling disagreements between reviewers

Two reviewers can reach different conclusions due to:

- Differing taxonomy interpretations.
- One seeing direct data while the other sees derived data.
- Differing assessments of linkability and inference.
- Missing info on purpose, destination, or source.
- Different timestamps or asset versions.
- Misreading evidence or mistaking synthetic data for real data.

Adjudication workflow:

1. Preserve **both decisions and rationales** without overwriting history.
2. Verify identical asset, version, dimension, and taxonomy.
3. Compare objective evidence and business need, noting missing info.
4. Escalate to the role/team authorized to interpret policy.
5. Record approved label and scope, exceptions, approver, and timestamp.
6. Assess whether review guides or classifiers need updates.
7. Verify runtime system behavior post-decision.

### 12.1. Measuring reviewer consistency

Track percent agreement or statistics like Cohen's kappa when two independent reviewers evaluate suitable sets. Yet high agreement does not prove labels are **right** if both share a flawed understanding of the taxonomy or examples.

Use calibrated benchmark cases and audit high-impact decisions. Never evaluate reviewers purely on ticket closure speed, which incentivizes rubber-stamping.

## 13. Distinguishing classifier errors from out-of-policy real data

A finding may require different remediation tracks:

| Scenario | Review conclusion | Next action |
|---|---|---|
| Scanner mistakes SKU for phone number | False positive | Fix label; add permitted dummy example to tests |
| Scanner misses handwritten phone number | False negative | Protect data; improve OCR/scanning, not just catalog |
| Label Restricted is right yet event emits raw value | Enforcement drift | Fix producer/DTO; reconcile consumers and copies |
| Field reused additionally for marketing | Purpose mismatch | Assess purpose/processing conditions; block unapproved flow |
| Analytics has aggregates yet tiny groups | Re-identification risk | Review derived protection; coarsen granularity if needed |
| Scanner lacks access to object storage | Coverage gap | Fix permissions/tools and rescan; never assume Public |
| Two taxonomies lack mapping | Taxonomy gap | Approve versioned mapping then re-evaluate |
| Two sources assert conflicting labels | Label conflict | Retain assertions; owner review and interim policy |

**Fixing a label does not fix already wrongly exported data.** Reviewers must distinguish metadata findings, enforcement findings, or both to assign the right remediation teams.

## 14. Reviewing images, OCR, and unstructured data

Image/PDF classifications exhibit distinct failure modes:

- OCR fails on blurry text or handwriting; ID numbers get missed.
- Images hold faces, signatures, or QR codes ignored by text scanners.
- EXIF metadata stores sensitive GPS or timestamps.
- Text layers, thumbnails, or annotations retain original content despite visual masks.
- OCR merges unrelated text blocks, confusing classifiers.
- Redacted images share the same asset ID as raw sources despite altered content.

During review, inspect **protected source images, OCR outputs, bounding boxes, crop/rotate transforms, metadata, and linkability** within needed scope. Never treat "no PII found" from OCR as proof an image can be published.

### 14.1. Reviewing redactions

If a pipeline proposes downgrading a redacted copy, verify:

1. Were sensitive regions removed from pixels, or merely overlaid in the UI?
2. Does the PDF retain text layers, thumbnails, metadata, annotations, or embedded objects?
3. Were OCR coordinates remapped accurately after resize/rotate/crop?
4. Can recipients still fetch raw versions via alternate URLs?
5. Do non-textual cues still permit identification?
6. Are raw, OCR text, crops, previews, and shared copies separately reviewed and retention-bound?

A properly redacted version may receive its own label; **never transfer the lowered label back to the raw source** while source retains full content.

## 15. Reviewing data flows and derived copies

A field from a source database can traverse events, streams, ETL, warehouses, caches, logs, and test copies.

~~~mermaid
flowchart LR
    A[(Source: customer data)] --> B[Business application]
    B --> C[Purpose-scoped API]
    B --> D[Event broker]
    D --> E[Analytics]
    B --> F[Logs / traces]
    A --> G[Backups]
    A --> H[Test snapshots]
~~~

Reviewers must reject automatic sink downgrades merely because:

- Field renamed from customerPhone to metric.
- Field hashed over a predictable value domain.
- Data tokenized while an active mapping table exists.
- Aggregated tables still expose small groups enabling inference.
- Images OCR'd into easily searchable text.
- Copies moved into a test environment.

**Lineage** not only propagates labels; it reveals **where runtime checks must run post-review**. Lineage tools can miss manual exports or custom code: document observation blind spots rather than assuming paths do not exist.

## 16. Rules for updating labels post-review

When reviewers approve conclusions, apply **versioned updates with rollback support**.

Steps:

1. Bind approved decision to exact asset/version/dimension.
2. Verify no newer decision or unresolved conflict exists.
3. Write formal label record with provenance, approver, rationale, and effective timestamp.
4. Sync catalogs, schema registries, and relevant policy enforcement points.
5. Check impacted APIs, roles, field filters, exports, events, and logs.
6. Verify retention/deletion, backups/tests, and derived copies do not carry wrong labels or policies.
7. Record post-check evidence; close findings only when criteria pass.

Never use **last write wins** between scanners and human reviewers. A late scanner run must never overwrite and downgrade an approved label absent authorized review or policy.

### 16.1. Pseudo policy-as-code example

~~~yaml
policy_id: classification_result_review
version: 1
require:
  - asset_identity_and_version
  - taxonomy_version
  - classifier_version
  - scan_coverage
  - evidence_provenance
automatic_acceptance:
  allow_only_for_approved_scope: true
  disallow_unreviewed_downgrade: true
  disallow_unapproved_recipient_expansion: true
  require_quality_validation: true
  sample_for_post_review: true
manual_review:
  route_high_impact_to: authorized_data_owner
  route_policy_conflicts_to: data_governance
  route_legal_retention_to: responsible_specialist
  require_reason_on_override: true
  require_second_review_for_selected_high_impact_changes: true
runtime_verification:
  check:
    - api_and_export_contracts
    - event_and_consumer_scope
    - log_and_trace_data
    - secondary_copies_and_retention
evidence:
  store_raw_personal_values: false
  preserve_source_assertions: true
~~~

This is a **principle specification**, not runnable configuration. Review and enforcement conditions must be tailored to concrete systems and risk levels.

## 17. Suggested review routing algorithm

~~~text
for result in classification_results:
    asset = resolve_asset(result.asset_id, result.asset_version)

    if not asset or not taxonomy_is_known(result.taxonomy):
        enqueue_review(result, reason="IDENTITY_OR_TAXONOMY_GAP")
        continue

    if result.coverage == "FAILED" or result.coverage == "UNKNOWN":
        enqueue_review(result, reason="COVERAGE_GAP")
        continue

    approved = load_approved_label(asset, result.dimension)

    if conflicts_with_approved(result, approved):
        maintain_approved_or_risk_based_interim_protection(asset)
        enqueue_review(result, reason="LABEL_CONFLICT")
        continue

    if may_downgrade_protection(result, approved):
        maintain_existing_protection(asset)
        enqueue_review(result, reason="PROPOSED_DOWNGRADE")
        continue

    if affects_new_purpose_recipient_or_retention(result):
        enqueue_specialist_review(result)
        continue

    if is_high_impact_or_model_out_of_distribution(result):
        enqueue_review(result, reason="HIGH_IMPACT_OR_UNCERTAIN")
        continue

    if passes_validated_auto_accept_policy(result):
        record_auto_accepted_result_with_evidence(result)
        schedule_random_quality_audit(result)
    else:
        enqueue_review(result, reason="UNVERIFIED_PREDICTION")

# Incomplete scans never prove a Public label.
# Never auto-strip protection, widen recipients, or alter retention.
~~~

Production systems need idempotency, locking/version checks across concurrent workers, late-event handling, and duplicate-queue prevention. Stale results arriving late must never overwrite decisions for newer schema versions.

## 18. Review queues and workload management

At scale, prioritize reviews rationally instead of forcing staff to check everything.

### 18.1. Prioritization factors

| Factor | When to raise priority? |
|---|---|
| **Impact** | Data potentially involving health, IDs, privileged secrets, or safety |
| **Error direction** | Risk of lowering protection or opening export rights |
| **Sharing breadth** | APIs, events, partners, or exports with broad recipients |
| **Operational status** | Live flows transmitting real data, not merely staged changes |
| **Uncertainty** | Rule/model conflict, uncalibrated confidence |
| **Coverage** | Scanner lacked permissions or failed asset format |
| **Change recency** | New schemas/pipelines or updated models |
| **Copies** | Logs/backups/tests risking prolonged persistence |
| **Remediation requests** | Active fixes, data-subject rights, or specific obligations |

Priority SLAs are **organizational operational policies**, never derived automatically from a Restricted label or a score.

### 18.2. Preventing "vanity metric" queue gaming

Never judge review teams solely by closed ticket counts, which encourages blindly approving without reading evidence. Monitor **post-audit reversal rates**, adjudication quality, recurring bugs, high-risk turnaround times, and items bouncing across multiple reviews.

## 19. Feedback loops: improving classifiers post-review

Confirmed and corrected outcomes help refine rules or models, provided **gold-label quality and data usage rights** are controlled.

A cycle:

~~~mermaid
flowchart TD
    A[Review decisions and rationales] --> B[Aggregate errors by category, source, model version]
    B --> C[Analyze FP/FN and coverage]
    C --> D[Propose new rules, samples, or model]
    D --> E[Evaluate on independent test set]
    E --> F{Meets risk-based quality gates?}
    F -->|No| G[Adjust and re-test]
    G --> E
    F -->|Yes| H[Approve classifier version]
    H --> I[Monitored rollout]
    I --> J[Sampling, drift detection, rollback]
    J --> A
~~~

Never automatically feed every image or real PII opened by reviewers into training datasets. Establish model-improvement purpose, permissions, minimal volume, label context, expiry, and whether synthetic/dummy data suffices.

### 19.1. Avoiding feedback bias

Learning solely from cases flagged by the classifier perpetuates blind spots on unlabeled groups. Include **audited negative samples**, rare cases, novel sources, diverse languages, and independent tests. Never present training/tuning sets as sufficient proof of final quality.

## 20. Protecting data inside the review workflow itself

Reviews expose staff to more sensitive data than normal outputs. Therefore, **reviewer consoles, audits, and tickets** must follow minimization.

Controls:

- Roles and permissions per asset/case; never grant whole-store read rights to every reviewer.
- Prefer metadata, schemas, lineage, and dummy examples before raw content access.
- For necessary raw reviews, use controlled viewers with time limits and monitoring.
- Keep raw PII out of `evidence_ref`, message queues, notification emails, and dashboards.
- Log actor, decision, rationale, asset/version, timestamp, and policy reference without copying whole records.
- Control screenshots, CSV exports, clipboards, and file downloads in reviewer UIs.
- Use synthetic data to test review consoles; protect crash dumps, logs, telemetry, and sessions.
- Set separate retention on review histories, tickets, audits, and samples per applicable purposes/obligations.

**Approved review labels never justify holding raw data samples forever.**

## 21. End-to-end testing after review decisions

Tests must prove **approved labels drive proper runtime behavior**.

| Scenario | What to verify |
|---|---|
| Scanner proposes Public on approved Restricted field | No auto-downgrade; dispute/review state clear |
| Two labels: Health and Restricted | Preserves both dimensions without false conflict |
| OCR misses PII in image | No automatic downgrade merely due to zero detections |
| High confidence yet different taxonomy version | Triggers mapping/review instead of blind acceptance |
| Unprivileged staff tries to approve | Server rejects; label unchanged |
| Two reviewers disagree | Preserves rationales and routes to adjudication |
| Approval overwritten by stale scanner output | Version checks block out-of-policy overwrites |
| Restricted approved for API field | DTOs, permissions, masking, and exports match |
| Transitioning raw data to aggregates | Downgrades only after inference-risk assessment |
| Expanding recipient scope | Requires purpose/condition review; no auto-merged allowlists |
| Review alters retention | Never auto-deletes/extends records without assessment |
| Raw payload already entered logs or DLQs | Finding stays open until in-scope copies are remediated |
| Backups restored | Policies and expirations are not wrongly resurrected |
| New model version deployed | Stratified sampling and quality tracking continue |

### 21.1. Given–When–Then scenarios

~~~text
Given:
  - orders.recipient_phone is approved Confidential
  - new model proposes Public from an incomplete sample
  - analytics_service lacks purpose to read raw phone
When:
  - automated classification generates a new result
Then:
  - result records model/rule version, coverage, and provenance
  - appropriate effective protection remains during review
  - proposed downgrade creates a finding
  - authorized reviewer views minimal evidence and decides with rationale
  - analytics_service receives no extra rights or payloads
  - closes only after re-scan, policy update, and runtime verification

Given:
  - a redacted image and a Restricted source image
When:
  - system reviews the released copy's label
Then:
  - inspect pixels, layers, metadata, source URLs, and permissions
  - never use the redacted copy's label to downgrade the raw source
~~~

## 22. Practical scenario with solution guide

A delivery and service-scheduling platform manages these assets:

- **recipient_phone** and **delivery_address** in delivery systems.
- **appointment_service** and free-form scheduling notes.
- OCR'd delivery-slip photos.
- **OrderCreated event**, reporting store, error logs, and staging snapshots.

The classifier upgrades and outputs:

1. Recipient phone predicted **Public** because samples held many dummy numbers.
2. Delivery address predicted **Confidential**, matching the catalog, yet analytics wants full addresses.
3. Appointment service ranked **Internal** even though specialty names can reveal health context.
4. OCR text ranked **Public** because models failed on handwriting.
5. An aggregated view inherits Restricted from sources despite holding only monthly counts, yet some cohorts are tiny.
6. Error logger captures raw OCR responses.
7. Staging copied production data, tagged `test_only`.
8. Engineering wants to auto-approve all results with confidence over 0.9.

**Requirement:** Design the review queue, analyze conclusions needing verification, and define acceptance criteria.

### 22.1. Per-finding analysis

| Case | Review point | Decision direction |
|---|---|---|
| Phone Public | Unrepresentative sample and lowered protection | Keep protection; owner review; audit negative/positive samples |
| Address Confidential | Label may fit, yet new consumer added | Review purpose, granularity, recipients; prefer region/aggregates |
| Appointment Internal | Service context may be sensitive | Assess health-info disclosure risk by service type and recipients |
| OCR Public | False negative from handwriting | Reject; inspect pixels, OCR coverage, route to review |
| Aggregate Restricted | Potentially over-protected, yet small groups pose concern | Check group sizes, linkage, provenance, downgrade criteria |
| Raw OCR in logs | Enforcement drift | Fix logger and remediate emitted logs |
| Staging test_only | Environment tag does not anonymize data | Switch to synthetic or governed real-data procedures |
| Confidence > 0.9 | Scores lack guaranteed calibration/coverage | Reject blanket threshold; use risk-based policy and post-audits |

### 22.2. Recommended remediation order

1. **First halt active leaks** in loggers and unapproved sharing streams.
2. Flag **proposed downgrades** on phone and OCR for review with evidence/versions.
3. Verify health-info exposure risks in appointment services.
4. Assess analytics permissions and purposes before allowing raw addresses.
5. Check re-identifiability of aggregated views; downgrade only with evidence.
6. Reconcile staging snapshots, shrink copies, and enforce expiration schedules.
7. Analyze new-model FNs/FPs on representative samples before tuning auto-accept policies.
8. Test downstream paths and close findings on runtime evidence, not catalog edits alone.

### 22.3. Acceptance evidence

- Review records contain asset, taxonomy/model version, source, coverage, reviewer, and rationale.
- Proposed downgrades never alter permissions or release data automatically.
- Events, APIs, analytics, and logs receive only purpose-needed fields.
- OCR reviews handle uncertain images/handwriting properly.
- Aggregates undergo linkability checks prior to label decisions.
- Test snapshots and copies carry appropriate owners, permissions, and retention.
- Closed findings include runtime test results, not just updated labels.

### 22.4. Self-check questions

1. Why does confidence 0.95 not prove a 95% accurate prediction?
2. What distinguishes proposed label, approved label, and effective protection?
3. If you review only scanner-flagged positives, can you reliably measure recall?
4. When should a prediction move to NEEDS_EVIDENCE instead of REJECTED?
5. Why is an OCR scan finding zero PII insufficient for Public?
6. Why must reviewers examine lineage and copies rather than column names alone?
7. When is a second reviewer or specialized team mandatory?
8. Does an approved review result guarantee logs/exports/runtime already comply?
9. What must be verified when upgrading a classifier's model version?
10. How do you protect sensitive data inside reviewer consoles and audit histories?

## 23. Practical checklist

Before concluding a batch of classification results is ready for use, check:

- **Asset identity:** accurate system, environment, schema/file version, and field path.
- **Taxonomy:** category, sensitivity, identifiability, purpose, and retention distinguished.
- **Scanner quality:** model/rule versions, coverage, score semantics, and known limits recorded.
- **Evidence:** provenance, permitted samples, and review history without excess copies.
- **Business context:** data owners confirm purpose, field sets, and recipients.
- **Risk:** downgrades, sensitive data, conflicts, or incomplete scans properly reviewed.
- **Authority:** right approvers and adjudication steps; rationales recorded.
- **Interim behavior:** never auto-lower protection, widen recipients, change retention, or halt critical tasks out-of-policy.
- **Enforcement:** APIs, events, logs, exports, caches, backups, tests, and deletions reconciled.
- **Finding closure:** reverified with evidence, policy/version references, and explicit untested bounds.
- **Continuous monitoring:** sampling, drift, reviewer feedback, and system-change tests active.

## 24. Summary

**Reviewing classification results** is not merely clicking "accept model label." It is a **quality, authorization, purpose, and risk governance** gate bridging automated detection with live data protection policies. Results must include asset identity, taxonomy, provenance, properly understood confidence, coverage, and versions so authorized personnel can decide soundly.

A reliable workflow follows **automated classification → condition/uncertainty checks → risk-based review → evidence-backed approval or correction → policy synchronization → API/log/copy/retention verification → continuous monitoring and classifier improvement**. The ultimate objective is preventing **wrong or unsubstantiated predicted labels** from causing over-collection, improper sharing, or excessive retention, while preserving accuracy and availability for data genuinely required by authorized operations.
