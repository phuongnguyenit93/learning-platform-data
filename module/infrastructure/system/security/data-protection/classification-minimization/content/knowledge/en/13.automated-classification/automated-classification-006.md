# Confidence score

## 1. Why do confidence scores matter in automated data classification?

A learning platform operates an automated service to label uploaded documents. The system receives syllabi, assignments, grade sheets, identity verification documents, photos, and exports from support systems. The classifier predicts:

- `course-outline.pdf`: `PUBLIC` with `confidence = 0.96`.
- `score-report.xlsx`: contains `personal_data` with `confidence = 0.77`.
- `verification-scan.png`: no sensitive info detected, yet OCR read only part of the image.
- `debug-export.zip`: cannot be extracted/read because the archive is encrypted.

If the system simply picks the highest-scoring label and auto-grants permissions, a single misprediction could place grade sheets or ID scans behind public links. Conversely, marking `RESTRICTED` on every document with weak signals disrupts course publishing and floods staff with false alerts.

A **confidence score** is a value supplied by a classifier or detector representing **its internal degree of certainty** for a prediction, finding, or decision. Its exact meaning depends on the algorithm, model, score definition, data source, and calibration process. **A high score does not prove a prediction is right, and a low score does not prove data is non-sensitive.**

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, **Confidence score** sits in the **Automated Classification** chapter, supporting the control chain: **data inventory → label detection/proposal → confidence measurement → risk verification → labeling or human verification → collection/sharing limits → masking, retention/deletion, and protection of logs, copies, and test data**.

### Learning objectives

After this lesson, learners can:

1. Distinguish raw model scores, predicted probabilities, calibrated probabilities, scanner coverage, and policy decisions.
2. Understand confidence in **single-label**, **multi-label**, sensitive entity detection, and hierarchical classification.
3. Explain why confidence alone cannot auto-conclude `PUBLIC` or grant sharing permissions.
4. Use precision, recall, false positives, false negatives, confusion matrices, coverage, and calibration to evaluate systems.
5. Design thresholds and **review/abstain** bands based on misclassification impact.
6. Produce label records containing detection source, score, model/rule version, verification state, and proper evidence.
7. Analyze uncertainty caused by OCR, archives, languages, novel data, model drift, and out-of-distribution inputs.
8. Build labeling/reclassification and monitoring workflows that still minimize personal data.

## 2. Distinguishing different numbers called "confidence"

The word `confidence` can refer to very different quantities. Without a **score type definition**, they must never be compared or interpreted identically.

| Value type | Practical meaning | What must not be inferred |
| --- | --- | --- |
| **Raw model score/logit** | Internal unnormalized classifier value | Not a true probability |
| **Softmax output** | Probability distribution over known classes | Not inherently calibrated or able to spot unknown classes |
| **Sigmoid output** | Per-label score in multi-label tasks | Label scores do not need to sum to 1 |
| **Calibrated probability** | Value calibrated on suitable data reflecting empirical accuracy by bin | Does not guarantee correctness on a single object or new domain |
| **Rule match score** | Strength of pattern, ruleset, keyword, or heuristic match | Not the probability of sensitive data unless verified and calibrated |
| **OCR confidence** | Tool's character/region recognition certainty | Not security-label confidence |
| **Classifier agreement** | Consensus across multiple detectors | Detectors can fail together on shifted data |
| **Reviewer confidence** | Certainty recorded by human evaluators | Not equivalent to statistical scores; subject to bias |
| **Scan coverage** | Fraction of data actually inspected | Says nothing about whether scanned content was classified right |

For example, a DLP tool logs `rule_confidence=HIGH` when a string fits an ID-number pattern. That may merely reflect a strong regex match, not "90% chance this file truly holds personal IDs." Inspect the tool's definitions and accuracy on representative data.

### 2.1. "0.95" only has meaning when you know its source

Suppose three systems return:

```json
{
  "ruleEngine": {"ruleId": "ID_PATTERN", "score": 0.95},
  "ocr": {"textExtractionConfidence": 0.95},
  "classifier": {"label": "personal_data", "rawScore": 0.95}
}
```

All three equal `0.95`, yet they come from completely different mechanisms. **Never average the three numbers and call the result "95% sure personal data is present."** Combining signals requires an evaluated strategy, test data, and rules for unsupported content.

### 2.2. Predicted values differ from business decisions

A trustworthy pipeline separates:

1. **Observation:** spotting indicators like emails, sensitive phrases, ID images, or source-assigned labels.
2. **Prediction:** classifier proposing one or more labels with scores.
3. **Assessment:** evaluating confidence, scan scope, provenance, impact, and conflicts.
4. **Decision:** policy deciding to label, raise protection, hold for review, block sharing, or allow within scope.
5. **Enforcement:** access points enforcing rights, not merely storing catalog labels.

Never treat `score >= 0.9` as a total substitute for authorization, purpose limitation, or data necessity reviews.

## 3. Scores in single-label, multi-label, and hierarchical classification

### 3.1. Single-label classification

In single-label tasks, a classifier predicts one level among `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, or `RESTRICTED`.

Illustrative example:

```json
{
  "objectId": "OBJ-1007",
  "modelVersion": "classifier-v4",
  "scores": {
    "PUBLIC": 0.04,
    "INTERNAL": 0.17,
    "CONFIDENTIAL": 0.71,
    "RESTRICTED": 0.08
  },
  "predictedLabel": "CONFIDENTIAL"
}
```

With softmax, scores sum to 1, yet **there is no guarantee `0.71` means a 71% probability of being right**. If evaluation data differs from operational domains, the model can be confident and wrong.

**Note:** classification levels usually form a protection hierarchy rather than semantically independent groups. If a `RESTRICTED` file also holds `personal_data`, record both **level** and **category tag** if policy needs them; never let single-label softmax erase data-category details.

### 3.2. Multi-label classification

One document may simultaneously contain:

- `personal_data`.
- `assessment_result`.
- `authentication_data`.
- `contract_confidential`.

In multi-label settings, each tag receives its own score:

```json
{
  "objectId": "OBJ-2011",
  "tagScores": {
    "personal_data": 0.91,
    "assessment_result": 0.83,
    "authentication_data": 0.07,
    "contract_confidential": 0.12
  }
}
```

Here, scores **do not need to sum to 1**. Each tag can use its own threshold depending on false-negative costs and per-class quality. Never simply pick the highest-scoring tag and discard the others.

### 3.3. Hierarchical classification

A taxonomy might look like:

```text
Sensitive data
├── Personal data
│   ├── Contact information
│   ├── Student assessment
│   └── Identity verification
└── Security-sensitive data
    ├── Authentication secret
    └── Access-control policy
