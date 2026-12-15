# Third-party risk: Managing third-party risk with verifiable evidence

## Learning objectives

After this lesson, learners can:

1. Explain **third-party risk**, distinguish direct supplier risk from **fourth-party/nth-party** risk, and identify trust boundaries and affected assets.
2. Build a third-party inventory, classify partnership criticality, and identify risk scenarios across security, privacy, availability, supply chain, and compliance.
3. Assess **inherent risk** and **residual risk** using consistent criteria, distinguishing assumptions, evidence-based evaluations, and risk acceptance decisions.
4. Collect, examine, and interpret evidence from questionnaires, SOC 2 reports, ISO/IEC 27001 certifications, pentest reports, architecture diagrams, contracts, configurations, and test results.
5. Select security controls on both the customer and vendor sides: access control, data protection, monitoring, contract clauses, incident response, resilience, and relationship termination.
6. Organize a continuous assurance lifecycle from selection, onboarding, operations, and reassessment to offboarding, with the chain **claim → control → test → evidence → finding → decision → retest**.

## 1. What is third-party risk?

**Third-party risk** is the risk arising when an organization depends on an external legal entity, product, service, or activity provided outside the organization. This dependency can impact **data confidentiality, integrity, availability, privacy, operations, legal standing, reputation, and the ability to achieve business objectives**.

For example: a sales system using a payment provider, SaaS email service, source code repository, open-source libraries, cloud provider, support tool with production access, or a data-processing firm. These parties expand the **attack surface** and affect the organization's ability to maintain control.

In the **SECURITY_SECURITY_ASSURANCE** module, third-party assurance is an evidence-based approach to evaluating that risks from external dependencies are appropriately managed: from risk analysis, defining requirements and controls, pre-engagement due diligence, monitoring, and auditing to finding remediation and reassessment when conditions change.

A claim that "the vendor is secure because they hold a certification" is too broad. A more verifiable claim is:

> Vendor A receives only classified and authorized data, integration accounts are scoped to least privilege, relevant controls fall within the scope of valid evidence, incidents are notified as committed, and access revocation/data deletion capabilities have been tested.

### 1.1. Third-party, fourth-party, and nth-party

| Term | Relationship | Example |
|---|---|---|
| **First party** | The organization assessing risk to its own systems and operations. | An enterprise operating an ordering portal. |
| **Second party** | Depending on the domain, may be a customer or partner in a direct relationship; this term is not universal in TPRM. | A customer signing a contract with the enterprise. |
| **Third party** | External vendor/partner having a direct relationship with the organization. | Customer support SaaS, MSP, cloud provider. |
| **Fourth party** | A party used by the third party to deliver services to the organization. | SaaS A hosting its infrastructure on cloud B. |
| **Nth party** | Deeper dependencies in the supply chain, which may not be directly managed by the customer. | Cloud B using another DNS/CDN/infrastructure provider. |

The numbering is **from the perspective of the assessing organization**, not a fixed attribute of a company. A provider can be a third party to one organization and a fourth party to another.

Not every open-source library should be equated with a contracted "vendor". Open-source software dependencies belong to **software supply-chain risk** and require controls such as inventory/SBOM, provenance, vulnerability management, license review, and update mechanisms. In some cases, they also fall within a broader external dependency governance scope.

### 1.2. Transferring operations does not eliminate responsibility

When using a cloud or SaaS provider, an organization may transfer part of **operational execution**, but it remains responsible for data, access permissions, integration configuration, contract governance, legal requirements, and residual risk within its scope of responsibility.

For example, a SaaS provider's capability to encrypt data within its system does not replace the customer's obligation to configure SSO/MFA, account permissions, upload content restrictions, retention policies, and API token controls if those areas fall under customer responsibility.

## 2. From business dependencies to trust boundaries

### 2.1. Start with a map of data flows and permissions

Before sending a questionnaire, you must understand **what the vendor actually does**:

- Which services depend on them? Are they part of a critical transaction path?
- What data do they process, store, view, or transmit? Does the data contain customer information, HR records, trade secrets, API keys, or payment metadata?
- Can they access production, source code, CI/CD, endpoints, internal networks, cloud accounts, or identity management systems?
- Do they connect via API, OAuth, VPN, agent, webhook, SDK, browser, or direct administrative access?
- In which regions do they store data, which subcontractors/subprocessors do they engage, and where can data be transferred?
- If the vendor suffers an outage or compromise, which functions are affected and for how long?
- How can the organization revoke access, switch vendors, export data, and continue operations?

Sample diagram:

~~~mermaid
flowchart LR
    USER["Customer"] --> APP["Order API"]
    APP --> DB["Internal Database"]
    APP --> V["Event Analytics SaaS"]
    V --> CLOUD["SaaS Cloud Infrastructure"]
    V --> SUB["Support Subcontractor"]
    IAM["Internal IdP / IAM"] --> APP
    IAM --> V
    OPS["Operations Team"] --> IAM
    V -.->|"API / webhook"| APP
~~~

Arrows illustrate dependencies or information flows that require assessment; they do not implicitly authorize bidirectional access. For each link, document **identity, data, permission type, protocol, frequency, encryption, logging, and owner**.

### 2.2. Risk categories to identify

| Category | Example scenario | Asset/impact |
|---|---|---|
| **Data confidentiality/privacy** | Customer data leaked from SaaS or a subcontractor. | Personal data, trade secrets, data protection obligations. |
| **Identity/access** | Vendor account holds uncontrolled production admin privileges. | Privilege escalation, lateral movement, and loss of audit trail. |
| **Integrity/supply chain** | Malicious code injected into an SDK or agent update. | Altered functionality, unauthorized access, arbitrary code execution in the application. |
| **Availability/concentration** | A single provider outage takes down multiple services. | Disruption to revenue, supply chain, and customers. |
| **Cyber incident response** | Vendor detects a breach but delays notification; logs are missing for investigation. | Prolonged detection, containment, and notification timelines. |
| **Fourth-party** | Vendor's backup/hosting subcontractor loses access or availability. | Slow recovery, unintended data flows. |
| **Compliance/contractual** | Data processed in unauthorized locations or for unapproved purposes. | Breach of policy, contract, or applicable regulations. |
| **Financial/strategic** | Vendor goes out of business, changes terms, or sharply raises prices. | Vendor lock-in, difficult migration, loss of service. |
| **Operational change** | Vendor changes endpoints, schemas, or security configurations, breaking integrations. | Data corruption, outages, loss of telemetry and auditability. |

