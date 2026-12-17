# Cloud service provider risk

## Assessing and Governing Cloud Service Provider Risk

A **cloud service provider (CSP)** is a vendor of cloud computing platforms or services delivering capabilities such as infrastructure, development platforms, software, storage, databases, networking, security, or analytics as a service. **Cloud service provider risk** is the risk arising when an organization selects, uses, integrates, operates, or terminates cloud services, encompassing risks from the provider itself, deployment architecture, customer-side configuration, dependent fourth parties, and how the organization governs the service.

Cloud enables organizations to deploy rapidly, scale flexibly, and access technology capabilities without building full infrastructure in-house. However, cloud usage also introduces provider dependency, the shared responsibility model, multi-tenant environments, data residency considerations, service supply chains, and switching constraints. Even a well-certified provider can pose substantial risk if services are misconfigured, customer access is overly broad, or exit options are unfeasible.

Within the SECURITY_GOVERNANCE_RISK module, CSP risk management must connect vendor assessment with risk appetite, data classification, system architecture, internal controls, contracts, assurance evidence, and business continuity planning. Organizations must understand what the CSP is responsible for, what remains with the organization, and how both parties coordinate during incidents.

## Learning Objectives

After this lesson, learners can:

- Explain cloud service models and deployment models, along with their impact on responsibility allocation.
- Identify risks relating to security, privacy, availability, data, third parties, concentration, and lock-in.
- Perform criticality tiering and inherent risk assessment for cloud services.
- Conduct due diligence on a CSP's security, operational, compliance, and recovery capabilities.
- Evaluate contracts, SLAs, audit rights, incident handling, data location, and exit terms.
- Design customer-side controls under the shared responsibility model.
- Monitor changes, incidents, assurance reports, and service effectiveness across the lifecycle.
- Plan safe migration, data export, data deletion, and service termination.

## 1. Why Do Cloud Providers Create Distinct Risks?

When an organization uses cloud services, a portion of technology capability is delivered and operated by an external party. The organization may not directly manage data centers, physical servers, or certain platform layers, yet remains accountable for its business objectives, data, and obligations.

Characteristics distinguishing cloud risk from self-operated infrastructure:

- **External dependency:** services, data, and business operations depend on the CSP's capabilities and decisions.
- **Shared responsibility:** the CSP and customer control different layers; boundaries shift across IaaS, PaaS, SaaS, and specific services.
- **Shared environments:** multiple customers may share underlying infrastructure or platforms, making tenant isolation and access control critical.
- **Self-service and rapid change:** users can provision resources, open connections, or alter configurations quickly, increasing misconfiguration risk.
- **Multi-tier supply chains:** CSPs may rely on subprocessors, network providers, software, support, and other services.
- **Data distribution:** data, replicas, logs, and backups may reside across multiple regions or services.
- **Substitutability challenges:** applications may depend on proprietary APIs, data formats, managed services, or provider-specific architectures.
- **Information asymmetry:** customers lack full visibility into the CSP's internal infrastructure and processes.

Risk is not limited to the possibility of a CSP breach. Customer misconfigurations, weak identity controls, lack of cost monitoring, or untested recovery can equally cause severe consequences.

## 2. Distinguishing Deployment Models and Service Models

These two classifications clarify usage context and which responsibilities belong to the CSP or the customer.

### 2.1. Deployment Models

| Model | Characteristics | Key evaluation points |
|---|---|---|
| Public cloud | Infrastructure delivered over a network serving multiple customers | Tenant isolation, data location, identity management, provider dependency |
| Private cloud | Cloud environment dedicated to a single organization or defined group | Who operates it, degree of isolation, cost, security capability, and scalability |
| Hybrid cloud | Combines private/on-premises environments with public cloud | Connectivity, identity synchronization, data classification, data flows, and interface failure points |
| Multi-cloud | Uses services from multiple CSPs | Consistent governance, skills, monitoring, cost, dependencies, and portability |

Model names alone do not indicate security levels. Private cloud is not inherently safer than public cloud; multi-cloud does not automatically eliminate concentration risk if multiple services still depend on the same network, identity, or software provider.

### 2.2. Service Models

| Model | CSP typically manages | Customer typically manages |
|---|---|---|
| IaaS (Infrastructure as a Service) | Physical infrastructure, virtualization layer, and foundational services | Guest OS, applications, data, identities, network configuration, and workload controls |
| PaaS (Platform as a Service) | Infrastructure and provided runtime/platform | Application code, data, identities, app configuration, permissions, and platform usage |
| SaaS (Software as a Service) | Application and most operational infrastructure | Data, users, permissions, tenant configuration, integrations, endpoints, and usage governance |

This is a general overview. Actual responsibility boundaries must be verified in the CSP's service documentation, contracts, architecture, and guidelines. A PaaS service may offer configuration options that shift more responsibility to the customer; a SaaS service may require the customer to configure authentication, retention, and data sharing.

## 3. Shared Responsibility

