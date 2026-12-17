# Cloud Risk Governance

## Scenario Introduction

The hypothetical company **Sao Mai Digital** provides an e-commerce platform and order management service for enterprise customers. Previously, the system ran on infrastructure at an outsourced data center. The company decided to migrate its customer portal, APIs, order processing services, and analytics data warehouse to a cloud platform to increase scalability, shorten deployment times, and improve resilience.

The transformation program involves multiple teams: technology, operations, information security, risk management, legal, procurement, customer care, and the cloud service provider. Some components are managed directly by Sao Mai; some are operated by the provider; and several functions integrate with identity providers, payment gateways, and security monitoring services.

After the initial phase, the platform operates stably and meets deployment targets. However, a GRC review reveals several issues: responsibilities between customer and provider have not been translated into a sufficiently clear control matrix; several administrative accounts have not completed access reviews; recovery evidence does not cover all services; contracts do not clarify notification timelines for certain incident types; and there is no impact assessment process when the provider changes subprocessors or processing locations.

Executive management requests an accountable cloud risk governance program in which every risk is tied to assets, scenarios, owners, controls, treatment decisions, residual risk, and evidence. This lesson uses a hypothetical scenario to illustrate how to connect components of information security risk management into a practical program.

> **Note on Scenario Data:** Organization names, metrics, risk ratings, service targets, and contractual terms in this lesson are hypothetical for educational purposes. They do not describe any real enterprise or vendor, nor do they represent legal conclusions or universal benchmarks for all organizations.

## 1. Business Context and Migration Objectives

### 1.1. Organizational Operations

Sao Mai Digital operates a platform enabling customers to create orders, track transaction statuses, manage users, and receive reports. The service runs continuously for multiple businesses. The platform stores account information, contact details, order data, activity histories, and operational data. Payments are processed by a specialized partner; Sao Mai receives transaction statuses and reference codes necessary for business workflows.

Business objectives of the cloud program include:

- Scaling capacity during seasonal or campaign traffic spikes.
- Reducing provisioning times for new environments and version deployments.
- Increasing resilience when a service component or region experiences an outage.
- Standardizing monitoring, configuration management, and access management.
- Maintaining data traceability and customer support throughout the service lifecycle.
- Controlling usage-based costs and avoiding unmanaged dependencies.

### 1.2. Migration Scope

The migration program moves the following components to the cloud:

| Component | Role | Related Data or Privileges | Hypothetical Criticality |
|---|---|---|---|
| Customer portal | User interface and account management | Account details, profiles, and order statuses | High |
| API gateway | Request intake and routing | Tokens, transaction metadata, and request payloads | High |
| Order processing service | Business processing and status updates | Orders, customers, transaction history | Critical |
| Managed database | Stores primary business data | Customer and order data | Critical |
| Object storage | Stores attachments, reports, and exports | Business files and exported data | High |
| Analytics system | Generates reports and trend analytics | Standardized or de-identified data per purpose | Medium to high |
| IAM and identity services | Manages users and administrative rights | Identities, permission groups, credentials | Critical |
| KMS and secrets management | Protects keys and application secrets | Encryption keys, tokens, and secrets | Critical |
| Logging and SIEM | Collection, correlation, and alerting | Access, operational, and security logs | High |
| Backup and recovery | Service backup and restoration | Data and configuration copies | Critical |

### 1.3. Scope and Boundaries

The cloud risk assessment focuses on production environments, directly supporting components, and vendors with access to or processing data within service scope. Testing environments are included when they hold real data, connect to production, or possess privileges capable of impacting production.

Scope also covers access provisioning, change, deployment, backup, incident response, vendor management, cost tracking, and service decommissioning processes. Activities outside the cloud program must still be documented as dependencies or assessment boundaries to avoid overly broad coverage claims.

## 2. Identifying Context, Stakeholders, and Risk Appetite

### 2.1. Stakeholders

| Stakeholder | Primary Concern | Information to Provide |
|---|---|---|
| Executive management | Service continuity, accountability, and overall risk level | Critical risks, trends, decisions, and resources |
| Service owners | Service quality, customer experience, and costs | SLAs, incidents, changes, and recovery plans |
| Data owners | Classification, processing purpose, access, and retention | Data flows, permissions, locations, and protection evidence |
| Information security | Technical controls, monitoring, and response | Architecture, configurations, logs, vulnerabilities, and incidents |
| Risk management/GRC | Appetite, assessment methodology, and tracking | Risk register, exceptions, treatments, and reports |
| Legal/compliance/privacy | Obligations and contractual conditions | Requirement sources, applicability scope, and decision history |
| Procurement/vendor management | Terms, capabilities, and vendor performance | SLAs, assurance reports, changes, and remediation |
| Operations and development | Deployment, change, and recovery capabilities | Runbooks, configurations, pipelines, and test results |
| Customers | Data protection, availability, and transparency | Service commitments, incident notifications, and appropriate evidence |
| Cloud provider | Infrastructure and assigned service operations | Responsibility scope, reports, notifications, and support |

### 2.2. Illustrative Risk Appetite

Executive management agrees on several risk appetite principles for the service:

- Zero tolerance for intentional unauthorized access to customer data where the organization can implement reasonable preventive or detective controls.
- Zero tolerance for untraceable shared administrative accounts in production.
- Service disruptions accepted only within approved limits per process.
- Residual risks accepted only with an owner, rationale, expiration date, and appropriate approval level.
- Internal decisions cannot waive non-waivable legal or contractual obligations.
- Controlled operational risk accepted when testing changes, provided scope, data, duration, and rollback capability are bounded.

These principles must be translated into thresholds and decision authorities in organizational policy. They do not constitute a universal scoring scale for all enterprises.

### 2.3. Recovery and Service Targets

For the order processing system, the hypothetical scenario sets a recovery time target within four hours and a maximum data loss limit of fifteen minutes for critical transaction data. Service availability targets are managed via separate SLAs. These targets must be confirmed by business owners, linked to business impact analysis, and verified through exercises; they cannot rely solely on provider service configurations.

## 3. Cloud Architecture and Shared Responsibility Model

### 3.1. Service Models

In this scenario, Sao Mai uses a mix of cloud capabilities:

- Infrastructure services to deploy certain components requiring OS and network control.
- Managed platform services for databases, queues, and certain application components.
- Object storage, backup, key management, and monitoring services.
- External software services for identity, payments, and operational support.

Each service model carries distinct responsibility boundaries. When using managed services, the provider may be responsible for operating the underlying platform, but Sao Mai must still properly configure permissions, data, connectivity, classification, monitoring, and service usage.

### 3.2. Primary Data Flow

```mermaid
flowchart LR
    U[Customers] --> W[Customer portal]
    W --> A[API gateway]
    A --> O[Order processing service]
    O --> D[(Managed database)]
    O --> P[Payment partner]
    O --> S[Object storage]
    I[Identity provider] --> W
    I --> A
    K[KMS and secrets] --> O
    D --> B[Backup and recovery]
    S --> B
    W --> L[Logging and SIEM]
    A --> L
    O --> L
    D --> L
```

The diagram is a high-level model. During actual implementation, administrative flows, vendor support flows, private networks, redundancy zones, development systems, deployment pipelines, and inter-organizational connections must be added.

### 3.3. Shared Responsibility Model

The shared responsibility model describes the cloud provider's tasks and the customer's tasks. Exact boundaries depend on service type and contractual terms.

| Domain | Cloud Provider Typically Responsible For | Sao Mai Typically Responsible For |
|---|---|---|
| Data center protection | Physical facilities, access control, and physical infrastructure | Verifying report scope and service conditions |
| Underlying infrastructure | Hardware, virtualization layer, and foundational services per delivery model | Selecting, configuring, and properly using services |
| Operating system | Varies by IaaS/PaaS; may cover platform only | Patching and configuring where customer-managed |
| Identity and access | Providing IAM mechanisms and securing the platform | Managing users, roles, MFA, least privilege, and reviews |
| Data | Protecting storage infrastructure per service | Classification, purpose, access rights, encryption, retention, and deletion |
| Network and configuration | Providing network capabilities and foundational controls | Designing segmentation, access rules, and connection configurations |
| Logging | Providing log services per contract | Enabling log sources, selecting scope, retention, alerting, and handling |
| Backup | Providing backup features or services per selection | Designing policies, checking completeness, and testing restores |
| Incident response | Investigating provider-scope infrastructure and notifying per terms | Triaging impact on organization/customers and executing internal response |
| Subcontractors | Managing provider supply chain per commitments | Assessing changes, data, dependencies, and audit rights |

### 3.4. Risks of Misunderstanding Responsibilities

If operations teams assume the cloud provider automatically enables all security controls, customer-side configurations may be left unconfigured. Conversely, if the organization assumes it must self-manage components already owned by the provider, duplicate effort may arise while failing to verify the right evidence. Responsibility matrices must be documented per service rather than relying on one generic diagram for the entire cloud.

## 4. Identifying Assets, Data, and Dependencies

### 4.1. Asset Inventory

GRC collaborates with architecture and operations to build an asset inventory. Each asset has an identifier, owner, environment, criticality tier, processed data, dependencies, and related vendors.

| Asset ID | Asset | Owner | Data/Function | Key Dependencies |
|---|---|---|---|---|
| AST-101 | Customer portal | Product owner | Account profiles and orders | IAM, API gateway, database |
| AST-102 | API gateway | Platform owner | Tokens and request routing | IAM, network, logging |
| AST-103 | Order service | Application owner | Order processing | Database, queue, KMS |
| AST-104 | Order database | Data owner | Primary business data | KMS, backup, network |
| AST-105 | Object storage | Data owner | Attachments and reports | IAM, KMS, backup |
| AST-106 | IAM | Identity owner | Identities and permissions | Identity provider, logging |
| AST-107 | KMS | Security owner | Encryption keys | IAM, secrets, recovery process |
| AST-108 | SIEM/log platform | Security operations owner | Logs and alerts | Log sources, network, storage |
| AST-109 | Backup service | Infrastructure owner | Data and configuration copies | Database, object storage, KMS |

### 4.2. Data Classification

The organization identifies data categories in scope:

- Customer account information and contact details.
- Order data and transaction statuses.
- Reference codes from the payment partner.
- Customer-uploaded attachments and reports.
- Access logs, application logs, and security events.
- Application secrets, tokens, keys, and sensitive configuration data.

