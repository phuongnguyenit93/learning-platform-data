# Data owner accountability: Responsibility and answerability of data owners in classification and minimization

> **Chapter:** Governance  
> **Topic:** Data owner accountability  
> **Module:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Design data classification and minimization policies from inventory and sensitivity labeling to defining intended purposes and sharing scope. Learners apply masking, collection limitation, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Explain **data owner accountability** and distinguish the accountable owner from **data steward, technical custodian, service owner, security/privacy team, and legal roles**.
2. Assign owners for **datasets, domains, fields, purposes, processing activities, consumers/recipients, and derived copies**, avoiding situations where “someone manages the server, but nobody decides whether the data is necessary”.
3. Build an **ownership registry, RACI, decision rights, delegated approval, fallback/escalation**, and conflict-of-interest avoidance principles.
4. Design workflows for owners to approve **classification, field necessity, collection scope, access, internal reuse, third-party sharing, retention, deletion, and exceptions**.
5. Distinguish **owner approval** from **technical enforcement** and **independent verification**; never use a single signature or a DONE ticket to conclude that every system is compliant.
6. Link owner decisions to **policy version, source/recipient/purpose/field/record scope, effective period, review schedule, and evidence**.
7. Test owner accountability across **schema drift, SDK autocapture, raw logs, database overfetch, CDC, AI/RAG, analytics, SaaS, and backup/restore**.
8. Evaluate accountability when handling **data subject requests, incidents, emergency access, legal holds, retention exceptions, and external processors**.
9. Design a **decision ledger, minimal audit metadata, policy-as-code YAML, PostgreSQL SQL, Java/Spring Boot, and JUnit** using synthetic examples.
10. Measure governance effectiveness using **ownership coverage, overdue decisions, unapproved fields, exception age, target verification, and residual unknowns**, rather than merely counting closed tickets.
11. Practice a multi-tenant logistics case study and build a checklist for owners when approving data changes.
12. Distinguish internal operating standards from **applicable legal/contractual obligations**; do not assume every organization shares a single fixed title structure or approval deadline.

## 1. What Is Data Owner Accountability?

**Data owner accountability** is the mechanism by which an organization-designated person or role **holds authority to make or bear ultimate responsibility for decisions about data within a defined scope**, supported by rationale, boundaries, and auditable evidence. It does not necessarily mean that person **creates the data, holds legal property title, directly stores it, executes SQL, or personally bears every statutory obligation**.

In this module, the core question for a data owner is:

> “What purpose does this data serve, to what level of detail is it needed, who may process/share it and for how long, and what evidence shows the decision has been carried out?”

A platform team may operate PostgreSQL very well yet have no idea whether **recipientPhone is needed for a delivery status dashboard**. A data scientist may use a valid service account yet still select **the full customer profile** when only an order count is needed. Owner accountability must **connect business purpose with technical controls**.

### 1.1. An Owner Decision Has Three Parts

1. **Justification:** Approved purpose, business utility, sensitivity assessment, and field/record necessity.
2. **Authorization:** Who may use which data, for which operations and recipients, under what timeframe/conditions.
3. **Assurance:** Enforcement results, evidence sources, observability limits, and when re-review is required.

Paper approval alone is insufficient. If an analytics SDK still sends raw phone numbers, an owner approval for “minimization” is merely **intent**, and the system has not proven compliance.

### 1.2. Accountability Is Not an isOwner Flag

A Boolean in a data table such as `ownerApproved=true` does not state **who approved, for which purpose, which data version, which recipient, whether there is an expiration date, whether the decision has conflicts, or whether enforcement evidence exists**. A **scoped decision record** and an appropriate workflow are required.

### 1.3. Governance Does Not Replace Legal Liability

In some ecosystems, terms such as “data controller”, “processor”, or “DPO” carry distinct legal meanings. An internal **data owner** title is not automatically synonymous with those roles, and designating an owner does not absolve the organization of obligations under law or contract. This lesson focuses on **operating governance**; specific legal requirements must be confirmed for each situation.

## 2. Distinguishing Data Owner from Steward, Custodian, and Other Roles

| Role | Primary decisions / accountability | What must not be assumed |
| --- | --- | --- |
| **Business data owner** | Intended use, field necessity, classification/sharing/retention within authority | Operates databases directly or self-approves legal exceptions |
| Data steward | Maintains definitions, quality, inventory, data contracts, conducts reviews | May unilaterally downgrade labels or open recipients beyond delegated scope |
| Technical custodian/platform | Storage, encryption, backup, IAM, pipelines, and technical enforcement | May authorize any data collection merely because of admin access |
| Service/product owner | Features, SLAs, service operations, implementation responsibility | Automatically owns every dataset read by the service |
| Security team | Risk assessment, guardrails, incident response, independent control testing | Replaces business owner in determining utility of each field |
| Privacy/legal | Legal rules, data subject rights, holds/exceptions, and advisory/approval when assigned | Automatically knows all technical copies without lineage |
| Compliance/audit | Reviews evidence, inspects process and adequacy | Approves every operational business request |
| Data engineer | ETL, schema, quality, lineage, and projections | May unilaterally decide to share raw PII with BI |
| Domain architect | Boundaries and integration design | Assigns classification “Public” simply because an API is public |
| Processor/vendor | Processes according to contractual scope/role | Owns organizational decisions over all data |

### 2.1. The Owner Is Not “the Person with the Most Privileges”

A DBA has technical privileges to read/delete records but does not inherently hold a **business purpose** for doing so. Conversely, an owner has authority to approve scope but **should not be able to bypass all controls** or directly inspect raw secrets.

### 2.2. How Do Steward and Owner Collaborate?

The steward prepares **inventory, field descriptions, access reports, lineage, proposed classifications, and change impacts**. The owner reviews **purpose and need-to-know** and then decides or routes to the proper approver. The custodian implements **DTOs/SQL views/IAM/retention jobs**, and the verifier checks **effective state**. One person may hold multiple roles in a small organization, but **separation/compensating reviews must be explicitly recorded** for high-risk decisions.

### 2.3. Do Not Assign Ownership from a “created_by” Column

The person who created a table or uploaded the first file is rarely the business owner throughout the lifecycle. An owner needs **decision authority within the domain and active responsibility**, backed by a handover process when changing teams or leaving the organization.

## 3. Ownership Boundaries: Data Asset, Purpose, Recipient, and Lifecycle

A “Customer” entity may be used for checkout, delivery, support, analytics, and legal evidence. Assigning one global owner without clearly dividing **decision rights by context** can cause the owner to approve too broadly or fail to take responsibility for downstream copies.

### 3.1. Multiple Dimensions to Describe

| Dimension | Question |
| --- | --- |
| Data asset/domain | Who is accountable for the business meaning of Order/Customer/Payment? |
| Field/category | Which classification applies to recipientPhone, GPS, deliveryNote, image evidence? |
| Purpose/processing | May fulfillment, anti-fraud, marketing, or AI support use the field? |
| Record scope | Which tenant/case/assignment/time-window applies? |
| Collection point | What do forms, SDKs, APIs, OCR, event producers, and ETL collect? |
| Consumer/recipient | Which service, team, or vendor/project/account receives it? |
| Operations | Do read, update, export, infer, share, delete, and restrict differ? |
| Retention/hold | What is the start trigger and retention/exception policy per asset/copy? |
| Derived/backup targets | Who is accountable for search indexes, analytics, DLQs, and backups? |
| Region/subprocessor | Where does data go, and who has authority to approve transfers? |
| Version/time | Until when is the decision valid, or what changes require re-review? |

### 3.2. A Data Owner Cannot Be Accountable Without Scope

Saying “Head of Data owns everything” without **scope, a delegated decision table, an owner backup, managed assets, and evidence paths** is hard to operate. Design ownership by **assetRef + domainRef + purposeRef + decisionType** at sufficient granularity to eliminate blind spots.

### 3.3. One Subject Record Can Have Multiple Decision Owners

OrderStatus may belong to Logistics, PaymentSettlement to Finance, and customer consent to the Privacy/Marketing policy owner; an event aggregating all three must not automatically grant rights based on whoever “owns the API endpoint”. Define **contributing owners** and conflict-resolution rules inside the data contract.

## 4. Data Owner Accountability Across the Lifecycle

~~~mermaid
flowchart TD
    A[Asset inventory and lineage] --> B[Assigned accountable owner]
    B --> C[Classification and purpose decisions]
    C --> D[Minimize fields, rows, precision and copies]
    D --> E[Access and sharing contracts]
    E --> F[Enforce in API, DB, events and SDK]
    F --> G[Observe drift and actual use]
    G --> H[Retention, holds and subject requests]
    H --> I[Deletion, restrictions and restore controls]
    I --> J[Per-target evidence and review]
    J --> C
~~~

### 4.1. The Owner Appears Beyond Just the Approval Step

- **Before collection:** Determine which fields must be collected and at what precision/frequency.
- **At storage/read:** Classification, who has access, and how tenant isolation is enforced.
- **At sharing:** Recipient-specific field/row allowlists and purpose.
- **At transformation:** Whether derived data, search/AI/analytics remains linkable.
- **At retention expiry:** Retain/delete/restrict per policy and exceptions.
- **Upon request/incident:** Decide scope, coordinate technical execution, and inspect copies.
- **Upon system change:** Re-review schema, new SDKs, vendors, data types, and restores.
- **At end of processing:** Accept/mark residual UNKNOWN and properly scoped evidence.

### 4.2. Accountability Does Not Mean Performing Every Operation Personally

An owner may delegate review preparation to stewards and implementation to data engineers. However, **delegation must be scoped and accountability must remain traceable**; do not shift all responsibility onto the SQL author after an owner approves an overly broad data flow.

### 4.3. The “Approved but Not Verified” Principle

An approved request does not mean production emits only the approved fields. The data owner must have a **feedback loop from enforcement and monitoring**, especially along hard-to-see paths: SDK analytics, APM, CDC, vendors, and AI tools.

## 5. Building a Data Ownership Registry

Without an ownership registry, a privacy incident often turns into a chain of bounced tickets between teams. At a minimum, the catalog should contain enough information to know **who is asked to decide and who verifies**.

### 5.1. Recommended Fields

| Field | Meaning |
| --- | --- |
| assetRef / domainRef | Governed data object or group |
| ownerRoleRef / accountableOwnerRef | Current accountable role/person |
| backupOwnerRef | Authorized substitute within scope |
| stewardRef | Person maintaining metadata and coordination |
| technicalCustodianRef | Team operating storage/processing |
| classificationPolicyRef | Taxonomy and sensitivity levels |
| purposeCatalogRefs | Approved processing purposes |
| collectionContractRefs | Forms/SDK/API/ingest boundaries |
| allowedFieldSetRefs | Fields and nested paths per purpose |
| dataSubjectCategoryRef | Data category and associated rights |
| consumerRecipientRefs | Internal roles/vendors/projects |
| retentionPolicyRefs | Retention and hold policies |
| lineageGraphRef | Sources, derived targets, copies |
| exceptionRegisterRef | Exceptions with scope and expiry |
| decisionPolicyRef/version | Owner's decision authority |
| lastReviewedAt/reviewTrigger | Evidence freshness |
| evidenceIndexRef | Links to decisions and verification results |
| ownershipState | ACTIVE/DELEGATED/VACANT/IN_DISPUTE |
| securityPrivacyReviewRef | Risk-based review role |

### 5.2. Avoid Storing Raw Sensitive Data in the Catalog

The catalog can store **field names/categories, purpose, source, schema version, and lineage refs** without storing identity document images, phone numbers, emails, or a full CustomerEntity. Even metadata about a sensitive dataset still requires permissions and retention.

### 5.3. The Registry Must Be Consumed by Real Systems

If a service still hardcodes a different list of fields, the ownership registry is merely documentation and will drift. Design links to **CI data contracts, IAM/PDP, DLP monitoring, retention workers, and privacy request workflows**; nevertheless, **policy stored != policy enforced**.

### 5.4. Unknown Owner Is a State That Must Be Handled

A newly discovered dataset with an unknown owner must not automatically be treated as Public or automatically approved for export. The organization may **restrict collection/sharing, require triage, and assign an accountable owner**, with controlled exceptions when business continuity demands an audited decision.

## 6. Process for Assigning an Owner and Accepting Accountability

A notification email saying “you are the data owner” does not create accountability if the designee does not know the assets, authority, and monitoring tools.

### 6.1. Recommended Process

