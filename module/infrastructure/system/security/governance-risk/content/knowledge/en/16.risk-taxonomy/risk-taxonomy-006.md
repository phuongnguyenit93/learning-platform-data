# Third-party risk

## Third-party risk in information security risk governance

**Third-party risk** is the possibility that an organization suffers loss or fails to achieve objectives because an external party supplies goods, services, technology, personnel, or processes information for the organization. Risk can arise from weak security, service outages, operational errors, legal violations, fraud, financial insolvency, ownership changes, or dependency on a vendor that the organization cannot easily replace.

In the `SECURITY_GOVERNANCE_RISK` module, third-party risk must be viewed as part of the organization's overall risk profile. When outsourcing data storage, infrastructure operations, software development, user support, or payment processing, an organization may delegate execution of activities while remaining accountable for its objectives, obligations, and customer impact. Therefore, it is necessary to identify relevant external parties, understand shared services and data, define accountability, assess risk before engagement, and monitor throughout the relationship lifecycle.

Third-party risk extends beyond a vendor's cybersecurity risk. It spans security, privacy, operations, resilience, legal, compliance, financial, strategic, ethical, and reputational dimensions. Even a vendor holding security certifications can pose risk if its service fails recovery targets, contracts omit audit rights, or the organization cannot retrieve its data upon contract termination.

## 1. Who is a third party?

A third party is an external organization or individual in a relationship to supply, support, or process part of the organization's activities. Scope can include:

| Third-party group | Common activities | Example risks |
|---|---|---|
| Technology providers | Cloud, hosting, SaaS, software, hardware, networking, and security | Data exposure, weak configuration, service outages |
| Data processors | Storage, analytics, customer support, transaction processing | Processing beyond purpose, unauthorized access, improper data transfers |
| Contractors and consultants | Development, integration, testing, operations, and advisory | Vulnerable source code, lingering access, conflicts of interest |
| Staff augmentation / BPO | Help desk, SOC operations, technical support, data entry | Shared accounts, unvetted or untrained personnel |
| Business partners | Distributors, agents, joint ventures, integration partners | Fraud, contract breach, exposure of shared information |
| Logistics and facilities | Hardware shipping, records storage, data centers | Lost/stolen equipment, unauthorized physical access, supply chain disruption |
| Professional services | Legal, audit, accounting, recruiting, healthcare, or specialist services | Exposed files, mishandled data, failure to meet professional duties |
| Vendor subcontractors | Supplying infrastructure, support, processing, or dependencies to primary vendors | Cascading risk via parties with whom the organization has no direct contract |

A third-party relationship can exist even without a traditional procurement contract. For example, using open-source libraries, federated identity providers, free analytics platforms, or public APIs. Contractual leverage may vary, yet technical dependencies and risks must still be identified.

### Distinguishing third parties and fourth parties

A **fourth party** is a vendor or organization used by a third party to deliver services to your organization. For example, an enterprise engages a SaaS vendor; that SaaS vendor uses a cloud provider to store data. The cloud provider is a fourth party in this chain.

Organizations do not have to manage every subcontractor at identical granularity. However, they must understand critical dependencies, onward transfers of data or access, change notification mechanisms, and cascading blast radius. A well-rated primary vendor may still depend on a fourth party carrying concentration risk or weak resilience.

## 2. Why manage third-party risk?

Engaging vendors provides specialist expertise, technology, and scale without building every capability in-house. Simultaneously, it introduces external dependencies and reduces direct visibility. Risk rises when vendors process sensitive data, hold privileged access, support critical services, or are hard to replace.

Third-party risk governance helps to:

- Identify which vendors can impact critical data, systems, and services.
- Assess security, operational, compliance, and resilience capabilities before engagement.
- Clarify responsibilities across the organization, vendors, and dependent parties.
- Embed information security requirements into selection, contracting, and acceptance.
- Track changes, incidents, findings, and remediation status throughout the contract.
- Reduce concentration risk in a single vendor, platform, or geographic region.
- Ensure the organization can transition, revoke access, and handle data at relationship end.
- Provide evidence for leadership, customers, regulators, and audits.

Never treat contract execution or a certificate as the end of risk management. Risk evolves as services, architectures, data, personnel, subcontractors, and threats change. Assessments must be maintained according to criticality and events.

## 3. Dimensions of third-party risk

A single vendor can generate multiple risk types concurrently. A taxonomy helps classify causes and impacts rather than viewing everything solely through technical security questions.

