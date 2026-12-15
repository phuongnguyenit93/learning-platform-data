# Data Provenance and Usage Rights in Machine Learning and AI

## 1. Why Does Data Provenance Determine AI Validity?

A team building a language model wants to collect data from websites, open-source repositories, internal documents, and datasets purchased from vendors. Engineers can download the files, normalize them, and begin training. However, **being able to access or download data does not prove that the organization has the right to use that data for training, fine-tuning, evaluation, or providing AI services**.

A dataset may contain personal information, copyrighted content, trade secrets, data supplied under restrictive terms, or information collected for a different purpose. A public website may allow reading content without permitting large-scale automated scraping; a customer submitting data for support may not expect that data to be used to train a model for other customers.

**Data provenance** is information showing where data came from, how it was collected or created, who supplied it, what conditions apply, and key transformations during processing. **Data usage rights** define which activities an organization may perform with the data, for which purposes, within what scope, duration, location, and conditions.

Within the SECURITY_DATA_PROTECTION_PRIVACY module, this topic connects AI/ML engineering with privacy protection throughout the personal data lifecycle: purpose specification, collection minimization, transparency, Privacy by Design, sharing management, retention, deletion, data subject rights, and privacy impact assessments.

**Core principle:** before introducing data into an AI pipeline, at least three questions must be answered:

1. **Where did the data come from, and is it trustworthy?**
2. **Does the organization have the right to perform the exact intended activity?**
3. **Can those rights be evidenced, bounded, and enforced across the entire data and model lifecycle?**

### Learning Objectives

After this lesson, learners can:

- Distinguish data provenance, lineage, ownership, access rights, and usage rights.
- Verify conditions for using personal data in collection, training, fine-tuning, evaluation, inference, and output sharing.
- Evaluate data from public websites, open datasets, vendors, customers, and internal sources.
- Build provenance records, data contracts, and metadata for datasets.
- Manage restrictions on licenses, purposes, duration, territories, recipients, and subprocessors.
- Design workflows to handle access, rectification, deletion, or right withdrawal requests once data has entered a pipeline/model.
- Identify risks, evidence, and controls to include in a PIA/DPIA where appropriate.

## 2. Distinguishing Foundational Concepts

Terms related to data origin are often used interchangeably, yet they answer different questions.

| Concept | Question | Example |
| --- | --- | --- |
| Data provenance | Where did the data come from, how, and through which steps? | Downloaded from a vendor's data repository on a specified date |
| Data lineage | Which systems, transformations, and versions has the data passed through? | CSV → PII filtering → normalization → dataset v3 |
| Data ownership | Who holds rights or responsibilities over the data by law/contract? | Client organization, content author, or data subject |
| Data access | Who is permitted to access the data and under what conditions? | A data engineer has read permissions on an assigned bucket |
| Data usage rights | What may the data be used for and under what limits? | Internal analytics only; no commercial model training |
| Data license | Which actions do licensing terms permit or restrict? | Non-commercial use permitted; attribution required |
| Legal basis / lawful basis | Which legal ground for processing personal data applies? | Basis determined under applicable law and specific circumstances |
| Consent / permission | What choice/authorization has the individual or data supplier given? | Consent for a specific processing purpose when required |
| Data quality | How accurate, complete, representative, and fit is the data? | Erroneous labels, stale data, or source bias |
| Chain of custody | Evidence of receipt, custody, and transfer of data | File hashes, recipients, timestamps, and operation logs |

**Data ownership does not equal unrestricted usage rights.** An organization may own a database or pay to purchase a dataset yet still be constrained by data subject rights, copyright, contracts, confidentiality, or data protection regulations.

Similarly, **technical access rights do not equal lawful processing rights**. An employee may be able to read data in a bucket without having the right to feed that data into a training set.

## 3. Provenance Dimensions to Document

A useful provenance record must describe a data source specifically enough for someone else to audit and make decisions. Simply writing "Internet", "open data", or "vendor" is usually insufficient.

| Dimension | Content to Record | Example |
| --- | --- | --- |
| Origin | Organization, website, system, dataset, supplier | Public data portal of Agency X |
| Supplying party | Author, customer, partner, employee, vendor | Data provider under contract no. V-123 |
| Collection method | API, upload, scraping, export, survey, sensor | Authenticated API, scheduled ingestion |
| Timing | Receipt date, data period, collection timestamp | Snapshot dated 2026-11-30 |
| Scope | Country, language, individual group, record type | Vietnamese technical documentation |
| Original purpose | Why the data was initially collected | Handling customer support tickets |
| Rights conditions | License, contract, notice, choices, and restrictions | Service delivery only |
| Data categories | Personal, sensitive, public, confidential, synthetic data | Logs containing user ID and IP |
| Transformations | Cleaning, filtering, labeling, de-identification, joining | Strip emails, normalize Unicode |
| Recipients | Internal teams, contractors, cloud, model providers | ML team cloud account |
| Lifecycle | Retention, backups, updates, deletion, and retirement | Retain raw data per approved policy |
| Evidence | Source docs, manifests, signatures, hashes, approvals | Contracts, terms snapshot, review records |

Dates, retention periods, and version names in examples only illustrate documentation practices and are not universal time recommendations.

### Why Record Provenance at the Record or Record-Group Level?

A large dataset file may combine data from multiple sources with different rights. Assigning a single blanket license to the entire file risks accidentally applying Source A's permissions to Source B's data.

Provenance can be tracked at multiple levels:

- **Dataset-level:** primary source, purpose, contract, version, owner.
- **Record-level:** source or source group of individual records when feasible and necessary.
- **Field-level:** origin of attributes pulled from other systems or inferred.
- **Transformation-level:** transformations, filters, mappings, and code versions.
- **Model-level:** datasets/versions involved in training, fine-tuning, evaluation, or retrieval.

Granularity must balance traceability against avoiding creating unnecessary personal data stores. Provenance itself may contain IDs linking to individuals and must be protected accordingly.

## 4. Usage Rights Must Be Defined per AI Activity

There is no single "permitted for AI" label applying to every step. A source may allow statistical analysis but prohibit training; allow internal training but prohibit sharing data or models externally.

### AI/ML Lifecycle and Rights to Verify

| Activity | Items to Verify |
| --- | --- |
| Collection / acquisition | Are access and collection permitted for the method, scale, source, and purpose? |
| Storage / staging | Are storing copies, caches, backups, and intended storage locations permitted? |
| Cleaning / transformation | Is processing, filtering, combining, labeling, or creating derivatives permitted? |
| Feature engineering | Can personal attributes be used to create features, profiles, or inferences? |
| Training / pre-training | Do terms cover model training, model type, and deployment purpose? |
| Fine-tuning / adaptation | Do rights allow tuning models, adapters, embeddings, or checkpoints? |
| Validation / evaluation | Can data be used for testing, benchmarking, or comparing models? |
| Inference / retrieval | Can prompts, context, queries, and personal data be sent to models/APIs? |
| Output / distribution | Can outputs disclose data, proprietary content, or secrets? |
| Sharing / commercialization | Can models, datasets, outputs, or services be provided to third parties? |
| Retention / deletion | Are retention limits and deletion mechanisms established for data, copies, vectors, checkpoints, and model artifacts? |

### Example: Customer-Submitted Support Data

A customer submits a file containing transaction details in a ticket so support can troubleshoot an error.

- Processing the file to resolve the ticket may fall within the service scope and applicable conditions.
- Reusing the file to train a model supporting all customers is **a distinct purpose requiring separate assessment**.
- Masking names while keeping transaction IDs may still allow linkage to a person.
- Using the data as an internal benchmark or sending it to a model provider also requires reviewing corresponding rights and limits.

Do not assume that because a customer sent data to the organization, the organization is free to use it for all AI activities.

## 5. Distinguishing Processing Basis, Consent, and Content Licenses

These three concepts often appear together but do not replace one another.

### 5.1. Legal Basis for Processing Personal Data

A processing basis is the legal ground for personal data processing under the applicable framework. Determination must rely on law, organizational role, specific purpose, data type, relationship with the subject, and concrete circumstances.

A dataset with a copyright license permitting copying **does not automatically create a lawful basis to process personal data contained within it**.

### 5.2. Individual Consent or Choice

Where consent is the required basis or condition, evaluate whether consent is specific, informed, freely given, and demonstrable under applicable law. Choice scope must tie to actual purposes.

A person may consent to an organization processing data to deliver a service without necessarily consenting to AI training, advertising, or third-party sharing. Do not use a single broad, vague checkbox to legitimize all future purposes.

### 5.3. Copyright Licenses and Terms of Use

Licenses or terms of use may impose conditions on copying, modification, distribution, derivative works, attribution, share-alike, commercial restrictions, or other obligations. Read the exact version and scope.

A content license does not automatically resolve privacy rights of people depicted in the content. Conversely, having a basis to process personal data does not automatically grant copyright or intellectual property rights to the work.

### 5.4. Data Supplier Rights

A vendor may warrant that they "have the right to supply the data". The organization still needs to verify warranty scope, data origin, sublicensing rights, limitations, and liability if the warranty proves false. Do not treat a generic warranty statement as complete proof for all records.

### Illustrative Matrix

| Condition | What It Permits | What It Does Not Automatically Permit |
| --- | --- | --- |
| Public access | Viewing data in permitted ways | Scraping, long-term storage, training, or redistribution |
| Content license | Actions stated in the license | Processing personal data outside applicable legal bases/conditions |
| Dataset purchase contract | Rights granted within contract scope | Exceeding purpose, onward sharing, or transferring rights outside contract |
| Subject consent | Validly consented purpose and scope | Other AI purposes outside the choice |
| Aggregated/de-identified data | May reduce risk if substantive criteria are met | Claiming anonymity when linkage or re-identification remains possible |
| Database ownership | Owner rights under legal scope | Unlimited rights over all personal data inside |

## 6. Public Data, Web Scraping, and Open Datasets

A common reasoning error is: "The information is on the Internet, so anyone can use it." **Public visibility does not mean there are no privacy rights or usage restrictions.**

When collecting data from websites, review:

- Terms of use at collection time and licensing scope.
- Content or dataset licenses; copyright and database rights if applicable.
- Automated access policies, APIs, rate limits, and applicable technical rules.
- Personal data, sensitive information, and reasonable expectations of individuals.
- Original vs. new purpose, scale, combination methods, and retention period.
- Notice, choice, or opt-out/exclusion requests where appropriate.
- Risks of inferring sensitive information from seemingly benign content.
- Ability to revisit sources, update, and delete when necessary.

### 6.1. robots.txt Is Not a Blanket License

The `robots.txt` file is a mechanism instructing crawlers which paths a site owner asks bots to respect. It **does not grant copyright licenses, create a lawful basis to process personal data, or replace terms of service**. A site not blocking a path does not prove all uses are permitted.

