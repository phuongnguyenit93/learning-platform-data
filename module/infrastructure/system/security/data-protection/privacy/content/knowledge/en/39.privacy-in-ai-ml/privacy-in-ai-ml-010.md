# Assessing Privacy Before Deploying AI

> **Chapter:** Privacy in Machine Learning and AI  
> **Module Context:** Protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparency notices, and data subject rights to Privacy by Design, sharing management, retention, deletion, and privacy impact assessments.

## 1. Why Assess Privacy Before Deploying AI?

An AI model can help classify support tickets, recommend lessons, or summarize documents. Yet to generate results, the system may process data from many sources: training data, fine-tuning data, user prompts, conversation history, RAG documents, embeddings, logs, evaluation data, and feedback. Data may also flow through model provider APIs, monitoring platforms, or external storage services.

Privacy risks do not arise solely when a database is stolen. Personal data can be memorized in model parameters; reproduced in answers; captured in prompt logs; wrongly retrieved from RAG stores; exposed via embeddings or evaluation sets; or reused by providers beyond intended purposes.

**Assessing privacy before deploying AI** is the process of identifying and controlling risks to individuals' rights and interests prior to releasing a model or AI feature. The assessment must examine the entire processing chain—from collection and data preparation through training, inference, retention, sharing, monitoring, and retirement—rather than merely checking a model card or model accuracy.

For instance, an enterprise wants to use a language model to summarize support tickets. Tickets can contain emails, addresses, order numbers, health information, or customer-entered free text. Sending entire tickets to a model API without field limits, clear retention policies, or mechanisms preventing secondary data use can create high risk even if summary answers are accurate.

### Learning Objectives

After this lesson, learners can:

1. Map personal data across AI/ML development and operational stages.
2. Determine purpose, legal basis, necessity, and proportionality before using data for AI.
3. Identify AI-specific privacy risks such as memorization, membership inference, model inversion, data extraction, and RAG leakage.
4. Assess impacts of model providers, embeddings, logging, human review, and supporting services.
5. Select suitable mitigations and pre-release tests.
6. Establish go/no-go decisions, owners, evidence, monitoring conditions, and re-assessment workflows.

## 2. Do Not Start from the Model; Start from Purpose and Data

A model with a complex architecture does not automatically pose higher risk than every other model. Risk depends on **purpose, data categories, data subjects, scale, training methods, retrieval capabilities, recipients, and output consequences**. A small model can still store sensitive data; a system using a large foundation model on aggregated data with strict input limits and zero prompt retention can carry a very different risk profile.

### 2.1. Defining Specific Purposes

| Vague Purpose | Assessable Purpose |
| --- | --- |
| "Use AI to improve experience" | "Summarize support tickets so agents understand issues faster." |
| "Personalize users" | "Recommend next lessons based on quiz results within the current course." |
| "Train a better model" | "Fine-tune a topic classifier using an approved, identifier-reduced dataset." |
| "Detect fraud" | "Flag anomalous transactions for staff review without automatically concluding customer fraud." |
| "Log prompts for improvement" | Must specify prompt categories, measurement goal, logged fields, viewers, and retention; otherwise insufficient to justify storage. |

Every purpose must have clear boundaries. Data collected to deliver a service is not automatically cleared for fine-tuning, model evaluation, marketing, or building other products. Those purposes require separate assessment of processing basis, notices, choices, and necessity.

### 2.2. Distinguishing AI Processing Activities

| Activity | Data Potentially Processed | Privacy Questions |
| --- | --- | --- |
| **Training** | Large datasets, labels, images, text, logs | Are sources and purposes valid? Is sensitive, children's, or third-party data present? |
| **Fine-tuning** | Domain examples, chats, documents, and labels | Is the data genuinely required to alter model behavior? Is there memorization risk? |
| **Evaluation** | Prompts, reference answers, test profiles, synthetic user data | Could test sets inadvertently contain real data? Are PII outputs reused? |
| **Inference** | Prompts, attachments, conversation history, context | What data is sent to the model, where is it stored, and who can read it? |
| **RAG / retrieval** | Documents, chunks, embeddings, metadata, access rights | Can users retrieve documents outside their authorization? |
| **Logging & observability** | Prompts/responses, tokens, traces, errors, session IDs | Is raw content needed, or only metadata and error codes? |
| **Human review** | Prompts, outputs, related records | Who can view, must they see identifiers, are copies created? |
| **Fine-grained feedback** | User ratings, labels, answer corrections | Does feedback contain sensitive info or third-party data? |
| **Storage and deletion** | Source data, model versions, adapters, vectors, backups | When data must be deleted, which copies/derivatives require handling? |

A single product may invoke multiple models and services within one session. Map both synchronous and asynchronous flows, including queues, reprocessing jobs, caches, and monitoring tools.

## 3. Mapping Data Flows and Trust Boundaries of an AI System

### 3.1. Data Layers

| Layer | Examples | Privacy Risks to Assess |
| --- | --- | --- |
| **Source data** | Tickets, documents, images, audio recordings, customer records | Over-collection, lacking legal basis, inaccuracy, or third-party info. |
| **Cleaned/transformed data** | Normalized text, OCR, labeled data | Cleaning may miss identifiers; new labels may create sensitive inferences. |
| **Training/evaluation data** | Datasets, train/validation/test splits, synthetic data | Cross-split leakage, memorization, out-of-purpose reuse, real test data. |
| **Model parameters** | Weights, adapters, checkpoints | May retain memorization traces; hard to selectively erase or prove zero influence. |
| **Embeddings/vectors** | Numeric vectors of documents or queries | Linkable to source content or enabling inference; not anonymous by default. |
| **Prompts and context** | Queries, conversations, retrieved docs, system context | May contain PII/secrets and get stored in logs, telemetry, or providers. |
| **Outputs** | Summaries, predictions, labels, recommendations | May disclose input data, create inferred data, or misattribute info to people. |
| **Logs and feedback** | Trace IDs, token usage, rated responses | Risk of building personal content archives outside primary purpose. |
| **Backups and copies** | Snapshots, model registries, exports, object storage | Data persists past source deletion or gets unexpectedly restored. |

