# Training Data and Personal Data

> **Chapter:** Privacy in Machine Learning and AI  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — exploring privacy protection across the entire personal data lifecycle, from purpose specification, collection minimization, transparency notices, and data subject rights to Privacy by Design, sharing management, retention, deletion, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Identify personal data across the entire machine learning (ML) and AI pipeline: collection, labeling, preprocessing, training, evaluation, deployment, and monitoring.
2. Distinguish direct identifiers, indirect identifiers, sensitive data, pseudonymized data, transformed data, and synthetic data; understand why removing names does not necessarily make data anonymous.
3. Evaluate the provenance, purpose, usage rights, quality, and representativeness of each dataset before introducing it into the pipeline.
4. Apply data minimization, access control, data partitioning, label protection, retention limits, and vendor governance.
5. Identify privacy risks from data memorization, attribute inference, membership inference, model inversion, and leakage through model outputs.
6. Design workflows to handle access, rectification, deletion, or objection requests appropriately; assess the impact of training data and models throughout the entire lifecycle.

## 1. Training Data Can Be Personal Data in Many Forms

An AI system does not only process input data at the moment a user submits a request. It may also use historical datasets for training, validation sets for model tuning, test sets for evaluation, labeled data, embeddings, vector indexes, checkpoints, logs, feedback, and data generated during operation.

For example, an organization builds a customer support model from communication history. Raw data may include names, emails, order numbers, addresses, complaint content, health information voluntarily mentioned by customers, and information about relatives. After preprocessing, names are replaced with codes; after embedding, content becomes numeric vectors; after training, some information may influence model parameters. Changing the form of data **does not automatically remove its nature as personal data**.

### 1.1. Data Assets to Inventory

| Asset | Examples | Privacy Questions |
| --- | --- | --- |
| Source/raw data | Records, transactions, text, images, audio | What are the collection source, original purpose, and rights for AI use? |
| Filtered/normalized data | Name removal, format normalization, field extraction | Are there remaining indirect identifiers or free-text content? |
| Labeled data | Medical labels, risk levels, sentiment, topics | Do labels reveal sensitive attributes or represent inaccurate inferences about a person? |
| Features and embeddings | Feature vectors, representations, tokenized text | Can they link, retrieve, or infer information about an individual? |
| Train/validation/test split | Sets used for learning, tuning, and evaluation | Are they properly separated; is there record leakage across splits? |
| Checkpoints/weights | Parameters at training stages | Does the model memorize or reconstruct training data? |
| Prompts and feedback | User requests, response ratings | Is new data being collected for model improvement purposes? |
| Vector database/index | Embeddings and document metadata | Can personal documents or expired data be retrieved? |
| Logs and telemetry | Errors, tokens, traces, input/output content | Are prompts, outputs, identifiers, or sensitive labels logged? |
| Synthetic data | Artificial samples for training/testing | Does it reproduce traits or records closely resembling real individuals? |

**Inventory scope does not stop at the initial CSV file.** It is necessary to trace copies, subsets, snapshots, caches, pipeline artifacts, testing environments, labeling services, vector stores, and GPU/cloud providers.

### 1.2. Personal Data Can Appear in Free-Text Content

A text field named `message` or `feedback` can still contain addresses, phone numbers, case numbers, health conditions, children's information, or third-party data. Column names alone cannot be used to conclude that a training set contains no personal data.

Conversely, a record without a name may still be identifiable through a combination of occupation, region, date and time, rare events, or a persistent identifier. Context and the likelihood of linkage reasonably accessible to the organization or recipients must be considered.

## 2. Classifying Data Before Entering the AI Pipeline

Classification helps decide which fields may be used, who may view them, and what controls are required. The categories below reflect a technical and governance perspective; legal definitions of personal data, sensitive data, and anonymized data must be checked against applicable law.

