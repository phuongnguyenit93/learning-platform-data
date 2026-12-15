# Identity data

## Learning Objectives

After this lesson, learners can:

- Explain **identity data** and distinguish between direct identifiers, indirect identifiers, account identifiers, identity verification data, authentication data, and biometric data.
- Recognize the risk of **linking multiple attributes to identify a person**, even when each individual attribute appears non-sensitive.
- Classify identity data by **data category, context, purpose, linkability, impact level**, and applicable policy.
- Design workflows for inventory, minimal collection, access control, masking, redaction, tokenization/pseudonymization, retention, and deletion.
- Detect identity data duplicated into logs, copies, test data, reports, search engines, and AI/RAG systems.
- Test policies using allowed/denied cases, handle unclassified data, and assess re-identification risk.

This lesson belongs to the **Data Categories** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module: designing data classification and minimization policies from inventory and sensitivity labeling to defining purpose and sharing scope, and protecting the entire lifecycle.

## 1. What is identity data?

**Identity data** is information that can be used to **recognize, distinguish, verify, contact, or link** an individual with a profile, account, transaction, or activity. The data may directly identify a person, or only become identifying when combined with other information.

Examples:

- A full name accompanied by an identifier number, document, or address may allow identifying a specific person.
- A user ID (`user_id`), login cookie, or device ID can link a series of behaviors to an account, even without containing a display name.
- An IP address, location, access timestamp, or device characteristics can become data related to an individual when combined with logs and linkage tables.
- A photo of an identity document may simultaneously contain a name, portrait photo, document number, date of birth, address, and metadata.
- A biometric template used for identification or authentication can carry distinct risks because physical characteristics are difficult to change if exposed.

**Personal data**, **identity data**, and **sensitive data** are related concepts, though not completely synonymous. An item of identity data may be personal data; the specific protection level and processing conditions still depend on context, purpose, linkability, risk of harm, and applicable laws. Do not automatically treat all identity data as having the same label, nor downplay the risk simply because a value lacks a person's name.

### Three Foundational Questions

1. Can the data **identify someone** on its own or when combined with reasonably available information sources?
2. Does the data help **verify/take over** an identity, or is it merely a reference key? What are the consequences if it is exposed or altered?
3. Does the business **genuinely need to collect, retain, and share** all of this data for the approved purpose?

Answering these three questions helps select appropriate safeguards and processing scope, rather than classifying solely by column name or file extension.

## 2. Common Identity Data Categories

| Category | Examples | Typical Role and Risks |
| --- | --- | --- |
| **Direct identifiers** | Full name combined with context, ID document number, passport number, identifier assigned to a person | Can identify or look up an individual directly; exposure can lead to impersonation or privacy violations |
| **Contact information** | Personal email, phone number, delivery address, contact account | Enables communication/targeting and linkage to accounts and transactions |
| **Account identifiers** | `account_id`, `user_id`, customer code, profile number | Can be an indirect identifier if the organization holds a mapping table to individuals |
| **Online identifiers** | Cookie ID, advertising ID, device ID, IP address, session ID | Can link activity within or across services; a session ID can also be an authentication secret |
| **Identity verification data** | Document photos, matching results, selfies used for verification | Contains multiple attributes; can be copied or misused |
| **Biometrics** | Facial, fingerprint, or voice templates used for identification/authentication | Distinct risk if exposed/reused; protection level depends on processing method and law |
| **Authentication and recovery data** | Passwords, password hashes, tokens, login keys, OTP codes, recovery codes | Can grant access or enable account takeover; must be governed as credentials/secrets |
| **Supporting identification attributes** | Date of birth, recorded gender, location, occupation, transaction history | Can increase re-identification likelihood when combined with other data |
| **Relational data** | Household ID, legal representative, HR relationships, shared usage groups | Can reveal or infer the identities of multiple people |
| **Derived artifacts** | Document OCR, profile summaries, matching results, embeddings, search indexes | Can still disclose information or link back to the source, even when the format changes |

The category names here serve **technical inventory and learning**; a single data item may belong to multiple categories. For example, a phone number is contact information, yet in some systems it also serves as a login identifier and an account recovery input.

### Do Not Confuse Identifiers with Authentication Secrets

`user_id` is typically only a reference key; by itself it does not necessarily grant login access. Conversely, `session_token` or `api_key` can act as **authentication credentials**: if exposed, someone else may exercise the account owner's or service's permissions under certain conditions.

Therefore, **both** risk classes must be managed: linkage to an individual and takeover capability. A token that contains no personal name must still be protected as a secret; a user ID that is not a secret can still be personal-related data when linked to behavior or profiles.

## 3. Direct Identifiers, Indirect Identifiers, and Re-identification Potential

An attribute that does not directly reveal a person's name can still allow identifying or distinguishing that person if it can be **linked with reference tables, multiple events, or external data**.

For example, a system records:

```text
visitor_id: V-EXAMPLE-8F42
visited_at: 2026-11-30T09:05:00+07:00
city: Example City
page: /support/identity-verification
```

