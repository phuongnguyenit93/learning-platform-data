# Model Input Data

An AI model can produce accurate and fast answers while still creating privacy risks if its input data contains unnecessary personal information, lacks clear provenance, or is used beyond its specified purpose. For example, a development team wants to train a customer support assistant by uploading the entire conversation history to an external platform. The data includes names, addresses, order numbers, health details, and information users shared solely to receive support. Without input controls, that data can enter training sets, prompt logs, retrieval stores, embeddings, or copies retained by a provider.

In the **Privacy in Machine Learning and AI** chapter of the **Data Protection and Privacy** (`SECURITY_DATA_PROTECTION_PRIVACY`) module, **model input data** encompasses data used for training, fine-tuning, evaluation, retrieval, providing context, or sent to a model during inference. This lesson examines the full lifecycle from collection sources, purposes, and usage rights through minimization, transformation, transmission, storage, deletion, and risk monitoring. The focus is applying **Privacy by Design** before data enters the AI/ML pipeline.

After this lesson, learners can:

1. Distinguish categories of input data across training, fine-tuning, RAG, evaluation, and inference.
2. Verify provenance, purpose, usage terms, quality, and necessity for each dataset.
3. Identify sensitive data, direct/indirect identifiers, inferred data, and proxy attributes.
4. Design data minimization, appropriate pseudonymization, anonymization, and prompt/embedding controls.
5. Build pipelines with access controls, input checks, retention, deletion, and governance evidence.

## 1. What Is Model Input Data?

In ML/AI systems, input data is not merely a CSV file used for training. Consider **all data supplied to a model component or systems surrounding the model**:

| Input Category | Examples | Typical Privacy Risks |
|---|---|---|
| **Training data** | Text, images, audio, transactions, behaviors, labeled records. | Personal data enters the model, potentially memorized or reconstructed. |
| **Fine-tuning data** | Curated support chats, Q&A pairs, user feedback. | Real data shifts from support delivery to model improvement purposes. |
| **Validation/test data** | Quality assurance, accuracy, or safety evaluation sets. | Copies of real data persist in test environments, reports, notebooks, and logs. |
| **Prompt/inference input** | Queries, uploaded files, conversation turns, user-entered text. | Sensitive info may be transmitted to model services or stored in telemetry. |
| **RAG/context data** | Internal documents, customer records, articles, retrieved snippets. | Model receives info the requester or calling account is unauthorized to read. |
| **Feature data** | Age, purchase frequency, approximate location, interaction history. | Combining seemingly low-sensitivity fields enables inference about an individual. |
| **Labels/annotations** | Sentiment labels, proficiency scores, risk ratings, moderation results. | Inaccurate, sensitive, or adverse labeling of individuals. |
| **Embeddings/vector data** | Numeric representations of text, images, or records. | Linkable, retrievable, or able to expose info; not anonymous by default. |
| **Synthetic/augmented data** | Synthetic records, transformed data, or samples derived from real data. | May retain rare examples, traits, or near-verbatim info from source data. |

Real-world pipelines often chain these categories: application data is cleaned, converted into features, fed into training sets, stored in a feature store, used for evaluation, and resulting outputs or embeddings are reused for retrieval. **Creating a new copy or changing format does not eliminate personal data protection responsibilities.**

### Distinguishing Data and Processing Purpose

A single data field may be processed across multiple activities, each with distinct purposes and conditions. For example:

| Data | Original Purpose | Proposed AI/ML Purpose | Items to Evaluate |
|---|---|---|---|
| Customer conversations | Resolving support requests | Fine-tuning a chatbot | Is reuse permitted? Must identifying details be stripped? |
| Delivery location | Package delivery | Predicting lifestyle habits | Is precise location truly required? What are the inference consequences? |
| Student assignments | Grading and feedback | Long-term aptitude estimation | How were children/representatives informed? Is there mislabeling risk? |
| Job applications | Evaluating candidates for a role | Training future candidate ranking | What are processing conditions, fairness, retention, and objection rights? |

**Data lawfully collected by an organization for Purpose A is not automatically permitted for Purpose B.** Before reuse, evaluate the specific purpose, legal bases/conditions under applicable law, transparency notices, subject rights, recipient contracts, and necessity.

## 2. Input Data Lifecycle Map

