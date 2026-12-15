# Purpose statement

## Learning objectives

After this lesson, learners will be able to:

- Explain a **purpose statement (data processing purpose statement)** and why a clear purpose is an input to data classification, minimization, sharing, retention, and deletion.
- Distinguish **processing purpose** from **technical operation**, **processing basis under applicable law**, **privacy notice**, and **consent**.
- Write a concrete purpose statement sufficient to answer who may process which data, for what outcome, within what scope and timeframe.
- Link a purpose to data fields, processing flows, systems, recipients, sensitivity labels, access conditions, and lifecycle policies.
- Review requests to add features or reuse data, detect *purpose creep*, and design a purpose change governance workflow.
- Practice revising vague statements into verifiable purposes through examples covering orders, delivery, customer support, and analytics.

## 1. What is a purpose statement?

A **purpose statement** is a clear, concrete description of **why data is collected, used, stored, shared, or processed** to achieve a defined business outcome. In data protection governance, a purpose statement must be specific enough for a reviewer to determine **which data is necessary, which actions are appropriate, and which actions fall outside the purpose**.

For example, an online store requires a buyer's address. The statement:

> "Collect and use recipient name, contact number, and shipping address to coordinate shipping and provide progress updates for orders placed by the customer."

enables verifying multiple decisions: is date of birth needed for delivery; may the entire purchase history be transferred to a partner; how long must delivery data be kept once the order completes; should the address be written to error logs? By contrast, "collect data to support business operations" is too broad to answer those questions.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the purpose statement connects **data inventory**, **data classification**, **data minimization**, **masking**, **sharing limits**, **retention**, **deletion**, and the protection of copies, logs, and test environments. The right purpose determines *where data should exist and be used* before safeguards are chosen.

### 1.1. A purpose statement is a design constraint

An inventory record may state: `customer.phone` resides in PostgreSQL and is synced to the Shipping Service. The purpose statement adds the rationale: "Contact the recipient regarding delivery scheduling for an active order." From there, engineering can restrict access conditions to when staff or systems need to coordinate delivery, rather than granting all internal staff read access to every phone number.

A purpose must translate into **operational rules**: which fields are collected; which services use them; what data is shared; which views require masking; when necessity ends; and how to verify actual usage stays within scope.

Purpose **does not automatically grant permission**. Data still requires protections matched to sensitivity, organizational policy, applicable rules, and appropriate access controls.

### 1.2. Multiple purposes can apply to the same data

An email address may serve receipt delivery, account verification, and marketing messages, yet these are **different purposes**. They must be separated in the inventory and processing workflows. Collecting an email for receipts does not imply default permission to use it for product promotions.

Each purpose may carry different owners, required data, recipients, processing bases, triggering conditions, retention rules, and user choice options. Governance must evaluate each purpose and any request to combine data.

## 2. Distinguishing commonly confused concepts

| Concept | Question answered | Example |
|---|---|---|
| **Purpose statement** | Why does the organization process the data, and to achieve what outcome? | "Send electronic receipts for orders completed by the customer." |
| **Processing operation** | What does the system do with the data? | Collect email, generate PDF, send via email provider, store delivery status |
| **Data category** | Which categories of data are involved? | Contact email, transaction details, shipping address |
| **Data inventory** | Where does the data reside, who holds it, to whom is it sent? | Order DB, Receipt Service, email provider, logs, backups |
| **Lawful basis / processing basis** | Which legal condition permits or governs processing under applicable regulations? | Specific value must be determined by legal/policy owners |
| **Consent** | Has the data subject expressed consent where required by law and policy? | Opt-in choice to receive promotional newsletters, where consent applies |
| **Privacy notice** | What information does the organization disclose to data subjects? | Purposes, data categories, usage/sharing practices, and disclosures per applicable law |
| **Retention rule** | Until when is data retained and how is it handled upon expiration? | PDF retained per approved policy, then expired in the archive |

**A purpose is not a legal basis.** Two purposes with equally valid business reasons may still be subject to different processing conditions. Nor should "having a reasonable purpose" be equated with "having a sufficient legal basis/condition." Determining consent, processing basis, notice, or data subject rights depends on applicable law and policy; it cannot be inferred solely from a purpose statement.

**A purpose is also not a feature name.** "Use Kafka to sync customer" is a technical operation or design; "sync minimal delivery details to workers to fulfill open orders" describes the business rationale and scope.

