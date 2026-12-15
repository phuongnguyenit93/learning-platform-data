# Data custodian

In the **Data Inventory** chapter, an inventory is useful only when every data asset has clearly assigned accountability. Knowing what data a system holds, where it resides, and what sensitivity label it carries answers only part of the question. For classification, minimization, masking, retention, and deletion policies to actually operate, an organization must also know **who technically manages and is able to enforce protection measures at every location where the data exists**. This is the **Data custodian** role.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the Data custodian bridges governance requirements and concrete operational activities: configuring access, encryption, logs, backups, data copies, test data, retention schedules, and deletion mechanisms. This role must coordinate with whoever decides the purpose and usage scope of the data; possessing server or database admin privileges alone does not confer authority to decide what data is collected or who it is shared with.

> A **Data custodian** is an individual or team entrusted with the technical stewardship and operation of a data asset or storage environment, responsible for implementing, maintaining, monitoring, and providing evidence for data controls within their assigned scope.

Job titles vary across organizations: database administrator, data platform team, application operations, cloud operations, analytics platform, or a dedicated engineering group. What matters in the inventory is **identifiable responsibilities and operational scope, a point of contact, and handover capability**, rather than merely listing a job title.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the Data custodian role and distinguish it from Data owner, Data steward, Security/Privacy, and storage service providers.
2. Identify the Data custodian for a data asset from its point of origin through databases, caches, logs, exports, backups, analytics, and test environments.
3. Design inventory fields describing custodial accountability, systems, access rights, replicated data, and contact points.
4. Translate decisions on classification, purpose limitation, and retention into technical configurations and operational procedures.
5. Handle scenarios where multiple teams operate a dataset or data is transferred to third parties.
6. Establish control evidence, custodian change procedures, incident handling, and data deletion verification.

## 2. What is a Data custodian actually responsible for?

A data asset must be governed by both its **business value** and its **technical locations of existence**.

For example, the sales department decides which data is necessary to complete an order; that department may be the Data owner of order data. However, the actual data resides in PostgreSQL, search indexes, log repositories, a CSV export, and backup systems. The infrastructure or application teams authorized to configure those places are Data custodians within their respective system scopes.

Core custodian responsibilities:

- **Identify and maintain data locations:** record storage locations, ingestion/egress flows, technical copies, and dependent systems.
- **Implement access controls:** configure RBAC/ABAC, service roles, admin privileges, authentication mechanisms, permission revocation, and privileged access checks per approved policies.
- **Protect data at rest and in transit:** apply appropriate encryption, manage key integration, segregate environments, and protect network configurations and snapshots.
- **Limit processed data:** implement field filtering, export limits, masking/redaction, and data reduction in logs and technical pipelines.
- **Enforce lifecycle:** configure retention, archival, TTLs, deletion, copy handling, restores, and approved exceptions.
- **Monitor and provide evidence:** retain configuration change records, job outcomes, anomalous access alerts, deletion confirmations, and restore test results.
- **Coordinate on incidents:** isolate affected assets and support investigation, remediation, and recovery within technical authority.
- **Maintain handover readiness:** document systems, business owners, runbooks, alerts, and on-call contacts.

**Limits of authority:** Custodians do not independently establish new processing purposes, decide to share data with partners, downgrade classification labels, or extend retention periods without valid decisions from data owners and authorized parties.

## 3. Distinguishing commonly confused roles

Organizations may combine or split responsibilities, yet an inventory should still distinguish roles clearly, even when one individual holds multiple positions.

| Role | Question this role answers | Primary focus | Example in an order system |
|---|---|---|---|
| **Data owner** | Why does the data exist, what is it used for, and who may use it? | Business accountability, purpose, classification, usage decisions, and retention policy | Head of Order Management Operations |
| **Data steward** | How is the data consistently defined and documented? | Metadata, data dictionary, quality, naming standards, catalog completeness, and governance coordination | Order data quality specialist |
| **Data custodian** | Where does the data currently reside and which technical measures are enforced? | Operating databases, storage, APIs, permissions, encryption, backups, retention, technical evidence | Database and order service operations team |
| **Security/Privacy** | Which controls are needed and does processing meet relevant requirements? | Protection standards, security/privacy assessments, monitoring, advisory or approval per authority | Security and data protection team |
| **Data user/consumer** | Which data may I use for which task? | Using data within granted permissions; not forwarding beyond purpose | Support agent looking up orders |
| **Service provider** | Which infrastructure/service layer does the vendor operate under contract? | Agreed technical obligations for the provided service | Cloud storage provider |

