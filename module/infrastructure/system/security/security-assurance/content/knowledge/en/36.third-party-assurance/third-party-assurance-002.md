# Vendor inventory: Building a supplier registry as the foundation for third-party assurance

## 1. What is a vendor inventory?

A **vendor inventory** is a governed registry recording **which third parties an organization currently uses or plans to use, the services they provide, the assets and data they can affect, dependency levels, risk levels, accountable owners, and relationship statuses**. The inventory must be kept current, reconciled against authoritative sources, and verifiable to support decisions from vendor proposal through service termination.

In the **Third-party assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal of an inventory goes beyond knowing "whom we buy from". The module focuses on **evidence-based evaluation that systems meet security objectives**, spanning risks, requirements, security controls, testing, auditing, and finding remediation. Accordingly, the vendor inventory is the starting point for answering: **which partners are in scope for assessment, where does the organization depend on them, which controls must be verified, which evidence remains valid, and which gaps have assigned owners?**

For example, an organization may use a SaaS service for customer support. If finance holds an invoice while the security team does not know the system syncs customer data into that service, the vendor may not be assessed for the true scope of data processing. When an incident occurs or the contract ends, the organization may also fail to know which integration tokens to revoke, what data deletion to request, and who must confirm completion.

After this lesson, learners can:

- Distinguish a vendor inventory from accounts payable vendor ledgers, software catalogs, vendor risk assessments, and contract repositories.
- Design a data model linking vendors to services, contracts, business owners, systems, data, access permissions, and downstream dependencies.
- Discover and reconcile third-party relationships, including unapproved SaaS and services without direct invoices.
- Determine criticality, exposure, owners, approval status, and risk-based review schedules.
- Design data quality controls, lifecycle governance, and audit evidence packages demonstrating the inventory operates effectively.

## 2. Role in the third-party assurance lifecycle

An organization cannot assert that third parties are well-controlled if it **cannot fully identify the relationships in scope**. A vendor inventory turns a fragmented set of contracts and tools into a traceable management scope.

```mermaid
flowchart LR
    A["Discover vendors and services"] --> B["Vendor inventory with owners"]
    B --> C["Classify risk and criticality"]
    C --> D["Due diligence and control requirements"]
    D --> E["Approval, contracting, and deployment"]
    E --> F["Continuous monitoring, evidence, and changes"]
    F --> G["Renewal, modification, or termination"]
    G --> H["Revoke access, handle data, close record"]
    F --> B
    G --> B
```

| Record/activity | Purpose | Connection to vendor inventory |
|---|---|---|
| **Procurement / Accounts Payable** | Purchasing, purchase orders, and payments | Provides a discovery source for commercial relationships |
| **Contract register** | Manages contracts, clauses, renewals, and terminations | Links legal entities, services, and contractual rights/obligations |
| **Software / SaaS inventory** | Lists tools, applications, and licenses | Identifies products in use and their users |
| **Asset inventory / CMDB** | Manages infrastructure, applications, and dependencies | Links third-party services to internal systems |
| **Data inventory / data flow** | Tracks where data is collected, shared, stored, and transferred | Identifies the data scope a vendor processes or can access |
| **Vendor inventory** | Captures all third-party relationships and governance links | Serves as the shared registry of scope and governance status |
| **Vendor risk assessment / due diligence** | Evaluates risks and controls for a specific relationship | Feeds results, evidence, review dates, and exceptions back to the inventory |
| **Third-party monitoring** | Tracks changes, incidents, expiring evidence, and emerging risks | Updates status and triggers reassessments |

**A vendor listed in the accounting system is not necessarily an active operational relationship.** Conversely, a free service, trial version, third-party API, or service paid via corporate credit card may never appear in central procurement lists. Reconciling multiple sources is essential to establish the true scope.

## 3. Identifying the right entities and scope

Before building the structure, distinguish these concepts:

- **Vendor / supplier / third party:** external organization providing services, products, operations, or creating a dependency.
- **Legal entity:** the specific legal entity signing the contract, issuing invoices, or bearing responsibility under the agreement.
- **Product / service:** the actual service being used. One vendor may offer multiple services with vastly different risk profiles.
- **Business relationship / engagement:** the relationship of using a service for a specific purpose, process, team, or environment.
- **Contract / order / agreement:** the set of terms governing one or more engagements; may include multiple amendments and addenda.
- **Integration / connection:** technical connectivity, APIs, SSO, tokens, data transfer channels, admin accounts, agents, or network links.
- **Fourth party / subcontractor / subprocessor:** an external party engaged by the primary vendor to deliver part of the service; their role and obligations depend on actual function.
- **Business owner:** the person inside the organization accountable for business need and business impact, authorized to confirm the relationship.

For example, **Vendor A** might provide both an online meeting tool and a customer document repository. A single record labeled "A – low risk" fails to capture the distinct risk of the document storage service. In a sound data design, the vendor has **one identifier**, two **services/engagements**, and corresponding **data flows**, contracts, and assessments for each scope.

### 3.1. Which relationships belong in the inventory?

The scope typically includes:

1. Cloud services, SaaS, hosting, managed services, data-processing platforms, and outsourced services.
2. Partners with network connectivity, remote accounts, privileged access, or system administration rights.
3. Partners processing, storing, or receiving internal, customer, employee, or other sensitive data.
4. Suppliers capable of disrupting critical operations, even without direct visibility into data.
5. Technology partners embedded into products, or operational libraries/services with update rights or critical components.
6. Free or trial services in actual use, if they create dependencies, connections, or data sharing.
7. Terminated relationships where data, access permissions, retention obligations, or post-termination tracking requirements remain.

It is unnecessary to route **every routine purchase** through the same deep assessment workflow. Publish inclusion/exclusion criteria; for instance, an office-supply vendor with no system or data access may be managed under a lighter scope. Exclusions must rely on verifiable criteria to avoid blind spots caused by looking only at invoice categories.

### 3.2. Supply chains deeper than one tier