### 6.2. Public Websites Can Still Contain Personal Data

For example, a page publishing a public staff directory containing names and work emails. Collecting millions of emails to build a model inferring workplace relationships, locations, or individual reachability may create an impact entirely different from the original publication purpose.

Organizations must evaluate collection by scale, purpose, legal basis, and expectations; do not use "publicly available" to bypass all controls.

### 6.3. Open Datasets

Open datasets may carry specific licenses. Verify:

- License name, version, licensor, and effective date.
- Conditions on attribution, share-alike, commercial limits, or distribution rights.
- Third-party data embedded in the dataset.
- Separate terms for specific subsets or records if aggregated from multiple sources.
- Rights scope for updated versions.
- Restrictions on personal data, sensitive data, or research-only data.

Do not just record "Open Data" or "Creative Commons"; identify the exact license and its conditions.

## 7. Data Provided by Customers, Employees, and Partners

Internal sources are not inherently risk-free.

### Customers

Data is submitted to fulfill contracts, transactions, support, or service delivery. Assess notified purposes, secondary-use scope, contract terms, and customer requests. Data may include information about other people uploaded by the customer, so verify the submitter's authority to supply it as well.

### Employees

HR data, performance reviews, recordings, access logs, and work metrics can be sensitive. Using data for AI employee scoring, behavior prediction, or performance classification can create severe impacts, especially in employment relationships with power asymmetries. Review legal requirements, transparency, necessity, and involvement of appropriate stakeholders.

### Partners

A partner may supply data under a contract with explicit limits. Check sublicensing rights, purpose, onward recipients, processing locations, and obligations to support subject rights. A data purchase contract should not be treated as an unlimited license.

### Operational Systems and Logs

Log data frequently contains IPs, emails, user IDs, session IDs, request payloads, error contents, or traces. When using logs to train anomaly detection models:

- Specify a distinct security purpose.
- Strip unnecessary fields, mask, or pseudonymize where appropriate.
- Restrict viewers, retention, and environments.
- Avoid feeding tokens, secrets, ticket contents, or sensitive URLs into training sets.
- Evaluate linkage of logs to accounts and re-identifiability.

## 8. Third-Party Data and Dataset Supply Chains

A vendor may purchase data from multiple upstream suppliers. A vendor signing a direct contract with the organization does not prove every source in the chain holds rights for the intended AI purpose.

### Questions to Ask

1. What is the primary origin of the data?
2. Does the vendor have rights to collect, store, modify, combine, and sublicense?
3. Do licenses permit use for AI/ML training and specific commercial products?
4. Is there personal or sensitive data? How are processing rights established?
5. Are there subprocessors, data brokers, or other third-party data sources?
6. Are there attribution conditions, distribution limits, or deletion requirements?
7. Can the vendor provide manifests, lineage, versions, and evidence per source group?
8. If a rights claim arises, can the vendor identify and isolate affected records?
9. If a source is found invalid, can affected datasets, checkpoints, and models be traced?
10. How does the contract allocate duties for information disclosure, investigation cooperation, and remediation?

### Illustrative Data Source Manifest

```yaml
dataset:
  dataset_id: support-docs-v3
  name: "Approved support documentation"
  owner: "ML Platform"
  created_at: "2026-11-30"
  version: "3.0"
  sources:
    - source_id: internal-kb-01
      source_type: internal_knowledge_base
      collection_method: approved_export
      purpose: "Answer internal support questions"
      personal_data_status: reviewed
      rights_status: approved_with_scope
      permitted_uses:
        - retrieval_evaluation
        - internal_fine_tuning
      prohibited_uses:
        - public_dataset_release
      retention_rule: "Per source policy and review decision"
      evidence_ref: "evidence://vendor-or-source-review-001"
  transformations:
    - step: remove_unapproved_fields
      code_version: "pipeline-2.4.1"
    - step: deduplicate
      code_version: "pipeline-2.4.1"
  approval:
    reviewer_roles:
      - privacy
      - legal
      - data_owner
    status: "illustrative"
```

This is an illustrative schema, not validation of an actual dataset or usage rights. Manifests should reference an access-controlled evidence repository. Avoid embedding raw personal records, confidential contract text, or document copies directly in widely accessible metadata files.

## 9. Assessing Usage Rights by Training Purpose

A right to "use data" must be decomposed into verifiable questions.

| Item | Pre-Training Question |
| --- | --- |
| Data subjects | Whose personal data is present? Is there third-party or children's data? |
| Purpose | Which model is trained, for what task, serving whom? |
| Processing basis | Which legal ground applies to the specific activity under law? |
| Rights scope | Does it permit ML training, fine-tuning, evaluation, and commercialization? |
| Model type | Internal model, customer service, publicly distributed model, or foundation model? |
| Processors | Which cloud, vendors, labeling services, and human annotators have access? |
| Derivatives | Do embeddings, features, labels, or synthetic data retain linkability? |
| Retention | How long are raw datasets, caches, training shards, and checkpoints kept? |
| Subject rights | Can individual data be located and processed in the pipeline/model? |
| Sharing | Will models, weights, outputs, or derived datasets be distributed externally? |
| Restrictions | Are there prohibitions on redistribution, deletion rules, or territorial limits? |
| Evidence | Can it be proven that rights were reviewed before the job ran? |

### Training and Inference Are Not a Single Activity