Shared responsibility is the principle of dividing security and operational duties between the CSP and the customer. The CSP secures service layers under its control; the customer secures data, identities, configurations, and usage within its managed scope. Certain duties require joint coordination.

### Illustrative Responsibility Matrix

| Area | CSP typically responsible for | Customer typically responsible for |
|---|---|---|
| Physical facilities | Data centers, physical access controls, power, and environment | Defining requirements, reviewing assurance, and tracking commitments |
| Physical infrastructure | Servers, network gear, storage, and baseline maintenance | Selecting appropriate configurations, regions, and services |
| Virtualization layer | Hypervisor and platform isolation | Managing provisioned resource configurations and workloads |
| Operating system | Varies by model; typically customer in IaaS, CSP in many PaaS/SaaS | Patching and hardening when within customer scope |
| Application | Base application in SaaS or runtime in PaaS | Application code in IaaS/PaaS, SaaS configuration and integrations |
| Identity | Platform IAM mechanisms and provided authentication features | Users, roles, MFA, privileged accounts, and access lifecycle |
| Data | Protecting storage platform per service commitments | Classification, purpose, access privileges, encryption, and data lifecycle |
| Network | Cloud network infrastructure | Rules, segmentation, connectivity, endpoints, and workload exposure |
| Logging | Service-level platform logs | Enabling log sources, configuration, retention, monitoring, and response |
| Backup/DR | Platform capabilities per purchased service | Backup policies, scope, keys, restore testing, and recovery objectives |
| Incident response | Investigating and notifying CSP-side incidents | Customer-side detection, impact assessment, notification, and joint response |

The matrix must be tailored per service. Never copy a generic shared responsibility table and treat it as contractual evidence. Define the accountable party, executor, and evidence for each specific activity.

### Questions to Verify Responsibility Boundaries

- Who configures and maintains MFA, roles, and admin privileges?
- Who patches operating systems, runtimes, libraries, and applications?
- Who enables and monitors logs?
- Who manages encryption keys and key usage permissions?
- Who determines data and backup locations?
- Who detects, notifies, and investigates incidents?
- Who performs restores and verifies integrity?
- Who deletes data upon contract termination?
- Who manages subprocessors and service changes?

If no owner can be identified for a responsibility, that represents a governance gap requiring resolution before moving the service into operation.

## 4. Classifying CSP Risks

An assessment should examine multiple risk categories, as a cloud incident can simultaneously affect data, services, and organizational obligations.

| Risk category | Typical scenario | Potential consequences |
|---|---|---|
| Security and access | Admin account compromise, tenant misconfiguration, exposed API | Unauthorized access, data loss, or configuration tampering |
| Tenant isolation | Segregation flaw or multi-tenant platform vulnerability | Cross-tenant impact on data or workloads |
| Privacy | CSP or subprocessor processes data outside permitted purpose/location | Violation of individual rights, contracts, or obligations |
| Data location and transfer | Data or backups stored/transferred to unsuitable regions | Legal, data sovereignty, and control risks |
| Availability | CSP or region outage | Service halt and business disruption |
| Backup and recovery | Incomplete, non-independent, or unrecoverable backups | Data loss and prolonged outage |
| Supply chain | Subprocessor, library, or support service compromised | Incident spreads across multiple customers/services |
| Service changes | CSP changes APIs, features, default configs, or terms | Disruption, vulnerabilities, or unexpected costs |
| Compliance and assurance | Certificate excludes service in use or report has exceptions | Unsupported compliance conclusions |
| Concentration risk | Multiple critical services rely on one CSP/region | Shared failure causing widespread impact |
| Lock-in and exit capability | Data, APIs, or architecture hard to migrate | High costs, slow vendor exit |
| Cost and financial | Consumption cost spike, billing errors, or price hikes | Budget overrun and service interruption |
| Personnel and support | CSP lacks capacity, slow support, or overly broad support access | Delayed resolution and difficulty controlling access |
| Legal and geopolitical | Changes in laws, orders, or regional service restrictions | Data/services become inaccessible or untransferable |

Risk categories must be adapted to the service type, data, industry, geography, and dependency level. Not every risk carries equal criticality for every CSP.

## 5. Determining Cloud Service Criticality

Before due diligence, determine which objectives the cloud service supports and the consequences if the service becomes unavailable, compromised, or impossible to migrate.

Tiering factors:

- Importance of supported business processes.
- Data type and sensitivity.
- Number of affected individuals, customers, or business units.
- Potential access privileges held by CSP or support vendors.
- Dependency on proprietary APIs, platforms, and foundational services.
- Substitutability or manual workaround feasibility during outages.
- RTO/RPO targets and tolerable downtime.
- Legal, contractual, and service-level obligations.
- Concentration of other systems on the same CSP or region.
- Reputational, financial, and safety impact.

### Example Tiering

