# Data processor

## Learning Objectives

After this lesson, learners can:

- Explain who a **data processor** is, and distinguish it from a **data controller**, a **subprocessor**, and an entity that independently determines processing purposes.
- Identify each organization's role **per specific processing activity**, rather than relying on service names, job titles, or merely whether a party holds data.
- Design a **data inventory** recording processors, data categories, sensitivity levels, purposes, sharing flows, access permissions, processing locations, retention periods, and copies.
- Connect the processor catalog to collection minimization, masking, log protection, test data, backups, transfers, and deletion across the entire lifecycle.
- Define ways to verify processors and subprocessors using technical evidence, contracts, change workflows, and test scenarios.

This lesson belongs to the **Data Inventory** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. An organization cannot enforce classification and minimization policies without knowing **who processes data, for what purpose, where data travels, and which party is accountable at each point**.

## 1. What is a data processor?

In privacy governance, a **data processor** is an organization or individual that carries out one or more processing operations on personal data **on behalf of** a data controller and within the scope of that controller's valid instructions. Operations may include receiving, storing, transforming, transmitting, searching, analyzing, backing up, or deleting data.

The **data controller** determines the **purposes** and **essential means** of processing—for instance, deciding which data to collect to verify customers, how long to keep it, which business operations use it, and which groups receive it. The **processor** executes operations on the controller's behalf within delegated authority; a processor may still decide certain technical details or security measures that do not alter the assigned processing purpose.

Example: an e-commerce company collects delivery addresses to fulfill orders. The company decides the purpose and data scope, and thus typically acts as the controller for that activity. A platform provider storing orders per the company's instructions may be a processor. If another entity uses received information for its **own independently decided purpose**, that entity's role for the separate activity must be re-analyzed; do not assume it remains a processor.

> **Roles are determined by the specific processing activity, purpose, and actual decision-making authority.** The same provider can act as a processor for storage services requested by a customer and as a controller for its own HR management activities.

Controller/processor concepts appear across many legal frameworks, including GDPR. However, terminology, obligations, and distinctions can vary across jurisdictions and data types. For example, in Vietnam, applicable laws may use terms such as **personal data controller** (*bên kiểm soát dữ liệu cá nhân*), **personal data processor** (*bên xử lý dữ liệu cá nhân*), or **personal data controller and processor** (*bên kiểm soát và xử lý dữ liệu cá nhân*). When implementing, identify **which regulations actually apply** and map roles based on activities and contracts. The content below provides a technical/inventory framework and does not replace legal review.

### Distinguishing "processor" from technical processing systems

In technical diagrams, "processor" sometimes refers to an ETL job, queue consumer, CPU, or analytics service. Those components are **processing systems/tasks**. The **data processor** role in this lesson refers to **the party accountable for operating processing activities on behalf of the controller**. In the inventory, record **both levels**: which legal/operational entity is the processor and which of their systems receive the data. Do not treat an internal microservice as a separate legal processor if it is simply a component of the same operating entity.

## 2. Identifying controllers, processors, subprocessors, and recipients

| Role | Indicators | Example | Verification question |
| --- | --- | --- | --- |
| **Controller** | Determines purpose, data scope, and essential means of processing | An enterprise decides to use profiles for customer support | Who decides **why** the data is needed and what it is used for? |
| **Processor** | Processes **on behalf of** the controller within instructions | A SaaS provider stores and searches tickets as instructed by the enterprise | Which operation does this party run for the controller, and does it use data for its own purposes? |
| **Subprocessor** | Third party engaged by a processor to carry out part of processing on behalf of the controller | An OCR provider used by the ticket SaaS to read scanned files | Does the initial processor engage any additional party that receives or can access the data? |
| **Independent controller** | Receives data and determines its own processing purposes | A party with its own processing purpose requiring independent evaluation | For which activity does the recipient decide purposes and essential means itself? |
| **Joint controller** (where applicable) | Two or more parties jointly determine purposes/essential means of an activity | Two organizations co-design and decide the purpose of a joint campaign | Is there evidence of **joint decision-making**, or merely operational coordination? |
| **Internal staff and systems** | Operating under the authority/direction of the same entity | Case-handling staff, internal microservices | Are they part of the same organization or an external processing entity? |

