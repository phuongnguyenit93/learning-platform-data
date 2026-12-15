# Data owner: who is accountable for a data asset?

## 1. What is a data owner?

In the **Data Inventory** chapter, a data catalog is truly useful only when it answers both **"Where does the data reside?"** and **"Who is accountable for how the data is used?"**. The role holding the second responsibility is commonly called the **data owner** (the business owner of the data asset).

A **data owner** is a person or role assigned **accountability for a dataset**: defining usage purposes, quality and protection requirements, and participating in decisions on classification, access privileges, sharing scope, and lifecycle within their delegated authority. They understand the **business value and context** of the data, even if they do not directly administer databases or write processing code.

For instance, the order operations group is well suited to be the business owner of delivery data: they know why names, phone numbers, and addresses are needed, who needs to see them for delivery, and when that purpose ends. Infrastructure teams may administer the database, but technical privileges do not inherently grant authority to use data for new purposes.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the data owner connects **inventorying → sensitivity labeling → defining purpose and sharing scope → selecting controls → minimization, masking, retention, deletion, and protecting logs/copies/test data → review**. Without this role, decisions easily fall through the cracks or bounce between business, security, and engineering.

> **Important distinction:** "Owner" here means the **internal** governance role. This concept does not claim absolute legal ownership by the enterprise over information about an individual. Data subject rights and stakeholder obligations depend on applicable regulations.

### Learning outcomes

After this lesson, learners can identify an appropriate owner for a data asset, distinguish owners from stewards/custodians, record accountability in the inventory, link business decisions to technical controls, and design approval, review, and handover processes.

## 2. Distinguishing data owner from other roles

Titles and organizational structures vary. The table below is **one illustrative role breakdown**, not a rigid rule for every enterprise.

| Role | Typical responsibilities | Should not be assumed |
| --- | --- | --- |
| **Data owner** | Accountable for purpose, classification, usage/sharing scope, access requirements, and lifecycle within authority. | Does not necessarily configure databases, encryption, or backups directly. |
| **Data steward** | Maintains metadata, data definitions, quality, lineage, supports inventory, and resolves discrepancies. | Does not independently approve new purposes without delegated authority. |
| **Data custodian** | Operates storage, backups, technical access controls, monitoring, and executes protection measures. | Server admin access does not equate to authority to use data for separate purposes. |
| **Data consumer** | Accesses data within assigned duties and granted permissions. | Viewing access does not grant permission to copy, export, or onward-share. |
| **Security / privacy / legal / compliance** | Establishes or advises on control standards, assesses risks, provides approvals per assigned authority. | Does not replace the data owner's business accountability. |
| **System / product owner** | Accountable for the product or system processing data. | One system may hold multiple datasets owned by different data owners. |

Organizations may assign one person multiple roles; each responsibility should still be explicitly recorded. For personal data, legal concepts such as **data controller** and **data processor** (or equivalent terms under applicable regulations) are not identical to the internal data owner title. An owner cannot authorize processing that violates regulations, contracts, or individual rights.

### Choosing the right accountable person

Consider: who understands the process creating the data; who can justify the need for each field; who holds authority to decide or submit usage and sharing scope for approval; who is accountable when data is inaccurate, expired, or no longer needed; and who can trigger policy changes when the product evolves?

**Ownership should be tied to an active business role with a current point of contact and succession mechanism.** Leaving the owner field blank or writing only a generic "IT" is rarely sufficient to resolve disputes over purpose and access.

## 3. Data owner responsibilities across the lifecycle

### 3.1. Inventorying and scoping

Owners collaborate with stewards and engineering to identify source data, field meanings, purposes, storage locations, and flows. Data assets are not just database tables; they include exports, events, dashboards, cached data, or records shared with partners.

**Ownership boundaries** must be written down clearly: what is the source data owner responsible for when data is copied, who owns derived outputs, when is a new owner needed, and what is the handover procedure? For cross-domain assets, multiple parties may coordinate while still maintaining a clear decision point for each scope.

