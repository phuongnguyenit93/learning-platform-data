# Third-party risk governance

In the **Third-party governance** chapter, third-party risk governance is the system of policies, accountabilities, processes, and controls that helps an organization identify, assess, treat, and monitor risks arising from vendors, partners, contractors, and outsourced services. The goal is to ensure that using external resources does not degrade the organization's security, integrity, availability, privacy, compliance capability, or ability to sustain operations.

In the **SECURITY_GOVERNANCE_RISK** module, third-party risk must be managed as part of overall risk governance. A vendor may store customer data, operate cloud infrastructure, develop software, monitor security, or access critical systems. Therefore, outsourcing decisions must be based on dependency and impact while maintaining the organization's accountability for its data, services, and obligations. Effective governance must cover the entire lifecycle: prior to selection, during contracting and implementation, throughout service delivery, when changes or incidents occur, and upon relationship termination.

## 1. What is third-party risk governance?

**Third-party risk governance** is how an organization establishes direction, decision-making authority, accountability, and oversight mechanisms to control risks from external parties that have a relationship to supply goods, services, technology, data, or supporting activities.

A third party can be:
- A provider of technology, software, hardware, or cloud services.
- A security service provider such as SOC, MDR, testing, or incident response.
- A contractor for system development, maintenance, and operations.
- A partner that processes, stores, transmits, or analyzes data.
- A data center, telecommunications, payment, or infrastructure provider.
- A consultant, auditor, agent, distributor, or business process support entity.
- A subcontractor or a party that further outsources part of a service.

Third-party risk is the possibility that an external party fails to meet requirements, experiences an incident, is compromised, or changes operations, thereby affecting the organization's objectives. Impact can arise even when internal systems are not directly attacked. For example, a cloud provider experiencing a regional service outage can disrupt applications; a compromised subcontractor can expose data; a software vendor releasing a malicious update can affect the supply chain.

Third-party risk governance is not only a pre-contract security assessment. It must integrate vendor management, procurement, legal, privacy, information security, service management, change management, and business continuity.

## 2. Why is third-party risk governance needed?

Organizations increasingly depend on external service and technology ecosystems. That dependency increases capability and delivery speed, but it also expands the risk surface.

Third-party risk governance helps:
1. Identify data, systems, and processes that depend on vendors.
2. Allocate due diligence and monitoring effort based on criticality.
3. Assess security capability, resilience, and compliance prior to engagement.
4. Embed information security requirements, audit rights, and notification obligations into contracts.
5. Clarify shared responsibilities between the organization and the vendor.
6. Detect changes, incidents, service degradation, and subcontractor risks early.
7. Reduce concentration risk and hard-to-replace dependencies.
8. Ensure plans exist for transition, access revocation, and data handling upon termination.
9. Provide evidence to leadership, customers, auditors, and competent authorities.

Risk cannot be eliminated entirely by transferring responsibility in a contract. The organization must still manage decisions, data, configurations, access rights, and obligations within its scope. A vendor's certification report or questionnaire is only one piece of evidence; scope, period, exceptions, and actual responsibilities must be reviewed.

## 3. Distinguishing third parties and related concepts

The organization should standardize terminology because different relationship types can entail different responsibilities and control levels.

| Concept | Meaning | Example |
|---|---|---|
| Third party | An external organization or individual with a relationship to supply, support, or participate in activities | Cloud service provider |
| Vendor / Supplier | A party providing products or services | Software vendor |
| Service provider | A party operating or delivering a service to the organization | Outsourced SOC |
| Contractor | An individual or entity hired to perform work | Development contractor |
| Subcontractor / Fourth party | A party engaged by a vendor to perform part of a service | Subcontractor storing data |
| Business partner | A partner collaborating to deliver products or services | Payment integration partner |
| Outsourcing | Assigning an activity or process to an external party to perform | Outsourcing infrastructure operations |
| Supply chain | The network of parties involved in supplying products, services, or components | Software supply chain |

A vendor may simultaneously be a data processor, subcontractor, or business partner. Classification should be based on function, access, data, and dependency rather than contract title alone.

## 4. Scope of a third-party risk governance program

