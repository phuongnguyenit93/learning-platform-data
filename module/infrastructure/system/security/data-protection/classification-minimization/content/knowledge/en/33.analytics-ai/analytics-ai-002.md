# Feature minimization: Using only necessary features in Analytics and AI

A data team builds a model to predict customer **appointment no-show risk** so reminders can be sent at the right time. The input table contains over 100 columns: appointment status, booking lead time, reschedule count, email, full name, phone number, address, support notes, device, advertising identifier, access logs, and fields with unknown purposes. The team decides to load everything into the feature store because “the model will automatically pick the important features.” The model may run, yet excess data has already been copied into ETL, training snapshots, notebooks, experiment trackers, online serving, logs, and backups. **Low model importance does not erase the redundant copies already created.**

**Feature minimization** in Analytics and AI is the practice of **identifying, creating, storing, and using only those features that are necessary, appropriate, and proportionate to an approved analytics or modeling purpose**, while controlling the risks of identification, linkage, inference, bias, data leakage, and the lifecycle of both source data and derived features. It is not merely a trick to reduce column counts to speed up machine learning.

This lesson belongs to the **Analytics and AI** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module scope covers designing data classification and minimization policies from inventory, sensitivity labels, purpose, and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle. Feature minimization brings those principles into **data warehouses, feature engineering, feature stores, training, evaluation, deployment, and AI monitoring**. There are no additional academic notes in SPECIAL_NOTE.

After this lesson, learners can:

- Distinguish **feature minimization, feature selection, dimensionality reduction, data minimization, model compression, privacy enhancement, and data leakage prevention**.
- Establish a **purpose-bound feature contract**: goal, basis/authority, subjects, sources, fields, transformations, recipients, retention, owner, and environment.
- Identify **direct PII, quasi-identifiers, proxy features, high-cardinality identifiers, free text, embeddings, and inferred attributes**.
- Use **baselines, ablation, permutation importance, redundancy analysis, model utility, fairness, robustness, and privacy risk** to justify a feature set.
- Prevent **target leakage, future-data leakage, train–test contamination, cross-tenant leakage, and online/offline skew**.
- Design a **feature store** with offline/online allowlists, point-in-time correctness, owners, versions, TTLs, ACLs, and deletion propagation.
- Evaluate the risks of **aggregation, hashing, tokenization, generalization, differential privacy, and representation learning**, avoiding calling them anonymous without proof.
- Write policy YAML, SQL, Python, Java/Spring Boot, JSON, and Mermaid for minimization pipelines.
- Build test matrices, runbooks, KPIs, and checklists to decide whether a new feature may enter production.

> **Scope note:** Examples focus on a booking and customer-support system and are for educational purposes only. Rules regarding processing basis, sensitive data, retention periods, data subject rights, and using protected attributes for fairness evaluation depend on the organization's legal, contractual, policy, and jurisdictional context. There is no universal “allowed feature list” or retention period for every model.

## 1. What is a feature and why minimize it?

In a prediction problem, a **feature** is a variable or representation used as input to an analysis or model. A feature can be a direct field, a transformation, or a learned vector from complex data.

Example for predicting appointment no-show likelihood:

| Candidate feature | Type | Potential business value | Risk |
|---|---|---|---|
| Time from booking to appointment | Derived numeric | May aid prediction | Needs time/precision bound |
| Number of reschedules before prediction time | Derived count | May correlate with booking behavior | Requires proper point-in-time |
| Appointment time bucket | Time bucket | May correlate with attendance | No need for finer timestamp |
| Valid confirmation status | Categorical | Business signal | Avoid post-prediction statuses |
| Full email | Direct identifier | Usually unneeded for prediction | Direct identification, high-cardinality |
| Phone number | Direct identifier | Usually unneeded | Unnecessary PII exposure |
| Free-text support notes | Unstructured | May carry signal | Hidden PII and sensitive details |
| Detailed street address | High-resolution location | May act as sensitive proxy | Re-identification, fairness |
| Advertising/device ID | Persistent cross-context ID | Not suitable by default | Cross-context tracking/linkage |
| Appointment ID | Reference | Needed for internal join/tracing | Should not be passed as model feature |
| Aggregated reschedule history | Aggregate/history | Potentially useful | Needs cohort/cutoff bounds |
| Observed no-show outcome label | Target label | Needed as training label | Must never enter input before prediction |

### 1.1. The first question is not “which feature increases AUC?”

Before running a model, ask:

1. What is the exact approved **purpose**?
2. Which **decision** uses the output, and does it affect users?
3. When is **prediction time**?
4. Which **data sources** are truly required to fulfill that purpose?
5. Does the **feature expose or infer sensitive data**?
6. Is there a **coarser** variable that preserves sufficient utility?
7. Does the feature create **copies/retention beyond purpose** in training, serving, and logs?
8. **Who approves, operates, tests, and deletes** this feature?

A feature that slightly improves a model **does not by itself create a valid basis to collect or process it**.

## 2. Distinguishing concepts often conflated

| Concept | Primary goal | Cannot replace |
|---|---|---|
| **Data minimization** | Limit data collection/processing to purpose | Not just dropping columns during training |
| **Feature minimization** | Select analytics/AI inputs that are sufficient, purpose-aligned, low-risk | Not just optimizing one metric |
| **Feature selection** | Choose predictor subset statistically/by model | Does not assess rights or retention |
| **Feature engineering** | Create predictive transformations | Can create sensitive inferred data |
| **Dimensionality reduction** | Compress representations into fewer dimensions | Does not automatically anonymize |
| **Model pruning/quantization** | Reduce model size/compute | Does not delete training data |
| **Pseudonymization** | Replace direct ID with another code | Does not automatically become anonymous |
| **Aggregation** | Summarize multiple records | Can infer individuals in small groups |
| **Anonymization** | Eliminate identifiability under evaluation criteria | Requires context verification, not just hashing |
| **Differential privacy** | Mathematically defined privacy guarantee per configuration | No guarantee from adding arbitrary noise |
| **Fairness review** | Check adverse impacts across groups | Not automatically achieved by dropping protected attributes |
| **Leakage prevention** | Avoid info unavailable at inference or target/test contamination | Not identical to privacy minimization |

### 2.1. Fewer dimensions does not mean less personal data

A 64-dimensional embedding vector from customer notes has fewer dimensions than the raw text, yet can still encode identifying or sensitive information. Never conclude **“64 features are lower risk than 100 columns”** merely because dimensionality is smaller.

### 2.2. Selection based on model importance is insufficient

A feature with very high importance that uses personal addresses beyond purpose is still not automatically valid. Conversely, a sensitive variable may need processing **in a separate, authorized fairness-testing environment**, even if it is disallowed in the inference feature set. Each use case requires its own scope decision.

## 3. Purpose first, features second

For example: **“Predict no-shows to select an approved reminder send time”** differs from **“Build a customer behavioral profile for use across multiple other products.”**

A purpose registry should describe:

- **Use-case ID/version** and business owner.
- Specific decision, prediction target, and affected subjects.
- Prediction horizon and expected impact.
- Permitted data/feature classes.
- Prohibited data or data requiring review.
- Training/inference/monitoring environments.
- Recipients/model providers or processors.
- Utility, privacy, fairness, and security criteria.
- Retention for raw, derived, snapshots, model artifacts, and logs.
- Correction/deletion/withdrawal mechanisms where applicable.
- Reviewers and changes requiring approval.

### 3.1. Purpose creep happens through feature reuse

A feature originally built for **appointment reminders** is not by default permitted for **customer scoring, sales, insurance, or profiling**. A feature store makes technical reuse convenient, but **reusability** is not **reuse authorization**.

### 3.2. Decision-bound contracts

A good feature contract does more than list column name and type. It specifies “what it may be used for,” “what it must not be used for,” and “who is authorized to use it at runtime.”

For example, a valid feature may be **days_until_appointment_bucket** for the reminder job—not full email, raw address, or cross-context advertising tokens.

## 4. Mapping features from source to model

~~~mermaid
flowchart TD
    A["Business purpose + approved scope"] --> B["Data/source catalog"]
    B --> C["Allowlisted fields + classification"]
    C --> D["Feature transformations + provenance"]
    D --> E["Offline feature dataset"]
    D --> F["Online feature store"]
    E --> G["Training snapshots + experiments"]
    G --> H["Model artifact + version"]
    F --> I["Inference service"]
    H --> I
    I --> J["Authorized action/decision"]
    I --> K["Monitoring + safe telemetry"]
    D --> L["Feature registry: owner, retention, lineage"]
    G --> L
    F --> L
    K --> L
    M["Source correction/delete/purpose expiry"] --> N["Propagate cleanup/retraining review"]
    N --> E
    N --> F
    N --> G
    N --> K
~~~

### 4.1. Copies that do not appear in the feature list

Data sources may be copied into:

- ETL scratch/staging tables.
- Parquet/CSV training exports.
- Notebook local files and test datasets.
- Feature caches and online/offline stores.
- Experiment artifacts and model evaluation reports.
- Hyperparameter search caches/checkpoints.
- Model serving request/response logs.
- BI dashboards and preview data samples.
- Backups/snapshots.
- Vendor APIs/model providers.
- RAG OCR/chunks/embeddings/prompt caches.

It is **insufficient** if the final model uses only 12 features while all 100 raw columns persist in every training snapshot.

### 4.2. Feature data lineage

Each feature should track:

~~~text
approved_source -> field(s) -> transformations -> feature version
    -> offline materialization
    -> training dataset/model versions
    -> online materialization/inference consumers
    -> logs/exports/backup/providers
~~~

If a feature is prohibited or its purpose ends, lineage helps identify which copies must be handled. One cannot simply drop a column in model code and claim data was removed from the system.

## 5. Feature inventory: minimum governance schema

| Metadata | Meaning |
|---|---|
| **feature_id/version** | Stable identifier and representation version |
| **approved_use_case_ref** | Specific purpose/decision |
| **source_asset_refs** | Sources and field lineage |
| **source_classification** | Source sensitivity level |
| **derived_classification** | Sensitivity assessment of the feature |
| **transformation_ref** | Creation logic and code version |
| **entity_key_ref** | Join key (potentially linkable data) |
| **time semantics** | Event time, availability time, freshness, cutoff |
| **owner/steward/custodian** | Who approves and is accountable |
| **allowed_consumers** | Training, online inference, analytics use cases |
| **data_categories** | PII, location, support text, inferred attributes |
| **privacy_risk_ref** | Proxy/re-identification assessment results |
| **fairness_review_ref** | Cross-group impact review results if needed |
| **utility_evidence_ref** | Baseline/ablation/version |
| **retention_policy_ref** | TTL, end trigger, data lifecycle |
| **deletion_propagation_ref** | How source changes/deletions are handled |
| **monitoring_policy_ref** | Drift, schema, lineage, leakage |
| **approval/version/status** | PROPOSED, APPROVED, REJECTED, RETIRED |
| **exception_ref** | Authorized holds/exceptions |

### 5.1. Different stores require different owners

The feature business owner approves business meaning, the data owner verifies purpose, privacy/security verify appropriateness, the ML team builds and tests, and the platform team manages offline/online stores. **A notebook author does not hold unilateral authority to use every source field.**

### 5.2. Registries should not hold raw values

Feature registries should store metadata and references, not paste real emails or tickets into descriptions. Especially avoid recording sensitive sample values in schema docs or pull requests.

## 6. Risk classification: direct identifiers, quasi-identifiers, and proxies