These items must be tied to **specific threat scenarios**, rather than merely checking a box marked "vendor security = medium".

## 3. Inventorying and tiering vendors

### 3.1. Minimum third-party inventory

Each relationship should have a stable identifier and governance metadata:

| Field | Example | Why it is needed |
|---|---|---|
| **vendor_id / legal_entity** | VEN-014, SaaS A Provider Corp. | Avoids confusing product names with the accountable legal entity. |
| **service/product** | Purchase analytics SaaS | Identifies the specific dependency in use. |
| **business_owner** | E-commerce group owner | Assigns accountability for risk evaluation and treatment. |
| **technical_owner** | Platform integration team | Responsible for tokens, logging, and control implementation. |
| **data_classification** | Internal / confidential / sensitive | Establishes breach impact levels. |
| **access_scope** | Read-only event API; no admin | Used to assess attack paths. |
| **criticality** | High | Determines priority and review cadence. |
| **service_dependencies** | checkout analytics; reporting | Shows cascading impact during service loss. |
| **subprocessors** | Cloud provider B, email provider C | Tracks fourth parties. |
| **contract/renewal** | Contract link, renewal date | Schedules clause updates and contract exit. |
| **latest_assessment / next_review** | Date, verdict, deadline | Prevents stale or expired evidence. |
| **residual_risk / exceptions** | Medium; EXC-009 | Traces decisions and owners. |
| **offboarding_status** | Active / retiring / terminated | Ensures access revocation and data deletion. |

The vendor inventory must be reconciled against reality: procurement/accounts payable records, SSO apps, OAuth grants, DNS/API keys, installed agents, cloud marketplaces, and source repositories. A "shadow SaaS" signed up directly by users may not appear in procurement systems while still processing sensitive data.

### 3.2. Tiering by impact

Assessment tiers should be based on **exposure and consequence**, not contract value alone.

| Illustrative tier | Criteria | Recommended assurance level |
|---|---|---|
| **Critical** | Vendor sits on a critical transaction path, processes highly sensitive data, or has control over critical production systems. | Deep due diligence, scoped evidence verification, architecture/contract review, scenario testing, continuous monitoring. |
| **High** | Accesses confidential data, broad integrations, or significantly impacts operations. | Assessment of key controls, independent evidence, and periodic/trigger-based reviews. |
| **Medium** | Limited privileges, lower-sensitivity data, viable alternatives exist. | Focused questionnaire and appropriate evidence, tracking major changes. |
| **Low** | No sensitive data processing, low access privileges, easily replaceable. | Inventory tracking, minimal approval, and verification of relevant commitments. |

The table above is solely an **internal policy example**. A vendor with a small invoice that holds a service-account token capable of modifying production can represent **Critical** risk. Tiers must be updated if a product adds AI features, expands OAuth permissions, changes subcontractors, or collects additional data.

## 4. Assessing inherent risk, controls, and residual risk

### 4.1. What is inherent risk?

**Inherent risk** is the risk level of an activity before considering the effectiveness of mitigating controls currently in place. It helps determine the required depth of due diligence.

**Residual risk** is the risk remaining after accounting for controls with verified effectiveness, along with the limitations of that evidence.

A vendor's self-reported score must not be used directly to determine residual risk: unverified controls or controls applied outside the in-scope usage may fail to reduce actual risk.

### 4.2. An illustrative scoring method

An organization may use **Likelihood (L)** and **Impact (I)** scales from 1 to 5, with predefined definitions. The priority score **R = L × I** is a **ranking heuristic**, not an empirically measured probability or monetary loss figure.

Example:

| Scenario | L (1–5) | I (1–5) | Inherent score | Controls and evaluation |
|---|---:|---:|---:|---|
| Vendor API token is leaked and used to read sensitive data. | 4 | 5 | 20 | Minimal read-only scope, rotation, logging, and alert test. |
| 6-hour vendor outage halts reporting. | 3 | 3 | 9 | Queue/replay, internal cache, and temporary fallback plan. |
| Subcontractor accesses data for unauthorized purposes. | 3 | 4 | 12 | Data minimization on egress, subprocessor approval, contract, and audit. |
| SDK change causes calculation errors in the application. | 3 | 4 | 12 | Version/digest pinning, code review, testing, and rollback. |

After verification, the owner may reduce L or I according to predefined criteria; **scores must not be automatically deducted** just because a vendor answered "Yes" on a questionnaire. For high-impact risks, present both **severity and evidence confidence**, not just a single composite number.

### 4.3. What should a risk register record?

A minimum risk record includes:

- ID, vendor/service, affected assets and business processes.
- Threat scenario and **preconditions**, exposure points, trust boundaries.
- Inherent likelihood/impact, rationale, and level of uncertainty.
- Vendor-side controls, customer-side controls, evidence, and effectiveness.
- Residual risk, acceptability against risk appetite, and approving authority.
- Gaps, remediation actions, owner, deadline, and reassessment triggers.
- Data/activities outside evidence scope, exceptions, and expiration dates.

Example of a clear entry: "VEN-014 holds an OAuth scope to read all production customer records despite needing only PII-stripped purchase events. Inherent risk High; remediation is to reduce scope and route events through a data-stripping proxy; lower residual risk only after negative access testing and log inspection."

## 5. Due diligence: evaluating evidence instead of just answers

**Vendor due diligence** should be tailored to tier, data types, permissions, and threat model. The objective is to determine whether controls are effective for the **actual service, legal entity, location, and timeframe the organization uses**.

### 5.1. Common sources of evidence

