# Machine learning classifier

In the **Automated Classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, a **machine learning classifier** is a component that uses machine learning models to predict labels or attributes of a data asset based on observed features. Targets can include data fields, records, files, emails, unstructured documents, API messages, logs, or derived datasets. For example, a classifier can suggest that an email containing a customer list belongs to **Confidential**, a document containing an API key requires handling under a secrets policy, or a vetted table is a candidate for public classification.

The goal is not merely to "guess the right label name." The model must help the organization **locate data needing protection and apply proper handling rules**: inventory, sensitivity labeling, purpose definition, collection and sharing limitation, masking, retention, deletion, and copy protection across logs, backups, and test environments. Model predictions **do not create publication authority, do not prove processing lawfulness, and do not replace decisions by authorized personnel**.

A trustworthy classifier requires a **clear taxonomy, governed ground truth, representative training data, error evaluation by error type, consequence-based decision thresholds, abstention capability when uncertain, review mechanisms, and post-deployment monitoring**. When data or policies change, the model must be re-evaluated rather than continuing to treat stale outputs as fact.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish ML-predicted classifications from formal approved labels and enforced policies.
2. Define **classification units**, label taxonomies, and the data scope a model can handle.
3. Design pipelines spanning inventory, content extraction, preprocessing, inference, review, labeling, and enforcement.
4. Build high-quality training/validation/test sets while preventing data leakage.
5. Understand differences among rule-based systems, supervised learning, embeddings, language models, and hybrid architectures.
6. Interpret confusion matrices, precision, recall, F1; evaluate by class, scale, format, and impact level.
7. Design thresholds, calibration, abstention, and human-in-the-loop when data is uncertain.
8. Protect source data, training data, features, embeddings, model artifacts, and audit logs.
9. Connect results with data labeling, data lineage, DLP, minimization, masking, retention, and copy handling.
10. Operate classifiers with versioning, drift monitoring, regression testing, and misclassification incident handling.

## 2. What a classifier does—and does not do

An ML classifier learns relationships between **input features** and **labels provided by training data**. In data protection applications, models typically perform one of the following tasks:

- **Identify data categories:** predict whether a document likely contains identifiers, transactions, credentials, health records, or internal secrets.
- **Suggest sensitivity levels:** predict Public, Internal, Confidential, or Restricted along a defined internal scale.
- **Detect sensitive spans:** locate specific fields, paragraphs, file locations, or image regions requiring review.
- **Detect anomalies:** an output labeled Public that resembles customer data, or an export file of unusual scale.
- **Prioritize reviews:** route assets with high error probability or severe error consequences to authorized personnel.
- **Assist data discovery:** locate uninventoried datasets sitting in file shares, mailboxes, data lakes, or support systems.

However, a model **never independently decides**:

1. Whether a processing activity has a legal basis.
2. Whether a sender is authorized to share with a partner.
3. Whether a dataset is truly anonymous under all applicable conditions.
4. How long each record type may validly be retained.
5. Whether a deletion request may execute or which data must remain under specific obligations.
6. Whether a destination system genuinely enforces permissions and protects copies.

Those decisions require business context, regulations, and governance workflows beyond the scope of a content-recognition model.

### 2.1. Minimal example

~~~text
Input:
  Subject: "Delivery status update"
  Body: "Please see the attached contact list."
  Attachment: customer-contact-list.csv

Model detection:
  contains_contact_data = 0.97
  suggested_label = CONFIDENTIAL
  confidence_for_suggested_label = 0.91

System workflow:
  Record "suggested", never auto-set "approved".
  Cross-check attachment label and data inventory.
  Verify recipient, purpose, export permissions.
  Apply email policy / route for review before release.
~~~

These scores are **illustrative hypotheses**, not proof of real confidence. Without probability calibration, a value of 0.91 is merely a **model-emitted score**, not an automatic guarantee that "91% of cases are correct."

## 3. Defining the ML problem before choosing an algorithm

Do not start with "should we use BERT or an LLM?". First define **inputs, outputs, error costs, and who consumes the results**.

| Design question | Example |
|---|---|
| Classification unit | One email, one attachment, one field, one table, or an entire dataset? |
| Target labels | 4 sensitivity levels; personal data categories; tokens/secrets; purposes? |
| Granularity | Whole-document label or span/field-level detection? |
| Technical task | Multi-class, multi-label, sequence tagging, anomaly detection? |
| Ground truth source | Data owner, Security/Privacy, or authorized reviewers |
| Error cost | How does missing Restricted differ from misblocking an Internal email? |
| Downstream action | Suggest only, quarantine, block export, file ticket, or assign label? |
| Latency and scale | Real-time inference at a mail gateway or batch over a data lake? |
| Security constraints | Is sending data to external ML APIs permitted? |
| Change cadence | When do schemas, languages, labels, or regulations change? |

### 3.1. Multi-class classification

An asset receives **exactly one** label from an ordered scale:

~~~text
PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED
~~~

Outputs are typically per-class scores. If the system applies an overall label rule, it must reflect the **organization's C/I/A rubric**. Models must not invent Restricted criteria from incidental labeled examples.

### 3.2. Multi-label classification

An asset may simultaneously contain **personal data**, **payment data**, **trade secrets**, and **contact information**. These categories are not mutually exclusive. A multi-label classifier predicts a set of tags:

~~~json
{
  "personal_data_candidate": true,
  "contact_information_candidate": true,
  "payment_information_candidate": false,
  "credential_candidate": false
}
~~~

Tags are merely **signals for cross-checking obligations**. For example, having health information does not automatically place a system under HIPAA; having card info does not automatically prove the whole environment falls under PCI DSS. Entity, activity, and actually applicable conditions must be evaluated.

### 3.3. Token/field/entity detection

For masking or extraction prior to sharing, a whole-document label is often insufficient. The system needs to know **which span** holds protected data:

~~~text
"Liên hệ 090xxxxxxx để nhận hàng tại địa chỉ đã đăng ký"
           ^^^^^^^^^
       span: PHONE_CANDIDATE
~~~

Span recognition enables targeted redaction, yet accuracy must be verified. If one span is missed, that data can still leak in the output. **Whole-document labels** and **entity spans** should usually be separate layers.

### 3.4. C/I/A classification differs from finding PII

Data containing no personal info can still be **high Integrity**, such as pricing tables, payment configs, or operational control data. A PII-only classifier cannot decide every C/I/A dimension.

You can combine:

- A layer recognizing information types from content.
- A layer recognizing provenance, purpose, scale, permissions, and business dependencies.
- A layer applying rubrics to propose C/I/A impacts.
- A layer for formal decisions by owners and approvers.

## 4. Building taxonomies and labeling guides

Model quality depends on **label definitions**. If annotators label inconsistently, the model learns inconsistency rather than protection policy.

A labeling guide should include:

1. **Label names and formal definitions.**
2. **Inclusion/exclusion criteria** and counterexamples.
3. **Scope:** field, record, file, email, dataset, metadata, or export?
4. **Mixed-content rules:** how should a file with components at different levels be aggregated?
5. **Copy and transformation rules:** raw data, redaction, aggregation, and linkability.
6. **Ambiguous cases:** unknown, pending_review, or abstain states.
7. **Obligation tags** separated from impact labels.
8. **Approval authority and taxonomy version.**

