# Contract context

In the **Legal Basis and Accountability** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **contract context** is the contractual setting that clarifies why a data processing activity occurs, which parties participate, what each party may do, and how data must be protected. A sales contract may explain why a shipping address is needed; a service provider contract may allocate responsibilities over entrusted data; an internal service agreement may define implementation owners and response times for deletion requests.

**Having a contract does not mean having the right to collect, use, or share all data.** You must determine the specific processing activity, purpose, necessity, applicable laws, usage restrictions, recipients, and controls enforced in practice. A contract is one component of the accountability record; it does not replace data classification, inventory, minimization, masking, retention, and controls over logs, copies, backups, and test data.

This lesson covers both contractual context with the data subject and contracts between an organization and a data processor. Legal illustrations are distinguished by applicable jurisdiction: a mechanism under the GDPR is not automatically the corresponding mechanism under Vietnamese law.

## 1. Learning objectives

After this lesson, learners can:

1. Explain how contract context relates to purpose, valid processing grounds, and the accountability principle.
2. Distinguish **processing necessary to perform a contract with an individual** from **contracts defining responsibilities between a data controller/assignor and a data processor/recipient**.
3. Question the necessity of each data field, sharing flow, and retention period.
4. Identify the roles of Data owner, Data custodian, legal/privacy teams, and providers based on actual operations.
5. Map contractual clauses to data inventory, data map, classification, access permissions, masking, retention, deletion, and auditing.
6. Design verification workflows for transferring data to providers, using subprocessors, and ending contractual relationships.
7. Record evidence to explain **which decision was approved, who implemented it, and whether the system executed it properly**.

## 2. What information layers make up contract context?

A useful contract context record should describe at least four layers:

| Layer | Questions | Retail system example |
|---|---|---|
| **Relationship and commitments** | Which parties are in the contract? Which service is provided? | Platform receives orders and delivers goods to customers |
| **Processing activity** | Which data is used to perform a specific task? | Recipient name, shipping address, necessary contact info |
| **Legal conditions and responsibilities** | Which rules apply? Who determines purposes, and who processes on instructions? | Purpose-determining entity; shipping provider processes assigned data subset |
| **Controls and lifecycle** | Who may access, share, retain, delete, and verify? | Shipping API restricts fields; partner copies follow handling schedule |

In a data inventory, contract context can be a **linking attribute** pointing to a contract or processing activity. Avoid pasting full contract text, customer data, or trade secrets into the catalog unnecessarily. Use reference IDs to an access-controlled document repository and record the conditions needed for system enforcement.

**Key takeaway:** do not equate an entity like "order" with a single purpose. One transaction can generate multiple activities: order confirmation, delivery, payment, support, statutory recordkeeping, and marketing. Each activity may have different data needs, recipients, legal conditions, and retention.

## 3. Three senses of "contract" to distinguish

### 3.1. Contract with the data subject

This is the context in which an individual requests or enters into a service and certain processing operations may be genuinely needed to deliver that service. For example, a delivery location is needed to deliver a product to the buyer's chosen address.

The question does not stop at **"does the contract mention data?"**. You must ask: is this processing operation objectively necessary to perform the agreed part of the service? Is there a lower-data option that still fulfills the service?

Under the **European Union's GDPR**, Article 6(1)(b) sets out a lawful basis relating to necessity for the performance of a contract with the data subject or pre-contractual steps taken at their request. EDPB Guidelines 2/2019 emphasize that necessity must be assessed objectively; merely writing a processing activity into contractual terms is insufficient to create this basis.

Article 6(1)(b) is an **example under the GDPR**, not a rule that can be copied verbatim into every country. When processing data in Vietnam, you must examine the exact Vietnamese regulations applicable to the concrete activity, including rules on consent and processing under other legally permitted mechanisms.

### 3.2. Service contract between an organization and a provider

An organization may engage a delivery carrier, cloud provider, CRM, customer support platform, or analytics tool. A service contract and data processing addendum (often called a **Data Processing Agreement, DPA**, in contexts using that term) help define:

- Scope and purpose of the entrusted processing.
- Data types, subject categories, duration, and receiving systems.
- Responsibilities for security, authorization, personnel, subprocessors, and incident notification.
- Assistance with data subject requests.
- Handling, returning, or deleting data upon end of purpose/contract.
- Mechanisms for providing evidence and compliance audits.

**A contract with a provider does not create a valid ground for the source organization to collect arbitrary data from individuals.** Those are two separate decisions: why the organization is permitted to process data, and how the organization delegates part of the processing work to another party.

### 3.3. Operational and internal service agreements

An agreement between application teams, Data Platform, and Security may state **SLAs/SLOs, points of contact, incident procedures, backup schedules, and deletion request turnaround times**. Such agreements help accountability but do not replace legal conditions for processing personal data.