`visitor_id` is not a full name; however, if an account mapping table links it to a customer, or if multiple events are aggregated into a behavioral profile, the data can become information related to an individual. Dropping the `name` column from a table is not sufficient to guarantee anonymity.

### Three Practical Identification Levels

- **Direct identifier:** a single value or small combination of information that allows recognizing a person using readily available reference sources.
- **Indirect/linkable identifier:** pseudonyms, cookies, devices, or characteristics that can stitch events into a profile; a mapping table or auxiliary information can trace back to the person.
- **Properly aggregated/anonymized information:** output designed so that individuals are no longer identifiable given the context and reasonably usable means; small-group, inference, and reverse-linkage risks still need evaluation.

**Pseudonymization** replaces identifiers with codes, but **does not automatically produce anonymous data**. As long as the mapping key exists, the data remains linkable. The mapping key must be protected separately, with restricted access, purpose limitation, and retention controls.

### Risk via Attribute Combinations

Suppose a shared data report omits names and phone numbers but retains **date of birth, postal code, exact transaction timestamp, and store**. Attributes that do not look directly identifying can become unique when combined. If the recipient holds supplementary transaction data, an individual may be identified.

You cannot conclude data is "anonymized" solely by removing three fixed columns. You must evaluate:

1. Accessible reference sources, including internal mapping tables and data the recipient may hold.
2. Uniqueness of attribute combinations, group sizes, and spatial/temporal granularity.
3. Permissions/capabilities to combine data across systems, partners, or points in time.
4. Likelihood of inferring individuals or sensitive information from aggregated results.
5. Potential for anonymity to weaken when new data becomes available in the future.

No single de-identification method fits every case. Assessment must be tied to purpose, dataset, recipient, and acceptable risk level.

## 4. Identifying Identity Data in Structured and Unstructured Data

Identity data does not live solely in the `customers` table. It frequently appears in places where the system has not pre-labeled it.

| Source | Examples of Hidden Identity Data | Inventory/Detection Approach |
| --- | --- | --- |
| Relational tables, NoSQL | `full_name`, `phone`, `identity_number`, reference keys | Data dictionary, schema, lineage, synthetic/authorized inspection samples |
| Forms and APIs | Request body, query string, headers, JSON responses | Schema inspection, field allowlists, contract tests |
| Email/chat/tickets | Message body, signatures, quoted messages, attachments | Parsers, entity detection, attachment inspection |
| PDF/DOCX/spreadsheets | Text, tables, comments, metadata, embedded files | Multi-layer extraction; inspect scanned pages |
| Images and scans | Names, photos, ID documents, QR codes, image metadata | OCR, metadata inspection, and confidence review |
| Audio/video | Speech, subtitles, identifying details in video frames | ASR, authorized transcript/video review |
| Logs/traces/error reports | URLs, tokens, cookies, payloads, exception messages | Inspect log templates, pipeline sanitizers, and copies |
| Analytics/telemetry | User ID, device ID, IP, event properties | Audit SDKs and data flows to providers |
| AI/RAG | Prompts, OCR outputs, chunks, embeddings, summaries, caches | Link sources, labels, permissions, and derived storage locations |
| Backups/tests/archives | Copies of the above sources | Review storage locations, permissions, retention, and restore/deletion procedures |

### Detectors Are Only One Signal Source

You can combine regex, format validators, term dictionaries, NER, secret detection, OCR, and contextual classification. However:

- A digit sequence matching an ID document format may be synthetic data or an unrelated code.
- Real data may contain spaces, OCR character errors, abbreviations, or lack structure.
- A common name alone is insufficient to identify an individual; combining it with an address, timestamp, and case number can change the assessment.
- A scanned image that fails OCR **does not mean** it contains no identity data.
- Identity data in logs can appear in a new field after an SDK upgrade or API structure change.

When automated classification has low confidence, place the asset in `REVIEW_REQUIRED` status and restrict export/sharing per policy. Never automatically assign `PUBLIC` simply because a scanner returned no findings.

## 5. Classifying Protection Levels for Identity Data

**Data category** and **security classification label** are two distinct axes. "Identity data" describes **content/identifiability**; labels such as `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` are merely example protection levels defined by an organization.

| Type/Context | Risk Analysis | Controls Commonly Requiring Consideration |
| --- | --- | --- |
| Contact person's name lawfully published in a public directory | May be used publicly within the approved scope; does not grant unlimited reuse rights | Manage purpose, publication source, and currency |
| Customer email/phone number in a ticket | Can identify/contact an individual and link records | Limit by duty, do not send beyond purpose, mask on display |
| Account ID in logs alongside many events | Can link behavior even without a name | Restrict log access, retention duration, and reverse-lookup capability |
| Photo of ID document with document number, portrait, and address | High risk if exposed and misused | Case-scoped access, masking/redaction, download/export restrictions |
| Biometrics used for identification/authentication | Unique risk because recognition templates relate to physical traits | Separate purpose and obligation assessment, template protection, reuse limits |
| Session tokens and recovery codes | Can grant account access or recover privileges | Protect as secrets, do not log, appropriate lifecycle/revocation |
| Data aggregated from thousands of records | Can reduce identifiability if properly designed; small groups still cause inference | Re-identification checks, granularity limits, and export controls |

