# Cloud risk assessment

In the **Cloud and platform governance** chapter, cloud risk assessment is the process of identifying assets, data, services, dependencies, and threats in cloud computing environments; analyzing likelihood and impact; evaluating control effectiveness; and deciding how to treat and monitor residual risk. Assessment scope must reflect the service model, deployment architecture, responsibilities between provider and customer, and how the organization actually configures and operates the cloud.

In the **SECURITY_GOVERNANCE_RISK** module, cloud risk assessment connects risk governance, asset governance, data protection, vendor management, compliance, operations, and business continuity. Using a cloud platform may shift certain infrastructure responsibilities to the provider, but the organization must still control decisions regarding identity, configuration, data, workloads, applications, connectivity, and service usage. Assessments must clearly indicate which layer holds the risk, who has control capability, what evidence supports conclusions, and what conditions must be satisfied before deploying or continuing service usage.

## 1. What is cloud risk assessment?

**Cloud risk assessment** is the activity of identifying and evaluating scenarios that could affect the confidentiality, integrity, availability, privacy, compliance, or operability of assets and services deployed on or dependent upon the cloud.

Assessments may apply to:
- A new cloud service prior to procurement or deployment.
- A workload, application, or dataset being migrated to the cloud.
- An architectural, deployment region, or service model change.
- A cloud account, subscription, project, or tenant.
- A shared cloud platform serving multiple units.
- A critical cloud provider or service.
- An incident, audit finding, or environmental change.
- Plans to expand, renew, migrate, or terminate a service.

Cloud risk assessment is not merely reading a provider's certifications or completing a security questionnaire. It must assess both provider-side risks and risks stemming from how the organization selects, configures, integrates, and operates the service. A provider with strong infrastructure controls can still be misconfigured by the customer; conversely, proper internal configuration does not eliminate all risks from the provider's platform and supply chain.

## 2. Why do cloud environments require an adapted assessment approach?

Cloud possesses characteristics that alter how organizations manage risk:

- **Shared responsibility:** provider and customer control different layers.
- **Rapid configuration changes:** resources can be created, modified, or deleted via APIs, consoles, and Infrastructure as Code.
- **Dynamic resources:** workloads, containers, network addresses, and identities can change continuously.
- **Dependent services:** an application may use multiple platform services, providers, and deployment regions.
- **Multi-location scope:** data, backups, logs, and support activities may span multiple regions or countries.
- **Identity-driven governance:** permissions of users, workloads, and service accounts can impact numerous resources.
- **Multi-tenancy:** multiple customers share physical infrastructure or service layers.
- **Automation:** a single configuration change can simultaneously affect multiple environments.
- **Limited cross-layer visibility:** customers do not always have access to logs or evidence from provider-managed infrastructure layers.
- **Provider dependency:** proprietary APIs, data formats, and specialized services can raise switching costs.

Therefore, assessments must follow specific architectures, data flows, and responsibility boundaries. A generic checklist can assist screening, but does not replace analyzing risk scenarios for individual workloads and services.

## 3. Distinguishing cloud risk assessment from vendor assessment

These two activities are related but have different focuses.

| Activity | Focus | Primary question |
|---|---|---|
| Cloud provider risk assessment | Provider's capabilities, controls, and reliability | Can the provider protect and maintain the service as required? |
| Cloud risk assessment | Overall risk when the organization uses cloud in a specific architecture and operation | Does how the organization deploys and uses the service introduce risks? |
| Workload risk assessment | Risks of a specific application, dataset, or workload | Is the workload designed, configured, and operated securely? |
| Cloud configuration assessment | Configuration posture of cloud resources | Does the current configuration drift from the baseline? |
| Compliance assessment | Fulfillment of applicable obligations | Does the organization meet legal, contractual, and standard requirements? |

Provider assessment results serve as an input to cloud risk assessment. Workload and configuration assessments provide deeper evidence on how the organization uses the cloud. These results must be linked to avoid duplicate assessments or missed responsibilities.

## 4. Identifying deployment models and service models

Before assessing, identify the cloud type and service model because they determine which control layers the organization can manage directly.

### 4.1. Deployment models

| Model | Characteristics | Points to assess |
|---|---|---|
| Public cloud | Infrastructure offered by a provider to multiple customers | Tenant boundaries, isolation, data location, IAM, configurations, and dependencies |
| Private cloud | Cloud environment dedicated to one organization | Platform governance, operations, authorization, patching, and resilience |
| Hybrid cloud | Combining cloud with on-premises infrastructure or multiple environments | Connectivity, federated identity, data flows, and responsibility allocation |
| Multi-cloud | Using multiple cloud providers | Consistent governance, centralized identity, logging, data, and portability |
| Community cloud | Shared infrastructure for organizations with similar needs | Data segregation, shared governance, and responsibilities among members |