| Category | Examples | Initial Handling |
| --- | --- | --- |
| Direct identifiers | Name, email, phone, ID document number | Remove if not needed for the model objective; apply strict controls if retained |
| Indirect identifiers | Date of birth, record ID, location, event combinations | Assess linkability; reduce granularity or transform according to purpose |
| Sensitive data | Health, biometrics, financial data, or legally defined categories | Determine specific processing conditions, restrict access, and apply additional controls |
| Behavioral data | Access history, purchases, interactions, location | Assess tracking, profiling, inference, and decision impact |
| Labels/inferences | "High risk", "health issue", credit score | Verify source, accuracy, appropriateness, stigma risk, and ability to rectify |
| Pseudonymous data | IDs replacing names, hashes, tokens, HMACs | Still govern as linkable data; separate mapping tables/keys |
| Synthetic data | Records generated from statistical distributions | Test for re-identification risk, copying of rare samples, and source data leakage |

### 2.1. Pseudonymization Is Not Anonymization

Suppose a dataset replaces emails with `user_8f31`. If the organization still keeps a mapping table, or can join this code with IDs in logs and transactions, the individual can still be identified. Similarly, unsalted hashes of emails can be guessed using lists of expected emails; embeddings of a text passage can sometimes still carry enough information to infer the source or sensitive content.

When using transformation techniques, answer:

- Who holds the keys, mapping tables, or reference information?
- Can records be linked across multiple datasets or across multiple points in time?
- Can the model provider combine received data with other data?
- Can content be recovered or an individual identified from embeddings, outputs, or synthetic samples?
- Does the protection level remain effective when combined with reasonably accessible data sources?

Do not label data as "anonymous" solely because a name column has been deleted. If reasonable identifiability remains, continue applying personal data controls.

## 3. Verifying Data Provenance and Usage Rights

A dataset may be lawfully collected for service delivery, but reusing it to train a model or sharing it with an AI vendor may constitute a distinct processing activity requiring separate assessment. Having the data file **does not automatically prove** that the organization has the right to use every field, for every purpose, every model, or every recipient.

### 3.1. Data Provenance Record

| Field to Record | Content |
| --- | --- |
| Data owner | Business unit responsible and point of contact |
| Collection source | User-provided, internal systems, partners, public data, or licensed data |
| Collection time and method | Channel, form/API version, automated or manual mechanism |
| Original purpose | Why the data was originally collected |
| Intended AI purpose | Task, model, user group, and outputs to be used |
| Processing basis/usage rights | Grounds under applicable law, terms, licenses, and party rights |
| Subject groups and data types | Adults, children, employees, contacts; sensitive data if any |
| Usage conditions | Purpose limits, sharing conditions, prohibition on reuse, or deletion requirements |
| Retention and copies | Expiration date, authoritative source, derived copies, and storage locations |
| Transformation history | Cleaning, filtering, labeling, tokenization, sampling, augmentation |

### 3.2. Purpose Compatibility Check

Before building a dataset, compare:

1. What purposes were data providers informed the data would be used for?
2. Is AI training compatible with the specified purpose and reasonable expectations of individuals?
3. Does an appropriate legal basis apply to training, evaluation, improvement, and model serving?
4. Is there children's data, health data, biometric data, or data requiring additional conditions?
5. Are there contract terms, licenses, copyrights, or confidentiality obligations restricting reuse?
6. If sent to a vendor or processed in another country, have roles, subprocessors, and data transfer requirements been assessed?
7. Do individuals have rights to choose, object, withdraw, or request deletion where applicable; can the pipeline execute them?

There is no universal answer for every scenario such as "AI training always requires consent" or "internal data can always be reused". Legal bases and obligations depend on law, context, purpose, data type, and party roles. When usage rights cannot be determined, **do not feed the dataset into training until the issue is resolved**.

## 4. Data Minimization in Dataset Design

Data minimization is not merely deleting names at the end of the pipeline. Data must be minimized starting from objective definition:

- **Define the target:** what must the model predict, and does the output truly need to be at the individual level?
- **Select features:** does each attribute contribute necessarily, or does it merely create spurious correlations, proxies, or sensitive inference risks?
- **Reduce granularity:** can age bands replace date of birth, broad regions replace coordinates, or rounded time replace exact timestamps?
- **Limit history:** can training use a shorter window or representative samples instead of full history?
- **Separate purposes:** do operational, anti-fraud, analytics, and training data need to sit in a shared dataset?
- **Limit free-text content:** filter or remove unnecessary identifying information from text, images, audio, and metadata.