| Risk dimension | Aspects to evaluate | Examples |
|---|---|---|
| Information security | Confidentiality, integrity, availability, access control, encryption, monitoring, and response | Vendor staff access customer data without authorization |
| Privacy and data | Processing purpose, legal basis, location, data transfers, retention, deletion, and data subject rights | Personal data transferred to an unassessed subcontractor |
| Operations and service quality | Delivery capability, defects, SLAs, support, maintenance, and change handling | Transaction platform suffers outage during peak hours |
| Resilience and continuity | Backups, recovery, redundancy, continuity plans, and drills | Vendor cannot restore service within required timeframe |
| Legal and compliance | Statutory duties, licenses, industry rules, contracts, and customer demands | Data processing service fails residency or notification requirements |
| Financial and commercial | Solvency, pricing models, price hikes, insurance, and viability | Vendor becomes insolvent or imposes abrupt fee hikes |
| Strategy and dependency | Substitutability, lock-in, proprietary tech, and concentration | A single platform underpins multiple critical services |
| Supply chain and fourth parties | Subcontractors, software components, supply sources, and indirect dependencies | Compromised subcontractor exposes data of multiple customers |
| Personnel and ethics | Background checks, training, conduct, conflicts of interest, and labor practices | Support staff use shared accounts or misuse data |
| Reputation and communications | Reactions from customers, the public, partners, and regulators | Vendor incident erodes trust in the client organization |

Not every dimension carries equal weight for every service. A vendor processing customer data may require deep privacy review; a power or telecom provider for a data center requires focus on continuity and resilience; a consulting firm may require focus on confidentiality and conflicts of interest.

## 4. Scoping and inventorying third parties

Governance starts by identifying external entities supplying services or capable of accessing organizational assets, data, and services. Lists pulled solely from procurement often miss team-adopted SaaS, subcontractors, software libraries, free services, and legacy contracts.

Discovery sources may include:

- Procurement, contract, invoice, and payment systems.
- Vendor registries, service management tools, and CMDBs.
- Project files, architectures, API integrations, and data flows.
- SaaS application inventories, cloud accounts, and federated SSO integrations.
- IAM systems, remote access accounts, and vendor-assigned accounts.
- Software inventories, SBOMs, libraries, and service dependencies.
- Confirmations from business, system, and data owners.
- Incident records, audits, security reviews, and customer inquiries.

The third-party inventory should carry unique identifiers linked to associated services, contracts, assets, and risk records. One vendor may supply multiple services with different risk levels; never assign one blanket rating to a legal entity and apply it across every service.

### Fields of a third-party register

| Field | Purpose |
|---|---|
| Vendor ID | Unique identifier of the vendor |
| Legal and trading names | Correctly identifies contracting and delivering entities |
| Service | Description of goods, services, platform, or outsourced activity |
| Business owner | Person accountable for purpose and business need |
| Contract owner | Person managing contract and commercial obligations |
| Technical / service owner | Person overseeing integration, operations, and technical dependencies |
| Data access | Types of data shared, processed, or accessible |
| Access profile | Permissions, accounts, APIs, remote access, and privileged access |
| Criticality / risk tier | Service criticality and risk tiering |
| Data location | Storage, processing locations, and relevant regions |
| Subcontractors | Known critical subcontractors and dependent services |
| Contract dates | Start, expiration, renewal dates, and termination terms |
| Security requirements | Control, incident notification, audit, and recovery obligations |
| Assessment status | Due diligence status, findings, and remediation actions |
| Monitoring cadence | Review cycle and re-assessment triggers |
| Exit arrangements | Transition, data export, access revocation, and deletion confirmation |

## 5. Tiering vendor criticality

Not every vendor warrants identical due diligence and monitoring intensity. Organizations should tier vendors based on service importance and the impact if the vendor is compromised, disrupted, or defaults on obligations.

Common tiering criteria include:

- Sensitivity and volume of processed data.
- Access capability to systems, networks, source code, or privileged accounts.
- Importance of the service to operations and customers.
- Tolerable downtime and ease of substitution.
- Depth of dependency on the vendor and subcontractors.
- Legal, contractual, licensing, and industry obligations.
- Geographic footprint, jurisdictions, and cross-border data flows.
- Concentration risk if multiple services rely on the same vendor.
- Proximity to production environments or live data.

An illustrative tiering scale:

| Tier | Characteristics | Reference governance |
|---|---|---|
| **Critical** | Supports critical services, processes highly sensitive data, holds broad privileged access, or hard to replace | Deep pre-contract due diligence, strict clauses, executive approval, frequent monitoring, and tested exit plan |
| **High** | Processes important data or supports processes with substantial impact | Detailed security and operational assessment, finding tracking, periodic reviews, and evidence verification |
| **Medium** | Limited data access or processing, manageable impact, and available alternatives | Assessment via tailored questionnaire, standard clauses, and periodic monitoring |
| **Low** | No sensitive data processing, no access to critical systems, and easily replaced | Baseline checks, standard terms, and review upon change |

These tiers illustrate structure only. Organizations must define criteria and thresholds matching their risk appetite, obligations, and context. Never tier solely by contract spend or vendor company size; a low-cost service with production access can introduce severe risk.

### Assessing services rather than legal entities alone

A large conglomerate offering multiple services might maintain strong security on Service A while Service B is operated by a subsidiary or different subcontractor. Assessments must pinpoint the exact legal entity, service, location, system, time period, and responsibilities. Enterprise-wide assurance is only one input; verify whether it covers the specific service your organization consumes.

## 6. Risk assessment before selection and contracting

Pre-contract due diligence determines whether a vendor meets requirements and whether risk can be managed under proposed terms. Assessment must start early enough for findings to influence selection, architecture, data scope, and contract terms.

Due diligence steps may include:

1. Define business needs, service, data, users, and intended use.
2. Determine preliminary criticality and risk scope.
3. Map data flows, access privileges, processing locations, and subcontractors.
4. Issue questionnaires or evidence requests scaled to risk tier.
5. Evaluate security, privacy, operational, resilience, compliance, and financial capabilities.
6. Review audit reports, certifications, test results, incidents, and open findings.
7. Conduct interviews, technical workshops, or supplemental testing where needed.
8. Document risks, gaps, assumptions, and mitigating measures.
9. Decide on selection, require adjustments, set conditions, or reject per authority.
10. Transfer agreed requirements into contracts, rollout plans, and vendor profiles.

### Information security due diligence topics

Depending on the service, examine:

- Governance, policies, role assignments, and risk management.
- Identity management, MFA, privileged access, and remote access.
- Network segmentation, endpoint protection, configuration, and vulnerability management.
- Encryption in transit and at rest, key management, and secrets management.
- Logging, monitoring, detection, and incident response.
- Secure software development, change management, and testing.
- Backup, recovery, redundancy, and continuity drills.
- Personnel security, training, background screening, and access revocation.
- Subcontractor, software supply chain, and fourth-party management.
- Privacy, processing purpose, retention, deletion, and data transfers.
- Independent audits, certifications, report scope, and open findings.

A “Yes” answer on a questionnaire is not evidence on its own. Reviewers must verify source, period, scope, and applicability to the service. When reviewing assurance reports, read scope, exceptions, complementary user entity controls, and findings rather than just checking the cover page.

## 7. Evaluating evidence from vendors

Vendors may furnish certifications, audit reports, penetration test summaries, policies, architecture diagrams, drill results, and questionnaires. Each evidence type carries distinct value and limitations.

| Evidence type | Can help verify | Limitations to check |
|---|---|---|
| Management system certifications | Scope of management system and certification cycle | Whether legal entity, locations, services, and validity dates match; certificates do not guarantee every control operates flawlessly |
| Audit / assurance reports | Design and operating effectiveness of select controls over a reporting period | Scope, report type, exceptions, test samples, and customer-side controls |
| Penetration tests | Select technical weaknesses within tested scope | Date, scope, methodology, test type, and remediation status |
| Self-assessment questionnaires | How the vendor describes policies and practices | Vendor assertions; key answers require independent verification |
| Exercise / drill results | Ability to execute a recovery or response scenario | Scenario, scope, participants, outcomes, and lessons learned |
| Configuration records or demos | State of a specific setting or capability | May reflect only the point in time and demo environment shown |
| SLAs and service reports | Performance, availability, and commitment breaches | Metric definitions, exclusions, maintenance windows, and completeness |

When evidence is insufficient, the organization can request additional details, contractual commitments, independent reviews, or compensating controls. If evidence cannot be obtained due to the service model, evaluate whether residual risk is acceptable and whether alternatives exist.

## 8. Shared responsibility and control boundaries

For cloud, SaaS, and outsourced services, responsibilities are normally shared. The vendor may own infrastructure or platform security while the customer retains responsibility for data, configurations, identities, and service usage.

Example for cloud services:

| Control domain | Vendor may be responsible for | Customer typically remains responsible for |
|---|---|---|
| Physical facilities | Protecting data centers, power, and physical hardware | Defining service requirements, location, and appropriate trust level |
| Underlying infrastructure | Operating hardware and virtualization layers per service model | Configuring resources, segmentation, and permissions in customer-managed scope |
| Identity | Protecting vendor's management planes | Managing tenant accounts, roles, MFA, and user permissions |
| Data | Protecting underlying storage per commitments | Classification, access rights, sharing settings, retention, and deletion |
| Applications | Delivering and maintaining software per contract | Configuration, user management, integrations, and input data |
| Logging and monitoring | Providing logging capabilities per service | Enabling logs, selecting log sources, monitoring, and triaging customer-scope alerts |
| Backup and recovery | Providing backup capabilities or infrastructure per commitment | Selecting settings, frequency, scope, and restore testing per business needs |

This table is illustrative; real boundaries shift across IaaS, PaaS, SaaS, and specific contracts. Organizations must consult service-specific responsibility documentation, confirm boundaries contractually, and inspect live configurations. Never assume a vendor covers every layer simply because a service is labeled “managed”.

## 9. Embedding requirements in contracts

Due diligence outcomes must translate into enforceable obligations. Security clauses should be concrete, proportionate to risk, and reviewed by legal, procurement, information security, and the service owner.

Common contractual topics include:

- Scope of services, data, processing purposes, and party roles.
- Minimum security requirements, standards, and applicable controls.
- Identity management, privileged rights, remote access, and revocation.
- Encryption, key management, storage, backups, and recovery.
- Logging, monitoring, evidence retention, and reporting.
- Incident notification within agreed timelines and investigation cooperation duties.
- Rights to assess, audit, or receive appropriate assurance reports.
- Subcontractor management, processor changes, and data transfers.
- Data location, cross-border transfers, and related obligations.
- SLAs, RTO/RPO, or recovery targets where appropriate for the service.
- Vulnerability management, patching, changes, and critical risk notifications.
- Personnel security, training, confidentiality commitments, and breach handling.
- Data ownership, exportability, formats, and transition support.
- Termination, access revocation, data deletion, deletion certification, and legal retention.
- Liability, indemnification, insurance, and dispute resolution per legal review.

Clauses must clearly state who does what, by when, with what evidence, and consequences of non-performance. Vague commitments like “the vendor shall maintain appropriate information security” are difficult to enforce without concrete criteria or schedules.

### Incident notification clauses

Contracts should specify reportable events, contact channels, initial notification deadlines, minimum content, update cadence, and coordination obligations. Clarify that vendors must notify even upon suspected impact to organizational data or services, not solely after root cause is fully confirmed. Contractual timelines must align with legal deadlines and internal response capabilities.

## 10. Third-party lifecycle management

Risks must be governed from initial business need through relationship exit. A reference lifecycle includes:

1. **Requirements and planning:** define needs, goals, data, scope, and criticality.
2. **Screening and selection:** identify qualified vendors and compare options.
3. **Due diligence:** evaluate security, privacy, operations, finance, legal, and dependencies.
4. **Risk approval:** review gaps, mitigations, and residual risk.
5. **Contract negotiation and execution:** codify requirements and oversight rights.
6. **Onboarding and deployment:** grant least privilege, validate data flows, configure settings, and run pre-launch checks.
7. **Operations and monitoring:** track SLAs, incidents, changes, evidence, and remediation.
8. **Re-assessment:** execute periodically or upon changes/events.
9. **Renewal or change:** reassess needs, terms, risk levels, and alternatives prior to renewal.
10. **Termination and exit:** revoke access, migrate data, delete copies, sever integrations, and confirm completion.

```mermaid
flowchart TD
    A[Service need identified] --> B[Screening and criticality tiering]
    B --> C[Due diligence and risk assessment]
    C --> D{Is risk manageable?}
    D -->|No| X[Reject or redesign alternative]
    D -->|Yes, conditionally| E[Approve and negotiate contract clauses]
    E --> F[Onboarding and pre-operations checks]
    F --> G[Monitoring and periodic reviews]
    G --> H{Change or incident?}
    H -->|Yes| I[Re-assess and remediate]
    I --> G
    H -->|No| J{Renew or terminate?}
    J -->|Renew| C
    J -->|Terminate| K[Exit: revoke access, migrate/delete data]
    K --> L[Close record and retain evidence]
```

## 11. Secure onboarding and access provisioning

Before a vendor accesses systems or data, confirm all prerequisites are met. Onboarding activities may include:

- Verifying legal entity, personnel, and points of contact.
- Designating business owner, contract owner, and technical owner.
- Defining data scope, systems, environments, and access purpose.
- Issuing individual named identities for people or workloads where feasible.
- Enforcing MFA, least privilege, access expiration, and approval workflows.
- Using controlled access channels with logging and privileged session monitoring.
- Governing emergency accounts, service accounts, and staff turnover handling.
- Confirming training, confidentiality agreements, and data handling rules.
- Checking integrations, data flows, configurations, and response procedures.

Avoid shared accounts whenever individual identities are technically possible. If a device or service forces a shared account due to technical limits, assign an owner, store credentials in a vault, restrict access, rotate secrets, log checkouts, and apply compensating monitoring.

## 12. Ongoing monitoring during service delivery

Once live, verify whether the vendor continues meeting requirements and original risk assumptions. Monitoring intensity scales with criticality, changes, and prior results.

Monitoring activities may include:

- Tracking SLAs, availability, response times, and service quality.
- Reviewing updated audit reports, certifications, and test results.
- Monitoring relevant vulnerabilities, incidents, advisories, and findings.
- Reviewing changes in legal entity, ownership, locations, platforms, and subcontractors.
- Reviewing vendor accounts, permissions, identities, and privileged sessions.
- Verifying remediation of findings and exceptions.
- Checking recovery drills, backups, restores, and continuity plans.
- Watching financial health, disputes, or signs of vendor insolvency.
- Evaluating concentration risk and reliance on shared services.

An active certificate or periodic audit report does not replace continuous monitoring. Material changes or incidents must trigger out-of-cycle re-assessment before the next scheduled review.

### Risk-tiered monitoring cadence

| Criticality tier | Reference monitoring approach |
|---|---|
| Critical | Frequent service metric tracking; short-cycle evidence and risk reviews; immediate reporting of major incidents/changes; testing exit and recovery plans |
| High | Track SLAs and findings; periodic assessments; access and assurance report reviews; remediation tracking |
| Medium | Review on an appropriate cycle; update upon change; check core records and commitments |
| Low | Track contracts and baseline events; re-assess when scope, data, or access changes |

Exact cadences must be defined in internal procedures based on risk and obligations. Never treat illustrative schedules as universal mandates for all vendors.

## 13. Change management and fourth-party risk

Vendors can alter platforms, locations, subcontractors, support models, ownership, or financial terms. Such shifts can alter the risk profile even if user-facing features stay unchanged.

Contracts and processes must specify which changes require advance notice or approval. Material events include:

- Adding or replacing subcontractors processing data or operating systems.
- Moving data to a different geographic region or legal entity.
- Changing access permissions, support models, or integration architectures.
- Modifying underlying platforms, encryption mechanisms, storage, or backups.
- Mergers, acquisitions, ownership changes, or vendor restructuring.
- Retiring features, altering SLAs, or announcing end-of-support.
- Major incidents, breaches, or material audit findings.

For fourth parties, identify which dependencies used by the primary vendor could materially affect service delivery. Organizations can require primary vendors to disclose critical subcontractors, notify changes, define accountability, furnish appropriate evidence, and flow security obligations down the supply chain.

Direct audit rights over every fourth party are not always feasible. Alternatives include reviewing the primary vendor's assurance reports, information request rights, scoped independent reviews, or contractual clauses holding the primary vendor liable for subcontractors. Evaluate whether those mechanisms sufficiently manage real-world risk.

## 14. Concentration risk and vendor dependency

Concentration risk arises when multiple critical services or activities depend on the same vendor, platform, region, or subcontractor chain. A single outage can disrupt multiple services simultaneously.

For example, an organization may host customer systems, analytics data, and backup infrastructure on the same cloud provider. A major outage in that cloud region could affect both production and parts of recovery plans.

When evaluating concentration, examine:

- How many critical services and processes rely on the same vendor?
- Do services share geographic regions, infrastructure, identities, or subcontractors?
- Is the vendor practically substitutable?
- What are switching timelines, costs, and transition risks?
- Can data be exported in usable formats?
- Can operations run temporarily or fail over to another provider?
- Are continuity plans genuinely independent of shared points of failure?
- Can the organization recover from copies under its own control?

Mitigations include vendor diversification, multi-region or multi-platform architectures, independent data copies, standardized data formats, portability testing, concentration caps, and fallback operational procedures. Diversification adds complexity and cost; weigh total risk rather than assuming multiple vendors are automatically safer.

## 15. Handling vendor-related incidents