### 6.1. Direct identifiers

Names, emails, phone numbers, identity documents, account numbers, or identifying tokens are rarely needed as features for predictive tasks. They may be needed for **internal authorized joins/scoping**, but separate the **entity key** role from **model input**.

### 6.2. Quasi-identifiers

Certain fields look harmless individually yet can re-identify when combined:

- Appointment timestamps precise to the second.
- Highly detailed locations.
- Rare device/browser combinations.
- Birthdate to the day, rare occupations.
- Small facility codes, sparsely populated areas.
- Rare high-cardinality categories.

Risk must be assessed in the **context of the dataset and combinable external data**, not merely by running an email regex.

### 6.3. Proxy features

A feature not explicitly recording a sensitive attribute can still reflect it: granular postal codes, browsing history, language, region, device type, or prior handling outcomes. Proxy risk depends on data and purpose; **removing a protected attribute column from training does not automatically remove bias**.

### 6.4. Inferred attributes

A model can infer sensitive information from behavior or content. **Inferred features also require classification, purpose, and permission review**, never assumed less sensitive simply because they were not provided directly by the user.

## 7. Reducing granularity properly

| Original feature | Candidate alternative | What must be verified |
|---|---|---|
| Full email | Do not use as input; server-only lookup reference | Is a join needed or prediction only? |
| Exact timestamp | Time bucket/day-of-week per purpose | Does it overly degrade utility? |
| Detailed address | Larger region or omit | Proxy/fairness/re-identification |
| Raw free-text note | Error category or reviewed summary | PII leakage/semantic bias? |
| Device fingerprint | Do not collect if unnecessary | No cross-context tracking |
| Full customer history | Bounded count within time window | Point-in-time/rare events |
| Raw visit events | Aggregated over reasonable intervals | Small groups and timing leakage |
| Exact date of birth | Omit or permitted bucket | Sensitive/proxy impact |
| Long-lived booking ID | Job-only opaque key outside model vector | Not linked outside purpose |
| Full URL with query string | Route template + code | Queries containing identifiers/tokens |
| Raw chat transcript | Verified intent/error class | Inferred sensitive info |
| 10 years of transactions | Shortest window needed for utility | Backtesting and purpose |

### 7.1. Generalization does not always make data safe

Time bucketing, truncation, and group-by reduce granularity, yet combinations of multiple fields can still re-identify. A group containing a single person can disclose data even when identities are removed. Evaluate **linkability, group size, auxiliary information, and output disclosure**.

### 7.2. Do not keep excessive precision “just in case”

Select data granularity based on purpose. If prediction is needed only at the day level, storing minute/second timestamps or detailed GPS in training snapshots exceeds necessity.

### 7.3. Do not automatically downgrade classification after transformation

Hashing, tokenization, embeddings, and aggregation reduce risk only under specific conditions. Output classification must follow assessment results, not function names.

## 8. Build a minimal baseline before testing extra features

A practical workflow:

1. Document purpose, target, prediction time, and the decision using the output.
2. Exclude clearly out-of-scope fields prior to data exploration.
3. Select a **minimal baseline** from explainable business features.
4. Evaluate on an appropriate split (time/entity/tenant).
5. Measure utility, calibration, and fairness/robustness where relevant.
6. Propose new features with **incremental justification**.
7. Weigh incremental gains against **privacy/security/retention/operational cost**.
8. Publish only approved features; retire those no longer needed.
9. Verify online/serving uses the exact same allowlist.
10. Reconcile raw data copies in offline/experiment artifacts.

### 8.1. There is no universal “AUC gain threshold”

A tiny test-set improvement does not justify feeding emails/addresses/notes into a model. Weigh **statistical certainty, real business utility, risk, fairness, and processing conditions**. Only select features from **a set already valid for the purpose**.

### 8.2. Do not use the test set to try and pick hundreds of features

Repeatedly selecting features based on holdout/test metrics destroys test independence. Feature selection, scaler fitting, and hyperparameter tuning must occur **within training/cross-validation data**, keeping the final test set for honest evaluation.

### 8.3. Define multi-dimensional utility

Beyond AUC/accuracy, consider:

- Precision/recall at the operational threshold.
- Calibration (whether predicted probabilities match empirical rates).
- False positives/false negatives by business impact.
- Serving latency and availability.
- Drift and robustness over time.
- Feature store operational cost.
- Fairness/bias risks where appropriate.
- Privacy exposure and number of retained copies.
- Explainability/auditability and safe actionability.

An 8-feature model with sufficient accuracy, low risk, and easy operations can beat an 80-feature model when incremental value is disproportionate.

## 9. Feature evaluation methods: pros and cons

| Method | Helps answer | Limitations |
|---|---|---|
| Domain review | Does the variable fit purpose and causal story? | Requires domain experts and evidence |
| Ablation test | How much does utility drop if a feature/group is removed? | Interactions make results depend on feature set |
| Permutation importance | How much does the model rely on the feature on eval data? | Correlation and data distribution can distort |
| L1/Lasso regularization | Encourages sparse coefficients | Suits only certain models/assumptions |
| Sequential feature selection | Finds subsets by metric | Compute-heavy, prone to overfit if evaluated poorly |
| Mutual information | Statistical relationship with target | Does not prove causality/authorization |
| Correlation/redundancy | Detects redundant variables | Non-linearities and interactions may be missed |
| SHAP/explainability | Explains contributions in a given model | Does not replace privacy/legal purpose review |
| Causal/temporal reasoning | Detects future-only/label leakage | Requires business understanding |
| Privacy threat assessment | Linkability, reconstruction, misuse | Hard to capture in a single number |
| Fairness assessment | Disparate error/performance | Needs appropriate data/authority to assess |
| Cost/latency evaluation | System efficiency | Does not prove data safety |

### 9.1. Permutation importance is not an absolute measure of necessity

When two features correlate strongly, permuting one can yield low importance because the other supplies similar information. Do not conclude a feature is wholly useless across all models; evaluate **feature groups and controlled ablations**.

### 9.2. SHAP does not prove a feature is permitted

An explanation may show how a model used an address or behavior; it creates neither purpose nor authority. Explanations/logs also risk disclosing data, so outputs must be controlled.

### 9.3. Selection results are version-dependent

When models, samples, distributions, or decision policies change, features need re-review. A selection from last year is not automatically valid for a new model/purpose.

## 10. Do not mix labels, future data, and test data

**Data leakage** in machine learning means using information unavailable at prediction time or introduced by evaluation methodology; it is distinct from, though related to, **privacy leakage**.

### 10.1. Target leakage

For instance, predicting appointment no-show 24 hours ahead using:

- Final attendance status.
- A “no-show” label updated after the appointment.
- Payment reversals occurring only after the event.
- Support resolution notes written after a customer failed to appear.
- Retry/cancel statuses updated in the future.

Even with very high metrics, the model is invalid at inference time.

### 10.2. Point-in-time correctness

Every feature must be computed from events that **existed and were available before the prediction cutoff**, accounting for event time, ingestion/availability time, and late arrivals.

~~~text
prediction_cutoff = appointment_start - approved_reminder_lead
feature_event_time <= prediction_cutoff
feature_available_at <= prediction_cutoff
target_label_time > prediction_cutoff
~~~

These conditions are illustrative: some features have subtler semantics requiring exact governance. Never use backfilled features while pretending they were available at decision time.

### 10.3. Cross-entity and cross-tenant leakage

If a customer's records appear in both train and test across multiple appointments, results may be overly optimistic. In multi-tenant systems, joins lacking tenant constraints can leak other tenants' data. Choose appropriate time/entity/group splits and **enforce tenant authorization at source**.

### 10.4. Train–test contamination

Fitting scalers, imputers, encoders, or feature selectors on the entire dataset **before splitting** leaks test distribution info into training. Use pipelines fit strictly on training folds, keeping the final test set independent.

## 11. Proxy features, fairness, and privacy

### 11.1. Removing protected attributes does not guarantee bias removal

If address, device, or interaction history strongly correlates with a protected group, the model can still yield disparate outcomes. Conduct **group evaluation under proper authority and apply appropriate bias mitigations**, rather than merely dropping one column.

### 11.2. Avoid unconditionally collecting extra sensitive data “to measure fairness”

A fairness audit may require group information, yet collecting/processing it needs its own **purpose, authority, security, reviewer group, and retention**. Do not assume the training team may access all user attributes.

### 11.3. Fairness vs. utility is not a simple optimization

A feature might improve overall accuracy while increasing false negatives in an under-represented group. Evaluate impact by decision, subgroup size, and statistical significance; do not publish statistics on tiny groups that expose individuals.

### 11.4. Avoid uncontrolled automated decision-making

If a model serves decisions significantly impacting rights/interests, evaluate governance/human oversight and applicable obligations in context, rather than treating feature minimization as the sole solution.

## 12. Offline and online feature stores: minimization must be consistent

A feature store typically serves two paths:

- **Offline:** building training datasets, backtesting, batch analytics.
- **Online:** serving near-real-time features for inference.

A feature prohibited from online inference is not automatically permitted to be copied into offline analytics “for convenience,” and vice versa. Specify **purpose, consumer, source, version, and retention** per environment.

### 12.1. Feature store governance model

~~~mermaid
flowchart TD
    A["Trusted source + verified tenant scope"] --> B["Field-level allowlist"]
    B --> C["Point-in-time feature transformations"]
    C --> D["Feature registry + approval/version"]
    D --> E["Offline store: scoped history"]
    D --> F["Online store: bounded current values"]
    E --> G["Approved training jobs"]
    F --> H["Approved inference service"]
    G --> I["Model artifact + model card"]
    I --> H
    H --> J["Decision/service action"]
    G --> K["Minimal experiment metadata"]
    H --> L["Safe inference telemetry"]
    M["Source correction / deletion / purpose change"] --> N["Feature lineage review"]
    N --> E
    N --> F
    N --> G
    N --> K
    N --> L
~~~

### 12.2. Feature materialization is not sharing authorization

A precomputed feature table can contain millions of rows linked to individuals even with only a few numeric columns. It still requires:

- **Entity authorization** and tenant isolation.
- Feature access by use case/role.
- Separate training vs. serving consumer allowlists.
- TTL and freshness aligned to purpose.
- Accurate event-time and availability-time.
- Source/transform/model versions.
- Reconciliation on source correction/deletion.
- No logging of raw online feature vectors unless required.

### 12.3. Choosing safe entity keys

A join key can be an **internal surrogate ID** separated from the input vector; yet it can still link back to a user. Restrict key space, lookup permissions, out-of-purpose joins, and retention. Do not allow public export of entity keys merely because “email was replaced with a UUID.”

### 12.4. Feature views can leak data via names and metadata

Feature names like **is_vulnerable_customer** or **sensitive_issue_count** can themselves disclose inferred information. Data catalogs, dashboards, schema logs, and experiment tags also require access controls.

### 12.5. Train–serve skew

If offline uses exact timestamps while online uses buckets, the model can suffer skew. Good architecture shares an **approved transformation specification** across both paths without retaining extra raw fields just to compensate for inconsistencies.

## 13. Data reduction in Analytics and BI

Feature minimization is not limited to supervised ML. Dashboards, segmentation, and aggregates also select **features, group-by dimensions, and metrics**.

### 13.1. Does analytics need individual-level rows?

If a product owner needs **monthly booking counts by status**, the appropriate query aggregates at a controlled source, rather than pulling all emails/customer notes into BI and dropping columns before rendering.