Each category requires an owner, processing purpose, classification tier, storage location, retention period, access rights, and sharing conditions. Sensitive payment data is assumed to be processed by the payment partner; Sao Mai must verify actual flows to ensure its systems do not store or receive data beyond intended scope.

### 4.3. Dependency Identification

A service may depend on IAM, DNS, KMS, networking, logging, payment providers, and support teams. If a shared dependency is disrupted, multiple functions may be affected simultaneously. Dependency inventories help identify single points of failure, recovery order, and concentration risks.

### 4.4. Verifying Completeness

The inventory must be reconciled against cloud accounts/subscriptions, CMDB, deployment repositories, IAM systems, contracts, network diagrams, and vendor lists. A spreadsheet maintained independently by one team should not be treated as a complete source without cross-checking other sources.

## 5. Identifying Cloud Risk Scenarios

Instead of merely listing technical vulnerabilities, the assessment team builds scenarios describing cause, event, and consequence. Scenarios must tie to assets, data, services, and business objectives.

### 5.1. Unauthorized Access Scenario

Because administrative accounts hold broad privileges and some access sessions lack MFA protection, exposed credentials could be used to access production, alter configurations, or read customer data.

### 5.2. Storage Misconfiguration Scenario

Because object storage access policies are not thoroughly checked during deployment, data or attachments could be accessed beyond intended scope, leading to information disclosure and remediation obligations.

### 5.3. Data Loss or Failed Recovery Scenario

Because backups are configured without full-service recovery testing, accidental deletion, data corruption, or disruption could prevent the organization from recovering within approved targets.

### 5.4. Shared Component Vulnerability Scenario

Because a shared platform component or library contains a critical vulnerability and impact assessment is incomplete, multiple services could be affected before the organization deploys mitigations.

### 5.5. Insufficient Detection Scenario

Because log sources are not uniformly enabled, retention is insufficient, or alerts lack owners, anomalous activity may go undetected promptly, prolonging investigation and recovery times.

### 5.6. Vendor Risk Scenario

Because a vendor changes subprocessors or processing locations without timely notice to Sao Mai, data could be processed under conditions differing from initial assessments and contracts.

### 5.7. Cloud Outage Scenario

Because of a regional outage, configuration error, or shared identity dependency, the platform may become unavailable to customers for longer than the recovery target.

### 5.8. Cost Overrun Scenario

Because resources are provisioned without owners, limits, or alerts, rapid cloud usage growth drives costs above budget and could impact service sustainability.

## 6. Risk Assessment and Treatment Prioritization

### 6.1. Qualitative Assessment Method

Sao Mai uses an illustrative 1–5 scale for likelihood and impact. Risk score = Likelihood × Impact. The organization defines specific score bands and criteria in its internal methodology; the table below only illustrates recording format.

| Score | Likelihood | Impact |
|---|---|---|
| 1 | Rare, requiring multiple special conditions | Negligible, localized impact |
| 2 | Unlikely, mitigating controls exist | Minor, recoverable in routine operations |
| 3 | Possible under normal operating conditions | Significant, affects customers or important processes |
| 4 | Likely or indicators already observed | Major, significant disruption or critical data impact |
| 5 | Frequent or easily triggered | Severe, widespread impact or critical objectives affected |

### 6.2. Illustrative Risk Register

| Risk ID | Scenario | Assets | Likelihood | Impact | Inherent Score | Priority |
|---|---|---|---:|---:|---:|---|
| CR-01 | Administrative account compromised | IAM, production | 3 | 5 | 15 | High |
| CR-02 | Object storage permissions misconfigured | Object storage | 3 | 5 | 15 | High |
| CR-03 | Unable to restore data within target | Database, backup | 3 | 4 | 12 | High |
| CR-04 | Shared component vulnerability not remediated timely | API, runtime, platform | 3 | 4 | 12 | High |
| CR-05 | Missing logs delay detection and investigation | SIEM, applications | 3 | 4 | 12 | High |
| CR-06 | Subprocessor change alters data risk | Vendor service | 2 | 4 | 8 | Medium-High |
| CR-07 | Cloud outage disrupts service beyond target | Overall platform | 2 | 5 | 10 | High |
| CR-08 | Cloud costs spike unexpectedly | Cloud resources | 3 | 3 | 9 | Medium |

Scores aid comparison and prioritization, but do not replace judgment. A mandatory obligation, a severe-impact risk, or an unacceptable appetite condition may require action even if multiplication yields a modest score.

### 6.3. Distinguishing Inherent and Residual Risk

Inherent risk is assessed before factoring in relevant controls. Residual risk reflects the state after considering controls that are actively operating with evidence. Planned controls not yet implemented must not be counted as reducing risk. Organizations should also record target risk separately once actions are completed.

### 6.4. Quantitative Analysis Supporting Decisions

For critical risks, the team may estimate loss ranges to compare against control costs. For instance, hypothetically, a disruption or data disclosure scenario could cause losses of 1 to 3 billion VND per event, with expected frequency of 0.2 to 0.4 events per year. The annualized loss expectancy range would then be roughly 200 million to 1.2 billion VND.

This is only an illustrative estimate with high uncertainty. In actual practice, data sources, calculation methods, frequency assumptions, and direct/indirect costs must be stated while avoiding double-counting loss components. Quantitative analysis informs investment decisions rather than creating false precision.

## 7. Selecting Risk Treatment Options