When a vendor suffers an incident, the organization must coordinate rapidly while keeping control over its own decisions and obligations. Response plans must designate contacts, notification thresholds, required data, and investigation coordination.

Typical steps include:

1. Receive notification or detect the incident via internal monitoring.
2. Identify affected services, data, assets, environments, and subcontractors.
3. Activate incident response and business continuity proportionate to severity.
4. Request incident details, logs, scope, containment steps, and progress from the vendor.
5. Assess impacts on customers, legal/contractual obligations, and operations.
6. Decide whether to restrict connections, revoke access, fail over services, or pause processing.
7. Preserve evidence and coordinate investigations per agreed responsibilities.
8. Execute required notifications under proper authority.
9. Monitor recovery and verify security before reconnecting.
10. Conduct post-incident review of root causes, residual risk, and preventive actions.

Never rely solely on generic vendor statements like “issue resolved”. Demand clarity on which services were impacted, what data may be involved, what actions were taken, and what evidence backs the conclusion. Where details remain incomplete, note uncertainty and enforce proportionate interim safeguards.

## 16. Offboarding and exit management

Contract termination carries significant risk. Without advance preparation, an organization may lose data access, fail to transition services, leave orphaned vendor accounts, or leave data residing in external systems.

An exit plan should specify:

- Trigger conditions and termination decision authority.
- Services, data, systems, accounts, and integrations in scope.
- Data transfer methods, formats, deadlines, and integrity verification.
- Resources, costs, transition schedule, and fallback options.
- Revocation of accounts, tokens, certificates, keys, and remote access.
- Disabling connections, APIs, agents, VPNs, and support access.
- Deletion of data, backups, and credentials per retention obligations.
- Deletion or handover confirmation from the vendor and subcontractors.
- Disposition of hardware, files, documentation, and physical assets.
- Evidence archiving, contract closure, and operational handover.

For critical vendors, exit plans must be reviewed and tested before a crisis strikes. Know realistic timelines for exporting data, moving workloads, reconfiguring access, and restoring operations. Having a contractual termination clause does not guarantee seamless, immediate exit without disruption.

## 17. Roles and responsibilities

Third-party risk management requires alignment across business, procurement, legal, information security, risk management, technology, and service owners.

| Role | Typical responsibilities |
|---|---|
| Business / service owner | Define needs, purpose, business impact, criticality, and service risks |
| Vendor / contract owner | Manage relationship, contracts, SLAs, renewals, changes, and vendor records |
| Risk owner | Accountable for residual risk and treatment/acceptance decisions within authority |
| Security function | Set requirements, perform security due diligence, track findings, and challenge assessments |
| Privacy / data protection function | Assess personal data, processing purpose, transfers, and data subject rights |
| Procurement | Run selection, check commercial conditions, and embed requirements in contracts |
| Legal / compliance | Review legal obligations, contracts, audit rights, liability, and notifications |
| Technical owner / IT operations | Assess architecture, integrations, access rights, configurations, and operability |
| Business continuity / incident response | Evaluate recovery, dependencies, continuity plans, and incident coordination |
| Internal audit / assurance | Independently evaluate governance and control effectiveness per mandate |

One person may hold multiple roles, provided accountability is clear for who owns the service, who owns the risk, who manages the contract, and who approves exceptions. Procurement must not unilaterally accept information security risk merely because it manages the commercial relationship.

### Reference RACI matrix

| Activity | Business owner | Procurement / contract owner | Security / risk | Legal / privacy | Technical owner | Risk approver |
|---|---|---|---|---|---|---|
| Define needs and scope | A/R | C | C | C | C | I |
| Criticality tiering | A/R | C | R/C | C | C | I |
| Security due diligence | C | I | A/R | C | R/C | I |
| Contract clause review | C | R | C | A/R | C | I |
| Approve vendor selection | A/R per mandate | R/C | C | C | C | A per threshold |
| Accept residual risk | R / propose | C | C / challenge | C | C | A/R |
| Service monitoring | A | R | R/C | C | R | I |
| Incident handling | A per service | C | R/C | C | R | I or decide per threshold |
| Exit and access revocation | A | R | C | C | R | I or approve per threshold |

Tailor the RACI to real organizational structures and delegation policies. Every key activity needs one single accountable decision maker; consulted roles do not dilute owner accountability.

## 18. Risk assessment and acceptance decisions

Due diligence outcomes must become trackable risk records. A risk scenario should state the asset, threat, weakness, event, consequence, and existing controls.

Example: “If the CRM support vendor fails to revoke accounts of personnel who left the project, accounts may be misused to access customer data, causing information exposure and affecting contractual obligations.”