The scope must include relationships that can affect the organization's assets, data, services, obligations, or operations. The program should not be limited to IT vendors if business vendors also access sensitive data or critical facilities.

Scope dimensions include:
- **Relationships:** vendors, partners, consultants, contractors, and subcontractors.
- **Services:** cloud, SaaS, software development, operations, storage, support, and data processing.
- **Assets:** systems, networks, applications, devices, data, keys, and credentials.
- **Activities:** business processes, transactions, customer support, monitoring, and recovery.
- **Geography:** service delivery locations, data storage and processing locations, and cloud regions.
- **Lifecycle stage:** selection, contracting, operations, renewal, and termination.
- **Dependencies:** subcontractors, platform services, infrastructure providers, and interconnections.

Thresholds must be defined for including a relationship in the inventory. For example, an office supplies vendor without access to data or systems may be managed under standard procurement procedures; a vendor supporting production servers must be brought into the full TPRM program.

## 5. Governance model and foundational principles

The program requires a policy and decision-making mechanism approved by leadership. Core principles include:

- **Accountability does not disappear when outsourcing:** the organization remains accountable for obligations and decisions within its scope.
- **Risk-based tiering:** due diligence, contracting, and monitoring levels are commensurate with impact and dependency.
- **Full-lifecycle management:** controls prior to signing, during onboarding, in operations, upon changes, and at termination.
- **Clear shared responsibility:** each control has a designated owner and executing party.
- **Verifiable evidence:** conclusions are based on source, period, scope, and verification results.
- **Time-bound exception management:** every deviation requires an owner, rationale, compensating controls, and a review date.
- **Continuous monitoring:** pre-contract assessment does not replace ongoing oversight throughout the relationship.
- **Exit capability:** alternatives, data migration, and access revocation plans exist when needed.
- **Risk governance integration:** third-party risks link with the Risk Register, incident management, and business continuity.

A governance model may include executive leadership approving risk appetite and policy; a risk committee overseeing critical vendors; a GRC function coordinating methodology; procurement managing purchasing processes; legal reviewing contracts; security and privacy performing specialist assessments; and business owners accountable for business need and service outcomes.

## 6. Third-party risk governance lifecycle

A standard lifecycle can be divided into the following stages:

~~~mermaid
flowchart TD
    A["Service need"] --> B["Third-party registration and classification"]
    B --> C["Inherent risk assessment"]
    C --> D["Due diligence and verification"]
    D --> E["Gap remediation and contract negotiation"]
    E --> F["Approval and onboarding"]
    F --> G["Operational monitoring"]
    G --> H["Periodic and event-driven review"]
    H --> I{"Renew, change, or terminate?"}
    I -->|Renew / change| C
    I -->|Terminate| J["Offboarding and completion verification"]
    J --> K["Record retention and relationship closure"]
~~~

Stages can repeat. Changes in services, access, data, locations, or subcontractors can alter risk levels and due diligence requirements. Initial approval should not be treated as a perpetual license.

## 7. Building a third-party inventory

An inventory is the foundation for knowing whom the organization depends on and where those relationships are managed. Without a complete inventory, the organization struggles to detect critical vendors, concentration risks, or unassessed services.

Each record should contain:
- Third-party ID and legal name.
- Relationship type and services provided.
- Business owner and vendor manager.
- Purchasing unit, contract, and term.
- Supported assets, systems, and processes.
- Types of data accessed or processed.
- Access level and connection method.
- Service delivery and data storage locations.
- Subcontractors or fourth parties involved.
- Criticality tier and risk classification.
- Due diligence, approval, and exception status.
- Last assessment date and next review date.
- Open incidents, findings, and actions.
- Relationship status: proposed, under assessment, active, suspended, terminated.

The inventory should be reconciled against procurement, finance, contract management, CMDB, IAM, and data processing registers. Self-reported data from a single unit may miss informal relationships, trial accounts, or SaaS services purchased with personal cards. A process is needed to detect and address shadow IT.

## 8. Third-party criticality classification

Not every vendor requires the same level of due diligence. The organization needs to tier vendors based on impact if the service is disrupted, data is exposed, or the vendor fails to meet obligations.