### 4.2. Service models

| Model | Provider typically manages | Customer typically manages |
|---|---|---|
| IaaS | Physical infrastructure, virtualization layer, and foundational services per contract | Operating systems, workloads, logical networking, identities, data, and applications |
| PaaS | Infrastructure, platform OS, or runtime per service | Application code, data, configuration, identities, and service usage permissions |
| SaaS | Application and most service infrastructure | Users, permissions, configuration, data, integrations, and usage |
| Serverless / FaaS | Execution infrastructure and runtime platform | Code, workload permissions, secrets, data, event triggers, and configuration |

Actual boundaries depend on contracts and specific services. Do not deduce responsibilities solely from labels like IaaS, PaaS, or SaaS; examine service documentation, configurations, and terms.

## 5. Shared responsibility model

The **shared responsibility model** describes how providers and customers divide security responsibilities. Some controls belong to the provider, some belong to the customer, and some require coordination.

General example:

| Control domain | Cloud provider | Consuming organization |
|---|---|---|
| Data center protection | Operates facilities, power, physical controls per service | Evaluates assurance and selects suitable services |
| Physical & virtualization infrastructure | Protects, patches, and monitors the foundational layer | Reviews service boundaries and usage configurations |
| Tenant / account | Provides account management mechanisms | Governs organization, subscriptions, projects, and tenants |
| IAM | Provides identity services | Grants permissions, MFA, federation, roles, and reviews |
| Network | Provides foundational networking | Designs segmentation, firewalls, routes, and private endpoints |
| Workload | May provide compute or runtime | Hardening, patching, application security, and runtime policies |
| Data | Provides storage and protection mechanisms per service | Classification, permissions, encryption, keys, retention, and deletion |
| Logging | Provides log sources per service | Enables, centralizes, protects, alerts on, and retains logs |
| Backup / recovery | Provides backup features or services per configuration | Defines scope, RPO/RTO, recovery permissions, and testing |
| Incident response | Handles infrastructure incidents within provider scope | Detects impact, notifies, investigates, and responds on customer side |
| Compliance | Provides certifications or reports for services | Defines obligations and proves the organization's share of responsibility |

Organizations must create a responsibility matrix by service and control. For each row, identify who is accountable, who executes, who is consulted, and who is informed. Provider-dependent controls require corresponding evidence; customer-responsible controls require internal owners and evidence.

## 6. Defining cloud assessment scope

Scope must be described clearly enough to know which resources, data, units, and timeframe are being evaluated.

Scope dimensions:
- Legal entities, business units, and owners.
- Providers, services, deployment models, and service models.
- Organization, tenant, account, subscription, project, or landing zone.
- Regions, availability zones, and data processing locations.
- Applications, APIs, workloads, containers, and VMs.
- Networks, on-premises connections, VPNs, peering, and private endpoints.
- Data stores, databases, object storage, and backups.
- Human identities, service accounts, and workload identities.
- Production, staging, development, and sandbox environments.
- Subprocessors, integrated services, and third-party components.
- Assessment period, configuration extraction timestamp, and operational timeframe.

State clearly what is included, excluded, and why. If an out-of-scope system connects to or provides identities for a workload, that interface may still need review.

## 7. Building cloud asset and dependency inventories

Risk cannot be assessed without knowing existing assets and dependencies. Inventories must cover formally managed resources and resources discovered via APIs, billing, networks, IAM, or cloud security posture management tools.

Information to record:
- Resource ID, name, and resource type.
- Cloud provider, account, project, subscription, and region.
- Related workload, application, and business service.
- Technical owner and business owner.
- Environment and criticality level.
- Data types and data classification.
- Public/private exposure and connection points.
- Identities, roles, and access permissions.
- Dependencies on other services or providers.
- Backups, logging, and monitoring.
- Baselines, policies, and configuration status.
- Creation date, modification date, and lifecycle status.

Inventories must be reconciled against CMDB, Asset Register, Data Catalog, Cloud Resource Manager, and cost systems. Ownerless, purposeless, or unmanaged resources must be routed into remediation processes.

## 8. Mapping data and data flows

Data is central to cloud assessments because it can be copied, processed, stored, and accessed across multiple services.

Identify:
- Data types and classification levels.
- Data owners and processing purposes.
- Data sources and receiving systems.
- Transmission flows among applications, APIs, and foundational services.
- Locations storing primary data, replicas, caches, logs, and backups.
- Regions and countries where processing or access may occur.
- Identities and roles with access.
- Encryption in transit and at rest.
- Who controls encryption keys.
- Retention duration, deletion, and recovery capabilities.
- Providers and subprocessors involved in processing.

