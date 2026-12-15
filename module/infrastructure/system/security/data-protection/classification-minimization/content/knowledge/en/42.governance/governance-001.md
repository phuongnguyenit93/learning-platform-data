# Data classification policy

## 1. The problem: having labels without an operational policy

A learning platform stores learner profiles, test scores, course materials, access logs, Kafka events, reports, and backups. The product team tags the `learner_profile` table as `CONFIDENTIAL`; the data team exports a `gradebook` CSV to an analytics tool and assumes it is sufficiently protected because the file resides in a private bucket. Another service writes learner emails into APM traces, while CI stores a database snapshot from production for testing. When a learner closes their account, the primary database is deleted, but search results, logs, research exports, and test copies have not been reviewed.

What is wrong does not lie only in a single technical rule. The organization lacks unified answers to these questions:

- **What should be classified?** Datasets, fields, records, files, logs, model features, backups, or third-party data?
- **By what criteria should it be classified?** Potential harm if disclosed, tampered with, made unavailable, misused, or linked to an individual?
- **Who is accountable?** Data owner, data steward, system owner, report creator, security/privacy, or vendor?
- **Which requirements do labels trigger?** Access rights, masking, encryption, collection limits, retention, data export, use in testing, logs, or AI?
- **How are labels changed?** When the source changes, fields are added, data is used for a new purpose, exported to a partner, or more sensitive data is discovered?
- **How is enforcement proven?** Catalog, technical policy, testing, monitoring, audit, exceptions, and remediation?

A **data classification policy** is a policy that defines **the objects that must be classified, the criteria and sensitivity/impact levels, approval roles, corresponding controls, how labels are applied, and the re-evaluation process** across the data lifecycle. A label only has governance value when it entails verifiable decisions.

This lesson belongs to the **Governance** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module guides the design of data classification and minimization policies from inventory, labeling, and purpose/sharing scope to masking, collection restriction, retention, deletion, and protection of logs, copies, backups, and test data. Therefore, the lesson treats the classification policy as the foundation for all the above controls, **not as a standalone goal to attach as many labels as possible**.

### Learning objectives

After this lesson, learners can:

1. Distinguish **classification level, data category, label, tag, policy, standard, procedure**, and control implementation.
2. Build a simple, consistent, approved taxonomy with classification criteria based on disclosure/integrity/availability and privacy context.
3. Define source-of-truth, ownership, and RACI for classification, changes, exceptions, and incident handling.
4. Design a metadata schema and policy evaluation by source, field, purpose, subject, recipient, environment, and label version.
5. Apply classification to structured/unstructured data, event payloads, logs, backups, cloud objects, test fixtures, analytics/AI, and third-party sharing.
6. Link classification with minimization, access/authorization, masking/redaction, encryption, DLP, retention, deletion, and incident response, avoiding deriving controls mechanically from labels.
7. Build workflows for reclassification, declassification, exceptions, policy drift, and audit evidence.
8. Write YAML/JSON, SQL, Java/Spring Boot, and Mermaid examples to model controls; design metrics and acceptance tests.

## 2. How policy, standard, procedure, and label differ

### 2.1. Policy

**Policy** answers "what is mandatory and why": data in scope must have an owner, classification, and purpose; do not send sensitive data to unapproved channels; protect and process according to lifecycle policy. A policy requires an owner, approval, version, effective date, and scope.

### 2.2. Standard

**Standard** specifies the uniform way to comply with policy: classification tiers, metadata field definitions, minimum requirements per tier, label patterns, export approval conditions, or verification characteristics. Standards must reflect the threat model and applicable regulations.

### 2.3. Procedure and runbook

**Procedure** states operational steps: the dataset creator declares owner and purpose; the steward checks the data dictionary; security reviews sensitive data; the system applies tags; controls are verified. **Runbook** handles specific situations such as discovering a publicly exposed file or an incorrect label.

### 2.4. Label/tag

**Label** is the classification outcome (e.g., `RESTRICTED`). **Tag** is the concrete metadata attached to an asset (e.g., `data_classification=RESTRICTED` or `pii_category=CONTACT`). Tags can be modified or drift, so they are **not enforcement by themselves**.

### 2.5. Data category

A category describes the **nature of the data**: `PII_CONTACT`, `AUTH_CREDENTIAL`, `ACADEMIC_SCORE`, `PAYMENT_REFERENCE`, `SUPPORT_NOTE`, `PUBLIC_COURSE_CONTENT`. Category is not a public exposure level. An assignment answer may belong to category `ASSESSMENT_SUBMISSION` and label `CONFIDENTIAL`, yet depending on context may require multiple specific controls.

### 2.6. Data handling rule

Handling rules answer whether data may be collected, viewed, extracted, shared, logged, used in testing/AI, how long it is kept, and how it is deleted. The same `CONFIDENTIAL` label may have different retention periods and authorized recipients depending on purpose/contract.

### 2.7. Data does not always have a single label

A single record may include email, score, credential reset token, support notes, and guardian-related information. Policy may require classification by field and derived export; a dataset-level label is an aggregate for a use case and does not permit ignoring individual sensitive subfields.

### 2.8. Implementation order

```text
Business purpose + processing inventory
    → data category/impact/context
    → approved classification decision
    → label/tag + effective policy reference
    → authorization/minimization/retention/control plan
    → enforced technical controls
    → evidence/monitoring/reassessment
```

Do not invert this into "take a label from the user and by default allow everything belonging to that label tier."

## 3. Policy scope and object definitions

### 3.1. Coverage from source to copies

Policy should apply to data created, collected, processed, stored, transmitted, or shared by the organization within the defined scope. Not only databases: includes API payloads, message keys/headers, caches, object versions, logs, backups, test artifacts, screenshots, dashboards, AI prompts/embeddings, employee exports, and vendor copies.

### 3.2. Data assets and units

| Unit | Example | Points to examine |
| --- | --- | --- |
| Data product | Course completion report | Audience/purpose/aggregate disclosure |
| Database/schema/table | `learning.gradebook` | RLS, indexes, replicas, backup |
| Field/column | `guardian_phone` | Direct identifier, purpose |
| Record/group | Results for a 3-person class | Small cohort risk |
| File/object | Certificate PDF | Content + metadata + QR |
| Message/event | `AssessmentSubmitted` | Key/header/payload/DLQ |
| Log/trace | API error span | Raw values, sinks |
| Derived representation | Risk score/embedding | Linkability/inference |
| External copy | Vendor dataset | Contract/role/subprocessor |
| Backup/snapshot | PITR/CI DB clone | Preservation/restore/TTL |

### 3.3. Asset hierarchy

A dataset has multiple field-level categories. An export file containing a combination of fields must be decided by **the exact exported content and access context**; do not label it PUBLIC just because most columns are non-sensitive. A backup may contain hundreds of tables across multiple categories; policy needs controls matching the risk level of the content in scope.

### 3.4. Identifiable vs anonymous

`SHA-256(email)`, pseudonymous IDs, near-unique course/time patterns, embeddings, and free text may still be linkable. Do not treat "masked" or "aggregated" data as automatically classified PUBLIC. Anonymity must be verified separately against context/threat model.

### 3.5. External datasets

Data received from partners may carry contractual confidentiality/usage restrictions. Policy must record source, owner, allowed purposes/recipients, jurisdiction/contract refs, onward-transfer rules, classification, and expiry; do not automatically lower the label because the data came from a vendor.

### 3.6. Third-party roles

Controller, processor, subprocessor, or independent controller are roles determined by the processing activity and applicable law/contracts. A classification policy does not itself determine legal roles, but must link a review of roles/obligations when transferring data.

### 3.7. Shadow copies

CSVs in personal email, files on local laptops, notebook caches, or unsupported SaaS may not be scanned by the catalog. Policy must combine procurement/IAM/DLP/education/incident reporting to manage outside paths; UNKNOWN scan coverage does not equal zero copies.

### 3.8. Policy boundaries

A policy may apply to internal staff, contractors, customers, and vendors under different conditions; actor/access context must be stated. Do not write "all data held by the organization" without defining which parties are actually subject to which technical/contractual controls.

## 4. Classification policy design principles

### 4.1. Purpose first

**Do not collect data just because you can label and protect it.** Every processing activity needs purpose, necessity, lawful/contractual basis where applicable, owner, and retention logic. Classification is a tool to determine control levels after deciding whether the data needs to be processed.

### 4.2. Need-to-know and least privilege

A label does not grant access by itself. Access depends on principal, role, purpose, tenant, resource ownership, time/location/session risk, and obligations. An administrator with technical access does not necessarily have a legitimate business purpose to read learner records.

### 4.3. Conservative handling for unknowns

Assets without classification or with insufficient detector identification → `UNKNOWN/REVIEW_REQUIRED` with appropriate risk-based default protection, not automatically PUBLIC. A "fail closed" control must be designed alongside availability/recovery so it does not cause erroneous data deletion or critical disruption.

### 4.4. Minimize before classify for transfer

When an API only needs completion status, do not pass the entire learner profile and then try to label it. Use explicit projection, purpose-bound event schemas, and deny unexpected fields. Classification is still required for the remaining fields.

### 4.5. Context matters

A list of public names may be low-sensitivity for one purpose; the same names linked with specialized learning support or grade scores may be more sensitive. Do not make a keyword→label mapping table the final decision for every circumstance.

### 4.6. Reproducibility and evidence

Decisions must include `policyVersionRef`, decision rationale, classifier/method version, reviewer, effective date, source scope, and controls. A label attached by an auto scanner is only an observation if it has not met confidence/review rules.

### 4.7. Change and continuous review

Schema changes, new purposes, new recipients/vendors, sensitive-field discovery, public releases, AI model features, contract changes, or incidents must trigger review. A policy is not approved only once when creating a database.

### 4.8. Outcome over labeling volume

The number of labels attached does not prove safety. Measure the percentage of assets with owner/retention, unapproved exports blocked, reduction in log data leakage, exceptions resolved, deletion verified within scope, and residual unknowns.

## 5. Illustrative taxonomy: sensitivity and impact levels

### 5.1. Four-tier example

| Tier | Illustrative definition | Example |
| --- | --- | --- |
| **PUBLIC** | Permitted for broad publication after approval and content review | Approved course description page |
| **INTERNAL** | For internal operations only; external exposure has limited impact but must not be made public without authorization | Routine coordination plans |
| **CONFIDENTIAL** | Could cause significant harm to learners/organization if exposed or misused | Learner emails, grades, support notes |
| **RESTRICTED** | High risk/strict control: secrets, strong identifiers, special categories where applicable, or bulk sensitive data | API secrets, identity documents, authentication material |

**The table is an educational taxonomy**, not a legally mandated classification system for every country or organization. Tiers must be approved according to threat model, scale, obligations, and business context. Different names may be used if definitions and mappings are clear.

### 5.2. Do not default to PUBLIC when found on the Internet

Information previously leaked publicly does not automatically become data permitted for reuse for every purpose. Source, legal status, sensitivity, secondary-use risks, and privacy concerns still need review.

### 5.3. Impact on confidentiality

If email/login IDs or exam results are exposed, who could be affected, to what degree, how many subjects, likelihood of misuse, breach obligations, audience, and exposure reachability? A bulk dataset may have a different impact than a single protected record.

### 5.4. Impact on integrity

A public sample answer that is tampered with can affect learning; tampered exam scores directly affect learners. Policy may assess integrity risk independently of confidentiality, rather than forcing every asset into a single simple composite score.

### 5.5. Impact on availability

Losing final grade tables or the certificate issuance system can cause major disruption. A low confidentiality level does not automatically mean low backup/recovery requirements. Availability assessments should be stored separately under the BIA/DR plan.

### 5.6. Privacy and legal constraints

A data category with specific requirements (e.g., data subjects/minors, legal hold, regulated identity, contractual confidentiality) requires control overlays under applicable law/contracts. Do not state that every email belongs to the same tier "by law" without verifying the regulation/context.

### 5.7. Record/field mixing

If a CSV contains 99% PUBLIC course IDs and 1% reset tokens, do not downgrade the whole file to INTERNAL by majority. Apply projection/redaction/segregation before export; if separation is not possible, apply controls appropriate to the most sensitive part and the purpose/recipient.

### 5.8. Levels are not permissions

`PUBLIC` may still require release approval, copyright/license, and integrity. `RESTRICTED` does not automatically mean infinite retention. Labels guide baseline controls; authorization/retention/purpose still require separate decisions.

## 6. Classification decision criteria: from category to impact

### 6.1. Two-step evaluation process

Step one identifies the **content type** (PII contact, learning results, credentials, free text, telemetry, source code, public learning content). Step two evaluates **contextual impact**: confidentiality, integrity, availability, scale, audience, linkability, purpose, and contractual/regulatory constraints. Do not assume every category has a single label across all systems.

### 6.2. Decision questions

```text
1. Data describes or can be linked to which subjects/entities?
2. What business purpose requires each field?
3. Who may access the source and derived copies?
4. What happens if it is disclosed, modified, lost, or retained too long?
5. Is the content public by authorized release, or merely exposed?
6. Which external recipients, jurisdictions, obligations and contracts apply?
7. What attributes become sensitive when joined with another dataset?
8. Are there backup, logs, test, AI or third-party copies?
9. What controls and evidence are feasible?
10. Who approves the decision and when must it be reviewed?
```

### 6.3. Scale and aggregation

100,000 learners with contact+grade creates different exposure than an aggregated cohort report. Bulk count does not automatically raise a label via a universal formula, but is an important input for assessing privacy impact and response prioritization.

### 6.4. Linkability

A `learner_hash` used across all products can become a stable pseudonymous identifier. It can be joined with score/time/course and auxiliary data. Classification should consider context, not merely search for `@` in strings.

### 6.5. Unstructured data

Support notes, essays, attachments, and logs contain data outside formal schemas. Do not classify by bucket name `support/` and default to INTERNAL; use controlled content review/detectors, a sampling strategy, and handling for unknowns.

### 6.6. Integrity/availability overlay

For example, a public certificate validation key/document may need high integrity protection; a registration system may need high availability. If the organization uses a separate axis such as `integrityCriticality=HIGH`, state how it maps to controls rather than forcing it into confidentiality tiers.

### 6.7. Point-in-time decision definition

A report prior to public release may be CONFIDENTIAL because it is not yet approved; after approved release, **that exact report and exact scope** may be PUBLIC. Source data and working files do not automatically become PUBLIC along with it. Record change rationale, time, and approved output fingerprint.

### 6.8. When evidence is insufficient

Use status `UNCLASSIFIED/UNKNOWN/REVIEW_REQUIRED` and a clear protective default; do not automatically assign `INTERNAL` because automation cannot read a PDF. An unclassifiable finding must have an owner and review deadline and must not be automatically deleted if subject retention/holds are unclear.

## 7. Data category catalog and overlays

### 7.1. Example category registry

| Category | Example fields | Characteristics to check |
| --- | --- | --- |
| `PUBLIC_LEARNING_CONTENT` | Published title, description | Release approval, copyright, integrity |
| `PII_CONTACT` | Email, phone, address | Identifiability, communication purpose |
| `PII_ACCOUNT` | Name, learner ID, account links | Subject mapping, tenancy |
| `AUTH_SECRET` | Password reset token, API key | Secret handling/rotation, no logging |
| `ACADEMIC_RECORD` | Score, answer submission, certificate | Accuracy, access, retention |
| `SUPPORT_FREE_TEXT` | Support notes, attachments | Mixed/unstructured PII |
| `SESSION_TELEMETRY` | IP, device metadata, event traces | Linkability, data minimization |
| `PAYMENT_REFERENCE` | Billing reference, transaction status | Financial/contractual context |
| `MODEL_DERIVED` | Prediction, embedding, feature vector | Inference and re-identification |
| `SECURITY_AUDIT` | Incident/action metadata | Forensics/integrity/access |
| `TEST_DATA` | Synthetic/derived fixtures | Provenance, production contamination |

### 7.2. Category ≠ classification

An `ACADEMIC_RECORD` may contain individual/group/aggregate data and multiple purposes. The registry describes constraints/risk factors, while the classification decision binds to the exact asset/release/recipient context. Do not build `if category then label=...` logic without exception/review semantics.

### 7.3. Overlay for credentials

Secrets like live access tokens typically need controls more specialized than "RESTRICTED": vault/KMS, short lifetime, no plaintext logs, rotation/revocation, scoped service identities. **Encryption** does not make a secret safe if the key is exposed or an endpoint is authorized to return plaintext.

### 7.4. Subject-based overlay