Tiering factors:
1. Sensitivity and volume of processed data.
2. Access to systems, networks, or production environments.
3. Criticality of the service to business operations.
4. Substitutability and transition time.
5. Dependency level and number of services using the same vendor.
6. Geographic location and data sovereignty requirements.
7. Involvement of subcontractors and the supply chain.
8. Legal, contractual, and customer obligations.
9. History of incidents, breaches, or findings.
10. Concentration level and cascading impact.

Example tiering scale:

| Tier | Description | Example | Governance approach |
|---|---|---|---|
| Tier 1 — Critical | Can severely impact essential services, sensitive data, or administrative privileges | Production cloud, core payment, SOC handling critical alerts | Deep due diligence, executive approval, strict clauses, continuous monitoring, and exit plan |
| Tier 2 — High | Has access to important data or systems, but viable alternatives exist | SaaS storing customer data, system maintenance contractor | Risk-domain due diligence, security contract clauses, periodic review |
| Tier 3 — Medium | Supports business operations with limited access or low-sensitivity data | Internal support service | Tailored questionnaire, standard clauses, periodic monitoring |
| Tier 4 — Low | No access to important data or systems, low dependency | General goods supplier | Basic checks and procurement management |

A tier is a resource allocation tool, not a badge of assurance. Tier escalation must be allowed when new access, incidents, data changes, or increased dependencies arise.

## 9. Inherent risk assessment

Inherent risk is the risk level before accounting for specific controls of the vendor or the organization. Initial assessment helps determine the required due diligence and monitoring intensity.

A screening questionnaire may examine:

| Risk domain | Assessment question |
|---|---|
| Data | Does the vendor access, store, transmit, or process sensitive data? |
| Access | Are there privileged accounts, remote connections, or production access? |
| Service | Does the service support critical processes or require high availability? |
| Technology | Does it use cloud, APIs, third-party software, or critical open-source components? |
| Location | In which countries or regions are data and operations located? |
| Subcontractors | Are other parties involved in processing data or operating the service? |
| Recovery | Are backup, recovery, redundancy, and testing capabilities in place? |
| Compliance | Are there specific legal, contractual, or standard obligations? |
| Concentration | Do multiple important services depend on the same vendor? |
| Substitutability | Can transition occur within a timeframe acceptable to the organization? |

A low, medium, high, and critical scale or a scoring model may be used. However, assumptions and calculation logic must be documented. Scores should not be summed mechanically if a single condition can create very high impact despite a low total score.

## 10. Due diligence — pre-engagement assessment

Due diligence is the process of collecting and verifying information to evaluate a third party's capabilities, controls, trustworthiness, and ability to meet requirements before the organization commits.

### 10.1. Due diligence domains

- **Governance and policy:** accountability structure, security policies, risk management, and oversight.
- **Identity and access management:** MFA, authorization, privileged accounts, access reviews, and revocation.
- **Data protection:** classification, encryption, key management, retention, deletion, and data handling.
- **Security operations:** patching, secure configuration, EDR, monitoring, logging, and response.
- **Secure development:** source code management, testing, dependencies, release management, and pipeline protection.
- **Business continuity:** backups, disaster recovery, RTO/RPO, exercises, and recovery capability.
- **Incident management:** detection, notification, investigation coordination, evidence preservation, and remediation.
- **Subcontractors:** list, roles, locations, and controls of participating parties.
- **Compliance and assurance:** certifications, independent reports, assessment results, and open findings.
- **Financial and operational viability:** long-term sustainability, dependencies, and service discontinuation risk.
- **Privacy and legal:** data processing roles, data transfers, obligations, and contractual terms.

### 10.2. Evidence that may be requested

- Policies and control descriptions.
- Certifications or assurance reports with appropriate scope.
- Testing, vulnerability scanning, and remediation reports.
- Incident response and recovery exercise results.
- Architecture and data flow diagrams.
- Subcontractor lists.
- Incident notification procedures.
- Access management and access review evidence.
- Security terms and data processing addenda.
- Period SLA and incident reports.

Assurance reports must be reviewed carefully. Check report type, criteria, period, covered systems and services, issuing body, qualified opinions, carve-outs, complementary user entity controls (CUECs), and bridge letters if applicable. A parent company certification does not necessarily cover the legal entity, service, or location used by the organization.

