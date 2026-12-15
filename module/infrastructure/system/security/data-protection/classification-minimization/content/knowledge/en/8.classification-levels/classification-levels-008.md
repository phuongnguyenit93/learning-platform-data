# Regulated data

In the **Classification Levels** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **regulated data** is data whose collection, use, storage, access, transmission, disclosure, retention, or deletion is subject to **specific requirements from laws, sector-specific regulations, standards/obligation frameworks binding on the organization, or contractual commitments**. An organization cannot merely ask whether data is "sensitive or not"; it must also determine **which rules apply, to which activities, which party is accountable, and which systems enforce them**.

For example, a buyer's phone number may fall under personal data laws; payment card details may fall under PCI DSS if the organization stores, processes, or transmits cardholder data in an applicable environment; health records at a US HIPAA-covered entity carry different obligations than health info in a non-HIPAA app. The "regulated" label therefore depends on **data type, participating entities, processing activities, jurisdictions, and actual scope of obligations**.

In this lesson, "regulated" is used in a broad governance sense, encompassing both statutory obligations and applicable industry/contractual obligations. Always **cite the exact obligation source** so an industry standard is not mislabeled as a law, or one country's rules blindly applied to all data.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **regulated data**, **sensitive data**, **personal data**, and **confidential data**.
2. Determine why a data asset falls inside or outside the scope of specific requirements.
3. Attach obligation attributes alongside internal labels while evaluating impact on **confidentiality (C)**, **integrity (I)**, and **availability (A)**.
4. Design inventory records capturing obligation source, basis, accountable owners, purposes, and recipients.
5. Minimize regulated data across collection, usage, masking, tokenization, reporting, and sharing.
6. Manage retention, deletion, logs, copies, backups, test environments, and access permissions.
7. Build review workflows when regulations, processing roles, or system architectures change.
8. Produce control evidence for inspections and accountability.

## 2. Regulated data is not a single sensitivity label

Some organizations maintain internal labels like **Public, Internal, Confidential, Restricted**. These are usually impact and handling tiers. By contrast, **regulated** is an attribute concerning **applicable obligations and conditions**, and can appear at any level.

| Attribute | Answers the question | Example |
|---|---|---|
| **Sensitivity / Impact level** | What are the consequences if leaked, altered, or unavailable? | Confidentiality impact T2 and Integrity impact T3 |
| **Regulatory / obligation tag** | Which specific rule or commitment applies to the data and activity? | Personal data law; PCI DSS if in scope |
| **Data category** | What group does the data belong to? | Identity, health, payment transactions, HR records |
| **Handling policy** | How must it be collected, accessed, shared, retained, and deleted? | Field limits, role-based access, backup protection, basis-driven retention |
| **Processing purpose** | What outcome is the data processed to achieve? | Order delivery, payment, support verification |
| **Legal / contractual role** | Does the org determine purposes or act on instructions? | Specific role under applicable law and contract |

**A data record can simultaneously be "Confidential" and carry "Personal data—VN"; a public report can have low confidentiality impact yet still carry accuracy, release-control, or record-keeping requirements.** Never equate "regulated" with always "T3," nor assume a "Public" label removes all obligations.

Examples:

- A single customer's personal data must still follow applicable rules even if only one employee has read access.
- A personal profile partially published with consent does not turn the entire underlying record into public data.
- An aggregated dataset assessed to no longer identify individuals may have different obligations than raw source data, yet must retain evidence of transformation and reverse-inference checks.
- A commercial contract may be highly confidential without containing specially regulated personal data.

### 2.1. Why a single classification column is insufficient

Suppose a customers table has **classification: confidential**. That field does not reveal:

- How many obligation types apply?
- Which jurisdiction do data subjects belong to?
- Is the company determining the purpose or processing on instructions?
- May the data be used for marketing?
- Who are the recipients, and can it be forwarded to subprocessors?
- Based on which milestone must records be kept, and when must they be deleted?
- Which production, log, backup, test, and connected systems process the data?

Therefore, pair **impact labels** with **obligation tags, purposes, and lifecycle metadata**. Tags must lead to testable controls, not merely decorate a data catalog.

## 3. Obligation sources that can make data regulated

Regulated data is a scope-driven operational concept. One data group can be subject to multiple obligation sources simultaneously.

| Obligation source | Example to verify | What not to assume automatically |
|---|---|---|
| **Personal data protection laws** | Data tied or linkable to an individual in processing covered by the law | Every country shares identical sensitive categories and processing conditions |
| **Sector regulations** | Obligations for medical, banking, telecom, or specialized records | Sector name alone suffices to deduce applicable clauses |
| **Rules for specially controlled info** | State secrets, export-controlled info, or public records under statutory scope | Arbitrary equivalence between "regulated" and statutory secrecy tiers |
| **Industry standards or compliance programs** | PCI DSS for card account data within scope | PCI DSS is statutory law in every country |
| **Contracts and processing addenda** | Clauses limiting purpose, storage location, subprocessors, deletion/return | Having a contract grants permission to collect any field |
| **Approved internal policies** | Requirements protecting payroll or identity records in systems | Internal policy creates new statutory obligations |

Classification bases must record the **authoritative source and specific version**. Do not infer obligations from file names like *patient.csv* or *card_data*. Similarly named datasets may belong to different entities, systems, and jurisdictions.

### 3.1. Example in Vietnam