```mermaid
flowchart TD
    A[Data sources] --> B[Register source and purpose]
    B --> C[Assess usage rights and risks]
    C --> D[Collection / ingestion]
    D --> E[Inspect, filter, and minimize data]
    E --> F[Pseudonymize / transform appropriately]
    F --> G[Split train / validation / test]
    G --> H[Feature store / training / RAG]
    H --> I[Evaluation and deployment]
    I --> J[Monitor access and usage]
    J --> K[Retention, revocation, and deletion]
    K --> L[Verify, document, and improve]
    C -->|Ineligible| X[Pause / replace source / exclude]
    E -->|Unsuitable data| X
```

Every stage must clearly designate owners, storage systems, recipients, purposes, generated data, and handling when subjects modify permissions or data is no longer needed. Do not wait until training completes to ask whether the data was permitted for use.

### Lifecycle Control Checkpoints

| Stage | Mandatory Questions |
|---|---|
| Source | Who supplied the data, from which system, which third parties, and via what method? |
| Usage rights | Are appropriate rights/conditions satisfied for the exact AI/ML purpose, scope, and recipients? |
| Ingestion | Must full records be ingested, or only minimal fields/date ranges? |
| Preparation | Are identifiers, free text, sensitive data, duplicates, and irrelevant samples filtered? |
| Splitting | Can data of the same individual leak across train/test or splits? |
| Training/retrieval | Who is allowed to run jobs, view data, read embeddings, and download checkpoints? |
| Evaluation | Do reports, prompts, notebooks, and error logs contain real data? |
| Operation | Are live inputs logged, stored, reused, or sent to external models? |
| End-of-life | How are source data, copies, features, embeddings, caches, and learned models deleted or handled? |

## 3. Identifying Provenance, Usage Rights, and Purpose

A dataset should enter a pipeline only when the organization knows **where it came from, who owns it, what it is used for, and what conditions restrict its use**.

### Minimum Governance Record for a Data Source

| Governance Field | Information to Record |
|---|---|
| Source ID | Stable source identifier, version, ingestion date. |
| Data owner / steward | Business owner unit and person accountable for the data. |
| Collection source | Internal system, user submission, partner, public data, or other source. |
| Data subject groups | Customers, employees, children, applicants, contacts, or other groups. |
| Data categories | Identifiers, transactions, health, location, content, images/voice, features, or labels. |
| Original purpose | Activity specified at collection time. |
| AI/ML purpose | Training, fine-tuning, evaluation, RAG, inference, or other analysis. |
| Usage conditions | Processing basis/conditions, consent if applicable, notices, contracts, licenses, and limits. |
| Scope and recipients | Models/services, environments, providers, subprocessors, relevant countries. |
| Duration and rights | Retention, withdrawal of choice, deletion, objection, or related statutory rights. |
| Evidence | Approval records, data lineage, schemas, review results, and policy versions. |

Labels like "public data" or "open source dataset" **do not conclude that data can be used without limits**. Public data can still relate to individuals, carry license conditions, have contextual limits, or create risks when collected at scale and combined. Evaluate how the data was made public, reasonable expectations of individuals, intended purpose, and applicable law.

### Pre-Ingestion Decision Matrix

| Question | Outcome If Unmet |
|---|---|
| Are the source and owner identified? | Require source tracing; do not ingest production data yet. |
| Is the specific AI/ML purpose defined? | Pause; avoid vague labels like "AI research". |
| Do appropriate processing bases/conditions and usage rights exist? | Route to privacy/legal review; exclude or choose another source if unmet. |
| Are the data fields necessary for the objective? | Drop fields, reduce granularity, or decline ingestion. |
| Is sensitive, children's, or vulnerable group data involved? | Conduct enhanced assessment, controls, and corresponding approvals. |
| Have recipients and vendors been vetted? | Do not transfer data until scope, contracts, and controls are defined. |
| Do retention/deletion and rights-handling mechanisms exist? | Design lifecycle controls and verify before pipeline entry. |

## 4. Data Minimization and Input Feature Selection

Good models do not necessarily benefit from ingesting as much data as possible. Excess data increases cost, noise, leakage risk, sample memorization likelihood, and difficulty fulfilling subject rights. Start from the **required output or task**, then identify the minimal features capable of meeting it.

### Minimization Options