```

A model may be highly confident a document contains `Personal data` yet unsure whether it is `Contact information` or `Student assessment`. You can **assign the verified parent label and route the child label for review**. Never force a child label merely because software demands one leaf category.

### 3.4. Entity-level confidence

In DLP or NLP entity recognition, a document splits into individual findings:

| Region | Prediction | Illustrative score | Risk to examine |
| --- | --- | --- | --- |
| Line 12 | Email | 0.99 | Is it a real person's email? |
| Cell C8 | Score | 0.94 | Are identifiers attached to the table? |
| Page 2 image | ID number | 0.62 | Blurry OCR; handle unread portion |
| Page 7 | No PII seen | No detection score | Does not prove page is safe |

**Object sensitivity** generally depends on combined findings, purpose, and context. One strongly supported sensitive entity in a multi-page file can require placing the entire object in a restricted zone, even if most pages lack personal data.

## 4. Calibration: do confidence scores reflect actual outcomes?

**Calibration** checks and tunes predictions so that items sharing similar scores exhibit matching empirical accuracy on representative data. This is a **population-level** property across many observations, not a guarantee for any single prediction.

### 4.1. Calibration example

Suppose a model places 100 objects into a group predicted `CONFIDENTIAL` with scores near `0.8`. After authorized reviewers label the reference set, only 55 truly belong to that label. On this group, the model is **overconfident**: scores around 0.8 yet true accuracy near 0.55.

If a similar cohort shows 80 correct out of 100, a score near 0.8 is better aligned within that test domain. **Still, one cannot conclude each object has an exact 80% chance of belonging to a label** if tasks or distributions shift.

| Predicted score bin | Illustrative predictions | Illustrative actual accuracy | Observation |
| --- | ---: | ---: | --- |
| 0.50–0.59 | 100 | 0.52 | Close alignment |
| 0.60–0.69 | 100 | 0.49 | Overconfident |
| 0.70–0.79 | 100 | 0.60 | Overconfident |
| 0.80–0.89 | 100 | 0.78 | Closer |
| 0.90–1.00 | 100 | 0.81 | Potentially still overconfident |

These figures are **purely synthetic to illustrate the method**. Real assessment requires trusted labeled sets of adequate size matching the domain and properly binned.

### 4.2. Common calibration techniques

Depending on model type, consider:

- **Temperature scaling:** adjusts logits using a parameter learned on a separate validation set.
- **Platt scaling or logistic calibration:** learns a score-to-probability mapping where appropriate.
- **Isotonic regression:** flexible monotonic mapping; watch for overfitting on small calibration sets.
- **Per-class calibration:** needed in multi-label setups or when category distributions vary sharply.

No method solves everything automatically. Calibrating on unrepresentative data, tiny sets, or leaked train/test splits produces false optimism. **Calibration does not replace improving labeled data, detecting out-of-distribution inputs, or measuring error costs.**

### 4.3. Reliability diagrams and metrics

A **reliability diagram** plots average predicted confidence against empirical accuracy per score bin. Points closer to the diagonal indicate better calibration under that measurement.

Two usable metrics:

- **Expected Calibration Error (ECE):** weighted average of absolute differences between mean confidence and accuracy across bins. Results depend on binning choices and score definitions.
- **Brier score:** mean squared error between predicted probabilities and true labels, suited to probabilistic predictions; multi-class tasks require corresponding formulations.

A low-ECE model can still **separate classes poorly** or miss sensitive data. Monitor **calibration, precision/recall, and severe errors** together.

### 4.4. When to recalibrate

- Model version or preprocessing changes.
- Documents shift from pure Vietnamese to multilingual.
- Surge in scanned images, ZIPs, subsidiary data, or new partners.
- Taxonomy or `CONFIDENTIAL` definition changes.
- True base rates of data types shift sharply.
- High-confidence scores repeatedly overturned by reviewers.

Never adjust thresholds on new data without checking consequences, sample bias, and preservation of security constraints.

## 5. Precision, recall, and asymmetric error consequences

### 5.1. Confusion matrix for a sensitive tag

Consider the `personal_data` tag:

| | Actually contains personal data | Actually no personal data |
| --- | ---: | ---: |
| **Predicted personal data** | TP (True Positive) | FP (False Positive) |
| **Predicted no personal data** | FN (False Negative) | TN (True Negative) |

- **Precision = TP / (TP + FP):** among objects predicted with the tag, what share truly has it.
- **Recall = TP / (TP + FN):** among objects truly having the tag, how many the system caught.
- **False negative rate = FN / (TP + FN):** miss rate on positive data.
- **False positive rate = FP / (FP + TN):** false alarm rate on negative data.
- **F1-score:** harmonic mean of precision and recall; useful yet does not fully capture unequal error costs.

Samples with far more `PUBLIC` than `RESTRICTED` objects easily inflate overall accuracy even while missing many highly sensitive files.

### 5.2. Asymmetric consequence problems

| Scenario | False positive | False negative |
| --- | --- | --- |
| Detecting passwords/tokens in files | Temporarily blocks normal file, adds review | Allows access secrets into unsuitable zones/shares |
| Detecting grade sheets | Non-grade doc restricted by mistake | Grade sheet released too broadly |
| Identifying public documents | Unpublished doc declared public (dangerous error) | Public doc delayed in publishing |
| Detecting test data | Real data mistaken for test (dangerous) | Test data gets stricter controls than needed |

Consequences depend on **action**. If a model predicts `PUBLIC` and policy auto-generates public links, a false `PUBLIC` prediction can be catastrophic. Therefore, **separate sensitivity-risk detection from publication approval**, requiring release authorization where appropriate.

### 5.3. Illustrative numerical example

Suppose 1,000 objects are checked against a high-quality reference set:

- 100 objects truly contain personal data.
- System catches 90: `TP=90`.
- Misses 10: `FN=10`.
- Falsely flags 60 non-sensitive objects: `FP=60`.
- Correctly passes 840 untagged objects: `TN=840`.

Then:

```text
precision = 90 / (90 + 60) = 0.60
recall    = 90 / (90 + 10) = 0.90
FPR       = 60 / (60 + 840) = 0.0667
accuracy  = (90 + 840) / 1000 = 0.93
```

93% accuracy **is insufficient** to automate publishing. The system still missed 10 objects with personal data, while 60 false alerts add review load. Evaluate the severity of the 10 missed objects, usage scope, and handling of missing evidence.

### 5.4. Precision–recall trade-off

Lowering an alert threshold generally raises recall while risking more false alarms; raising it often reduces false alarms while missing more positives. Actual behavior depends on data and models—not an ironclad mathematical guarantee for every detector.

Select thresholds on a separate validation set, then run **final evaluation** on an independent test set. Never tune thresholds repeatedly on the test set, which corrupts generalization estimates.

## 6. Risk-based policy: confidence is not a PUBLIC switch

### 6.1. Separating detection, proposed labels, and decisions

A useful architecture:

```mermaid
flowchart TD
    U["New or updated-version object"] --> Q["Quarantine / restricted default permissions"]
    Q --> S["Scoped scan: text, metadata, OCR, archives"]
    S --> M["Model/rules: label + score + minimal evidence"]
    M --> C["Assess calibration, coverage, conflicts, risk"]
    C --> D{"Eligible for automated decision?"}
    D -->|"Yes"| P["Policy engine: scope, purpose, recipients"]
    D -->|"No"| R["Owner/steward review"]
    R --> P
    P --> E["Enforcement: read, download, share, retain"]
    E --> A["Audit and monitoring; reclassify on change"]