A primary vendor may rely on a data hosting provider, support vendor, content-processing subcontractor, data center, or authentication service. These can represent **fourth-party dependencies** to the organization.

For critical relationships, know at least the **critical dependency groups, data-processing roles, locations or failure domains, change-notification mechanisms, and replacement/exit feasibility**. Do not assume the organization holds direct audit rights over every subcontractor; evidence obligations and collection must reflect contracts and reality.

## 4. What makes an inventory "sufficient"?

Inventory quality requires at least five attributes:

| Attribute | Verification question |
|---|---|
| **Completeness** | Does it capture all in-scope relationships, including shadow IT and critical indirect third parties? |
| **Accuracy** | Are legal entity names, services, permissions, data, owners, and usage statuses true to reality? |
| **Freshness** | Are changes to contracts, applications, connections, and data updated on time? |
| **Traceability** | Is it clear where information came from, who confirmed it, which version applies, and where linked evidence resides? |
| **Actionability** | Is there enough data to assess risk, handle incidents, manage renewals, revoke access, and terminate relationships? |

An Excel sheet with 500 vendor names may aid initial discovery, but it does not prove those 500 relationships are governed. For instance, with only names and contact emails, the incident response team will struggle to answer **which vendors hold production admin access, what data they received, and who can sever the connection**.

The inventory must also distinguish statuses:

- **Unknown / unverified:** signs of usage exist, but the relationship is unconfirmed.
- **Proposed / assessment pending:** requested, not yet eligible for production use under policy.
- **Approved / active:** applicable approval conditions met and currently in use.
- **Exception / conditional:** in use under conditions, review deadline, and accountable owner.
- **Suspended / offboarding:** halted or terminating, with data/access revocation tasks still pending.
- **Closed / archived:** closure conditions completed; records retained per policy.

Never use `active` as a substitute for `approved`: a service in active use is not necessarily approved, and an approved service may not yet be operational.

## 5. Data model design: one vendor, multiple engagements

To avoid duplication and loss of context, separate the **vendor record** from the **service/engagement record**. Conceptual model:

```mermaid
erDiagram
    VENDOR ||--o{ SERVICE : provides
    SERVICE ||--o{ ENGAGEMENT : used_in
    ENGAGEMENT }o--|| BUSINESS_OWNER : owned_by
    ENGAGEMENT ||--o{ SYSTEM_DEPENDENCY : depends_on
    ENGAGEMENT ||--o{ DATA_FLOW : shares_data
    ENGAGEMENT ||--o{ ACCESS_GRANT : grants_access
    ENGAGEMENT ||--o{ ASSESSMENT : assessed_by
    ENGAGEMENT ||--o{ EVIDENCE : backed_by
    ENGAGEMENT }o--o{ CONTRACT : governed_by
    SERVICE ||--o{ FOURTH_PARTY : relies_on
```

The diagram depicts relationships, not SQL statements or a prescribed database schema. In implementation, depending on system capabilities, this may be stored in relational tables, a CMDB, a GRC tool, or linked structures; the core principles remain the same:

- **Stable and semantically immutable IDs:** `vendor_id`, `service_id`, `engagement_id`, `contract_id`. Never use display names or emails as primary keys because they change.
- **Separate brand names from legal entities:** one brand may span multiple companies; one company may rename, merge, or be acquired.
- **Retain history:** owner changes, subcontractor changes, data storage location changes, and approval status updates must record timestamps, sources, and actors.
- **Support many-to-many relationships:** one system may use multiple vendors; one vendor service may support multiple processes.
- **Store evidence as access-controlled references:** avoid pasting documents containing sensitive data or tokens into free-text notes.

### 5.1. Why separate engagements are needed

Suppose a company uses **Vendor B** as a task management tool:

- Marketing shares only public campaign schedules.
- Customer support attaches files containing customer information.
- Engineering integrates APIs with the source code repository and automated ticket creation permissions.

These three use cases have **different data flows, access scopes, owners, purposes, and criticality**. With only a single product-level row, if B reports a data breach, determining exact impact scope becomes very difficult.

## 6. Minimum and risk-based data fields

### 6.1. Identification and ownership metadata

| Field | Meaning | Illustrative example |
|---|---|---|
| `vendor_id` | Stable internal identifier | `VND-0042` |
| `legal_entity_name` | Reconciled legal entity name | `Example Support Services Ltd.` |
| `display_name` | Name used in internal communications | `Service A` |
| `engagement_id` | Service usage relationship ID | `ENG-0126` |
| `service_name`, `service_purpose` | Service name and purpose | `Customer Support SaaS` |
| `business_owner` | Accountable business party | `Customer Operations` |
| `technical_owner` | Party responsible for integration/connectivity | `Platform Engineering` |
| `security_reviewer` | Person or team responsible for assessment | `Security Assurance` |
| `status` | Active usage and approval state | `active / approved` |
| `source_system` | Discovery or confirmation source | `procurement`, `SSO` |
| `last_verified_at`, `verified_by` | Most recent verification of record accuracy | UTC date and verifier |

The organization should define **standard formats, controlled vocabularies, and timing expectations**. For instance, if no owner has been found, the status should show `owner_unknown` with an open remediation ticket; never fill in a default name as fabricated information.

### 6.2. Data, technology, and dependency scope

| Field | Assurance purpose |
|---|---|
| `supported_business_processes` | Identifies business processes impacted if the vendor experiences an outage |
| `connected_systems` | Tracks which internal or cloud systems depend on the service |
| `data_categories` and `classification` | Identifies data types and sensitivity requiring controls |
| `processing_purpose` | Reason for providing data, bounding purpose limitation |
| `data_flow_direction` | Inbound/outbound direction, connection path, frequency |
| `hosting_or_processing_locations` | Processing and storage regions per verified scope |
| `access_type`, `access_scope` | VPN, API, SSO, agent, admin, read-only, or write/modify |
| `integration_owner` | System owner accountable for revoking or modifying permissions |
| `criticality`, `recovery_dependency` | Impact if vendor fails and linkage to BIA |
| `subprocessors` or `critical_fourth_parties` | Fourth-party scope per risk and obligations |
| `data_return_or_deletion_plan` | Data handling terms upon service termination |