1. **Identify asset:** Domain, sources/consumers, field categories, purposes, and copies.
2. **Propose accountable role:** Select the party with authority to decide business purpose and necessity.
3. **Validate scope:** Bind the owner by dataset/purpose/decisionType, not vaguely.
4. **Confirm supporting roles:** Steward, custodian, security/privacy, backup owner.
5. **Accept ownership:** The authorized person confirms the assets and delegated authority.
6. **Review baseline:** Classification, field necessity, sharing, retention, exceptions, backlog.
7. **Connect workflows:** Assign approval queues, alerts/on-call, and data subject requests.
8. **Publish registry:** Versioned metadata and effective date; appropriate ACLs.
9. **Set review triggers:** New field, purpose change, new vendor, ownership transfer, incident.
10. **Transfer responsibly:** Hand over pending decisions, exceptions, incidents, and copies.

### 6.2. When an Owner Transfers Roles

Do not let approvals routed to an inactive account turn into auto-approve. Test **deprovisioned owner, backup delegation, reassigning open requests, expiring old approvals**, and recording history. A new owner must review **pending risks and existing exceptions**, rather than merely receiving an asset list.

### 6.3. When Multiple Teams Dispute Ownership

If Customer/Order spans domains, do not leave the ticket ownerless. Establish an **interim accountable owner/escalation path** per governance charter, separating the business decision owner per field/purpose from the technical custodian of shared infrastructure.

### 6.4. When There Is No Real Owner

**VACANT/UNKNOWN_OWNER** is a finding with risk and an escalation owner, not an excuse for a data engineer to self-approve sending raw data to a vendor. Restrict risky operations until reviewed under policy.

## 7. Practical RACI and Decision Rights

RACI clarifies **Responsible (executes), Accountable (answerable for outcome), Consulted, Informed**, but each step must specify decision type, approval scope, and escalation point.

### 7.1. Example RACI for a Delivery Service

| Decision / activity | Data owner | Steward | Platform | Security/privacy | Product |
| --- | --- | --- | --- | --- | --- |
| Approve purpose and fields to collect | A | R | C | C | R/C |
| Maintain inventory/classification proposal | A | R | C | C | I |
| Implement API/DB allowlist | A for scope | C | R | C | C |
| Test cross-tenant data access | A for data contract | C | R | C/R | I |
| Approve recipient-specific sharing | A | R | C | C/R per policy | C |
| Configure/enforce log minimization | A for data | C | R | C/R | I |
| Approve retention/exception within authority | A for scope | R | C | C/R or other approval | C |
| Execute deletion/restriction | A for decision | C | R | C/R | I |
| Verify per-target evidence | A receives result | R | R | C/independent review | I |
| Triage data incident | A for business scope | R/C | R | R/incident lead | I |

**This RACI is illustrative only** and does not dictate which role security/legal must play in every organization. If an operation requires legal or another approval authority, **the approved charter must state so explicitly**. A single “A” in a table does not grant authority to override all policies.

### 7.2. One Accountable Owner per Decision

For cross-domain decisions, designate **one party accountable for coordination and final decision per the charter**, with explicit consulted/required approvers; never turn “5 people marked A” into nobody actually having to decide. When legal/security approval is mandatory, store **approval dependencies** as well rather than relying on a stripped-down RACI.

### 7.3. What Can Be Delegated to a Steward?

An owner may allow a steward to **prepare classification proposals, review known-safe fields within an allowlist, and coordinate evidence**. However, a steward should not be assumed authorized to approve **new Restricted recipients, extended retention, or bulk exports**. Delegation must carry **scope, amount/risk limits, expiry, re-review, and revocation**.

## 8. Conditional Decision Rights and Approval Limits

An owner who approves data for one purpose is not automatically authorized to approve every purpose. Authority must be partitioned by **action × asset × purpose × recipient × sensitivity × time**, satisfying approved review dependencies.

### 8.1. Decision Rights Matrix

| Action | Decision criteria | Dependencies to verify |
| --- | --- | --- |
| Approve new field collection | Purpose, necessity, category, precision | Privacy/security review per risk |
| Lower classification | Evidence of actual content/risk | Taxonomy/policy authority |
| Approve bulk export | Record/tenant scope, recipient, expiry | IAM, third-party contract, DLP |
| Enable SDK session replay | Fields masked/collected, vendor | Privacy/security/technical controls |
| Approve AI prompt context | Data categories and tool scope | Provider/retention/rights |
| Extend retention | Justification, holds/obligations | Legal/privacy or records authority |
| Approve hold exception | Specific assets, reason, expiry | Authorized legal/security process |
| Revoke vendor access | Access and copy impact | Service owner/processor management |
| Approve deletion outcome | Targets and exception evidence | Technical verifier, current decisions |
| Approve owner delegation | Recipient role, limits, expiration | Governance charter |

### 8.2. Approvals Must Be Time-Bound and Versioned

A decision approving “sharing recipientPhone with the assigned courier” does not automatically permit **all future couriers** or **any analytics vendor**. When an assignment/purpose ends or a contract version changes, re-evaluation is required.

### 8.3. Emergency/Break-Glass Is Not Unlimited Authority

During an emergency, narrow process-approved access may be needed. Test **actor, reason, target, expiry, audit, post-use review, and actual effect**; never turn off classification/tenant isolation for all users.

### 8.4. Conflicts Must Have an Escalation Path

If a business owner wants to retain data longer, but a legally confirmed retention policy forbids it, the owner **cannot self-override** via ticket. It is necessary to **escalate, document rationale, select compliant alternatives, and verify**.

## 9. Accountability for Classification and Labels

Classification is the foundation for authorization, masking, DLP, sharing, and retention. Yet a “Confidential” label lacking an owner, version, and decision may fail to reflect actual content.

### 9.1. What Must the Owner Approve?

- Data categories and sensitivity according to the organizational taxonomy.
- Field/column/document labels, nested metadata, and free-text paths.
- Purposes and recipients corresponding to each label.
- Default handling for **unclassified/unknown fields**.
- Propagation to CSV/PDF/ETL/events, search indexes, and AI chunks.
- Label conflicts between content classifiers and source metadata.
- Reclassification when purpose or record context changes.
- Effective date/version and downstream policy impact.
- Evidence that labels are enforced at runtime.
- Regular reviews when taxonomy/vendor/technology changes.

### 9.2. A Label Is Not Permission to Use

A field labeled Internal may still be **unnecessary** in status analytics; a Restricted field may be used in an authorized task without broad sharing rights. The owner approves **minimum necessary processing** separately from the sensitivity label.

### 9.3. When Classifier and Owner Disagree

If an automated classifier reports Restricted while the catalog records Public, the system needs a **conflict state, temporary restricted handling per policy, a reviewer, and evidence**. Do not silently pick the lower label just to make CI green.

### 9.4. Derived Data Must Be Re-Evaluated

OCR-extracted text, vector embeddings, aggregate counts, or tokenized IDs may remain linkable. Do not automatically strip ownership/classification when data is hashed, masked, or loaded into BI.

## 10. Accountability for Purpose and Field Necessity

A feature can still function while collecting extra fields. The owner must prove **each field and level of detail is genuinely necessary** for the approved business outcome, rather than citing “might be useful later”.

### 10.1. Example Field-Purpose Matrix

| Field | Delivery by assigned courier | Status lookup | Status analytics |
| --- | --- | --- | --- |
| orderRef opaque | Yes, valid assignment | Yes, with authorization | No raw ref unless needed |
| deliveryStatus | Yes | Yes | Event/latency category if needed |
| recipientPhone | Potentially, task-scoped | No | No |
| deliveryAddress | Potentially, task-scoped | No | No |
| recipientName | Potentially, per task | No | No |
| exactGPS | Only if approved precision | No | Not by default |
| deliveryNote free-text | Potentially per task | No | No |
| proofDocument | Only for authorized task | No | No |
| proofAvailable boolean | Potentially | Potentially | Not by default |
| accessToken | Auth boundary only | Not in data output | No |
| statusUpdatedAt | Potentially | Potentially | Bucket/time band if needed |
| tenantRef | Internal trusted auth scope | Internal auth scope | Not as raw client label |

This is an **illustrative matrix**, not a fixed requirement for every carrier. The owner must ask **which case, why, who receives it, when it stops being needed, and what breaks if the field is omitted**.

### 10.2. Checking Row Scope, Precision, Frequency, and Retention

- **Row scope:** A courier needs assigned orders, not the entire tenant.
- **Precision:** Zone/coarse ETA may suffice instead of exact GPS.
- **Frequency:** On-change updates may suffice instead of continuous tracking.
- **History:** Current status may not require full history.
- **Copy count:** Full request bodies are not needed in app logs and APM.
- **Retention:** Post-purpose handling must follow policy.
- **Recipient:** A status partner needs status, not full contact details.
- **Unknown fields:** Do not collect first and review later.

### 10.3. Evidence of Field Necessity

A decision should reference the **user story, domain invariant, report requirement, expected behavior test, field/row scope, and approved alternatives**. There is no need to log raw customer examples to prove necessity; use **synthetic fixtures or aggregated metadata**.

### 10.4. “We Have Always Collected This” Is Not Enough Evidence

A historical schema is a source for detecting drift/backlog, not an approved baseline. The data owner must have authority to **deprecate fields, require contract migrations, stop collection, and purge copies**.

## 11. Owner Responsibility When Designing Collection Points

Data is not collected only through forms. SDKs, gateways, APMs, mobile sensors, browser tags, OCR, event brokers, and batch importers can capture data **before the business service ever applies a projection**.

### 11.1. Checklist for a New Collection Point

| Question the owner must resolve | Minimum evidence |
| --- | --- |
| What data does the feature/purpose need? | Approved purposeRef, business output |
| Are fields/rows/precision/frequency minimized? | Contract and negative tests |
| Across which boundaries do users/partners supply data? | Source/collector inventory |
| Is data read from device/third parties? | SDK/tool/connector config |
| Does raw content enter logs/APM/analytics? | Safe telemetry design and test |
| To which provider/region is data sent? | RecipientRef and contract |
| How is data handled when the purpose ends? | Retention/deletion and copy map |
| Does changing SDK version trigger extra autocapture? | Versioned network test |
| Are there unknown fields or nested attributes? | Schema allowlist/default-deny |
| Are owner approval and independent verifier in place? | DecisionRef, test evidence |

### 11.2. Analytics SDK Example

A product owner asks to measure how long it takes to open the status screen. The mobile SDK enables autocapture and sends **full form state**, including phone and delivery note. The shipment domain data owner must coordinate with **product/service owner, SDK steward, and security** to establish that the event only needs `screenRef`/`latencyBand`; **the mobile team is responsible for implementing** the allowlist, while the owner is accountable for **approving scope and reviewing evidence of actual emitted bytes**.

### 11.3. Do Not Test Only the Inbound Schema

A status API may have a clean request/response schema while the application logger still prints `CustomerEntity`. Owner reviews must cover **processing and copies**, not just DTOs returned to callers.

### 11.4. New Field Lifecycle

~~~text
Proposal for new field
  -> Purpose and necessity proof
  -> Category/classification decision
  -> Data owner approval + required reviews
  -> Contract/schema/IAM/retention update
  -> CI and synthetic negative tests
  -> Controlled rollout + runtime drift monitoring
  -> Periodic review and field deprecation
~~~

A field appearing in production prior to the decision step does not automatically gain approval simply because the pipeline ingested it without errors.

## 12. Accountability for Access Control and Authorization

The owner decides **who should access which parts of the data**, while custodians/security implement and test **effective permissions**. Separate **business need-to-know** from **technical privilege**.

### 12.1. What an Access Decision Needs

- Actor role/principal category, service/workload identity.
- Purpose/task: ticket support, delivery, accounting, analytics, etc.
- Permitted asset/field categories, nested/masked views.
- Row scope: tenant, assigned case, region, and timeframe.
- Operations: read, search, export, update, delete, infer.
- Context: device, network, risk, approval lifetime where relevant.
- Delegation/grant expiry and revocation.
- Exceptions/break-glass and independent review.
- Evidence of **effective** IAM/DB/API policy, not just the grant request.

### 12.2. Service Account Privilege Risks

A worker granted `SELECT` on the entire `Customer` table just to process status events may fetch unneeded contact details. The owner should approve **least-privilege tables/views/projected columns, trusted tenant predicates, and limited exports**; platform enforces them. If a DB role holds broad grants for operational reasons, **compensating service-level controls and auditing** are required.

### 12.3. Verifying Revoked Access

When a courier assignment ends, the courier's contact access must be revoked per policy. Test **session/token caches, pending exports, indexed copies, delegated roles, and effective download denial**. A `REVOKE_DONE` ticket does not guarantee old tokens no longer work.

### 12.4. One Owner Does Not Approve All Special Access

For privileged access, emergency recovery, or protected evidence, the charter may require security/legal approval. The owner provides **business scope**, without bypassing independent control gates.