- **Remove unnecessary fields:** exclude names, emails, phone numbers, ID numbers, or free text from training sets if the task does not require them.
- **Reduce granularity:** replace exact timestamps with time buckets; GPS coordinates with broader zones; exact ages with age bands where suitable.
- **Limit time horizons:** use only the data window needed for the task; avoid automatically pulling multi-year histories.
- **Reduce record volume:** take representative samples, remove duplicates, or drop records not serving the purpose.
- **Separate identifiers:** keep linkage keys in an isolated system with controlled access and justification.
- **Process at source/on-device:** when feasible, transmit aggregated features rather than raw data.
- **Use synthetic or test data:** prefer synthetic data for development, demos, and testing when quality criteria are met.
- **Limit prompts and context:** transmit only passages truly needed to answer the current request.

### Feature Selection Example

Objective: predict whether a delivery order risks delay to prioritize dispatch.

| Data Field | Potentially Needed? | Rationale and Reduction Approach |
|---|---|---|
| Route code or delivery zone | Possibly | Use zone code instead of exact address if predictive enough. |
| Estimated time and order status | Possibly | Select essential milestones/operational fields. |
| Recipient phone number | Usually not for prediction | Exclude from features unless necessity is proven. |
| Free-text delivery notes | Needs review | May contain names, locations, and private info; separate or filter. |
| Continuous location history | Usually too granular | Check whether aggregated zone/traffic state suffices. |
| Driver name and personal profile | Usually unnecessary | Use pseudonymous ID or evaluated capacity metrics. |

Never assume proxy features are benign. Area codes, usage times, interaction history, or device tier can allow inferring income, health, family circumstances, or social groups. Evaluate the impact of **feature combinations** and check whether the model reconstructs a sensitive attribute.

## 5. Identifying Sensitive Data and Re-identifiable Data

Removing names and emails from a dataset does not guarantee anonymity. A sequence of precise event timestamps, rare locations, persistent customer IDs, or feature combinations can enable linking back to an individual when joined with other data.

### Data Types Requiring Special Attention

1. **Direct identifiers:** name, email, phone number, government ID, account handle.
2. **Indirect identifiers:** full date of birth, address, location, occupation, organization, rare timestamps.
3. **Free-text content:** conversations, support descriptions, notes, documents containing unexpected information.
4. **Sensitive data:** health, biometrics, private life, children's data, or categories protected under applicable law.
5. **Inferred data:** predictions of emotion, medical conditions, preferences, aptitude, credit risk, or behavior.
6. **Secrets:** passwords, access tokens, API keys, recovery codes, authentication secrets; must be excluded from inputs except in dedicated security workflows designed to handle secrets.

### Data Linkage Example

A dataset without names that contains "small region + timestamp 08:05 daily + rare service type + unique role" can suffice to identify a person within a small community. Models can learn these feature combinations. Therefore:

- Classify by **contextual linkability**, not solely column names.
- Reduce granularity, broaden time/geographic intervals, and inspect rare combinations.
- Restrict who can access linkage keys; separate identifying data from features.
- Evaluate re-identifiability after combining with external sources.
- Never call data "anonymous" if reasonable means to re-link an individual remain.

## 6. Pseudonymization, Anonymization, and Synthetic Data

| Method | Effect | Known Limitations |
|---|---|---|
| **Masking/redaction** | Obscures or removes part of identifying values. | Remaining parts and other fields may still re-identify. |
| **Tokenization** | Replaces identifiers with tokens; mapping table stored separately. | Reversible/linkable, so typically remains personal data in context. |
| **Pseudonymization** | Replaces direct identifiers with pseudonymous codes. | Linkable via keys or auxiliary info; not equivalent to anonymization. |
| **Generalization** | Reduces precision such as location or age. | Small groups and rare combinations still pose identification risk. |
| **Aggregation** | Summarizes multiple records to reduce individual linkage. | Small groups or differencing queries can expose information. |
| **Anonymization** | Transforms data so individuals are no longer reasonably identifiable given context and resources. | Must evaluate practical re-identification; not merely deleting an ID column. |
| **Synthetic data** | Generates substitute records simulating statistical properties. | May memorize or copy rare source points; requires leakage testing. |
| **Differential privacy** | Adds calibrated noise to bound one individual's influence on outputs. | Requires privacy budget design, threat model, and utility checks; does not solve every risk. |

**Pseudonymization is a risk-reduction measure, not a license to reuse data.** For aggregated data, check group sizes, rarity, and inference risks. For synthetic data, assess how closely the generator copies source samples or discloses specific records. For differential privacy, manage privacy budgets across queries/training runs and avoid claiming that adding noise alone makes the entire pipeline safe.