For each scenario, the risk owner evaluates four treatment options: mitigate, avoid, transfer, or accept. Transferring via contracts or insurance does not eliminate all accountability and operational risk.

### 7.1. CR-01 – Administrative Access

**Option:** enforce MFA for administrative access, use individual identities, apply least privilege, grant time-bound access, manage emergency accounts, log sessions, and review permissions periodically.

**Owner:** Identity owner and platform owner.

**Evidence:** IAM policy, role inventory, MFA configuration, approval tickets, access logs, review results, and revocation proof.

**Completion criteria:** no shared administrative accounts remain without valid exceptions; all in-scope administrative access paths are verified.

### 7.2. CR-02 – Object Storage Configuration

**Option:** use default configurations restricting public access, segregate buckets by purpose, review policies, encrypt, run automated configuration checks, and monitor permission changes.

**Owner:** Cloud security owner and data owner.

**Evidence:** configuration baselines, posture check results, policies, change logs, and access check samples.

**Completion criteria:** every in-scope bucket has an owner, classification, reviewed permissions, and alerts on baseline drift.

### 7.3. CR-03 – Backup and Recovery

**Option:** define RTO/RPO per service, classify data, protect copies, segregate deletion permissions, conduct periodic restore tests, and execute full business-flow recovery exercises.

**Owner:** Infrastructure owner and business continuity owner.

**Evidence:** backup schedules, logs, retention policies, test results, exercise minutes, and actual recovery times.

**Completion criteria:** testing proves services recover within approved targets with consistent data.

### 7.4. CR-04 – Shared Component Vulnerabilities

**Option:** maintain a component inventory, monitor advisories, triage by severity and exploitability, set remediation SLAs, test patches, and apply interim mitigations when patching is not immediately possible.

**Owner:** Application security owner and platform owner.

**Evidence:** inventory, scan results, remediation tickets, change approvals, and post-patch verification results.

**Completion criteria:** in-scope components have owners, vulnerabilities are handled per SLA, and exceptions are time-bound with compensating controls.

### 7.5. CR-05 – Insufficient Detection

**Option:** define mandatory log sources, synchronize time, protect integrity, retain appropriately, build alert use cases, and rehearse investigation procedures.

**Owner:** Security operations owner.

**Evidence:** log source inventory, configurations, dashboards, alerts, investigation tickets, and test results.

**Completion criteria:** critical sources are connected, alerts have owners, and test events are detected within target.

### 7.6. CR-06 – Subprocessors and Data Processing Changes

**Option:** update subprocessor inventories, include change notification clauses, perform due diligence before approval, require flow-down of obligations, and secure appropriate audit rights.

**Owner:** Vendor manager, legal, and privacy owner.

**Evidence:** contracts, subprocessor lists, impact assessments, change notifications, and assurance reports.

**Completion criteria:** changes are traceable, assessed prior to taking effect where contractually required, and decided by authorized roles.

### 7.7. CR-07 – Cloud Outage

**Option:** design redundancy aligned with service targets, identify common dependencies, rehearse regional failover or recovery, and maintain customer communication and transition plans.

**Owner:** Service owner and business continuity owner.

**Evidence:** BIA, redundancy architecture, runbooks, exercise results, SLAs, and incident reports.

**Completion criteria:** plans are tested across appropriate scope and key dependencies have accountable owners.

### 7.8. CR-08 – Cloud Costs

**Option:** tag resources with owners and labels, configure budgets and alerts, review anomalies, check unused resources, and approve high-impact changes.

**Owner:** FinOps lead and service owner.

**Evidence:** cost reports, service allocations, alerts, budget decisions, and optimization results.

**Completion criteria:** critical resources have owners and monitoring thresholds; cost exceptions are approved.

## 8. Control Design and Operating Model

### 8.1. Preventive Controls

- Individual identities for users and administrative accounts.
- MFA and least privilege.
- Environment and network segmentation by function.
- Security configuration baselines for cloud services.
- Secrets and key management via approved services.
- Change processes with risk assessment, testing, and approval.
- Code, dependency, and configuration checks in deployment pipelines.
- Data classification and approval of sharing flows.

### 8.2. Detective Controls

- Log collection from IAM, APIs, databases, storage, and control planes.
- Alerts on permission changes, public configurations, or anomalous admin activity.
- Scheduled vulnerability scans and posture checks.
- Reconciliation of accounts and assets against authoritative sources.
- Tracking SLAs, KRIs, assurance findings, and vendor incidents.
- Reviewing overdue remediation actions.

### 8.3. Corrective and Recovery Controls

- Incident response and impact triage procedures.
- Revoking credentials or secrets suspected of exposure.
- Restoring data and services from verified copies.
- Rolling back changes and isolating affected components.
- Communication plans for customers and stakeholders.
- Root cause analysis and preventive action tracking.

### 8.4. Governance Controls

Technical controls must be supported by policies, role assignments, training, exception management, vendor reviews, independent assurance, and leadership reporting. Without owners or decision authority, tools may generate numerous alerts with no one accountable for action.

## 9. Cloud Vendor Governance

### 9.1. Vendor Tiering

The cloud provider is rated high criticality because it supports multiple services, stores data, and heavily impacts operational capability. Identity, payment, monitoring, and subprocessor vendors are also tiered by data, access privileges, substitutability, and dependency level.