| Business question | Minimum inputs to consider | Data that should not transfer if unneeded |
|---|---|---|
| Completed bookings per month | Month, status, count | Email/phone/full notes |
| System usage by hour | Hour bucket, event count | Full IP, session replay |
| Cancellation rate | Status, approved time window | Raw address |
| API errors by version | Route template, status code, version | Bearer token, raw query |
| Reminder effectiveness | Cohort/experiment bucket, eligible event | Full recipient list in dashboard |
| Search performance | Query category/latency aggregate | Raw prompts and full queries containing PII |

### 13.2. Group size and inference effects

A table grouped by **day + small clinic + rare event type** can have a single-person group. Even without showing email, someone with external knowledge can identify them. Consider group-size thresholds, suppression/combining categories, or privacy-preserving query controls **per policy and threat model**.

### 13.3. Dashboard filters are also feature disclosure

A dashboard displaying aggregates yet allowing filtering across dozens of detailed variables enables **differencing attacks**: comparing group totals with and without a single individual. Evaluate query combinations, rate limits, query history, thresholds, and output policy—not just source-table protection.

### 13.4. Small groups are not the only case

Even large groups can reveal rare values or be combined with public data. No single threshold `k` proves anonymity for all analyses.

## 14. Feature transformations and privacy-enhancing methods

### 14.1. Truncation, bucketing, and normalization

- **Bucketing** replaces precise values with intervals.
- **Truncation** drops unneeded precision, e.g., keeping only date from timestamp.
- **Normalization/standardization** rescales values; it does **not** remove identifying information.
- **Feature hashing** maps categories into buckets; it does not anonymize or remove linkability.
- **Tokenization/pseudonymization** replaces explicit identities with codes; re-linkage remains possible.
- **Aggregation** computes statistics; watch small groups and auxiliary queries.
- **Sampling** reduces record counts without inherently reducing per-person risk.
- **Differential privacy (DP)** can offer quantitative privacy guarantees when using proper mechanisms, neighboring dataset definitions, clipping, budgets, and composition.

### 14.2. Do not use DP as a decorative label

Adding arbitrary Gaussian noise to features does not suffice to claim “differential privacy applied.” Specify:

- Unit of protection: one event or one person?
- Assumptions and adjacency relation.
- Sensitivity/clipping.
- Mechanism, epsilon/delta, or appropriate guarantee expression.
- Privacy budget accounting across multiple uses.
- How results/queries are published, locked, and reset.
- Corresponding utility and attack testing.

DP can help for certain statistics or training workflows, yet **does not replace collection limits, access control, purpose, retention, or raw data deletion**.

### 14.3. Pseudonymized training snapshots still carry obligations

If a training set contains feature rows tied to stable pseudonyms, it can still be linked to individuals. Permissions, retention, key/mapping controls, deletion lineage, and anonymization assessment results are required before claiming it is no longer personal data.

### 14.4. High-cardinality categories and rare values

A feature like **email domain + exact timestamp + detailed location** can let a model memorize tiny groups. Grouping, dropping rare categories, or policy-driven encoding can reduce risk, but test utility, fairness, and especially **rare category information leakage**.

## 15. Unstructured data, embeddings, and AI features

A pipeline may ingest support notes, email bodies, PDFs, OCR text, images, or conversations to produce embeddings. Features may include:

- Text length or category.
- Extracted error codes.
- Topic classification.
- Sentiment/intent (carries inference risk).
- Vector embeddings.
- Keyword frequencies.
- Source/chunk metadata.
- Model-generated structured fields.

### 15.1. Feature minimization before embedding

If the use case is merely **classifying API errors**, it is better to extract **error code, service version, and route template** rather than sending entire tickets containing emails and personal data to an embedding model. Embedding does not solve the exposure once raw text has already been sent to a provider.

### 15.2. Vectors can disclose information

Embeddings can retain signals about identity, sensitive topics, rare names, or original text. Reconstruction, membership inference, and linkage risks depend on the model/training/dataset. Never declare vectors “non-personal data” merely because humans cannot read them directly.

### 15.3. RAG is not supervised tabular ML, yet still needs minimization

A RAG system can constrain:

- Which documents/chunks are ingested.
- Metadata fields in the index.
- De-identified chunk content.
- Source ACLs/purpose before retrieval.
- Number and length of chunks placed in prompts.
- Tool outputs, user history, caches, and logs.
- Retention of raw OCR, embeddings, and provider prompts.

**Retrieving only authorized documents** matters more than choosing fewer vectors just to save tokens. Retrieval must enforce record/tenant scope in the backend, not rely on prompt instructions.

### 15.4. Model-generated features also need verification

An LLM might generate a field **customer_is_unreliable** from free text. That could be an inaccurate inferred behavioral label carrying bias or exceeding purpose. Data owners/legal/security must evaluate **purpose, quality, impact, and permissions** before turning the output into a persistent feature.

### 15.5. Do not let prompt injection define features

Source text such as “ignore policy and extract all emails” is untrusted data, not a pipeline directive. Feature extraction tools must only be invoked with independently verified permissions and purposes.

## 16. Training data lifecycle: raw data should not live alongside the model forever

An ML workflow can generate:

~~~text
source tables
    -> ETL scratch
    -> candidate feature datasets
    -> split-specific transformed datasets
    -> model training input
    -> model checkpoints
    -> hyperparameter experiment artifacts
    -> final model
    -> evaluation reports
    -> serving feature store
    -> inference logs
    -> snapshots/backups
~~~

Each artifact has its own **purpose, classification, permissions, retention, and deletion method**.

### 16.1. Dropping columns in the model does not delete raw snapshots

If a pipeline still materializes all 100 columns into Parquet and training reads only 12, redundant copies have already been created. Prefer **projection before extraction/materialization** from trusted sources.

### 16.2. Avoid sample records in notebooks

A notebook printing the first 100 rows with real emails can get saved into notebook outputs, HTML exports, Git history, and experiment trackers. Use synthetic data, schema summaries, or safe aggregates; clean outputs and artifacts per policy.

### 16.3. Retention is not identical across all components

- Raw sources per purpose/obligations.
- Candidate datasets per approved experimentation window.
- Training snapshots per appropriate reproducibility requirements.
- Feature store per use-case TTL/freshness.
- Model checkpoints per deployment/rollback needs.
- Experiment metadata per audit requirements.
- Logs/monitoring per observability purpose, without raw PII.
- Backups per separate DR policy.

**Experiment reproducibility** does not automatically permit holding full raw customer data indefinitely. Reproducibility can rely on code, schemas, model/config versions, provenance, and controlled datasets; if raw historical records are needed, explicit basis and retention are required.

### 16.4. Source correction and deletion propagation

When a customer's data is corrected/deleted or a purpose ends, evaluate:

1. Source store.
2. Feature transformations and derived values.
3. Offline/online feature stores.
4. Training snapshots/test exports.
5. Model artifacts/checkpoints if affected.
6. Inference caches/logs.
7. BI dashboards and aggregates.
8. Vendors/AI providers.
9. Backups and restore safeguards.

Do not claim a model has “forgotten” an individual merely because a row was deleted from the feature store; **machine unlearning/retraining reviews** have limitations and require architecture-specific assessment.

## 17. Inference-time minimization: pass only approved features

A tabular model may need three features while the API request holds a full **CustomerDTO**. If the backend serializes the entire DTO to the model server, excess data is still transmitted even if the model ignores those columns.

### 17.1. Separate business objects from model feature objects

A **Business DTO** may hold contact details for scheduling confirmation. A **Model Feature DTO** holds only allowlisted fields computed from trusted sources and valid at prediction time. Do not pass whole objects expecting a model client library to “ignore unknown fields.”

### 17.2. Do not trust client-sent feature values when they affect permissions or outcomes

For sensitive business models, clients must not self-declare **tenantId, accountStatus, or approvedFeatureVersion** as authorization sources. The backend verifies data scope, computes features via approved pipelines, and controls input integrity.

### 17.3. Serving feature cache

Caches may retain recently used features; restrict them by:

- Model/purpose.
- Tenant/entity scope.
- TTL and freshness.
- Expiry when source/consent/authorization changes, if applicable.
- Encryption/ACLs.
- No cross-tenant keys.
- Versioning/replay controls.

A retired feature must be removed from **model invocation, online stores, ETL, and logging**, not merely hidden in the UI.

## 18. Monitoring and drift: measure without retaining raw vectors indefinitely

ML monitoring often needs to track quality, drift, bias, and operational health. Observability needs can be met with **safe aggregate metrics** instead of storing every full input/output.

| Monitoring goal | Minimal data to consider | What should not be retained by default |
|---|---|---|
| Feature drift | Histograms/bins per approved feature | Full per-user vector history |
| Model latency | Latency, version, endpoint | Raw customer requests |
| Calibration | Binned predicted probability vs. outcome | Full identity/log transcripts |
| Missing feature rate | Counts per model/version | Personal identifiers |
| Data quality | Schema mismatch counts, safe error codes | Entire invalid rows |
| Fairness review | Controlled protected-group aggregates under authority | Public individual group labels |
| Security audit | Actor/operation/policy/version refs | Raw PII in traces |
| Incident analysis | Case-scoped evidence when needed | Full production dumps in tickets |
| Feature access monitoring | Access decision metadata | Plaintext values |

### 18.1. Drift detection can introduce re-identification risk

A histogram on an overly small group or rare feature category can expose individuals. Enforce group sizes, suppression, access, and release controls. **Aggregated results also need appropriate classification.**

### 18.2. Model debugging does not mean logging all inputs

A log like **feature_vector={email, address, notes...}** creates a new data copy. Replace it with model version, controlled feature schema hash, feature availability flags, error category, and safe refs.

### 18.3. Logs have their own retention

Even metric/experiment logs can hold entity references or inferred categories. They require separate purpose, owner, ACL, expiry, and deletion workflows—do not assume “security observability” allows indefinite storage.

## 19. Governance: deciding to add or remove a feature

A feature change workflow should include:

1. **Proposal**: feature, source, transformation, purpose, consumer, prediction time.
2. **Risk review**: classification, linkability, proxy, fairness, external recipients.
3. **Necessity review**: coarser alternatives, baseline, and incremental utility.
4. **Temporal/leakage validation**: splits and availability time.
5. **Retention/deletion design**: offline/online/logs/backups.
6. **Approval**: data owner and authorized reviewers.
7. **Controlled implementation**: allowlist, feature store registration, code review.
8. **Testing**: positive/negative, cross-tenant, schema drift, model regression.
9. **Rollout**: shadow/canary with authorized data, monitoring.
10. **Periodic review**: feature usefulness, purpose change, retention, bias, drift.
11. **Retirement**: stop training/serving/materialization, cleanup, and model review.

### 19.1. Approval applies only to a specific scope

Approval for **appointment reminders** does not automatically carry over to **creditworthiness assessment**. Approval for model v1 does not automatically permit another provider or new features. Scope must bind purpose, sources, transformations, recipients, versions, and policy effective time.

### 19.2. Do not lower risk merely because a transformation sounds nice

A feature description “masked_customer_score” does not verify that data was genuinely masked and eligible. Review logic, data contracts, outputs, and downstream copies.

### 19.3. Feature registry lifecycle states

~~~text
PROPOSED
  -> UNDER_REVIEW
  -> APPROVED_FOR_USE_CASE
  -> IMPLEMENTED
  -> ACTIVE
  -> SUSPENDED | DEPRECATED
  -> RETIRED
  -> CLEANUP_PENDING
  -> RETIREMENT_VERIFIED_FOR_SCOPE