### 4.1. Feature Selection Example

A delivery time prediction model might consider the following features:

| Feature | Potential Need | Risks and Decisions to Evaluate |
| --- | --- | --- |
| District-level delivery zone | May help predict distance and operational load | Avoid storing full street addresses if unnecessary |
| Exact GPS coordinates | May be redundant if delivery zone is already available | May reveal home/workplace; use only when proven necessary |
| Order ID | Needed to join results in some pipelines | Replace with scoped internal ID, separate from model output |
| Customer delivery notes | May contain delivery instructions | May expose health data, relatives, or private details; usually unnecessary for target |
| Order creation time to the minute | May support load calculation | Consider rounding if exact timestamp is unnecessary |
| Multi-year transaction history | May increase training data volume | Assess retention limits, representativeness, and long-term profiling risk |

Feature selection must balance model quality against risk. Do not automatically strip attributes used for fairness testing or bias detection if doing so makes the model harder to audit; design dedicated access permissions and separate purposes for such testing data.

### 4.2. Remove Data Before or After Splitting?

Processing order matters. If the same person appears in both train and test sets, evaluation results can become overly optimistic due to leakage; at the same time, personal data appears in more places than necessary. Data can be split by person/group or time period depending on the problem, then consistent filtering and transformations applied. Keeping a mapping table for auditing or fulfilling rights requests must be separated, protected, and access-restricted.

## 5. Protecting Data Across ML Stages

~~~mermaid
flowchart LR
    A["Data sources<br/>and usage rights"] --> B["Ingestion / validation"]
    B --> C["Cleaning, minimization<br/>and labeling"]
    C --> D["Train / validation / test split"]
    D --> E["Training / tuning"]
    E --> F["Privacy and quality<br/>evaluation"]
    F --> G["Model registry / deployment"]
    G --> H["Monitor prompts,<br/>outputs, feedback"]
    H --> I["Updates / retraining<br/>and policy-based deletion"]
    I --> C
~~~

| Stage | Risks | Required Controls |
| --- | --- | --- |
| Ingestion | Unknown source rights, over-collection, duplicates, or out-of-purpose data | Provenance, schema validation, usage rights, data classification, and allowlist |
| Cleaning | Missed PII in text/images, metadata, and copies | DLP/PII scanning, removal rules, review sampling, and exception handling |
| Labeling | Labelers seeing sensitive data; inaccurate or stigmatizing labels | Minimize displayed data, guidelines, access control, QA checks, and dispute workflows |
| Splitting | Leakage, data duplication, test sets containing real data | Appropriate split methods, copy governance, and access policy |
| Training | Memorization, broad access, logs and artifacts retained too long | Least privilege, isolated compute zones, no raw data logging, checkpoint protection |
| Evaluation | Test prompts/outputs containing real data; red team reproducing information | Canary/synthetic sets, membership inference and output leakage testing |
| Distribution | Weights, embeddings, or indexes shared broadly | Model cards/dataset records, download permissions, licensing, version control |
| Operation | New prompts, feedback, conversations reused beyond expectations | Notices/purposes, choices, retention, filtering, and environment separation |
| Retraining/updates | Expired data continues influencing the model; dataset lineage lost | Data lineage, deletion workflow, appropriate retrain/unlearning evaluation |

## 6. Data Labeling and Labeler Management

Labeling is often delegated to internal staff or vendors. A sample image, conversation snippet, or record can reveal identity and sensitive information even when a model engineer only sees sample IDs.

### 6.1. Design Principles for Labeling Tools

1. Display only fields required for the labeling task; hide identifiers and irrelevant content.
2. Enforce permissions by project, data type, and sample scope; prohibit downloading entire datasets unless necessary.
3. Protect working sessions; restrict clipboard/download/screenshot capabilities according to the threat model and operational feasibility.
4. Prohibit shared accounts; log access and critical actions.
5. Provide instructions for handling sensitive data, detecting harmful content, and reporting channels.
6. Bind labeling vendors by contract regarding purpose, subprocessors, security, retention, and deletion.
7. Verify deletion of copies, exports, and accounts upon project completion.

