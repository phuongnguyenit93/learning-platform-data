# Accountability

## Learning objectives

After this lesson, learners can:

- Explain **accountability** in data governance and protection: an organization must define responsibilities, enforce appropriate controls, and **possess evidence proving** those actions.
- Distinguish accountability from **responsibility**, **auditability**, **compliance**, and **lawful basis for processing**, avoiding the misconception that a policy on paper suffices.
- Build matrices of roles, decision owners, and evidence for data inventory, data classification, data minimization, masking, sharing, retention, deletion, and log/backup/test management.
- Link **processing purpose**, evaluated processing conditions/bases, data assets, recipients, and actual controls into a traceable record.
- Design cycles for verification, drift detection, remediation, exception approval, and maintaining accountability across the full data lifecycle.
- Analyze a new deployment scenario to identify who approves, who executes, what evidence to store, and when to re-evaluate.

## 1. What is accountability?

In data protection, **accountability** is the principle and mechanism ensuring an organization **takes responsibility for its data processing decisions and can demonstrate that protective measures have been implemented in practice**.

For example, a company has a policy: "Customer contact data is shared only with shipping partners to deliver active orders." To be accountable, the company cannot merely present that policy sentence. It must be able to show:

1. Who approved the purpose and sharing scope?
2. Which exact field set is transmitted and to which partners?
3. Which roles or services have permission to perform the operation?
4. How did the system enforce field limits, permissions, and log redaction?
5. How is retention managed for primary records, exports, queues, logs, and data at the recipient?
6. Who verifies, when do they verify, and what are the outcomes and remaining exceptions?
7. If out-of-purpose sharing is detected, who decides to halt, remediate, and track through completion?

**Accountability encompasses deciding, executing, verifying, and adjusting.** It is not merely assigning blame when an incident happens.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, accountability runs through inventory, labeling, purpose definition, collection reduction, masking, sharing controls, retention periods, deletion, and governing copies in logs, backups, and tests. These activities need individual owners and evidence while remaining interconnected.

> Core question: **"What did we decide to do with the data, who is accountable, how was it implemented, and with what can we prove it?"**

### 1.1. Accountability is tied to legal context

Many data protection frameworks use the concept of accountability to emphasize organizational responsibility and the ability to demonstrate compliance with applicable principles. However, **mandatory obligations, scope, roles, and required evidence** vary by jurisdiction, data type, inter-party relationships, and processing activities.

This lesson presents a governance and technical model for study and design. Role titles like controller, processor, or data protection officer, as well as requirements for processing bases, notices, recordkeeping, response deadlines, and incident reporting, must be evaluated by responsible teams **under actually applicable laws and policies**; do not treat illustrative examples as universal legal mandates for all organizations.

## 2. How does accountability differ from related concepts?

| Concept | Question | Ordering system example |
|---|---|---|
| **Responsibility** | Who is assigned to perform a specific task? | SRE sets log retention; backend updates the delivery DTO |
| **Accountability** | Who is answerable for the outcome and who proves execution? | Data owner approves scope; control owner tracks verification results and exceptions |
| **Compliance** | Does the activity meet applicable laws, policies, and contracts? | Reviewing sharing and retention conditions against relevant requirements |
| **Auditability** | Can the activity be traced and verified with evidence? | Change records, access configs, log redaction tests, deletion job reports |
| **Transparency** | What are affected individuals informed of and able to understand? | Accurate and appropriate descriptions of data use purposes |
| **Lawful basis / processing condition** | Which basis/condition permits the activity under the applicable framework? | Record assessing processing conditions for delivery operations |
| **Security control** | How does the system enforce protection? | RBAC, encryption, masking, rate limiting, log redaction |

A system may have complete access logs yet **no one accountable for reviewing access permissions**. In that case auditability exists, but accountability governance is missing. Similarly, someone holding a "data owner" title does not generate evidence that retention was enforced.