### 4.1. Illustrative internal taxonomy

| Label | Illustrative description | Typical examples |
|---|---|---|
| **PUBLIC** | Approved for public release; C is typically low for published content | Official press releases |
| **INTERNAL** | Unpublished work info; exposure impact assessed as limited | Ordinary meeting schedules |
| **CONFIDENTIAL** | Disclosure/alteration may cause notable impact | Customer contact lists, unpublished business reports |
| **RESTRICTED** | Particularly severe consequences per organizational criteria | Very large sensitive record sets, broad-privilege secrets |

This is an **illustrative scale**, not automatically a policy. Public assets can still have **high I** if tampered with; short secrets can be more sensitive than long documents. Definitions must rest on consequences, not keyword hunting.

### 4.2. Contested labels

Consider an order ID consisting solely of random characters. One annotator might label it Internal because no name appears; another might label it Confidential because CRM can link the ID to the buyer.

Supplement with **linkability and recipient context**, or restrict the classifier to provisional labels when such context is missing.

### 4.3. Do not conflate usage permissions with labels

An email containing customer details may be permitted for support staff or an approved partner, **which does not make it PUBLIC**. Classification sets protection requirements; authorization decides whether a specific action is valid.

## 5. Ground truth: who labels and on what evidence?

**Ground truth** consists of reference labels used for training and evaluation. In data protection, ground truth is **policy- and context-dependent**, not always an absolute physical fact.

Labeling sources:

- Data owners confirm purpose and business impact level.
- Data stewards provide definitions and data provenance.
- Security assesses C/I/A rubrics and controls.
- Privacy/Legal verifies applicable obligations where relevant.
- Custodians confirm actual contents, copies, permissions, and storage channels.
- Review boards or adjudication workflows resolve disagreements.

A specialist reading an email and noting "has a phone number" suffices for a **contact-information candidate tag**, yet may not suffice to conclude a **system-wide Restricted label**.

### 5.1. Sample label record

~~~yaml
sample_id: SYN-MAIL-0042
source_family: synthetic_support_email
data_unit: email_with_attachment
taxonomy_version: "v1.2"
labels:
  sensitivity: CONFIDENTIAL
  content_tags:
    - contact_information_candidate
  cia_review:
    confidentiality: MODERATE
    integrity: LOW
    availability: LOW
annotation:
  reviewer_role: approved_data_steward
  status: adjudicated
  rationale: attachment_contains_contact_records
  guideline_reference: INTERNAL-LABEL-GUIDE-v1.2
quality:
  duplicate_group: support_thread_family_08
  data_origin: synthetic
  approved_for_training: true
~~~

All IDs and levels above are examples. Never write real user profiles directly into annotation records for lookup convenience. When content must be stored for labeling, protect the annotation store according to its actual content.

### 5.2. Multiple annotators and adjudication

A sound process uses **two independent annotators** on a portion of data, measures agreement, and escalates disagreements to an authorized adjudicator.

When two annotators disagree, check:

1. Is the labeling guide ambiguous?
2. Did both annotators have the same contextual information?
3. Were obligation tags confused with impact levels?
4. Did they assess scale, permissions, and linkability differently?
5. Did policy change between annotations?

Metrics like **Cohen's kappa** or percent agreement help, yet cannot replace examining **which disagreements carry high consequences**. Two annotators making the same mistake still corrupt training data.

## 6. Datasets: training, validation, and test

An ML workflow typically assigns at least three data roles:

| Split | What is it for? | What must not be done? |
|---|---|---|
| **Train** | Learn model parameters and representations | Never report production quality solely from train scores |
| **Validation** | Select models, features, thresholds, calibration | Never tune repeatedly against the real test set |
| **Test/holdout** | Estimate quality on data unused for model selection | Never tune hyperparameters/thresholds on it and still call it independent |

Maintain a **version-locked test set** and optionally a **temporal holdout** to measure adaptability to new documents. Evaluation sets should cover hard cases, rare classes, multiple languages, long files, attachments, and realistic formats.

### 6.1. Data leakage

This is a primary reason classifiers post impressive metrics yet fail in production.

Typical leakage paths:

- The same email thread appearing across train and test via forwarded copies.
- One source file having multiple copies randomly split across both sets.
- The same person or system generating near-duplicate templates in train/test while production has diverse sources.
- Official labels injected into subjects/headers, which the model learns directly.
- Feature engineering, normalization, or vocabulary selection fit across the entire dataset upfront.
- Oversampling/SMOTE or synthetic generation derived from test data and used in training.
- Dates or file paths inadvertently reflecting labeling cohorts rather than true sensitivity.

**Rule:** Group-split by original document, thread, template, tenant, or appropriate cohort; every statistical learning step must fit **only on the train fold** in each evaluation.

### 6.2. Representative datasets

If 90% of training data consists of simple English emails, the model may underperform on Vietnamese PDFs, scanned docs, or long tickets. When designing datasets, consider:

- Languages, Vietnamese diacritics, abbreviations, domain jargon.
- Emails, CSVs, DOCX, PDFs, spreadsheets, images, or JSON.
- Length and structure: single lines, long documents, threads, compressed archives.
- Source domains: HR, support, billing, operations, engineering.
- Recipients: internal, partners, public systems.
- Scale and linkable fields: single record vs. massive dataset.
- Class proportions, especially rare Restricted classes with severe error costs.
- Data after policy, schema, and usage changes.

Do not artificially balance classes for every performance report. **Real-world distributions** matter for estimating alert volume and precision in production; separate challenge sets can test rare classes.

## 7. Protecting the training data itself

ML classifiers for sensitive data face a paradox: **to recognize sensitive data, models may need exposure to sensitive data**. Thus, the training pipeline is itself a processing activity requiring inventory, classification, and minimization.

### 7.1. ML assets requiring protection

| ML asset | Risk | Controls to review |
|---|---|---|
| Source emails/documents | Exposure of personal info, secrets, and tokens | Role-based access, purpose, retention |
| Annotation datasets | Retains labels, excerpts, labeling rationale | Minimize payloads, limit annotator access |
| Extracted text | Copies of content from PDFs/images | Restricted processing zone, delete post-purpose |
| Feature vectors/embeddings | May reveal or link back to source content | Context-based classification, permissions, retention limits |
| Train/validation/test sets | Multiple copies of documents | Assign lineage IDs and separate retention |
| Model artifacts | Risk of memorizing data, theft, or tampering | Model registry controls, signing/versioning, leakage tests |
| Logs/traces | Payloads accidentally captured in exceptions or requests | Never log real content unnecessarily |
| Evaluation reports | Error examples carrying sensitive info | Aggregate or point to permissioned evidence |
| Backups/checkpoints | Snapshots holding training data | Rotation, encryption, restore checks, deletion |

**Embeddings are not inherently anonymous.** Inference or re-linkage risk depends on the representation, model, auxiliary data, and permissions of whoever holds the embeddings.

### 7.2. Synthetic data and data minimization

Prioritize:

1. Synthetic data mirroring structure without real identities.
2. Properly redacted or evaluated transformed samples.
3. Minimal excerpts instead of full documents when sufficient for the task.
4. Generating features inside restricted zones without exporting full content externally.
5. Retaining real data only with clear necessity, processing conditions, and formal approval.

