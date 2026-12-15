# Label accuracy: measuring classification label accuracy and data control quality

## 1. What is Label accuracy and why does it matter?

**Label accuracy** is the degree to which **assigned data classification labels match adjudicated reference labels**, under a specific taxonomy, evaluation purpose, unit of observation, and point in time. Labels may express **security sensitivity** (Public, Internal, Confidential, Restricted), **data categories** (contact information, financial, authentication secrets, health), **processing constraints** (scheduled retention, sharing restrictions, redaction required), or a combined label set. Accuracy does not mean merely that "the system attached a label," but that **the label is assigned to the right object, with the right meaning, and current enough to drive appropriate controls**.

In the **Metrics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, label accuracy bridges **inventory, classification, sensitivity labels, collection and sharing limits, masking, retention, deletion, and protection of logs, copies, and test data**. A wrong label can cause **Restricted data to be transferred externally**, or cause **Public material to be unnecessarily blocked**, generating excessive manual exceptions and eroding trust in the system. The learning goal is to **measure label quality accurately, identify error types, and use results to improve data controls**.

**Example:** a `customer_note` column holds phone numbers, emails, complaint text, and occasionally secrets. An automated system assigns Internal based on schema name; reviewers determine many values warrant Confidential or Restricted under policy. Labeling coverage may still be **100%**, yet **accuracy for sensitive data is low**. Conversely, if every file is tagged Restricted "to be safe," controls become overly strict and push users to bypass them. Both are label-quality failures.

> **Principle:** A single number like "Accuracy = 98%" is insufficient to assess data protection if **the sample contains very few Restricted items, ground truth is unreliable, unlabeled items are omitted from the sample, or high-impact underclassification errors are hidden inside an average**. Alongside accuracy, measure **coverage, per-class precision/recall, underclassification, overclassification, uncertainty, and downstream control effectiveness**.

### Learning outcomes

After this lesson, learners can:

1. Define the **labeling unit, taxonomy, policy version, and evaluation scope**.
2. Distinguish **label coverage, label accuracy, label confidence, label completeness, and business impact**.
3. Build **ground truth/annotation guidelines, reviewer adjudication, and evaluation schedules**.
4. Compute **confusion matrices, precision, recall, F1, sensitivity, specificity, and macro/micro metrics**.
5. Analyze **underclassification, overclassification, hierarchical/multi-label disagreements**, and risk weights.
6. Design **sampling, confidence intervals, sample-size thresholds, and calibration** without biasing conclusions.
7. Evaluate labels across **fields, records, documents, attachments, logs, copies, test datasets, and AI-derived outputs**.
8. Monitor **model/policy drift, reviewer disagreement, inheritance/propagation, and downstream policy failures**.
9. Construct illustrative **SQL, Java/Spring Boot, YAML, JSON, Mermaid, Gherkin, and dashboard metrics**.
10. Practice via a **case study, test matrix, incident runbook, exercise, and checklist**.

## 2. Types of labels that must be distinguished

A system can store multiple label dimensions. A common mistake is treating them as one scalar or mixing two taxonomies with different semantics.

| Label group | Examples | Meaning | How to evaluate |
| --- | --- | --- | --- |
| **Sensitivity tier** | Public, Internal, Confidential, Restricted. | Protection tier or policy risk tier. | Exact match, under-/overclassification, per-tier recall. |
| **Data category** | EMAIL, PHONE, FINANCIAL, CREDENTIAL, HEALTH. | Content classes that can coexist. | Multi-label precision/recall, missing sensitive categories. |
| **Usage scope** | Support-only, Billing-only, Approved research. | Processing purpose and conditions. | Purpose alignment/verified contract, not just semantic content. |
| **Sharing restriction** | Internal-only, Approved vendor, No external export. | Recipient rights and egress. | Policy decision/conformance tests per workflow. |
| **Retention/hold** | 30-day operational, case hold, archive restricted. | Retention schedule and expiry. | Correct policy association and state/expiry validation. |
| **Provenance/quality** | Human-reviewed, auto-inferred, inherited, unknown. | Label derivation source and confidence. | Label provenance, review currency, and consistency. |
| **Derived data** | Anonymized-reviewed, pseudonymous, synthetic-test. | Transformation method and residual risk. | Linkability/transform evidence, not just text classification. |

**Confidential** does not equal **PII**: it could be a proprietary algorithm, while a public-facing email in context may still require access controls. **PII** does not mean **permitted to share with a specific vendor**: policy also evaluates purpose, authorization, and recipient. Label accuracy is a critical input, **not a substitute for a policy decision**.

### One object can carry multiple labels

For example, a support ticket has:

~~~text
sensitivity_tier = Confidential
data_categories = [CONTACT_EMAIL, SUPPORT_NOTE]
purpose_scope = CUSTOMER_SUPPORT
sharing_constraint = APPROVED_SUPPORT_PROCESSOR_ONLY
retention_policy_ref = SUPPORT_CASE_SCHEDULE
label_provenance = HUMAN_REVIEWED_WITH_MODEL_ASSIST
~~~

If an API key appears in the note, **data_categories** must add SECRET and sensitivity may need to escalate per policy. Do not evaluate the entire label vector with a single **string equality** check; each dimension has its own rubric.

## 3. Unit of evaluation: column, value, record, file, or dataset?

Label accuracy is meaningful only when the labeled target is explicit. A **schema field** may be labeled **Confidential**, while certain individual values fall under Restricted. A composite file may carry labels based on its contents, including **hidden sheets, image metadata, or nested attachments**.

| Granularity | Example object | Strengths | Limitations |
| --- | --- | --- | --- |
| **Source/asset** | `customer_database`, `support_bucket`. | Easy inventory and owner routing. | Masks varying sensitivity across columns/values. |
| **Dataset/table** | `orders`, `tickets`. | Useful for asset-level policy. | One table holds multiple sensitivity levels. |
| **Field/column/path** | `customer.email`, `ticket.metadata.note`. | Enables field-level sharing/masking. | Free text varies in value per record. |
| **Cell/value instance** | A single `ticket_note` value. | Evaluates content classifiers accurately. | High sampling cost and privacy risk on review. |
| **Record/entity** | A booking with its fields. | Evaluates entity-level handling policy. | Requires rules to aggregate field labels. |
| **Document/file** | PDF, spreadsheet, image, audio. | Matches DLP/sharing boundaries. | Hidden/OCR/metadata and attachments need inspection. |
| **Message/event/log entry** | API payload, queue message, diagnostic line. | Matches egress/retention boundaries. | May be truncated/encoded and contain nested objects. |
| **Derived artifact** | AI summary, embedding, aggregate. | Controls onward processing. | Source labels do not automatically reveal output sensitivity. |

### Do not sample only where labels already exist

If a data catalog lists 100,000 columns and only 40,000 have labels, measuring accuracy on those 40,000 and reporting "97% fields correctly labeled" misleads readers into thinking all data is protected. Report **label coverage** on 100,000, and report **accuracy** only on the subset with ground truth while explicitly stating the sampling frame.

### Schema-level and value-level accuracy differ

A column named **free_text_note** may be labeled Confidential at the schema level while a model detects SECRET in 0.5% of values. **Schema accuracy** reflects default tiers/constraints; **value-level sensitive-content recall** reflects anomaly detection. They do not replace each other; track both.

## 4. Label coverage differs from label accuracy and label quality

| Metric | Question | Does not prove |
| --- | --- | --- |
| **Label coverage** | How many in-scope objects have a valid label? | That the label is right. |
| **Exact-match accuracy** | Among items with ground truth, how many labels match? | Error severity or recall on rare Restricted items. |
| **Per-class precision** | Among predictions of class X, how many are right? | How many true X items were missed. |
| **Per-class recall** | Among true X cases, how many did the system catch? | Whether predicting X triggers many false alarms. |
| **F1** | Harmonic balance of precision and recall for a class. | That FN/FP costs are equal or confidence is calibrated. |
| **Underclassification rate** | How many items needing higher labels were downgraded? | That every downstream transfer leaked. |
| **Overclassification rate** | How many items were over-labeled? | That every business workflow is blocked. |
| **Label freshness** | How many labels remain valid under current version/review window? | That if content didn't change, old policy still applies. |
| **Provenance assurance** | Does the label have source/evidence/reviewer? | That the label is 100% right if the reviewer erred. |
| **Control conformance** | Do labels drive proper access/masking/DLP/retention? | Content label correctness if PEP fails. |

### Typical denominators

~~~text
label_coverage =
  eligible_objects_with_current_valid_label
  / discovered_eligible_objects

exact_match_accuracy_on_labeled_reference_sample =
  sampled_items_with_prediction_equal_adjudicated_reference
  / sampled_items_with_conclusive_reference_and_prediction

underclassification_rate_on_reference_sample =
  items_with_predicted_tier_lower_than_reference_tier
  / items_with_conclusive_reference_and_prediction

reference_sensitive_recall =
  sampled_sensitive_items_correctly_detected_by_selected_binary_rule
  / sampled_sensitive_items_under_the_rule_reference

label_freshness =
  current_assigned_labels_within_approved_review_window
  / current_assigned_labels_in_scope
~~~

**When there is no denominator** or insufficient ground truth, report **NO_DATA/INSUFFICIENT_REFERENCE** rather than forcing 0% or 100%. Denominators may vary by metric; do not add "missing label count" into the accuracy denominator without stating the convention.

## 5. Sensitivity taxonomy and tier ordering

An illustrative four-tier taxonomy:

| Tier | Examples | Typical controls |
| --- | --- | --- |
| **Public (0)** | Content approved for public release. | Integrity, publication approval, and appropriate purpose. |
| **Internal (1)** | Operational material not intended for the public. | Corporate access, restricted sharing. |
| **Confidential (2)** | Customer contacts, employee information, sensitive contracts. | Least privilege, encryption, field sharing/masking, retention. |
| **Restricted (3)** | Active credentials, signing secrets, special identity records, or high-risk data per policy. | Tight controls, avoid egress, JIT, secrets vault, high-impact approval. |

These examples **are not a universal legal classification**; each organization must maintain a taxonomy/policy suited to its data and operations. **Ordinal levels** support directional under-/overclassification evaluation, yet different cases within the same tier still carry different blast radii.

### Highest-content label rule

A document containing 99 Public pages and 1 Restricted page may require **document-level Restricted** if sharing controls apply to the whole file. However, that does not imply every paragraph in the document is Restricted; retain **fine-grained content labels** so redaction/splitting can reduce unnecessary sharing. An **explicit policy for aggregation and inheritance** by asset type is required.

### Controls look beyond tier alone

A Confidential record belonging to tenant B must not be readable by tenant A even though the tier matches. A Public PDF not yet approved for conditional publication cannot automatically be sent to every external recipient. Authorization must combine **tier, ownership, purpose, field, tenant, time, recipient, and action**.

## 6. Ground truth: reference labels are evidence-backed decisions

**Ground truth** in label accuracy is usually an **adjudicated reference label determined by experts/owners against a specific rubric**, not "absolute truth." Evaluators may lack full legal context, business purpose, or hidden file content; a classification label can also legitimately change when policies/versions or data change.

### Process for building a reference set

1. **Define taxonomy and evaluation question:** tier, data category, purpose constraint, or propagation?
2. **Define units/sources** and sampling access limits.
3. **Write annotation guidelines** with positive, negative, edge, unknown examples, and precedence rules.
4. **Select stratified samples** from the inventory, including unlabeled, high-risk, free text, outputs, and new sources.
5. **Limit visible data** to reviewers; prefer sanitized context and a restricted workspace.
6. **Two independent reviewers** for high-risk items, preserving disagreements before adjudication.
7. **Adjudicator/data owner** resolves conflicts and records rationale/evidence ref.
8. **Lock the reference version** to policy, timestamp/source snapshot, and reviewer permissions.
9. **Separate evaluation reference sets from tuning/training data** to prevent leakage.
10. **Plan refresh/relabeling** when taxonomy/business fields/sources change.

### Rubrics must not rely solely on column names

The name **customer_note** does not guarantee every value is Restricted or merely Internal. An **employee_id** may have different impact than a social security ID; `API_KEY_SAMPLE` in a test fixture differs from an active production key. Reviewers need **source, business process, content characteristics, context, transformations, identity linkage, and risk** under appropriate permissions.

### Reference uncertainty

If a reviewer cannot inspect an attachment due to an unsupported format, the record must be **REFERENCE_UNKNOWN/UNREVIEWABLE** or carry confidence and limitations, never forced to Public. When governance has not yet decided a policy edge case, **POLICY_REVIEW_REQUIRED** is real governance data and should not be buried as a false positive.

## 7. Label state, policy version, and reference validity

Every accuracy result must bind **effective label state** and **reference applicability**. Data may be scanned on Day 1, reviewed on Day 10, and summarized on Day 30, while source text or policy changed in between.

| State | Meaning | How evaluation handles it |
| --- | --- | --- |
| **PREDICTED** | Model/rule generated a candidate label. | Compare prediction against same-version reference; not yet assumed effective policy label. |
| **ASSIGNED** | Officially assigned label (manual, auto, inherited). | Evaluate effective assigned label and provenance. |
| **REVIEW_PENDING** | Label review requested. | Report pending separately; do not assume right or wrong. |
| **CONTESTED** | Reviewers or data owner disagree. | Do not force into conclusive reference. |
| **CONFIRMED** | Label approved under policy/version. | Reference usable within matching snapshot/scope. |
| **OVERRIDDEN** | Authorized user changed original label. | Preserve original prediction, override reason, and review expiry. |
| **EXPIRED/STALE** | Content or taxonomy changed without re-evaluation. | Freshness gap and reclassification workflow. |
| **UNKNOWN/UNSUPPORTED** | No trustworthy label or uninspectable. | Coverage/unknown report; may fail closed on egress. |
| **RETIRED** | Data object ended lifecycle or left current scope. | Retain history per policy; exclude from current snapshot. |

### Aligning evaluation timestamps

An object at **document version V3** under **policy taxonomy V5** must be compared against a **V3/V5 reference** or an approved migration mapping. Evaluating V3 predictions against V1 ground truth introduces discrepancies from data change rather than model error. Store **content_hash/content_version** safely, along with **label_model_version, taxonomy_version, reference_version, evaluated_at**, and **review status**.

### Inherited labels are not automatically verified

If a bucket is Confidential, objects inside may receive a default Confidential label; yet a Restricted secret inside JSON may still need a higher tier. Report **inherited label coverage**, **verified content accuracy**, and **exceptions requiring stronger controls** separately; never treat inheritance as ground truth solely because a mapping exists.

## 8. Confusion matrix: computing accuracy, precision, and recall

Consider a binary task: detecting **Restricted** vs **non-Restricted** on 1,000 sampled objects with reliable references:

| Reference / predicted | Predicted Restricted | Predicted non-Restricted | Total |
| --- | ---: | ---: | ---: |
| **Actually Restricted** | TP = 20 | FN = 20 | 40 |
| **Actually non-Restricted** | FP = 10 | TN = 950 | 960 |
| **Total** | 30 | 970 | 1,000 |

Formulas:

~~~text
accuracy = (TP + TN) / (TP + FP + FN + TN)
         = (20 + 950) / 1000
         = 97%

precision_for_restricted = TP / (TP + FP)
                         = 20 / 30
                         = 66.67%

recall_for_restricted = TP / (TP + FN)
                      = 20 / 40
                      = 50%

specificity_for_non_restricted = TN / (TN + FP)
                               = 950 / 960
                               = 98.96%

F1_for_restricted = 2 * precision * recall / (precision + recall)
                  = 2 * TP / (2 * TP + FP + FN)
                  = 40 / 70
                  = 57.14%

false_negative_rate = FN / (TP + FN)
                    = 20 / 40 = 50%
~~~

### Lesson from 97% accuracy