### 3.2. Classification and impact assessment

Owners provide business context to evaluate the consequences if data is read without authorization, modified improperly, or becomes unavailable. Sensitivity labels must follow consistent classification rules and may require consulting security/privacy.

For example, delivery addresses and phone numbers tied to an individual may need higher protection than published product descriptions. However, even a standalone order ID can become sensitive if used to look up customer details. Evaluate **context, linkability, and dataset scale**, rather than deciding based on column names alone.

Labels have value when they drive controls: view/edit/export permissions, appropriate encryption, masking, logging restrictions, and controls on copies, backups, and test environments. **Applying a label is not proof that controls are operating.**

### 3.3. Defining purpose and minimization

When a feature wants to collect or use additional data, the owner must confirm need, scope, and processing authority; if legal or privacy questions arise, consult specialized teams per procedure.

Key questions:

- What specific purpose does the data serve, and which fields are genuinely required?
- Can fewer fields, fewer records, or lower granularity be used?
- Are only active orders needed, or the entire customer history?
- Can aggregated or masked data replace full identifying values?
- To which APIs, logs, reports, test environments, and partners will the data be copied?

For instance, a provincial revenue report does not need to copy every full name, phone number, and street address just to compute totals. The owner can require field projection and aggregation at the source or in a controlled processing zone, while also evaluating inference risks from small groups.

### 3.4. Access and sharing permissions

Owners define **who needs which data, belonging to which subjects, for what purpose, and under what conditions**. Engineering uses those requirements to enforce controls at trusted boundaries. Simply hiding a UI button is not data access control.

For example, couriers only need details for assigned deliveries; support agents only need data for active tickets; analytics teams typically only need aggregated statistics. Access conditions must be concrete enough to test using accounts with different privileges.

For external sharing, the owner must clarify the recipient, fields and records, approved purpose, onward-sharing conditions, retention period, and contractual/legal obligations. Approvals must follow organizational authority. **Granting access once does not authorize exploitation for every purpose or forever.**

### 3.5. Retention, deletion, and copy protection

Owners collaborate to determine **when data is still needed** and the handling policy when purpose ends. Retention depends on operational needs, applicable obligations, and approved policy—never deduce a fixed number of days solely from a "confidential" label.

Requirements typically include retention start triggers, continuation conditions, expiration actions, scope of data and copies to handle, and evidence logging. Databases, caches, search indexes, exports, logs, analytics warehouses, backups, and test data must all be considered. For backups that cannot delete individual records immediately, processes are needed to govern rotation cycles and restore handling.

Data custodians may implement deletion jobs and protect backups; data owners are accountable for stating needs, co-deciding retention, and monitoring outcomes under established governance. Retention exceptions for valid obligations require an approver and a review schedule.

### 3.6. Review and change handling

Owners must be consulted when adding fields, partners, purposes, consuming systems, or changing retention schedules. During incidents or audits, owners help determine data types, impact scope, and remediation actions; incident response and specialist teams still perform their duties per organizational workflows.

**The inventory must be continuously updated**: when owners change, schemas evolve, datasets are joined, or new copies appear, someone must be accountable for reviewing metadata and controls.

## 4. Recording the data owner in the inventory

A useful inventory record enables others to identify the owner, purpose, and data locations without polling multiple teams.