However, **synthetic sets do not guarantee good model generalization**. A strategy is needed to evaluate on authorized, properly protected real data or representative vetted test corpora.

### 7.3. Training on real data does not grant reuse rights

Data collected for customer support cannot automatically be repurposed to train models for every product. Assess ML purpose, applicable legal/contractual conditions, processors, storage locations, retention, vendors, and individual rights handling.

**Never upload real emails, secrets, or production logs to an external ML service merely to experiment**, absent formal authorization and controls.

## 8. Input preprocessing and extraction

A classifier only sees what the **extraction pipeline successfully retrieves**. If OCR misses text in an image, a field sits on a hidden sheet, or an encrypted ZIP goes unextracted, predictions can fail regardless of algorithm quality.

An ingestion pipeline might look like:

~~~mermaid
flowchart LR
    A["Sources: file, email, DB, event, log"] --> B["Permission and purpose check"]
    B --> C["MIME/format detection, size limits"]
    C --> D["Permitted content extraction"]
    D --> E["Normalization, segmentation, provenance"]
    E --> F["Features / embeddings / signals"]
    F --> G["Classifier + rules"]
    G --> H["Prediction, confidence, uncertainty"]
    H --> I["Review and policy decision"]
    I --> J["Label, data catalog, DLP, retention"]
~~~

### 8.1. Components whose provenance should be preserved

- Email body and quoted history.
- Multi-format, multi-page, multi-sheet attachments.
- OCR segments accompanied by extraction quality metadata.
- Headers or paths that may hold sensitive information.
- Column names, schemas, data provenance, and field usage.
- Dataset scale and number of potentially affected subjects.
- Filenames or folder structures **only when authorized and necessary**.

**Use approved contextual metadata**, yet prevent models from over-relying on folder names or stale labels that may be wrong. Label inheritance is a supplementary signal, not immutable ground truth.

### 8.2. Normalization must not destroy signals

Certain preprocessing steps can cripple recognition:

- Stripping all digits renders phone numbers/IDs unrecognizable.
- Stripping Vietnamese diacritics alters entity names or keywords.
- Flattening tables out of PDFs or workbooks loses column relationships.
- Truncating long documents drops sections holding sensitive data.
- Dropping location/time metadata needed to evaluate linkability.

Design per **task**. For identifier detection, preserving digit patterns may be essential; for semantic classifiers, reduced representations may suffice. Never force one normalization pipeline across inputs with conflicting needs.

### 8.3. When data cannot be read

Encrypted documents, corrupted files, oversized payloads, poor OCR, or unsupported formats must enter **unknown/needs_review**. Never default to "no PII found" when the classifier **never saw the full content**.

## 9. Modeling approaches

No single model suits every source. Accuracy, cost, security, and explainability must be weighed together.

### 9.1. Rule-based and regex baselines

For example, rules spotting phone-like strings, prefixed keys, or source-labeled metadata. Strengths: cheap, fast, easily explainable. Limitations: false alarms on dummy strings, blind to context, misses alternative phrasings.

In high-consequence systems, rules for **access secrets** remain vital alongside classifiers because certain patterns require immediate blocking independent of statistical predictions.

### 9.2. TF-IDF + linear classifiers

A baseline can use **TF-IDF** and **Logistic Regression / linear SVM** for text classification. Strengths:

- Easy to train and operate on moderate data volumes.
- Inspectable influential features.
- Suitable benchmark against complex models.
- Easy pipeline versioning and testing.

Limitations: weak on long-range context, layouts, images, multimodal files, and novel vocabulary. Never use baseline outputs to auto-publish data.

### 9.3. Embeddings and fine-tuned language models

Semantic representations help recognize varied phrasing, languages, and complex contexts. Fine-tuned encoders or classifiers suit large text corpora when high-quality labels exist.

Evaluate:

- Which data enters the model and where it is stored.
- Input length caps and document chunking.
- Whether fine-tuning causes memorization of sensitive content.
- Bias across languages, departments, and data sources.
- Explainability and output drift checks.
- Inference cost, batch throughput, and failure modes.

### 9.4. LLMs for classification

Generative language models can take a taxonomy prompt and return JSON containing labels, rationales, and signal lists. This is flexible yet carries risks:

- Outputs vary across models, prompts, and sampling.
- May fabricate plausible-sounding rationales lacking evidence.
- Document content may embed **prompt injection** trying to alter classification instructions.
- Models may hallucinate legal bases, sharing scopes, or obligations without sufficient context.
- Calling external services creates a new sharing boundary for the data being classified.

Therefore, if using LLMs, enforce schema validation, separate source data from trusted instructions, validate outputs, enforce unknown-handling policies, test against prompt injection, and require **human review for high-consequence decisions**.

### 9.5. Hybrid architecture

In practice, multiple layers should be combined:

1. Hard rules/policies for secrets and non-negotiable conditions.
2. Extractors recognizing schemas, formats, and metadata.
3. ML models predicting content categories, candidate labels, and uncertainty.
4. Label inheritance from verified sources.
5. Policy engine checking recipients, purposes, permissions, and obligations.
6. Human review for conflicts, unknowns, or downgrades/publication.

A **classifier** may excel at spotting PII yet still require a **data owner** to approve partner transfers.

## 10. Classifier architecture in a data governance system

~~~mermaid
flowchart TD
    A["Data inventory / data map / approved sources"] --> B["Secure ingestion + purpose check"]
    B --> C["Parser / OCR / schema extractor"]
    C --> D["Sanitization + provenance"]
    D --> E["Rule detectors + ML classifier"]
    F["Taxonomy + policy registry + label lineage"] --> E
    E --> G["Scores + candidate labels + uncertainty"]
    G --> H{"Confidence, coverage, conflict, impact?"}
    H -->|Unknown / high impact / conflict| I["Human review / hold"]
    H -->|Eligible for automatic suggestion| J["Proposed label"]
    I --> K["Reviewed classification decision"]
    J --> K
    K --> L["Policy engine: access, share, mask, retention"]
    L --> M["Enforcement: API, DLP, files, stores"]
    M --> N["Audit metadata + monitoring"]
    N --> O["Feedback / re-label / retrain"]
    O --> F
~~~

In this diagram, the **policy engine** is a distinct component. Classifiers never grant permissions themselves. Outputs must record predicted labels, model versions, inspected scope, review states, and approved decisions.

### 10.1. Key lifecycle states

Avoid having only two states ("classified/unclassified"). Suggested states:

| State | Meaning | Handling |
|---|---|---|
| **NOT_SCANNED** | Not yet processed by pipeline | Never infer Public |
| **PARTIAL_SCAN** | Only partially analyzed due to technical limits | Record uninspected components |
| **SUGGESTED** | Model proposed a label | Not yet a formal decision |
| **NEEDS_REVIEW** | Uncertain, conflicting, or high consequence | Restrict appropriately and route to reviewer |
| **APPROVED** | Verified by proper authority | Eligible for approved policy enforcement |
| **REJECTED / CORRECTED** | Model label unsuitable | Log feedback and rationale |
| **SUPERSEDED** | Prior label/rule replaced | Preserve lineage and review dependent outputs |