**A Data custodian is not automatically a "data controller" or "data processor" under personal data protection laws.** Controller/processor are legal statuses or processing roles defined under applicable regulations; Data custodian is typically an internal or operational assignment. Do not infer legal status solely from system admin privileges.

Similarly, in cloud environments, the provider is responsible for parts of the service under the shared responsibility model, yet the tenant organization still must designate internal custodians to configure, verify, and monitor data within its own scope.

### 3.1. Example of separating decision from execution

A product team proposes retaining customer support records for an extra year for analytics.

- **Data owner** evaluates whether the purpose is valid and which data is needed.
- **Data steward** checks field definitions, data sources, copies, and current uses of the data.
- **Security/Privacy** assesses obligations and risks, issuing control requirements or approvals per organizational workflow.
- **Data custodian** confirms which data the system can isolate, operational costs, access permissions, deletion schedules, and verification methods.
- Only after an approved decision is issued does the **custodian implement the change** and store evidence.

This separation prevents situations where administrators—because they technically have permission to extend retention—are mistaken for decision-makers authorized to keep data longer.

## 4. Putting Data custodians into the data inventory

An inventory is not just a list of table names. For each **data asset**, link the business owner with **technical custodial units**, storage places, and data flow relationships.

A minimal inventory record may include:

| Metadata group | Suggested fields | Purpose |
|---|---|---|
| Identification | asset_id, name, asset type, description | Unique identification and avoiding duplicates |
| Business value | data_owner, purpose, data_subjects | Identify why data exists and who is affected |
| Custody | primary_custodian, supporting_custodians, team_contact | Know the implementing team and where to route requests |
| System | storage_system, environment, region, service_name | Locate where data exists and technical boundaries |
| Data lineage | source_assets, downstream_assets, exports | Find copies, recipients, transmission paths, and dependencies |
| Sensitivity | classification, confidentiality/integrity/availability | Apply controls aligned with impact level |
| Usage rights | authorized_roles, sharing_scope, processors | Identify readers, writers, and authorized sharing destinations |
| Minimization | required_fields, derived_fields, excluded_fields | Know genuinely required fields and fields to exclude |
| Lifecycle | retention_policy_id, trigger, expiry_action, hold_reference | Link retention and deletion policies |
| Controls | encryption, key_owner, masking, audit, backup_policy | Know how policy is technically enforced |
| Governance | last_verified_at, reviewer, runbook, evidence | Support reviews, contacts, audits, and handover |

For contact information, prefer **team aliases, support queues, or on-call roles** over naming only a single individual. Specific people change while assets still require continuous management.

### 4.1. One asset can have multiple custodians

A database table may be managed by the Platform team, while a pipeline copying it to the analytics warehouse is operated by the Analytics team. Both teams have distinct execution responsibilities.

Record:

- **Primary custodian:** main point of contact for the asset or source system, responsible for coordinating related requests.
- **Supporting custodian(s):** explicitly named teams operating copies, tools, or technical layers.
- **Technical control boundary:** which access permissions/configurations sit with each team.
- **Owner of each copy:** whoever decides the copy's usage purpose; if the purpose changes, a separate business owner may need to be assigned.

Marking an entire system as "has a custodian" is insufficient if it is unknown **who deletes data from caches, search indexes, logs, and backups**.

### 4.2. Inventory by storage location or by business asset?

Both views can be combined:

- **Business asset:** "Recipient contact information" helps the owner define purpose, classification, and retention rules.
- **Technical asset:** database tables, event topics, search indexes, export files, or backups pinpoint where the custodian must enforce controls.

Link the two views. A business asset does not have to map 1-to-1 to a table or bucket. One dataset may be stored across several places, and one table may hold multiple data groups governed by different policies.

## 5. Mapping accountability along data flows

Suppose an ordering system receives delivery addresses, processes orders, sends events to a shipping service, and writes logs. The diagram below illustrates where custodians must be declared:

~~~mermaid
flowchart TD
    A["Order intake app\nOwner: order business"] --> B["Order processing API\nCustodian: application"]
    B --> C["Shipping database\nCustodian: database/platform"]
    B --> D["Event / queue\nCustodian: messaging team"]
    C --> E["Search index / cache\nCustodian: search/platform"]
    D --> F["Shipping partner\nIntegration contact + recipient"]
    B --> G["Logs / telemetry\nCustodian: observability"]
    C --> H["Backup / snapshot\nCustodian: backup/platform"]
    C --> I["Analytics warehouse\nCustodian: analytics"]
    C -. "Generate approved synthetic data only" .-> J["Test environment\nCustodian: QA/dev platform"]