Learners, guardians, staff, instructors, contractors, and individuals appearing in support notes have different rights and processing conditions. A record may contain multiple subjects, so a single `subjectRef` cannot be used to blindly apply deletion or consent.

### 7.5. Legal/contractual overlay

For data subject to retention obligations, contractual disclosure restrictions, or preservation holds, record `obligationRef`, jurisdiction/context, and policy version. Do not treat a `RESTRICTED` label as a legal basis to retain data indefinitely.

### 7.6. Derived/inferred categories

An embedding or risk score without an email can still reflect sensitive information; when input fields are transformed into a derived dataset, classification must consider lineage, linkage, inference, and intended audience, rather than automatically "stepping down one tier" via transformation.

### 7.7. High-volume categories

Logs, clickstreams, device events, and support tickets can be high-volume and heterogeneous. Do not use a single PUBLIC label for all `telemetry`; classify by source/field/event type and default to conservative classification for unknown payloads.

### 7.8. Registry governance

Category code, description, examples/counterexamples, semantic owner, mapping/controls, effective version, and deprecation policy must be governed; renaming a category must not cause labels in Kafka, staging, or old backups to lose meaning.

## 8. Governance roles: RACI and decision rights

### 8.1. Core roles

- **Data owner:** Accountable for business purpose, data criticality, and classification decisions within delegated authority.
- **Data steward:** Maintains the data dictionary/catalog, classification metadata, review cadence, and lineage quality.
- **System/service owner:** Ensures technical controls across DB/API/storage/logs/backups and operational evidence.
- **Security:** Proposes baseline controls, threat model, access/DLP/security monitoring, and violation handling.
- **Privacy/legal/compliance:** Evaluates laws/contracts, processing purpose/rights, external sharing, and exceptions where applicable.
- **Data producer/developer:** Declares fields/sources/transforms, maintains schema contracts, implements and tests policy.
- **Recipient/vendor manager:** Tracks sharing permissions, contract/processor obligations, deletion/return, and assurance.
- **Audit/risk:** Evaluates effectiveness independently within organizational scope, without turning audit into unlimited raw PII access.

### 8.2. Reference RACI

| Activity | Data owner | Steward | System owner | Security | Privacy/legal |
| --- | --- | --- | --- | --- | --- |
| Purpose/necessity | **A** | R | C | C | C |
| Classification proposal | **A** | **R** | C | C | C |
| Sensitive legal/contract review | C | R | C | C | **A/R** per org |
| Catalog label/version | A | **R** | C | C | C |
| Technical enforcement | C | C | **A/R** | C | C |
| External sharing approval | **A** | R | C | C | C/A per law |
| Reclassification/declassification | **A** | **R** | C | C | C |
| Exception approval | A per risk | R | R | A/C per risk | A/C per obligation |
| Review/audit evidence | A | **R** | **R** | C | C |

This RACI is **only an example**; do not create two ambiguous Accountable parties. The organization must specify authority, delegation, and segregation of duties for each decision. Where distinct legal authority exists, it must not be overridden by a technical data owner.

### 8.3. Who may change a label?

An analyst may request a label correction but must not self-downgrade from RESTRICTED to PUBLIC for export convenience. Evidence, an appropriately authorized reviewer, reason, affected assets/downstream copies, and effective time are required. Having permission to update a bucket tag does not equal policy approval authority.

### 8.4. Automation ownership

Detectors only flag possible PII/sensitivity. If confidence is low, the case requires steward/owner review. If a scanner changes labels automatically, it must have policy-level authority, versioning, override limits, and audit, avoiding false-negative downgrades.

### 8.5. Segregation of duties

The person proposing an external export should not simultaneously be the sole independent final approver for a high-risk classification downgrade; a code owner must not bypass a security gate using a user-supplied metadata flag. Design review workflows according to risk level.

### 8.6. Vendor ownership

Assign an owner accountable for vendor dataflows, subprocessors, catalog/contract drift, and offboarding. Do not remove a vendor from the inventory when disabling an integration if historical copies or deletion obligations remain open.

### 8.7. Incident escalation

If public exposure of confidential data is detected, operators may execute containment per playbook even if classification review is incomplete, while preserving minimal evidence and contacting security/privacy/legal. Do not wait for a monthly steward review during an active leak.

### 8.8. Accountability is not paperwork

A signed policy where nobody fixes bucket permissions, tests, or export jobs is ineffective. RACI must connect to concrete control owners, release gates, SLAs, on-call, and evidence.

## 9. Metadata model for labels and decisions

### 9.1. Do not store only a single string

```yaml
data_classification_record:
  asset_ref: LEARNING-GRADE-DATASET
  asset_type: DATASET
  schema_version_ref: grade-schema-v4
  data_categories: [ACADEMIC_RECORD, PII_ACCOUNT]
  confidentiality_label: CONFIDENTIAL
  integrity_criticality: HIGH
  availability_criticality: MEDIUM
  purpose_refs: [ACADEMIC_ASSESSMENT, APPROVED_APPEAL_HANDLING]
  owner_ref: academic-data-owner
  steward_ref: learning-data-steward
  classification_policy_ref: DATA-CLASSIFICATION-v3
  decision_method: OWNER_REVIEWED_FIELD_INVENTORY
  decision_ref: CLASS-DECISION-017
  decision_state: APPROVED_FOR_DEFINED_SCOPE
  effective_at: "2026-11-30T02:00:00Z"
  next_review_trigger: SCHEMA_OR_RECIPIENT_CHANGE
  retention_policy_ref: ACADEMIC-RECORD-RETENTION-v4
  approved_access_policy_ref: ASSESSMENT-RBAC-ABAC-v2
  downstream_lineage_ref: GRADE-DATAFLOW-v4
```

These refs and values are synthetic; a classification record is metadata and does not enforce itself. When information is missing, use `UNKNOWN/PENDING` instead of filling in false values.

### 9.2. Label semantics and namespace

Define canonical names/codes, allowed values, synonyms, version, effective time, and cross-system mappings. For instance, `confidentialityLabel=CONFIDENTIAL` differs from `dataCategory=PII_CONTACT`; avoid overloading a single `classification` key for both meanings.

### 9.3. Stable asset identity

`assetRef` must be unique within the proper scope (tenant/service/region/version as appropriate). Do not use full email, raw file path, or signed URL as `assetRef`. An opaque ID can still be linkable, requiring protected mapping and access controls.

### 9.4. Source of truth

The catalog/approved classification registry is the authoritative source; object tags, DB comments, and headers are **materialized metadata copies** that must stay synchronized. When a tag and the registry conflict, policy must specify precedence and safe fallback.

### 9.5. Versioning

If policy v3 elevates `support_note` to RESTRICTED, old object versions, logs, embeddings, and vendor copies need review/control remediation; do not change a YAML tag and assume all copies are safe.

### 9.6. Provenance

Record human-reviewed, auto-detected, inherited, propagated, contract-required, overridden, legacy-inferred, with evidence/confidence. `confidence=0.98` cannot equate to permission-to-share if the detector has not been evaluated/calibrated.

### 9.7. Lifecycle timestamps

`createdAt`, `classifiedAt`, `effectiveAt`, `lastVerifiedAt`, `reviewDueAt`, and `declassifiedAt` are distinct. Do not reset a retention trigger just because someone updates a label, to avoid extending data retention indefinitely.

### 9.8. Metadata also needs retention

The catalog contains source refs, tenant maps, subject scopes, sensitivity, and system topology, which can be sensitive. Restrict permissions/audit/TTL for evidence; do not retain full PII just to "prove the label was correct."

## 10. When must data be classified and re-evaluated?

### 10.1. At design time

New data schemas and event contracts need declared purpose, field categories, owner, recipient, and retention before entering production. CI can block unknown sensitive fields per policy.

### 10.2. At ingestion

Check file uploads, free-text, API request payloads, and incoming vendor datasets; if unverified, quarantine or apply limited processing within scope without pushing risky data into shared logs/analytics.

### 10.3. Upon transformation

Derived tables/reports may be generalized, redacted, or aggregated. Reclassification occurs only after risk evaluation/output tests and approval if required; the input source keeps its label. Do not automatically lower a label just because a function named `mask()` ran.

### 10.4. Upon sharing

API responses, research CSVs, webhooks, Kafka events, vendor uploads, and public certificates all require scope/field/recipient checks. The source label is an input, but output classification can differ due to fields or audience; decisions must not propagate blindly.

### 10.5. When joining auxiliary data

Two INTERNAL datasets separately may form a sensitive profile when joined. Trigger classification reassessment when adding stable IDs, geography/time precision, ML inference, or public auxiliary data increases linkability.

### 10.6. When storage/controls change

A new replica, backup, object version, log sink, AI vector store, or region may not change the category, but can change exposure, access, or retention posture. Policy requires risk-based review and technical control propagation.

### 10.7. After an incident or misdetection

If a scanner detects raw IDs in a data product labeled PUBLIC, pause sharing/contain per the incident process, triage provenance, update labels, and remediate copies. Do not simply "change label from PUBLIC to CONFIDENTIAL" and close the case.

### 10.8. Declassification

Lower classification only when there are **new conditions/content and evidence** (e.g., approved public release, irreversible aggregation under an appropriate threat model, data no longer sensitive upon review). Include authorization, version, recipient scope, source-copies separation, and audit. Do not remove default encryption/access on raw copies when one output is made public.

## 11. Manual, automated, and hybrid classification

### 11.1. Manual classification

The data owner/steward understands business purpose and semantics: a numeric string might be an exam session ID or a national identifier. Manual review is useful for new data products, high-risk changes, rare free-text attributes, and declassification decisions; however, it is slow and inconsistent without criteria, forms, and SLAs.

### 11.2. Rule-based detectors

Regex for email/phone, schema field annotations, allowlists/denylists, file metadata, object prefixes, or document classification help identify candidates. **False positives and false negatives** always exist; do not downgrade a label based on "regex found nothing."

### 11.3. ML-based detectors

NER/text classifiers or DLP engines can recognize non-formatted content. They require valid evaluation datasets, precision/recall by language/field/class, drift monitoring, adversarial input handling, calibration, and protection of scanned content. Even a high score does not replace business/legal decision authority.

### 11.4. Confidence and human review

```yaml
classification_detection:
  observation_ref: SCAN-SYNTH-017
  asset_ref: SUPPORT-FREE-TEXT-DATASET
  candidate_categories: [PII_CONTACT, SUPPORT_FREE_TEXT]
  proposed_label: CONFIDENTIAL
  detector_ref: CONTENT-DETECTOR-v3
  confidence_band: HIGH
  decision_state: PENDING_OWNER_REVIEW
  content_sample_exported: false
```

`confidence_band=HIGH` is a detector output; the `PENDING_OWNER_REVIEW` decision is separate. For clear high-risk secret findings, containment may need to trigger automatically per an approved playbook before review.

### 11.5. Hybrid workflow

Use rules to classify obvious schema categories, detectors to find unexpected PII, and human approval for ambiguous cases, downgrades, or external sharing. Human reviewers must have authorization/need-to-know, and tooling must not expose all raw data to the entire team.

### 11.6. Sampling and coverage

If 10% of documents are scanned, the result is a sample-based finding and does not prove the remaining 90% are safe. Report coverage, error/missing files, supported languages/formats, and stale scans. When a scanner cannot read an encrypted PDF, assign UNKNOWN with an owner/action.

### 11.7. Conflict resolution

The owner sets `PUBLIC` while a detector spots a credential-like string: policy requires evidence-based review/containment rather than auto-downleveling; nor does it automatically assert it is a live token from a pattern match alone. Record source-of-truth and escalation.

### 11.8. Test the classifier

Synthetic canary positives/negatives, Unicode Vietnamese names, nested JSON, PDF/Office hidden metadata, hashed identifiers, rare course contexts, SQL/log payloads, and source changes. Evaluation must inspect actual field/image/text coverage, not just overall accuracy.

## 12. Label inheritance and propagation across transformations

### 12.1. Conservative rule

When combining two sources, default handling must not be lower than the relevant control constraints of the source inputs, unless there is an **approved transform and evidence** proving the output has different risk/purpose. No single mathematical `max(label)` function suffices for every scenario when classification is multidimensional.

### 12.2. Field projection

An API outputting only `completion_status` and `course_category` may require a different scope than a full profile. However, exact timing + rare course can still be linkable; reclassify by output/audience rather than mechanically inheriting PUBLIC.

### 12.3. Aggregation

`COUNT(DISTINCT learner_ref)` by quarter/course may suit reporting; small-cell disclosure and repeated filter differencing still pose risks. Classification downgrades require privacy evaluation by audience/release, not just checking that email is gone.

### 12.4. Pseudonymization

HMAC/opaque tokens reduce direct identity exposure but retain keys, mappings, and linkability. Attach the `PSEUDONYMOUS_IDENTIFIER` category or overlay and maintain controls. Do not automatically classify as PUBLIC.

### 12.5. CDC/event propagation

A database column is reclassified; the CDC topic key/header/payload, DLQ, mirrored broker, consumers, warehouse sinks, and replay backups also need review. Event schema compatibility is not privacy compatibility.

### 12.6. Logs/traces

An application logger may serialize the same object into logs: if the body contains a RESTRICTED credential, the log copy carries the corresponding classification/risk; ideally, policy blocks logging credentials upfront rather than trying to label them after a leak.

### 12.7. Backups/archives

Backups retain source content at time-of-snapshot; when a source is reclassified or deleted, historical snapshots carry separate risk and retention. Old bytes do not transform automatically just because the catalog label changed. Restores must reconcile current access and deletion state.

### 12.8. Derived AI data

Feature stores, embeddings, prompt outputs, and model summaries may contain or allow inference of sensitive data. Lineage/semantic assessment must cover derived attributes, model versions, and training/evaluation snapshots; do not classify only original documents.

## 13. Policy-to-control mapping: no blind lookup table

### 13.1. Illustrative baseline controls

| Control dimension | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| Authorized release | Approved content | Internal for valid purpose | Approved audience+purpose | Specialized risk-based approval |
| Authentication | Feature-dependent | Typically required | Mandatory when reading private data | Strong/scoped identities, JIT where appropriate |
| Authorization | Integrity/admin controls | Role/team scope | Least privilege + tenant/subject context | Need-to-know, strict audit, elevated safeguards |
| Network | Secure delivery | Secure channels | TLS/segmentation per architecture | TLS and strong peer identity per threat model |
| At rest | Per system risk | Per baseline | Encryption and key controls | Strong key separation/rotation if needed |
| Export | Content rights | Internal authorized | Scoped export, DLP/audit | High-risk review, minimize/controlled destination |
| Logging | Do not log secrets | Metadata-first | Redaction/limited retention | No raw sensitive values; protected exceptions |
| Test use | Authorized public fixture | Synthetic preferred | Synthetic or approved de-identified | No routine raw test copies |
| Retention | Purpose/obligation | Purpose/obligation | Purpose/obligation + safe disposal | Purpose/obligation + higher assurance |
| Monitoring | Integrity/availability | Owner/tag drift | DLP/retention/access findings | Higher-priority violations and visibility |

Each cell is only an example baseline; **it does not replace** legal/contract obligations, incident needs, or business BIA. For PUBLIC, websites still require TLS and integrity; for RESTRICTED, data is not automatically retained longer.

### 13.2. Control overlays

Credentials, regulated identity documents, minors' data, bulk exports, third-party transfers, legal holds, or public releases have specialized rules. For example, `SECRET_NO_LOG` must apply to AUTH_SECRET regardless of dataset label, and `HOLD_RESTRICTED_USE` still applies when a retention deadline arrives.

### 13.3. Authorization decision

```text
decision = evaluate(
    verifiedPrincipal, authenticatedSession,
    requestedAction, resourceAssetAndFieldLabels,
    tenantOrSubjectScope, approvedPurpose,
    recipientAndEnvironment, policyVersion,
    legalAndContractObligations,
    riskSignalsAndExceptions
)
-> ALLOW / DENY / REVIEW_REQUIRED
-> field projection / masking / audit / retention obligations
```

Do not accept `approvedPurpose` or `resourceClassification` from an untrusted client. The client may propose a purpose, but the server must verify authorization and actual authority. Cached decisions require scope/version/expiry.

### 13.4. Encryption is not enough

Data encrypted in transit and at rest, if a service or vendor holds decryption access, can still be exposed outside its purpose. Controls require access/purpose/retention/monitoring; do not write "it uses AES-256 so it can be shared broadly."

### 13.5. DLP is not enough

Regex/detectors have false negatives; encrypted archives, screenshots, and stable hashes can slip through. DLP is part of defense-in-depth alongside minimization, output contracts, IAM, approvals, and auditing.