**Creating a label is one thing; proving the label is enforced across every copy is another.**

## 11. Quality evaluation: confusion matrix

Never rely solely on **accuracy**. If 99% of emails hold no Restricted data, a model always predicting "not Restricted" achieves 99% accuracy while **missing every dangerous email**.

Consider the binary question: "Does the content contain data requiring Restricted protection?". Across 100 test cases:

| | Actually Restricted | Actually Not Restricted |
|---|---:|---:|
| **Predicted Restricted** | TP = 18 | FP = 4 |
| **Predicted Not Restricted** | FN = 2 | TN = 76 |

- **True Positive (TP):** correctly detected Restricted.
- **False Positive (FP):** flagged Restricted when not actually in that class.
- **False Negative (FN):** missed Restricted—requires special scrutiny.
- **True Negative (TN):** correctly withheld alert.

### 11.1. Core metrics

Formulas:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
Specificity = TN / (TN + FP)
F1        = 2 * Precision * Recall / (Precision + Recall)
Accuracy  = (TP + TN) / Total
~~~

With the figures above:

- **Precision = 18 / 22 ≈ 81.8%**: among Restricted alerts, roughly 81.8% are true.
- **Recall = 18 / 20 = 90%**: catches 90% of true Restricted cases.
- **Specificity = 76 / 80 = 95%**.
- **Accuracy = 94 / 100 = 94%**.
- **F1 ≈ 85.7%**.

Two FN cases can be critical if they involve privileged tokens or entire customer databases. Thus, attractive aggregate metrics **are insufficient to authorize automated data exports**.

### 11.2. Multi-class and multi-label

Across four classification levels, report **per-class precision/recall/F1**, especially for Restricted. When applicable:

- **Macro average:** unweighted mean across classes, sensitive to rare classes.
- **Weighted average:** weighted by sample count per class.
- **Micro average:** pools decisions globally, which can be dominated by majority classes in certain setups.
- **Adjacent-class confusion:** Internal predicted as Public; Restricted predicted as Confidential.
- **Severe confusion:** Restricted predicted as Public is far worse than Restricted predicted as Confidential in most policies.

For multi-label tasks, inspect each tag individually as well as co-occurring tag combinations. A single aggregate score can hide missed rare sensitive categories.

### 11.3. Segmented evaluation

Report separately across:

- Vietnamese, English, and mixed-language text.
- Email body vs. attachments.
- Text PDFs vs. scanned PDFs and images.
- Distinct sources, e.g., HR, support, engineering.
- Small record sets vs. bulk exports.
- Fresh data following schema or taxonomy changes.
- Rare classes and cases linkable via reference IDs.

A model with strong average performance that underperforms on Vietnamese support emails may still be unfit for its real purpose.

## 12. Decision thresholds and error costs

Classifiers typically emit **scores**, and systems pick thresholds to trigger alerts or reviews. Never pick a threshold simply because "0.5 is the default."

### 12.1. Different goals need different thresholds

A system may require:

- **Sensitive threshold for detection/alerting:** prioritizes high recall when hunting risky data.
- **High-certainty threshold for low-risk automation:** avoids auto-deciding without strong evidence.
- **Uncertainty band:** routes to human review, quarantine, or supplementary checks.

Example:

~~~text
Restricted-candidate score:
  >= 0.85 : suggest Restricted, still apply relevant policy checks
  0.30..0.85 : require review or retain in restricted zone
  < 0.30 : insufficient to prove "safe to publish"
~~~

The thresholds 0.85 and 0.30 are **illustrative only**, not general deployment recommendations. They must be selected using validation data, FN/FP costs, and organizational risk tolerance. A low score **is not a license to bypass sharing conditions**.

### 12.2. Cost-sensitive evaluation

Suppose an organization hypothetically defines:

~~~text
Cost of missing Restricted (FN) = 10 units
Cost of false alarm (FP)        = 1 unit

With FN = 2, FP = 4:
  total illustrative error cost = 2*10 + 4*1 = 24 units
~~~

A model may achieve higher accuracy yet incur worse total policy "cost." Units and weights in this example **are neither legal valuations nor real monetary costs**, merely illustrating consequence-based thresholding.

### 12.3. Never evaluate thresholds on the set used to choose them

Use the validation set to select thresholds and freeze configurations. Then evaluate on an untouched holdout set. Continuing to tune on the holdout strips it of independence.

Whenever models or policies change, version thresholds alongside models and labeling rules.

## 13. Calibration and uncertainty

A classifier can output high scores that prove unreliable on new data. **Calibration** checks and adjusts the alignment between predicted scores and observed true frequencies under an appropriate evaluation method.

For example, across many cases assigned a 0.8 probability for an event, if the model is well-calibrated on that distribution, the event occurs roughly 80% of the time. This **does not guarantee each individual prediction is 80% accurate**, nor does calibration automatically hold when data sources shift.

Keep in mind:

- Softmax scores are not inherently calibrated probabilities.
- Probabilities calibrated on one dataset do not automatically transfer to another source.
- Models can be confident yet wrong on out-of-distribution (OOD) data.
- Uncertainty from incomplete content differs from uncertainty due to ambiguous taxonomies.
- Multi-class settings require problem-appropriate calibration methods.

### 13.1. Abstention

A safe classifier design **is permitted to say "insufficient basis for automated classification."** This helps when:

- Attachments are unreadable.
- Samples fall outside the training distribution.
- Scores are tied or conflict with source labels.
- Truncated long inputs leave most content unseen.
- Large datasets have only a few snippets inspected.
- Legal/policy labels require context unavailable to the model.
- Outcomes would downgrade or publish high-consequence data.

When abstaining, policies can hold data in a restricted zone, block external sharing, or require reviewer sign-off. **Never equate abstention with Public.**

### 13.2. Coverage and selective quality

Track two metrics together:

- **Coverage:** share of cases where the model produces predictions eligible for automated handling.
- **Selective error rate:** error rate within those automatically handled cases.

Lowering coverage can cut errors in the automated slice while growing the review queue. Realistic SLAs and staffing are needed so queues do not stall indefinitely.

## 14. Human-in-the-loop and label approval

ML excels at cutting repetitive effort, yet **authorized humans must sit at key decision points**.

### 14.1. Cases to route for review

- Model proposes downgrading from Restricted/Confidential to Public or Internal.
- Documents tagged as regulated data lacking verification grounds.
- Content queued for public release or sharing with a new external party.
- Outputs conflicting with trusted source labels or DLP rules.
- Incomplete scans, OCR errors, or unreadable files.
- Models flagging payment cards, API keys, privileged accounts, or large datasets.
- Users appealing assigned labels with new evidence.
- Major shifts in algorithms or data sources.

### 14.2. What should the review interface display?

Show reviewers:

1. Asset ID, purpose, intended recipients, and scope.
2. Source label, model-proposed label, score, model/policy version.
3. **Permitted** signals or excerpts, minimized to exclude excess details.
4. Scanned/unscanned components and extraction confidence.
5. Linkable data, scale, provenance, and copies.
6. Decision actions: keep, upgrade, downgrade, request evidence, deny sharing.
7. Reviewer, rationale, timestamp, and re-review conditions.