### 10.3. Response analysis and verification

Every "Yes" answer in a questionnaire should not be accepted without evidence. It is necessary to:
- Verify whether answers match documentation and scope.
- Clarify vague or inconsistent responses.
- Verify critical controls using appropriate independent evidence.
- Record unanswered questions and limitations.
- Evaluate the vendor's findings and remediation plans.
- Define prerequisites prior to signing or onboarding.

## 11. Residual risk assessment and acceptance decisions

After reviewing the vendor's controls and the organization's measures, residual risk must be assessed. High inherent risk is not automatically eliminated by a certification; it is necessary to verify whether controls apply to the exact service and operated during the period.

A decision record should document:
- Inherent risk and residual risk.
- Vendor controls relied upon.
- Additional controls the organization must implement.
- Open findings and gaps.
- Impact if the risk materializes.
- Alternatives or dependency reduction options.
- Accountable owner and approving authority.
- Conditions, duration, and review date.
- Compensating controls and monitoring indicators.

Risk acceptance must follow the organization's risk appetite, thresholds, and delegation of authority. Internal risk acceptance cannot be used to override legal obligations or contracts that prohibit waivers. If risk exceeds thresholds, it must be mitigated, the service modified, another vendor chosen, or the relationship discontinued.

## 12. Contracts and information security clauses

Contracts are a key mechanism to turn governance requirements into enforceable obligations. Clauses must fit the service type, data, access level, and risk level.

Clause groups to consider:

| Group | Content to define |
|---|---|
| Service scope | Services, systems, locations, data, and responsibilities of each party |
| Security | Security obligations, personnel, training, and breach handling |
| Access control | MFA, least privilege, privileged accounts, remote access, and access revocation |
| Data protection | Processing roles, purpose, data types, location, retention, deletion, and transfer |
| Encryption | Encryption in transit and at rest, key management, and responsibilities |
| Incidents | Notification timeframe, content, investigation coordination, and evidence provision |
| Vulnerabilities and patching | Remediation timelines by severity, vulnerability notification, and verification |
| Subcontractors | Approval conditions, change notification, and flow-down accountability |
| Service continuity | SLA, RTO/RPO, backups, DR, and exercises |
| Assurance and audit | Rights to receive reports, audit, verify remediation, and reasonable limits |
| Changes | Notification of changes to service, architecture, location, and controls |
| Termination | Data return/deletion, access revocation, transition support, and completion confirmation |
| Liability and indemnification | Allocation of liability, caps, and agreed exceptions |
| Record retention | Record types, retention periods, access rights, and availability |

Clauses must be specific enough to be operationalized. For example, "the vendor notifies of incidents promptly" is less clear than a clause defining when the clock starts, notification channels, minimum content, and update obligations. Specific timeframes must be determined by legal and relevant stakeholders based on applicable obligations, rather than applying a single generic number to every service.

## 13. Shared responsibility model

In cloud, SaaS, and outsourced services, some controls are operated by the vendor, some are the customer's responsibility, and some require coordination.

| Domain | Vendor may be responsible for | Using organization may be responsible for |
|---|---|---|
| Physical infrastructure | Facilities, power, physical controls per service | Evaluating assurance and configuring the service appropriately |
| Cloud platform | Protecting the platform layer per service model | IAM, tenant configuration, networking, data, and workloads |
| SaaS | Application and service infrastructure security | Users, permissions, configuration, data, and usage monitoring |
| Software development | Development process per contract | Security requirements, acceptance, release approval, and risk management |
| Outsourced SOC | Monitoring log sources and reporting per SLA | Providing log sources, alert triage, response decisions |
| Backup | Operating the backup platform if in service scope | Defining RPO/RTO, data scope, restore permissions, and testing |

The actual model must be based on the contract, architecture, and service type. The organization should maintain a RACI or responsibility matrix so each control has an accountable, responsible, consulted, and informed party.

## 14. Third-party onboarding and access provisioning

Once approved, the vendor must undergo controlled onboarding. Access should not be granted merely because a contract has been signed.