## 13. Accountability for Internal Data Reuse

Data properly collected for delivery is not automatically valid for **marketing, model training, fraud analytics, BI exploration, or experimentation**. Changing purpose is a new governance decision.

### 13.1. Distinguishing Source Owner and Consumer Owner

A Logistics `Customer` dataset may be consumed by the BI team. The **Logistics data owner** governs the source and sharing conditions; the **BI/analytics consumer owner** is accountable for purpose, transformations, audience, access, and downstream copies of the approved use case. Both sides' decisions require **a contract/linkage**, not a unilateral sign-off.

### 13.2. Internal Use Checklist

| Question | Outcome the owner needs |
| --- | --- |
| Has the new purpose been approved? | purposeRef and legal/privacy assessment when needed |
| Can aggregate/coarse data be used instead? | Necessity alternatives |
| Are direct identifiers required? | Field-by-field justification |
| Does joining datasets increase linkability? | Re-identification risk review |
| Who views the dashboard or exports? | Access/recipient scope |
| Are there downstream AI/vector/search targets? | Derived copy inventory |
| Does consumer retention differ from source? | Separate policy and disposal path |
| Does the consumer run bulk reads/`SELECT *`? | Projection queries and permissions |
| Are there automated pipelines outside the catalog? | Lineage/runtime discovery |
| What happens on subject correction/deletion? | Sync and replay reconciliation |

### 13.3. Internal Does Not Mean Unrestricted

An internal channel may forward to SaaS analytics with subprocessors or expose data beyond the team with a need-to-know. “Internal only” is insufficient; **actor, purpose, field, tenant, operation, and actual recipients** are required.

### 13.4. Data Contracts Must Be Testable

An owner may approve **`statusEvent` V2 containing `partnerShipmentRef`/`status`/`time`** instead of raw `OrderEntity`. CI schema tests and sandbox broker payload captures prove **the producer emits no extra phone/address fields**. A backward-compatible optional field is not automatically purpose-compatible.

## 14. Ownership for Third-Party Sharing

A “signed contract” vendor does not automatically earn the right to receive every field in a domain. The owner must specify **minimum shared fields, row/time scope, purpose, onward use, retention, and offboarding** per integration.

### 14.1. Recipient-Specific Contract

| Property | Hypothetical example |
| --- | --- |
| recipientRef | SYN-STATUS-PARTNER |
| purposeRef | shipment_status_sync |
| ownerRef | LOGISTICS-DATA-OWNER |
| permittedFields | partnerShipmentRef, status, occurredAt |
| deniedCategories | personal.contact, exact_location, free_text |
| rowScope | assigned shipments in approved tenant |
| transport | approved webhook via authenticated connector |
| retentionPolicyRef | PARTNER-STATUS-LIFECYCLE |
| onwardUsePolicyRef | approved processing only |
| verificationRefs | schema, network and recipient tests |
| reviewTriggers | new field/partner/region/subprocessor/purpose |

This is an **illustrative model**, not a legal contract or real endpoint. The organization must maintain **owner and legal/vendor governance** aligned with its agreements.

### 14.2. Testing the Actual Transmission Path

An owner should not approve based solely on a mapping spreadsheet if the live producer actually emits extra fields or the gateway/APM captures raw bodies. Inspect **request/response bytes, nested properties, HTTP headers, Kafka keys, file exports, retries/DLQ, and vendor test sinks** in a synthetic environment.

### 14.3. Who Decides When a Vendor or Subprocessor Changes?

Vendor management and security/legal may handle contractual/processor assessments; the owner is accountable for **impacts on data categories, fields, purposes, and the sharing contract** in the domain. Do not skip review simply because a vendor switches endpoints while keeping the same API payload.

### 14.4. Offboarding Is Different from Deleting Copies

Revoking OAuth tokens or deleting vendor users blocks future access but does not automatically recall **downloaded CSVs, archived files, or subprocessor backups**. The owner needs **per-target evidence and limitations** before confirming closure.

## 15. Owners Must Cover Storage, Copies, and Test Data

A data asset can replicate across **primary DB, read replicas, caches, event outboxes, DLQs, object versions, BI, search indexes, AI embeddings, QA snapshots, logs, and backups**. If the registry lists only the primary database, the owner cannot account for actual data exposure.

### 15.1. Copy Responsibility Mapping

| Data copy | Operational custodian | Owner accountability |
| --- | --- | --- |
| Primary DB | Database team | Approved fields/rows/retention/access |
| Cache | App/SRE | TTL, invalidation, sensitive data scope |
| Event broker and DLQ | Messaging platform | Event contract and replay/retention decisions |
| CDC raw lane | Data platform | Who can subscribe, projections, and copies |
| Analytics warehouse | BI/data platform | Purpose, aggregate vs raw, access/retention |
| Search/OCR index | Search/media team | Derived text and deletion/correction |
| AI/RAG vector store | AI platform | Scope, tool access, provider/log lifecycle |
| Customer support SaaS | Vendor admin | Approved synced fields and processor obligations |
| Test/staging clone | QA/platform | Synthetic/source restrictions and cleanup |
| Backups/DR | Infrastructure | Restore controls and retention policy |
| Logs/APM | Observability/SRE | Metadata-only telemetry, data category controls |

### 15.2. Source Owner and Derived Owner

If a raw proof-of-delivery PDF is OCR-processed and indexed, the **source data owner** decides classification/eligible uses, while the **search/AI consumer owner** is accountable for effective controls over index/embedding data paths. Define **co-ownership responsibilities** so nobody claims “that is another team's copy”.

### 15.3. Production Data in Nonprod

A data owner must participate in deciding **whether source data is needed for testing, whether synthetic data suffices, which masking/tokenization is genuinely safe, who has access, and how long it is kept**. Never assume test DBs are exempt from classification and retention. A “masked” production clone can still be linkable.

### 15.4. Copy Inventory Is Living Data

CI deploys, new integrations, restores, SDK releases, or incidents can create new targets. Owners need **review triggers and lineage drift signals**; do not wait for an annual inventory cycle to discover an unapproved raw data lake.

## 16. Accountability for Logs, Telemetry, and DLP

Observability and security monitoring have legitimate needs, yet capturing **raw phone numbers, Authorization headers, full request bodies, prompts, or PDF OCR** by default can become excessive collection.

### 16.1. Decisions the Owner Needs to Make

- Which **event categories** must be audited for security/operational purposes.
- Whether raw values are needed or only **field category, event type, outcome, policy/version**.
- Which metrics can be aggregated rather than tracked per-user.
- Whether trace/metric labels contain linkable identifiers.
- Which vendor/APM/SIEM receives data and onward processors.
- Who has permission to view evidence, the investigation vault, and raw excerpts if mandatory.
- Corresponding retention/holds for application logs and security logs.
- Whether DLP alerts automatically attach matched sensitive substrings.
- Error path/request body instrumentation after SDK upgrades.
- Tests verifying effective redaction in a production-like sandbox.

### 16.2. The “Monitoring Without Creating New Leaks” Rule

Instead of logging a user's phone number to prove a field was collected, telemetry can record:

~~~json
{
  "eventRef": "SYN-OBS-041",
  "collectionPointRef": "STATUS-API-V2",
  "policyVersion": "DATA-MIN-V5",
  "violationCategory": "personal.contact",
  "unexpectedFieldCount": 1,
  "decision": "REJECT",
  "evidenceRef": "SYN-EV-041"
}
~~~

This is an illustrative event. **`eventRef`/`evidenceRef`** may still be linkable and require access controls and retention, yet it avoids creating raw phone copies across a broad SIEM.

### 16.3. A DLP Match Does Not Prove Policy Success

A scanner reporting “Restricted detected” after a file already reached an external sink is an **enforcement FAIL**. Review results delivered to owners must separate **detected, decision, enforced, recipient received, copies disposed**, not just alert counts.

### 16.4. When Raw Debugging Is Needed

If an incident investigation requires it, use **justification, an approved restricted environment, a narrow time window, access auditing, and retention**. Never enable production-wide request-body logging indefinitely just to gather more samples.

## 17. Owner Accountability in Analytics and AI/RAG

An AI project may want to ingest user profiles, tickets, documents, and conversation histories; however, having an AI model does not make a purpose automatically valid. The data owner must approve **what/why/how long/which provider**, then inspect the actual code and tools.

### 17.1. AI Data Layers That Must Be Inventoried

| Target | Risk | Owner question |
| --- | --- | --- |
| Prompt/context | Full profile sent to provider | Can minimal context be used? |
| Retrieval tool | Cross-tenant document search | Tool authority/row scope? |
| RAG chunks | Raw sensitive sections | Is chunk/index scoped? |
| Vector embeddings | Linkability/inference | Still subject-related data? |
| Model traces | Raw prompts/completions | Can it be metadata-only? |
| Evaluation/benchmark | Copies production tickets | Can approved synthetic data be used? |
| Training/fine-tuning | New retention/consent/purpose | Is there an approved processing basis/purpose? |
| Multimodal OCR/images | Hidden text/GPS/identity | Are full files/pixels needed? |
| Provider caches | Onward processors/retention | Data handling contract? |
| Agent tool history | Bulk retrieval beyond task | Scoped tools and event records? |

### 17.2. Tool Permissions and Output Redaction Are Different

An LLM instructed “do not return phone numbers” may still have **received phone numbers in the prompt**. The owner must approve and verify **field/row projection before the model**; output DLP is only defense-in-depth.

### 17.3. AI-Derived Data Does Not Automatically Drop Out of Ownership

Embeddings or aggregates may remain linkable. Classification may be lowered or subject lifecycle obligations lifted only with a **documented assessment and evidence**, never simply because it is named “vector”.

### 17.4. Model/Provider Changes Are Change Events

Switching LLM vendors, enabling prompt logging, adding a new tool connector, or moving data to another region/subprocessor can all affect existing decisions. Trigger **owner/other required approvals** prior to rollout, accompanied by CI/integration tests.

## 18. Retention Ownership and Data Retention Decisions

Retention is not merely a database TTL. The owner is accountable for **alignment among purpose, business lifecycle, applicable policies, and actual copies**, without having unilateral authority to override legal obligations.

### 18.1. Retention Decision Record

| Attribute | Meaning |
| --- | --- |
| asset/field/targetRef | Which data, where |
| purposeRef | Why it is retained |
| startEventRef | Event from which retention is measured |
| retentionPolicyRef | Versioned approved policy |
| dataCategory/classification | Sensitivity and restrictions |
| exception/holdRef | Evidence for exception retention |
| allowedOperations | Preserve vs serve/process/share |
| downstreamCopies | Backup, search, vendor, logs |
| disposalMethodRef | Delete/restrict/crypto-erasure per system |
| verificationMethodRef | Target-level evidence |
| owner/approverRef | Decision authority |
| nextReviewAt/trigger | Re-evaluation schedule |

### 18.2. Do Not Set Arbitrary Durations

Saying “30 days for everything” can be wrong. Policy must account for **regulations, contracts, operations, record types, holds, and clock-start conditions**. In this lesson, `policyRefs` are used instead of asserting every enterprise must retain or delete within X days.

### 18.3. Retention Exceptions Must Be Narrow and Expirable/Reviewable

If an invoice is held due to a dispute, do not keep **analytics copies and app logs** as well merely because they share the same subject. The owner together with legal/records authority per the charter defines **scope, reason, expiry/review trigger, restricted use, and a deletion plan**.

### 18.4. Retention Config != Actual Disposition

Storage TTLs may not immediately remove object versions, backups, or DLQs. Owners need **evidence from technical custodians** covering processed targets, unprocessed targets, and unknowns; never sign off closed just because a lifecycle policy file exists.

## 19. Accountability for Deletion, Restriction, and Restore

When data is no longer needed or a deletion/restriction decision is issued, the owner is accountable for approving **the right targets and purposes**, coordinating with legal/security where needed, and tracking **per-target results**.

### 19.1. Target-by-Target Outcome

~~~text
Owner-approved scoped deletion:
  profile contact field       VERIFIED at source
  cache/session               VERIFIED invalidation
  search/OCR                   PENDING reindex
  analytics warehouse         APPLIED_REPORTED
  courier SaaS                 ACK_ONLY
  retained invoice            APPROVED_EXCEPTION
  backup/restore gate         UNKNOWN

Overall: PARTIAL, not "everything deleted"
~~~

These hypothetical states illustrate why `DONE` at the source must not be equated with done across the entire data graph.

### 19.2. The Owner Does Not Run Mass Delete Directly