### 2.1. Internal purposes and notices to data subjects

An **internal purpose statement** needs enough detail for design and auditing: `purpose_id`, data categories, operations, owner, recipients, constraints, and evidence records.

**Public content** in a privacy notice must be intelligible, suited to readers, and satisfy transparency obligations under applicable rules. Both descriptions must be consistent regarding the substance of the purpose, though they do not need to share the exact same structure or full technical metadata.

For example, a customer notice may state: "We use your contact info and address to deliver the items you ordered." The internal description adds the field list, APIs, partners, durations, storage methods, and deletion flows. Changing the internal description must not create data practices that contradict disclosures already provided.

## 3. What does a good purpose statement need?

A statement sentence can be brief, but governance systems should store sufficient metadata to verify data necessity.

| Component | Verification question | Delivery example |
|---|---|---|
| **Subject or context** | Whose data or which transaction's data? | Recipient of an active purchase order |
| **Processing verb and outcome** | What must the organization do and achieve? | Coordinate shipping, confirm delivery status |
| **Required data categories** | Which fields serve the goal? | Recipient name, address, contact number, order ID |
| **Situational boundary** | When or under what conditions is it used? | Only for orders requiring delivery, for delivery fulfillment |
| **Recipients or receiving groups** | Who needs the data to fulfill the purpose? | Shipping Service and approved shipping partners |
| **Duration / completion event** | When does the purpose cease to be active? | After delivery completion and expiration of valid retention periods |
| **Owner and referenced policies** | Who approves, who verifies? | Logistics Operations and lifecycle policy |

Do not cram every element into one unreadable sentence. A better approach is writing **one clear purpose sentence**, then storing constraints in a `purpose_id` record linked to the data inventory. Legal conditions, notice requirements, and data subject rights must be managed explicitly in their proper places.

### 3.1. Sentence framing template

You can use this template:

> "Process **[specific data category]** of **[subject/context]** to **[action producing clear business outcome]**, within **[situation or condition]**, and share only with **[necessary recipient group]** when it serves the purpose."

Example:

> "Use the buyer's email and necessary transaction details to generate and send a receipt for a completed order via the approved email delivery service."

Accompanying metadata specifies exact data fields, providers, retention periods, deletion paths, and controls; it can evolve when implementation architecture changes while the **business purpose stays unchanged**.

### 3.2. Quality check criteria

A purpose statement should have these characteristics:

1. **Specific:** readers understand the desired outcome, not just a generic slogan.
2. **Relevant and explainable:** the purpose relates to a real process, not justifying collecting data "for future use."
3. **Bounded:** readers can tell when a field, recipient, or action lies **out of scope**.
4. **Translatable into technical decisions:** sufficient to design DTOs, permissions, masking, retention, and export controls.
5. **Clear to stakeholders:** uses plain business language, explaining jargon if present.
6. **Owned and maintained:** carries a `purpose_id`, owner, version, and review process.

Phrases such as "improve experience," "serve the business," or "optimize product" may express direction, yet are usually **too broad to stand alone as a purpose statement**. Specify which activity, which data, and which outcome—for instance, "count payment failures by app version to prioritize payment bug fixes."

## 4. Examples: from vague statements to verifiable purposes

| Insufficiently specific statement | Issue | Verifiable statement template for review |
|---|---|---|
| "Use customer info for business operations." | Unclear activity, limits, and recipients | "Use name, phone, and shipping address to deliver the exact order placed by the customer." |
| "Collect location to improve service." | Unclear whether exact coordinates or region, when, and why | "Use the delivery zone selected by the user to calculate shipping fees and estimate delivery time for the current order." |
| "Sync data to CRM." | Describes a technical operation, lacks outcome | "Record necessary support interaction history so assigned staff can resolve open inquiries." |
| "Store logs for inspection." | Unclear incident types or fields to log | "Record request ID, error code, and processing timestamp to investigate transaction errors and monitor availability." |
| "Retain data for later analysis." | Unspecified future purpose | "Aggregate successful order counts by week and region to forecast shipping demand." |
| "Send emails to users." | Does not distinguish transactional from promotional | "Send account creation confirmations and notices necessary for account management." |
| "Back up data." | Technical activity, omits outcome and scope | "Maintain controlled backups to recover transaction data after incidents per approved recovery objectives." |
| "Use data for product development." | Could legitimize endless new purposes | "Aggregate API error codes and response times to identify checkout steps needing optimization." |