| Metadata | Meaning | Example |
| --- | --- | --- |
| **asset_id / asset_name** | Asset identifier and name. | order.shipping_contacts / shipping contact info. |
| **business_domain** | Business domain. | Order operations. |
| **data_owner_role / owner_contact** | Accountable role and active contact channel. | Order operations lead; data governance request channel. |
| **steward / custodian** | Metadata maintainer and technical operations team. | Order steward / data platform team. |
| **purpose** | Defined usage purpose. | Fulfill assigned deliveries. |
| **classification / rationale** | Label and justification. | Confidential; contains contact info and delivery location. |
| **source / storage / downstream** | Origin, storage, and copies/targets. | Order DB; shipping API; backup; support view. |
| **access_policy / sharing_policy** | Access and sharing conditions. | Authorized services and assigned personnel only. |
| **retention_policy_ref** | Reference to approved retention/deletion schedule. | Order data retention schedule. |
| **last_reviewed_at / review_triggers** | Last review date and mandatory review triggers. | New partner integration or added sensitive field. |

The fields above are **governance recommendations**, not a mandatory format. For sensitive assets, missing owner, purpose, label, or copy locations should be flagged for priority remediation.

### Example inventory record in YAML

~~~yaml
# Illustrative metadata; saving this file does not automatically grant access or enforce controls.
asset_id: order.shipping_contacts
asset_name: Shipping contact details
business_domain: order_operations
data_owner:
  role: order_operations_lead
  contact: order_data_governance_group
data_steward: order_data_steward
technical_custodian: platform_data_team
purpose:
  - fulfill_assigned_orders
  - resolve_delivery_support_cases
classification:
  label: confidential
  rationale: personal_contact_and_delivery_location
data_fields:
  - recipient_name
  - delivery_phone
  - delivery_address
locations:
  primary: order_database
  derived:
    - delivery_provider_payload
    - encrypted_backup
    - controlled_support_view
access_policy: authorized_service_and_assigned_personnel_only
sharing_policy: approved_delivery_provider_for_assigned_orders
retention_policy_ref: approved_order_data_schedule
review_triggers:
  - new_purpose
  - new_recipient
  - added_personal_data_field
  - ownership_transfer
~~~

This represents a **documented decision**, not yet an enforced control. Permissions must be enforced in APIs/databases, logs must actually be filtered, copies must have lifecycle schedules, and metadata changes must trigger reviews of corresponding configurations.

## 5. From owner accountability to operational controls

Suppose a retail system holds delivery addresses classified as **Confidential**. The support team requests "to view all addresses for easy lookup." A responsible data owner translates that request into verifiable questions:

| Business question | Owner decision to clarify | Corresponding technical control |
| --- | --- | --- |
| Who truly needs the full address? | Only appropriate delivery/support handling roles. | API authorization checks; reveal details conditionally. |
| Which orders can staff view? | Only assigned orders or orders in active support tickets. | Object-level and authenticated-context filtering. |
| Is downloading the full list needed? | Restrict bulk exports; set approval conditions. | Separate export permission, payload limits, and monitoring. |
| Which fields do partners need? | Only delivery details for relevant orders. | Dedicated DTO, stripping purchase history and other data. |
| What may logs contain? | Required event/status IDs; do not record addresses/tokens. | Allowlist and filtering prior to logging. |
| What data is used for testing? | Synthetic data or properly de-identified data. | Test pipeline with data validation and retention limits. |
| When is data deleted? | Approved schedule based on purpose and obligations. | Retention jobs, copy controls, and execution evidence. |

Data owners do not necessarily pick encryption algorithms or backup tools. They must supply **verifiable business requirements** so engineering and security can implement suitable solutions.

## 6. Owner assignment, approval, and handover workflow

~~~mermaid
flowchart TD
    A["Discover or create data asset"] --> B["Inventory source, purpose, data flows"]
    B --> C{"Data owner confirmed?"}
    C -- "No" --> D["Governance assigns and confirms"]
    D --> C
    C -- "Yes" --> E["Owner confirms purpose, label, needs"]
    E --> F["Consult security / privacy / legal when needed"]
    F --> G["Approve under proper authority"]
    G --> H["Engineering enforces controls"]
    H --> I["Steward updates inventory and evidence"]
    I --> J{"Change in purpose, recipient, schema, owner?"}
    J -- "Yes" --> E
    J -- "No" --> K["Periodic review"]
    K --> J