**Never store access tokens, passwords, credentials, or private keys directly** inside the vendor inventory. Store **non-sensitive references** to the secret manager, integration ID, permission types, and custodian.

### 6.3. Contracts, assessments, and evidence

| Field | Function |
|---|---|
| `contract_id`, `effective_date`, `renewal_date`, `end_date` | Triggers reviews upon renewal, expiration, or term changes |
| `security_requirements_ref` | Links service-specific security requirements |
| `data_processing_terms_ref` | Data processing agreement/clauses where applicable |
| `incident_notification_terms_ref` | Contractual incident notification conditions and contacts |
| `assessment_id`, `assessment_date`, `next_review` | Risk-based assessment outcome and schedule |
| `inherent_risk_tier`, `residual_risk_status` | Distinguishes inherent exposure from post-control evaluation |
| `evidence_refs` | References to reports, attestations, test results, and vendor documentation |
| `evidence_valid_until` | Expiration or reassessment due date for evidence |
| `open_findings`, `exception_expiry` | Tracks deficiencies and compensating controls |

A certificate or independent audit report can support due diligence, yet it **may not cover the service, period, legal entity, and data scope in use**. The inventory should link evidence to the specific engagement rather than merely checking `certificate = yes`.

## 7. Multi-source vendor discovery

A complete inventory requires a repeatable **discovery and reconciliation** process. Sources complement one another:

| Discovery source | What it reveals | Blind spots requiring reconciliation |
|---|---|---|
| Procurement / purchase orders | Purchase contracts, requesters, intended services | Free services, personal/corporate cards, ad-hoc integrations |
| Finance / accounts payable | Paid vendors, invoices, purchasing units | Invoice entity name differs from brand; active vendors with no invoice yet |
| Contracts / legal register | Legal entities, terms, duration, addenda | Contracts may expire operationally without formal record closure |
| SSO / Identity provider | SSO-integrated SaaS, user counts, and permissions | SaaS using standalone logins or API keys outside SSO |
| CASB / SaaS discovery / proxy / DNS | External service access signals | Access does not prove business adoption; observability limits |
| Cloud logs / IAM / marketplace | Cloud accounts, third-party roles, marketplace subscriptions | Misses external SaaS outside cloud accounts or lacking audit access |
| CMDB / service catalog / integration repository | App dependencies, webhooks, APIs, agents | Manually entered records can go stale |
| DLP / data catalog / network flow | Data sent to external services | Lacks contractual context or business purpose |
| Business owners and sysadmins | Tools actually used and manual dependencies | Relies on respondent awareness and completeness |
| Incidents, audits, and tickets | New vendors discovered during incidents or changes | Late discovery; requires process updates to prevent recurrence |

Each incoming signal should create a **discovery record** with source, timestamp, and confidence level. Do not automatically conclude a domain in proxy logs is a procured vendor: a user may simply have visited a website or an application may load assets from external domains.

### 7.1. Recommended reconciliation workflow

1. **Capture source snapshots** on an appropriate cadence with timestamps/versions and query scope.
2. **Normalize identifiers**: legal entity name, brand, verified domain, contract ID, service, and consuming unit.
3. **Match and detect candidates**: new relationships, duplicates, active usage lacking approval, or terminated vendors retaining access.
4. **Assign verification**: owner confirms usage purpose, data, integration permissions, and actual status.
5. **Update inventory with history** and open remediation tickets if approval or critical metadata is missing.
6. **Measure discrepancies**: count relationships found per source missing from inventory, discrepancy age, and resolution time.
7. **Perform independent sample checks**: select sample contracts, integrations, and access accounts and trace bidirectionally between sources and inventory.

**Unreconciled relationships must be treated as open states requiring resolution**, not quietly ignored. The goal is to close genuine scope gaps while avoiding auto-adding unfounded vendor entries.

## 8. New registrations and pre-use controls

Onboarding should begin **before transmitting data or granting production access**. Typical sequence:

```mermaid
flowchart TD
    A["Vendor request / actual usage detected"] --> B["Create vendor + engagement, assign owner"]
    B --> C["Identify data, connections, impact, inherent risk"]
    C --> D{"High-risk scope?"}
    D -->|Yes| E["Deep due diligence and contract review"]
    D -->|No| F["Baseline policy checks"]
    E --> G{"Meets approval criteria?"}
    F --> G
    G -->|Not yet| H["Remediate, restrict trial, or approved exception"]
    H --> G
    G -->|Yes| I["Approve and provision scoped access"]
    I --> J["Verify operational state; monitor continuously"]
    J --> K["Change, renewal, or offboarding"]
    K --> C
```

**Creating an inventory record does not equal usage approval.** A `discovered` record only confirms an existence signal; an `approved` record must link to an authorized decision per policy. If a service was already in use before registration, record it as an existing relationship requiring risk-proportional review and remediation.

An onboarding gate may require:

- Business purpose and accountable owner; target environments.
- Shared data and classification; whether it receives/writes data or holds privileged access.
- Supported business processes/dependencies and impact of vendor outage.
- Legal entity, contract, and corresponding security/data-processing clauses.
- Inherent risk level, evidence review requirements, and approval conditions.
- Integration/access custodian and incident response contacts.
- Recovery or exit plan for critical relationships.

One technical control is blocking OAuth consent or production connections prior to approval, where technology and policy allow. Still, processes are needed for out-of-band cases such as signing up with personal accounts or manual file sharing.

## 9. Classifying criticality and inherent risk

The vendor inventory enables **risk-based third-party assurance**: relationships with high impact, sensitive data, or elevated access require deeper and more frequent scrutiny. Classification should consider both **business impact** and **security exposure**.

Dimensions to evaluate:

1. **Business criticality:** Is the service on a BIA critical path affecting RTO/MBCO or key obligations?
2. **Data sensitivity:** Does the vendor store, process, transmit, or gain read access to sensitive data?
3. **Access exposure:** Remote admin rights, write APIs, OAuth scopes, endpoint agents, CI/CD integrations, cross-account IAM?
4. **Operational concentration:** Do multiple processes depend on the same vendor, region, cloud provider, or identity system?
5. **Subcontractor dependence:** Does the vendor rely on critical, fast-changing, or opaque fourth parties?
6. **Exit difficulty:** Can you migrate, extract data, switch services, or operate manually during an outage?
7. **Legal/contractual importance:** Customer commitments, data restrictions, incident notice, storage locations, and applicable obligations.

### 9.1. Example classification scale (not a mandatory standard)

| Illustrative criterion | Low | Medium | High |
|---|---|---|---|
| Data | Receives no sensitive data | Receives limited internal data | Receives sensitive data or broad customer data |
| Access | No production connectivity | Limited read-only data | Write/admin rights or control over critical processes |
| Outage impact | Easily replaceable, minimal impact | Impacts one business unit | Disrupts critical operations or causes major impact |
| Substitutability | Immediate alternative available | Requires time and support | No practical alternative within tolerance |
| Downstream dependencies | Few or non-critical | Some dependencies | Concentrated dependency affecting resilience |

A relationship can be rated `High` if **any critical criterion** hits High, or via a validated scoring model. Avoid simple averaging that allows dangerous admin privileges to be "diluted" by low-impact criteria.

**Inherent risk** is the risk level prior to evaluating specific vendor/engagement controls; **residual risk** is what remains after evaluating controls and compensating measures. The inventory can store both, linked to assessment records and acceptance decisions. Never lower inherent risk just because a vendor provides a certification.

### 9.2. Risk-based review frequency

For example, an internal policy might require **high-risk** relationships to be reviewed at least every 12 months and upon major changes, with longer cycles for low-risk ones. This is a design example, **not a universal cadence for every organization**. Frequency must reflect contractual/legal obligations, service volatility, incidents, data, and evidence validity windows.

## 10. Linking inventory to data, permissions, and shared responsibility

A vendor record should make clear **what the organization delegates to the vendor** and **what the organization must still control itself**. For instance, a SaaS vendor may protect service runtime infrastructure, yet the organization remains accountable for user permissions, SSO configuration, shared file lists, and uploaded data within its sphere of responsibility.

For each engagement processing data, verify:

- **Purpose and processing limits:** which data, why, who can access it, and for how long.
- **Data flow:** source, destination, direction, format, interfaces/APIs, sync schedule, and who configured it.
- **Data location:** storage/processing locations relevant to business needs and applicable obligations.
- **Identity/access:** admin accounts, SSO, vendor support accounts, API/OAuth, service accounts, read/write rights, and review cadence.
- **Encryption/keys:** mechanisms fitting the architecture, who holds or uses keys where applicable.
- **Logging/monitoring:** adequate audit logs, alerts, SIEM forwarding, and investigative traceability.
- **Exit/data deletion:** responsibilities for returning, transferring, deleting data, and providing confirmation per applicable terms.

Data sensitivity cannot be inferred from the product name alone. An internal meeting scheduler can become a repository of sensitive files if users are permitted to upload attachments. The inventory must be revisited when **intended use or data flows change**.

### 10.1. Separating processed data from potential access

For example, a partner holds a `read-only` account into a production dashboard. Even if no records have been queried yet, the partner has the **capability to access** data within that dashboard scope. For assurance, both **data actually shared** and **accessible privileges** must be evaluated.

A `no_data_shared` flag is insufficient to conclude zero risk when the vendor holds infrastructure operations access, software update rights, configuration privileges, or disruption capability.

## 11. Managing fourth-party and concentration risk

A critical engagement may rely on multiple indirect suppliers. To make the inventory useful for business continuity and incident response, record:

| Information | Question |
|---|---|
| Fourth-party name/role | Who stores data, delivers support, or provides infrastructure components? |
| Data and access scope | What data categories are transferred or accessible to this party? |
| Hosting / service location | Verified processing location scope? |
| Critical dependency | If this party goes down, does the primary service continue operating? |
| Change notification | Is the primary vendor obligated to notify upon changing processors/dependencies? |
| Evidence and contractual control | Are appropriate contracts, attestations, reports, or oversight mechanisms in place? |
| Alternate / exit approach | Are concentration-reduction or migration options available? |

Do not assume **every vendor sharing a cloud provider** creates identical risk. Identify actual services, regions, control planes, failure domains, and workload distribution. However, if three critical systems all depend on the same identity service or data center, BIA and DR must reflect that concentration point.

The inventory can build a dependency graph to locate **a single fourth party appearing across multiple engagements**. When a primary vendor reports a subcontractor incident, the graph rapidly identifies affected business owners, systems, and data.

## 12. Contracts, obligations, and evidence expiration

The vendor inventory does not replace contract text. It must **link to exact versions and clauses** so responsible teams know when to re-verify.

Items manageable by reference:

- Effective date, expiration date, notice window for renewal/termination.
- Security and data protection obligations applicable to the service and data in use.
- Incident notification conditions, contacts, delivery channels, and cooperation duties.
- Backup, availability, continuity/recovery plans, SLAs, and execution evidence.
- Rights to request assessment information, independent reports, audits, or verifications (when agreed).
- Approval/notification mechanisms for changing subprocessors or processing locations where applicable.
- Data return, deletion, transition support, and backup-retention handling upon termination.

For evidence such as SOC reports, ISO certificates, vendor-shared pentest results, or questionnaires, store **scope, assessment period, legal entity, service, provenance, review due date, and usage restrictions**. A report title alone does not prove controls inside the product in use.

**Evidence expiration differs from contract expiration.** An engagement with 2 years left on its contract may have an outdated evidence report requiring immediate renewal. Likewise, auto-renewal of a contract does not auto-renew a risk assessment decision.