Statements in the final column are **educational suggestions**. Every organization must still check actual data and outcomes, access rights, retention periods, processing conditions, and suitable notices.

### 4.1. The "Is this within purpose?" test

Given "use phone number for delivery contact," test four requests:

- **Delivery driver calls customer to confirm time window:** may fit if tied to an active delivery and permitted by permissions/conditions.
- **Analytics exports all phone numbers to forecast next week's orders:** no evident necessity; regional order stats may suffice.
- **Marketing sends promotions after delivery completes:** a different purpose, must be evaluated independently.
- **Write phone numbers to HTTP logs for debugging convenience:** usually unnecessary to complete delivery; review minimal logging design.

If a statement cannot help distinguish these four scenarios, it may still be too broad.

## 5. Process for defining and approving a purpose statement

### Step 1 — Identify the concrete business activity

Start from a feature or workflow: delivery, sending receipts, fraud prevention, support ticket resolution, backup recovery, or performance measurement. Record a **verifiable output**, such as "receipt sent to the customer-designated address" or "API error traced via correlation ID."

Do not start by grabbing every column already in the database and inventing a generic purpose to keep them.

### Step 2 — Identify subjects, data, and operations

From each outcome, tabulate the genuinely needed data categories, record scope, operations (collect–use–store–share–delete), and affected subjects. Use the data inventory and data map to locate sources, processing points, and copies.

For example, delivery may require the order's destination address; it does not obviously require date of birth, marketing preferences, browsing history, or the full list of past orders.

### Step 3 — Define limits and lower-data alternatives

Ask:

- Can required fields be collected only at the moment needed?
- Can data already provided for the same purpose be used instead of re-collecting?
- Can an order ID or reference be passed instead of the full profile?
- Can data be aggregated or reduced in granularity for analytics?
- Are copies needed in caches, queues, logs, exports, backups, and test environments? For how long?
- Can synthetic data be used for test environments instead of copying production?

A specific purpose yields **criteria to reject surplus data**. If engineering cannot explain why a field is needed for the outcome, mark `needs_review` rather than retaining it by default.

### Step 4 — Determine permissions, recipients, and processing conditions

List roles and partners needing the data to fulfill the purpose. Distinguish **operational access**, **support access**, **external processor sharing**, and **manual data exports**.

In parallel, policy/legal owners determine applicable conditions and bases under relevant regulations, transparency duties, data subject choices, and exceptions. A clear purpose **does not replace** these assessments.

### Step 5 — Write the statement, attach metadata, and approve

Draft a plain sentence, then store `purpose_id`, owner, data categories, operations, recipients, related sources/policies, verification state, version, and review schedule. Approval authority belongs to organizational governance; do not assume an API author can self-approve a new purpose.

### Step 6 — Translate into enforceable controls

Link the purpose statement to:

- **Form/API contracts:** required fields only, validation, and mandatory/optional conditions.
- **Authorization:** permissions and query scopes matching the approved purpose.
- **DTOs/events:** send only the exact field set to consumers and partners.
- **Masking and log redaction:** prevent data exposure at display or observability points that do not need raw values.
- **Retention:** duration tied to purpose completion events and related obligations; deletion workflows.
- **Inventory/lineage:** all processing points, copies, test environments, backups, and recipients documented.

### Step 7 — Verify in practice and review upon change

When adding new fields, new consumers, new partners, changing analytics models, or proposing data reuse for a different purpose, revisit the purpose statement and assess appropriateness prior to deployment. Keep version history and decision evidence, while avoiding storing raw customer data in governance documents.

## 6. End-to-end example: e-commerce system

A system stores customer profiles, orders, shipping info, receipts, and error logs. Product simultaneously proposes three features: sending receipts, delivering orders, and reporting order counts by region.

### 6.1. Separating three independent purposes