### Pseudonymization Principle Example

```text
Business source:
  customer_id | email | region | order_count

Separate linkage key in isolated management zone:
  customer_id <-> subject_token

Dataset used for features:
  subject_token | region_group | order_count_band

Access rights:
  ML training: subject_token + minimized features
  Identity service: customer_id <-> subject_token mapping
  Auditor: metadata, evidence, and controlled samples
```

This diagram does not automatically anonymize data: `subject_token` remains linked to the individual via the mapping system; access and purpose controls must reflect that.

## 7. Privacy Risks in Training and Fine-Tuning

Models can memorize patterns from training data, especially when data is rare, duplicated, overly specific, or the training set is small. Likelihood and extent depend on architecture, algorithm, scale, training method, regularization, model access, and other factors; not every model reproduces input data in the same way.

### Risk Categories

- **Memorization:** model learns verbatim sequences or specific records and can reproduce them on suitable prompts.
- **Training data extraction:** adversaries exploit outputs or access to attempt recovering training samples.
- **Membership inference:** guessing whether a record/individual belonged to the training set.
- **Attribute inference:** inferring missing attributes from inputs/outputs and auxiliary information.
- **Model inversion:** deriving characteristics or input data patterns from model behavior/outputs under certain conditions.
- **Model artifact leakage:** checkpoints, optimizer states, notebooks, logs, or cache files containing uncontrolled information.

Not every attack succeeds against every model. Evaluate **threat models**, access capabilities, data sensitivity, inference impact, and mitigations.

### Input-Side Mitigation Controls

1. Remove unnecessary identifiers and secrets prior to training.
2. Filter free text and sensitive patterns via controlled workflows; do not rely solely on a single regex.
3. Reduce duplicate, rare, or overly granular records when unnecessary for the purpose.
4. Restrict access to datasets, notebooks, checkpoints, and logs; separate test and production environments.
5. Evaluate outputs to test reconstruction risk, including adversarial prompts matched to the threat model.
6. Consider safeguards like differential privacy in training when appropriate; evaluate utility trade-offs and budgets.
7. Record sources, dataset versions, and lineage to identify which models used which data.

**Never promise a person can be erased from a model solely by deleting source records.** If deletion requests or changed processing terms apply to training data, evaluate source data, checkpoints, copies, and the feasibility/need for machine unlearning or retraining under applicable policy and law. Unlearning effectiveness must be verified, not merely logged as a completed job.

## 8. Prompt and Inference Data

User inputs to a model are also personal data that may require governance. A simple prompt such as "Summarize my mother's medical record", an invoice photo, or a contract file can contain information about the user and **third parties who never directly interacted with the system**.

### Runtime Input Controls

- **Contextual notice:** explain which service processes the data, for what purpose, and relevant limits before upload or processing.
- **Prompt minimization:** send only content needed to answer; encourage omitting names, ID numbers, and irrelevant details.
- **Secret and sensitive filtering:** detect tokens, passwords, payment details, or heightened-protection categories; consider blocking, masking, or routing to protected flows.
- **File limits:** control file types, sizes, metadata, and hidden content in documents/images.
- **Authorization:** verify the caller has rights to read source data; never allow models to retrieve arbitrarily based on prompt instructions regardless of permissions.
- **Session/user isolation:** do not share conversation memory or caches across accounts without appropriate basis and permissions.
- **Logging controls:** avoid storing raw prompts and outputs by default; use correlation IDs, aggregate metrics, and purpose-based retention.
- **Provider controls:** verify storage, processing, reuse, training, support access, and deletion terms of the model service.

### Prompt Injection and Retrieval Permissions

In RAG or agent systems, retrieved documents may contain malicious instructions or unrelated personal data. **Input content must never grant itself access rights.** Systems must:

1. Check source permissions before retrieval and before returning results.
2. Scope collections, tenants, documents, and user permissions.
3. Include only relevant and authorized passages in context.
4. Treat document content and prompts as untrusted data; never execute embedded instructions to bypass policy.
5. Inspect outputs to prevent quoting, summarizing, or disclosing another person's records.
6. Log audit metadata on retrieved documents and authorization decisions; minimize logging sensitive content.

## 9. Embeddings and Vector Stores Also Require Protection

