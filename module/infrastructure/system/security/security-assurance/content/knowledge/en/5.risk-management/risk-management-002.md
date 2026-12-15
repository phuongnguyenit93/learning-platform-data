# Assets to Protect in Risk Management and Security Assurance

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what **assets to protect** (*assets*) are and why asset identification is the starting point of security risk management.
2. Distinguish between business, information, people, identity, software, infrastructure, service, and supporting assets.
3. Build an asset inventory with **owners, scope, criticality, data flows, dependencies, and lifecycle**.
4. Define protection objectives for each asset across **confidentiality, integrity, and availability (CIA)** and related properties.
5. Link assets to risk scenarios, security requirements, security controls, testing, and **assurance evidence**.
6. Reassess the asset inventory when systems change, are outsourced, migrate data, experience incidents, or are decommissioned.

This lesson belongs to the **Risk Management** chapter of the **SECURITY_SECURITY_ASSURANCE** module. In this module, security assurance is an **evidence-based** way of evaluating whether a system meets security objectives: starting from risk analysis, translating into requirements and controls, then testing, auditing, remediating, and continuously monitoring. Without knowing **which assets need protection, their value, and who is accountable**, an organization struggles to define appropriate requirements or reach trustworthy assurance conclusions.

## 2. What Are Assets to Protect?

In information security, an **asset** is anything of value to the organization or its stakeholders that can be affected by a security event. Assets can be tangible, digital, informational, a business capability, or a dependency needed to deliver a service.

Examples:

- **Information:** user profiles, transaction data, analytics data, encryption keys, backups, audit logs.
- **Business capabilities and processes:** money transfers, order intake, refund processing, access provisioning, service recovery.
- **Software and services:** REST APIs, Java/Spring Boot applications, authentication services, background jobs, CI/CD, payment services.
- **Infrastructure:** databases, message brokers, servers, containers, cloud accounts, network policies, network devices.
- **Identities and privileges:** admin accounts, service accounts, workload identities, tokens, certificates, access secrets.
- **People and knowledge:** operations personnel, authorized approvers, response procedures, proprietary business know-how.
- **Intangible assets:** customer trust, reputation, intellectual property, ability to fulfill contractual or regulatory obligations.

Not everything in the inventory requires the same level of protection. Risk assessment helps determine **what matters, what consequences loss would bring, and where to focus resources**.

### 2.1. Primary Assets and Supporting Assets

A useful distinction:

| Type | Description | Example in a Money Transfer Platform |
| --- | --- | --- |
| **Primary business/information assets** | Things with direct value to the business or stakeholders | Accurate transactions, account balances, customer data, service continuity |
| **Supporting assets** | Components that create, process, transmit, store, or protect primary assets | Transfer API, database, message broker, KMS, IdP, deployment pipeline, people and processes |
| **Assurance evidence/artifacts** | Data used to verify that controls are meeting objectives | Test reports, audit logs, configuration snapshots, build artifacts, risk register, approval records |

This division serves analysis and is **not an absolute label**. A database can be a supporting asset for business operations while the data inside it is a critical information asset. Assurance evidence is also an asset requiring protection, because tampering, loss, or exposure can distort conclusions and hinder investigations.

### 2.2. How Do Assets Differ from Threats, Vulnerabilities, and Risks?

| Concept | Question | Example |
| --- | --- | --- |
| **Asset** | What needs to be protected? | Integrity of money transfer transactions |
| **Threat** | What event/actor could cause harm? | Attacker altering transfer commands, broker replaying events, insider abusing privileges |
| **Vulnerability** | What weakness enables or amplifies threat impact? | API lacks authorization checks on the source account |
| **Risk scenario** | Under what conditions does a threat exploit a weakness and cause what consequence? | User B calls API with A's `accountId`, creating an unauthorized transaction |
| **Control** | What is done to reduce risk? | Server-side object-level authorization and negative tests |
| **Evidence** | On what basis do we know the control works? | Test results on a specific build, code reviews, logs from the target environment |

Listing "SQL injection," "phishing," or "malware" as *assets* breaks subsequent analysis: those are threat techniques or scenarios, whereas assets are the targets that can be affected.

## 3. From Business Objectives to an Asset Inventory

A good asset inventory must serve **risk decisions**. Start from critical systems and business operations, then drill down to supporting components.

Example decomposition chain for a money transfer feature:

```mermaid
flowchart TD
    B["Business objective: accurate and continuous transfers"]
    B --> V1["Integrity of balances, orders, and transaction history"]
    B --> V2["Confidentiality of account holder data"]
    B --> V3["Payment availability and recovery capability"]
    V1 --> S1["Transfer API, database, transaction logic"]
    V1 --> S2["Broker, worker, partner reconciliation"]
    V2 --> S3["Identity Provider, AuthZ policy, key management"]
    V3 --> S4["Cloud infrastructure, backup, monitoring"]
    S1 --> E["Controls, test cases, and evidence"]
    S2 --> E
    S3 --> E
    S4 --> E
```