~~~

The diagram does not imply team names are mandatory standards; this is an illustrative allocation. For every arrow, you must know what data moves, the purpose of the transfer, the sharing basis, the protection policy, and who to contact when revocation or deletion requests arise.

### 5.1. How to uncover unrecorded custodians

1. Start from a known service or dataset and record the business owner.
2. Ask the application team where data is written, read, and exported.
3. Inspect data paths at the architecture level: APIs, event buses, ETL/ELT, storage, search, BI, logs, caches, snapshots, backups.
4. At each point, identify **the unit with technical authority** to configure permissions, protections, TTLs, or deletion.
5. Verify against live operators, runbooks, and service management systems; do not guess from folder names or account names.
6. Document accountability gaps and assign points of contact to resolve them. If an asset lacks a custodian, treat it as a governance issue to fix before expanding sharing or usage.

When a copy sits on a personal device or in a manual spreadsheet export, processes must clarify who manages that copy and its deletion deadline. Never assume the database team can enforce policies on personal devices or applications outside their control.

## 6. Custodian responsibilities across the lifecycle

| Stage | What custodians must do | Typical evidence |
|---|---|---|
| **Design/collection** | Inspect incoming field flows; help verify unnecessary fields; block excess payload logging | Schemas, API configs, field checks, data flow docs |
| **Labeling** | Receive approved classification; map labels to stores, policies, and permissions | Catalog records, IAM/RBAC policies, permission matrices |
| **Storage and processing** | Encryption, environment isolation, service account and secret controls, anomaly monitoring | Infrastructure configs, access and change audits |
| **Sharing/export** | Restrict fields/rows, recipient scope, export limits, and transfer channels | API permissions, export configs, approval logs/outcomes |
| **Test data usage** | Prefer synthetic data; handle real data only with approved exceptions and expiration dates | Test plans, test data sources, deletion reports |
| **Retention** | Configure triggers, TTLs, archival schedules, hold states, and restricted store permissions | Policy versions, job runs, overdue record counts |
| **Deletion/destruction** | Execute and verify deletion at sources and controlled copies; coordinate with other custodians | Job IDs, scope processed, confirmations, remaining errors |
| **Recovery/incidents** | Control restores, validate data state, re-apply deletion commands, supply relevant technical logs | Restore drill results, incident records, remediation status |
| **Handover** | Update contacts, privileged access, infrastructure docs, job schedules, and alerts | Handover sign-off and verification date in inventory |

Across these stages, custodians are usually **Responsible** for execution. Who is **Accountable** for each decision depends on the organization's governance model; decisions on purpose, data scope, and retention policies generally belong to owners or designated authorities.

## 7. Using RACI to eliminate ambiguous responsibility

RACI is a way to document roles:

- **R (Responsible):** person/team directly executing the work.
- **A (Accountable):** person/team ultimately accountable and approving outcomes; each decision should have one clear A.
- **C (Consulted):** party consulted prior to the decision.
- **I (Informed):** party notified after the decision or when status changes.

The matrix below is only an **illustrative allocation**. When applying it, verify actual authority and relevant legal/contractual requirements.

| Activity | Data owner | Data steward | Data custodian | Security/Privacy |
|---|---|---|---|---|
| Approve collection and sharing purposes | **A/R** | C | C | C |
| Propose and record business metadata in catalog | A | **R** | R (technical metadata) | C |
| Decide classification label | **A** | R (proposes/records) | C | C |
| Design security control standards | C | C | R (technical input) | **A** |
| Implement IAM, masking, encryption | A (usage scope) | I | **R** | C |
| Approve retention limits on valid basis | **A/R** | C | C | C |
| Configure retention, backup, and deletion jobs | A (policy outcome) | I | **R** | C |
| Update inventory when systems change | C | **A** | **R** | I |
| Security incident response | C | I | R (technical) | **A** |
| Hand over custodian duties | A (confirm contact) | C | **R** | I |

In rows with two **R** roles, duties must be explicitly separated: e.g., the steward maintains business descriptions while the custodian supplies storage locations and paths. Assigning R/A at a sufficiently granular task level ensures teams know what to do instead of simply being "tagged" in documentation.