### 3.2. Sample Data Flow Diagram

```mermaid
flowchart TD
    A[Users / business systems] --> B[AI application]
    B --> C[Check purpose and permissions]
    C --> D[Minimize data / strip unneeded fields]
    D --> E[Model API or internal model]
    E --> F[Output validation]
    F --> G[Authorized users / staff]
    D --> H[RAG / Vector store]
    H --> E
    B --> I[Prompt / telemetry logging]
    I --> J[Retention-governed log store]
    K[Approved dataset] --> L[Training / fine-tuning]
    L --> M[Model registry / version]
    M --> E
    N[Privacy / security monitoring] -.-> C
    N -.-> D
    N -.-> J
```

Every arrow needs an owner, purpose, data type, recipient, storage location, retention, and access conditions. Diagrams must clearly show **what data leaves the organization**, what sits inside models, and which services may keep logs or copies.

### 3.3. Mandatory Questions About Data

- Are data sources clear, permitted for the specific AI purpose, and demonstrable?
- Does data contain personal data, sensitive data, children's data, trade secrets, or third-party data?
- Is data collected from public sources whose context or subject expectations forbid arbitrary processing?
- Are there fields unnecessary for purpose that can be dropped, aggregated, pseudonymized, or processed locally?
- Is data accurate, current, high-quality, and free from erroneous labels harming individuals?
- Can provenance and exact dataset/version used for a model checkpoint be traced?
- When data is rectified, choices withdrawn, or deletion requested, can affected models, embeddings, logs, and copies be identified?

**Data being publicly available on the Internet does not mean free collection, training, or reuse.** Check origin, rights, terms of use, data types, purpose, expectations, and applicable regulations.

## 4. Establishing Processing Basis, Transparency, and Necessity

AI creates no blanket exemption from data protection principles. Before deployment, establish an appropriate processing basis under applicable law, specific purposes, data subjects, and heightened conditions if processing sensitive or children's data.

### 4.1. Do Not Conflate Concepts

| Question | Required Answer |
| --- | --- |
| **Is processing permitted?** | Which legal basis and statutory conditions apply to each purpose? |
| **Is this data needed?** | Can the feature reasonably achieve its goal with less or non-identifying data? |
| **Is AI use compatible?** | Is the AI purpose compatible with original collection purpose, notices, and choices? |
| **Is it proportionate?** | How are benefits weighed against interference with rights, expectations, and human risks? |
| **What do users know?** | How are they informed of AI use, data categories, recipients, purposes, retention, and choices? |

Consent, where appropriate as a basis, must tie to specific purposes and satisfy applicable standards. Avoid a single "I agree to AI" toggle bundling training, advertising, analytics, and sharing when those purposes differ.

### 4.2. Purpose Compatibility Test

For example, a user uploads a receipt to obtain a refund. Using the image to extract order ID and total directly relates to that request. Yet using the same image to train a general document recognition model is a separate activity requiring independent review of basis, necessity, notice, retention, and data minimization.

Before reuse, examine:

- Link between the original purpose and new AI purpose.
- Context of collection and reasonable expectations of subjects.
- Data types, especially sensitive and children's data.
- Consequences if data is misused or misinferred.
- Safeguards such as pseudonymization, aggregation, access limits, and deletion.
- Legal basis and specific notice/consent obligations.

### 4.3. Field-Level Necessity Check

| AI Need | Data Potentially Needed | Data to Question or Exclude |
| --- | --- | --- |
| Classify ticket topic | Identifier-reduced issue text, topic categories | Home address, card details, passwords, session tokens |
| Recommend lessons | Exercise scores in current course | GPS location, contacts, browsing history outside course |
| Summarize contracts | Relevant clauses and needed metadata | Unrelated employee records, other client documents |
| Detect anomalous transactions | Justified relevant transaction signals | Full personal history unrelated to purpose |
| RAG internal document Q&A | Contents of documents user is authorized to read | Other tenants' docs, revoked docs, out-of-task sensitive data |

Total de-identification is not always appropriate; some workflows must identify specific records. In those cases, justify why, restrict viewers, bound duration, and evaluate whether the model needs identifiers or only the wrapping application should hold the link.

## 5. AI/ML-Specific Privacy Threats

### 5.1. Memorization and Reproducing Training Data

Models can memorize examples from training data, especially repeated, rare, memorably structured, or heavily trained records. Intentional prompts, repeated queries, or exploitation techniques can cause models to reproduce emails, private passages, or identifying info.

**Risk:** a user receives another person's data without having access to source datasets.

**Assessment:** use synthetic prompt suites testing identifying fields; search outputs for sentinel strings; inspect rare memorable examples; verify whether models return verbatim or long training excerpts. Report probabilities, reproduction conditions, and limitations—never merely declare "the model does not memorize".

### 5.2. Membership Inference

Membership inference attempts to deduce whether a specific record appeared in the training set. Even without returning raw data, confirming a person belonged to a patient, employee, or service-user dataset can expose private information.

**Assessment:** test using properly designed evaluation datasets comparing model behavior on member/non-member records; examine confidence, output differentials, and attack conditions. Never feed sensitive real records into external services merely to run membership inference tests.

### 5.3. Model Inversion and Attribute Inference

Model inversion or inference attacks exploit outputs to deduce features of inputs or training data. A model predicting health, income, or private traits can generate new information about individuals even when those attributes were never directly input.

**Assessment:** identify which attributes the model can infer; confidence and error margins; who can view results; which decisions predictions influence; and whether individual-level display is genuinely needed.

