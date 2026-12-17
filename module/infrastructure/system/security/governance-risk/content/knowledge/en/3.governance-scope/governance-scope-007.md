# Handling Shared Scope

In information security governance, a single system, process, or asset often serves multiple units simultaneously. Network infrastructure, identity platforms, storage services, data centers, incident response workflows, and cloud providers may sit outside one team's direct management authority yet still influence that team's risks. When multiple parties jointly use or share responsibility, the organization must clearly define the shared work, each party's boundary, and coordination mechanisms. That is how shared scope is handled.

Shared scope relates directly to information security risk governance: the organization must identify assets and dependencies, understand the impact when a shared component suffers an incident, designate owners and decision rights, and select appropriate response measures. If boundaries or responsibilities are unclear, a vital control may be missed because each unit assumes another party is executing it; conversely, multiple parties may duplicate effort while still failing to address the core weakness.

## What Is Shared Scope?

Shared scope refers to assets, activities, services, data, controls, or responsibilities jointly used, depended upon, or managed by two or more units or stakeholders. This scope may exist internally within an organization or between the organization and vendors, customers, and partners.

Common examples include:

- **Infrastructure and platforms:** internal networks, identity systems, virtualization hosts, container platforms, backup services, monitoring systems, and data centers serving multiple products.
- **Shared processes:** change management, access provisioning and revocation, incident response, vendor management, and backup and recovery.
- **Data and integrations:** shared data warehouses, internal APIs, customer directories, cross-unit data flows, or centralized analytics environments.
- **External services:** cloud platforms, authentication services, email delivery services, support centers, or outsourced operations units.
- **Shared controls:** data classification policies, configuration standards, centralized monitoring, awareness training, and internal audit.

Shared scope should not be understood merely as a list of systems accessed by many users. A service operated by only one team can still generate risk for many units; a process can be executed across multiple teams even when they do not share a single application. Therefore, examine control authority, dependencies, data flows, and the impact if the service becomes unavailable or compromised.

## Distinguishing Boundary Types

When defining scope, separate several concepts that are often conflated:

- **Organizational scope:** units, functions, locations, and activities under the organization's governance responsibility.
- **System or service scope:** technical components, data, environments, operational procedures, and interfaces forming a specific service.
- **Assessment scope:** objects, locations, time periods, and criteria examined by an assessment or audit.
- **Responsibility scope:** activities over which a party holds decision, execution, monitoring, or accountability authority.
- **Control scope:** objects and activities a control measure is designed to cover.

These scopes relate to one another but do not necessarily coincide. For instance, a centralized identity system may be operated by infrastructure, consumed by multiple products, included in the assessment scope of several services, and overseen by information security. If documentation only names the system without describing these relationships, readers will struggle to know which responsibility belongs to each party.

Boundaries must describe both in-scope portions and interfaces with external portions. A system may not manage a vendor's hardware, yet still must record connections, exchanged data, access permissions, and incident handling responsibilities at that interface. Excluding a component from direct management scope does not eliminate the risk that component introduces.

## Principles for Handling Shared Scope

**First, define by service and dependencies.** Start from the objective, service, or process to protect, then trace supporting assets, data, personnel, vendors, and controls. This helps uncover shared components outside the organizational chart.

**Second, explicitly name owners and executors.** Each critical asset or control requires one ultimately accountable point of contact. Multiple groups may execute jointly, but it must be clear who coordinates, who approves, and who resolves disagreements.

**Third, describe boundaries and handoff points.** Documentation must state which data crosses, which permissions are granted, which services depend on it, which events require notification, and which party is responsible at each segment.

**Fourth, assess risk across both the shared component and each consumer.** A weakness in a shared platform can impact multiple services simultaneously. Assessment must examine aggregate impact, blast radius, and each unit's specific requirements.

**Fifth, maintain traceable evidence.** Decisions on scope, responsibility allocation, controls, and exceptions must be documented. During assessments or audits, the organization must produce evidence from the shared component operator as well as evidence showing consuming units fulfilled their share.

## Process for Defining and Aligning Shared Scope

A practical process can be deployed in the following steps:

1. **Select target to govern:** identify the service, product, process, or assessment program whose scope needs clarification. State objectives, business owner, and outcomes to protect.
2. **Map assets and dependencies:** list applications, infrastructure, data, integration flows, locations, personnel, vendors, and supporting processes. Record which components are shared and which services depend on them.
3. **Define boundaries and interfaces:** describe in-scope components, components managed by others, data or permissions crossing boundaries, and operational handoff points.
4. **Allocate responsibilities:** determine who is accountable, responsible, approving, consulted, and informed for each activity or control.
5. **Assess risks and requirements:** examine impact when the shared component loses confidentiality, integrity, or availability; evaluate cross-unit propagation; record each party's specific requirements.
6. **Agree on measures and operational agreements:** define shared controls, unit-specific controls, response times, reporting mechanisms, change management, incident handling, and evidence delivery.
7. **Approve and maintain:** authorized authorities confirm scope, assumptions, dependencies, and exceptions. Set review schedules and update conditions when systems, vendors, or responsibilities change.

