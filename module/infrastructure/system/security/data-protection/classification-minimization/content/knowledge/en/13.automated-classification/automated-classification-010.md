# Model drift in automated data classification systems

**Model drift** is the phenomenon where the effectiveness or suitability of a machine learning model shifts over time because input data, feature–label relationships, gold labeling practices, classification policies, or deployment environments change. In **automated data classification**, drift can cause systems to miss contact data, ID documents, or access secrets, leaving sensitive assets with overly weak protection labels.

For example, a classifier originally tested well on text-layer PDFs, DOCX files, and tickets. An app update lets customers upload screenshots containing emails and verification codes. If the pipeline fails to extract image text yet concludes "no sensitive data," the share of files labeled INTERNAL may climb while documents needing strict protection slip through. This demands investigation; **shifting label distributions alone do not prove the model failed**.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, detecting and addressing drift must connect to **data inventory, sensitivity classification, usage purpose, and sharing scope**. Monitoring, evaluation, retraining, and rollback must likewise honor minimization, appropriate masking, retention/deletion governance, and protection of logs, copies, and test data across the entire lifecycle.

## 1. How does model drift affect data classification?

A model may propose a **data category** (e.g., CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, FREE_TEXT) or a **sensitivity level** (e.g., PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED). These are related yet distinct tasks: spotting an email does not alone determine the document's final protection level, and predicting CONFIDENTIAL does not guarantee an active secret token needing special handling was caught.

| Outcome | Example | Consequences to consider |
| --- | --- | --- |
| **Accurate label** | Ticket with email labeled CONFIDENTIAL per policy | System gets sound input for access and sharing rules. |
| **Under-classification** | File holding access token labeled INTERNAL | Risks entering under-protected shares or exports. |
| **Over-classification** | Published FAQ labeled RESTRICTED | Hinders business operations; inflates manual review time. |
| **Category miss** | Labeled CONFIDENTIAL yet misses AUTH_SECRET | Fails to trigger secret-specific controls. |
| **Unsubstantiated output** | Unreadable scanned PDF labeled PUBLIC | Low coverage misinterpreted as non-sensitive data. |

**Error costs are asymmetric.** In some contexts, missing a RESTRICTED file is far worse than over-labeling an INTERNAL file; yet chronic false positives also overload reviewers and encourage bypassing controls. Metrics must reflect real-world impact, not merely aggregate accuracy.

## 2. Distinguishing data drift, concept drift, and related shifts

Not every anomaly signals a problem needing retraining. Different phenomena have distinct causes and remedies.

| Concept | Definition in classification context | Example | Diagnostic path |
| --- | --- | --- | --- |
| **Data drift / covariate shift** | Input feature distribution shifts | Surge in scanned images, unaccented text, short chats | Measure source, format, parser coverage, and per-segment quality. |
| **Concept drift** | Relationship between content/context and true label shifts | A previously low-risk code becomes a key linked to personal profiles | Update definitions, reference labels, and evaluate models. |
| **Label-prior shift** | True prevalence of labels in data shifts | Adding an ID-document store raises actual RESTRICTED share | Check provenance and gold-label rates; do not assume model failure. |
| **Annotation drift** | Annotators gradually interpret or apply guides differently | New reviewers mark every email RESTRICTED vs. veterans marking CONFIDENTIAL | Adjudicate, align guides, measure agreement. |
| **Taxonomy/policy drift** | Label codes or handling rules change | Adding RESTRICTED, changing downgrade or export criteria | Version vocabularies, policies, assignments; migrate under control. |
| **Pipeline/serving drift** | Parsers, OCR, tokenizers, field mappings, or configs change | Deploy accidentally disables OCR, swaps tokenizer, or swaps model file | Diff artifacts, schemas, configs, and test results. |

**Data drift does not guarantee quality dropped**, and models can degrade on a rare segment even when global distributions look flat. Distinguish early-warning signals from **verified quality drops on gold-labeled sets**.