| Purpose ID | Illustrative purpose statement | Required data | Data/activities not automatically in scope |
|---|---|---|---|
| `P-ORDER-DELIVERY` | "Use recipient and deliverable order details to coordinate shipping, make delivery contact, and update delivery status." | Order/tracking ID, recipient name, address, necessary contact number | Date of birth, advertising, browsing history, all past orders |
| `P-RECEIPT` | "Use receipt email and necessary transaction info to generate, send, and support retrieval of receipts for completed orders." | Email, order ID, transaction details needed on receipt | Viewed products list, marketing preferences, access tokens |
| `P-OPS-METRICS` | "Aggregate completed order counts and processing durations by week/region to forecast delivery workload." | Status, timestamps, region at appropriate granularity | Name, phone, detailed address when aggregated stats suffice |

The same `order_id` may appear in all three activities, yet **usage rights, granularity, and recipients differ**. Avoid merging them into "process order data for all needs."

### 6.2. Linking purpose statements to a data map

```mermaid
flowchart LR
    C[Customer] -->|Order details| A[Checkout API]
    A --> D[(Order DB)]
    D -->|Required shipping fields| S[Shipping Service]
    S -->|Order fulfillment details| P[Shipping Partner]
    D -->|Receipt fields| R[Receipt Service]
    R -->|Receipt and recipient email| E[Email Provider]
    D -->|Minimal measurement fields| M[Aggregation Job]
    M --> B[(Aggregated Report)]
    A -->|Request ID, error code| L[(Secured Logs)]
```

Each arrow needs `flow_id`, `purpose_id`, data category, owner, recipient, retention, and verification status. If a pipeline loads the entire `customers` table into the analytics warehouse for `P-OPS-METRICS`, the map reveals that data scope exceeds current need.

### 6.3. Basis for limiting sharing

For `P-ORDER-DELIVERY`, the shipping partner may need the address and contact number for the assigned order, but does not automatically gain the entire customer profile. Marketing does not gain data usage rights merely by belonging to the same company. Logs and tests have no reason to capture full delivery details if technical objectives are met with minimal metadata.

A purpose statement should establish **clear boundaries** between approved behaviors, behaviors needing further review, and out-of-scope behaviors.

## 7. Metadata and governance of purpose statements

In a small system, a controlled purpose register can live in a spreadsheet. With many services, a metadata catalog or repository linked by stable identifiers works better. No single universal schema is mandated; what matters is clear accountability and traceability.

### 7.1. YAML record example

The following example illustrates an internal governance record:

```yaml
purpose_id: P-ORDER-DELIVERY
title: Fulfill ordered shipments
statement: >-
  Use recipient and deliverable order information to coordinate shipping,
  make delivery contact, and update status of active orders.
owner: logistics-operations
data_subject_context: order_recipient
processing_operations:
  - read_order
  - prepare_shipping_request
  - share_with_approved_carrier
  - update_shipping_status
required_data_fields:
  - shipment_id
  - recipient_name
  - recipient_phone
  - delivery_address
excluded_data_fields:
  - date_of_birth
  - marketing_preferences
approved_recipients:
  - shipping-service
  - approved-carrier
related_assets:
  - orders.shipping_details
  - shipping.dispatch_event
  - partner.shipping_request
classification_reference: data-classification-policy
access_policy_reference: fulfillment-access-policy
retention_reference: shipment-lifecycle-policy
deletion_reference: shipment-data-deletion-workflow
legal_review_reference: legal-review-required
verification_state: owner_reviewed
version: 1
last_reviewed_at: "2026-11-30"
review_triggers:
  - new_data_field
  - new_recipient
  - new_processing_purpose
  - retention_change
```

This is **descriptive metadata**, not an automated configuration enforcing permissions, legal basis, or retention. Fields such as `legal_review_reference`, `retention_reference`, and `classification_reference` are simply links to required assessments and policies. Do not interpret `owner_reviewed` as confirmation that all legal conditions have been satisfied.

`lawful_basis` or similar legal fields can be stored in the register if needed, provided their values are determined under applicable laws and approval processes—never inferred from the purpose name.

### 7.2. Mapping purposes to data assets and flows

| Component | Required link | Benefit |
|---|---|---|
| `purpose_id` ↔ `asset_id` | Which asset serves which purpose | Finds purposeless data or out-of-context reuse |
| `purpose_id` ↔ `flow_id` | Which flow moves data for which purpose | Controls recipients, field sets, and sharing |
| `purpose_id` ↔ `data_field` | Which fields are genuinely needed for the purpose | Assesses minimal collection and schema impact |
| `purpose_id` ↔ `role/service` | Who may perform which operations | Designs job-scoped access control |
| `purpose_id` ↔ `retention_rule` | End conditions and retention periods | Removes data no longer needed or manages exceptions |
| `purpose_id` ↔ `notice/policy` | Commitments, notices, and relevant policies | Reviews consistency ahead of changes |
| `purpose_id` ↔ `owner/version` | Who approved, which revision | Audits history, blast radius, and accountability |