- **Training:** the model adjusts parameters from data. Data can influence learned weights and representations.
- **Fine-tuning:** using data to adapt an existing model; does not automatically remove rights issues from the base model or source data.
- **Evaluation:** using data to measure performance. Evaluation data also requires access control, retention, and protection.
- **Inference:** sending prompts, files, or context to a model to generate outputs. Data is still processed even when model weights are not updated.
- **Retrieval-augmented generation (RAG):** data is stored in a search/embedding store and retrieved upon query; this remains a processing flow, not "not using data for AI".
- **Model distribution:** distributing weights, adapters, model endpoints, or outputs can introduce new recipients and usage rights.

Do not conclude an activity is valid simply because a provider states "inputs are not used for training". Review logging, human review, abuse monitoring, retention, support access, subprocessors, and service terms as well.

## 10. Conditional and Time-Limited Usage Rights

A right may only be valid:

- For a specified purpose.
- During a license or contract term.
- Within a specific country/territory.
- For a particular model type or recipient group.
- Subject to non-redistribution, non-advertising, or attribution conditions.
- When specific safeguards, notices, or approvals are satisfied.
- For as long as the processing basis and purpose remain valid.

### Pipeline Rights Matrix

| Dataset | Internal Training | Commercial Training | Evaluation | Internal RAG | Public Dataset Release |
| --- | --- | --- | --- | --- | --- |
| A – Approved internal docs | Conditional | Requires further check | Conditional | Conditional | Not by default |
| B – Contracted purchased data | Per contract | Per contract scope | Per contract | Needs confirmation | Only if distribution rights permit |
| C – Open-licensed content | Per license terms | Per license terms | Per license terms | Per license terms | Per license terms |
| D – Customer tickets | Not permitted by default | Not permitted by default | May have separate scope | Only for scoped ticket handling | Not by default |
| E – Production logs | Requires purpose/basis review & minimization | Not by default | May be used for security testing with limits | Not by default | No |

This table only illustrates an evaluation structure. "Conditional" is not approval; conditions, approvers, and evidence must be documented. If essential legal bases or rights are missing, the appropriate status is pending rather than assuming permission.

## 11. Personal Data, Sensitive Data, and Re-identification

A dataset may lack names yet still allow identification when combined with other data. The following fields can be linkable:

- Hashed emails or transformed phone numbers.
- Cookie IDs, device IDs, IPs, persistent session IDs.
- Coordinates, timestamps, transaction histories.
- Voice, facial, or text embeddings carrying personal characteristics.
- Free text containing names, schools, workplaces, rare events, or private life details.
- Sets of rare attributes sufficient to distinguish a person within a small group.

### Pseudonymization Differs from Anonymization

**Pseudonymization** replaces direct identifiers with codes or separates mapping tables. If re-linkage is possible via keys, auxiliary tables, or reasonable information sources, the data may still constitute personal data under applicable frameworks.

**Anonymization** aims to ensure individuals are no longer identifiable by reasonable means in the relevant context. Re-identifiability, auxiliary data, costs, and available technology must be assessed; do not rely merely on stripping names.

**Hashing is not an automatic anonymization method.** Emails have predictable value spaces vulnerable to dictionary attacks without proper design; even when irreversible, a stable hash still links occurrences across records.

### PII-Filtered Data Still Needs Provenance

If a pipeline drops an email column, record:

- Pre-filtering source version.
- Removed fields and filtering rules.
- Evidence of checking hidden locations such as URLs, free text, and metadata.
- Post-filtering code/dataset version.
- Approver and permitted purpose.
- Limitations: inferred or linkable information may remain.

Do not claim "no personal data remains" after inspecting only a few structured columns.

## 12. Data Lineage: Tracing from Source to Model Artifact

In AI/ML, data rarely moves straight from source to model. It may pass through staging, cleaning, labeling, sampling, feature stores, embeddings, training shards, checkpoints, and model registries.

```mermaid
flowchart TD
    A[Source datasets] --> B[Source manifest / rights review]
    B --> C[Controlled raw staging]
    C --> D[Cleaning and filtering]
    D --> E[Curated dataset vN]
    E --> F[Labeling / feature engineering]
    F --> G[Training / fine-tuning / evaluation]
    G --> H[Checkpoints and model artifacts]
    H --> I[Model registry / deployment]
    E --> J[Vector store / retrieval index]
    J --> K[Inference context]
    I --> K
    B --> L[Retention, rights and deletion rules]
    L --> M[Review / revoke / impact workflow]
```

### Run Manifest for Every Execution

A training run should be able to answer:

- Which dataset IDs and versions were used?
- Which source IDs produced each dataset?
- Which versions of filtering, normalization, deduplication, and labeling rules ran?
- Which base model/checkpoint and hyperparameters were used?
- Who approved data usage, when, and under what conditions?
- Are there any rights exceptions or unverified sources?
- Which model artifacts, vector stores, and copies were produced?
- Which retention/deletion policies apply?

Example training manifest:

```yaml
training_run:
  run_id: "run-ml-2026-118"
  model_id: "support-assistant-v5"
  base_model: "approved-base-model-v2"
  dataset_versions:
    - dataset_id: "support-docs-v3"
      version: "3.0"
      rights_review_ref: "review-2026-044"
    - dataset_id: "faq-public-v2"
      version: "2.1"
      rights_review_ref: "review-2026-031"
  transformations:
    pipeline_version: "pipeline-2.4.1"
  outputs:
    - "checkpoint-118"
    - "evaluation-report-118"
  approval:
    data_owner: "ML data owner"
    privacy_review: "approved_with_scope"
    legal_review: "completed"
  unresolved_sources: []
```