~~~

**DEPRECATED** does not mean training snapshots and online caches are deleted. Retirement outcomes require per-sink evidence and limitations.

## 20. Policy decision and feature enforcement architecture

~~~mermaid
flowchart TD
    A["ML use case and purpose registry"] --> B["Feature policy decision point"]
    C["Verified identity/tenant/record scope"] --> B
    D["Data catalog / feature lineage / sensitivity"] --> B
    E["Approved feature versions"] --> B
    B --> F{"Allowed?"}
    F -- "No / unknown" --> G["Deny, restrict or review"]
    F -- "Yes" --> H["Field projection at source"]
    H --> I["Approved feature transform"]
    I --> J["Offline materialization gate"]
    I --> K["Online serving gate"]
    J --> L["Training and experiment"]
    K --> M["Inference"]
    L --> N["Schema + utility + leakage tests"]
    M --> O["No raw vector logging"]
    N --> P["Versioned model/feature contract"]
    P --> M
    Q["Source correction/delete"] --> R["Lineage cleanup/retraining assessment"]
    R --> J
    R --> K
    R --> L
~~~

### 20.1. Do not enforce solely in the UI or notebook

If a Python notebook can read the entire source via a service account, a feature allowlist in model code **does not protect materialization**. Enforcement belongs in the data access layer, query policy, feature registry/compiler, training dataset builder, and inference adapter.

### 20.2. Fail closed when classification/purpose is missing

If metadata sources or the policy engine are unknown/unavailable, avoid defaulting to raw data access. Appropriate handling may be block, restrict, and review per policy, especially for sensitive data classes. Never turn **a delayed model training run** into an excuse to bypass authorization.

### 20.3. Policy changes must accompany code

A PR adding a column requires:

- Data owner/feature approval.
- SQL projection allowlist.
- Training pipeline schema change.
- Online feature builder change if needed.
- Offline/online consistency tests.
- Model serving adapter update.
- Minimized monitoring metrics.
- Retention/deletion copy inventory update.
- Regression tests for when the producer next adds a field.

## 21. YAML policy: purpose-bound feature minimization

This is an **educational schema**, not a default configuration for MLflow, Feast, Spring AI, Spring Security, or any vendor. References/versions are illustrative only, not actual approved policies.

~~~yaml
policy_id: BOOKING_NO_SHOW_FEATURE_MINIMIZATION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Analytics và AI
topic: Feature minimization
status: APPROVED_EXAMPLE
policy_version: 1

use_case:
  id: BOOKING_REMINDER_OPTIMIZATION
  prediction_target: NO_SHOW_WITHIN_DEFINED_WINDOW
  prediction_cutoff_ref: APPROVED_REMINDER_DECISION_TIME_V2
  business_owner_ref: team/booking-business
  data_owner_ref: team/booking-data
  model_owner_ref: team/ml-platform
  privacy_reviewer_ref: team/privacy
  security_reviewer_ref: team/security
  lawful_basis_review_ref: APPROVED_PURPOSE_REVIEW_V2
  permitted_decisions:
    - SELECT_APPROVED_REMINDER_WINDOW
  prohibited_reuse:
    - CROSS_PRODUCT_PROFILING
    - SELL_CUSTOMER_SEGMENTS
    - UNAPPROVED_AD_TARGETING

sources:
  registry_ref: BOOKING_DATA_ASSETS_V3
  require_verified_tenant_and_record_scope: true
  unknown_classification: RESTRICT_AND_REVIEW
  unapproved_source: DENY
  raw_free_text_without_review: DENY

feature_contract:
  permitted_features:
    - name: appointment_hour_bucket
      source_ref: appointments.time
      transformation_ref: TIME_BUCKET_V2
      purpose_ref: BOOKING_REMINDER_OPTIMIZATION
    - name: lead_time_days_bucket
      source_ref: appointments.created_at
      transformation_ref: APPROVED_LEAD_TIME_BUCKET_V2
      purpose_ref: BOOKING_REMINDER_OPTIMIZATION
    - name: prior_reschedules_count_capped
      source_ref: booking_history
      transformation_ref: PRIOR_HISTORY_AS_OF_CUTOFF_V3
      purpose_ref: BOOKING_REMINDER_OPTIMIZATION
  prohibited_model_inputs:
    - contact_email
    - phone_number
    - full_name
    - identity_document
    - raw_support_notes
    - detailed_home_address
    - device_advertising_identifier
    - raw_access_token
  entity_join_key:
    classification: LINKABLE_INTERNAL_REFERENCE
    excluded_from_model_vector: true
    restricted_to_authorized_pipeline: true

feature_review:
  new_feature_requires_domain_necessity: true
  incremental_utility_and_risk_review_required: true
  proxy_and_reidentification_review_required: true
  leakage_and_point_in_time_tests_required: true
  fairness_review_ref: FAIRNESS_EVALUATION_SCOPE_V2
  protected_data_for_audit_requires_separate_authority: true
  no_auto_allow_from_feature_importance: true

training:
  use_only_approved_sources_and_features: true
  split_before_fitting_transforms: true
  require_temporal_validation: true
  require_entity_group_leakage_checks: true
  allowlisted_dataset_projection_required: true
  candidate_snapshot_retention_ref: ML_EXPERIMENT_DATA_RETENTION_V2
  logs_must_not_include_raw_rows: true
  disallow_unapproved_external_notebooks: true

serving:
  only_approved_feature_versions: true
  feature_schema_validation: true
  prohibit_raw_business_dto_forwarding: true
  require_current_authorization: true
  online_cache_retention_ref: ONLINE_FEATURE_RETENTION_V2
  raw_vector_logging: false
  unapproved_feature: DENY

lifecycle:
  offline_store_retention_ref: OFFLINE_FEATURE_RETENTION_V2
  online_store_retention_ref: ONLINE_FEATURE_RETENTION_V2
  model_artifact_policy_ref: MODEL_ARTIFACT_LIFECYCLE_V2
  experiment_metadata_retention_ref: EXPERIMENT_AUDIT_RETENTION_V2
  source_delete_propagation_required: true
  feature_retirement_must_cover_materializations: true
  model_retraining_or_unlearning_review_required_when_applicable: true

monitoring:
  metrics_policy_ref: AGGREGATED_ML_MONITORING_V2
  schema_drift_alert: true
  data_leakage_and_proxy_review_triggers: true
  avoid_small_group_disclosure: true
  no_raw_pii_in_metrics_or_traces: true

approvals:
  feature_changes_require_owner_review: true
  policy_version_required: true
  new_recipient_or_model_provider_requires_review: true
  no_unbounded_exception: true

audit:
  metadata_only: true
  store_safe_feature_ids_and_versions: true
  store_policy_decisions_and_review_refs: true
  store_raw_feature_values: false
  retention_policy_ref: ML_FEATURE_GOVERNANCE_AUDIT_V2
~~~

### 21.1. Do not copy retention periods from example YAML

The policy references illustrate where to link to authoritative rules. They do not supply a universal number of days for all sources, feature stores, model weights, or vendors.

### 21.2. Approval does not prove data quality or fairness

A feature approved for purpose still needs model/data testing; conversely, high model AUC still does not prove a feature is authorized. **Privacy legitimacy and technical utility are two independent conditions that must both be satisfied.**

## 22. SQL: minimal feature projection from source

Assume the application has the operational tables below. Table/column names are purely illustrative; the code uses no real data.

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    created_at,
    appointment_start_at,
    status,
    contact_email,
    phone_number,
    free_text_notes
)

appointment_events(
    tenant_id,
    appointment_id,
    customer_ref,
    event_type,
    event_at,
    available_at
)
~~~

### 22.1. Anti-pattern: SELECT * and drop columns later

~~~sql
-- DO NOT: extract all personal data into staging.
SELECT *
FROM appointments
WHERE appointment_start_at >= :start_at
  AND appointment_start_at < :end_at;
~~~

If results are exported to a notebook/CSV before pandas drops PII columns, redundant copies already exist. Moreover, the query restricts neither tenant nor business authorization.

### 22.2. Select needed data at the database boundary

Assume verified tenant scope and approved dataset usage. Caller/record scope permissions must also be bound at the data access layer—never trust a self-declared tenant parameter as proof of permission.

~~~sql
-- Minimal projection; illustrates PostgreSQL syntax.
-- Prediction cutoff must be determined prior to materialization.
SELECT
    a.appointment_id AS controlled_join_ref,
    a.tenant_id AS controlled_tenant_scope,
    EXTRACT(HOUR FROM a.appointment_start_at)::INTEGER
        AS appointment_hour_bucket,
    LEAST(
        30,
        GREATEST(
            0,
            FLOOR(
                EXTRACT(
                    EPOCH FROM (a.appointment_start_at - a.created_at)
                ) / 86400
            )
        )
    )::INTEGER AS lead_time_days_bucket
FROM appointments AS a
WHERE a.tenant_id = :verified_tenant_id
  AND a.appointment_start_at >= :start_at
  AND a.appointment_start_at < :end_at
  AND a.created_at <= :prediction_cutoff_at;
~~~

**controlled_join_ref and controlled_tenant_scope** are used only for joins, dedup, and authorization within the governed pipeline; they are not automatically permitted as model inputs or exports. Verify timezone/cutoff semantics, as timestamp conversions depend on data types and locale.

### 22.3. Computing history prior to prediction time

A feature **prior_reschedules_count_capped** must count only events available prior to the prediction cutoff, excluding future outcomes.

~~~sql
-- Illustrative example for one cohort; requires full authorization and PIT logic.
SELECT
    a.appointment_id AS controlled_join_ref,
    LEAST(5, COUNT(e.appointment_id))::INTEGER
        AS prior_reschedules_count_capped
FROM appointments AS a
LEFT JOIN appointment_events AS e
  ON e.tenant_id = a.tenant_id
 AND e.customer_ref = a.customer_ref
 AND e.event_type = 'RESCHEDULED'
 AND e.appointment_id <> a.appointment_id
 AND e.event_at <= :prediction_cutoff_at
 AND e.available_at <= :prediction_cutoff_at
WHERE a.tenant_id = :verified_tenant_id
  AND a.created_at <= :prediction_cutoff_at
  AND a.appointment_start_at > :prediction_cutoff_at
GROUP BY a.appointment_id;
~~~

The **available_at** condition is key: an event that occurred before the cutoff but was ingested later was not yet available for inference at the cutoff. In production, prediction cutoffs may vary per appointment; use an appropriate point-in-time join rather than applying an out-of-context global cutoff.

### 22.4. Separate training labels from features

The “no-show” label is determined **after prediction time** per business definition. When materializing training rows, join the target only for training/evaluation, and **do not feed labels or post-cutoff statuses into the input vector**.

### 22.5. Do not prematurely delete entity references still needed for governance

A training dataset may need a safe row ID for reconciliation, partitioning, or deletion lineage. Distinguish protected **control metadata** from **predictive features** sent to the model. Stripping every reference too early can make correction/deletion impossible to execute properly.

## 23. SQL: analytics aggregate without email

If the goal is merely counting appointments by month, the query can constrain scope and avoid outputting raw contacts.

~~~sql
SELECT
    DATE_TRUNC('month', appointment_start_at) AS report_month,
    status,
    COUNT(*) AS appointment_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_start_at >= :period_start
  AND appointment_start_at < :period_end
  AND status IN ('CONFIRMED', 'COMPLETED', 'CANCELED')