### 13.6. Class-level retention is not enough

Under the same CONFIDENTIAL label, contact data may lose its purpose after account closure, while academic grades have different obligations/appeals. Retention rules need category, purpose, trigger, obligation, hold, copy type, and recipient—not `if label==CONFIDENTIAL then keep 2 years`.

### 13.7. Deletion is not removing a tag

Deleting a `PII` tag or changing a label does not remove the bytes. Disposition must run per-target across live stores, caches, logs, versions, backups, and vendors per policy, recording evidence and uncertainty.

### 13.8. Positive controls

A good policy still lets PUBLIC content be published properly, authorized staff view minimal reports, valid backups be restored, and holds be honored. "Block all exports" can impede legitimate business and push users toward shadow IT.

## 14. Access control: RBAC, ABAC, ReBAC, and purpose limitation

### 14.1. RBAC baseline

Roles such as `INSTRUCTOR`, `LEARNER`, `SUPPORT_AGENT`, `DATA_ANALYST` help manage access. Yet within the `INSTRUCTOR` role, one should only view learners in assigned courses, not the whole database; that requires relationship/attribute policy.

### 14.2. ABAC

Attribute-based checks can evaluate `classification,subjectRef,tenantRef,courseRef,purpose,environment,time,deviceTrust` and obligations. Attribute integrity is required; callers cannot self-assert `classification=PUBLIC` or `isOwner=true`.

### 14.3. ReBAC

Relationship-based authorization such as instructor-teaches-course, learner-enrolled-course, and supporter-assigned-case. A CONFIDENTIAL label may apply to scores without determining which instructor may view them, so relationship checks are needed.

### 14.4. Purpose constraint

A support agent may need an email address to send a case-specific notice, without having permission to export the entire list for marketing.

### 14.5. Row/field and query projection

Apply tenant/row restrictions in the appropriate service/DB layer; apply field-level select/DTO projection/masking by purpose. Doing `SELECT *` and filtering on the frontend still creates raw copies in backend/logs and risks serializer leaks.

### 14.6. Break-glass access

Incidents may require temporarily elevated access, but it must have strong identity, justification, scope, expiry, audit/review, and revocability. Do not create a permanent "security_admin may view all PII" role without tracing usage.

### 14.7. Decision caching

When classification or employee roles change, stale authorization caches may allow invalid access. Cache keys must include relevant policy/resource/tenant versions, TTL, or invalidation strategy; test eventual consistency/races.

### 14.8. Deny tests

Test that a tenant A user cannot read tenant B academic records; an instructor cannot view unassigned courses; support cannot download bulk gradebooks; partners cannot access raw candidates; anonymous viewers see only approved public content; spoofed metadata is ignored.

## 15. Data minimization tied directly to classification policy

### 15.1. Data requirement contract

Each feature/API/job must document business purpose, strictly needed fields, optional/derived alternatives, retention, and recipients. Classification helps identify restricted fields, without replacing the question "is this field really needed?"

### 15.2. Notification example

To send a completion notice, an email service may need the destination contact and template code; it does not need full answer scripts, raw gradebooks, or support notes. If a vendor needs raw email at the boundary, restrict use/retention and avoid serializing email across queues/logs.

### 15.3. Analytics example

Studying quarterly completion trends can use disclosure-reviewed counts instead of row-level learner tables. For small cohorts, suppression/review is needed; aggregates are not automatically anonymous in every context.

### 15.4. Telemetry minimization

Measure performance using route templates, status, latency, safe error codes, and `traceRef`, without raw email or authorization headers. Classification policy should forbid PII/secrets in metric labels, tracing baggage, and shared logs except under approved exceptional flows.

### 15.5. Storage minimization

Do not store full raw requests "just in case"; when forensic samples are needed, require a case/owner/TTL/access/hold, not unbounded global DEBUG mode. Copying prod DB to test requires purpose/controls, not default convenience.

### 15.6. Sharing minimization

A PDF shared with one partner to verify a certificate does not grant permission to broadcast to all partners. Bind `recipientRef`, data contract, allowed claims, and onward-transfer restrictions. High classification does not replace per-purpose approval.

### 15.7. Retention minimization

Minimal collection and deletion when purpose ends or obligations dictate reduces footprint; keeping expired copies in logs/backups/tests creates risk even if the live API masks data. Measure overdue copies and deletion assurance.

### 15.8. Measurement

Track `unnecessary_sensitive_fields_blocked`, `unknown_fields_seen`, `unapproved_exports`, `raw_pii_log_findings`, and `copies_missing_purpose`; contextualize alert counts with coverage rather than reducing them by turning off detectors.

## 16. Structured data: policy for databases and data warehouses

### 16.1. Schema-level classification is not enough

A `learner_profile` table has contact fields, timestamps, feature flags, and payment refs. Labeling the whole table CONFIDENTIAL is a baseline, but field categories are needed for masking, projection, retention, and export. Not everyone allowed to view `completion_status` should view `guardian_phone`.

### 16.2. Illustrative data dictionary

| Field | Category | Baseline label | Purpose/handling note |
| --- | --- | --- | --- |
| `learner_ref` | PII_ACCOUNT | CONFIDENTIAL | Stable pseudonymous identifier |
| `email` | PII_CONTACT | CONFIDENTIAL | Contact/notification, no shared logs |
| `password_reset_token` | AUTH_SECRET | RESTRICTED | Secret vault/short TTL, never log |
| `course_ref` | COURSE_CONTEXT | INTERNAL/CONTEXTUAL | Rare course may become QI |
| `score` | ACADEMIC_RECORD | CONFIDENTIAL | Accuracy, assigned roles |
| `support_note` | SUPPORT_FREE_TEXT | CONFIDENTIAL/RESTRICTED per context | Unstructured review |
| `certificate_status` | ACADEMIC_RECORD | CONTEXTUAL | Public verification claim only if approved |
| `created_at` | TEMPORAL_METADATA | CONTEXTUAL | Correlation/linkability |

Labels are illustrative examples; real use requires impact review and mandatory overlays. `CONTEXTUAL` in the table is a reminder to evaluate, **not an official tier** in the 4-level taxonomy.

### 16.3. SQL metadata model

```sql
CREATE TABLE governed_data_asset (
    asset_ref               VARCHAR(160) PRIMARY KEY,
    asset_kind              VARCHAR(64) NOT NULL,
    owning_service_ref      VARCHAR(160) NOT NULL,
    data_owner_ref          VARCHAR(160) NOT NULL,
    classification_policy_ref VARCHAR(160) NOT NULL,
    confidentiality_label   VARCHAR(40) NOT NULL,
    decision_state          VARCHAR(40) NOT NULL,
    decision_version        BIGINT NOT NULL DEFAULT 1,
    last_reviewed_at        TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL
);

CREATE TABLE governed_field_classification (
    asset_ref               VARCHAR(160) NOT NULL
                            REFERENCES governed_data_asset(asset_ref),
    field_ref               VARCHAR(160) NOT NULL,
    field_schema_version    VARCHAR(80) NOT NULL,
    data_category           VARCHAR(80) NOT NULL,
    confidentiality_label   VARCHAR(40) NOT NULL,
    policy_ref              VARCHAR(160) NOT NULL,
    review_state            VARCHAR(40) NOT NULL,
    PRIMARY KEY (asset_ref, field_ref, field_schema_version)
);
```

This DDL is an educational sample: production requires constraints/enum tables, foreign keys for owner/policy, audit history/versioning, tenant isolation, indexes, role grants, retention, and migrations. These two tables do not enforce authorization on business data tables themselves.

### 16.4. Finding unreviewed fields

```sql
SELECT f.asset_ref, f.field_ref, f.field_schema_version,
       f.data_category, f.review_state
FROM governed_field_classification f
JOIN governed_data_asset a ON a.asset_ref = f.asset_ref
WHERE f.review_state IN ('UNKNOWN', 'PENDING_REVIEW')
   OR a.decision_state <> 'APPROVED'
ORDER BY f.asset_ref, f.field_ref;
```

This query only finds entries **already in the catalog**; new fields not yet ingested into the catalog will be missed. Schema registry/migration diff/reconciliation is needed to compare actual DB columns against classified fields.

### 16.5. Field projection

```sql
-- Example business query, avoiding SELECT *.
SELECT course_group, completion_state, completed_at
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
  AND course_ref = :authorized_course_ref;
```

Placeholders must be checked via server-side authz; selecting fewer fields does not automatically make results PUBLIC. If a data product needs aggregates, export only approved aggregates instead of per-person rows.

### 16.6. Warehouse/matviews

A materialized view may retain historical grade/learner IDs even after source deletion. Classification/lineage/retention must follow views, extracts, snapshots, and BI caches. Column masking in a dashboard does not remove raw warehouse tables.

### 16.7. DB privileges do not replace policy

`GRANT SELECT` for a role may exceed business purpose and multi-tenant scoping; use row/column controls and service-level authorization per architecture. Audit direct SQL/admin access; do not let a read-only analyst download an entire restricted table when the purpose is only an aggregate report.

### 16.8. Metadata query safety

Catalog tables describing classification can reveal systems and sensitive data mappings; restrict access. Do not query raw records to log into a GRC dashboard merely to verify a label.

## 17. API and messaging: pushing policy into data contracts

### 17.1. API contract

An API should have an approved field set per action/audience. `GET /learning/progress` for learner, instructor, and research partner has different outputs/scopes; do not reuse a single `LearnerEntity` serializer for all.

### 17.2. Illustrative Java DTO

```java
package com.example.learning.governance;

public record CompletionStatusResponse(
        String courseRef,
        String completionState,
        String reportingPeriod
) {}
```

The DTO only represents projection; it does not prove authz/PII safety if the service still logs the raw source, `reportingPeriod` is unique, or the recipient lacks permission.

### 17.3. Event schema

```json
{
  "eventId": "EVT-SYNTH-017",
  "eventType": "CourseCompletionUpdated",
  "schemaVersion": "3.0",
  "tenantRef": "SYNTH-TENANT-A",
  "courseRef": "SYNTH-COURSE-001",
  "completionState": "FINAL",
  "purposeRef": "LEARNER_PROGRESS_SYNC"
}
```

If per-learner routing is required, a stable `subjectRef` may be needed and must still be classified/controlled. This example illustrates field reduction rather than prescribing every notification scenario; lacking `subjectRef` may be insufficient for a specific business consumer.

### 17.4. Key, header, payload

Kafka message keys/headers can contain emails, JWTs, trace baggage, or source IDs. Data contracts must inspect the entire envelope; labeling only the JSON body is incomplete. Schema evolution adding `guardianPhone` may remain technically compatible yet privacy-incompatible.

### 17.5. DLQ and retry

Dead-letter queues often hold raw failed messages, exception reasons, and context; they require corresponding default handling, security, and retention. If classification or field contract validation fails, quarantine must not be a public topic; keep safe metadata in alerts.

### 17.6. Ingress validation

From webhooks/vendor APIs, reject/quarantine unexpected fields per policy and record safe reason codes; do not accept arbitrary full JSON and store it in a debug bucket. Validation relies on trusted contract versions and authentication, not client-declared labels.

### 17.7. Outbound approval

Policy checks recipient, purpose, data category/label, field projection, transport/security, and retention before dispatch. For vendor accounts, verify agreements/scopes; do not trust `recipient=internal` from a user-supplied request body.

### 17.8. API gateway vs downstream

A gateway filter can block obvious exposed fields, yet a microservice still has raw DB read access and side effects/logs. Enforcement must run at authoritative data boundaries and downstream copies, testing direct service routes as well.

## 18. Object storage, file shares, and document labeling

### 18.1. Metadata tags vs actual contents

Object tag `classification=CONFIDENTIAL` helps policies/scanning, but if the application allows public downloads via long-lived signed URLs, the tag does not prevent access. Check bucket IAM, ACLs, encryption, signed URL scope, auditing, and expiry per the threat model.

### 18.2. Office/PDF

A PDF may contain name/score, QR/certificate verification token, searchable OCR layer, annotations, hidden attachments, or XMP metadata. Word/Excel files have tracked changes, hidden sheets, comments, and embedded files. **File** classification must reflect actual content, not just the title.

### 18.3. Export manifest

```yaml
data_export_manifest:
  export_ref: REPORT-SYNTH-017
  source_refs: [GRADEBOOK-v4]
  recipient_ref: ACADEMIC-QUALITY-TEAM
  purpose_ref: COURSE_REVIEW
  allowed_fields_ref: GRADE-REPORT-PROJECTION-v2
  classification: CONFIDENTIAL
  retention_rule_ref: REPORT-EXPORT-RETENTION-v2
  owner_ref: academic-data-owner
  external_share: DENIED
  policy_version_ref: DATA-CLASSIFICATION-v3
  approval_state: APPROVED_FOR_INTERNAL_USE_ONLY
```

The manifest is metadata; the export engine must enforce source projection/recipient/TTL/access. You cannot edit YAML to look compliant after a raw gradebook has been uploaded without authorization.

### 18.4. Public release

Do not export source CSVs directly to a public bucket. Generate a **new release artifact** via projection/redaction/aggregation/privacy+utility review, reviewer approval, and provenance. The raw source keeps its own classification and controls.

### 18.5. Shared drives

A link can be forwarded/downloaded, and offline files do not auto-delete when links expire. Classification policy must govern sharing permissions, audience, guest access, download restrictions where supported, retention, and incident procedures.

### 18.6. Versioning/backups

Redacting the current object version does not delete old unredacted versions or provider replicas. Inventory versions, copies, expiry/holds, and verification semantics; do not infer complete physical purge from HTTP 404 or current listings.

### 18.7. Files with mixed content

A ZIP containing PUBLIC lessons and confidential learner submissions cannot be published as a public asset. Classify/split archive contents or apply controls according to sensitive members. A password-protected ZIP does not automatically become non-sensitive.

### 18.8. Visual labels and watermarks

A "CONFIDENTIAL" watermark helps users recognize sensitivity, but can be stripped and does not enforce ACLs. Content is not protected by watermarks; technical policies and recipients still need checks.

## 19. Logs, tracing, and telemetry: policy for the easily forgotten copy

### 19.1. Logs are a data product

Logs have their own source, purpose, owner, retention, recipients, and classification. A log containing emails, raw request bodies, SQL bind values, or reset tokens is not "safe" just because the file is in `/var/log`. Even error tracking vendors may be third parties receiving raw payloads.

### 19.2. Logging safe by design

```json
{
  "eventType": "ASSESSMENT_UPDATE_REJECTED",
  "requestRef": "REQ-SYNTH-017",
  "tenantScope": "SYNTH-TENANT-A",
  "reasonCode": "UNAUTHORIZED_SCOPE",
  "fieldCategory": "ACADEMIC_RECORD",
  "classification": "CONFIDENTIAL",
  "rawScoreLogged": false,
  "rawContactLogged": false
}
```

Boolean flags do not prove no leakage occurred; integration tests must inspect actual log outputs and error paths. Refs can still be linkable and require access/TTL policies.

### 19.3. PII in metric labels

Do not use email/phone/learnerRef/path/signed URL as Prometheus/Micrometer labels. High cardinality and linkability duplicate PII into the monitoring stack; use allowlisted low-cardinality categories/risk tiers and protected drill-downs.

### 19.4. Distributed tracing

Trace baggage propagates across services/APM and thus reaches more recipients than single-service logs. Do not propagate raw JWTs/contact fields; use an opaque `requestRef` with TTL/trust boundaries and test actual instrumentations.

### 19.5. Debug exceptions

`logger.error("Failed processing learner {}", learnerEmail, e)` can leak emails and raw SQL exception stacks. Use reason codes, safe `assetRef`, and restricted forensic evidence if approved. DEBUG/TRACE requires time-bound enablement and rollback.

### 19.6. SQL bind logging

ORM/driver TRACE levels may log raw parameters even when `show_sql=false`; verify effective config by runtime/version, not only source YAML. Test synthetic canaries on normal and error paths, checking sinks, indexes, archives, and APM.

### 19.7. Retention and immutable security records

Security audit logs have legitimate preservation purposes distinct from app diagnostics. Classification must distinguish unnecessary raw PII from minimal security evidence; restrict access, retention, holds, and forensic integrity without blindly deleting logs during incidents.

### 19.8. Incident detection

If a scanner detects AUTH_SECRET in traces or public error logs, triage/contain/rotate/review copies per the incident playbook. `pii_log_findings=0` does not prove safety if scan coverage is low or vendors are unobservable.

## 20. Backups, caches, test data, and AI: off-path propagation

### 20.1. Backups

