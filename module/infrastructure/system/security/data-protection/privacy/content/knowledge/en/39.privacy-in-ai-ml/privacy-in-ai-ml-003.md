# Data Leakage in Machine Learning Pipelines

## 1. What Is Data Leakage and Why Does It Relate to Privacy?

A team builds a model to predict whether users will churn from a service. During data preparation, the team inadvertently includes a field that is only generated **after a user has already churned**. The model achieves near-perfect accuracy in evaluation reports, yet production performance drops sharply because that field does not exist at prediction time. This is a form of **data leakage** in machine learning evaluation.

In another scenario, developers log full requests, labels, training texts, and real data samples; then forward those logs to an observability platform or test repository accessible to many people. The pipeline runs properly from a technical standpoint, yet personal data has traveled to unnecessary locations. A model trained on sensitive data can also memorize certain examples and inadvertently disclose information through its outputs.

**Data leakage in machine learning pipelines** is a condition where information enters a step, dataset, component, or recipient **without authorization or at the wrong time/purpose**, skewing model evaluation, exposing data, enabling personal data inference, or crossing intended control boundaries. The term *data leakage* can refer to distinct issues; always specify which one is meant:

- **Evaluation-skewing leakage:** information from validation/test sets or from the future leaks into training, producing overly optimistic performance metrics.
- **Privacy/security leakage:** personal data, sensitive labels, identifiers, or re-identifiable information enters unauthorized locations, gets copied, or is disclosed.
- **Model-mediated leakage:** the model or retrieval system enables inference about training data, such as membership inference, model inversion, or extraction of memorized examples.

These three types can occur together but are not identical. A model with skewed test scores does not necessarily leak personal data; conversely, a pipeline can leak personal data even when the model is statistically evaluated properly.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the **Privacy in Machine Learning and AI** chapter examines data leakage across the entire data lifecycle: processing purpose, collection minimization, data preparation, training, evaluation, deployment, model sharing, retention, and deletion. Privacy by Design requires embedding controls directly into pipeline architecture rather than waiting until a file is discovered publicly exposed.

### After this lesson, you can

- Map data flows through pipelines and identify trust boundaries, copies, recipients, and retention limits.
- Distinguish leakage across train/validation/test splits from personal data leakage through logs, artifacts, feature stores, or models.
- Recognize model inference and extraction attacks at a conceptual level.
- Design dataset splitting, preprocessing, feature engineering, and access controls to reduce leakage.
- Establish prevention, testing, monitoring, and incident response controls when data goes to the wrong place.
- Link technical controls with DPIA/PIA, retention, data subject rights, and vendor management.

## 2. Viewing Pipelines as a Chain of Data Flows

An ML pipeline is rarely just a single training script. It may comprise:

1. Business, device, partner, or public data sources.
2. Ingestion, staging, raw data lakes, and format processing.
3. Cleaning, filtering, labeling, joining, and feature engineering.
4. Train/validation/test splitting, sampling, and augmentation.
5. Feature stores, data loaders, training environments, and hyperparameter tuning.
6. Model artifacts, checkpoints, optimizer states, evaluation reports.
7. Registries, CI/CD, inference APIs, batch scoring, and vector databases.
8. Logging, tracing, monitoring, human review, and downstream systems.
9. Backups, archives, partner sharing, and deletion/expiration workflows.

~~~mermaid
flowchart LR
    A[Data sources] --> B[Ingestion / staging]
    B --> C[Filtering, normalization, labeling]
    C --> D[Feature engineering]
    D --> E[Train / validation / test]
    E --> F[Training and evaluation]
    F --> G[Model artifact / registry]
    G --> H[Inference / application]
    H --> I[Logs / monitoring / downstream]
    B -.-> J[Backup / archive]
    C -.-> K[Feature store]
    F -.-> L[Checkpoint / experiment tracker]
    H -.-> M[Vector store / cache]
~~~

Every arrow is a **data transfer path** that must be understood: who owns it, what is the purpose, which fields cross it, what permissions the destination has, how long data is kept, and whether it can be exported or restored.

### Inventory Table of Potential Leakage Points