## 3. Defining monitoring units and risk segments

Tracking accuracy solely across whole datasets can hide severe failures in a small subset. Segment monitoring across:

- **Data sources:** tickets, emails, cloud drives, object storage, CI/CD, logs, file uploads, data warehouses.
- **File types:** TXT, DOCX, text PDF, scanned PDF, PNG/JPEG, CSV/JSON, ZIP, transcripts.
- **Languages:** accented Vietnamese, unaccented Vietnamese, English, mixed content.
- **Categories:** CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, FINANCIAL_DATA, FREE_TEXT.
- **Sensitivity:** PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED per approved vocabulary.
- **Content extraction status:** FULLY_PARSED, PARTIAL, UNREADABLE, UNSUPPORTED, ACCESS_DENIED.
- **Versions:** model, parser, OCR, detector, threshold, guideline, vocabulary, handling policy.
- **Context:** source business unit, purpose, environment, egress channel, recipients.

For instance, a model may perform well on text PDFs yet degrade sharply on receipt photos. If photos are a small fraction, overall averages barely budge. AUTH_SECRET is similarly rare, so global metrics fail to capture secret-miss risk.

### Coverage precedes accuracy

Separate documents that were **discovered**, **fully content-parsed**, **partially parsed**, **unreadable**, and **ground-truth reviewed**. Metadata-only reads or depth-capped ZIPs must never be reported as fully scanned. Unreadable states must enter PENDING_REVIEW or appropriate safeguards—**never default to PUBLIC**.

## 4. Establishing comparable baselines

A baseline is an evaluation benchmark tied to a **specific source scope, time window, and version set**. Two periods cannot be compared fairly if the second adds repositories, upgrades OCR, or redefines labels unrecorded.

| Baseline component | Details to record | Purpose |
| --- | --- | --- |
| **Sources and timeframe** | Repositories, environment, evaluation period, authorized scope | Separate source changes from quality changes. |
| **Data profile** | Shares of formats, languages, lengths, parse/OCR states | Track input distributions. |
| **Ground truth** | Reviewer-verified sample set per guidelines | Measure actual quality beyond raw predictions. |
| **Label distribution** | True and predicted labels per category/source | Investigate frequency shifts and confusions. |
| **Versions** | Model, parser, detectors, rules, thresholds, vocabulary, policy | Reproduce evaluation conditions. |
| **Metric definitions** | Sampling method, exclusions, macro/micro, aggregation rules | Compare periods under identical formulas. |
| **Owners and thresholds** | Accountable roles, alert policies, release gates | Trigger action when quality deviates. |

Maintain a test set with **synthetic data or approved real samples** covering edge cases: marked dummy tokens, scans, multilingual files, obfuscated email variants, mixed public/sensitive docs, small statistical groups, and nested structures.

## 5. Measuring classification effectiveness with suitable metrics

| Metric | What it measures | Implementation note |
| --- | --- | --- |
| **Precision** | Share of positive predictions that are right | Low precision inflates FPs and review costs. |
| **Recall** | Share of true positives detected | Low recall on RESTRICTED/AUTH_SECRET risks leaks. |
| **F1** | Harmonic balance of precision and recall | Does not fully capture security error costs. |
| **False negative rate (FNR)** | Share of true positives missed | Monitor per sensitive category and source. |
| **Confusion matrix** | Which labels get confused with which? | Focus on RESTRICTED → INTERNAL/PUBLIC errors. |
| **Calibration** | Alignment between confidence and true accuracy | Score 0.9 does not prove 90% accuracy. |
| **Abstention/review rate** | Share lacking basis for auto-labeling | Track queue backlog and review capacity too. |
| **Coverage** | Share fully processed by parsers and models | Never mix UNREADABLE into no-PII groups. |
| **Reviewer override rate** | Share of machine labels altered in review | Compare using stable sampling and guidelines. |

For a binary category:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
F1        = 2 * Precision * Recall / (Precision + Recall)
FNR       = FN / (TP + FN)