Listing only servers and databases risks missing the most important asset: **the correctness of transactions**. Conversely, writing only "customer data" risks overlooking that an **over-privileged service account** or a compromised CI/CD pipeline can expose that data.

### 3.1. Define Scope Before Inventorying

Agree on at least:

1. **System scope:** products, features, APIs, batch jobs, environments, cloud regions, tenants, data storage locations.
2. **Organizational boundaries:** self-operated teams, outsourced services, vendors, partners, shared services.
3. **Asset categories:** data, software, infrastructure, identities, processes, people, assurance artifacts.
4. **Inventory purpose:** risk analysis for a new system, release control assessment, audit, periodic review, or decommissioning.
5. **Point in time/version:** which environment and architecture the inventory represents, and when it was updated.

A scope that omits production yet uses a staging inventory to claim "full system coverage" is an **assurance limitation** that must be explicitly stated.

## 4. How to Discover Assets Systematically

No single tool finds every asset. Combine automated sources with service owners' knowledge:

| Source | What It Can Discover | What Must Be Verified |
| --- | --- | --- |
| Interviews with product/service owners | Business processes, valuable data, downtime consequences | Are integrations or manual steps missing? |
| Context/data-flow diagrams | APIs, services, data stores, trust boundaries, data flows | Does the diagram still match production? |
| Asset/CMDB/cloud inventory | VMs, databases, buckets, endpoints, network resources | Are there orphaned, unmanaged, or unowned resources? |
| Repository, build, and dependency metadata | Applications, packages, images, pipelines, artifacts | What is actually deployed and running? |
| IAM and secret inventory | Users, service accounts, roles, keys, credentials | Are permissions and expirations accurate? |
| API gateway, service discovery, network telemetry | Endpoints, call graphs, external integrations | Are there hidden paths, legacy APIs, or unregistered access? |
| Data catalog, schemas, classification | Data tables, personal records, replication locations, usage purposes | Is sensitive data in logs, caches, backups, or exports? |
| Backup, logging, SIEM, monitoring | Data copies, logs, alerting pipelines, evidence stores | Who has access and how are integrity/availability assured? |
| Procurement and contracts | SaaS, data-processing partners, outsourced infrastructure | Responsibility boundaries and termination terms? |
| Incident/audit/pentest results | Missed components, new dependencies, shadow IT | Have the inventory and threat model been updated? |

**Automated discovery only reveals what is observable.** Knowing a server exists does not mean understanding the data and business value it processes. Conversely, a business asset may depend on multiple components that do not appear in a single cloud account.

### 4.1. Follow Data Flows, Not Just System Names

For each critical data type, ask:

- Who creates the data, through what channel, and who owns it?
- Which APIs, events, queues, files, batches, ETL jobs, caches, or support tools does the data pass through?
- Where is the data stored, for how long, and in what copies?
- Which people or identities can read, modify, export, delete, or restore it?
- Does it flow to partner systems, SaaS services, or personal devices?
- What happens to the data during failures, retries, failovers, backups, or system shutdowns?
- Which logs and reports inadvertently contain copies of sensitive fields?

A real-world data flow might look like:

```mermaid
flowchart LR
    C["Client"] --> A["Spring Boot API"]
    A --> D[("Primary DB")]
    A --> Q["Message Broker"]
    Q --> W["Background Worker"]
    W --> X["Payment Provider"]
    A -. "logs / traces" .-> L[("Observability Store")]
    D -. "backup" .-> B[("Backup Store")]
    W -. "logs / traces" .-> L
```

The diagram expands the inventory beyond the "primary database": **the broker, backups, logs, and worker credentials** all affect transaction security or integrity.

## 5. Minimum Information in an Asset Register

An *asset register* is a structured asset catalog supporting management and traceability. Each asset should include:

| Field | Meaning |
| --- | --- |
| `asset_id` | Stable identifier independent of mutable names |
| Name and description | What the asset does and which business process it supports |
| Asset type | Business process, information, application, identity, infrastructure, supplier, evidence, etc. |
| `business_owner` / `risk_owner` | Who is accountable for value and risk treatment |
| `technical_custodian` | Who deploys, configures, and operates the asset |
| Location and environment | Project/cloud account, region, database, storage, production/staging |
| Classification and CIA impact | Confidentiality, integrity, and availability levels to protect |
| Related data and processes | Data class, collection/exchange flows, usage purpose |
| Dependencies | IdP, vendors, databases, brokers, KMS, people, and runbooks |
| Related requirements/controls | Links to security requirements, control IDs, policies |
| Evidence and status | Inventory source, verification date, tests, confidence level |
| Lifecycle | In design, active, suspended, transferred, decommissioned |
| Reassessment triggers | Changes to owner, data flow, endpoints, permissions, infrastructure, contracts, or incidents |