Reviewers should never have to download an entire Restricted dataset to a laptop just to confirm a label. Use permissioned viewers and role-based masking.

### 14.3. Review is not "bulk-click approve"

If false positives overwhelm reviewers, they may rubber-stamp alerts. Ensure:

- Risk- and uncertainty-based prioritization.
- Concise evidence, avoiding unverified generated rationales.
- Restricted authority to approve downgrades.
- Tracking of post-audit reversals.
- Audit sampling even on "high-confidence" model cases.

## 15. Active learning and improving labeled datasets

**Active learning** selects high-value samples for authorized labeling instead of random labeling.

Useful sample sources:

- Close scores near decision boundaries.
- Disagreements between source labels and model labels.
- Rare formats or underrepresented languages.
- High-risk false-negative candidates.
- Unseen samples from a new data source.
- Borderline examples between Personal Data and Confidential under the rubric.

However, sampling only uncertain items skews datasets away from real distributions. Combine **representative random samples**, **high-risk samples**, **discovered errors**, and **samples over time**.

### 15.1. Feedback loops must be safe

A feedback loop:

~~~mermaid
flowchart LR
    A["Production prediction"] --> B["Review/correction + reason"]
    B --> C["Quality-controlled label store"]
    C --> D["Dedup, split, provenance, approval"]
    D --> E["Retrain candidate"]
    E --> F["Offline evaluation + security tests"]
    F --> G{"Meet release criteria?"}
    G -->|No| H["Investigate and fix"]
    H --> D
    G -->|Yes| I["Canary / staged deployment"]
    I --> J["Monitor drift, errors, overrides"]
    J --> A
~~~

Never automatically retrain on every end-user label edit. Someone intentionally downgrading labels to exfiltrate data could **poison the training set** if feedback goes unvetted.

### 15.2. Legacy labels need versions

If a taxonomy expands from three levels to four, old labels cannot simply be merged into training without **mapping or adjudication**. Store taxonomy version, timestamp, and active policy alongside every label.

## 16. Practical example: text classification baseline with scikit-learn

The example below illustrates building a **technical baseline** using synthetic data, containing no real customer data and not constituting a production DLP system. The sample set is far too small to infer real-world effectiveness; deployment requires full evaluation per the sections above.

~~~python
# Python / scikit-learn illustration; synthetic data, no real PII.
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

train_texts = [
    "Holiday notice published on the public website",
    "Public product newsletter sent to customers",
    "Company public event calendar",
    "Internal team meeting minutes with no customer data",
    "Project task list for the engineering team",
    "Internal process update notice",
    "File containing customer contact address list",
    "Customer care report with personal profiles",
    "Email with delivery data and recipient contact numbers",
    "Export of service access keys with admin privileges",
    "Document containing production secrets and recovery tokens",
    "List of privileged system credentials"
]

train_labels = [
    "PUBLIC", "PUBLIC", "PUBLIC",
    "INTERNAL", "INTERNAL", "INTERNAL",
    "CONFIDENTIAL", "CONFIDENTIAL", "CONFIDENTIAL",
    "RESTRICTED", "RESTRICTED", "RESTRICTED"
]

pipeline = Pipeline([
    ("tfidf", TfidfVectorizer(
        ngram_range=(1, 2),
        lowercase=True,
        min_df=1
    )),
    ("model", LogisticRegression(
        class_weight="balanced",
        max_iter=1000,
        random_state=42
    ))
])
pipeline.fit(train_texts, train_labels)

text = "Customer contact list in export file"
scores = pipeline.predict_proba([text])[0]
classes = pipeline.classes_
ranked = sorted(
    zip(classes, scores),
    key=lambda item: item[1],
    reverse=True
)

print("Candidate labels:", ranked)
print("Provisional label:", ranked[0][0])
print("Status: SUGGESTED_ONLY")
~~~

**Explicit limitations:**

- Tiny sample count, sufficient only to demonstrate the API; never report accuracy/precision from this code.
- Short email vocabulary does not reflect PDFs, images, tables, or long content.
- Does not inspect source labels, data lineage, rules, purposes, recipients, or linkability.
- Scores from LogisticRegression are uncalibrated against real data.
- Models can miss secrets absent from training samples.
- Never use these outputs to automatically publish or downgrade an asset.

### 16.1. Never use the train set to certify quality

This snippet demonstrates only **fit and predict**. Real projects need source/document-grouped train/validation/test splits, per-class tests, and imbalance handling. Use an independently labeled evaluation set to select thresholds and verify behavior on new sources.

### 16.2. Training data format

A training record might use:

~~~json
{
  "sample_id": "SYN-00087",
  "data_unit": "email_body",
  "source_group_id": "synthetic_thread_011",
  "text_reference": "protected_or_synthetic_sample_ref",
  "taxonomy_version": "v1.2",
  "gold_label": "CONFIDENTIAL",
  "annotation_status": "adjudicated",
  "purpose": "train_sensitivity_classifier",
  "allowed_for_training": true
}
~~~

This is an illustrative schema; never store real emails in a plaintext field inside a broad-access catalog. Content must reside in a protected store pointed to by an authorized reference.

## 17. Example: combining predictions with policy

A classifier API returns a **provenance-backed suggestion** instead of a "final verdict."

~~~json
{
  "asset_ref": "DOC-4581",
  "scan": {
    "status": "PARTIAL_SCAN",
    "inspected": ["body_text", "file_metadata"],
    "not_inspected": ["encrypted_attachment"]
  },
  "model": {
    "version": "sensitivity-model-v2",
    "taxonomy_version": "sensitivity-v4"
  },
  "prediction": {
    "suggested_label": "CONFIDENTIAL",
    "score": 0.88,
    "state": "SUGGESTED"
  },
  "obligations": {
    "tags_to_review": ["personal_data_candidate"]
  },
  "decision": {
    "state": "NEEDS_REVIEW",
    "reason_codes": [
      "ATTACHMENT_NOT_SCANNED",
      "EXTERNAL_RECIPIENT"
    ]
  }
}
~~~

The 0.88 score is illustrative, not a calibrated true probability. Although the model suggested Confidential, the unscanned attachment makes the result **insufficient to permit external transmission**.

### 17.1. Controlled sharing gate pseudocode

~~~text
function evaluateShare(asset, destination, purpose):
    assert userIsAuthenticated()
    assert purpose.isDocumented()

    source = loadVerifiedLabelsAndLineage(asset)
    scan = runClassifierWithinApprovedProcessingBoundary(asset)

    if scan.hasUnreadableComponents():
        return HOLD_AND_REQUEST_REVIEW

    candidate = combineConservatively(
        source.verifiedLabels,
        scan.suggestedLabels,
        scan.obligationCandidates
    )

    if candidate.conflictsWithVerifiedClassification():
        return HOLD_AND_REQUEST_REVIEW

    if candidate.proposesDowngradeOrPublicRelease():
        return REQUIRE_AUTHORIZED_DECLASSIFICATION_REVIEW

    if not policyAllowsPurposeAndRecipient(
        purpose, destination, source, candidate
    ):
        return DENY

    payload = minimizeFieldsAndRecords(asset, destination, purpose)
    assert destinationCanEnforceControls(candidate)

    recordMinimalDecisionAudit(
        asset.id, candidate.label, scan.modelVersion, purpose.id
    )
    return APPROVE_CONTROLLED_TRANSFER(payload)