TP = predicted present and actually present
FP = predicted present yet actually absent
FN = predicted absent yet actually present
TN = predicted absent and actually absent
~~~

Suppose 10,000 files include only 50 holding AUTH_SECRET. Always predicting "absent" achieves **99.5% accuracy** yet **0% AUTH_SECRET recall**—unfit for preventing secret leaks.

For **multiclass sensitivity**, inspect confusion matrices and downgrade rates; for **multilabel categories**, compute per-category precision/recall. Macro averages spotlight rare classes, while micro averages can be swamped by common ones. Never replace risk evaluation with one F1 number.

## 6. Early warning signals before ground truth arrives

In production, human labeling covers only a subset with lag. Until gold labels arrive, track early indicators:

| Signal | Example | Cautious interpretation |
| --- | --- | --- |
| **Format/language shift** | Scanned-image share rises rapidly | Inspect OCR and evaluation sets. |
| **Parse coverage drop** | More PARTIAL/UNREADABLE files | Pipeline lacks inspection coverage; do not blame model yet. |
| **Prediction distribution shift** | INTERNAL rises, RESTRICTED drops | Could reflect real source shifts or model/policy bugs. |
| **Confidence shift** | More predictions cluster near thresholds | Route more to review or check calibration per policy. |
| **Model–rule disagreement** | Detector spots AUTH_SECRET while model says INTERNAL | Model bug, rule bug, or differing definitions. |
| **Rising reviewer overrides** | More labels bumped up to CONFIDENTIAL | Verify sampling stayed consistent first. |
| **New sources appearing** | Connected a drive absent from training | Check permissions, languages, formats, purposes. |
| **Processing latency spikes** | More timeouts, truncated text | Truncation drops features and causes mislabels. |

Metrics such as **Population Stability Index**, Jensen–Shannon distance, or distribution tests on input features can help, though results depend on binning, sample sizes, and baselines. **No default PSI, confidence, or override threshold suits every system.**

Drift signals justify **investigation**, never automatic retraining or publishing sensitive documents.

## 7. Risk-based alert and response policies

Separate **alert thresholds** from **protective-action triggers**.

| Illustrative response tier | Trigger condition | Action |
| --- | --- | --- |
| **Observe** | Rise in a new document type without error proof | Sample and check coverage. |
| **Investigate** | Reviewers frequently edit labels in one category | Check baseline, guidelines, parser, model. |
| **Restrict auto-classification** | Surging unreadable files or clear under-classification | Route affected segment to PENDING_REVIEW; cap exports. |
| **Incident response** | Evidence of production tokens under-labeled and shared | Block egress, handle secrets, audit copies and recipients. |

Thresholds must be **calibrated, approved, and codified into policy** by authorized roles. Define alert recipients, response SLAs, feature-pause authority, and incident-closure criteria.

Lowering thresholds to raise recall can increase false positives and review queues. Weigh both sides; never automatically relax review standards simply because queues back up.

## 8. Monitoring architecture independent of models alone

~~~mermaid
flowchart TD
    A["Approved data sources"] --> B["Versioned parser / OCR / detectors"]
    B --> C["Approved classifier"]
    C --> D["Proposed label + confidence + coverage"]
    D --> E["Policy gate"]
    E -->|Qualified| F["Apply label and permissions per policy"]
    E -->|Uncertain / unreadable| G["PENDING_REVIEW + cautious protection"]
    G --> H["Authorized reviewer"]
    H --> I["Ground truth and assignment revision"]
    I --> J["Drift monitor / evaluation"]
    B --> K["Payload-free aggregate metrics"]
    C --> K
    K --> J
    J --> L{"Quality drop or high risk?"}
    L -->|Yes| M["Investigate, tighten auto-approval, fix pipeline/retrain"]
    M --> N["Benchmark, canary, approval, rollback plan"]
    N --> C
    L -->|No| O["Periodic monitoring"]
~~~