| Tier | Illustrative characteristics | Governance approach |
|---|---|---|
| Low | Collaboration tool containing no sensitive data and quickly replaceable | Basic due diligence, review of terms and access privileges |
| Medium | SaaS supporting internal processes, containing limited employee data | Risk-group due diligence, contract review, and periodic monitoring |
| High | Platform storing customer data or supporting critical services | In-depth due diligence, management approval, controls, and recovery testing |
| Very high/Critical | Platform processing payments, identity, large-scale sensitive data, or essential services | Enhanced assessment, contract controls, ongoing assurance, tested exit/BCP, and executive oversight |

Tiering is a resource-prioritization tool, not a substitute for verifying mandatory obligations. A low-contract-value service may still pose high risk if it processes sensitive data or acts as a single dependency for a critical process.

## 6. Assessing Inherent Risk and Dependency

Inherent risk is the level of risk prior to considering the effectiveness of evaluated controls. For CSPs, examine service characteristics and how the organization intends to use it.

Input factors:

- Service and deployment models.
- Data and processing purposes.
- User count and CSP/support privileges.
- Data, backup, and subprocessor locations.
- Connectivity to internal systems and the Internet.
- Degree of automation and configuration change rate.
- Availability and recovery targets.
- Dependency level and substitutability.
- History of incidents, outages, and findings.
- Legal and contractual scope.

### Assessing Dependency Levels

A service can create direct and indirect dependencies:

- **Direct dependency:** application stops functioning if the CSP ceases service.
- **Data dependency:** organization cannot access or export data if the platform fails.
- **Identity dependency:** multiple systems share a single IAM or SSO service.
- **Network dependency:** connectivity, DNS, CDN, or private links rely on the same provider.
- **Technology dependency:** application relies on proprietary APIs, managed databases, or serverless runtimes.
- **Operational dependency:** only the CSP can execute certain recovery or investigation tasks.
- **Contractual dependency:** data or services cannot be migrated due to rights limits, fees, or terms.

Dependency assessment must go beyond asking "is there an alternative provider?". Evaluate migration duration, data exportability, skills, costs, compatibility, and ability to sustain operations during transition.

## 7. Pre-Selection CSP Due Diligence

Due diligence is the process of collecting and evaluating information to determine whether a provider meets requirements, controls risks, and can sustain services over the expected timeframe.

### 7.1. Corporate Profile and Capability

Assess:

- Contracting legal entity and affiliated companies.
- Financial viability and operational continuity.
- Track record delivering similar services.
- Support model, staffing capacity, and response times.
- Publicly disclosed history of outages, security incidents, and material disputes.
- Reliance on other providers or platforms.
- Ability to serve the organization's region and industry.

### 7.2. Security and Governance

Collect information on:

- Security governance, policies, and assignment of responsibilities.
- IAM, MFA, privileged access, and support access management.
- Vulnerability management, patching, hardening, and change control.
- Data encryption in transit and at rest.
- Key management, secrets, and key access permissions.
- Logging, monitoring, detection, and incident response.
- Configuration management and API protection.
- Environment segregation and tenant isolation.
- Physical controls and data center security.
- Secure development, testing, and software supply chain management.

### 7.3. Privacy and Data

Clarify:

- Controller/processor roles or equivalent roles under applicable law.
- Data categories processed and purposes.
- Locations for processing, storage, backups, and support.
- Subprocessors and change notification mechanisms.
- Methods to fulfill data subject rights.
- Retention periods, deletion, and deletion confirmation.
- Cross-border data transfers and safeguard mechanisms.
- Security, notification, and support requirements during data incidents.

### 7.4. Availability and Recovery

Evaluate:

- Region, availability zone architecture, and single points of failure.
- SLAs and historical SLA attainment.
- Backups, replication, and independence of copies.
- RTO/RPO and scope of commitments.
- Restore, failover, and exercise testing.
- Capacity to handle high loads and widespread events.
- Business continuity and disaster recovery plans.
- How the CSP notifies and coordinates during incidents.

### 7.5. Compliance and Assurance

Request documents aligned with the service and risk, such as:

- SOC 1 or SOC 2 reports where relevant.
- ISO/IEC 27001 or other relevant standards certifications.
- Independent penetration test or security assessment reports.
- Architecture docs, shared responsibility matrices, and security whitepapers.
- Availability, incident, and continuity reports.
- Data processing, subprocessor, and data location documentation.

Never just record certification names. Verify legal entity, services, locations, scope, validity period, exceptions, and customer-executed controls.

## 8. Reading and Evaluating CSP Assurance Reports

Independent reports assist assessment but do not automatically prove all customer risks are controlled.

### SOC 1 and SOC 2

- SOC 1 typically focuses on controls relevant to user entities' financial reporting.
- SOC 2 assesses controls against relevant trust services criteria such as security, availability, processing integrity, confidentiality, and privacy.
- Type I typically evaluates control design at a point in time.
- Type II evaluates design and operating effectiveness over a defined period.

When reading reports, verify:

- Covered legal entity and services.
- Reporting period and end date.
- Auditor's opinion.
- Exceptions, test failures, and vendor responses.
- Whether subservice organizations are inclusive or carved out.
- Complementary User Entity Controls (CUECs) the customer must implement.
- Material post-period changes and bridge letters if available.

A bridge letter can provide updates between reporting periods, but does not replace a full independent audit for that interval.

### ISO Certifications

When reviewing ISO certifications, verify:

- Certified legal entity name.
- Management system and service scope.
- In-scope locations or units.
- Certification body and validity dates.
- Relevant exclusions or limitations.
- Alignment between certification scope and the service actually used.

A management system certification does not mean all customer tenant configurations are secure. Customers must still operate controls within their own responsibility.

### Other Assurance Documents

Penetration test reports, vulnerability assessments, CSA STAR, privacy assessments, or continuity documents can supplement information. Check dates, scope, methodology, independence, and sharing restrictions. Do not request or distribute sensitive exploit details beyond assessment needs; use access-controlled reports or supervised viewing sessions.

## 9. Contracts and Control Clauses

The contract is a vital control layer to allocate responsibility and define remedies when services fall short.

### Clauses to Review

| Topic | Details to define |
|---|---|
| Service scope | Services, versions, regions, environments, and covered features |
| Shared responsibility | Specific obligations of CSP and customer |
| Security | Protection, encryption, IAM, support staff, and access control requirements |
| Data | Ownership/control, purpose, location, processing, and data usage |
| Subprocessors | List, change notices, objection, or termination rights as agreed |
| Incident notification | Timelines, content, contacts, and investigation coordination |
| SLA | Availability, support, response, and uptime calculation methods |
| BCP/DR | RTO, RPO, recovery scope, and test results |
| Assurance/audit | Independent reports, review rights, audits, or alternative assessments |
| Vulnerability/patching | Responsibilities, remediation timelines, and vulnerability notices |
| Legal/regulatory requests | Notification and handling of valid authority requests, as legally permitted |
| Data subject rights | Support for access, correction, deletion, restriction, and related requests |
| Data return/deletion | Export formats, timelines, fees, deletion, and deletion confirmation |
| Exit assistance | Transition support, transition window, and fees |
| Liability/remedies | Responsibility, indemnification, service credits, and remedies |
| Change management | Notification of changes to services, APIs, features, pricing, or terms |

Clauses should be reviewed jointly with Legal, Procurement, Privacy, Security, and business owners. Paper terms are insufficient if the organization lacks mechanisms to monitor and enforce them.

### SLA and SLO

An SLA is a contractual service-level commitment. An SLO is a specific operational objective. When evaluating, understand:

- Measurement metrics and availability calculation.
- Included service components and regions.
- Excluded maintenance windows.
- Handling of outages caused by customers or third parties.
- Incident notification procedures and support response times.
- Service credits and liability caps.
- Gap between vendor commitments and end-to-end organizational targets.

A 99.9% SLA does not guarantee the organization achieves 99.9% end-to-end availability. Applications also depend on customer configurations, networking, IAM, DNS, integrated services, and operational processes.

## 10. Data Location, Data Sovereignty, and Data Transfers

Cloud data may be stored or processed across multiple locations. Identify the locations of primary data, replicas, backups, logs, remote support, and data transfer flows.

Questions:

- In which countries or regions is data stored?
- Where are backups, snapshots, and disaster recovery environments located?
- From which locations can vendor support personnel access systems?
- Which subprocessors process data and where are they located?
- Are cross-border data transfer mechanisms in place?
- Are there legal, contractual, or customer restrictions on location?
- Can the organization select regions or restrict processing locations?
- How is the organization notified when the CSP changes locations or subprocessors?

Storage location is not the sole determinant of where data is processed. Remote support, administrative access, replicas, telemetry, and subprocessors can also create data flows requiring assessment.

## 11. Tenant Security and Customer-Side Configuration

Many cloud incidents originate from customer-side configuration and access errors. Organizations need baselines and periodic checks.

### Identity and Privileges

- Enable MFA for admin accounts and users with sensitive privileges.
- Use federation/SSO and centrally governed identity lifecycles where appropriate.
- Apply least privilege and role-based access.
- Restrict root/global administrator accounts.
- Use just-in-time or time-bound access for privileged operations.
- Separate operational, development, and approval accounts.
- Review service accounts, workload identities, API keys, and secrets.
- Revoke privileges when personnel or vendors complete engagements.

### Network and Workload Configuration

- Restrict public services and direct management ports from the Internet.
- Segment networks by trust zones and function.
- Control ingress/egress and private connectivity.
- Use configuration baselines, Infrastructure as Code, and peer review.
- Manage images, containers, dependencies, and artifacts.
- Scan for vulnerabilities and remediate by criticality.
- Audit configurations of storage, databases, snapshots, and backups.
- Separate production environments from development/test.

### Data and Keys