One asset may relate to multiple purposes; avoid attaching one "general purpose" to an entire database if tables/fields serve distinct activities. Likewise, one purpose can span multiple services, logs, backups, and partners; map it to every location where actual data resides.

## 8. Purpose statements govern minimization and data protection

### 8.1. Minimization at collection

A purpose statement distinguishes **mandatory**, **optional**, and **unnecessary** data. If an app only needs a region to quote shipping fees, do not automatically ask for exact GPS coordinates. If date of birth is needed for a valid business workflow, specify that exact purpose, the age range/value needed, and whether a lower-data approach exists.

A field "collected for future use" lacking a concrete purpose must be re-evaluated. Pre-collecting data confers no right to use it for a later feature.

### 8.2. Minimization during use and sharing

From the purpose statement, apply **field projection**, record limits, and access timing. Example query fetching only fields serving a delivery request:

```sql
SELECT shipment_id, recipient_name, recipient_phone, delivery_address
FROM shipping_details
WHERE shipment_id = :shipment_id
  AND status = 'READY_FOR_DISPATCH';
```

This hypothetical SQL example demonstrates **retrieving only data within task scope**; it does not enforce authentication or authorization by itself. Before querying, the system must also verify that the user/service is authorized for that order and processing purpose.

When sharing with partners, the purpose must explain **who needs it**, **why**, **which fields**, and **for how long**. Data sent to partners may also be copied into logs, queues, or backups; these locations need corresponding inventorying and policies.

### 8.3. Masking, classification, and logs

**Data classification** establishes sensitivity level and protective controls; the **purpose statement** explains when using a sensitive field is necessary. A support agent may view a masked phone number in most tasks and see the full number only when an authorized workflow truly requires making contact.

Operational logs typically have a different purpose than delivery or sending receipts: error investigation and ensuring uptime. Therefore, "delivery needs the address" cannot justify logging full addresses. Instead, verify which request IDs, error codes, statuses, latencies, and metadata suffice for technical purposes. Redaction rules must execute before data enters collectors, traces, or error-reporting systems.

### 8.4. Retention and end-of-lifecycle handling

Purpose helps determine the **event ending necessity**, though it does not independently yield a single retention number. Retention periods also depend on archiving obligations, disputes, recovery, security, and applicable rules. A purpose register should reference the retention policy and name exception approvers.

For instance, shipping details for an active order may cease to have immediate operational need after delivery, yet certain transaction records may need to remain longer under applicable obligations. Concrete decisions are needed for databases, caches, exports, logs, analytics, backups, and third-party data; do not assume all must be deleted at the exact same instant.

**Deleting at the source does not mean deleting all copies.** Where immutable backups prevent immediate per-record removal, processes must restrict access, enforce policy-based retention, and manage re-emergence risk during restores. Data recipients must carry appropriate responsibilities and coordination mechanisms.

## 9. Purpose creep: when data is used off-purpose

**Purpose creep** occurs when data usage scope gradually expands beyond the original purpose without corresponding assessment and approval.

Example: a store collects phone numbers to confirm deliveries. Months later, a growth team asks to pull all phone numbers from past orders to send promotional texts. That feature uses the same field yet **introduces a new purpose**. Never assume the delivery purpose covers marketing.

### 9.1. How to evaluate data reuse requests

When a team wants to reuse existing data, examine:

1. **Original purpose:** what exact statement was approved, and in what context was the data collected?
2. **Proposed purpose:** what is the new outcome; is it genuinely related or a distinct activity?
3. **Data and sensitivity:** which fields are needed; are there joined datasets or re-identification risks?
4. **Impact on data subjects:** does the new usage context align with disclosures provided and reasonable expectations?
5. **Processing conditions:** which rules, policies, legal bases, notices, or choices require re-assessment?
6. **Lifecycle changes:** new recipients, new copies, new retention, new permissions, new deletion needs?
7. **Lower-data options:** can aggregated data be used or fresh data be collected through an appropriate flow?