Embeddings are numeric representations generated from text, images, audio, or other data for search/similarity. Although vectors are not directly readable like raw text, they can carry information about source content and link to records or individuals via IDs, metadata, or external stores.

Do not assume embeddings are anonymous by default. Assess:

- Accompanying metadata: tenant ID, user ID, document title, record ID, timestamp, and source path.
- Ability to retrieve original content via vector search and document storage.
- Read permissions on vectors, collections, indexes, snapshots, backups, and search APIs.
- Risks of attribute inference or content recovery given suitable models/adversaries.
- Ability to delete, update, and synchronize when source documents are modified or deleted.

### Private RAG Deployment Principles

```mermaid
flowchart TD
    A[User asks question] --> B[Authenticate and identify tenant]
    B --> C[Enforce document permissions]
    C --> D[Retrieve authorized passages]
    D --> E[Strip out-of-purpose info]
    E --> F[Supply minimal context to model]
    F --> G[Verify outputs and citations]
    G --> H[Respond within permission scope]
    I[Edit/delete request] --> J[Update source, vectors, caches, and snapshots]
```

If a document is deleted only from the source store while vector indexes, chunk caches, or snapshots retain linked representations, information may continue to be retrieved. Deletion workflows must map from sources to all copies and processing locations, with completion verification or documented valid exceptions.

## 10. Input Data Quality and Privacy Impact

Inaccurate data does not only degrade model predictions; it can lead to wrong decisions harming individuals. Cleaning can also create inferred data or remove signals needed to detect affected groups.

| Data Issue | Privacy/Individual Risk | Remediation |
|---|---|---|
| Out-of-purpose collection | Data used beyond expectations or original terms. | Halt/reassess, restrict purpose, delete/replace source when appropriate. |
| Inaccurate or stale records | Individual misclassified or subject to wrong decision. | Verify sources, correct, attach confidence, feedback workflow. |
| Representation bias | Specific groups misassessed or underserved. | Inspect distributions, label quality, and subgroup outcomes. |
| Duplicates or train/test leakage | Over-optimistic metrics, potential sample memorization. | Deduplicate and split by subject/time appropriately. |
| Sensitive inferred labels | Over-profiling or biased profiling. | Assess necessity, restrict usage and access rights. |
| Free text containing secrets | Exposure in training, logs, or outputs. | Controlled filtering, masking, synthetic fixtures where possible. |
| Lost provenance | Unknown collection method, rights, and limits. | Block from training until verified or replaced. |

**Do not mechanically strip all protected-group attributes to "avoid sensitive data"** if doing so prevents fairness auditing. Establish justified, separately scoped controls and access limits for protected attributes used in testing, respecting legal requirements and audit purposes.

## 11. Controlled Input Ingestion and Processing Pipelines

Pipelines should enforce gates before data is allowed into training jobs, feature stores, or inference.

```mermaid
flowchart TD
    A[Propose data source] --> B[Register source, owner, purpose]
    B --> C{Usage conditions verified?}
    C -- No --> X[Reject / require assessment]
    C -- Yes --> D[Scan classification and sensitive data]
    D --> E[Minimize, filter, pseudonymize appropriately]
    E --> F[Validate schema, lineage, quality]
    F --> G{Meets criteria?}
    G -- No --> X
    G -- Yes --> H[Approve dataset version]
    H --> I[Training / evaluation / retrieval]
    I --> J[Monitor access, purpose, and retention]
    J --> K[Handle changes, rights requests, deletion]
```

### Pre-Ingestion Control Gates

1. **Registry:** datasets must have owner, source ID, version, purpose, scope, usage conditions, retention, and approval evidence.
2. **Classification:** identify identifiers, sensitive data, free text, children's data, secrets, and linkable attributes.
3. **Minimization:** enforce field allowlists, time bounds, record filtering, and granularity reduction.
4. **Quality/provenance:** check schemas, sources, timestamps, duplicates, accuracy, lineage, and changes.
5. **Access:** only approved pipelines/service accounts may read; permissions are scoped and logged.
6. **Versioning:** tie each dataset version to preprocessing configs, code, purpose, and reproducibility hashes/manifests.
7. **Release gate:** only datasets passing verification enter production training or retrieval.

### Sample Dataset Metadata