| Component | Data That May Appear | Typical Risks |
| --- | --- | --- |
| Staging/raw lake | Raw records, identifiers, payloads | Broad access, prolonged copying |
| Notebooks & personal machines | CSV, parquet, images, samples | Uncontrolled downloads, accidental sharing |
| Feature store | Attributes, labels, linkage IDs | Cross-source joins, overly broad queries |
| Train/validation/test | Examples, labels, rare groups | Cross-split leakage, re-identification |
| Experiment tracker | Params, metrics, samples, code | Logging sensitive inputs or samples |
| Checkpoint/model artifact | Weights, optimizers, buffers | May memorize or contain sensitive info |
| Vector store/embeddings | Vectors, source texts, metadata | Retrieval or reconstruction of content |
| Inference logs | Prompts, responses, user/session context | Retaining user content beyond purpose |
| Monitoring/support | Traces, exceptions, screenshots | Expanding who can view data |
| Vendor/cloud service | Processed data, copies, telemetry | Sharing and retention outside direct control |

Do not inspect only the primary bucket. Many copies originate from debugging, notebooks, local downloads, CI logs, or experiment reports. A pipeline diagram showing only the "happy path" while ignoring side paths will underestimate risk.

## 3. Leakage Between Train, Validation, and Test Sets

The goal of validation/test sets is to estimate performance on data the model has not learned under a defined evaluation protocol. When test information inadvertently influences training or model selection, the result is no longer an independent evaluation.

### 3.1. Common Forms

| Leakage Type | Example | Consequence |
| --- | --- | --- |
| **Train-test contamination** | A record or near-duplicate appears in both train and test | Model recognizes examples instead of learning generalization |
| **Preprocessing leakage** | Computing mean/std or feature selection across the full dataset before splitting | Test distribution info enters training |
| **Target leakage** | Using a field created only after the event being predicted | Artificially high scores; unusable in deployment |
| **Temporal leakage** | Randomly splitting time-series data without preserving order | Future data helps predict the past |
| **Entity/group leakage** | Transactions from the same person appear in train and test when evaluating on new users | Underestimates error on unseen individuals |
| **Duplicate/near-duplicate leakage** | Identical images, texts, or records split across sets | Model may memorize test examples |
| **Label leakage** | Labels or label-generating info placed directly into features | Model "knows the answer ahead of time" |

### 3.2. Target Leakage Example

The goal is predicting whether a customer will become overdue on payment within the next 30 days. A feature `late_fee_assessed_at` only appears after payment is already overdue. Using it to predict prior to the due date feeds future information into the model. Define **prediction time** clearly and allow only features already available at that time.

### 3.3. Splitting According to the Evaluation Question

No single splitting strategy suits every problem:

- If predicting the future, consider a **time-based split**: train on earlier periods, validation/test on later periods.
- If generalizing to new users, consider a **group split** by individual, household, organization, or related entity.
- If near-identical copies/variants exist, deduplicate or group by origin prior to splitting.
- If data is small or labels imbalanced, use appropriate evaluation strategies and document uncertainty rather than optimizing scores via leakage.

Splitting by user reduces statistical leakage but does not resolve privacy by itself. The test set still contains personal data requiring appropriate access controls, purpose, retention, and deletion measures.

## 4. Preprocessing and Feature Engineering: Where to Fit?

A common mistake is computing statistics across the whole dataset before splitting train/test:

~~~python
# UNSAFE for independent evaluation:
scaler.fit(X_all)
X_all_scaled = scaler.transform(X_all)
X_train, X_test = split(X_all_scaled)
~~~

Here the scaler has seen the test distribution. The right approach is placing preprocessing inside a pipeline and **fitting only on train**, then transforming validation/test using learned parameters:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression

numeric_features = ["account_age_days", "monthly_events"]
categorical_features = ["plan_group"]

preprocess = ColumnTransformer([
    ("num", Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scale", StandardScaler())
    ]), numeric_features),
    ("cat", Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encode", OneHotEncoder(handle_unknown="ignore"))
    ]), categorical_features)
])

model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=1000))
])

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)
model.fit(X_train, y_train)
score = model.score(X_test, y_test)
~~~

This example illustrates **preventing test preprocessing statistics from entering training**. Random splitting and `stratify` do not fit every problem, especially time-series data or multiple records per person. Select group/time splits aligned with the evaluation objective.

### Steps Often Left Outside the Pipeline

- Imputation, scaling, normalization, and encoding.
- Feature selection, dimensionality reduction, and dictionary learning.
- Target encoding, frequency encoding, and entity-level statistics.
- Oversampling/undersampling, SMOTE, and augmentation.
- Threshold selection, probability calibration, and hyperparameter tuning.
- Building vocabularies, tokenizers, embeddings, or dictionaries from the entire corpus.