- Classify data before selecting services and regions.
- Encrypt data in transit and at rest as required.
- Manage key lifecycles, usage permissions, and rotation.
- Separate key administration privileges from data administration privileges where appropriate.
- Never store secrets in source code or images.
- Control link sharing, exports, snapshots, and replicas.
- Establish appropriate retention and deletion rules.

### Logging and Monitoring

- Enable logging for administrative actions, authentication, data access, and changes.
- Forward logs to storage with proper governance and integrity protection.
- Monitor for public exposure, overly broad privileges, and anomalous resources.
- Alert if logging is disabled, altered, or stops ingesting data.
- Synchronize time and retain metadata for investigations.
- Connect cloud alerts to incident response workflows.

## 12. Backups, Recovery, and Continuity

Assess the ability to sustain and recover services under scenarios of region loss, accidental deletion, ransomware, provider failure, or admin account compromise.

### Design Considerations

- Define RTO and RPO based on business impact analysis.
- Identify data, configurations, keys, and dependencies needed for recovery.
- Check whether backups reside in the same failure domain or administrative plane.
- Protect backup copies from unauthorized deletion or modification.
- Consider immutable backups and segregated copies where appropriate.
- Test restores using realistic data and acceptance criteria.
- Test failover and cross-region switching capability.
- Define startup sequence for dependent services.
- Identify CSP contacts and support SLAs during crises.
- Document results, issues, and improvement actions after exercises.

### RTO and RPO

- **RTO (Recovery Time Objective):** target duration to restore a service after disruption.
- **RPO (Recovery Point Objective):** maximum tolerable data loss, expressed as the time interval of data requiring recovery.

RTO/RPO must align with business needs and be verified via testing. A CSP's commitments do not automatically ensure end-to-end recovery targets if the customer has not configured replication, backups, or failover procedures.

### Verification Questions

- Can data be recovered if the primary admin tenant is compromised?
- Do backups rely on the same identities or keys that an attacker could compromise?
- Can recovery occur in an alternate region or environment?
- Is recovery dependent on IAM, DNS, KMS, or network services that are also disrupted?
- Are restore results reconciled for completeness and integrity?
- Who holds authority to approve and execute failover?

## 13. Managing Incidents with a CSP

Cloud incidents may originate from the CSP, customer, or third parties. Response procedures must define detection, notification, joint investigation, and recovery.

### Pre-Incident

- Identify 24/7 contacts or appropriate emergency channels.
- Agree on required contents of incident notifications.
- Define notification SLAs and progress update cadences.
- Establish access rights to logs and evidence.
- Prepare playbooks for region loss, tenant intrusion, data exposure, and support account compromise.
- Define who decides on isolation, failover, customer notification, and authority reporting.

### During an Incident

1. Confirm incident scope and type.
2. Protect relevant data and evidence.
3. Open coordination channels with the CSP.
4. Clarify investigation responsibilities for each party.
5. Assess impact on data, services, customers, and obligations.
6. Execute containment and recovery per playbook.
7. Log timeline, decisions, and stakeholder updates.

### Post-Incident

- Reconcile the CSP's root cause report against customer-side evidence.
- Identify which controls failed and why.
- Evaluate residual risk and recurrence risk.
- Track CSP and organizational remediation.
- Update the risk register, control register, and contracts if needed.
- Retest controls or recovery plans.

Organizations must independently evaluate their own notification obligations. CSP incident notification does not automatically fulfill customer obligations to individuals, clients, partners, or competent authorities.

## 14. Subprocessors and Supply Chain Risk

CSPs may use subprocessors or other vendors for infrastructure, networking, support, billing, analytics, and security. Risk can propagate through multiple tiers.

Organizations need to:

- Know the categories of subprocessors that can access or process data.
- Identify the service, location, and purpose of each category.
- Review the CSP's process for vetting and monitoring subprocessors.
- Know how subprocessor changes are notified.
- Evaluate contractual rights to object, terminate, or apply alternatives.
- Clarify CSP liability when a subprocessor causes an incident.
- Request assurance evidence commensurate with risk.
- Monitor supply chain changes throughout the contract.

Customers do not always hold approval rights for individual subprocessors. When control is limited, evaluate model acceptability, transparency measures, termination rights, and options to minimize data or reduce dependency.

## 15. Concentration Risk and Ecosystem Dependency

Concentration risk emerges when multiple systems, services, or processes rely on the same CSP, region, platform, or foundational service.

Forms of concentration:

- Multiple production systems running in a single region.
- IAM, logging, KMS, or DNS across multiple applications sharing one service.
- Backups and production residing in the same administrative plane.
- Multiple CSPs sharing a single network or software provider.
- Multiple business units depending on one critical SaaS.
- Only one vendor capable of supporting or recovering proprietary technology.

### Assessing Concentration Impact

- Identify the number of affected systems and services.
- Identify common events capable of failing them simultaneously.
- Examine failure domains: region, zone, tenant, identity, control plane, and sub-vendors.
- Evaluate transition times and degraded-mode operational capacity.
- Verify true independence of redundancies.
- Identify capacity and access constraints during emergencies.