Final labels must be based on **organizational policy and situational assessment**, rather than treating this table as a legal rule. When a document has multiple sections, exporting the whole file requires controls matching the most sensitive section accessible to the recipient; when creating a **safely redacted version**, the derived output can be evaluated and labeled separately after verification.

### Security Foundations: Confidentiality, Integrity, Availability

For identity data, consider:

- **Confidentiality:** leakage leads to privacy violations, harassment, impersonation, or account takeover.
- **Integrity:** misassociating a document with another account, altering names/attributes, or incorrect mapping can cause requests to be processed for the wrong person.
- **Availability:** when identity cannot be verified, support/transaction workflows may stall; criticality depends on the business function.

Do not focus solely on encrypting data while overlooking **identity mismatch** and correction/reconciliation processes. Accurate identity data sent to the wrong person is still a sharing incident; data kept confidential yet tied to the **wrong subject** can also cause harm.

## 6. Data Inventory for Identity Data

Before applying classification and minimization, you must know **what identity data exists and where it is processed**. Each asset should have an owner, purpose, and links to activities, systems, recipients, and lifecycle rules.

| Metadata Group | Suggested Fields | Meaning |
| --- | --- | --- |
| Asset identification | `asset_id`, `asset_type`, `owner_team` | Trace data across systems |
| Activity/purpose | `activity_id`, `allowed_purposes`, `prohibited_reuses` | Prevent misuse beyond purpose |
| Data subjects | `data_subject_categories` | Customers, employees, partners, related persons |
| Categories | `identity_categories`, `required_fields`, `optional_fields` | Identify required vs. redundant fields |
| Labels | `classification`, `classification_status`, `risk_reason` | Apply controls matching risk level |
| Sources and copies | `source_system`, `source_of_truth`, `derived_assets` | Locate OCR, caches, logs, indexes, and test copies |
| Access/sharing | `roles`, `tenant_scope`, `recipient_categories`, `processors` | Control recipients and case-scoped permissions |
| Transformations | `masking_rules`, `tokenization_ref`, `redaction_ref` | Identify which copies still retain raw data |
| Lifecycle | `retention_policy_ref`, `deletion_trigger`, `deletion_targets` | Enforce storage limitation and deletion |
| Verification | `evidence_ref`, `last_reviewed`, `policy_version` | Re-review when systems change |

**Do not put real document numbers, tokens, or passwords into inventory metadata.** The inventory should describe **field types** and link to authorized sources. Synthetic data can be used in examples and tests.

### Illustrative YAML Record Template

The following governance example is not a standard configuration for a specific DLP/IAM product; values and system names are fabricated for illustration:

```yaml
asset_id: IDENTITY-SUPPORT-ATTACHMENT-01
asset_name: support-identity-verification-document
owner_team: customer-support-platform
activity_id: ACT-VERIFY-CASE-IDENTITY
source_system: customer-support-portal

data_subject_categories: [customers]
identity_categories:
  - identity_document_image
  - direct_identifier
  - portrait_image
  - extracted_identity_text
required_for_purpose:
  - fields_needed_for_verification
  - case_reference
prohibited_reuses:
  - advertising
  - general_model_training
  - unrelated_staff_monitoring

classification:
  level: RESTRICTED
  status: REVIEW_REQUIRED
  reason: "document_with_multiple_direct_identifiers"

processing:
  purpose: verify_case_request
  permitted_actions: [ingest, verify, masked_view, approved_delete]
  external_processor: "OCR-VENDOR-REVIEW-PENDING"
  subprocessor_review: required
  allowed_regions_ref: "REGION-POLICY-REVIEW-PENDING"

access:
  tenant_isolation: true
  assigned_case_required: true
  roles_for_original: [authorized_identity_reviewer]
  default_view: masked
  original_export: separate_approval_required
  audit_payload: forbidden

derived_assets:
  - ocr_text
  - preview_image
  - search_index_if_approved
  - cache
  - backups_per_policy

retention:
  policy_ref: "SUPPORT-IDENTITY-RETENTION"
  end_trigger: "case_resolution_subject_to_policy"
  deletion_targets:
    - original_attachment
    - extracted_text
    - preview
    - cache
    - index
    - processor_copies_per_agreement

review:
  owner_role: privacy-and-data-governance
  status: PENDING
  evidence_ref: null
```

Values like `REVIEW_REQUIRED`, `OCR-VENDOR-REVIEW-PENDING`, and `PENDING` signal that the record **does not yet qualify for approval**. Do not interpret `permitted_actions` or `original_export` as meaning the system actually enforces permissions; they must be tied to configuration, code, contract tests, and approval workflows. `retention.policy_ref` merely references a policy and does not imply a default number of days.

## 7. Data Map: From Collection to Derived Artifacts