~~~

When an owner changes roles or leaves the organization, hand over **asset scope, labels, purposes, recipients, active access decisions, retention, exceptions, and open issues**. Metadata must reflect the new owner, while reviewing the former owner's access rights to avoid lingering unnecessary privileges.

For requests to use data for a new purpose, the workflow may include:

1. Record the requested data, records, recipients, rationale, duration, and purpose.
2. Check the inventory to identify the source data owner and derived data owner if applicable.
3. Owner evaluates necessity, proposing fewer fields or aggregation where sufficient.
4. Specialist functions assess legal, privacy, contractual, and security requirements under their authority.
5. Documented decision: approve with conditions, request modifications, or reject.
6. Engineering implements permissions, payload limits, logging, and retention; steward updates the inventory.
7. Review in practice and revoke access or handle copies when termination conditions occur.

Lack of a confirmed owner is a signal to assign accountability before expanding access, unless the organization has an approved exception mechanism. An owner's signature cannot legitimize a request that violates regulations.

### Reference RACI

RACI stands for **R – Responsible** (executes directly), **A – Accountable** (ultimately accountable within authority), **C – Consulted** (consulted), **I – Informed** (informed). The table below is only an example and must be adapted to the actual operating model.

| Activity | Data owner | Steward | Custodian / engineering | Security / privacy |
| --- | :---: | :---: | :---: | :---: |
| Confirm purpose and required fields | A | R | C | C |
| Update inventory metadata | A | R | C | C |
| Propose classification from business context | A | R | C | C |
| Implement technical controls per policy | C | I | A/R | C |
| Confirm access/sharing need | A | R | C | C |
| Propose retention per business need | A | R | C | C |
| Implement and monitor retention jobs | C | I | A/R | C |
| Review and hand over owner | A | R | I | I |

In some organizations, final retention approval rests with Legal or a Data Governance Board; adjust the RACI accordingly to match actual approval authority. Data owners must align with legal obligations and overall governance.

## 7. Owners must follow data across copies

A single data source may be sent via queues, exported to files, ingested into analytics warehouses, logged, or backed up. Each destination requires **defined protection accountability**:

~~~mermaid
flowchart LR
    O["Order business owner"] --> S["Order DB"]
    S --> P["Shipping partner payload"]
    S --> A["Analytics warehouse"]
    S --> B["Backup"]
    S --> L["Logs and tracing"]
    A --> R["Aggregated reports"]
~~~

- Copies holding raw contact information require commensurate protection; changing format does not automatically reduce sensitivity.
- Aggregated data may be less granular, yet still requires assessing re-identification risk when groups are too small.
- Combining data from multiple sources can increase sensitivity; derived assets need an owner and a mechanism to consult source owners.
- Test data needs constrained sources, fields, permissions, and retention; prefer synthetic data and avoid real secrets.
- Partners must have limits on purpose and onward sharing; delivery data cannot be reused for marketing by default.
- For backups, owners and custodians must establish rules on retention duration and post-restore data handling.

## 8. Evaluating whether owners operate effectively

| Inspection question | Evidence |
| --- | --- |
| Do critical assets have an active owner? | Inventory with role, contact, confirmation date, and backup owner. |
| Does the owner know what purposes the data serves? | List of purposes, recipients, and sharing decisions. |
| Do access rights match approved scope? | API/DB checks across users, records, and actions. |
| Does sensitive data leak into logs or tests? | Payload checks, log samples with dummy data, seed data sources. |
| Is expired data handled? | Retention schedules, job outcomes, backlogs, and approved exceptions. |
| Are owner changes handed over? | Handover records, metadata updates, and access reviews. |
| Are changes re-assessed when fields/partners are added? | Change requests, approval decisions, and updated flow maps. |