A data flow diagram should depict trust boundaries, entry/exit points, protocols, identities, storage repositories, and processors. Include telemetry, logs, crash dumps, and support data because they may contain sensitive information.

## 9. Identifying threats and risk scenarios

Risk scenarios should describe cause, event, and consequence. This phrasing links risks to assets, controls, and actions.

Common cloud scenarios:

| Domain | Risk scenario | Potential consequence |
|---|---|---|
| IAM | Privileged account compromised due to weak MFA or access conditions | Attacker gains control of resources or data |
| Misconfiguration | Storage or database unintentionally configured publicly | Data exposure or unauthorized access |
| Network | Improper segmentation or firewall rules | Lateral movement across workloads |
| Secrets | API keys or secrets exposed in repositories/logs | Unauthorized access to services |
| Workload | Vulnerable images or dependencies | Code execution, privilege escalation, or data leakage |
| Control plane | Administrative APIs abused | Configuration changes, resource deletion, or privilege creation |
| Data protection | Encryption keys or decryption rights mismanaged | Loss of confidentiality or inability to access data |
| Logging | Logs disabled or deleted | Difficulty detecting, investigating, and evidencing |
| Availability | Region or foundational service disrupted | Service outage or missed SLA |
| Backup | Backups not independent or not restore-tested | Unable to recover after an incident |
| Supply chain | Third-party components or pipelines compromised | Malware or insecure configurations deployed |
| Multi-tenancy | Isolation bug or application logic flaw | Cross-customer data access |
| Data location | Data or backups moved to unassessed regions | Obligation violation or increased legal risk |
| Third party | Subprocessor experiences an incident | Cloud service outage or data breach |
| Exit / lock-in | Unable to export data or replace service on time | Disruption, rising costs, and prolonged dependency |

Do not simply list threat names. Link scenarios to specific assets, exploitation conditions, existing controls, and consequences to objectives.

## 10. Classifying cloud risks

Risks can be organized by domain to ensure assessments do not miss areas.

| Risk domain | Content |
|---|---|
| Governance | Missing policies, owners, authorization, usage criteria, or oversight |
| Identity and access | Identities, permissions, MFA, federation, PAM, and workload identities |
| Configuration | Baselines, drift, public exposure, and misconfigurations |
| Network security | Segmentation, routes, firewalls, DNS, ingress/egress, and hybrid connectivity |
| Workload security | OS, containers, serverless, applications, APIs, and runtime |
| Data security | Classification, encryption, keys, backups, retention, and deletion |
| Logging and detection | Log sources, completeness, alerts, timing, and log protection |
| Vulnerability and patching | Images, dependencies, OS, runtime, and platform services |
| Privacy and compliance | Processing purposes, locations, data transfers, and obligations |
| Resilience | Availability, capacity, backups, restores, failover, and DR |
| Third-party and supply chain | Providers, subprocessors, marketplaces, images, and pipelines |
| Concentration and dependency | Regions, providers, identity services, networks, and shared services |
| Financial and operational | Costs, billing, price changes, operational capability, and support |
| Exit and portability | Data export, migration, deletion, and service termination |

The taxonomy must align with the organization's Risk Register. A risk may span multiple domains, but a primary domain must be identified for owner assignment and consistent reporting.

## 11. Assessing inherent risk

**Inherent risk** is the risk level before accounting for the effectiveness of specific controls. This evaluation helps determine the required level of due diligence, approval, and monitoring.

Factors increasing inherent risk:
- Sensitive or high-volume data.
- High-criticality workloads.
- Public exposure or access from multiple networks.
- Broad administrative permissions or numerous privileged accounts.
- Complex architectures with many dependent services.
- Multiple subprocessors or data processing regions.
- Difficulty replacing the provider.
- Strict availability or recovery time requirements.
- Legacy systems, lack of automation, or missing owners.
- Frequently changing environments.

A rating scale may use Low, Medium, High, and Critical levels. Describe criteria for likelihood and impact so teams evaluate consistently.

## 12. Assessing likelihood and impact

Likelihood must consider exposure level, exploitability, prevalence of misconfigurations, control capability, and incident history. Impact must be evaluated across multiple dimensions.

| Impact dimension | Assessment question |
|---|---|
| Confidentiality | What data or information could be disclosed? |
| Integrity | Could configurations, transactions, or data be altered? |
| Availability | How long could services stop or degrade? |
| Privacy | How could individuals' rights and interests be affected? |
| Legal / contractual | Which obligations could be violated? |
| Financial | Are there remediation costs, lost revenue, or compensation? |
| Operational | Which business processes would be disrupted? |
| Reputation | To what degree could customers and partners lose trust? |
| Safety / mission | Could essential operations or human safety be affected? |