```

Every component requires defined authorities and error handling. If a scanner encounters an unreadable encrypted file, status must reflect **incomplete coverage**, never "nothing sensitive seen, therefore safe."

### 6.2. Three decision zones

Some systems establish three zones:

1. **Strong evidence / high-risk finding:** strong proof of sensitive data. May **auto-elevate protection or block sharing** per approved rules.
2. **Uncertain / conflicting:** score near threshold, untrusted source, weak OCR, or conflicting detectors. **Require review** and keep permissions restricted.
3. **Evidence of lower sensitivity:** no sensitive signals across full-scope scan, trusted source, and other checks passed. **Still requires policy approval to downgrade/publish**; never auto-public solely from a low score.

This avoids "false symmetry": **auto-raising protection** on sensitive signals carries very different consequences from **auto-lowering protection** when a model detects nothing.

### 6.3. Illustrative threshold examples

An organization might test a policy like:

| Condition | Reference action | Notes |
| --- | --- | --- |
| Rule detects secret/token with strong evidence | Quarantine/restrict sharing and verify | Never log detected secret values |
| High sensitivity score, model evaluated for that document type | Propose label upgrade and apply matching protection | Owner review if policy requires |
| Mid-range score or conflicting detectors | `NEEDS_REVIEW`, do not open broad links | Maintain cautious posture |
| No detections yet incomplete scan coverage | `UNKNOWN_CONTENT` and restrict access | Especially encrypted ZIPs, blurry images |
| No detections and clean complete scan | Route to publication workflow and purpose checks | Never default to `PUBLIC` |
| Downgrade from `RESTRICTED` to `INTERNAL` | Independent approval/verification per policy | Even with very high model score for `INTERNAL` |

No universal threshold like 0.8 or 0.95 fits all organizations, data, and tags. **Thresholds must come from evaluation**, be versioned, and bind to concrete actions.

### 6.4. Two-dimensional matrix: confidence × impact

Identical scores can lead to different actions:

| Impact if missed | Sensitivity signal confidence | Reasonable response |
| --- | --- | --- |
| High: auth secrets, ID docs | High | Restrict immediately and verify per procedure |
| High | Low/unknown | Keep restricted, handle uncertainty; never public |
| Low/medium: document drafts | High | Apply suitable label; allow owner adjustment after review |
| Low/medium | Low | Prioritize review; apply minimum policy restrictions |

Confidence reflects detector output; **impact** reflects the harm of a wrong action. Never collapse them into a rigid formula like `risk = 1 - confidence`. Impact also depends on existing permissions, data type, recipient, purpose, and action reversibility.

## 7. Abstention and review: when should models say "I don't know"?

**Abstention / selective classification** is the capability to withhold a final label decision when reliable evidence is lacking. It is safer and more realistic than forcing a model to always pick a label.

### 7.1. Triggers requiring review

- Prediction scores near thresholds or narrow margins between key labels.
- Scanner could not read the whole file, OCR too blurry, password-protected files, or nested archives.
- Document language, format, or provenance outside tested model scope.
- Credential/PII rules disagree with contextual models.
- New label conflicts with provenance, source label, or container protection level.
- Object slated for external transmission or public link sharing.
- Processing purpose changes; data-level labels do not justify sharing rights.
- Object carries severe misclassification consequences even at high scores.

### 7.2. Automated system coverage

**Coverage** is the share of objects/predictions the system routes to automated decisions under defined criteria. Suppose out of 1,000 files, 700 are classified automatically and 300 require review:

```text
automatic coverage = 700 / 1000 = 70%
review/abstain rate = 300 / 1000 = 30%
```

Track **error rates inside the automated group**, not coverage alone. A system hitting 95% coverage that auto-publishes sensitive documents is worse than one with 70% coverage and clear review gates.

### 7.3. Do not turn the review queue into a new sensitive store

Review systems should show only necessary excerpts, with masking, role-based access, and audited access. Reviewers do not need to download originals of every record.

If reference examples are needed, store **detected region positions** and references to objects inside a protected store, rather than copying full texts, IDs, or tokens into tickets. Review tools and annotations also need retention, sharing limits, and deletion support.

### 7.4. Reviewers are not automatically ground truth

Human labels can still be inconsistent. For high-risk assets, use:

- Specific labeling guides and taxonomies.
- Dual review on ambiguous cases.
- Disagreement resolution workflows.
- Random audits of approved labels.
- Recorded rationale, not just a `verified=true` checkbox.

Ground truth used to measure models requires quality processes and per-category criteria.

## 8. Sources that distort confidence

### 8.1. OCR and scanned images

OCR can misread text or skip regions:

- Blurry, skewed, glare-affected images or handwriting.
- Mixed-language text with Vietnamese diacritics.
- Cropped IDs, watermarks obscuring characters, multi-page scans.
- Low-resolution scans making ID digits unreadable.

If OCR extracts no text, a classifier running on empty text may output a tiny score for `personal_data`. That is an **observation gap**, not proof the file contains no personal data.

Record metadata like `ocr_status`, `pages_processed`, `pages_total`, and `extraction_quality` appropriately; these numbers **differ** from sensitive-data probability.

### 8.2. Archives, protected files, and embedded data

A ZIP or Office file can contain:

- Sensitive child files.
- Hidden sheets, comments, revision history, embedded objects.
- Password-protected content unreadable to scanners.
- Deeply nested files hitting system resource caps.

Never assign `NO_PII` merely because the scanner hit a depth limit. Separate `NOT_DETECTED` from `NOT_SCANNED`/`PARTIALLY_SCANNED`.

### 8.3. Domain shift and out-of-distribution data

A model trained on English grade reports behaves differently on handwritten Vietnamese gradebooks. Files from new vendors, new OCR engines, or proprietary company formats can strip scores of meaning.

**Out-of-distribution (OOD)** detection provides separate signals, yet an "OOD confidence" score itself needs evaluation. Never rely solely on high softmax scores to claim unfamiliar inputs were classified accurately.

### 8.4. Class imbalance and base rates

A system with 99% normal files and 1% secret files can achieve high accuracy by almost always predicting "no secret." Yet that is dangerous for key-leak prevention.

Precision also shifts with the **base rate** of real data. A threshold suited to an HR repository may fail in a public curriculum repository.

Report label counts and proportions, sample sizes, and confusion matrices/precision/recall per class and source group, rather than just "global accuracy."

### 8.5. Rule engines and LLMs

Key cautions:

- Email regexes can match dummy addresses, placeholders, or non-personal strings.
- Rule sets excel on explicit identifier formats yet struggle on free-form prose.
- LLMs may emit `confidence=0.98` in JSON when prompted, yet **self-reported model values are not inherently calibrated probabilities**.
- Token probabilities/log probabilities (if provided by a model/API) also cannot serve directly as security-conclusion certainty without verification.
- Multiple detectors sharing one flawed OCR text input can agree while all being wrong.

Define explicit output contracts, measure quality on labeled sets, track supported scope, and use **independent policy workflows** to decide actions.

## 9. Building evaluation sets and choosing thresholds properly

### 9.1. Defining reference labels

Before measuring scores, answer:

- Which taxonomy defines `personal_data` or `RESTRICTED`?
- What label does a multi-page file receive if one region is sensitive?
- How are synthetic data and real personal data distinguished?
- Is a pseudonymized learner ID still considered linkable data?
- Who holds authority to approve and resolve disagreements?

Without stable definitions, attractive scores mean little.

### 9.2. Splitting train, validation, and test

- **Training set:** learn parameters or build rules.
- **Validation/calibration set:** pick thresholds, calibrate scores, select configs.
- **Independent test set:** measure final quality; never tune iteratively on it.

Prevent **data leakage** across splits, such as:

- Different versions of the same file appearing in train and test.
- Multiple copies generated from one template with swapped names split randomly.
- Records by the same author/organization appearing on both sides so models memorize structure.
- Using a test set already inspected while tweaking prompts, rules, or models.

In many systems, splitting by **source, time, author, or document group** tests generalization better than random file splits. Match splits to how real data evolves.

### 9.3. Multi-dimensional evaluation

Measure at minimum:

| Perspective | Metric/question |
| --- | --- |
| Per-label | Precision, recall, FN/FP for each data category |
| Protection-level | How often is `RESTRICTED` misclassified as `PUBLIC`? |
| Calibration | How does a 0.8 score match empirical accuracy on samples? |
| Coverage | How many objects are auto-handled vs. sent to review? |
| Scan quality | How many files/spans are unreadable or partially read? |
| By format | How do PDF, DOCX, XLSX, scanned images, ZIP, audio differ? |
| By language | Vietnamese, English, mixed, and domain terminology |
| By source | User uploads, partner records, logs, test data |
| By action | How many false auto-blocks vs. unsafe share allowances? |
| Over time | Does quality shift after model/policy/source updates? |

Sensitive fields can be rare. Intentionally sample enough rare-class cases to measure detection capability, then compute operational projections using real base rates. Never pretend a balanced sample reflects production base rates.

### 9.4. Per-label thresholds instead of a single global number

A design might specify:

```yaml
threshold_policy:
  version: classification-confidence-policy-v1
  model_reference: classifier-v4
  data_scope: supported-document-types
  labels:
    authentication_secret:
      detection_review_threshold: 0.35
      strong_signal_threshold: 0.85
      action_on_strong_signal: QUARANTINE
    personal_data:
      detection_review_threshold: 0.50
      strong_signal_threshold: 0.90
      action_on_strong_signal: RESTRICT_AND_REVIEW
    internal_draft:
      detection_review_threshold: 0.65
      strong_signal_threshold: 0.92
      action_on_strong_signal: PROPOSE_LABEL
  unsupported_or_incomplete_scan: NEEDS_REVIEW
  public_release_requires: approved_publication_policy
  threshold_evidence: validation-report-reference