Deletion/masking can affect records, evidence, and other individuals. The owner approves **scope/conditions**, workers execute with **authorization, idempotency, versioning, tenant checks, and auditing**, and an independent verifier checks compliance with policy. Owners should not be given a one-click wipe-all-databases button without guardrails.

### 19.3. Restricting Use Differs from Deleting

If a field is restricted from marketing, the data may still be needed for delivery or protected evidence depending on applicable rules. The owner needs **purpose-specific processing decisions**, rather than using one `isDeleted` flag for every state.

### 19.4. Restore Controls Against Data Resurrection

After restoring an old backup, **current deletion/correction/consent/restriction decisions** must be re-applied before serving traffic. The owner signs off on the architecture and **restore gate** testing, while custodians execute it; a successful DB recovery alone does not prove the privacy lifecycle is safe.

### 19.5. Missing Evidence Must Not Be Painted Green

If a vendor only returns HTTP 202 or a backup remains unverified, the status stays **PENDING/UNKNOWN**. The organization may make a closure decision with documented constraints under policy, but must not claim “all physical copies completely erased” without proof.

## 20. Accountability in Data Subject Requests

Requests for access, rectification, erasure, restriction, objection, consent withdrawal, or portability (where applicable) require coordination across multiple domain owners. A data owner **contributes asset/purpose/retention knowledge** rather than unilaterally deciding all statutory rights.

### 20.1. Allocation of Responsibilities

- **Privacy/case operations:** Intake, verification, applicability, notice/response under policy.
- **Data owner:** Identifies sources/fields/lineage, scope to act upon, purpose conflicts, business risks.
- **Steward:** Maps identifiers, asset inventory, reviews exceptions, aggregates evidence.
- **Technical custodian:** Executes scoped access/correction/delete/restrict/retention operations.
- **Vendor manager/processor owner:** Downstream tasks and contractual evidence.
- **Security:** Authorization, auditing, incident risk, unsafe disclosure checks.
- **Verifier:** Independent target-by-target outcome checks.
- **Accountable case owner:** Accurate status and response, managing pending/unknown items.

### 20.2. One Case Can Require Multiple Data Owners

A customer requests deletion of contact details, yet invoices must be retained and fraud evidence requires separate review. **Logistics/Finance/Security owners** make distinct decisions within their respective scopes. The case orchestrator must record **decision provenance and conflict resolution** rather than applying the broadest decision to every record.

### 20.3. Identity Verification Also Requires Minimization

Do not force users to upload identity documents for every request when lower-data verification methods match the risk. The data owner together with privacy/security can review **identity proof collection and retention** because the request flow itself can collect additional PII.

### 20.4. Do Not Invent One Universal Legal Deadline

Response deadlines, exceptions, and notification obligations depend on **applicable rules**. Operational owners coordinate deadline tracking under approved policies, avoiding hardcoded constants or treating vendor timeouts as an excuse to auto-close.

### 20.5. Report Outcomes Based on Evidence

If a request is granted and the source is corrected, the search index is out of sync, and a vendor lacks proof, the response must reflect **what was handled, remaining limits/exceptions, and next steps** at a safe, rule-compliant level—without exposing raw internal details or claiming everything is verified.

## 21. Lifecycle Review: Owners Must Proactively Re-Evaluate Decisions

Ownership is not a one-time name assignment. Decisions can become invalid when **features change purpose, data shifts category, personnel change roles, third parties switch subprocessors, or backends add data copies**.

### 21.1. Triggers Requiring Re-Review

| Trigger | Question to ask |
| --- | --- |
| Schema adds field | Does the field have an approved need and new classification? |
| New analytics/AI experiment | Is the new purpose valid and minimized? |
| SDK/observability upgrade | Does it auto-capture raw bodies, screen text, or location? |
| New vendor or region | How do recipients/processors and contracts change? |
| IAM role change | Who gained read/bulk export privileges out of scope? |
| Retention/hold change | Are storage/deletion clocks and exceptions still valid? |
| Subject request or deletion event | Which derived copies need updating? |
| Incident or DLP finding | What is the business impact and what controls need fixing? |
| Backup restore or migration | Were superseded decisions resurrected? |
| New classification signal | Do label/purpose/field mappings conflict? |
| Personnel/reorganization | Are owner/backups/delegations still valid? |
| Unused field/feature retirement | Can collection stop and historical data be disposed? |

### 21.2. Cadence Based on Risk and Change

- **Every impactful change:** Pre-release review.
- **Event-driven:** Owner vacancy, incident, new purpose/vendor, classification drift.
- **Approved periodic cycle:** Revalidation of assets/classifications/retention/exceptions.
- **Post-remediation:** Receive effective enforcement and disposition results.
- **Post-restore/replay:** Confirm current decisions were restored cleanly.

There is no fixed 30-day or quarterly cycle applicable to all data; cadence decisions must rest on **risk, criticality, and governance policy**.

### 21.3. Reviews Must End with a Decision

A meeting without an **owner, field/action scope, evidence, and follow-up** is just a discussion. Outcomes may be **KEEP_WITH_REASON, MINIMIZE, RESTRICT, RECLASSIFY, DEPRECATE, DELETE, ESCALATE** with a plan/targets and version.

### 21.4. Reviewing Historical Drift

A pipeline that has captured full raw addresses in logs since launch does not make that an acceptable baseline. The owner should evaluate **purpose necessity and available minimization alternatives**, then remediate backlog/copies within authority.

## 22. Staged Approval Workflow and Independent Verification

A governance decision should pass through **proposal → risk assessment → approval → enforcement → verification → periodic review**, rather than approving a proposal and immediately closing the ticket.

~~~mermaid
flowchart TD
    A[Change proposed] --> B[Identify asset owner and purpose]
    B --> C[Field/row/category/recipient assessment]
    C --> D{Required privacy/security reviews?}
    D -->|Yes| E[Consult and obtain scoped approvals]
    D -->|No| F[Owner decision]
    E --> F
    F --> G{Approved with conditions?}
    G -->|No| H[Denied / needs clarification]
    G -->|Yes| I[Implement policy and data contract]
    I --> J[Validate CI and sandbox emitted data]
    J --> K[Observe effective production rollout]
    K --> L{Scope enforced and evidence adequate?}
    L -->|Yes| M[Decision verified and scheduled review]
    L -->|No| N[Partial / remediate / escalate]
    N --> I
~~~

### 22.1. Approval Gates Must Be Explicit

| Stage | Output | What must not be assumed |
| --- | --- | --- |
| PROPOSED | Business request | Collection permitted |
| OWNER_REVIEWED | Owner reviews necessity | All required approvals obtained |
| CONDITIONAL_APPROVAL | Scope, expiry, conditions | Can launch without checks |
| APPROVED | Authorized decision | Implemented in production |
| ENFORCEMENT_REQUESTED | Task created | Worker finished |
| ENFORCEMENT_APPLIED | Config/code deployed | Bypass paths do not exist |
| VERIFICATION_PARTIAL | Some targets have evidence | All recipients verified |
| VERIFIED_FOR_SCOPE | Exact boundary/target/time proven | Universal safety |
| REVOKED/EXPIRED | Decision no longer valid | Old copies deleted |
| REVIEW_REQUIRED | Policy/asset change | Auto-approval by prior owner |

### 22.2. Owners Approve Changes, Not Raw Payloads

Reviews can inspect **schema diffs, synthetic examples, class labels, purpose, recipient, and sensitivity**, without sending 100,000 production records to the owner to click Approve. Permission to inspect raw evidence must be separate and restricted.

### 22.3. Technical Verification Is Independent of Decision

The owner evaluates necessity and scope; the implementation team updates API/SQL/SDK accordingly; QA/security/steward check **actual emitted fields, effective permissions, and copy targets**. An “approved” label cannot serve as a PASS for enforcement testing.

### 22.4. Loop from Monitor Back to Decision

When runtime detects an unknown field, the owner must choose to **stop collection, classify and approve a new use case, or tighten technical capture**. Never let an anomaly detector silently update an allowlist just to quiet alerts.

## 23. Traceable Decision Records Free of Unnecessary PII

A decision ledger helps answer who authorized **which data, for what purpose, shared where, under what conditions, until when, and whether it has been verified**.

### 23.1. Sample Decision JSON

~~~json
{
  "decisionRef": "SYN-OWNER-DECISION-041",
  "assetRef": "SHIPMENT-STATUS-DATASET",
  "decisionType": "THIRD_PARTY_FIELD_SHARING",
  "ownerRoleRef": "LOGISTICS-DATA-OWNER",
  "delegationRef": null,
  "purposeRef": "shipment_status_sync",
  "recipientRef": "SYN-STATUS-PARTNER",
  "allowedFieldSetRef": "PARTNER-STATUS-V2",
  "rowScopeRef": "ASSIGNED_SHIPMENTS",
  "classificationPolicyVersion": "CLASS-V5",
  "decisionPolicyVersion": "GOV-V4",
  "decisionState": "APPROVED_WITH_CONDITIONS",
  "approvalEvidenceRef": "SYN-APPROVAL-041",
  "requiredReviewRefs": [
    "SYN-SECURITY-REVIEW-041"
  ],
  "effectiveFrom": "2026-11-30T09:00:00Z",
  "expiresAt": null,
  "reviewTriggerRefs": [
    "SCHEMA_CHANGE",
    "PURPOSE_CHANGE",
    "NEW_SUBPROCESSOR"
  ],
  "enforcementState": "PENDING_VERIFICATION"
}
~~~

This is a **synthetic example**, not an existing production schema. Governance refs remain governance data and still require **ACLs, auditing, retention, and avoiding raw identifiers**.

### 23.2. Distinguishing Evidence Types

- **Decision evidence:** Rationale/approval/authority.
- **Implementation evidence:** CI config diff, contract version, deployment reference.
- **Effective access evidence:** Real IAM/DB permission probe, API negative test.
- **Data movement evidence:** Safe test sink and emitted-field check.
- **Lifecycle evidence:** Per-target deletion/restriction/retention outcomes.
- **Independent review evidence:** Verification scope and methodology.

Do not substitute a single “Approved” ticket URL for all six categories.

### 23.3. Do Not Store Raw Subject Data in the Ledger

The ledger only needs asset/purpose/category/field refs, owner decisions, and test outcomes. There is no default reason to store **full phone numbers, passport scans, raw delivery notes, JWTs, or entire `CustomerEntity` objects**. If sensitive investigation evidence exists, keep it in a **separate restricted vault** under authorized access and retention policies.

### 23.4. Decision Invalidation

If an owner's authority is revoked, a source field changes classification, a recipient contract expires, or a new hold takes effect, the prior decision may require **revocation/suspension/review**. This requires events/versioning and consumer enforcement, not merely editing a dashboard label.

## 24. Versioning, Delegation, and Expiration

Approvals can linger in systems for years without change controls. Data owner accountability requires knowing **which decision is currently in effect**, rather than scanning ticket history and blindly grabbing the latest “approved” item.

### 24.1. Relevant Versions

| Version | What it is used for |
| --- | --- |
| assetSchemaVersion | Fields, nested paths, and data shape |
| classificationPolicyVersion | Category/label meaning |
| purposePolicyVersion | Purposes and processing restrictions |
| ownerAssignmentVersion | Who is accountable and holds decision rights |
| delegationVersion | Authority granted to steward/backup owner |
| recipientContractVersion | Allowed destinations/payloads |
| retentionPolicyVersion | Hold/expiry/disposition |
| enforcementConfigVersion | Running SDK/API/IAM/DB policy |
| decisionVersion | Specific decision and validity |
| evidenceMethodVersion | Verification method/coverage |

### 24.2. Delegated Authority Must Not Accumulate Indefinitely

A delegated steward may be authorized to approve **reviews on behalf of an owner for one month or for non-sensitive fields**, not permanently approve new vendors. Test **expired delegation, revoked delegation, same-person conflicts, bypass via old sessions, and inherited admin roles**.

### 24.3. Effective Time and Race Conditions

A data export approved before a subject restriction took effect may still be waiting in a queue. Prior to egress, the worker must **re-evaluate relevant current decisions** rather than sending data merely because the queued event carries an old `approvalVersion`.

### 24.4. A Quorum Alone Is Not Enough

Two approvals from unauthorized people or from the same person using two accounts do not constitute two-person control. Verify **role/identity independence, scope, required reviewers, and conflict-of-interest rules** under the governance charter.

## 25. When Multiple Owners Disagree or Data Spans Domains

A shared dataset can span logistics, finance, marketing, and security. Conflicts must not be resolved by letting the highest-ranking owner override sensitivity and legal obligations by default.

### 25.1. Common Conflicts