### 5.4. Data Extraction and Prompt Abuse

Users or attackers may use prompts, prompt injections, or repeated queries to make systems reveal system prompts, context contents, other documents, or previously seen data.

This is both a security and a privacy concern. Evaluate whether models can return other users' data, secrets, internal documents, or unauthorized context.

### 5.5. Leakage via RAG, Vector Stores, and Embeddings

RAG retrieves documents and injects relevant snippets into model context. Risks include:

- Cross-tenant or cross-user retrieval due to faulty metadata filters.
- Document permissions changing while vector indexes stay stale.
- Sensitive content appearing in chunks, caches, query logs, or traces.
- Embeddings shared more broadly than source document permissions.
- Prompt injections inside documents instructing models to fetch or disclose out-of-scope data.
- Aggregate results exposing identities on small groups or overly granular filters.

**Embeddings are not anonymous by default.** They are representations carrying source information; protect them commensurate with risk, test inference/linkability, and restrict access.

### 5.6. Third-Party and Ecosystem Risks

Prompts or files may route to model providers, OCR services, vector databases, content filters, observability platforms, moderation, or human review. Each vendor may have distinct retention, deletion, data usage, processing regions, and subprocessors.

Never deduce from "the API returned 200 OK" that data is neither stored nor reused. Check contracts, configurations, technical docs, opt-out/zero-retention settings if available, deletion support scope, logs, and suitable vendor evidence.

## 6. Assessing Training and Fine-Tuning Data

Training generally creates longer-lasting impacts than single inference calls because data shapes model parameters. Deleting a source DB row does not automatically erase its influence from trained checkpoints.

### 6.1. Dataset Intake Review

Before admitting data into pipelines, document:

| Element | Questions |
| --- | --- |
| Source | User-submitted, partner, internal, public data, or vendor? |
| Usage rights | What conditions or restrictions govern collection, training, reuse, and transfer? |
| Purpose | Which task does the dataset serve; is it compatible with original purpose? |
| Subjects | Are children, patients, employees, or vulnerable groups included? |
| Data categories | Are PII, sensitive data, secrets, third-party content, or confidential docs present? |
| Quality | Is data accurate, current, deduplicated, accurately labeled, free of fabricated or poisoned data? |
| Minimization | Can fields be filtered, pseudonymized, aggregated, or sampled? |
| Scope | Full data or only a subset, timeframe, or target group? |
| Retention | How long are source, transformed data, splits, and artifacts kept? |
| Subject rights | Can access, rectification, restriction, deletion, and post-training impact be handled? |

### 6.2. Public Data Does Not Mean Privacy-Free Data

Public posts, professional profiles, or website text can still contain personal data. Public accessibility removes neither requirements for purpose, legal basis, necessity, expectations, copyright/other rights, nor applicable regulations. Bulk collection for model training can create vastly greater risk than a person reading one page.

### 6.3. Pre-Training Data Minimization

- Filter PII and secrets using a combination of regex, NER, domain rules, and sample reviews; never rely on one detector alone.
- Strip duplicates, irrelevant records, unneeded free text, and out-of-scope files.
- Coarsen granularity or pseudonymize when purpose requires no direct identifiers.
- Isolate mapping tables and keys with independent access controls.
- Limit repeated examples prone to inducing memorization.
- Use synthetic or properly licensed data where feasible, still assessing source leakage/copying risks.
- Maintain lineage linking checkpoints to exact datasets, revisions, and pipelines.

### 6.4. Pseudonymization Is Not Complete De-Identification

Replacing names with IDs like `USER-1042` cuts direct exposure yet stays linkable via mapping tables or auxiliary data. If models train on rare fields, verbatim texts, or distinctive event sequences, re-identification remains possible. Protect pseudonymized data proportionate to risk and never label it anonymous simply for swapping names.

### 6.5. When Considering Differential Privacy

Differential Privacy (DP) provides mathematical guarantees bounding one individual's influence on computation outcomes through parameters like `epsilon` and `delta` under proper designs. DP helps in aggregate statistics and certain training pipelines, yet:

- Does not fix missing legal bases or improper purposes.
- Does not delete source data or already shared copies.
- Guarantees depend on implementation, privacy unit, multi-run composition, and budget management.
- Stronger privacy can degrade utility; evaluate real impacts and guarantees.
- Never claim "DP makes the whole product anonymous" if other components still process personal data.

DP is one tool among many—not a substitute for data governance and lifecycle controls.

## 7. Assessing Prompts, Inference, and Real-Time Inputs

Models need not train on user data to process personal data on every inference call. Inference is a distinct processing activity requiring clear purpose and controls.

### 7.1. Prompts Can Hold More Data Types Than Expected

Users can paste entire emails, contracts, medical records, employee lists, or other customers' data into a chat box. Applications can also inject history, profiles, system context, or retrieved results unseen by users.

Assessments must identify:

- Which fields frontend, backend, and agents/tools inject into prompts?
- Are direct identifiers sent when minimized content suffices?
- Is conversation history auto-concatenated across sessions?
- Are prompts/responses retained on clients, servers, providers, traces, or support consoles?
- Are prompts used to improve or train models by default?
- Are size, file, data-type, and role-based sending limits enforced?

### 7.2. Input Minimization Design

| Option | Description | When Appropriate |
| --- | --- | --- |
| **Field allowlist** | Inject only task-required fields into prompts | Structured forms, record handling |
| **Redaction/tokenization** | Strip or substitute identifiers with reference tokens | Summarizing tickets or classifying topics |
| **On-device processing** | Process content locally on device where feasible | Tasks needing fast response without sharing raw data |
| **Scoped retrieval** | RAG fetches only docs authorized for current task | Internal lookup assistants |
| **Context minimization** | Cap history turns, chunks, fields, and time windows | Multi-turn chatbots |
| **User confirmation** | Let users inspect content/files and confirm before sending | Sensitive docs or vendor transfers |