An identity data field can travel through multiple flows. You must record **entry points**, **exit points**, **recipients**, **purpose**, **actual data types transmitted**, and any copies created. Commonly overlooked flows include logs, notification emails, backups, test environments, and AI tools.

```mermaid
flowchart LR
  USER["Customer"] -->|Form / scanned file| PORTAL["Intake Portal"]
  PORTAL -->|Original document| STORE["Protected Attachment Store"]
  PORTAL -->|Minimal ticket info| CASE["Ticket Service"]
  STORE -->|Only when approved| OCR["OCR Processor"]
  OCR -->|Extracted text| VERIFY["Verification Service"]
  VERIFY -->|Status| CASE
  CASE -->|Masked view| AGENT["Assigned Staff"]
  CASE -->|Minimal result| PARTNER["Authorized Recipient"]
  VERIFY -. "Audit metadata" .-> AUDIT["Audit / Monitoring"]
  STORE -. "Backup" .-> BACKUP["Recovery Storage"]
  CASE -->|Per retention| DELETE["Policy-based Deletion / Restriction"]
  STORE --> DELETE
  OCR --> DELETE
  AUDIT --> DELETE
  BACKUP --> DELETE
```

In the diagram, sending scans to OCR is a **data egress point** to another recipient, requiring verification of processor role, subprocessors, processing region, data usage policies, and retention/deletion practices. OCR output can also carry sensitivity similar to the source image. When only a "verified" result is needed, avoid exporting both the image and the identifying text.

A system may store `identity_document_image`, `ocr_text`, `portrait_crop`, `search_index`, and `case_summary` simultaneously. These assets must **link back to their provenance and labels**, so that permission revocation, policy changes, or deletion requests do not affect only the original copy.

## 8. Purpose Limitation: Defining Identity Data Processing Purposes

Before collecting or using identity data, define a **sufficiently specific purpose** and corresponding usage permissions.

| Activity | Identity Data Potentially Needed | Data to Avoid Without Clear Justification |
| --- | --- | --- |
| Account registration | Account identifier, contact channel needed for the service | Scanned ID documents just to create a basic account if not genuinely required |
| Sending order status notifications | Notification address and order code/status to display | Full profile, ID document numbers, support history |
| Verifying sensitive requests | Information used to match the right subject per procedure | Collecting a full data bundle when only a verified result is needed |
| Customer support | Ticket ID, minimal contact details, processing status | Original identity document at every support step |
| Service effectiveness analytics | Counts, ratios, aggregate metrics | Full lists of identifiers unnecessary for statistics |
| Marketing | Contact data within permitted scope, proper choices, and applicable conditions | Borrowing ID document/verification data or logs for targeting |
| Fraud detection | Signals assessed as necessary per policy/risk | Unlimited collection of all devices, locations, and identities without scope |
| Software testing | Synthetic data with sufficient structure and invariants for testing | Copying production data containing real identifiers merely for convenience |

A field may be necessary for **activity A** yet inappropriate for **activity B**. The fact that a user provided an email to receive transaction confirmations does not automatically permit using that email for marketing. Lawful/permissible processing conditions must be assessed against applicable regulations and real-world context.

**Never treat a client-supplied "purpose" as proof of authorization.** The system must bind purpose to an approved activity/workflow, role, assigned personnel, and execution conditions; requests for new purposes must go through review.

## 9. Data Minimization: Reducing the Right Data at Each Stage

The minimization principle requires **collecting, processing, using, sharing, and retaining only the data necessary for a defined, valid purpose**. Strong access controls cannot fully compensate for collecting a file or attribute that was unnecessary to begin with.

### Collection

- Design forms around the purpose and user group; request only genuinely needed fields.
- Where possible, **use verification outcomes** instead of persistently storing scanned ID documents.
- Do not demand document photos, voice recordings, or biometric info simply because an API supports file uploads.
- Restrict file size, format, file count, OCR target regions, and the scope of fields processed.
- Explain the purpose and sharing with processors in accordance with applicable conditions.

### Storage and Processing

- Separate contact data, verification records, and business data when doing so helps enforce access control.
- Prefer **references to the authoritative asset** rather than copying raw documents to every microservice.
- Protect mapping keys when using pseudonyms; do not assign the same permissions to mapping keys as to the pseudonymized table.
- Curb processes that automatically spawn lifecycle-less extractions, thumbnails, previews, and caches.
- Control temporary OCR/ASR data, search indexes, and error queues.

### Display, Export, and Sharing

- Use a **field allowlist** in the backend; do not return the entire profile and merely hide fields in the frontend.
- Display only what the task requires: e.g., verified status instead of the document number.
- Distinguish `read_masked` permissions from `read_original`, `download`, and `export_original`.
- For partners, send only the exact results/fields permitted by contract and purpose.
- Do not send full documents/CSVs to BI when only aggregate figures are needed.

### End of Purpose