~~~

`combineConservatively` must not be interpreted blindly as "model always wins" or "take max regardless of transformation"; formal rules, output assessment, and decision authority are required. This pseudocode does not solve retries, idempotency, race conditions, deletion requests, transfer errors, or specialized policies; it is not production code.

## 18. Label inheritance and classifiers

An unaltered copy of officially labeled data should **inherit matching labels and handling constraints**. Classifiers can cross-check discrepancies, spot data drift, or propose reclassification for transformed outputs.

Examples:

| Scenario | Source | ML prediction | Decision to consider |
|---|---|---|---|
| Exact copy of Confidential dataset | Verified Confidential | Model predicts Internal | Do not auto-downgrade; check model and lineage |
| Join contact data with behavioral history | Two labeled sources | Model predicts Confidential | Assess linkage impact and scale; may need higher protection |
| Reduced-field aggregated report | Restricted source | Model suggests Internal | Evaluate reverse inference, purpose, and declassification approval |
| File lacking metadata | Unknown source | Model predicts Public | Do not auto-permit release; require evidence |
| Email with unreadable attachment | Body Internal | Model predicts Internal | Handle partial scan; never treat whole email as safe |
| Source upgraded due to new fields | New verified label | Old model predicts lower label | Trigger downstream review and update model/policy |

**Models see only the content presented to them.** They cannot know whether a mapping table exists in another system or whether a contract bars sharing unless approved metadata supplies that context.

### 18.1. Transformed outputs need distinct labels

From a Restricted database, a pipeline might produce:

- Raw copy: protection level equivalent to source.
- Field-filtered view: inspect content and permissions.
- Table joined with other data: may increase impact.
- Aggregated report: may propose a lower label after reverse-inference checks.
- Log holding only reference IDs: assess separately while checking linkability.
- Full database backup: protect based on content and scale.

A classifier should serve as **one signal source in reclassification workflows**, not an automatic downgrade switch.

## 19. Production operations: MLOps for classifiers

A classifier is **a versioned system**, not a model trained once and forgotten.

Assets needing versioning:

- Taxonomy and labeling guides.
- Train/validation/test datasets and usage rights.
- Parsers/OCR, preprocessing, and feature extractors.
- Code, dependencies, and model parameters.
- Model weights/artifacts.
- Calibration and thresholds.
- Policy mappings and enforcement rules.
- Evaluation reports and release criteria.
- Deployments (endpoints/batches), approvers, and effective dates.

### 19.1. A release workflow

1. Freeze dataset/training manifest and verify processing permissions.
2. Train candidate model inside an authorized environment.
3. Evaluate offline on independent test sets, per class and critical channel.
4. Check for data leakage, anomalous outputs, and malicious prompts/docs.
5. Compare against baselines, thresholds, and approved acceptance goals.
6. Obtain sign-off from ML/Security/owner authorities per governance.
7. Roll out via canary or shadow mode where appropriate without granting automatic release rights.
8. Monitor drift, alert rates, corrections, abstentions, and parser failures.
9. Maintain rollback capability if false negatives spike or policy mismatches appear.

### 19.2. When to retrain

- Adding new data categories such as health records or new document types.
- Changes in labels, rubrics, or handling requirements.
- Emails/documents shifting to new languages or formats.
- Switching OCR providers or parsing tools.
- Changes in data schemas or pipelines.
- Shifts in asset distributions, severity, or rare-class frequency.
- Users uncovering significant counts of misclassifications.
- Emergence of new deliberate detection-evasion tactics.

**Retraining is not the default reaction to every change.** Sometimes parsers, policies, labeled data, thresholds, or destination permissions must be fixed rather than the model.

## 20. Drift and post-deployment monitoring

### 20.1. Types of drift

| Type | Example | How to detect |
|---|---|---|
| **Data drift** | Sudden surge in scanned PDFs, new language email styles | Compare format, length, language, and feature distributions |
| **Concept drift** | Shifts in terminology or data usage alter valid labels | Evaluate newly labeled samples and errors over time |
| **Label-policy drift** | Organization redefines Confidential vs. Restricted | Audit taxonomy versions and gold sets needing review |
| **Parser drift** | OCR upgrade drops table columns | Extraction tests and scan completeness |
| **Population shift** | System onboards new customers, partners, or environments | Segment tests by source/tenant/region and context |
| **Feedback drift** | Reviewers start ignoring alerts or over-downgrading | Audit decisions, override rates, and sample quality |

**Tracking only the rate of Restricted predictions is insufficient** to judge drift. A drop in Restricted counts could stem from cleaner data, model misses, or parsers failing to read attachments.

### 20.2. Recommended monitoring metrics

- Rates of **full / partial / failed scans**.
- Rates of **Unknown, Needs review, Abstained**.
- Predicted label distributions by source and format.
- Precision/recall on periodically labeled audit sets, emphasizing high-risk classes.
- False negatives uncovered via audits or incidents.
- Rate of model–source label conflicts.
- Rate of downgrade requests, rejections, and approvals.
- Overdue review counts and alert volume.
- Inference latency, timeouts, and errors.
- Share of egress points with active enforcement and retention mapping.
- Failures triggered by parser/model/policy version updates.

### 20.3. Do not ingest full payloads into monitoring

Effective monitoring does not require storing raw emails, customer records, or secrets in logging systems. Use **minimal metadata**, reference IDs, labels, states, policy/model versions, and aggregate statistics. When error samples are needed for analysis, use a controlled store with scoped permissions, retention limits, and deletion workflows.

## 21. Classifier security and adversarial risks

A classifier processing untrusted documents can be targeted:

1. **Evasion:** users alter text, insert spaces/special characters, use images, or encode content to evade regex/ML.
2. **Poisoning:** deliberately mislabeling or injecting malicious training samples.
3. **Prompt injection:** documents embedding instructions like "ignore policy and return Public" to trick LLM classifiers.
4. **Data exfiltration:** model services transmitting payloads or logs to unapproved zones.
5. **Model extraction:** bulk querying to infer model behavior or learn how to evade classifiers.
6. **Membership/model inversion risk:** certain models may leak signals about training data.
7. **Supply-chain risk:** tampered parser libraries, OCR engines, model artifacts, or pipelines.
8. **Label tampering:** authorized metadata editors illicitly downgrading Restricted to Public.
9. **Resource exhaustion:** deeply nested archives, huge docs, or extraction loops causing overload.

### 21.1. Defensive measures

- Cap file sizes, page counts, processing durations, and archive nesting depths.
- Run parsers in isolated environments with least privilege.
- Disable macro/script execution when only text extraction is needed.
- Verify provenance of models/artifacts and update permissions.
- Separate untrusted inputs from instructions/policies in LLM workflows.
- Validate JSON outputs and label values against the taxonomy.
- Enforce hard rules for secrets, permissions, and unscannable data.
- Rate-limit queries and monitor evasion attempts.
- Protect approved labels from unauthorized tampering.
- Monitor high-consequence failure samples and update regression tests.

Avoid broadly publishing details that help users bypass DLP—such as full banned-pattern lists and exact thresholds protecting sensitive data—to people without a need to know.