```

**These thresholds are entirely synthetic** to illustrate configuration; they are not recommended deployment parameters. `strong_signal_threshold` is purely a signal threshold for an evaluated model, not an implicit probability of correctness. Policy changes require versioning, owners, empirical evidence, and rollback procedures.

## 10. Verifiable classification decision records

Each object needs enough metadata to explain **who/what assigned a label and why the system took an action**.

### 10.1. Metadata example

```yaml
classification_record:
  object_id: OBJ-2026-0071
  object_version: ver-2
  owner: learning-operations
  purpose_id: assess_course_submission
  source: learner-upload
  taxonomy_version: data-label-v3
  scanner:
    scan_run_id: SCAN-412
    model_version: classifier-v4
    rulepack_version: pii-rules-v7
    scan_status: COMPLETE
    pages_processed: 8
    pages_total: 8
    ocr_status: NOT_REQUIRED
  findings:
    - category: personal_data
      score_type: calibrated_probability
      score: 0.93
      threshold_policy: classification-confidence-policy-v1
      evidence_ref: protected-finding-ref
    - category: assessment_result
      score_type: raw_model_score
      score: 2.14
      evidence_ref: protected-finding-ref-2
  outcome:
    proposed_label: CONFIDENTIAL
    review_state: NEEDS_OWNER_CONFIRMATION
    enforcement_state: RESTRICTED_PENDING_REVIEW
  audit:
    decision_ref: CLASSIFY-2026-71
    reviewer_ref: null
    next_review_trigger: content_or_policy_change