Using multiple CSPs can reduce certain dependencies, yet also increases complexity, cost, configuration surface, and error risk. Weigh concentration reduction benefits against operational costs and the ability to maintain consistent controls.

## 16. Lock-In and Portability

Vendor lock-in occurs when cost, time, or complexity prevents an organization from leaving a provider. Lock-in can stem from:

- Proprietary APIs or services.
- Data stored in hard-to-export formats or lacking metadata.
- Applications coupled to managed databases, serverless, or proprietary workflows.
- High egress fees or migration costs.
- Lack of operational skills and documentation.
- Contractual terms or support restrictions.
- Data fragmented across multiple services and subprocessors.

### Designing to Reduce Lock-In

- Maintain dependency maps and data catalogs.
- Define export formats and verify import capability on other platforms.
- Adopt open standards where appropriate and feasible.
- Decouple data and business logic from unnecessary dependencies.
- Keep configurations and deployment code under organizational control.
- Build standalone operational documentation and runbooks.
- Estimate exit costs, timelines, and resources.
- Test migration at representative scale.

Do not assume multi-cloud architecture is always the optimal choice. Controlled lock-in may be acceptable when service benefits are substantial, provided exit costs, limitations, and acceptance decisions are transparent.

## 17. Lifecycle CSP Monitoring

Initial due diligence only reflects status at selection time. Risk can change due to CSP service updates, subprocessors, laws, architecture, incidents, or financial condition.

### Monitoring Areas

| Area | Monitoring source | Suggested frequency by risk level |
|---|---|---|
| Availability and SLA | Service dashboard, SLA reports, incident notices | Continuous/monthly |
| Security and incidents | Security advisories, incident reports, vulnerability notices | Event-driven and periodic |
| Assurance reports | SOC reports, ISO certificates, independent assessments | Per reporting cycle and upon scope change |
| Subprocessors | Lists and change notifications | Event-driven |
| Data location | Service configuration, contract notices | Upon change and periodic |
| Financial/capability | Public filings, corporate disclosures | Per criticality |
| SLA and support | Tickets, response times, service reviews | Monthly/quarterly |
| BCP/DR | Exercise and restore test results | Planned schedule and post-change |
| Cost | Billing, budget alerts, usage reports | Continuous/monthly |
| Exit readiness | Export/restore/portability test results | Periodic and pre-renewal |

Frequencies must be set per policy and criticality. Critical services may require near-real-time monitoring and more frequent management reviews.

### Reassessment Triggers

- CSP experiences a critical incident or recurring findings.
- Changes in region, subprocessors, or service model.
- Changes in terms, pricing, or SLAs.
- Changes in relevant laws or obligations.
- Service increases in criticality or processes new data types.
- Architecture changes or new integrations occur.
- Assurance reports expire or reveal major exceptions.
- Restore, failover, or exit test results fail.
- Indicators of financial instability or reduced support capacity appear.

## 18. Managing Cloud Cost and Financial Risk

Consumption-based billing models can cause costs to fluctuate rapidly. Financial risk can also cause outages if resources are suspended due to budget overruns or billing disputes.

Controls may include:

- Assigning owners and cost centers to every resource.
- Tagging and allocating costs by service.
- Setting budgets, quotas, and anomalous usage alerts.
- Reviewing unused resources and redundant snapshots.
- Controlling permissions to provision resources and modify costly settings.
- Requiring approval for high-cost services or regions.
- Tracking egress, licensing, and support costs.
- Reconciling invoices against usage reports and contracts.
- Budgeting for migration or vendor exit costs.

Never optimize costs by disabling logging, backups, or critical security controls without impact evaluation and risk approval.

## 19. CSP Risk Governance Workflow

A workflow can be implemented in the following steps:

1. **Identify need:** clarify business objectives and rationale for cloud use.
2. **Classify data and service:** determine sensitivity, criticality, and obligations.
3. **Map architecture and dependencies:** identify services, regions, data flows, IAM, and subprocessors.
4. **Assess inherent risk:** analyze security, privacy, availability, concentration, and lock-in.
5. **CSP due diligence:** evaluate capability, controls, assurance, financials, and support.
6. **Assess shared responsibility:** assign owners and evidence for each responsibility.
7. **Review contract:** clarify SLAs, data, incidents, audits, subprocessors, and exit.
8. **Design customer controls:** baselines, IAM, logging, encryption, backups, and monitoring.
9. **Approve:** compare projected residual risk against appetite and delegation authority.
10. **Secure onboarding:** configure, test, provision access, and record baseline.
11. **Continuous monitoring:** track SLAs, assurance, incidents, changes, and costs.
12. **Reassess and exit:** test exit, export data, delete, revoke privileges, and update records.