- Define case-closure events and retention policies for each data type/copy.
- Delete temporary files, extractions, caches, processor copies, and derived artifacts per scope/obligations.
- Restrict data that must still be retained for other obligations; do not continue using it for the completed purpose.
- Record evidence of deletion operations and exceptions without copying raw identity data into the audit log.

## 10. Masking, Redaction, Pseudonymization, and Tokenization

These techniques **differ in their impact on source data**, so they cannot be substituted interchangeably.

| Technique | Practical Meaning | Illustrative Example | Key Limitations |
| --- | --- | --- | --- |
| **Masking** | Hiding part or all of a value on display | `***-***-1234` | The original may still exist in the backend, logs, or other responses |
| **Redaction** | Removing content from the **shared copy** | PDF with document number region and text layer permanently removed | Drawing a rectangle over a PDF is insufficient if text can still be copied |
| **Pseudonymization** | Replacing identifiers with codes while preserving controlled re-linkability | `customer_42` -> `PSEUDO-8F42` | Mapping table or other linkage paths remain, so it is not necessarily anonymous |
| **Tokenization** | Replacing values with tokens and storing mappings in a service/vault | Replacing ID number with a business token | Tokens and vaults require access control, purpose checks, and retention |
| **Hashing** | Converting data into a one-way digest when properly implemented | `HMAC(identity, secret_key)` | Low-entropy data hashes can be guessed; hashing does not automatically anonymize |
| **Aggregation** | Summarizing data into group metrics | Ticket count per week | Small groups or combining multiple statistics can still cause inference |

### When Should Each Technique Be Used?

- **Support staff viewing a case:** usually only need masking or a data-reduced verification result; the source system must still protect the original.
- **Sending documents to a recipient who does not need the document number:** produce a **true redacted copy**, inspect hidden layers, and share the export only after approval.
- **Analyzing customer trends while limiting direct identifiers:** consider pseudonyms and control the mapping table; evaluate whether long-term linkage is truly necessary.
- **Matching values across multiple sources without spreading raw identifiers:** tokenization or suitable privacy-preserving matching can reduce exposure, though linkage risks and usage permissions must still be analyzed.
- **Test data:** prefer generating completely synthetic data; masking a few fields does not automatically guarantee a production copy has become synthetic or anonymous.

Do not use **encryption** as a substitute for minimization. Encrypted data is still decrypted at the point of use, and a recipient with decryption rights can still receive data beyond the intended purpose. Both the **data path** and the recipients/lifecycle must be protected.

## 11. Asset-, Action-, and Purpose-Based Access Control

A `RESTRICTED` label or the "identity data" category is merely an input attribute. Access control must evaluate **who, which asset, which action, in what context, and for what purpose**.

```text
Decision = Policy(
    subject, resource, classification,
    action, relationship, tenant,
    approved_purpose, context
)
```

Example for a ticket's ID document photo:

| Subject/Action | Illustrative Decision | Rationale |
| --- | --- | --- |
| Assigned staff viewing verification status | `ALLOW` | Status is needed for the workflow, matching ticket/tenant |
| Assigned staff viewing masked identifier fields | `ALLOW_MASKED` if workflow permits | Shows only necessary parts |
| Staff with same role but unassigned to the ticket reading the image | `DENY` | Lacks business relationship |
| Identity reviewer authorized to view original | Conditional `ALLOW` | May require step-up authentication and valid workflow purpose |
| User authorized for masked view downloading original file from object URL | `DENY` | Masked view permission does not grant original download permission |
| BI job exporting scanned documents to an aggregate report | `DENY` | Data unnecessary for statistical purpose |
| AI service sending images externally via an unapproved integration | `DENY/REVIEW` | Recipient, purpose, controls, and retention unverified |

This is an example policy; specific permissions and conditions must be defined by an authoritative owner. **Checks must be enforced in the backend, at data-serving endpoints, and at export points**, not merely by hiding UI buttons. When issuing temporary URLs for assets, limit scope, expiration, recipient, and revocation capability per policy.

### Pseudocode for an Identity Data View API

```python
# Pseudocode: illustrates check ordering, not production code.
def get_identity_view(subject, case_id, requested_view, purpose):
    case = cases.load_authoritative(case_id)
    if case is None or not subject.authenticated:
        return "DENY"

    if subject.tenant_id != case.tenant_id:
        return "DENY"

    if not purpose_registry.is_allowed(case.activity_id, purpose):
        return "DENY"

    if not case_assignments.has_valid_relationship(subject.id, case_id):
        return "DENY"

    asset = identity_assets.load_metadata(case.identity_asset_id)
    if asset is None or asset.classification_status != "CLASSIFIED":
        return "REVIEW_REQUIRED"

    if requested_view == "masked":
        if access_policy.allows(subject, asset, "read_masked", purpose):
            return identity_service.make_masked_view(asset)
        return "DENY"

    if requested_view == "original":
        if access_policy.allows(subject, asset, "read_original", purpose):
            return identity_service.fetch_authorized_original(asset)
        return "DENY"

    return "DENY"
```