### 9.2. Contractual Content to Manage

- Service scope, responsibilities, and shared responsibility boundaries.
- SLAs, incident notification timelines, and communication channels.
- Audit rights or receipt of appropriate assurance reports.
- Data protection, processing locations, and subprocessor management.
- Support access rights, logging, and evidence preservation.
- Backup, recovery, business continuity, and incident support.
- Notification of material service changes or conditions.
- Data return, deletion, transition assistance, and termination.

Specific clauses must be confirmed by legal counsel against actual contracts. The list above represents governance items to review, not verbatim legal templates.

### 9.3. Periodic Monitoring

| Item | Hypothetical Frequency | Internal Owner | Evidence |
|---|---|---|---|
| SLA and service availability | Monthly | Service owner | SLA reports, incidents, and downtime records |
| Critical vulnerabilities and findings | Monthly or event-driven | Security owner | Vulnerability reports and remediation plans |
| Assurance reports/certifications | Annually or upon change | GRC/vendor manager | Reports, scope, and exceptions |
| Subprocessors/locations | Upon notification and periodic review | Vendor manager/legal | Lists and change assessments |
| Recovery and continuity | Per test schedule | Business continuity owner | Exercise results and actions |
| Remediation actions | Monthly | Risk owner | Action tracker and verification evidence |

Frequencies must be adjusted by contract, risk level, and changes. Severe incidents or material changes must trigger off-cycle reviews.

### 9.4. Evaluating Assurance Reports

When receiving vendor reports, Sao Mai checks covered legal entities and services, reporting periods, locations, exceptions, findings, complementary user entity controls, and post-period changes. If a report does not cover services in use or is outdated, supplemental evidence or alternative assessments must be requested.

## 10. Exception Management and GRC Workflow

### 10.1. Cases Requiring Exceptions

Some legacy components cannot enforce MFA directly during the transition period. The entity proposes a time-bound exception restricting users and requiring access via an MFA-protected gateway. This is a proactive exception request, not a way to log an already-occurred deviation.

### 10.2. Exception Record Data

A record requires Exception ID, Control ID, System ID, requester, risk owner, control owner, scope, cause, risk statement, likelihood/impact rating, compensating controls, action owner, effective date, expiration date, approver, and evidence.

### 10.3. Approval Workflow

1. Requester submits the record and selects assets/controls from the catalog.
2. GRC checks completeness and categorization.
3. System owner and control owner verify scope, cause, and alternatives.
4. Risk owner assesses residual risk.
5. Security, legal, or privacy review based on request nature.
6. Approver decides per the authority matrix.
7. Evidence verifier validates conditions before transitioning to Active.
8. Workflow sends review reminders, expiration alerts, and tracks remediation.
9. Exception is closed, validly renewed, or revoked with an audit trail.

### 10.4. Principle Against Auto-Approval

The GRC platform can automatically assign tasks, validate fields, send reminders, and calculate scores per approved methodology. The platform must not automatically accept critical risks solely based on scores or approver silence. Decisions require an accountable person and rationale.

## 11. Incident Scenario and Response

### 11.1. Hypothetical Situation

Monitoring detects anomalous administrative sign-in activity in production. Information security suspects credentials may have been compromised. There is no confirmed evidence that customer data was accessed, yet the account holds permissions to alter configurations and view some sensitive data.

### 11.2. Activation and Triage

The incident manager opens an incident record and identifies timestamps, accounts, systems, permission scope, and related activities. The risk owner evaluates scenarios and potential impacts. Legal/privacy are notified to evaluate obligations if data or customers may be affected.

### 11.3. Immediate Containment

- Restrict or revoke the suspected account's permissions per procedure.
- Preserve logs and data for investigation.
- Verify access sessions, configuration changes, and related activities.
- Increase monitoring for similar account groups and systems.
- Ensure essential services continue operating safely.

Actions must be executed by authorized personnel following playbooks, recording timestamps, rationale, and outcomes. Do not alter evidence or delete logs during response.

### 11.4. Scope Assessment and Notification

The investigation team determines which data may have been accessed, exposure duration, impact severity, and affected parties. Legal/privacy determine notification requirements based on actual obligation sources; do not speculate on deadlines or recipients before verification.

### 11.5. Recovery and Recurrence Prevention

After securing the account, the team checks configuration integrity, reviews similar privileges, rotates related secrets and tokens, updates detection rules, and conducts a post-incident review. Actions link to Incident ID, Risk ID, Control ID, and Exception ID if applicable.

### 11.6. Reporting and Lessons Learned

The post-incident report states the timeline, verified impact, investigation limitations, root causes, decisions, actions, and owners. Executive management evaluates whether risk appetite, IAM design, monitoring, and vendor terms need revision.

## 12. Business Continuity and Cloud Resilience

### 12.1. Business Impact Analysis

Business impact analysis identifies critical processes, maximum tolerable downtime, data to recover, dependencies, and consequences of failure to recover. Results must be confirmed by business owners and tied to RTO/RPO targets.

### 12.2. Backup Design

Backup policies must specify data, frequency, retention period, encryption, deletion permissions, copy locations, immutability, and accountable owners. Backups must be protected from the same account or same failure that could affect primary data.

### 12.3. Recovery Testing