~~~mermaid
flowchart TD
    A[Business need] --> B[Classify data and service]
    B --> C[Architecture and dependency map]
    C --> D[Assess inherent risk]
    D --> E[CSP due diligence]
    E --> F[Shared responsibility and contract]
    F --> G[Design customer controls]
    G --> H[Approve residual risk]
    H --> I[Onboarding and testing]
    I --> J[Continuous monitoring and assurance]
    J --> K{Change or trigger?}
    K -->|Yes| D
    K -->|No| J
    J --> L[Exit, transition, and deletion verification]
~~~

## 20. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Business/service owner | Define needs, criticality, impact, and service acceptance |
| Vendor owner | Manage relationship, performance, SLAs, changes, and renewal/exit plans |
| Risk owner | Assess risk, treatment, residual risk, and escalation |
| Security | Conduct security due diligence, shared responsibility, configuration, and incidents |
| Privacy/DPO function | Assess personal data, roles, transfers, and data subject rights |
| Architecture/engineering | Evaluate design, integrations, dependencies, and portability |
| IT operations/SOC | Monitor, operate, log, and respond to incidents |
| Procurement | Selection process, due diligence, and contract management |
| Legal | Review terms, obligations, liabilities, and audit rights |
| Finance/FinOps | Track costs, budgets, and financial risk |
| Management/approver | Approve per authority and review residual risk |
| Internal Audit | Conduct independent evaluations per mandate |

### Reference RACI

| Activity | Business owner | Vendor owner | Security/Privacy | Procurement/Legal | Approver |
|---|---|---|---|---|---|
| Identify need and criticality | A/R | C | C | I | I |
| Assess inherent risk | A | R | R/C | C | I |
| Due diligence | C | A/R | R | R/C | I |
| Shared responsibility | C | A | R | C | I |
| Contract review | C | R | C | A/R | I |
| Approve residual risk | R/propose | C | C | C | A |
| Onboarding and testing | A | R | R | C | I |
| Monitor service | C | A/R | R/C | C | I |
| Exit/termination | A | R | R/C | R/C | I or A per authority |

RACI must be adapted to actual organizational structure. A critical cloud service needs a clearly designated internal vendor owner, even when multiple teams share technical management.

## 21. Metrics for Tracking CSP Risk

Metrics should combine control quality, service performance, and dependency levels.

| Metric | Meaning |
|---|---|
| % of critical CSPs with valid due diligence | Due diligence coverage |
| % of services with approved shared responsibility matrix | Clarity of accountability |
| Overdue assurance findings | Open risks from CSP reports |
| Actual availability vs. SLA/SLO | Service performance |
| Incident count and recovery time | Stability and response capability |
| % of workloads meeting configuration baseline | Customer-side control effectiveness |
| % of data with defined location and owner | Data governance capability |
| % of restore/failover tests meeting targets | Actual recovery capability |
| Unassessed subprocessors or service changes | Change governance gaps |
| % of services with tested exit plans | Transition readiness |
| % of cloud spend exceeding budget | Financial risk |
| Concentration level by CSP/region/foundational service | Simultaneous impact risk |

Each KPI/KRI requires a definition, source, owner, threshold, cadence, and breach action. Meeting a single SLA metric is insufficient to conclude overall risk is low if data, access, or exit issues persist.

## 22. Practical Example: Selecting a CSP for a CRM Platform

An enterprise wants to migrate its CRM to a SaaS cloud to manage customers, interaction history, and sales activities. The CRM integrates with SSO, email, payment systems, and a data warehouse.

### Step 1: Classify the Service

The CRM is classified as high criticality because it holds customer data and supports sales processes. Data includes contact details, transaction history, tickets, and support notes. The enterprise defines legal entity scope, customer regions, processing purposes, and retention rules.

### Step 2: Identify Inherent Risks

- CSP support accounts could access tenant data.
- Misconfigured sharing could expose customer records.
- Compromised SSO or API tokens could enable widespread access.
- CRM disruption could block sales and support teams from accessing history.
- Exported data could lack relationships or metadata during transition.
- Subprocessors could process data in different regions.

### Step 3: Due Diligence

The enterprise reviews the SOC 2 Type II report, ISO certificate scope, IAM policies, incident response procedures, subprocessor list, data locations, export capabilities, and restore results. The team discovers the assurance report excludes an add-on analytics service used by the CRM; the vendor is asked to provide separate details and scope clarification.

### Step 4: Shared Responsibility

The CSP is responsible for operating the SaaS application and underlying infrastructure per contract. The enterprise is responsible for tenant configuration, SSO, MFA, roles, export permissions, API integrations, data classification, and user monitoring.

### Step 5: Clauses and Controls

The contract specifies processing locations, incident notification timelines, data subject rights support, subprocessor notices, SLAs, export formats, exit assistance window, and deletion confirmation. Before go-live, the enterprise tests SSO, permissions, audit logs, data sharing, exports, and restores within service scope.

### Step 6: Monitoring

The vendor owner tracks SLAs, assurance reports, subprocessor changes, incidents, and costs. Security monitors configurations and privileges; Privacy tracks data obligations; the business owner evaluates business fulfillment. Exceptions are logged in the risk register and escalated per risk appetite.