| Conflict | Resolution approach |
| --- | --- |
| Logistics needs phone for delivery; Analytics wants full phone | Split purpose/recipient-specific contract, aggregate alternative |
| Finance must keep invoices; Customer requests deleting everything | Applicable retention and data subject decision review |
| BI owner wants to join two DBs; security sees re-ID risk | Assess necessity/linkage, minimize, escalate |
| Product wants SDK autocapture; privacy wants it disabled | Require field/network evidence and purpose review |
| SaaS vendor adds subprocessors; data owner not notified | Pause new transfers/review contract per risk |
| Data owner wants Public label; classifier detects secret | Restrict pending review, not silent downgrade |
| Two teams both claim “owner” | Charter-based decision rights and arbitration |
| No team takes responsibility for backups | Assign custodian/owner-of-escalation, track unknown |

### 25.2. Resolution Workflow

1. Record affected assets/purposes/recipients.
2. Specify the source rules and authority bounds of each actor.
3. Separate **business utility** from **legal/security constraints**.
4. Generate options: minimize/coarsen, split datasets, restrict targets, defer risky features.
5. Obtain required reviews/approvals without bypassing authority.
6. Store `decisionRef` and rationale metadata.
7. Deploy with gates and verify.
8. Reassess when circumstances change.

### 25.3. No Decision Does Not Mean Auto-ALLOW

When a conflict remains unresolved, sensitive operations such as **new vendor sharing or widening fields** generally must be held for policy review rather than permitted because of a release deadline. An approved business continuity path must exist for exceptional cases.

### 25.4. Rejections Must Also Be Accountable

If an owner denies a legitimate change, record **`reasonCode`, alternatives, review channel, and decision policy**, rather than leaving an unsupported “not allowed” comment. This helps prevent shadow workarounds and alert fatigue.

## 26. Audit and Assurance: Proving True Accountability, Not Just Signatures

Audits can verify whether an owner **made decisions with valid authority, within scope, enforced in systems, and reviewed upon trigger events**. Retaining raw customer data is not required to prove this.

### 26.1. Evidence Chain

~~~text
AssetRef + owner assignment/version
  -> Proposed purpose/field/recipient change
  -> Business and required-review decisions
  -> Approved data contract and policies
  -> CI/implementation change and effective config
  -> Runtime/synthetic verification
  -> Per-target monitoring and lifecycle outcomes
  -> Periodic/event-triggered re-review
~~~

### 26.2. Evidence Is Never Absolute Proof

| Evidence | What it can prove | Limitation |
| --- | --- | --- |
| Signed owner decision | Approval exists for recorded scope | Does not prove technical deployment |
| CI schema test | Contract adds no fields within test scope | Does not cover out-of-band SDK/vendors |
| DB privilege probe | Effective role grants at probe time | Does not cover cache/export copies |
| DLP alert | A detector observed a match | Does not guarantee egress was blocked |
| Vendor 202 ACK | Task received at protocol layer | Does not confirm processing/erasure |
| Deletion job success | One operation reported success | Backups/search/third parties may remain |
| Restore drill | Gate/reconciliation worked in test | Does not guarantee every live snapshot |
| Risk review note | Risk was identified | Does not replace implementation/evidence |

### 26.3. Audit Logs Are Data Requiring Governance

An `evidenceRef` may link to a subject or incident; metric labels must not contain emails/phones/customer IDs. Establish dedicated **RBAC, retention, region/recipient review, and sanitization** for the governance platform itself.

### 26.4. Missing Evidence Means Documenting Limitations

If the data owner cannot verify whether a vendor holds subprocessor copies, record **`UNKNOWN_TARGET`/`NEEDS_VENDOR_REVIEW`**, assign an owner, and set a review date. Never ship the entire dataset to an unapproved scanner merely to “have evidence”.

## 27. Policy-as-Code for Owner Accountability

The pseudo-YAML below illustrates how to model **authority, delegated scope, required reviews, and verification conditions**. It is **not a configuration directly loadable** into an IAM/Spring Security/DLP product.

~~~yaml
policy_id: data_owner_accountability
version: 4
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_asset_owner: restrict_and_escalate
  unknown_purpose: deny_new_collection
  unclassified_field: restrict_and_review
  missing_recipient_contract: deny_new_transfer
  owner_approval_without_effective_verification: pending
  expired_delegation: deny
  self_approval_for_sensitive_exception: review
  missing_target_evidence: partial_or_unknown
  retention_policy_conflict: escalate_to_authority
  raw_personal_data_in_approval_ledger: forbidden

roles:
  - role_ref: LOGISTICS-DATA-OWNER
    accountable_for:
      - SHIPMENT-OPERATIONAL-DATA
    allowed_decisions:
      - classification_proposal_approval
      - field_necessity_approval
      - recipient_sharing_within_scoped_contract
      - lifecycle_review
    required_reviews:
      high_risk_external_sharing:
        - SECURITY-REVIEW
        - PRIVACY-REVIEW

  - role_ref: LOGISTICS-STEWARD
    delegated_activities:
      - inventory_maintenance
      - evidence_collection
      - schema_change_proposal
    disallowed_decisions:
      - new_unreviewed_restricted_recipient
      - override_retention_hold
      - blanket_bulk_export

assets:
  - asset_ref: SHIPMENT-STATUS-DATASET
    accountable_role_ref: LOGISTICS-DATA-OWNER
    steward_ref: LOGISTICS-STEWARD
    custodian_ref: ORDER-PLATFORM
    classification_policy_ref: SHIPMENT-LABELS-V3
    purpose_refs:
      - shipment_status_lookup
      - shipment_status_sync
    field_contract_refs:
      - STATUS-API-V2
      - PARTNER-STATUS-V2
    retention_policy_ref: SHIPMENT-LIFECYCLE
    review_triggers:
      - FIELD_CHANGE
      - PURPOSE_CHANGE
      - SDK_CHANGE
      - VENDOR_CHANGE
      - SUBJECT_REQUEST
      - INCIDENT
      - BACKUP_RESTORE

approvals:
  require_decision_ref: true
  require_current_owner_assignment: true
  require_purpose_and_field_scope: true
  require_recipient_and_row_scope_for_transfer: true
  require_evidence_for_effective_enforcement: true
  require_per_target_disposition_results: true
  require_delegation_scope_and_expiry: true

audit:
  allow:
    - decisionRef
    - assetRef
    - purposeRef
    - policyVersion
    - ownerRoleRef
    - targetCategory
    - state
    - evidenceRef
  deny:
    - rawCustomerProfile
    - recipientPhone
    - identityDocumentImage
    - accessToken
    - rawAiPrompt
    - unredactedSupportNote
  retention_policy_ref: GOVERNANCE-METADATA-LIFECYCLE
~~~

### 27.1. YAML Is a Governance Contract, Not Enforcement

If an owner role is written in YAML while an admin API still permits anonymous export, governance FAILS. **Policy binding to code/IAM/pipelines and testing of effective outcomes** are required. Never elevate a user's permissions merely because a role string matches JSON.

### 27.2. What Is Still Missing from This Policy?

A real implementation requires **actor authentication, grant/contract catalog, signing, storage transactions, database migrations, organizational role management, legal applicability, escalation, and audit retention**. All refs in this example are synthetic data.

### 27.3. Do Not Grant Authority from Client Input

A client posting `ownerRoleRef=LOGISTICS-DATA-OWNER` does not make them the owner. Privileges must originate from **trusted identity and current role assignments**; every decision must validate asset/action/purpose/expiry.

## 28. PostgreSQL SQL: Ownership Registry and Decision Ledger

Metadata tables can manage assignments/decisions/outcomes **without storing raw customer data**. The example below is an illustrative lab schema, not a complete production migration.

### 28.1. Owner Assignment

~~~sql
CREATE TABLE governance_owner_assignment (
    asset_ref          TEXT NOT NULL,
    owner_role_ref     TEXT NOT NULL,
    steward_ref        TEXT NOT NULL,
    custodian_ref      TEXT NOT NULL,
    assignment_version BIGINT NOT NULL DEFAULT 1,
    assignment_state   TEXT NOT NULL,
    effective_from     TIMESTAMPTZ NOT NULL,
    review_due_at      TIMESTAMPTZ,
    PRIMARY KEY (asset_ref, assignment_version),
    CHECK (assignment_version > 0),
    CHECK (assignment_state IN (
        'ACTIVE', 'DELEGATED', 'VACANT',
        'IN_DISPUTE', 'RETIRED'
    ))
);
~~~

There is no unique constraint ensuring only **one ACTIVE assignment** per asset in this snippet; production requires **transactional uniqueness or exclusion/partial unique indexes and concurrent change handling**, plus role authority. Test ambiguity rather than assuming `SELECT ... ORDER BY latest` is inherently safe.

### 28.2. Decisions and Target Verification

~~~sql
CREATE TABLE governance_data_decision (
    decision_ref       TEXT PRIMARY KEY,
    asset_ref          TEXT NOT NULL,
    owner_role_ref     TEXT NOT NULL,
    purpose_ref        TEXT NOT NULL,
    decision_type      TEXT NOT NULL,
    field_scope_ref    TEXT NOT NULL,
    recipient_scope_ref TEXT,
    policy_version     TEXT NOT NULL,
    owner_assignment_version BIGINT NOT NULL,
    decision_state     TEXT NOT NULL,
    approved_at        TIMESTAMPTZ,
    expires_at         TIMESTAMPTZ,
    evidence_ref       TEXT,
    decision_version   BIGINT NOT NULL DEFAULT 1,
    CHECK (decision_version > 0)
);

CREATE TABLE governance_target_verification (
    decision_ref       TEXT NOT NULL
                       REFERENCES governance_data_decision(decision_ref),
    target_ref         TEXT NOT NULL,
    target_state       TEXT NOT NULL,
    verification_ref   TEXT,
    updated_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (decision_ref, target_ref)
);
~~~

Avoid leaving `decisionType`/`decisionState` unconstrained in production when enum/versioned semantics must be enforced. Permissions for `INSERT`/`UPDATE`/`DELETE` must pass **through an authenticated service/policy**, never granting all domain owners direct write access to the ledger.

### 28.3. Optimistic Concurrency

~~~sql
UPDATE governance_data_decision
SET decision_state = 'REVIEW_REQUIRED',
    decision_version = decision_version + 1
WHERE decision_ref = :decision_ref
  AND decision_version = :expected_version
  AND decision_state = 'APPROVED';
-- Require exactly one affected row; re-read decision on conflict.
~~~

Do not trust `:expected_version`/`:decision_ref` from a client as sufficient authorization; the application layer must verify **actor authority, asset ownership, and policy**. A successful update changes only **decision metadata** and does not automatically revoke external data access.

### 28.4. PII-Free Backlog Query

~~~sql
SELECT asset_ref, owner_role_ref, decision_state,
       COUNT(*) AS decision_count
FROM governance_data_decision
WHERE decision_state IN (
    'REVIEW_REQUIRED', 'PENDING_VERIFICATION'
)
GROUP BY asset_ref, owner_role_ref, decision_state
ORDER BY decision_count DESC;
~~~

Governance reports can still reveal sensitive projects/assets and therefore require appropriate permissions and aggregation.

### 28.5. Never Use DELETE FROM Ledger to “Fix Numbers”

If a decision is revoked/expired, record controlled state/version history; do not erase audit trails contrary to policy. At the same time, do not keep metadata forever merely because it is an audit trail: apply retention/holds per authoritative sources.

## 29. Java/Spring Boot: Owner Authority Checking Boundary

The Java 17 example below shows **a service verifying authenticated authority** before recording a decision; it is not a complete IAM/PDP system or production endpoint.

### 29.1. Domain Records

~~~java
import java.time.Instant;
import java.util.Set;

record GovernanceActor(
        String authenticatedActorRef,
        Set<String> effectiveRoleRefs) {}

record OwnerAssignment(
        String assetRef,
        String ownerRoleRef,
        long assignmentVersion,
        boolean active) {}

record OwnerDecisionCommand(
        String assetRef,
        String purposeRef,
        String fieldScopeRef,
        String recipientScopeRef,
        String decisionType,
        long expectedAssignmentVersion) {}

record OwnerDecisionResult(
        String decisionRef,
        String state,
        String reasonCode) {}

interface AssignmentRepository {
    OwnerAssignment currentForAsset(String assetRef);
}

interface DecisionPolicy {
    boolean actionAllowed(
        GovernanceActor actor,
        OwnerAssignment assignment,
        OwnerDecisionCommand command);
}

interface OwnerDecisionRepository {
    OwnerDecisionResult recordPendingVerification(
        GovernanceActor actor,
        OwnerAssignment assignment,
        OwnerDecisionCommand command);
}
~~~

### 29.2. Verifying Authority and Scope