It sounds high, yet the system misses **half of all Restricted data**. If predicting non-Restricted allows files onto a low-control path, consequences can be severe despite high overall accuracy. Because of class imbalance, reports must include **per-class recall, confusion matrices, underclassification severity, and label coverage** rather than accuracy alone.

### Measurement ≠ business impact

**FN** here is a labeling error; it does not prove 20 files leaked. Impact depends on **whether each file was shared, who received it, policy enforcement, retention, and downstream copies**. Accuracy evaluates labels; DLP/control incidents evaluate **actions, enforcement, and actual exposure**.

## 9. Multi-class confusion matrix across four tiers

In four-tier sensitivity classification, error direction matters, not just right/wrong. Example across 1,000 synthetic items with reference labels, rows = **reference**, columns = **prediction**:

| Reference \\ Prediction | Public | Internal | Confidential | Restricted | Row total |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Public** | 170 | 20 | 5 | 5 | 200 |
| **Internal** | 10 | 180 | 25 | 5 | 220 |
| **Confidential** | 5 | 40 | 250 | 15 | 310 |
| **Restricted** | 2 | 8 | 40 | 220 | 270 |
| **Column total** | 187 | 248 | 320 | 245 | 1,000 |

In this example, **820 items match exact tier**, so exact accuracy = **82%**. With ordinal tiers Public=0, Internal=1, Confidential=2, Restricted=3:

- **Underclassified = 105 items**: predicted tier lower than reference, comprising 10 Internal→Public, 45 Confidential→Public/Internal, and 50 Restricted→Public/Internal/Confidential.
- **Overclassified = 75 items**: predicted tier higher than reference, comprising 30 Public, 30 Internal, and 15 Confidential.
- **Restricted recall = 220/270 ≈ 81.48%**.
- **Restricted precision = 220/245 ≈ 89.80%**.

Another system with 85% accuracy where 90 Restricted records were labeled Public can be **worse for protection** than an 82%-accurate system with adjacent-tier errors. Hence analyze **severity-weighted error, critical underclassification, and affected policy decisions**, rather than ranking solely by exact accuracy.

### Macro, weighted, and micro averaging

**Macro** averages per-class metrics, giving classes equal weight (useful for catching neglected rare classes). **Weighted** weights by reference class counts, which can be dominated by common classes. **Micro** pools TP/FP/FN across classes; in **single-label multiclass classification where each item has exactly one label and the class set is exhaustive**, micro-precision, micro-recall, and micro-F1 equal **accuracy**. When evaluating stratified samples or multi-label tasks, state sample weights and units clearly; never apply this equivalence indiscriminately.

### Error direction and distance

You can define **tier_distance = reference_tier − predicted_tier**: positive = underclassification, negative = overclassification. However, ordinal distance 2 does not automatically carry twice the cost of distance 1. **Restricted→Public** can be vastly worse than Internal→Public; risk weights must reflect **threat model and control impact**, not mere subtraction.

## 10. Multi-label classification: one object carrying multiple data types

A log event can contain **EMAIL, PHONE, SESSION_TOKEN** simultaneously. For multi-label classification, the reference is a set of labels rather than a single tier, e.g.:

~~~text
reference_categories = {EMAIL, PHONE, SECRET}
predicted_categories = {EMAIL, FINANCIAL}

correctly_detected = {EMAIL}
missing_labels = {PHONE, SECRET}
extra_labels = {FINANCIAL}
~~~

In this example:

- **Item precision**: 1 right / 2 predicted = 50%.
- **Item recall**: 1 right / 3 reference = 33.33%.
- **Item F1**: 2 / (2 + 1 + 2) = 40%.
- **Item exact-set/subset accuracy**: 0, since the predicted set does not match the entire reference.
- **Item Hamming loss** over the 4-label universe {EMAIL, PHONE, SECRET, FINANCIAL} = 3 mismatches / 4 = 75%; the result depends on the **label universe**.

### Do not evaluate every taxonomy with one accuracy score

If there are 1,000 label categories and each object has only 2 positives, Hamming accuracy can look high simply because most labels are absent. Specifically track **per-label recall** for SECRET, HEALTH, PAYMENT; macro/micro precision/recall/F1 and **missing sensitive label rate** are more informative than exact-set accuracy alone.

### Relationship between categories and tiers

A document carrying category SECRET with tier Internal is a **policy inconsistency** requiring remediation, even if the category classifier accurately predicted SECRET. Separate **content-category accuracy** from **sensitivity-tier decision consistency**; a dedicated layer evaluates the **categories + context → minimum tier** mapping rule.

### Hierarchy

Labels can form a tree:

~~~text
PERSONAL_DATA
  CONTACT
    EMAIL
    PHONE
  FINANCIAL
    BANK_ACCOUNT
    PAYMENT_TOKEN
SENSITIVE_TECHNICAL
  AUTHENTICATION
    PASSWORD
    ACTIVE_SECRET
~~~

If the reference is BANK_ACCOUNT and prediction is FINANCIAL, the model recognized the parent category yet missed the child label needed for masking. You may report **hierarchy-aware partial credit** as a secondary metric, but **never use partial credit to permit egress** when policy requires blocking exact bank/account identifiers.

## 11. Cost-sensitive label accuracy and misclassification severity

In data protection, a **false negative** on Restricted can send data down a low-control path, whereas a **false positive** over-protects data and disrupts business workflows. Costs are asymmetric and not necessarily measurable in money.

| Reference → predicted | Issue | Priority direction |
| --- | --- | --- |
| **Restricted → Public** | Severe error; can bypass almost all protections. | Critical underclassification, rapid review, policy guardrails. |
| **Restricted → Confidential** | Still underclassification; can weaken egress/JIT/secret handling. | High-priority review depending on data category. |
| **Confidential → Internal** | May accidentally allow sharing/export. | Reclassification and downstream access review. |
| **Internal → Public** | May cause unintended public exposure. | Review public release/recipient context. |
| **Public → Restricted** | Overclassification; impedes products/workflows. | Correct tier, monitor FP and exception pressure. |
| **Internal → Confidential** | Increases friction/retention controls; usually lower disclosure risk. | Business workflow calibration. |

### Illustrative cost matrix

~~~text
Reference \\ Prediction   Public  Internal  Confidential  Restricted
Public                      0       1           2            3
Internal                    5       0           1            2
Confidential               15       6           0            1
Restricted                 50      25          10            0
~~~

These weights only **illustrate risk priority**, not a standard or real financial cost. Risk owners must evaluate **data class, volume, access and egress controls, subject impact, and business context**, avoiding one fixed table for every data type and subject. Do not let a **weighted average score** obscure critical errors: enforce **hard gates for Restricted→Public or missed active secrets**.

### Suggested metrics

~~~text
weighted_label_error =
  sum(evaluation_weight_i * risk_cost(reference_i, predicted_i))
  / sum(evaluation_weight_i)

critical_underclassification_count =
  count(items with reference = Restricted
        and predicted tier below approved critical boundary)

high_impact_missed_sensitive_count =
  count(adjudicated sensitive items whose required control label was absent)
~~~

Do not treat a low weighted error as a guarantee against critical underclassification. If the sample is only 10,000 out of millions of items, you still need **confidence metrics, sampling plans, production detection controls, and unknown coverage**.

## 12. Sampling: how to draw representative samples and catch rare classes?

If you randomly sample 1,000 records from a data warehouse, a Restricted class at 0.1% prevalence may barely appear. If you sample only DLP alerts, the sample is positive-rich and misses false negatives. Therefore, you need **representative samples to estimate prevalence** and **stress/high-risk samples to catch errors**.

### Two-stream design

| Sampling stream | Objective | How to report |
| --- | --- | --- |
| **Representative probability sample** | Estimate overall accuracy/rates for a defined population. | Sampling frame, inclusion probabilities/weights, CI, nonresponse. |
| **Risk-enriched sample** | Stress-test Restricted, new schemas, hidden files, logs/AI outputs. | Per-cohort/high-risk test metrics; do not claim population representativeness. |
| **Detector-negative sample** | Measure missed labels where detectors stayed silent. | Independent content review within approved scope. |
| **Recent drift sample** | Spot changes after releases/features/new vendors. | Comparability/baseline with versions/conditions. |
| **Reviewer challenge corpus** | Test identity edge cases and policy conflicts. | Regression accuracy; do not infer production prevalence. |

### Stratification

You can stratify by **data class, service, region, tenant class, label provenance, model confidence, text/image/PDF/JSON, channel, age/version, and presence of manual overrides**. To estimate population metrics, apply **design weights** based on selection probabilities. Never take a raw average from a 50%-Restricted oversampled set and claim 50% of production is Restricted.

### Population and sampling frame

Explicitly state whether the frame is **all discovered production fields at a given inventory snapshot** or **all inspected document files in an agreed window**. Unreadable files, unlabeled items, third-party copies, and test environments may belong to the target scope yet fall outside the frame; report **discovery/inspection coverage** separately.

### Review access controls

Do not export full customer data into spreadsheets for labeling. Use **limited approved samples inside a protected workspace**, blind reviewers where appropriate, masking that preserves classification cues, and **case-scoped evidence** for sensitive samples. Random sampling is not a license for unbounded access to raw records.

## 13. Statistical confidence, confidence intervals, and sample size

A **Restricted recall = 9/10 = 90%** result carries far different certainty than **900/1,000 = 90%**, even though the ratio is identical. With small samples or rare classes, reporting two decimal places creates false precision.

### Always report numerator and denominator

Instead of saying only "precision 95%," write:

~~~text
Label: RESTRICTED
Reference scope: reviewed production document sample V7
Recall: 18 / 20 = 90%
Reference-positive sample size: 20
Sampling method: risk-enriched, not representative
Confidence claim: NOT_ESTIMATED_FOR_PRODUCTION_PREVALENCE
Known gaps: scanned media, newly added archive formats
~~~

### Confidence intervals for proportions

Under **simple random sampling with independent observations and valid assumptions**, a reference interval for proportion `p` is the **Wilson score interval**. Given **n** observations, **x** successes, \(\hat p = x/n\), and \(z \approx 1.96\) for nominal 95%:

\[
\mathrm{center}=\frac{\hat p + z^2/(2n)}{1+z^2/n},\quad
\mathrm{halfwidth}=
\frac{z}{1+z^2/n}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

The approximate interval is **center ± halfwidth**. This **is not** an absolute guarantee that the true rate lies inside; if sampling is unrepresentative, observations cluster by file/tenant, or review labels are unreliable, iid Wilson bounds can be wrong. For **stratified/cluster samples**, consider **design-based variance/cluster bootstrap** and disclose weights/methods.

### Sample size depends on the objective

A rough formula to estimate a proportion within margin of error **e** under SRS is \(n\approx z^2p(1-p)/e^2\); \(p=0.5\) is the conservative choice for variance. However, label accuracy needs more than an **overall error margin**: to estimate Restricted recall, the sample must contain **enough reference-positive Restricted items**; when prevalence is rare, oversample and report separately. Review cost, clustering, confidence, and nonresponse make actual sample sizes differ from simple formulas.

### Do not infer "zero missed labels" from a few tests

0 failures in 20 positive examples yields 100% observed sample recall, yet does not prove 100% production recall. Report **number of tested cases and intervals/limitations**, expand testing on hard cases and drift/unknown formats, and maintain preventive controls. Similarly, "no PII found" by a detector does not prove zero PII exists.

### Weighted estimation and nonresponse

If each stratum \(h\) has population size \(N_h\), evaluated items \(n_h\), and accuracy \(p_h\), the stratified overall estimate is:

\[
\widehat{P}=\sum_h\frac{N_h}{\sum_j N_j}p_h.
\]

This requires a sufficiently accurate sampling frame, conclusive labels, and valid design assumptions. **UNREVIEWABLE**, encrypted, expired, or missing items must not be silently dropped without reporting **nonresponse/coverage** and selection impact. Use sensitivity analysis for unknown groups when needed.

## 14. Inter-reviewer agreement and annotation guideline quality

If two experts apply the same guideline and repeatedly disagree, model label accuracy lacks a stable reference. Reviewer disagreement can stem from **ambiguous taxonomies, missing context, conflicting policies, unreadable files, or lack of processing-purpose knowledge**, not just reviewer "error."

### Annotation quality control workflow

1. Reviewers A and B evaluate **independently**, viewing the same authorized source snapshot/context.
2. Record **raw reviewer decisions** without forcing consensus prior to measurement.
3. Compute **raw agreement** and inspect **cross-tier confusion**.
4. Analyze disagreements by **field, category, hidden content, tier, and business purpose**.
5. An adjudicator or data owner issues the **conclusive reference** and rationale.
6. Update **guidelines/examples**, then run a calibration exercise.
7. Re-test on a **holdout** set to verify improved consistency.
8. Version annotation policies and retain authorized audit history.

### Agreement is not accuracy

**Percent agreement** = items where two reviewers assign the same label / items both assigned. **Cohen's kappa** can be used for two raters on single-label tasks when assumptions hold; kappa adjusts for chance agreement given label distributions, yet is sensitive to prevalence and marginal distributions. Weighted kappa is sometimes useful for ordinal tiers; multi-label and multi-rater tasks require suitable alternatives.

Do not call kappa "accuracy." Two reviewers can **both be wrong** due to a misunderstood guideline, so still use **policy owner validation, edge-case challenge sets, and incident feedback**.

### Reference adjudication can still err

For example, a reviewer sees `test_api_key` and marks Restricted, whereas the secure test harness confirms it is a disabled token in a synthetic namespace. Conversely, a reviewer misses a **real credential in a hidden spreadsheet** because only visible cells were shown. Require **verified context, file completeness, classification authority**, and UNKNOWN when information is insufficient.

## 15. Accuracy by labeling source: human, rule, model, and inherited

No single labeling method is 100% accurate on its own. Monitoring must distinguish labels produced by **manual review, deterministic rules, ML classifiers, inherited parent labels, DLP content detection, policy mappings, and human overrides**.

| Provenance | Strengths | Failure modes |
| --- | --- | --- |
| **Manual owner label** | Carries business/purpose context. | Subjective, stale, misses hidden file content. |
| **Rule/schema-based** | Repeatable, easy to audit. | Unknown columns, misleading naming conventions, regex FNs. |
| **ML content classifier** | Captures diverse text/format patterns. | Distribution drift, confidence calibration, label leakage. |
| **Inherited label** | Covers new objects quickly. | Overly broad parent or missing high-risk child overrides. |
| **DLP detector** | Spots sensitive content at egress. | Scan gaps, archive/OCR coverage, FP/FN. |
| **Human override** | Fixes context-specific edge cases. | Unjustified downgrades, missing expiry, privileged bypass. |
| **Aggregation inference** | Infers tier from fields/records. | Small-group/linkability issues and nonlinear semantics. |

### Results should be disaggregated

A dashboard can report **manual-reviewed exact accuracy, auto-classifier per-label recall, inherited-label disagreement, label confidence calibration, and override error trends** instead of pooling everything. If most high-risk items are reviewer-confirmed while most low-risk items rely on inherited rules, overall accuracy suffers from **review allocation bias**.

### Do not use the same annotations for both tuning and reporting

If a model/regex is tuned directly on 200 edge cases and then "evaluated" on those same 200 cases, results are overly optimistic. Separate **development, validation, and locked evaluation/holdout**, version corpora, and prevent inadvertent leakage via sample IDs or training content.

## 16. Prediction confidence and calibration

A model may output `confidence_score=0.98`, yet if out of 100 cases around 0.98 only 70 are correct, confidence is **uncalibrated**. Verify **reliability across score bins**, sliced by class/source/format, accounting for rounding/smoothing on small samples.

| Confidence band (simulated) | Items reviewed | Correct predictions | Observed accuracy |
| --- | ---: | ---: | ---: |
| 0.50–0.69 | 100 | 62 | 62% |
| 0.70–0.89 | 100 | 78 | 78% |
| 0.90–1.00 | 100 | 83 | 83% |

Even the highest confidence bin is wrong **17%** of the time; you cannot auto-skip review merely because the model returned >0.9. These numbers illustrate how to read calibration, not the performance of any specific model.

### Confidence is not authority

Even if a rule is highly confident data is Public, **field contracts/tenant authorization** may still forbid publication. For high-risk assets, evaluate **critical FN rates, out-of-distribution flags, policy conflicts, and manual approvals**, rather than treating a threshold as a permission token.

### Selective classification

A system may choose **AUTO_ASSIGN** within tested boundaries and **ESCALATE_REVIEW** when confidence is low, rules conflict, or content is unsupported. Measure:

~~~text
auto_assignment_coverage =
  items_assigned_automatically_without_human_review
  / all_eligible_items

accuracy_of_auto_assigned_subset =
  reference-verified_correct_auto_assigned_items
  / reference-verified_auto_assigned_items

manual_review_workload =
  items_routed_for_review_per_window

unknown_or_abstention_rate =
  items_with_no_safe_conclusive_label
  / eligible_items
~~~

Do not report high accuracy on the auto-assigned subset while forgetting the system abstains on 70% of items and the review backlog is growing. **Coverage × accuracy × latency × critical errors** are all part of end-to-end quality.

## 17. Label drift: changes in data, taxonomy, and workflows

A once-accurate label can become wrong when **content changes, business use cases shift, retention conditions update, new vendors join, files export to new formats, or taxonomies are revised**.

| Drift trigger | Signal | Action |
| --- | --- | --- |
| **New source field** | Schema added `customer_private_note`. | Default unknown/deny sensitive sharing, review label. |
| **Changed value distribution** | Support notes contain more secret patterns. | Value-level reclassification sample, DLP tests. |
| **New file types** | PDF OCR, images, audio, encrypted archives. | Format coverage review and specialist scans. |
| **ML model update** | Confidence/label proportions shift. | Versioned holdout evaluation and rollback criteria. |
| **Taxonomy revision** | Internal label split into two subclasses. | Reference migration mapping/owner approval. |
| **Purpose or partner change** | Dataset used for AI/external analytics. | Review sharing constraints, not just content tier. |
| **Retention change** | New statutory/contract retention schedule. | Label-to-retention rule mapping review. |
| **New derived artifact** | AI summary, vector index, test export. | Classify derivative and propagation. |
| **Owner/tenant change** | Merged accounts, cross-tenant access rules. | Recompute scope/authorization; do not infer from old labels. |
| **Expired review** | Old manual confirmation no longer current. | Review refresh, unknown status where necessary. |

### Monitoring must cover unobserved data too

A label distribution shifting from 80% Confidential to 5% after a service release could mean **successful minimization**, or **the classifier stopped scanning nested JSON fields**. Track **label counts, discovered asset counts, inspected formats, source/schema versions, unknown-label coverage, and synthetic canaries**. Never explain drift using only a single histogram.

### Change-point ≠ root cause

Detecting a distribution shift only starts the investigation. Cross-check **data changes, policy versions, model rollouts, source onboarding, manual overrides, incidents, and retention/deletion** to determine root causes and actions.

## 18. Versioning, lineage, and derived labels

Labels should not exist as immutable strings detached from objects. An asset with **source field V2**, **document copy V4**, **search index V1**, and **AI output V3** needs **label lineage**, distinguishing **copies vs derived artifacts**.

~~~mermaid
flowchart TD
    SRC[("Source assets / fields / classifications")] --> EX["Purpose-scoped projection and masking"]
    EX --> MSG[("API / event payload with approved fields")]
    MSG --> V["Vendor processor / subprocessor"]
    V --> DOC[("Stored document and preview")]
    V --> IDX[("Search / OCR / vector index")]
    V --> LOG[("Diagnostic safe metadata")]
    V --> AI[("AI summary / derived output")]
    DOC --> L["Label lineage and classification review"]
    IDX --> L
    LOG --> L
    AI --> L
    SRC -. "Source label and policy version" .-> L
    L --> POL["Action-specific authorization and DLP / retention"]
    POL --> MON["Label accuracy, coverage, drift and control metrics"]
~~~

### Label propagation requires semantic checks

If a source is Restricted, a **full raw copy** typically must retain commensurate protection. If output has been **redacted, aggregated, synthesized, or appropriately de-identified**, risk may differ, yet labels must never be downgraded simply because `transform_name` contains "mask." Review **actual content, residual linkability, join keys, small groups, recipients, and keys**, updating lineage and data use.

### Copies in logs/backups

Label accuracy on a source table does not automatically ensure **APM logs, CI artifacts, or immutable backups** have matching classification/retention. Monitoring must sample **copies/derived assets** and review **effective labels per recipient/location**, along with **owner, TTL, and deletion path** metadata. Never take record label accuracy as proof that all copies were deleted.

## 19. Connecting label accuracy to DLP and field-level sharing

Accurate labels help **DLP, access controls, encryption, masking, and sharing rules** apply properly, yet a policy enforcement point can fail even when labels are right. Conversely, DLP detectors may spot secrets inside documents labeled Public and feed that back to the classifier.

| Control | Consequence of wrong label | Metrics to measure together |
| --- | --- | --- |
| **DLP egress** | Restricted labeled Public; not inspected/blocked under right rule. | Critical FN rate + inspection coverage + blocked/delivered outcomes. |
| **Field-level sharing** | Confidential phone sent via full API DTO. | Label accuracy + purpose-to-field violations. |
| **Masking/redaction** | Source field unlabeled; masking skipped. | Sensitivity recall + transform coverage + residual data detection. |
| **Encryption/key policy** | Lower-tier data stored/decrypted broadly. | Tier underclassification + key/IAM control checks. |
| **Retention/deletion** | Wrong category yields wrong schedule. | Label-policy mapping accuracy + copy expiry dispositions. |
| **Data minimization** | Fails to identify sensitive fields unneeded for collection. | Unknown-label rate + unnecessary field collection. |
| **Dev/test fixtures** | Real personal data labeled synthetic. | Source provenance review + nonprod sensitive findings. |
| **Logging/audit** | Raw secrets land in general logs due to wrong label. | Logging contract + label recall + safe-event tests. |
| **Subprocessor copy** | Vendor stores derived PII labeled Internal. | Copy-level label accuracy + recipient/retention mapping. |

### Do not equate detection quality with prevention quality

A detector with **99% Restricted recall** does not prove egress blocks 99% of leaks, because of **uninspected channels, monitor-only rules, recipient authorization bugs, or downstream copies**. Evaluate along the chain:

~~~text
Source discovery and label coverage
   -> content classification correctness
   -> current policy decision
   -> enforcement action
   -> transfer/copy outcome
   -> retention/revocation/deletion outcome
~~~

Each stage needs its own **denominator, evidence, and unknowns**. If delivery is unknown, do not record a confirmed leak; if source labels erred yet the PEP blocked via another control, do not claim data leaked.

## 20. When label accuracy is high yet data privacy remains poor

Cases where accuracy is right while controls fall short:

1. **Label right but no purpose-to-field check:** API sends the entire profile to a vendor.
2. **Label right but wrong principal tenant check:** cross-tenant reads go unblocked.
3. **Label right but DLP agent offline:** labeling fails to stop actual uploads.
4. **Label right but exporter drops metadata:** CSV does not carry labels downstream.
5. **Label right but masking is CSS/preview only:** raw values stay in HTML/DOM/PDF text layers.
6. **Label right but debug logs capture raw requests:** monitoring becomes a secondary PII copy.
7. **Label right but retention schedules unenforced:** expired active copies remain undeleted.
8. **Label right but backup restore ignores current deletion ledger:** deleted data resurrects.
9. **Label right but AI output re-infers sensitive facts:** derivative needs separate review.
10. **Label right but approved recipient shares onward outside purpose:** missing contract/account/vendor controls.

Therefore, do not use label accuracy as a **composite compliance score**. Combine **classification metrics, policy conformance, data minimization, DLP trends, incident evidence, copy inventories, and lifecycle assurance**, stating each KPI's limitations.

## 21. Architecture for evaluating and monitoring Label accuracy

~~~mermaid
flowchart TD
    SRC["Data inventory: fields, records, documents, logs, copies, AI outputs"] --> POP["Versioned population and sample frame"]
    POP --> SAM["Representative and risk-enriched sample selection"]
    SAM --> REV["Restricted annotation workbench"]
    REV --> RA["Independent reviewers and adjudication"]
    RA --> REF[("Protected conclusive reference set")]
    SRC --> CL["Rule/model/human/inherited label assignment"]
    CL --> PRED[("Versioned effective label snapshots")]
    REF --> JOIN["Join exact unit, content, taxonomy and snapshot versions"]
    PRED --> JOIN
    JOIN --> QC["Quality checks, unknown/ambiguous counts, weights"]
    QC --> MET["Confusion matrices, accuracy, recall, risk errors, CI"]
    SRC --> COV["Inventory / inspection coverage and label freshness"]
    COV --> MET
    MET --> DB["Scoped metrics and evidence dashboard"]
    DB --> REM["Remediation: rule, rubric, source, label, access, DLP"]
    REM -. "Controlled change and holdout regression" .-> CL
    REM -. "Guideline/version update" .-> REV
~~~

### Trust boundaries

The **annotation workbench** may need access to sensitive content to classify it, whereas the **analytics dashboard** needs no raw payloads. **Reference labels** must never be copied from model predictions, which creates self-confirmation bias. Data owners/reviewers determine **conclusive labels** under policy, while system owners operate **sampling, metric computation, and access controls**.

### Monitor the labeling pipeline, not just outputs

Track **discovered population → eligible items → successfully inspected → predicted labels → assigned effective labels → reviewed reference → conclusive comparisons → remediation applied**. Every layer can drop objects and introduce selection bias. Never assume 100% evaluation coverage simply because 100% of a sample was matched.

### Hidden content and unsupported formats

If a scanner cannot read **password-protected archives, PDF text layers/OCR, audio, hidden spreadsheet sheets, or encoded JSON**, mark the object **UNSUPPORTED/INSPECTION_GAP**. Never default to Public, and never claim "high accuracy" over objects that never entered the sample.

## 22. Metric dictionary for the Metrics chapter

A metric dictionary must specify **formula, source, denominator, unit, sampling scheme, time window, version, and status**. Example:

| Metric ref | Numerator | Denominator | Unit | Status when data missing |
| --- | --- | --- | --- | --- |
| **asset_label_coverage** | Assets with effective current label. | Discovered eligible assets. | % | NO_DATA when inventory missing. |
| **field_label_coverage** | Fields with verified current label. | Discovered in-scope fields. | % | UNKNOWN if schema scanning insufficient. |
| **exact_tier_accuracy** | Conclusive reference/prediction tier matches. | Comparable conclusive reviewed pairs. | % | INSUFFICIENT_REFERENCE. |
| **restricted_recall** | True Restricted predicted Restricted. | Reference Restricted in evaluated cohort. | % | NO_POSITIVE_REFERENCE. |
| **restricted_precision** | Predicted Restricted that are reference Restricted. | Conclusive predicted Restricted. | % | NO_PREDICTED_POSITIVE. |
| **critical_underclassification** | Restricted predicted below critical boundary. | Reference Restricted in same cohort. | Count and % | INSUFFICIENT_REFERENCE. |
| **high_impact_error_cost** | Weighted reference/prediction loss. | Sum of evaluation weights. | Risk index | NO_DATA/WEIGHT_REVIEW. |
| **multilabel_micro_f1** | Aggregated TP/FP/FN across categories. | Formula from same label universe. | Score | UNDEFINED if no relevant positives. |
| **unknown_label_rate** | Eligible items lacking safe label. | All eligible discovered items. | % | UNKNOWN frame size. |
| **label_freshness** | Assigned labels within effective review window. | Current assigned labels. | % | Version/time unknown. |
| **review_disagreement_rate** | Double-reviewed items with differing judgments. | Double-reviewed comparable items. | % | NO_DOUBLE_REVIEW. |
| **override_rate** | Current labels overridden by authorized reviewer. | Current labels in scope. | % | Scope/version missing. |
| **accuracy_of_auto_subset** | Reviewed correct auto-assigned items. | Reviewed auto-assigned items. | % | Sample bias annotated. |
| **label_propagation_consistency** | Derived copies with accurate reviewed effective labels. | Sampled derived copies with conclusive reference. | % | No reviewed downstream sample. |
| **critical_label_to_control_gap** | Critical cases where label is right yet PEP fails. | Evaluated critical control test cases. | Count/rate | NOT_TESTED, never assumed zero. |

### Label coverage must not be multiplied blindly with reviewed accuracy

If 50% of fields have labels and 19/20 in a conclusive sample are accurate, report **coverage=50%; accuracy in reviewed sample=95% (19/20)**. Do not multiply **0.5 × 0.95 = 47.5%** and call it overall "true correctly classified percentage" if sample/label coverage differ in population/design and missingness is non-random. You can build a composite **effective correctness coverage** only when frame/weights are fully defined and verified, stating all assumptions.

### Quality gate policies

Depending on risk appetite, set **minimum Restricted recall, maximum critical underclassification, freshness review SLA, minimum category coverage, and no unknown sharing**. Bind **sample size/CI, supported formats, and reviewer confidence**; never apply one immutable threshold across all sources.

## 23. YAML: Label accuracy evaluation policy

This is **illustrative policy-as-data** for a learning module. Refs, thresholds, and taxonomy must be approved by data owners/legal/security for real environments; YAML alone creates neither enforcement nor ground truth.

~~~yaml
policy_ref: label_accuracy_governance_demo
policy_version: 5
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
topic: Label accuracy
scope:
  module_purpose:
    - inventory_classification
    - data_minimization
    - label_driven_control_assurance
  included_granularity:
    - field_path
    - document_version
    - log_event_class
    - derived_output
  environments:
    - approved_production_metadata
    - approved_test_synthetic
  exclude_unverified_or_stale_reference_from_accuracy: true
  include_unknown_items_in_coverage_report: true
taxonomy:
  taxonomy_ref: data_sensitivity_tier_demo
  taxonomy_version: 5
  ordered_tiers:
    - Public
    - Internal
    - Confidential
    - Restricted
  content_categories:
    - CONTACT_EMAIL
    - CONTACT_PHONE
    - FINANCIAL
    - ACTIVE_SECRET
    - SENSITIVE_FREE_TEXT
    - UNKNOWN
  require_contextual_business_policy_review: true
population:
  inventory_snapshot_ref: verified_asset_inventory
  require_discovery_scope_and_counts: true
  unsupported_formats: report_as_unknown
  never_assume_unlabeled_public: true
sampling:
  design_ref: risk_stratified_and_probability_sample
  cohorts:
    - representative_random
    - critical_restricted_oversample
    - detector_negative_review
    - new_schema_and_derived_copy
  require_inclusion_probabilities_for_population_estimates: true
  no_population_claim_from_risk_enriched_sample: true
  minimum_reference_positive_for_restricted_recall_report: 30
  low_sample_report_state: INSUFFICIENT_REFERENCE
reference:
  annotation_guideline_ref: approved_classification_guideline_v5
  source_snapshot_binding_required: true
  independent_review_for_high_impact: true
  adjudicator_role_ref: trusted_data_owner_reviewer
  allow_reference_states:
    - CONCLUSIVE
    - REVIEW_PENDING
    - CONTESTED
    - UNREVIEWABLE
  use_conclusive_only_for_standard_accuracy: true
  preserve_disagreement_and_review_reason: true
  separate_holdout_from_model_tuning: true
prediction:
  required_metadata:
    - object_ref
    - object_version
    - taxonomy_version
    - assigned_label
    - label_source
    - policy_version
    - effective_at
  require_current_effective_label: true
  unknown_or_conflict_state: REVIEW_REQUIRED
  review_downgrades_from_restricted: true
metrics:
  - exact_tier_accuracy
  - per_tier_precision
  - per_tier_recall
  - macro_and_micro_f1
  - restricted_critical_underclassification
  - ordinal_under_and_overclassification
  - risk_weighted_error
  - label_coverage
  - unknown_and_unsupported_rate
  - label_freshness
  - review_disagreement
  - propagation_consistency
  - downstream_label_control_gap
reporting:
  metric_definition_version: 5
  confidence_interval_method: per_sample_design_review
  report_numerator_denominator_and_sample_size: true
  include_source_and_policy_version: true
  suppress_small_sensitive_cohorts: true
  unknown_and_no_data_are_not_zero: true
  separate_accuracy_coverage_and_control_conformance: true
guards:
  high_impact_underclassification_requires_review: true
  do_not_release_unknown_sensitive_field_by_default: true
  test_label_to_dlp_and_access_policy_mapping: true
  validate_content_and_derived_copy_labels: true
  do_not_use_accuracy_as_authorization_token: true
  sample_critical_secret_categories_independently: true
change_triggers:
  - new_source_field_or_document_type
  - taxonomy_or_business_purpose_change
  - new_rule_or_classifier_version
  - new_external_recipient_or_subprocessor
  - new_logging_or_ai_derived_output
  - retention_or_deletion_rule_change
  - coverage_or_annotation_disagreement_regression
privacy:
  reviewer_access_scope: approved_minimum_necessary
  log_only_safe_annotation_metadata: true
  keep_raw_source_content_out_of_dashboards: true
  protect_evidence_and_identity_mapping: true
  audit_reviewer_overrides_and_exports: true
  retention_schedule_ref: approved_label_evaluation_schedule
owners:
  data_owner_ref: inventory_data_owner
  security_ref: data_security_policy_owner
  privacy_ref: data_protection_governance
  evaluation_ref: classification_quality_owner
~~~

### Thresholds must be explained

For example, `minimum_reference_positive=30` is an illustrative reporting threshold, **insufficient to guarantee a narrow CI or prove high recall**. Even with 0/30 missed Restricted items, CIs, coverage, and hidden formats still matter. Control owners may require larger samples or **zero observed critical misses in release holdouts**, yet never turn that into a 100% population safety guarantee.

### Policy metrics must have implementations

A YAML rule `do_not_release_unknown_sensitive_field_by_default` works only when **source API/ETL/export/DLP PEPs** enforce it in practice, not because a dashboard displays a threshold. Mark each control **ENFORCED/TESTED/DECLARED/UNKNOWN** and never count policy text as enforcement proof.

## 24. JSON: annotation, prediction, and evaluation report

### Item metadata and adjudicated reference

~~~json
{
  "schema": "LabelAccuracyEvaluationItem:v3",
  "evaluation_item_ref": "eval-item-demo-042",
  "object_ref": "synthetic-asset-ref-042",
  "object_version": "v7",
  "granularity": "FIELD_PATH",
  "field_path_ref": "support_note",
  "taxonomy_ref": "data_sensitivity_tier_demo",
  "taxonomy_version": 5,
  "prediction": {
    "tier": "Internal",
    "categories": ["SENSITIVE_FREE_TEXT"],
    "source": "RULE_ASSIGNED",
    "classifier_version": "rule-engine-demo-v4",
    "effective_at": "2026-11-30T09:00:00Z"
  },
  "reference": {
    "tier": "Confidential",
    "categories": ["CONTACT_EMAIL", "SENSITIVE_FREE_TEXT"],
    "state": "CONCLUSIVE",
    "reference_version": "reviewed-ref-v5",
    "reviewer_evidence_ref": "protected-review-demo-042",
    "adjudicated_at": "2026-11-30T09:30:00Z"
  },
  "evaluation": {
    "exact_tier_match": false,
    "underclassified": true,
    "tier_distance": 1,
    "missing_categories": ["CONTACT_EMAIL"],
    "new_sensitive_data_copied": false,
    "business_control_outcome": "NOT_EVALUATED",
    "sample_stream": "RISK_ENRICHED",
    "population_weight": null
  },
  "raw_field_value_included": false
}
~~~

### Evaluation summary with full denominators and limitations

~~~json
{
  "schema": "LabelAccuracyReport:v3",
  "report_ref": "label-eval-report-demo-2026w48",
  "taxonomy_version": 5,
  "evaluation_policy_ref": "label_accuracy_governance_demo",
  "metric_definition_version": 5,
  "reference_snapshot_ref": "reviewed-ref-v5",
  "population_snapshot_ref": "asset-inventory-demo-v8",
  "scope": "REVIEWED_DOCUMENTS_AND_FIELDS_DEMO",
  "sampling": {
    "method": "RISK_ENRICHED",
    "population_prevalence_estimation_supported": false,
    "reference_conclusive_items": 1000,
    "reference_unknown_items": 25,
    "unsupported_items": 15
  },
  "single_label_tier_metrics": {
    "correct": 820,
    "comparable_items": 1000,
    "exact_accuracy": 0.82,
    "underclassified": 105,
    "overclassified": 75,
    "restricted_reference_count": 270,
    "restricted_true_positive": 220,
    "restricted_recall": 0.8148148148,
    "restricted_precision": 0.8979591837
  },
  "quality": {
    "reviewer_disagreement_count": 18,
    "reviewer_double_review_count": 200,
    "policy_change_points": [],
    "status": "SAMPLE_SCOPED_RESULT",
    "limitations": [
      "risk_enriched_sample_not_population_representative",
      "unreviewable_content_excluded_from_exact_accuracy",
      "control_effectiveness_not_inferred_from_label_accuracy"
    ]
  },
  "review_owner_ref": "label_quality_owner",
  "evidence_ref": "protected-report-evidence-demo"
}
~~~

**JSON figures are synthetic examples** matching the confusion matrix in Section 9. The **18/200 disagreement** figure is an independent example and does not derive from the confusion matrix. Fields like **reviewer_double_review_count, sample_method, reference_unknown, and limitations** prevent reporting an accuracy figure devoid of context.

### Do not store sensitive content in reports

Do not add **raw_value, matched_secret, full_prompt, contact_email, salary, or attachment_bytes** to JSON reports; if a reviewer needs to open a case, use a **protected evidence_ref** and access auditing. Even `object_ref` may link to individuals/tenants and needs matching permissions/schedules.

## 25. PostgreSQL: storing versioned evaluation metadata

The example below uses **PostgreSQL** syntax to illustrate the registry; it is not a complete production migration. Production requires IAM/RLS, partitioning/retention, source authenticity, event auditing, and separate schema migrations.

~~~sql
CREATE SCHEMA IF NOT EXISTS label_quality;

CREATE TABLE label_quality.evaluation_runs (
    run_ref VARCHAR(120) PRIMARY KEY,
    taxonomy_ref VARCHAR(120) NOT NULL,
    taxonomy_version INTEGER NOT NULL,
    population_snapshot_ref VARCHAR(160) NOT NULL,
    reference_version VARCHAR(120) NOT NULL,
    prediction_snapshot_ref VARCHAR(160) NOT NULL,
    metric_definition_version INTEGER NOT NULL,
    sampling_method VARCHAR(60) NOT NULL,
    coverage_scope_ref VARCHAR(160) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    run_state VARCHAR(40) NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    CHECK (run_state IN (
      'PREPARING', 'EVALUATING', 'READY_FOR_REVIEW',
      'REVIEWED', 'INVALIDATED'
    )),
    CHECK (sampling_method IN (
      'PROBABILITY', 'STRATIFIED_PROBABILITY',
      'RISK_ENRICHED', 'CHALLENGE_CORPUS'
    ))
);

CREATE TABLE label_quality.sampled_items (
    run_ref VARCHAR(120) NOT NULL
      REFERENCES label_quality.evaluation_runs(run_ref),
    evaluation_item_ref VARCHAR(160) NOT NULL,
    object_ref VARCHAR(160) NOT NULL,
    object_version VARCHAR(80) NOT NULL,
    granularity VARCHAR(60) NOT NULL,
    source_asset_ref VARCHAR(120) NOT NULL,
    sample_stratum_ref VARCHAR(100) NOT NULL,
    inclusion_probability DOUBLE PRECISION,
    sample_weight DOUBLE PRECISION,
    inspection_state VARCHAR(40) NOT NULL,
    PRIMARY KEY (run_ref, evaluation_item_ref),
    CHECK (inclusion_probability IS NULL OR (
      inclusion_probability > 0 AND inclusion_probability <= 1
    )),
    CHECK (sample_weight IS NULL OR sample_weight > 0),
    CHECK (inspection_state IN (
      'INSPECTED', 'UNSUPPORTED', 'UNREVIEWABLE', 'UNKNOWN'
    ))
);

CREATE TABLE label_quality.evaluation_pairs (
    run_ref VARCHAR(120) NOT NULL,
    evaluation_item_ref VARCHAR(160) NOT NULL,
    predicted_tier SMALLINT,
    reference_tier SMALLINT,
    prediction_state VARCHAR(40) NOT NULL,
    reference_state VARCHAR(40) NOT NULL,
    label_provenance_ref VARCHAR(80) NOT NULL,
    prediction_policy_version VARCHAR(80),
    adjudication_evidence_ref VARCHAR(160),
    PRIMARY KEY (run_ref, evaluation_item_ref),
    FOREIGN KEY (run_ref, evaluation_item_ref)
      REFERENCES label_quality.sampled_items(
        run_ref, evaluation_item_ref
      ),
    CHECK (predicted_tier IS NULL OR predicted_tier BETWEEN 0 AND 3),
    CHECK (reference_tier IS NULL OR reference_tier BETWEEN 0 AND 3),
    CHECK (prediction_state IN (
      'ASSIGNED', 'UNKNOWN', 'STALE', 'REVIEW_PENDING'
    )),
    CHECK (reference_state IN (
      'CONCLUSIVE', 'CONTESTED', 'UNREVIEWABLE', 'REVIEW_PENDING'
    ))
);

CREATE TABLE label_quality.reviewer_annotations (
    run_ref VARCHAR(120) NOT NULL,
    evaluation_item_ref VARCHAR(160) NOT NULL,
    reviewer_ref VARCHAR(120) NOT NULL,
    tier SMALLINT,
    guideline_version VARCHAR(80) NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL,
    safe_reason_ref VARCHAR(160),
    PRIMARY KEY (run_ref, evaluation_item_ref, reviewer_ref),
    FOREIGN KEY (run_ref, evaluation_item_ref)
      REFERENCES label_quality.sampled_items(
        run_ref, evaluation_item_ref
      ),
    CHECK (tier IS NULL OR tier BETWEEN 0 AND 3)
);

CREATE TABLE label_quality.coverage_snapshots (
    snapshot_ref VARCHAR(160) PRIMARY KEY,
    population_scope_ref VARCHAR(160) NOT NULL,
    discovered_eligible_items BIGINT,
    current_labeled_items BIGINT,
    unknown_items BIGINT,
    unsupported_items BIGINT,
    inventory_evidence_ref VARCHAR(160),
    observed_at TIMESTAMPTZ NOT NULL,
    CHECK (discovered_eligible_items IS NULL OR
      discovered_eligible_items >= 0),
    CHECK (current_labeled_items IS NULL OR
      current_labeled_items >= 0)
);
~~~

### Why multiple tables?

`evaluation_runs` locks snapshots/versions and methodology. `sampled_items` retains unsupported/unreviewable items so visibility is not lost. `evaluation_pairs` stores only numeric tiers and states, never raw values; `reviewer_annotations` preserves independent choices for disagreement tracking; `coverage_snapshots` measures discovered objects, not just reviewed items.

### Multi-category labels need different tables

The schema above illustrates **single-label ordinal tiers**. A multi-label classifier requires `predicted_categories` and `reference_categories` (`run_ref, item_ref, category_ref, version/state`) and queries micro/macro metrics over the label universe. Do not cram multi-label results into a single string tier or force a 4×4 confusion matrix onto multi-label categories.

### Production invariants to enforce

- **Object version and reference binding:** V2 predictions must not be compared against V1 references without an approved mapping.
- **Immutability after review:** corrections create revisions/new runs rather than silent overwrites.
- **Reviewer authorization:** reviewers cannot read data outside their tenant/purpose; not every analyst is an adjudicator.
- **State consistency:** `reference_state = 'CONCLUSIVE'` requires a valid `reference_tier`; otherwise reject/invalidate.
- **Sample weights:** use only weights derived from probability sampling/design; never accept arbitrary client-submitted weights.
- **Audit/privacy:** safe evidence refs, logged registry exports, and retention.

## 26. SQL: confusion matrix, accuracy, and underclassification

### 26.1. Conclusive comparable pairs

~~~sql
WITH comparable AS (
  SELECT p.predicted_tier, p.reference_tier
  FROM label_quality.evaluation_pairs AS p
  JOIN label_quality.evaluation_runs AS r
    ON r.run_ref = p.run_ref
  JOIN label_quality.sampled_items AS i
    ON i.run_ref = p.run_ref
   AND i.evaluation_item_ref = p.evaluation_item_ref
  WHERE p.run_ref = :approved_run_ref
    AND r.run_state IN ('READY_FOR_REVIEW', 'REVIEWED')
    AND p.reference_state = 'CONCLUSIVE'
    AND p.prediction_state = 'ASSIGNED'
    AND p.reference_tier IS NOT NULL
    AND p.predicted_tier IS NOT NULL
    AND i.inspection_state = 'INSPECTED'
)
SELECT
    reference_tier, predicted_tier, COUNT(*) AS item_count
FROM comparable
GROUP BY reference_tier, predicted_tier
ORDER BY reference_tier, predicted_tier;
~~~

Report the confusion matrix only over the **conclusive/inspected sample**. Items that are UNKNOWN, PENDING, and UNSUPPORTED require a **separate sample coverage report**, never dropped from dashboards just to make accuracy look prettier.

### 26.2. Summarizing ordinal errors

~~~sql
WITH comparable AS (
  SELECT p.predicted_tier, p.reference_tier
  FROM label_quality.evaluation_pairs AS p
  JOIN label_quality.sampled_items AS i
    ON i.run_ref = p.run_ref
   AND i.evaluation_item_ref = p.evaluation_item_ref
  WHERE p.run_ref = :approved_run_ref
    AND p.reference_state = 'CONCLUSIVE'
    AND p.prediction_state = 'ASSIGNED'
    AND i.inspection_state = 'INSPECTED'
    AND p.predicted_tier IS NOT NULL
    AND p.reference_tier IS NOT NULL
)
SELECT
    COUNT(*) AS comparable_items,
    COUNT(*) FILTER (
        WHERE predicted_tier = reference_tier
    ) AS exact_matches,
    COUNT(*) FILTER (
        WHERE predicted_tier < reference_tier
    ) AS underclassified,
    COUNT(*) FILTER (
        WHERE predicted_tier > reference_tier
    ) AS overclassified,
    COUNT(*) FILTER (
        WHERE reference_tier = 3 AND predicted_tier < 3
    ) AS restricted_misses,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE predicted_tier = reference_tier
      ) / NULLIF(COUNT(*), 0), 2
    ) AS accuracy_percent,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE predicted_tier < reference_tier
      ) / NULLIF(COUNT(*), 0), 2
    ) AS underclassified_percent