While steps remain unconfirmed, record **pending review** and do not open additional processing paths. Do not use "to enhance experience" to legitimize every reuse case.

### 9.2. Levels of change to review

| Change | What may occur? | Governance action |
|---|---|---|
| Rename service while keeping outcome and field set identical | Primarily an implementation change | Update inventory, data map, and technical metadata |
| Add email field to receipt workflow that did not previously store email | Expands required data | Review purpose statement, minimization, conditions, and lifecycle |
| Send same delivery data to a new partner | Changes recipient and accountability | Assess sharing, conditions, contract/policy, and data map |
| Use receipt emails for advertising | Different processing purpose | Assess as a new purpose, processing conditions, and corresponding notices |
| Copy production to test environment | Creates copy for a different purpose | Prefer synthetic/transformed data; approve exceptions and durations |
| Extend data retention period | Increases lifecycle scope and risk | Define need, obligations, retention policy, and impact on all copies |

Classifying a change as "new" versus "still within the old purpose" requires accountable approval with clear rationale—not an ad hoc decision by developers alone.

## 10. Enforcement and verification in software systems

An approved purpose statement must lead to concrete design changes. A **purpose-to-control matrix** can verify alignment.

| Purpose | Minimum data | Operations / recipients | Controls and evidence |
|---|---|---|---|
| Delivery | Order ID, name, address, required contact number | Shipping Service, valid partner | Field-restricted DTOs; authentication; order-scoped permissions; export controls |
| Send receipt | Recipient email and transaction details to display | Receipt Service, email provider | PDF contains only needed content; bounded download links; separate retention |
| API error investigation | Request ID, error code, timestamp, technical metadata | Authorized SREs | Redaction at source; log retention; checks for unintended logged payloads |
| Delivery performance analytics | Status, durations, region at suitable granularity | Analytics | Aggregation; limit identifiers; access controls and duration |
| Incident recovery | Dataset needed to recover | Approved ops team | Encrypted backups; restore permissions; RPO/RTO; post-restore deletion handling |

### 10.1. Purpose-scoped authorization must be concretely designed

Passing a `purpose_id` variable in a request can help logging, decision tracing, and path separation, yet **it is insufficient to prove the caller is authorized**. A malicious consumer cannot simply assert `P-ORDER-DELIVERY` and view every record. The system must verify service/user identity, roles, target objects, relationship to the transaction, and applicable policies.

Likewise, adding a `purpose` field to a catalog **does not automatically enforce** minimization, masking, or deletion. Controls must be implemented and verified through appropriate tests, configuration checks, and practical reviews.

### 10.2. Implementation quality checks

Checks should reflect purpose constraints:

- **API/DTO:** call the delivery endpoint; ensure the response omits date of birth or marketing preferences unless needed.
- **Authorization:** verify someone unassigned to an order cannot retrieve contact details via a self-declared `purpose_id`.
- **Logs:** trigger controlled errors; verify logs hold only permitted metadata, without phone numbers, addresses, or tokens.
- **Exports:** verify order filters, role checks, field restrictions, and file expiration.
- **Test data:** confirm test environments lack unapproved production copies.
- **Retention:** verify expiration jobs and copy handling across retry queues, backups, and partners per real scope.
- **Change review:** adding new fields/consumers must trigger review of purpose mappings and related inventory.

## 11. Common errors in writing and governing purposes

| Mistake | Consequence | Remedy |
|---|---|---|
| Writing "to improve service" for all data | Impossible to evaluate which fields are necessary | Separate specific business outcomes and minimal datasets |
| Calling "sync to CRM" a purpose | Confuses technical operation with processing rationale | State business output, whom it serves, and data scope |
| Combining delivery, marketing, analytics in one sentence | Loses boundaries for reuse and access rights | Create separate `purpose_id`s, permissions, and processing conditions |
| Assuming having a purpose equals lawfulness | Skips legal/policy checks, notices, and data subject rights | Separate purpose from processing basis/conditions; approve per accountability |
| Writing purpose after collecting all data | Hard to remove surplus data and lingering copies | Define purpose at design time; review before adding fields |
| Assessing only the primary database | Logs, queues, caches, exports, backups, tests, and partners still process data | Link purpose to data map, inventory, and downstream copies |
| Treating masking or encryption as proof of purpose | Technical safeguards do not justify unnecessary collection | Assess data need first, then apply controls |
| Setting one universal duration for all purposes | Fails to reflect needs, obligations, and copy types | Tie purpose to approved retention rules; check exceptions |
| Expanding purposes ad hoc for new product requests | Causes purpose creep and inconsistency with notices | Change review workflow, approvals, metadata updates |
| Over-specifying technology in the sentence | Minor architecture shifts force rewriting business purposes | Write purposes at outcome level; store technology in metadata/lineage |