**Accountability does not replace legal assessment.** Having owners, documents, and audit trails is not sufficient to conclude a processing activity is permitted. Conversely, identifying a legal condition does not automatically create system controls and evidence.

### 2.1. "Having a policy" and "proving enforcement" are two different levels

Consider the policy statement: "Do not write direct personal information into application logs."

| Level | Example | What can be concluded? |
|---|---|---|
| **Intent** | Document forbids logging phone numbers | Organization has stated intent and principle |
| **Design** | Log design uses request IDs, error codes, and redaction filters | Measure designed to meet requirement |
| **Implementation** | Source code and deployed configs apply filters | Intended enforcement mechanism exists |
| **Validation** | Tests verify normal, error, and timeout log paths contain no sensitive data | Evidence exists for tested cases |
| **Operation** | Monitor configs and re-test after changes | Ability to sustain control over time |
| **Remediation** | Detect a new library logging raw bodies, file issue, fix, and re-verify | Process exists to fix drift |

Do not use having a "no-logging policy" as proof that all log leaks are prevented. Conversely, passing a test today does not prove every environment and future release will remain safe.

## 3. Who must have clear accountability?

Responsibility assignment can follow team structure and organization size. Regardless of exact model, separate **purpose/rule decision-makers**, **implementers**, **monitors/reviewers**, and **data recipients**.

| Illustrative operational role | Typical scope of responsibility | Decisions or evidence owned |
|---|---|---|
| **Business/Data Owner** | Confirms collection rationale, purpose, recipients, and retention needs | Purpose statements, classification and sharing-scope approvals |
| **Technical Custodian / Engineering Owner** | Manages systems, schemas, APIs, stores, permissions, jobs, and copies | Configs, code changes, flow maps, test results |
| **Security Team** | Sets protection criteria, reviews risks, monitors drift and access controls | Technical policies, security reviews, detection and remediation |
| **Privacy / Legal / Compliance** | Assesses obligations, processing conditions, notices, agreements, and data subject rights | Assessment records and decisions under applicable rules |
| **SRE / Infrastructure** | Protects operations: logs, backups, restores, keys, infra retention | Backup/log configs, restore drills, retention reports |
| **Data Governance / Steward** | Maintains inventory, metadata standards, sensitivity taxonomy, record quality | Catalog, classification versions, review cadence, unowned-data tracking |
| **Product / Process Owner** | Defines features, business requirements, purpose/scope changes | Feature requirements, decisions on fields/partners |
| **Vendor / Processor / Partner** | Fulfills obligations and controls within agreed scope | Processing agreements, protection/deletion attestations, support contacts |

Identical role titles across different organizations may carry **different decision authorities**. In data protection laws, concepts like "controller/processor" are typically determined by **actual role and relevant legal framework**, not solely by job titles like "Data Owner" or "Vendor". Evaluate legal relationships separately when using those terms.

Do not dump **all accountability** onto the legal team or a single privacy officer. Engineering must still implement and prove controls; purpose approvers must still validate data necessity; vendor managers must still track recipient obligations.

### 3.1. Every task needs a single outcome-accountable owner

When multiple teams collaborate, writing "owned by Engineering and Security" leaves backlog handling ambiguous. Identify at least one **clear accountable owner per decision or activity**, alongside executors, consulted groups, and informed stakeholders.

For example, when trimming fields sent to a shipping carrier:

- Data Owner is accountable for approving the field set per delivery purpose.
- Engineering implements the DTO and request mapping.
- Security confirms transport protection, authorization, and logs.
- Vendor management verifies processing scope and recipient obligations.
- SRE operates queues and logs per approved config.

There is no rule that "one person owns every aspect" of an entire system; accountability must attach to **specific decisions and actual control boundaries**.

## 4. Assigning roles with a RACI matrix