This sample only illustrates governance metadata. Do not store tokens, raw personal content, or confidential contract terms in open manifests. References must point to access-controlled evidence stores.

### Note on Derived Data

Embeddings, vector indexes, features, labels, synthetic records, or checkpoints may continue containing or reflecting personal information. Changing format does not eliminate provenance, rights, and retention obligations. Evaluate retrieval, inference, linkage, and reconstruction capabilities according to the specific use case.

## 13. Can Synthetic and Derived Data Replace Original Data?

**Synthetic data** is generated by rules or models to simulate characteristics of source data. It can reduce reliance on real data in development, testing, and sharing, but does not automatically guarantee anonymity.

Risks to evaluate:

- Generative models may memorize and reproduce rare samples from training data.
- Synthetic samples may closely resemble a real individual.
- Synthetic distributions may reveal the presence or traits of small groups.
- Derived data may still carry copyright, confidentiality, or source restrictions depending on law/contract.
- Generating synthetic data also processes personal data and must be assessed.

### Verification Steps

1. Identify sources and usage rights of input data.
2. Describe the purpose of generating synthetic data and its recipients.
3. Evaluate similarity, rare records, membership inference, or memorization risks where appropriate.
4. Test re-identifiability against reasonably available auxiliary data.
5. Control outputs, retention, and distribution.
6. Document assessment limitations; do not label anonymous without sufficient evidence.

Synthetic data helps reduce risk, but is **not a shield to bypass source data rights or accountability for the generation process**.

## 14. Handling Data Subject Requests in AI Pipelines

An individual may request access, rectification, deletion, restriction, or exercise other rights under applicable law. If their data traversed multiple pipelines, handling it is not just deleting one row in a source table.

### Locations That May Hold Copies

- Initial collection systems and raw staging.
- Curated datasets, train/validation/evaluation splits.
- Feature stores, label stores, vector databases, and search indexes.
- Caches, object storage, exports, backups, and annotation repositories.
- Training shards, checkpoints, adapters, model registries.
- Logs, audit trails, telemetry, and support tickets.
- AI/ML vendors, labeling services, and subprocessors.

Not every right in every framework applies identically or automatically mandates deleting all artifacts. Verify legal grounds, scope, exceptions, and feasibility under applicable law.

### Controlled Handling Workflow

1. **Verify request:** authenticate the requester via appropriate methods while minimizing extra data collection.
2. **Determine scope:** locate data sources, records, purposes, and associated dataset/model versions.
3. **Classify obligations:** evaluate applicable rights and statutory/contractual retention exceptions.
4. **Halt out-of-scope processing:** exclude records from future pipelines/jobs when required and permitted.
5. **Process copies:** delete, rectify, lock, or restrict data across relevant systems per decision.
6. **Assess artifacts/models:** check whether data entered training or only inference/retrieval; select substantiated measures.
7. **Coordinate with recipients:** transmit requests and track confirmations with vendors/subprocessors.
8. **Verify and document:** evidence of outcomes, exceptions, limitations, and completion dates.
9. **Respond to subject:** communicate clearly within obligation scope; do not claim total deletion unless proven.

### Training Data Differs from Retrieval Data

- For RAG, data can be deleted from vector indexes or source stores and stop being retrieved, though backups and logs still require review.
- For training, data may influence model parameters. Deleting a record from the current dataset does not prove the model has "forgotten" it.
- For inference APIs, inputs may be logged or retained at a provider even if the model is not retrained.

**Do not promise that deleting source data equals completely erasing influence inside the model.** Evaluate measures suited to the model and request—such as excluding from future runs, retraining, machine unlearning, or other verifiable methods; feasibility and legal requirements must be assessed separately.

## 15. When Must Data Be Deleted, Excluded, or Models Retrained?

Usage rights can terminate due to license expiration, contract changes, choice withdrawal where applicable, discovery of an invalid source, or valid subject requests. Organizations need a **rights-loss response workflow**.

| Situation | Steps to Evaluate |
| --- | --- |
| License expires | Halt restricted actions; review datasets, outputs, and model artifacts per terms |
| Vendor reports defective source data | Quarantine affected datasets/versions and runs; verify scope |
| Subject submits valid deletion request | Locate source/derived data and execute per obligations |
| Unexpected PII discovered in training data | Stop using affected sources/records, assess impact, and remediate |
| Vendor terms change purpose | Re-review usage rights; do not auto-accept changes |
| Subprocessor loses approval | Halt/reroute flows and handle transferred data |
| Model outputs reproduce sensitive info | Investigate sources, assess leakage, and implement reduction/removal controls |
| Source dataset overwritten by new version | Maintain lineage/versions; do not overwrite away tracking of used datasets |

### Retraining and Machine Unlearning

- **Retraining:** creates a new model from an adjusted/excluded dataset. Can be resource-intensive and does not automatically prove all old copies/outputs are gone.
- **Machine unlearning:** techniques aimed at reducing or removing the influence of specific data in a model. Effectiveness depends on method, architecture, data, criteria, and testing; do not treat the technique name as a guarantee.
- **Model replacement/withdrawal:** swap the active model or retire artifacts when required rights or controls cannot be demonstrated.
- **Output restriction:** temporarily restrict features, queries, or retrieval paths if disclosure risk is detected during investigation.

Retain run history, checkpoints, and decisions sufficiently to trace impact. Never overwrite model registries in ways that blind the organization to which artifacts used problematic data.