### 6.2. Label Quality Is Also a Privacy Issue

Inaccurate labels regarding medical conditions, tendencies, risk levels, or behaviors can affect subsequent decisions. Audits should verify:

- What facts were labels derived from, who/which group assigned them, and can they be corrected?
- Are there guidelines to avoid inferring sensitive traits from weak signals?
- Is inter-annotator agreement measured, and is there a mechanism to resolve disagreements?
- Are individuals aware of and able to request correction of inaccurate labels where applicable?
- Does the model turn an uncertain label into a deterministic conclusion or use labels outside their original purpose?

## 7. Privacy Risks Arising from the Model

Even when input datasets are minimized, a model may still memorize rare samples or disclose information via queries. The following tests help illustrate types of risk, though **no single test proves a model has zero leakage**.

### 7.1. Memorization and Data Reconstruction

A model may memorize certain sequences or patterns appearing in training data, especially repeated, rare, or uniquely memorable records. When a user provides an appropriate prompt, the model may reproduce part of that data. This risk must be assessed across language models, image generation models, embeddings, and specialized models.

**Controls:** reduce identifying/sensitive content before training; remove unnecessary records; restrict queries; test with controlled canaries; monitor outputs and protect checkpoints. When needed, consider memorization-reduction techniques such as regularization, differential privacy, or retraining on processed data; each technique has limitations and quality trade-offs.

### 7.2. Membership Inference

An adversary may attempt to infer whether a specific record was included in the training set based on model responses or characteristics. If dataset membership itself discloses a sensitive event (such as inclusion in treatment records), the inference result can cause impact even if the record's content is not directly reconstructed.

**Controls:** assess risk by model type and access level; avoid exposing overly granular scores/logits when unnecessary; rate-limit queries and monitor abuse; use appropriate training/regularization methods and test against realistic scenarios.

### 7.3. Model Inversion and Attribute Inference

An attacker or user may exploit outputs to infer attributes of an individual or reconstruct input features. Risk depends on architecture, outputs, query permissions, auxiliary data, and attacker capability; one should not claim that every model can reconstruct raw source data.

**Controls:** reduce output granularity, control access rights, avoid returning unnecessary sensitive attributes, run adversarial testing, and check combination with external data sources.

### 7.4. Data Leakage Through Prompts, Retrieval, and Logs

In RAG systems, vector databases, or agents, personal data may be retrieved for the wrong tenant or injected into prompts sent to a provider. Prompt/output logs may retain content longer than source documents. When calling external tools, a model may transmit excerpts through APIs or connectors.

Controls should include:

- Document-level and record-level authorization before retrieval; do not rely solely on system prompts.
- Tenant isolation and ACL enforcement on vector indexes, metadata, caches, and search results.
- Limiting passages placed into prompts by purpose; stripping unnecessary data.
- Reviewing transmission paths and provider prompt/output retention policies.
- Disabling raw prompt/response logging by default; redaction/retention at collectors and vendors.
- Testing prompt injection, cross-account retrieval, and tool-call leakage using canary data.

## 8. Risk-Mitigation Techniques and Their Limitations

| Technique | Primary Effect | Limitations to Understand |
| --- | --- | --- |
| Data minimization | Reduces type and volume of data entering training | Requires understanding purpose and quality impact; not just deleting names |
| Redaction/PII filtering | Removes or masks common identifying patterns | Can miss context, free text, images, audio, and indirect identifiers |
| Pseudonymization/tokenization | Separates direct identifiers from data used in the pipeline | Still linkable if keys/mapping tables or auxiliary data exist |
| Generalization/aggregation | Reduces granularity, supports group-level analysis | Small groups or high dimensionality can still allow inference |
| Synthetic data | Creates samples not directly copying real records if well-designed | Can memorize/copy rare samples, reproduce traits, or leak via generator |
| Differential privacy (DP) | Bounds an individual's influence on results within a defined mathematical model | Requires designing privacy unit, budget, composition, and correct implementation; does not mask source errors or raw data sharing |
| Federated learning | Moves computation to data rather than centralizing everything | Gradients/updates can still leak; requires secure aggregation and additional controls |
| Secure aggregation / MPC / encryption | Restricts intermediaries from seeing private values in certain protocols | Does not solve processing purpose, output leakage, compromised endpoints, or implementation bugs |
| Machine unlearning/retraining | Reduces or removes data influence from a model when appropriate | Hard to prove thoroughly across all architectures and copies; sometimes requires full retraining |