**Policy gates must check trusted sources**, including actor rights, purpose, field/record scope, recipients, label state, policy version, and current risk. Client-asserted or model-predicted labels never authorize exports alone.

When strong access-secret signals appear, hard rules or secondary detectors can require **blocking shares and routing for review** even if the model predicts INTERNAL. Still, detector signals need proper verification; not every token-like string is a real secret.

### Minimize telemetry

Useful metrics normally need only **logical source codes, formats, parser status, finding category, predicted label, confidence band, model version, and counts**. Avoid writing full tickets, customer names, tokens, or ID images into monitoring logs.

When reviewers need real samples, access must occur inside dedicated, permissioned review zones with explicit purpose, retention, and audit trails. External monitoring/OCR/AI vendors represent **new data recipients** requiring evaluation prior to transmission.

## 9. Sampling and building reliable ground truth

Reviewing only low-confidence files misses models being **confidently wrong**. A solid evaluation sample combines:

1. **Stratified random sampling** by source, format, time window, and predicted label.
2. **Oversampling high-risk groups** such as AUTH_SECRET, ID docs, broadly shared files.
3. **New-format samples** such as scanned PDFs, images, ZIPs, or unaccented Vietnamese.
4. **Disagreement samples** across models, rules, and reviewers.
5. **High-confidence samples** to spot errors models miss.
6. **Unreadable samples** to measure coverage without polluting classifier accuracy.

Document sampling methods when interpreting results. Error rates in suspicion-biased samples **cannot be extrapolated directly** to all production data. Global error estimates require proper sampling and weighting.

### Reviewer workflow

- Apply versioned guidelines with positive and negative examples.
- Grant content access only to reviewers with real need; never paste sensitive data into general tickets.
- Adjudicate when two reviewers disagree; record rationales and decision references.
- Separate model errors, parser errors, wrong gold labels, and ambiguous policies.
- When taxonomies change, review/re-label benchmarks prior to retraining.

**Human-created ground truth can also drift**, especially when reviewers rotate or criteria shift. Monitoring disagreement and override rates is part of quality governance.

## 10. Root-cause diagnosis before fixing models

| Symptom | Diagnostic question | Remediation path |
| --- | --- | --- |
| Errors cluster on scanned PDFs | Did OCR run, and how many pages succeeded? | Fix pipeline and check parser coverage. |
| Errors start after a release | Did tokenizer, column mapping, config, or artifact change? | Diff versions and roll back configs safely. |
| False negatives spike on Vietnamese | Do training data and detectors cover new text variants? | Add valid samples; evaluate retraining. |
| High reviewer disagreement | Did guidelines shift or lack boundary rules? | Standardize, adjudicate, update policies. |
| Confidence diverges from empirical accuracy | Did class priors or features shift? | Re-evaluate calibration/thresholds on independent sets. |
| Failures localized to one source | New source, ACLs, preprocessing, or schema differences? | Audit data map, permissions, extraction path. |
| Many files truncated | New length/token/timeout limits? | Adjust limits, chunking, and evaluate per policy. |
| Signs of detector evasion | Deliberately obfuscated text or injected instructions? | Layer controls, secure parsers, review, security response. |

**Never retrain before pinpointing root cause.** If broken OCR feeds empty strings to the model, retraining a text classifier fixes nothing.

## 11. Safe fallbacks when models are untrustworthy

| Situation | Safe behavior | What not to do |
| --- | --- | --- |
| UNREADABLE/PARTIAL file | PENDING_REVIEW; cap sharing until resolved | Treat zero findings as PUBLIC. |
| Confidence near threshold | Route to review or cautious label per policy | Pick lower label just to shrink backlogs. |
| Unrecognized model version in registry | Block high-risk actions; fall back to approved version if suitable | Trust an unverified artifact. |
| Severe drift in a segment | Pause auto-approval for that segment; audit recent exports | Keep exporting because global metrics look fine. |
| Consumer misunderstands RESTRICTED label | Quarantine/block channel; require approved mapping | Auto-downgrade to INTERNAL or drop label. |
| Reviewer overload | Prioritize high-risk items; add approved capacity | Skip reviews by default on sensitive docs. |