## 16. Managing License Restrictions and Attribution Obligations

Some licenses permit data use under specific conditions. Organizations must translate conditions into enforceable controls.

Examples of conditions that may appear (read the actual license; do not infer from name alone):

- Author/source attribution.
- Preserving copyright notices or terms upon distribution.
- Sharing works/derivatives under corresponding terms.
- Non-commercial use only.
- Prohibiting redistribution of datasets or substantial copies.
- Not removing origin notices or markers.
- Restricting use to specific territories/durations or service types.
- Prohibiting certain sensitive purposes or requiring separate approval.

### License Compatibility

When a dataset combines multiple sources, check whether conditions conflict. For instance, one source restricts distribution while another requires sharing derivatives under specific terms. Do not merge everything and apply the most permissive license label.

An internal compatibility matrix may record:

| Source | License/Version | Commercial Use | Redistribution | Attribution | AI Training | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| Source A | License X, v1 | Per terms | Conditional | Yes | Scope verification needed | Pending |
| Source B | Contract B-17 | Per contract | Not by default | Per contract | Internal fine-tuning only | Conditional |
| Source C | Public domain claim | Needs source/subject check | Per confirmed basis | Optional | Needs privacy check | Review |

The values above are purely illustrative. **AI training is not always explicitly mentioned in licenses**, requiring analysis of terms, intellectual property law, and specific context rather than assuming permission or prohibition.

## 17. Verifying Provenance Quality and Integrity

Usage rights must not merely exist on paper; verify that the running dataset matches the assessed dataset.

### Technical Checks

- File/snapshot hashes or fingerprints to detect unexpected changes.
- Manifests containing dataset ID, version, source, and transformations.
- Schemas and field allowlists; preventing unexpected PII columns from being added.
- Checks for duplicates, record counts, nulls, drift, and corrupted data.
- Inspection for sensitive fields in free text, metadata, URLs, images, and OCR where processed.
- Cross-checking pipeline/code versions against approval records.
- Read/write access controls on raw datasets, curated datasets, and model artifacts.
- Auditing dataset exports or copies.
- Checking backups and expiration/deletion mechanisms.
- Maintaining links between source manifests and training runs.

### Signals Requiring Dataset Quarantine

- Source or data supplier cannot be identified.
- Licensing terms lack clear scope or no archived version exists.
- Vendor cannot substantiate sublicensing rights.
- Unexpected sensitive personal data is present.
- Dataset hash/version mismatches the reviewed version.
- License or contract has expired or changed.
- Unresolved deletion/revocation requests exist.
- Records appear to be secrets, credentials, or out-of-purpose third-party data.

During quarantine, preserve provenance evidence needed for investigation; restrict access and block pipelines from continuing use until a decision is made.

## 18. Risks and Mitigation Controls

| Scenario | Potential Impact | Recommended Controls |
| --- | --- | --- |
| Scraping public data containing personal info | Collection beyond expectations, tracking, or profiling | Verify terms, minimize collection, screening, and PIA/DPIA when appropriate |
| Vendor lacks sublicensing rights | Out-of-scope data usage | Due diligence, contractual warranties, and source evidence |
| Customer data reused for training | Purpose creep, loss of control | Separate purposes, verify basis/conditions, restrict pipelines |
| Dataset has emails/IDs hidden in logs | Linkage or re-identification | Scan schemas/content, redaction, and allowlists |
| No lineage from model back to dataset | Unable to identify affected models | Dataset versioning and training manifests |
| License expires while jobs continue | Continued unauthorized use | Time-bound rights, pre-training gates, and expiry alerts |
| Subprocessor retains prompts/datasets | Out-of-scope onward sharing | DPA, inventory, retention, and deletion tests |
| Deletion request untraceable in pipeline | Unable to fulfill subject rights | Controlled ID/record provenance mapping and run lineage |
| Synthetic data memorizes real people | Reconstruction of personal info | Membership/memorization assessment and output restrictions |
| Model outputs disclose training data | Exposure of info or proprietary content | Evaluation, scoped red-teaming, output guardrails, and source remediation |
| Dataset altered after review | Model trains on unassessed data | Hashes, version pinning, access control, and re-approval |

Assessments must weigh **likelihood and severity for individuals**, not solely legal penalties or organizational costs.

## 19. Roles and Responsibilities in AI Data Governance

| Role | Responsibilities |
| --- | --- |
| Data owner | Confirm sources, purposes, data categories, and usage rights |
| Data steward | Maintain metadata, provenance, quality, lineage, and data rules |
| ML/data engineer | Build versioned pipelines, filter fields, validate schemas, enforce conditions |
| Model owner | Manage model runs, artifacts, usage limits, and output evaluation |
| Privacy/DPO or privacy lead | Assess impact, purpose, subject rights, transparency, and DPIA when appropriate |
| Legal/IP | Review licenses, contracts, copyrights, transfer conditions, and legal bases |
| Security | Control IAM, secrets, storage, audits, encryption, and incident response |
| Procurement/vendor manager | Due diligence, DPA, subprocessors, renewals, and offboarding |
| Approver/risk owner | Decide scope, conditions, residual risk, and exceptions within authority |

Do not delegate all dataset decisions to one engineer simply because they downloaded the data. Pipeline builders can validate technical aspects, while rights and purposes must be reviewed by data owners, privacy/legal, and relevant roles per organizational policy.

## 20. Integrating Provenance Controls into Pipelines