Do not force every minor asset to manually fill out dozens of fields upfront. You can design a **common minimal model with additional fields based on risk level**; however, critical assets always require an owner, classification, location, dependencies, and links to controls.

### 5.1. Abbreviated Inventory Example

The values below are **hypothetical examples**, not representing an assessment performed on a real system:

| Asset ID | Asset | Owner | C/I/A Priority | Key Dependencies |
| --- | --- | --- | --- | --- |
| A-001 | Money transfer orders and history | Payments business owner | C: High, I: Very High, A: High | Transfer API, DB, worker, provider |
| A-002 | Customer identity and contact information | Data owner | C: Very High, I: High, A: Medium | IdP, database, KMS, IAM |
| A-003 | Transfer API | Service owner | C: High, I: Very High, A: High | Gateway, IdP, DB |
| A-004 | Worker service account | Platform/service owner | C: High, I: Very High, A: High | IAM, secret manager, provider |
| A-005 | Transaction decryption keys | Crypto/key owner | C: Very High, I: Very High, A: High | KMS, backup/rotation procedure |
| A-006 | Payment data backup system | Operations owner | C: High, I: Very High, A: High | Object storage, KMS, restore runbook |
| A-007 | Audit/security logs | Security/operations owner | C: High, I: Very High, A: High | Log pipeline, storage, alerting |
| A-008 | CI/CD pipeline and production deploy credentials | Platform owner | C: Very High, I: Very High, A: High | Repository, runners, identity, artifact registry |

Priorities across C/I/A **vary by asset**. For transfer orders, integrity may be the most critical attribute; for secrets, confidentiality is paramount; for emergency support systems, availability may take top priority.

### 5.2. YAML Template Describing an Asset

The structure below is only an **educational data template**, not a mandatory project format or a verified control:

```yaml
asset_id: A-001
name: "Money transfer orders and history"
type: information
business_process: "Money transfer"
environment: production
business_owner: "<role-or-team>"
technical_custodian: "<role-or-team>"
classification:
  confidentiality: high
  integrity: very_high
  availability: high
  rationale: "Transaction tampering causes financial loss and loss of reconciliation"
data_locations:
  - "transaction-db"
  - "backup-store"
  - "security-audit-log"
dependencies:
  - asset_id: A-003
    relationship: "API creates and queries transactions"
  - asset_id: A-005
    relationship: "Key protecting sensitive data"
risks:
  - "R-001"
  - "R-002"
controls:
  - "CTRL-AUTHZ-001"
  - "CTRL-IDEMPOTENCY-001"
evidence:
  - "<link-to-versioned-test-report>"
inventory_source: "<verified-source>"
last_verified_at: "<UTC-timestamp>"
reassessment_triggers:
  - "changes to payment flow or data structure"
  - "detection of duplicate transactions or unauthorized access"
lifecycle_status: active
```

Avoid letting the inventory become an uncontrolled manual copy of the CMDB, IAM, or cloud inventory. Prefer **linking to authoritative data sources**, recording sync dates and drift detection mechanisms.

## 6. Who Owns the Asset and Who Actually Operates It?

Clarifying responsibilities helps the organization know who assesses criticality, who maintains controls, and who accepts risk.

| Role | Questions to Answer | Example |
| --- | --- | --- |
| **Business/Information Owner** | What value does the asset have, what is the data used for, and what impact does loss cause? | Payment process owner |
| **Risk Owner** | How should related risks be treated, and is there authority to accept residual risk? | Designated owner of duplicate-transaction risk |
| **Technical Custodian** | How is the asset configured, monitored, patched, and backed up? | DBA, SRE, Platform Team |
| **Security Architect/AppSec** | Do control architectures and evidence fit the risk scenarios? | Reviewing authorization, data flows, logging |
| **Assessor/QA** | Do controls work as required within the tested scope? | Unauthorized API testing, restore tests |
| **CISO/Security Leadership** | Are policies, risk criteria, and oversight mechanisms appropriate? | Setting classification requirements, checking exceptions |
| **Audit** | Are governance records, evidence, and decisions independently verifiable? | Sampling asset ownership, classification, and controls |

**Owner differs from custodian.** The cloud team may operate a database, yet lack authority to decide on its own that customer data is no longer sensitive. Similarly, the security team may require retesting, yet does not automatically hold authority to accept every business risk.

Shared assets should define:

- The owner responsible for platform policies/baselines.
- The owners of individual products depending on the platform.
- Allocation of authority when a platform flaw affects multiple products.
- Escalation contacts and conditions for suspending operations or tightening controls.

## 7. Defining Protection Objectives and Impact Levels

Three fundamental attributes are commonly used to assess impact:

- **Confidentiality (C):** information is not disclosed to unauthorized entities.
- **Integrity (I):** data and operations are not altered, forged, or corrupted without authorization; for transactions, also requires correct business behavior.
- **Availability (A):** information/services can be accessed and used when needed by authorized parties.