**Fail-safe does not mean halting all business unconditionally.** Minimal records can enter quarantine or controlled queues, yet permissions or required safeguards must never relax just to sustain throughput.

## 12. YAML monitoring metadata example

This sample illustrates design structure only; **it is not a specific product configuration**. Thresholds and policies must be calibrated and approved for real environments.

~~~yaml
classificationMonitor:
  monitorId: support-document-drift
  ownerTeam: data_security
  purpose: CLASSIFICATION_QUALITY_ASSURANCE
  approvedScopeRef: CLASSIFICATION_MONITORING_SCOPE
  sourceRefs:
    - support-attachments
    - support-ticket-text

  versions:
    modelRef: document-classifier@3.2
    parserRef: document-parser@2.4
    ocrRef: approved-ocr@1.6
    detectorRef: data-detectors@5
    vocabularyRef: DATA_LABELS@2.0
    handlingPolicyRef: DATA_HANDLING@4.1
    guidelineRef: LABEL_GUIDELINE@3

  segments:
    - source
    - fileFormat
    - language
    - parserCoverage
    - findingCategory
    - predictedSensitivity

  qualityMetrics:
    - categoryRecall
    - restrictedFalseNegativeRate
    - reviewerOverrideRate
    - highRiskUnderclassification
    - confidenceCalibration
    - unparseableDocumentRate

  baseline:
    evaluationSetRef: APPROVED_EVAL_SET_2026Q4
    samplingPolicyRef: RISK_STRATIFIED_SAMPLING
    baselineMetricsRef: CLASSIFIER_BASELINE_2026Q4

  actions:
    alertThresholdPolicyRef: CLASSIFIER_DRIFT_ALERTS
    releaseGatePolicyRef: CLASSIFIER_RELEASE_GATES
    onUnsupportedFormat: PENDING_REVIEW
    onCriticalUnderclassification: SUSPEND_AUTO_APPROVAL

  privacy:
    telemetryMode: AGGREGATED_METADATA
    prohibitRawPayloadLogging: true
    sampleAccessPolicyRef: CLASSIFICATION_REVIEW_ACCESS
    evaluationRetentionRef: CLASSIFICATION_EVAL_RETENTION
    cleanupPolicyRef: CLASSIFICATION_TEMP_CLEANUP

  reviewTriggers:
    - new_document_format
    - new_data_source
    - vocabulary_change
    - sustained_quality_drop
    - sensitive_data_incident
~~~

Metadata should link to artifact registries and execution evidence rather than relying solely on services self-reporting versions. Notably, **modelVersion, policyVersion, guidelineVersion, and assignmentRevision are distinct version types** and must not collapse into a single number.

## 13. Monitoring and response pseudocode

~~~text
function monitorClassificationBatch(batchRef, config):
    assert authorizedMonitor(config.approvedScopeRef)

    predictions = getTrustedPredictionMetadata(batchRef)
    coverage = computeParserCoverage(predictions)
    driftSignals = computeAggregatedSignals(
        predictions,
        dimensions = ["source", "format", "label",
                      "confidenceBand", "parseCoverage"]
    )

    reviewed = getApprovedReviewedSample(
        batchRef,
        samplingPolicy = config.baseline.samplingPolicyRef
    )
    quality = compareWithVersionedGroundTruth(
        reviewed, config.versions.guidelineRef
    )

    alert = approvedRiskPolicy.evaluate(
        signals = driftSignals,
        quality = quality,
        coverage = coverage,
        policyRef = config.actions.alertThresholdPolicyRef
    )

    if alert.criticalUnderclassification:
        policyGate.suspendAutoApproval(alert.affectedSegments)
        reviewQueue.enqueueSafeReferences(alert.affectedSegments)
        notifyOwnerWithAggregates(alert)

    if alert.investigationRequired:
        createInvestigation(
            baselineRef = config.baseline.baselineMetricsRef,
            versionRefs = config.versions,
            affectedSegments = alert.affectedSegments
        )

    saveAggregateMetrics(driftSignals, quality, coverage)
    return "MONITORING_COMPLETED"