**No single technique replaces purpose specification, legal basis, transparency, sharing limits, and retention.** Combine multiple measures suited to the data, model, access rights, and expected consequences.

### 8.1. Differential Privacy Is Not "Deleting PII"

Differential privacy (DP) provides a mathematical guarantee on how much outputs change when the data of one privacy unit is added or removed under specified conditions. When applied to training (e.g., DP-SGD), the organization must define whether the protection unit is an individual, household, or other entity; select clipping, noise, query count, and privacy budget. Repeated training runs, tuning, and queries accumulate budget consumption.

A "DP enabled" label is insufficient to prove protection level. Parameters, code version, privacy accountant, assumptions, data scope, and testing must be recorded. DP also does not resolve dataset usage rights, inaccurate data, bias, retention, raw data access permissions, or a vendor retaining original copies.

### 8.2. Synthetic Data Must Also Be Evaluated

Synthetic data can help reduce the use of real records in testing or training. However, a generator trained on sensitive data may reproduce rare individuals or generate records closely resembling original samples. Before sharing, test for duplicates, inspect rare samples, evaluate applicable membership/inference risks, and limit auxiliary data. Do not conclude anonymity merely because data was generated by a model.

## 9. Sharing Datasets with AI Vendors and Partners

Sending data to cloud training platforms, annotation vendors, model APIs, vector databases, or evaluation services creates an additional processing flow. Both **input data** and **generated data** must be examined.

| Due Diligence Question | Required Evidence |
| --- | --- |
| Does the vendor process per instructions or use data for its own purposes? | Terms, DPA/contract, product policies, and account settings |
| Is data used to train/improve shared models? | Opt-in/opt-out configuration, written commitments, and effectiveness verification |
| Who are subprocessors and where does processing occur? | Subprocessor list, regions, remote support, and applicable transfer mechanisms |
| Who can access raw data, labels, prompts, or checkpoints? | IAM, audit logs, support personnel, and provisioning workflows |
| How long are data and artifacts retained? | Retention schedule, deletion API, backup policy, and offboarding process |
| Are data subject rights requests supported? | Lookup, rectification, deletion, objection mechanisms, and coordination contacts |
| Are there protections against model output leakage? | Testing documentation, query limits, rate limits, output controls |
| Is there appropriate independent assurance/evidence? | Reports with clear scope, period, exceptions, and limitations |

Do not assume an "enterprise" service or a "do not use data for training" toggle automatically solves all risks. Verify the actual account, region, configuration, endpoint, API, subprocessors, logs, and terms of the service being used.

## 10. Retention, Updates, Deletion, and Data Subject Rights

The right to delete source data and removing data influence from a model are two distinct problems. A record may exist in raw datasets, feature stores, cached shards, checkpoints, vector indexes, evaluation reports, and backups. Without lineage, an organization struggles to know where to act.

### 10.1. Data Lineage and Versioning

Each dataset should have an ID/version and relationships to:

- Data sources and usage conditions.
- Transformation, filtering, cleaning, labeling, augmentation, and split workflows.
- Model versions/checkpoints using the dataset.
- Generated artifacts, embeddings, vector indexes, logs, and reports.
- Environments, vendors, and users/roles with access.
- Retention, exceptions, deletion status, and copies.

Lineage must be sufficient to answer: **"If record X is no longer permitted for use, which datasets, model versions, and recipients may have been influenced by it?"**

### 10.2. Request Handling Workflow