In a real implementation, you must also handle permission changes during processing, response limits, IDOR/BOLA prevention, audit metadata, cross-user cache prevention, and safe error handling. A `purpose` field sent by the client must be validated against the **actual workflow**; never let clients self-assert a valid purpose to bypass policy.

## 12. Retention and Lifecycle Deletion for Identity Data

Identity data should not be kept forever simply because "it might be useful later." Retention duration depends on **purpose, valid obligations, risk, and approved policy**, rather than being inferred from a single label.

A retention record should specify:

1. **Activity/purpose:** why the data is collected and used.
2. **Trigger event:** request receipt, verification completion, ticket closure, or another defined milestone.
3. **Data types:** ID numbers, original files, verification outcomes, OCR text, audit metadata, token mappings, etc.
4. **Duration/conditions:** references to approved policies and permitted exceptions; avoid picking arbitrary day counts.
5. **Destinations and derived copies:** APIs, SaaS, object storage, backups, caches, search indexes, logs, and device exports.
6. **Responsibilities:** data owner, processor, subprocessor, deletion operator, and verifier.
7. **Evidence:** execution jobs, outcomes, exceptions, technical constraints, and re-verification schedules.

### Illustrative Deletion Flow Graph

```mermaid
flowchart TD
  A["Policy-based data termination/deletion request"] --> B["Identify related assets and activities"]
  B --> C["Check retention obligations / valid exceptions"]
  C --> D["Delete or restrict original copy"]
  D --> E["OCR, previews, summaries, caches, search indexes"]
  D --> F["Processor/subprocessor copies"]
  D --> G["Logs and backups per separate rules"]
  E --> H["Verify results and trace execution"]
  F --> H
  G --> H
  H --> I["Close request within verified scope"]
```

If backups do not support immediate per-record deletion, accurately document **the executed deletion scope, periodic backup expiration policy, access controls, and post-restore reconciliation procedures**. Never promise "all copies deleted" when data still persists under approved exceptions or technical constraints.

**Accidental deletion of identity mappings** can cause the system to lose legitimate reconciliation capability. Therefore, understand key relationships, transactions, and active obligations before designing deletion; minimization is justified reduction of redundancy, not randomly deleting rarely displayed fields.

## 13. Logs, Backups, Tests, and Copies: Where Identity Data Is Easily Overlooked

### Logs and Telemetry

Identity data can leak into:

- URL paths/queries, request bodies, responses, headers, cookies, or access tokens.
- Exception messages, stack traces, and HTTP client debug logs.
- Analytics events, trace attributes, crash reports, or session replays.
- Retry/dead-letter queues, error dumps, and temporary diagnostic files.

Prefer logging **correlation IDs, action types, statuses, timestamps, error codes, and policy decisions**. If a correlation identifier is needed, consider pseudonyms with managed keys/mapping paths; never use raw ID document numbers as log keys. Filters must be placed **before data reaches the collector**, since masking data in a monitoring UI does not remove raw data already ingested.

### Backup and Restore

Backups containing original records or mapping tables are also assets requiring classification. Restore, export, and sharing permissions must be restricted by duty, encrypted, and appropriately tested for recovery. When data is deleted, prevent restores from reintroducing deleted or restricted records into production without applying relevant remediation steps.

### Testing Environments

To test identity functionality, generate **synthetic identities, synthetic ID numbers in system-supported formats, mock documents, and illustration photos not belonging to real people**. Do not take a production dataset and merely replace display names if emails, addresses, transaction histories, metadata, and mapping tables can still link back to individuals.

If an exceptional case requires using real data, separately evaluate purpose, permissions, transformation level, recipients, lifespan, logs, backups, and re-identification risk; never assume staging is an internal perimeter equally secure as production.

### Processors and Subprocessors

OCR services, document verification providers, email senders, analytics, monitoring, and storage vendors may receive identity data within specific activities. Record **actual data types received, purpose, processing location, support staff access, subprocessors, retention, deletion/return, and evidence**. If a provider uses data for its own purposes, its role and legal conditions for that activity must be evaluated rather than assumed to be purely a processor.

## 14. Identity Data in AI, OCR, and RAG

Identity documents can flow from image to OCR text, from text to embeddings, and then to search chunks or summaries. These derived artifacts can still disclose identities. Transforming data into vectors or summaries **does not equal anonymization**.

### Essential Control Points

1. **Before calling the model/provider:** verify approved activity and purpose, source access rights, labels, and recipients; strip unnecessary data and access secrets.
2. **In the request:** send only the pages/fields needed for processing, apply redaction where feasible without breaking the task, and never load the entire identity repository into context.
3. **At the provider:** verify terms for input/output usage, retention, subprocessors, processing locations, and training/logging options.
4. **When creating derivations:** preserve `source_asset_id`, `classification`, `tenant_id`, permissions, purpose, and version/retention metadata on chunks/summaries as needed.
5. **At retrieval:** filter document permissions before injecting chunks into prompts; do not rely on prompt instructions like "do not disclose."
6. **When the source changes or is deleted:** update/delete related derived artifacts and caches per policy.