| Evidence type | What it helps assess | What it does not prove on its own |
|---|---|---|
| **Security questionnaire** | Vendor's description of policies, controls, responsibilities, architecture, and processes. | That controls are enforced properly across all environments. |
| **SOC 2 Type 1 report** | Design of controls at a single point in time within the report's scope and criteria. | Continuous operating effectiveness over an extended period. |
| **SOC 2 Type 2 report** | Audit results for design and operating effectiveness of controls over the stated assessment period. | All products, all subprocessors, out-of-scope risks, or periods after the report window. |
| **ISO/IEC 27001 certification** | ISMS assessed/certified within a specific scope and cycle. | That every service/feature or all technical security controls have been tested. |
| **Penetration-test summary** | Testing of a defined technical scope at a specific time and under stated conditions, with findings/remediation. | Zero remaining vulnerabilities; security of untested features, tenants, or later releases. |
| **Architecture/data-flow diagram** | Understanding data storage/transit locations, boundaries, and trust assumptions. | That current runtime configuration always matches the diagram. |
| **Backup/DR exercise report** | Recovery capability tested under the conditions documented in the report. | Meeting all RTO/RPO targets under different scenarios or heavier load. |
| **Incident / vulnerability process evidence** | Detection, handling, and notification processes are actually executed. | That a future incident will definitely be detected or reported on time. |
| **Customer-side technical test** | Permissions and integration paths controlled by the customer function properly. | Internal vendor controls unobservable by the customer. |
| **Independent audit / artifact attestation** | Limited confirmation by an independent reviewer regarding an artifact/control. | Absolute assurance or coverage of every component. |

### 5.2. Reading SOC 2 reports and certifications within scope

When reviewing an assurance report, check:

1. **Legal entity, product, system, locations, and assessment period:** Does it cover the exact service being used?
2. **Criteria or control objectives:** Which criteria were tested; do they match confidentiality, availability, processing integrity, privacy, or your risk scenarios?
3. **Exceptions/findings:** What appeared, how did the vendor remediate them, and is there retest evidence?
4. **CUECs (complementary user entity controls):** Controls the customer must implement themselves, such as MFA, access control, storage configuration, or user access reviews.
5. **Subservice organizations:** Whether the carve-out or inclusive method is used in the report; are subcontractor controls excluded from the audit scope?
6. **Report period end date:** Is there an appropriate bridge letter/updated evidence covering the gap period? A bridge letter is a supplemental statement; it **does not replace a new audit**.
7. **Reliability and usage rights of the document:** Verify provenance, distribution restrictions, confidentiality, and contractual scope.

For ISO/IEC 27001 certification, verify the **ISMS scope, certified organization, locations, and validity period**; do not infer that certification covers every product of a corporate group. Holding a certification is useful information, but it must still be linked to the risk questions, controls, and evidence of the specific service.

### 5.3. A structured questionnaire

Questions must be specific and specify the expected type of evidence:

| Domain | Question | Expected evidence |
|---|---|---|
| **Governance** | Who owns the security program, and when are policies reviewed? | Policy excerpt, accountability, version, review date. |
| **Access** | How is employee/partner production access provisioned, logged, approved, and revoked? | Access procedure, MFA/JIT model, access-review sample. |
| **Data protection** | How is data encrypted, tenant-isolated, and deleted on schedule? | Data flow, encryption/retention design, deletion process. |
| **Secure development** | How are code review, dependency scanning, secret management, and release approvals enforced? | SDLC policy, CI/CD control evidence, or independent assessment. |
| **Vulnerability management** | How are vulnerabilities triaged and remediated by risk within defined timelines? | Process, sampled remediation records, exception process. |
| **Logging & detection** | Who monitors IAM/production and detects logging modifications? | Use-case list, log retention, monitoring test summary. |
| **Incident response** | When an incident affects customer data, who decides, how is notification sent, and within what timeframe? | IR plan, communication workflow, exercise results. |
| **BC/DR** | What RTO/RPO targets apply to critical services, and under what conditions was recovery tested? | DR contract, dated exercise report, failures/remediation. |
| **Subprocessor** | Which parties access data or support the service, and how are changes handled? | Subprocessor register, processing scope, notice process. |
| **Exit** | How can data be exported, access revoked, and deletion proven? | Exit procedure, format, deletion confirmation mechanism. |

A "Yes" answer is merely a **vendor assertion**. For critical risks, evidence and coverage assessment are required. If raw audit artifacts cannot be shared for confidentiality reasons, independent reports, redacted samples, limited walkthroughs, or customer-side tests may be used; explicitly record **assurance limitations**.

## 6. Measuring evidence quality

Evaluate evidence across independent dimensions:

| Dimension | Question | Example of deficiency |
|---|---|---|
| **Relevance** | Does the evidence relate to the exact control and risk scenario? | Providing a password policy when the risk is API token leakage. |
| **Scope** | Does it cover the right service, region, tenant, and environment? | Report covers product X, while the organization uses product Y. |
| **Recency** | Is the evidence still valid for the current point in time? | Old pentest performed before major new features were shipped. |
| **Independence** | Is it vendor self-reported or independently assessed? | All evidence consists solely of self-attestations. |
| **Completeness** | Does it include conditions, exceptions, results, and test dates? | Executive summary omits critical findings. |
| **Integrity/provenance** | Are the source, version, provider, and change controls known? | File received via email with unclear period or version. |
| **Testability** | Can it be linked to testing, customer controls, and pass criteria? | Marketing brochure promising "enterprise-grade security". |

Do not sum mechanical scores to replace expert judgment. Independent evidence may still be **out of scope**, whereas a customer-executed test can be very strong for validating a customer-owned control.

### 6.1. Claim → control → evidence

~~~mermaid
flowchart LR
    R["Risk / threat scenario"] --> CLAIM["Security claim"]
    CLAIM --> CTRL["Vendor + customer controls"]
    CTRL --> TEST["Assessment / test"]
    TEST --> EVID["Scoped and timestamped evidence"]
    EVID --> DEC{"Conclusion"}
    DEC -->|Pass| MON["Monitor changes"]
    DEC -->|Not met| FIX["Finding / remediation / exception"]
    FIX --> TEST
    MON --> R