Testing must cover restoring data, configurations, identities, keys, networking, and application dependencies. Verifying that backup jobs succeeded does not prove the entire service can recover.

### 12.4. Vendor Outage Scenarios

The organization defines communication methods, status information, degraded operating modes, recovery order, and conditions for region failover or provider migration. Plans must be tested appropriately, with owners and documented results.

### 12.5. Recovery Evidence

Retain test scenarios, scope, start/end times, verified data, errors, decisions, and actions. If targets are missed, clearly document variances, risk assessments, and improvement plans.

## 13. Measuring and Monitoring Cloud Risk

### 13.1. Illustrative KRIs

| KRI | Illustrative Definition | Trigger for Review |
|---|---|---|
| Admin accounts lacking MFA | Number of in-scope admin accounts without MFA | Any production account without a valid exception |
| Overdue privileged access | Number of temporary permissions not revoked past expiration | Any overdue permission or unconfirmed owner |
| Storage configuration drift | Number of buckets or storage areas failing baseline | Any configuration increasing unintended access likelihood |
| Overdue critical vulnerabilities | Number of vulnerabilities exceeding remediation SLA | Exploitable vulnerability within critical scope |
| Log coverage | Percentage of critical log sources connected and verified | Critical source losing logs or lacking an owner |
| Failed recovery tests | Number of tests failing targets | RTO/RPO exceeds approved target |
| Overdue vendor actions | Number of overdue remediation actions by criticality | Critical finding lacking interim measures |
| Unassessed subprocessor changes | Number of changes without completed impact assessments | Change occurring before required contractual steps complete |
| Anomalous costs | Cost variance against thresholds and forecasts | Sudden spike unexplained by an owner |

### 13.2. KPIs and SLAs

Alongside KRIs, the organization tracks change success rate, ticket resolution time, on-time access review rate, incident response time, availability, and support responsiveness. Formulas, denominators, data sources, owners, and measurement cadences must be defined.

### 13.3. Audience-Specific Dashboards

- Executive management: high risks, trends, overdue decisions, and appetite alignment.
- Risk owners: scenarios, controls, residual risks, actions, and exceptions.
- Security operations: alerts, vulnerabilities, incidents, log coverage, and handling times.
- Service owners: SLAs, recoverability, dependencies, and costs.
- Vendor managers: vendor reports, findings, changes, and open actions.

### 13.4. Metric Data Quality

Dashboards are trustworthy only when source data is complete and definitions are consistent. Check log sources, account coverage, update timestamps, missing data handling, and formula change histories. Do not use green dashboard indicators as a substitute for risk assessment.

## 14. Assurance and Independent Testing

### 14.1. Assurance Objectives

Sao Mai plans independent assessments to verify whether cloud controls are designed and operating as expected. Priorities include IAM, storage configuration, logging, backups, change management, and vendor oversight.

### 14.2. Evidence to Examine

- Architecture and shared responsibility matrices.
- Policies and configuration baselines.
- Account inventories, permissions, and access logs.
- Posture, vulnerability, and change reports.
- Backup, restore, and exercise results.
- Contracts, assurance reports, and subprocessor lists.
- Risk registers, exception registers, and approval decisions.
- Incident logs, review minutes, and remediation actions.

### 14.3. Design and Operating Assessment

Design assessment determines whether controls can address target scenarios. Operating assessment determines whether controls operated properly, with full scope, and consistently during the test period. For example, a policy requiring monthly access reviews proves only the criteria; minutes, permission data, keep/revoke decisions, and execution proof support operating conclusions.

### 14.4. Scope Limitations of Conclusions

Conclusions must state scope, period, samples, criteria, and limitations. Do not extrapolate test results from one account or environment to the entire cloud estate. Assurance provides justified confidence, not a guarantee of zero risk.

## 15. Regulatory Mapping for Cloud Services

### 15.1. Identifying Sources and Scope

Legal and compliance build an inventory of potentially applicable sources based on legal entities, markets, activities, data types, contracts, and Sao Mai's role. Sources must be verified against official texts while tracking versions, effective dates, and transition clauses.

### 15.2. Decomposing Obligations

Mapping topics may cover data protection, access control, record retention, incident notification, vendor management, continuity, and audit rights. Each obligation is assigned an Obligation ID, source, applicability conditions, owner, and review date.

### 15.3. Linking Obligations to Controls

| Illustrative Obligation | Related Controls | Evidence |
|---|---|---|
| Restrict data access | IAM, MFA, least privilege, reviews, and revocation | Permission lists, tickets, logs, and review minutes |
| Protect data at rest/in transit | Encryption, key management, and transport configurations | Configurations, key management records, and test results |
| Incident management | Triage, escalation, investigation, and notification | Incident timelines, decisions, and notification records |
| Vendor management | Due diligence, clauses, monitoring, and change assessment | Due diligence, contracts, assurance reports, and minutes |
| Maintain resilience | Backup, restore, BCP/DR, and exercises | Test results, RTO/RPO, and action tracker |

The obligations above are illustrative topic groups. Legal/compliance must determine actual clauses and applicability scope before concluding the organization satisfies a specific requirement.

### 15.4. Gap Management

Gaps link to Risk IDs and Action IDs. Statuses must distinguish unmapped, mapped but unverified, partially implemented, evidenced, and effectiveness-verified. One general policy does not prove every cloud service has implemented controls.