When assessing, evaluate:

- Inherent risk before controls.
- Vendor-side controls and organization-side controls.
- Evidence of design and operating effectiveness.
- Fourth-party dependencies and concentration points.
- Impacts on confidentiality, integrity, availability, privacy, legal, and operations.
- Residual risk after controls and level of uncertainty.
- Options to mitigate, transfer, avoid, or accept risk.
- Authorized approver, expiration period, and review conditions.

If residual risk exceeds appetite, treat or escalate per policy. A vendor's contractual agreement to bear liability does not automatically erase risk; the organization may still face direct impacts to customers, operations, or statutory duties.

## 19. Third-party risk metrics and reporting

Metrics give leadership visibility into vendor exposure and governance quality. Combine metrics across inventory, due diligence, controls, incidents, and exit readiness.

| Perspective | Illustrative metric | Governance question |
|---|---|---|
| Coverage | % of critical vendors with assigned owners and complete service records | Does the organization know who delivers critical services? |
| Due diligence | % of critical vendors assessed pre-contract or pre-access | Are risks evaluated before dependencies form? |
| Findings | Count and age of unresolved critical findings | Which gaps persist and for how long? |
| Contracting | % of critical contracts containing security, incident, audit, and exit clauses | Are obligations enforceable and verifiable? |
| Access | Overdue or ownerless vendor accounts; % of access rights reviewed | Is access controlled throughout the lifecycle? |
| Incidents | Vendor-related incident count, notification time, and recovery time | Are coordination and response effective? |
| Concentration | % of critical services dependent on a single vendor/platform/region | Are there major shared points of failure or lock-in? |
| Exit | % of critical vendors with tested exit plans | Can the organization switch under real conditions? |

Every metric needs a definition, scope, data source, owner, cadence, and action threshold. For example, high due-diligence completion rates do not prove low risk if assessments rely solely on questionnaires or ignore real services and subcontractors. Reports must explain severity, trends, and unverified items.

## 20. Practical scenario: SaaS vendor processing customer data

An enterprise uses a SaaS platform to manage customer support tickets. The vendor stores customer records, attachments, and conversation histories; vendor support staff can access environments for troubleshooting. The vendor relies on a cloud provider and an external email service.

### Identification and tiering

The business owner determines that customer support heavily affects operations and processes sensitive data. The vendor is tiered critical or high under internal criteria. The record captures data types, admin accounts, processing locations, integrations, the cloud provider, and the email service.

### Due diligence

Information security reviews IAM, MFA, authorization, encryption, logging, incident response, testing, and subcontractor management. Privacy/legal reviews processing purpose, data location, retention, data transfers, and data processing terms. Operations reviews SLAs, backups, recovery, and data exportability.

The vendor supplies a certificate and assurance report. Reviewers check service scope, legal entity, reporting period, exceptions, and customer-configured controls. The report shows cloud infrastructure was audited, while tenant permissions and data-sharing settings remain the customer's responsibility.

### Contracting and onboarding

The contract specifies MFA for admin access, incident notification, report access rights, approval of critical subcontractors, processing locations, data export support, and deletion certification upon exit. Before go-live, the organization enables SSO, restricts support privileges, turns on logging, validates integrations, and designates response contacts.

### Monitoring and incidents

During monitoring, the vendor announces a cloud region change and addition of an email-processing subcontractor. The organization evaluates impacts on data location and flows, requests evidence, and approves per workflow. Later, anomalous access is suspected on a support account. The organization instructs the vendor to preserve logs, revoke sessions, identify potentially accessed records, and provide updates within agreed deadlines.

### Exit

When transitioning platforms, the exit plan governs exporting tickets and attachments in agreed formats, verifying counts and integrity, repointing integrations, revoking vendor accounts, deleting data and backups per retention rules, obtaining deletion confirmation, and archiving evidence. The risk owner tracks transition risks throughout migration.

This scenario shows that third-party risk does not end at due diligence. Organizations must manage technical, data, contractual, subcontractor, change, and exit risks end-to-end.