Some organizations grant Security/Privacy approval authority for specific labels or retention periods; adapt the RACI to match actual policy. Never use an example table to override established authority.

## 8. Custodians and classification enforcement

Suppose customer contact data is classified by the owner as "Confidential" with high confidentiality impact. The custodian receives protection requirements and translates them into controls at enforceable layers:

**At the API:** return only fields required for the task, verify authorization server-side, limit bulk queries, and do not rely on UI masking alone as protection.

**At the database:** assign least-privilege application accounts, separate read and write rights, protect administrative access, enable appropriate auditing, and encrypt data and backups.

**At the pipeline:** filter fields before transferring to the analytics warehouse, control recipients, preserve labels, or record new classification decisions for derived data.

**At logs/telemetry:** prevent recording phone numbers, tokens, or addresses unnecessarily; classify actual logs based on linkability or accidentally recorded details.

**At exports:** define who may generate files, allowed export fields, expiration limits, and who must manage exported files afterward.

For example, a support agent only needs to confirm the last four digits of a phone number:

~~~text
Source data:         0901234567
API returned value:  ******4567
Minimal audit:       ticket_id=T-1042; customer_ref=C-82; action=verify_phone_suffix
~~~

The Data custodian ensures the access layer enforces requirements approved by the Data owner. If the UI displays masked values while the API still returns full numbers, the custodian must fix it at the access point, not only in the UI.

### 8.1. When the custodian notices a label is no longer accurate

A table initially holds only order IDs and statuses. Later, a new integration adds addresses, delivery notes, and location history. Even before the owner changes the label, the custodian must:

1. Record schema changes and every location where the new data is synced.
2. Notify owner/steward/security to re-evaluate impact, usage scope, and retention duration.
3. Apply appropriate interim safeguards per organizational workflow while under review.
4. Make official label/policy changes only upon approval.
5. Update the inventory, review schedules, and check copies.

Custodians **must not unilaterally downgrade a label** because a database is encrypted or has few users. Classification reflects consequences and obligations; safeguards reduce risk rather than erasing potential consequences.

## 9. Custodians and data minimization

Minimization requires **collecting, processing, sharing, and keeping only the data necessary for valid purposes**. Data owners define purposes and needed fields; custodians help spot redundant fields, engineer technical designs, and verify what is actually stored.

For example, a service counting daily orders needs only dates, product categories, and totals. If a pipeline forwards full names, phone numbers, and street addresses only to drop them in the final report, sensitive data has needlessly transited multiple intermediate stores.

Proper design:

~~~sql
-- Dataset for aggregated reporting, illustrative example.
SELECT
    CAST(order_created_at AS DATE) AS order_day,
    product_category,
    COUNT(*) AS order_count
FROM approved_orders_view
GROUP BY CAST(order_created_at AS DATE), product_category;
~~~

This SQL example only illustrates selecting minimal fields and aggregating data. Before publishing the output, small groups or linkability with other datasets that might infer individuals must still be assessed. Never assume every aggregated dataset is safe to publish publicly.

Custodians should evaluate four levels of minimization:

1. **Collection:** requests/schemas reject unnecessary fields; sensitive data is not logged automatically.
2. **Processing:** services, jobs, and accounts read only the fields and data segments needed for the task.
3. **Sharing:** contracts/APIs/exports allow only approved fields to reach recipients.
4. **Retention:** fields whose purpose has ended are deleted, reduced in granularity, or transformed as duly evaluated, instead of keeping full payloads.

**Masking**, **pseudonymization**, and **anonymization** are not synonymous. Masking hides values only at display or output time; pseudonymized data can still be linked back to an individual; true anonymization requires evaluating re-identification risk in context. Custodians must understand which transformation was applied so outputs are described truthfully.

## 10. Custodians, retention, and data deletion

An asset may need to be stored for delivery during one phase and have certain fields retained for reconciliation during another. Data custodians **do not set retention limits solely from data labels**; retention duration is dictated by approved purposes and obligations.

Custodians must receive sufficiently clear specifications:

| Component | Meaning |
|---|---|
| Asset and field scope | Which tables/fields/records are affected |
| Purpose | Why it is retained |
| Retention trigger | Event starting the clock: record creation, ticket closure, order completion, etc. |
| Retention duration/condition | Justified duration or termination condition |
| Expiry action | Delete, move to restricted archive, or strip fields |
| Legal/approved hold | When deletion is suspended and who approves |
| Copies | Primary store, caches, search indexes, exports, logs, backups, partners |
| Verification | Execution evidence, error handling, post-restore checks |