~~~

Example:

**Claim:** "The analytics provider can only read authorized, classified purchase events and cannot read payment accounts or modify orders."

**Vendor control:** processes data strictly for contractual purposes, enforces tenant isolation, and restricts support staff privileges.

**Customer control:** event proxy stripping sensitive fields, read-only token, source allowlist, scoped credentials, logging, and alerting.

**Test:** compare output schemas; use the integration identity to attempt calling forbidden endpoints and confirm denial; inspect OAuth scopes, access logs, and token rotation.

**Evidence:** architecture diagram, contract, exported token configuration, test results, timestamps, reviewer decision. This evidence supports the claim within the **scope of the tested token and integration path**, without proving every internal vendor privilege.

## 7. Dividing controls between vendor and customer

A vendor may implement its own security controls, but the customer must still govern the service boundary.

### 7.1. Illustrative shared responsibility

| Risk/control | Typically vendor-owned | Typically customer-owned |
|---|---|---|
| SaaS runtime security | Platform hardening, patching, tenant isolation, internal monitoring. | Tenant configuration, authentication, user permissions, and API scopes. |
| Data protection | Service-level encryption/storage, support staff per agreement. | Selecting shared data, classification, data minimization, retention policy within configurable options. |
| Access management | Vendor employee/admin privileges. | SSO/MFA, user provisioning, access reviews, token lifecycle. |
| Network/integration | API endpoints, inbound service protection. | Egress allowlists, webhook verification, API gateway, traffic monitoring. |
| Incident response | Detection, containment within vendor systems, notification per agreement. | Impact assessment, containment within own systems, notifications per obligations, and coordination. |
| Backup/DR | Platform DR within contractual scope. | Supplemental data export/backup if needed, degraded mode operations, exit planning. |
| Subprocessor | Selection, due diligence, management of subcontractors. | Subprocessor change review per contract, data impact assessment. |

Actual responsibilities depend on the **service model and contract**, rather than this table serving as a legal default. For example, under IaaS, the customer typically owns much more OS, network, and application configuration than under SaaS.

### 7.2. Priority technical controls

- **Least privilege:** grant only minimal OAuth scopes, API roles, VPN routes, and service account permissions; separate test/prod.
- **Strong authentication:** SSO/MFA for users, mTLS or appropriate system-to-system authentication; secure secret management.
- **Short-lived access:** short-lived tokens/credentials or periodic rotation/revocation per platform capability; use JIT for privileged support if available.
- **Data minimization:** transmit only necessary data, apply appropriate pseudonymization/redaction, and avoid sending secrets or sensitive data to analytics.
- **Segmentation:** network, tenant, and egress isolation, API gateways, allowlists, and restricting operational paths that could bypass boundaries.
- **Monitoring:** audit logins, grants, token usage, exports, outbound data, and configuration changes.
- **Resilience:** timeouts, retries with backoff, circuit breakers, queues/deduplication, graceful degradation, and alternate providers when required by BIA.
- **Supply-chain integrity:** pin artifact digests/versions, provenance, signatures/checksums where supported, code review, and dependency update checks.
- **Revocation/exit:** verify the ability to delete accounts, revoke grants, block webhooks, and delete data within contractual scope.

A "configured" control must be verified in its running state. For example, if a token is declared read-only but live access testing shows it can still modify orders, the conclusion must be recorded as **FAIL**.

## 8. Contracts and security clauses

Technical controls cannot fully replace rights and obligations established in contracts. For critical vendors, collaboration is required across business owners, procurement, legal/privacy, security, and technical owners.

### 8.1. Contract topics typically requiring coverage

| Topic | What must be described | Related operational evidence |
|---|---|---|
| **Service/data scope** | Purpose, data categories, data subjects, systems, and usage rights. | Data flow, system inventory, data classification. |
| **Security baseline** | Requirements for access control, encryption, logging, secure development, support personnel. | Scoped control evidence. |
| **Incident notification** | Which events require notification, points of contact, content, channels, and agreed timelines. | Escalation test, contact list, incident exercise. |
| **Audit/assurance rights** | Rights to receive reports, clarify findings, conduct limited assessments, and handle exceptions. | Assurance package, corrective action log. |
| **Subprocessors** | Disclosure, change controls, flow-down obligations, and objection conditions. | Subprocessor register, notices, review decisions. |
| **Data location/transfer** | Processing/storage locations, data transfer conditions, and applicable requirements. | Region evidence, processor map, architecture. |
| **Retention/deletion** | Retention periods, export formats, backup deletion, and scheduled deletion confirmation. | Deletion procedure, exit-test/deletion evidence. |
| **Availability/DR** | Service levels, RTO/RPO scope where appropriate, dependencies, and outage notification procedures. | Status history, exercise report, outage response. |
| **Exit/transition support** | Transition support period, data portability, fees, and post-termination access. | Export test, migration/rollback plan. |
| **Change management** | Notification of major changes affecting architecture, permissions, data, or processing locations. | Change notices, impact review. |

Incident notification timelines and data processing obligations **do not have a single fixed number for every party**; they must be checked against data types, contracts, and actual applicable laws. Do not use training examples as legal advice.

### 8.2. Clauses are insufficient without enforceability

An agreement stating "the vendor will notify promptly upon an incident" is very difficult to audit without defining **incident types, triggers, channels, backup contacts, timelines, and required information**. For critical services, test emergency contacts and verify that on-call personnel can receive, assess, and act.

Similarly, a clause to "delete all data upon termination" must clarify **whether backups are included, timelines, mandatory exceptions, confirmation methods, and revocation of integration accounts**.

## 9. Fourth-party and concentration risk

### 9.1. Vendor risk cannot be managed by vendor name alone

A SaaS may rely on cloud hosting, DNS, CDN, IdP, message delivery, analytics processors, support contractors, and numerous libraries. These dependencies can create a **common-mode failure** when multiple seemingly independent vendors share the same infrastructure provider.