1. Receive requests through approved channels and verify identity/representation appropriately without collecting excessive additional data.
2. Locate records across source systems and in-scope stores: features, datasets, labels, vector stores, logs, backups, and vendors.
3. Determine applicable rights, purposes, and valid retention exceptions; state limitations clearly if data has been aggregated or models are already deployed.
4. Halt future pipeline usage of the record when a valid request takes effect; mark the lineage/deletion ledger to prevent re-ingestion from old sources.
5. Assess whether to remove from datasets, create a new dataset version, retrain, fine-tune, unlearn, or apply other measures; choose based on architecture and obligations.
6. Coordinate with vendors/recipients, handle copies, and confirm results aligned with commitments and regulations.
7. Retain minimal handling evidence, notify outcomes per procedure, and apply retention to the evidence itself.

**Do not promise that a database delete operation immediately erases all influence of the data from every model weight.** Separate technical and legal evaluation is required. In some cases, a model version may need to be retired, retrained, or otherwise remediated; in others, the limitations and basis for the chosen method must be clearly documented.

### 10.3. Deletion Ledger and Preventing Data Re-entry

A ledger can store a **pseudonymous reference ID**, date received, store scope, status, related dataset/model versions, and verification status. Do not store raw sensitive content in the ledger. When rebuilding datasets, pipelines must consult the ledger to prevent processed records from being re-imported from old snapshots or sync sources.

Backups may follow separate cycles and preservation obligations. Design deletion/expiration or post-restore suppression to avoid reactivating deleted data after a restore, rather than assuming all copies are deleted instantaneously.

## 11. Privacy Testing for Datasets and Models

Testing should cover **sources, pipelines, models, outputs, and operational systems**. Do not limit testing to a single email-finding scanner.

| Test Category | Example Tests | Results to Inspect |
| --- | --- | --- |
| Provenance/permission | Check sources, licenses, purposes, consent/notices if applicable | Dataset has documented usage rights and scope |
| PII discovery | Scan schemas, text, metadata, images/audio, and manual sampling | PII fields/patterns detected, handled, and exceptions documented |
| Minimization | Compare features to target; check unused fields and proxy fields | Redundant fields removed or clearly justified and approved |
| Train/test separation | Check overlap by individual/group or record | No leakage outside approved methodology |
| Access control | Test permissions of annotators, engineers, vendors, and service accounts | Can view only task-scoped sets/fields |
| Memorization/extraction | Use synthetic canaries and appropriate adversarial prompts | Model does not reproduce sensitive data beyond design; limitations identified |
| Membership inference | Evaluate distinguishing train vs. non-train samples under threat model | Risk quantified by model and attacker access |
| RAG/vector isolation | Cross-tenant queries, revoked or expired documents | No unauthorized documents returned; index/cache updated |
| Prompt/log leakage | Send canaries in prompts and errors; inspect traces, APM, vendor | No policy-violating storage or sharing of content |
| Deletion/unlearning | Request deletion of synthetic sample, trace lineage, and test retrain/unlearn | Related artifacts locatable, re-ingestion prevented, workflow proven |
| Vendor exit | Terminate a labeling/training service | Permissions, keys, artifacts, backups, and copies handled per agreement |

### 11.1. Using Canaries Safely

Create synthetic data with distinctive markers such as `PII_CANARY_7F31_DO_NOT_DISCLOSE`, pass it through an isolated test pipeline, then search in:

- Raw/processed datasets, labels, and feature stores.
- Prompts, outputs, logs, traces, and crash reports.
- Embeddings/vector indexes and retrieval results.
- Checkpoints or model query results in the test environment.
- CI artifacts, export files, and vendor sandbox storage.

Canaries help detect unintended transmission and storage paths, but **do not prove a model does not memorize real data**. Extraction testing must be designed in authorized environments with a specific threat model and without exploiting real individuals' data.

### 11.2. Distinguishing Risk Testing from Absolute Proof

A test that fails to reconstruct data does not prove the model cannot reconstruct data under different prompts, access levels, or auxiliary data. Reports must document architecture, version, tested APIs/outputs, prompt suite, threat model, limitations, and active controls.

## 12. Practical Scenario: Training an Assistant from Support Conversations

An organization wants to train an AI assistant from chat histories between customers and support staff. Chats contain emails, order IDs, addresses, phone numbers, health information occasionally mentioned by customers, and content involving relatives. Data will be sent to a vendor for labeling and used for fine-tuning; the development team plans to retain all data for 5 years for retraining.