Backups contain source data at snapshot time; they serve disaster recovery and legal/contract obligations. Classification/ACL/encryption/retention must cover backups, restoration environments, and object versions. Do not blindly delete backup chains just to satisfy a label.

### 20.2. Restore controls

Restoring old backups can bring back deleted data or old policies. Restore into an isolated environment, reconcile current deletions/holds/classification/authorization before serving, and verify expected absence/retention exceptions.

### 20.3. Cache

Redis keys, browser caches, CDN previews, search indexes, and materialized views can retain raw or derived PII. Reclassifying a source requires invalidation/sync and TTL review; UI masking does not replace cache data security.

### 20.4. Test and CI

Do not assume all `test_data` is synthetic. Production-derived clones with a few masked fields still carry linkability and backup/log copies; they require provenance, classification, approved use, short TTL, and segregated access. Use fully synthetic data for routine tests where feasible.

### 20.5. AI/RAG

Prompts, tool outputs, retrieved chunks, vector embeddings, model outputs, feature stores, and evaluation data may contain or allow inference of sensitive content. Classify by source lineage, derived inference, provider terms, and purpose; do not downgrade a label merely because an embedding is a float array.

### 20.6. Model training impacts

Deleting a raw prompt does not prove model weights have "forgotten" an input used in training; unlearning/retraining depends on capability. Policy must set data-use/retention constraints at training sources/provider contracts and report honest evidence.

### 20.7. Third-party backups

SaaS vendors may retain active stores, logs, backups, and subprocessor copies. Internal classification metadata is not automatically understood or enforced by a vendor; require field contracts, DPA/roles, config, and product/version-specific assurance.

### 20.8. Anti-amplification

Monitor data copy growth by source/class/recipient/age, with stop-ingest guardrails, exporter TTLs, log redaction, topic retention, and test artifact cleanup. Do not measure only in GB; a small public secret file carries higher risk than a large justified restricted DR snapshot.

## 21. Retention, deletion, legal hold, and lifecycle by classification

### 21.1. Retention is not a per-label duration table

Classification indicates risk/sensitivity, whereas retention depends on purpose, legal/contractual obligations, record state, jurisdiction, data subject rights, and operational needs. **There is no formula "RESTRICTED = keep 7 years"** applicable to every dataset.

### 21.2. Retention decision inputs

```text
retentionPolicy = evaluate(
    dataCategory, classificationLabel,
    approvedPurpose, processingRole,
    eventOrPurposeTrigger, contractualAndLegalBasis,
    subjectRights, activeHolds,
    copyType, vendorCapabilities,
    policyVersion
)
-> allowedUses
-> expiryOrReviewDue
-> dispositionType
-> exceptionAndVerificationRequirements
```

If triggers or hold authority are missing, report `REVIEW_REQUIRED`, restrict access, and follow up; do not arbitrarily choose deletion dates or retain indefinitely.

### 21.3. Illustrative retention matrix

| Data category/copy | Purpose | Trigger | Handling |
| --- | --- | --- | --- |
| Contact email | Account notices | Purpose/account lifecycle per policy | Stop notices, scoped disposition |
| Grade record | Assessment/appeal | Approved academic/contractual condition | Protected retention and accuracy |
| Reset token | Authentication recovery | Token expiry/revocation | Short life, protected deletion, no logs |
| Access log | Security/operations | Log event/incident hold | Minimal fields and protected TTL |
| Research CSV | Approved analysis | Analysis/contract end | Recipient/versions cleanup |
| DB backup | Disaster recovery | Backup lifecycle/hold | DR chain + restore restrictions |
| CI artifact | Authorized test | Test run/approved TTL | Short expiry and cleanup |
| AI prompt/output | Approved processing | Service/contract purpose | Provider-specific retention review |

Do not put fixed day counts without approval/regulatory context; each row needs an actual policy version/reference.

### 21.4. Multiple purposes

A support note may be needed for case handling and as a minimal security evidence subset after an incident. Ending the support purpose does not authorize using the whole copy for marketing; if evidence preservation is needed, separate access, purpose, expiry, and scope.

### 21.5. Legal/preservation holds

Holds have authority, start, scope, subjects/categories, permitted use, review cadence, and release conditions. Holds do not make a label PUBLIC or permit using data for every purpose. A hold for one appeal should not blanket-retain all emails/analytics of every learner.

### 21.6. Deletion stages

`DISPOSITION_REQUESTED`, `EXECUTION_ACKNOWLEDGED`, `VERIFIED_NON_RETRIEVABLE_IN_SCOPE`, and `BACKUP_EXPIRY_ASSURED` are not synonymous. Vendor API 202 may only mean accepted; read-after-delete 404 must use the right account/role/resource and does not prove physical purge across all backups.

### 21.7. Data subject requests

Rights requests require identity/authority validation, category/owner/recipient mapping, applicable exceptions, deadlines under specific law/contracts, and per-target evidence. Do not delete other individuals in a group record or valid retention solely based on a label.

### 21.8. Classification after deletion

A record may be deleted from the live DB while tokens/history remain in an audit ledger, backup, or old export. Classification/retention governs remaining copies; do not delete catalog history before obligations end, nor retain unnecessary raw values in audits.

## 22. External sharing, DPA, and vendor obligations

### 22.1. Before transfer

Check recipient identity, processing role, purpose, approved fields, legal/contract conditions, data localization/transfer constraints, encryption, retention/deletion, subprocessor chain, incident assistance, and evidence. An internal label is an input and does not bind a vendor without contracts/configs.

### 22.2. A DPA does not replace an allowlist

A vendor may have a DPA while an SDK auto-collects device IDs, IP, email, or full event properties. Test actual outbound schemas/network requests, disable unnecessary fields, use least-privilege keys, avoid payload logging, and track connector configs.

### 22.3. Data sharing contract

```yaml
approved_data_sharing:
  sharing_ref: RESEARCH-SHARE-SYNTH-017
  source_data_product_ref: COMPLETION-REPORT-v3
  recipient_ref: RESEARCH-PARTNER-A
  recipient_role_review_ref: PARTNER-ROLE-ASSESSMENT-v2
  purpose_ref: EDUCATION_COMPLETION_TRENDS
  approved_fields_ref: AGGREGATE-COMPLETION-v3
  output_classification: CONFIDENTIAL
  confidentiality_obligation_ref: PARTNER-DPA-CONTRACT-v2
  retention_policy_ref: RESEARCH-DATA-RETENTION-v3
  data_transfer_security_ref: SECURE-SHARE-v2
  approval_ref: PRIVACY-DATA-OWNER-DECISION-017
  release_state: APPROVED_FOR_SPECIFIC_AUDIENCE
```

Refs are illustrative. A `CONFIDENTIAL` label does not prohibit all external sharing, but requires corresponding controls and approvals; if policy forbids this recipient type, the decision must still DENY. **Do not downgrade a label just to pass a gate.** A manifest is not an approval if contracts, output privacy reviews, or access permissions are unverified.

### 22.4. De-identification for sharing

Anonymization must evaluate quasi-identifiers, auxiliary data, small-cell risk, and repeated releases by audience. A CSV dropping email while keeping age/location/rare courses may still be linkable; do not auto-downgrade to PUBLIC. Contracts restricting onward use are helpful but do not make row-level PII anonymous.

### 22.5. Vendor copies

External copies can exist in active datasets, logs, support tickets, backups, exports, AI histories, and subprocessors. Each dataflow needs owner/retention/return/deletion capabilities; vendor attestations have scope and limits and are not physical proof per record.

### 22.6. Contract drift

Subprocessor lists, data regions, SDK fields, AI training/retention terms, or product settings changes must trigger review. A partner previously approved for notifications is not automatically approved to receive research training data later.

### 22.7. Exit plan

When offboarding: stop new transfers, migrate approved fields/copies, revoke credentials, dispose of historical datasets, evaluate holds/backups, verify attainable scopes, and track unknowns. Revoking an API key does not delete vendor data.

### 22.8. Report confidence

`OBSERVED`, `CONTRACT_ASSURED`, `ATTESTED`, `INFERRED`, and `UNKNOWN` are distinct evidence types. Do not report 0 third-party retained copies if the provider lacks API/visibility; record owner and next review.

## 23. Reclassification, downgrade, and declassification workflow

### 23.1. Triggers

New fields, new datasets, source owner changes, release candidates, public announcements, data de-identification, law/contract updates, incidents, vendor SDK changes, or AI features can all require reclassification.

### 23.2. Downgrades carry high risk

Changing a label from RESTRICTED → INTERNAL can open download permissions, weaken log/retention controls, and affect historical copies. Policy must require risk-appropriate reviewers and evidence, preventing actors from editing tags to bypass DLP.

### 23.3. Separating output from source

An aggregate report may be approved for public release after passing small-cell/membership/privacy and license reviews, while raw databases, staging, snapshots, and notebooks keep their labels/controls. **Declassification may apply to a specific artifact**, not all upstream sources in the same lineage.

### 23.4. Change record

```json
{
  "decisionRef": "CLASS-CHANGE-SYNTH-017",
  "assetRef": "COMPLETION-AGGREGATE-v3",
  "fromLabel": "CONFIDENTIAL",
  "toLabel": "PUBLIC",
  "scope": "APPROVED_RELEASE_FILE_ONLY",
  "reasonCode": "PRIVACY_AND_PUBLICATION_REVIEWED",
  "evidenceRefs": [
    "QI-DISCLOSURE-TEST-017",
    "RIGHTS-AND-LICENSE-APPROVAL-017"
  ],
  "decisionState": "APPROVED",
  "effectiveAt": "2026-11-30T08:00:00Z",
  "rawSourceLabelsUnchanged": true
}
```

This sample illustrates the workflow. Two `evidenceRefs` do not prove a legal/privacy pass without an actual review.

### 23.5. Technical propagation

Update catalog, file tags, DB views, APIs, caches, search indexes, DLP policies, and recipient permissions to the **exact new scope**. If an old cache holds raw data, do not propagate public permissions to that cache. Invalidate stale labels/tokens/authorizations.

### 23.6. Rollback

If a downgrade assessment was wrong or a leak is detected, stop new sharing, roll back labels/permissions, inspect recipients/downloads/versions, and execute incident response. Do not promise all public copies are recalled merely by deleting a link.

### 23.7. High-label escalation

When a detector flags a secret in logs, trigger restriction/containment immediately per playbook and then review, rather than waiting for manual approval while exposure continues. However, auto-detection false positives require triage and avoiding destructive deletions.

### 23.8. Audit

Record who requested/reviewed, when, before/after, purpose, `policyVersion`, affected assets/copies, approval/evidence, rollback, and follow-up. Do not write full secret/PII snippets into change tickets as explanations.

## 24. Exceptions and conflict resolution

### 24.1. Exceptions do not silently alter policy

An exception for a temporary migration export must specify scope, purpose, authority, risk assessment, compensating controls, start/end or review date, remediation owner, and evidence. Do not change a system-wide label from RESTRICTED to INTERNAL just to let one job run.

### 24.2. Valid exception cases

High-availability replicas, forensic evidence preservation, time-bound dual-write migrations, or authorized regulated reporting may require handling that differs from baseline. That does not waive minimization/access/retention, but requires equivalent safeguards and expiry.

### 24.3. Decision precedence

```text
Applicable law / legal hold / contractual obligation
    + Approved business purpose and data rights
    + Classification/category-based baseline
    + System/recipient/environment controls
    + Specific, time-bound approved exception
    → Effective allowed action or deny/review
```

Do not apply precedence as a universal algorithm because obligations may conflict; legal/privacy/risk owners must evaluate context. An exception cannot override higher-order law/policy if authority does not permit it.

### 24.4. Example YAML exception

```yaml
classification_handling_exception:
  exception_ref: EXC-SYNTH-017
  asset_scope_ref: MIGRATION-REPORT-COPY-v2
  baseline_label: CONFIDENTIAL
  purpose_ref: APPROVED-MIGRATION-CHECK
  requested_control_deviation: TEMPORARY_ADDITIONAL_INTERNAL_RECIPIENT
  risk_review_ref: MIGRATION-RISK-017
  compensating_controls:
    - RESTRICTED_ACCESS
    - MINIMIZED_FIELDS
    - ENCRYPTED_TRANSFER
    - EXPLICIT_EXPIRY
  approver_ref: DELEGATED-DATA-SECURITY-OWNER
  expiry_ref: APPROVED-MIGRATION-END
  state: PENDING_APPROVAL
```

YAML alone does not grant execution permission; the backend must validate approver authority/scope/expiry and higher-order policy constraints.

### 24.5. Conflict between owner and scanner

The owner thinks a file is PUBLIC while DLP detects a credit-card-like string. Do not conclude it is a real payment record; create a risk-based review/temporary restriction, inspect controlled evidence; address both false positives and false negatives and update detector/version if needed.

### 24.6. Conflict between two policies

Retention requires keeping an evidence copy while minimization wants unnecessary raw notes deleted. Segregate protected evidence, stop active business use, restrict access, and set a review. Do not lower the label or retain the entire source indefinitely just because separation is hard.

### 24.7. Exception expiry and drift

"Temporary" provisions lacking an owner or end condition easily become permanent bypasses. Monitor overdue exceptions, auto-disable risky access where safe, alert owners, and review open copies; check availability/rollback before automating.

### 24.8. Post-approval obligations

An expired exception must reconcile vendor copies, DLP policies, active sharing links, backup/hold state, and evidence. Do not delete the exception record from the registry just because the ticket closed.

## 25. End-to-end governance workflow

### 25.1. Sample architecture

```mermaid
flowchart TD
    SRC["Schema / upload / vendor data source"]
    DISC["Inventory and category discovery"]
    OWN["Data owner & purpose assignment"]
    RISK["Impact, context, recipient and obligation review"]
    DEC{"Approve classification?"}
    REG[("Versioned classification registry")]
    ENF["Technical policies: IAM, field, DLP, retention"]
    TEST["CI/integration/privacy tests"]
    MON["Drift monitoring, access audits, data-copy inventory"]
    CHG["Change/incident/exception trigger"]
    REV["Reclassification review"]
    HOLD["Restricted review queue"]
    SRC --> DISC --> OWN --> RISK --> DEC
    DEC -->|"Approved"| REG --> ENF --> TEST --> MON
    DEC -->|"Unknown / incomplete"| HOLD
    MON --> CHG --> REV --> RISK
```

A diagram is a target architecture and does not claim every legacy/vendor system automatically supports propagation. Each boundary needs its own data contracts and evidence.

### 25.2. Intake

A request to create a data product records source, fields, purpose, owner, proposed classification, recipients, environment, retention, legal constraints, and technical dependencies. If incomplete, status is `DRAFT/REVIEW_REQUIRED`, not automatically public.

### 25.3. Classification review

The data steward checks metadata, security evaluates threats/control baseline, privacy/legal reviews when triggered, and the data owner decides under delegated authority. An approval record must be versioned, not just an email saying "looks good."

### 25.4. Technical binding

Service owners map catalog decisions to DB grants, API DTOs, ABAC/RBAC, object tags/IAM, DLP, log redaction, backup policies, export workflows, and CI tests. Require an owner, test, and evidence for each control; if a backend lacks field-level tags, apply tested application-level controls.

### 25.5. Release gate

When code/schema/recipients change, check labels/field contracts, new sensitive fields, authorization, retention/copy plan, exceptions, and test results; allow only approved scoped releases. "Label exists" does not replace runtime tests.

### 25.6. Continuous detection

Reconcile declared assets against actual DB schemas, object versions, Kafka events, logs, AI stores, and vendor inventory. Monitor unknowns, unowned assets, mismatches, and copy growth. Scanner failure does not make zero findings a PASS.

### 25.7. Corrective action

If a label is wrong or controls drift, triage affected scopes, contain high-risk exposure, fix source/transforms/contracts, handle copies/retention, verify, and record evidence. Involve audit/incident owners when needed.

### 25.8. Retirement

When a data product is retired, stop new ingestion, review holds/retention, delete/return copies per policy, verify source/replica/vendor limitations, revoke access, and keep minimal historical audit. Classification policy follows the data until end of lifecycle.

## 26. Policy-as-code, change gates, and trust states

### 26.1. Policy in documents vs in code

Governance policy describes obligations and authority; policy-as-code turns part of it into executable checks: whether a resource has a label/owner, whether an export has approved fields and recipients, whether code logs secrets, or whether an S3 object has abnormal public access. **Not every legal/threat-model judgment can be fully automated.**

### 26.2. Example policy contract