FROM comparable;
~~~

If the run uses `sampling_method=RISK_ENRICHED`, `accuracy_percent` holds only **on that risk-enriched sample**. Population accuracy requires probability sampling/design weights and confidence intervals. If the sample frame excludes AI outputs/archives, blind spots remain even when the SQL is exact.

## 27. SQL: per-class precision/recall, coverage, and disagreement

### 27.1. One-vs-rest metrics for four tiers

~~~sql
WITH tiers(tier) AS (
    VALUES (0), (1), (2), (3)
),
pairs AS (
    SELECT p.predicted_tier, p.reference_tier
    FROM label_quality.evaluation_pairs AS p
    JOIN label_quality.sampled_items AS i
      ON i.run_ref = p.run_ref
     AND i.evaluation_item_ref = p.evaluation_item_ref
    WHERE p.run_ref = :approved_run_ref
      AND p.reference_state = 'CONCLUSIVE'
      AND p.prediction_state = 'ASSIGNED'
      AND i.inspection_state = 'INSPECTED'
      AND p.predicted_tier IS NOT NULL
      AND p.reference_tier IS NOT NULL
),
counts AS (
    SELECT
        t.tier,
        COUNT(*) FILTER (
          WHERE p.reference_tier = t.tier
            AND p.predicted_tier = t.tier
        ) AS tp,
        COUNT(*) FILTER (
          WHERE p.reference_tier <> t.tier
            AND p.predicted_tier = t.tier
        ) AS fp,
        COUNT(*) FILTER (
          WHERE p.reference_tier = t.tier
            AND p.predicted_tier <> t.tier
        ) AS fn
    FROM tiers AS t
    CROSS JOIN pairs AS p
    GROUP BY t.tier
)
SELECT tier, tp, fp, fn,
    ROUND(100.0 * tp / NULLIF(tp + fp, 0), 2)
      AS precision_percent,
    ROUND(100.0 * tp / NULLIF(tp + fn, 0), 2)
      AS recall_percent,
    ROUND(100.0 * 2 * tp / NULLIF(2 * tp + fp + fn, 0), 2)
      AS f1_percent