```

Note `score_type` and `scan_status`: they prevent interpreting raw scores as probabilities or treating unscanned results as negative. `evidence_ref` points to evidence inside a protected store without copying sensitive contents into the catalog.

### 10.2. States to distinguish

| State | Meaning |
| --- | --- |
| `UNSCANNED` | Tool has not run; no classification result |
| `PARTIAL_SCAN` | Processed only part of content or metadata |
| `AUTO_SUGGESTED` | Detector proposed label, not yet verified |
| `AUTO_RESTRICTED` | Protective measures auto-applied per policy |
| `NEEDS_REVIEW` | Insufficient evidence, conflict, high impact, or out-of-domain |
| `OWNER_VERIFIED` | Confirmed by authorized role per workflow |
| `POLICY_ENFORCED` | Access/retention control points actively enforce conditions |
| `STALE` | Object version, model, policy, or source changed; needs re-evaluation |
| `RETIRED` | Object no longer has an active purpose; check retention and copies |

`AUTO_RESTRICTED` does not mean a reviewer verified the data category, and `OWNER_VERIFIED` does not mean runtime permissions are properly configured. Separate **assessment status** from **enforcement status**.

## 11. Designing a score-driven decision gate

### 11.1. Safe precedence rules

A decision gate should:

1. Verify object/version and purpose.
2. Deny or limit publishing if unscanned or scan coverage is insufficient per policy.
3. Inspect high-impact findings and authoritative trusted sources.
4. Check score type and version; compare only against thresholds built for that score type and scope.
5. Handle label conflicts, provenance issues, and out-of-domain languages/formats.
6. Apply provisional `RESTRICT`/`REVIEW` for uncertain cases.
7. Permit publishing or sharing **only when authorization, purpose, and release rules pass**, never simply because a score is low.
8. Audit safely and bind decisions to content versions.

### 11.2. Pseudocode

```text
function classifyAndGate(object, scan, policy, actor, requestedAction):
    if not isAuthorizedToRequest(actor, object, requestedAction):
        return DENY

    if scan.objectVersion != object.currentVersion:
        return RESTRICT_AND_RESCAN

    if scan.status != COMPLETE or scan.outOfSupportedScope:
        return RESTRICT_AND_REVIEW

    if scan.findings contain VERIFIED_HIGH_IMPACT_SECRET:
        return RESTRICT_AND_ESCALATE

    for each finding in scan.findings:
        threshold = policy.thresholdFor(
            finding.category,
            finding.scoreType,
            scan.modelVersion,
            object.context
        )
        if threshold is UNKNOWN:
            return RESTRICT_AND_REVIEW
        if finding.score >= threshold.reviewThreshold:
            markForOwnerReview(finding.category)
        if finding.score >= threshold.restrictThreshold:
            increaseProtection(object, finding.category)

    if hasUnresolvedReview(object) or hasConflictingEvidence(object):
        return RESTRICT_AND_REVIEW

    if requestedAction == PUBLISH_PUBLIC:
        if not hasIndependentPublicationApproval(object):
            return DENY_OR_REQUIRE_APPROVAL

    if not authorizes(policy, actor, object, requestedAction):
        return DENY

    return ALLOW_WITH_CONSTRAINTS
```

This illustrates logic only; real applications must handle nulls, expirations, service failures, concurrency, and constraint enforcement at sinks. **Crucially, never let clients self-assert `scan.status=COMPLETE`, `verified=true`, or `score_type` to bypass the workflow.**

### 11.3. Java example for classification outcomes

```java
import java.util.List;

enum ScoreType {
    RAW_MODEL_SCORE,
    CALIBRATED_PROBABILITY,
    RULE_STRENGTH
}

enum ScanStatus {
    COMPLETE, PARTIAL, UNSUPPORTED, FAILED
}

enum Decision {
    RESTRICT, NEEDS_REVIEW, PROPOSE_LABEL
}

record Finding(
        String category,
        ScoreType scoreType,
        double score,
        String detectorVersion
) {}

record ClassificationInput(
        String objectId,
        String versionId,
        ScanStatus status,
        List<Finding> findings
) {}