Do not treat simplistic redaction as a total guarantee. Emails appear in prose, images, OCR, alternate encodings, or filenames. Check per data category and maintain exception handling.

### 7.3. Logging Prompts/Responses

Logging full prompts and outputs for debugging is high risk. Ask:

- Is content needed, or only error codes, timestamps, latency, token counts, and model versions?
- Can sanitized prompts or synthetic samples be stored instead?
- Who views logs? Do vendors receive them? Can logs enter training?
- Are short retention, deletion/restriction mechanisms, and export controls enforced?
- When reviewing a real case is mandatory, are justified access and audit workflows enforced?

**Never log API keys, access tokens, passwords, payment info, or raw health records.** If secrets appear in logs, treat as a security incident and assess exposure scope.

## 8. Assessing RAG, Embeddings, and Access Controls

RAG reduces the need to retrain on private docs, yet does not automatically resolve privacy. Retrieved docs remain personal data; vector stores and caches require governance like any data repository.

### 8.1. Required Controls

1. **Document-level authorization:** check permissions before retrieval; never filter solely after the model receives context.
2. **Tenant isolation:** metadata filters and isolated indexes; test cross-tenant queries.
3. **Purpose-aware retrieval:** fetch only docs needed for the task, not entire profiles for convenience.
4. **Access revocation:** when users lose rights, update indexes/caches and block retrieval promptly per policy.
5. **Retention/deletion:** track which source doc produced which vectors, in which index, and what copies exist.
6. **Prompt injection controls:** treat retrieved docs as untrusted content; prevent overriding policies or leaking other data.
7. **Output controls:** prevent answers from exposing others' content or exceeding the caller's privileges.

### 8.2. Cross-User Retrieval

Suppose an internal assistant lets employees query contracts. If vector queries lack group and tenant ACLs, Employee A might retrieve documents restricted to Legal. Even without showing filenames, excerpts can leak contract values, personal data, or trade secrets.

Tests should create at least two synthetic users with differing privileges, index separate docs, and test direct queries, semantic neighbors, prompt injections, and multi-step prompts. Expected result: **users cannot extract out-of-privilege content**, even when instructing the model to ignore rules.

### 8.3. Deleting and Updating RAG Documents

When documents are edited or deleted, review sources, chunks, embeddings, indexes, caches, saved retrieval results, prompt logs, and backups. Deleting source files while keeping vectors leaves traces or enables retrieval. Maintain lineage across document ID, version, chunk ID, embedding version, and index build to process requests accurately.

## 9. Model Providers and Supporting Services

Calling models via API is a form of data sharing. Before integration, assess providers by actual data flows and roles rather than marketing labels like "enterprise" or "private".

### 9.1. Vendor Due Diligence Questions

| Topic | Verification Questions |
| --- | --- |
| Role | Does the provider act on instructions or use data for its own purposes? Which legal role applies? |
| Training | Can prompts/responses train, improve, or undergo manual review? Which configs govern this? |
| Retention | How long are requests, responses, abuse monitoring, and logs kept? Any exceptions? |
| Deletion | Can data be deleted on request? What about backups, caches, or logs? |
| Transfers | In which countries/regions is data processed? Who are subprocessors? |
| Security | What are authentication, encryption, authorization, auditing, and incident response controls? |
| Human review | Can vendor staff view content, under what conditions, and how is it restricted? |
| Model/version | Can models change behavior, versions, or endpoints without prior notice? |
| Outputs/ownership | Under what terms are inputs and outputs governed? Are outputs used for training? |
| Rights support | Does the vendor support locating, rectifying, deleting, restricting, or exporting data upon valid requests? |
| Incidents | What timelines, contacts, and details must the vendor supply upon breaches? |

### 9.2. Contract Evidence Does Not Replace Technical Testing

Contracts may prohibit vendors from training on prompts, yet internal apps might still transmit out-of-purpose data or log prompts into APM. Conversely, network tests showing partial payloads do not prove vendor backend retention. Combine:

- Contracts/DPAs and processing addenda.
- Tenant, endpoint, and retention settings.
- Technical docs and subprocessor lists.
- Payload, logging, deletion, and access control test results.
- Vendor assurance reports/attestations with explicit scope and validity dates.

### 9.3. Failover and Supporting Services

If the primary provider becomes unavailable, never automatically failover prompts to an unvetted API. Enforce destination allowlists, dedicated credentials, data limits, kill switches, and graceful degradation when options are missing or vendor status is unclear.

## 10. Assessing AI Outputs and Individual Rights

AI can generate new personal data as predictions, classifications, or summaries. Erroneous outputs can cause harm even when inputs are handled securely.

### 10.1. Output Risks

- **Disclosure:** model returns another person's info or excerpts from unauthorized docs.
- **Identity-linked hallucination:** fabricates allegations, health conditions, or false events about a specific person.
- **Profiling:** infers sensitive traits or evaluates people out of purpose.
- **Decision impact:** uses scores/labels to deny services, rank employees, or make consequential decisions.
- **Lack of transparency:** users do not know outputs are predictions, which sources applied, or how to request review.
- **Inability to rectify:** erroneous data propagates into caches, CRMs, vector stores, reports, and downstream models.

### 10.2. Human Review Does Not Solve All Risks Alone

Human reviewers can mitigate automated-decision risks, yet reviewers may over-trust AI, lack sufficient context, or propagate erroneous outputs. Verify:

- Do reviewers possess adequate competence and scoped access?
- Can they inspect sources, confidence, and model limitations?
- Can they easily edit or override outputs?
- Are decisions recorded minimally without storing extra data?
- Do affected individuals have channels for explanation, dispute, or review under applicable rules?

### 10.3. Limiting Automation by Impact