Operations with parameters learned from data must be fit on the corresponding training portion within each fold. With cross-validation, preprocessing must repeat inside every fold—not fit once on the full dataset before CV.

### Care with Target Encoding

Computing average conversion rates per customer ID across all data before feeding training lets test labels influence features. Use out-of-fold encoding or appropriate smoothing, and rely strictly on information available at prediction time.

## 5. Privacy Risks in Data Preparation

Statistical leakage distorts model results; data preparation can also create direct personal data leakage paths:

### 5.1. Overly Broad Joins

An ML team joins event data with CRM tables to engineer features. The CRM table contains email, phone number, and address, though the model only needs customer tier. If the query runs `SELECT *`, every field can enter staging, notebooks, caches, or snapshots.

**Controls:** projection allowlists, data contracts, column-level permissions, restricted views, schema validation, and rejecting unapproved fields.

### 5.2. Copying Data to Notebooks and Staging

An analyst downloads production CSVs to a local machine to test algorithms, then shares the notebook with colleagues. Local files and cell outputs may retain data longer than the primary dataset.

**Controls:** managed analytics environments, isolated workspaces, appropriate synthetic/pseudonymized data, export disabled by default, auto-expiration limits, and sharing controls.

### 5.3. Labeling Containing Sensitive Content

Labelers may view health, children's, or private text data. Sending data to labeling vendors creates another recipient and may retain screenshots, downloads, or action logs.

**Controls:** field minimization, masking unneeded content, sample limits, access control, and training; assess vendors, subcontractors, processing locations, retention, and deletion processes.

### 5.4. Data Generated During Processing

Derived fields such as risk scores, embeddings, segmentations, labels, and behavioral clusters can still reflect or enable inference about individuals. Replacing IDs with random codes does not automatically anonymize these fields.

## 6. Leakage Through Logs, Experiment Trackers, and Model Artifacts

### 6.1. Logs and Tracing

Training libraries often log parameters, metrics, sample inputs/outputs, exceptions, and file paths. Debug code may print entire data batches or prompt contents. A single log can replicate across multiple observability systems with differing retention policies.

Avoid:

- Logging raw data rows, prompts, responses, or sensitive labels.
- Putting access tokens, API keys, signed URLs, or identifiers into experiment metadata.
- Writing raw requests/responses into shared traces.
- Uploading notebooks containing real outputs to issue trackers or open documentation systems.

Instead use pseudonymous references, aggregated metrics, schema allowlists, pre-write sensitive field filtering, and dedicated permissions/TTLs for experiment trackers.

### 6.2. Checkpoints and Model Artifacts

Model files can contain more than weights: optimizer states, schedulers, vocabularies, embedding tables, metadata, samples, or configs. Some complex object serialization formats can execute arbitrary code if loaded unsafely. Load artifacts only from trusted sources, verify signatures/hashes, and use safe formats suited to the ecosystem.

Sharing model artifacts internally or publicly must be evaluated based on:

- What types of data and for what purposes was the model trained?
- Is there a risk of memorizing or disclosing rare/sensitive examples?
- Do artifacts contain metadata, vocabularies, samples, IDs, or internal paths?
- Do recipients have appropriate permissions, contracts, and purposes?
- Are there distribution restrictions, deletion, or version revocation requirements?

### 6.3. Embeddings and Vector Databases

Embeddings are generally not human-readable like raw text, yet must not be assumed anonymous by default. Embeddings can aid reconstruction of features/semantics, link to source documents, or leak via queries and metadata combinations. Control access, retrieval purpose, document provenance, vector deletion upon source expiry, and evaluate reconstructability suited to the deployment model.

## 7. Model-Mediated Leakage: Inference Attack Types

### 7.1. Membership Inference

An attacker wants to know whether a specific record was included in the training set. They may observe confidence scores, logits, loss, or API responses if the system reveals excessive detail. Overfitted models or models trained on rare data can exhibit distinguishable signals between seen and unseen samples.

**Impact:** confirms a person used a service, had a condition, or belonged to a sensitive dataset, even if the organization never directly published the training set.

### 7.2. Model Inversion / Attribute Inference

An attacker attempts to infer attribute values or partially reconstruct features of training data from model outputs, especially with repeated queries or auxiliary knowledge. Results do not always reconstruct exact records, yet can expose private attributes.