Do not use financial cost alone to determine impact. A data breach can carry major legal and privacy impacts even if direct financial damages are hard to quantify.

## 13. Risk matrix and prioritization

A simple matrix can combine likelihood and impact:

| Likelihood / Impact | Low | Medium | High | Critical |
|---|---|---|---|---|
| Rare | Low | Low | Medium | High |
| Infrequent | Low | Medium | High | High |
| Possible | Medium | High | High | Critical |
| Highly likely | High | High | Critical | Critical |

A matrix is a supporting tool, not a replacement for judgment. Organizations must define:
- Definitions for each likelihood and impact level.
- How to handle risks exceeding appetite.
- Thresholds requiring reporting or approval.
- How to evaluate cumulative risk and concentration risk.
- How to record assumptions and data confidence.

Risks with imminent regulatory deadlines, affecting highly sensitive data, or involving single points of failure may require high priority even if the composite score is not the highest.

## 14. Evaluating controls and residual risk

After determining inherent risk, evaluate existing controls. Do not lower risk ratings merely because a control is documented; verify whether it is deployed and has operational evidence.

Questions:
- Is the control suited to the risk scenario?
- Are in-scope resources and data covered?
- Are the owner and execution frequency clear?
- Is there configuration and operational evidence?
- Is the control monitored and alerted upon failure?
- Is there independent inspection or effectiveness testing?
- Is there dependency on providers or humans?
- Can the control be disabled or altered outside standard processes?

**Residual risk** is the risk remaining after accounting for effective controls. If evidence is insufficient, record uncertainty rather than assuming controls work.

## 15. Cloud control domains to assess

### 15.1. Organization, accounts, and landing zones

- Organization structure and account/project separation.
- Administrative permissions at organization and workload levels.
- Security baselines for new resources.
- Policies preventing unauthorized configurations.
- Management of production and non-production environments.
- Account creation, transfer, and closure procedures.

### 15.2. IAM and privileges

- Federation and SSO.
- MFA for sensitive privileges.
- Role-based access and least privilege.
- PAM, JIT access, and time-bound permissions.
- Break-glass and usage monitoring.
- Workload identities and service accounts.
- Access reviews and permission revocation.

### 15.3. Network and exposure

- Segmentation and trust boundaries.
- Ingress/egress controls.
- Security groups, firewalls, routes, and network ACLs.
- Private endpoints and hybrid connections.
- Management of public IPs and public services.
- DNS, WAF, DDoS protection, and API gateways.
- Monitoring network changes.

### 15.4. Workloads and platforms

- OS and runtime hardening.
- Image, container, and registry management.
- Patch and vulnerability management.
- Configuration management via IaC.
- CI/CD pipeline protection.
- Controlling extensions, marketplaces, and dependencies.
- Runtime protection and workload isolation.

### 15.5. Data protection

- Data classification and access permissions.
- Encryption in transit and at rest.
- KMS/HSM and key management permissions.
- Tokenization, masking, and pseudonymization where appropriate.
- Backups, replicas, retention, and deletion.
- Data loss prevention and anomalous access detection.
- Data residency and data transfer flows.

### 15.6. Logging, monitoring, and detection

- Enabling audit logs for control plane and workloads.
- Centralizing logs onto protected platforms.
- Time synchronization and controls on log modification/deletion.
- Tracking IAM, network, storage, and policy changes.
- Detecting public exposure and configuration drift.
- Alerting on anomalous behaviors and privileged access.
- Testing alert rules and runbooks.

### 15.7. Resilience and recovery

- Business Impact Analysis and critical services.
- Approved RTO/RPO and availability targets.
- Independent backups and backup protection.
- Restore tests and failover exercises.
- Dependencies on regions, zones, and control planes.
- Capacity, quotas, and service limits.
- Response plans when providers are disrupted.

## 16. Assessing misconfigurations and configuration drift

Misconfiguration is a frequent cause of cloud risk. Define baselines and ways to detect deviations over time.

Examples of deviations:
- Storage or databases exposed publicly.
- Security groups allowing overly broad connections.
- MFA disabled or policies not applied to privileged accounts.
- Logs disabled or retention too short.
- Encryption keys managed by an overly broad role.
- Secrets located in images, repositories, or pipeline logs.
- Backups disabled for critical resources.
- Resources created outside managed landing zones.

Drift management workflow:
1. Define baseline and owner.
2. Collect configurations from APIs or checking tools.
3. Compare against baselines.
4. Classify deviations by severity.
5. Determine whether the change is valid.
6. Create findings or tickets.
7. Remediate and re-verify.
8. Update policies or IaC to prevent recurrence.