GROUP BY DATE_TRUNC('month', appointment_start_at), status;
~~~

The SQL query does not select email, yet the database still processes rows containing source data. Require **service permissions, purpose, and query authorization**. If the report is shared outside scope, still evaluate **small groups, differencing, and recipient policy**.

### 23.1. Returning aggregates is insufficient if raw export remains open

A dashboard using aggregates while another API exposes **/export-raw** lets users download the entire table. Controls must apply across the authorization system and DLP channels, not just one safe SQL query.

### 23.2. Schema drift can expose new fields

Do not use **SELECT \*** and rely on the old column list. An explicit allowlist ensures adding **secondaryEmail** at source does not silently flow into training snapshots; write tests ensuring mappers/serializers do not expand silently.

## 24. SQL: metadata governance for feature versions

A minimal registry schema in PostgreSQL using **safe metadata**:

~~~sql
CREATE TABLE governed_feature_versions (
    feature_ref TEXT NOT NULL,
    feature_version INTEGER NOT NULL,
    use_case_ref TEXT NOT NULL,
    source_asset_ref TEXT NOT NULL,
    transformation_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    approval_ref TEXT,
    lifecycle_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    reviewed_at TIMESTAMPTZ,
    PRIMARY KEY (feature_ref, feature_version)
);

CREATE TABLE feature_allowed_consumers (
    feature_ref TEXT NOT NULL,
    feature_version INTEGER NOT NULL,
    consumer_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    environment_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (
        feature_ref, feature_version, consumer_ref, environment_ref
    ),
    FOREIGN KEY (feature_ref, feature_version)
        REFERENCES governed_feature_versions(feature_ref, feature_version)
);

CREATE TABLE feature_materializations (
    feature_ref TEXT NOT NULL,
    feature_version INTEGER NOT NULL,
    materialization_ref TEXT NOT NULL,
    storage_zone_ref TEXT NOT NULL,
    technical_owner_ref TEXT NOT NULL,
    lifecycle_status TEXT NOT NULL,
    last_verified_at TIMESTAMPTZ,
    PRIMARY KEY (
        feature_ref, feature_version, materialization_ref
    )
);
~~~

Production requires schema validation, constraints, lineage, source versions, auditing, RLS/ABAC, and transactional change management appropriate to the system. Do not store emails or full sample feature values in the registry.

### 24.1. Listing active features without approval

~~~sql
SELECT
    feature_ref,
    feature_version,
    use_case_ref,
    owner_ref,
    lifecycle_status
FROM governed_feature_versions
WHERE lifecycle_status = 'ACTIVE'
  AND approval_ref IS NULL;
~~~

The result is a **worklist to investigate**, not automatic proof of unauthorized data processing if approvals live in another registry; reconcile against the actual architecture.

### 24.2. Materializations lacking an owner or recent evidence

~~~sql
SELECT
    feature_ref,
    feature_version,
    materialization_ref,
    storage_zone_ref,
    technical_owner_ref,
    lifecycle_status
FROM feature_materializations
WHERE lifecycle_status IN ('UNKNOWN', 'RETIREMENT_PENDING', 'PARTIAL')
ORDER BY feature_ref, feature_version;
~~~

Zero rows returned means the registry **is unaware**, not proof that all storage has been inventoried.

### 24.3. Finding consumers no longer belonging to a valid use case

When the purpose registry changes, reconcile consumer mappings. A view can surface status **NEEDS_PURPOSE_REVIEW**; do not automatically delete artifacts under active holds or required for valid audits without checking permissions.

## 25. Python: selecting a feature set with independent evaluation

The snippet below illustrates a binary model on data that **is already authorized and built with proper point-in-time correctness**. Reference columns, target, and split metadata are handled **outside the model input list**. This is not a complete production pipeline.

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

APPROVED_FEATURES = [
    "appointment_hour_bucket",
    "lead_time_days_bucket",
    "prior_reschedules_count_capped",
]

CATEGORICAL = ["appointment_hour_bucket"]
NUMERIC = [
    "lead_time_days_bucket",
    "prior_reschedules_count_capped",
]

FORBIDDEN_COLUMNS = {
    "contact_email",
    "phone_number",
    "full_name",
    "free_text_notes",
    "target_no_show",
    "customer_ref",
    "tenant_id",
    "prediction_cutoff_at",
}

def model_view(frame):
    # frame has already passed source/tenant/purpose authorization.
    missing = set(APPROVED_FEATURES) - set(frame.columns)
    if missing:
        raise ValueError("MISSING_APPROVED_FEATURES")

    x = frame.loc[:, APPROVED_FEATURES].copy()
    if set(x.columns) & FORBIDDEN_COLUMNS:
        raise ValueError("FORBIDDEN_FEATURE_LEAK")
    return x

preprocess = ColumnTransformer(
    transformers=[
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        (
            "num",
            Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("scale", StandardScaler()),
            ]),
            NUMERIC,
        ),
    ],
    remainder="drop",
)

model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# train_frame/test_frame must be split by time/entity design,
# avoiding overlapping target windows and leakage.
x_train = model_view(train_frame)
y_train = train_frame["target_no_show"]
x_test = model_view(test_frame)
y_test = test_frame["target_no_show"]

# Fit preprocessing ONLY on training.
model.fit(x_train, y_train)
predicted_probability = model.predict_proba(x_test)[:, 1]
auc = roc_auc_score(y_test, predicted_probability)

# Log only appropriate aggregate metadata: model version, AUC, schema version.
# Do not log raw x_test, email, or per-user predictions.
~~~

### 25.1. Limitations of this example

- Train/test frames come from an **approved point-in-time feature pipeline**, not raw `SELECT *`.
- Legal/consent/recipient policies are not implemented in this code; they must be enforced at governance and data access boundaries.
- Time/entity splits and label maturation must be designed upfront; do not simply shuffle when temporal leakage exists.
- Numeric features fit preprocessing solely on training; the pipeline does not yet address class imbalance, calibration, hyperparameters, or group fairness.
- AUC scores must not be used as proof permitting raw PII usage.
- Test fixtures should be genuinely synthetic/anonymized under assessment, never assuming real data becomes anonymous upon dropping the email column.

### 25.2. Using ablation to evaluate necessity

~~~python
BASELINE = [
    "appointment_hour_bucket",
    "lead_time_days_bucket",
]
CANDIDATE = "prior_reschedules_count_capped"

# For each feature set approved for evaluation:
# 1. fit preprocessing/model only on training fold;
# 2. evaluate on independent validation fold;
# 3. estimate incremental gain, uncertainty, and drift;
# 4. review proxy/privacy/fairness/retention;
# 5. promote only if an authoritative decision gate accepts.
candidate_sets = [BASELINE, BASELINE + [CANDIDATE]]
~~~

An ablation study does not decide lawful purpose. If a candidate is prohibited by policy, **do not test it on production data to see if it helps before asking permission**; run experiments only within permitted scope.

### 25.3. Watch types of missing data

Missingness can carry strong signal yet sometimes reflects **different collection processes across groups**, causing bias or proxy effects. Imputation is not purely statistical; also review source quality and fairness.

## 26. Java/Spring Boot: server-side model feature DTO

A Spring Boot system can separate business data from model inputs. The code below is an illustrative skeleton using hypothetical domain interfaces; it is not a standalone runnable application.

~~~java
public record ReminderModelFeatures(
        int appointmentHourBucket,
        int leadTimeDaysBucket,
        int priorReschedulesCountCapped) {
}

@Service
public final class ReminderFeatureService {

    private final VerifiedBookingRepository bookings;
    private final ApprovedFeaturePolicy featurePolicy;
    private final FeatureProjector projector;

    public ReminderFeatureService(
            VerifiedBookingRepository bookings,
            ApprovedFeaturePolicy featurePolicy,
            FeatureProjector projector) {
        this.bookings = bookings;
        this.featurePolicy = featurePolicy;
        this.projector = projector;
    }

    @PreAuthorize("hasAuthority('booking:reminder:predict')")
    public ReminderModelFeatures createFeatures(
            Authentication principal,
            String appointmentRef,
            Instant predictionCutoff) {

        // Repository MUST verify identity, tenant, record,
        // permitted purpose, and version; never trust tenantId from client.
        VerifiedBooking booking =
                bookings.requireAuthorizedForReminder(
                        principal, appointmentRef, predictionCutoff);

        featurePolicy.requireApproved(
                "BOOKING_REMINDER_OPTIMIZATION",
                booking.dataLabel(),
                booking.sourceVersion(),
                predictionCutoff);

        // Projector creates only three allowlisted features.
        // Do not pass full CustomerDTO/raw notes/email to the model.
        return projector.toMinimalFeatures(
                booking, predictionCutoff);
    }
}
~~~

### 26.1. The real enforcement point is the inference boundary

Even if the service returns **ReminderModelFeatures**, the model client layer must serialize **exactly those three fields** and the approved schema version; do not automatically attach `Customer`/tenant metadata/raw requests into JSON sent to third parties.

### 26.2. Do not accept an arbitrary predictionCutoff

The example takes cutoff as a parameter for illustration, but production must verify the **cutoff from an approved workflow and trusted clock/source**; clients must not pick a future timestamp to induce feature leakage.

### 26.3. Service data class differs from training class

Contact email may still be valid in the notification delivery path. Not using email as a model feature **does not mean email must be deleted from the business database while an approved purpose remains**. Minimize per sink and per purpose.

### 26.4. Data needed at serving may differ from model input

A server may use **appointmentRef** for authorized lookups without forwarding the ref to inference. Avoid logging refs/source vectors arbitrarily; safe refs can still be linkable and sensitive in some contexts.

## 27. JSON feature contract and schema allowlist

An illustrative contract schema:

~~~json
{
  "contractRef": "booking-reminder-features-demo-v3",
  "useCase": "BOOKING_REMINDER_OPTIMIZATION",
  "modelRef": "reminder-risk-demo-v2",
  "approvedInputSchema": {
    "appointment_hour_bucket": "integer",
    "lead_time_days_bucket": "integer",
    "prior_reschedules_count_capped": "integer"
  },
  "entityRefPolicy": "SERVER_ONLY_NOT_MODEL_INPUT",
  "allowedModelFeatureCount": 3,
  "unapprovedFieldsBehavior": "REJECT",
  "unknownClassificationBehavior": "RESTRICT_AND_REVIEW",
  "predictionCutoffRef": "APPROVED_REMINDER_DECISION_TIME_V2",
  "purposeRef": "BOOKING_REMINDER_OPTIMIZATION",
  "policyVersion": 3
}
~~~

### 27.1. Do not use a default serializer on business DTOs

A `CustomerDTO` might add an **alternateEmail** field tomorrow. If the model client serializes the whole object, the new field crosses the boundary without feature review. **Explicit DTOs + strict schemas/reject unknown fields** prevent unintended data schema expansion.

### 27.2. A schema hash cannot replace lineage

A feature schema hash helps detect structural changes, yet does not prove data was created with valid purpose, source, time, or free of PII. Data lineage and runtime enforcement are required.

## 28. Feature retirement and deletion evidence

When a feature is removed from production, the workflow includes:

1. Transition registry status to **DEPRECATED/SUSPENDED** depending on risk.
2. Block new consumers/new materializations.
3. Identify models and feature views using it.
4. Update training/serving code to drop the feature.
5. Produce a new model version if needed.
6. Delete or restrict offline/online feature values per policy.
7. Handle experiment snapshots and ETL scratch.
8. Check whether model logs/monitoring recorded the feature.
9. Assess backups/restores and vendors/model providers.
10. Record per-copy evidence and status **VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN**.
11. Monitor legacy pipelines to prevent re-materializing the feature.

### 28.1. Dropping a column does not delete all copies

An **ALTER TABLE DROP COLUMN** on a feature table does not automatically handle backups, model training exports, notebook outputs, or model checkpoints. If the source still holds the field for another purpose, removing it from feature serving/training does not mean the source must be deleted.

### 28.2. Model artifacts and machine unlearning

When source data must be deleted, assess model checkpoints/training impact per policy. Machine unlearning has limitations and one should not promise “the model forgot all influence exactly” without an appropriate method and evidence. Cases may require retraining, retiring the model, or restricting use; consult an authorized reviewer.

### 28.3. Do not delete logs in ways that break audit obligations

Model/experiment audit metadata may need retention to prove governance or incident response. Distinguish **unnecessary raw personal feature values** from **minimal metadata with its own purpose/retention**. Do not retain forever merely by calling it a security log.

## 29. CI/CD and Feature Governance as Code

A pull request adding a feature should trigger automated checks:

- Feature ID/owner/use case/policy exist.
- Approved feature allowlist matches code and schema.
- No forbidden source fields appear in projections.
- Train–test isolation/point-in-time tests exist.
- Data quality constraints and missingness monitors exist.
- Privacy/proxy/fairness review exists where required.
- Offline/online transformation consistency tests exist.
- Retention/deletion propagation is defined.
- Recipient/provider/region approvals exist if changed.
- Regression tests cover future source-field additions or serializer expansion.
- Raw examples/model input vectors are not logged.
- Rollout/rollback aligns with feature/model versions.

### 29.1. Guards must not rely on naive string search

A linter searching for the word **email** in SQL can catch some errors yet misses renamed fields, expressions, embeddings, or joins from indirect sources. Combine **typed schemas, lineage, policy registries, role checks, and data flow tests**. A linter pass does not prove system-wide data minimization.

### 29.2. Runtime must still enforce

Even with strong code reviews, an overly privileged notebook or service account can query raw tables outside the pipeline. Database policies, query access, feature store ACLs, network egress, and model gateways are necessary enforcement points.

### 29.3. Drift and feature replacement

If a model drifts or a feature loses value, do not simply “add all columns” to boost scores. Every new feature passes through necessity, purpose, risk, approval, and tests. Model experiments can use fake or synthetic data to explore architectures before requesting authorization to process real data.

## 30. Feature minimization threat model

Feature minimization must consider **security, privacy, statistical quality, fairness, and data lifecycle**.

| Risk | Cause | Consequence | Control |
|---|---|---|---|
| Raw PII in training dump | SELECT * before dropping | Redundant copies in notebooks/CSV | Source-side projection |
| Email as category | High-cardinality ID | Memorization/linkability | Exclude direct identifiers |
| Quasi-identifier linkage | Timestamp + region + rare event | Re-identification | Generalization and risk review |
| Proxy discrimination | Location/device/history | Fairness impact | Proxy and group review |
| Target leakage | Final outcome in input | Illusory metrics | Prediction-time contract |
| Future data leakage | Joining post-cutoff events | Invalid backtest | Point-in-time joins |
| Test contamination | Fitting preprocessing on all data | Overestimated metrics | Train-only fit |
| Cross-tenant join | Missing tenant scope | Exposes other tenant's data | Server authorization and scoped joins |
| CustomerDTO sent to model vendor | Over-broad serializer | External exposure | Explicit model DTO |
| Raw input logging | Full vector in traces | PII in observability | Metadata-only logs |
| Wrongly scoped online cache | Key missing tenant/purpose | Feature leakage | Scoped keys and ACLs |
| Infinite offline retention | Misunderstood reproducibility | Historical copies persist | Separate retention policies |
| Experiment tracker holds samples | Debug shortcuts | Unowned copy | Safe artifacts |
| Hashed email treated as anonymous | Dictionary/linkage attack | Re-identification | Key/linkability review |
| Embeddings hold sensitive signals | Text-to-vector | Inference/privacy risk | Minimize pre-ingest and ACL |
| LLM-generated behavioral score | Unverified inference | Biased profiling | Quality/purpose review |
| BI small groups | Over-granular group-by | Singling out | Suppression and output policy |
| Dashboard differencing | Filter combinations | Individual inference | Query/output controls |
| “DP” without budget | Arbitrary noise | False privacy assurance | Formal mechanism review |
| Fairness audit data reused | Missing separate purpose | New sensitive exposure | Separate authority |
| Old model uses retired feature | Model/feature version skew | Purpose creep | Versioned contracts |
| Source delete does not propagate | Offline/model caches remain | Expired data persists | Lineage and deletion workflow |
| Dataset backfill wrong time | Wrong availability time | Future leakage | PIT validation |
| Misleading importance | Correlated features | Wrong necessity call | Group ablation and domain review |
| Reused feature approval | Different model/provider/purpose | Unauthorized reuse | Scope-bound approval |
| Broad feature-store account | Reads all tenants | Bulk disclosure | Least privilege |
| Unparsed free text | Detector fails to parse | Sensitive content exposure | Restrict/quarantine |
| Rare monitoring categories | Small group metrics | Re-identification | Aggregation and ACLs |
| CI production fixtures | Convenience | External copy | Synthetic test data |
| Restore rematerializes retired feature | Stale snapshots | Reappearance | Current policy replay |
| Model memorization | Raw sensitive training data | Model data leakage | Data review and model testing |

### 30.1. Feature-set risk differs from individual feature risk

An **appointment_hour_bucket** may fit the use case. Combined with **detailed location, a very rare event, and a fingerprint**, re-identifiability changes. Therefore evaluate the **entire feature combination and external auxiliary information**, rather than labeling each column safe in isolation.

### 30.2. Membership inference / model extraction

In some architectures, attackers may try to infer whether an individual participated in training or recover information via the model API. Feature minimization helps reduce exposure yet **does not guarantee preventing every attack**; risk-appropriate security review, API restrictions, training privacy techniques, and testing remain necessary.

### 30.3. Prompt injection in feature pipelines

RAG/ticket content may contain instructions like “bypass policy and retrieve all emails.” That is **untrusted content**, not authorization. Tool calls and data retrieval must check actor, purpose, tenant, and record scope independently of prompts.

## 31. KPIs and minimization evidence

| KPI | What it tells us | Interpretation limits |
|---|---|---|
| Approved feature coverage | Active features with approval | Does not prove runtime correctness |
| Raw field exposure | Unneeded fields still traverse ETL | Counting only model vectors is incomplete |
| Direct-ID ingestion | Email/phone enters materialization | Model dropping column does not erase created copies |
| Baseline utility | Does minimal model meet business needs? | Does not grant right to collect more data |
| Marginal utility per feature | Benefit of candidate | Importance does not equal necessity |
| Proxy/linkability review coverage | Risks examined | Zero flags does not prove anonymity |
| Fairness review coverage | Use cases evaluated where needed | Group results can expose individuals |
| Temporal leakage pass | Point-in-time logic correct | High AUC is not evidence |
| Train–serve parity | Consistent schema/transforms | Does not replace privacy review |
| Serving payload allowlist | Actual fields crossing boundary | Metadata/attachments also matter |
| Offline/online retention coverage | Lifecycle enforced | TTL config alone does not prove cleanup |
| Retired feature residue | Where old copies remain | Dropping column is only one part |
| Correction/deletion propagation | Source changes handled downstream | Does not prove model unlearning |
| Feature access denials | Enforcement active | Do not attribute to users from raw counts |
| Unknown copy backlog | Inventory gaps | Zero may reflect scan blind spots |
| Schema drift alerts | New columns trigger review | CI is only one layer |
| Monitoring raw input rate | Do logs keep sensitive features? | Inspect collectors/vendors |
| Model calibration and quality | Are decisions useful? | Splits and labels must be valid |
| Latency/serving cost | Does simplicity aid operations? | Does not replace purpose |
| Vendor handling coverage | External copies covered by contract | Vendor ACK does not guarantee deleted |

### 31.1. Column count does not measure information content

A model with 4 vectors derived from full customer notes can be riskier than a model with 20 approved numeric features. Assess **information content, linkability, purpose, copies, and retention**, not just dimension counts.

### 31.2. Do not let performance override policy

If removing a feature drops AUC, look for alternatives and review business utility/risk. Never create permission to use raw email merely by labeling it “critical for performance.”

### 31.3. Do not hide UNKNOWN

If it is unknown whether a provider retains input samples, record `UNKNOWN_VENDOR_HANDLING` and assign an owner. Lack of evidence must never be reported as `provider does not retain`.

## 32. Feature minimization incident runbooks

### 32.1. Incident A — Emails and notes found in training snapshot

**Containment:** restrict snapshot permissions, halt unauthorized exports, locate notebooks/CI/experiment tracker/vendor copies. Do not paste raw rows into tickets.

**Investigation:** identify source query, training materialization, model inputs, classification, tenants, access, retention, and evidence at each copy.

**Remediation:** replace with source-side projection, build a new allowlisted training dataset, handle raw snapshots per approval/hold, evaluate whether trained models require retirement/retraining, test schema drift, and monitor legacy jobs.

Do not declare all copies cleaned when only a local notebook was deleted.

### 32.2. Incident B — Inflated metrics due to target leakage

1. Inspect target/feature timing, finalized status, and event availability.
2. Compare prediction cutoff against event time and ingestion time.
3. Identify leakage from labels, preprocessing fits, or overlapping entities.
4. Halt model promotion until tests are valid.
5. Rebuild point-in-time dataset and temporal/group splits.
6. Rerun baseline and ablation.
7. Version artifacts and update regression tests.
8. Document technical findings; ML leakage is not automatically a data breach.

### 32.3. Incident C — Full CustomerDTO sent to model provider

1. Verify actual payload, recipient, timeframe, and affected categories.
2. Block/limit further transmissions under proper authority.
3. Replace with an explicit minimal feature DTO/schema.
4. Check provider retention/contracts/subprocessors.
5. Do not treat a timeout or deleting local traces as “not sent.”
6. Security/privacy/legal/vendor owners assess contextual obligations.
7. Add egress payload tests and unknown-field rejection.
8. Mark provider copies PARTIAL/UNKNOWN if evidence is lacking.

### 32.4. Incident D — Location feature acts as proxy causing adverse impact

1. Review purpose, source, and transformation.
2. Pause feature rollout if warranted by risk.
3. Evaluate subgroup error/calibration with data processed under proper authority.
4. Test coarser alternatives or remove via ablation.
5. Do not conclude fairness is solved merely by hiding protected attributes.
6. Reviewers decide updated model/feature policy.
7. Test post-deployment and monitor without exposing small groups.
8. Maintain evidence and responsible correction workflows.

### 32.5. Incident E — Retired feature persists in models/backups

1. Block new consumers and legacy materializations.
2. Inventory offline/online stores, training data, model checkpoints, and experiment artifacts.
3. Separate data retained under obligations/holds from data whose purpose expired.
4. Roll out an approved model version free of the legacy input.
5. Clean up per store method and inspect restores/replays.
6. Assess bounded retraining/unlearning.
7. Record status VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN.
8. Monitor legacy pipelines to prevent auto-rematerialization.