Key steps:
1. Confirm the approval decision and prerequisites.
2. Identify authorized individuals, accounts, devices, and organizations.
3. Grant least-privilege access by role and duration.
4. Require MFA and controlled access methods.
5. Use individually named accounts; avoid shared accounts.
6. Establish remote access through managed channels.
7. Log access sessions and sensitive actions.
8. Assign an internal owner accountable for oversight.
9. Test connectivity and verify configuration.
10. Record start date, expiration date, and revocation conditions.

Vendor access should be tied to a contract, ticket, internal sponsor, and expiration date. It must be reviewed when vendor personnel change, work ends, or the service transitions to a new phase.

## 15. Ongoing monitoring during service delivery

Initial due diligence reflects only a point in time. A vendor's capabilities, configurations, personnel, and risks can change during the engagement.

Monitoring activities:
- Tracking SLAs, availability, and service quality.
- Reviewing incidents, vulnerabilities, and security findings.
- Tracking assurance reports and expiring certifications.
- Checking finding remediation plans.
- Reviewing vendor access rights.
- Monitoring changes to services, architecture, and data locations.
- Checking new subcontractors or supply chain changes.
- Reassessing risk level and tier.
- Reviewing business continuity and recovery plans.
- Tracking contractual clauses and upcoming obligations.

Monitoring frequency should be based on tier, rate of change, and risk. Critical vendors may require continuous alert and SLA tracking, frequent finding reviews, and formal annual or event-driven assessments. Low-risk vendors can be reviewed more lightly. Specific cycles must be defined by the organization and adjusted per obligations.

## 16. Third-party incident management

An incident at a vendor can directly affect the organization's data, services, or obligations. The process must define how incidents are received, assessed, coordinated, and tracked.

When an incident is reported or detected:
1. Verify the affected vendor, service, systems, and data.
2. Determine timing, scope, incident type, and information source.
3. Activate internal incident response according to severity.
4. Require the vendor to preserve logs, evidence, and timelines.
5. Assess impact on confidentiality, integrity, and availability.
6. Determine notification obligations to customers, partners, or competent authorities.
7. Coordinate containment, remediation, and recovery.
8. Track updates, decisions, and deadlines.
9. Evaluate root cause and preventive actions.
10. Update the Risk Register, vendor register, and relationship continuation decision.

Contracts should define notification deadlines and minimum content, yet the organization still needs after-hours contacts for critical services. The organization should not wait for the vendor's final report before starting its own impact assessment or fulfilling its own notification obligations.

## 17. Subcontractor and supply chain risk management

A vendor may use multiple subcontractors to deliver a service. This represents an extended risk because the organization may lack full visibility into participating parties or changes in the chain.

Required actions:
- Require vendors to declare relevant subcontractors.
- Identify the services, data, and locations handled by each party.
- Define prior notification or approval conditions before changes.
- Require security obligations to flow down to subcontractors.
- Assess the criticality of subcontractors.
- Require the vendor to oversee and remain accountable for the chain.
- Track changes in ownership, location, and processing models.
- Retain rights to request information or evidence where appropriate.

Not every subcontractor requires direct due diligence. The approach depends on control, criticality, data, and contractual obligations. However, subcontractors with access to sensitive data or operating critical components must not be overlooked.

## 18. Concentration risk and vendor dependency

Concentration risk arises when multiple critical services or operations depend on the same vendor, platform, geographic region, or subcontractor chain. A single incident can simultaneously affect multiple services.

Factors to assess:
- Proportion of critical services dependent on one vendor.
- Number of systems and units sharing one platform.
- Dependency on the same cloud region or telecommunications infrastructure.
- Degree of correlation across seemingly independent vendors.
- Substitutability and exit timeframe.
- Data availability and portability.
- Concentrated access and operational knowledge.
- Financial, geopolitical, or supply chain disruption risks.

Measures may include vendor diversification, multi-region design, independent backups, standardized data export, maintaining operational documentation, and failover exercises. Diversification also adds complexity and cost; the benefit of reducing concentration must be weighed against the ability to manage multiple parties.

## 19. Change management in third-party relationships