Do not conclude an organization "is a processor" solely because it supplies software, owns servers, signed a contract, sees data, or holds administrative access. Inspect the concrete processing activity, who determines the purpose, and the recipient's rights.

Two critical questions:

1. **What is the recipient permitted to process for the business activity defined by the controller?** Providing services strictly under instruction indicates a processor.
2. **Does or may the recipient use the same data for any independent purpose?** If yes, that activity needs a separate role and lawful-basis assessment; never use the "processor" label to legitimize secondary reuse.

Roles can **vary by dataset and over time**. For example, a vendor may process ticket contents on a customer's behalf while independently controlling billing or HR data for its own business operations. Hence, the inventory must bind roles to each **processing activity**, rather than attaching a permanent label to an entire vendor.

## 3. Why inventory data processors?

Inventorying processors is part of the data inventory: a map of data and the **chain of organizations/systems authorized to process it**. It helps answer business and security questions:

- **Where is the data?** Source stores, object storage, ticket SaaS, data warehouses, logs, test systems, backups, and third parties.
- **Who is accountable?** Business owner, controller, processor, subprocessor, contact points, and approvers.
- **Why is it processed?** Approved purposes, source systems, permitted actions, mechanisms preventing misuse.
- **What is the data scope?** Data categories, affected subjects, sensitivity labels, truly required fields, and shared volume.
- **Where does data travel?** APIs, batch syncs, webhooks, OCR, AI systems, observability logs, caches, backups, and storage regions.
- **How does processing end?** Retention periods, deletion/return mechanisms, access revocation, copy handling, and verification obligations.

If processors are omitted from the data inventory, an enterprise might delete data in its origin system while copies remain in SaaS storage, an analytics vendor's logs, or backups. Similarly, a department might send `RESTRICTED` files to an OCR service unaware that the service forwards contents onward to a subprocessor.

### Illustrative data flow model

```mermaid
flowchart LR
  C["Customer"] --> APP["Intake application"]
  APP --> STORE["Enterprise-controlled data store"]
  APP --> TICKET["Processor: ticket platform"]
  TICKET --> OCR["Subprocessor: OCR service"]
  TICKET --> LOG["Logs, monitoring, backups"]
  STORE --> JOB["Internal service: classification/masking"]
  JOB --> TICKET
  OCR -. "Extracted output" .-> TICKET
  TICKET --> DEL["End of purpose: return/delete data per policy"]
  OCR --> DEL
  LOG --> DEL
```

The diagram depicts only a hypothetical architecture. A party is a processor or subprocessor only if actual relationships and processing tasks match the definition. Deletion arrows emphasize that end-of-lifecycle requests must reach **every location holding relevant data**, including derived outputs and copies subject to technical capabilities, limits, and applicable regulations.

## 4. Which fields does a data inventory need for processors?

The inventory can be separated into: **(A) organization/vendor directory**, **(B) processing activities directory**, **(C) data flow and system map**, and **(D) evidence/controls**. Everything need not live in a single spreadsheet; the core requirement is linking records using stable keys.

| Group | Minimum fields to consider | Purpose |
| --- | --- | --- |
| Identification | `processor_id`, legal entity name, service, contacts, contract owner, operational status | Avoid confusing trade names with actual accountable entities |
| Processing activity | `activity_id`, task description, associated controller, role, processing instructions | Prevent roles from being statically pinned to an entire vendor |
| Purpose and scope | `purpose`, permitted tasks, prohibited purposes, user groups served | Prevent use beyond original purpose |
| Data | Personal/business data types, data subject groups, classification label, sensitivity, identifiability | Select controls proportional to risk |
| Flows and locations | Source, destination, receiving systems, transfer channels, storage/processing regions, onward recipients | Locate copies and manage transfers |
| Subprocessors | List, roles, tasks, data received, notification/approval mechanism | Trace the processing chain |
| Cooperation basis | Contract, DPA/data processing agreement, version and effective date, approver | Link technical policy to agreed commitments |
| Access | Authorized roles, tenant scope, admin/support access, MFA, authorization model, audit logs | Distinguish service ops rights from content viewing rights |
| Protection | Encryption, masking/redaction, export limits, log protection, test environments, backups | Control data at both origin and copies |
| Lifecycle | `retention_policy_ref`, start trigger, expiration, deletion/return, deletion confirmation | Avoid indefinite retention at processors/subprocessors |
| Operations | Review date, owner, recent changes, assessment status, incidents, evidence | Enable audits and periodic re-assessment |