**Personal Data Protection Law No. 91/2025/QH15**, effective **01/01/2026**, together with **Decree No. 356/2025/ND-CP**, effective the same date, are sources to examine for in-scope activities in Vietnam. When assigning a regulated tag, verify full scope, definitions, data types, activities, rights, and corresponding responsibilities.

Do not treat the legal term "sensitive personal data" as a mirror of an internal "Restricted" label. **A legally defined term must follow the exact definitions and conditions of that law**; C/I/A severity is a separate assessment.

For assets operating across multiple places, verify regulations effective **at the time of assessment** and transitional rules if any. Never treat prior classifications as permanently fixed defaults.

### 3.2. Example for GDPR

In activities falling within **EU GDPR** scope:

- Article 5 sets principles regarding lawfulness, purpose limitation, minimization, accuracy, storage limitation, security, and accountability.
- Article 6 specifies lawful bases for processing personal data within regulatory scope.
- Article 9 governs **special categories of personal data** and suitable processing conditions; Article 9 does not apply identically to every name or email field.
- Article 28 addresses controller–processor relationships and processing contracts/instructions.
- Article 32 addresses security of processing, applying a risk-based approach.

These items serve only to illustrate governance questions; they do not imply every organization processing personal data falls under GDPR.

### 3.3. Example for HIPAA

**US HIPAA** has health information protection rules applying to **covered entities** and **business associates** within defined scope. Not every app collecting health data is automatically a covered entity or business associate.

Thus, when a table holds diagnoses or medical appointments, the right question is **who processes it, for whom, in what relationship, and under what conditions**, before concluding HIPAA scope and PHI (protected health information) obligations.

### 3.4. Example for PCI DSS

**PCI DSS** is a payment card industry security standard whose applicability is defined by environment and relevant requirements—**not a personal data statute**. When an organization stores, processes, or transmits card account data within scope, relevant requirements may cover protection, access control, testing, and data minimization.

The PCI Security Standards Council notes that PCI DSS **does not mandate a single universal minimum/maximum retention period** for cardholder data; retention policies must be limited by legal, regulatory, or business requirements. **Sensitive authentication data** in scope is prohibited from storage after authorization under PCI DSS, even if encrypted, subject to applicable standard conditions. Check data types and transaction stages rather than conflating all payment data with post-authorization prohibited items.

## 4. Distinguishing groups commonly lumped together as regulated

| Group | Identification question | Example | Note |
|---|---|---|---|
| **Personal data** | Does it identify or enable identifying a person under applicable law? | Name combined with address and order ID | Pseudonyms or indirect identifiers still need assessment |
| **Sensitive / special personal data** | Does it fall under a category specially defined by relevant law? | Certain health or biometric information | Categories and conditions vary by law |
| **Payment account data** | Does it belong to card account data in card program scope? | PAN and card data per relevant definitions | Distinguish cardholder data from sensitive authentication data |
| **Health-related data** | Is the org/processing within healthcare obligation scope? | Treatment records, lab results | Do not auto-assign HIPAA to every fitness/health app |
| **Employment data** | Do labor, privacy, or record-keeping obligations apply? | Payroll, applicant files | Keep only needed portions for valid purposes |
| **Financial / regulated sector records** | Do industry-specific and entity obligations apply? | Transaction records, reconciliation vouchers | Obligation source and durations must be verified |
| **Government / restricted records** | Are there statutory rules on secrecy tiers, handling, and disclosure? | Records validly designated under state secrecy regimes | Do not choose secrecy tiers from commercial labels |
| **Contractually restricted data** | Are there confidentiality commitments and use/sharing limits? | Partner data received under NDA/agreement | Not automatically identical to personal data obligations |

**A single field can belong to multiple groups.** For example, personal info inside a payment flow may carry a personal data tag while also falling within card processing scope if the data itself meets the corresponding definitions. Never collapse tags into one word "regulated" and lose distinct handling rules.

## 5. Two-axis classification: impact and obligation

Organizations should design a model with:

- **Axis A — Impact classification:** evaluate C/I/A and internal labels such as Public, Internal, Confidential, Restricted.
- **Axis B — Obligation classification:** tags with verified sources, applicability conditions, purposes, recipients, and handling requirements.

An illustrative matrix:

| Asset | Illustrative C/I/A levels | Obligation tags | Derived handling approach |
|---|---|---|---|
| Public policy page | Low C, significant I, A per need | Publication/version rules | Broad read, restrict edits, retain approved versions |
| Single customer delivery profile | Significant C, significant I | Personal data if under applicable law | Limit fields, purpose, permissions, and duration |
| Multi-year customer data store | Very high C due to scale, high I | Multiple obligations by content type | Partition, reduce exports, control copies |
| PAN in PCI DSS-scoped payment environment | High C; I per workflow | PCI DSS + other duties if applicable | Assess scope, storage protection, retention, and deletion |
| Treatment records at a HIPAA entity | High C, potentially very high I | HIPAA/PHI, plus others if applicable | Role-based access, sharing conditions, auditing |
| Login token | Very high C and I | System security, potentially personal data | Never log, limit TTL, secure secret storage |

The levels above serve only to **explain the analytical method**, not provide automatic rulings for every organization. Data of the same type can shift impact when aggregated in bulk, joined with other sources, or used as inputs to high-consequence decisions.

### 5.1. Control application rule

A practical formula:

> **Handling requirements = C/I/A impact controls + active mandatory obligations + purpose and sharing conditions.**

Never lower requirements simply because one axis is low. For instance, a validly published financial report may carry low confidentiality yet require strong integrity controls and version trails; an encrypted copy of personal data must still satisfy applicable obligations throughout its lifetime.

If multiple applicable obligations appear to conflict, never arbitrarily pick the "easiest rule." Document the conflict and escalate to competent authority; separate data/purposes if needed and apply interim safeguards per policy.

## 6. Questions to determine regulated status

Evaluating an asset requires examining context rather than relying purely on keyword matching.

1. **Who is the organization?** Operating model, customers, receiving entities, and actual legal roles?
2. **Whose data / where from?** Users, employees, partners, or a public source?
3. **What is the content?** Identifiers, health, payments, sector secrets, protected records?
4. **Where is it processed?** Country/region, production systems, cloud, third parties?
5. **What is the actual purpose?** Order fulfillment, clinical care, reconciliation, marketing, analytics?
6. **What are the specific operations?** Collection, retrieval, transfer, storage, transformation, disclosure, or deletion?
7. **Which obligation sources may apply?** Which statutes, industry requirements, or contracts?
8. **Are there exceptions or special conditions?** Roles, data types, transaction stages, recipient scope?
9. **Who verifies and approves?** Data owner, Legal/Privacy, Security, compliance, or authorized leads?
10. **How will systems enforce and prove it?** Permissions, fields, logs, retention, deletion, backups?

When information is insufficient, assign **pending_review** status with proportional interim controls. Never mark data "non-regulated" merely because the app omits full names or engineering has not yet located a legal clause.

### 6.1. Common confusion scenarios

A developer argues: "The `customer_id` field is just a random string, so it is not personal data." Yet the support service can use `customer_id` to look up the identifiable profile. Evaluate linkability and access rights **in the real ecosystem**, not by looking at one field value in isolation.

Similarly, a lab test table with names replaced by random codes can still be individual-linked data if a mapping table exists or identities can be inferred from other attributes. Tokenization or pseudonymization does not automatically remove obligations.

## 7. Workflow for labeling regulated data

~~~mermaid
flowchart TD
    A["Inventory assets, fields, and copies"] --> B["Identify purposes, subjects, participants"]
    B --> C["Check scope of laws, sector rules, contracts"]
    C --> D{"Sufficient basis to decide?"}
    D -->|Not yet| E["Pending review + suitable interim protection"]
    E --> B
    D -->|Yes| F["Record obligation tags + source + applicability conditions"]
    F --> G["Assess C, I, A impacts"]
    G --> H["Build handling policy and technical controls"]
    H --> I["Verify APIs, logs, copies, retention, deletion"]
    I --> J["Approve, record evidence, review on change"]
    J --> B
~~~

**Step 1 — Inventory assets and lineage.** Do not stop at primary tables. Document APIs, exports, ETL, caches, search indexes, topics, logs, backups, snapshots, testing, and recipient data.

**Step 2 — Define purposes and roles.** The same content may be processed across different activities, so distinguish activities rather than slapping one blanket legal label across the whole enterprise.

**Step 3 — Determine obligations.** Competent roles check scope, definitions, conditions, effective dates, exceptions, and contractual terms. Record the specific clause or authoritative legal document backing the decision.

**Step 4 — Attach multiple attributes.** Store a list of tags instead of a single value. Each tag should hold **source, verification status, applicability rationale, reviewing owner, and review date**.

**Step 5 — Assess impact.** C/I/A severity must not be guessed solely from tag names. Re-assess when data is aggregated at scale or used for major decisions.

**Step 6 — Translate into handling policy.** Rules for collection, access, sharing, masking, retention, deletion, and evidence must bind to systems.

**Step 7 — Verify in reality.** Confirm safeguards are configured and working via audits, API tests, job checks, and backup/restore tests.

## 8. Metadata for regulated data in the data inventory

A record should allow others to trace the decision without guessing.

| Metadata field | Meaning |
|---|---|
| **asset_id / version** | Governed asset and version |
| **field_categories** | Data types, granularity, scale |
| **processing_activities** | Purposes and data operations |
| **data_subjects** | Categories of individuals if relevant |
| **legal_jurisdictions** | Regions/statutes requiring verification |
| **obligation_tags** | List of obligations, sources, and status |
| **classification_C_I_A** | Separate impacts on confidentiality, integrity, availability |
| **owner / custodian** | Business decision-maker and implementing team |
| **source / stores / lineage** | Origin, storage locations, and sharing points |
| **sharing_constraints** | Recipients, fields, purposes, permissions |
| **retention_policy** | Trigger, duration, holds, and expiry action |
| **handling_controls** | Masking, encryption, authorization, auditing, testing |
| **review / evidence** | Reviewer, effective date, evidence |

Never enter **actual regulated data values** into the catalog merely to describe them. Use field names, categories, and asset IDs; for legal or contractual evidence, store references to an access-controlled document repository.

### 8.1. What if one table holds multiple data types?

An `orders` table may hold order IDs, customer emails, payment amounts, delivery notes, and a risk score. A table-level regulatory tag serves as a helpful warning, yet proper policy enforcement requires identifying **which fields or field groups** carry which conditions.

Suggestions:

- Tag at field granularity when usage and requirements differ.
- Protect the table or export commensurate with the most sensitive field accessible to the recipient.
- Build views/APIs limiting fields by task.
- Re-evaluate derived data; aggregation/transformation does not automatically make output non-regulated.
- Record which flows received regulated fields and who acts as custodian for copies.

## 9. Handling rules by label: an illustrative matrix

In practice, obligations vary widely. The following table illustrates a **policy overlay structure** to help learners see how requirements combine:

| Activity | Standard internal data | Regulated data under applicable conditions |
|---|---|---|
| Collection | Sufficient for purpose only | Verify basis/conditions; restrict mandatory fields |
| Labeling | C/I/A and sensitivity | C/I/A + obligation tags, scope, and approver |
| Access | Task-based RBAC | Check permissions by purpose/role/record; monitor access as required |
| Display | Only info needed for task | Appropriate masking or redaction; limit data in APIs |
| Sharing | Approved recipients | Check sharing basis, vendor terms, storage region, and downstream |
| Logs | Avoid secrets and unneeded payloads | Block excess regulated data; appropriate retention/auditing |
| Test data | May use mock versions | Prefer synthetic/mock data; review real-data exceptions |
| Backups | Protect permissions/keys/restores | Align impact and obligations to content; define expiration schedules |
| Retention | Per purpose and policy | Per purpose + verified basis/exceptions, with evidence |
| Deletion | Delete per scope and schedule | Handle copies, late events, recipients, and legal holds |

**Never treat this table as a checklist sufficient for statutory compliance.** Every tag must map to actual requirements and approvers. For instance, PCI DSS imposes specific rules on sensitive authentication data; an internal "retain 30 days" policy cannot legitimize storing data prohibited after authorization within scope.

## 10. Minimization: the primary control for regulated data

For specially regulated data, **not collecting** unnecessary info is usually more effective than trying to encrypt everything collected. Minimization must span the entire lifecycle:

1. **Before collection:** justify purpose and conditions; omit "might need later" fields from forms.
2. **At intake:** validate field lists; reject unexpected payloads where appropriate.
3. **Inside applications:** service accounts read only task-scoped fields and records.
4. **At sharing APIs:** allowlist data per consumer; limit bulk retrieval.
5. **In pipelines:** filter before forwarding to analytics stores or vendors.
6. **In long-term storage:** separate minimal vouchers from temporary details; set distinct expiry triggers.
7. **When purpose ends:** revoke access, delete, or transform per actual legal basis.

For example, a product-group revenue analytics service can use daily order counts and total amounts; it does not need buyer names, phone numbers, or addresses merely to generate reports.

### 10.1. Reducing across columns, rows, frequency, and duration

| Minimization dimension | Question | Example measure |
|---|---|---|
| Columns | Are birthdate or exact address needed? | Drop field or pass age-group confirmation |
| Rows | Are all customers needed? | Only orders belonging to permitted tenant/partner |
| Granularity | Are individuals needed, or only totals? | Aggregate and check reverse-inference risk |
| Frequency | Must every profile be resent hourly? | Send change events with minimal data |
| Duration | Must it stay after the task finishes? | TTL, restricted archive, or trigger-based deletion |
| Recipients | Which party genuinely needs this field? | Separate scopes for services and partners |

A transformation can lower risk yet still require evaluating outputs in context. Never assume dropping names makes data anonymous.

## 11. Masking, tokenization, pseudonymization, and anonymization

These techniques have distinct effects and do not automatically waive obligations:

| Measure | Characteristics | Limitations to understand |
|---|---|---|
| **Masking** | Hides part of a value in UI or responses | Original data persists; protect APIs, sources, and exports |
| **Redaction** | Removes or replaces info unneeded for display/sending | Check raw copies in logs/queues and metadata |
| **Tokenization** | Swaps values for tokens mapped in a controlled system | Mapping store and detokenization rights become protection targets |
| **Pseudonymization** | Replaces identifiers while remaining re-linkable | Likely remains personal data under applicable law |
| **Encryption** | Encrypts content, decrypted with appropriate keys | Manage keys and decryption rights; does not change purpose/retention |
| **Aggregation** | Converts detailed records into groups or totals | Small groups can still reveal individuals |
| **Anonymization** | Processes to remove reasonable identifiability in context | Requires methodology and re-identification assessment evidence |

Example with contact information:

~~~text
Mock source value:             0901234567
Value for support screen:      ******4567
Value in logs:                 customer_ref=CUST-2081
Value in group report:         count_orders=104
~~~

Customer IDs in logs can still link to individuals via internal systems. Logs therefore need appropriate permissions and retention schedules. If a service sends full numbers to the browser and the UI masks them, users can read the raw response; restrict directly at the API whenever a role does not need full values.

## 12. Sharing regulated data: data does not stop at the source

Copying data to another system creates new processing exposure. Before sharing, ask:

- **Who** is the recipient and for what are they authorized to process the data?
- Is the relationship controller/processor, independent decision-maker, or another role under applicable rules?
- Are suitable agreements in place covering purpose, scope, security, subprocessors, incidents, and deletion?
- Is sharing via API, event, batch, file, SDK, or direct access?
- Which **fields and records** does each recipient need; can mock/aggregated data be used?
- In which **region and environment** is data stored; are there onward or cross-border flows needing separate review?
- When the source updates/deletes/revokes, how are requests propagated to targets and copies?
- Who maintains evidence, audits, and incident coordination?

