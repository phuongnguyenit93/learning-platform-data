# Technology risk

Technology systems help organizations deliver services, process data, connect with customers, and run core operations. However, a misconfiguration, uncontrolled software change, obsolete platform, cloud service outage, or lack of recovery capability can all disrupt business goals. These situations demonstrate that technology generates both value and risk that must be governed.

**Technology risk** is the possibility that events related to the selection, development, deployment, operation, modification, or dependency on technology adversely affect organizational objectives. Risk may stem from infrastructure, software, data, architecture, people, processes, vendors, or how technology is used.

In information security risk governance, a technology risk taxonomy helps organizations name and group related scenarios, assign owners, compare risk levels, and track treatments. Classification must tie to actual assets and services, risk appetite, potential impacts, and residual risk after controls.

## 1. What is technology risk?

Technology risk encompasses uncertainties arising across the entire technology lifecycle: from solution selection, architecture design, procurement, development, integration, deployment, operations, and maintenance through replacement or decommissioning.

Examples include:

- Payment system outage caused by a software defect following a deployment.
- Cloud storage misconfiguration exposing customer data to public access.
- Legacy platform no longer supported by the vendor, preventing timely vulnerability patching.
- Capacity or processing power unable to handle traffic spikes.
- Uncontrolled API integration causing data discrepancies between two systems.
- Backups existing yet failing to restore when a data center outage occurs.
- Service outage at a critical technology vendor halting organizational operations.

Technology risk is not limited to technical faults. Poor investment decisions, lack of operational skills, weak change processes, unclear vendor contract responsibilities, or missing asset visibility can all create technology risk.

## 2. Distinguishing technology risk from related concepts

Technology risk, IT risk, and cybersecurity risk frequently overlap. Organizations must define boundaries in their taxonomy to avoid omissions or double counting.

| Concept | Typical focus | Relationship to technology risk |
|---|---|---|
| Technology risk | Risk from selecting, developing, using, and depending on technology | Broad scope; can include infrastructure, software, data, digital platforms, automation, and emerging tech |
| IT risk | Risk related to IT systems, IT services, operations, and technology capability delivery | Usually a major subset of technology risk; exact boundary depends on organizational taxonomy |
| Cybersecurity risk | Risk from actions or events in cyberspace affecting confidentiality, integrity, availability, or other goals | Overlaps heavily with technology risk, but also involves people, processes, and third parties |
| Operational risk | Risk from processes, people, systems, or external events disrupting operations | May include operational consequences of technology incidents; classification depends on governance model |
| Data risk | Risk to data quality, integrity, security, availability, retention, and usage | Can be managed as a dedicated category or a subcategory of technology/information risk |

For instance, a ransomware attack on a system might simultaneously be classified as cybersecurity risk, technology risk, and operational risk. Organizations should maintain one primary risk record, select one primary category, and attach related tags to aggregate across perspectives without creating duplicate records.

No single taxonomy is mandatory for every organization. The structure should fit industry, scale, architecture, risk governance methodology, and reporting needs.

## 3. Technology risk taxonomy structure

A taxonomy is a structured classification system sharing common terms and criteria to identify, record, aggregate, and report risks. A practical structure may have multiple tiers:

1. **High-level risk group:** Technology risk.
2. **Risk domain:** infrastructure, applications, data, architecture, change, vendors, recovery, or emerging technology.
3. **Risk type:** e.g., configuration management, system capacity, integration failure, or end-of-support platforms.
4. **Risk scenario:** describes cause, potential event, and consequence to objectives.
5. **Asset/service and owner:** defines affected scope and accountable person.

### Common technology risk domains