CSPM or policy-as-code tools can support detection, but findings must be verified in context. A configuration flagged as risky may have a valid business reason; in that case, evaluate exceptions, boundaries, and compensating controls.

## 17. Assessing IAM and cloud administrative privileges

Cloud administrative privileges can allow creating, modifying, deleting, or granting permissions across many resources. Assess both human identities and workload identities.

Contents:
- List of users, groups, roles, and service principals.
- Permissions at organization, account, and resource levels.
- Privileged accounts and emergency accounts.
- Federation, MFA, and conditional access.
- Cross-account or cross-tenant permissions.
- Trust policies and impersonation permissions.
- Long-lived credentials, keys, and tokens.
- Workload identities and pipeline permissions.
- Processes for granting, reviewing, and revoking permissions.
- Logs and alerts for administrative behaviors.

Verify effective permissions, including inherited permissions, policies attached at multiple levels, and indirectly granted permissions. A role named "read-only" does not guarantee read-only access if actual policies grant write or sensitive actions.

## 18. Assessing data, keys, and privacy

Data assessment must examine both configuration and operations. Points to check:
- Data classification and data owners.
- Public access blocks and resource policies.
- Encryption and algorithms per baseline.
- Key ownership, rotation, separation of duties, and key recovery.
- Read, write, export, and delete permissions.
- Backups, snapshots, replicas, and copies.
- Data retention and legal holds.
- Masking, tokenization, or pseudonymization.
- Data residency and cross-border access.
- Processes for handling data deletion or access requests.

Do not treat encryption as sufficient if identities hold overly broad decryption permissions or keys are mismanaged. Assess the entire path from identity and encryption services to data and logs.

## 19. Assessing providers, services, and supply chains

Cloud providers may depend on subprocessors, management platforms, software, hardware, and other support services. Organizations must evaluate dependency levels and assurance evidence.

Review:
- Scope of services and covered legal entities.
- Regions, availability zones, and support locations.
- Assurance reports, certifications, and reporting periods.
- Exceptions, carve-outs, and complementary user entity controls.
- Subprocessors and change conditions.
- Incident notification and investigation support rights.
- SLAs, support, maintenance, and service health.
- Data exportability and portability.
- Concentration and lock-in risks.
- Exit plans and data handling.

Provider certification reports do not automatically cover the organization's tenant or workload configurations. Record which portions rely on provider evidence, which the organization must implement itself, and which lack evidence.

## 20. Assessing availability, backups, and recovery

Cloud can provide multiple regions and availability zones, but having redundant resources does not automatically guarantee recovery capability.

Assess:
- Business Impact Analysis and critical services.
- Approved RTO/RPO.
- Dependencies on regions, zones, and control planes.
- Whether backups are independent of primary operational accounts.
- Whether backups are protected against unauthorized modification or deletion.
- Whether restore tests use sufficiently realistic data.
- Whether integrity checks occur post-recovery.
- Whether plans exist when cloud services are unavailable.
- Whether quotas, capacity, and technical limits exist.
- Whether exercise results have actions and owners.

Distinguish provider SLAs from organizational recovery objectives. SLAs may measure contractual service availability; RTO/RPO describe the organization's business and data recovery targets.

## 21. Assessing compliance and data location risks

Cloud can process data across multiple locations and legal entities. Assessments must link to regulatory mappings and contract registers.

Questions:
- Which obligations apply to legal entities and operations?
- Which data falls within regulatory scope?
- Are there requirements on storage location or data transfers?
- What processing roles do providers and subprocessors hold?
- Are there contractual terms on security, notification, and audits?
- What evidence must be retained to prove compliance?
- Are there changes in regions or subprocessors needing re-assessment?
- Are there requirements to retain, return, or delete data?

Do not infer compliance solely from a provider holding certifications. Organizations must map obligations to controls and evidence within their responsibility. Legal requirements must be verified against current authoritative texts, applicable scope, and appropriate counsel when needed.

## 22. Assessing concentration and lock-in risks

Concentration risk arises when multiple critical services depend on the same provider, region, identity service, network, marketplace, or software component. A single outage can impact multiple systems simultaneously.

Lock-in risk arises when replacing a provider or migrating data is overly costly, slow, or difficult.

Review:
- Number of critical services dependent on one provider.
- Shared dependencies on a region or zone.
- Central management services capable of affecting multiple workloads.
- Proprietary data formats and APIs.
- Egress and migration costs.
- Time required to export data and verify integrity.
- Staff capabilities and tooling to operate alternative platforms.
- Ability to maintain services during migration.

Measures may include multi-region architectures, independent backups, standardized export formats, reducing proprietary API dependencies, maintaining documentation, and exit exercises. Multi-cloud does not automatically reduce risk; it can increase complexity, misconfigurations, and operational burden without appropriate capabilities.