```mermaid
flowchart TD
    A[Select service or process] --> B[Inventory assets and dependencies]
    B --> C[Define boundaries and interfaces]
    C --> D[Allocate responsibilities]
    D --> E[Assess shared and unit-specific risks]
    E --> F[Agree on controls and operational agreements]
    F --> G[Approve scope and retain evidence]
    G --> H[Review upon changes]
    H --> B
```

## Allocating Responsibilities Among Parties

When multiple units participate, responsibilities should be described at the level of concrete activities rather than simply writing "coordinate." A RACI matrix is a straightforward way to clarify roles: Responsible is the party directly executing; Accountable is the party holding final accountability; Consulted is the party consulted for input; Informed is the party kept updated. Each activity should have one clear Accountable point of contact; there may be multiple Responsible parties when work requires collaboration.

| Activity | Service-Owning Unit | Shared Platform Operations Unit | Information Security | Vendor |
|---|---|---|---|---|
| Define business requirements and criticality | A/R | C | C | I |
| Operate shared infrastructure | C | A/R | C | R or C per contract |
| Define security control requirements | A | R/C | R/C | C |
| Provision access for service users | A/R | R for identity platform | C | I |
| Monitor and handle incidents within service scope | A/R | C | C/coordinate | R per contract scope |
| Monitor and handle incidents on shared platform | C | A/R | C/coordinate | R per contract scope |
| Accept residual risk of the service | A | C | C | I or C per agreement |

The table above is illustrative only. Organizations must adapt it to actual structure, contracts, and delegated authority. In particular, a vendor may be responsible for executing certain technical tasks, yet the service-consuming organization still must designate who holds accountability for its own risk decisions and obligations.

For internal shared services, establish service level agreements or operational level agreements (SLA/OLA). Documentation should state service scope, support hours, target availability, contact points, incident notification deadlines, change request procedures, maintenance windows, backup and recovery responsibilities, handling of security findings, and types of evidence supplied. Metrics must be measurable and aligned with service criticality.

## Managing Shared Controls

Shared controls are measures designed or operated centrally to support multiple systems or units. Examples include multi-factor authentication, baseline configuration management, centralized monitoring, awareness training, incident response processes, and vendor management.

When relying on a shared control, answer the following questions:

- Which units, systems, environments, and data types does the control cover?
- Who designs, operates, approves changes to, and monitors effectiveness of the control?
- Are there prerequisites that consuming units must perform themselves?
- What evidence is produced, who can access it, and on what cadence is it supplied?
- If the shared control fails, who assesses impact, notifies stakeholders, and deploys fallback measures?

For example, the infrastructure department may provide a centralized backup service. That department is responsible for operating the platform, monitoring backup jobs, and testing platform-level recovery. However, each application owner still must define which data needs backing up, suitable frequency, target recovery time, retention requirements, and verify whether restored data is usable. A successful platform backup report does not automatically prove an application meets all recovery objectives.

Accordingly, organizations must distinguish provider-executed controls from supplemental consumer responsibilities. In cloud services, the provider may protect data centers and the infrastructure layer, while the customer remains responsible for access configuration, data protection, key management, or activity monitoring depending on the service model. Specific allocation must rely on actual architecture and contracts, never inferred from service names alone.

## Assessing Cascading Risk from Shared Components

Shared components can become risk concentration points. A misconfiguration, compromised admin account, or platform outage can impact many services simultaneously. When assessing, examine:

- **Blast radius:** how many units, systems, customers, or processes depend on it?
- **Concentration level:** is the component a single point of failure, or do independent redundancies exist?
- **Propagation potential:** can admin privileges, network connections, or data flows allow an incident in one zone to affect another?
- **Differentiated impact:** the same incident can cause different consequences across services due to differing criticality and obligations.
- **Detection and recovery capability:** who detects, who coordinates, who decides recovery priority, and what evidence confirms service restoration?

Shared component risks must link to each dependent service's risk record. Do not mechanically add or multiply risk scores; describe the shared scenario, aggregate impact, and each unit's specific impact. If a treatment measure requires risk acceptance, the decision must be made by the authority holding jurisdiction over that corresponding risk. A consuming unit cannot accept risk on behalf of the platform owner, nor can the platform owner decide on behalf of all service owners.