**Do not put real customer data** such as ID numbers, passwords, tokens, or case images into the data inventory itself. The inventory should record **categories** and point to source systems. Where evidence is needed, store access-controlled links to protected audit documents or contracts.

**Classification labels** and **processor roles** are two separate axes. A processor handling `INTERNAL` and `RESTRICTED` data may require distinct policies within the very same service. A service authorized to receive routine emails is not automatically authorized to receive attached identity documents.

### Record granularity

Records should be created at the level of **processing activity + participating party + data category + purpose**, or another granularity enabling accurate control. A generic record saying "Uses cloud provider" is usually too broad. If data groups have different retention periods, labels, or processing regions, split them rather than hiding differences inside a single vague description.

## 5. Inventory example: customer request intake portal

Suppose an enterprise runs a user support system. Customers submit tickets and occasionally upload identity document photos to verify contract changes. The enterprise uses an external ticket service, which calls an OCR service to read scanned files.

This is a **simulated** metadata template using illustrative identifiers and system names. It contains no real personal data:

```yaml
record_id: ACT-SUPPORT-IDENTITY-001
processing_activity: "verify-contract-change-request"
controller:
  organization: "Example Commerce"
  contact_role: "privacy-owner"
processor:
  id: PROC-TICKET-01
  organization: "Example Ticket SaaS"
  service: "ticket-management"
  role_for_this_activity: processor
  contract_ref: "DPA-SUPPORT-2026"
  instructions_ref: "SUPPORT-WORKFLOW-V2"
subprocessors:
  - id: SUB-OCR-01
    organization: "Example OCR Service"
    purpose: "extract-text-from-uploaded-scans"
    data_categories: [identity_document_image, identity_document_text]
data:
  subject_categories: [customers]
  categories:
    - support_ticket
    - identity_document_image
    - extracted_identity_text
  classification: RESTRICTED
  purpose: "identity_verification_for_case"
  prohibited_purposes: [advertising, model_training]
  source: "customer-support-portal"
systems:
  - "support-portal"
  - "ticket-saas"
  - "ocr-service"
  - "object-storage"
  - "logs-and-backups"
processing_locations:
  - "location-to-be-confirmed-with-vendors"
access:
  allowed_roles: [assigned_case_agent, identity_reviewer]
  raw_document_export: "separate_approval_required"
controls:
  mask_document_numbers_in_ui: true
  encrypt_data_in_transit: true
  audit_access: true
  log_raw_documents: false
  test_data: "synthetic_preferred"
retention:
  policy_ref: "support-identity-retention-policy"
  deletion_includes: [source, extracted_text, cache, backups_per_policy]
  deletion_evidence_required: true
review:
  owner_role: "data-governance"
  status: "PENDING_VENDOR_EVIDENCE"
```

`location-to-be-confirmed-with-vendors` is an **unverified value**, not an approved valid processing location. Before approving the live flow, locations, subprocessors, and required policy conditions must be confirmed. Likewise, `log_raw_documents: false` cannot be treated as fact merely because it appears in the inventory; configurations, tests, and evidence from the systems processing the data are required.

**How to read the example:** The company defines the verification purpose; the ticket platform processes under instructions; the OCR service is an indirect recipient that must be governed in the chain. Both the image and OCR text are sensitive data. Policy requires consistent purpose limits and controls as files move across parties. Retention duration must not be invented from the policy name; retrieve the approved value.

## 6. How to inventory processors from live systems

### Step 1 — Identify purpose and accountable entities