A sound pipeline checks rights **before data is used**, rather than waiting for an audit after model release.

```mermaid
flowchart TD
    A[Register source/dataset] --> B[Check provenance and rights evidence]
    B --> C{Sufficient rights for purpose and scope?}
    C -->|Unclear or no| D[Quarantine / block from jobs]
    C -->|Yes| E[Privacy screening and data checks]
    E --> F{PIA/DPIA or extra approval needed?}
    F -->|Yes| G[Complete review and conditions]
    F -->|No| H[Approve per workflow]
    G --> H
    H --> I[Pin dataset version and pipeline version]
    I --> J[Training/evaluation/inference]
    J --> K[Register model artifact and lineage]
    K --> L[Monitoring, retention, rights and deletion]
    D --> M[Investigate/update evidence]
    M --> B
```

### Pre-Training Gate Pseudocode

```text
start_training(run_request):
    dataset = registry.get(run_request.dataset_id, run_request.version)
    assert dataset.source_manifest_is_complete()
    assert dataset.integrity_hash_matches()
    assert dataset.rights_review_status == "approved"
    assert purpose_allowed(dataset.rights, run_request.purpose)
    assert model_use_allowed(dataset.rights, run_request.model_type)
    assert territory_and_recipient_allowed(dataset.rights, run_request.destination)
    assert retention_window_is_valid(dataset.rights)
    assert required_privacy_reviews_are_complete(dataset)
    assert no_unresolved_rights_or_deletion_hold(dataset)
    pin(dataset.version, dataset.hash)
    return launch_training_with_auditable_manifest(run_request, dataset)
```

This pseudocode illustrates desired controls, not an implementation library. The approved status must be issued by a trusted workflow; do not allow job submitters to self-attest. Specific conditions vary by source, purpose, and applicable law.

### Checks at Multiple Boundaries

- Upon receiving files/APIs.
- When promoting raw to curated.
- When adding new sources/fields.
- When generating embeddings or features.
- When launching training/fine-tuning/evaluation.
- When sending data to clouds/vendors.
- When releasing models or datasets.
- Upon subject rights requests, license changes, or incidents.

A single gate at upload is insufficient if datasets are later appended with new sources or modified.

## 21. Privacy Impact Assessment (PIA/DPIA) for AI Data Sources and Rights

A PIA/DPIA may be required when processing meets statutory criteria or poses significant risk, such as sensitive data, large scale, systematic monitoring, profiling, or novel technologies/purposes. Specific mandatory triggers must be determined under applicable law.

### Assessment Questions

1. Are sources verifiable, granted rights documented, and purposes clear?
2. Was the data collected for a different purpose than the current AI activity?
3. Could individuals reasonably anticipate their data being used this way?
4. Can the purpose be achieved with synthetic, less identifiable, or coarser data?
5. Can the data be linked to identities or used to infer sensitive attributes?
6. Could training affect individuals via classification, scoring, or automated decisions?
7. Who receives data/embeddings/checkpoints, and how long are they kept?
8. Can access, rectification, deletion, and processing restriction rights be fulfilled?
9. Is it traceable which data contributed to a model artifact?
10. What are the residual risks and approval conditions?

### Risk Description Example

Avoid writing: "Unlawful data."

Describe instead: "The pipeline collects public profiles containing individuals' emails and job titles, then links records via stable IDs to train a model predicting professional relationships. Without verifying usage terms and purpose, the activity may profile individuals beyond expectations, increasing risks of unwanted marketing or sensitive inferences."

Specific descriptions guide control selection: dropping sources, narrowing purpose, removing stable IDs, minimizing data, substituting synthetic data, or halting the activity.

### Residual Risk

Residual risk must reflect implemented and verified controls. A "will filter PII" item in the backlog does not reduce current risk. If linkability, re-identifiability, or secondary use risks remain, record the decision maker, conditions, limits, and re-assessment triggers.

## 22. Data Source Review Template

An internal form may use the following structure to guide reviews. This is an example and must be tailored to the organization and applicable law.

```yaml
source_review:
  source_id: "SRC-ML-EXAMPLE-018"
  dataset_name: "Product documentation sample"
  owner: "ML data platform"
  source_url_or_reference: "approved-source-reference"
  collection_method: "documented_api"
  collected_at: "2026-11-30"
  dataset_version: "1.2"
  source_provenance:
    provider_identity: "verified"
    chain_of_sources: "documented"
    integrity_hash: "recorded"
  rights:
    license_name: "review_required"
    license_version: "recorded"
    contract_reference: null
    personal_data_processing_basis: "requires_legal_review"
    permitted_purposes:
      - "internal_evaluation"
    prohibited_uses:
      - "public_redistribution"
    expiry_or_review_trigger: "contract_or_terms_change"
  privacy:
    personal_data_present: "unknown"
    sensitive_data_present: "unknown"
    data_subject_groups: []
    screening_status: "pending"
    dpiA_pia_required: "to_be_assessed"
  operations:
    approved_dataset_version: null
    transformations: []
    recipients: []
    retention_rule: "pending"
    deletion_process: "pending"
  decision:
    status: "quarantined_pending_review"
    reviewer_roles:
      - "data_owner"
      - "privacy"
      - "legal_ip"
    unresolved_questions:
      - "Confirm rights for model training"
      - "Confirm personal data scope"
```

This template illustrates how to manage **unknown** fields and avoid marking sources permitted without evidence. Values like pending and unknown are not negative conclusions; they signal that the pipeline must not automatically consume the source until responsible reviewers evaluate it.