## 13. Lifecycle and statuses: from discovery to closure

A status model must prevent marking a vendor `terminated` while tokens, data, and access rights persist.

| Status | Typical condition | Accountable party |
|---|---|---|
| `discovered` | Signal exists, service/scope unverified | Discovery team with unit owner |
| `proposed` | Usage requested, preliminary owner and purpose | Business owner |
| `under_review` | Risk, contract, data, and technical evaluation underway | Security/Legal/Procurement per scope |
| `approved` | Deployment decision and usage conditions issued | Approving authority |
| `active` | In use; must carry an independent approval status | Business/Technical owner |
| `restricted` or `exception` | Operating within limits, with rationale, approval, and review date | Risk owner and approver |
| `suspended` | Access or service paused while addressing risk | Owner and operations team |
| `offboarding` | Usage halted, revocation checklist underway | Business/Technical owner |
| `closed` | Closure criteria met; records retained per policy | Business owner and control function |

In practice, separate at least two fields—**`usage_status`** and **`approval_status`**—instead of cramming everything into one string. For example, `active + review_overdue` is an actionable risk condition requiring alerts, not bad data to be deleted.

### 13.1. Offboarding criteria

A relationship should be considered closed from a control standpoint only when applicable items are verified:

1. Business units confirm usage has ceased or migration succeeded.
2. Applications, integrations, webhooks, tokens, SSO accounts, vendor privileges, and network access are revoked or modified within scope.
3. Data requiring transfer/recovery has been received and verified for completeness and usability.
4. Data deletion requests to the vendor and related parties are executed/recorded per terms, documenting limitations for backups or retention mandates.
5. Contracts, auto-renewals, payments, and licenses are settled on time.
6. BIA, CMDB, data flows, runbooks, and monitoring rules are updated to remove hidden dependencies.
7. Closure evidence includes owner, date, checklist, verification results, remaining exceptions, and post-check schedule if needed.

Do not delete inventory records to "clean up data" after offboarding. Historical records may be needed per policy to explain past decisions, incidents, costs, and obligations.

## 14. Quality controls: missing fields, duplicates, and stale data

An inventory requires operational data-validation rules:

| Rule | Check | Action on failure |
|---|---|---|
| Unique ID | No duplicate vendor/engagement keys | Block write or require resolution |
| Mandatory owner | Active engagement has a valid business owner | Open verification task, escalate if overdue |
| Defined scope | Purpose, data categories, and connected systems match risk | Hold in incomplete status / block further access per policy |
| Contract linkage | Engagements requiring contracts hold valid references | Assign to procurement/legal owner |
| Approval trace | Controlled active items link to corresponding approval decisions | Alert on out-of-process usage, assess risk |
| Evidence validity | Linked evidence has not passed its assessment window | Trigger review, do not auto-mark compliant |
| Review dates | Has `last_verified` and `next_review` | Route to review queue |
| Technical access match | Inventory matches SSO/OAuth/IAM/VPN lists | Update integrations, revoke excess privileges |
| Duplicate entities | Variant spellings for same legal entity/service | Manual reconciliation, merge with history |
| Historical trace | Changes to risk, owner, or status have an audit trail | Log control finding and remediate |

For missing data, use **explicit null values or clear `unknown` states**. Never default `data_classification = public` simply because information is missing; assuming non-sensitive data leads to under-assessing risk.

### 14.1. Managing duplicates

Name similarity does not imply duplicate relationships: one company may have multiple legal entities and services. Conversely, two brand names may belong to the same legal entity or corporate group.

Safe merging practices:

- Preserve original IDs as **alias/merge history**, never breaking links to contracts and assessments.
- Verify legal entities against approved sources, not fuzzy name matching alone.
- Merge only the **vendor entity** when evidence suffices; keep distinct-scope engagements separate.
- Review impacts on contracts, invoices, security evidence, incident history, and dashboards before changing IDs.

## 15. Structured inventory record template

The example below is an **illustrative YAML data model**, not a live configuration for a specific GRC, CMDB, or procurement application. Names, dates, IDs, and statuses are fictional.

```yaml
vendor:
  vendor_id: VND-0042
  display_name: "Example Support Service"
  legal_entity_name: "Example Support Services Ltd."
  entity_verified_at: "2026-10-20"
  alias_names:
    - "Support Example"
  registry_source: "procurement-approved-record"

service:
  service_id: SVC-0130
  vendor_id: VND-0042
  service_name: "Customer Support SaaS"
  service_category: "customer_operations"

engagement:
  engagement_id: ENG-0126
  service_id: SVC-0130
  business_owner: customer-operations
  technical_owner: integration-platform
  security_reviewer: security-assurance
  service_purpose: "Manage customer support tickets"
  usage_status: active
  approval_status: approved
  deployment_environment: production
  supported_business_processes:
    - "Customer complaint handling"
  criticality: high
  inherent_risk_tier: high
  residual_risk_status: review_complete_with_conditions
  last_verified_at: "2026-11-20"
  next_review_at: "2027-02-20"
  verified_by: customer-operations-owner

data_and_access:
  data_categories:
    - "customer identifiers"
    - "support case messages"
  classification: confidential
  processing_purpose: "Support case resolution"
  processing_regions:
    - "Region stated in approved contract"
  connected_systems:
    - integration-ref-0091
  access_types:
    - "scoped service API"
    - "SSO for staff"
  integration_owner: integration-platform
  secret_reference: "secret-manager-item-id-only"

agreements:
  contract_refs:
    - CTR-2026-018
  security_terms_ref: "CTR-2026-018-SEC"
  data_processing_terms_ref: "CTR-2026-018-DP"
  incident_contact_ref: "approved-vendor-contact-record"
  next_renewal_review_at: "2027-05-15"

assessment_and_assurance:
  last_assessment_id: TPRM-2026-042
  evidence_refs:
    - evidence-id-109
    - evidence-id-110
  evidence_review_due_at: "2027-02-20"
  open_findings:
    - finding-id-027
  exception_refs: []
  review_status: "conditions_monitored"

offboarding:
  plan_ref: "EXIT-ENG-0126"
  data_return_format_defined: true
  access_revocation_owner: integration-platform

record_provenance:
  created_from: "purchase_request PR-2026-0150"
  last_reconciled_sources:
    - procurement
    - idp_sso
    - api_integration_register
  history_ref: "inventory-audit-ENG-0126"
```