### Step 7: Exit Readiness

The enterprise tests exporting customer data and metadata, verifies import into another environment, estimates migration duration, identifies API dependencies, and requires deletion confirmation upon termination. If data cannot be exported completely or exit costs are prohibitive, this risk must be approved prior to signing or renewal.

## 23. CSP Risk Assessment Record Template

A vendor risk record may include:

| Field | Details to record |
|---|---|
| Vendor ID/name | CSP code and name |
| Contracting entity | Contracting legal entity |
| Service/product | Specific cloud service |
| Service model | IaaS, PaaS, or SaaS |
| Deployment model | Public, private, hybrid, or multi-cloud |
| Business owner | Business owner |
| Vendor owner | Internal contact managing the CSP |
| Criticality | Criticality tier |
| Data classification | Data types and sensitivity |
| Data location/flows | Storage, processing, backup, and transfer locations |
| Subprocessors | Relevant sub-parties and services |
| Shared responsibility | CSP/customer responsibility matrix |
| Inherent risk | Inherent risk and scenarios |
| Due diligence | Records, results, and exceptions |
| Assurance reports | SOC/ISO/assessments, scope, period, and findings |
| Contract/SLA | Clauses, commitments, and audit rights |
| Customer controls | IAM, encryption, logging, configuration, backups |
| BCP/DR | RTO, RPO, restore, and failover evidence |
| Concentration/lock-in | Dependencies, costs, and exit duration |
| Residual risk | Post-control risk level |
| Treatment/acceptance | Actions, owner, approval, and deadline |
| Monitoring | KPI/KRIs, triggers, and review schedule |
| Exit plan | Export, migration, deletion, and access revocation |

Records should link to contracts, assurance reports, architecture, data maps, the risk register, and control evidence. Never store access secrets or unnecessary sensitive data inside vendor risk records.

## 24. Common Mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Assuming CSP handles all security | Leaves tenant, data, and identity controls unaddressed | Build service-specific shared responsibility matrix |
| Checking only certificates | Misses scope, period, exceptions, and CUECs | Read reports and cross-check against service in use |
| Using SLAs as sole proof of resilience | Fails to prove end-to-end recovery | Test backups, restores, and failovers |
| Failing to identify subprocessors | Overlooks processors and data flows | Maintain inventory and track changes |
| Treating region as total data location | Overlooks backups, logs, and remote support | Map data flows and verify replicas |
| Not managing tenant configurations | Creates overly broad access or public storage | Baselines, monitoring, and change control |
| Assuming multi-cloud eliminates concentration | Shared dependencies remain in IAM, network, or software | Analyze common-cause failures and dependencies |
| Never testing export/exit | Discovers lock-in only when leaving the service | Test portability pre-signature and periodically |
| Ignoring egress and support costs | Misjudges exit cost estimates | Model full-lifecycle costs |
| Assessing CSP only once | Misses new changes and incidents | Continuous monitoring and trigger-based reassessment |
| Lacking an internal owner | Issues fall through cracks between teams | Designate vendor owner and risk owner |
| Treating service credits as full remedy | Leaves business damage and residual risk unaddressed | Evaluate remedies, continuity, and overall treatment |

## Self-Check

Before approving use or renewal of a cloud service, ask:

- What business objective does the service support and how critical is it?
- Have the IaaS/PaaS/SaaS and deployment models been identified?
- Are data, locations, transfer flows, and subprocessors clear?
- Does the shared responsibility matrix specify owners and evidence?
- Did due diligence cover security, privacy, availability, financials, and support?
- Do SOC/ISO reports match the legal entity, service, period, and scope?
- Have CUECs, carve-outs, and findings been evaluated?
- Does the contract address incidents, data, SLAs, audits, subprocessors, and exit?
- Have tenant controls, IAM, encryption, logging, and configurations been tested?
- Do backups, restores, and failovers meet RTO/RPO and have they been verified?
- Have concentration risk and lock-in been assessed?
- Is residual risk within appetite and approved by proper authority?
- Are there assigned owners, KPI/KRIs, reassessment triggers, and an exit plan?

If any answers are missing, document the gaps, owners, and completion conditions. Never move a service to production or execute major renewals without understanding critical risks and organizational responsibilities.

## Conclusion

Cloud service provider risk stems from external service dependency, the shared responsibility model, distributed data, multi-tenant environments, supply chains, and switching constraints. CSP assessment must examine criticality, inherent risk, security and operational capabilities, assurance reports, contracts, SLAs, data location, subprocessors, resilience, concentration, and lock-in.

Effective governance must continue post-signature: organizations must configure and monitor their own responsibilities, track changes and incidents, test recovery, update residual risk, and preserve exit readiness. When the vendor owner, risk owner, and Security, Privacy, Architecture, Procurement, Legal, and Operations teams collaborate with clear accountability, organizations can capture cloud benefits while maintaining control and defensibility.