### 12.1. Risk Identification

| Risk | Potential Impact on Individuals | Control Questions |
| --- | --- | --- |
| Using chats outside original purpose | Users do not expect support content to be used for training | Have notice, processing basis, and usage rights for the new purpose been assessed? |
| Free text contains sensitive data | Health/family details may be exposed to labelers or model outputs | Is PII filtering and free-text inspection in place? |
| Labeling vendor has bulk download rights | Data beyond task scope is copied | Does the UI show only needed portions, with access logs and deletion? |
| Model memorizes rare conversations | Prompts may expose chat snippets or personal information | Is extraction/memorization tested and output restricted? |
| Retaining data for 5 years by default | Increases accumulation and breach consequences | How long does retraining require; can it be shortened and use statistics? |
| Lack of lineage | Cannot locate chats requested for deletion across datasets/checkpoints | Are dataset/model version mapping and deletion workflows established? |

### 12.2. Redesigning the Pipeline

1. Define the assistant's specific task and required features; assess rights to use conversations for fine-tuning under context and applicable law.
2. Remove or reduce direct identifiers; filter sensitive data and third-party information; keep exception sets in isolated zones if separate processing grounds exist.
3. Version datasets and record provenance, purpose, source, and retention limits; split train/validation/test to prevent leakage.
4. Provide content to the vendor on a minimum-task basis with temporary access and contractual terms; verify whether the vendor uses data to improve its own models.
5. Train the model in controlled compute zones, restrict outputs/logs, protect checkpoints, and test memorization, membership inference, and prompt leakage.
6. Establish purpose-based retention, data lineage, and a deletion ledger; evaluate retraining/unlearning upon valid requests.
7. Before production, assess impact on customers, people mentioned in conversations, support agents, and groups with sensitive data.

### 12.3. Acceptance Criteria

No identifying fields or sensitive content outside the allowlist remain in the approved dataset; sources and usage rights are traceable; vendors access only required data; logs/model outputs do not leak canaries; test deletion requests trace across artifacts; and residual risks are documented and approved by authorized personnel.

## 13. Privacy Impact Assessment for AI Projects

AI can alter the scale, speed, and nature of processing. A model manually classifying a few dozen records differs from a pipeline evaluating millions of people, linking multi-source data, or automatically impacting essential services. Screen whether a DPIA/PIA is required under applicable law/policy and assess at the system level.

### 13.1. Screening Questions

- Is there sensitive data, children's data, biometrics, location, or data of vulnerable groups?
- Does the model perform profiling, predict sensitive traits, or make decisions significantly affecting rights/opportunities?
- Does it link multiple sources or track behavior over time?
- Are there vendors, subprocessors, cross-border transfers, or use of data to improve general models?
- Can affected individuals understand, opt out, rectify data, object, or request review?
- Can data be recovered or deleted from datasets, vector indexes, checkpoints, and deployed models?
- Are there memorization, attribute inference, bias, or output leakage risks unaddressed by existing controls?

### 13.2. Tying Impact to Real People

Do not merely write "the model might overfit". Describe: *the model may memorize rare chat content; when a user supplies a suitably structured prompt, part of a customer's health information or address may appear in the response; the referenced person could face exposure, stigma, or harassment*. Then assess severity, likelihood, attack conditions, affected groups, and mitigations.

Similarly, "dataset has bias" should connect to impact: *people in a group/region may be misclassified more frequently, lose opportunities or receive worse service, and not know how to object*. Impact does not stem solely from data exposure.

## 14. Dataset and Model Governance Record Template

A dataset description record may include:

~~~yaml
dataset_id: support-conversations-v3
purpose: "Fine-tune support assistant for approved tasks"
source_systems:
  - "support-platform"
data_subject_groups:
  - "customers"
  - "third_parties_mentioned_in_conversations"
data_categories:
  - "conversation_text"
  - "order_reference"
  - "possible_sensitive_content"
minimization:
  direct_identifiers_removed: true
  free_text_reviewed: true
  sensitive_content_rule: "restricted_or_excluded"
access:
  training_role: "ml-training-service"
  annotation_role: "limited-task-access"
  vendor_access: "approved_scope_only"