In real deployments, verify `processing_regions` against appropriate documentation or configurations; do not rely on a generic string as proof of data location. References to contracts, reports, and secret managers must enforce **role-based access control**.

The value `review_complete_with_conditions` indicates conditions remain monitored, not that all requirements are satisfied. Each finding requires an owner, due date, impact rating, and retest result.

## 16. Example inventory table for review

The vendors below are entirely fictional:

| Vendor / service | Business function | Data / permissions | Inherent level | Status and next action |
|---|---|---|---|---|
| **A / Cloud Hosting** | Order app infrastructure | Stores production data, role-based cloud rights | High | Active + approved; review DR and subprocessors |
| **B / Customer Support SaaS** | Handles customer feedback | Customer data, SSO and API | High | Active + conditionally approved; review finding by due date |
| **C / Survey Tool** | Internal surveys | Limited employee info | Medium | Discovered via SSO, insufficient approval evidence |
| **D / Marketing Images** | Stores public ad assets | Public files, no privileged integration | Low | Active; periodic owner attestation |
| **E / Legacy Analytics** | Old product usage analytics | API tokens potentially still active | Medium | Offboarding; verify token revocation and data handling |

A quick-glance table aids triage only. Every row must link to **IDs and detailed records** identifying the exact legal entity, evidence, contracts, dependencies, and change history. If Vendor A has three distinct engagements, summary views must allow drilling down per engagement rather than masking risk under one label.

## 17. Governance and division of responsibilities

Inventories usually fail because **no one owns the record** or teams assume another group updated it. Define who is accountable for each type of data.

| Role | Inventory responsibilities |
|---|---|
| **Business owner** | Declares purpose, criticality, impact, usage status, and renewal/exit needs |
| **Procurement / Vendor management** | Reconciles legal entities, commercial contracts, renewal dates, and procured vendor lists |
| **Legal / Privacy / Compliance** | Identifies applicable obligations, data clauses, notification rights/duties, and scoped processing locations |
| **Security / Third-party risk** | Defines risk-tiering rules, due diligence, evidence, findings, exceptions, and assessment schedules |
| **IT / IAM / Integration owner** | Confirms connected services, privileges, SSO, APIs, CMDB, dependencies, and offboarding revocation |
| **Finance** | Detects paid relationships absent from inventory and confirms billing termination |
| **BCM / Resilience owner** | Evaluates criticality, concentration, and alternatives per BIA/DR |
| **Internal assurance / Audit** | Audits design, completeness, accuracy, control operation, and finding remediation |

Assign an **enterprise data-model owner** to designate the source of truth per field, resolve conflicts, check data quality, and publish metrics. Individual owners may change over time, so handoff workflows must prevent orphaned records upon staff turnover.

### 17.1. Access control and protecting the inventory itself

A vendor inventory can contain sensitive details: dependency maps, privileged access, data locations, incident contacts, contract terms, and unpatched weaknesses. Apply:

- Role-based read/write permissions; contracts and sensitive evidence may live in segregated repositories.
- Audit trails for record creation/edits/deletion, risk-level changes, approval status transitions, and exception approvals.
- Approval gates for sensitive edits such as downgrading risk, flipping `unapproved` to `approved`, closing findings, or altering review dates.
- Backups and export capability in case primary GRC/SSO platforms are unavailable during incident response/DR.
- Historical retention aligned with practical needs; control deletion of records containing personal data.

Never place passwords, tokens, or secrets in note fields for "convenience". When lookup is needed, store only a reference to an access-controlled secret management system.

## 18. Triggers to update when systems and relationships change

Beyond scheduled reviews, update the inventory on **triggering events**:

- New procurement requests, contracts, POs, renewals, or auto-renewal cancellations.
- New SSO/OAuth integrations, APIs, webhooks, privileged accounts, or network connections.
- Transferring new data to a vendor or changing data classification, volume, or processing purpose.
- Onboarding a new critical business process onto an existing service.
- Vendor legal entity changes, acquisitions, platform migrations, or region/critical subprocessor changes.
- Security incidents, availability outages, critical findings, or invalidated control evidence.
- Changes to contracts, SLAs, DR requirements, audit rights, or data-processing procedures.
- Offboarding, account revocation, business owner transitions, or unpaid vendors whose integrations remain live.

Each trigger must define **event source, recipient, update SLA, priority, and completion evidence**. For example, adding a new OAuth integration can generate a discovery record requiring the owner to verify scopes. If it grants read access to confidential data, policy may trigger a review before production access is enabled.

## 19. Testing the vendor inventory: beyond counting rows

An effective inventory test must examine **completeness**, **accuracy**, **freshness**, and **decision readiness**.

| Test | Input data or action | Expected result |
|---|---|---|
| **Procurement-to-inventory** | Sample recent in-scope POs/contracts | Corresponding vendor/engagement, owner, and appropriate assessment status exist |
| **Inventory-to-procurement** | Sample active vendors with contracts | Linked to accurate legal entity, contract/ref, and term |
| **SSO-to-inventory** | Sample SSO-integrated SaaS and OAuth scopes | Engagement and access owner exist, or an open discovery case exists |
| **Cloud-to-inventory** | Sample IAM third-party roles, marketplace subscriptions | Linked record or documented exception exists |
| **Data-flow-to-inventory** | Sample systems exporting customer data externally | Recipient, purpose, owner, classification, and evidence are identified |
| **Owner completeness** | Filter active engagements missing valid owners | Flagged with assigned remediation owner |
| **Evidence expiration** | An assessment report reaches review due date | Review task created; status does not auto-default to compliant |
| **Vendor merge** | Two brands under one legal entity operating two distinct services | Separate service/engagement records, aliases, and history preserved |
| **Fourth-party change** | Vendor notifies of a new critical data processor | Triggers scope, obligation, and risk review |
| **Offboarding** | Contract ended while tokens/APIs and data persist | Cannot be marked complete; spawns revocation finding/task |
| **Incident scope lookup** | Query all vendors with production access or high-classification data | List and accountable owners retrieved within target timeframe |
| **Unknown vendor** | SaaS detected via proxy lacking a contract | Logged as unverified discovery, never marked approved |