## 23. Pre-Ingestion Checklist for AI/ML Datasets

**Sources and Provenance**

- [ ] Source, supplying legal entity/person, and collection method are identified.
- [ ] Dates, versions, scope, hashes/manifests, and appropriate evidence exist.
- [ ] Sub-sources, subprocessors, and onward recipients are identified.
- [ ] Lineage exists from source to transformed datasets and model runs.
- [ ] Records or data groups with differing rights conditions can be distinguished.

**Rights and Purpose**

- [ ] An appropriate legal basis/condition for processing personal data exists under applicable law.
- [ ] Licenses/contracts and their effective versions at the relevant time have been read.
- [ ] Rights cover the exact purpose and activities: training, fine-tuning, evaluation, inference, sharing, or commercialization.
- [ ] Rights are not inferred merely because data is public or downloadable.
- [ ] Attribution rules, territorial limits, durations, and distribution constraints are documented.
- [ ] Secondary use, model training, and vendor sharing have been reviewed separately.

**Privacy by Design and Lifecycle**

- [ ] Personal/sensitive data and re-identifiability have been classified.
- [ ] Unnecessary fields, secrets, and out-of-scope data have been removed.
- [ ] Transparency/choice mechanisms exist where required by law and context.
- [ ] TTL, backups, retention, and deletion exist for sources, datasets, embeddings, logs, and vendors.
- [ ] Workflows exist for subject rights and rights-loss events.
- [ ] Required PIA/DPIA or screening has been completed.
- [ ] Model artifacts, vector stores, and training runs are traceable to sources.

**Approval and Operations**

- [ ] Data owner, privacy/legal, and relevant stakeholders have reviewed.
- [ ] Evidence and decisions are stored with access controls.
- [ ] Dataset version/hash is pinned prior to training.
- [ ] Pipelines reject unapproved sources or sources with active rights holds.
- [ ] Re-assessment triggers exist when licenses, sources, data, purposes, or subprocessors change.
- [ ] Plans exist for quarantine, exclusion, retraining, or model handling when issues arise.

## 24. Practical Scenarios and Self-Assessment Questions

### Scenario A: Collecting Public Articles to Train a Chatbot

An ML team scrapes millions of public articles. Metadata records only URLs and crawl timestamps; there are no licenses/versions, author details, terms of use, or personal data screening.

**Action required:** temporarily quarantine the unverified source; identify site types, licenses/terms per source and timestamp, collection methods, personal/sensitive data, training purpose, and linkage risks. Partition sources rather than applying one rights label across the entire corpus. Evaluate removing high-risk sources or switching to clearly licensed sources.

### Scenario B: Customer Requests Data Deletion After Fine-Tuning

A support file containing personal information entered a dataset and fine-tuned a model. The subject submits a valid deletion request under applicable mechanisms.

**Action required:** verify request and obligations; trace records via provenance and lineage; identify model runs/checkpoints using the file; review copies, embeddings, outputs/logs, and vendors; exclude from future training; select appropriate handling for source data and model artifacts, with testing and documented limitations. Do not reply that "deleting the file guarantees the model forgot".

### Scenario C: Vendor Claims Dataset Is "Fully Anonymized"

The vendor stripped names and emails but retained persistent IDs, dates of birth, postal codes, and event histories.

**Action required:** check linkage/re-identification risks, auxiliary data, and uniqueness of attribute combinations. Determine whether this is pseudonymization or meets anonymization criteria under the legal context. If individuals remain linkable, continue applying personal data controls and corresponding usage rights.

### Scenario D: License Permits Non-Commercial Use Only

A product team wants to use this dataset to build an AI service that is free initially, then plans to include it in paid subscription tiers.

**Action required:** do not equate "free product" with non-commercial purpose; examine exact terms, business structure, distribution, and planned activities, and obtain legal/IP confirmation before expansion. If suitable rights are lacking, replace the source or obtain new rights.

### Self-Assessment Questions

1. What is the difference between "downloadable", "having access rights", and "having rights to use for training"?
2. Why does a content license not automatically resolve personal data processing rights?
3. What privacy risks can a public dataset create after large-scale combination and profiling?
4. Why must dataset versions and hashes be recorded before each training run?
5. When a vendor does not disclose subprocessors, how should the review status be recorded?
6. How can embeddings or synthetic data remain linked to personal sources?
7. What is the difference between deleting data from a RAG index and removing data influence from a trained model?
8. Why must a deletion request trace lineage to datasets and model artifacts?
9. What conditions might restrict usage rights to a specific duration or purpose?
10. If a dataset is discovered to have an unknown source after model release, which systems and decisions must be reviewed?

## 25. Conclusion

**Data provenance and usage rights form the foundation of a responsible AI/ML workflow.** Having data in hand or accessing it via the Internet does not prove the organization is entitled to collect, train on, share, or commercialize it. Sources, suppliers, licensing terms, personal data processing bases, purposes, recipients, retention limits, and usage constraints must be established for each activity.

With **Privacy by Design**, maintain provenance and lineage from source to model artifact; admit only reviewed data into pipelines; minimize unnecessary personal data; govern vendors, subprocessors, and data transfers; build workflows for subject rights, retention, and deletion; and assess risks and verify with evidence. When provenance or rights are unclear, document the gap and quarantine the data until a responsible decision is made. That is how AI/ML systems remain accountable for **what data was used, why it was used, and how to respond when rights or purposes change**.