An effective **data map** must capture both main flows and easily missed paths: API gateway logs, dead-letter queues, BI reports, export files, support apps, backups, snapshots, and testing.

### 12.1. Illustrative data flow model

~~~mermaid
flowchart LR
    A["Production data\nRegulated tags + C/I/A"] -->|Per-order API| B["Support service\nPermission-based masking"]
    A -->|Delivery-needed data only| C["Shipping partner\nSharing conditions"]
    A -->|Aggregate before transfer| D["Analytics warehouse\nSeparate purpose"]
    A -->|Minimal events| E["Message broker\nTopic retention"]
    A -->|Encrypted backup| F["Backup store\nRotation + restore checks"]
    B -->|Filtered audit| G["Logging system\nPermissions + TTL"]
    A -.->|Mock/approved data only| H["Dev/test\nSeparate deletion deadline"]
~~~

This diagram does not imply every point is authorized to operate. Every arrow requires an ID, data owner, custodian, fields, and sharing conditions; adding new recipients or fields requires re-evaluation.

### 12.2. Partners and vendors

A contract/DPA or equivalent agreement helps document scope, instructions, responsibilities, retention, and data subject request support, yet **a contract does not by itself create a valid condition for the source org to collect or share beyond purpose**.

Legal role assignment must reflect actual operations and definitions under applicable law; never assume every vendor is automatically a processor. Engineering teams should link contract and policy IDs to sharing-point records without dumping confidential contract text into logs.

## 13. Regulated data and retention

Retention answers **why keep, how long, from when, for what remaining uses, and how to handle upon expiration**. Classification drives safeguards; regulated tags add applicable obligations. There is no formula **"regulated = retain X days"** across all data types.

A retention policy requires:

| Field | Example content |
|---|---|
| **Asset / field scope** | Contact fields for shipping, transaction records, logs |
| **Purpose** | Order delivery, inquiry resolution, reconciliation |
| **Obligation source** | Verified legal clause/document, version |
| **Trigger** | Order completed, ticket closed, contract ended |
| **Duration / condition** | Approved duration or retention condition |
| **Expiry action** | Delete, drop fields, restrict archive, verified anonymization |
| **Hold / exception** | Preservation scope, approver, review date |
| **Copies and recipients** | Databases, caches, search, logs, exports, backups, third parties |
| **Evidence** | Job ID, system, policy version, outcome, errors/exceptions |

For instance, a transaction may need address details during delivery and valid support windows, while only certain voucher fields are retained longer under a separate basis. Do not hold all fields until the longest deadline if part is no longer needed.

### 13.1. Retention mistakes

- Using **last record modification date** as the trigger, extending retention on every technical update.
- Assigning durations by T2/T3 labels without checking purpose and obligations.
- Deleting in the primary table while leaving expired data in search indexes, exports, or logs.
- Keeping test copies indefinitely because "it's just for development."
- Assuming encrypted backups need no deletion schedule.
- Applying legal-hold exceptions with no scope, approver, or review date.

A valid legal exception may require preserving **a specific record set**, yet does not permit continued use for purposes lacking a valid basis. Once the exception expires, resume remaining retention rules.

## 14. Protecting logs, copies, backups, and test data

Regulated data leaks more often through **secondary data paths** than tightly controlled primary business flows.

### 14.1. Logs and telemetry

Never log full request bodies or tokens just to ease debugging. Replace with reference IDs and minimal error info:

~~~text
Improper:
ERROR payment request pan=[full_card_number] cvv=[secret] token=[secret]

Better:
ERROR payment request payment_ref=PAY-2026-281
error_code=PROCESSOR_TIMEOUT
~~~

Even `payment_ref` remains linkable to customer records and needs permissions and retention. Application teams own filtering at source; observability teams own operating log stores and protecting ingested records.

If logs previously captured in-scope data, inventory copies across hot storage, archives, dashboards, exports, alerts, and backups; assess exposure scope; lock down permissions; and remediate per workflow.

### 14.2. Caches, search indexes, and file exports

- **Caches:** require TTLs and invalidation mechanisms when permissions or purposes change; waiting out TTL is not always sufficient.
- **Search indexes:** can hold full text from records, including fields hidden in UIs. Control permissions, field mappings, and deletion paths.
- **File exports:** CSVs, spreadsheets, PDFs, or attachments can land on personal devices, email, or SaaS. Limit export rights, fields, destinations, and lifetimes.
- **Derived data:** hashed or aggregated reports must be re-assessed for linkability; never auto-drop regulated tags.

### 14.3. Backups and recovery

Backups can span the entire regulated dataset. Control stores, download rights, encryption, keys, regions, cycles, and restore permissions. If immutable backups cannot delete individual records, clarify handling aligned with real obligations, expiration schedules, and **re-applying deletions after restore**.

Do not assume deleting a key suffices if key copies, snapshots, or alternate recovery paths remain. Never restore an old backup into a broad-access test environment without review.

### 14.4. Dev/test

Prefer **synthetic data** or verified aggregated/transformed data over copying production directly. A production copy with renamed names that retains indirect identifiers or mapping tables may still fall within obligation scope.

When an approved exception uses real data, document owner, purpose, environment, access permissions, copies, expiration, logging, and post-test cleanup evidence.

## 15. Application example: a payment and order system