Trackable metrics include **the percentage of sensitive assets with a confirmed owner**, **the percentage of assets with defined purpose and retention**, **the count of overdue access requests**, and **the count of copies with unclear accountability**. These metrics reveal gaps; merely listing an owner's name on paper does not prove controls are enforced.

### Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Listing "IT" as the owner of all data. | Infrastructure operators lack business authority. | Assign owners by data domain and decision authority. |
| Naming an individual without a successor role. | Resignations or team transfers break contact points. | Tie ownership to roles/units and a handover process. |
| Owners appear only during incidents. | Over-collection and broad permissions get baked into designs. | Involve owners when adding fields, processing flows, and sharing. |
| Treating owners as able to "approve anything." | Decisions exceed authority, policy, or law. | Define approval thresholds and mandatory consultations. |
| Governing only source tables. | Logs, backups, exports, and analytics lack accountability. | Record lineage and owners of copies and derived data. |
| Labeling without checking controls. | Labels do not prevent improper access or excessive logging. | Tie decisions to implementers and evidence. |

## 9. Practice exercise: choosing owners for a retail system

**Context.** A system has five assets:

1. **customer_profiles:** email, phone number, and account profile.
2. **shipping_addresses:** recipient, contact number, and delivery address.
3. **payment_transactions:** transaction ID, payment status, reconciliation data.
4. **delivery_metrics:** successful deliveries by province, date, and carrier.
5. **application_logs:** events from multiple services, occasionally containing order IDs.

The infrastructure team operates all databases and proposes acting as the sole owner. The marketing team wants to pull **shipping_addresses** for a new initiative; the QA team wants to copy production data as-is.

**Requirements:** assign suitable owners, describe steward/custodian roles; identify where multiple parties must coordinate; propose minimization measures, sharing/test controls, retention, and one access control check.

**Reference solution guidance:**

| Asset | Candidate business owner | Rationale |
| --- | --- | --- |
| customer_profiles | Customer/account management process owner. | Understands identity, login, and contact purposes. |
| shipping_addresses | Order/delivery operations process owner. | Decides what information is needed to deliver accurately. |
| payment_transactions | Finance/payment process owner. | Understands reconciliation, integrity, and retention obligations. |
| delivery_metrics | Reporting or delivery operations owner. | Defines metrics, granularity, and viewing scope. |
| application_logs | Application operations/observability owner coordinating with source owners. | Defines diagnostic needs, retention limits, and sensitive-info filtering. |

These are illustrative suggestions; actual decision authority must be confirmed. Infrastructure can serve as **custodian** for multiple assets. For the marketing proposal, evaluate the new purpose, necessity, authority, and lawful basis before granting access; consider aggregated or less-identifying data. For testing, prefer synthetic data or verified de-identified data with access and retention limits. One concrete check: use an unassigned account to request all addresses via the API; the system must deny the request, and logs must contain no real addresses or tokens.

## 10. Checklist when adding an asset to the inventory

1. **Who is the data owner?** Are the role, contact point, and backup confirmed?
2. **Who are the steward and custodian?** Is it clear who maintains metadata and who implements controls?
3. **What does the data contain and where is it?** Are APIs, queues, logs, copies, backups, and test included?
4. **What are the purpose and label?** Are rationale, recipients, and protection scope recorded?
5. **Who can read, edit, export, and share?** Are conditions enforceable and testable?
6. **Is there redundant data?** Can fields be dropped, records filtered, granularity reduced, or values masked?
7. **How are retention and deletion handled?** Are there an approved schedule, accountable owner, evidence, and exceptions?
8. **What happens when owner, purpose, or schema changes?** Are review and handover workflows defined?

**The data owner is the accountability anchor of the data inventory.** When business owners are properly identified, with clear authority tied to approval workflows, an organization can turn its data catalog into verifiable protection decisions: why data is collected, how tightly it must be restricted, who may use or share it, which copies must be protected, and when data must be processed under lifecycle policy.