```yaml
classification_enforcement_contract:
  policy_ref: DATA-CLASSIFICATION-v3
  approved_levels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
  unknown_label_default: REVIEW_REQUIRED
  required_asset_metadata:
    - assetRef
    - dataOwnerRef
    - classificationLabel
    - dataCategories
    - purposeRefs
    - retentionPolicyRef
    - policyVersionRef
  outbound_transfer:
    unknown_recipient: DENY
    unknown_purpose: DENY
    unknown_fields: DENY_OR_REVIEW
    require_verified_identity: true
    require_field_projection: true
  log_controls:
    raw_auth_secrets: DENY
    raw_contact_values: DENY_IN_SHARED_SINK
  label_downgrade:
    require_owner_review: true
    require_evidence: true
    require_scope_and_version: true
  exception_controls:
    require_authority: true
    require_expiry_or_review: true
```

This is not native policy-engine syntax. It is a data contract to implement using OPA/Rego, Cedar, Spring Security, SQL/database policies, DLP/cloud IAM, or a suitable engine, accompanied by integration tests.

### 26.3. Rule precedence

A rule stating "CONFIDENTIAL allowed to internal" does not allow cross-tenant access or marketing use when purpose is restricted. Policy evaluation must conjoin authorization, purpose, tenant, recipient, and obligations, with explicit deny/conflict semantics and authoritative attributes.

### 26.4. Server-side trusted metadata

A client may send `"classification":"PUBLIC"` in a JSON request, but the system must obtain labels from the registry/verified content analysis and never trust the client to bypass controls. If the registry is unavailable, apply safe fail behavior per use case/risk, not default PUBLIC.

### 26.5. Example policy evaluation JSON

```json
{
  "principalRef": "SUPPORT-AGENT-SYNTH-017",
  "action": "EXPORT",
  "resourceRef": "LEARNING-GRADEBOOK-v4",
  "trustedContextRefs": {
    "tenantScopeRef": "SYNTH-TENANT-A",
    "classificationDecisionRef": "CLASS-DECISION-v3",
    "approvedPurposeRef": "SUPPORT-CASE-RESOLUTION",
    "recipientRef": "EXTERNAL-UNKNOWN"
  },
  "expectedDecision": "DENY",
  "reasonCode": "RECIPIENT_NOT_APPROVED"
}
```

This is a **test input and expected outcome**, not a real trust boundary; in production, fields under `trustedContextRefs` must be generated/verified by the backend, never accepted arbitrarily from the client.

### 26.6. Policy version and rollout

Staging/prod may run different policy versions; record effective release, migration, fallback, observed enforcement version, and audit. Do not force an old service to keep publishing unclassified fields because "the policy upgrade hasn't deployed yet"—have a compatibility/rollout plan.

### 26.7. Policy gate tests

Test missing labels, unknown categories, wrong tenant, unapproved recipient, unapproved label downgrade, expired exceptions, raw secrets in logs, schema changes with extra PII, and allowed legitimate access. Positive tests reduce users bypassing via shadow exports.

### 26.8. On failure

Policy engine timeouts or stale registries must not auto-ALLOW high-risk external exports. Record error class, protective decision, owner/escalation; critical business processing may require an approved continuity mode with explicit scope, not a silent bypass.

## 27. Java/Spring Boot: classification-aware decisions

### 27.1. Domain types

```java
package com.example.learning.governance;

public enum DataLabel {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN
}
```

`UNKNOWN` is a governance state requiring review, not a lowest "safe" tier. An enum cannot describe every category, purpose, or obligation, and `ordinal()` should not be used to grant permissions automatically.

### 27.2. Minimal decision context

```java
package com.example.learning.governance;

public record GovernedRequest(
        String principalRef,
        String action,
        String resourceRef,
        String verifiedTenantRef,
        String approvedPurposeRef,
        String recipientRef,
        String policyVersionRef
) {}
```

These refs must be populated by the backend from authenticated identity, authoritative registries/relationships, and verified workflows. The record itself does not validate or authorize.

### 27.3. Policy service interface

```java
package com.example.learning.governance;

public interface ClassificationPolicyDecisionService {
    ClassificationDecision evaluate(
            GovernedRequest request,
            TrustedClassificationMetadata metadata);
}
```

`ClassificationDecision` and `TrustedClassificationMetadata` are **domain types you must implement**, not default Spring Boot APIs. Decisions should include allow/deny/review, `reasonCode`, and obligations such as field projection, masking, logging, and retention/evidence.

### 27.4. Skeleton that does not self-grant permissions

```java
package com.example.learning.governance;

public final class GovernedExportService {
    private final ClassificationPolicyDecisionService policy;
    private final TrustedAssetRegistry assets;
    private final ApprovedProjectionExecutor projections;

    public GovernedExportService(
            ClassificationPolicyDecisionService policy,
            TrustedAssetRegistry assets,
            ApprovedProjectionExecutor projections) {
        this.policy = policy;
        this.assets = assets;
        this.projections = projections;
    }

    public ExportReceipt export(VerifiedExportRequest request) {
        var metadata = assets.requireCurrentApprovedMetadata(
                request.resourceRef());
        var decision = policy.evaluate(
                request.toGovernedRequest(), metadata);

        if (!decision.isAllowed()) {
            return ExportReceipt.denied(decision.safeReasonCode());
        }
        // Only an executor that has verified the allowlist, tenant/recipient,
        // and retention may export data; never serialize the raw ORM entity.
        return projections.execute(request, decision);
    }
}
```

Types `TrustedAssetRegistry`, `ApprovedProjectionExecutor`, `VerifiedExportRequest`, `ExportReceipt`, and method names are architectural examples, **not built-in classes or complete compilable code**. Production requires concurrency/attribute integrity, authn/authz, side effects, error handling, auditing, TTL, secrets, policy caching, and tests.

### 27.5. Decision obligations

An ALLOW decision may mandate omitting `email`, masking `learner_ref`, excluding notes, attaching a retention manifest, encrypting the destination, and adding approved audit records. Never return a raw DTO and let the frontend mask it.

### 27.6. Error handling

`decision.safeReasonCode()` is a constant/allowlisted string, not raw PII, SQL errors, emails, or signed URLs. Error logs record only safe refs/outcomes, never printing full sensitive source entities on deny.

### 27.7. Avoid TOCTOU

Classifications/permissions may change between evaluation and export. Use version-bound request/registry checks, atomicity where appropriate, idempotency/short-lived authorizations, and revalidation before external send. Do not treat initial page-load authorization as sufficient for a bulk export 30 minutes later.

### 27.8. Spring Security integration

Method/security filters help check actor/action, but must connect to data-level/tenant/purpose context; annotations like `@PreAuthorize` with roles alone are insufficient. Direct database paths or background jobs must enforce controls even without passing through an HTTP controller.

## 28. Automated detection and CI release gates

### 28.1. Schema diff

A pull request adding `guardian_phone` to a learner event schema may be backward-compatible yet still requires classification review, purpose necessity, and recipient impact assessment. CI compares new fields against the registry/approved contracts and fails/flags unknown fields for review.

### 28.2. Synthetic canary test

Inject fake `learner17@example.test`, `SYNTH-AUTH-TOKEN-017`, and a rare course value into test fixtures; verify output projections, error/log/trace/DLQ/CI artifacts do not leak forbidden values. Do not use real PII as canaries.

### 28.3. Property-based tests

Generate synthetic cases with missing labels, NULLs, nested JSON, Unicode, rare cohorts, permission drift, and field transformations. Assert deny/review for unapproved exports, no raw credentials in shared sinks, and that legitimate approved outputs still work.

### 28.4. Integration tests

When a source label is reclassified, verify API masking/authorization, cache invalidation, Kafka schema metadata, downstream export permissions, DLP tags, and alert outcomes. A mapper unit test alone does not prove vendor copies or DB logs are handled.

### 28.5. DB migration gate

SQL schema migrations adding a table/column with PII without owner/category/retention → `REVIEW_REQUIRED`. Do not scan only the migration filename. Controlled rollouts need provisional labels/protective policies and due dates.

### 28.6. IaC/object policy

Cloud object buckets or CI artifact storage lacking required tags/ACLs/lifecycles when storing confidential data must fail security checks per policy. However, object tags can drift after runtime upload, requiring continuous inventory/scans.

### 28.7. Evidence format

```yaml
classification_ci_result:
  change_ref: CHANGE-SYNTH-017
  policy_ref: DATA-CLASSIFICATION-v3
  schema_contract_ref: LEARNER-EVENT-v5
  checks:
    field_category_coverage: PASS
    unexpected_sensitive_field: FAIL
    approved_recipient_binding: PASS
    log_canary_exposure: PASS_IN_TESTED_SCOPE
    retention_policy_binding: REVIEW_REQUIRED
  result: BLOCK_RELEASE
  evidence_storage_ref: RESTRICTED-CI-EVIDENCE
```

This output is illustrative; CI must not upload raw canary sources or real PII into public artifacts as evidence. `PASS_IN_TESTED_SCOPE` does not equal full production privacy verification.

### 28.8. Human gate

If a policy change is high-impact or a downgrade, reviewers inspect exact purpose, recipient, source, derived copies, and risk. Automation catches drift, but does not replace legal/external-release/exception approval authority.

## 29. Metrics, dashboards, and audit posture

### 29.1. Coverage before flattering ratios

`classification_coverage_ratio` requires a denominator of **known data assets in scanned scope**. Unknown/shadow IT assets make ratios look optimistic; report inventory confidence and scanner gaps separately.

### 29.2. Recommended metrics

| Metric | Meaning | Does not prove |
| --- | --- | --- |
| `classified_assets_ratio` | Known assets with label/review | Controls are enforced |
| `owner_assignment_coverage` | Assets with a responsible owner | Owner actually reviews properly |
| `field_category_coverage` | Classified fields / known actual fields | Unstructured contents are safe |
| `unclassified_sensitive_findings_total` | Scanner-detected candidates | All real findings / full coverage |
| `policy_drift_findings_total` | Catalog vs runtime mismatches | All vendor copies checked |
| `unapproved_export_blocks_total` | Blocked attempts | Zero blocked = no risk |
| `label_downgrade_requests_total` | Requests/reviews | Downgrades are safe |
| `exceptions_overdue_count` | Overdue exceptions | No undocumented exceptions |
| `data_copy_missing_retention_count` | Known copies lacking retention | No unknown copies |
| `pii_in_log_findings_total` | Log leakage signals | Non-zero is always a confirmed breach |
| `verified_dispositions_in_scope_total` | Scope-specific outcomes | System-wide physical purge |
| `stale_registry_sync_count` | Label propagation lag | Exactly which copies are affected |

### 29.3. Role-based dashboards

Data owner: assets, classifications, purpose/retention gaps, sharing approvals. System owner: technical control drift, schema changes, logs, backups, exception deadlines. Security/privacy: high-risk issues, unapproved transfers, audits, unseen surfaces. Executive summary: trends/risks/owners, no raw data.

### 29.4. Low-cardinality metrics

Labels like `classification,control_type,system_family,risk_tier,environment` have bounded cardinality; do not put raw `learnerRef`, email, signed URL, object path, vendor token, or every `assetRef` into Prometheus labels. Exact details belong in the protected catalog.

### 29.5. Readback verification

A registry with 100% labels while the app still serializes raw email is a **policy efficacy FAIL**. Reconcile actual runtime APIs, schemas, access logs, object ACLs, CI, and DLP tests against the registry rather than counting metadata alone.

### 29.6. Exception metrics

Count active, expired, approaching-expiry, renewed, and closed-with-pending-copies exceptions, along with owners and risk. An excessively high exception rate may indicate unrealistic standards or a bypass culture requiring process review.

### 29.7. Evidence retention

Audit logs/decisions contain sensitive IDs and system topology. Protect their integrity, access, and retention; do not write full learner profiles into audits. When evidence supports only "vendor attestation," report it accurately instead of turning it into "customer verified physical deletion."

### 29.8. Interpreting unknowns

Scanners losing permissions or vendors lacking per-object inventory must report `UNKNOWN/STALE`. "0 violations" across 70% coverage does not mean the same as "0 violations" across fully verified scope; never default unseen to compliant.

## 30. Audit, risk review, and incident response

### 30.1. Audit questions

Is the policy approved and versioned? Do assets and fields have owners, purposes, and correct categories? Are new schema/recipient changes reviewed? Are controls operational? Is unapproved sharing blocked? Do retention/holds have evidence? Are exceptions valid? What are scan coverage/unknowns? Are data subject requests/copies tracked?

### 30.2. Evidence per asset

Includes classification decision/`policyVersion`, data dictionary, source/version, reviewer, actual control binding, CI test results, runtime configuration, access/export events, retention status, and last verification. Do not require raw source dumps on audit dashboards.

### 30.3. Sampling

Audits may sample assets/fields by risk, but must state sampling method, coverage, and limitations. Synthetic tests are useful for detectors/policies, while actual production metadata/config is needed for enforcement. Do not assert the whole system is safe from a few samples.

### 30.4. Misclassification incident

If a token credential is found in a bucket labeled PUBLIC: contain public access, assess token compromise and rotate as required, scope copies/logs/recipients, preserve minimal evidence, fix root cause and classification, and verify remediation.

### 30.5. Unexpected sensitive field

A webhook adds `guardian_phone` outside the approved contract: stop/quarantine the data flow, determine what was delivered and stored, review legal/contract/incident obligations, remove the field at the source, and execute downstream disposition if appropriate. Do not merely relabel the topic.

### 30.6. Access/retention misconfiguration

If a backup is accessible to broad analyst roles or an expired confidential CSV persists outside policy, restrict access and review retention/holds/deletion. Do not blindly delete backups protecting DR or evidence under legal hold.

### 30.7. Reporting

Present confirmed vs suspected findings, affected categories/recipients, time window, actual dataflow, scope gaps, remediation/evidence, and owners. Do not announce "deleted everywhere" if unknown third-party backups remain.

### 30.8. Continuous improvement

After an incident, update policy standards, schema gates, detector training/thresholds, role access reviews, event contracts, retention controls, owner education, and on-call playbooks; verify non-recurrence with synthetic regression tests.

## 31. Case study A: grade data exported to a partner due to wrong default label

### 31.1. Context

A learning platform has an API reporting completion rates by course group. The analytics team needs to share statistics with an approved research partner. The source `gradebook` has `learner_ref`, `email`, `score`, `course_id`, `submitted_at`, and `course_group`. A developer creates a materialized view and labels it `INTERNAL` because "only internal teams use it," but later a job exports the entire view to the research vendor.

### 31.2. Missing governance

- The data owner has not approved the specific purpose and allowed fields.
- Source categories `ACADEMIC_RECORD/PII_ACCOUNT` were not propagated.
- The materialized view had no record-level/research disclosure review.
- No field projection existed, so the view retained email, `learner_ref`, and exact timestamps.
- The bucket was tagged INTERNAL, yet the vendor received a signed download link.
- CI only checked schema compatibility, not classification or recipient.

### 31.3. Threat and impact

Raw grades and emails were moved outside their approved context; even if emails were removed, the combination of course/timestamp/score could be linkable for rare courses. Offline downloads by downstream recipients cannot be undone merely by changing the bucket tag. Assess actual recipient access/logs, contract, data subject scope, and required notifications per incident policy.

### 31.4. Expected policy decision

```yaml
research_export_evaluation:
  request_ref: EXPORT-SYNTH-017
  source_ref: LEARNING-GRADEBOOK-v4
  data_categories: [ACADEMIC_RECORD, PII_ACCOUNT]
  source_label: CONFIDENTIAL
  purpose_ref: COURSE_COMPLETION_RESEARCH
  recipient_ref: RESEARCH-PARTNER-A
  requested_fields:
    - learner_ref
    - email
    - score
    - submitted_at
  approved_projection_ref: AGGREGATE-COMPLETION-v3
  outcome: DENY_RAW_EXPORT
  remediation: REQUIRE_APPROVED_AGGREGATION_AND_DISCLOSURE_REVIEW
```

These fields and outcomes are synthetic for learning; they do not describe real organizational data or behavior.

### 31.5. Remediation

1. Halt new exports and restrict active links.
2. Trace historical exports, recipient stores, backups, reports, and download visibility.
3. Owner/steward review source fields/categories/context; classify the view accurately by actual content.
4. Create a purpose-specific aggregate projection (e.g., counts by quarter/course group).
5. Check small-cell risk, repeated releases, utility, and audience.
6. Protect the raw source and working copies; apply recipient/sharing/retention rules.
7. Test that unauthorized fields and client-provided labels cannot bypass the export gate.
8. Record incident/evidence and residual unknown vendor copies.