For example, an organization uses three different SaaS services, yet all three host their data planes in the same cloud provider/region. "Vendor diversification" may not reduce region-outage risk.

Analyze the following:

1. Which subcontractors does the vendor directly rely on for critical data and functions?
2. Which parties have **data access**, administrative privileges, or encryption keys?
3. In which countries/regions do these parties operate, and what are their retention and change terms?
4. Do they share the same IdP, cloud, DNS, KMS, payment rail, or network provider?
5. Are alternatives, failover, queue/replay, data portability, or degraded modes available?
6. Is the vendor obligated to report material changes and control subprocessor risks?

### 9.2. Fourth-party visibility has limits

Customers usually lack direct audit rights over every nth-party. Therefore, layered evidence can be used:

- Subprocessor list and description of data processing purposes.
- Contractual clauses requiring the vendor to enforce appropriate security controls and obligations on subprocessors.
- Independent reports describing the system and how subservice organizations are evaluated.
- Resilience/alternative testing for critical dependencies.
- Notification mechanisms for subprocessor changes, timing, and customer impact assessment workflows.

If necessary visibility is lacking, document **uncertainty** and residual risk rather than assuming "the vendor audited the subprocessor so everything passes".

## 10. From onboarding to continuous monitoring

### 10.1. TPRM lifecycle

~~~mermaid
flowchart LR
    A["Discover / Inventory"] --> B["Tier + Inherent risk"]
    B --> C["Due diligence + evidence review"]
    C --> D["Controls + contract + decision"]
    D --> E["Onboard / limited access"]
    E --> F["Monitor + reassess"]
    F --> G["Finding + remediation / exception"]
    G --> F
    F --> H["Renew / change / exit"]
    H --> I["Revoke, export, delete, verify"]
~~~

Each step requires an owner and exit criteria, especially for High/Critical relationships.

**Discovery:** vendors are identified through procurement, SSO, cloud, endpoint agents, API integrations, and expenses.

**Inherent risk:** identify data types, privileges, criticality, fourth parties, and attack scenarios.

**Due diligence:** verify assertions against evidence, documenting scope, expiration, and gaps.

**Decision:** approve, conditionally approve, require remediation before onboarding, or reject per governance authority.

**Onboarding:** implement integration configuration, access controls, logging, contracts, and technical security validation.

**Monitoring:** track permission changes, incidents, risk signals, evidence expiration, and events that could alter the tier.

**Renewal/exit:** reassess upon renewal, feature changes, data changes, or termination; verify access revocation and data handling.

### 10.2. Reassessment triggers

Assessments should not rely solely on an annual schedule. Reassess whenever material changes occur:

- The vendor experiences a security incident or impactful outage.
- The vendor adds a subprocessor, changes data storage/processing locations, or amends terms.
- The product introduces new features, especially data access, AI processing, agents, or new permissions.
- The business expands data scope, adds tenants, or increases integration privileges.
- Certifications, SOC 2 reports, or pentests fall outside a valid timeframe.
- The third party is acquired, changes governance leadership, restructures, or changes service ownership.
- Contract renewal, SLA/RTO/RPO changes, or exit planning.
- Audits uncover gaps, customer-side controls change, or anomalous logs/token usage appear.

### 10.3. Monitoring is more than reading vendor news

Monitor signals within the **scope the organization can observe and act upon**:

| Signal | Source | Action |
|---|---|---|
| OAuth scope/service account privileges increased. | IdP/SSO, API gateway, IAM audit. | Review approver, test least privilege, downgrade if unauthorized. |
| Vendor token used from unusual source or time. | API audit, proxy, service logs. | Triage, revoke/rotate when justified, inspect accessed data. |
| Sudden spike in data volume sent to SaaS. | Egress/DLP, data pipeline metrics. | Identify schema/PII, owner, and change context. |
| Vendor incident/outage announced. | Official vendor status/notification, support ticket. | Trigger impact assessment, IR/BC/DR as needed. |
| Subprocessor or region change. | Contract notice, vendor portal. | Perform data-impact review and continuation decision. |
| Assurance report expired/exception unresolved. | Evidence register, ticket. | Trigger review and request updates. |
| DR/exit test failed. | Runbook, exercise report. | Create finding, remediation, and retest. |

An important point: **loss of signal does not mean zero risk**. If a vendor stops sending audit events or an API connector fails, health/coverage alerts must fire instead of treating the absence of events as safe.

## 11. Governing findings, exceptions, and residual risk

An assessment outcome may be **PASS / FAIL / INCONCLUSIVE / NOT ASSESSED / RISK ACCEPTED WITH CONDITIONS** depending on organizational workflow. Labels must not be used to hide gaps.

### 11.1. Risk treatment

| Option | When appropriate | Required evidence |
|---|---|---|
| **Mitigate** | Risk can be reduced via specific controls. | Control plan, owner, deadline, post-fix test results. |
| **Avoid** | Risk exceeds appetite and cannot be sufficiently reduced. | Decision not to onboard or to halt integration, decommissioning plan. |
| **Transfer/share** | Allocate part of financial loss or liability via contract/insurance. | Clauses, limits, entities—while still maintaining technical controls. |
| **Accept** | Residual risk sits within thresholds approved by authorized authority. | Risk acceptance record, rationale, constraints, owner, expiration, and review trigger. |

Financial transfer does not eliminate data security risk or customer responsibilities. Accepting risk does not turn an unimplemented control into "pass".

### 11.2. Auditable finding template

~~~yaml
finding_id: TPR-2026-014
vendor_id: VEN-014
service: purchase-analytics
risk: "OAuth integration has excessive permissions to read customer data"
inherent_rating: high
observed_condition:
  permission: "customers.read_all"
  required_permission: "purchase_events.read"
evidence:
  - "IAM-grants-snapshot-2026-11-28"
  - "integration-access-negative-test-01"
status: open
owner: platform-integration
remediation:
  - "Replace token scope and route flow through a data-minimizing event proxy"
  - "Revoke old token and verify audit logs"