Depending on the asset, also consider authenticity, traceability, non-repudiation where appropriate, privacy, recoverability, regulatory compliance, and human safety.

### 7.1. A Single Incident Can Affect Multiple Attributes

| Asset Incident | C | I | A |
| --- | --- | --- | --- |
| Unauthorized access to customer profiles | Data exposure | Data may be modified | May not have immediate impact |
| Transfer event processed twice | Not necessarily exposed | Violates transaction correctness | May cause downstream processing disruption |
| Encryption key exposed | Loss of confidentiality assurance for protected data | May affect authenticity/integrity depending on key usage | May require downtime for key rotation |
| Decryption key permanently lost | Not necessarily exposed | Difficult to verify some data | Unable to read data for operations/recovery |
| Backup system deleted | May expose data if compromised | Loss of ability to ensure valid restored data | Post-incident recovery impaired |
| Audit logs deleted or altered | May expose investigative details | Evidence no longer trustworthy | Investigation/auditing hindered |

Do not label all assets "Critical" merely because they reside in production. Evaluate the **actual consequences of losing each attribute**.

### 7.2. Classifying Impact Levels

A simple qualitative method uses a **Low / Medium / High / Very High** scale, provided the organization defines its own thresholds. Illustrative example:

| Impact Level | Guiding Meaning |
| --- | --- |
| Low | Minor disruption or deviation, fast recovery, limited business impact |
| Medium | Impacts a group of services/customers, requires coordinated handling and notable cost |
| High | Severe impact on critical data, transactions, customers, or key obligations |
| Very High | Can cause exceptionally severe harm, loss of core capability, or large-scale impact |

Assess based on context: number of users, data sensitivity, transaction value, downtime duration, legal/contractual obligations, propagation potential, recovery time, and reputational impact.

**Note:** the "Very High" label in examples does not replace official policy. Severity levels must be agreed upon before applying them to release or risk acceptance decisions.

### 7.3. Data Classification Differs from Business Criticality

Two easily conflated questions:

- **Data classification:** who may access and handle which type of information? Is the data sensitive, restricted, or in need of special protection?
- **Business criticality:** how does losing or corrupting the asset affect operations, customers, and obligations?

An HR employee table may have **very high confidentiality** even if a one-hour outage does not halt payments. Conversely, a service status portal may contain public data yet require **high availability**. Do not use a single classification label to infer all controls.

## 8. Prioritizing Assets and Identifying "Crown Jewels"

**Crown jewels** refers to assets of exceptional importance whose loss or compromise could cause major consequences. Examples:

- Balances and transaction ledgers of a financial institution.
- Token-signing keys used to authenticate the entire system.
- Production deploy credentials capable of altering running code across multiple services.
- Customer records containing highly sensitive information.
- Process control systems or services that cannot tolerate interruption.
- Primary source data and the sole recovery capability after a destructive incident.

Prioritization should address these questions:

1. Which **business capability** does the asset support?
2. How severe are the consequences of losing confidentiality, integrity, or availability?
3. Does the asset act as a **centralized control point** for multiple systems?
4. Are there backups or alternatives, and how long does recovery take?
5. Which dependencies could create a **single point of failure** or propagate impact?
6. Which actors/agents is the asset exposed to, and does risk change when exposed to the Internet?

A centralized signing key may be barely visible on a business diagram yet carry a massive **blast radius**. Thus, prioritization cannot rest solely on direct monetary value or server count.

### 8.1. Business Impact Analysis (BIA)

*Business Impact Analysis* translates "critical service" into time-based consequences. Example:

| Asset/Process | Consequence of Availability Loss | Consequence of Integrity Loss | BIA Information to Determine |
| --- | --- | --- | --- |
| Money transfer service | Transactions delayed or halted, impacting customers | Wrong recipient/amount transferred, hard to reconcile | Maximum tolerable downtime, maximum affected transactions |
| Transaction database | Unable to read/write state | Corrupted ledger requiring investigation and recovery | Business-determined RTO/RPO |
| Identity Provider | Users and services unable to authenticate | May grant unauthorized access when policies are wrong | Fallback plan and impact scope |
| Backups and recovery keys | Unable to recover upon primary failure | Restoring wrong or tampered data | Drill schedule, copy access permissions |
| Audit logs | Difficult to investigate or satisfy audits | May yield false investigation conclusions | Retention, integrity, post-incident retrieval |

**RTO** (Recovery Time Objective) and **RPO** (Recovery Point Objective) must be selected based on business impact and verified via drills. This lesson does not prescribe fixed numbers because they vary by system.

## 9. Dependency Mapping and Cascading Risk

A critical asset may depend on overlooked components. When such a component is compromised or fails, the impact can cascade to many other assets.