Retain test artifacts containing **scope, test data or samples, source snapshots, expected conditions, actual results, tester, UTC timestamp, and discrepancy logs**. Use synthetic or authorized data; avoid dumping full access logs or sensitive contracts into test workpapers.

### 19.1. Bidirectional reconciliation and coverage metrics

Suppose **120 confirmed in-scope relationships** exist across selected reconciliation sources, and **108 relationships** have inventory records and sufficient identifying links. **Observed coverage across this reconciliation scope** is:

\[
\mathrm{Coverage_{observed}} = \frac{108}{120} \times 100\% = 90\%
\]

State explicitly **where the denominator comes from**. If 120 reflects only invoiced vendors, 90% cannot be claimed as coverage of all SaaS or third parties actually in use. Unobserved channels, shadow IT, and free services can still leave gaps.

Likewise, if 10 potential duplicates appear, distinguish **duplicate legal entities** from **valid separate engagements** before flagging them as errors.

## 20. Inventory operational metrics

| Metric | Governance value |
|---|---|
| **Observed coverage by source** | Percentage of relationships from procurement, SSO, IAM, CMDB, etc., having inventory or verification cases |
| **Active engagements without owner** | Identifies unaccountable relationships |
| **Unapproved active engagements** | Services in active use lacking completed approval or exceptions |
| **Data/access mapping completeness** | Records containing required data classes, systems, scopes, and integration owners |
| **Stale / overdue review rate** | Records past due for verification or risk-based review |
| **Evidence expiry backlog** | Evidence past assessment validity not yet replaced or re-reviewed |
| **Open critical findings by vendor** | High-impact findings neither remediated nor formally risk-accepted |
| **Fourth-party dependency coverage** | Critical relationships having required downstream dependency lists |
| **Offboarding completion time** | Time from termination decision to complete closure of access, data, and contracts |
| **Discovery-to-registration delay** | Lag from discovery signal to documented record and owner |
| **Change-to-update delay** | Time from system/contract change to inventory update |
| **Owner attestation completion** | Percentage of owners confirming record accuracy within the review cycle |

Avoid mechanical KPIs like "fewer vendors is better" or "fewer findings is better". Declining vendor counts can indicate blind spots; declining findings can stem from lowered standards, premature closures, or skipped assessments. Quality must be viewed alongside **coverage, source data, test results, and open gaps**.

Metrics should be segmented by risk tier and business unit. A high-risk vendor missing an owner requires immediate action, whereas a low-impact vendor awaiting legal entity name confirmation can follow standard scheduling.

## 21. How inventory supports incident response and continuity

During a suspected data breach at a vendor, responders must quickly determine:

- Which services use the vendor; which legal entity/contacts apply?
- Which systems, tenants, accounts, or APIs are connected?
- What data types are sent or accessible; are there downstream dependencies?
- Which business and technical owners have authority to assess impact and revoke access?
- What are the incident notification terms, liability scope, and evidence-request channels?
- Which processes will halt if the vendor must be disconnected; do workarounds exist?
- What prior logs, review results, security findings, or commitments were recorded?

An up-to-date inventory supports **initial impact assessment** and rapid coordination. However, inventory does not replace incident investigation: records must be verified against **telemetry, live IAM configurations, current data flows, and vendor updates**, as real-world scope may have drifted.

In business continuity, inventory paired with BIA reveals **single points of failure**, such as an identity provider serving multiple critical applications. In disaster recovery, region details, contacts, data recovery requirements, and failover conditions help DR teams design realistic test scenarios.

## 22. Third-party assurance evidence derived from the vendor inventory

To prove the control operates effectively, use this matrix:

| Assurance objective | Design control | Operational evidence |
|---|---|---|
| No in-scope relationships missed | Scoping policy and multi-source discovery | Source snapshots, reconciliation logs, discrepancy resolution cases |
| Relationships have accountable owners | Mandatory owner and handoff workflow | Inventory exports, orphan lists, owner confirmations |
| High-risk relationships appropriately assessed | Risk-tier policy and onboarding gates | Assessment IDs, evidence, decisions/approvals |
| Data/permissions are governed | Data flow schema, IAM integration, reviews | Linked data inventory, SSO/IAM exports, scope verification results |
| Vendor changes are detected | Triggers from contracts, integrations, incidents, and dependencies | Change events, review tasks, resolution records |
| Security evidence remains valid | Review schedule, validity/scope checks | Dated evidence with scope, owner, and review records |
| Exceptions are governed | Time-bound accept/compensate workflow | Risk acceptance IDs, approvers, expirations, compensating controls, retests |
| Termination leaves no uncontrolled access/data | Per-engagement offboarding checklist | SSO/API revocation logs, data confirmations, contract closure records |
| Inventory works during IR/DR | Incident scope queries, BIA, dependencies | Lookup drill results, timelines, responder feedback |

Establish a **minimum evidence package** for an assessment cycle:

1. Versioned inventory policy: scope, risk-tier criteria, roles, reconciliation cadence, and completion criteria.
2. Timestamped inventory snapshot, source filters, and data quality metrics.
3. List of reconciled discovery sources, discrepancy logs, and closure results per discrepancy.
4. Sample vendor/engagement records with contracts, data flows, permissions, assessments, and approvals.
5. Log of material changes, findings/exceptions, and remediation or retest evidence.
6. Test results for onboarding, scope changes, expiration, incident lookups, and offboarding.