| Risk domain | Scope | Example scenario |
|---|---|---|
| Infrastructure and platform | Servers, networks, storage, data centers, cloud platforms, and hardware | Storage device failure brings down a critical service |
| Applications and software | Design defects, code bugs, deployment errors, software quality, and versioning | Faulty release corrupts transaction outputs |
| Architecture and integration | System dependencies, APIs, data flows, single points of failure, and compatibility | API change breaks un-updated consumer, causing data discrepancies |
| Data and storage | Integrity, availability, security, lifecycle, backup, and recovery | Data overwritten or unrecoverable from backup |
| Identity and access | Accounts, authentication, privileged access, and access lifecycle management | Former contractor account retains system access |
| Configuration and vulnerabilities | Misconfigurations, delayed patching, technical weaknesses, and attack surface | Public-facing service runs with insecure default settings |
| Change and release | Change management, testing, approvals, deployment, and rollback | Untested database change disrupts service |
| Legacy platforms and technical debt | End-of-support tech, hard-to-maintain architecture, missing docs, and key-person dependency | End-of-support OS no longer receives security patches |
| Capacity and performance | Capacity, scalability, latency, stability, and performance monitoring | Traffic surge prevents system from meeting response times |
| Vendors and outsourced services | Operational capability, security, continuity, and third-party dependency | SaaS provider outage renders customer service unavailable |
| Recovery and tech continuity | Backups, redundancy, disaster recovery, RTO/RPO, and drills | Recovery plan fails to meet committed recovery time |
| Emerging tech and automation | AI, machine learning, robotics, low-code platforms, and automated decisioning | AI model produces inaccurate outputs or processes unauthorized data |

Domains can overlap. For example, a cloud platform misconfiguration can involve infrastructure, data, identity, and cybersecurity. The taxonomy should permit multiple secondary tags while enforcing one primary category for consistent aggregation.

## 4. Distinguishing cause, risk event, and impact

A common error when logging risks is writing the name of a weakness or solution instead of a risk scenario. For example, “lack of MFA” describes a control gap; it does not state what event could occur and its consequence to the organization.

A useful risk description typically follows this structure:

**Because of [cause/condition], [risk event] may occur, leading to [impact on objectives].**

Example:

> Because a vendor's administrative account is not revoked promptly upon contract termination, the account may be used without authorization to access the customer database, leading to data exposure, service disruption, and notification obligations.

In this example:

- **Cause/condition:** ineffective offboarding and access revocation process.
- **Event:** unauthorized use of vendor account to access data.
- **Impact:** data exposure, disruption, financial, reputational, or compliance harm.

Separating these three elements helps select the right measures. If the root cause is a weak revocation process, simply buying more monitoring tools may not solve it. Combine an offboarding process, account inventory, automated revocation, and access reviews.

## 5. Sources of technology risk

Technology risk typically forms from a combination of sources:

### People and competence

Skill gaps, operational mistakes, reliance on a single specialist, lack of awareness, or unclear authority can raise incident likelihood. For instance, if only one employee knows how to recover a system, their absence creates risk.

### Processes and governance

Change processes lacking testing, unclear approvals, missing asset owners, weak exception management, or lack of oversight can turn minor technical bugs into major incidents. That is why technology risk must be governed enterprise-wide rather than left solely to technical teams.

### Architecture and design

Architectures with single points of failure, excessive reliance on one platform, uncontrolled integrations, or lack of scalability degrade reliability. Early architectural choices can impose costs and risks for years.

### Technology and configuration

Software bugs, vulnerabilities, misconfigurations, incompatible versions, performance limits, or hardware failure are direct sources. Rapidly evolving technology also renders once-suitable solutions obsolete.

### Vendors and external dependencies

Organizations may depend on cloud providers, data centers, software vendors, authentication services, telecom carriers, or development contractors. Failure in one link can cascade across multiple internal services.

### External context

Natural disasters, power outages, telecom disruptions, market shifts, embargoes, regulatory changes, or widespread vendor outages can impact technology and operations.

## 6. Identifying technology risk

Identification must begin from actual assets and services, then examine scenarios that could affect objectives. Steps can include:

1. **Define scope:** select the service, system, process, data, or project to assess.
2. **Map assets and dependencies:** identify applications, infrastructure, data, identities, vendors, connections, and operations teams.
3. **Examine the technology lifecycle:** evaluate selection, development, deployment, operations, changes, maintenance, and decommissioning.
4. **Gather information sources:** incidents, vulnerabilities, audits, monitoring alerts, changes, contracts, user feedback, and vendor assessments.
5. **Construct scenarios:** describe cause, event, affected assets, and impact on objectives.
6. **Assign owners:** delegate risks to individuals with appropriate accountability and authority.
7. **Record and classify:** select primary risk domain, secondary tags, status, and links to other risks.

### Prompt questions across the lifecycle