For example, an SLA stating "the data warehouse team executes deletion commands within an approved operational window" assigns technical responsibility, while the Data owner and competent functions must determine **which data has grounds to be deleted or retained**.

### 3.4. Comparison table

| Context type | Core question | Common mistake |
|---|---|---|
| Contract with data subject | Is the specific processing activity truly necessary to perform this part of the service? | Treating all data mentioned in terms as "necessary" |
| Contract/DPA with processor | What may the recipient process, under whose instructions, and with what obligations? | Treating a DPA as a license for unlimited collection or sharing |
| Contract with independent partner | Which purposes does each party decide independently, and how are duties split? | Assuming every recipient is a processor |
| Internal SLA/OLA | Who enforces controls, within what timeframe, and providing what evidence? | Confusing technical delegation with authority to decide purposes |

## 4. Legal context: identify the applicable regime before concluding

A system may serve customers across multiple markets. Choosing a processing basis, information to provide to individuals, vendor clauses, and data transfer requirements must be determined by **genuinely applicable regulations**, not merely server location.

In Vietnam, the **Personal Data Protection Law No. 91/2025/QH15** takes effect from **January 1, 2026**; **Decree No. 356/2025/ND-CP** detailing several articles and implementation measures also takes effect from **January 1, 2026**. When preparing records, check the current content and scope of these enactments alongside sector regulations, rather than inferring from the heading "contract" or mechanically applying the GDPR list of bases.

For activities within GDPR scope, distinguish provisions such as:

- **Article 5:** principles of purpose limitation, minimization, storage limitation, and accountability.
- **Article 6:** lawful bases; not every activity arising in a contractual relationship satisfies Article 6(1)(b).
- **Article 28:** requirements for controller–processor relationships, processing contracts/instructions, and related obligations.
- **Article 30:** records of processing activities, including purposes, data categories, recipients, and other specified items.

**Do not use "contract" as a cross-border default basis.** Record the jurisdiction, activity, specific rules evaluated, and approver. If the ground has not been confirmed, the record status must be **pending review**, not self-labeled "permitted because a contract exists".

Official reference sources and guidance are listed at the end of this lesson. They aid study, while concluding applicability for a specific case belongs to the organization's legal and governance review process.

## 5. Separating processing activities from the "for contract performance" label

In a commerce system, list each processing activity by purpose. For example:

| Activity | Purpose | Data groups potentially needed | Preliminary assessment |
|---|---|---|---|
| Order confirmation | Record the transaction requested by the buyer | Order ID, items, relevant contact info | Must verify minimum scope required by the service |
| Physical delivery | Ship products to chosen destination | Recipient name, address, necessary contact channel | Directly tied to the delivery task |
| Payment | Process transaction and reconciliation | Transaction ID, amount, payment token if used | Avoid storing unnecessary card data |
| After-sales care | Handle inquiries, warranty, or valid disputes | Related order, request history, needed records | Define triggers and time scope |
| Personalized advertising | Increase engagement or revenue | Purchase behavior, preference profile | Not automatically treated as necessary to deliver an order |
| Training analytical models | Optimize systems or develop products | Aggregated or synthetic figures may suffice | New purpose; requires independent evaluation |
| Error and security monitoring | Detect anomalies, handle incidents | Event ID, error code, minimal reference ID | Do not log every request body by default |

For instance, completing delivery does not require sending full purchase history and marketing preferences to the carrier. A broad clause "to improve services" does not explain why those fields must be transmitted to a specific recipient.

### 5.1. The necessity test

For each collection, read, transmission, storage, or sharing operation, answer in order:

1. **Specific service and obligation:** what outcome did the customer request?
2. **Processing purpose:** what operation must occur to achieve that outcome?
3. **Necessary fields:** if this field is removed, can the activity still be performed?
4. **Lower-data alternatives:** can reference IDs, aggregated data, masked intermediary communication, point-in-time verification, or shorter retention be used?
5. **Recipients and scope:** which party genuinely needs to receive it, and do they need every record?
6. **Duration and lifecycle:** up to which milestone is the data needed, and are there retention obligations?
7. **Grounded conclusion:** which legal condition applies, who approved it, and where is the evidence?

This is a business and technical design test; **it does not create a legal conclusion on its own**. When using the concept of "contractual necessity" under the GDPR, the legal standard of that regulation must also be applied.

### 5.2. Counter-example scenario

A product team wants buyers to enter their date of birth to have an ordinary item delivered. They propose adding to the terms: "Customer agrees to provide date of birth for contract performance".

Inserting that sentence **does not prove date of birth is necessary for delivery**. Ask whether the service or a specific regulation actually requires age information, whether a lower-data verification method exists, and which processing condition applies. If no valid need exists, remove the field from forms, APIs, databases, logs, and shared exports.

## 6. Contract context and classification