## 16. Implementation Plan and Program Governance

### 16.1. Illustrative 90-Day Roadmap

| Phase | Activities | Deliverables |
|---|---|---|
| Days 1–15 | Define scope, owners, assets, data, vendors, and service targets | Scope, asset inventory, dependency map, governance roles |
| Days 16–30 | Build risk register, shared responsibility matrix, appetite, and evaluation criteria | Risk profile, RACI, risk treatment decisions |
| Days 31–45 | Design baselines, IAM, logging, storage, backup, and monitoring | Control design, control owners, evidence requirements |
| Days 46–60 | Finalize vendor contracts/monitoring, exception workflow, and regulatory mapping | Supplier plan, exception workflow, obligation map |
| Days 61–75 | Test recovery, rehearse incidents, verify controls, and address priority gaps | Test evidence, incident exercise report, remediation tracker |
| Days 76–90 | Independent assurance, leadership reporting, and finalize improvement plan | Assurance findings, residual risk report, next-quarter plan |

The roadmap must adjust to scale, complexity, capacity, and actual obligations. The 90-day milestone does not imply every risk must be closed within that timeframe.

### 16.2. Governance Mechanisms

- Program steering group reviews progress, dependencies, and issues exceeding authority.
- Risk committee reviews critical risks, exceptions, and residual risks exceeding thresholds.
- Cloud governance forum aligns on architecture, baselines, and broad-impact changes.
- Service reviews track SLAs, incidents, vendors, and actions.
- Independent assurance assesses per plan without operating controls on owners' behalf.

### 16.3. Decision Management

Each critical decision needs content, options considered, risks, approver, conditions, effective date, and review date. Out-of-meeting decisions must be logged in the official system rather than residing solely in private messages.

## 17. Outcomes After the Initial Phase

After implementing priority activities, Sao Mai can report the following hypothetical status:

| Risk ID | Key Implemented Controls | Illustrative Residual Risk | Status |
|---|---|---|---|
| CR-01 | MFA, individual identities, temporary privileges, and reviews | 6 | Monitoring |
| CR-02 | Storage baseline, configuration checks, and alerts | 5 | Critical sample verified |
| CR-03 | Isolated-permission backups and restore testing | 6 | Need to expand testing |
| CR-04 | Inventory, patching SLAs, and exception workflow | 6 | Addressing several legacy components |
| CR-05 | Log coverage, use cases, and monitoring shifts | 5 | Tracking alert quality |
| CR-06 | Subprocessor inventory and notification clauses | 4 | Periodic review needed |
| CR-07 | Recovery runbooks and dependency exercises | 6 | Wide-area scenario testing needed |
| CR-08 | Budget alerts, tags, and resource owners | 4 | Tracking trends |

Residual risk scores are only hypothetical figures on the scenario's internal scale. Score reductions must rely on evidence of implemented and operating controls; scores must not be lowered merely because an action was created.

### 17.1. Items Not Yet Considered Complete

- Recovery tests do not yet cover all cross-service dependencies.
- Several legacy components still require time-bound exceptions.
- Log quality must be verified on several newly deployed sources.
- Several vendor clauses need review at renewal.
- Data portability and access revocation at service exit need testing.

### 17.2. Executive Management Decisions

Executive management prioritizes resources for full-service recovery testing, upgrading legacy components, completing log monitoring, and strengthening subprocessor oversight. Remaining exceptions are bounded in scope and duration, with clear risk owners and approval levels. Risks exceeding appetite must be mitigated or escalated for authorized decisions rather than retained merely because the project moved to operations.

## 18. Governance Lessons from the Scenario

### 18.1. Start from Assets and Data Flows

Cloud risk cannot be assessed solely from a list of cloud services. You must know what data is processed, who owns it, what services depend on it, and who has access. Inventories and data flows form the basis for impact assessment.

### 18.2. Shared Responsibility Must Be Operationalized

A blanket claim that "the provider secures the cloud" is insufficient. Each service requires defined boundaries, configurators, operators, monitors, and evidence. Customer responsibilities shift across IaaS, PaaS, and SaaS.

### 18.3. Risks Must Be Articulated as Scenarios

"Cloud is insecure" is not a manageable risk statement. Scenarios must articulate cause, event, and consequence to select controls and assess residual risk.

### 18.4. Controls Need Owners and Evidence

A baseline or policy is only design. You must prove controls are implemented, operate across the right scope, and have someone remediating deviations.

### 18.5. Vendors Need Lifecycle Monitoring

Initial due diligence is not enough. Organizations must track SLAs, assurance reports, incidents, vulnerabilities, changes, subprocessors, recovery capability, and exit conditions.

### 18.6. Exceptions Need an Endpoint

Exceptions lacking expiration dates and remediation plans easily become permanent states. Workflows must separate approval from activation, track conditions, and act upon expiration.

### 18.7. Recovery Must Be Tested

Having backups does not equal having recovery capability. Data, keys, identities, networks, applications, and dependencies must be tested against service targets.

### 18.8. Reporting Must Support Decisions

Leadership needs to know which risks exceed appetite, which controls are ineffective, which exceptions are expiring, and what resources are needed. A metric-heavy dashboard without owners or actions holds little value.

## 19. Governance Records to Maintain

The scenario recommends maintaining the following records linked by stable identifiers:

| Record | Key Content | Proposed Owner |
|---|---|---|
| Cloud scope and architecture | Scope, diagrams, services, data flows, and dependencies | Cloud architect |
| Asset and data inventory | Assets, data, owners, classification, and locations | Asset/Data owner |
| Shared responsibility matrix | Responsibility boundaries per service | Cloud service owner |
| Risk register | Scenarios, ratings, treatments, and residual risks | Risk owner |
| Control library | Objectives, descriptions, frequencies, and control owners | Control owner |
| Supplier register | Vendors, services, tiering, and contracts | Vendor manager |
| Supplier monitoring records | SLAs, reports, incidents, changes, and remediation | Service owner |
| Exception register | Exceptions, decisions, conditions, and deadlines | GRC coordinator |
| Incident records | Timelines, impacts, handling, and lessons learned | Incident manager |
| BCP/DR evidence | BIA, runbooks, tests, and recovery results | Business continuity owner |
| Regulatory mapping | Sources, obligations, controls, and evidence | Legal/Compliance |
| Assurance reports | Scope, criteria, findings, and conclusions | Assurance/Internal audit |
| Action tracker | Owners, deadlines, dependencies, and closure evidence | Action owner |
| Decision log | Decisions, rationale, approvers, and review dates | Governance secretary |

Records should cross-reference each other via Asset ID, System ID, Risk ID, Control ID, Supplier ID, Exception ID, Incident ID, and Action ID. Linking enables impact queries when an asset, vendor, or control changes.

## 20. Scenario Analysis Exercises

Use the Sao Mai Digital context to complete the following tasks. Learners should state assumptions, rationale, and required evidence rather than giving one-sentence conclusions.

### Exercise 1: Scope and Assets

Select one cloud service from the diagram and list its assets, data, owners, dependencies, vendors, and related environments. Identify components lacking sufficient information and how to verify them.

### Exercise 2: Shared Responsibility

Select three controls: IAM, backup, and logging. Identify the provider's tasks, Sao Mai's tasks, evidence needed from each party, and who is responsible for verification.

### Exercise 3: Risk Statements

Write three risk scenarios using the cause–event–consequence structure. Link each scenario to assets, business objectives, and an owner.

### Exercise 4: Assessment and Prioritization

Use the 1–5 likelihood/impact scale to rate the three scenarios. Explain assumptions, scoring rationale, and conditions that would change the scores. Identify a case requiring prioritization due to obligations or appetite even if the combined score is modest.

### Exercise 5: Treatment Plan

Select one risk and propose mitigate, avoid, transfer, or accept options. Document controls, owners, deadlines, costs/resources, evidence, and verification criteria.

### Exercise 6: Exceptions

Design an exception record for an application not yet supporting MFA. Define approval conditions, compensating controls, expiration date, revocation triggers, and pre-activation verifier.

### Exercise 7: Vendor Monitoring

Design a monitoring plan for a critical cloud provider with at least three KPIs/KRIs, data sources, frequencies, alert thresholds, owners, and breach actions.

### Exercise 8: Incident Response

Build a workflow for detecting anomalous administrative access. Detail triage, evidence preservation, access restriction, impact assessment, notification, recovery, and post-incident lessons.

### Exercise 9: Assurance

Create an independent testing plan for one control. Define objective, scope, criteria, population, sampling method, evidence, and conclusion limitations.

### Exercise 10: Leadership Reporting

Prepare a one-page report covering three critical risks, control statuses, residual risks, expiring exceptions, overdue actions, and three decisions for executive review.

## 21. Reference Framework for Presenting Results

A complete scenario presentation may follow this structure:

1. **Context and scope:** services, legal entities, data, systems, and stakeholders.
2. **Assets and dependencies:** inventory, data flows, owners, and shared responsibilities.
3. **Appetite and criteria:** service targets, risk thresholds, and assessment methodology.
4. **Risk register:** scenarios, likelihood, impact, inherent and residual risks.
5. **Treatment:** controls, owners, deadlines, costs, and evidence.
6. **Vendors:** contracts, SLAs, assurance, subprocessors, and monitoring.
7. **Exceptions:** workflow, approvals, conditions, deadlines, and audit trail.
8. **Response and recovery:** incident response, BCP/DR, and test results.
9. **Assurance and compliance:** obligation mapping, evidence, and findings.
10. **Governance and decisions:** accountability, dashboards, actions, and matters needing leadership decisions.

Outputs must show linkages among risks, controls, owners, and evidence. Avoid presenting disconnected lists without explaining which decisions they support.

## Conclusion

The Sao Mai Digital scenario demonstrates that cloud risk governance is an interconnected program linking business context, assets, data, dependencies, shared responsibility models, scenario assessment, risk treatment, vendor management, exceptions, incident response, business continuity, and assurance. Organizations must clearly know what data is processed, who holds privileges, which components are vendor-operated, and which controls remain their own responsibility. Every risk needs an owner, treatment plan, completion criteria, residual risk, and evidence. Monitoring and workflows sustain operational accountability; recovery testing and assurance verify effectiveness; GRC reporting enables leadership to prioritize resources and decide within appetite limits. Cloud does not eliminate risk automatically: security depends on how the organization designs, configures, operates, monitors, and accounts for decisions across the entire service lifecycle.