| Stage | Identification question |
|---|---|
| Selection / procurement | Does the solution meet requirements, offer long-term support, and avoid uncontrolled lock-in? |
| Design | Are there single points of failure, unclear data flows, excessive permissions, or missing recovery plans? |
| Development | Are source code, libraries, test data, and testing processes managed? |
| Deployment | Are changes approved, tested, monitored, and backed by a rollback plan? |
| Operations | Are monitoring, patching, configuration management, capacity, and access controls active? |
| Maintenance | Does the vendor still provide support, is documentation current, and is staff capacity adequate? |
| Decommissioning | Are data, accounts, keys, backups, and connections securely revoked or disposed of? |

## 7. Assessing technology risk severity

Once identified, organizations assess likelihood and impact using an agreed methodology. The goal is to understand risk levels, compare against appetite, and prioritize treatments.

### Assessing likelihood

Likelihood can be based on:

- Incident history and failure frequency.
- System exposure and exploitability.
- Volume, severity, and age of weaknesses.
- Architectural complexity and dependencies.
- Maturity of current controls.
- Threat trends and vendor or industry advisories.

Do not infer probability solely from alert volume. Evaluate data quality, visibility scope, and undetected events.

### Assessing impact

Impact can be examined across multiple dimensions:

| Impact dimension | Question |
|---|---|
| Operational | Which services or processes are disrupted? Does outage duration exceed targets? |
| Financial | Are there lost revenues, remediation costs, compensation, or contract penalties? |
| Customer and reputation | Are customers impacted, losing trust, or churning? |
| Data | Is data lost, corrupted, exposed, or inaccessible? |
| Legal and compliance | Are obligations, notification timelines, or contract commitments breached? |
| Human safety | Does technology support essential services or systems affecting human safety? |
| Strategic | Does an incident impede goals, transformation plans, or competitive advantage? |

### Inherent risk and residual risk

**Inherent risk** is the risk level before considering control effectiveness. **Residual risk** is the risk level after accounting for existing controls or implemented treatments.

Organizations must evaluate evidence of control design and operation. Deploying a policy or tool does not automatically prove risk has dropped. For instance, having a backup system without restore testing leaves recovery capability uncertain.

Assessment results must be compared against risk appetite and tolerance thresholds. Risks exceeding thresholds must be treated or escalated to authorized leadership; never assume acceptance merely because a risk is logged.

## 8. Technology Key Risk Indicators (KRIs)

KRIs help track signs that technology exposure is rising or controls are weakening. Each indicator needs a definition, data source, owner, cadence, alert threshold, and breach action.

| Domain | Reference KRI | What to inspect upon threshold breach |
|---|---|---|
| Availability | Count of critical service outages or total unplanned downtime | Root causes, dependencies, and service target attainment |
| Vulnerabilities | Count of overdue critical vulnerabilities on critical assets | Exposure level, compensating measures, and patch schedule |
| Configuration | Count of misconfigured resources or baseline drift | Blast radius, reachability, and configuration cause |
| Change | Percentage of changes causing incidents or rollbacks | Testing quality, approvals, and release management |
| Capacity | Count of CPU, memory, storage, or latency threshold breaches | Growth forecasts and scaling plans |
| Recovery | Percentage of restore tests missing RTO/RPO targets | Actual recovery capability and redundancy gaps |
| Vendors | Count of unresolved critical incidents or findings at key vendors | Dependencies, fallback alternatives, and remediation rights |
| Legacy platforms | Count of critical assets past or nearing end of support | Upgrade plans, compensating controls, and replacement deadlines |
| Identity | Count of unreviewed or ownerless privileged accounts | Abuse risk and access revocation progress |

Do not set thresholds by guesswork or merely to hit reporting targets. Thresholds must reflect risk appetite, service requirements, historical data, and impact. A rising metric may require trend and context analysis before concluding risk has increased.

## 9. Treating technology risk

After assessment, the risk owner chooses an appropriate response. Basic options include:

- **Avoid:** halt or alter an activity creating unacceptable risk—e.g., discontinuing use of a platform failing mandatory requirements.
- **Mitigate:** implement technical or governance controls to lower likelihood or impact—e.g., least privilege, patching, monitoring, redundancy, and restore testing.
- **Share / transfer:** use contracts, insurance, or vendors to allocate part of responsibility and consequences. This does not automatically eliminate the organization's own accountability.
- **Accept:** continue operations with residual risk when justified, within limits, and approved by authorized leadership.