Contracts often clarify service types and recipients, thereby informing an assessment of **consequences if data is exposed, altered, or lost**. However, **classification** must still be evaluated from actual content and context, not labeled solely by contract title.

Three dimensions to consider:

- **C — Confidentiality:** exposure of names, addresses, phone numbers, or transaction records can impact privacy and business secrets.
- **I — Integrity:** altering amounts, delivery addresses, or transaction statuses can distort decisions and fulfillment obligations.
- **A — Availability:** losing access to needed data can disrupt payments, delivery, or support.

| Asset in contract context | C | I | A | Suggested controls |
|---|---|---|---|---|
| Published Terms of Service | May be low | May be high if altered | Depends on operational need | Public read access, tightly restricted write access |
| Delivery address of one order | May be significant | May be significant | Depends on delivery window | Restricted view/write and usage time limit |
| Hundreds of thousands of order records | May be severe due to scale | May be severe | Depends on service requirements | Limit bulk export permissions, partitioning, monitoring |
| Reconciliation records | Depends on content | May be high | Depends on retention/lookup duties | Integrity protection, versioning, grounded retention |
| Partner integration keys | May be very high | May be very high | Depends on design | Secret store, rotation/revocation, never log |

These levels are **illustrative** and require concrete evaluation. Even data permitted to be public requires integrity and retention controls. Conversely, an encrypted dataset may still need a high label because the impact of unauthorized decryption remains unchanged.

**Do not dump entire contracts into logging systems as classification evidence.** Link to the contract record, service type, policy ID, owner, and fields within processing scope.

## 7. Distinguishing legal responsibilities from operational roles

Role names commonly used in data governance:

- **Data owner:** accountable on the business side for purpose, usage decision quality, scope, and retention needs.
- **Data steward:** maintains definitions, metadata, data inventory, and lineage.
- **Data custodian:** implements and operates controls on infrastructure, databases, APIs, logs, backups, and deletion jobs.
- **Security/Privacy/Legal:** verifies obligations, protection standards, impact assessments, and contractual terms within assigned remit.
- **Recipient/provider:** executes its part of the activity according to roles and duties established in practice and agreement.

These internal roles **do not automatically equate** to legal statuses such as controller, processor, data controller, data processor, or controller-and-processor under applicable law. Legal roles must be determined by **who decides purposes/means and who processes on instructions**, alongside relevant statutory definitions. You cannot change the actual nature of an activity merely by renaming a party in a contract.

For example, an analytics provider receiving data to run requested reports may process on instructions; however, if the provider uses the data on its own to advertise to other clients or train its own product, the true role and validity of the new purpose must be re-evaluated. A clause saying "provider is only a processor" does not neutralize that actual conduct.

### 7.1. Illustrative RACI assignment

| Decision / activity | Data owner | Legal/Privacy | Security | Data custodian | Provider |
|---|---|---|---|---|---|
| Define business purpose | A/R | C | C | C | C |
| Verify legal basis and conditions | C | A/R | C | I | C |
| Define field categories to share | A/R | C | C | R technical design | C |
| Assess labels and protection | A | C | R | R configuration | C |
| Negotiate data processing terms | C | A/R | C | C | R commitments |
| Implement permissions, masking, logs | I | C | C | A/R source system | R target infra |
| Set retention by purpose/obligation | A/R | C/co-approve per workflow | C | C | C |
| Delete, return, or restrict data | A on request | C | C | R source | R target per obligation |
| Inspect evidence and exceptions | A in scope | C | R controls | R evidence | R provide evidence |

A is the party ultimately accountable for the **specific activity** under organizational process, R is responsible for executing, C is consulted, and I is informed. This table is a learning example; avoid multiple ambiguous As for one decision and split tasks if needed.

## 8. Which controls must data processing clauses become?

When an organization entrusts data to a provider, the contract context assessment must connect each commitment to technical evidence and responsibilities.

| Agreement item | Verification question | Technical / operational action |
|---|---|---|
| **Service scope** | What are the specific purposes, customer groups, and data? | Permit only APIs/jobs serving the approved purpose |
| **Processing instructions** | Who may issue instructions, and is out-of-instruction processing allowed? | Authorization policy and changes only after approval |
| **Minimization** | Does the recipient need all fields/records? | Field allowlist, record filtering, export limits |
| **Confidentiality & security** | How are personnel, access, encryption, and logs managed? | RBAC, MFA where appropriate, key protection, monitoring |
| **Location / data transfers** | Where does data reside and what onward flows exist? | Region inventory, subprocessors, transfer controls |
| **Subprocessors** | Who may add downstream processors and via what process? | Recipient catalog, review triggers, lineage controls |
| **Incident notification** | Who notifies, via which channel, and within what deadline per applicable obligations? | Runbook, contacts, audit, and handling procedure |
| **Support for individual rights** | Who assists with lookup, rectification, restriction, or deletion? | Request-handling APIs/jobs, tracking, and confirmation |
| **Retention** | Retention triggers and bases for each data group? | TTL, archive, backup/log policies, holds |
| **Contract termination** | How is data returned/deleted, and which retention exceptions exist? | Offboarding, revocation, secure export, deletion, and attestation |
| **Auditing** | What information must be provided as proof? | Evidence, test results, permission and job audits |
| **Service changes** | What if fields, regions, recipients, or purposes are added? | Review and update data map, DPA, classification |