due_date: "2026-12-15"
verification:
  expected: "Cannot call customer data API using vendor identity"
  actual: "Retest not yet performed"
risk_acceptance:
  approved: false
~~~

This is an **internal template**, not a product-specific YAML standard. Change **status** to closed only after verifying control effectiveness against acceptance criteria with appropriate evidence.

### 11.3. Exceptions must be bounded

If a business owner needs to use a service before the vendor completes remediation, an exception should only be considered with:

- Permitted scope of features, data, accounts, and privileges.
- Business justification, risk severity, and evaluated alternatives.
- Compensating controls; e.g., restricting data flows, access proxies, or enhanced monitoring.
- Authorized approver, expiration date, and reassessment triggers.
- Rules to halt the relationship or revoke tokens if conditions change.

Do not create open-ended exceptions stating "vendor is improving". If risk exceeds risk appetite, the appropriate decision may be not to deploy.

## 12. Hands-on scenario: Transaction analytics SaaS

### 12.1. Context

An e-commerce company wants to send purchase events from **order-api** to an analytics SaaS to measure conversion and retention. The vendor proposes installing an SDK in the application and issuing an OAuth token to access full customer profiles. The vendor reports holding ISO/IEC 27001 certification and a SOC 2 report, though the scope of the evidence has not been checked. They use a cloud provider and a data support firm as subprocessors.

**Business objective:** near-real-time analytics; if the SaaS is unavailable, the checkout system must still process orders normally.

**Security objective:** minimal data transmission, vendor cannot modify orders or read payment data, access and permission changes are monitored, and the integration can be paused with data deleted per agreement.

### 12.2. Preliminary threat model and risk register

| Risk | Inherent | Mitigation design | What must be proven |
|---|---|---|---|
| Vendor reads PII beyond analytics purpose. | High | Event proxy forwards only necessary events, pseudonymized ID, scoped token. | Data schema review, IAM snapshot, negative access tests. |
| Compromised SDK executes inside checkout. | High | Avoid running SDK with unnecessary production privileges; send events via backend/proxy, pin artifacts, review dependencies. | Build provenance, dependency inventory, CI/test results. |
| Vendor outage causes checkout failures. | High | Async queue, timeouts, circuit breaker, retry/backoff, and dead-letter handling. | Failure-injection test, business transaction success. |
| Subprocessor accesses data unexpectedly. | Medium–High | Processing scope, contracts, notice, restricting data types at source. | Subprocessor register, data flow, agreements, change review. |
| Token leaked or misused. | High | Least privilege, vault, rotation, logging, and revocation. | Scope snapshot, usage alert test, revoke test. |
| Unable to delete data upon exit. | Medium–High | Export/delete plan, retention clauses, access removal, and backup lifecycle. | Offboarding exercise, deletion confirmation, access denial. |

The High ratings are **hypothetical scenario assessments**; in practice, classify according to the organization's data classification policy, impact, threats, and risk tolerance.

### 12.3. Safer proposed architecture

~~~mermaid
flowchart LR
    CUSTOMER["Customer"] --> ORDER["Order API"]
    ORDER --> STORE["Order DB"]
    ORDER --> OUTBOX["Outbox / Event queue"]
    OUTBOX --> FILTER["Event proxy: allowlist & data minimization"]
    FILTER --> SAAS["Analytics SaaS"]
    SAAS --> SP["Contracted subprocessors"]
    IAM["Scoped service identity + rotation"] --> FILTER
    OBS["Audit + DLP / egress monitoring"] --> FILTER
    OUTBOX --> RETRY["Retry / replay on SaaS failure"]
~~~

Design points:

- Checkout does not call the SaaS synchronously on the critical transaction path; event delivery uses an appropriate queue/outbox.
- Event proxy forwards only approved fields with schema validation; never pass full customer objects.
- Token grants only event send/read permissions per actual API needs, with no permission to read payment details or modify orders.
- Timeouts, bounded retries, idempotency, dead-letter handling, and backlog retention policies are implemented.
- Monitoring captures token usage, event volume, export errors, and configuration/permission changes.
- Plans exist to stop sending data, revoke access, export, and delete per exit needs.

### 12.4. Minimum testing

| Test ID | Setup/action | Acceptance criteria | Evidence |
|---|---|---|---|
| **T01 Data minimization** | Generate a synthetic purchase event containing sensitive fields and pass through proxy. | Data sent to vendor contains no fields outside allowlist; schema errors are handled properly. | Pre/post-redaction events, parser/schema version. |
| **T02 Least privilege** | Use the integration identity to attempt calling APIs to modify orders or read payment data. | Request is denied; active permissions match minimal scope. | API response, IAM/OAuth grants snapshot, audit event. |
| **T03 Availability** | Simulate SaaS timeout/errors in a lab environment. | Checkout still succeeds, queue buffers events within limits, and backlog alerts fire. | Test timeline, order IDs, queue/error metrics. |
| **T04 Credential lifecycle** | Rotate/revoke test credential per procedure. | Old token loses access, new token works properly, no secret leaks into logs. | Rotation record, API deny/allow results. |
| **T05 Monitoring** | Trigger unauthorized requests or anomalous test traffic within authorized scope. | Alert reaches the right owner with actor, context, and runbook. | Raw audit, rule version, alert/case timeline. |
| **T06 Fourth-party** | Reconcile subprocessor list and data flows. | Every party accessing in-scope data is known; gaps have owners. | Register, contract notice, review signoff. |
| **T07 Exit drill** | Export sample data, delete test account, and revoke integration. | Data can be transferred in committed format; post-revocation access is denied; deletion record states clear limits. | Export/restore test, access tests, exit checklist. |

When testing, use only authorized systems, accounts, and data. Do not attempt to intrude into the vendor's internal infrastructure without clear contractual authorization and scope. Customer-side tests are highly valuable, though they do not prove all internal controls inside the SaaS.

### 12.5. Reviewing the vendor's SOC 2 and ISO in this scenario