## 23. Cloud risk assessment process

A complete process can consist of 12 steps:

~~~mermaid
flowchart TD
    A["Define needs and objectives"] --> B["Define cloud model and scope"]
    B --> C["Build inventory and data flow"]
    C --> D["Define shared responsibility"]
    D --> E["Identify threats and risk scenarios"]
    E --> F["Assess inherent risk"]
    F --> G["Assess controls and evidence"]
    G --> H["Calculate residual risk"]
    H --> I["Compare appetite and obligations"]
    I --> J["Select treatment option and approve"]
    J --> K["Implement actions and verify"]
    K --> L["Continuous monitoring and re-assessment"]
~~~

### Step 1: Define needs and objectives

Clarify reasons for using cloud, supported business services, consumers of results, and decisions to be made.

### Step 2: Define model and scope

Record provider, service model, deployment model, accounts, regions, workloads, data, environments, and assessment period.

### Step 3: Build inventory and data flows

Identify assets, identities, connections, data, subprocessors, and interface points.

### Step 4: Define shared responsibility

Assign responsibilities by layer and control. Record provider-dependent parts and parts the organization must operate independently.

### Step 5: Identify threats and risk scenarios

Write scenarios by cause, event, and consequence; link to assets and objectives.

### Step 6: Assess inherent risk

Evaluate likelihood and impact before considering controls; document assumptions and information sources.

### Step 7: Assess controls and evidence

Examine design, implementation, operation, scope, and evidence of controls.

### Step 8: Assess residual risk

Determine remaining risk levels and result confidence.

### Step 9: Compare against appetite and obligations

Determine whether risks exceed appetite, thresholds, contractual requirements, or mandatory obligations.

### Step 10: Select treatment option and approve

Choose mitigate, avoid, transfer, or accept per authority and applicable conditions.

### Step 11: Implement actions and verify

Assign owners, deadlines, resources, completion criteria, and reviewers; close actions only after evidence is verified.

### Step 12: Continuous monitoring and re-assessment

Monitor configurations, identities, data, providers, incidents, and changes; reopen assessments when triggers occur.

## 24. Cloud risk treatment options

Four commonly used options:

| Option | Meaning | Example |
|---|---|---|
| Avoid | Avoid activities or designs creating unacceptable risk | Do not deploy sensitive data on a service failing requirements |
| Mitigate | Reduce likelihood or impact via controls | Enable MFA, segmentation, encryption, logging, and backups |
| Transfer / Share | Allocate part of consequences or obligations via appropriate contracts/insurance | Liability clauses and SLAs with provider |
| Accept | Accept residual risk within boundaries and authority | Accept a low-impact limitation for a defined period with compensating controls |

Transfer does not eliminate the organization's governance accountability. Contracts or insurance may allocate part of losses, but do not replace protecting data, managing permissions, and meeting obligations.

Risk acceptance requires justification, owner, approval level, duration or trigger, compensating controls, and review schedule. Do not use internal risk acceptance to waive legal or contractual obligations that cannot be waived.

## 25. Cloud risk register and data fields

A Cloud Risk Register may use the following fields:

| Field | Purpose |
|---|---|
| Risk ID | Stable identifier |
| Cloud provider / service | Relevant provider and service |
| Account / project / region | Resource boundary |
| Workload / asset | Affected application, data, or asset |
| Risk domain | IAM, data, network, workload, resilience, etc. |
| Risk statement | Cause, event, and consequence |
| Threat / vulnerability | Threat and weakness |
| Inherent likelihood / impact | Pre-control evaluation |
| Existing controls | Current controls |
| Control owner | Person accountable for the control |
| Evidence reference | Evidence pointer |
| Residual rating | Remaining risk level |
| Treatment decision | Avoid, Mitigate, Transfer/Share, or Accept |
| Action owner / due date | Executor and deadline |
| Approval | Approver and date |
| KRI / trigger | Indicator and re-assessment condition |
| Review date | Next review date |
| Status / audit trail | Status and change history |

Link the Risk Register to the Asset Register, Data Catalog, Control Register, Vendor Register, Change Register, Incident Register, and Compliance Obligations Register.

## 26. Evidence to collect

Evidence must accurately reflect scope, period, and service. Examples:

| Domain | Evidence |
|---|---|
| Governance | Cloud policy, landing zone standards, approval records, and RACI |
| Inventory | Resource exports, account lists, CMDB, and data flows |
| IAM | Role policies, MFA reports, privileged access logs, and access reviews |
| Network | Architecture diagrams, firewall rules, routes, security groups, and exposure scans |
| Configuration | CSPM reports, policy compliance, IaC scans, and drift records |
| Workload | Image scans, patch status, runtime policies, and application tests |
| Data | Classification, encryption configuration, key policies, retention, and deletion evidence |
| Logging | Audit log configuration, ingestion status, alert tests, and retention |
| Resilience | Backup reports, restore tests, failover exercises, and RTO/RPO evidence |
| Provider | Assurance reports, certificate scopes, exceptions, SLAs, and incident notices |
| Compliance | Obligation mappings, legal reviews, DPAs, and audit evidence |
| Exit | Data export tests, deletion confirmations, access revocations, and migration plans |

Verify source, date, scope, collection method, and integrity. Point-in-time console screenshots do not prove configuration stability across an entire period; combine change history, logs, and periodic checks.

## 27. Continuous monitoring and re-assessment triggers

Cloud changes rapidly, so periodic assessments must be supplemented by continuous monitoring and event-driven assessments.

Triggers:
- Creating a new account, region, or workload.
- Changing service models or architectures.
- Changing data flows or data classifications.
- Opening public endpoints or new connections.
- Changing IAM, trust policies, or privileged access.
- Changing providers, subprocessors, or processing locations.
- Detecting configuration drift or critical vulnerabilities.
- Security incidents or service outages.
- Changes in legal or contractual obligations.
- Changes in SLAs, pricing, quotas, or support terms.
- Renewing, migrating, or terminating services.
- KRIs breaching thresholds or residual risk increasing.

CSPM, CIEM, CWPP, CNAPP, SIEM, and policy-as-code tools can assist signal collection. Designate owners to triage alerts, resolve false positives, create findings, track remediation, and verify closure.

## 28. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Board / Executive management | Approve risk appetite, policies, and critical risk decisions |
| CISO / Security leadership | Guide controls and oversee information security risk |
| Cloud platform owner | Manage platform, landing zone, baselines, and shared configurations |
| Cloud architect | Design architectures, trust boundaries, and technical solutions |
| Workload / application owner | Accountable for workload, data, and business requirements |
| Data owner | Approve data purpose, classification, and usage conditions |
| Cloud operations | Operate, patch, monitor, back up, and execute changes |
| IAM / Network owner | Manage identities, permissions, and connectivity |
| GRC / Risk function | Coordinate assessments, Risk Register, appetite, and reporting |
| Privacy / Legal / Compliance | Verify obligations, processing roles, and legal conditions |
| Procurement / Vendor management | Manage contracts and provider risks |
| Incident response / SOC | Detect, investigate, and respond |
| Internal audit | Independently evaluate per plan and scope |

One person may hold multiple roles in smaller organizations, but clearly define authority and cross-checking mechanisms. Control implementers should not self-approve critical residual risks if policy requires independent approval.

## 29. Example: cloud risk assessment for a payment platform

An enterprise wants to migrate an online payment platform to the public cloud. The system processes customer and transaction data, connects to banks via APIs, and uses managed database services, object storage, container platforms, and monitoring services.

### 29.1. Defining scope

Scope includes:
- Production account and landing zone.
- Primary region and planned recovery region.
- API gateway, container workloads, and databases.
- Object storage holding reports and reconciliation files.
- IAM, KMS, SIEM, and backups.
- Bank connections and on-premises systems.
- Cloud provider and relevant supporting services.

Development environments containing no real data are assessed separately by risk and interfaces with production.

### 29.2. Scenario identification

| Risk ID | Scenario | Inherent risk | Controls to review |
|---|---|---|---|
| CR-01 | Administrative role compromised due to missing MFA or overly broad permissions | Critical | MFA, federation, PAM, JIT, alerts, and access reviews |
| CR-02 | Object storage exposed publicly due to misconfiguration | High | Public access block, policy-as-code, CSPM, and periodic checks |
| CR-03 | Database fails to recover within RTO/RPO | High | Independent backups, restore tests, replication, and failover |
| CR-04 | API secrets leaked in pipelines | High | Secret manager, scanning, rotation, and workload identity |
| CR-05 | Control plane logs not centralized | High | Audit logging, immutable storage, SIEM, and alert tests |
| CR-06 | Provider or region experiences prolonged outage | High | DR design, export tests, dependency mapping, and exit plan |

### 29.3. Evaluating evidence

The assessment team checks:
- Account policy and role mappings.
- MFA and privileged access reports.
- Storage configurations and exposure scan results.
- Restore test and failover results.
- Secret scanning and secret manager configurations.
- Log ingestion status and alert test results.
- Provider SLAs, assurance reports, and support terms.

If only design documents exist without production logs or test results, rate control effectiveness conservatively.

### 29.4. Treatment decisions