For instance, a contract stating "data is used only for delivery" must be enforced via payload allowlists and per-shipment authorization; if the API still lets the partner download full customer histories, the clause has not been turned into a real control.

Under the GDPR, Article 28 outlines provisions on data processing contracts, instructions, security, subprocessors, rights assistance, deletion/return, and audit information. Do not assume all of those clauses apply with identical wording in every country; cross-check actual laws and relationship types.

## 9. How must data inventory and data map link to contracts?

One contract may cover **multiple data assets**, and one asset may serve **multiple contracts/purposes**. Do not store a single `contract_id` on an entire database if tables/fields are subject to different conditions.

An illustrative relationship model:

~~~mermaid
flowchart LR
    C["Contract / processing addendum\nID, version, effective date"] --> P["Processing activity\npurpose + conditions"]
    P --> A["Data asset\nfields, subject type, labels"]
    A --> S["Sharing point\nsource → recipient"]
    S --> D["Copies at destination\nAPI, DB, logs, backup"]
    P --> R["Retention policy\ntrigger + ground"]
    R --> D
    P --> O["Owner and competent authorities"]
    S --> T["Controls & evidence\nIAM, masking, audit, deletion"]
    O --> T
~~~

Fields to link:

| Object | Contract-context attributes |
|---|---|
| Contract record | ID, relationship type, signatories, version, effective/end dates, access-controlled document store |
| Processing activity | Purpose, activity, verified legal conditions, data, and data subjects |
| Data asset | Owner, custodian, C/I/A classification, source, storage locations |
| Sharing point | Recipient, endpoint, fields, frequency, region, and permission scope |
| Retention rule | Trigger, grounded period, action, exceptions, and executing party |
| Evidence | Approval decision, configurations, tests, audits, deletion confirmation |
| Review | Approver, date, change triggers, status |

You may use reference IDs to contracts, but **do not put confidential contract terms or customer data directly into a YAML catalog**. Access permissions for legal files and technical metadata may differ; segregate documents on a least-privilege basis.

## 10. Process for assessing a contract-linked processing activity

A practical workflow:

~~~mermaid
flowchart TD
    A["Proposed data processing or sharing activity"] --> B["Identify contractual relationship and specific purpose"]
    B --> C["Verify applicable rules and processing conditions"]
    C --> D{"Sufficient grounds, authority, and evidence?"}
    D -->|Not yet| E["Supplement assessment or adjust scope"]
    E --> B
    D -->|Yes| F["Inventory fields, recipients, copies, and C/I/A labels"]
    F --> G["Minimize, design permissions, and sharing channels"]
    G --> H["Define retention, deletion, hold, backup, test"]
    H --> I["Approve contract / policy / deployment"]
    I --> J["Technical testing, record evidence"]
    J --> K["Monitor validity and review changes"]
~~~

**Step 1 — Describe the service.** Record the exact requester, service outcome, and required data operations. Avoid vague descriptions like "enhance experience".

**Step 2 — Evaluate grounds.** Determine applicable jurisdiction, data types, subject groups, actual roles, and processing conditions. If multiple purposes exist, record each purpose and appropriate mechanism separately.

**Step 3 — Verify necessity.** Compare minimal processing against broad collection/transfer proposals. Document why each field and recipient is kept.

**Step 4 — Classify and design.** Examine C/I/A impact, volume, linkability, storage locations, encryption mechanisms, read/write/export permissions, masking, and auditing.

**Step 5 — Define lifecycle.** State when the purpose ends, what must be retained due to other obligations, backup/destination handling, hold exceptions, and restore testing.

**Step 6 — Approve and execute.** Update inventory, data map, contract records, policies, and runbooks; apply configs, run checks; record versioned evidence.

**Step 7 — Review.** When contracts change, providers are added, schemas evolve, or new sharing channels open, re-assess the activity and update policies.

## 11. End-to-end example: order contract and shipping partner

A buyer places an order on an online platform. The platform uses a delivery partner to perform shipping. Meanwhile, the product team wants to send data to an advertising system.

### 11.1. Flow A — Delivering the right product

Information that may be needed:

- Order ID and valid status.
- Recipient name or code suited to the delivery process.
- Destination address and necessary delivery instructions.
- Contact method during the delivery phase, if no lower-data option exists.

The Data owner confirms the purpose, while the custodian designs the API and restricts order scope per partner. Sending multi-year purchase history or login tokens is unnecessary.