**Design evidence** shows the organization established rules; **operational evidence** shows those rules are actually applied to existing vendors. A purely self-reported inventory lacking reconciliation against independent sources may be insufficient to substantiate coverage.

## 23. Case study: discovering an unregistered SaaS

Suppose security discovers via SSO logs that a team has been using **Survey Tool C** for three months. Procurement has no PO, yet an API integration shows the service receives employee identifiers and survey responses. No corresponding inventory record exists.

Handling workflow:

1. **Log signal:** record discovery ID, SSO/API source, observation timestamp, and confidence; do not treat this automatically as a confirmed data breach.
2. **Identify business owner:** ask which team uses the service, for what purpose, scale, data types, and which accounts hold configuration rights.
3. **Verify data flow:** check actual exchanged data, OAuth/API permissions, processing regions from authoritative sources, account scope, and known dependencies.
4. **Create vendor/service/engagement:** assign IDs, status `active + review_pending`, owner, and out-of-process remediation ticket.
5. **Classify risk:** evaluate employee data impact, access rights, criticality, contractual requirements, and alternatives.
6. **Authorized decision:** if continuing use, execute due diligence, terms, and access limits; if discontinuing, plan data migration and access revocation.
7. **Reconcile and close gap:** update linked sources, store approval or offboarding results, and verify permissions actually changed.
8. **Preventive improvement:** investigate why procurement missed it, whether SaaS intake channels are clear, and whether alerts on new integrations function properly.

Simply adding a row "Survey Tool C" to a spreadsheet does not solve the issue. A satisfactory outcome must demonstrate **context, decision, data/access controls, and reconciliation evidence**.

## 24. Common design pitfalls

| Mistake | Consequence | Remedy |
|---|---|---|
| Sourcing vendors only from invoice lists | Misses free SaaS, ad-hoc integrations, third-party APIs | Reconcile procurement with SSO, IAM, CMDB, data flows, and business owners |
| Assigning one risk score per vendor | Ignores distinct services/engagements with different data and permissions | Separate vendor, service, and engagement |
| Confusing `active` with `approved` | Unapproved shadow services treated as compliant | Track usage and approval independently |
| Using vendor names as keys | Broken links on rebranding or mergers | Stable IDs, aliases, and history |
| Not verifying owners | Nobody receives alerts, reviews, or offboarding tasks | Owner attestations and escalation on blanks |
| Storing contracts without integrations | Unknown which tokens or production privileges to revoke | Link IAM, SSO, APIs, CMDB, and technical owners |
| Treating missing data as non-sensitive | Risk underestimated | Use `unknown` status and verification tasks |
| Treating a certificate as proof for all services | Wrong conclusions on scope, period, and legal entity | Verify scope, assessment window, gaps, and validity dates |
| Ignoring critical fourth parties | Hidden concentration dependencies and impact paths | Record subcontractors/dependencies per risk tier |
| Failing to update after data changes | Risk tier fails to reflect new scope | Triggers from data flow, access, and business changes |
| Marking `closed` immediately at contract end | Tokens, data, integrations, or billing remain live | Evidence-backed offboarding checklist |
| Deleting historical records to shrink vendor counts | Loss of audit trail and historical forensics | Archive per appropriate retention policy |
| Using high dashboard percentages as proof of total safety | Denominator may omit sources or misclassify data | Disclose denominators, limitations, and independent sample audits |

## 25. Hands-on exercise: third-party inventory for a learning platform

A fictional organization operates an online learning platform with these components: cloud storage for course content, email notification service, learning-behavior analytics service, payment gateway, and customer support provider. Some integrations have formal contracts; a new analytics tool is on a trial without a PO.

Complete the following:

1. **Design scope:** define which relationships must enter the inventory, inclusion/exclusion criteria, and rationale. Distinguish vendor, service, engagement, contract, and integration.
2. **Build sample inventory:** for each engagement, record ID, owner, purpose, data/permissions, linked systems, usage/approval statuses, inherent risk level, and discovery source.
3. **Data map:** diagram flows from the learning platform to email, analytics, payments, and support; specify which learner data is shared and why.
4. **Discovery:** name at least four independent sources (procurement, IAM/SSO, cloud logs, data inventory, etc.) and describe how to verify the trial analytics tool.
5. **Classification:** propose criticality/risk tiers for each engagement, explaining how an admin privilege or sensitive data elevates risk.
6. **Fourth party:** identify one potential dependency capable of causing widespread disruption; describe how to verify it before recording.
7. **Evidence:** list evidence needed to approve the payment engagement versus a public-data read-only engagement; explain why depth differs.
8. **Change scenario:** the analytics tool receives new permission to export learner email lists. Identify which inventory fields, risk assessments, contracts, and checks must be updated.
9. **Offboarding:** the trial analytics tool is canceled. Write a checklist to revoke tokens, check exported/shared data, cancel renewal, update CMDB, and confirm accountable owners.
10. **Assurance test:** pick one active integration and one invoiced service, perform bidirectional reconciliation, and design how to report remaining findings.

**Passing criteria:** every key conclusion cites a data source, accountable owner, and status; never equate "discovered" with "approved"; impact paths to data, access, contracts, and response workflows are queryable; unknowns are explicitly recorded for follow-up.

## 26. Key takeaways

**A vendor inventory is a verifiable map of third-party relationships and dependencies**, encompassing approved vendors, out-of-process usage, relationships under review, and terminating services. Its data foundation should reflect:

**Vendor/legal entity → service → engagement/owner → systems and data → access privileges/dependencies → risk level → contracts, assessments, and evidence → changes, renewals, and offboarding.**

Within **SECURITY_SECURITY_ASSURANCE**, vendor inventory quality defines the scope of many subsequent assurance activities. Only when the inventory is **discovered from multiple sources, assigned owners, context-rich, updated on changes, and backed by reconciliation evidence** does an organization have a credible basis to assert that in-scope third-party relationships are governed and remaining gaps are being addressed.