## 21. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Assessing vendors only pre-contract | Risks evolve undetected during the engagement | Maintain monitoring and event-driven re-assessment |
| Using one questionnaire for every vendor | Wastes effort and misses specialized risks | Tier and tailor by service, data, and access |
| Assessing the legal entity, not the service | Misses differences in scope, location, and subcontractors | Pinpoint exact service, systems, period, and operating model |
| Treating certificates as full proof | Misses exceptions or customer responsibilities | Inspect scope, report details, findings, and supplemental evidence |
| Ignoring fourth parties | Vulnerabilities in dependency chains go unnoticed | Require disclosure of critical subcontractors and change notice |
| Assuming outsourcing transfers all accountability | Organization neglects its own risks and obligations | Define shared responsibility and internal owners |
| Contracts with vague commitments only | Hard to enforce notifications, evidence, or remediation | Put specific terms, deadlines, rights, and criteria in contracts |
| Failing to review vendor access | Stale accounts or excessive rights persist | Grant least privilege, named accounts, and lifecycle revocation |
| Ignoring concentration and lock-in | Multiple services disrupted by one outage | Assess shared dependencies and test alternatives |
| Untested exit plans | Unable to migrate services or retrieve data when needed | Plan early and run transition exercises |
| Open-ended risk acceptances | Exceptions linger indefinitely without review | Record approver, compensating controls, and review dates |

## 22. Periodic third-party review workflow

A periodic review cycle can follow these steps:

1. Identify vendors and services in scope for the review cycle.
2. Confirm current owners, criticality tier, data scope, and access permissions.
3. Check changes in legal entity, service scope, locations, architecture, and subcontractors.
4. Review updated assurance reports, certifications, SLAs, incidents, and findings.
5. Reconcile vendor access permissions, accounts, and support sessions.
6. Evaluate remediation progress and active exceptions.
7. Re-examine concentration dependencies, substitutability, and continuity plans.
8. Update risk records, metrics, and tiering ratings.
9. Define actions, owners, deadlines, and escalation decisions.
10. Archive evidence and set the next scheduled date or review trigger.

## 23. Third-party risk assessment record template

| Field | Content to record |
|---|---|
| Vendor / service ID | Vendor code and assessed service |
| Business owner | Person accountable for business need and impact |
| Contract owner | Person managing contract and renewals |
| Service description | Functions, scope, SLAs, and environments |
| Data and access | Processed data, locations, permissions, and integrations |
| Criticality | Criticality tier and tiering rationale |
| Subcontractors | Critical subcontractors and key dependencies |
| Risk scenarios | Risk scenarios and affected assets |
| Due diligence | Scope, methodology, evidence sources, and limitations |
| Existing controls | Vendor-side and customer-side controls |
| Findings | Gaps, causes, impacts, and priority ratings |
| Residual risk | Residual risk after controls |
| Treatment / acceptance | Treatment option, owner, and approver |
| Contract clauses | Security, incident, audit, subcontractor, and exit obligations |
| Monitoring plan | Metrics, sources, cadence, and re-assessment triggers |
| Exit plan | Data transfer, access revocation, deletion, and confirmation |
| Review date | Assessment date and next review trigger |

Records should link to original evidence or controlled extracts. Avoid storing access secrets, tokens, or unnecessary personal data inside assessment records. Sensitive vendor information must be access-controlled and retained strictly for intended purposes.

## Self-check

When establishing or reviewing a third-party risk program, ask:

- Has the organization fully identified vendors, services, SaaS tools, and related dependencies?
- Does each service have clear business, contract, and technical owners?
- Is tiering driven by data, access privileges, criticality, and substitutability?
- Does due diligence occur before data or access is granted?
- Does evidence match the exact service scope, legal entity, location, and period?
- Are shared responsibilities and critical subcontractors identified?
- Do contracts include concrete security, incident notification, audit, and exit terms?
- Is vendor access provisioned with least privilege, reviewed, and revoked promptly?
- Are SLAs, incidents, changes, findings, and concentration risk monitored?
- Does residual risk have an owner, authorized acceptance, and review timeline?
- Are exit plans executable and tested where required?

Where answers fall short, document the gap, responsible owner, and verification step. Missing information from a vendor is itself a risk assessment factor; never assume the unknown is safe.

## Conclusion

Third-party risk encompasses risks arising from vendors, partners, subcontractors, and external dependencies that can affect organizational data, systems, services, and objectives. Effective governance requires identifying specific services and dependency chains, tiering by criticality, conducting pre-engagement due diligence, clarifying shared responsibility, embedding obligations into contracts, and monitoring across the lifecycle.

Organizations must track security, privacy, operations, resilience, legal, financial, concentration, and exit readiness together. When changes or incidents arise, information must reach the right owners and decision makers, and residual risk must be evaluated and accepted under proper authority. Inventories, due diligence records, contracts, monitoring evidence, and exit plans form an evidence chain demonstrating accountability and proactive management of external dependencies.