Suppose an e-commerce platform handles delivery addresses, order IDs, payment info, tokens from payment processors, logs, and reports.

### 15.1. Asset-by-asset inventory

| Asset | Regulated question | Purpose | Design handling |
|---|---|---|---|
| Recipient name, address, phone | Which personal data regulations apply? | Delivery | Only needed fields, restrict to delivery parties |
| Order ID and total amount | Linkable to person? Voucher obligations? | Transaction / reconciliation | Retain needed portions; protect integrity |
| PAN if processed directly | Within PCI DSS scope? | Payment | Consider avoiding storage via hosted payment/tokens; verify actual scope |
| CVV/SAD if received | Prohibited from storage post-authorization per PCI DSS? | Payment auth during permitted stage | Never store post-authorization per applicable rules |
| Payment token from processor | Can token execute payments/look up data? | Calling payment API | Protect access, keys; do not assume out of scope by default |
| Payment error logs | Contain PAN, SAD, tokens, emails? | Error investigation | Redact before logging; separate retention |
| Order system backups | Contain personal data and card data if any? | Recovery | Scope, encryption, keys, rotation, restore tests |
| Group revenue report | Can buyers be inferred in small groups? | Analytics | Aggregate/check risk before release |

One cannot conclude "payment tokens are always out of PCI DSS scope" from the word token alone. Tokenization architecture, access to underlying systems, reversibility, and surrounding environment determine required scope assessment.

### 15.2. Before and after minimization

**Before:** Backend receives full card details and stores full payloads in order tables, logs, and test copies for "easy debugging."

**After redesigning to need:**

1. Where suited to the product model, use payment provider hosted solutions to reduce card data traversing the system.
2. Backend receives only transaction reference codes and statuses needed for business operations.
3. Separate delivery details from reporting data.
4. Shipping API exposes only delivery fields and assigned orders.
5. Prevent logs from capturing payment data, sensitive tokens, and excess contact info.
6. Retention per group is governed by specific purpose and obligations.
7. Use mock payment data in tests and verify snapshots/exports.

**Do not treat this example as PCI DSS compliance certification.** Scope assessment, design, testing, and compliance validation must follow formal applicable processes.

## 16. Template record for tagging regulated data in a data catalog

Below is **illustrative YAML for data governance**, not the schema for lesson metadata files nor a self-enforcing legal commitment.

~~~yaml
asset_id: orders.delivery_contact
description: Contact information necessary for delivery
owner: order_business
custodian: order_platform
locations:
  primary: orders_db.delivery_contact
  copies:
    - delivery_search_index
    - delivery_cache
    - approved_partner_transfer
    - orders_db_backup
processing:
  purposes:
    - fulfill_approved_delivery
    - handle_approved_delivery_support
  data_subjects:
    - customers
    - recipients
  field_scope:
    - recipient_name
    - recipient_phone
    - shipping_address
    - approved_delivery_note
classification:
  confidentiality: T2
  integrity: T2
  availability: T1
  internal_label: confidential
  scheme: illustrative
regulated:
  status: assessed_in_scope
  tags:
    - id: personal_data_applicable_law
      obligation_reference: controlled_legal_record
      applicability_reason: identifiable_recipient_information
      legal_review: approved_for_documented_scope
      review_on:
        - processing_purpose_change
        - new_jurisdiction
        - new_recipient
  evidence_reference: protected_compliance_record
handling:
  access: minimum_roles_and_records
  api_fields: approved_allowlist_only
  export: separate_approval
  display: masking_by_task
  audit: reference_metadata_only
  test_data: synthetic_preferred
  third_party_transfer: approved_contract_and_scope
retention:
  policy_id: delivery_contact_policy
  start_event: approved_support_window_closed
  action_on_expiry: delete_or_minimize
  preserve_only_with_approved_valid_basis: true
  downstream_delete_tracking: required
  backup_rule: verified_rotation_and_restore_revalidation
review:
  owner: order_business
  on_change:
    - field_change
    - volume_change
    - purpose_change
    - recipient_change
    - legal_requirement_change
    - retention_change
~~~

The example above **does not hardcode retention day counts** because duration must be verified per activity. `status: assessed_in_scope` merely illustrates a record reviewed by competent authority; real systems must never hardcode approval status.

### 16.1. Why use a list of tags?

A data asset can simultaneously bear obligations covering personal info, payments, contracts, or sector rules. A tag list allows:

- Recording **each source and condition** rather than one vague umbrella label.
- Re-evaluating independently when a statute or contract changes.
- Mapping specific requirements to controls.
- Tracking exceptions and approval mechanisms per tag.
- Locating affected systems/copies when a policy needs updating.

If two rules appear to conflict, never delete an existing tag to avoid checks. Record the conflict, scope, and owner accountable for resolution.

## 17. Enforcing policies in systems

A system enforcing regulated tags may include:

- **Data catalog:** assets, labels, tags, purposes, owners, custodians, lineage.
- **Policy registry:** obligation/control versions, effective dates, approval states.
- **API access control:** authorization by client, role, record, and purpose.
- **Data transformation:** outputting only allowlisted fields, redaction, masking, aggregation.
- **Retention engine:** determining expiry milestones, maintaining holds, deleting/reducing fields.
- **Deletion tracking:** propagating actions to receiving systems and copies.
- **Observability:** metadata auditing, detecting anomalous exports and failed jobs.