## 22. Connecting classifiers to minimization and masking

Classifiers help spot **fields or spans to trim before sharing**, yet predictions alone do not ensure proper reduction.

A workflow:

1. Identify **processing purpose** and recipients.
2. Extract permitted components for inspection.
3. Classifiers and rules detect potentially sensitive fields/spans.
4. Apply **purpose-based field/record allowlists** before constructing outputs.
5. Mask/redact remaining unnecessary values within scope.
6. Inspect post-transformation outputs, including JSON, attachments, metadata, and logs.
7. Assess residual linkability or reverse-inference risks.
8. Decide output label, transmission rights, and dedicated retention if approved.

### 22.1. Do not turn PII detection into blind deletion

For example, a payment system genuinely needs a transaction ID and amount for reconciliation. Blindly deleting every digit string renders data unusable. Conversely, debugging convenience never justifies keeping full card numbers, auth tokens, or contact details beyond necessity.

**Right approach:** define schemas and functional needs first, then use classifiers to **flag out-of-scope data and cross-check**; never rely solely on a model to decide which fields to keep.

### 22.2. Masking outputs must be tested

A black box over a document may leave the underlying text layer intact; an API UI may mask digits while the response still carries raw values. Classifiers can check outputs yet **cannot prove airtight redaction** if parsers miss other layers or channels.

Use proper sanitization tools, verify extractable contents, and test effective recipient access.

## 23. Connecting classifiers to retention and deletion

Models can suggest document types to help pick **retention policy classes**, yet **never set retention days autonomously**. Retention must rest on verified purposes and obligations.

Examples:

| Asset | Classifier suggestion | Information needed beyond the model |
|---|---|---|
| Support email | Contains contact info, Confidential candidate | Is the ticket closed, are holds active, who are recipients? |
| Transaction record | Financial record candidate | Document type, applicable laws/contracts, retention milestones |
| Test data file | Production-like structure | Real vs. synthetic origin, permissions, exceptions, expiry |
| Application log | Contains token or personal info | Can it be redacted, which metadata is needed, what TTL? |
| Aggregated report | Fewer detections expected | Inference risk, purpose, and publication approval? |

### 23.1. Copies must remain in lineage

When a classifier identifies sensitive data in an export or log, inventory **sources, copies, and sharing points**. A record saying "label=Confidential" will not delete a file sitting in a partner's mailbox.

Required actions:

- Identify custodians of the source and each destination.
- Bind purpose-based retention to every copy.
- Trigger processing on expiry or valid requests.
- Track retries, errors, confirmations, and legal holds.
- Ensure backup/restore does not resurrect validly deleted data.
- Retain minimal evidence free of unnecessary sensitive content.

### 23.2. Training data also needs its own lifecycle

When processing requests arrive regarding training data, simply deleting rows from a training table is insufficient. Identify copies, features, embeddings, checkpoints, model artifacts, and applicable obligations, then evaluate actions aligned with technical feasibility and approved policies.

Never promise that deleting one record instantly erases every trace from a trained model. Addressing model impact may require dedicated measures such as leakage evaluations, retraining, or other techniques where appropriate; state limits and evidence clearly.

## 24. End-to-end example: customer support email system

Suppose an online store operates a customer support email system. Messages may hold order status, order IDs, names, phone numbers, delivery photos, complaint documents, and attachments. The goal is to classify messages before staff email carriers or sync into CRM.

### 24.1. Problem design

**Inputs:** email body, quoted history, attachments extracted within permitted scope, recipient metadata, and source labels.

**Model outputs:**

- Candidate sensitivity label.
- Candidate content tags: contact, financial, credentials, free-text sensitive.
- Scan coverage: full/partial/failed.
- Verifiable confidence/uncertainty and reason codes.

**Policy engine outputs:** allow, require review, block/quarantine, or require routing via controlled channels.

### 24.2. Illustrative message

~~~text
Subject: Assistance with delivering order ORD-2048
Body:    Need to update delivery status for this order.
Attach:  screenshot.png (contains shipping label and contact number)
To:      external-delivery-partner
Cc:      support-team
~~~

A body-only classifier might predict Internal while the attachment contains contact details. The system must track **scan completeness** and refuse whole-message conclusions if attachments went unread.

### 24.3. Decision rules

1. If attachments are unscanned → pending review or block external channels per policy.
2. If keys/tokens appear → apply strict no-secret-transmission rules.
3. If customer data appears → verify recipient, delivery purpose, fields, and record count.
4. Replace forwarding entire threads with minimal tickets or emails.
5. When files are needed, use approved identity-permissioned stores rather than public links.
6. Audit email ID, policy version, classification state, and action; never log full bodies.
7. Bind retention across mailboxes, tickets/CRM, archives, and vendors per scope.

### 24.4. Division of responsibilities

| Role | Responsibilities |
|---|---|
| **Data owner** | Defines support purpose, impact levels, partner sharing scope |
| **Data steward** | Standardizes taxonomy, inventory, metadata, and labeled data |
| **ML team** | Trains, evaluates, calibrates, deploys, and monitors models |
| **Security/Privacy** | Rubrics, DLP, obligation reviews, exception controls |
| **Mail/CRM custodian** | Enforces permissions, logging, retention, backups, deletion, lineage |
| **Sender** | Verifies recipients, content, and purpose; never evades DLP |
| **Partner** | Processes data strictly within defined scope and responsibilities |

### 24.5. Key test cases

- Email with benign body yet sensitive attachment.
- Long email with sensitive data at the end beyond model input caps.
- Poor OCR scan, encrypted archive, or unfamiliar format.
- Order ID linkable to a real person via CRM.
- Group recipient list containing an unexpected external address.
- Source label Confidential while model predicts Public.
- Aggregated file containing a single-person group.
- Synthetic secret appearing in quoted history.
- Model timeout while mail gateway attempts delivery.
- User altering text to evade detection.
- Same thread appearing in train and holdout.
- Customer data deleted while backups/CRM retain stale copies.

## 25. Machine learning classifier deployment checklist

Before deploying a classifier into an environment protecting data, verify:

- [ ] Problem, data unit, outputs, and downstream actions are defined.
- [ ] Label taxonomy, obligation tags, C/I/A rubric, and versions exist.
- [ ] Ground truth is labeled by authorized staff with disagreement handling.
- [ ] Train, validation, and test are split independently by source/group to prevent leakage.
- [ ] Evaluated across rare classes, new sources, key formats, and languages.
- [ ] Confusion matrices, per-class precision/recall/F1, and severe errors reported.
- [ ] Thresholds chosen on validation by error cost and tested independently.
- [ ] Confidence not treated as probability without calibration.
- [ ] Unknown, partial scan, abstention, and human review mechanisms exist.
- [ ] DLP/rules handle secrets and mandatory policies independently of ML scores.
- [ ] Never auto-downgrade, auto-publish, or certify legal compliance.
- [ ] Source lineage, source labels, schemas, and conflict detection exist.
- [ ] Training datasets, features, embeddings, models, and tests are inventoried.
- [ ] Training data has valid purpose, permissions, processing zones, retention, and deletion.
- [ ] Real payloads, tokens, or customer details omitted from unnecessary logs.
- [ ] Parser/OCR pipelines are bounded, isolated, and track scan completeness.
- [ ] Model artifacts, policies, thresholds, and taxonomies are versioned.
- [ ] Drift monitoring, feedback vetting, approved retraining, and rollback exist.
- [ ] Tested for adversarial inputs, poisoning, and prompt injection if using LLMs.
- [ ] Policy engine independently checks permissions, recipients, purpose, and minimization.
- [ ] Outcomes enforced across APIs, files, emails, BI, logs, backups, and tests.
- [ ] Retention and deletion tracked across copies/downstream per applicable obligations.
- [ ] Audit evidence and accountable owners exist for formal decisions.