Changes that can alter risk and contractual requirements:
- Changes to service scope or architecture.
- Moving data storage or processing regions.
- Adding subcontractors.
- Changes in personnel with access.
- Changes in permissions or connection methods.
- Changes in vendor ownership, mergers, or acquisitions.
- Changes in certifications, controls, or financial standing.
- Changes to SLAs or contractual terms.
- Changes to support model and operating hours.

Every material change must be notified, impact-assessed, approved, and documented. Depending on severity, it may require risk reassessment, supplemental due diligence, contract updates, testing, and transition planning.

## 20. Renewal and periodic reassessment

Contract renewal is an important checkpoint to re-evaluate continuing the relationship. Auto-renewal without reviewing risk and performance should be avoided.

Before renewal, it is necessary to:
- Confirm current business need and dependency level.
- Review SLA performance and service quality.
- Review incidents, findings, complaints, and open actions.
- Verify valid assurance reports and certifications.
- Assess changes in data, architecture, locations, and subcontractors.
- Update inherent and residual risks.
- Identify additional contractual requirements needed.
- Evaluate alternatives and switching costs.
- Submit for approval according to tier and authority.

If unacceptable risk is identified, the organization should reduce scope, require remediation prior to renewal, apply compensating controls, or plan termination.

## 21. Offboarding and relationship termination

Contract expiration does not mean data, access, and risks automatically vanish. Offboarding must be planned and verified.

Key activities:
1. Confirm termination date, service scope, and owner.
2. Inventory accounts, tokens, keys, certificates, and connections to revoke.
3. Revoke access for vendor and subcontractor personnel.
4. Revoke or rotate secrets, API keys, passwords, and shared keys.
5. Return or transfer data per contract.
6. Confirm deletion of data and copies when required and aligned with retention obligations.
7. Recover devices, badges, assets, and internal information.
8. Transfer documentation, configurations, source code, and operational knowledge.
9. Verify replacement services and continuity plans.
10. Verify no unintended connections or access remain.
11. Close tickets, update the inventory, and archive vendor confirmation.

Data that must be deleted must be distinguished from data that must be retained under legal, contractual, or evidence preservation obligations. Deletion must have appropriate basis, scope, timing, and evidence. If the vendor cannot delete immediately due to backups or technical cycles, record the deadline, protective controls, and final confirmation upon completion.

## 22. Managing vendor exceptions and findings

A vendor may fail to meet certain requirements or have open findings. The organization must distinguish:
- Pre-signing gaps.
- Operational deviations.
- Breaches of contract or obligations.
- Information security incidents.
- Time-bound approved exceptions.
- Residual risks accepted under proper authority.

An exception record must include the deviated requirement, rationale, scope, risk, compensating controls, owner, approving authority, expiration date, and closure criteria. Internal exceptions must not be used to waive mandatory obligations or another party's contractual obligations without valid basis.

Findings must be tracked until remediation evidence is obtained. If a vendor only submits a plan without implementing it, the status cannot be marked closed. For severe findings, it may be necessary to restrict access, suspend a function, or exercise contractual termination rights.

## 23. Integrating TPRM with other governance processes

Third-party governance must link with existing processes so data and decisions are not fragmented.

| Process | Integration point |
|---|---|
| Enterprise risk management | Feed third-party, concentration, and residual risks into the Risk Register |
| Procurement | Mandate risk screening prior to commitment or purchase orders |
| Contract management | Track security clauses, terms, renewals, audits, and exit rights |
| Privacy management | Map data processing roles, purposes, locations, and subcontractors |
| Identity and access management | Provision, review, and revoke vendor personnel access |
| Change management | Assess changes in service, architecture, data location, and connectivity |
| Incident response | Coordinate notification, investigation, and response for vendor incidents |
| Business continuity | Assess dependencies, RTO/RPO, alternatives, and exercises |
| Vulnerability management | Track vulnerabilities in third-party components and services |
| Compliance management | Map legal, contractual, and customer obligations |
| Audit and assurance | Collect reports, evidence, and track findings |
| Asset management | Link vendors with systems, data, and asset owners |

When a system or vendor changes, information must be updated consistently across related registers. Stable identifiers enable traceability from vendor to service, asset, risk, control, contract, and evidence.

## 24. Records and evidence to maintain

A TPRM program must preserve decision trails and operational evidence.