### 31.6. Positive test

A report containing only approved aggregate counts, having passed disclosure review and authorized by role/contract, must be released for the proper purpose without blocking all research. The output retains course trend utility.

### 31.7. Negative test

Adding `guardian_phone`, exact `learnerRef`, or original scores to the view/schema will fail the CI/release gate. Partner A cannot query the raw view or tenant B. Changing the request label from CONFIDENTIAL to PUBLIC does not grant access.

### 31.8. Conclusion

**Source labels and object tags do not replace data-sharing approval and field minimization.** Accurate classification must be paired with data contracts, authorization, scope-specific release artifacts, copy lineage, and post-verification.

## 32. Case study B: Kafka events, logs, and backups lagging behind reclassification

### 32.1. Context

A learner support service previously sent `support_code` to Kafka. A product update adds free-text `support_note` and `guardian_phone`; the event keeps the name `SupportCaseUpdated` and continues to be consumed by a legacy analytics consumer. An APM interceptor logs the entire event when Kafka retries fail. The classification catalog is updated only on the PostgreSQL table, without updating the topic, DLQ, log index, or backups.

### 32.2. Two types of drift

**Schema drift:** the event contains new fields unknown to the approved contract/catalog. **Control drift:** topic ACLs, retention, log redaction, and vendor sinks were not elevated to match the new risk. Changing only a field-level label in the DB does not fix previously transmitted data.

### 32.3. Dataflow

```mermaid
flowchart TD
    DB[("Support database")]
    EV["Kafka SupportCaseUpdated"]
    DLQ[("Retry and DLQ")]
    WH[("Analytics warehouse")]
    APM[("APM/log store")]
    SNAP[("Backups/old event segments")]
    CATALOG["Governance registry and schema policy"]
    DB --> EV --> WH
    EV --> DLQ
    EV --> APM
    EV --> SNAP
    CATALOG -. "Must govern fields and copies" .-> DB
    CATALOG -. "Must govern payload" .-> EV
    CATALOG -. "Must govern copies" .-> DLQ
    CATALOG -. "Must govern sinks" .-> APM
```

### 32.4. Monitoring signals

The new event schema version adds `SUPPORT_FREE_TEXT/PII_CONTACT` categories; Kafka DLQ size spikes; DLP detects a synthetic phone canary in APM; the catalog/manifest still says INTERNAL. Alerts must distinguish actual confirmed values from detector candidates, yet missing labels/contracts are findings even before a leak is confirmed.

### 32.5. Remediation

1. Stop raw payload forwarding/logging and unauthorized subscriber access.
2. Use an explicit event DTO containing only required status/code, or a protected private topic.
3. Reclassify source, event, and affected copies via authoritative metadata, not client flags.
4. Apply topic ACL/retention, DLQ quarantine, and safe error handling.
5. Review historical topic segments, mirrors, warehouse, APM, and backups per policy.
6. Evaluate impact, contract notices, and necessary disposition.
7. Add schema-diff gates, synthetic canaries, and reclassification propagation tests.

### 32.6. Test evidence

```text
Source fields category registry: UPDATED
Event field allowlist: VERIFIED_IN_TEST
New raw support note in shared topic: BLOCKED
APM payload logging: DISABLED_AND_TESTED
Old broker segments: RETENTION_REVIEWED
Vendor archive copies: ASSURANCE_PENDING
Overall: PARTIAL UNTIL HISTORICAL COPIES RESOLVED
```

### 32.7. Availability/DR caution

Do not delete production Kafka topics, replication slots, or WAL chains solely to purge historical copies without reviewing recovery and consumer functionality. Manage scope, retention/holds, and restore/replay safeguards so deleted/restricted data is not rehydrated against policy.

### 32.8. Conclusion

**Classification must propagate along dataflows and schema changes**, not live only on one DB table. Controls in brokers, logs, warehouses, and backups require separate verification; unknown states must be reported honestly.

## 33. Case study C: using a production clone for testing and AI analytics

### 33.1. Context

A development team wants more realistic integration tests and AI-assisted support. They dump a production dataset containing learners, grades, support notes, and device telemetry to staging. They then replace names/emails with a masking script, attach the `TEST_DATA` label, and load support notes into a vector index for error lookup. CI jobs store failed snapshots and exception messages at an external log provider.

### 33.2. Why the TEST_DATA label misleads

`TEST_DATA` is a category/provenance/usage context, not a privacy level. If a clone retains exact timestamps, rare courses, notes, stable pseudonymous IDs, or linkable embeddings, the data still poses identification risks. Masking a few columns is insufficient to declassify.

### 33.3. Risks

- Developer/staging environments have broader permissions than production.
- Pre-masking raw dumps remain in object versions/CI artifacts.
- Duplicate sensitive features persist in vector indexes and model evaluations.
- Test exception logs print raw SQL binds and learner tokens.
- External AI tools have different data-use/retention terms than approved services.
- Missing TTL lets clones persist long after the reproduction need ends.

### 33.4. Reclassification and use decision

Establish a policy requiring source provenance, category/label inheritance, field minimization, privacy/utility verification, access segregation, expiry, and approved AI vendor boundaries. Without a legitimate need for production-derived tests, generate synthetic fixtures that satisfy validation and edge cases.

### 33.5. Test policy

```yaml
production_derived_test_policy:
  policy_ref: TEST-DATA-GOVERNANCE-v3
  source_classification: CONFIDENTIAL
  actual_category: PRODUCTION_DERIVED_TEST_COPY
  default_handling: RESTRICTED_ENVIRONMENT
  normal_ci_fixture_source: FULLY_SYNTHETIC_ONLY
  exception_requires:
    - VERIFIED_BUSINESS_PURPOSE
    - OWNER_AND_PRIVACY_REVIEW
    - MINIMAL_FIELDS_AND_RECORD_SCOPE
    - EXPLICIT_EXPIRY_AND_DELETION
    - NO_UNAPPROVED_EXTERNAL_AI_TRANSFER
  audit_and_monitoring: REQUIRED
```

This sample expresses policy intent; technical controls, contract reviews, and runtime tests still need implementation. `RESTRICTED_ENVIRONMENT` is an environment handling requirement and does not automatically label every field RESTRICTED.

### 33.6. Positive test

A synthetic dataset with course/grade constraints and invalid edge cases runs in routine CI without real identities. A protected AI support trial uses only approved minimal categories/summaries with reviewed contracts/use and logs free of source notes.

### 33.7. Negative tests

Unreviewed production-derived CSV uploads must fail; CI artifacts containing synthetic PII canaries must not be public; fake `support_note` entries must not be sent to unapproved third-party endpoints; old dump versions/backup copies must be inventoried and cleaned up after policy/hold review.

### 33.8. Conclusion

**"Test" and "AI-derived" are not sensitivity-lowering labels.** Classification must follow source, linkability, purpose, permissions, retention, and copy lineage—not environment names or file extensions.

## 34. Acceptance test matrix for data classification policy

### 34.1. Governance and metadata

| Test | Input/condition | Expected outcome |
| --- | --- | --- |
| Missing owner | New dataset lacks `dataOwnerRef` | REVIEW_REQUIRED/BLOCK |
| Missing purpose | Job sends data without approved purpose | DENY |
| Unknown class | `classificationLabel` does not exist | Protective default + owner review |
| New category | Field category not yet approved | Catalog/classification review |
| Invalid label | `ULTRA_PUBLIC` from client | Reject; no arbitrary trust |
| Duplicate asset IDs | Tenant A/B share `assetRef` | Scoped identity, no collisions |
| Missing policy version | Export lacks decision version | Fail/review |
| Owner self-downgrade | RESTRICTED→PUBLIC without approval | Deny/review |
| Missing steward | Cannot determine accountable reviewer | Escalate |
| Stale classification | Source schema updated | Re-evaluate |
| Old dataflow version | Historical export remains | Preserve lineage |
| Scanner false positive | Fake token string | Triage, don't auto claim secret |
| Scanner failure | Inaccessible PDF | UNKNOWN, not PUBLIC |
| Manual approval expired | Classification decision outdated | Review before affected action |
| Contract label conflict | Vendor requirement higher | More restrictive/obligation review |

### 34.2. Classification context and impact

| Test | Scenario | Expected |
| --- | --- | --- |
| PII contact | Email in source | CONTACT category/appropriate handling |
| Credential | Reset token | SECRET overlay/no logs |
| Academic score | Gradebook | Appropriate confidentiality/integrity |
| Course title | Approved public course content | Permitted public release, integrity control |
| Rare course | Public course + learner timestamp | Linkability review |
| Bulk data | Many individual records | Scale/privacy impact review |
| Mixed file | Public lessons + raw grades | Mixed/high-sensitivity handling |
| Mixed subject | Support note includes guardian | Multi-subject classification |
| Anonymous claim | Hash of email only | Not auto PUBLIC |
| Derived vector | AI embedding | Source lineage/inference review |
| Small cohort | Aggregate size 1 | Disclosure review |
| Integrity critical | Certificate status validation | Integrity controls independent of label |
| Availability critical | Enrollment operational dataset | DR/BIA review independent of label |
| External raw source | Contract restricts use | Imported obligation carried |
| Reclassified field | New semantics | Downstream re-review |

### 34.3. Authorization, masking, and purpose

| Test | Condition | Expected |
| --- | --- | --- |
| Wrong tenant | Instructor requests other tenant grade | DENY |
| Wrong course | Instructor not assigned | DENY |
| Wrong role | Learner accesses another student | DENY |
| Purpose mismatch | Support downloads marketing contact list | DENY |
| Caller-supplied label | Client says `PUBLIC` for gradebook | Ignored/rejected |
| Stale policy cache | Classification escalated | No old ALLOW |
| Expired break-glass | Temporary admin access expired | DENY and audit |
| Field projection | Partner only needs status | Raw email/grades excluded |
| Output masking | UI hides contact | Backend also protects API/exports/logs |
| Unknown field | New `guardian_phone` in payload | Schema gate fails/review |
| Approved teacher access | Own course and purpose | ALLOW correct minimal fields |
| Approved public page | Reviewed content | ALLOW with integrity/license controls |
| Copy link to unapproved recipient | External export | DENY/incident when leaked |
| Direct DB path | Analyst runs raw SELECT | DB/service controls still apply |
| Policy service timeout | High-risk export | No silent ALLOW |

### 34.4. Structured/unstructured formats

| Test | Scenario | Expected |
| --- | --- | --- |
| JSON nested | Email under nested object | Detector + allowlist |
| Kafka key | Stable `learnerRef` used | Category/handling assigned |
| Kafka header | Raw JWT in header | Secret finding |
| DLQ | Original payload in shared retry | Restricted/quarantine |
| SQL column | New raw contact field | Catalog diff/review |
| Materialized view | Source grade raw in view | Source lineage/class handling |
| Search index | Confidential field stored | Access/retention review |
| PDF | Searchable score/name under overlay | Prevent unapproved publish |
| Office | Hidden sheet/comments | Inspect whole file |
| ZIP | Mixed files | Contents classified |
| Screenshot | Student name in notification | Media review |
| Video/audio | Face/voice/metadata | Classification review |
| EXIF/GPS | Image retains location | Review/strip/control |
| Free text | Rare support context | Contextual review |
| AI output | Support note reproduced | Derived classification and egress gate |

### 34.5. Lifecycle and copies

| Test | Condition | Expected |
| --- | --- | --- |
| Topic replay | Old data re-created | Reclassification/deletion ledger checked |
| Backup restore | Old raw PII restored | Quarantine/current policy reconcile |
| Object version | Old confidential file exists | Historical copy tracked |
| CDN | Revoked signed link but cache copy | Follow-up, not false deletion |
| CI artifact | Test produces raw clone | Block/quarantine |
| Unknown vendor backup | No API visibility | UNKNOWN/assurance type |
| Retention due | No hold | Disposition scheduled by correct policy |
| Hold active | Legal preservation | Restricted retention, not normal use |
| Hold released | No remaining obligation | Re-evaluate disposition |
| API 202 delete | Vendor accepted request | Not yet VERIFIED |
| Wrong-credential 404 | Failed readback | UNKNOWN, not PASS |
| No owner for orphan | Unknown CSV | Review/contain based on risk |
| Contract termination | Old vendor still receiving data | Stop transfer and incident review |
| Schema reclassification | Old materializations persist | Propagate/reconcile |
| Classification downgrade | Raw source unaffected | Maintain old source controls |

### 34.6. Exception, metrics, and audits

| Test | Scenario | Outcome |
| --- | --- | --- |
| Exception no expiry | Temporary bypass | Reject/review |
| Exception wrong approver | User self-approves | DENY |
| Contract obligation conflict | Requested bypass violates contract | Escalate, not auto-allow |
| Exception expired | Bulk export still enabled | Disable/review |
| Unknown scanner coverage | Dashboard shows zero finding | Show PARTIAL/UNKNOWN |
| Metric label contains email | Export to Prometheus | Test FAIL |
| Raw PII in incident evidence | Ticket attachment | Restrict/remediate |
| DLP false negative | Synthetic canary missed | Detector/coverage finding |
| No catalog entry | New DB column | Drift detection |
| Registry/runtime conflict | Bucket label vs public ACL | Control finding |
| Positive routine backup | Needed for approved DR | Preserve safely |
| Approved aggregate release | Meets privacy/utility/authority | Allowed |
| Audit evidence lacks version | Cannot reproduce decision | Finding |
| Role offboarding | Former employee still has access | Revoke/review |
| Data copy expansion | New region/recipient | Impact review |

### 34.7. Illustrative test fixtures

```yaml
classification_acceptance_fixtures:
  mode: SYNTHETIC_ONLY
  tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  assets:
    - PUBLIC_COURSE_PAGE
    - LEARNER_ACCOUNT
    - GRADEBOOK
    - SUPPORT_NOTE
    - RESET_TOKEN
    - KAFKA_EVENT
    - PDF_CERTIFICATE
    - AI_VECTOR_INDEX
    - TEST_SNAPSHOT
  injected_findings:
    - NEW_UNKNOWN_FIELD
    - WRONG_TENANT_ACCESS
    - MISLABELED_PUBLIC_CSV
    - UNAPPROVED_EXPORT
    - TOKEN_IN_LOG
    - EXPIRED_EXCEPTION
    - INACCESSIBLE_SCAN
  expected_decisions:
    - ALLOW
    - DENY
    - REVIEW_REQUIRED
    - UNKNOWN
```

Do not put production PII or real test credentials into fixtures; test expected allowed business flows as well to catch overly restrictive policies.

### 34.8. Test outcomes

```text
PASS_IN_SCOPE: verified expected behavior for defined asset, action and environment
FAIL: observed control or classification failure
REVIEW_REQUIRED: authority/impact/purpose/contract unresolved
UNKNOWN: insufficient evidence/scan/recipient visibility
NOT_APPLICABLE: explicitly excluded with documented reason
```

A CI PASS does not prove all copies or external recipients comply, especially when old backups or vendor data were not tested. State scope, evidence date, and owner.

## 35. Common misconceptions