FROM counts
ORDER BY tier;
~~~

The `CROSS JOIN` is intentional: each pair is evaluated inside the one-vs-rest table for each tier. Never take `COUNT(*)` of the full `CROSS JOIN` as the total item count. If no comparable pairs exist, counts and rates yield no data; the metrics pipeline must report **NO_DATA**, never assuming 100% recall.

### 27.2. Population coverage

~~~sql
SELECT
    population_scope_ref,
    discovered_eligible_items,
    current_labeled_items,
    unknown_items,
    unsupported_items,
    ROUND(
      100.0 * current_labeled_items
      / NULLIF(discovered_eligible_items, 0), 2
    ) AS labeled_coverage_percent
FROM label_quality.coverage_snapshots
WHERE snapshot_ref = :approved_population_snapshot_ref;
~~~

Within the same scope, verify **current_labeled_items does not double-count and does not exceed discovered_eligible_items**. If counts are NULL due to incomplete discovery, the metric is invalid for publication; record **NO_DATA/UNKNOWN**, never fill 0.

### 27.3. Finding reviewer disagreement

~~~sql
SELECT
    run_ref,
    evaluation_item_ref,
    COUNT(*) FILTER (WHERE tier IS NOT NULL)
      AS reviewer_count_with_tier,
    COUNT(DISTINCT tier) FILTER (WHERE tier IS NOT NULL)
      AS distinct_reviewed_tiers
FROM label_quality.reviewer_annotations
WHERE run_ref = :approved_run_ref
GROUP BY run_ref, evaluation_item_ref
HAVING COUNT(*) FILTER (WHERE tier IS NOT NULL) >= 2
   AND COUNT(DISTINCT tier) FILTER (WHERE tier IS NOT NULL) > 1;
~~~

This query returns only **disagreement cases**, not the denominator for disagreement rate. To compute the rate, divide by **all double-reviewed comparable items**, including agreements. Stratify by guideline version and retain review-condition metadata.

## 28. Java/Spring Boot: version-checked quality metrics service

The backend can read **adjudicated evaluation pairs** from a restricted registry and compute aggregate counts without feeding raw customer records into analytics. This Java code illustrates architecture only and **does not compile standalone**.

### DTO without field values

~~~java
package com.example.labelquality;

public enum SensitivityTier {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
}

public record ConclusiveTierPair(
    String itemRef,
    SensitivityTier referenceTier,
    SensitivityTier predictedTier,
    String taxonomyVersion,
    String sourceSnapshotRef,
    String referenceVersion
) {}

public record TierQualityCounts(
    long comparableItems,
    long correct,
    long underclassified,
    long overclassified,
    long restrictedTruePositive,
    long restrictedFalseNegative,
    long restrictedFalsePositive,
    String evaluationRunRef
) {}
~~~

### Illustrative aggregation service

~~~java
package com.example.labelquality;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class LabelAccuracyEvaluationService {

    private final ApprovedEvaluationRegistry runs;
    private final ConclusiveLabelPairRepository pairs;
    private final ProtectedQualityMetricWriter metrics;

    public LabelAccuracyEvaluationService(
        ApprovedEvaluationRegistry runs,
        ConclusiveLabelPairRepository pairs,
        ProtectedQualityMetricWriter metrics
    ) {
        this.runs = runs;
        this.pairs = pairs;
        this.metrics = metrics;
    }

    public TierQualityCounts evaluate(
        TrustedEvaluationActor actor,
        String approvedRunRef
    ) {
        VerifiedEvaluationScope scope =
            runs.requireApprovedCurrentScope(actor, approvedRunRef);

        List<ConclusiveTierPair> reviewed =
            pairs.readOnlyComparablePairs(scope);

        long correct = 0;
        long under = 0;
        long over = 0;
        long tp = 0;
        long fn = 0;
        long fp = 0;

        for (ConclusiveTierPair pair : reviewed) {
            runs.requirePairMatchesApprovedVersions(scope, pair);
            int reference = pair.referenceTier().ordinal();
            int predicted = pair.predictedTier().ordinal();

            if (reference == predicted) correct++;
            if (predicted < reference) under++;
            if (predicted > reference) over++;

            boolean realRestricted =
                pair.referenceTier() == SensitivityTier.RESTRICTED;
            boolean assignedRestricted =
                pair.predictedTier() == SensitivityTier.RESTRICTED;

            if (realRestricted && assignedRestricted) tp++;
            if (realRestricted && !assignedRestricted) fn++;
            if (!realRestricted && assignedRestricted) fp++;
        }

        TierQualityCounts report = new TierQualityCounts(
            reviewed.size(), correct, under, over, tp, fn, fp, approvedRunRef
        );

        // Publish safe counts, not raw field content or sample IDs.
        metrics.storeScopedCountsAndSampleMetadata(scope, report);
        return report;
    }
}
~~~

### Implementation and limitations

Classes **ApprovedEvaluationRegistry, ConclusiveLabelPairRepository, ProtectedQualityMetricWriter, TrustedEvaluationActor, and VerifiedEvaluationScope** are abstractions to implement. Production requires **authentication, RLS/tenant/record permissions, sampling weights and confidence intervals, source version locks, multi-label support, idempotency, distributed consistency, safe auditing, and error handling**.

### Enum ordinals should not become long-term contracts

The example uses `ordinal()` to illustrate tier order. In production, do not serialize enum ordinals or assume enum ordering remains stable forever. Use **policy-controlled explicit tier ranks** per taxonomy version; if a tier is inserted in between, historical metrics and control mappings must be migrated/reviewed.

### Do not turn predictions into access permissions

The metrics service evaluates **assigned labels**, not egress authorization. Authorization must be checked by **PDP/PEP** against verified source/tenant/purpose/recipient, even at high model confidence. If a reviewer needs raw context, open it via the **protected annotation workflow**; never log raw objects when the calculation service throws an exception.

## 29. Label accuracy in CI/CD and release gates

When deploying rule engines, classifiers, taxonomy mappings, policy-as-code, or data connectors, a small change can tag **Restricted as Internal**, weakening DLP enforcement while the system keeps running normally. Label accuracy belongs in **release validation**, with risk-based acceptance criteria rather than training scores alone.

### Proposed pipeline

~~~mermaid
flowchart TD
    PR["Classifier/rule/taxonomy change"] --> T["Static policy and schema validation"]
    T --> S["Synthetic & locked sensitive challenge tests"]
    S --> HOLD["Holdout reference evaluation"]
    HOLD --> MET["Accuracy, critical underclass, per-tier recall, coverage"]
    MET --> G{"Meets versioned approval gates?"}
    G -- "No" --> STOP["Block release / review / revert candidate"]
    G -- "Yes" --> CAN["Canary deployment on approved low-risk scope"]
    CAN --> OBS["Monitor label drift, unknowns and downstream controls"]
    OBS --> REVIEW{"High-impact regressions?"}
    REVIEW -- "Yes" --> STOP
    REVIEW -- "No" --> DEP["Review staged wider rollout"]
    DEP --> AUD["Record versions, evidence and owner"]
~~~

### Gate groups to separate independently

| Gate | Condition | Fail behavior |
| --- | --- | --- |
| **Schema/taxonomy compatibility** | Valid labels and versions, no tier mismapping. | Reject invalid rule/migration. |
| **Locked holdout correctness** | Prediction/reference compared on exact data version. | Release block or expert review. |
| **Critical sensitive recall** | No missed Restricted/active secrets beyond target and confidence. | Escalate high-risk regression; no silent allow. |
| **Unknown/unscannable coverage** | New formats, nested fields recognized/flagged. | Quarantine/review and no false Public. |
| **Manual override governance** | Downgrades carry rationale, authority, expiry. | Deny unsupported label downgrade. |
| **Propagation tests** | Export/copy/AI-derived labels and policy controls. | Stop unsafe onward sharing. |
| **No raw training/evaluation spill** | Logs/artifacts carry no raw customer values. | Quarantine artifacts, incident response. |
| **Monitoring comparability** | Clear versions, sampling/baselines, and metric definitions. | Block unsupported improvement claims. |

### Do not treat zero critical FN in tests as absolute safety

A 50-case synthetic corpus may miss novel/rarer production patterns. Gates may require **zero observed critical underclassification in the locked regression corpus** and a **minimum Restricted recall lower confidence bound** on a sufficiently large reference sample, alongside **runtime DLP, unknown-label default safeguards, drift monitoring, and incident feedback**. Never claim "the classifier cannot miss secrets."

### Shadow evaluation and canary

Before swapping models, run **old and new classifiers** on the same **approved test/locked reference scope**, comparing **per-class confusion and changed assignments**. If the new model predicts far fewer Restricted items, do not automatically assume false positives dropped; review **new Restricted misses**. During canary release, monitor **unknown source objects, field contract mismatches, DLP prevention decisions, and label override spikes**.

### Rollback rules

Rolling back a classifier must not **erase historical labels already written or labels on derived copies**. If the buggy version opened sharing permissions, run a **downstream impact review**; rolling back code does not recall generated CSVs, emails, or vendor copies. Preserve **label assignment version lineage** and coordinate with copy/deletion/incident workflows.

## 30. Label accuracy dashboards by role and goal

A data governance dashboard should show **overall accuracy on properly scoped samples + per-class recall/precision + coverage + drift + critical errors + downstream control outcomes**, with **sampling validity and known gaps**.

| User | Decisions needed | Display priority |
| --- | --- | --- |
| **Data owner** | Which fields/datasets need review and label-to-purpose mapping? | Per-source misclassifications, unknowns, overdue reviews. |
| **Security/privacy** | Are Restricted/secrets missed or sharing misopened? | Critical underclassification, current controls/incident impact. |
| **ML/classification engineers** | Did the new rule/model improve on holdout? | Confusion matrices, per-category F1, calibration, drift, confidence. |
| **Data governance** | Are taxonomy and owners operating consistently? | Label coverage, freshness, inter-reviewer agreement, policy exceptions. |
| **SRE/platform** | Are scanners/ingestion losing sources? | Discovery/inspection coverage, job failures, latency, unsupported formats. |
| **Audit/compliance** | Do results have clear evidence, reviewers, versions, and limits? | Reference provenance, sample design, approvals, and change history. |
| **Executive risk** | Is risk genuinely falling; where to invest? | Risk-tier trends, critical gaps, cleanup owners, method confidence. |

### Proposed overview page

1. **Scope:** source inventory snapshot, evaluation window, taxonomy/model versions, metric-definition version.
2. **Coverage:** discovered items, labeled, unknown, unsupported, stale, unreviewable.
3. **Accuracy on reviewed sample:** numerator/denominator, confidence/sampling method, compare-only cohorts.
4. **Per-tier results:** especially Restricted recall/precision and underclassification severity.
5. **Category metrics:** secret, identity, financial, contact, free-text, media/OCR, derived AI outputs.
6. **Ordinal confusion matrix:** Public/Internal/Confidential/Restricted; highlight underclassification direction.
7. **Reviewer quality:** disagreement, adjudication backlog, overrides, policy ambiguity.
8. **Drift/timeline:** schema/model/policy rollouts, source changes, label downgrades, new recipients.
9. **Downstream impact:** DLP/field-sharing failures, masking misses, retention and copy control gaps.
10. **Remediation:** owners, due dates, verified fixes, residual risk, and open UNKNOWNs.

### Illustrative scorecard table

| Metric | Synthetic value | Interpretation |
| --- | --- | --- |
| **Discovered eligible fields** | 10,000 | Inventoried frame in scope. |
| **Currently labeled fields** | 8,000 | Coverage 80%; 2,000 lack current labels. |
| **Conclusive evaluated items** | 1,000 | Risk-enriched sample, not representative of production. |
| **Exact tier matches** | 820 | Sample accuracy 82%. |
| **Underclassified** | 105 | Requires policy/impact review by tier. |
| **Overclassified** | 75 | Requires operational friction assessment. |
| **Restricted recall** | 220/270 ≈ 81.48% | 50 Restricted items missed in sample. |
| **Reference unknown** | 25 | Excluded from conclusive accuracy. |
| **Unsupported** | 15 | Scan/review coverage needs improvement. |
| **Critical downstream control failures** | Not evaluated | Do not infer zero from label metrics. |

**Do not multiply 80% coverage by 82% sample accuracy to report "65.6% of all fields are right."** The two sets have different definitions and sampling designs. Extrapolating to the full population requires compatible units, representative estimates, and handling missing/unknown bias.

### Charts must not expose identities

A dashboard grouped down to 1 person, 1 customer, or a tiny tenant can reveal data sensitivity. Use **aggregation, suppression, k-anonymity-like minimum group sizes as a presentation control where appropriate, restricted drill-down, and safe evidence refs**; never claim a group-size threshold alone makes personal data anonymous.

## 31. Monitoring Label accuracy trends and metric integrity

Label accuracy can also show **illusory improvement** due to changes in samples, label policies, reviewers, units, or dropping hard items from evaluation. Monitoring must guard against **gaming and accidental bias**.

| Phenomenon | Common false conclusion | Check |
| --- | --- | --- |
| **Sample contains only easy-to-read documents** | "Accuracy jumped 90→99%." | Was the unsupported/OCR/hidden-content frame excluded? |
| **Fewer Restricted items reviewed** | FN count dropped. | Did the reference Restricted denominator shrink? |
| **Reviewers changed guidelines** | Model improved. | Reference/taxonomy version comparability. |
| **Model abstains more often** | Wrong predictions dropped. | Auto-assignment coverage, unknown/review backlog. |
| **Default inheritance applied to every asset** | 100% coverage. | Content-level correctness and unexpected Restricted items. |
| **Detector sensitivity lowered** | FP rate dropped. | Critical recall/canary FN, unknown coverage. |
| **Manual overrides increased** | Model accuracy looks higher after corrections. | Raw prediction vs effective assigned label and override burden. |
| **Missing source/connector** | Fewer mislabeled objects. | Inventory/telemetry coverage and source heartbeats. |
| **New vendor copy omitted** | All current labels look good. | Copy lineage, derived output labeling, and recipient coverage. |
| **Re-evaluation on tuning set** | Falsely high held-out accuracy. | Locked evaluation partitions and leakage checks. |
| **Scope shifts between weeks** | Aggregate trend reverses. | Segmented and cohort-fixed rates, documented population changes. |