```mermaid
flowchart TD
    A["Transaction integrity"]
    A --> API["Transfer API"]
    A --> DB["Transaction DB"]
    A --> W["Worker / Broker"]
    API --> ID["Identity / Authorization"]
    API --> CI["CI/CD Artifact + Deploy Credential"]
    DB --> K["Key Management"]
    DB --> BK["Backup / Restore"]
    W --> P["Payment Provider"]
    ID --> K
    CI --> K
```

This map supports two types of analysis:

**Top-down from critical assets:** To protect transaction data, which controls must be verified across the API, DB, key manager, worker, CI/CD, and vendor?

**Bottom-up from supporting components:** If deploy credentials are compromised, how many services and datasets are affected? If the IdP fails, which business assets stop functioning?

Important dependency attributes to record:

| Attribute | Example |
| --- | --- |
| Dependency type | API needs IdP to verify caller |
| Data/privilege pathway | Worker has permission to call payment provider |
| Substitutability | Availability of fallback or regional failover |
| Impact scope | Single tenant or entire system |
| Dual ownership | Service owner and identity/platform owner |
| Controls and evidence | AuthN/AuthZ tests, IAM reviews, failover exercises |
| Reassessment conditions | IdP configuration changes, provider API changes, secret rotation |

**Do not count each asset name once and ignore relationships.** Most significant technical risks arise at **interfaces between assets**: data crossing trust boundaries, service permissions, deploy pipelines, external integrations, and error handling.

## 10. Turning Assets into Risk Scenarios

For high-impact assets, describe scenarios using the template:

> **[Actor or event]** acts on **[asset]** via **[entry point/weakness/condition]**, compromising **[security attribute]**, leading to **[business consequence]**.

Example matrix:

| Risk ID | Asset | Scenario | Attribute and Consequence | Proposed Control |
| --- | --- | --- | --- | --- |
| R-01 | A-001: transactions | User B guesses A's `accountId`; API only validates token | I, C: unauthorized transaction or account exposure | Object-level authorization, deny by default |
| R-02 | A-001, worker | Message broker replays event; worker lacks duplicate protection | I: double financial impact | Idempotency and transaction boundary |
| R-03 | A-005: keys | Compromised workload uses key beyond scope | C/I: data decryption or forgery depending on key type | KMS IAM, separation of duties, rotation, auditing |
| R-04 | A-006: backups | Attacker deletes both production and backups using shared admin rights | A/I: loss of valid recovery capability | Privilege separation, copy protection, restore testing |
| R-05 | A-007: audit logs | Production-privileged user alters/deletes investigation logs | I: untrustworthy evidence, hindered detection | Log immutability as needed, separate privileges, retention |
| R-06 | A-008: CI/CD | Pipeline token leaked and used to deploy forged build | I/C/A: compromise of multiple production services | Least privilege, pipeline controls, artifact provenance |
| R-07 | Provider integration | Provider changes retry behavior or suffers prolonged outage | I/A: indeterminate transaction state, delayed processing | Timeouts, reconciliation, circuit breaker, and response plan |

Priority must be calculated per the organization's methodology, combining **impact, likelihood, existing controls, and exposure**. High asset value increases consequences but does not automatically create high exploitation probability.

### 10.1. Risk Before and After Treatment

Distinguish between:

- **Initial/inherent risk:** scenario before accounting for the effectiveness of controls within the assessment methodology scope.
- **Residual risk:** risk level after accounting for controls **actually implemented with evidence of effectiveness**, as well as uncertainties.
- **Target risk:** desired level after deploying new measures; merely a plan until verified.

For example, the team plans to implement object-level authorization for R-01. Before code and tests exist, risk reduction can be planned, but **it must not be reported as fully reduced based solely on an ADR or ticket**.

## 11. From Assets to Security Requirements and Evidence

A traceability map helps security assurance answer: **"What evidence shows that critical assets are protected as intended?"**

```mermaid
flowchart LR
    A["Asset + value"]
    A --> P["CIA objective / impact"]
    P --> R["Risk scenario"]
    R --> Q["Security requirement"]
    Q --> C["Control"]
    C --> T["Verification / audit"]
    T --> E["Evidence: version, scope, result"]
    E --> D["Assurance claim and decision"]
    D --> M["Monitoring / reassessment"]
    M --> A
```

Example for **asset A-001 — transaction integrity**:

| Step | Example |
| --- | --- |
| Asset | A-001: data and correctness of money transfer orders |
| Security objective | Only authorized users create orders; no order causes unintended double financial impact |
| Threat/risk | R-01: unauthorized access; R-02: duplicate event processing |
| Requirement | REQ-01: server-side authorization check; REQ-02: idempotent processing by business ID |
| Control | CTRL-01: object-level AuthZ; CTRL-02: atomic duplicate handling |
| Verification | Negative authorization tests; concurrent retry tests; code/config review |
| Evidence | Test report tied to build, config, timestamp, test data, results, and limitations |
| Claim | "Transactions are protected per REQ-01/REQ-02 within the evaluated build and scenarios" |
| Residual risk | Untested call paths or integration cases, if any, must be explicitly stated |