~~~java
public final class OwnerDecisionService {
    private final AssignmentRepository assignments;
    private final DecisionPolicy policy;
    private final OwnerDecisionRepository decisions;

    public OwnerDecisionService(
            AssignmentRepository assignments,
            DecisionPolicy policy,
            OwnerDecisionRepository decisions) {
        this.assignments = assignments;
        this.policy = policy;
        this.decisions = decisions;
    }

    public OwnerDecisionResult approveScoped(
            GovernanceActor actor,
            OwnerDecisionCommand command) {

        if (actor == null || command == null) {
            return new OwnerDecisionResult(
                null, "DENIED", "MISSING_CONTEXT");
        }

        OwnerAssignment a =
            assignments.currentForAsset(command.assetRef());

        if (a == null || !a.active()
                || a.assignmentVersion()
                   != command.expectedAssignmentVersion()) {
            return new OwnerDecisionResult(
                null, "REVIEW_REQUIRED", "OWNER_STATE_CHANGED");
        }

        if (!actor.effectiveRoleRefs()
                  .contains(a.ownerRoleRef())) {
            return new OwnerDecisionResult(
                null, "DENIED", "NOT_OWNER");
        }

        if (!policy.actionAllowed(actor, a, command)) {
            return new OwnerDecisionResult(
                null, "DENIED", "OUTSIDE_APPROVAL_SCOPE");
        }

        return decisions.recordPendingVerification(
            actor, a, command);
    }
}
~~~

### 29.3. Scope of Illustration

This snippet does not itself check **authn implementation, separation of duties, delegated expiry, second approval, legal constraints, current tenant, downstream/hold policies, transactionality, or database CAS**. It is a **skeleton**, not a production-ready secure approval service.

### 29.4. PENDING_VERIFICATION Is Intentional

After approval, the outcome is only **decision recorded**, not actual API/DB/vendor state. Enforcement workers and verifiers proceed separately. If a downstream target lacks evidence, overall status must be `PARTIAL`/`UNKNOWN` per policy.

### 29.5. An Owner Role Inside a JWT Is Not Enough

Role claims can become stale after ownership transfer/revocation. **Current assignment/version and policy authority** are required at approval time, backed by appropriate token/caching design.

## 30. JUnit and Negative Testing for Owner Authority

Tests must not only ensure a valid owner can approve, but also block **wrong owners, stale versions, owner vacancies, out-of-scope recipients, and approval without evidence**. The JUnit example below uses the implementation in section 29.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import org.junit.jupiter.api.Test;

class OwnerDecisionServiceTest {
    private OwnerDecisionCommand cmd(long v) {
        return new OwnerDecisionCommand(
            "SHIPMENT-STATUS-DATASET",
            "shipment_status_sync",
            "PARTNER-STATUS-V2",
            "SYN-STATUS-PARTNER",
            "SHARING_APPROVAL",
            v);
    }

    private OwnerDecisionService service(
            OwnerAssignment assignment,
            boolean allowed) {
        AssignmentRepository repo = asset -> assignment;
        DecisionPolicy policy = (actor, a, c) -> allowed;
        OwnerDecisionRepository decisions =
            (actor, a, c) -> new OwnerDecisionResult(
                "SYN-DECISION-041",
                "PENDING_VERIFICATION",
                "RECORDED");
        return new OwnerDecisionService(repo, policy, decisions);
    }

    @Test
    void authorizedOwnerRecordsPendingNotVerified() {
        var service = service(
            new OwnerAssignment(
                "SHIPMENT-STATUS-DATASET",
                "LOGISTICS-DATA-OWNER", 4L, true),
            true);

        var result = service.approveScoped(
            new GovernanceActor(
                "SYN-ACTOR-A",
                Set.of("LOGISTICS-DATA-OWNER")),
            cmd(4L));

        assertEquals("PENDING_VERIFICATION", result.state());
    }

    @Test
    void wrongOwnerCannotApprove() {
        var service = service(
            new OwnerAssignment(
                "SHIPMENT-STATUS-DATASET",
                "LOGISTICS-DATA-OWNER", 4L, true),
            true);

        var result = service.approveScoped(
            new GovernanceActor(
                "SYN-ACTOR-B",
                Set.of("ANALYTICS-DATA-OWNER")),
            cmd(4L));

        assertEquals("DENIED", result.state());
    }

    @Test
    void staleAssignmentRequiresReview() {
        var service = service(
            new OwnerAssignment(
                "SHIPMENT-STATUS-DATASET",
                "LOGISTICS-DATA-OWNER", 5L, true),
            true);
        var result = service.approveScoped(
            new GovernanceActor(
                "SYN-ACTOR-A",
                Set.of("LOGISTICS-DATA-OWNER")),
            cmd(4L));
        assertEquals("REVIEW_REQUIRED", result.state());
    }

    @Test
    void deniedPolicyCannotBeOverriddenByRole() {
        var service = service(
            new OwnerAssignment(
                "SHIPMENT-STATUS-DATASET",
                "LOGISTICS-DATA-OWNER", 4L, true),
            false);
        var result = service.approveScoped(
            new GovernanceActor(
                "SYN-ACTOR-A",
                Set.of("LOGISTICS-DATA-OWNER")),
            cmd(4L));
        assertEquals("OUTSIDE_APPROVAL_SCOPE",
                     result.reasonCode());
    }
}
~~~

### 30.1. Unit Tests Do Not Test Real Authorization

In unit tests, roles come from fixtures. Integration tests in a sandbox are required against **the real identity provider/role service, token revocation, delegated grants, concurrent assignments, and actor spoofing**. Never use a JUnit PASS to claim approvals are safe in production.

### 30.2. Never Use Real Data for Policy Fixtures

Use `SYN-OWNER`/`ASSET`/`RECIPIENT`; do not copy customer data or internal secrets into YAML, SQL seeds, logs, or CI artifacts. An approval workflow meant to govern privacy must not generate new PII during testing.

### 30.3. Test Effective Enforcement Separately

After the service returns `PENDING_VERIFICATION`, E2E tests must check **API field allowlists, database roles/row scope, vendor test sinks, log minimization, retention, and deletion**. Approval by the right actor is **one layer**, not the entire result.

## 31. Measuring Owner Accountability with Meaningful Metrics

A governance dashboard might report “100% of datasets have an assigned owner” while many data copies, purposes, and approval decisions still lack an accountable owner. Measure **coverage, timeliness, quality, actual enforcement, and unverified outcomes**.

### 31.1. Operational Metrics

| Metric | Meaning | Caveat |
| --- | --- | --- |
| Assets with active accountable owner / total known assets | Ownership coverage | Incomplete inventory skews denominator |
| Data copies with owner/custodian | Coverage of derived and backup paths | Shadow copies may remain undiscovered |
| New field changes reviewed before release | Preventive governance | CI bypass/SDK defaults not covered |
| Unclassified fields with open review | Data classification debt | Zero does not mean classifier is accurate |
| Approved purposes with field necessity evidence | Minimization quality | Documented purpose may still lack rationale |
| Data sharing contracts with recipient-specific allowlist | Egress scope | Requires actual payload verification |
| Owner decisions expiring/overdue | Backlog and expiry control | Valid approved exceptions exist |
| Owner vacancy/delegation conflicts | Continuity risk | Needs escalation |
| Effective privilege discrepancies | IAM/ABAC enforcement drift | Probe coverage varies by DB/service |
| Raw PII in telemetry findings | Excess collection signals | Content scanning has false negatives |
| Unapproved SDK/vendor destinations | Shadow data movement | Egress discovery may be incomplete |
| Retention holds overdue for review | Exception governance | Valid legal holds can be long |
| Deletion/restriction target verification rate | Lifecycle completion evidence | ACK is not verified |
| Unknown vendor/backup copy outcomes | Residual risk visibility | Not all targets independently inspectable |
| Time from approved change to verified enforcement | Quality of handoff | Large changes need staged rollout |
| Owner decision reopen/reversal count | Policy quality/drift | Some reopens reflect valid reviews |
| Regretted approvals/incidents | Risk learning | Subject to reporting bias |
| Synthetic negative test pass rate | Guardrail assurance | Test coverage is not exhaustive |

### 31.2. Do Not Count Approval Volume Alone

Optimizing for “fastest approvals” can push owners toward overly broad sign-offs. Set targets around **accurate scope, sufficient evidence, reduction of excess data, and zero unowned risks**; evaluate quality alongside speed.

### 31.3. Measure by Scope and Time

A valid decision at the API gateway last week does not prove **a new SDK is not auto-capturing** today. Metrics should carry **`policyVersion`, `deployment`/`collectorVersion`, observation window, covered targets, and blind spots**. Never use raw customer IDs in labels.

### 31.4. UNKNOWN State Is a Signal for Action

A low unknown rate may simply mean the inventory has not discovered a vendor; do not delete `UNKNOWN` just to turn a dashboard green. Owners must see **unknown count + inventory confidence + assigned follow-up**.

## 32. Data Incidents: Who Is Accountable When Data Is Over-Collected or Over-Shared?

Suppose an analytics SDK silently sends `recipientPhone` to an external provider for several days. A sound response does not blame a mobile developer or a single data owner; it separates **business decision, configuration, controls, and downstream exposure**.

### 32.1. Accountability Playbook

1. **Intake finding:** DLP, user report, security monitoring, or vendor notice.
2. **Define scope:** Category, purpose, SDK/version, affected endpoints, recipients, and time window.
3. **Locate accountable owner:** Asset/purpose/recipient registry; if absent, governance escalation.
4. **Contain current flow:** Turn off SDK autocapture, enforce DTO allowlist, sanitize logging, apply egress restrictions.
5. **Assess effective exposure:** What did the provider/sink actually receive, and are there retries/log copies?
6. **Check applicable duties:** Legal/privacy/security incident lead review notification/contract duties where relevant.
7. **Inventory derived targets:** Analytics, BI, vendors, APM, queues, backups, support exports.
8. **Owner decision:** Approve minimally necessary future fields and disposition scope; required reviewers sign off.
9. **Technical remediation:** Platform/mobile/data teams implement and deploy.
10. **Independent verification:** Synthetic network captures, DB/API/recipient probes, policy version, and no bypasses.
11. **Downstream disposition:** Vendor/processor cleanup, retention exceptions, and target evidence.
12. **Communication:** Safe status and limitations, without posting raw PII into broad incident channels.
13. **Root cause:** Why did owner review/CI/SDK policy/monitoring miss it earlier?
14. **Governance correction:** Update owner registry, contracts, review triggers, and training.
15. **Closure:** Verified targets and clear residual `PARTIAL`/`UNKNOWN`.

### 32.2. Owners Must See Actual Enforcement

A code patch removing phone from analytics events still leaves **offline mobile queues and historical vendor copies**: the owner needs a status reading **new collection blocked, old copies pending**. Never sign an incident fully closed solely because a release deployed.

### 32.3. Governing Emergency Exceptions

When a service outage creates a need for broad export to recover, an emergency workflow may exist per the charter. Test **reason, asset, actor, exact scope, expiry, logging, post-review, and cleanup**, rather than opening a shared raw data lake to all operators.

### 32.4. Do Not Assume Notification Obligations

Incident severity, deadlines, and parties to notify depend on applicable law/contracts and specific facts; the owner coordinates with authorized functions to evaluate them. Neither conclude “no breach because the vendor is under contract” nor “confirmed breach from one alert” without verifying actual exposure.

## 33. Change Management and CI/CD: Decisions Must Enter Systems

A data governance policy stored in a catalog helps only when **schemas, infrastructure-as-code, authorization, SDK configs, and runtime collectors** are wired to detect drift.

### 33.1. Changes That Must Require Owner Review

| Change | Required test/gate |
| --- | --- |
| API/DTO adds a field | Field-purpose necessity and schema diff |
| ORM fetch adds a nested relation | Actual SELECT/read projection |
| Kafka event adds a key/header | Producer contract, subscriber scope |
| CDC connector adds a table | Raw lane/field scope and consumers |
| SDK analytics update | Autocapture/session replay network test |
| S3/object bucket ACL changes | Effective unauthorized read probe |
| Vendor SaaS OAuth scope expands | Recipient/purpose approval |
| AI tool gains access to new CRM | Tool authorization and minimal context |
| Logging/APM config enables body capture | Sensitive field/credential negative tests |
| Retention job/hold changes | Per-target disposition semantics |
| Backup restore/migration | Current decision reconciliation |
| Owner role transfer | Pending approvals and delegates revalidated |
| Policy classification changed | Downstream deny/masking/sharing tests |
| Data subject request workflow changed | Scope/identity/race/response test |