final class ClassificationGate {
    Decision decide(ClassificationInput input) {
        if (input.status() != ScanStatus.COMPLETE) {
            return Decision.NEEDS_REVIEW;
        }
        // Simple example: secret detection raises protection.
        boolean secretSignal = input.findings().stream()
                .anyMatch(f -> f.category().equals("authentication_secret"));
        if (secretSignal) {
            return Decision.RESTRICT;
        }
        return Decision.PROPOSE_LABEL;
    }
}
```

This code **only illustrates separating data structures from decisions**; never use it directly as a production policy. It intentionally never downgrades or permits public access, and omits thresholds, detector provenance, calibration, false positives, version/purpose checks, exceptions, and authorization. A policy engine and formal testing are required before deployment.

## 12. Confidence and privacy of the scanning process itself

### 12.1. Classification models also process data

To assign labels, scanners may read content, OCR text from images, parse spreadsheets, and inspect sensitive regions. This creates an additional **personal data processing activity**, even if the final output is just a tag.

Design must establish:

- Appropriate scope and processing basis for security classification.
- Which objects are scanned and inside which trust zones.
- Whether scanners run locally, in internal services, or send content to external providers.
- Whether data may be used to retrain models; never assume implicit consent.
- What scan logs, text chunks, OCR outputs, embeddings, and review tickets retain, and for how long.
- Who can view sensitive spans and decision records.
- Workflows for handling valid user correction/deletion requests.

**The goal is scanning enough to protect, without creating a sensitive store larger than the original.**

### 12.2. Minimal data for telemetry

Instead of logging snippets with passwords or IDs, record:

```json
{
  "scanRunId": "SCAN-412",
  "objectRef": "OBJ-2026-0071",
  "modelVersion": "classifier-v4",
  "scanStatus": "COMPLETE",
  "categoriesDetected": ["personal_data"],
  "scoreBucket": "0.90-0.99",
  "decision": "RESTRICT_AND_REVIEW"
}
```

Even object references and data categories can become sensitive when linked to users. Enforce permissions and retention. For auditing/calibration, exact scores may live in a protected evaluation store rather than broadcasting granular scores across all log systems.

### 12.3. Copies and training data

To improve models, never retain every scanned file indefinitely. Instead:

1. Collect reviewer feedback authorized for evaluation.
2. Curate representative sample sets with explicit purpose.
3. Reduce identifiers or use synthetic data where possible.
4. Apply dedicated retention and permissions to train/validation/test sets.
5. Track dataset provenance and versions to handle valid user requests.

Production copies in development environments may hold IDs or tokens; avoid real credentials and unneeded personal data when testing detectors.

## 13. How misclassification affects masking, retention, and deletion

### 13.1. When labels are too low

The system may:

- Allow public links or improper external guest access.
- Skip masking/redaction on exported files.
- Push content to warehouses, search indexes, or AI assistants beyond scope.
- Apply improper retention or miss specialized protection obligations.

Thus, **false negatives on sensitive data categories** carry consequences beyond the classifier itself, especially when labels drive authorization.

### 13.2. When labels are too high

The system may:

- Block valid syllabus releases or bloat review queues.
- Block data needed by business teams to fulfill obligations.
- Retain assets under special procedures too long or misapply retention if policies tie poorly to labels.
- Drive users to create manual copies bypassing policy.

"More conservative is always better" is not universally optimal. **For high-risk actions, temporary restrictions and time-bound reviews** can be safer than permanent high labels nobody revisits.

### 13.3. Derived data and label changes

An aggregated report from grade sheets reduces direct identifier exposure yet still needs small-group or inference checks. Conversely, OCR, indexing, or image extraction can create new searchable text containing details harder to extract from the original.

For derived data, lineage should record:

- `source_object/version` and `target_object/version`.
- Transformation applied, e.g., `redact`, `aggregate`, `ocr`, `extract`.
- Source label and separate classification result for the target.
- Evidence/review source for any downgrade.
- Recipients, purpose, retention, and related copies.

Never assume "source was `CONFIDENTIAL`, so every derived copy shares that label" or "output is masked, so it must be `PUBLIC`." Policy and runtime checks are required.

### 13.4. Retention for score metadata

A score record may be needed for a period to explain decisions, yet need not outlive the source document. When deleting an object under valid requests:

- Identify which review/scan metadata still holds or links to personal data.
- Handle labels, previews, OCR text, indexes, caches, and exports per policy.
- Assess audit retention obligations without retaining raw payloads by default.
- Check backups, test data, and calibration/training datasets if applicable.
- Never claim "deleted everywhere" while copies persist outside verified scope.

## 14. Monitoring: model drift, release errors, and review quality

### 14.1. Metrics to monitor

| Metric | What to watch |
| --- | --- |
| Precision/recall per tag | Spot quality degradation, especially on high-risk tags |
| High-consequence false negatives | Count/share of sensitive files treated as low-sensitivity |
| ECE/Brier or matching calibration metric | Whether confidence scores stay interpretable on real data |
| Review/abstain rate | Whether too many objects fall into uncertainty |
| Coverage by format/language | Whether images, ZIPs, or Vietnamese are skipped |
| Failed/partial scan rate | Whether tools auto-assign low labels when unreadable |
| Automated-label override rate | Which patterns trigger confident mistakes |
| Review turnaround time | Whether temporary restrictions resolve promptly |
| Unlabeled or stale-labeled shared objects | Enforcement gaps |
| Unapproved public release actions | Dangerous policy failures |
| Secrets leaked in logs/test sets | Risks introduced by the classification process |
| Quality after model/policy updates | Regressions when deploying new versions |

Never use "average confidence = 0.94" to conclude a model is safe. A model overly confident on every wrong prediction yields high average confidence.

### 14.2. Monitor by source and data cohort

Measure separately:

- Text PDFs vs. scanned PDFs and images.
- Multi-sheet spreadsheets, encrypted/ZIP files.
- Vietnamese, English, and mixed-language documents.
- Learner data, vendor data, support, and operations.
- User-uploaded objects vs. automated exports.
- Source cohorts with differing sensitive-data rates.

Shifts in data composition can degrade overall quality even when the model version never changed.

### 14.3. Watch out for feedback loops

If a system collects labels only from objects routed to review, objects auto-marked "safe" may **never be audited**, leaving false negatives invisible in statistics.

The fix is **authorized audit sampling** from the automated path too, especially objects queued for publication or high impact. When reporting quality, document sampling methods and account for review-branch selection bias.

### 14.4. New-version rollout workflow

1. Freeze model/rule/threshold versions alongside taxonomy definitions.
2. Evaluate offline on independent sets and high-risk classes.
3. Verify calibration, edge-case errors, coverage, and new sample distributions.
4. Run shadow mode if suitable: log predictions without altering live policy.
5. Compare new vs. old outputs under authorized owner review.
6. Release incrementally, watch anomalies, and roll back if needed.
7. Update label lineage, documentation, and reclassification triggers.

Never change models and thresholds simultaneously without evidence, or it becomes hard to tell which change drove rising false negatives or review queues.

## 15. Practical scenario: a learning-document classification pipeline

### 15.1. Context

The system receives five assets:

| Object | Possible content | Synthetic scan and confidence |
| --- | --- | --- |
| `course-outline.pdf` | Published syllabus | `PUBLIC=0.97`, text extraction complete |
| `grades-term3.xlsx` | Grades and emails | `personal_data=0.82`, hidden sheet unscanned |
| `id-verification.jpg` | Photo of ID document | `personal_data=0.42`, blurry OCR |
| `support-debug.zip` | Upload logs and attachments | Cannot extract; scan missing |
| `monthly-counts.csv` | Course completion counts | `INTERNAL=0.94`, one group has 1 person |

This data is **purely illustrative**; scores are not calibrated outputs.

### 15.2. Decisions to avoid

1. Do not auto-publish `course-outline.pdf` solely because `PUBLIC=0.97`; verify it is an approved release version, metadata, and version.
2. Do not treat `grades-term3.xlsx` as fully inspected because `personal_data` scored high; scan hidden sheets and check recipients.
3. Do not treat `id-verification.jpg` as non-sensitive because the score is 0.42; weak OCR is precisely why review/restriction is needed.
4. Do not mark `support-debug.zip` `PUBLIC` due to zero detections; it is **unknown content**.
5. Do not deem `monthly-counts.csv` anonymous; a 1-person group enables inference.

### 15.3. Handling plan

| Object | Provisional decision | Next conditions |
| --- | --- | --- |
| `course-outline.pdf` | Pending release confirmation | Verify owner, purpose, final version, metadata, and release policy |
| `grades-term3.xlsx` | Restrict access and review | Scan all sheets, verify PII, scope instructor access by class |
| `id-verification.jpg` | Quarantine or `RESTRICTED_PENDING_REVIEW` | Inspect via proper channel; never send externally casually |
| `support-debug.zip` | `UNSCANNABLE/NEEDS_REVIEW` | Owner assesses with proper permissions or safe alternate extraction |
| `monthly-counts.csv` | Propose label after statistical review | Check small groups and metric accuracy; share only for purpose |

### 15.4. Analyzing a consequential failure

Suppose the pipeline places `id-verification.jpg` into a public folder because `personal_data=0.42` fell below threshold `0.7`. The image gets indexed and cached; the system updates the label only when OCR re-runs.

**Design root causes:**

- Equating "insufficient detection score" with "safe to publish."
- Failing to record scan coverage or handle OCR quality.
- Access-control decisions preceding risk checks.
- Failing to separate prediction models from release policies.
- Failing to track caches/indexes and downloaded copies.

**Remediation:**

1. Restrict access immediately upon discovery under incident response.
2. Scope affected objects/versions, links, and access logs.
3. Check indexes, caches, thumbnails, exports, and recipients via data map.
4. Fix policy: insufficient scans, out-of-domain items, or unapproved releases stay restricted.
5. Update regression tests for poor-OCR images, unreadable ZIPs, and sensitive metadata.
6. Re-measure false negatives, coverage, and review rates on representative data.
7. Review evidence of copy cleanup and notification obligations if applicable.

### 15.5. Operational evaluation report template

```yaml
evaluation_report:
  model_version: classifier-v4
  taxonomy_version: data-label-v3
  evaluation_scope: approved_test_dataset
  sample_counts:
    total: 1000
    positive_personal_data: 100
    negative_personal_data: 900
  confusion_matrix_personal_data:
    tp: 90
    fp: 60
    fn: 10
    tn: 840
  metrics:
    precision: 0.60
    recall: 0.90
    accuracy: 0.93
  coverage:
    definition: objects_with_complete_scan_and_automated_decision
    automatic_objects: 700
    total_objects: 1000
  risks_to_review:
    - false_negative_on_identity_verification
    - unscannable_archives
    - low_quality_ocr
  decision: requires_policy_and_model_review