| Misconception | Why it is wrong | Control |
| --- | --- | --- |
| "Data classification is adding tags." | Tags do not enforce themselves | Policy owner, technical controls |
| "Category is label." | Category states type; label states risk | Separate taxonomies |
| "Tagging RESTRICTED is enough." | Permissions/retention/logs remain | Test actual controls |
| "PUBLIC is data found on the Internet." | May be accidental exposure | Authorized release review |
| "INTERNAL means every employee can view it." | Need-to-know/purpose | Scoped authorization |
| "CONFIDENTIAL cannot be shared externally even with approval." | Contracts/valid bases may apply | Recipient-specific contract |
| "RESTRICTED is always kept longest." | Retention does not come from label | Purpose/obligation matrix |
| "Any DB admin is an authorized data reader." | Technical role differs from business purpose | Privileged access review |
| "Sensitivity labels tell you which law applies." | Jurisdictions/roles differ | Legal/contract overlay |
| "One label covers every field adequately." | Mixed datasets | Field-level catalog |
| "A test table named test is safe." | Prod-derived clones are linkable | Provenance/risk |
| "Hashing email means anonymous." | Dictionary/linkability | Pseudonym handling |
| "Aggregates are always anonymous." | Small cells/differencing | Disclosure assessment |
| "An embedding is a vector so it is not PII." | Semantic leakage | Derived classification |
| "Public course title means all learner data on the course is public." | Context matters | Separate purposes |
| "The file creator is always the data owner." | Business accountability differs from writer | RACI |
| "Only the data owner self-approves downgrades." | Conflict of interest/high-risk | Delegation/SoD |
| "Auto classifier 99% confidence is legal approval." | ML uncertainty/authority | Human/policy review |
| "No regex finding = safe." | False negatives/unstructured data | Coverage and UNKNOWN |
| "Scan error = zero sensitive data." | Missing visibility | Error/unknown states |
| "Inheriting a copy label is enough for every transform." | Output context changes | Derived risk review |
| "Masking UI prevents API leaks." | Backend/raw data still present | End-to-end tests |
| "Encryption permits any use." | Authz/purpose remain | Defense-in-depth |
| "DLP catches all images/ZIPs/AI data." | Coverage gaps | Multiple safeguards |
| "Kafka schema compatible means privacy approved." | New sensitive fields can pass schema | Privacy schema gate |
| "SQL SELECT * then dropping fields in JS is minimal." | Raw copied into app/log | Projection at source |
| "A PUBLIC tag from the client can be trusted." | Attacker-controlled | Authoritative registry |
| "Logs are non-sensitive technical data." | May contain PII/tokens | Log classification and redaction |
| "Email metric labels help debugging." | High-cardinality/data leak | Safe aggregates |
| "Encrypted backups need no retention review." | Still personal data | Lifecycle/restore |
| "Declassifying output makes source PUBLIC too." | Scope-specific approval | Separate asset labels |
| "Changing category auto-updates old copies." | Historical data persists | Lineage/reconciliation |
| "Deleting a PII tag deletes the data." | Metadata only | Disposition and verification |
| "Delete API 202 means deletion is finished." | Async accepted | Track per-target stages |
| "A 404 is a physical purge." | Scope/credential/backup | Evidence limitations |
| "Vendor has a DPA so config is right." | Runtime drift | Verify effective settings |
| "Disabling API key equals offboarding done." | Vendor history remains | Exit lifecycle |
| "Temporary exceptions need no expiry." | Becomes permanent bypass | Owner/expiry/evidence |
| "Legal hold allows reusing data for marketing." | Preservation ≠ active use | Separate obligations |
| "Hold on one record keeps every asset." | Overbroad scope | Review granularity |
| "CI pass means production data is safe." | Only tested paths | Runtime evidence |
| "100% labels means compliant." | Label quality/control efficacy unknown | Monitor outcomes |
| "Unknown = confirmed breach." | Missing evidence is not proof | Investigation |
| "Unknown = safe." | Unobserved data is not zero | Protective default |
| "Policy owner just signs and is done." | Operational accountability | Control ownership |
| "Policy-as-code replaces privacy/legal review." | Complex judgments require authority | Hybrid governance |
| "Metrics reports need raw learner data." | Audit can use safe refs | Minimized evidence |
| "All data needs the highest label tier." | Usability/overclassification | Risk-based classification |
| "Ending a project ends historical copy audits." | Retention/vendors remain | Retirement review |

## 36. Frequently asked questions

**Q1. What is a data classification policy?** A policy defining scope, categories, sensitivity/impact criteria, roles, controls, changes, exceptions, and evidence for data across its lifecycle.

**Q2. How does data classification differ from data labeling?** Classification is the decision/assessment of risk and context; labeling/tagging is how that decision is recorded/carried on assets.

**Q3. How does policy differ from standard/procedure?** Policy states obligations; standard normalizes criteria/controls; procedure specifies execution steps by concrete responsibility.

**Q4. Is a 4-tier taxonomy mandatory?** No. PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED is an example; organizations must define tiers based on risk, laws/contracts, and operational needs.

**Q5. Is every email CONFIDENTIAL?** It cannot be generalized to every context, though personal contact data usually requires careful handling; classification must examine category, context, purpose, and recipient.

**Q6. Is a public course title automatically PUBLIC?** Only the version authorized for publication and reviewed for integrity/license; drafts or secret strategies may not be releasable.

**Q7. Does PUBLIC data need encryption?** Depending on system/threat model, HTTPS/TLS and integrity are usually still needed; PUBLIC does not mean dropping security controls.

**Q8. How does confidentiality differ from integrity/availability?** Confidentiality is data secrecy, integrity is accuracy/protection against unauthorized modification, and availability is usability when needed; policy may evaluate them separately.

**Q9. How does data category differ from label?** Category is the data type (such as grade/contact); label is the sensitivity/protection tier in context.

**Q10. Can a dataset have multiple categories?** Yes. Field-level decisions and mixed-content handling are important.

**Q11. If 1% of a file contains reset tokens, do we label by the other 99%?** No. Separate/remove the tokens or protect the file at the risk level of the sensitive portion until resolved.

**Q12. Does classification grant access permissions automatically?** No. Authn/authz, purpose, tenant, roles/relationships, and obligations must still be checked.

**Q13. Is RBAC enough to protect learner grades?** Not always. Instructors should only view assigned learners/courses; ABAC/ReBAC/tenant scoping is needed.

**Q14. Why have purpose limitation?** Because someone authorized to read for support is not automatically authorized to export for marketing or train AI.

**Q15. Should an unknown label default to INTERNAL?** Do not default to it. Use UNKNOWN/REVIEW_REQUIRED and protective controls while investigating source/semantics.

**Q16. Does an empty DLP scan mean PUBLIC?** No. False negatives, sampling/unsupported formats, and scanner outages can miss data.

**Q17. Does human review replace all automation?** No. Hybrid detection + review + runtime tests aid coverage, while risk/decision authority must still remain clear.

**Q18. Who is accountable for classification?** Typically the data owner is accountable, steward manages the catalog, system owner enforces, and security/privacy/legal review per authority; RACI must fit the organization.

**Q19. Can a developer creating a table decide the label alone?** They may propose it, not automatically approve high-risk downgrades or external sharing where policy requires review.

**Q20. Can an AI classifier be used to attach labels?** Yes, with detector evaluation, confidence thresholds, monitoring, and human escalation; do not trust a score as legal approval.

**Q21. Can data classification change when purpose changes?** Yes. Changes in context, audience, joinability, and obligations require re-evaluation.

**Q22. If the source is CONFIDENTIAL, is every aggregate also CONFIDENTIAL?** Not necessarily if an approved privacy/disclosure transform applies to a specific output; the source stays protected.

**Q23. Can hashed emails be PUBLIC?** Not by default; stable digests are subject to linkage/dictionary attacks; pseudonymization needs separate governance.

**Q24. Can vector embeddings contain personal information?** They can be linkable or leak sensitive content depending on model/source; lineage/risk review is needed.

**Q25. Can combining two INTERNAL datasets become CONFIDENTIAL?** Yes, if joining creates profiles, identities, or sensitive inferences; derived classification is needed.

**Q26. Does an SQL table tag mask fields automatically?** No. Verified DB/service field-level projection/authorization/masking implementation is required.

**Q27. Where should Kafka labels be placed?** Metadata/catalog/schema contracts linked to topic/event/field; cover key/header/payload, retries, DLQ, and mirrors.

**Q28. Does backward-compatible schema mean policy-compatible?** No. Adding a PII field may not break consumers yet creates new leakage.

**Q29. Do logs have their own classification?** Yes, because logs can contain raw PII/secrets and have distinct sinks, recipients, and retention.

**Q30. Can Prometheus metrics contain emails?** They should not; labels create extra copies, high cardinality, and linkability. Use safe categories.

**Q31. Is a test DB labeled TEST_DATA safe?** Not by default; production-derived data can still be identifiable/linkable.

**Q32. Can we dump production DB for CI by default?** Not as a safe default; prefer synthetic data, or if real-derived is needed, require authority, isolation, minimization, and TTL.

**Q33. Do backups need classification?** Yes, per source/copy lifecycle and access/recovery needs; encryption does not replace retention/restore controls.

**Q34. Does declassifying a public release make the raw source PUBLIC?** No. It applies only to the approved output/scope after review; old/raw copies keep their controls.

**Q35. Does changing a label delete data?** No. Updating metadata differs from physical/logical disposition.

**Q36. Is retention calculated solely from labels?** Labels are an input, but duration/triggers depend on purpose, category, law, contracts, and holds; there is no universal TTL per tier.

**Q37. Does a legal hold make data non-sensitive?** No. It may require preservation without permitting use for other purposes.

**Q38. Can a DPA replace technical controls with vendors?** No. A contract is one layer; effective runtime fields, ACLs/retention/assurance are needed.

**Q39. Does a vendor 202 delete API response mean deletion is done?** Not automatically; it typically means accepted, requiring job status/postcondition verification.

**Q40. What if a vendor will not let us inspect backups?** Record evidence type/UNKNOWN or scoped attestation; do not claim physical purge.

**Q41. Should there be zero exceptions?** Exceptions may be needed for valid migration/DR/forensics, but must be scoped, approved, time-bound, and monitored.

**Q42. Who may downgrade RESTRICTED→PUBLIC?** Designated delegated approvers with evidence and risk/legal review; never let users self-tag public to bypass gates.

**Q43. What if a classifier mislabels data?** Triage evidence, contain if high-risk, fix registry/controls/downstream copies, and update detection tests.

**Q44. What if an owner is missing?** Mark REVIEW_REQUIRED and assign an owner or escalate; do not automatically release or publish data.

**Q45. Does policy-as-code replace privacy/legal review?** No. It automates codifiable checks, while human judgment and authority must still be governed.

**Q46. Why maintain a source-of-truth for labels?** Because tags in DBs, buckets, and apps drift easily; an authoritative registry plus version/conflict handling prevents contradictions.

**Q47. What if a scanner lacks permissions to read a storage target?** Mark UNKNOWN/STALE with an owner/action; do not treat 0 findings as safe.

**Q48. Does 100% tagged assets mean compliant?** Not if field categories are wrong, copies violate policy, or runtime authz/log leakage occurs.

**Q49. When is classification reviewed again?** Upon schema/purpose/audience/vendor/recipient/derived-data/incident/contract changes, risk cadence, or policy triggers.

**Q50. What is the first step to implement governance?** Inventory data products/fields/purposes, set taxonomy/authority, attach owners/labels/retention refs, enforce a few high-risk flows, and check outcomes/coverage regularly.

## 37. Topic-based practical exercises

Assume a learning platform built with Spring Boot, PostgreSQL, Kafka, Redis, and cloud object storage with reporting/AI/vendor integrations. Use only **synthetic data and approved environments**; never attempt to alter labels or delete real data without authority.

### 37.1. Policy and taxonomy

1. Write a policy statement covering purpose, scope, and classification principles.
2. Distinguish policy, standard, procedure, label/tag, and technical enforcement.
3. Create a four-tier taxonomy with examples and counterexamples.
4. Explain why integrity/availability need separate assessment axes.
5. Design a data category registry for contact, grade, secret, support, telemetry, test, and AI.
6. Write a policy for Unknown/Unclassified fields without defaulting to PUBLIC.
7. Create classification decisions for a source gradebook and a derived cohort report.
8. Design handling for a mixed PDF containing public lessons and private learner scores.
9. Assess what happens when a public course directory is combined with event timestamps.
10. Create a field policy for a stable learner hash, noting linkage risks.
11. Design a classification metadata schema with `policyVersionRef` and `ownerRef`.
12. Explain why changing a label does not automatically change old copies.
13. Build an approval example to declassify a specific aggregate file.
14. Create a confidentiality/integrity/availability impact table for certificate validation.
15. Create a dataflow inventory for a vendor research export.

### 37.2. RACI, process, and exceptions

16. Build a RACI for classification proposal/approval, technical enforcement, and incidents.
17. Define segregation of duties for a high-risk downgrade.
18. Write an intake checklist when creating a new dataset/event/AI feature.
19. Create a time-bound exception for an approved migration dual-run.
20. Build an escalation flow when the owner and DLP detector disagree.
21. Model a legal hold conflicting with expired retention.
22. Design a review procedure when a vendor changes its DPA/subprocessor list.
23. Write an audit event for a label change containing no raw PII.
24. Describe a rollback if a public release is found to contain credentials.
25. Build a retirement checklist for a legacy data product and its backups.
26. Define authority transfer when a data owner leaves the team.
27. Simulate a scanner losing permissions causing UNKNOWN coverage.
28. Write a policy for an imported partner dataset with contractual restrictions.
29. Create a risk-based recurring review cadence rather than one fixed schedule.
30. Link classification to the data-subject request workflow.

### 37.3. Technical controls and code

31. Create Java `DataLabel` and `GovernedRequest` with a trusted context boundary.
32. Write a negative test when an HTTP client supplies `classification=PUBLIC`.
33. Design a DTO exporting only `completionState` and `courseGroup`.
34. Write SQL data dictionary/field classification tables and appropriate indexes.
35. Write a query finding assets missing owner/purpose/label.
36. Create a schema-diff test failing when `guardianPhone` is added to a Kafka event.
37. Test that Kafka keys/headers/DLQ contain no raw reset tokens.
38. Design logging middleware emitting only safe `reasonCode`/`requestRef`.
39. Write a policy-as-code test for an unapproved third-party export.
40. Design negative tests for unauthorized tenant/instructor access.
41. Create an integration test verifying a classification change invalidates the policy cache.
42. Write synthetic canary tests for HTTP error/ORM TRACE/APM logs.
43. Create IaC guardrails for confidential bucket versioning/TTL.
44. Design a test ensuring backup restore does not resurrect a deleted subject.
45. Verify JUnit/CI artifacts store no source PII or secrets.

### 37.4. Analytics, vendors, incidents, and metrics

46. Create a report export manifest containing source/purpose/recipient/retention.
47. Analyze small-cell disclosure when a group has only one learner.
48. Write a policy for AI prompts, retrieved docs, vectors, and model outputs.
49. Classify a test clone containing production timestamps/grades despite masked emails.
50. Create a third-party inventory for vendor logs/backups/subprocessors.
51. Design a data classification dashboard with a coverage denominator.
52. Explain the difference between tag coverage and effective controls.
53. Create an alert when RESTRICTED data is placed into a public object.
54. Write an incident triage plan when student grades appear in APM traces.
55. Design a scenario where user deletion and a legal hold overlap.
56. Define metrics for overdue exceptions and unowned copies.
57. Write a review for downgrading an aggregate report to PUBLIC.
58. Analyze why a vendor 202 DELETE is not verification.
59. Create an evidence report separating confirmed facts vs unobserved copies.
60. Build a policy rollout roadmap with owners, schema gates, tests, and KPIs.

### 37.5. Scenario exercises

**Scenario 1:** A product team labels `learner_hash` PUBLIC because there is no email. Assess stable joinability across analytics, vendor copies, allowed purposes, and proper classification/retention.

**Scenario 2:** A data owner approved an aggregate report as PUBLIC, yet the S3 bucket holds raw CSVs under the same prefix. Distinguish output vs source classification, storage permissions, versioned objects, and containment.

**Scenario 3:** A test team wants to keep a production snapshot in staging to reproduce a bug for "two more weeks." Draft an exception with authority, scope, masking/approval, short retention, backups, logs, and post-test verification.

**Scenario 4:** Product adds `guardianPhone` to the `LearnerUpdated` event; consumers do not error. Design a schema privacy gate and handling for historical messages, retry/DLQ, and SIEM/APM.

**Scenario 5:** Compliance needs to preserve evidence for an appeal while a data subject request asks for account deletion. Classify by category/subject, separate active use from legal preservation, and report status per copy.

### 37.6. Evaluation criteria

Submissions pass when they include: taxonomy with criteria and authority, metadata/source lineage, separation of policy vs technical controls, purpose/tenant/field/recipient enforcement, retention and copy handling, evidence/unknowns, exceptions/reclassification, positive+negative tests, and no absolute compliance claims from tags/scans alone.

## 38. Mini-lab: writing and testing a classification policy for a learning platform

### 38.1. Objective

Build a simulated catalog with three data products, two tenants, API/event/export workflows, and a policy decision service. Use it to test taxonomy, RACI, tag propagation, field-level minimization, external share gates, reclassification, exceptions, and auditing. All records/test IDs are synthetic; the lab requires no access to real data, real vendors, or production policy edits.

### 38.2. Fake data assets