### 33.2. Conditional Release Gates

A change adding a Restricted field may be schema **backward compatible** yet invalid for the status analytics purpose. CI must verify **approved policy scope**, not merely JSON parsing or ABI compatibility.

### 33.3. Rollout via Synthetic Verification

Use **synthetic tenants A/B, synthetic markers, and test sinks** to verify actual emitted bytes, wrong-tenant denial, and TTL/restore policies. Never send raw customer contacts to a test partner to “exercise” DLP.

### 33.4. Policy Drift Is an Owner Issue

If producer V3 diverges from contract V2, the owner decides to **migrate, narrow the projection, or stop the field**, rather than letting the registry silently learn from production traffic and widen the allowlist.

### 33.5. Rollbacks Also Require Review

Rolling back to an older SDK can re-enable autocapture; restoring a backup can resurrect deleted data. Release plans need **safe rollback, decision/version checks, and current policy enforcement**.

## 34. Anti-Patterns That Undermine Data Owner Accountability

**Anti-pattern 1 — Data owner as a name on a slide.** No asset scope, decision rights, alerts, or backup owner.

**Anti-pattern 2 — Technical admin as default owner.** Server admins know SQL permissions, not the business purpose of every field.

**Anti-pattern 3 — One owner for all domains.** Cross-domain decisions lack accountability per field/recipient.

**Anti-pattern 4 — Approval by entity instead of purpose.** Approving `CustomerEntity` for a status API leaks contact/address too broadly.

**Anti-pattern 5 — Substituting classification for need-to-know.** `Internal` data can still be unnecessary, while `Restricted` data can be valid for an authorized task.

**Anti-pattern 6 — “Internal therefore ALLOW.”** Internal SaaS/BI/data lakes still carry recipient, linkability, and retention risks.

**Anti-pattern 7 — Recording “owner approved” without verifying.** Gateways/APIs/SDKs still emit raw fields in practice.

**Anti-pattern 8 — Approvals without expiry or review triggers.** New vendors/SDKs/fields inherit stale decisions.

**Anti-pattern 9 — Delegating unlimited authority to stewards.** No boundary between proposing changes and approving sensitive changes.

**Anti-pattern 10 — Reviewer is the same person generating evidence.** Lacks independence on high-risk decisions.

**Anti-pattern 11 — Global allowlist across all recipients.** Couriers vs analytics have different field requirements.

**Anti-pattern 12 — Ignoring derived data.** OCR, AI embeddings, logs, and exports remain linkable.

**Anti-pattern 13 — Rejecting every deletion request due to one legal hold.** Holds need scope; unaffected data may still require processing.

**Anti-pattern 14 — Treating vendor 202 as deletion complete.** ACK, applied, and verified have distinct boundaries.

**Anti-pattern 15 — Self-downgrading labels so tests pass.** Classification conflicts require review.

**Anti-pattern 16 — Putting raw PII into decision tickets.** Governance itself creates a new data store.

**Anti-pattern 17 — Dashboards measuring only 100% assigned.** Hidden copies and unknown recipients go uncounted.

**Anti-pattern 18 — Failing to revoke authority after ownership transfer.** Stale tokens/delegations keep approving.

**Anti-pattern 19 — Auto-widening field sets on schema changes.** Approval scope is no longer valid.

**Anti-pattern 20 — Rollbacks ignoring lifecycle.** Older SDKs or backups resurrect old data/access.

**Anti-pattern 21 — Relying on DLP instead of producer-side minimization.** Data was already captured/copied before the scanner intervened.

**Anti-pattern 22 — Testing with production data.** QA leaks PII into CI artifacts and test sinks.

**Anti-pattern 23 — Assuming one owner acts as legal/controller.** Legal roles must be confirmed independently.

**Anti-pattern 24 — Not recording reasons for denial.** Users/teams invent opaque workarounds.

**Anti-pattern 25 — Copies have a custodian but no purpose owner.** Platform stores data with nobody deciding whether it should be kept.

## 35. Onboarding, Handover, and Owner Capability Checks

A data owner may hold business authority yet be unfamiliar with data lineage, DLP, pseudonymization, or retention. Governance must support **tools and decision capability**, not merely punish after an incident.

### 35.1. Checklist When Accepting Ownership

- Do I have an accurate list of **assets and data categories** I am accountable for?
- Is there a **purpose catalog** for each collector/consumer?
- What evidence exists for field necessity, row scope, and retention?
- Is raw data present in logs, APM, AI, BI, test, or backups?
- Who are the supporting **steward/custodian/security/privacy** contacts?
- Which decisions in `APPROVED`/`REVIEW`/`PARTIAL` remain incomplete?
- Which delegated approvals are still active, and who has left the team?
- Are there unreviewed new vendors/subprocessors/regions?
- Do I have access to **metadata dashboards and evidence** without reading raw PII?
- When a conflict/incident arises, whom do I escalate to?
- Which owners must collaborate on a data subject request?
- Is there a way to run **negative tests** against synthetic fixtures?

### 35.2. Handover Is a Workflow

When an owner changes teams: **freeze/reassign pending sensitive approvals, inventory active exceptions, revoke old decision grants, publish new `ownerVersion`, notify downstream workflows, verify effective permissions, and audit history**. Never simply swap one name in the catalog.

### 35.3. Backup Owners and Vacant Seats

A backup owner needs **delegation scope/time, approval constraints, and a review queue**. If both primary and backup are unavailable, escalate to the governance body; never enable global auto-approval to clear the backlog.

### 35.4. Training Using Synthetic Scenarios

Present the owner with a status analytics request containing `recipientPhone` and ask about **business purpose, alternative fields, recipient contract, retention, monitoring, required reviewers, and evidence**. There is no need to export production contacts for training.

## 36. Practical Exercise: From Business Request to Owner Decision

### 36.1. Context

The product team proposes a dashboard for “regional delivery quality evaluation”. They want to ingest **`CustomerEntity`, `deliveryAddress`, `recipientPhone`, `deliveryNote`, exact GPS, proof PDF** into an analytics SaaS for “flexible future analysis”.

The shipment domain data owner must examine the real need: the dashboard needs **order counts by zone, status, and time band**, not the identity of each recipient.

### 36.2. Learner Tasks

1. Identify the data assets and field owners.
2. Choose a measurable **approved purpose and output**.
3. Build a field necessity matrix distinguishing raw, coarsened, and aggregate data.
4. Propose a minimal recipient-specific schema.
5. Identify the SaaS vendor and subprocessors requiring review.
6. Determine data classification/retention/hold implications.
7. List required security/privacy reviewers under an illustrative charter.
8. Set approval conditions and expiry/review triggers.
9. List tests: wrong tenant, extra fields, free text, SDK logging.
10. Specify downstream copy inventory/backup/restore constraints.
11. Design a metadata-only decision record.
12. Specify metrics and evidence required before transitioning to `VERIFIED`.

### 36.3. A Sample Output Option

~~~json
{
  "decisionRef": "SYN-OWNER-EXERCISE-041",
  "purposeRef": "delivery_quality_zone_analytics",
  "proposedRecipientRef": "SYN-ANALYTICS-VENDOR",
  "approvedOutput": [
    "regionZone",
    "statusCategory",
    "timeBucket",
    "aggregateOrderCount"
  ],
  "excludedFields": [
    "recipientPhone",
    "recipientName",
    "deliveryAddress",
    "deliveryNote",
    "exactGPS",
    "proofDocumentBytes"
  ],
  "rowScopeRef": "AUTHORIZED_AGGREGATION_ONLY",
  "decisionState": "CONDITIONAL_APPROVAL",
  "conditions": [
    "VENDOR_REVIEW_REQUIRED",
    "SYNTHETIC_NETWORK_TEST_REQUIRED",
    "RETENTION_AND_DELETION_PLAN_REQUIRED"
  ],
  "evidenceRef": "SYN-EVID-OWNER-041"
}
~~~

This is a **hypothetical choice**, not a ruling that every aggregate is anonymous or every vendor is permitted. Small-cell data and re-identification risk require further evaluation.

### 36.4. Open Questions

- If the dashboard only uses zones, why is exact GPS still excess collection?
- If a courier needs the phone number, does the analytics vendor inherit phone access through the same service?
- When an SDK automatically logs raw `deliveryNote` in crash reports, which part is the owner accountable for?
- If BI uses approved aggregates yet retention runs indefinitely, is the decision still sound?
- When an owner leaves before vendor rollout, does the old approval automatically remain valid?
- If classification changes to `Restricted`, how must the data sharing contract handle it?
- If the vendor deletes the main record without knowing about backups, how should closure be reported?
- If the charter has no legal/processor owner, should the owner sign off alone?

## 37. End-to-End Testing Matrix for Data Owner Accountability

| Scenario | Expectation |
| --- | --- |
| Dataset has ACTIVE owner in right scope | Decision routes to appropriate owner |
| New dataset lacks an owner | Restrict/review, no silent allow |
| Data owner role recently revoked | Old actor can no longer approve |
| Backup owner holds valid delegation | Approves only within scope |
| Delegation expired | DENY/re-review |
| Owner and technical custodian differ | Separate authn and decision rights |
| Steward creates proposal | Cannot bypass owner sign-off |
| External vendor sharing needs second review | Conditional approval cannot launch early |
| Owner self-approves exception against charter | Required review/SoD FAIL |
| Owner A approves asset B in another domain | DENY |
| Owners A and B both claim asset | IN_DISPUTE, escalation |
| Owner misses review deadline | Escalation, no implicit approval |
| New data field has no purpose | Collection gate/review |
| Internal field is unnecessary | Still reject/remove |
| Restricted field for assigned courier | Purpose and assignment checks |
| Same field in status analytics | Not automatically allowed |
| New nested JSON property | CI schema/policy drift |
| ORM changes to `SELECT *` | Overfetch review |
| Raw CDC topic contains extra columns | Subscriber/field contract review |
| Kafka key contains phone | Contract guard FAIL |
| Replayed old event carries forbidden field | Current policy re-projection/deny |
| Partner webhook adds `recipientPhone` | DLP/field contract FAIL |
| Same partner changes project/account | Destination governance review |
| Vendor adds subprocessor | Required transfer/processor review |
| Vendor only ACKs deletion | Remains unverified |
| External access revoked | Old tokens/links effectively denied |
| Source data deleted but search remains | Overall PARTIAL |
| Backup restores old user data | Current decision reconciliation |
| Analytics SDK enables autocapture | New purpose/field review and test |
| APM logs raw requests | Minimization alert, technical fix |
| DLP alert includes raw match | Evidence privacy FAIL |
| AI tool retrieves all tenant profiles | Tool scope/owner review |
| Embedding contains linkable data | Derived ownership retained |
| Product asks to raise global retention | Specific scope/authority review |
| Hold for invoice applied to marketing copy | Hold scope FAIL |
| Delete request while hold active | Separate eligible vs retained targets |
| User access request spans multiple domains | Coordinated owners/field rules |
| Support case contains third-party data | Redaction/exclusion decisions |
| New owner accepts without reviewing active exceptions | Handover incomplete |
| Owner transfer leaves old approval token | Effective revoke FAIL |
| Reviewer self-approves two-person control | Independence FAIL |
| CI detects new field; owner rejects | No deployment/collection of field |
| CI detects new field; owner approves | Must still verify actual emitted bytes |
| Owner decision stored; API bypasses policy | Enforcement FAIL |
| Owner approved; only some targets verified | PARTIAL, not all-green |
| Unknown vendor backup handling | UNKNOWN with assigned follow-up |
| Owner dashboard claims 100% with incomplete lineage | Coverage caveat |
| Decision record logs full customer profile | Audit minimization FAIL |
| `RequestRef` used as per-customer metric label | Privacy observability review |
| Production data used in routine governance test | Synthetic fixture policy FAIL |
| Owner offboarding mid-review | Reassign and re-evaluate grants |
| Exception lacks expiry/review | Governance FAIL |
| Old owner approval applied to new purpose | Fresh approval/compatibility review |
| Public label conflicts with sensitive content scan | Review/restrict, no auto-downgrade |
| New consumer reads derived data | Ownership and purpose contract review |
| Emergency bulk export | Scoped break-glass and post-review |
| Rollback deploys older SDK | Effective collection guard check |
| Decision policy registry unavailable | No unconditional allow |
| Reviewer and owner disagree | Escalate per charter, no shortcut |
| Data cleared in source, vendor copy pending | Accurate report, per-target evidence |

### 37.1. Given–When–Then: Wrong Approval Authority

~~~text
Given:
  - SHIPMENT-STATUS-DATASET owner is LOGISTICS-DATA-OWNER version 4
  - ANALYTICS-DATA-OWNER does not have delegated authority