~~~

This pseudocode omits production edge cases yet demonstrates two principles: **drift monitors emit controlled signals/recommendations**, while **policy gates decide auto-labeling and sharing rights**. Never log document contents or tokens to investigate; store only needed references, metrics, and statuses.

A tricky edge case occurs if a model changes a label mid-export. High-risk flows need assignment/policy version checks at export time or consistent architectural guarantees preventing stale-state bypasses.

## 14. When to retrain and how retraining data must be protected

**Retraining** is appropriate when evidence shows the model no longer generalizes to new data after checking parsers, schemas, guidelines, thresholds, and configs. Process:

1. **Define the goal:** reduce FNs for which specific group, rather than chasing overall accuracy.
2. **Verify sample usage rights:** confirm training purpose on customer data, recipients, and applicable obligations.
3. **Select minimal data:** restrict sources, timeframes, fields; prefer synthetic or dummy data when sufficient.
4. **Standardize labels:** apply versioned guidelines and adjudicate hard samples.
5. **Split train/validation/test:** prevent leakage from duplicate docs, format conversions, or near-duplicates across splits.
6. **Evaluate across sensitive cohorts:** AUTH_SECRET/RESTRICTED, scans, new languages, out-of-domain sources.
7. **Evaluate calibration/thresholds** on untouched, risk-representative evaluation data.
8. **Record artifacts:** model, parser, detector, sample provenance, and test results for authorized approval.
9. **Canary/shadow evaluation** within permitted scope using minimal metrics.
10. **Monitored rollout and rollback** without illegally loosening access.

Review samples may contain emails, addresses, private prose, or access secrets; copying them into notebooks, annotation tools, AI providers, or training stores creates **new processing activities and copies**. Maintain data maps, access controls, retention, and deletion paths. Never assume embeddings, vectors, or checkpoints are anonymous simply because they do not display raw text directly.

## 15. Safe releases, versioning, and rollback

| Artifact | Example | Why version it |
|---|---|---|
| **Model artifact** | document-classifier@3.2 | Traces which exact model predicted a label. |
| **Parser/OCR** | document-parser@2.4 | Inputs change even if models stay constant. |
| **Thresholds/calibration** | classification-thresholds@5 | Same model produces different actions under new thresholds. |
| **Detector rules** | sensitive-patterns@5 | Token and identifier detection carries independent logic. |
| **Vocabulary** | DATA_LABELS@2.0 | Defines valid labels/categories and semantics. |
| **Handling policy** | DATA_HANDLING@4.1 | Governs access, masking, exports, sharing. |
| **Assignment revision** | support-attachment revision 7 | Records asset label, approver, effective timestamp. |
| **Evaluation guideline** | LABEL_GUIDELINE@3 | Defines ground-truth evaluation criteria. |

During rollouts, first **upgrade consumer version understanding and policy enforcement** before widening new outputs. Check events, queues, DLQs, indexes, caches, exports, and legacy services. A consumer unfamiliar with RESTRICTED must never silently downgrade it.

**Rolling back a model does not roll back protection decisions.** If a newer model or reviewer found a real token in a document, reverting to the old model must never drop that label and allow exports. Code can roll back to stabilize pipelines while keeping protective policy barriers, review lists, and incident outcomes intact.

### Reference release gates

- Approved benchmark covering rare and high-sensitivity files.
- No under-classification regressions exceeding approved policy thresholds.
- Parser/OCR coverage meets targets across supported sources and formats.
- Consumers and policy gates handle unknown labels/versions safely.
- Zero sensitive payloads in logs or evaluation copies outside approved zones.
- Canary has metrics, rollback authority, and active monitoring owner.
- Service recovery paths never reopen unsafe export routes.