### 11.2. Flow B — Handing data to the shipping carrier

This is a **sharing and processing delegation decision with a recipient**. You must clarify the carrier's actual legal role, agreement, and appropriate sharing ground; do not assume every delivery partner holds the same legal status in all scenarios.

The data map records:

- Sharing point and API endpoint.
- Destination service identity and scope of assigned shipments.
- Permitted fields, transmission channel, and auditing.
- Subprocessors/onward recipients (if any).
- Retention period and duties for primary records, logs, backups, and deletion requests at the destination.
- Incident contacts and offboarding procedure.

### 11.3. Flow C — Advertising based on purchase history

The marketing team wants to send full purchase history to a partner to personalize ads. Even though the buyer has a transaction contract with the platform, **the advertising purpose must be assessed independently**. It cannot be inferred as necessary to deliver an order.

Determine the appropriate legal mechanism, information for individuals, applicable rights/limits, minimal fields, and whether aggregated data can replace personal records. Deploy only once conditions and approvals are satisfied. Signing a DPA with the ad vendor does not resolve this question by itself.

### 11.4. Comparing the three flows

| Decision | Delivery | Shipping partner | Advertising |
|---|---|---|---|
| Purpose | Order fulfillment | Perform assigned service portion | Separate marketing or analysis |
| Data subject | Buyer/recipient | Data from source system | Potentially the same buyer |
| Needed fields | Address, necessary contact | Minimum per assigned shipment | Must be evaluated independently |
| Contractual relationship | With customer | With service provider | With advertising provider |
| Legal question | Which conditions apply to this processing operation? | May data be transferred to the recipient and under what role? | Which processing mechanism covers the new purpose? |
| Retention | Per order handling and remaining obligations | Per approved conditions at destination | Does not inherit order retention by default |
| Checkpoints | Forms, APIs, databases | Outbound APIs, logs, destination | SDKs, batch jobs, audience uploads, reports |

## 12. Contract context and retention

Contracts typically have an **effective date, termination date, and post-termination survival obligations**. However, these milestones do not necessarily coincide with when all data must be deleted.

Retention must tie to:

1. **Business purpose:** for which activity must the data be kept?
2. **Trigger:** counted from record creation, order completion, ticket closure, service termination, or another milestone?
3. **Retention obligations:** which record types and grounds require continued storage?
4. **Field scope:** is the full payload still needed, or only minimal records?
5. **Processing state:** active, restricted archive, hold, verified deletion/anonymization.
6. **Copies and recipients:** primary store, cache, search, reports, logs, exports, backups, and third parties.

For example, a customer contract ending on November 30 does not automatically imply **all data must be deleted immediately on November 30**; verified recordkeeping obligations may remain. Yet keeping mandatory records does not permit using addresses and purchase histories for advertising indefinitely.

**Do not use a "Confidential" label as a retention formula.** Classification dictates how data is protected, whereas retention dictates why, for how long, and how storage ends.

### 12.1. Easily forgotten copies

- **Logs and traces:** middleware or SaaS tools may log request bodies; minimize at source and maintain separate retention schedules.
- **Caches and search indexes:** access permissions and deletion policies on primary systems do not automatically purge secondary copies.
- **Export files:** CSV/PDF files may persist in shared folders after an API stops running.
- **Backups/snapshots:** an old backup can resurrect deleted data upon restore.
- **Dev/test:** data copied from production may carry the same sensitivity label as the source and requires deletion limits.
- **Subprocessors:** providers may forward data to parties executing part of the service; document applicable terms and obligations accurately.

Immutable backups may require dedicated processes for expiration schedules and re-applying deletion commands after recovery; do not assume backups are exempt from all deletion requirements. Exception handling decisions must be reviewed against law and contract.

## 13. When a contract ends: data offboarding workflow

Terminating a contractual relationship usually triggers **multiple technical changes**, not just turning off an API.

~~~mermaid
sequenceDiagram
    participant O as Data owner / Legal
    participant C as Source custodian
    participant V as Provider / destination custodian
    participant G as Data catalog / evidence
    O->>C: Notify termination and processing scope
    C->>G: Look up contract, sharing points, copies
    C->>C: Stop new data feeds, revoke appropriate credentials
    O->>V: Instruct handling/return/deletion per grounds
    V->>V: Process primary store, logs, copies per policy
    V-->>O: Outcomes and grounded exceptions
    C->>G: Record confirmations, open items, backup expiry
    O->>G: Approve relationship closure or exception handling
~~~

Detailed steps:

**1. Define scope.** Check contract version, purposes, assets, recipients, copies, and onward recipients. Do not examine only the primary system.

**2. Stop new sharing.** Revoke tokens, API permissions, service accounts, sync jobs, or file exchanges; maintain only necessary administrative channels to resolve previously transferred data.