When:
  - Analytics owner attempts approval for recipientPhone export
Then:
  - decision service denies approval
  - no field contract is widened
  - audit records role/category/reason only
~~~

### 37.2. Given–When–Then: Valid Approval, Not Yet Enforced

~~~text
Given:
  - Proper owner approves minimal status field set
  - API producer V1 still serializes whole CustomerEntity
When:
  - synthetic network test sends status event
Then:
  - unwanted fields are detected
  - enforcement verification fails or stays pending
  - overall decision is not VERIFIED for the production path
~~~

### 37.3. Given–When–Then: Owner Role Transfer

~~~text
Given:
  - Owner A was assigned asset version 4
  - Assignment moves to owner B version 5
When:
  - A uses old session/approval token
Then:
  - authority/version check rejects stale approval
  - open decisions are reassigned and reviewed
  - owner history remains auditable
~~~

### 37.4. Given–When–Then: Retention and Downstream Copies

~~~text
Given:
  - Owner approves deletion of eligible contact field
  - Invoice data has scoped approved preservation hold
  - Vendor responds only with ACK
When:
  - deletion execution and verification run
Then:
  - eligible source/contact is processed
  - invoice is restricted and held only in approved scope
  - vendor target remains pending/unverified
  - overall status stays PARTIAL with reason and owner
~~~

### 37.5. Test Oracles Must Be Independent

Expected test outcomes should come from the **approved decision rights matrix and synthetic asset graph**, rather than calling the production approver logic itself as the oracle. Effective permission probes, safe egress test sinks, and per-target verification must remain independent of an “approved” label in a ticket.

## 38. Case Study: Logistics Data Owner and the “Status Intelligence” Project

### 38.1. Hypothetical Context

A multi-tenant logistics platform operates:

~~~text
Customer and Shipment databases
  -> Status REST API / mobile courier app
  -> Kafka event and CDC pipeline
  -> Business intelligence dashboard
  -> Support SaaS and evidence document store
  -> OCR/search/AI assistant
  -> APM/logging/analytics SaaS
  -> Backup/restore and retention workflows
~~~

The product team wants to build “Status Intelligence” providing a status and late-delivery rate dashboard for partners. A data engineer initially proposes sending the full **`OrderEntity`** to the analytics SaaS because “it makes future expansion easier”.

### 38.2. Minimal Ownership Registry

| Asset | Accountable owner | Steward/custodian | Decision boundary |
| --- | --- | --- | --- |
| ShipmentOperational | Logistics owner | Logistics steward/order service | Purpose, contact/address necessity |
| DeliveryProof | Logistics/evidence domain per charter | Media storage team | Document/OCR access/retention |
| InvoiceSettlement | Finance owner | Finance/DB platform | Retention/settlement evidence |
| MarketingPreferences | Marketing/privacy domain per charter | CRM team | Consent/purpose restrictions |
| BIStatusAggregates | BI consumer owner | Data platform | Aggregate use, joins, and sharing |
| APM/Logs | Observability custodian + domain data decision | SRE | Raw telemetry risk |
| SupportSaaSExport | Logistics/Support processing owners | Vendor team | Recipient/purpose contract |
| BackupSnapshot | Relevant data owners + Infra custodian | SRE/DR | Restore guard and hold scope |

### 38.3. Field Necessity and Decision

| Field | Courier assignment | Status partner | Analytics dashboard |
| --- | --- | --- | --- |
| partnerShipmentRef | Potentially | Required per contract | No raw ref if aggregated |
| deliveryStatus | Yes | Yes | Enum/aggregate |
| recipientPhone | Potentially needed | No | No |
| deliveryAddress | Potentially needed | No | Coarse zone if sufficient |
| exact GPS | Per approved task | No | Not by default |
| deliveryNote | When case-appropriate | No | No |
| proofDocument | Per authorized task | No | No |
| statusUpdatedAt | Potentially | Potentially | Time bucket |
| delayBand | Potentially | Potentially | Yes |
| tenantRef | Trusted auth context | Recipient-scoped | Internal aggregation scope |

The owner approves **aggregate `zone`/`status`/`timeBand`/`delayBand`** instead of full `CustomerEntity`, requiring a **recipient-specific projection and retention plan**, with a fresh review if the team later asks for finer-grained data.

### 38.4. Approval Stages and Execution

1. Product states the business question, source, and needed output.
2. Steward compiles inventory and proposes field/row scopes.
3. Logistics owner approves domain business necessity.
4. BI consumer owner takes accountability for joins/aggregates/downstream copies.
5. Security/privacy/vendor management evaluate recipients and applicable rules.
6. Data platform builds views/projections instead of `SELECT *`.
7. SDK/mobile trims autocapture down to allowed event fields.
8. Kafka producer emits a status-only event schema.
9. AI tool retrieval accesses only case-bound chunks if approved.
10. Logs/APM do not dump raw requests/prompts.
11. CI/gateway tests verify emitted bytes and wrong-tenant cases.
12. Monitor deployment/schema/SDK/recipient drift.
13. Retention/deletion/restore plans attach owner and target refs.
14. Evidence verifier inspects each path/copy.
15. Owner receives `PASS`/`PARTIAL`/`UNKNOWN` and re-review conditions.

### 38.5. An Unplanned Change

SDK V3 automatically enables session replay and the analytics vendor receives `deliveryNote` from form state. This is a **new collection path outside the approved purpose**, even though the dashboard output remains aggregated. Security monitoring detects field-category drift; the owner requests **containment and disposition review**, the mobile team fixes the SDK, the vendor team verifies copies, SRE checks APM, and CI adds a regression test.

### 38.6. Remediation Flow

~~~mermaid
flowchart TD
    A[Owner approves minimal analytics scope] --> B[Deploy data contract and SDK]
    B --> C[Monitor schema and destination drift]
    C --> D{Unexpected deliveryNote collection?}
    D -->|No| E[Periodic owner review]
    D -->|Yes| F[Contain SDK and stop new egress]
    F --> G[Identify vendor/APM/offline copies]
    G --> H[Owner + required reviewers decide actions]
    H --> I[Fix producer and retention paths]
    I --> J[Independent synthetic and target verification]
    J --> K[Report VERIFIED/PARTIAL/UNKNOWN]
    K --> E
~~~

### 38.7. Illustrative Evidence Outcome Table

~~~json
{
  "caseRef": "SYN-STATUS-INTELLIGENCE-041",
  "ownerAssignmentVersion": 4,
  "approvedPurposeRef": "delivery_quality_zone_analytics",
  "decisionRef": "SYN-OWNER-DECISION-041",
  "targets": [
    {
      "targetRef": "BI-AGGREGATE-VIEW",
      "outcome": "VERIFIED",
      "evidenceRef": "SYN-EV-BI-041"
    },
    {
      "targetRef": "MOBILE-SDK-V4",
      "outcome": "VERIFIED",
      "evidenceRef": "SYN-EV-SDK-041"
    },
    {
      "targetRef": "APM-LEGACY-LOGS",
      "outcome": "PARTIAL",
      "evidenceRef": "SYN-EV-APM-041"
    },
    {
      "targetRef": "ANALYTICS-VENDOR-HISTORICAL",
      "outcome": "UNKNOWN",
      "evidenceRef": null
    },
    {
      "targetRef": "BACKUP-RESTORE",
      "outcome": "PENDING",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

This is a **hypothetical outcome**. The owner can confirm **future SDK field minimization**, yet must not conclude the entire system has finished resolving historical vendor/APM copies.

### 38.8. Self-Study Questions

1. Why is the owner of an API endpoint not automatically the owner of every field in `CustomerEntity`?
2. Can a data steward unilaterally approve sending raw customer contacts to an AI provider?
3. When are distinct approvals needed between a courier and an analytics partner?
4. Does a data field carrying an `Internal` label prove necessity?
5. Why does a DLP PASS not replace producer-side projection testing?
6. How can an SDK upgrade render an old owner approval invalid?
7. If a vendor accepts data deletion yet returns only HTTP 202, what conclusion is warranted?
8. Does a retention hold for invoices automatically permit keeping marketing copies?
9. Who is accountable at the technical enforcement step, and who accepts scope?
10. When an owner leaves the organization while an old approval has not expired, what must be checked?
11. How should an unknown owner be reported without opening an implicit approval?
12. Why are synthetic tenants A/B sharing the same local `orderRef` needed?
13. Can the metadata ledger store raw phone numbers for audit convenience?
14. If a vector index still holds contact text after source deletion, does ownership end?
15. When a decision is valid yet runtime behavior is wrong, what should the state be?
16. Why can a dashboard showing 100% assigned owners create false confidence?
17. Which rules govern retention legal holds under applicable law?
18. What conditions justify marking `VERIFIED` for a single target only?

## 39. Checklist for Data Owners and Governance Teams

- **Asset scope:** Clear `assetRef`/`domainRef` and source/copy inventory.
- **Assignment:** Active accountable owner and backup owner, with version/expiry.
- **Steward/custodian:** Supporting roles, not equivalent to approval authority.
- **Purpose:** Every collector/consumer has an approved `purposeRef`.
- **Classification:** Data category/label, unknown/conflict review.
- **Field necessity:** Explicit fields and nested paths, no habitual `SELECT *`.
- **Row scope:** Tenant/case/assignment/time window from trusted sources.
- **Precision/frequency:** Bounded and fitted to output.
- **Collection points:** Web/mobile SDK/API/OCR/telemetry inventoried.
- **Access:** Role/action/purpose grants, privileged access, and revocation tests.
- **Internal reuse:** New analytics/BI/AI purposes must be reviewed.
- **Sharing:** Recipient-specific allowed fields, contracts, and subprocessors.
- **Data contracts:** Schema/version/field allowlist and CI drift alerts.
- **Logs/DLP:** No raw phones/tokens/prompts/identity proofs in alerts.
- **AI/RAG:** Minimal tool retrieval, provider/data handling, embeddings lifecycle.
- **Nonprod:** Synthetic fixtures, restricted production-derived snapshots.
- **Copies:** Cache, CDC, Kafka, DLQ, support SaaS, search, BI, backups.
- **Retention:** `PolicyRefs`, start events, exceptions, restricted holds.
- **Deletion:** Per-target plan and verified results, never ACK=complete.
- **Restore:** Current policy/subject decisions re-applied before serving.
- **Subject rights:** Privacy/case workflow collaborates across owners by applicability.
- **Delegation:** Scope/time/approval limits and revocation checks.
- **SoD:** Independent required reviews when risk is high.
- **Owner transfer:** Hand over pending decisions, exceptions, revoke old grants.
- **Approval:** `DecisionRef` with purpose, field, recipient, classification, and expiry.
- **Enforcement:** Implementation/config/probes/tests independent of sign-off.
- **Review:** Triggered after schema, SDK, vendor, legal policy, incident, restore changes.
- **Metrics:** Owner coverage plus unknown copies, expired decisions, drift.
- **Audit:** Metadata-only evidence, ACLs/retention, no raw PII.
- **Incidents:** Accountable owner plus appropriate security/legal/privacy escalation.
- **Policy conflict:** Resolution/alternatives recorded, no implicit ALLOW.
- **Testing:** Negative cross-tenant, stale owner/delegation, new fields, vendor sinks.
- **Residual risk:** `PARTIAL`/`UNKNOWN` assigned an owner and next action.
- **Closure:** Distinguish approved, implemented, verified, and historical copies.

## 40. Summary

**Data owner accountability** is more than sticking a job title onto a dataset. It is the capability to **define and stand behind data decisions at the right scope**, with clear authority, weighing purpose and necessity for every field/row/precision/recipient, coordinating mandatory approvals, and checking whether live systems operate as decided.

A sustainable workflow runs from **inventory and owner assignment → classification, purpose, and minimization → scoped approvals/RACI/delegation → technical enforcement in API/DB/SDK/events/vendors → privacy-safe monitoring → retention/holds/correction/deletion/restore → per-target evidence → event-driven review and escalation**. The data owner does not replace security, privacy, legal, stewards, or technical custodians; strong accountability lies in **collaborating within clear boundaries, never overstepping authority, and never leaving data ownerless**.

A signature, an Approved ticket, an implementation commit, a DLP alert, or a vendor ACK **does not prove data is handled properly everywhere**. When an asset lacks an owner, a decision expires, a vendor copy is unclear, or verification lacks coverage, the system must report **`REVIEW_REQUIRED`, `PENDING`, `PARTIAL`, or `UNKNOWN`** with an owner and next step rather than faking green status. This forms the bridge between governance and the classification, minimization, masking, access, sharing, logging, data subject request, and lifecycle controls across the entire module.