## 16. Drift across the entire data lifecycle

| Lifecycle point | Drift risk | Needed control |
|---|---|---|
| **Collection** | New files/uploads bring unseen data types | Collection limits, schema/format checks. |
| **Parser/OCR** | Text inside images missed; model sees empty input | Coverage metrics, fallbacks, versioned pipelines. |
| **Labeling** | Under-classification or skewed confidence | Human review, thresholding, per-category evals. |
| **APIs/sharing** | Overly low labels leak data to unsuitable recipients | Check actor, purpose, field scope, policy version. |
| **Logs/tracing** | Debugging drift accidentally logs PII/tokens | Schema allowlists, metadata logs, redaction. |
| **Caches/indexes** | Stale copies hold old labels, serving revoked data | Propagation, invalidation, version reconciliation. |
| **Queues/DLQs** | Old messages replay through workers ignoring new policy | Consumer version checks, quarantine as needed. |
| **Train/evaluation** | Production samples leak to notebooks, labeling, external AI | Purpose, permissions, data minimization, retention, deletion. |
| **Backup/restore** | Restores bring back stale data or assignments | Reconcile against active policies and valid deletion requests. |
| **Retention/deletion** | Datasets and checkpoints linger too long | Artifact- and copy-specific lifecycle policies. |

Upon deletion requests or purpose expiry, locate source documents, exports, OCR outputs, review samples, train/eval sets, caches, logs, indexes, backups, and related artifacts. Never declare data erased from every model and copy without verified mechanisms and evidence.

## 17. Case exercise: classifier missing ID document photos

A customer support system runs this pipeline:

~~~text
support-upload:
  PDF text, PDF scan, PNG, DOCX, ZIP

current pipeline:
  parser-v1 -> detector-v4 -> classifier-v2.1
  -> auto-assigns INTERNAL/CONFIDENTIAL/RESTRICTED
  -> policy allows exporting INTERNAL

prior baseline:
  80% PDF text, 10% DOCX, 10% other types

this month:
  45% PDF text, 35% PDF scan/PNG, 20% other types

symptoms:
  INTERNAL share climbed
  many PARTIAL/UNREADABLE files
  reviewers spotted ID photos labeled INTERNAL
  export workers still allow downloading INTERNAL files
~~~

Engineering proposes (A) lowering thresholds to boost CONFIDENTIAL labels or (B) retraining immediately on all production files. Security asks for a safer remediation path.

### Requirements

1. Identify plausible drift/failure types and what **cannot yet be concluded**.
2. Design quality measurements by format, category, and sensitivity.
3. Specify interim handling for unreadable scans prior to fixing the model.
4. Compare fixing OCR/parsers, tuning thresholds, and retraining.
5. Inventory copies of evaluation data and how to protect them.
6. List test cases for safe release and rollback.

### Solution guide

**Step 1 – Diagnosis.** Format distributions shifted markedly, pointing to data drift. Rising PARTIAL/UNREADABLE signals potential parser/OCR coverage loss. Rising INTERNAL rates and reviewer findings are risk signals; ground truth and policy/version info are still needed to confirm model quality drift.

**Step 2 – Sampling.** Use stratified random sampling across format, source, timeframe, and predicted label; supplement with high-risk ID docs, dummy tokens, high-confidence items, and unreadable files. Reviewers adjudicate with versioned guidelines. Track RESTRICTED recall/FNR and confusion matrix, AUTH_SECRET category, and OCR coverage.

**Step 3 – Immediate risk reduction.** Unscannable files lacking sufficient data must transition to PENDING_REVIEW or cautious safeguards rather than auto-exporting as INTERNAL. Audit already-generated exports/indexes. If exposed secrets or sensitive data appear, trigger proper incident workflows.