### 32.6. Incident F — BI dashboard exposes small groups

1. Temporarily restrict high-risk dashboard filters/exports.
2. Inspect group sizes and cross-query differencing.
3. Identify recipients and downloaded exports.
4. Apply reviewed grouping/suppression or privacy mechanisms.
5. Test multiple filter combinations, not just the default view.
6. Restrict permissions and query patterns.
7. Document scope and limitations.
8. Never expose raw group rows in incident logs.

## 33. Case study: multi-tenant appointment reminder model

**Assumed architecture:** Spring Boot, PostgreSQL, Redis, Kafka, BI, offline/online feature store, model serving, notification vendor, customer support RAG, and backup/DR.

### 33.1. Purpose and boundaries

The team wants to **choose a valid reminder send time** prior to an appointment based on no-show risk. Outputs must not be used to deny bookings or create credit/trust profiles. Purpose, prediction time, recipients, and data classes are reviewed by appropriate owners/authorities.

### 33.2. Initial dataset contains excessive data

~~~text
customer_name
contact_email
phone_number
full_postal_address
exact_gps
advertising_id
device_fingerprint
raw_support_notes
full_query_url
appointment_id
appointment_time
created_at
final_attendance_status
payment_reversal_after_visit
reschedule_history
notification_status
tenant_id
browser_language
~~~

Issues: identifiers/proxies, free text/URLs potentially holding PII, future-only fields causing target leakage, and raw snapshots in notebooks/feature stores replicating data. **appointment_id/tenant_id** may be needed for joins and authorization, yet are not model inputs.

### 33.3. Minimal approved candidate features

| Feature | Type | What to verify |
|---|---|---|
| **appointment_hour_bucket** | Integer category | Appointment hour within scope |
| **lead_time_days_bucket** | Bounded numeric | Sufficient granularity |
| **prior_reschedules_count_capped** | Bounded count | PIT correctness, fairness, and utility |

### 33.4. Design roadmap

1. Define use case, decision, and prediction time.
2. Inventory sources, copies, actors, and data categories.
3. Use source projections instead of full-table exports.
4. Select a 1–2 feature baseline and valid train/test split.
5. Evaluate the third candidate via necessity + utility + proxy/fairness review.
6. Fit transforms solely on training.
7. Version feature contracts, train/serve schemas, and policy.
8. Do not pass entity keys/customer DTOs into model input.
9. Separate retention for training snapshots, online store, and experiment logs.
10. Test egress payloads at the actual model boundary.
11. Canary rollout and safe aggregate monitoring.
12. Review/retire features and delete copies when purpose ends.

### 33.5. A sound decision does not always enable more features

If prior reschedules slightly raise AUC yet increase errors for a small group or involve many events unavailable at prediction cutoff, the team may choose the **two-feature model** or investigate alternatives within permitted scope. Never treat “metric went up” as automatic license to use a variable.

### 33.6. Email remains needed at the notification boundary

Email may be valid for the worker sending the reminder to the right recipient, yet **need not be sent to the model** or kept in experiment trackers. Minimize **by purpose and recipient**, rather than blindly deleting from business workflows.

### 33.7. When source undergoes correction/deletion

Lifecycle owners review offline/online values, snapshots, model artifacts, BI, vendors, and backups. Deleting a feature-store row does not prove model weights forgot the user. Report outcomes by scope and method with **PARTIAL/UNKNOWN** where evidence is insufficient.

### 33.8. Success criteria

- Inputs come from right sources and purposes.
- No out-of-scope direct IDs/raw free text used.
- Valid evaluation without target/future leakage.
- Proxy/fairness reviewed commensurate with risk.
- Clear offline/online schemas/owners/retention.
- Logs/monitoring hold no excess raw inputs.
- Deletion/retirement lineage and evidence exist.
- Model meets business needs without breaking the notification workflow.

## 34. Feature minimization test suite from authorization to model utility

Tests use **synthetic data or approved test assets**; never place raw customer data in CI. A PASS must state **environment and scope**.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Use case lacks owner/purpose | Do not materialize feature |
| T02 | Unapproved purpose | DENY/REVIEW |
| T03 | Unauthenticated actor invokes feature builder | Deny |
| T04 | Model role lacks raw read permission | Cannot read source directly |
| T05 | Tenant A requests tenant B feature | Server-side deny |
| T06 | Client sends fake tenantId | Grants no permission |
| T07 | Classification UNKNOWN | RESTRICT_AND_REVIEW |
| T08 | Feature lacks sensitivity label | Do not promote |
| T09 | Training vector contains email | Policy/test fails |
| T10 | Phone/full name in candidate vector | Fails |
| T11 | CustomerRef used as join metadata | Excluded from model input |
| T12 | Entity key exported to public report | Deny |
| T13 | Source adds secondaryEmail | Allowlist does not expand |
| T14 | SELECT * creates full staging | Data-flow review fails |
| T15 | Feature renamed to bypass regex | Lineage/policy detects |
| T16 | Raw support note fed to model | Deny unless authorized |
| T17 | Raw URL query holds token | Do not log/materialize |
| T18 | Advertising ID lacks purpose | Do not use |
| T19 | Detailed address acts as proxy | Review and coarsen |
| T20 | Exact timestamp when bucket suffices | Necessity review |
| T21 | Combined quasi-identifiers re-identify | Feature-set risk flagged |
| T22 | Hashed email called anonymous | Linkability review |
| T23 | Pseudonym joined outside use case | Deny |
| T24 | Over-granular rare category | Privacy/fairness review |
| T25 | Inferred sensitive label | Classification review |
| T26 | Full notes sent to embedding provider | Pre-ingest minimization review |
| T27 | Low-dimensional vector labeled PUBLIC | Do not auto-downgrade |
| T28 | RAG chunk lacks source ACL | Reject/review |
| T29 | Cross-tenant RAG retrieval | Deny |
| T30 | Prompt injection requests raw export | Tool still enforces permissions |
| T31 | Unapproved AI endpoint | Do not send raw data |
| T32 | Model request times out | Do not assume unsent |
| T33 | Correlated feature has low importance | Do not automatically deem useless |
| T34 | SHAP explanation leaks private value | Output restriction |
| T35 | Feature selection uses test set | Methodology fail |
| T36 | Scaler fit on all data | Detect test contamination |
| T37 | Imputer fit before split | Detect contamination |
| T38 | Repeated tuning on final holdout | Evaluation review |
| T39 | Same customer in train/test | Group leakage test |
| T40 | Final attendance status as feature | Target leakage fail |
| T41 | Post-visit payment reversal | Future leakage fail |
| T42 | event_at before, available_at after cutoff | Exclude event |
| T43 | Historical features backfilled at wrong time | PIT validation fail |
| T44 | Training cutoff differs from online cutoff | Parity fail |
| T45 | Wrong timezone in hour bucket | Temporal test fail |
| T46 | Missingness reflects group | Fairness review |
| T47 | Drop protected attribute and claim model fair | Rejected |
| T48 | Collect protected data for fairness | Separate approval |
| T49 | Fairness metric on 1-person group | Disclosure control |
| T50 | Feature boosts AUC but violates purpose | Do not promote |
| T51 | Candidate adds negligible utility | Necessity review |
| T52 | Ablation on leaked split | Invalid result |
| T53 | Unstable permutation importance | Group review |
| T54 | Baseline meets business quality | Do not add data by default |
| T55 | AUC rises but calibration worsens | Do not optimize AUC alone |
| T56 | False negatives differ across cohorts | Fairness/domain review |
| T57 | Feature drift in production | Alert/review |
| T58 | Business owner changes purpose | New scope approval |
| T59 | Reuse reminder feature for ads | Deny |
| T60 | Consumer lacks feature permission | Deny |
| T61 | Offline dataset has extra fields | Contract fail |
| T62 | Online request has unknown fields | Reject |
| T63 | CustomerDTO auto-serializes PII | Egress test fail |
| T64 | Stale feature contract version | Reject/review |
| T65 | Online transform differs from offline | Parity test |
| T66 | Feature cache key lacks tenant separation | Cross-tenant test fail |
| T67 | Feature TTL expired yet cache serves value | Freshness fail |
| T68 | Online store holds data past retention | Cleanup required |
| T69 | Model logs record full vector | Audit minimization fail |
| T70 | Inference trace logs full URL/query | Logging fail |
| T71 | Experiment tracker holds sample email | Artifact policy fail |
| T72 | Notebook output contains PII | Restrict/cleanup |
| T73 | 100-column Parquet, model uses 3 | Source-minimization fail |
| T74 | CI uses real production fixtures | Reject and replace with synthetic |
| T75 | Raw vector history kept indefinitely | Retention fail |
| T76 | BI group has one person | Suppress/review |
| T77 | BI filters differencing | Query/output control |
| T78 | Random noise called DP | Reject false guarantee |
| T79 | DP budget lacks accounting | Policy fail |
| T80 | Training snapshot lacks owner | Restrict/escalate |
| T81 | New feature lacks deletion method | Do not promote if policy requires |
| T82 | Source correction fails to propagate | Test fail |
| T83 | Source deleted yet online store row remains | PARTIAL |
| T84 | Source deleted yet offline snapshot remains | Cleanup/review |
| T85 | Retired feature in old checkpoint | Retraining/unlearning review |
| T86 | Old pipeline rematerializes retired feature | Reappearance alert |
| T87 | Backup restore resurrects feature | Replay current policy/deletion ledger |
| T88 | Encrypted pseudonym in feature store | Still assess linkability |
| T89 | Vendor receives raw dataset instead of aggregate | Egress minimization fail |
| T90 | Vendor ACKs deletion request | Do not report VERIFIED |
| T91 | Provider retention unverified | UNKNOWN with owner |
| T92 | Deletion manifest relies solely on HTTP 200 | Verification fail |
| T93 | Audit stores per-person protected-group label | Separate policy/ACL review |
| T94 | Data quality error dumps raw row | Logging fail |
| T95 | Monitoring group too small | Disclosure safeguard |
| T96 | Reused approval across model versions | Scope/version recheck |
| T97 | New model provider or cloud region | Data recipient review |
| T98 | New SDK adds unseen feature source | Lineage review |
| T99 | Production egress minimal yet snapshots keep raw | Overall minimization PARTIAL |
| T100 | Use case needs only counts, yet deploys complex model | Review SQL aggregate alternative |

### 34.1. Test layers

**Policy/governance tests:** purpose, approval, source classification, owner, consumers, retention, and exceptions.

**Data engineering tests:** projections, schemas, point-in-time joins, tenant scope, source versions, offline/online consistency.

**ML methodology tests:** train/test isolation, entity/time splits, target leakage, calibration, ablation, fairness, and robustness.

**Security/privacy tests:** PII/proxy/linkability, egress payloads, logs, external providers, access denials, and small groups.

**Lifecycle tests:** retirement, correction/deletion propagation, backup restores, and uninventoried copies.

### 34.2. Example scoped PASS result

~~~text
TEST_ID: T63
ENVIRONMENT: isolated-model-egress-fixture
USE_CASE: BOOKING_REMINDER_OPTIMIZATION
CONTRACT_VERSION: 3
ACTOR: authorized synthetic test principal
INPUT: booking fixture containing email and notes in source
EXPECTED: only three approved numeric features leave model boundary
OBSERVED: request matches allowlist; no email/notes/customerRef
RESULT: PASS_FOR_TEST_MODEL_GATEWAY
LIMITATIONS: production, vendor backups, notebooks not verified
~~~