**RACI** describes who is *Responsible* (executes), *Accountable* (ultimately answerable for the activity's outcome), *Consulted*, and *Informed*. It is a task-governance tool, not a way to determine legal status as a controller or processor.

Simple matrix example for a retail system:

| Activity | Data Owner | Engineering | Security | Privacy/Legal | SRE |
|---|---|---|---|---|---|
| Approve purpose statement | **A** | C | C | C | I |
| Inventory schemas, caches, flows, copies | A | **R** | C | I | R |
| Apply sensitivity labels per policy | **A** | R | R | C | I |
| Restrict fields in APIs and events | **A** | **R** | C | C | I |
| Set up masking and access permissions | A | **R** | C | C | I |
| Determine legal conditions for an activity | C | I | C | **A/R** | I |
| Configure retention for logs and backups | A | C | C | C | **R** |
| Evaluate new partner data sharing | **A** | R | C | R | I |
| Verify deletion job effectiveness | **A** | R | C | C | R |

In some rows, A goes to the business-scope approver, while accountability for technical decisions or legal duties may need **separate matrices** with corresponding As. When using a formal RACI, organizations typically assign **one clear A per sufficiently granular task**; e.g., "decide retention" and "operate retention job" should be two distinct tasks.

**How to read:** This matrix is a training model. Do not apply department names or approval rights automatically before the organization defines them in reality. RACI helps assign tasks and spot gaps, yet **does not by itself prove permissions, purposes, or processing are lawful**.

## 5. What should accountability evidence records contain?

Pieces of evidence can connect into a **traceability chain** from request to implementation and verification.

```mermaid
flowchart TD
    P[Purpose statement and business need] --> L[Assess conditions, policies, and risks]
    L --> I[Inventory, classification, and data map]
    I --> D[Design controls and accountable owners]
    D --> C[Code, configs, and actual permissions]
    C --> T[Tests, reviews, and operational evidence]
    T --> M[Monitoring, drift detection]
    M --> R[Remediation, exception approval, and review]
    R --> P
```

To prove purpose-bound processing and lifecycle governance, store:

| Evidence category | Practical check example | Conditions to be useful |
|---|---|---|
| **Decisions and approvals** | Purpose ID, owner, field-set approval records, condition assessment results | Versioned, with approver, timestamp, and scope |
| **Inventory and classification** | Asset ID, storage locations, data categories, labels, copies, owner | Reconciled against live systems, not purely self-reported |
| **Data map / lineage** | Flow ID, source–target, transmitted fields, transforms, recipients | Tied to APIs, queues, exports, and key manual flows |
| **Protection configs** | RBAC/IAM, encryption configuration, log redaction, data masking | Linkable to deployed versions and enforcement scope |
| **Verification** | Field-limit contract tests, authorization tests, log tests, deletion/restore tests | Includes results, timestamp, environment, and test scope |
| **Lifecycle operations** | Retention schedule, job outcomes, cache/export cleanup checks, backup reports | Shows execution status, retries, and exceptions |
| **Third-party sharing** | Recipient list, contracts/processing terms, verification evidence | Accountable vendor manager and active status |
| **Reviews and remediation** | Change requests, issues, audit findings, resolution decisions, closure checks | Includes owner, due date, acceptance criteria, and history |

### 5.1. Retain only enough evidence to prove compliance

Accountability **does not mean storing as much data as possible**. The evidence repository itself can become a sensitive data store if it contains raw requests, emails, addresses, or credentials.

For example, proving a deletion job succeeded can use:

- Internal request ID or controlled reference ID.
- Processed Asset ID and flow ID.
- Timestamp, status, and count of processed objects if appropriate.
- Job version, executing actor/mechanism, and verification outcome.
- Error codes and references to exceptions, without raw customer data.

Evidence records also require **access controls, retention, and integrity protection**. Avoid putting tokens, secrets, connection strings with passwords, or full copies of personal data into tickets/audit evidence.

### 5.2. Evidence must have context

A screenshot saying "log redaction enabled" does not show which environment or version runs it, or whether error paths are covered. A report claiming "100% of fields classified" is meaningless if the inventory missed a queue or partner system.

Good evidence therefore states **scope, timestamp, source, verifier, conditions, and conclusion limits**. A PASS test on staging does not prove every production pipeline complies; verification plans should state impactful differences.

## 6. Linking accountability to the data lifecycle

### 6.1. Collection phase: rationale and scope

Before adding a `date_of_birth` field to an order form, product must state the specific purpose, who confirms the need, and relevant processing conditions. Engineering designs forms and APIs to accept only necessary data; Security/Privacy reviews corresponding requirements.

**Evidence:** new version of purpose statement, field-to-purpose mapping, approval decision, API contract, invalid-field tests, and collection-limit tests.

Marking a field "optional" does not automatically satisfy data minimization. If it is unneeded for any defined purpose, question why the system collects and stores it at all.

### 6.2. Usage phase: purpose, permissions, and masking

The Data Owner defines valid user groups; Engineering and Security enforce permissions by role, data subject, and purpose. Masking may limit phone-number visibility for support staff, yet **never replaces** permission checks at APIs or data queries.

**Evidence:** access policies, authorization code or configs, test results including negative denial cases, periodic access reviews, and appropriately minimal access logs.

### 6.3. Sharing phase: recipients and boundaries

When adding a shipping carrier or email service, responsible parties must assess purpose, fields to transmit, sharing conditions, recipient duties, permissions, and time limits. Engineering enforces field limits, transport protection, retry behavior, and non-leaking logs.

**Evidence:** recipient list, data map, contracts or assessment records, DTO mappings, request tests, config diffs, and recipient management contact.

### 6.4. Copying phase: logs, caches, backups, and tests

The same sensitive field may enter auxiliary systems for operational purposes. Specify the **separate purpose**, custodian, duration, and safeguards for each copy.

| Processing point | Responsibilities to define | Illustrative evidence |
|---|---|---|
| Logs and traces | Who approves log content; who operates redaction, retention, and read access? | Log schemas, filter configs, error-path log tests |
| Caches | Who defines cached fields, TTL, and invalidation after change/delete? | TTL configs, update/delete tests, list of cache replicas |
| Queues/retries/DLQs | Who owns payloads, retention, replay, and stuck messages? | Event schemas, consumer ACLs, queue/DLQ configs, retry checks |
| Backups/snapshots | Who approves recovery targets, retention, restore permissions, and exceptions? | Backup policies, restore tests, snapshot lists, deletion/expiry reports |
| Staging/test | Who authorizes production data use and verifies transformations? | Test-data policies, synthetic data generation, exception records and expiry |
| Exports/BI | Who decides field sets, recipients, lifetime, and download rights? | Job configs, field mappings, download permissions, expiry reports |

Note: backups are copies serving recovery and may be needed for RPO/RTO or retention duties. Accountability here does not mean deleting every backup immediately, but rather having **owners, retention rationales, permissions, and appropriate expiration/recovery workflows**.

### 6.5. Expiration and deletion phase

When a purpose ends or a valid deletion request arrives, workflows must locate and handle copies per inventory, classification, and applicable obligations. Auditable accountability must clarify:

1. Who verifies conditions, scope, and exceptions for the request?
2. Who locates data across databases, caches, logs, exports, queues, analytics, tests, and recipients?
3. Which systems delete, expire, or restrict access; which must wait for retention schedules?
4. Who checks jobs, retries failures, and confirms partner outcomes?
5. If data is restored from an old backup, which workflow reapplies required deletions?
6. Who stores sufficient evidence without raw sensitive data?

Never report "deleted everywhere" based solely on primary database row deletion. When a copy cannot yet be deleted due to obligations or technical limits, document the exception, owner, expiry, and interim safeguards.

## 7. Minimum accountability record for a processing activity

No single form fits every organization. A governance record can live in a catalog, ticketing system, or metadata registry, provided it links to code, configs, and evidence.

### 7.1. Illustrative YAML example

```yaml
record_id: processing.shipping.delivery
purpose_id: P-DELIVERY
purpose_statement: >-
  Use recipient info and active orders to coordinate delivery.
business_owner: logistics-operations
technical_owner: order-platform
privacy_review: review-required
review_status: owner-reviewed

assets:
  - orders.shipping_details
  - shipping.dispatch_event
  - shipping.retry_queue
  - partner.shipping_request
data_categories:
  - recipient_contact
  - delivery_address
classification_reference: classification-policy-v1

approved_recipients:
  - contracted-shipping-partner
fields_shared:
  - shipment_id
  - recipient_name
  - recipient_phone
  - delivery_address

legal_basis_review_reference: legal-review-ticket-123
retention_reference: shipping-retention-policy
deletion_workflow_reference: shipping-data-lifecycle
controls:
  - access-control-by-order
  - minimum-field-dto
  - transit-encryption
  - redact-request-body-from-logs

evidence:
  - dto-contract-test-2026-11
  - shipping-access-review-2026-11
  - log-redaction-test-2026-11
open_findings:
  - item: confirm-partner-retention
    owner: vendor-management
    status: pending

last_verified_at: "2026-11-30"
review_triggers:
  - new-data-field
  - new-recipient
  - changed-purpose
  - retention-change
  - new-storage-or-log-copy
```

All values here are hypothetical. `legal_basis_review_reference` is a **reference to a required review**, not a conclusion that the activity holds valid processing conditions. `review_status: owner-reviewed` shows an owner reviewed it, not a compliance certification. The `evidence` strings are examples of document/evidence IDs, not real proof.

### 7.2. Consistency requirements

Records are useful only when key links stay accurate:

- `purpose_id` maps to an active purpose statement and owner.
- `assets` accurately lists used data points, including key copies.
- `fields_shared` matches actual API contracts or export configs.
- Classification labels reflect combined fields and context.
- Access permissions and log redaction are verified on the relevant deployed version.
- Retention/deletion references point to workflows with accountable owners.
- Open findings have owners, priorities, due dates, and statuses.
- Verification timestamps are sufficiently recent relative to the latest change.

**A register with every box filled in yet disconnected from operations** proves only metadata entry, not that protective requirements are enforced.

## 8. End-to-end example: integrating a new shipping partner

A commerce platform integrates a new shipping partner. Initially the service outputs the entire customer object, including name, phone, address, date of birth, and marketing preferences. Developers plan to log request bodies for debugging and copy real payloads to staging.

### 8.1. Defining purpose and decision boundaries

**Illustrative purpose statement:** "Use recipient name, contact info, and address for orders requiring delivery to arrange shipping and update delivery status."

The business owner must justify why each field is shared. From that purpose, date of birth and marketing preferences have no obvious reason to go to the carrier; implementation removes them from the DTO. Legal/policy functions evaluate sharing conditions and obligations.

### 8.2. Assignment and evidence per action

| Action | Accountable / responsible owner | Auditable evidence |
|---|---|---|
| Approve purpose and field set | Logistics Data Owner | Decision record, field-to-purpose matrix |
| Define sharing conditions and partner duties | Privacy/Legal and Vendor Management per assignment | Assessment record, appropriate terms, and contacts |
| Update data map and inventory | Data Governance with Engineering | Asset/Flow IDs, schemas, recipients, retention, version |
| Remove unneeded fields from requests | Backend Engineering | DTO/schema diffs, contract tests excluding excess fields |
| Authorize and protect transport | Security and Engineering | Policy/configs, access-denial tests, transport checks |
| Do not log sensitive payloads | Engineering and SRE | Redaction configs, normal/error/retry path tests |
| Control staging/test | QA and Engineering | Synthetic fixtures or exception records, permission checks |
| Track retention and deletion requests | Logistics/Platform/Vendor in scope | Expiry workflows, recipient confirmations, verification outcomes |
| Close findings and approve release | Authorized release approver in change workflow | Review records, issue resolutions, release evidence |

**Expected outcome:** the integration API sends only delivery-relevant fields, copy locations are recorded, partner obligations are defined, and operational evidence exists. A business goal never justifies skipping condition reviews or policy approvals.

### 8.3. Decision status must be stated transparently

Suppose contract tests PASS and log redaction PASSes, yet the partner's retention period remains unconfirmed. The record should state:

- Two technical controls verified within test scope.
- Partner retention item is `pending`, with an owner and due date.
- Release or sharing decision depends on risk approval workflow and applicable obligations.
- Never claim "all protection requirements complete" based on those two passing tests.

Accountability includes **honestly representing what is still unknown or unfinished**.

## 9. Enforcing accountability in the software development lifecycle

Embed accountability into existing workflows so engineering changes do not drift from governance records.

### 9.1. At the design stage

When a new request to collect or use data arises:

- Define purpose statement, owner, data categories, and processing conditions to review.
- Create or update inventory, data map, sources, and recipients.
- Evaluate per-field need, sensitivity labels, and secondary copies.
- Put permissions, masking, retention, deletion, and logging requirements into acceptance criteria.
- Record decisions and exceptions with stable IDs for traceability.

### 9.2. During code review and deployment

Changes requiring review triggers include: adding personal data fields, opening new endpoints/exports, adding event consumers, broadening read access, logging payloads, integrating vendors, increasing retention, or copying production to test.

Code review checklists can require linking a `purpose_id` and `asset_id` when changing sensitive data. However, pasting links into a pull request **does not enforce** requirements by itself. Reviewers must inspect actual payloads, permissions, and resulting flows.

### 9.3. In operations

- Track ownership of new or unclassified assets.
- Monitor abnormal changes in payloads, exports, IAM, and log configs.
- Check retention/deletion job results and unresolved exception counts.
- Re-examine vendors, sharing details, and processing condition versions upon change.
- Log incidents, investigate root causes, and confirm fixes with evidence.

Automation can assist: comparing schemas against inventory, detecting new fields in logs, running contract tests, checking TTLs, or flagging unowned assets. Tools provide **bounded signals and evidence**; accountable people still must act on results.

## 10. Managing drift, exceptions, and incidents

Any real accountability program will uncover non-compliance. What matters is having **clear feedback loops**, rather than treating "zero findings" as proof of perfection.

### 10.1. Finding resolution workflow

```mermaid
flowchart TD
    D[Detect drift] --> C[Classify impact and scope]
    C --> O[Assign owner and deadline]
    O --> R{Can fix immediately?}
    R -->|Yes| F[Implement fix]
    R -->|Not yet| E[Assess exception and interim controls]
    E --> F
    F --> T[Verify in appropriate scope]
    T --> V{Criteria met?}
    V -->|No| O
    V -->|Yes| H[Close finding and store minimal evidence]
    H --> A[Review root cause and update policy]
```

Suppose a new log collector captures customer phone numbers. Responsible teams must identify where logs landed, who can read them, which copies remain, and for how long; deploy source redaction; handle already-written logs per applicable policy; re-test normal/error paths; and update the inventory.

### 10.2. Exceptions must have boundaries

A technical exception may need time—for example, immutable backups unable to delete one record immediately. Exception records should document:

- Which policy or control is not yet fully met.
- Rationale and scope of affected assets/data.
- Impact and relevant legal/processing conditions.
- Competent decision-maker; validity period.
- Interim compensating controls, owner, and closure plan.
- Monitoring mechanism and revocation conditions.

**Never use exceptions as default permission for legally prohibited activities.** If questions exist around lawfulness of processing, escalate to competent roles and assess under applicable regulations before proceeding.

### 10.3. When incidents occur

Incident response must unite security and privacy: identify data scope, stores, and recipients, preserve necessary evidence, contain spread, assess statutory notification/reporting duties, remediate, and prevent recurrence.

Do not wait for an incident to discover owners, copies, and recipients. Maintained inventories, data maps, and accountability records narrow investigations and cut coordination time.

## 11. Measuring accountability effectiveness

Effectiveness cannot be measured by pages of published policies. Use metrics reflecting **ability to assign accountability and verify execution**.

| Illustrative metric | Measurement / meaning | Interpretation caveat |
|---|---|---|
| **Asset ownership coverage** | Share of in-scope assets with confirmed owners | A name alone does not prove they understand and accept duty |
| **Purpose traceability** | Share of key activities/flows linked to purpose statements | Recorded purposes may still be overly broad or unapproved |
| **Classification coverage** | Share of sensitive assets with labels and reviewers | Must verify detection and label quality after changes |
| **Control verification coverage** | Share of priority controls with valid test evidence | Staging PASS does not cover all of production |
| **Retention/deletion evidence** | Share of assets with expiry/deletion mechanisms and test outcomes | Does not imply backups or partner copies are all gone |
| **Access review completion** | Number/share of sensitive permissions reviewed in period | Completing a review does not ensure actual rights were fixed |
| **Open findings by age/severity** | Drift backlog and resolution time | Never reduce findings by reducing detection |
| **Copy and third-party coverage** | Share of copies and recipients inventoried with owners | Reconcile against live flows, not only self-declared lists |
| **Change review compliance** | Share of sensitive changes assessed for purpose and data map | Check-box reviews do not reflect decision quality |

Set review cadences by data sensitivity, risk, change rate, and policy. No universal percentage threshold fits every organization. Good dashboards show **backlogs, exceptions, verification status, and scope limits** so accountable leaders can decide.

## 12. Common mistakes

| Misconception or bad practice | Consequence | Improvement |
|---|---|---|
| "Having a policy means we have accountability." | Fails to prove the system enforces policy | Bind decisions to code, configs, tests, operations, and reviews |
| "Having logs means we are accountable." | Unknown who reads logs, decides, or fixes drift | Assign owners, review workflows, scope, and outcomes |
| "Security/Legal owns all data responsibility." | Product/Engineering/Vendors lack ownership at their steps | Build decision and role matrices per activity |
| "Having consent or a basis is enough." | Can still over-collect, over-share, or retain too long | Separately assess purpose, minimization, and lifecycle measures |
| "All data is already in the inventory." | Misses logs, exports, queues, backups, tests, and partners | Periodic discovery, pipeline reconciliation, owner reviews |
| "Masked fields are no longer sensitive." | Originals in APIs, DBs, logs, or copies can still leak | Control storage, permissions, log redaction, and usage purposes |
| "Deleted from DB so close the request." | Downstream copies persist | Use deletion maps, per-location evidence, and document exceptions |
| "Log all requests and logs as proof." | Creates new sensitive stores and increases leak risk | Store minimal metadata with permissions, retention, and integrity |
| "RACI roles equal controller/processor roles." | Confuses internal task split with legal obligations | Determine legal roles by activity and applicable law |
| "One passing test covers every environment." | Misses production configs, error paths, and post-release changes | Record scope, version, environment, and schedule re-checks |
| "Marked as an exception so it can stay forever." | Unresolved drift with unclear decision-makers | Expiry dates, conditions, approvers, and remediation plans |

## 13. Hands-on exercise: building an accountability record for receipt delivery

**Scenario:** A retail app generates PDF receipts containing customer name, order ID, item list, total amount, and delivery address. PDFs sit in object storage for re-download; Receipt Service sends files to an email provider. The system logs dispatches, keeps backups, and uses near-production data in staging. Support asks to add permission to download all PDFs for quick lookup.

### 13.1. Tasks

1. Write a specific **purpose statement** for sending and supporting receipt downloads.
2. List at least seven assets or locations: Order DB, Receipt Service, PDF object storage, email provider, logs, backups, staging, and the support download path if applicable.
3. For each location, identify business owner, technical owner, data categories, permissions, and retention/deletion mechanisms needing verification.
4. Use RACI or an equivalent table to assign decisions on PDF fields, support permissions, sharing terms, log protection, retention configs, and deletion evidence.
5. Specify three concrete checks to prove **enforcement**: e.g., unauthorized-access test, checking logs lack raw PDFs, storage expiry job outcomes.
6. Evaluate the proposal "support can download all PDFs": why does the purpose statement not grant that right, and how can it be narrowed per order/ticket?
7. Record information **that cannot yet be asserted** without assessment: email provider retention, backup handling, legal conditions, and duties upon deletion requests.

### 13.2. Reference solution

**Sample purpose statement:** "Use necessary transaction data and email address to generate, deliver, and let buyers retrieve receipts corresponding to completed orders, within approved scope and duration."

| Location or decision | Accountable owner | Evidence and limits |
|---|---|---|
| Fields inside PDF | Product/Data Owner and Receipt Engineering | Approved field list; tests ensuring PDFs exclude non-receipt fields |
| Download PDF from storage | Platform and Security, per business decision | Verify only order owner or authorized role can access; appropriately scoped/expiring links |
| Send via email provider | Owner and vendor management | Data mapping, sharing conditions, recipients; provider retention requires verification |
| Receipt dispatch logs | Engineering and SRE | Tests ensuring normal/error/retry logs contain no raw PDFs, tokens, or excess contact info |
| PDF backups | Infrastructure/SRE and retention owner | Recovery targets, restore permissions, retention, and post-restore expired-PDF handling |
| Staging/test | QA and Engineering | Synthetic or verified transformed data, permissions, and lifetime |
| Customer support | Support Owner and Security | Order/ticket-scoped access; checked and audited with minimal metadata |
| Legal/policy records | Privacy/Legal per assignment | Assessment results for processing conditions, notice duties, exceptions, and decisions |

A strong exercise answer clearly states **who decides, who executes, how it is verified, evidence scope, and what remains incomplete**. Do not invent retention periods or assume deletion obligations across all parties solely from the example.

### 13.3. Extension scenario: discovering an issue

Suppose logs after a new release contain PDF download URLs with tokens. Learners must:

1. Isolate systems that received the logs and classify impact severity.
2. Assign an owner to stop token logging, assess existing logs, and restore properly scoped access.
3. Check incident handling conditions and notification/reporting duties per appropriate workflow.
4. Run regression tests across normal and error code paths.
5. Store minimal evidence, update the inventory, and close the finding after verification.

## 14. Accountability implementation checklist

- [ ] Every processing activity has a clear purpose, owner, and approval status.
- [ ] Applicable legal conditions, policies, and obligations are evaluated by responsible roles.
- [ ] Data, fields, flows, copies, and recipients are recorded in inventory/data maps.
- [ ] Sensitivity labels, protection requirements, and approvers exist for key scopes.
- [ ] Clear assignment of who decides, implements, verifies, and is informed.
- [ ] Reduction of collection, sharing, and retention ties to concrete purposes.
- [ ] Permissions, masking, encryption, redaction, and log configs are tested in practice.
- [ ] Caches, queues, exports, backups, tests, and partners have owners and lifecycle rules.
- [ ] Evidence exists for retention, deletion, exceptions, and backup-restore handling.
- [ ] Every finding has an owner, priority, deadline, and closure evidence.
- [ ] Change processes trigger reviews when adding fields, recipients, purposes, or copies.
- [ ] Accountability evidence contains only necessary info with separate permissions and retention.

**Remember:** Accountability turns data protection goals into **owned responsibilities, grounded decisions, deployed controls, and inspectable evidence**. By tying these elements to processing purposes, classification, minimization, and all data copies, organizations gain a real foundation to detect drift, remediate, and demonstrate the verified scope of compliance.