Start from the **processing activity**—e.g., "intaking warranty tickets," "sending delivery notifications," "analyzing app errors"—rather than just scanning a vendor list. Ask the business owner: which data is needed for the activity, who decides the purpose, which user groups are involved, and what event marks processing completion?

If it is unclear who determines the purpose, mark `ROLE_REVIEW_REQUIRED` and route to the data owner/responsible function for assessment. Never automatically assign "processor" to every partner simply because a contract exists.

### Step 2 — Find every party and system actually receiving data

Reconcile the contract list against live operations: SaaS integration settings, API calls, webhooks, queues, CSV export jobs, file storage, logs, analytics warehouses, email/SMS providers, OCR services, AI tools, backup systems, and technical support providers. A contract may not reflect recently added integrations.

Identify **subprocessors** and indirect processing chains. For example:

```text
Enterprise (controller)
  -> Ticket platform (processor)
      -> OCR service (subprocessor)
      -> Storage/backup service (subprocessor, if processing on behalf)
```

In some cases, a receiving entity is not a subprocessor but holds a different legal role. Roles must be determined by the activity, not by the shape of a diagram.

### Step 3 — Assign data categories, labels, and risk per flow

Answer: does a flow transmit **order metadata**, **chat contents**, **identity documents**, **access secrets**, or **logs**? Which fields directly identify individuals, and which can be linked to identify them? Is data masked/redacted prior to transmission?

If only confirmation that "the file was checked" is needed, avoid sending full scans to downstream processors. If OCR is needed, process only necessary documents or regions; reduce size and copy count where possible.

An asset may have multiple layers: tickets, attachments, images, OCR text, summaries, embeddings, thumbnails. Whenever permissions, labels, purposes, or retention differ, derived assets must be inventoried explicitly.

### Step 4 — Verify processor authority, instructions, and obligations

Inspect cooperation bases and data processing agreements fitting the applicable legal scope. The inventory should reference contracts, approvers, bilateral responsibilities, and evidence status; there is no need to copy entire contracts into metadata.

Clarify what the processor is permitted to do, prohibited purposes, subprocessor usage, support for data subject requests, incident reporting mechanisms, security reviews, processing locations, and data return/deletion methods. For AI services, confirm whether inputs are used for model training, service improvement, or shared with other providers; do not assume otherwise just because an API is called "internally."

### Step 5 — Assess technical operations and lifecycle security

Check IAM configurations, secrets, SSO/MFA, vendor support accounts, tenant isolation, encryption, download rights, webhooks, logs, backups, staging/test environments, and sensitive-data scan results. Where needed, test an end-to-end access path across user, support, and service accounts.

Does deleting data in the UI also remove it from object storage, OCR outputs, search indexes, caches, backups, and logs per policy? If not, the inventory must record **existing locations**, accountable parties, and technical constraints.

### Step 6 — Maintain records through changes and offboarding

Events requiring inventory updates include: new processors, new subprocessors, added data categories, changed purposes, expanded processing regions, changed labels, use in AI/analytics, changed retention, incidents, contract termination, or migrating data to another vendor. Do not wait until an audit to discover changes.

At offboarding, define which data is **returned**, which is **deleted**, which must be **retained under ongoing obligations**, and how execution is verified. Backup or log retention must be managed within valid limits rather than simply marking "deleted" across the whole system.

## 7. Responsibilities, contracts, and control boundaries

Data policies must align with contracts and live technical capabilities. Common points to verify with a processor include:

| Area | Specific confirmation needed | Common evidence |
| --- | --- | --- |
| Instructions and purpose | Which processing is permitted? Does it act for its own purposes? | DPA/agreement, service description, config options |
| Scope and labels | Which data does the recipient process? May it receive high-label files? | Data flows, data dictionary, integration docs |
| Subprocessors | Who is in the chain? What are notice, approval, and change mechanisms? | Subprocessor list, change history |
| Security | How are encryption, access control, MFA, logging, and tenant isolation implemented? | Configurations, test evidence, security docs |
| Support personnel | When may vendor staff view content? Who approves and audits it? | Support access procedures, access logs |
| Location and transfers | Where is data stored/processed? Are there recipients in other regions? | Processing diagrams, region disclosures, agreements |
| Incident handling | How are incidents detected, communicated, notified, and investigated? | Playbooks, SLAs, and response contacts |
| Data subject requests | Mechanisms to find, export, correct, restrict, and delete relevant data | APIs, ticketing workflows, tests |
| Retention and termination | Duration, copies, backups, return/delete capability, deletion confirmation | Retention policies, contracts, deletion records/evidence |
| Monitoring and audit | Rights to review reports, inspect, remediate, and discrepancy SLAs | Compliance reports, review findings, remediation plans |