### Common control types

| Control type | Examples | Goal |
|---|---|---|
| Preventive | Change management, design review, least privilege, hardened baselines, security testing | Lower event likelihood |
| Detective | Performance monitoring, logging, anomaly alerts, vulnerability scanning, config checks | Detect deviations or incidents early |
| Corrective | Patching, version rollback, data restore, access revocation, root cause remediation | Reduce impact and prevent recurrence |
| Recovery | Redundancy, backups, disaster recovery plans, and drills | Maintain or restore services within target limits |
| Governance | Owners, standards, procedures, training, vendor reviews, and reporting | Ensure controls have accountability and are sustained |

Measures must fit the specific scenario. For instance, vendor outage risk cannot be treated solely by strengthening authentication; examine service level agreements, redundancy, exit plans, and technical dependencies.

## 10. Governing key technology risk areas

### Infrastructure and availability

Organizations must identify critical systems, single points of failure, capacity limits, power/network dependencies, and redundancy capability. Load testing, system health monitoring, and failover drills help assess service sustainability.

### Applications, development, and change

Software development risk must be managed across the entire SDLC: requirements, design, source code, libraries, testing, release approval, and operations. Material changes need impact assessment, appropriate testing, rollback plans, and post-deployment monitoring.

### Data and integration

Organizations must know where data is created, transmitted, transformed, stored, and deleted. Controls should cover data source validation, integrity checks, access permissions, API management, error handling, and cross-system reconciliation.

### Legacy platforms and technical debt

End-of-support systems may stop receiving patches or lose compatibility with modern technology. Organizations must maintain a version inventory, end-of-support dates, criticality ratings, replacement roadmaps, and interim compensating controls.

### Cloud and vendors

Cloud risks include misconfiguration, overly broad permissions, missing logs, vendor lock-in, difficult data migration, and unclear shared responsibility. Organizations must assess vendors pre-contract, define responsibilities, control access, require incident notification, verify data exportability, and plan service termination.

### Emerging technology and AI

Adopting AI or automation can create risks around output quality, bias, explainability, input data, intellectual property, vendor dependency, and erroneous automated decisions. Define intended purpose, permitted data, human oversight levels, output verification methods, and handling procedures when systems behave unexpectedly.

## 11. Accountability and risk ownership

Technology risk often spans multiple teams. Organizations must assign a risk owner with coordination authority while identifying asset owners, control operators, and oversight functions.

| Role | Typical responsibility |
|---|---|
| Board / governance body | Oversee critical technology risks, risk appetite, and decisions exceeding executive authority |
| Executive management | Ensure appropriate technology risk strategy, resources, and management mechanisms |
| Risk owner | Accountable for tracking risk scenario, proposing treatments, and accepting risk within delegated authority |
| Asset / service owner | Define value, criticality, protection requirements, and operational priorities |
| Technology and operations | Design, deploy, operate, and retain evidence for technical controls |
| Information security | Advise on security requirements, monitor cyber risks, and support incident response |
| Risk / GRC | Maintain methodology, taxonomy, appetite, risk aggregation, and challenge assessments |
| Compliance / legal | Identify obligations, contractual requirements, and advise on compliance |
| Vendor management | Track dependencies, clauses, assessments, and vendor performance |
| Internal audit | Provide independent assurance over governance, risk management, and controls |

Operational lines are responsible for managing risk within their operations. Risk, compliance, or security functions can guide and monitor, yet risk acceptance must come from properly authorized decision makers. Internal audit should not own operational controls it later evaluates independently.

## 12. Example: cloud CRM platform outage risk

An enterprise uses a cloud CRM platform to manage customer information and support sales. The service depends on the vendor, Internet connectivity, identity systems, and several APIs integrated with a payment platform.

### Identifying and describing the risk

> Because the CRM service depends on a single vendor and the organization has not adequately tested data export, redundancy, and service transition plans, a prolonged outage at the vendor could render the CRM unavailable, preventing staff from accessing customer records, disrupting sales, and affecting service commitments.