### 7.3. Training Data Extraction / Memorization

Models can memorize rare sequences, repeated records, or emphasized training examples. Under certain conditions, queried outputs can expose learned sequences. Risk rises when training data contains secrets, free text, or verbatim identifiers.

### 7.4. Prompt/Data Leakage in RAG Systems

A retrieval-augmented generation (RAG) system may return documents a user is unauthorized to view if:

- Vector search lacks tenant/permission filtering prior to retrieval.
- Prompts contain documents from multiple users without context isolation.
- Response caches are shared across improper scopes.
- The model is asked to summarize search results over-fetched by the service.
- Logs record prompts, retrieved chunks, or responses containing personal info.

**Permissions must be enforced at data retrieval**, rather than simply instructing the model "do not disclose". Prompt guardrails do not replace authorization, tenant isolation, and retrieval controls.

| Leakage Type | Asset at Risk | Primary Controls |
| --- | --- | --- |
| Membership inference | Whether a person appeared in training | Reduce memorization, restrict API outputs, differential privacy where suitable |
| Model inversion | Personal attributes or traits | Minimize sensitive data, query limits, attack evaluation |
| Data extraction | Memorized examples or secrets | Strip secrets/PII from corpus, deduplication, extraction testing |
| RAG retrieval leakage | Other users'/tenants' documents | Pre-retrieval authorization, metadata filtering, cross-tenant tests |
| Artifact leakage | Checkpoints, metadata, vocabulary, samples | Artifact scanning, signed registry, permissions, and retention |

## 8. Stage-by-Stage Risk-Mitigation Controls

| Stage | Controls | Verification Evidence |
| --- | --- | --- |
| Intake | Purpose, source, basis, data contract, allowed fields | Data inventory, schema approval |
| Staging | Permission partitioning, encryption, TTL, disable unapproved export | IAM/config scans, access tests |
| Preparation | Goal-aligned train/test split, preprocessing inside pipeline | Split report, code review, reproducible experiments |
| Feature store | Field-level access, tenant/purpose scoping | Policy tests, query audits |
| Training | Isolated workspace, restricted logs, minimized data | Training config, log scans, access records |
| Evaluation | Independent testing, deduplication, leakage assessment | Dataset lineage, leakage test reports |
| Artifact | Scan metadata, test model memorization/extraction, sign artifacts | Registry reports, artifact hashes, approvals |
| Deployment | API authorization, rate limits, output restrictions | Red-team/test reports, policy configs |
| Monitoring | Monitor anomalous queries, outputs, drift, and privacy logs | Alert drills, monitoring dashboards |
| End-of-life | Delete data, checkpoints, caches, vectors, backups per scope | Deletion evidence, post-restore checks |

No single measure prevents all leakage. For example, encryption protects data at rest but does not stop an authorized user from exporting the entire dataset; differential privacy may mitigate some inference risks in suitable setups without fixing broken access controls, PII-leaking logs, or public buckets.

## 9. Privacy-Preserving ML Techniques and Limits

### 9.1. Data Minimization and De-identification

Before training, evaluate removing direct identifiers, substituting pseudonyms, coarsening time/location precision, binning, or keeping only essential features. Pseudonymization reduces direct exposure, yet data remains linkable via mapping tables or rare features. Separate keys/lookups, restrict access, and enforce retention limits.

**De-identification is not a single transformation.** Consider combinability with other data, group sizes, rarity, and recipient context.

### 9.2. Differential Privacy (DP)