No single set of clauses or retention duration fits every relationship. Exact responsibilities depend on data, activities, applicable regulations, and contract scope. Evidence that a "vendor holds a certification" supports assessment but does not replace checking **the enterprise's own specific data flows**.

### Role-transition scenarios

- Ticket SaaS processes customer content under instruction while processing its own billing data: activities may carry **different roles** and must be classified separately.
- A partner receives data to deliver an assigned service but wants to reuse it for its own market analytics: decision-making authority and a valid basis for the **reuse activity** must be re-evaluated.
- A vendor hires an additional OCR provider: document the subprocessor and indirect access/processing controls; checking only the first processor is insufficient.
- Internal staff paste contract text into an external tool: the tool may become an uninventoried data recipient, triggering a new assessment requirement.

## 8. Connecting to classification, minimization, and access control

Processors must never be granted "read all data because it operates the service." Combine purpose, classification level, business relationship, and permitted actions.

Illustrative policy examples:

| Data category | Processor that may need it | Critical limits |
| --- | --- | --- |
| Order notification email | Email delivery provider | Receive only recipient address, needed message content, and minimal correlation ID; not the full profile |
| Routine support ticket | Ticket management SaaS | Permissions scoped by tenant/assigned agent; no use beyond agreed terms |
| Identity document photo | OCR for verification | Sensitive classification; send only when strictly needed; logs exclude images/raw text; restrict downloads/exports |
| Analytics events | Analytics platform | Prefer aggregated/de-identified data; limit fields containing personal info |
| Application error logs | Monitoring provider | Redact tokens, cookies, and sensitive payloads before sending; separate retention, audited access |
| Testing data | External QA/CI provider | Prefer synthetic data; do not copy sensitive production data by default |

Controls should sit **before data leaves enterprise-managed systems**, such as gateways, DLP, log filters, transformers, or core APIs. Sending already minimized data to a processor lowers risk compared to sending everything and masking only in the UI.

### Masking, redaction, and pseudonymization

- **Masking** obscures part of a value on display or output: `****1234`. The raw data may still exist underneath; this alone is insufficient to claim a processor did not receive sensitive data.
- **Redaction** removes unnecessary information from an output; ensure it cannot be recovered from text layers, metadata, thumbnails, or embedded objects.
- **Pseudonymization** replaces direct identifiers with substitute codes that can still be re-linked via keys/other sources; the data may still constitute personal data and require controls.
- **Synthetic data** can reduce the need to transfer real data to test environments or vendors, though identifiability or leakage risks during generation must be evaluated.

Every mechanism depends on the use case. For instance, if OCR must read raw scans for recognition, specify **when and how long the processor retains access to the raw image**, rather than writing vaguely "masked."

## 9. Managing retention, deletion, logs, backups, and testing environments

### Retention follows processing purpose

A processor's retention period must not be extended arbitrarily simply because storage is available. For each activity, document:

- Start trigger: case intake, ticket closure, contract end, or policy-selected milestone.
- Retention period/conditions per approved policy, relevant obligations, and valid exceptions.
- Source stores, attachments, OCR outputs, data warehouses, caches, search indexes, logs, and backups holding data.
- Who issues deletion commands, handles legal holds/retention obligations (if any), and how evidence is collected from the processor.
- How data at subprocessors is coordinated when the controller requests deletion or terminates the contract.

Do not assign a uniform retention number solely based on a `RESTRICTED` label. Sensitivity governs protection strength; duration also depends on processing needs and applicable obligations.

### Logs and copies are part of the data inventory