- CR-01: reduce permissions, enable MFA/PAM, and test alerts before opening production access.
- CR-02: apply policies blocking public access and create drift alerts.
- CR-03: test restores and failover against approved RTO/RPO.
- CR-04: move secrets to secret manager, revoke old credentials, and audit history.
- CR-05: complete log sources, protect logs, and test SOC workflows.
- CR-06: identify region dependencies, recovery plans, and data exportability.

The risk owner evaluates residual risk and submits for approval per authority. Remaining risks are transferred into the operational Risk Register with owners, KRIs, deadlines, and review schedules.

### 29.5. Pre-go-live conditions

The organization may set conditions such as:
- No unresolved or unapproved critical public exposure configurations.
- Privileged permissions identified, MFA-enforced, and monitored.
- Production data classified and protected per requirements.
- Backups and recovery capabilities verified.
- Critical logs collected and alerts tested.
- Provider obligations and contracts reviewed.
- Residual risks have owners, decisions, and tracking mechanisms.

These conditions must be tailored to the service and the organization's release criteria; avoid using a rigid checklist for all workloads.

## 30. Common mistakes

- **Assessing the provider instead of the workload:** overlooks actual configuration and usage.
- **Assuming the cloud provider holds total responsibility:** fails to control IAM, data, and workloads.
- **Not defining account and region scope:** misses resources or data flows.
- **Using only questionnaires:** lacks configuration inspection and operational evidence.
- **Treating certifications as absolute guarantees:** overlooks scope, period, exceptions, and CUECs.
- **Ignoring workload identities:** manages only employee accounts.
- **Not checking effective permissions:** overlooks inherited permissions or trust policies.
- **Assessing configurations only once:** misses post-deployment drift.
- **Not testing restores:** confuses backup job status with recovery capability.
- **Not evaluating logs:** lacks detection and investigation capabilities.
- **Ignoring regions, backups, and subprocessors:** misses full data flows.
- **Underestimating concentration risk:** multiple services rely on the same platform.
- **No exit plan:** difficult to migrate or retrieve data.
- **Closing risks when actions finish:** fails to verify control effectiveness.
- **Not tying risks to owners and KRIs:** findings go untracked in operations.

## 31. Cloud risk assessment checklist

Before approving cloud usage or changes, verify:

1. Are business objectives and supported decisions clear?
2. Are provider, deployment model, and service model defined?
3. Is the scope of accounts, tenants, projects, regions, workloads, and environments clear?
4. Is the inventory of assets, identities, and dependencies complete?
5. Are data flows, classification, and processing locations mapped?
6. Is shared responsibility defined per control?
7. Are threats and risk scenarios tied to specific assets and consequences?
8. Is inherent risk assessed by likelihood and impact?
9. Are controls inspected for design, implementation, and operation?
10. Does evidence match the right scope, period, and source?
11. Is residual risk within appetite and thresholds?
12. Are legal, contractual, and customer obligations mapped?
13. Have IAM, networking, data, workloads, logging, and resilience been assessed?
14. Have providers, subprocessors, and concentration risk been considered?
15. Are there remediation plans, owners, deadlines, and verification criteria?
16. Are there KRIs, triggers, review schedules, and continuous monitoring mechanisms?
17. Are backup, restore, failover, and exit plans appropriate?
18. Are acceptance or exception decisions properly authorized and time-bound?

## 32. Practical exercise

An organization wants to deploy an HR records management application on a SaaS platform. The application stores employee information, payroll records, and contract documents, and allows the provider remote support access. The provider uses a cloud provider and a technical support unit in another country.

Build a cloud risk assessment by:
1. Defining the service model, scope, and participating parties.
2. Listing assets, data, identities, and data flows.
3. Defining shared responsibility among the organization, SaaS provider, and cloud provider.
4. Writing at least five risk scenarios by cause, event, and consequence.
5. Assessing inherent likelihood and impact.
6. Identifying controls and evidence to collect.
7. Assessing residual risk and proposing treatments.
8. Identifying obligations, contractual terms, and data transfer conditions.
9. Setting KRIs, triggers, and monitoring schedules.
10. Proposing pre-go-live conditions and an exit plan.

Results should be recorded in the Cloud Risk Register and linked to the Asset Register, Data Catalog, Vendor Register, Control Register, and Compliance Obligations Register. Items lacking evidence must be recorded as unverified rather than marked compliant.

Cloud risk assessment helps organizations understand risks arising from platforms, configurations, workloads, data, and external dependencies. When scope and responsibilities are defined, risk scenarios are tied to assets, controls are verified by evidence, residual risks are properly authorized, and changes are continuously monitored, organizations can use cloud with managed and accountable risk throughout the lifecycle.