**3. Decide return, deletion, or restricted retention.** Distinguish contractual requirements from applicable legal obligations. If grounds to retain remain, record scope, period, and restricted access.

**4. Handle copies.** Cover logs, caches, exports, backups, test environments, and downstream systems within feasible and required scope per applicable obligations. Determine backup expiration schedules and post-restore duties.

**5. Collect evidence.** Record request ID, data categories, timestamps, systems, outcomes, exceptions, and confirming party without copying back deleted personal content.

**6. Verify closure.** Reconcile against the data map; if unconfirmed systems remain, keep status as "in progress/exception" rather than falsely marking complete.

**7. Review responsibilities.** Who handles individual requests or incident notices discovered after contract end? Designate contacts and support windows if obligations persist.

### 13.1. Preservation exceptions (holds)

A grounded preservation requirement may temporarily suspend deletion **within the exact relevant scope**. A hold must have an approver, legal ground, affected assets/fields, review date, release condition, and access restrictions. Do not retain all customers' data merely because a dispute affects a single transaction.

When a hold ends, cross-check remaining valid grounds; if expired with no valid purpose left, resume deletion rather than inventing a new retention period.

## 14. Recording contract context in systems

The YAML template below is **illustrative metadata for a data catalog/policy registry**, not a lesson schema or a legal agreement template for signing.

~~~yaml
contract_context_id: CC-DELIVERY-2026-01
contract_reference: controlled_contract_record
relationship_type: customer_order_and_vendor_delivery
jurisdictions_to_assess:
  - country_or_region_relevant_to_data_subject
  - country_or_region_relevant_to_processing
legal_review:
  status: approved_for_documented_scope
  decision_reference: legal_review_record
  reviewed_at: "2026-11-30"
activities:
  - activity_id: fulfill_shipment
    purpose: complete_customer_delivery
    data_owner: order_business
    source_asset: orders.delivery_contact
    fields:
      - shipment_ref
      - recipient_name
      - recipient_phone
      - shipping_address
    data_subject_categories:
      - customer_or_recipient
    classification:
      confidentiality: T2
      integrity: T2
      availability: T1
      scheme: internal_illustration
    sharing_points:
      - SP-DELIVERY-02
    permitted_recipients:
      - approved_delivery_service
    permitted_use: delivery_only
    minimization:
      rows: assigned_shipments_only
      fields: allowlist
      logs: no_contact_payload
      test_data: synthetic_preferred
    retention:
      policy_id: approved_delivery_retention
      trigger: approved_delivery_support_window_end
      expiration_action: delete_or_minimize
      exceptions: approved_hold_only
    downstream_handling:
      delete_request_tracking: required
      backup_rotation_review: required
      restore_revalidation: required
governance:
  approval_owner: order_data_owner
  custodian: order_platform
  privacy_contact_role: legal_privacy
  review_on:
    - purpose_change
    - new_data_field
    - new_recipient
    - new_subprocessor
    - retention_change
    - contract_termination
  evidence_reference: protected_evidence_index
~~~

In this example, the T2 label and field names are hypothetical. Status **approved_for_documented_scope** should be used only if the organization genuinely holds an approval decision; such a declaration file does not create legal approval.

The **jurisdictions_to_assess** field lists regions to check—it does not imply only those two regions matter or that server location alone dictates applicable law. Determining the scope of each law requires factual evaluation.

### 14.1. Sharing policy at the technical layer

Pseudocode expressing the link between contract context and data map:

~~~text
function shareDeliveryData(client, shipmentRef):
    context = loadContractContextFor("fulfill_shipment")
    policy = loadApprovedSharingPolicy("SP-DELIVERY-02")

    assert context.legalReviewIsValidForCurrentScope()
    assert context.purpose == policy.purpose
    assert policy.isActive()
    assert authorized(client, shipmentRef, policy)

    fields = intersect(context.allowedFields, policy.fieldAllowlist)
    payload = loadOnlyApprovedFields(shipmentRef, client.scope, fields)
    assert payload.hasNoUnexpectedFields()

    result = sendViaApprovedChannel(client, payload)
    recordMinimalAudit(
        contextId = context.id,
        sharingPointId = policy.id,
        clientRef = client.reference,
        shipmentRef = shipmentRef,
        policyVersion = policy.version,
        resultCode = result.code
    )
    return result
~~~

This is pedagogical pseudocode. Real applications must also handle errors, race conditions, retries, idempotency, identity authentication, per-tenant authorization, policy version reconciliation, emergency kill switches, and anomalous behavior. A function named **legalReviewIsValidForCurrentScope** is useful only if governance has defined how to verify actual review status and approval.

## 15. Contract change scenarios and policy impact

Contract context is not "write once and forget" information. The following changes must be routed to data and system owners:

| Change | What must be checked |
|---|---|
| Adding a new service to a contract | Are there new purposes and new data fields? |
| Partner requests broader export rights | Does it exceed minimum scope and current permissions? |
| Adding a subprocessor | Permissibility conditions, roles, data, regions, deletion duties |
| Changing storage location or infrastructure | Data map, encryption, permissions, data transfer rules |
| Changing retention period | Ground for retention, impact on copies/backups and deletion jobs |
| Changing data characteristics | Classification, linkability, related notices |
| Opening advertising/AI purposes | Evaluate independent processing conditions, necessity, and lower-data options |
| Contract termination | Stop new sharing, handle transferred data, verify results |
| Incident or missing control | Notification duties, investigation, remediation, and evidence |
| Legal/regulatory change | Review policies, contracts, conditions, and applicable periods |

### 15.1. Resolving conflicts between contracts and policies

Suppose a contract states data "may be retained indefinitely to optimize service", whereas the actual processing purpose only needs temporary delivery data and applicable legal requirements impose limits.

Do not implement infinite retention simply because that sentence exists. The Data owner and Legal/Privacy must evaluate and amend conditions before the custodian updates the system. Where grounds remain unclear, record the gap and apply interim controls per the approval process.

Conversely, if a valid obligation requires keeping a subset of records, do not delete everything immediately upon contract end just to hit a deletion KPI. Retain only the fields and purposes still in force, restrict access, and delete when the ground ends.

## 16. Accountability evidence

A signed contract is **evidence of agreement**, not sufficient proof that the system executes properly.

An evidence package should connect:

1. **Purpose:** service/processing activity and required outcome.
2. **Processing conditions:** assessed grounds, legal scope, and approval decision.
3. **Data:** fields, subject categories, labels, data assets, and data map.
4. **Recipients:** partner identity, subprocessors if any, sharing points, and processing regions.
5. **Controls:** actual permissions, masking/redaction, encryption, logs, monitoring, and export limits.
6. **Retention:** triggers, schedules, holds, copies, deletion handling, and confirmation from recipients.
7. **Changes:** review history when schemas, contracts, purposes, or laws change.
8. **Verification:** unauthorized-access tests, excess-payload tests, restore tests, and offboarding completion.

| Check item | Appropriate evidence | What remains unproven with docs alone |
|---|---|---|
| Share only minimal fields | Output API schema, response tests, allowlist configs | Contract clauses do not prove actual payloads |
| Only authorized partners access | Credential lists, scopes, 403/deny tests, audits | Approved-partner lists do not prove others are blocked |
| Destination retention exists | Versioned policies, job results, recipient attestations | Writing "delete after contract" does not prove deletion |
| Backups are handled | Rotation, restore permissions, recovery tests, deletion re-application | Encryption does not prove expired data won't resurrect |
| Incidents are handled | Runbooks, contacts, drills, illustrative tickets | Having a contact email does not guarantee the workflow runs |
| Sharing has terminated | Revoked tokens, disabled jobs, data map status, deletion confirmations | Turning off webhooks does not resolve old data |

Do not record real customer data inside deletion evidence. Record request IDs, policy versions, timestamps, systems, counts, and outcomes at a minimal, controlled level.

## 17. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| "We have a contract so we can collect everything" | Excessive collection and sharing beyond purpose | Define each activity and evaluate necessity |
| Applying GDPR contract rules to every market | Conclusions wrong under applicable law | Record jurisdiction, rules, reviewer, and decision |
| Treating a DPA as a basis for source data | Ignores processing conditions toward data subjects | Separate legal basis from responsibility-allocation terms |
| Calling every partner a processor | Obscures actual independent purpose determination | Evaluate roles by activity and applicable law |
| Sharing one payload for delivery, BI, and ads | Excess fields spread across systems | Separate schemas and allowlists per purpose |
| Labeling "Confidential" while API exports whole tables | Labels do not translate into controls | Enforce record-level authorization, export limits, tests |
| Deleting everything immediately at contract end | Risks losing records still under valid retention duty | Separate fields, purposes, and retention |
| Only disabling the API at contract end | Old copies remain in SaaS, logs, backups | Offboarding must cover transferred data |
| Addenda omit subprocessors | Blind spots on where data travels next | Inventory recipients and change conditions |
| Treating test data as non-sensitive | Production copies exposed in weaker environments | Prefer synthetic data; apply policy to exceptions |
| Not testing after restore | Deleted data returns | Test recovery and re-apply deletion state |
| Not updating when contracts change | Catalog and policies run on stale terms | Trigger reviews by version and effective date |

## 18. Case study exercises

### Scenario A — Contract with an all-data collection clause

A delivery app requires a face photo, date of birth, and purchase history before allowing an ordinary item order. Terms of Service state all of this info is "necessary for contract performance".

**Question:** Are there sufficient grounds to collect by default?

**Hint:** No. Actual need and legal conditions must be established per data category. Check whether a lower-data verification mechanism exists; if no valid reason exists, remove the fields from workflows, APIs, logs, and copies. Contractual wording does not by itself prove objective necessity.