| Record | Content |
|---|---|
| Third-party inventory | List, services, owner, tier, status, and review dates |
| Risk assessment | Inherent risk, controls, residual risk, assumptions, and conclusion |
| Due diligence | Questionnaires, reports, evidence, findings, and verification |
| Approval record | Approver, conditions, exceptions, and decision date |
| Contract register | Contracts, security addenda, SLAs, terms, and audit rights |
| Responsibility matrix | Allocation of responsibilities for shared controls |
| Access record | Accounts, privileges, durations, approvals, and revocations |
| Monitoring record | SLAs, incidents, assurance reports, reviews, and alerts |
| Finding/action register | Findings, severity, owner, due date, and closure evidence |
| Subcontractor register | Subcontractors, services, data, locations, and status |
| Exit plan | Transition, data, access, assets, and deletion confirmation |
| Audit trail | Updater, timestamp, change, and rationale |

Evidence must include source, timestamp, period, scope, and appropriate access controls. All vendor documents should not be stored where every employee can access them. They must be classified, encrypted, and governed by retention periods.

## 25. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Board / Executive management | Approve policy, risk appetite, and oversee critical risks |
| Third-party risk function | Manage methodology, inventory, tiering, assessments, and reporting |
| Business owner | Define business need, service objectives, and own business risk |
| Vendor manager | Coordinate relationship, service performance, renewals, and vendor communication |
| Procurement | Ensure purchasing process triggers screening and approvals |
| Legal | Review contracts, obligations, audit rights, liability, and termination conditions |
| Security | Assess technical controls, access, monitoring, and incidents |
| Privacy / Data protection | Assess data processing, roles, locations, and data subject rights |
| Compliance / GRC | Map obligations, track gaps, and report compliance |
| IT / Service owner | Confirm architecture, connectivity, operations, and availability |
| Risk owner | Assess residual risk and propose treatment or acceptance |
| Internal audit | Independently assess program design and effectiveness within scope |

A clear RACI prevents situations where procurement assumes security bears all risk, or the business owner assumes the vendor is solely responsible. The business owner must own service usage and business decisions; specialist functions provide assessments and controls according to their roles.

## 26. Governance metrics and reporting

Metrics should measure coverage, due diligence quality, monitoring effectiveness, and finding remediation capability.

| Metric | Reference measurement | Meaning |
|---|---|---|
| Inventoried vendor rate | Recorded vendors / total vendors identified across sources | Measures coverage |
| Critical vendor assessment rate | Critical-tier vendors with valid assessments / total active critical-tier vendors | Measures readiness |
| Pre-signing due diligence completion rate | Engagements completing due diligence before commitment / total requiring due diligence | Measures entry gate control |
| Contract security clause compliance rate | Contracts meeting required clause set / total in-scope contracts | Measures contract governance |
| Overdue finding rate | Open overdue findings / total open findings | Measures backlog |
| High-risk residual risk approval rate | High-risk records with valid decisions / total high-risk records requiring approval | Measures decision discipline |
| On-time review rate | Vendors reviewed on schedule / total vendors due for review | Measures monitoring |
| Subcontractor disclosure rate | Critical vendors with subcontractor info / total critical vendors | Measures chain visibility |
| Verified offboarding rate | Terminated relationships with verified access revocation and data handling / total terminated | Measures secure closure |
| Concentration level | Share of critical services or spend dependent on each vendor | Detects concentrated dependency |
| Vendor incident handling time | Time from detection to containment/recovery per definition | Tracks response capability |
| Recurrence rate | Repeated findings with same root cause / total closed findings | Measures remediation quality |

Questionnaire completion count alone should not be optimized. A critical vendor with a completed questionnaire but no evidence verification or exit plan can still pose major risk. Dashboards should segment by tier, service, data type, access level, finding age, and dependency level.

## 27. Example: governing a cloud vendor storing customer data

A digital services organization wants to use a cloud platform to store and process customer data. The cloud provider operates the infrastructure, while the organization manages the tenant, applications, identities, and data.

### 27.1. Registration and classification