| Component | Content |
|---|---|
| Asset / service | CRM platform and customer data |
| Primary taxonomy domain | Vendors and outsourced services |
| Related tags | Availability, data, integration, business continuity |
| Cause | Single-vendor dependency; untested data export and transition plans |
| Event | Prolonged CRM outage or inaccessible data |
| Impact | Sales disruption, delayed customer service, recovery costs, reputational harm |
| Risk owner | CRM service owner or designated business unit executive |

### Assessment and treatment

The organization assesses tolerable outage duration, CRM dependency depth, vendor incident history, SLA terms, data export capability, and manual workaround procedures. It may then require improved vendor commitments, test data exports periodically, maintain appropriate data copies, prepare alternative operating procedures, and conduct recovery drills.

### Monitoring residual risk

After implementation, the organization verifies data export results, restore times, data integrity, and operational capability while CRM is unavailable. If tests miss targets, residual risk remains high, requiring supplemental plans or escalation. Assessment records, test results, decisions, and corrective actions are retained for oversight and audit.

## 13. Evidence and records for technology risk governance

A technology risk record should enable readers to understand the asset, scenario, risk rating, decisions, and treatment outcomes. Evidence may include:

- Asset, service, application, infrastructure, and dependency inventories.
- Architecture diagrams, data flows, and vendor inventories.
- Risk records showing causes, events, impacts, owners, and classification.
- Assessment criteria, risk appetite, and inherent/residual ratings.
- Vulnerability, configuration, performance, availability, and incident reports.
- Change management, testing, release, and rollback records.
- Contracts, SLAs, vendor assessments, and drill results.
- Treatment plans, risk acceptance decisions, and exception approvals.
- Backup, restore, and disaster recovery test results.
- KRI reports, review minutes, audit records, and action tracking.

Records need owners, update timestamps, data sources, access controls, and appropriate retention periods. Information about vulnerabilities, architecture, or weaknesses can be sensitive and must be protected, shared strictly on a need-to-know basis.

## 14. Common pitfalls when classifying technology risk

- **Logging weaknesses instead of scenarios:** “missing patch” fails to state the event and impact requiring management.
- **Focusing exclusively on cybersecurity:** overlooks performance, architecture, change, resilience, and end-of-support technology risks.
- **Duplicate classification:** recording one event as multiple unlinked risks without a primary record, skewing aggregated figures.
- **Overly broad taxonomy:** a single “IT risk” bucket containing everything makes root cause and owner identification difficult.
- **Overly granular taxonomy:** too many narrow types prevent consistent user selection and destabilize reports.
- **Failing to link risks to assets and services:** unknown which systems are affected or who is accountable.
- **Assessing solely on tool presence:** having monitoring or backup tools without verifying operating effectiveness.
- **Ignoring vendor dependencies:** assessing internal systems in isolation while ignoring critical external services.
- **Failing to update upon technology shifts:** systems, data, APIs, and vendors evolve while risk records stay static.
- **Closing risks at project completion:** completing deployment does not guarantee residual risk sits within appetite.

## 15. Alignment with frameworks and standards

Reference frameworks can assist organizations in identifying, assessing, and governing technology risk:

- **ISO/IEC 27001** specifies requirements for an information security management system, covering risk assessment and treatment, asset control, access, operations, vendors, and continuity.
- **ISO/IEC 27005** provides guidance on information security risk management, supporting structured identification, analysis, evaluation, and treatment of technology scenarios affecting information.
- **NIST Cybersecurity Framework 2.0** helps organizations govern, identify, protect, detect, respond, and recover from cybersecurity risks; outcomes intersect with many technology risk domains.
- **NIST SP 800-30** offers guidance on conducting risk assessments, aiding threat, vulnerability, likelihood, and impact analysis.
- **COBIT** helps align IT governance and management with enterprise goals, accountability, and measurement mechanisms.

These frameworks do not prescribe a single universal taxonomy. Organizations must tailor categories, terminology, rating thresholds, and responsibilities to their context, obligations, and technology dependency levels.

## Conclusion

Technology risk covers risks arising from selecting, developing, deploying, operating, and depending on technology. A taxonomy enables organizations to classify risks by domain, articulate scenarios using cause – event – impact, tie them to assets and owners, and assess likelihood, impact, and control effectiveness.

Effective governance combines indicators, preventive/detective/corrective/recovery measures, clear accountability, and auditable evidence. Whenever technology, architecture, data, or vendors change, organizations must revisit risk records and verify that residual risk remains within approved appetite.