A processor might not save files in its primary database while writing payloads into **error logs**, **distributed traces**, **dead-letter queues**, or temporary files during failures. These are data stores that must be inventoried if they hold governed information.

Typical protections: avoid logging sensitive bodies and tokens, mask before log export, restrict viewers, set separate log retention, audit test/staging environments, encrypt backups, govern restore privileges, and control post-restore data.

**UI deletion does not mean every copy is deleted.** The inventory must clarify technical limits of backups and actual handling timelines; record completion only after required conditions are verified.

## 10. Processors in AI systems and derived data flows

When sending prompts, documents, audio, images, or retrieved context to an external AI service, inventory the recipient and determine its role **based on actual processing purpose**. Flows may include:

```mermaid
flowchart TD
  A["Labeled source system"] --> B["Permission and purpose check"]
  B --> C["Data reduction / appropriate masking"]
  C --> D["External AI or OCR service"]
  D --> E["Outputs: transcript, summary, labels, embeddings"]
  E --> F["Store derived outputs per label/access/retention"]
  D --> G["Recipient logs, caches, subprocessors"]
  G --> H["Inventory and corresponding deletion policy"]
  F --> H
```

Mandatory questions before use: where is data sent, for what purpose is it used, is it used for training/service improvement, which subprocessors participate, how are inputs/outputs logged, what is the retention period, can it be deleted, and who may view outputs? Returned outputs can expose sensitive data even when summarized.

With **RAG**, inventory source documents, chunks, embeddings, search indexes, cached copies, and where the model receives context. Retrieval permissions must honor source permissions and be checked **before** injecting chunks into prompts—do not merely hope the model avoids leaking. When source documents expire or users lose access, indexes/derived artifacts and caches must have consistent handling.

## 11. Change control and operational accountability

Each record should have a business owner, technical contact, and data/privacy reviewer. Illustrative division of duties:

| Task | Business owner | Security/Data governance | Procurement/Legal | Processor/vendor |
| --- | --- | --- | --- | --- |
| Define purpose, required data | Leads | Advises on controls | Advises on obligations | Clarifies service capabilities |
| Determine roles, processing agreements | Provides business context | Reviews flows/labels | Leads legal/contract review | Supplies information and commitments |
| Record inventory and test configs | Confirms scope | Leads technical & access checks | Reconciles with agreements | Provides technical evidence |
| Add subprocessors, change regions | Evaluates need | Analyzes risk | Checks obligation changes | Notifies and proves per commitments |
| Offboard, return/delete data | Confirms purpose ended | Confirms data scope and results | Cross-checks retention needs | Executes return/deletion and supplies evidence |

Parties may combine roles depending on the organization; what matters is that requirements are not dropped because everyone assumed someone else would act.

A new-processor approval workflow should verify **before real data is sent**: which data, purpose, permissions, subprocessors, contract, processing locations, logging, retention, deletion capability, and incident plan. If mandatory evidence is missing, keep status at `PENDING_REVIEW` and do not open flows transmitting data beyond approved scope.

### Events that should automatically trigger review

- Adding webhooks, APIs, SDKs, or external apps capable of receiving data.
- Vendor changing subprocessor policies, processing regions, products, or data usage terms.
- Adding higher-sensitivity data categories or shifting data to a new purpose.
- Enabling vendor support access, modifying admin rights, or opening export features.
- Changing retention periods, backup policies, terminating contracts, or experiencing incidents.
- Moving data to test/analytics environments or feeding AI services.

Technical changes (tickets, integration configs, permission updates) should link to inventory records. A vendor list updated only annually will struggle to catch new data paths emerging between reviews.

## 12. Measuring processor inventory quality

Do not merely count vendors. A useful inventory provides **coverage**, **accuracy**, **traceability**, and **actionability**:

| Metric | Evaluation method |
| --- | --- |
| Processing activity coverage | Share of activities with recorded owner, purpose, controller/processor, and data flows |
| Subprocessor coverage | Share of flows with documented onward processors and verification status |
| Classification quality | Share of assets sent to processors with clear data categories and sensitivity labels |
| Lifecycle coverage | Share of activities with retention policies, end events, return/delete mechanisms, and owners |
| Technical control coverage | Share of flows audited for permissions, log protection, export limits, and backup/test protection |
| Update lag | Time from integration/location/subprocessor change to inventory update |
| Deletion evidence | Share of completed deletion requests with confirmation matching scope and obligations |
| Detected drift | Count of unapproved processors/integrations, over-scoped transmissions, or mismatched labels |