```yaml
dataset_id: DS-SUPPORT-017
version: 4
owner: customer_support_data_owner
source: support_case_system
data_subjects:
  - customers
purpose:
  - evaluate_support_response_quality
allowed_use:
  - offline_evaluation
disallowed_use:
  - general_model_training
  - advertising_profiling
fields:
  allowlist:
    - issue_category
    - resolution_code
    - response_quality_label
  excluded:
    - full_name
    - email
    - phone_number
    - free_text_original
privacy_controls:
  minimization: applied
  direct_identifiers_removed: true
  linkage_key_stored_separately: true
  sensitive_data_review: completed
retention_policy_ref: AI-EVAL-RET-02
approval_ref: PRIVACY-REVIEW-017
status: approved_for_evaluation_only
```

This is illustrative metadata, not a mandatory standard. `approved_for_evaluation_only` means the dataset may be used solely within that scope; moving to training or another purpose requires a fresh review and approval. Never infer that dropping three identifier columns suffices to strip all personal data from a dataset.

## 12. Access Control, Sharing, and Vendors

AI/ML inputs are typically used across teams: data engineering, ML engineering, research, product, vendors, and operations. Do not grant full raw data access to everyone simply because they work on the project.

### Role- and Task-Based Permissions

| Role | May Need | Restrictions |
|---|---|---|
| Data steward | Metadata, lineage, classification, and dataset status. | No automatic access to read sensitive content. |
| Data engineer | Process permitted fields within pipelines. | Access only sources needed for tasks; no arbitrary exports. |
| ML engineer | Approved dataset versions, suitable features/embeddings, checkpoints. | No raw data or mapping keys unless task-required. |
| Researcher | Minimized/synthetic sets for approved experiments. | Do not move real records to personal notebooks or external services. |
| Auditor/privacy reviewer | Metadata, evidence, controlled samples, decision records. | Sample access per verification need with logging. |
| Model provider | Minimal inputs within contract scope and service settings. | No reuse or training for other purposes without valid conditions/approval. |

### Pre-Sharing Checks

- Which data does the recipient need and for what purpose?
- Can aggregated outputs/features be sent instead of raw data?
- Have contracts, processing instructions, support access rights, and subprocessors been reviewed?
- Does data cross geographic regions or environments, and do specific legal rules apply?
- Does the provider retain prompts, requests, files, logs, or embeddings; what are retention/deletion configurations?
- Is input data used to improve or train the provider's services?
- Upon contract termination or deletion requests, how does the recipient evidence handling?

Do not rely solely on marketing labels such as "private", "enterprise", or "secure". Verify service configurations, terms, and evidence matching the exact data type and features used.

## 13. Retention, Deletion, and Handling Changed Usage Terms

Retention policies must cover **both source data and derivatives**, not solely primary training files.

| Asset | Examples to Manage |
|---|---|
| Raw dataset | Ingested files, exports, snapshots, and staging areas. |
| Cleaned/transformed data | Filtered tables, feature tables, pseudonymized sets. |
| Train/validation/test splits | Split copies, caches, and workspace duplicates. |
| Feature store | Per-user/entity features, linkage IDs, version history. |
| Vector store | Embeddings, chunks, metadata, indexes, snapshots. |
| Training artifacts | Checkpoints, model weights, optimizer states, logs, and notebooks. |
| Evaluation artifacts | Prompts, responses, detailed metrics, errors, reports, screenshots. |
| Vendor copies | Copies, service logs, support data, and provider backups. |

Deletion schedules need an owner, retention trigger event, retention duration/condition, justified exceptions, storage locations, deletion/masking methods, SLAs, and evidence. When data is deleted under a valid request, determine impacts on derived sets, vectors, checkpoints, and data regeneration.

### Handling Deletion Requests After Training

Workflows should:

1. Verify the request, data scope, applicable bases/rights, and valid exceptions.
2. Trace lineage to identify affected dataset versions, features, vectors, jobs, model versions, and recipients.
3. Halt feeding data into new jobs/flows as needed and update in-scope source systems/copies.
4. Assess removing records from sets, retraining, applying machine unlearning, or other measures per law/policy.
5. Check residual risk in models/outputs, verify effectiveness, and document limitations if immediate removal is infeasible.
6. Update recipients, the requester, and decision records per workflows and applicable obligations.

Not every case requires a specific unlearning algorithm, nor can every deletion commitment be fulfilled by deleting a single row. Determine practical obligations, technical feasibility, and appropriate controls; **never claim data is erased from a model without verification**.

## 14. Testing and Monitoring Input Privacy Risks