Pay special attention to the **trigger**. Using a `last_updated_at` column to reset retention timers can prolong retention indefinitely whenever technical jobs touch records. Always use an approved business milestone.

### 10.1. A deletion request spanning multiple custodians

Suppose a customer submits a valid deletion request. Data resides in the database, search index, cache, and analytics warehouse. Coordination steps may look like:

~~~mermaid
sequenceDiagram
    participant O as Data owner / request contact
    participant C as Source system custodian
    participant S as Search/cache custodian
    participant A as Analytics custodian
    O->>C: Approved request + scope + basis
    C->>C: Check active holds and retention
    C->>C: Delete/strip fields at source
    C->>S: Send delete or invalidation command
    C->>A: Send request to handle derived data
    S-->>C: Confirmation + result code
    A-->>C: Confirmation + result code
    C-->>O: Status report + exceptions + open errors
~~~

The diagram illustrates technical responsibilities, not that custodians unilaterally adjudicate deletion requests. The workflow starts with a justified decision, checks retention obligations, and then **dispatches accurately scoped commands** to systems listed in the catalog.

A production system must handle retries, idempotency, late-arriving events, field-group deletions, error monitoring, downstream reconciliation, and ensure deleted records are not resurrected from queues or backups. Never record raw sensitive values in deletion evidence.

### 10.2. Backups: accountability does not end after database deletion

Backup custodians must know:

- Which data and sensitivity labels backups contain, potentially spanning multiple impact levels.
- Creation schedule, rotation cycle, storage locations, download rights, and restore permissions.
- Encryption mechanisms, key management, environment separation, and access logs.
- When backups expire and how expiration handling is confirmed.
- When immutable backups do not support per-record deletion, the access restrictions, expiration schedule, and procedure to re-apply deletions after a restore.

Do not assume backups are exempt from all data handling obligations. The approach must be verified against applicable regulations, contracts, and actual technical capabilities. **Any restore must have deletion status verified before serving users or downstream pipelines.**

### 10.3. Retention exceptions

If a valid preservation hold exists (e.g., for dispute resolution), the custodian must receive the request ID, scope, approver, review date, and release condition. Retaining data under an exception does not authorize continuing all prior uses.

Custodians must restrict access, prevent accidental deletion of preserved scope, and continue processing **non-exempt** portions on schedule. Once the exception ends, overdue data must be evaluated and processed rather than automatically starting a new retention term.

## 11. Data custodians with logs, copies, and test data

Three places commonly missed in inventories are logging systems, ad-hoc exports, and development/testing environments.

### 11.1. Logs and observability systems

The observability team may manage the logging platform, yet application teams control what code emits. Therefore, document clearly:

- Who is responsible for **preventing** excess payloads and secrets from entering logs?
- Who operates the **log store**, search permissions, retention periods, and indexes?
- Who handles accidentally logged data, identifies copies, and evaluates incidents?
- Who verifies deletion jobs and expiration across log storage tiers?

Example:

~~~text
Avoid logging:
WARN order request failed phone=0901234567 token=abc... address=...

Prefer logging:
WARN order request failed order_ref=ORD-58231 error_code=INVALID_INPUT
~~~

Even `order_ref` can still be linked back to a customer; custodians must not assume logs are safe merely because direct names are absent. Application and log operations teams must jointly verify filtering, access, and retention.

### 11.2. Exports

An employee downloads a CSV from the admin portal and saves it to a shared folder. That file becomes **a copy with its own lifecycle**. Source custodians can enforce export limits, labeling, download caps, and watermarks per policy; the recipient or operations team managing the destination store must take accountability for subsequent access controls and deletion deadlines.

The inventory should list official export channels, recipients, purposes, expiration policies, and detection of anomalous exports. A copy outside the source custodian's technical control requires a clearly designated receiving contact or binding controls.

### 11.3. Dev/test environments

Never assume test environments are less sensitive because they do not serve live customers. If production data is used, exposure consequences can mirror production while controls are weaker.

Test custodians must:

1. Prioritize verified mock or synthetic data.
2. Confirm purpose and exception approval when real data is strictly necessary.
3. Configure permissions, encryption, user restrictions, and outbound network controls.
4. Define deletion times for test datasets, snapshots, artifacts, and logs.
5. Confirm deletion completion after the testing cycle concludes.

Simply "masking names" on a production copy is insufficient if addresses, identifiers, behavioral history, or mapping tables still allow identifying real people.