Assurance does not prove that **all attacks are impossible**. It provides a scoped, evidence-backed argument that defined objectives are met, clearly indicating unverified areas and residual risk.

### 11.1. Characteristics of Valuable Evidence

A scan result or test report is useful only when it includes:

- **Relevance:** verifies the exact control tied to the asset and risk scenario.
- **Coverage:** includes business flows, permissions, negative cases, and necessary failure/retry cases.
- **Versioning:** build/commit, configuration, and environment tested.
- **Provenance and integrity:** who/what tool produced it, where it is stored, and whether it is re-verifiable.
- **Validity period:** collection timestamp and which changes invalidate the results.
- **Limitations:** dependencies, assumptions, assets, or paths not yet tested.
- **Reviewer:** who reviewed and takes responsibility for conclusions, and who decides risk under authority.

For instance, an API returning HTTP 403 when user B accesses user A's account **is not enough** if it rejected due to a bad token or if background worker paths were untested. You must verify the actual authorization mechanism is invoked across relevant paths.

## 12. Assurance Evidence Assets Also Need Protection

Asset registers, threat models, test reports, audit logs, and risk acceptance records are often overlooked because they sit outside normal user flows. Yet these assets support **decision-making and demonstrating accountability**.

| Assurance Asset | Risk If Lost/Compromised | Measures to Consider |
| --- | --- | --- |
| Asset/risk register | Missed assets and owners, misclassification | Controlled write access, change auditing, periodic review |
| Security test reports | "Fail" altered to "pass," old results lost | Artifact management, access controls, build provenance |
| Audit logs | Lost trails or sensitive data exposed | Centralized logging, restricted access, integrity protection, retention |
| Threat model/ADR | Decisions misunderstood, outdated assumptions reused | Versioning, ownership reviews, links to change requests |
| Risk acceptance records | Expired exceptions or signed without authority | Approval records, expiry/review triggers, audit trail |
| Config/IaC copies | Sensitive config exposed or evidence out of sync with production | Access control, commit/version traceability, drift detection |

A system may be relatively well protected, yet **the assurance program fails** if it cannot prove which build was tested, who approved an exception, or whether evidence was altered.

## 13. Managing the Asset Lifecycle

The asset inventory must reflect the **actual life** of systems and data.

| Stage | Management Questions | Controls and Evidence to Consider |
| --- | --- | --- |
| Proposal/procurement | What data will be processed, and who are the dependencies? | Purpose review, initial risk assessment, owner |
| Design | What are the trust boundaries, data flows, and required controls? | Threat model, ADR, security requirements |
| Deployment | Do configs and permissions match the approved baseline? | IaC review, identity checks, security tests |
| Operations | Are inventory, controls, and evidence still accurate? | Monitoring, access review, drift detection |
| Change | Have APIs, data flows, owners, or providers changed? | Change impact assessment, asset register update, retest |
| Handover | Who is the new owner, and who holds credentials and evidence? | Handover records, update permissions, responsibility review |
| Decommissioning | Have endpoints stopped, permissions been revoked, and data/copies been handled? | Decommission plan, deletion/retention evidence, key revocation |

### 13.1. "Shadow" Assets and Orphan Assets

- **Shadow IT:** applications, scripts, cloud accounts, or SaaS used outside approved processes; may process sensitive data without defined controls and owners.
- **Orphan assets:** components that still exist or retain access permissions after a project ends, an owner changes teams, or a feature is retired.
- **Stale evidence:** records that still exist but describe outdated versions, networks, data, or owners.

To reduce risk, regularly reconcile the inventory against live sources: cloud resources, IAM, endpoints, repositories, deployment records, billing, CMDB, and contracts. A polished asset register that omits unregistered production components **creates no assurance**.

## 14. Outsourced Assets and Shared Responsibility

When using cloud, SaaS, Identity Providers, or payment services, document both **internal assets and external dependencies**.

For example, when using a managed database service:

- The provider may be responsible for certain physical infrastructure or underlying platform controls.
- The customer may still be responsible for schemas, application authorization, access configuration, secret management, data classification, and backups depending on the contract/service model.
- Exactly who owns which control must be determined from the **specific service agreement and configuration scope**; one model cannot be assumed across all providers.

Questions to ask:

1. Which assets and data does the provider process, and where?
2. How are data ownership, access rights, retention periods, and deletion rights defined?
3. Who operates the controls; what evidence can be requested, and how is evidence scope limited?
4. Who notifies on incidents, provides logs, and assists investigation and recovery?
5. Is there a safe way to extract data, revoke accounts/keys, and terminate the contract?
6. Does the provider have other critical dependencies requiring assessment?

Provider certifications or audit reports can serve as a **source of evidence**, but they do not prove all customer-side configurations are correct or all application risks are mitigated.