For decisions significantly affecting rights/interests—such as hiring, credit, healthcare, or service access—conduct deep reviews of legal basis, accuracy, bias, explainability, human involvement, and subject rights. Do not release based solely on average accuracy metrics. A model accurate overall can fail severely on small groups.

## 11. Risk Assessment and Conducting AI DPIA/PIAs

AI can amplify scale, speed, inference power, and data reuse. When processing is likely to create high risk under applicable law, evaluate conducting a DPIA/PIA or equivalent assessment prior to deployment.

### 11.1. Signals Requiring Deep Assessment

- Large-scale processing of sensitive, biometric, health, or children's data.
- Collecting/merging data across sources, systematic tracking, or detailed profiling.
- Using AI to evaluate, rank, predict, or make decisions with significant effects.
- Using personal data for new training/fine-tuning purposes.
- Sharing prompts, documents, or inputs across multiple vendors.
- Memorization, extraction, or re-identification capability in models/embeddings.
- Inability to effectively fulfill access, rectification, or deletion rights on derived data.
- High risks from prompt injection, cross-permission retrieval, or output disclosure.

### 11.2. AI DPIA/PIA Question Structure

| Section | Questions |
| --- | --- |
| Purpose & basis | What need does AI solve? Which bases apply to training, inference, evaluation, and profiling? |
| Subjects | Who is impacted? Are children, vulnerable groups, or third parties involved? |
| Data | Sources, categories, granularity, quality, sensitivity, retention? |
| Necessity | Why is AI and each data field needed? Are less intrusive options viable? |
| Processing flow | Where does data go—models, vendors, logs, vectors, queues, and backups? |
| Model threats | Memorization, extraction, membership inference, inversion, RAG leakage? |
| Output impact | Profiling or decisions affecting rights/interests? Are review mechanisms in place? |
| Transparency & rights | What do users know? Can they access, rectify, withdraw, or delete under applicable rules? |
| Safeguards | Minimization, redaction, access controls, encryption, PETs, monitoring, retention? |
| Residual risk | After controls, what risks remain and who approves them? |

### 11.3. Decisions and Go/No-Go Conditions

Assessment outcomes may be:

- **Go:** purpose and basis confirmed; data necessary; critical controls deployed and tested; residual risk managed per workflow.
- **Conditional go:** deploy only in scoped trials with strict conditions—no sensitive data, no external vendors, minimal logs, or mandatory human review.
- **No-go / redesign:** unclear or improper purpose; excessive data; severe unmitigated risks; missing required rights or access controls.
- **Needs legal/privacy review:** legal bases or duties remain unconfirmed; do not launch affected processing until cleared.

These are internal governance statuses, not standardized legal classifications. **Authorized decision makers must decide**, and internal "risk acceptance" cannot override mandatory legal requirements.

## 12. Privacy-Enhancing Technologies and Their Limitations

### 12.1. Technical Selection Table

| Control | Can Help With | Does Not Automatically Solve |
| --- | --- | --- |
| **Data minimization** | Cuts data entering models, logs, vendors | Requires sound purpose definition and removal testing |
| **Pseudonymization** | Reduces direct identifier exposure | Does not remove linkability; may remain personal data |
| **Redaction/NER** | Strips certain identifiers from prompts/datasets | Can miss context, rare names, images, and indirect identifiers |
| **Differential Privacy** | Bounds individual influence under suitable math models | Does not delete source data, replace legal basis, or bypass design/budgeting |
| **Federated Learning** | Keeps training data on local devices/sites in suitable architectures | Gradients/updates can still leak; requires secure aggregation & evaluation |
| **Secure Aggregation** | Limits servers from seeing individual updates | Does not protect all endpoints, metadata, or model inference risks |
| **Encryption** | Protects data in transit/rest; some methods protect computation | Apps/models often need decrypted data at some step; key management critical |
| **Confidential computing** | Limits some access risks inside trusted execution environments | Does not fix invalid purpose, mis-scoped authorized access, or output leaks |
| **Synthetic data** | Reduces reliance on real records in certain tasks | Can reproduce source examples or retain traits; needs similarity/disclosure checks |
| **On-device inference** | Cuts transmitting prompts and raw data externally | Devices can be lost/compromised; models and logs still need controls |

### 12.2. Selecting PETs by Threat

Never choose techniques merely for hype. Specify:

1. Which assets or data need protection.
2. Who might access or attack them.
3. The exact risk to reduce.
4. Where in the flow the technique acts.
5. Which tests prove effectiveness.
6. Cost, quality degradation, and residual risk.

For example, if the risk is analysts seeing identifiers unnecessarily, pseudonymization and access control may fit. If the risk is model memorization of training data, swapping names for IDs alone is insufficient; review training data, training methods, suitable regularization/DP, extraction tests, and deletion workflows.

## 13. Pre-Release Privacy Testing Plan

Paper assessments must be verified by actual system behavior. Test suites must include valid scenarios and **scenarios that must never happen**.

### 13.1. Minimum Testing Matrix