## 12. Illustrating a record in the data catalog

Below is an **illustrative YAML template for inventory metadata**, not a mandatory format or a lesson configuration YAML file. Labels and team names in the example are hypothetical.

~~~yaml
asset_id: customer_delivery_contact
name: Delivery_contact_information
description: Recipient information used in the delivery process
data_owner:
  team: order_business
  role: order_data_owner
data_steward:
  team: data_governance
primary_custodian:
  team: order_platform
  contact: order-platform-operations
  responsibility:
    - database_access_controls
    - application_api_controls
    - lifecycle_orchestration
supporting_custodians:
  - team: search_platform
    assets:
      - search_delivery_index
      - delivery_cache
  - team: observability
    assets:
      - delivery_service_logs
  - team: backup_platform
    assets:
      - orders_db_backup
purpose:
  - fulfill_approved_deliveries
  - handle_delivery_support
fields:
  - recipient_name
  - recipient_phone
  - shipping_address
  - delivery_note
classification:
  confidentiality: T2
  integrity: T2
  availability: T1
  label: T2
  scheme: internal_example
locations:
  primary: orders_db.delivery_contact
  replicas:
    - search_delivery_index
    - delivery_cache
  derived_outputs:
    - delivery_metrics_aggregated
controls:
  access: approved_roles_only
  api_fields: minimum_required_by_task
  masking: enabled_for_support_views
  logs: redact_sensitive_fields
  test_data: synthetic_preferred
retention:
  policy_id: delivery-contact-policy
  trigger: approved_delivery_support_window_closed
  action: delete_or_minimize
  backup_rule: verified_rotation_and_restore_revalidation
sharing:
  external_parties: approved_delivery_processors_only
  require_purpose_and_deletion_terms: true
governance:
  review_trigger:
    - new_field
    - new_processor
    - schema_change
    - retention_change
    - custodian_handoff
  last_verified_at: "2026-11-30"
  review_status: illustrative
~~~

This sample shows how each copy can link to a specific custodial group. In production systems, you need immutable IDs, valid contacts, approved retention policies, actual environment and storage region details, policy versions, classification values matching organizational conventions, and verifiable review dates.

**Do not place passwords, tokens, encryption keys, or customer identifiers into the catalog.** The data inventory describes data and processing rights; it does not need to store the sensitive values it governs.

### 12.1. System-level assignment does not mean all data is identical

One database may hold order tables, integration tokens, aggregated data, and public information. The same platform team may be the custodian for all of them, yet technical policies must differentiate by dataset or field whenever impact and purpose differ.

Similarly, one system may store data from multiple owners. The custodian can administer shared infrastructure, yet **cannot approve all usage purposes on behalf of all owners**.

## 13. Path of a change affecting data

Consider a request to add a shipping partner receiving phone numbers and delivery addresses. Custodians must be involved before data starts flowing through the new integration.

~~~mermaid
flowchart TD
    A["Proposed integration or data change"] --> B["Owner confirms purpose, fields, and recipient"]
    B --> C["Steward updates inventory and expected lineage"]
    C --> D["Security/Privacy assesses requirements and controls"]
    D --> E["Custodian designs API, permissions, field filtering, logs"]
    E --> F["Approve per organizational policy"]
    F --> G["Deploy, test, record evidence"]
    G --> H["Update catalog, review schedule, and contacts"]
~~~

Custodians must ask concrete technical questions:

- Does the API send excess fields unrelated to delivery?
- Are read privileges separated from write and bulk export privileges?
- Do API gateway, middleware, or monitoring logs capture sensitive payloads?
- Are retention duration and deletion mechanisms defined at the recipient?
- Who handles deletion requests, complaints, and incidents?
- Is data in staging and test environments handled appropriately?
- Does opening the integration create a new copy not yet recorded in the inventory?

If existing technical permissions cannot meet policy, custodians must report the gap and propose mitigations rather than deploying and ignoring the discrepancy.

## 14. Custodians in cloud and third-party systems

In cloud models, part of the responsibility is executed by the provider—such as infrastructure protection or storage capabilities—depending on the service. Still, many decisions remain with the customer organization:

| Scope | Customer-side custodian responsibilities |
|---|---|
| Cloud permissions | Design, review, and revoke IAM roles, service accounts, and export rights |
| Storage configuration | Bucket policies, encryption, versioning, access paths, storage regions, appropriate lifecycles |
| Data uploaded to cloud | Label, verify data types, sharing scope, and handling methods |
| Backup/restore | Retention schedule, storage location, restore drills, and deletion status verification |
| Connecting other providers | Control data flows, recipient lists, contractual policies, and monitoring |
| Incidents | Coordinate supplying logs, isolating assets, revoking keys/permissions, and handling affected data |