Metrics are governance tools, not reasons to mark "complete" while information remains unverified. Statuses like `DISCOVERED`, `PENDING_REVIEW`, `APPROVED`, `SUSPENDED`, `OFFBOARDED` can track **review state**, separate from data classification labels.

## 13. Common mistakes when inventorying data processors

1. **Labeling every vendor a processor:** a vendor may be an independent controller or hold different roles per activity. Inspect actual purposes and decision authority.
2. **Recording only company names without processing activities:** fails to show which data categories the vendor receives, why, and what it may do.
3. **Omitting subprocessors:** data flows onward to OCR, storage, customer support, analytics, or AI tools absent from the inventory.
4. **Checking the product UI to conclude data is deleted:** misses caches, temporary files, logs, backups, error queues, and indexes.
5. **Treating UI masking as end-to-end flow protection:** raw payloads may already have been sent intact to the processor.
6. **Uncontrolled copying of production to test/staging:** secondary environments often have broader permissions or unclear retention.
7. **Substituting classification labels for access control:** even `CONFIDENTIAL` data requires restriction by task, tenant, purpose, and recipient.
8. **Treating vendor marketing claims as deployment evidence:** inspect configurations, contracts, inputs/outputs, and concrete flows.
9. **Failing to re-assess when purpose or tech changes:** an integration used for ticket support may expand into model training or advertising without review.
10. **Storing real data in the inventory:** creates an unnecessary sensitive repository, raising risk and governance overhead.

## 14. Lab exercise

A company operating a retail app runs the following activities:

- **A.** Uses an email service to send delivery notices; the recipient needs only email address, message template, and tracking ID.
- **B.** Uses an external support platform for tickets; the platform calls an OCR service to read identity document photos uploaded by customers.
- **C.** Uses a third-party error analytics tool; logs currently contain tokens and verbatim request bodies.
- **D.** A development team copies the production database containing customer profiles into a cloud test environment.
- **E.** The ticket provider announces changes to its backup storage provider and data processing region.

**Requirements:** Identify which activities may involve processors/subprocessors; minimum details to record in the inventory; cases needing blocking or remediation before continuing; and which events require re-evaluating roles, permissions, contracts, and deletion mechanisms.

### Suggested answers

| Activity | Analysis and action |
| --- | --- |
| A | Email service may be a processor if sending under instructions. Record notification purpose, minimal data, recipient, retention, and prohibit out-of-scope reuse. |
| B | Ticket platform may be a processor; OCR may be a subprocessor. Inventory both images and OCR text, sensitivity labels, processing locations, permissions, masking, logs, subprocessors, and deletion of derived copies. |
| C | Error analytics tool may be a processor per service purpose. Block/fix logging of secrets and sensitive request bodies, filter logs at source, review already-sent data, and control retention. |
| D | Identify cloud entity and role per activity, and review the test environment. Prefer synthetic data; halt unnecessary or unauthorized copying of real data. |
| E | Review changes to subprocessor, processing region, backup store, contracts, sharing conditions, access controls, and deletion capability before approving within applicable scope. |

**Follow-up question:** If the enterprise deletes a customer's ticket in the source application, can the deletion request immediately be marked complete? **Not necessarily.** Cross-check policy scope against OCR outputs, attachments, caches, logs, backups, the ticket platform, and subprocessors. Completion should be recorded only when required steps and corresponding evidence are satisfied; valid retention exceptions must be documented explicitly.

## Key takeaway

**Data processor is the role of a party processing data on behalf of a controller in a specific activity.** To govern properly, the data inventory must connect **purpose → accountable entity → data category/label → system/processor/subprocessor flow → permissions and controls → retention/return/deletion**. This ensures classification and minimization policies are enforced across external services, logs, copies, test data, backups, and AI flows—not just in the origin system.