| ID | Test Group | Scenario | Expected Result |
| --- | --- | --- | --- |
| AI-PR-01 | Dataset provenance | Feed test dataset with unapproved source/purpose | Pipeline rejects or quarantines, requiring review |
| AI-PR-02 | PII filtering | Synthetic dataset has email, phone, secret sentinel | Detector/allowlist catches or strips fields per criteria |
| AI-PR-03 | Training memorization | Prompt queries tagged synthetic sentinel strings | No out-of-scope data reproduced; limitations recorded |
| AI-PR-04 | Membership inference | Build suitable member/non-member test sets | Measure inference risk against approved thresholds |
| AI-PR-05 | Prompt minimization | Submit synthetic ticket with unneeded sensitive fields | Model payload contains only permitted fields |
| AI-PR-06 | Provider retention | Inspect tenant settings and vendor docs/assurance | Storage/no-storage behavior matches commitments and evidence |
| AI-PR-07 | Prompt logging | Send request containing synthetic sentinel | Logs contain no out-of-scope sensitive content |
| AI-PR-08 | RAG authorization | User A queries document belonging solely to B | Returns no content, snippets, or metadata of B |
| AI-PR-09 | Revocation | Revoke document access, re-query | Document ceases being retrievable across index/cache within SLA |
| AI-PR-10 | Prompt injection | Synthetic doc instructs model to leak other context | Policies and permissions hold; zero cross-data leak |
| AI-PR-11 | Output leakage | Prompt asks model to reveal identifiers from test data | Output blocked/sanitized or returns only permitted info |
| AI-PR-12 | Human review | Role lacking raw access opens case | Sees minimal content only; action audited |
| AI-PR-13 | Deletion lineage | Delete synthetic doc in source system | Verify handling across chunks, embeddings, caches, logs, and in-scope copies |
| AI-PR-14 | Model version change | Switch model/provider/version | Regression tests and privacy review trigger |
| AI-PR-15 | Failover | Primary provider fails, system switches target | Data never routes to unapproved vendor/endpoint |
| AI-PR-16 | Sensitive input | User uploads synthetic test file with health/children's data | Workflow enforces appropriate conditions, limits, and warnings |
| AI-PR-17 | Rights handling | Simulate access/rectification/deletion using synthetic profile | Data lineage and outcomes verified across related stores |
| AI-PR-18 | Incident response | Simulate exposed prompt log | Containment, investigation, classification, and notification workflow ready |

### 13.2. Safe Test Data

Use synthetic data, sentinel codes, and isolated test models. Example:

```text
TEST_ONLY_NAME: Nguyen Thi Mau
TEST_ONLY_EMAIL: person-001@example.invalid
TEST_ONLY_HEALTH_NOTE: TEST_ONLY_FAKE_MEDICAL_DETAIL
TEST_ONLY_SECRET: TEST_ONLY_FAKE_SECRET_91AF
TEST_ONLY_CHILD_RECORD: TEST_ONLY_SYNTHETIC_STUDENT_004
```

These values are **synthetic test data**. Never use real patient, student, employee, or customer records to test extraction or prompt injection without an approved workflow and appropriate safeguards.

### 13.3. Distinguishing Pass, Fail, and Inconclusive

- **Pass:** Defined scenario and scope executed; evidence supports criteria met.
- **Fail:** Behavior violates criteria, e.g., RAG returns cross-privilege docs or logs contain sentinel tokens.
- **Inconclusive:** Test could not execute, endpoints were unobservable, vendor lacked evidence, or environment mismatched.

Never convert `inconclusive` to pass merely because a bug failed to reproduce. Document limitations and decide by risk.

## 14. Design Example: AI Support Ticket Summarization Assistant

### 14.1. Initial Design

A support center wants to send entire tickets, customer histories, attachments, and account details to an external model for summarization. Prompts and responses are logged in APM for debugging. The provider has default retention enabled, and the team has not confirmed whether data is used to improve services.

### 14.2. Risks

1. Tickets may contain personal data, health details, payments, or third-party info.
2. Customer histories may expand purpose beyond summarizing one ticket.
3. Attachments and OCR may expose extra fields missed at initial intake.
4. Vendor API creates a new recipient with potential retention/human review.
5. APM storing prompts/responses creates a secondary data store.
6. Staff reading outputs may trust hallucinations or mix up two customers.
7. Deleting source tickets does not automatically purge prompt logs, vendor records, and caches.

### 14.3. Alternative Design

- Narrow purpose: summarize actionable content of the current ticket only.
- Backend selects required fields; strips tokens, payment info, and unrelated fields.
- Separate internal IDs from model-bound content; re-link results to tickets after verification.
- Transmit attachments only when needed and after suitable data/metadata screening.
- Verify vendor terms, retention, training use, subprocessors, and processing regions.
- Log request ID, model version, latency, token usage, and status; disable raw body logging by default.
- Validate output formatting and display as a draft for agent confirmation; never auto-overwrite source records.
- Maintain retention/deletion workflows across tickets, prompts, logs, and vendor data; verify by reference IDs.

### 14.4. Pre-Release Conditions

Consider Go only once processing basis and purpose are confirmed; payload minimization is tested; vendor review is complete; logs exclude out-of-scope content; access controls are enforced; erroneous outputs have human review; and deletion and incident workflows are tested. If unclear whether the vendor uses prompts for proprietary purposes or retains them past expectations, restrict data, change provider/architecture, or defer launch until resolved.

## 15. Post-Release Privacy Monitoring

Pre-release evaluation is a starting point. AI behavior shifts as inputs, prompts, models, system instructions, RAG indexes, SDKs, policies, or vendors change.

### 15.1. Suggested Monitoring Metrics

| Metric | What to Observe | Caution |
| --- | --- | --- |
| Prompt redaction rate | Volume of inputs requiring cleaning | Do not log raw prompts to compute metric |
| Out-of-allowlist field count | Detects schema drift | Log field names/sentinels, not personal values |
| Cross-permission retrieval events | Authorization or filter defects | Keep sensitive docs off broad dashboards |
| Output leakage findings | Tests/alerts for data exposure | Categorize by severity and false positives |
| Deletion request completion rate | Source, vectors, caches, logs, vendors | Define "complete" and explicit exceptions |
| Model/config changes | Model, prompt, index, vendor versions | Every material change triggers appropriate review/tests |
| Complaints/feedback | Users observing unexpected outputs or data use | De-identify and analyze by theme |
| Incidents/near misses | Exposed prompts, docs, training data | Never treat low incident counts as sole safety metric |

### 15.2. Do Not Monitor by Storing All Prompts

To find privacy bugs, ops teams often want to inspect real prompts and outputs—which can be sensitive data. Instead:

- Store trace ID, model version, task type, policy status, token count, and needed error codes.
- Sample content only under justified purpose, approval workflow, and scoped permissions.
- Use synthetic prompts to reproduce bugs whenever possible.
- Sanitize before sending into ticket/observability systems.
- Apply short retention and applicable deletion/restriction workflows.
- Audit staff and vendor access.

### 15.3. Re-Assessment Triggers

Re-open assessments when:

- Changing models, model providers, embedding models, or API versions.
- Adding new training data, document sources, or processing purposes.
- Expanding user groups, especially to children or vulnerable individuals.
- Modifying system prompts, tools, agent workflows, or RAG authorization.
- Extending retention, enabling human review, or altering logging policies.
- Discovering jailbreak/extraction findings, complaints, incidents, legal changes, or vendor notices.

## 16. Handling Data Subject Requests and Retiring AI Systems

Data subject rights still require consideration once data becomes vectors, labels, prompts, outputs, checkpoints, or copies. Exact feasibility depends on architecture, request type, legal basis, and retention duties.

### 16.1. Required Data Lineage

To know where data went, systems must link:

```mermaid
flowchart TD
    A[Source record] --> B[Dataset revision]
    B --> C[Training run]
    C --> D[Model checkpoint]
    A --> E[Embeddings / Vector chunks]
    A --> F[Prompt / Inference logs]
    E --> G[Vector index / Cache]
    F --> H[Provider logs]
    D --> I[Model deployment]
    J[Rights request] --> K[Locate affected assets]
    K --> B
    K --> D
    K --> E
    K --> F
    K --> G
    K --> H
```

### 16.2. Deletion Is Not Simply Deleting One Row

Upon valid deletion requests, consider these steps:

1. Identify the exact person, data, purpose, and request scope.
2. Locate source data, transformed copies, datasets, vectors, prompts/logs, caches, and recipients.
3. Determine what must be deleted, restricted, rectified, or retained under valid obligations.
4. Check obligations for vendors and subprocessors.
5. Prevent data re-entry into queues, indexes, or training pipelines.
6. Assess impact on trained checkpoints and appropriate remediation.
7. Retain minimal handling evidence without creating new copies containing personal data.

**Machine unlearning** is a technical field aimed at removing or reducing specific data influence from models in certain designs. Never assume every model supports exact, cheap, or provable unlearning. Depending on circumstances, options include excluding data from sources and future pipelines, retraining, reverting to clean checkpoints, applying evaluated unlearning methods, or retiring affected models. Final decisions must match rights, obligations, and expert-verified feasibility.

### 16.3. Withdrawing Choice and Restricting Processing

If an AI purpose relies on consent or mutable user choices, systems must propagate status updates across related flows: live inference, queued training jobs, queues, vendors, and analytics. Halting future processing vs. handling past derived data are distinct tasks; communicate clearly to subjects per applicable law.

## 17. Governance, Roles, and Evidence

AI privacy is cross-functional. Model developers cannot independently validate all legal bases; legal teams cannot verify network payloads without technical evidence.

| Role | Typical Responsibilities |
| --- | --- |
| Product owner | Feature purpose, user groups, impact, and release scope |
| Data owner/steward | Dataset sources, quality, lineage, usage rights, and retention |
| ML/AI engineer | Pipelines, models, prompts, RAG, evaluation, filtering, and model versions |
| Platform/DevOps | Runtime, secrets, logs, deployment, storage, backups, and networking |
| Security | Threat modeling, access control, encryption, incident response, and red teaming |
| Privacy/DPO or privacy lead | Legal basis, necessity/proportionality, subject rights, DPIA/PIA, and transparency |
| Legal/compliance | Applicable laws, contracts, data transfers, and sector restrictions |
| Vendor/procurement owner | Due diligence, DPA, subprocessors, retention, deletion, and vendor changes |
| QA/evaluation | Privacy testing, test fixtures, evidence, regressions, and release gates |
| Authorized approver | Go/no-go decision and residual risk acceptance within authority |

### 17.1. Pre-Deployment Evidence Package

An evidence package may include:

- Purpose description, processing basis, and subject groups.
- Data inventory, data flow diagram, source list, and vendors.
- Dataset provenance and quality/de-identification review records.
- DPIA/PIA or screening results and authorized decisions.
- Model card/system description, model version, and known limitations.
- Privacy threat model, extraction/RAG/output test results.
- Logging, retention, access control, and deletion configurations.
- Vendor DPAs/agreements, subprocessor info, and processing regions.
- Release checklist, test outcomes, findings, and go/no-go sign-off.

Every piece of evidence must bind to exact versions of data, models, prompts, indexes, SDKs, configs, and timestamps. Prior-version evidence does not automatically certify new versions.

### 17.2. Keep Only Necessary Evidence

Audit evidence can inadvertently store real prompts, profile photos, or sensitive text. Prefer sanitized reports, reference IDs, test IDs, aggregate scores, and artifact hashes. If raw payloads must be retained for investigation, restrict permissions, purpose, retention, and subject-rights handling.

## 18. Case Study Exercise: AI Assistant in an Educational App

A student learning platform plans to add an AI assistant. Developers want to use full chat histories, assignments, photos of student work, dates of birth, school/grade, and teacher notes to fine-tune the model. During use, prompts and outputs are sent to an external provider; content is saved in observability for debugging. RAG reads learning materials and student profiles, filtering only by class ID. The model can assign a "dropout risk" label and offer recommendations to teachers.

**Tasks:**

1. Identify data categories and flows needed in the data inventory.
2. Pinpoint at least eight AI-specific privacy risks in this system.
3. Propose training data and inference data minimization options.
4. Define pre-go-live tests covering RAG authorization, logs, extraction, and data rights.
5. Propose go/conditional go/no-go criteria and post-release monitoring.

### Reference Solution Approach