If a SaaS provider holds customer data, record the **internal owner** of the processing purpose, the **internal custodian/integration contact**, and the **service provider** along with responsibility boundaries. Having the provider store the physical data does not exempt the organization from inventorying, assessing sharing scope, and tracking deletion requests under applicable accountability.

If the provider accesses and processes data, agreements and procedures must specify processing terms, retention, deletion, incident notification, and verification support matching the actual legal/contractual context. Do not assume all providers share the same responsibility model.

## 15. Signs a custodian is fulfilling the role effectively

A team name in a catalog is insufficient proof. Data custodians must maintain live operational readiness and verifiable evidence.

Inspection questions:

- Can they answer which stores, environments, and copies hold the asset's data?
- Can they identify admins, service accounts, and roles permitted to read/write/export?
- Do they know which classification and retention policies are currently in force?
- Can they audit logs, caches, backups, exports, and test environments for sensitive data?
- Can they revoke permissions or halt pipelines within their scope upon a valid request?
- Can they complete deletion requests and report outcomes per storage location, including downstream systems?
- Do they test restores to catch deleted data reappearing?
- Do they know whom to contact when a case crosses their team's permissions or system boundaries?

### 15.1. Practical metrics

| Metric | Purpose | How to interpret results |
|---|---|---|
| Share of assets with verified custodian | Detect unclear accountability | Count only when contact is active and scope is confirmed |
| Share of copies with identified custodian | Cover caches/logs/backups/exports/test | Compare against data lineage diagrams and actual stores |
| Overdue asset reviews | Keep inventory accurate | Prioritize sensitive groups and rapidly changing systems |
| Unreviewed privileged access | Reduce unnecessary access paths | Combine live IAM lists with owner approvals |
| Failed or overdue retention/deletion jobs | Measure policy execution | Must have remediation owner, retries, and progress tracking |
| Restore test outcomes | Prove recovery capability and deletion persistence | Check not only restored data, but also data that should stay deleted |
| Change request turnaround time | Evaluate owner–custodian coordination | Use internal targets and reasonable incident priorities |

Avoid KPIs that incentivize "deleting fast at all costs" when retention obligations exist. The goal is **accurately enforcing approved policy, documenting exceptions, and verifying outcomes**.

## 16. Handing over custodian responsibilities

Custodial responsibility shifts during reorganizations, cloud migrations, database moves, or outsourcing. If the catalog lists only personal names, departures or team moves can leave assets "unmanaged."

Minimum handover process:

1. **Define scope:** assets, tables, buckets, topics, pipelines, indexes, logs, backups, test data, and related recipients.
2. **Record owner and successor:** business owner confirms the new custodian team and effective date.
3. **Transfer operational knowledge:** data flow diagrams, classification levels, purposes, retention policies, incident/restore/deletion runbooks, and open exceptions.
4. **Transfer technical permissions:** grant least-privilege access to the new team; audit and revoke unneeded permissions from the prior team.
5. **Hand over alerts and jobs:** confirm deletion schedules, backups, monitoring, open tickets, and pending deletion commands have active owners.
6. **Update the inventory:** replace custodian, contact point, review timestamp, and links to approval evidence.
7. **Test in practice:** run one metadata query, one permission change request, and one retention/deletion scenario in an appropriate environment to verify the new team can operate.

For example, when transferring Elasticsearch index management from the application team to the Search Platform team, do not just update the "team" field in the catalog. Hand over query access, index lifecycles, redaction configs, export rights, snapshots, and deletion request handling.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only Data owner names without custodians | Unknown who can implement permissions, deletion, or recovery | Record owner, primary custodian, and supporting custodians by system |
| Treating the DBA as custodian for every copy | Caches, logs, exports, and tests lie outside DBA control | Record accountability by storage location and lineage |
| Letting custodians choose purpose, labels, and retention | Business/legal decisions lack proper approval | Separate decision from execution in RACI |
| Recording individual names without teams or backups | Contact lost during staff changes | Use team contacts, runbooks, and handover processes |
| Confusing cloud providers with internal accountability | IAM configs, lifecycles, and export rights are missed | Record shared responsibility boundaries and internal custodians |
| Deleting in the database without checking copies | Data persists in caches, logs, backups, or BI | Inventory propagation paths and confirm per location |
| Masking only in the UI | APIs, exports, or logs still expose raw values | Enforce controls server-side and at egress points |
| Assuming aggregated data is always public | Individuals may be inferred from small groups | Re-evaluate derived data and linkability |
| Not updating catalog when schemas/pipelines change | Labels and policies diverge from reality | Create review triggers inside change workflows |
| Measuring only "policy exists" without checking jobs | Paper policies fail to execute | Measure technical outcomes, failures, backlogs, and restore drills |