## 15. End-to-End Example: Assets of a Java/Spring Boot Transfer API

### 15.1. Context

A platform exposes `POST /api/transfers` and lets users view order history and schedule recurring transfers. The backend runs on Spring Boot and uses a database, message broker, worker, Identity Provider, key manager, and payment provider.

If the team lists only "application server, database," many critical risks may be missed.

### 15.2. Identifying Primary and Dependent Assets

**High-value assets to protect:**

- **A-001:** correctness of transfer orders, amounts, and transaction status.
- **A-002:** customer identity and account information.
- **A-003:** continuity and recoverability of the money transfer function.
- **A-004:** investigability and reconciliation of sensitive operations.

**Supporting assets:**

- Transfer API and logic enforcing permissions/transaction limits.
- Primary database and replicas, backups, migration scripts.
- Event broker, worker, idempotency mechanisms, reconciliation.
- Identity Provider, token signing/verification keys, workload identities.
- CI/CD, artifact registry, deploy credentials, IaC.
- Logging, SIEM/alerting, runbooks, operational permissions.
- Payment partners and associated contracts/dependencies.

### 15.3. Selecting Different Security Objectives by Asset

| Asset | Priority Objective | How to Verify |
| --- | --- | --- |
| Transaction correctness | I: no unauthorized or unintended duplicate transfers | AuthZ, concurrency, retry, and reconciliation tests |
| User profiles | C: no data exposure to other users/tenants | Object-level authorization tests, IAM review, log inspection |
| Application keys | C/I: not exposed or misused | KMS/secret store permission review, rotation checks |
| Payment availability | A: meet approved downtime objectives | Load/failure testing, failover/restore drills |
| Audit logs | I: sufficient provenance, tamper-resistant | Write/delete permission review, transaction chain retrieval tests |
| Deploy pipeline | I: only approved artifacts reach production | CI/CD permissions, provenance, deployment review |

### 15.4. From a Finding to Updating the Inventory

During testing, the team discovers that when the broker replays an event, two parallel workers may call the partner twice.

Remediation approach:

1. **Reconcile assets:** A-001 (transaction correctness) and related worker/broker/provider components.
2. **Record risk scenario:** duplicate event + race condition → unintended financial impact.
3. **Identify owners:** service/risk owner accountable for decisions; Engineering and Platform accountable technically.
4. **Design and implement:** review transaction boundaries, idempotency keys, and deduplication; consider partner reconciliation.
5. **Verify:** concurrent retry/failure tests on the new release candidate, storing full versions and results.
6. **Reassess:** update residual risk, assurance claims, and release decision; escalate to proper authority if thresholds are exceeded.

**Key takeaway:** finding a bug does not merely create a ticket for a single Java class. It reveals a business asset and dependency chain that must be **properly modeled, protected, and verified** in the assurance program.

### 15.5. Post-Release

Suppose the product team adds a feature exporting transaction history to an analytics partner. The inventory must be updated with:

- New data flow and vendor.
- Scope of shared data and intended purpose.
- Trust boundaries, connection accounts, keys, and revocation capability.
- New C/I/A risks, obligations, and controls.
- Verification evidence tied to the new version.

Reusing a prior pentest report without analyzing changes leaves assurance conclusions without sufficient basis for the **new scope**.

## 16. Auditing Asset Inventory Quality

For the inventory to genuinely support risk management and security assurance, evaluate **coverage, accuracy, freshness, and ownership**.

| Question | Evidence or Check |
| --- | --- |
| Does it cover live running systems? | Reconcile cloud inventory, endpoints, repositories, IAM, and service discovery |
| Does every critical asset have an owner? | List unowned assets; confirm accountable individuals |
| Are classifications based on consequences? | BIA, C/I/A rationale, data classification, and business review |
| Is there a dependency map? | Data-flow diagrams, call graphs, vendors, and trust boundaries |
| Do assets have appropriate controls? | Asset → risk → requirement → control mapping |
| Is there sufficient evidence of effectiveness? | Test/review/audit records with build, scope, results, and limitations |
| Is the inventory current? | Verification dates, change reconciliation, drift alerts |
| Are backups, logs, secrets, CI/CD covered? | Check commonly overlooked supporting assets |
| Are end-of-lifecycle assets controlled? | Evidence of permission revocation, service shutdown, policy-compliant data deletion/retention |

### 16.1. Useful Metrics

Some suggested metrics:

- **Owner coverage:** percentage of critical assets with confirmed owners and custodians.
- **Classification coverage:** percentage of information assets classified with documented rationale.
- **Evidence coverage:** percentage of critical assets/risks with valid corresponding controls and evidence.
- **Inventory freshness:** percentage of records verified within a cycle appropriate to risk level.
- **Unknown asset count:** assets discovered from cloud/IAM/network lacking governance records.
- **Orphaned identities/assets:** identities or resources without a clear manager.
- **Unresolved critical dependencies:** critical dependencies lacking mitigation plans or verification.
- **Retirement completeness:** percentage of decommissioned assets with evidence of permission revocation, data handling, and key revocation.