### 17.1. Pre-sharing verification pseudocode

~~~text
function prepareDataShare(request, dataAsset):
    assert request.identity.isAuthenticated()

    policy = loadApprovedPolicy(dataAsset.id, request.purpose)
    assert policy.isActive()
    assert policy.legalScopeReviewedFor(request.jurisdiction)
    assert policy.recipientAllowed(request.recipient)
    assert policy.authorizedForRows(request.identity, request.rowScope)

    allowedFields = intersect(
        policy.fieldsFor(request.purpose),
        policy.fieldsFor(request.recipient)
    )

    payload = readOnlyApprovedFields(dataAsset, request.rowScope, allowedFields)
    assert payload.containsNoUnexpectedFields()

    payload = applyApprovedTransformations(payload, policy)
    recordMinimalAudit(policy.id, request.recipient.id, request.rowScope.id)

    return payload
~~~

This is educational pseudocode. **Approval cannot be replaced by a boolean flag set by a developer**; status must rest on genuine verification mechanisms. Production implementations must handle tenant isolation, bulk access, concurrency, retries, late-arriving events, transmission failures, middleware logging, and destination copy management.

### 17.2. When a tag changes

Suppose an app adds a feature storing user health data. Simply adding a tag to the table is not enough. You must:

1. Determine purpose and valid processing basis under applicable law.
2. Assess whether data category and party roles trigger new obligations.
3. Update inventory, classification, data map, and potentially linkable fields.
4. Check whether APIs, exports, logs, backups, pipelines, and test data ingest the new field.
5. Update access, sharing, retention, deletion, and incident policies.
6. Store design evidence and corresponding test results.

## 18. Verification and evidence for regulated data

Writing "regulated" in a catalog is insufficient if systems still allow exporting records out of purpose. Operational evidence examples:

| What to prove | How to check | Evidence limitations |
|---|---|---|
| Obligation source verified | Legal/contract records, versions, scope, approvers | Does not prove technical configs comply |
| Data inventoried | Data catalog, schemas, and lineage | May miss manual file exports |
| Purpose-scoped access | IAM, object and tenant permission tests | Does not replace privileged-access reviews |
| Minimal sharing | Schemas, field allowlists, response tests | Does not guarantee every middleware/log filters properly |
| Safe test data | Mock sources, transformations, identifiability checks | Hashing names is not true anonymization |
| Retention enforced | Policies, jobs, overdue backlogs, deletion outcomes | Job success does not prove every copy was deleted |
| Suitable backups | Rotation policy, key protection, restore tests | Encrypted backups do not prove deletion state |
| Recipients meet obligations | Sharing terms, processing confirmations, mechanism checks | Turning off an API does not delete already transferred data |
| Change reviews | Version history and approval tickets | Minutes must match actual deployed state |

### 18.1. Essential test suite

- Unauthorized accounts cannot access regulated data via guessable IDs.
- APIs return only allowlisted fields and do not expose new columns after schema migrations.
- Bulk exports require dedicated scopes, quotas, and audits.
- Requests, exceptions, traces, and DLQs contain no secrets or excess personal data.
- Aggregated reports prevent small-group inference per approved criteria.
- Expired test datasets are purged along with snapshots, files, and logs.
- Deletion requests propagate to caches, search, analytics stores, and in-scope recipients.
- Backup restores do not return deleted data to active flows.
- Changes to purpose, processing region, or subprocessors trigger obligation reviews.

## 19. Common mistakes

| Mistake | Consequence | Proper approach |
|---|---|---|
| Treating regulated as a single sensitivity level | Unknown which obligations apply and why | Separate impact levels from obligation tags |
| Applying one law's "sensitive" list everywhere | Wrong scope classification | Identify statute, entity, activity, and jurisdiction |
| Calling PCI DSS a law of every country | Confuses obligation source and nature | Distinguish industry/contract standards from statutory law |
| Applying HIPAA to all health data | Unfounded scope expansion | Verify covered entity / business associate status |
| Tagging only the source table | Logs, exports, backups, and SaaS missed | Inventory lineage and copies |
| Dropping regulated tags due to encryption | Raw data and keys still exist | Retain classification by scope and impact |
| Masking in UI while API returns full payload | Data leaks via browser and exports | Reduce data before the sharing boundary |
| Keeping all data "just to be compliant" | Increases exposure footprint and duration | Retention per specific basis; drop excess fields |
| Deleting all records immediately on contract end | Risks losing mandatorily retained items | Separate purposes, fields, obligations, and holds |
| Deleting primary DB and calling it done | Data remains in caches, logs, backups | Tracking, rotation, and restore testing |
| Copying production to test | Expands authorized viewers | Use synthetic data; control exceptions |
| Self-marking compliant in YAML | Lacks deployment evidence | Reviews, testing, audits, and independent verification |

## 20. Practice scenarios

### Scenario A — "If we have emails, is that PCI DSS?"

A system sends order confirmation emails and does not store, process, or transmit payment card account data. An admin argues every piece of buyer data must carry a PCI DSS tag.

**Question:** Can that be concluded?

**Hint:** Not merely from having paying customers. Determine which components/environments store, process, or transmit in-scope card account data and applicable rules. Customer emails may fall under other personal data obligations without automatically becoming cardholder data.

### Scenario B — Wellness app and HIPAA

A sleep-tracking app stores user information. Engineering applies a HIPAA tag because data is "health-related."