## Evidence and Records to Maintain

To make shared scope auditable, the organization should maintain a consistent set of records. Depending on scale, records may reside in an asset inventory, architecture repository, risk register, control matrix, or service management system. Core contents include:

| Record | Content to Capture |
|---|---|
| Scope description | Objectives, services, participating units, boundaries, assumptions, and justified exclusions |
| Dependency map | Assets, data, interfaces, vendors, and impacted services |
| Responsibility matrix | Owners, executors, approvers, consulted parties, and informed parties |
| Shared control catalog | Control objectives, coverage scope, operating party, usage prerequisites, and evidence |
| Operational agreements | Service levels, contacts, response deadlines, incident notification, changes, and recovery |
| Risk records | Scenarios, shared and unit-specific impacts, treatments, residual risk, and approvers |
| Review records | Review dates, changes, findings, decisions, and follow-up actions |

Evidence from operators must suffice for consumers to verify controls relevant to their services. Control reports, test results, operational logs, change records, incident reports, or recovery confirmations may be used. If evidence contains sensitive data belonging to multiple parties, agree on sharing mechanisms, data masking, and access restrictions while preserving verifiability.

## Handling Disagreements, Gaps, and Changes

In practice, parties may disagree over boundaries or assume an activity belongs to the other party's responsibility. A resolution mechanism should proceed in order: state the issue and impact clearly; cross-check architecture, contracts, policies, and operational agreements; identify the decision authority; agree on interim measures to control risk; then update records and remediation deadlines. While unresolved, do not allow accountability gaps to halt critical controls.

When no party claims ownership of a control, the governance owner must assign an interim owner or escalate to an authorized level. If multiple parties execute jointly without an ultimately accountable owner, update the responsibility matrix. If a party fails to supply evidence, determine whether it reflects an operational failure, evidence access limitation, or incomplete contract clause.

Shared scope must be reviewed when changes occur in architecture, integrations, data, vendors, operating models, organizational structure, service criticality, or applicable obligations. Adding a new unit onto a platform can alter load, blast radius, data segregation requirements, and access permissions. Changes should be evaluated before deployment or under an approved emergency workflow; subsequently update dependency maps, assignments, risk assessments, and evidence.

## Example: Shared Identity Platform

An organization has three business units sharing a centralized identity platform. The infrastructure team operates servers and authentication services; each unit manages its personnel rosters, business roles, and application access requests; information security sets authentication standards, monitors alerts, and coordinates incident response.

Writing only "the identity system belongs to infrastructure" leaves scope incomplete. Clarify:

1. The infrastructure team is responsible for availability, platform configuration, patching, backups, and service-layer logging.
2. Each business unit is responsible for approving job-appropriate permissions, reporting personnel changes, and certifying access reviews for its applications.
3. Information security defines authentication requirements, monitors anomaly indicators, assesses risks, and coordinates response when incidents impact multiple units.
4. Parties agree on on-call contacts, incident classification, notification deadlines, recovery sequence, and evidence retention.

If a platform admin account is suspected of compromise, the incident can impact all three units. Infrastructure must secure and investigate the platform; information security coordinates blast-radius assessment; each unit identifies affected applications, data, and users while executing protective measures within its control. This workflow only operates effectively when boundaries and responsibilities are agreed upon prior to an incident.

## Common Mistakes

- **Relying solely on org charts:** charts fail to capture technical dependencies, data flows, and interface responsibilities.
- **Labeling "shared" without assigning owners:** vague terms fail to indicate who operates, who approves, and who supplies evidence.
- **Assuming vendors bear all responsibility:** contracts and service models dictate actual obligations; customers still retain distinct obligations and controls.
- **Assessing risks in isolation:** overlooking that an incident at a shared component can impact multiple services simultaneously.
- **Excluding components without assessing interfaces:** risk can still cross through connections, data, or access rights at the boundary.
- **Using one generic report for every purpose:** evidence must tie to specific scope, assessment period, and controls.
- **Failing to update after changes:** outdated scopes and assignments may no longer reflect current architecture or usage relationships.

## Shared Scope Self-Check

Before approving a shared scope, confirm that protected objectives and services are clear; assets, data, integration flows, and dependent parties are identified; boundaries and interfaces are described; every critical activity and control has an owner, executor, and approver; both shared risks and unit-specific impacts are assessed; parties agree on operating mechanisms, incident notification, and evidence delivery; and review triggers are set for changes. If questions remain with no one accountable to answer them, the scope is not clear enough to support governance decisions.