Differential privacy is a mathematical framework bounding how much a computation's output can change when adding or removing an individual's (or defined data unit's) contribution. In ML, DP-SGD typically uses gradient clipping and noise to bound per-example/per-unit influence during training.

Parameters such as \(\varepsilon\) and \(\delta\) must be managed as a **privacy budget**; smaller choices generally yield stronger guarantees while potentially impacting utility. The protection unit (record, user, household), sampling, composition across runs, and reporting method must be explicitly stated.

DP **does not automatically solve**:

- Raw data processing rights prior to entering the algorithm;
- Unauthorized access to staging, notebooks, logs, or checkpoints;
- Data leakage between train/test;
- Misuse of purpose, vendor sharing, or retention;
- Leakage via metadata, prompts, caches, or data outside the DP mechanism.

### 9.3. Federated Learning and Secure Aggregation

Federated learning shifts part of training to devices or data-holding entities; raw data need not be centralized on servers. However, gradients/updates can still carry inferable or attackable information. Secure aggregation and DP can add safeguards, but threat models, participant counts, collusion, compromised devices, and logging must still be assessed.

Do not equate "data never leaves the device" with "zero leakage risk". Assess what information is actually transmitted and stored server-side.

### 9.4. Synthetic Data

Synthetic data can reduce real record usage in tests or demos, yet generative models can still memorize source examples or produce records closely resembling real individuals. Run disclosure/nearest-neighbor checks, ensure lawful bases for source data, and avoid claiming synthetic equals anonymous without evaluation.

## 10. Testing Leakage in Pipelines

A test suite should cover both **statistical leakage** and **privacy leakage**.

### 10.1. Dataset Tests

- Verify IDs or entity groups do not overlap across train/validation/test per split policy.
- Check exact duplicates and near-duplicates.
- Check whether feature timestamps occur after prediction time.
- Check whether labels or label proxies entered features.
- Verify preprocessing statistics are fit solely on train/fold.
- Confirm feature selection, target encoding, and augmentation sit properly inside cross-validation.

Example overlap check:

~~~python
def assert_disjoint(train_ids, validation_ids, test_ids):
    train = set(train_ids)
    validation = set(validation_ids)
    test = set(test_ids)
    assert train.isdisjoint(validation), "train/validation overlap"
    assert train.isdisjoint(test), "train/test overlap"
    assert validation.isdisjoint(test), "validation/test overlap"
~~~

This function checks only the ID **selected as the grouping key**. It will not catch near-duplicates, multiple IDs belonging to one person, or temporal leakage if the grouping key is inappropriate.

### 10.2. Log and Artifact Tests

1. Create synthetic fixtures with unique markers like `SYNTH-PRIVATE-MARKER-42`.
2. Run pipelines through ingestion, training, exceptions, retries, and monitoring.
3. Scan log sinks, experiment trackers, artifact metadata, CI outputs, and object storage within authorized scope.
4. If the marker appears outside approved locations, log a finding and avoid copying payloads into tickets.
5. Fix allowlists/redaction and re-run against the same fixture.

Never use real secrets as markers. Scan results prove cleanliness only for the scanned scope and environment; they do not guarantee external systems or uninventoried copies are clean.

### 10.3. Model Privacy Tests

- Membership inference audits on suitable test sets with clear baselines.
- Canary/secret extraction tests using synthetic data without embedding real secrets into models.
- Evaluating reconstruction or attribute inference under the threat model.
- Checking whether APIs return confidence/logits/top-k beyond operational need.
- Testing prompt injection and retrieval authorization in RAG.
- Assessing output caching, tenant boundaries, and rate limiting.

Test attack results should not be generalized beyond the tested model, version, dataset, and query permissions. Document attacker capabilities, access levels, query budgets, and limitations.

## 11. Examples of Pipeline Controls in Code and Configuration

### 11.1. Pre-Training Schema Allowlist

Do not load entire user tables into notebooks. Construct a feature view containing only approved fields:

~~~python
APPROVED_FEATURES = [
    "account_age_days",
    "monthly_event_count",
    "plan_group"
]

def select_training_features(frame):
    missing = set(APPROVED_FEATURES) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing approved features: {sorted(missing)}")

    unexpected_sensitive = {
        "email", "phone", "identity_number", "full_name",
        "message_body", "precise_location"
    }.intersection(frame.columns)
    # Additional guard; full schema validation is still needed at contract level.
    if unexpected_sensitive:
        raise ValueError(
            "Sensitive columns present in source; review data contract"
        )
    return frame.loc[:, APPROVED_FEATURES].copy()
~~~

This example intentionally fails when sensitive columns appear in the input DataFrame, forcing a review. In larger architectures, projecting columns directly at the source and enforcing column-level permissions is preferable; loading columns into memory before dropping them does not remove ingestion-layer risks.

### 11.2. Time-Based Splitting

~~~python
import pandas as pd

def temporal_split(data, timestamp_col, train_end, valid_end):
    times = pd.to_datetime(data[timestamp_col], utc=True, errors="raise")
    train = data.loc[times < pd.Timestamp(train_end)].copy()
    validation = data.loc[
        (times >= pd.Timestamp(train_end)) &
        (times < pd.Timestamp(valid_end))
    ].copy()
    test = data.loc[times >= pd.Timestamp(valid_end)].copy()
    return train, validation, test
~~~

This is a skeletal example. Cutoffs must be chosen based on prediction horizon, label window, label delay, and feature generation timing. If labels are observed over the next 30 days, avoid using data from within that window as pre-prediction features.

### 11.3. Dataset Lineage Metadata

~~~yaml
datasetId: "customer-churn-train-v4"
purpose: "Train model to predict service churn"
sourceRefs:
  - "approved-feature-view-v3"
schemaVersion: "features-3"
splitPolicy: "time-based-v2"
predictionTime: "daily-at-00-00-utc"
labelWindow: "next-30-days"
approvedFeatures:
  - "account_age_days"
  - "monthly_event_count"
  - "plan_group"
excludedFields:
  - "email"
  - "phone"
  - "message_body"
retentionPolicy: "ml-training-data-policy-v2"
ownerRole: "ml-data-owner"
reviewStatus: "approved"
~~~

All YAML values are illustrative. Dataset lineage should record schema version, sources, purpose, split policy, owner, and retention limit. Avoid placing real names, emails, IDs, or sample content into broadly readable metadata.

### 11.4. Model Release Gates

A model artifact should only be released after:

- Datasets and purposes are approved;
- Splits/preprocessing are verified against leakage;
- Artifacts, checkpoints, and metadata are scanned;
- Privacy attack evaluation is completed per threat model;
- Inference APIs enforce authorization, output limits, and log allowlists;
- Retention/deletion and model update/revocation procedures are defined;
- Residual risks are accepted by authorized decision makers per process.

## 12. Managing Personal Data Across the Model Lifecycle

A pipeline may have a lawful basis to process data for building a feature without automatically holding rights to use that data for every model, purpose, or subsequent training run.

### 12.1. Purpose and Legal Basis

Each dataset must answer:

- Is it used for training, validation, testing, fairness evaluation, or production monitoring?
- Have data subjects/sources been appropriately informed of the purpose?
- Is there a shift from the original purpose to a new ML purpose?
- Are sensitive data, children's data, or inferred data required?
- Are there usage conditions, sharing limits, or onward transfer restrictions from the source?

Do not treat public data as free for unlimited use. Website scraping, partner-supplied data, or pseudonymized data all require assessing purpose, legal basis, rights, and relevant terms.

### 12.2. Data Subject Rights in ML

Requests for access, rectification, deletion, restriction, or objection to processing may affect:

- Source records and join tables;
- Feature stores, derived features, labels, and snapshots;
- Stored training sets;
- Copies in experiments, notebooks, and artifacts;
- Model checkpoints and deployed models;
- Vector stores, caches, and RAG data;
- Vendor copies and backup systems.

**Deleting a source record does not automatically erase its influence from a model.** Feasibility and requirement for unlearning, retraining, pipeline exclusion, or applying exceptions depend on law, design, impact level, and technical viability. Organizations must define workflows, evidence, timelines, and appropriate responses; never promise that any model can surgically remove a person from weights via a single command.

### 12.3. Retention and Model Lifecycle

Define separate retention limits for:

| Asset | Example Retention Decisions |
| --- | --- |
| Raw source data | Retain per source purpose and applicable obligations |
| Prepared dataset | Keep only versions needed for training/reproducibility within approved limits |
| Test/evaluation set | Restricted access; avoid reusing as training data |
| Notebooks/exports | Short retention; delete after experiments; workspace controls |
| Feature store | TTL and history per feature computation need; minimize copies |
| Checkpoints/artifacts | Per model lifecycle, registry, usage terms, and deletion workflow |
| Vector store/cache | Synchronize deletion with source; run post-purge checks |
| Logs/metrics | Keep only needed metadata; dedicated observability retention |
| Backups | Lifecycle, permissions, and post-restore suppression workflow |

If retaining artifacts is required to reproduce research results, balance purpose, identifiability, and storage limits; **reproducibility is not a justification for retaining all personal data indefinitely**.

## 13. Data Sharing and Vendor Management in ML

Managed notebook services, cloud GPUs, data labeling services, model hosting, vector databases, and experiment trackers can all process personal data.

Before adoption:

1. Identify each party's role and actual processing purpose.
2. List transmitted data fields and metadata, including automated telemetry.
3. Verify processing/storage regions, subprocessors, and data transfer mechanisms if any.
4. Establish employee/vendor permissions, security, logs, incident handling, and data export capabilities.
5. Agree on retention, deletion, backups, offboarding, and support for individual rights.
6. Test actual configurations using synthetic data and traffic tests rather than relying solely on marketing docs.
7. Include vendors in data flow diagrams and DPIA/PIAs, updating whenever providers or features change.

Notably, an experiment tracking tool may log metrics, parameters, and samples by default; ML teams must verify settings before sending data. Unchecking one logging box does not prove other plugins, callbacks, or integrations have also stopped.

## 14. Impact Assessment and ML Risk Governance

When pipelines process large-scale data, sensitive data, children's data, profiling, or generate high-impact decisions, assess risk levels and conduct a DPIA/PIA if required by applicable law/policy.

### Illustrative Risk Register

| Risk ID | Scenario | Harm to Individuals | Controls | Required Evidence |
| --- | --- | --- | --- | --- |
| ML-R01 | Test data fit into scaler | Over-optimistic evaluation, flawed production decisions | Preprocessing in pipeline, test split | Code review, reproducibility report |
| ML-R02 | Raw PII enters notebooks/logs | Exposure to unauthorized personnel | Data projection, synthetic fixtures, log redaction | Schema scans, marker scans, access reviews |
| ML-R03 | Model memorizes sensitive examples | Extraction or inference of personal info | Data minimization, training controls, DP when suitable, extraction tests | Threat model, privacy evaluation |
| ML-R04 | RAG retrieval lacks tenant filter | Users read other people's documents | Pre-retrieval authorization, tenant filter | Cross-tenant tests, audits |
| ML-R05 | Vendor retains checkpoints past purpose | Data copies continue being kept or shared | Contract, retention, deletion verification | Vendor assessment, deletion records |
| ML-R06 | Source deleted but vector/feature store missed | Deleted data remains retrievable or usable | Lineage, deletion orchestration, restore tests | Evidence reconciliation |

Probability/impact scores, if used, must follow organizational methodology. Do not downplay harm simply because a model does not directly output people's names; an inference about health, finances, or participation can still cause substantial harm.

## 15. Monitoring and Responding to Detected Leakage

If data is found entering the wrong logs, artifacts, notebooks, or vendors, treat it as a scoped data and security incident—not merely deleting the visible file.

### 15.1. Response Sequence

1. **Validate signal:** what data, which source, which environment, does it involve personal info?
2. **Contain:** restrict read/download access, pause pipelines or sharing flows if needed, revoke links/credentials.
3. **Preserve evidence:** retain minimal necessary metadata and logs in restricted storage; avoid duplicating raw payloads.
4. **Determine scope:** notebooks, caches, experiment trackers, checkpoints, vendors, backups, and downstream systems.
5. **Assess impact:** data types, number of individuals, accessibility, usage, linkage, and inference risk.
6. **Remediate:** delete/revoke artifacts per lawful basis, fix policies and pipelines, handle copies, or retrain if needed.
7. **Evaluate obligations:** coordinate with privacy/legal leads on notifications and individual rights under applicable rules.
8. **Prevent recurrence:** RCA, CAPA, add automated tests, and monitor drift/configuration.

Do not immediately wipe all logs upon discovery if forensic evidence is needed; conversely, do not keep raw data indefinitely. Preserve evidence with defined scope, approver, purpose, and time limit.

### 15.2. Incident Closure Questions

- Has the leak path genuinely stopped across every data emission point?
- Are there downloads, clones, checkpoints, vectors, or reports elsewhere?
- Have recipient credentials or permissions been appropriately revoked?
- Must datasets be re-cleaned or models retrained?
- Do affected individuals need notification or support?
- Are automated tests in place to prevent the same bug when adding new features/SDKs/vendors?
- Who is accountable for confirming deletion and running post-restore checks?

## 16. Practical Scenario: Service Churn Prediction

**Context:** an organization wants to predict whether users will stop using a service in the next 30 days. Sources include activity history, subscription plan info, and support tickets. The pipeline uses object storage, Python notebooks, a feature store, an experiment tracker, a model registry, and an inference API.

**Initial design:**

- The team loads the entire CRM table into a notebook, including emails, phone numbers, and support message texts.
- Transactions are split randomly by row; the same account appears in both train and test.
- Target encoding and scalers are computed over the full dataset before splitting.
- The experiment tracker logs raw samples and exceptions containing request data.
- The model is exported alongside metadata and several examples for "easy debugging".
- Upon account deletion requests, the team deletes only CRM rows without checking the feature store, vector store, or artifacts.

**Risks:**

1. Evaluation metrics are not independent and do not reflect predictions for unseen users or future periods.
2. Identifying data and support content are replicated across multiple locations.
3. Logs and artifacts may allow others to view or extract information.
4. Data requested for deletion may persist in snapshots or retrieval systems.

### Remediation Plan

| Priority | Change | Acceptance Evidence |
| --- | --- | --- |
| P0 | Restrict notebook/tracker permissions and halt raw PII exports | Access reviews, log and storage re-checks |
| P0 | Scope copied data and recipients | Data lineage, scope report, and handling decisions |
| P1 | Create allowlisted feature view, drop email/phone/messageBody unless needed | Schema tests, query projections |
| P1 | Split by time or person per objective; deduplicate | Split reports, overlap tests |
| P1 | Place scalers/encoding/selection inside fold pipelines | Code reviews, CV reproducibility |
| P1 | Disable sample/raw payload logging; scan for markers | Artifact scans, telemetry tests |
| P2 | Extend deletion workflows to feature/vector/artifact stores and backups per policy | Deletion orchestration, restore reconciliation |
| P2 | Evaluate model memorization and output disclosure | Privacy attack reports per threat model |
| P2 | Update DPIA, vendor assessment, and release gates | Approval records, CI evidence |

### Self-Assessment Questions

1. If the same customer appears in both train and test, what can be mismeasured?
2. Why is fitting a scaler on the full dataset before splitting considered leakage?
3. Can an embedding without an email still constitute data relating to an individual?
4. Does deleting a source record automatically delete data in the feature store and model artifacts?
5. Does a high model score prove the pipeline protects privacy?
6. If a vendor prohibits inspecting internal logs, how should the DPIA document evidence limitations?

## 17. Checklist for Controlling Data Leakage in ML

| Category | Passing Criteria |
| --- | --- |
| Purpose | Datasets and models have clear processing purposes, sources, and owners |
| Data inventory | Raw, derived, labels, embeddings, checkpoints, logs, and backups are inventoried |
| Minimization | Feature allowlists exist with justification for each field |
| Split policy | Random/group/time splits match objective and prediction horizon |
| Preprocessing | Fit only on train/fold; no test or future statistics used |
| Deduplication | Exact/near-duplicates and group overlaps are checked |
| Feature lineage | Sources, availability timestamps, and rules exist per feature |
| Logging | No raw PII, secrets, requests/prompts, or out-of-purpose samples logged |
| Workspace | Notebooks, staging, and experiment trackers enforce access control, TTL, and export limits |
| Artifacts | Metadata/samples/checkpoints scanned; origins and distribution rights verified |
| Model privacy | Membership/extraction/inversion assessed under relevant threat model |
| RAG/vector | Pre-retrieval authorization, tenant boundaries, and synchronized lifecycles |
| Vendors | Roles, subprocessors, purposes, processing locations, retention/deletion defined |
| Rights | Access/rectification/deletion workflows exist with dataset/model impact assessment |
| Retention | Raw, prepared, logs, artifacts, vectors, and backups have separate limits |
| Incidents | Containment, evidence preservation, scoping, notifications, and CAPA established |
| Release | Approver sign-off, test evidence, and residual risk acceptance |

## 18. Key Takeaways

- **Data leakage has multiple meanings.** Train/test leakage distorts measured performance; privacy leakage moves personal data or information out of scope; model leakage enables inference or extraction of training data.
- **Pipelines extend beyond model fitting.** Staging, notebooks, feature stores, experiment trackers, checkpoints, vector stores, logs, vendors, and backups all require controls.
- **Splitting and preprocessing must respect timing.** Fit parameters on train/fold, split by entity or time when the evaluation question demands it, and check for duplicates and target leakage.
- **Models and embeddings are not anonymous by default.** Assess memorization, inference, linkage, and data retrieval risks.
- **Privacy-preserving ML is a suite of controls.** Minimization, pseudonymization, differential privacy, federated learning, and synthetic data each carry benefits and limits; none replace full authorization, retention, and purpose governance.
- **Privacy by Design must span the lifecycle.** Inventory sources and recipients, test thoroughly, log safely, fulfill data rights, purge copies, and re-assess whenever pipelines or models change.