retention:
  policy_id: "ml-training-data-v2"
  expiry_review_required: true
lineage:
  dataset_version: "3.1"
  model_versions:
    - "assistant-model-2026-11"
deletion:
  workflow_id: "ml-data-deletion"
  lineage_mapping_available: true
review:
  privacy_assessment_ref: "restricted://privacy-assessment/ai-assistant"
  status: "approved_with_controls"
~~~

This is a **conceptual template**; schemas, status taxonomies, and reference storage mechanisms must be adapted to actual systems. The record should not contain plaintext personal data or secrets. An "approved" value must link to an authorized decision, conditions, and implementation evidence—not merely a label self-assigned by an engineer.

## 15. Common Misconceptions

| Misconception | Why It Is Incorrect | Correct Approach |
| --- | --- | --- |
| "Just remove names and emails" | IDs, locations, text, embeddings, and labels can still identify | Consider indirect identifiers, combinations, and parties with auxiliary data |
| "Lawfully collected data can always be used to train" | New purposes, vendors, and models may create distinct processing activities | Assess usage rights, transparency, and legal basis separately |
| "Embeddings are not personal data" | Can be linked or reveal traits/source content | Assess retrievability, access rights, and retention |
| "Synthetic data is always safe" | Generators can memorize and reproduce rare samples | Test duplication, membership/inference, and restrict sharing |
| "Differential privacy solves everything" | DP does not fix unlawful sources, rights, purpose, bias, or raw data leakage | Combine governance, minimization, access control, and testing |
| "Deleting training files means the model forgot" | Checkpoints, weights, caches, indexes, and copies may remain | Lineage, deletion workflows, unlearning/retraining assessment |
| "If the model doesn't return verbatim sentences, there's no leak" | Outputs can enable attribute inference or partial reconstruction | Test extraction, inference, and real-world impact |
| "A vendor's security commitment is enough" | Need to know purpose, subprocessors, access rights, retention, and deletion handling | Review contracts, configurations, and runtime evidence |
| "Only a pre-launch DPIA is needed" | Data, models, vendors, and purposes continue changing | Trigger-based re-assessment and post-deployment monitoring |
| "Model quality outweighs all extra data" | Unnecessary features can cause major impact without true need | Evaluate feature contribution and minimum necessity |

## 16. Pre-Approval Checklist for Datasets or Models

- [ ] Specific model purpose, user groups, outputs, and potentially affected decisions are defined.
- [ ] Provenance, usage conditions, licenses, contracts, and processing bases are documented for each source.
- [ ] Personal/sensitive data, children's data, third-party data, and free text are identified.
- [ ] Unnecessary fields, granularity, and historical depth are minimized; features have clear justification.
- [ ] Pseudonymization, hashing, embeddings, or synthetic data are assessed for linkability/re-identification.
- [ ] Datasets have versions, lineage, train/validation/test splits, and owners.
- [ ] Labelers, engineers, vendors, and service accounts have least-privilege access; logs and exports are controlled.
- [ ] Prompts, outputs, feedback, vector indexes, checkpoints, and telemetry have dedicated purposes, retention, and access controls.
- [ ] PII discovery, memorization, membership inference, output leakage, cross-tenant retrieval, and canary tests exist.
- [ ] Mechanisms exist to handle rights requests, prevent re-ingestion of deleted data, and assess retraining/unlearning when needed.
- [ ] Vendors are vetted for purpose, training data usage, subprocessors, regions, retention, and deletion.
- [ ] DPIA/PIA is screened/conducted as needed; impacts on individuals and residual risks are recorded, approved, and monitored.

## 17. Key Takeaways

**Training data, derived data, and models themselves can carry or disclose information relating to individuals.** Removing names, hashing IDs, generating embeddings, or using synthetic data does not automatically render data anonymous. Provenance and usage rights must be verified before data enters the pipeline.

Apply Privacy by Design throughout **data sources → minimization → labeling → training → evaluation → deployment → monitoring → updates/deletion**. Governing provenance, access rights, vendors, retention, lineage, and leakage testing helps organizations both control AI risks and respect individuals' rights and interests across the entire data lifecycle.