### Scenario B — Signed DPA but oversized payload

A platform signed an addendum with a shipping partner. However, the API sends purchase history and internal notes because the backend serializes the customer entity directly.

**Question:** Which controls is the system missing?

**Hint:** Missing field allowlists, payload tests, and re-evaluation of purpose and sharing scope. Identify what was sent, address at the recipient per procedure, fix the API, and update the data map and evidence. A DPA does not make excess payload necessary.

### Scenario C — Provider wants to use data for its own product

A customer support SaaS proposes using ticket contents to train a general model across its customer base.

**Question:** Can this be treated as merely continuing existing contract processing?

**Hint:** Evaluate the new purpose, parties' roles in the actual activity, legal mechanism, required data, verified synthetic/anonymization options, retention, and contract updates needed. Do not unilaterally stretch initial processing instructions.

### Scenario D — Contract terminated but backups remain intact

A partner deleted data from its database after offboarding, yet holds old backups that do not support per-record deletion.

**Question:** Can you confirm all data has been completely handled?

**Hint:** Not without backup details. Check applicable obligations, expiration schedules, access limits, restore conditions, and mechanisms to re-apply deletion. Reports must clearly state completed items, exceptions, and per-system evidence.

### Scenario E — One record, multiple retention periods

A system retains orders for delivery and keeps a subset of records for reconciliation under a verified obligation. Engineering wants one TTL for the whole table.

**Question:** What needs to change?

**Hint:** Separate fields and purposes, define per-group triggers, and consider restricted archives. Once delivery ends, minimize/delete unneeded data while preserving strictly the portion under another obligation. Custodians implement per approved policy.

### Scenario F — SaaS contract changes subprocessor

A CRM provider moves part of its log storage to a new partner in another region. The product manager thinks nothing is needed because the main contract did not change.

**Question:** What must the data map and accountability record inspect?

**Hint:** Subprocessor authorization, notice/approval under applicable conditions, processing region, data categories in logs, classification, retention, access permissions, onward transfer scope, and deletion paths. Update agreements and technical controls if needed.

## 19. Contract context review checklist

- [ ] Identify related contract/relationship, parties, version, and effective date.
- [ ] Document each processing activity and purpose rather than using broad descriptions.
- [ ] Verify applicable legal scope and processing conditions per activity.
- [ ] Distinguish relationship with individuals, provider relationships, and internal SLAs.
- [ ] Determine actual roles of parties instead of relying solely on contract titles.
- [ ] Assess necessity of each field, record, sharing channel, and retention period.
- [ ] Assign Data owner, custodian, Legal/Privacy, and provider points of contact.
- [ ] Link contract context to data inventory, C/I/A, data map, and sharing points.
- [ ] Define field allowlists, per-record/client authorization, masking, and protected channels.
- [ ] Record terms for subprocessors, incidents, data subject rights, and audit support.
- [ ] Define retention triggers, grounded periods, deletion, hold exceptions, and copy scope.
- [ ] Cover logs, exports, backups, restores, tests, and data held at recipients.
- [ ] Have workflows when modifying purposes, providers, schemas, regions, or retention terms.
- [ ] Have offboarding covering shared data and processing outcomes from recipients.
- [ ] Have configuration evidence, tests, approvals, and review schedules.

## 20. Reference materials

The materials below provide specific legal frameworks and guidance. When applying to a project, verify applicability scope, current effective text, supplemental regulations, and decisions of competent authorities:

1. **Vietnam Government Legal Documents Portal:** [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), enacted June 26, 2025, effective January 1, 2026.
2. **Vietnam Government Legal Documents Portal:** [Decree No. 356/2025/ND-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160), issued December 31, 2025, effective January 1, 2026, detailing several articles and implementation measures of the Personal Data Protection Law.
3. **European Union:** [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/ojv), especially Articles 5, 6, 28, and 30 for cases within GDPR scope.
4. **European Data Protection Board:** [Guidelines 2/2019 on processing of personal data under Article 6(1)(b) GDPR in the context of online services](https://www.edpb.europa.eu/documents/guideline/guidelines-22019-on-the-processing-of-personal-data-under-article-61b-gdpr-in_en), guidance on necessity in contract performance.

Do not use guidance documents or sample clauses as substitutes for legal review of a concrete activity. Retention periods, T0–T3 labels, system identities, and illustrative policies in this lesson are for training purposes only.

---

**Key takeaway:** **Contract context** helps define purposes, legal conditions, accountable parties, and limits that systems must enforce. Contracts with individuals, contracts with processors, and operational agreements answer different questions. Assessment outputs must flow into **data inventory, classification, data map, minimization, masking, access permissions, retention, deletion, logs, backups, and testing**, backed by auditable evidence. A signed clause is only the starting point of accountability; controls on actual data prove the activity is governed.