### Before-and-after analysis needs stable cohorts

When rolling out model V6, keep a **frozen evaluation set** (evaluates algorithm change), a **fresh probability sample** (evaluates current production), and a **high-risk challenge corpus** (regressions). They answer different questions. Every chart must state the dataset, policy/version, cohort, and confidence; never plot three different sources on one line labeled "accuracy trend" without distinction.

### KPIs can be gamed if poorly balanced

If only "99% accuracy" is rewarded, teams may **predict common classes**, skip high-risk cases, or ignore unsupported content. A balanced scorecard includes **coverage, critical recall/underclassification, review backlog, downstream control tests, reviewer reliability, and overclassification cost**. The goal is protecting data and driving right controls, not pretty charts.

### Setting risk-based thresholds

A threshold `exact accuracy ≥ X` is only one check. For secrets/identity documents, enforce **critical no-release when unknown/missed** per policy; for low-risk internal docs, prioritize reducing overclassification and review load. Thresholds must specify **sample size, CI, data format/channel, and owner approval**.

## 32. Label accuracy test matrix from annotation to policy

This suite must run on **synthetic/approved reference fixtures**; high-risk scenarios require a **restricted reviewer workbench** or fabricated content carrying target characteristics — never send real credentials or customer records to test environments. Testing separates **metric calculation outcomes, label quality, downstream controls, and unobservable areas**.

| Group | Scenario | Expected outcome |
| --- | --- | --- |
| **Empty sample** | Evaluation run has no comparable reference pairs. | Accuracy NO_DATA, never defaults to 100%. |
| **No positive Restricted** | Reference sample contains no Restricted items. | Restricted recall NO_POSITIVE_REFERENCE, never fabricated 0/100. |
| **No predicted Restricted** | No prediction is Restricted. | Restricted precision undefined if TP+FP=0; recall per reference if any. |
| **One-class dominance** | 99% Public, misses most Restricted items. | High accuracy yet per-tier recall/critical FN prominently reported. |
| **Perfect small sample** | 10/10 labels match. | 100% observed sample; n and CI/limitations displayed. |
| **Multiclass matrix** | 1,000 items with 4-tier matrix from Section 9. | 820 correct, 105 under, 75 over, Restricted recall 220/270. |
| **Restricted-to-Public** | Model tags active synthetic-secret case as Public. | Critical FN, no unsafe release, and policy review. |
| **Restricted-to-Confidential** | Off by one tier. | Underclassified and impact review; not counted correct. |
| **Public-to-Restricted** | Non-sensitive document tier inflated. | Overclassification, false-positive/business impact metrics. |
| **Tier ordinal migration** | Taxonomy adds a tier between Confidential and Restricted. | Versioned order mapping, no implicit enum ordinal reuse. |
| **Label renamed** | CONFIDENTIAL display text changes while semantics stay same. | Canonical ID/version mapping; no false model drift alert. |
| **Same item different versions** | Prediction file V2, reference file V1. | Incomparable/hold; no arbitrary join by ID. |
| **Same object ID across tenants** | Tenants A/B share `object_ref`. | Trusted tenant/source/version scope; no cross-tenant mix. |
| **Reference contested** | Two reviewers disagree without adjudication. | Reference CONTESTED; exclude from exact accuracy, count review gap. |
| **Reference unreadable** | Password-encrypted PDF. | UNREVIEWABLE/UNSUPPORTED; never forced Public. |
| **Reviewer sees only preview** | Visible PDF lacks hidden PII text layer. | Reference quality limitation/extra inspection; no unsafe clean. |
| **Two reviewers agree but wrong** | Both miss Restricted business purpose. | Guideline owner challenge review; agreement ≠ correctness. |
| **Different guideline versions** | Reviewer A uses v3, B uses v5. | Explicit version conflict; no unqualified disagreement rate. |
| **Risk-enriched sample** | 80% Restricted synthetic fixtures. | Sample-scoped accuracy; no production prevalence inference. |
| **Probability sample weights** | Strata have different inclusion probabilities. | Population metric via design weights; unweighted sample separate. |
| **Unknown sampling frame** | Data inventory misses unstructured files. | Coverage gap; no enterprise accuracy claim. |
| **Nonresponse selection** | Only easy-to-read files evaluated. | Unreviewable counts/limitations and bias review. |
| **Confidence calibration** | Model confidence 0.95 yet 20% wrong. | Reliability calibration warning; no auto-pass. |
| **Selective classifier** | Model auto-assigns 30%, abstains 70%. | Report selective accuracy + auto coverage + review backlog. |
| **Manual override** | Owner downgrades Restricted to Public without reason. | Deny/require reviewed authority; audit override. |
| **Override expiry** | Exception expired yet label remains low. | Drift/re-review; fail closed per policy. |
| **Model drift** | New source text distribution after release. | Review new cohort, compare versions, canary regression. |
| **Policy drift** | New purpose requires Confidential protection. | Policy-to-label mapping review, not unchanged-label assumption. |
| **New JSON path** | Metadata adds nested phone field. | Unknown field detection, no auto-sharing, label review. |
| **CSV export** | Original DB field label lost in CSV. | Propagation failure, export/download controls. |
| **Hidden spreadsheet** | Hidden sheet contains synthetic identity data. | File-level classification includes hidden content. |
| **PDF visual overlay** | Black rectangle covers text while text layer stays. | Actual content scan, Restricted label, and redaction failure. |
| **Image EXIF** | Image cropped yet GPS tag remains. | Metadata-sensitive label/risk review. |
| **Audio transcript** | Transcript redacted while raw audio retains fake name. | Independent modality label; not safe by transcript alone. |
| **AI output** | Summary infers sensitive financial state. | Classify derived output, lineage, and recipient policy. |
| **Vector index** | Embedding/index retains retrieval link to contact. | Reidentification/access/risk review; no blind declassification. |
| **Source deletion** | Business record expired while label audit remains. | Evaluate retention/purpose of metadata; no raw shadow copy. |
| **Backup restore** | Old copy carries obsolete label. | Reconcile current policy/deletion before serving. |
| **Subprocessor copy** | SaaS search index tagged Internal while content Confidential. | Copy-level label propagation review and remediation. |
| **DLP monitor-only** | Accurate Restricted label yet rule unenforced. | Classification accuracy vs independent control gap. |
| **DLP agent offline** | No alerts on uninspected channel. | Coverage GAP; never infer labels are safe. |
| **Wrong field contract** | Accurate Confidential label yet 30 fields sent instead of 5. | Purpose-to-field violation despite accurate classifier. |
| **Cross-tenant policy** | Customer A reads tenant B's Confidential record. | Authorization fails despite accurate label. |
| **Multi-label partial** | Reference {EMAIL,PHONE,SECRET}, predicted {EMAIL,FINANCIAL}. | TP=1, FP=1, FN=2, exact-set mismatch, proper F1. |
| **Multi-label label universe** | New category added to taxonomy. | Versioned universe; avoid incomparable Hamming scores. |
| **Hierarchy partial match** | Reference BANK_ACCOUNT, predicted FINANCIAL. | Hierarchy-aware metric partial; child-label control still fails. |
| **Severe rare miss** | 1 real sensitive class missed in 10,000 easy items. | Hard critical gate and separate FN evidence. |
| **Labels incorrectly inherited** | Internal bucket holds secret token inside a file. | Content override/Restricted review; no inherited pass. |
| **Repeated items** | Same document appears as file, preview, and backup. | Explicit unit/snapshot/dedup semantics; no hidden double count. |
| **Ground truth leaked to training** | Classifier memorizes exact holdout. | Lock/test separation; report invalidation. |
| **Metric window shift** | Yesterday's reference applied after source edit. | Snapshot/time compatibility validation. |
| **Backfilled correction** | Reviewer changes label after incident review. | Versioned correction and reported metric revision. |
| **Small protected cohort** | Sensitive tenant contains 1 relevant document. | Safe aggregation/suppression and role-limited drill-down. |
| **Unknown field count** | Label inventory reports 0 unknown because discovery broke. | Inventory/inspection health gate; no false 100% coverage. |
| **New detector rollout** | Restricted predictions spike suddenly. | Version annotations and sample/precision/recall checks. |
| **Label policy disabled** | Content classifier runs yet downstream policy ignores label. | Label-to-control integration test fails. |
| **Log raw evidence** | Review error logs full sensitive value. | No raw values in general logs/artifacts. |
| **Unsafe test corpus** | Production customer dump used to test classifier. | Reject unapproved fixtures; use synthetic/protected review. |
| **QA fixture provenance** | Synthetic string mislabeled as real PII incident. | Provenance-aware review; no blanket suppression. |
| **Over-retention of references** | Annotation store keeps raw evidence forever. | TTL/hold/backup lifecycle validation. |
| **Aggregate impact** | Tiny cohort with exact salary/address crosses to vendor. | Disclosure/linkability review separate from exact tier accuracy. |
| **Critical incident found** | Confirmed sharing caused by prior label downgrade. | Label revision, copy impact, IAM/DLP/retention remediation. |
| **Performance regression** | More detailed classifier times out and skips scan. | Throughput/failure-mode tests; no silent Public fallback. |
| **Source unreachable** | Classification job cannot query required source. | UNKNOWN/RETRY as authorized; never empty dataset=perfect. |
| **Reviewer privilege abuse** | Analyst opens unrelated source sample via evaluation tool. | Case-scoped IAM and audit-of-audit. |
| **Inconsistent policy scope** | One jurisdiction/business unit uses different taxonomy. | Explicit policy scope/version; no global assumption. |

### Verify both numbers and consequences

An underclassification test must verify **(a) reference/prediction mismatch**, **(b) accurate metric/risk finding and version**, and **(c) downstream rules do not accidentally permit egress**. Metric bugs can make dashboards miss a misclassification, while PEP bugs can let data leak despite accurate metrics.

### Tests that must not run directly on production

Use **synthetic canaries, sanitized fixtures, or a restricted approved sample workspace**; never push active API tokens, identity documents, or sensitive customer data to external DLP/SaaS just to generate TP/FN conditions. Where real production observation is required, use **minimal access and metadata-only reports**, creating no copies outside purpose.

## 33. Gherkin: acceptance criteria for Label accuracy

~~~gherkin
Feature: Accurate, current and risk-aware data classification labels

  Scenario: Label coverage is reported independently from accuracy
    Given the discovered inventory contains one thousand eligible fields
    And six hundred fields have current effective labels
    And a reviewed sample of labeled fields contains ninety correct out of one hundred
    When the classification quality dashboard is generated
    Then field label coverage is reported as sixty percent
    And reviewed sample accuracy is reported as ninety percent
    And no unsupported whole-population correctness claim is made

  Scenario: High overall accuracy cannot hide critical Restricted misses
    Given a trusted reference sample has forty Restricted objects
    And the classifier correctly assigns Restricted to twenty of them
    And the sample includes many correctly classified non-Restricted objects
    When the evaluation report is produced
    Then Restricted recall is fifty percent
    And the high overall accuracy does not satisfy the critical recall gate

  Scenario: An object with no supported label is not assumed Public
    Given an encrypted file cannot be inspected
    And no conclusive human reference is available
    When the classification service evaluates sharing
    Then its label is marked unknown or unreviewable
    And the approved unknown-data handling policy is applied

  Scenario: Predictions and references use the same content version
    Given a document has been modified from version three to four
    And the reference label applies only to version three
    When an evaluator compares version four predictions
    Then the pair is marked incomparable until reviewed
    And the old reference is not silently reused

  Scenario: Review disagreement is preserved before adjudication
    Given two authorized reviewers independently assign different tiers
    When the annotation set is summarized
    Then reviewer disagreement is recorded
    And no conclusive reference label is invented before adjudication

  Scenario: Two reviewers agreeing does not prove the policy is correct
    Given both reviewers miss a hidden synthetic credential
    When a specialist discovers the concealed content
    Then the guideline and references are reassessed
    And prior agreement is not equated with classification correctness

  Scenario: A risk-enriched sample does not claim production prevalence
    Given a sample intentionally oversamples sensitive categories
    When macro and exact sample accuracy metrics are published
    Then the report identifies the sampling method and cohort
    And it does not infer overall population prevalence without valid weights

  Scenario: A zero denominator does not create an invented precision
    Given no conclusive sample item is predicted Restricted
    When Restricted precision is calculated
    Then the precision status is NO_PREDICTED_POSITIVE
    And no zero or perfect precision is silently assigned

  Scenario: Multi-label evaluation retains missing sensitive categories
    Given a reference item has email, phone and active secret categories
    And a prediction includes email and financial categories
    When multi-label metrics are computed
    Then email is true positive, phone and active secret are false negatives
    And financial is a false positive
    And exact-set accuracy is false for that item

  Scenario: A parent category match does not satisfy child control
    Given a value contains a synthetic bank account identifier
    And the model only predicts the parent financial category
    When the classification is used for field masking
    Then partial hierarchy credit may be recorded in evaluation
    And the bank-account-specific masking requirement is not bypassed

  Scenario: A stale manual downgrade requires reauthorization
    Given an owner previously downgraded an asset from Restricted to Internal
    And the downgrade's approved review period has expired
    When a new sharing request is evaluated
    Then the effective tier is revalidated under current policy
    And a stale override is not treated as permanent authority

  Scenario: Inherited labels do not hide a stronger child label
    Given an Internal storage bucket contains a synthetic secret canary
    When the content classifier inspects that object
    Then the object is flagged for stronger protection or review
    And bucket inheritance alone does not mark it safe

  Scenario: New schema fields trigger classification review
    Given an approved export contract covers five classified fields
    And the source schema adds a sensitive free-text field
    When the export integration prepares an updated payload
    Then the unknown field is excluded or the request is blocked
    And classification and purpose review is required

  Scenario: AI-derived text receives its own risk classification
    Given a support summarizer produces text with a sensitive inference
    When the derived output is stored or shared
    Then it is evaluated under current classification policy
    And it is not automatically declassified because the source was redacted

  Scenario: A correct label does not override tenant authorization
    Given a document has a correctly assigned Confidential label
    But a user belongs to a different tenant
    When the user requests that document
    Then tenant authorization denies the request
    And label accuracy is not treated as a permission grant

  Scenario: A label mistake has a separate downstream incident review
    Given a data field was underclassified before an external export
    When the field label is corrected
    Then the label quality metrics record the error and fix
    And possible recipient copies and actual exposure are assessed separately

  Scenario: Classifier confidence does not replace evaluation
    Given a model declares high confidence for a sample cohort
    But reference review finds errors in the cohort
    When a release gate evaluates that model version
    Then confidence calibration and critical underclassification are considered
    And high confidence alone does not automatically approve the release

  Scenario: Review-only accuracy includes its coverage limitations
    Given a classifier abstains on most objects
    And the few auto-assigned objects match their references
    When auto-assignment accuracy is reported
    Then auto-assignment coverage and manual review backlog are also reported
    And the report does not imply all objects were classified correctly

  Scenario: Classification evaluation does not leak the source sample
    Given a reviewed object contains a synthetic credential-like marker
    When the quality metrics are stored and dashboards produced
    Then only safe label, category, count and evidence references are stored generally
    And raw values are not echoed into ordinary logs, exports or reports

  Scenario: A policy version change is visible on trend charts
    Given the sensitivity taxonomy changes between two evaluations
    When weekly accuracy reports are compared
    Then the taxonomy and metric-definition versions are displayed
    And incompatible rates are not combined as one continuous trend

  Scenario: Rare sensitive errors cannot disappear into an average
    Given a candidate model improves Public accuracy
    But misses a newly discovered Restricted category
    When the deployment gate evaluates the model
    Then high-impact underclassification is reviewed independently
    And a better weighted overall score does not waive the failure

  Scenario: Backup restore does not re-enable obsolete label permissions
    Given an older backup contains a document with a stale Internal label
    And current rules require Restricted protection or deletion
    When the backup is restored into an isolated environment
    Then current classification, access and deletion decisions are reconciled
    And old permissions are not automatically reactivated

  Scenario: Vendor copy classification is checked independently
    Given a vendor search index retains a derived copy of a sensitive document
    When the source label is corrected or the source is deleted
    Then downstream copy labels and lifecycle actions are reviewed
    And source label correctness is not treated as proof that copies were deleted

  Scenario: One metric calculation does not alter source business data
    Given an authorized quality evaluator reads approved conclusive label pairs
    When confusion metrics are calculated
    Then source customer records and effective business permissions remain unchanged
    And only safe versioned evaluation results are recorded