## 12. Practical exercise: writing a purpose statement for a new feature

**Scenario:** An e-commerce app is preparing to launch an "Order Status Notification" feature. The dev team wants to collect name, phone, email, date of birth, address, shopping preferences, and GPS location. They plan to log full requests, send a daily customer list to the notification provider, save reconciliation CSVs, and copy production to staging.

### 12.1. Tasks

1. Write **one purpose statement** for the order status notification feature, clear enough to distinguish from marketing purposes.
2. Propose the minimum field set for email or SMS notifications, stating when each field is needed.
3. Point out at least **four data items or copies** in the proposal lacking clear necessity.
4. Define source, recipient, purpose, and end-of-lifecycle handling for requests, notification service, logs, CSVs, partner, and test environment.
5. List questions needing confirmation by owners/legal/policy before launch, including processing conditions, notices, recipients, retention, and user choices where applicable.
6. Explain why a customer providing an email to place an order does not create permission to use that email for all promotional campaigns.

### 12.2. Suggested solution

**Reference purpose statement:**

> "Use order ID, order status, and the contact channel provided by the buyer to send notifications about key processing milestones of that specific order."

**Illustrative field mapping:**

| Field | Initial decision | Reason |
|---|---|---|
| Order ID and status | Needed for notification content | Used only for the corresponding order |
| Email or phone number | Needed depending on selected or permitted notification channel | Avoid sending both when only one channel is used |
| Name | May be unneeded, or minimal display name only | Review message content before collecting |
| Shipping address | Unneeded for general status alerts | Consider only if a specific message truly must confirm address |
| Date of birth | No clear rationale | Exclude from this feature's contract |
| Shopping preferences | Outside order notification purpose | Do not auto-route to marketing |
| Precise GPS location | No clear rationale | Exclude unless an approved process requires location |

**Illustrative flow controls:** The Notification Service fetches only the order ID, status, and contact channel; sends minimal messages to the approved provider. Logs record only message ID, status, timestamp, and non-sensitive error codes. Replace full-customer CSVs with aggregated success/failure delivery reports. Use synthetic data in staging. Retention durations per asset must be confirmed by owners and policy-accountable parties prior to launch.

**Assessment note:** If fraud detection, customer support, or marketing is needed, those may be distinct purposes requiring separate descriptions, evaluations, and data mappings; do not merge them into order status notifications.

### 12.3. Self-grading criteria

A strong answer must define the **specific processing outcome**, **subject and context**, **necessary dataset**, **authorized recipients**, **out-of-scope actions**, plus **retention/deletion duties and legal/policy conditions to evaluate**. Statements should not promise unverified durations or usage permissions, nor rely on real customer details as examples.

## 13. Pre-approval checklist for a purpose statement

- [ ] Purpose has a clear, intelligible business outcome narrow enough to assess scope.
- [ ] Purpose is distinguished from technical operations, processing bases, and privacy notices.
- [ ] Target subjects or usage situations and an accountable owner are stated.
- [ ] Genuinely needed data categories and fields are identified; surplus data is removed or flagged for review.
- [ ] Assets, `flow_id`s, and related copies are linked in the inventory/data map.
- [ ] Purpose-aligned receiving systems, roles, and partners are identified.
- [ ] Classification, access control, masking, log redaction, and export controls are evaluated.
- [ ] Retention rules, expiration/deletion mechanisms, and copy/backup/test handling exist.
- [ ] Legal conditions, notices, and data subject rights have been checked by accountable parties under applicable rules.
- [ ] `purpose_id`, owner, version, approval evidence, and change review triggers exist.

**Takeaway:** A purpose statement is not merely nice prose in documentation. It establishes boundaries to **know which data to collect, use, and share for which outcome**, thereby verifying decisions on classification, minimization, masking, retention, deletion, and copy control throughout the lifecycle.