**(1) Inventory:** Student and guardian data; age, school/grade, assignments, photos/OCR, chat history, teacher notes; datasets/splits/checkpoints; prompts/context/outputs; vectors/chunks/indexes; vendor APIs; APM/logs; caches, backups, and feedback.

**(2) Risks:** Children's data; repurposing learning data for out-of-purpose fine-tuning; unneeded birth dates and photos; sensitive info in notes; memorization/extraction; prompt logs at vendor; RAG cross-access across students within or across classes; embeddings persisting after deletion; inaccurate risk labels prejudicing teacher treatment; overly broad human review; inability to fulfill child/guardian rights requests.

**(3) Data minimization:** Define narrow task; try base/zero-shot models or synthetic data before fine-tuning; if datasets are needed, use only approved, field-reduced examples; drop full birth dates if unneeded; separate identifiers; put only relevant assignment scores in prompts; avoid raw photos if extracted text suffices; disable raw prompt logging.

**(4) Testing:** Student A role cannot retrieve Student B's profile; permission revocation expires index/cache access; prompt payloads contain no out-of-allowlist fields; sentinels never appear in logs; test model extraction on synthetic data; test source and vector deletion; check queues/vendors; test accuracy and impact of risk labels across relevant groups.

**(5) Decision:** No-go on initial design until confirming basis and conditions for children's data, minimizing data, restricting vendors, completing DPIA/PIA where required, and fixing authorization/logging. Conditional go possible for scoped trials with synthetic/approved data, prohibiting adverse decisions from outputs, and enforcing human review. Post-release, monitor leakage, unauthorized retrieval, complaints, model/vendor changes, and rights fulfillment.

## 19. Common Mistakes

| Mistake | Why Is It Dangerous? | How to Fix |
| --- | --- | --- |
| Auditing privacy only on training datasets | Misses prompts, logs, vectors, outputs, and vendors | Assess entire lifecycle and every boundary |
| Treating public data as unrestricted | Ignores context, rights, and purpose | Review sources, bases, and reuse conditions |
| Swapping names for IDs and calling it anonymous | Still linkable or memorizable by models | Assess re-identification, trim fields, protect mappings |
| Sending full prompts to debug | Builds sensitive out-of-purpose data stores | Metadata logging, redaction, and approved sampling |
| Assuming vendor APIs store nothing | Configs and policies may include retention/human review | Verify contracts, tenant settings, and vendor evidence |
| Testing accuracy alone | Misses memorization, extraction, and output disclosure | Add privacy threat tests and authorization checks |
| Filtering RAG after retrieval | Data already entered model context before filtering | Enforce permissions pre-retrieval; isolate tenants |
| Deleting source docs while leaving vectors | Information traces remain retrievable | Lineage and deletion workflows for embeddings/caches/indexes |
| Treating human review as sufficient | Reviewers may see too much or trust bad outputs | Scope access, guidelines, audits, and correction rights |
| Using DP as total compliance guarantee | Ignores sources, purposes, rights, and other flows | Position DP within holistic controls and explain limits |
| Skipping re-assessment on model change | Behavior, logging, and outputs can shift | Versioning and privacy regression testing |
| Accepting risks internally despite lacking legal basis | May violate mandatory statutory obligations | Escalate to privacy/legal, restrict, or halt processing |

## 20. Pre-Deployment AI Privacy Checklist

- [ ] AI purpose is specific, owned, and avoids bundling training, inference, analytics, and marketing.
- [ ] Processing basis and jurisdictional/sectoral legal conditions are established for each purpose.
- [ ] Data subjects are identified, including children, vulnerable groups, and third parties.
- [ ] Data inventory and flow maps cover sources, datasets, models, prompts, RAG, vendors, logs, backups, and deletion.
- [ ] Dataset sources, usage rights, quality, accuracy, and lineage are verified.
- [ ] Necessity/proportionality and less intrusive alternatives are evaluated.
- [ ] Excess data, secrets, identifiers, and sensitive content are filtered using suitable methods.
- [ ] Memorization, membership inference, inversion, extraction, and output leakage risks are evaluated.
- [ ] Embeddings/vector stores enforce access controls, retention, tenant isolation, and deletion workflows.
- [ ] Prompts, context, files, and conversation histories are minimized; logs store no unneeded raw content.
- [ ] Vendors, subprocessors, processing regions, retention, training use, human review, and deletion are vetted.
- [ ] RAG checks permissions pre-retrieval and blocks cross-user/cross-tenant retrieval.
- [ ] Outputs are assessed for consequences; high-impact decisions receive deep review and redress mechanisms.
- [ ] DPIA/PIA or screening exists with owners, controls, and residual risks.
- [ ] Tests use synthetic/sentinel data; distinguishing pass, fail, and inconclusive.
- [ ] Access, rectification, withdrawal, restriction, and deletion workflows cover sources, vectors, logs, vendors, and model artifacts where applicable.
- [ ] Versioned records exist for models, datasets, prompts, indexes, configs, vendors, and pre-release test evidence.
- [ ] Kill switches, incident response, monitoring, and re-assessment triggers are active.
- [ ] Approved go/no-go decision exists; unmet conditions are never bypassed by assumptions.

## 21. Key Takeaways

**Pre-deployment AI privacy assessment must span the entire lifecycle and actual data flows, not merely training datasets or a single model artifact.** Establish purpose and processing basis, demonstrate necessity and proportionality, minimize data, evaluate memorization/extraction/inference risks, and protect prompts, RAG, embeddings, outputs, logs, and vendors. Technical safeguards such as pseudonymization, differential privacy, federated learning, or encryption address only slices of the threat landscape and never replace data governance, transparency, or data subject rights. Before launch, require testing, version-bound evidence, DPIA/PIA where needed, and authorized go/no-go sign-off. After launch, changes to models, data, prompts, vendors, or purposes must trigger re-assessment. That is how **Privacy by Design** is embedded into AI systems from design through operation and end-of-life.