### Illustrative Scenario

A support agent asks a chatbot: "Has case `CASE-123` been verified?" If the agent belongs to the correct tenant and is assigned to the case, the system may return the **verification status**. There is no need to inject the full name, document photo, and OCR text into the prompt when those fields do not serve the question.

If another employee without access to `CASE-123` asks the same question, the chatbot must deny or avoid disclosing out-of-scope information, even when vector search finds an exact match. If a chunk contains identifying information yet lacks permission metadata, restrict retrieval and route it for review rather than assuming access is allowed.

### Data Combination Risk in Analytical Models

Combining multiple signals such as location, timestamp, access frequency, and device ID can reconstruct a person's movements or behavior. A model can generate predictions about an individual even when inputs lack a name. When establishing a new analytical activity, review **re-identification or inference risk**, usage scope, data subject rights, and impact assessment requirements where applicable.

## 15. Identity Data Classification and Control Workflow

A pipeline can be organized into the following steps:

```mermaid
flowchart TD
  A["Inventory sources and purposes"] --> B["Detect identity data types"]
  B --> C["Assess linkability, context, and impact"]
  C --> D{"Sufficient confidence to label?"}
  D -- "No" --> E["REVIEW_REQUIRED, restrict access"]
  D -- "Yes" --> F["Record labels and provenance"]
  E --> F
  F --> G["Attach policy by purpose, action, tenant, role"]
  G --> H["Minimize data, mask/redact before egress"]
  H --> I["Attach retention, copies, and deletion paths"]
  I --> J["Audit, test, review on change"]
```

**Note:** the path from `REVIEW_REQUIRED` to labeling must go through review by an authorized person/mechanism with sufficient evidence. The simplified diagram does not imply the system automatically approves unverified data.

### Re-review Triggers

- Adding `phone`, `national_id`, selfie photos, or IDs from a new provider.
- Using emails/tickets for marketing or a purpose different from collection.
- Enabling CSV exports, adding event consumers, or deploying analytics SDKs or AI.
- Changing verification systems, OCR providers, subprocessors, or storage/processing regions.
- Changing pseudonym/token generation, mapping storage locations, or user permissions.
- Changing retention, backups, test environments, or discovering identity data in logs.
- A dataset previously considered anonymized can now be linked with a new source.

Every change requires assessing impact on **labels, permissions, minimal data, recipients, and lifecycle**. Do not wait for an audit cycle to fix a data flow that has exceeded its scope.

## 16. Testing with Synthetic Identity Data

Create a test suite covering synthetic information, malformed inputs, structured/unstructured data, multi-sensitivity documents, and indirect linkage cases.

| Scenario | Expected Result |
| --- | --- |
| Customer table containing name, email, contact number, and profile code | Identify identity data category, attach owner, purpose, permissions, and retention |
| Only `user_id` present while internal mapping table exists | Assess linkability; do not declare data anonymous |
| API returns full `customer` while UI only needs status | Backend field allowlist strips extra fields; contract test catches drift |
| Assigned staff views masked copy | `ALLOW_MASKED` per policy; no raw exposure in other responses |
| Same person attempts to download original document photo without export permission | `DENY`, including via direct object URL |
| User with matching role but in another tenant | `DENY` by tenant/case relationship |
| Scanned PDF with sensitive text layer beneath masking rectangle | Redaction test detects recoverable text |
| OCR errors or unparseable document | `REVIEW_REQUIRED`, do not auto-assign low sensitivity |
| Logs containing mock tokens and request bodies | Sanitizer strips secrets and excess identifiers before monitoring |
| Event only needs status yet sends document number | Payload/schema check blocks or strips unnecessary fields |
| Test copy replaces names yet retains exact mapping table | Detect re-identification risk; require synthetic data/appropriate controls |
| RAG retrieves chunks from out-of-scope cases | Chunks excluded from prompt, answer, and citations |
| Original deleted while OCR text remains in cache/index | Lifecycle test detects mismatch and processes derived artifacts |
| New processor receives identity data before approval | Egress flow blocked/held for review per policy |
| Using contact identifiers for a new purpose | Requires separate purpose and processing condition assessment before launch |

The test suite must include **positive tests** to ensure legitimate business workflows still function: sending notifications to the right recipient with minimal fields, verifying cases for authorized personnel, or exporting aggregate figures without exposing individuals. Testing only denied paths is insufficient to assess operational quality.

### Policy Quality Metrics

- Percentage of identity data assets with owner, data category, label, purpose, and retention.
- Percentage of export/API/log flows enforcing minimization and resource/action authorization.
- Number of redundant fields removed from responses, events, and reports after review.
- Percentage of assets linked to OCR copies, indexes, backups, processors, and deletion paths.
- Number of incidents detecting identity data/secrets in logs or test environments.
- Resolution time for `REVIEW_REQUIRED` items and policy updates when schemas or vendors change.
- Detector precision/recall by source and language; pay special attention to missed sensitive fields.