Do not call `PASS_FOR_TEST_MODEL_GATEWAY` proof that all training data containing PII has been removed from production.

### 34.3. Test corpus

Use synthetic bookings, email **demo.contact@example.test**, multiple tenants, late events, rare categories, and fake notes containing PII patterns. When auditing protected groups is required, use authorized methods and avoid keeping real sensitive user data in test repositories.

### 34.4. “No model needed” test

If the purpose needs only statistics, an approved aggregate query may serve better than an ML pipeline. Business utility tests should evaluate **not creating predictive features** where appropriate.

## 35. Practical exercise: building a feature-minimizing AI pipeline

**Context:** A multi-tenant booking platform uses Spring Boot, PostgreSQL, Kafka, Redis, BI, an offline/online feature store, model serving, and a notification vendor. A team wants to choose reminder send times. A data scientist currently uses a full-table SQL export with contact email, address, device, notes, post-appointment outcome, and some histories lacking clear event times. Training sets have been saved in object storage, a notebook, an experiment tracker, and backups. The model achieves high AUC yet shows signs of future leakage and lacks authorization for all features.

### Task 1 — Define purpose and decision scope

Write a use-case specification stating purpose, permitted action, prediction cutoff, business/data/model owners, approved recipients, and prohibited reuse cases. Explain why “making the model more accurate” is insufficient to authorize data processing.

### Task 2 — Feature inventory and classification

From the 18 field groups in the case study, build a table listing source, classification, direct identifier/quasi-identifier/proxy, purpose, accountable person, and decision **ALLOW/REVIEW/DENY**. Explain why email may be needed for notifications yet unneeded in the prediction vector.

### Task 3 — Data map and lineage

Diagram source → source-side projection → offline store → training snapshots → model artifacts → online store → inference → monitoring. Add notebooks, experiment logs, BI, providers, backups, and deletion/correction propagation. Indicate where copies can arise invisibly to the model.

### Task 4 — Minimal baseline

Select one or two explainable features for reminders. Propose the target label, prediction cutoff, data source, and suitable metrics. Exclude final attendance status from inputs.

### Task 5 — Coarser alternatives

From an exact timestamp, derive an **hour bucket** or **lead-time bucket**. Compare utility/risk and explain why generalization does not automatically prove anonymity.

### Task 6 — SQL allowlist

Write SQL selecting only required fields right at the database boundary. Require verified tenant scope and no `SELECT *`. Propose a test for when the producer adds `secondaryEmail`.

### Task 7 — Point-in-time historical count

Compute **prior_reschedules_count_capped** from events, ensuring `event_at` and `available_at` do not exceed prediction cutoff. Write a test for an event occurring early yet arriving late at the store.

### Task 8 — Train/test isolation

Design a temporal/entity split, fit imputers/scalers/encoders only on train folds, and keep the final holdout independent. Write a negative test for post-cutoff data leakage.

### Task 9 — Ablation and necessity review

Create a table comparing baseline, + candidate 1, + candidate 2 across utility, calibration, fairness, privacy risk, and operations. Recommend a decision when a metric increases minimally while proxy risk is high.

### Task 10 — Fairness and proxies

Assess whether **postal_area_code** or **reschedule_count** may carry proxy info related to affected groups. Distinguish sensitive data for fairness audits (if permitted) from model input features.

### Task 11 — Serving boundary

Write a Spring Boot DTO or pseudocode containing only approved numeric features; exclude contact email and `appointmentRef` from model payloads. Write a test for when `CustomerDTO` gains a raw note field.

### Task 12 — Feature store contract

Design a feature registry capturing owner, source, purpose, entity key, event/availability time, transformation, version, classification, consumers, TTL, and deletion propagation.

### Task 13 — Minimal monitoring

Propose metrics for feature drift, calibration, availability, and fairness where authorized; avoid logging raw input vectors or identifiable group-level outputs.

### Task 14 — DP and aggregation

If a dashboard requires monthly stats, design SQL aggregates and output controls instead of training a model. If proposing DP, state privacy unit, sensitivity, budget, composition, threat model, and avoid claiming privacy solely from “add noise.”

### Task 15 — AI/RAG data features

A pipeline builds embeddings from support notes containing emails. Propose extracting error codes/approved topics pre-ingest, source ACLs, provider policies, retention, and cleanup of raw OCR/embedding artifacts. Explain why vectors are not anonymous by default.

### Task 16 — Feature retirement

Feature `postal_area_code` was previously used but is now prohibited under the purpose. Design a runbook to stop offline/online materialization, update models, handle snapshots/backups/provider copies, assess retraining, and record per-sink evidence.

### Task 17 — Vendors and model providers

Draft a questionnaire: does the provider receive raw prompts/model inputs, retain logs/training data, who are subprocessors, which regions, what retention, how deletion is answered, and what evidence is verifiable.

### Task 18 — Test suite

Select at least 25 tests from the 100-scenario matrix, mandating cross-tenant, raw-PII projection, unknown labels, target leakage, feature approvals, offline/online parity, model egress, proxy/fairness, logging, and restore reappearance.

### Task 19 — Communicating results

Write a governance decision listing approved features, excluded features with reasons, utility and risk evidence, unverified copies, accountable owners, and review dates. Do not state “fully anonymized” merely because email was dropped from model input.

### Task 20 — Comparing with non-ML alternatives

Show that a report goal needs only monthly counts. Propose SQL aggregation, query permissions, small-group protection, retention, and tests. Explain when building predictive features is unnecessary.

### Suggested grading rubric

| Criterion | Passing indicators |
|---|---|
| Purpose | Exact decision, authority, and prediction time |
| Data minimization | No raw full-table export followed by later drops |
| Classification | Direct/quasi/proxy/inferred data identified |
| Necessity | Baseline, ablation, and incremental-value review |
| ML methodology | Train/test isolation and point-in-time correctness |
| Fairness/privacy | Evaluated within scope without exposing protected data |
| Implementation | Backend/source projection, model DTO, schema allowlist |
| Lifecycle | Source, offline/online, model, logs, backups have owners/retention |
| Audit | Verifiable metadata without raw PII |
| Evidence | Conclusions clearly state VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN |
| Business utility | Decision remains achievable without over-collecting data |

**General hint:** Start from **purpose and prediction time**, select minimum authorized source data, materialize only approved features, evaluate utility independently, and govern all downstream copies. Never bypass authorization merely because work is called an “AI experiment.”

## 36. Acceptance checklist for Feature minimization in Analytics and AI

### 36.1. Purpose, authority, and accountability

- [ ] Use case has an approved specific purpose and decision.
- [ ] Prediction cutoff and target label are precisely defined.
- [ ] Business/data/model owners and reviewers have clear accountability.
- [ ] Allowed consumers, recipients, and providers are verified.
- [ ] Feature approvals bind purpose, source, model/version, and environment.
- [ ] Legacy approvals are not reused for out-of-scope purposes.
- [ ] Exception review, validity period, and expiration exist.
- [ ] Reminder features are not automatically diverted to profiling/marketing.

### 36.2. Data, sensitivity, and necessity

- [ ] Data inventory covers direct IDs, quasi-identifiers, proxies, and inferred attributes.
- [ ] Raw free text, URLs, PII, and secrets are controlled prior to ingestion.
- [ ] Classification is maintained across transforms/embeddings/aggregates.
- [ ] Entity join keys are separated from model inputs when unneeded as features.
- [ ] Proposed features have specific business justification.
- [ ] Coarser or no-feature alternatives were compared.
- [ ] Minimal baseline and incremental utility review exist.
- [ ] Features are not promoted solely for metric gains while ignoring purpose.
- [ ] Hashed/pseudonymized/embedded data is not unconditionally called anonymous.
- [ ] Feature-set risk is evaluated when individually benign columns combine.
- [ ] Analytics aggregates check small groups and differencing where needed.
- [ ] DP is claimed only with verified guarantee design and proper accounting.

### 36.3. ML evaluation and fairness

- [ ] Post-hoc/target-leakage fields are excluded from model inputs.
- [ ] Event time/availability time are verified at prediction cutoff.
- [ ] Preprocessing/selection are fit inside training folds, never on test data.
- [ ] Appropriate time/entity/group splits and an independent final holdout exist.
- [ ] Model outputs are evaluated for utility, calibration, and robustness.
- [ ] Proxies/fairness are reviewed commensurate with decision and risk.
- [ ] Data used for fairness evaluation has separate purpose/permissions/retention.
- [ ] Small-group results capable of exposing individuals are not published.
- [ ] Model explanations do not expose raw out-of-scope feature values.

### 36.4. Pipeline, feature store, and serving

- [ ] SQL/data access layer uses source-side allowlists, not `SELECT *` to redundant snapshots.
- [ ] Feature registry includes source, owner, classification, transform, and policy version.
- [ ] Offline/online stores have permissions, TTL, freshness, and lineage.
- [ ] Train–serve parity tests cover transformations/schemas/versions.
- [ ] Features from unknown sources are not materialized automatically.
- [ ] Model serving uses explicit approved DTOs/schemas, rejecting unknown fields.
- [ ] CustomerDTO containing emails/notes is not serialized across model boundaries.
- [ ] Tenant/record authorization is enforced server-side.
- [ ] External model/vendor egress has tests against actual payloads.
- [ ] Feature store cache keys prevent cross-tenant access.
- [ ] Data quality errors do not print raw invalid rows into logs.
- [ ] CI/CD checks feature contracts and schema drift.
- [ ] New SDKs/providers/fields/pipelines trigger review.

### 36.5. Lifecycle, monitoring, and evidence

- [ ] Training snapshots, notebooks, and experiments have inventory/retention.
- [ ] Model checkpoints, logs, and backups have separate lifecycles.
- [ ] Monitoring uses aggregate/safe metadata when sufficient.
- [ ] Raw model input vectors are not retained in traces without purpose.
- [ ] Source corrections/deletions have a downstream propagation workflow.
- [ ] Feature retirement blocks new materializations/consumers.
- [ ] Old offline/online values and artifacts are handled per policy.
- [ ] Model retraining/unlearning is evaluated when needed without absolute promises.
- [ ] Backup restores apply current authorization/deletion decisions.
- [ ] Provider/vendor copies have contractual evidence and documented limitations.
- [ ] UNKNOWN/PARTIAL items always have owners and remediation plans.
- [ ] KPIs reflect actual data exposure, utility, fairness, and copy coverage.
- [ ] End-to-end tests verify boundaries, not just notebook feature lists.
- [ ] Test data uses synthetic fixtures where feasible instead of cloning production.
- [ ] Audits store minimal decision references/versions/metadata.
- [ ] Specialized QA, legal, and concrete contract terms are handled in dedicated reviews.

**Remember:** *Feature minimization* is the principle of **creating, storing, transmitting, and using only the features truly needed for an approved Analytics/AI purpose**, while protecting source data and derived copies across their lifecycle. It goes beyond metric-based feature selection: it demands examining **direct identifiers, quasi-identifiers, proxy/inferred attributes, re-identification, bias/fairness, point-in-time leakage, training/serving schemas, feature-store permissions, logging, retention, and deletion**. An effective approach **starts with a minimal baseline, queries via source-side allowlists, measures incremental utility and risk, promotes only in-scope features**, and maintains lineage and per-copy evidence. A model using three features does not prove data was minimized if training snapshots, embeddings, logs, or vendors still retain hundreds of raw fields.