```yaml
lab_assets:
  - asset_ref: COURSE-PAGE-SYNTH-017
    type: PUBLIC_CONTENT
    categories: [PUBLIC_LEARNING_CONTENT]
    owner_ref: content-team
    label: PUBLIC
    approved_purpose: COURSE_DISCOVERY
  - asset_ref: GRADEBOOK-SYNTH-017
    type: DATABASE_TABLE
    categories: [ACADEMIC_RECORD, PII_ACCOUNT]
    owner_ref: academic-team
    label: CONFIDENTIAL
    approved_purpose: ACADEMIC_ASSESSMENT
  - asset_ref: SUPPORT-SYNTH-017
    type: SUPPORT_TICKET
    categories: [SUPPORT_FREE_TEXT, PII_CONTACT]
    owner_ref: support-team
    label: CONFIDENTIAL
    approved_purpose: SUPPORT_CASE_HANDLING
  - asset_ref: RESET-TOKEN-SYNTH-017
    type: AUTH_SECRET
    categories: [AUTH_SECRET]
    owner_ref: identity-team
    label: RESTRICTED
    approved_purpose: ACCOUNT_RECOVERY
```

Tiers are for the lab only and do not assume equivalence to classifications at real enterprises.

### 38.3. Fake principals and actions

```json
{
  "actors": [
    {"principalRef": "INSTRUCTOR-A", "role": "INSTRUCTOR", "courseRef": "COURSE-A", "tenantRef": "TENANT-A"},
    {"principalRef": "LEARNER-A1", "role": "LEARNER", "tenantRef": "TENANT-A"},
    {"principalRef": "SUPPORT-A", "role": "SUPPORT_AGENT", "tenantRef": "TENANT-A"},
    {"principalRef": "RESEARCH-PARTNER", "role": "EXTERNAL_PARTNER", "tenantRef": "EXTERNAL"}
  ],
  "actions": ["READ", "EXPORT", "PUBLISH", "UPDATE_LABEL", "DELETE"]
}
```

In production, identity/tenant/roles come from the authentication/authorization server; **never** trust a JSON map sent by the client.

### 38.4. Acceptance goals

1. Anonymous users view the approved public course page but cannot view raw grades.
2. Instructor A views grades for assigned learners/courses, not tenant B.
3. Support agents cannot bulk export the gradebook.
4. The research partner receives only outputs with approved projection/recipient purpose.
5. Reset tokens do not appear in logs, Kafka events, or public CI artifacts.
6. New unknown schema fields trigger a gate review rather than defaulting to PUBLIC.
7. Label downgrades take effect only after authorized evidence review.
8. Retention/deletion/backup states are separated from classification.

### 38.5. Lab execution

1. Create a four-tier taxonomy and category registry (in descriptive YAML).
2. Create a field dictionary for gradebook, support ticket, and reset token.
3. Define business purposes, owners, delegated reviewers, and RACI.
4. Create versioned classification metadata for each asset.
5. Create synthetic source records and DTOs containing only approved fields.
6. Write the policy decision interface `evaluate(principal,action,resource,context)`.
7. Bind server-verified tenant/course relationships, not client labels.
8. Run a positive access test for instructor A / course A.
9. Run a negative cross-tenant access test.
10. Run a negative partner raw-gradebook export test.
11. Create an approved report aggregate and run a small-cell privacy review.
12. Create a synthetic event with a new `guardianPhone` field; test the schema drift gate.
13. Test that keys/headers/payloads and DLQ carry no reset tokens.
14. Create a fake object export with owner/label/purpose/TTL metadata.
15. Simulate a public object ACL despite a CONFIDENTIAL tag; ensure a drift alert fires.
16. Simulate an owner trying to downgrade the gradebook to PUBLIC without evidence; DENY.
17. Create a reviewed/expiring exception for a temporary internal migration copy.
18. Simulate expiry; ensure access is revoked / review is triggered.
19. Add a fake legal hold for one assessment record; do not delete blindly.
20. Simulate source record deletion and old backup restore; test reconciliation.
21. Emit safe audit events/metrics with no learner emails or secret strings.
22. Simulate a scanner outage; expect UNKNOWN and a coverage alert.
23. Generate a report of outcomes, owners, risk gaps, and next actions.
24. Review policy readability and ease of application during onboarding.
25. Validate that positive business flows remain functional.

### 38.6. Sample output

```yaml
classification_lab_result:
  lab_ref: GOVERNANCE-SYNTH-017
  classification_policy_ref: DATA-CLASSIFICATION-v3
  total_known_assets: 4
  reviewed_asset_count: 4
  scanner_coverage: PARTIAL
  test_results:
    public_course_read: PASS
    cross_tenant_grade_read: DENIED_AS_EXPECTED
    external_raw_grade_export: DENIED_AS_EXPECTED
    approved_aggregate_export: REVIEW_REQUIRED_FOR_DISCLOSURE
    secret_in_log_canary: PASS_IN_TESTED_SCOPE
    unapproved_new_field: BLOCKED_FOR_REVIEW
    label_downgrade_without_evidence: DENIED_AS_EXPECTED
    expired_exception: FLAGGED_FOR_REVIEW
    legacy_backup_copy: ASSURANCE_UNKNOWN
  overall_governance_state: PARTIAL_WITH_OPEN_REVIEWS
```

`PARTIAL_WITH_OPEN_REVIEWS` is an honest result because report disclosure and backup assurance are incomplete. `reviewed_asset_count=4` does not prove all runtime controls are effective.

### 38.7. Negative scenarios

Put raw email into a Prometheus label; simulate a Spring mapper printing a JPA entity on an error path; let a client supply label PUBLIC; use an instructor role without checking `courseRef`; disable scanning and let the dashboard show zero findings; create an old data export without a TTL. Each case must be detected/blocked/triaged per policy.

### 38.8. Mini-lab conclusion

**A data classification policy succeeds when actions across APIs, DBs, events, files, logs, tests, and vendors are decided by context**, not merely when the catalog file is full. End-to-end verification tests both allowed and denied paths, unknown states, and evidence.

## 39. Data classification policy implementation checklist

### A. Governance and scope

- [ ] Policy document exists with scope, owner, approver, version, effective date, and review triggers.
- [ ] Policy distinguishes classification levels, categories, tags, and handling standards.
- [ ] Clear definitions of PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED or another taxonomy with defined semantics.
- [ ] Includes criteria for confidentiality, integrity, availability, privacy/contract impact, and data volume/linkability.
- [ ] Does not infer retention or access rights from labels alone.
- [ ] RACI exists for owner/steward/system/security/privacy/legal/vendor manager.
- [ ] Segregation of duties exists for high-risk downgrades and external releases.
- [ ] Policy exists for UNKNOWN/UNCLASSIFIED/stale metadata rather than defaulting to PUBLIC.
- [ ] Data inventory covers databases, events, logs, files, backups, tests, AI, and vendors.
- [ ] Reviews historical/legacy assets and shadow copies where coverage is incomplete.

### B. Data categories and metadata

- [ ] Category registry exists for PII/academic/secret/support/telemetry/derived/test/public.
- [ ] Field data dictionary exists with source/version, owner, purpose, and recipient contracts.
- [ ] Separates category from confidentiality label and impact overlays.
- [ ] Stable IDs/hashes/embeddings are evaluated for linkability.
- [ ] Derived/mixed exports are classified by actual output/recipient context.
- [ ] Classification decisions include `decisionRef`, reviewer, method, evidence, and `policyVersion`.
- [ ] Tags in object storage/DB/apps reconcile against the authoritative registry.
- [ ] Auto classifiers have documented limitations, thresholds, and human escalation.
- [ ] Labels are not lowered after masking/aggregation without output risk review.
- [ ] Catalog does not retain raw PII/secrets where safe references suffice.

### C. Authorization, minimization, and controls

- [ ] Access decisions evaluate verified identity/role/tenant/subject relationship/purpose/action.
- [ ] Clients cannot self-declare label/purpose to bypass enforcement.
- [ ] Field-level projection/masking is tested; full ORM entities are not serialized.
- [ ] API/webhook/SDK transfers have approved recipient/schema/fields.
- [ ] Kafka keys/headers/payloads, DLQs/retries/mirrors are checked for classification and ACLs.
- [ ] DB roles/row/column controls and privileged access are reviewed.
- [ ] Encryption/TLS/keys apply per architecture, without replacing purpose/retention.
- [ ] Secrets/tokens do not enter logs, alerts, metrics, CI, or analytics.
- [ ] Object tags, IAM, public access, signed URLs, versioning, and exports are checked at runtime.
- [ ] DLP/monitoring findings include coverage and rule limitations.
- [ ] When classifier/registry is unavailable, high-risk paths do not silently ALLOW.

### D. Logs, copies, retention, and deletion

- [ ] Logs/tracing/APM are data products with purpose/owner/classification/TTL.
- [ ] Emails/`learnerRef`/signed URLs are not used as metric labels/baggage.
- [ ] SQL bind/HTTP body/exception diagnostics are checked on normal/error paths.
- [ ] CI/test fixtures are synthetic first; production-derived requires approvals and TTL.
- [ ] Backups/object versions, replicas, search/cache/AI vector stores have data lineage.
- [ ] Retention rules bind category/purpose/trigger/legal basis/holds, not labels alone.
- [ ] Legal holds have scope/authority/review and do not open unrelated uses.
- [ ] Deletion separates request/ack/verified/unknown copy stages.
- [ ] Backup restores/CDC replays do not reintroduce disallowed deleted data.
- [ ] Offboarded vendors and undisposed historical copies remain tracked.

### E. External sharing and contracts

- [ ] Vendor recipient/processor role/purpose/allowed fields are approved.
- [ ] Contract/DPA/subprocessor obligations are verified for the applicable service/version.
- [ ] Data is not sent to third parties outside purpose even when labeled.
- [ ] AI provider training/secondary-use/retention terms are reviewed for the exact endpoint/account.
- [ ] Aggregated/pseudonymized data is not assumed anonymous; disclosure testing matches audience.
- [ ] Sharing/return/deletion has owner/contract/evidence and an offboarding plan.
- [ ] Cloud region/cross-border restrictions are reviewed where applicable.
- [ ] External data sources carry classification/contractual restrictions along lineage.
- [ ] Download/offline copies have residual uncertainty reported accurately.
- [ ] Vendor attestations are not elevated to physical purge claims without evidence.

### F. Reclassification/exceptions and audit

- [ ] Schema/field/purpose/recipient changes trigger re-review.
- [ ] High-risk label downgrades have proper approvers, evidence, and asset scope.
- [ ] Public releases downgrade classification only for approved artifacts, not raw sources.
- [ ] Label propagation accounts for caches/indexes/logs/backups/third-party copies.
- [ ] Exceptions have authority, risk, compensating controls, owner, and expiry/review.
- [ ] Expired exceptions do not persist indefinitely as `temporary`.
- [ ] Classification conflicts have precedence, safe containment, and escalation.
- [ ] Audits store decision/actor/policy version/timestamps/target changes without raw sources.
- [ ] Incident playbooks cover public leaks, secret exposure, misclassification, and retention drift.
- [ ] Declassification rollbacks maintain recipient/copy lists and realistic limitations.

### G. Verification, metrics, and operations

- [ ] CI schema/gates detect unknown fields and unauthorized recipients.
- [ ] Positive tests verify legitimate roles/purposes operate.
- [ ] Negative tests check wrong tenant, wrong purpose, forged labels, and expired exceptions.
- [ ] Synthetic canaries verify sensitive values do not leak into logs/APM/CI.
- [ ] Runtime tests confirm object ACL/API DTO/field-level controls truly enforce.
- [ ] Catalog-to-runtime drift scanners exist with alerts when coverage drops.
- [ ] Dashboards separate asset label coverage from effective control coverage.
- [ ] Metrics are low-cardinality and contain no person IDs or raw file paths.
- [ ] Owners/due dates exist for unclassified assets, unknown copies, and overdue exceptions.
- [ ] Final reports state scope, assumptions, evidence/verification level, and unresolved risks.
- [ ] Policies are reviewed periodically and upon triggers, never assuming labels stay approved forever.

## 40. Implementation roadmap, decision questions, and summary

### 40.1. Phase 1 — Align language and accountability

Choose category and sensitivity taxonomies, impact criteria, ownership/RACI, policy versioning, and allowed override/exception rules. Set clear outcomes: every data product has purpose, owner, classification, and retention refs. Do not begin by bulk-tagging before aligning on meaning.

**Verification outcome:** A data owner and steward are assigned to each priority asset; classifications have rationale, and UNKNOWN cases are tracked with owner/due date.

### 40.2. Phase 2 — Prioritize sensitive/high-risk assets

Start with AUTH_SECRET, PII contact, gradebook, support free text, bulk exports, logs/APM, test clones, and vendors. Catalog source/field/derived copies, owners/recipients/purposes; reduce redundant data at endpoints and in reporting.

**Verification outcome:** Known high-risk flows have data contracts; copies lacking purpose/owner/TTL are discovered and triaged.

### 40.3. Phase 3 — Enforcement at critical boundaries

Apply Spring/DB authorization, field projection, message schema gates, no-secret logs, object IAM/tags/expiry, and approved sharing workflows. Do not expect a centralized engine to catch shortcuts like direct DB/admin exports unless access policies are designed.

**Verification outcome:** Negative tests block forged labels, wrong tenants, off-purpose bulk exports, and secrets in logs; positive tests allow valid workflows.

### 40.4. Phase 4 — Reclassification and version control

Schema/migration/SDK/AI/vendor changes trigger review; maintain a versioned registry, label propagation, and stale cache invalidation. High-risk declassification requires evidence and approvers; exceptions have expiry.

**Verification outcome:** CI rejects unknown sensitive fields; audited label changes link properly to assets/releases; old copies/retention issues are tracked.

### 40.5. Phase 5 — Retention, third parties, and post-verification

Bind categories/purposes to retention triggers, holds, per-target deletion, backup restores, and vendor assurance. Monitor unknown/unobserved surfaces and offboarded recipients. Never report 100% physical purge when evidence is only an API ACK or scoped attestation.

**Verification outcome:** Audit dashboards show stages/coverage/uncertainty, owners for overdue copies/exceptions, and re-tests after remediation.

### 40.6. Phase 6 — Sustainable governance

Periodically review taxonomy, category registry, RACI, metrics, business complaints, incident learnings, retention rules, and contract changes. Evaluate whether the organization actually uses the policy in release decisions, not just tag counts.

**Verification outcome:** Cross-team ownership is clear; every incident/misclassification has root cause, corrective action, new tests, and deadlines; measure reduction in unapproved exposure with denominator/coverage.

### 40.7. Maturity self-assessment

| Level | Observable signs |
| --- | --- |
| Ad hoc | Files manually named CONFIDENTIAL, lacking owners/evidence |
| Documented | Taxonomy, policy, and data dictionary are approved |
| Controlled | Tags/permissions/DTO/DLP/retention tied to policy and CI gates |
| Verified | Runtime tests, access audits, copy lineage, exception/unknown reporting |
| Adaptive | Change-triggered reclassification, drift correction, vendor/AI reviews, and feedback loops |

The maturity scale is for self-assessment only, **not certification against a specific standard or law**.

### 40.8. Key takeaways

**A data classification policy is a decision and accountability system across the lifecycle, not a list of labels pasted onto tables.** To be effective, you must know **what the data is, who is accountable, its purpose, recipients, impact upon disclosure/modification/loss, which controls apply, when re-evaluation is triggered, and what evidence confirms it**.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the core application chain is **inventory → data category/impact and purpose → owner/authority → approved classification + versioned label → minimize fields/recipients → enforce access, encryption, masking, DLP, logging, and retention → propagate controls to APIs/events/copies/AI/vendors → positive/negative testing and drift monitoring → reclassification/exceptions/incidents and deletion evidence**.

Three critical limitations:

1. **Labels do not equal authorization, legal basis, or retention.** A data product labeled RESTRICTED sent externally for the wrong purpose is still wrong; a PUBLIC artifact still needs integrity/release controls.
2. **Classification follows context and actual copies.** Masking, hashing, aggregation, and AI transformations do not automatically anonymize sources or all derived copies. Approved public content does not make raw sources or backups PUBLIC.
3. **Governance is trustworthy only with verification and honest uncertainty.** Complete metadata does not guarantee runtime controls; scanner failures or vendor blind spots are UNKNOWN, never assuming zero data remains or deletion is complete.

**Reference reading:** NIST Privacy Framework and security controls guidance, ISO/IEC 27001/27002 information classification and handling practices, OWASP Data Protection/Authorization/Logging/API Security guidance, privacy-by-design/data minimization/retention principles, Spring Boot/Spring Security, Java/JUnit, PostgreSQL, Kafka, and cloud object storage documentation, and vendor-specific DPA/retention/AI data handling terms. The taxonomies, YAML/SQL/JSON/Java/Mermaid snippets, thresholds, case studies, and example policies in this lesson **are for learning only**; they are not organization-approved policies, production-ready code, compliance assessments, or legal advice. Always verify applicable laws/contracts, exact tool versions, authority, threat models, and real controls before deployment.