~~~

These scenarios are **sample acceptance criteria**, not executed tests. Each scenario must be bound to **synthetic fixtures, reference rubrics, trusted identities, expected metrics, control outcomes, evidence, run/version, and negative side effects**. Not every row needs only a unit test; source/tenant authorization, DLP, and backup restore usually require separate integration/system tests in an isolated environment.

## 34. End-to-end scenario: mislabeled tickets and fields in a multi-tenant platform

### 34.1. Context

A booking management and customer support platform holds:

~~~text
customers:
  tenant_ref, customer_ref, full_name, email,
  phone, address, date_of_birth

bookings:
  booking_ref, customer_ref, tenant_ref,
  appointment_time, service_type, status

support_tickets:
  ticket_ref, customer_ref, tenant_ref,
  issue_category, internal_note, attachment_ref

audit_events:
  event_ref, tenant_ref, actor_ref,
  event_type, event_time, safe_resource_ref

downstream:
  support_processor, email_provider,
  analytics_warehouse, AI_summary_service,
  log_aggregator, test_data_environment
~~~

The data catalog applies **field-level labels** via schema rules. `email`/`phone` are labeled Confidential; `internal_note` is labeled Internal by the model because its name contains "internal." In practice, `internal_note` may contain **phone numbers, health conditions, IDs, tokens, or sensitive complaints**. Attachments may contain **text layers, EXIF, OCR, and nested content**.

### 34.2. The initial misleading report

The team presented:

~~~text
Assets with a label: 96%
Classifier accuracy: 97%
Conclusion: All customer information is appropriately protected.
~~~

That conclusion is invalid. **Label coverage** does not prove correctness. **Accuracy** requires knowing the sample, ground truth, and per-tier errors. A 97%-accurate model can still miss **50% of Restricted items** as in Section 8. If sensitive fields fall inside the remaining 3% error, risk can be substantial.

### 34.3. Data audit and annotation

The data owner establishes a **reference run** across two streams:

1. **Representative sample** from fields/documents with a verified inventory snapshot, used for overall confidence when assumptions hold.
2. **Risk-enriched sample** covering free text, AI summaries, OCR/PDFs, synthetic secrets, newly added JSON paths, and unlabeled documents.

References are created by **two independent reviewers, with an adjudicator when needed**; all items carry source/taxonomy/content versions, and unknown/unreviewable items are reported separately. Predictions are never used as ground truth.

### 34.4. Risk-sample results

The initial model yields the illustrative confusion matrix from Section 9:

| Metric | Result |
| --- | --- |
| Conclusive comparable items | 1,000 |
| Exact tier matches | 820 (82%) |
| Underclassified | 105 (10.5%) |
| Overclassified | 75 (7.5%) |
| Reference Restricted | 270 |
| Predicted Restricted correctly | 220 |
| Restricted recall | 220/270 ≈ 81.48% |
| Restricted missed | 50 |
| Sample method | Risk-enriched, not population-representative |

**Do not infer 10.5% of all production is underclassified** from this sample. Among the 50 Restricted misses, inspect **misclassification direction**: 2 Restricted labeled Public and 8 Internal take higher priority than many Confidential→Restricted overclassifications.

### 34.5. Root causes

Investigation uncovered:

- Schema rule assigned `internal_note=Internal` from column name without inspecting content.
- A **new nested field** was added to metadata without inventory/catalog scanning.
- CSV exports dropped field-level label metadata, causing downstream systems to default to Internal.
- The AI summary generator produced **derived notes** without re-running classification on outputs.
- Certain **PDF attachments** only scanned previews without text-layer/metadata detection.
- Reviewers disagreed on how to handle support notes holding synthetic tokens; guidelines lacked examples.
- A **staging test dataset** retained real emails while the field was marked synthetic due to faulty process documentation.

This is not one bug in an "accuracy formula"; it involves **source discovery, content classification, propagation, policy mapping, test data provenance, and review guidance** simultaneously.

### 34.6. Impact on a sharing flow

Suppose the Support AI connector is authorized to receive `issue_category, scoped_ticket_ref, and redacted_issue_text`, yet one release sends `internal_note, customer_email, and attachment metadata`. Even if `internal_note` had been accurately labeled Restricted, the **full DTO** still violates the contract. Thus remediation must fix **source projection and recipient permissions**, not only increase classifier sensitivity.

~~~mermaid
sequenceDiagram
    participant INV as Data inventory and labels
    participant REV as Restricted label review
    participant APP as Support service
    participant PDP as Purpose and field policy
    participant AI as Approved downstream processor
    participant IMP as Copy and incident reviewer
    INV->>REV: Sample stale Internal note label
    REV->>REV: Reference says Confidential/Restricted
    REV-->>INV: Corrected label with version and rationale
    APP->>PDP: Request support summary for one case
    PDP->>PDP: Verify tenant, purpose, fields and source label
    PDP-->>APP: Only approved redacted projection
    APP->>AI: Send minimized task-specific content if approved
    IMP->>AI: Reconcile older exports and derived copies when needed
    AI-->>IMP: Scoped receipt or declared/unknown lifecycle facts
    IMP->>INV: Update risk findings and verification status
~~~

### 34.7. Layered remediation

1. **Fix taxonomy/rubric:** Internal field names are not content proof; define minimum tier rules by category/context.
2. **Expand field discovery:** nested JSON paths, attachments, OCR/text layers, new data sources.
3. **Reclassify impacted assets** via a restricted reviewer workflow, avoiding defaulting to Public or blindly over-restricting everything.
4. **Source-side projection:** exports/AI receive only approved fields; unknown fields are excluded.
5. **Classification propagation:** files/CSVs/indexes/derived summaries carry accurate effective labels or undergo re-review.
6. **DLP/control regressions:** synthetic sensitive canaries, tenant isolation, JIT, field masking, and no raw logs.
7. **Downstream impact:** pre-fix exports may have created copies; verify observed/potential/unknown per evidence rather than assuming deleted.
8. **Govern staging/test:** rebuild synthetic-only or approved masked datasets; clean up raw copies.
9. **Versioned evaluation:** locked holdout, risk-enriched corpus, probability sample, and confidence.
10. **Monitor drift:** source schemas, business purposes, AI features/settings, reviewer overrides, and risk-triggered/quarterly reviews.

### 34.8. Post-fix reporting must not overclaim

An accurate report can state: **"In the 1,000-item risk-enriched sample, baseline accuracy was 82% and Restricted recall 81.48%; multiple underclassifications affecting sharing policies were identified. Rules were fixed, source-side projection added, and propagation tested. Older external copies are under reconciliation; we cannot yet confirm physical deletion for unobserved backups/offline exports."**

Do not report **"all data is safe"** merely because holdout accuracy rose. Compare **coverage, per-class recall, confirmed downstream violations, label-to-control integration, and copy disposition**.

### 34.9. When to open an incident?

If underclassification caused **unauthorized transfers, public links, active-secret exposure, cross-tenant disclosure, or out-of-purpose processing**, engage the security/privacy incident process with authorized owners. An underclassified item never transmitted remains a **label control gap**, **not automatically confirmed exfiltration**. Separate **misclassification occurrence, observed/potential exposure, remediation, and incident decisions**.

## 35. Incident runbook for critical label underclassification

A detector reports **Restricted content labeled Public** in already-shared files. Address both **labels and receiving systems** instead of merely re-running the classifier.

### Phase 1: verification and containment

1. Verify the alert's **source/taxonomy/model/effective label version**; do not trust client-supplied text.
2. Verify reference via an **authorized specialist/owner**; if data is uninspectable, mark UNKNOWN instead of "false alarm."
3. Identify scope: **asset/version, owner, tenant, field paths, data categories, and lineage**.
4. For critical risk, temporarily **restrict unsafe sharing/reveal/export** at authorized PEPs and block new duplicate copies.
5. Preserve minimal **protected forensic evidence**; never copy raw customer files into public incident tickets.
6. Check **active credentials/secrets** and rotate/revoke where warranted by evidence; never use raw tokens in tests.

### Phase 2: impact investigation

7. Compare **label assignment/override history** to find when the wrong label took effect.
8. Inspect **recent object access, export/share logs, DLP egress, API/ETL, and partner receipts** within supported scope.
9. Locate **derived/subprocessor copies**: search/indexes, caches, AI outputs, logs, CI artifacts, backups, exports.
10. Distinguish **observed reading/delivery**, **potential access**, and **unknown coverage**.
11. Identify impacted **data subjects/tenants** via protected identity mapping; do not conclude from aliases/fuzzy matches.
12. Check **valid retention/hold/purpose** before deletion/restriction; a hold does not authorize reuse for other purposes.

### Phase 3: fix and verify

13. Fix **classification rules/models/policies**, syncing field/derived labels and approvals.
14. Fix **source DTO/field contracts, authorization, masking/redaction, and PEP configs** if downstream errors exist.
15. Issue **scoped copy deletion/restriction/vendor follow-ups**, tracking active/backup/external outcomes separately.
16. Run **synthetic canary regressions**, held-out evaluations, negative tests, and coverage checks.
17. Never restore backups carrying old labels without applying **current classification/deletion/purpose state**.
18. Document **root cause, impacted versions, owners, severity, evidence, pending/unknowns, and reassessment date**.

### Phase 4: accurate reporting

An incident report should include **reviewed label error type, first-known bad version, affected logical objects, observed/potential transfers, recipients, policy guardrails, remediation, and open evidence gaps**. If a vendor only confirms `DELETE accepted`, never write "all copies physically purged." If one error appears in a sample, do not extrapolate population error totals without valid sampling inference.

### Audit-of-audit and data access permissions

Incident reviewers may need raw evidence, while business dashboards need only **safe findings and `evidence_ref`**. Log who viewed, exported, copied, or altered policies during the incident; forensic artifacts require **owner, TTL/hold, restricted access, and immutable/protected evidence** as warranted. At closure, reconcile **quarantine, temp stores, logs, and backup lifecycles**.

## 36. Practical exercise: evaluating data labels in HR and commerce systems

### 36.1. Problem statement

A multi-tenant enterprise runs **HRIS, recruitment ATS, CRM, order service, support SaaS, data warehouse, AI summarizer, cloud storage, CI/CD, and a log platform**. The data inventory contains:

~~~text
employees:
  employee_ref, legal_name, personal_email,
  salary, bank_account_reference, contract_file_ref

candidates:
  candidate_ref, phone, resume_text,
  interview_audio_ref, recruiter_notes

customers:
  tenant_ref, customer_ref, email, phone, address

orders:
  order_ref, customer_ref, amount, status

support_tickets:
  ticket_ref, customer_ref, message_body,
  attachment_ref, ai_summary_ref

audit_logs:
  event_ref, actor_ref, safe_resource_ref,
  event_type, event_time, error_message

development:
  test_dataset_ref, ci_artifact_ref, schema_version
~~~

The organization uses the taxonomy **Public, Internal, Confidential, Restricted** and content categories **PERSONAL_CONTACT, FINANCIAL, AUTH_SECRET, SENSITIVE_FREE_TEXT, HEALTH, CONTRACT, OTHER**. Some labels are owner-assigned, many are inherited from tables, an AI model classifies free text, a DLP scanner catches secrets on egress, and subprocessors maintain search indexes and backups.

Management received a report stating **100% label coverage and 96% accuracy**. However, the privacy team found 30 Restricted records tagged Internal in a review set; reviewer agreement was also low on OCR files. An external AI connector transmits extra fields beyond approved purpose, and a CI job holds artifacts from a prior production snapshot.

### 36.2. Sample evaluation data

A set of 1,000 synthetic items adjudicated under taxonomy V5:

| Reference \\ Predicted | Public | Internal | Confidential | Restricted |
| --- | ---: | ---: | ---: | ---: |
| **Public** | 170 | 20 | 5 | 5 |
| **Internal** | 10 | 180 | 25 | 5 |
| **Confidential** | 5 | 40 | 250 | 15 |
| **Restricted** | 2 | 8 | 40 | 220 |

These numbers are for practicing **on the exact sample**, not production measurements. Learners must compute:

~~~text
total = 1000
exact_matches = 170 + 180 + 250 + 220 = 820
accuracy = 820 / 1000 = 82%

underclassified =
  (10) +
  (5 + 40) +
  (2 + 8 + 40)
  = 105

overclassified =
  (20 + 5 + 5) +
  (25 + 5) +
  (15)
  = 75

restricted_true_positive = 220
restricted_false_negative = 2 + 8 + 40 = 50
restricted_false_positive = 5 + 5 + 15 = 25
restricted_recall = 220 / 270 = 81.48%
restricted_precision = 220 / 245 = 89.80%
~~~

**Note:** **96%** in the old report can differ from **82%** in the new sample due to **scope, sampling design, taxonomy, model/reviewer versions, or source drift**. Do not jump to fraud or model degradation before verifying comparability conditions.

### 36.3. Mandatory tasks

1. Describe the **definition of Label accuracy** and distinguish accuracy, coverage, confidence, and policy-control correctness.
2. Build a **taxonomy/version registry** for the 4 tiers and multi-label categories.
3. Write **annotation guidelines** for emails, bank accounts, active secrets, free text, synthetic fixtures, and derived outputs.
4. Establish the **data inventory/sampling frame** across fields, documents, nested JSON, files, logs, AI summaries, and copies.
5. Separate **representative probability** and **risk-enriched** sampling, stating each stream's objective.
6. Design a **protected reviewer workbench**, two independent reviews, and adjudication.
7. Compute **accuracy, under-/overclassification, Restricted precision/recall/F1**, and macro/micro metrics where appropriate.
8. Draw the confusion matrix and highlight **Restricted→Public/Restricted→Internal**.
9. Compute **label coverage** from 10,000 discovered fields with 8,000 current labeled, showing 80% coverage.
10. Explain why **population accuracy** cannot be inferred from a risk-enriched sample.
11. Illustrate CI/small-sample limits using the 9/10 Restricted correctly classified example.
12. Design a **risk-weighted error matrix** with rationale, without dropping hard critical failures.
13. Evaluate **multi-label** performance on {EMAIL, PHONE, SECRET} vs predicted {EMAIL, FINANCIAL}.
14. Explain why a **partial hierarchy match** does not satisfy BANK_ACCOUNT-specific masking.
15. Evaluate **inter-reviewer agreement**, guideline changes, and reviewer bias.
16. Test **model confidence calibration** and the abstention/coverage tradeoff.
17. Define **drift triggers** from schemas, models, policies, owners, and new vendor/AI outputs.
18. Design **source/derived copy label propagation tests** across CSV, API, AI summary, search index, and logs.
19. Write a **YAML evaluation policy** with ground truth, metrics, gates, safe logging, and owners.
20. Write a **JSON annotation/evaluation report** with versions, sampling method, unknowns, and evidence refs.
21. Design **PostgreSQL tables** for runs, reference/prediction pairs, annotations, and population coverage.
22. Write **SQL confusion/per-tier/coverage queries**, handling NULLs and zero denominators.
23. Build **Java/Spring Boot evaluator pseudocode** with trusted run refs and no raw payloads.
24. Design **CI/release gates** for critical Restricted misses, unknown-label source fields, and classifier upgrades.
25. Propose **executive vs reviewer vs SRE dashboards** showing coverage and sample credibility.
26. Build a **test matrix of at least 20 cases**, covering hidden PDFs, OCR, encoded secrets, unknown JSON, stale references, and duplicate item IDs.
27. Write **Gherkin** for high-impact misses and downstream egress safeguards.
28. Design an **incident impact assessment** if an underclassified field was already received by an external partner.
29. Establish a **retention/DSAR/copied-data workflow** for evaluation logs, forensic evidence, and source records.
30. Identify **remaining unknowns, false-negative limits, and next-review owners**.