**Step 4 – Remediation order.** First verify OCR/parsers and source read access. Evaluate threshold tuning only after building test sets measuring recall and false positives. Retrain when evidence shows the model needs adaptation once pipelines work; never dump all production data into training by default.

**Step 5 – Data protection.** Map original files, temporary OCR text, reviewer samples, train/eval sets, labeling tools, logs, checkpoints, indexes, and backups. Minimize samples, use synthetic data where possible, and bind permissions, recipients, retention, and deletion.

**Step 6 – Testing and rollback.** Test scanned PDFs, embedded files, dummy tokens, unknown models/policies, export blocks, DLQ replays, index/cache propagation, and restores. Canary by segment. On model rollback, preserve verified assignments and protection policies; never reopen broad export permissions.

## 18. Common mistakes

| Mistake | Why it is dangerous | Improvement |
|---|---|---|
| Equating label-rate shifts with model drift | Real sources and distributions may simply have shifted | Check baselines, coverage, policies, and ground truth. |
| Tracking only global accuracy | Hides misses on rare critical classes | Monitor recall/FNR and RESTRICTED confusions. |
| Reviewing only low-confidence predictions | Misses confidently wrong predictions | Stratified sampling including high confidence. |
| Unreadable files marked PUBLIC | Zero signal stems from unreadable input, not safety | PENDING_REVIEW, cautious safeguards. |
| High confidence replaces approval | Scores may lack calibration and context | Policy gates and review where required. |
| Retraining to fix OCR failures | Models still receive empty input | Fix parsers and measure coverage first. |
| Fixed PSI threshold across all sources | Distribution shifts depend on context and sample size | Thresholds by baseline and risk policy. |
| Logging full text to debug | Spawns another sensitive data store | Aggregate metrics, controlled samples. |
| Using all production tickets to retrain | Risks out-of-purpose use, excess copies, leaks | Reuse assessment, minimal sampling, synthetic data. |
| Rollback erases valid classifications | Can reopen dangerous sharing paths | Preserve verified policies and review outcomes. |
| Forgetting caches, search indexes, DLQs | Copies continue using stale labels/versions | Data maps, propagation, reconciliation. |
| Omitting model/parser/guideline versions | Historical outputs become irreproducible | Version each artifact and decision revision separately. |

## 19. Self-assessment checklist

- Can I distinguish **data drift, concept drift, label-prior shift, annotation drift, policy drift, and pipeline drift**?
- Do I know whether the model predicts **data category**, **sensitivity level**, or both?
- Do baselines record sources, evaluation periods, model/parser/policy versions, gold labels, and sampling methods?
- Are **FULLY_PARSED, PARTIAL, and UNREADABLE** tracked instead of treating all files as uniformly scanned?
- Are dedicated metrics tracked for **AUTH_SECRET, RESTRICTED, and under-classification errors**?
- Do review sets mix random samples, high-risk cohorts, novel formats, and high-confidence predictions?
- Do reviewer labels follow versioned guidelines and adjudication?
- Do I separate **unverified signals** from **verified degradation**?
- Do alert thresholds and release gates have owners, empirical grounds, and approval policies?
- When classification fails, does the system fall back **safely** without downgrading or opening exports?
- Do I inspect parsers/OCR/schemas before deciding to retrain?
- Does retraining have valid processing purpose, minimal scope, and copy/sample governance?
- Are models, detectors, thresholds, vocabularies, policies, and assignments independently versioned?
- Do rollbacks preserve protective barriers and verified classifications?
- Are logs, caches, indexes, DLQs, evaluation sets, checkpoints, and backups inside data maps and retention/deletion?
- Do test cases and runtime evidence verify access rights, masking, exports, error handling, and drift?

**Expected learning outcome:** learners can recognize and differentiate drift types in automated data classification systems, build baselines and metrics meaningful for sensitive data, diagnose root causes rather than retraining blindly, design human review and safe fallbacks, roll out or roll back models without illegally widening access, and sustain controls over purpose, classification, minimization, logs, copies, retention, and deletion.