Suppose the SOC 2 report covers the **analytics SaaS platform** during the published period, but a new AI feature was launched after the report period. In that case:

- The report may be used to evaluate **controls within the stated period and scope**.
- Do not infer that the new AI feature is covered; additional documentation is required regarding input data, retention, subprocessors, staff access, and validation.
- Review exceptions, CUECs, and subservice organization scope.
- ISO/IEC 27001 certification is valid for the ISMS in scope; it does not replace customer-side OAuth permission testing.

**Appropriate assurance conclusion:** conditional onboarding may be approved if data/permissions are restricted and critical tests pass; any material gaps lacking sufficient evidence must have an owner, approval conditions, deadlines, and decisions aligned with risk appetite.

## 13. Offboarding and exit risk

Organizations easily overlook risks when **terminating a contract**: tokens remain active, data stays retained, subprocessors are not notified, webhooks keep firing data, or encryption keys are not handled per policy.

### 13.1. Exit checklist

1. Confirm **business owner**, stop date, data scope, accounts, and dependent systems.
2. Verify exports are usable, formats/metadata are complete, and data can migrate to another service.
3. Cut off new data flows; disable webhooks, agents, OAuth grants, VPNs, SSO apps, and service principals.
4. Rotate secrets/keys that may have been known or shared with the vendor.
5. Verify no active accounts, privileges, API connections, or unnecessary network routes remain.
6. Request data deletion or retention per valid obligations, including backup/subprocessor scope and completion timelines.
7. Obtain confirmation/evidence from the vendor regarding deletion/retention to the extent verifiable.
8. Reconcile logs and monitor for any activity after offboarding.
9. Update inventory, risk register, contract status, and retention/evidence end dates.
10. Retain audit records, exceptions, and lessons learned to improve future vendor selection.

When complete deletion cannot yet be proven, document confirmation limits (e.g., vendor confirms deletion process follows backup schedule) and residual risk rather than claiming "all data deleted" without basis.

## 14. Measuring third-party assurance program effectiveness

KPIs must reflect risk management capability, not just the number of questionnaires sent.

| Metric | Calculation or definition | Limitations |
|---|---|---|
| **Inventory coverage** | In-scope vendor relationships with owner, data, permissions, and tier / total discovered relationships. | Denominator is inaccurate if shadow SaaS remains undiscovered. |
| **Critical vendor assessment coverage** | Critical vendors with valid assessments and current evidence / total Critical vendors. | Having an assessment does not guarantee high evidence quality. |
| **High-risk finding closure rate** | High findings with verified remediation / total High findings due within reporting period. | Do not count as closed based solely on a promise to fix. |
| **Evidence freshness** | Percentage of critical evidence still valid per policy and point in time. | Fresh evidence that is out of scope remains unhelpful. |
| **Exemption aging** | Age/overdue duration of exceptions, grouped by severity and owner. | Distinguish approved extensions from overdue exceptions. |
| **Access exposure** | Number of integrations with overly broad permissions, unused vendor accounts, unrotated tokens, or missing owners. | Criteria must reflect technology and risk level. |
| **Response readiness** | Percentage of Critical vendors with incident contacts, notification channels, and appropriate drills/checks. | A phone number in a contract does not prove ability to receive and act. |
| **Exit readiness** | Percentage of critical services with recent data export/revocation tests. | Architecture changes can invalidate older test results. |
| **Concentration exposure** | Percentage of critical services depending on one provider/region/subprocessor by failure-domain model. | Examine real dependencies, not just vendor count on paper. |
| **Third-party incident impact** | Third-party incidents and time/cost/impact by classification. | May be underreported due to delayed or incomplete vendor notices. |

Do not conclude "risk decreased" simply because total SOC 2 reports increased. A mature assurance program clearly shows **which gaps were closed, which controls were verified, data confidence levels, and how risk conditions changed**.

### 14.1. Setting risk-based review schedules

Example internal policy:

- Critical vendors: more frequent periodic reviews, clear monitoring and escalation, re-verification after incidents/data/permission changes.
- High vendors: periodic reviews plus reviews triggered by significant changes.
- Medium/Low vendors: minimal assessment proportional to exposure, still maintaining owners and reassessment triggers.

No single cadence fits every industry. Review cycles must align with **risk appetite, contractual commitments, applicable requirements, and rate of change**.

## 15. Sample assurance package for a third-party relationship

~~~text
assurance/third-party/VEN-014/
  vendor-profile.md
  service-inventory-and-data-flow.md
  business-impact-and-tier.md
  risk-register.csv
  diligence/
    questionnaire-answers.md
    evidence-index.csv
    soc2-scope-and-exceptions-review.md
    iso-certification-scope-review.md
    architecture-and-security-review.md
    subprocessor-list-review.md
  agreements/
    security-requirements.md
    incident-notification-and-contacts.md
    data-processing-and-exit-terms.md
  technical-validation/
    iam-oauth-scope-snapshot.json
    network-and-data-minimization-tests.json
    monitoring-validation.json
    resilience-and-exit-drill.md
  findings/
    remediation-plan.csv
    exceptions-and-approvals.md
    retest-results.json
  review/
    decision-and-residual-risk.md
    next-review-and-change-triggers.md
~~~

This is an **illustrative organization**, not a mandatory file-naming standard. Independent audit documents and contracts may carry usage/distribution restrictions; store them securely and avoid copying sensitive content into unauthorized systems.

An **evidence record** should include: vendor ID, control ID, claim, asset/data scope, verification method, source, validity period, version, provider, review date, exceptions, conclusion, accountable owner, and links to findings or retests. Missing evidence must be recorded as **unknown/not verified**, never treated as PASS.

## 16. Common mistakes