**Question:** What must be verified?

**Hint:** Whether entity type, processing relationships, and activities fall within covered entity or business associate scope. Even if HIPAA does not apply, data may still fall under other privacy statutes and require classification by actual impact.

### Scenario C — Regulated data appearing in logs

An ordering API uses middleware that logs full payloads on errors. A field subject to special processing conditions enters logs and log backups.

**Question:** Is masking the field in the log viewer UI enough?

**Hint:** No. Fix the log emitter, assess logged scope, label and lock down existing log stores, define retention/backups, and remediate per workflow. Check traces, alerts, dashboards, and exports too.

### Scenario D — Pseudonymized data shared with partners

An analytics partner receives user IDs and purchase histories without names or emails. The partner holds auxiliary data capable of mapping IDs to real people.

**Question:** Can the label be downgraded immediately and shared without restriction?

**Hint:** No. Assess linkability, recipient context, purpose, active obligations, needed fields, and target retention. Pseudonymization does not automatically make data anonymous.

### Scenario E — Retaining card data for debugging

Operations stores CVVs post-authorization in encrypted logs thinking encryption makes it valid under PCI DSS.

**Question:** Does this align with PCI DSS requirements within scope?

**Hint:** No. PCI DSS prohibits storing sensitive authentication data after authorization, even if encrypted, under relevant standard rules. Remediate logged records per workflow and fix the source to stop storing them.

### Scenario F — Retention across multiple purposes

A record holds delivery addresses, private customer notes, and transaction IDs needed for reconciliation under verified obligations. Engineering wants one very long TTL for the whole record.

**Question:** What should be done?

**Hint:** Separate fields and purposes; retain only data needed for active bases; restrict access in archives; delete fields no longer needed. Classification and regulated tags must reflect the data actually remaining.

### Scenario G — Restore resurrecting deleted data

After a valid deletion request is executed, an older backup is restored and deleted data returns to support reports.

**Question:** What control is missing?

**Hint:** Missing post-restore deletion verification, downstream sync paths, and retention reconciliation. Protect restores, re-apply handling rules, and verify before serving data.

## 21. Regulated data implementation checklist

- [ ] Consistent organizational definition of regulated data exists.
- [ ] C/I/A impact labels are separated from obligation tag lists.
- [ ] Authoritative source, version, scope, rationale, and verifier exist per tag.
- [ ] Purpose, data categories, subjects, participants, and actual roles are recorded.
- [ ] Fields, databases, APIs, queues, ETL, dashboards, exports, logs, backups, and testing are inventoried.
- [ ] Data owner, Data steward, Data custodian, and Legal/Privacy contacts are identified.
- [ ] Controls for minimal collection and minimal sharing are defined.
- [ ] Role, record, client, and task-based permissions are enforced where needed.
- [ ] Masking/redaction occurs before sharing points if recipients do not need raw values.
- [ ] Key protection, encryption at rest/in transit, and export controls are in place.
- [ ] Retention connects to purpose, obligations, triggers, holds, and expiry actions.
- [ ] Deletion tracks across caches, search, logs, file exports, backups, testing, and recipients.
- [ ] Restores, replays, and late-arriving events are tested.
- [ ] Workflows exist to assess partners, subprocessors, storage regions, and purpose changes.
- [ ] Evidence of live policy checks and reviews triggered by legal changes exists.
- [ ] Compliant status is never self-assigned without required assessments and evidence.

## 22. References and scope of use

The following sources serve as starting points for verifying regulatory/standard scope. During implementation, always consult **current official texts, applicability conditions, specific obligations, and versions required by your organization**.

1. **Vietnam:** [Personal Data Protection Law No. 91/2025/QH15, Government Portal](https://vanban.chinhphu.vn/?classid=1&docid=214590&pageid=27160), enacted 26/06/2025, effective 01/01/2026.
2. **Vietnam:** [Decree No. 356/2025/ND-CP, Government Portal](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160), issued 31/12/2025, effective 01/01/2026.
3. **European Union:** [GDPR — Regulation (EU) 2016/679, EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj), particularly Articles 5, 6, 9, 28, and 32 when within scope.
4. **United States:** [HHS — Covered Entities and Business Associates](https://www.hhs.gov/hipaa/for-professionals/covered-entities/index.html), helping determine HIPAA entity scope.
5. **Payment Card Industry:** [PCI Security Standards Council — FAQ on cardholder data retention periods](https://www.pcisecuritystandards.org/faqs/1318/), on retention and disposal.
6. **Payment Card Industry:** [PCI Security Standards Council — FAQ on sensitive authentication data pre/post authorization](https://www.pcisecuritystandards.org/faqs/1154/), on limits for storing card authentication data.

Links and examples are educational and do not substitute for formal legal opinions or compliance assessments. Any statute name, tag, or standard code in a catalog must lead to **vetted decisions, enforced controls, and verifiable evidence**.

---

**Key takeaway:** **Regulated data** is an attribute describing **the scope of obligations applicable to data and processing activities**, requiring governance alongside confidentiality, integrity, and availability impact tiers. Strong control requires identifying regulatory sources, purposes, roles, data fields, systems/recipients, and lifecycles—then translating findings into collection limits, masking, access permissions, sharing controls, retention, deletion, and protection of logs, backups, and tests. No single "regulated" label or fixed retention day count can replace contextual evaluation.