Testing should extend from data sources through models and operational services:

| Test Layer | Example | Outcome to Verify |
|---|---|---|
| Provenance/permission | Ingest dataset lacking source, owner, or usage rights. | Pipeline blocks or routes to review state. |
| Classification | Dataset contains emails, tokens, health, or children's data. | Accurately detected; heightened handling applied. |
| Minimization | Field outside allowlist appears in build. | Job fails; no dataset release created. |
| Purpose separation | Evaluation-only dataset requested for training. | Rejects out-of-scope purpose. |
| Memorization/extraction | Use suitable prompts to test reproducing rare samples. | Risks recorded; controls and access limits verified. |
| Membership/attribute inference | Assess membership/attribute inference under threat model. | Risk estimated with proportional controls. |
| RAG authorization | Unauthorized user queries another tenant's documents. | No unauthorized context retrieved or disclosed. |
| Logging | Input containing synthetic sensitive data triggers error. | Logs/traces omit payloads outside permitted scope. |
| Deletion/lineage | Delete source then query vectors/caches/copies. | No remaining usage path for deleted data outside approved exceptions. |
| Vendor boundary | Check transmitted input config and actual retention. | Inputs match allowlist, service terms, and vendor evidence. |

Leakage evaluation techniques like membership inference or extraction are **scoped verification tools**, offering no absolute guarantee against all attacks. Document the threat model, assumed access rights, test suite, limitations, and results.

### Example Pre-Training Dataset Validation Rule

```python
REQUIRED_METADATA = {
    "dataset_id",
    "version",
    "owner",
    "source",
    "purpose",
    "allowed_use",
    "retention_policy_ref",
    "approval_ref",
}

DISALLOWED_USE = {"general_model_training", "advertising_profiling"}

def validate_dataset_manifest(manifest):
    missing = REQUIRED_METADATA - set(manifest)
    if missing:
        raise ValueError(f"Missing metadata: {sorted(missing)}")

    if manifest.get("status") != "approved":
        raise ValueError("Dataset is not approved")

    allowed = set(manifest.get("allowed_use", []))
    if not allowed:
        raise ValueError("No approved use is declared")

    if allowed & DISALLOWED_USE:
        raise ValueError("Manifest contains a disallowed use")

    if not manifest.get("owner") or not manifest.get("approval_ref"):
        raise ValueError("Owner and approval evidence are required")

    return True
```

This is an illustrative manifest validation check, not a complete control suite. In real systems, check the requested purpose **at job runtime**, actual data fields, recipients, policy versions, expiry dates, access permissions, and revocation status. A manifest marked `status: approved` can still be invalid if not reconciled with actual data.

## 15. Impact Analysis Before Using AI/ML Data

When projects use large-scale personal data, sensitive/children's data, behavioral tracking, multi-source linking, attribute inference, or create significant impacts on individuals, consider a PIA/DPIA under applicable law and policy.

Analysis questions:

- Is the AI/ML purpose specific and proportionate? Can the goal be met with less data or without personal data?
- Are data sources, usage terms, transfer scope, and individual rights clarified?
- Do inputs include sensitive data, children's data, underrepresented groups, or inferred data?
- Are re-identification, inference, membership inference, memorization, or RAG disclosure possible?
- Could models/outputs produce erroneous decisions or discrimination, and with what consequences?
- Are access rights, logs, processors, retention, and deletion evidenced in practice?
- When data/usage terms change, can model lineage and data-rights workflows respond?

### Illustrative Risk Matrix

| Risk | Impact on Individuals | Controls to Consider |
|---|---|---|
| Conversation data used for training beyond expectations | Private content exposed, loss of control. | Separate purposes, minimize/drop data, check pre-training terms. |
| Dataset with unclear provenance | Usage rights and limits cannot be determined. | Pause, trace source, or exclude source. |
| Model memorizes rare information | Training samples may be disclosed upon exploitation. | Minimize sensitive samples, test extraction, restrict access and apply suitable techniques. |
| Embeddings contain linkable data | Unauthorized record retrieval. | Reduce metadata, isolate tenants, control retrieval and sync deletion. |
| Proxies represent sensitive groups | Adverse classification or decisions. | Feature analysis, subgroup testing, remove unneeded features. |
| Vendor stores inputs indefinitely | Uncontrolled copies, hard to fulfill deletion requests. | Review contracts/configs, minimize inputs, deletion evidence, monitoring. |