Do not optimize a single aggregate metric. For example, a detector achieving high accuracy on a corpus mostly made of public documents may still miss an alarming proportion of scanned ID documents.

## 17. Common Pitfalls

1. **Searching only for names or document numbers in one table:** overlooking user IDs, cookies, device IDs, mapping tables, OCR, logs, and derived data.
2. **Calling any name-replaced dataset anonymous:** pseudonyms can still be re-linked or combined with external sources.
3. **Conflating identifiers with credentials:** exposing session tokens under the assumption they are just IDs, or treating every user ID as a secret without considering function.
4. **Classifying by column name without context:** a digit string resembling an ID number might be a pseudonym; real data may reside in free-text sentences.
5. **Collecting ID documents simply because it is possible:** failing to justify why a scan is needed when a verification status suffices.
6. **Masking in the frontend:** APIs, logs, caches, or download endpoints still return the original data.
7. **Redacting with black rectangles:** text layers, comments, metadata, or embedded images still contain the information meant to be removed.
8. **Copying production to test:** replacing display names while keeping emails, addresses, and mapping tables can still identify people.
9. **Using identity data for new purposes without review:** read access for support does not automatically permit marketing or training.
10. **Ignoring copies:** scanned documents are deleted while OCR text, thumbnails, chunks, logs, or backups remain.
11. **Believing encryption solves everything:** data sent over valid TLS to the wrong recipient or beyond purpose remains an issue.
12. **Inferring retention solely from labels:** sensitive data requires strong protection, but storage duration must follow purpose/obligations.
13. **Letting users self-declare labels/tenants/purposes:** attackers can send forged metadata if the server does not verify it.
14. **Failing to verify mapping updates and deletions:** identifier keys and pseudonyms can outlive their purpose, creating unintended re-linkage capability.

## 18. Comprehensive Practice Exercise

A company operates a support portal with the following assets:

- **A — `account_id` and customer email:** used to authenticate accounts and communicate during ticket handling.
- **B — Identity document photos:** collected only when matching is required for certain sensitive requests.
- **C — OCR output:** generated by an external service, containing names and document numbers in text form.
- **D — Analytics events:** storing `user_id`, device ID, timestamp, viewed page, and action.
- **E — Support dashboard:** managers only need counts of resolved tickets.
- **F — Error logs and staging copy:** currently contain request bodies, tokens, and partial customer data.
- **G — RAG index:** stores ticket summary chunks without labels or tenant metadata.

**Tasks:**

1. Classify each asset by identity data category and linkage/takeover risk; explain why fields without personal names still require assessment.
2. Identify the activity, purpose, data owner, ingress/egress points, and relevant recipients; state which fields do not need to flow to dashboard E.
3. Propose where to place masking/redaction, original-read authorization, export controls, log controls, and test data policies.
4. Design the handling flow when B reaches end-of-need: data types, processor, OCR text, previews, caches, RAG, backups, and evidence.
5. Construct two allowed tests and four deny/failure-detection tests.

### Suggested Solution

| Asset | Assessment | Priority Controls |
| --- | --- | --- |
| **A** | Email is contact info; `account_id` can link to an individual | Use only within approved workflows; authorize by tenant and relationship |
| **B** | ID document carries multiple sensitive fields and impersonation risk | Collect only when needed; restrict original access, mask for support staff, clear retention |
| **C** | OCR can retain sensitivity similar to B | Govern processor/subprocessor, permissions, storage locations, logs, and output deletion |
| **D** | IDs and timestamps can link behavior; risk rises when joined with account tables | Limit event fields, analytics purpose, retention, and re-identification risk |
| **E** | Dashboard needs counts, not raw records | Export aggregate figures; avoid sharing detailed identifiers |
| **F** | Tokens enable takeover, bodies hold identity data; staging has broad access | Block raw payloads from logs, remediate existing logs, prefer synthetic data for test |
| **G** | Chunks/summaries can still contain identity data or infer individuals | Attach source, label, tenant, permissions, and deletion/reindex mechanisms |

**Positive tests:** assigned staff views status and masked view for the right ticket; BI receives aggregate metrics with identifiers stripped per policy. **Negative tests:** staff from another tenant accesses B; user with masked-only permission downloads raw B; logs receive tokens/raw requests; RAG returns chunks from out-of-scope tickets. Additional tests can check PDF redaction with a text layer and deletion of C/G after deleting B.

When processing deletion of B, do not assume every copy vanishes immediately. Apply policy to the original file, OCR, logs, caches, indexes, backups, and processors within feasible scope and valid obligations, recording execution status alongside technical constraints.

## Key Takeaways

**Identity data is information that can directly or indirectly identify, contact, verify, or link a person to an account, profile, or behavior.** Consider re-identification potential, credential takeover risks, and derived data rather than looking only for names or document numbers. An effective policy always combines **clear purpose, minimal data, contextual classification, action-based permissions, proper masking/redaction, recipient controls, retention, and copy deletion**. Inventory and data maps must cover sources, OCR, logs, backups, tests, processors, and AI/RAG to protect identity data across its entire lifecycle.