## 18. Case scenarios and suggested solutions

### Scenario 1 — Who is the custodian of an export?

A sales employee downloads a customer list from CRM, saves the CSV on a team document-sharing tool, and emails it to a partner. CRM is operated by the Application Platform team.

**Question:** Is the Application Platform team the sole custodian of the CSV?

**Guidance:** No. The CRM custodian holds primary accountability within the source system and export controls. For the CSV outside CRM, the team/person responsible for managing its storage, sharing rights, purpose, retention, and deletion must be specified; the recipient also holds obligations under relevant agreements. The inventory must document the export channel and accountability boundaries.

### Scenario 2 — Owner requests storing full payloads indefinitely

The data owner wants to retain complete API requests and responses for future debugging. The custodian discovers payloads contain session tokens and personal addresses.

**Question:** What should the custodian do?

**Guidance:** Highlight the risks and unnecessary data, and propose using request IDs, error codes, aggregated metrics, and sensitive-info filtering. The owner defines the debugging purpose and appropriate duration; Security/Privacy advises per workflow. Do not configure logging of full payloads merely because an owner asks if it conflicts with active policies and obligations.

### Scenario 3 — Deletion request after a restore

A customer's deletion request was processed at the source. A backup restore after an incident causes the customer's data to reappear in the search service.

**Question:** Which custodians must coordinate, and what inventory data helps handle this?

**Guidance:** Source, backup, search, and sync pipeline custodians must have active contacts. The inventory needs source–copy relationships, retention policies, deletion states, and a method to re-apply deletion commands after restore. Verify across recovery points before exposing data externally.

### Scenario 4 — Transferring the analytics warehouse to a new team

The Data Platform team hands over the analytics warehouse to Analytics Operations. A nightly job copies T2 customer data from production into the warehouse.

**Question:** What must be handed over besides warehouse access permissions?

**Guidance:** Pipeline purpose, authorized fields to copy, classification, retention schedule, historical data, report recipients, export controls, logs, backups, secrets, failure alerts, and deletion authority. The owner must confirm the new receiving team; the inventory updates scope and verification schedules.

### Scenario 5 — One asset, two purposes

Customer profiles are used for order support and financial reconciliation. Operations wants to put a single TTL across the entire table.

**Question:** Should the custodian configure the TTL immediately?

**Guidance:** They must obtain decisions on purposes and fields that still must be retained. Options include splitting tables, field groups, active/archive states, or pipelines storing minimal evidence. A blanket table TTL risks under-deleting or over-retaining data. The owner approves the policy; the custodian implements and verifies it.

## 19. Checklist for operationalizing Data custodians

- [ ] Every data asset has a clear Data owner and primary custodian.
- [ ] Every critical technical copy has a designated execution team.
- [ ] Storage locations, environments, data paths, and relevant recipients are known.
- [ ] Classification and appropriate C/I/A impact descriptions are attached.
- [ ] Usage purposes, sharing scope, and required data fields are documented.
- [ ] Custodians have technical authority or coordination workflows to implement policies.
- [ ] Access, masking/redaction, encryption, and auditing are configured as required.
- [ ] Retention triggers, expiration conditions, exceptions, and deletion mechanisms are defined.
- [ ] Logs, caches, exports, tests, backups, and restores each have assigned accountability.
- [ ] Evidence exists for access checks, deletion commands, job outcomes, and errors to fix.
- [ ] Workflows cover schema changes, third-party integrations, and inventory updates.
- [ ] Review schedules, backup contacts, runbooks, and custodian handover procedures are in place.

---

**Takeaway:** The Data custodian turns data governance policies into operational, verifiable technical controls. In a data inventory, a custodian's name must be paired with accountability scope, managed systems/copies, contacts, and execution capability. Data owners decide purposes and policies within authority; custodians execute requirements for classification, minimization, masking, access, retention, deletion, and protection of logs, backups, and test data across the entire data lifecycle.