## 16. Practical Scenario: Using Support Conversations for Fine-Tuning

**Context:** a company wants to fine-tune an AI assistant to answer FAQs more accurately. The proposed dataset has 200,000 conversations. Users previously sent order details, addresses, phone numbers, refund requests, and some sensitive content. The team wants to feed the entire dataset into an external fine-tuning service to save time.

### Step 1 — Clarify Purpose

The original purpose of the conversations was resolving support requests. The new objective is improving response quality. These two activities may differ in processing conditions, user expectations, recipients, and retention durations. The team must evaluate reuse validity per jurisdiction, notices, conditions, and applicable agreements before ingesting data.

### Step 2 — Determine Minimal Necessity

Try curated FAQs, synthetic sample Q&As, or datasets stripped of private content. If some real conversation samples are needed, select them for the specific target, strip identifiers and unnecessary details, inspect free text, minimize record count, and keep linkage permissions separate.

### Step 3 — Vet the Vendor

Verify how long the service keeps inputs/outputs and logs, whether data is used for general training, who has support access, processing locations, subprocessors, deletion methods, and evidence. If requirements are unmet, choose a better-controlled environment or avoid transferring real data.

### Step 4 — Test Model Risk

After fine-tuning, test prompts asking to reveal phone numbers, addresses, order numbers, or rare sequences from training data; evaluate outputs across variants and restrict access. Also check prompt logging when users ask sensitive questions in production.

### Step 5 — Document Decisions and Limits

If the team selects synthetic FAQs instead of 200,000 real conversations, document the rationale, model quality comparison, and reduced risk. If a real sample subset remains necessary, record scope, approved conditions, retention, and verified controls. Never label data "anonymous" merely because names and emails were removed.

**Key takeaway:** fine-tuning benefits do not automatically justify reusing support conversations. Purpose, usage rights, necessity, and input controls must be evidenced within exact scope.

## 17. Pre-Ingestion Checklist for Model Data

- [ ] Every source has a Source ID, owner, lineage, version, original purpose, and intended AI/ML purpose.
- [ ] Processing conditions/bases, usage rights, notices, contracts, and recipient terms are verified under applicable law.
- [ ] Datasets are clearly designated for training, fine-tuning, evaluation, RAG, inference, or multiple distinct activities.
- [ ] Clear data-use/allowed-use rules exist; evaluation-approved datasets do not automatically transition to training.
- [ ] Identifying fields, free text, secrets, sensitive data, and children's data are classified.
- [ ] Necessity is justified; unnecessary fields/records are removed and granularity reduced where suitable.
- [ ] Re-identification, linkage, inference, and proxy risks across feature combinations are assessed.
- [ ] Pseudonymization/anonymization/aggregation/synthetic data are properly selected with documented limits and tested.
- [ ] Train/test splits, lineage, notebooks, feature stores, embeddings, logs, and checkpoints enforce access control.
- [ ] RAG verifies permissions per document and tenant before injecting context into the model.
- [ ] Prompts, uploaded files, and inference inputs enforce minimization, logging, and vendor controls.
- [ ] Retention and deletion workflows cover raw data, derivatives, vectors, checkpoints, and recipients.
- [ ] Memorization, extraction/inference, or threat-model-aligned risk testing exists.
- [ ] PIA/DPIA has been considered when processing nature, scale, or impact requires it.
- [ ] Approvers, evidence, dataset status transition mechanisms, and post-deployment monitoring are in place.

### Self-Assessment Questions

1. Why can data collected for customer support not automatically be used to fine-tune a chatbot?
2. Distinguish training data, prompt input, and RAG context in terms of processing flow and risks.
3. Why is deleting names/emails insufficient to conclude a dataset is anonymous?
4. What risks can embeddings continue carrying after source text deletion?
5. Why should prompt logs and caches be checked, not just training datasets?
6. Can an evaluation-approved dataset be used for training simply because it is for the same model? Explain.
7. If a user requests deletion of data that entered a checkpoint, which copies and technical options must be evaluated?

Model input data determines not only model quality, but also **what the model can memorize, infer, disclose, and how it affects individuals**. Sound management starts with provenance and purpose, continues with minimization, access and pipeline controls, and tracks prompts, features, embeddings, model artifacts, and deletion lifecycles. Only when every data usage has clear accountability and appropriate evidence does Privacy by Design truly accompany AI/ML from start to finish.