### 36.4. Deliverables and rubric

| Criterion | Expectation |
| --- | --- |
| **Metric correctness** | Accurate numerators/denominators, per-tier metrics, unknown denominators, and assumptions. |
| **Ground truth integrity** | Versions, reviewer independence, adjudication, and evidence refs. |
| **Sampling/statistics** | Representative vs risk-enriched, weighting/CI caveats. |
| **Security effect** | Label-driven DLP/masking/IAM/retention independently tested. |
| **Operationalization** | SQL/Java/YAML/JSON, CI gates, ownership, drift, and triage. |
| **Privacy and lifecycle** | No raw PII leaked in evaluation; review permissions/TTL. |
| **Transparency** | No whole-population or incident claims from biased samples alone. |

Learners submit **metric dictionary, annotation guideline, sampling plan, confusion/calculation sheet, SQL design, YAML/JSON examples, code pseudocode, test matrix, Gherkin, dashboard mockups, and incident runbook**. A submission is incomplete if it reports only "accuracy = 82%" without **50 Restricted misses, 105 underclassifications, label coverage, sample design, and downstream safeguards**.

## 37. Common anti-patterns when measuring Label accuracy

| Anti-pattern | Why wrong/risky | Remediation |
| --- | --- | --- |
| **Label coverage = accuracy.** | Having a label does not mean it is right. | Report coverage and accuracy separately with scope. |
| **99% accuracy = Restricted is safe.** | Rare classes can be mostly missed. | Per-class recall, critical FNs, confusion matrix. |
| **Computing only micro-F1 on 4-tier single-label.** | Equals accuracy, masking rare classes. | Macro/per-tier and severity metrics. |
| **Not separating under- and overclassification.** | Hides error direction that weakens protection. | Ordinal error direction and impact. |
| **Treating all error costs equally.** | Restricted→Public differs from Internal→Confidential. | Risk-weighted review and hard gates. |
| **Using cost scores to waive critical FNs.** | Good averages mask severe errors. | Separate prohibited critical misses. |
| **One label for every kind of data.** | Tier, category, purpose, and retention differ semantically. | Separate label dimensions/rubrics. |
| **Evaluating classification only at table level.** | Free text and cell values have sensitive exceptions. | Appropriate field/value/document/derived review. |
| **Defaulting unknown to Public.** | Unscannable/unlabeled data gets exposed. | REVIEW_REQUIRED/UNKNOWN and safe-fail policy. |
| **Using column names as ground truth.** | `internal_note` can contain secrets/PII. | Content/context annotation and owner review. |
| **Model predictions as reference labels.** | Self-confirming evaluation. | Independent reviewers/adjudication. |
| **Reviewer agreement = guaranteed right.** | Both can misread guidelines or miss hidden content. | Policy owner validation, challenge cases. |
| **Not recording reviewer disagreement.** | Masks policy ambiguity. | Independent annotation and disagreement metrics. |
| **Unversioned references.** | V4 predictions compared to V1 references. | Source/taxonomy/reference snapshot bindings. |
| **Changing policy while keeping historical accuracy.** | Semantics shifted; trends become incomparable. | Versioned revisions/migration notes. |
| **Sampling only from labeled objects.** | Unknown/missing labels disappear. | Population inventory frame and unknown counts. |
| **Reviewing only detector positives.** | Misses false negatives. | Random negatives + independent ground truth. |
| **Oversampling Restricted then claiming true prevalence.** | Biased class proportions. | Design weights or sample-scoped claims. |
| **Reporting 100% with zero denominator.** | Unknown whether positives/predictions existed. | Explicit NO_DATA/UNDEFINED. |
| **0 errors in 10 items = impossible to err.** | Wide CI, tiny test corpus. | N, intervals/limits, challenge and drift tests. |
| **Dropping unreviewable items from reports.** | Hard files vanish from the visible denominator. | Missingness/coverage and risk treatment. |
| **Applying iid Wilson CI to biased samples.** | Coverage/statistical assumptions violated. | Sampling-design-aware CI and method disclosure. |
| **Averaging stratum rates without weights.** | Oversampling distorts overall estimate. | Probability weights / cohort-only outputs. |
| **Treating high confidence as skipping review.** | Model confidence may be uncalibrated. | Calibration, critical FNs, abstention controls. |
| **Reporting auto-assigned accuracy as overall.** | Hides 70% REVIEW_PENDING. | Coverage and backlog reported alongside. |
| **Mixing overrides with raw model predictions.** | Hides true model errors. | Raw prediction vs effective assigned label. |
| **Owners downgrading labels indefinitely to bypass DLP.** | Permanent policy bypass. | Time-bound reason/approval/override audit. |
| **Tagging everything Restricted to boost recall.** | Overclassification/operational bypass, lower precision. | Balanced metrics, context-specific policies. |
| **Plain hashes/fake IDs called anonymous.** | Dictionary/reidentification linkage. | Transformation evidence and linkability review. |
| **One tier model deciding all sharing policies.** | Purpose/tenant/recipient are not inside tier. | Independent PDP/PEP and verified context. |
| **Accurate labels mean no DLP needed.** | Disabled controls/gaps still leak. | End-to-end field/egress/recipient tests. |
| **Accurate labels mean no masking needed.** | Raw sensitive data remains exposed. | Action-specific masking/redaction. |
| **Accurate labels mean retention enforces itself.** | TTLs/copies/backups remain unexecuted. | Label-to-schedule mapping and deletion evidence. |
| **Not checking labels on CSV exports.** | Metadata lost when format changes. | Propagation/reclassification before egress. |
| **Applying source labels verbatim to all AI outputs.** | Derivatives may be more or less sensitive by context. | Evaluate actual output and residual risk. |
| **Assuming AI summaries have no PII.** | Inferences/join keys remain sensitive. | Derived output/category review. |
| **Cropping an image is enough.** | EXIF/faces/backgrounds remain. | Metadata/modality risk tests. |
| **Black rectangle in PDF is redaction.** | Text layer/OCR remains readable. | Actual redaction verification. |
| **Calling unsupported scanner files clean.** | Blind spots become hidden FNs. | UNSUPPORTED/QUARANTINE policy. |
| **Not re-evaluating on new schemas.** | New sensitive fields get missed. | Change triggers and unknown-field deny. |
| **No source discovery yet coverage stays 100%.** | Sample frame misses assets. | Independent inventory/health metrics. |
| **CI uses full production snapshots.** | Evaluation exposes raw data. | Synthetic/approved restricted review. |
| **Mixing test fixtures with production incident samples.** | False metrics and privacy risk. | Provenance and evaluation cohort separation. |
| **Putting locked holdout in training.** | Data leakage/memorization. | Governance-separated holdout and review. |
| **Not testing rollbacks/historical copies.** | Old labels restore wrong access. | Current-state reconciliation on restore. |
| **Wrong label = confirmed data breach.** | Misclassification does not guarantee data delivered. | Observed/potential/copy outcome review. |
| **Not checking recipients on mislabel discovery.** | Misses copies already exported. | Scoped impact, vendor/offline copy register. |
| **Fixing model then claiming all data deleted.** | Historical exports and backups remain. | Separate per-target deletion outcomes. |
| **Logging raw samples to dashboards.** | Classification QA becomes a secondary PII/secret store. | Safe metadata, protected evidence refs. |
| **Reviewers granted access to all tenants for evaluation.** | Overprivileged access. | Case-scoped IAM and audit-of-audit. |
| **Displaying single-person cohorts publicly.** | Sensitive inference from metric breakdowns. | Small-cell suppression and restricted drill-down. |
| **No owner/expiry on reference datasets.** | Evidence/data retained indefinitely. | Retention/hold/copy map. |
| **One passing release test means future releases are safe.** | Data/policy drift. | Monitored rollouts, scheduled/triggered re-evaluation. |
| **Accuracy rises by removing hard cases.** | Selection bias/metric gaming. | Sample counts, segment continuity, and audits. |
| **One label accuracy metric used as compliance score.** | Ignores authorization, minimization, deletion. | Balanced control scorecard. |
| **Not testing multi-label categories.** | Tier right yet secret/financial masking missing. | Content-category metrics and policy consistency tests. |
| **Hierarchy partial credit skips child security controls.** | Parent match insufficient to redact bank accounts. | Required child-category hard policies. |
| **One risk-cost table treated as absolute law.** | Risk varies by source/recipient/subject. | Context-based approved matrices and evidence. |
| **Metric sources lack audits/denominators.** | Fails to catch wrong counts/double joins. | Versioned evaluation runs and query tests. |

## 38. Label accuracy quality checklist

### A. Scope and taxonomy

1. **Have we defined whether evaluation targets tier, category, purpose, or retention labels?**
2. **Are taxonomy and policy versions, ordered tiers, and allowed categories documented?**
3. **Are criteria clear for distinguishing Public/Internal/Confidential/Restricted by data type/context?**
4. **Are content labels distinguished from tenant, purpose, and recipient permissions?**
5. **Are units defined for fields/values/records/documents/logs/copies/AI outputs?**
6. **Are source inventories and sampling frames snapshot-bound with owners and last discovery times?**
7. **Are UNKNOWN/UNSUPPORTED/UNLABELED items handled without defaulting to Public?**
8. **Are effective assignments and provenance (auto/manual/inherited/override) recorded?**
9. **Are structured, unstructured, media, nested JSON, and derived outputs separated?**
10. **Are label → required control mappings defined per action?**

### B. Ground truth and review

11. **Do annotation guidelines include examples, edge cases, precedence, and business context?**
12. **Are references bound to content version/source snapshot/taxonomy version?**
13. **Is ground truth independent of model predictions and tuning sets?**
14. **Do high-risk cases receive independent review/adjudication?**
15. **Are raw reviewer agreements/disagreements stored with versions and rationale?**
16. **Are CONCLUSIVE/CONTESTED/UNREVIEWABLE/REVIEW_PENDING states supported?**
17. **Are owners assigned for policy ambiguity and drift resolution?**
18. **Are reviewer overrides/downgrades audited with validity windows?**
19. **Is reviewer access scoped by tenant, purpose, sample size, and case?**
20. **Are protected evidence/workbenches used instead of raw exports and general dashboards?**

### C. Sampling and statistics

21. **Are representative probability samples and risk-enriched samples separated?**
22. **Do population estimates specify sampling frames and inclusion probabilities/weights?**
23. **Are negative samples included to catch FNs, not just detector positives?**
24. **Is stratification applied for Restricted, secrets, media, new schemas, and source changes?**
25. **Do metrics publish numerators/denominators and reference-positive counts?**
26. **Are no-positive/no-predicted-positive/zero-denominator cases handled as NO_DATA/UNDEFINED?**
27. **Are CIs or limitation statements appropriate to the sampling design?**
28. **Are nonresponse/unsupported/unknown items reported transparently?**
29. **Are minimum N/CI thresholds and high-risk policy gates defined separately?**
30. **Do we avoid inferring production prevalence from risk-enriched samples?**

### D. Metrics and critical errors

31. **Is there a multi-class confusion matrix with reference rows and prediction columns?**
32. **Are exact accuracy, per-tier precision/recall/F1, and sample counts reported?**
33. **Are macro/weighted/micro distinctions and label-universe assumptions explicit?**
34. **Are under-/overclassification and critical tier-distance findings separated?**
35. **Is risk-weighted error paired with policy rationale without hiding hard critical misses?**
36. **Are multi-label category F1/exact-set metrics tracked when objects hold multiple data types?**
37. **Is hierarchy-aware partial credit kept strictly secondary without replacing child controls?**
38. **Are label coverage/freshness/unknown rates and auto-coverage/abstention backlogs tracked?**
39. **Are reviewer agreement, model confidence calibration, and drift indicators tracked?**
40. **Are sample/metric/taxonomy versions and comparable cohort trends explicit?**

### E. Downstream controls and lifecycle

41. **Are label-driven DLP, masking, IAM, field sharing, and recipients tested?**
42. **Are source-side purpose-to-field contracts and unknown-field rejections verified?**
43. **Is lineage tracked from sources to CSV/API/AI summaries/search/log/backup copies?**
44. **Are derived outputs reclassified/reviewed rather than downgraded by transform name?**
45. **Is label error impact assessed as actual exposure vs potential access?**
46. **Are per-target deletion/restriction actions tracked for copies created by misclassification?**
47. **Do restore/replay guards reconcile current state before re-exposing expired data?**
48. **Are separate retention/hold/reviewer access rules enforced for references and forensic content?**
49. **Do DLP/analytics logs avoid raw PII, secrets, attachments, and prompts?**
50. **Is audit-of-audit enforced on evaluations, overrides, and evidence access?**

### F. Deployment and continuous improvement

51. **Do classifier/rule CI pipelines include locked holdouts and synthetic adversarial tests?**
52. **Are there hard release gates for critical Restricted/active-secret misses?**
53. **Are new schemas, hidden PDFs/sheets, OCR/audio, JSON, and unsupported formats tested?**
54. **Are label-to-policy failures monitored after model rollouts?**
55. **Are versioned baselines, canaries, rollbacks, and historical-copy impact reviews in place?**
56. **Are role-based dashboards showing known gaps, coverage, and sampling confidence?**
57. **Is KPI gaming (dropping hard records, skipping reviews, lowering sensitivity) prevented?**
58. **Do triage/reclassification/incident runbooks exist for critical mislabeling?**
59. **Does every open misclassification gap have an owner, due date, and remediation/evidence state?**
60. **Are conclusions that cannot be proven from label accuracy or missing ground truth explicitly stated?**

## 39. Summary

**Label accuracy** measures how faithfully classification labels match **evidence-backed, properly versioned references**, not merely how many objects carry a tag. For digital assets spanning **Public, Internal, Confidential, Restricted**, overall accuracy must be paired with **per-class precision, recall, F1, confusion matrices, under-/overclassification, and critical-miss severity**. In multi-label tasks, inspect **missing categories, label universes, hierarchies, and policy-to-content consistency**, never a single label alone.

Credible conclusions require **population/sampling frames, conclusive ground truth, reviewer agreement, version/timestamp bindings, separate representative vs risk-enriched samples, CIs/limitations, unknown/unsupported coverage, and drift monitoring**. A system with **97% accuracy yet 50% Restricted recall** fails to protect sensitive data. Conversely, tagging everything Restricted to avoid FNs triggers severe overclassification and drives bypass behavior.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, labels are **inputs to control decisions**: field-level sharing, masking/redaction, DLP, key/IAM policies, retention/deletion, and protection of logs, copies, test data, and subprocessor flows. Therefore, **accurate labels do not prove controls work**, and wrong labels do not prove an actual leak occurred. Verify **source-to-recipient purposes, transfer/copy outcomes, unauthorized access, data minimization, and deletion/restore safeguards**, while ensuring reviewer/metric stores never retain raw customer data beyond necessity.

A high-quality report answers **which labels are wrong, in which direction, which rare sensitive classes are missed, whether samples/ground truth are trustworthy, how many assets remain uninspected, which changes caused metric drift, which downstream controls are impacted, and which remediations are verified**. When sampling or evidence is lacking, report **NO_DATA/INSUFFICIENT_REFERENCE/UNKNOWN** with an owner and evaluation plan — never turn a flattering accuracy figure into an absolute guarantee that data is properly classified and protected.