The business owner submits a service request and declares:
- Customer data to be stored and processed.
- Production systems and connected APIs.
- Administrative privilege levels of the internal team.
- Intended storage regions.
- Dependencies on backup, logging, and identity services.
- Impact if the platform is unavailable.

Due to sensitive data and service criticality, the vendor is classified as Tier 1.

### 27.2. Due diligence

The TPRM team coordinates with security, privacy, legal, and IT:
- Reviews assurance reports and service scope.
- Verifies data processing locations and subcontractors.
- Evaluates access management, encryption, logging, and incident response.
- Reviews RTO/RPO, backups, and recovery testing.
- Checks audit rights, incident notification, and data deletion terms.
- Documents CUECs that the organization must implement.

A vendor certification or assurance report serves as supporting evidence, but tenant configurations and customer-managed controls must still be assessed separately.

### 27.3. Contracting and approval

The contract specifies service scope, security, data processing, locations, subcontractors, SLAs, incident notification, evidence delivery, audit support, and offboarding. The risk owner assesses residual risk and submits for approval according to tier.

### 27.4. Onboarding and operations

The organization enables MFA, configures least privilege, restricts connectivity, enables logging and alerting, tests backups, and assigns owners for each configuration. Operations monitors SLAs, alerts, and vendor changes. GRC periodically reviews assurance reports and open findings.

### 27.5. Change and termination

If the vendor notifies of a data region transfer or a new subcontractor, the organization reassesses obligations, risks, and the contract before approving. Upon service termination, the organization exports data, verifies integrity, migrates to an alternative platform, revokes access, and requests data handling confirmation per the contract.

The example shows that cloud governance must combine vendor responsibility with the organization's configuration and operational responsibilities, while managing both changes and exit capability.

## 28. Common mistakes

- **Assessing only before signing:** failing to monitor during the engagement.
- **Incomplete inventory:** missing SaaS tools, subcontractors, or relationships purchased directly by business units.
- **Tiering solely by contract value:** ignoring data, access, and dependency levels.
- **Relying solely on self-reported questionnaires:** failing to verify critical evidence.
- **Treating certifications as absolute assurance:** failing to check scope, period, exceptions, and CUECs.
- **Unclear shared responsibility:** assuming the vendor handles all responsibilities.
- **Contracts lacking operational obligations:** vague clauses without timelines and evidence.
- **Uncontrolled subcontractors:** not knowing which parties data flows through.
- **Ignoring concentration risk:** multiple critical services relying on one platform.
- **Not reviewing access:** vendor accounts remaining active after work ends.
- **No change management:** moving data regions or altering services without reassessment.
- **No exit plan:** data and services locked into the vendor.
- **Closing findings upon receiving a plan:** failing to verify remediation.
- **Using risk acceptance to replace mandatory obligations:** creating invalid decisions.
- **Not updating the Risk Register:** isolating vendor risks from overall governance.

## 29. Self-check for a third-party risk governance program

1. Does the organization have a complete inventory of vendors and services impacting data, systems, or operations?
2. Does every relationship have a clear business owner, vendor manager, and tier?
3. Is the due diligence level based on data, access, criticality, and substitutability?
4. Does due diligence verify scope, period, exceptions, and evidence?
5. Are inherent and residual risks documented and approved with proper authority?
6. Do contracts include clauses for security, data, incidents, subcontractors, audit, and exit?
7. Is shared responsibility clearly assigned for each control?
8. Does onboarding enforce least privilege, MFA, expiration, and logging?
9. Are SLAs, findings, certifications, changes, and incidents monitored throughout the lifecycle?
10. Are subcontractors and concentration risks assessed?
11. Does renewal include reassessment and evaluation of alternatives?
12. Does offboarding verify access revocation, data handling, and service transition?
13. Do findings have owners, deadlines, interim measures, and closure verification?
14. Is TPRM integrated with the Risk Register, procurement, contracts, IAM, incident management, and business continuity?
15. Do dashboards reflect critical risks, backlogs, and concentrated dependencies?

Third-party risk governance enables an organization to see and control dependencies beyond internal boundaries. When every relationship is recorded, tiered by impact, verified with evidence, bound by clear contractual responsibilities, monitored in operations, and verified at termination, the organization can use external services with risks understood and managed across the entire lifecycle.