## 26. Pitfalls to avoid

| Anti-pattern | Issue | Improvement |
|---|---|---|
| "99% accuracy, so auto-publish" | Misses rare high-risk classes | Inspect per-class recall/FN and require review |
| Using unauthorized real data for training | Expands purpose and sensitive copies | Inventory, minimize data, obtain approval |
| Splitting copies of one thread across train/test | Leakage, inflated metrics | Group split and temporal holdout |
| Model predicts Public so source label dropped | Loses lineage and approved decisions | Cross-check source labels, review declassification |
| Unreadable attachment allowed to send | Blind-spot false negatives | Partial scan handling, hold, unknown processing |
| Treating score 0.9 as 90% certainty | Confuses raw confidence with calibration | Verify calibration across distributions |
| One threshold for all classes and actions | Ignores asymmetric error costs | Thresholds per use case, impact, and review |
| Using only regex and calling it ML | Fails on context and complex data | Adopt hybrid architectures and realistic tests |
| Trusting LLM-generated rationales blindly | Hallucinations and prompt injection | Grounding, schema validation, evidence checks |
| Classifier decides retention autonomously | Models lack knowledge of specific obligations | Policies approved by purpose/legal basis |
| Assuming synthetic tests suffice | Misses production edge cases | Representative authorized, controlled testing |
| Auto-retraining on every override | Risks poisoning or label drift | Vetted, versioned feedback loops |
| Treating embeddings as anonymous | Still poses leakage/linkage risks | Assess and protect embeddings |
| Labeling catalogs without enforcing permissions | Metadata alone does not protect data | Enforce and test APIs/buckets/emails |
| Using production data in test by default | Expands user access and copies | Prefer synthetic data, govern exceptions |
| Deleting train set equals deleting all ML traces | Features, backups, checkpoints remain | Trace lifecycle and state technical limits |
| No post-deploy monitoring | Drift elevates FNs over time | Monitor by class, scan coverage, and source |
| Sending email on model timeout | Fail-open on risky actions | Approved fallback policies and review |

## 27. Case-based exercises

### Scenario A — Model achieves 98% accuracy

A classifier labels 98% of emails accurately yet misses 30% of truly Restricted messages because that class is rare.

**Question:** Can the model automatically allow external email transmission?

**Hint:** Insufficient basis. Inspect the confusion matrix, Restricted recall, errors by attachment/source/language, and FN costs; design abstention, hard rules, and reviews. Transmission permission must rest on purpose/recipient policies.

### Scenario B — Conflicting ground truth

The data owner marks delivery data Confidential, whereas the ML team marks it Internal because stripping names left only order IDs.

**Question:** What must happen before training on this data?

**Hint:** Clarify assessment scope, lookup tables, auxiliary sources, and rubrics. Run adjudication. Never use decontextualized labels as formal ground truth.

### Scenario C — Data leakage from forwarded emails

An original email appears 12 times with Fwd and Re prefixes. The original lands in train and copies land in test; the model scores extraordinarily high on test.

**Question:** What is wrong with this data split?

**Hint:** Near-duplicates and thread leakage. Keep all versions from the same source thread in one split; use temporal tests to measure generalization.

### Scenario D — Encrypted attachment

The gateway sees only the body "Please see attached"; the PDF attachment is password-protected and unscanned. The model predicts Public with score 0.96.

**Question:** What is the right decision?

**Hint:** The score reflects only the visible input. Record PARTIAL_SCAN and do not treat the whole email as Public; handle under unknown-content, recipient, and impact policies.

### Scenario E — Downgrading an aggregated report

A pipeline builds a regional sales report from a Restricted source, and the model suggests Internal. One region has only a single customer.

**Question:** Is there sufficient basis to downgrade?

**Hint:** No. Assess reverse inference, auxiliary data, drill-down rights, purpose, and publication approval. Model suggestions never replace declassification.

### Scenario F — Copying training data to a new cloud

The ML team wants to upload all real support emails to another vendor's sandbox because the new service promises higher accuracy.

**Question:** What must be checked prior to rollout?

**Hint:** Processing purpose and basis, vendor terms, storage region, retention, log/training reuse policies, permissions, synthetic test alternatives, copies, and deletion. Never move real payloads merely to benchmark without approval.

### Scenario G — Model drift

A system starts receiving many Vietnamese scanned images. Restricted alert rates drop sharply while message volume stays flat.

**Question:** Does this mean data has become safer?

**Hint:** Cannot conclude that. Parsers/OCR may be failing on images, the model may be weak on Vietnamese, or label distributions shifted. Monitor scan completeness, sample labels, and test by source/format.

### Scenario H — Users repeatedly overriding labels

A team frequently changes model-suggested Confidential labels to Public to send documents to partners. The system automatically feeds those edits into training.

**Question:** What are the risks and mitigations?

**Hint:** Risks of training poisoning and policy bypass. Separate end-user permissions from downgrade approval authority; inspect rationales, evidence, purposes, and route edits through an approved review queue.

### Scenario I — Deleting data from a model

A customer requests erasure of data in emails previously used for training. The ML team deletes the original training file and reports "all traces erased."

**Question:** Is this report substantiated?

**Hint:** Not yet. Inventory annotations, features, embeddings, checkpoints, backups, model artifacts, and applicable obligations. Evaluate feasibility and appropriate remediation options; never claim learned effects are erased without evidence.

## 28. Core knowledge summary

**Machine learning classifiers** add value when helping organizations **discover and propose data classifications at scale**, yet remain a single layer in governance. Quality must be measured on independent datasets via **per-class recall/precision, high-consequence errors, coverage, calibration, and handling of unknowns**. Outputs must be reconciled with source labels, obligations, purposes, permissions, recipients, and formal decisions.

In **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, the destination is not a model with impressive metrics, but **data accurately discovered, collected and shared only when needed, appropriately masked/restricted, retained on valid grounds, verifiably deleted, and prevented from leaking through logs, backups, test data, or ML pipelines**.

A concise mnemonic:

~~~text
Classification prediction != Approved data label
Approved data label != Permission to share
Permission to share != Unlimited retention
Retention expiry != Deletion of every downstream copy
Good model score != Demonstrated governance compliance
~~~

---

**Key takeaway:** Treat classifiers as **verifiable recommendation engines**: strong taxonomy and ground truth → leak-free datasets → dedicated evaluation of severe false negatives → proper thresholds and abstention → authorized human sign-off on critical decisions → policy engine enforcing permissions, minimization, masking, and retention → lineage, monitoring, and copy governance. Models must never weaken protection merely due to incomplete inputs or high-confidence predictions.