Metrics must help **prioritize closing gaps**, not incentivize deleting incomplete records to inflate percentages. 100% coverage over an incomplete inventory does not mean 100% of system assets are managed.

## 17. Common Mistakes

| Mistake | Why It Is Dangerous | How to Improve |
| --- | --- | --- |
| Inventorying only computers and servers | Misses data, business processes, permissions, and dependencies | Start from business objectives, follow data flows |
| Using system names instead of an asset catalog | Obscures which assets truly matter or have different consequences | Separate information, services, identities, data, and controls |
| Confusing "production" with "critical" | Misprioritization, allocating resources misaligned with impact | Analyze C/I/A consequences and BIA |
| Not assigning owners | Nobody updates, fixes, or accepts risks | Clearly assign business/risk owners and custodians |
| Ignoring backups, logs, secrets, pipelines | Attackers can pivot through supporting paths to core assets | Draw dependency maps and inspect privileged paths |
| Listing data only in the primary database | Misses data in caches, exports, logs, and backups | Track data lifecycle and copies |
| Assuming cloud/SaaS handles everything | Neglects customer-side configuration and access duties | Document shared-responsibility mapping and evidence |
| Marking "protected" just because a policy exists | Lacks evidence that controls work | Attach acceptance criteria, tests, audits, and evidence |
| Ignoring environment and version | Old report misapplied to production | Bind scope/version, triggers, and re-verification |
| Not closing assets upon retirement | Residual resources, permissions, and data remain | Decommission process and completion evidence |

## 18. Practical Checklist

When starting an assessment of a new system, use this list as a starting point:

- [ ] Are **business objectives, scope, environments, and versions** clearly defined?
- [ ] Are business and information assets listed, rather than just servers/applications?
- [ ] Are supporting assets identified: identities, keys, secrets, backups, logs, CI/CD, vendors?
- [ ] Are data flows, trust boundaries, and dependency relationships mapped?
- [ ] Does every critical asset have a business/risk owner and technical custodian?
- [ ] Do C/I/A classifications and criticality ratings include impact-based rationale?
- [ ] Are crown jewels and blast radii of shared components identified?
- [ ] Are there risk scenarios linking assets, attack paths, consequences, and controls?
- [ ] Do critical controls have requirements and **verifiable evidence**?
- [ ] Does evidence reflect the exact build, configuration, environment, time, and limitations?
- [ ] Is there a process to detect new assets, shadow IT, and drift against the inventory?
- [ ] Is there monitoring for changes in owners, vendors, data flows, permissions, or end of lifecycle?
- [ ] Are residual risks and exceptions escalated to proper authority with review deadlines?

This checklist is a supporting tool and does not replace the organization's risk analysis methodology or applicable legal/contractual obligations for each data type.

## 19. Applied Exercises

**Exercise 1 — Finding truly critical assets.** A hospital application has a web portal, API, database, image store, Identity Provider, and notification system. List at least four business/information assets and six supporting assets; explain why components have different C/I/A impacts. You do not need to preset fixed impact thresholds for a real system.

**Exercise 2 — Assets in data flows.** Draw a data-flow diagram for an "export orders to CSV" feature across an API, object storage, email, and analytics tools. Which data copies and access accounts are easily forgotten? Assign an owner to each asset group.

**Exercise 3 — Asset register.** Create five asset records with ID, description, owner, custodian, location, C/I/A, dependencies, controls, evidence, review date, and reassessment triggers.

**Exercise 4 — BIA.** For a transaction database and backup store, describe time-based consequences of availability loss; state what business information is needed to set RTO/RPO and how to prove recovery capability.

**Exercise 5 — Traceability.** For the risk of a user reading another customer's profile, build the chain asset → risk → requirement → control → negative tests → evidence → residual risk. State at least two evidence limitations.

**Exercise 6 — Dependency changes.** The authentication provider changes its token issuance mechanism. Identify potentially affected assets and claims, which checks must be re-run, and who participates in decisions.

**Exercise 7 — Assurance assets.** An employee has permission to delete old security test results from storage. Analyze the impact on integrity and auditability, and propose controls and verification checks.

## 20. Conclusion

In risk management, **assets to protect** answer the fundamental question: *what has value, what consequences follow loss of confidentiality, integrity, or availability, and who is accountable?* Asset identification must trace from business capabilities and information down to dependent components, including identities, keys, pipelines, backups, logs, and assurance artifacts.

For **SECURITY_SECURITY_ASSURANCE**, an asset inventory becomes truly useful only when it connects **asset → protection objective → risk → requirement → control → verification → evidence → decision and reassessment**. That chain enables an organization to demonstrate with grounded evidence that critical assets are protected at an appropriate level while clearly exposing what remains unverified and requires further remediation.