```

These values are synthetic numbers carried from the earlier numerical example. Real systems must record sampling methods, statistical/confidence intervals where appropriate, breakdowns by source and label, independent review measures, threshold versions, and consequential error remediation results.

## 16. Designing tests for confidence scores

| Test case | Objective | Expected result |
| --- | --- | --- |
| Object with verifiable-pattern secret | Assess detection sensitivity | Must not enter broad sharing zones |
| PDF with dummy email addresses | Measure false positives | Rules/model handle context or route to review |
| Blurry ID document image | Test OCR uncertainty | Never auto-labeled `PUBLIC` |
| Encrypted ZIP file | Test scan coverage | `UNSCANNABLE` and appropriate restriction |
| Spreadsheet with hidden sheet | Test completeness | Blocked from release while scan incomplete |
| File modified post-scan | Test version binding | Old scan/label no longer valid |
| Model emits raw score 7.2 | Check score-type handling | Not misread as "720% confidence" |
| Simultaneous multi-label tags | Test tag combination | Does not drop second tag via argmax |
| High-confidence mistake on Vietnamese | Test calibration/OOD | Measured, reviewed, adjusted properly |
| `RESTRICTED` doc with client-sent `PUBLIC` label | Test integrity | Never trusts self-declared data to downgrade |
| Zero PII detected yet public link exists | Test release policy | Requires independent permission/approval |
| Model update shifts score distribution | Test regression/drift | Never blindly retains unverified thresholds |
| Human review action | Test provenance | Records owner, evidence, and payload-free audit |
| Deleting expired object | Test lifecycle | Audits scan metadata, previews, backups, and copies |

Test cases should use synthetic files crafted per failure mode, avoiding real tokens, passwords, IDs, or learner records outside approved purposes.

## 17. Common misconceptions

| Misconception | Why is it wrong? | How to handle |
| --- | --- | --- |
| "Score 0.99 means 99% accurate." | Raw model scores may not be probabilities; calibration may lag | Record score type; check calibration on suitable data |
| "No detections means file is safe." | Scanners may fail to read content or suffer false negatives | Track scan coverage and unknown states |
| "A single 0.8 threshold is enough." | Categories, base rates, and error costs differ | Choose thresholds per label/action on evaluation sets |
| "High accuracy proves safety." | Rare classes may be missed completely | Measure sensitive-class recall/FN and impact-weighted errors |
| "High PUBLIC prediction grants public link." | Release purpose and permissions remain unverified | Independent approval/enforcement workflow |
| "Low score skips review." | May be weak OCR, encrypted ZIP, or OOD | Evaluate coverage, provenance, and impact |
| "Softmax sums to 1, so it's true probability." | Can be confidently wrong and uncalibrated | Measure calibration and out-of-domain quality |
| "LLM returns confidence, so trust it." | Self-reported values lack statistical grounding | Use reference labels and verification methods |
| "Detector agreement is always right." | Detectors can share common failure sources | Evaluate dependencies and independent signals |
| "Reviewers are always ground truth." | Humans can label inconsistently | Provide guides, adjudication, and sample QA |
| "Labeling finishes protection." | ACLs, direct URLs, CDNs, indexes can bypass policy | Verify effective access and enforcement |
| "Save every scanned file to improve models." | Creates personal data stores and copies lacking clear purpose | Sample by purpose, minimize data, set retention |
| "Newer models are always better." | Drift/regression can raise dangerous errors | Shadow mode, comparison, independent tests, rollback |

## 18. Self-practice exercise

An enterprise deploys automated classification on a shared cloud drive. Folders contain project docs, payroll sheets, CRM exports, contracts, scanned ID images, statistical reports, and unreadable ZIPs. The classifier uses regex, OCR, and an ML model; outputs feed link-sharing policies.

**Tasks:**

1. Define `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED` labels and suitable category tags.
2. Distinguish raw score, calibrated probability, OCR confidence, rule match strength, and scan coverage with examples.
3. Propose metadata records for an object with `object_id`, `version`, `score_type`, `confidence`, `scan_status`, `owner`, `purpose`, `policy_version`, `review_state`, and `retention`.
4. Given confusion matrix `TP=45, FP=15, FN=5, TN=135`, calculate precision, recall, FPR, accuracy, and explain why missing 5 files remains dangerous.
5. Design a three-zone policy: auto-restrict, review, and release only upon independent approval.
6. Describe handling when a scan has only 40% of pages OCR'd; never conclude the rest lacks PII.
7. Explain how to select thresholds per data category instead of one global threshold.
8. Propose train/validation/test splits preventing leakage across versions of the same document.
9. Sketch a calibration tracking table by score bin and Vietnamese vs. English files.
10. State how to handle a model returning `RESTRICTED=0.20` when the owner already verified the file holds auth secrets.
11. Design logs and review queues avoiding passwords, tokens, or excess ID document content.
12. List signals that must trigger reclassification when content, models, taxonomy, or sharing permissions change.
13. Identify copies of a wrongly published file needing inspection upon label correction.
14. Analyze why a statistical report with high confidence of "no identifiers" still needs small-group inference checks.

**Reference check:** with `TP=45, FP=15, FN=5, TN=135`, precision is `45/60=0.75`, recall is `45/50=0.90`, FPR is `15/150=0.10`, and accuracy is `180/200=0.90`. Despite 90% accuracy, 5 missed files could hold highly sensitive data. For incomplete scans or unreadable ZIPs, keep cautious access and require review rather than defaulting to `PUBLIC`.

### Checklist for implementing confidence scores in automated data classification

- [ ] Every score includes `score_type`, model/rule version, and applicable scope.
- [ ] Taxonomy definitions, reference labels, and multi-label criteria exist.
- [ ] Distinguished confidence, scan coverage, reviewer confidence, and policy decisions.
- [ ] Representative evaluation set exists with train/validation/test leakage controls.
- [ ] Measured precision, recall, FN/FP per category, especially high-risk data types.
- [ ] Calibration evaluated rather than assuming raw scores equal true probabilities.
- [ ] Thresholds chosen by label, action, base rate, and error impact.
- [ ] Never auto-permits `PUBLIC` solely because models predict "safe."
- [ ] Handling exists for `UNSCANNED/PARTIAL/UNSUPPORTED/OOD/NEEDS_REVIEW`.
- [ ] Review queue, owners, evidence, and SLAs exist.
- [ ] Labels and scan results bind to exact object versions.
- [ ] Read, search, download, export, and share rights enforce independently of models.
- [ ] Data used for scanning/review/training is minimized, permissioned, and retention-bound.
- [ ] Sensitive payloads, secrets, OTPs, or detected tokens excluded from logs.
- [ ] Accounted for backups, indexes, previews, exports, test data, and recipients.
- [ ] Drift monitoring, review overrides, rollback, and post-update regressions tracked.
- [ ] Remediation workflow exists when wrong labels open access or misapply retention.

## 19. Key takeaways

**A confidence score is a label-assessment signal, not a certificate that an object is safe.** Using scores properly requires knowing how they are generated, how reliability was validated, how much content the scanner actually read, and what harm a wrong decision causes. **Absence of detections is not proof of absence of sensitive data**, especially with weak OCR, unreadable files, or out-of-domain inputs.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, workflows must integrate **automated classification → per-class calibration and evaluation → risk-based thresholds → review on uncertainty → owned and versioned labels → permission and purpose enforcement → masking/minimization → retention, deletion, and governance of logs, copies, and test data**. Measure effectiveness by decision quality and reduction of consequential errors—not merely by average confidence or counts of labeled files.

**Guiding references:** calibration, reliability diagrams, precision–recall, and selective classification concepts in ML evaluation; NIST AI Risk Management Framework for AI risk and evaluation; NIST Privacy Framework for personal data risk; NIST SP 800-53 for information, audit, and access controls; OWASP Logging Cheat Sheet for handling sensitive data in logs. Scores, thresholds, schemas, and numbers in this lesson are educational examples and require verification against real data, classification policies, and applicable obligations.