1. **"They have ISO/SOC 2, so the whole vendor is secure."** Reports have scopes, periods, and exceptions; they may exclude the product, feature, or subprocessor in use.
2. **"The vendor answered Yes, so the control is working."** Self-attestations require evidence verification or risk-based testing.
3. **"Risk has been fully transferred to cloud/SaaS."** Customers remain responsible for data, permissions, integrations, and residual risk per the service model.
4. **"Small contract value means low risk."** A low-cost vendor with production access or highly sensitive data can cause major impact.
5. **"Third-party inventory only needs the accounts payable vendor list."** OAuth apps, browser extensions, agents, SDKs, and self-signed-up SaaS create shadow dependencies.
6. **"Fourth parties are outside our contract, so we don't need to check them."** They may determine where data is processed and service availability.
7. **"The vendor has backups, so an outage won't affect us."** Customer systems still need queues, degraded modes, runbooks, data portability, and testing.
8. **"Ending the contract finishes access control."** Tokens, VPNs, SSO, webhooks, service accounts, and stored data still require revocation/confirmation.
9. **"No bad news about the vendor means strong controls."** Lack of news does not prove absence of incidents; monitoring and evidence coverage are required.
10. **"Risk accepted equals remediated."** Risk acceptance requires authorized approval, scope, expiration, and review triggers.
11. **"Assess once and use forever."** Data, permissions, features, architecture, personnel, and subcontractors change over time.
12. **"Lowering residual risk as soon as a remediation plan is submitted."** Verify control operation first or explicitly record unmitigated risk.

## 17. Case study exercise

An enterprise uses three vendors: **Vendor A** handles email marketing; **Vendor B** provides a payment API; **Vendor C** provides production monitoring with read access to centralized logs. All three hold certifications; A uses customer email addresses and behavioral data, B processes financial transactions, and C reads logs that may contain secrets and customer identifiers. All three run on the same cloud provider in a single region.

**Tasks:**

1. Identify key assets, data, permissions, and threat scenarios for A, B, and C. Why are certifications insufficient for tiering?
2. Design an inventory with vendor ID, business/technical owner, data storage location, access privileges, tier, and fourth parties.
3. Classify inherent risk using Likelihood × Impact with rationale, noting uncertainties and residual risk criteria.
4. Specify at least two **customer-side** controls and two **vendor-side** controls for each relationship.
5. Write three verifiable claims; for each claim, provide one test, one evidence artifact, and PASS criteria.
6. Identify the concentration risk of all three using the same cloud region and propose one dependency-reduction measure.
7. Draft an incident scenario: Vendor C's support account is compromised. Which permissions must you revoke, which logs do you inspect, whom do you contact, and what evidence do you gather?
8. Describe how to offboard Vendor A: stop data flows, revoke tokens, export necessary data, request deletion confirmation, and update the risk register.

**Hint:** Vendor C may be High/Critical despite "only reading logs" if logs contain reusable secrets or sensitive investigative data. Never assume all log data is benign. Vendor B carries very high availability dependency; assess both resilience and data/identity protection obligations.

## 18. Auditable third-party assurance checklist

- [ ] Third-party inventory is reconciled against procurement, SSO, APIs, agents, cloud, and SaaS usage.
- [ ] Each relationship has documented business owner, technical owner, service, data, permissions, and dependencies.
- [ ] Tiers are assigned based on data sensitivity, privileges, criticality, and concentration using consistent criteria.
- [ ] Threat scenarios and trust boundaries are explicitly written.
- [ ] Inherent risk is justified; residual risk is reduced only when controls have appropriate evidence.
- [ ] Evidence is evaluated for relevance, scope, recency, independence, completeness, and provenance.
- [ ] SOC 2 scope/period/exceptions/CUECs/subservice handling and ISO/IEC 27001 ISMS scope are read accurately when used.
- [ ] Clear mapping exists between vendor controls and customer controls, with assigned owners.
- [ ] Integrations enforce least privilege, credential lifecycles, segmentation, data minimization, and logging/monitoring.
- [ ] Contracts address data scope, security requirements, incident communication, subprocessors, retention, audit, and exit proportional to risk.
- [ ] Monitoring tracks changes, evidence expiration, incident notices, privileged access, and telemetry health.
- [ ] Fourth-party and concentration risks are evaluated within practical visibility limits.
- [ ] Backup/DR, resilience, data portability, and offboarding are tested commensurate with criticality.
- [ ] Findings include severity, owner, deadline, and retest; exceptions have approvals, conditions, and expiration dates.
- [ ] Every claim has tests/evidence, scope, and timestamps; never mark PASS based solely on an assertion.
- [ ] Reassessment triggers activate upon renewals, expanded permissions, added data, incidents, or subprocessor changes.
- [ ] Termination produces evidence of revocation, export, halting data flows, and retention/deletion handling.
- [ ] Independent reviewers can trace **risk → control → evidence → decision → remaining risk**.

## 19. Self-assessment questions

1. When must a low-cost vendor still be classified as Critical?
2. Why is a SOC 2 Type 2 report more valuable than a self-assessment for certain controls yet still insufficient to prove the entire service is secure?
3. Does an audit report ending before a vendor launches a new AI feature cover that feature? What additional evidence is needed?
4. How do inherent risk and residual risk differ? When can residual risk be lowered?
5. Are "two different vendors" enough to prove reduced concentration risk if both share the same cloud region?
6. How do you distinguish vendor responsibilities from customer responsibilities regarding OAuth tokens, SSO, and data sent to SaaS?
7. A vendor account is revoked, yet a webhook is still sending data; is offboarding complete?
8. Why can an access-denial test using a vendor token provide stronger evidence than a questionnaire asserting least privilege?
9. If a vendor refuses to share raw audit artifacts for confidentiality reasons, how can uncertainty be reduced and what limitations must still be recorded?
10. Design one monitoring trigger and one exercise to demonstrate the organization can respond when a critical vendor suffers an incident.

**Key takeaway:** Third-party risk arises from **external dependencies and permissions/data crossing trust boundaries**. An effective third-party assurance program must know whom it depends on, which scenarios could cause harm, which controls belong to each party, what evidence genuinely covers the risk, and how to verify operations in practice. Conclusions must be grounded in scope, timing, tests, findings, and residual risk, continuously reviewed throughout the partnership lifecycle.
