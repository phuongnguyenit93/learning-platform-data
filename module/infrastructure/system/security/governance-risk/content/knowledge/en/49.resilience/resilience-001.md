# Operational resilience

Operational resilience is an organization's ability to maintain critical services at an acceptable level when disruptions occur, adapt to changing conditions, and recover operations after an incident. The goal is not to eliminate every incident, but to ensure the organization understands what needs to be maintained, what level of disruption is acceptable, which dependencies can bring down a service, and how to respond when preventive measures fail.

Disruptions can stem from cyberattacks, software defects, misconfigurations, power outages, natural disasters, human error, supplier outages, telecommunications failures, staffing shortages, or concurrent events across multiple systems. Even a minor incident in a shared component can affect multiple services. Therefore, operational resilience must look across the entire operation and its dependencies rather than examining only the availability of a single server or application.

In information security risk governance, operational resilience connects risk management, cybersecurity, service management, business continuity, disaster recovery, vendor management, and crisis response. The organization needs to know which services are critical, which resources support those services, which failure points can cause major impact, who makes decisions during a disruption, and what evidence demonstrates that recovery plans work in practice.

## What is operational resilience?

Operational resilience is the ability to anticipate, prepare for, withstand, respond to, adapt to, recover from, and learn from incidents that disrupt operations. Its scope typically spans people, processes, technology, data, facilities, suppliers, partners, and external conditions.

An organization with strong operational resilience can:

- identify the services and outcomes that must be maintained;
- understand the processes, systems, data, and third parties that support each service;
- determine the maximum tolerable level of disruption;
- identify scenarios that could push a service beyond its tolerance threshold;
- establish appropriate prevention, response, and recovery plans;
- make timely decisions when information is incomplete;
- test plans under conditions close to reality;
- track weaknesses, remediation actions, and residual risks;
- update resilience capabilities as services, technologies, or the environment change.

Resilience does not mean systems never go down. A service can still be disrupted, but the organization must know how the impact will unfold, who will be affected, what the time limit is, which plans must be activated, and how to recover safely.

## Distinguishing operational resilience from related concepts

Operational resilience has a broad scope and connects multiple specialized capabilities. The concepts below complement one another but have different areas of focus.

| Concept | Focus | Relationship to operational resilience |
|---|---|---|
| Business continuity management (BCM) | Maintaining business operations during a disruption | Provides impact analysis, strategies, and plans for maintaining operations |
| Business continuity plan (BCP) | Guidance for maintaining processes and services during an incident | Forms part of response and service continuity capabilities |
| Disaster recovery (DR) | Restoring technology, data, and infrastructure after a major incident | Supports recovery of the technology components of a service |
| Incident management | Detecting, triaging, coordinating, and resolving incidents | Helps the organization contain events and reduce initial impact |
| Crisis management | Directing severe events with broad impact requiring executive decisions | Handles strategic decisions, communications, and cross-organization coordination |
| Cyber resilience | Maintaining and recovering capabilities in the face of cybersecurity events | Focuses on threats and controls related to cyberspace |
| High availability | Designing systems to reduce unplanned downtime | Acts as a technical capability supporting service continuity |
| Operational risk management | Identifying and controlling risks from processes, people, systems, and external events | Provides methods to assess risks that degrade resilience |

A DR plan may restore a database on schedule while the service still fails to operate due to missing personnel, broken supplier connectivity, or missing transaction verification procedures. Operational resilience examines end-to-end service outcomes, not merely the status of individual technology components.

## Identifying critical services

The starting point is identifying services whose disruption could cause intolerable impact to customers, users, the organization, markets, or stakeholders. Critical services may be external-facing—such as payments, trading, or customer support—or essential internal services—such as identity management, payroll processing, or data center operations.

Do not equate a critical service with a critical technology system. A single service typically spans multiple processes and systems. One shared system may support multiple services; conversely, a service may continue at a limited level via manual processes or alternative workarounds when one system goes down.

### Criteria for identifying critical services

The organization may evaluate:

- the number and profile of affected customers or users;
- criticality to the organization's operations and obligations;
- financial, legal, compliance, and contractual impact;
- impact on individuals' rights, safety, and data;
- impact on partners, supply chains, or other services;
- substitutability or ability to provide temporary alternatives;
- time sensitivity;
- consequences when disruption is prolonged or occurs during peak periods.

A service can be critical even with a small user base if it supports an essential operation or processes data whose disruption carries severe consequences.

~~~mermaid
flowchart TD
    A[Select critical services] --> B[Analyze impact and impact tolerance]
    B --> C[Map dependencies]
    C --> D[Analyze disruption scenarios]
    D --> E[Design strategies and plans]
    E --> F[BCP, DR, and response mechanisms]
    F --> G[Test and exercise]
    G --> H{Within tolerance threshold?}
    H -->|No| I[Remediate weaknesses and update plans]
    I --> C
    H -->|Yes| J[Monitor and review changes]
    J --> B
~~~

### Describing services by outcome

A service description must state the outcome users need to receive, the user group, service hours, delivery channels, and minimum conditions for the service to be considered operational. For example, "payment platform" is too broad without specifying which transactions must be processed, the minimum transaction intake capacity, how outcomes are confirmed, and how in-flight transactions are handled.

A service record may include:

- service ID and name;
- business owner;
- customer/user groups;
- core outcomes and functions;
- service hours and delivery channels;
- minimum quality criteria;
- related obligations and commitments;
- key dependencies;
- impact severity upon disruption;
- disruption tolerance thresholds;
- testing plans and evidence.

## Impact tolerance and acceptable disruption levels

Impact tolerance is the maximum level of impact an organization determines it can accept for a critical service during a disruption. The threshold must describe consequences and service degradation, and may combine duration, transaction volume, user count, data volume, or error/discrepancy levels.

Impact tolerance differs from technical recovery objectives. RTO (Recovery Time Objective) is the target time to recover a system or process; RPO (Recovery Point Objective) is the time-based amount of data loss an organization can accept during recovery. Impact tolerance focuses on end-to-end service impact and may require evaluating multiple components, processes, and dependencies simultaneously.

Examples:

- The transaction intake service must maintain a minimum processing capacity within a defined timeframe.
- The number of unconfirmed transactions must not exceed the agreed threshold.
- Restored transaction data must meet integrity and reconciliation requirements.
- Customers must be notified and provided with an alternative channel when the primary service is disrupted.
- An internal process may operate manually for a limited duration before backlog causes intolerable impact.

Thresholds must be grounded in impact analysis and stakeholder requirements rather than current system capabilities alone. If an organization sets its threshold to match the time its existing infrastructure normally takes to recover, it may inadvertently turn a technical limitation into an accepted level of impact.

### Distinguishing impact tolerance, RTO, and RPO

| Metric | Question answered | Scope |
|---|---|---|
| Impact tolerance | How long or how severely can service impact persist before becoming intolerable? | End-to-end service and outcomes for users/stakeholders |
| RTO | Within what timeframe must a system or process be recovered? | Specific technology component or process |
| RPO | What maximum amount of data loss can be accepted during recovery? | Data and recovery points |
| SLA | What service level is committed to customers or partners? | Service relationships and contractual terms |

These metrics must align with one another. If the payment system's RTO is longer than the payment service's impact tolerance, the architecture or workaround does not yet meet the resilience threshold. If the RPO allows greater data loss than the acceptable transaction discrepancy level, backup, replication, or reconciliation strategies must be changed.

## Mapping dependencies

After identifying critical services and impact thresholds, the organization must map the resources supporting each service. Mapping shows who, which processes, which systems, which data, which locations, and which suppliers a service depends on.

Dependency categories typically include:

- **People:** key personnel, skills, backups/deputies, access rights, and remote work capability.
- **Processes:** processing steps, approvals, reconciliations, checks, and handoffs.
- **Technology:** applications, servers, cloud, networks, devices, APIs, and identity systems.
- **Data:** transaction data, configurations, backups, keys, and metadata.
- **Facilities:** offices, data centers, power, equipment, and network circuits.
- **Suppliers:** cloud providers, SaaS, telecommunications, payment processors, support, and subcontractors.
- **External:** partner banks, authorities, customers, market infrastructure, and local conditions.

Mapping must capture relationships and concentration points. If three critical services rely on the same identity service, an incident in that shared component can affect all three simultaneously. Listing each service in isolation may cause the organization to miss this correlated risk.

### Example service map

| Component | Payment service dependencies | Resilience questions |
|---|---|---|
| People | Payment operations, customer support, incident response | Are deputies and emergency access mechanisms in place? |
| Process | Authentication, fraud checks, posting, reconciliation | Are manual procedures or safe queues available? |
| Application | APIs, payment services, admin portal | Are region failover or rollback options available? |
| Data | Transaction records, state, keys, and configurations | Are backups, integrity checks, and post-recovery reconciliation in place? |
| Infrastructure | Cloud, network, DNS, identity | Are there single points of failure or shared dependencies? |
| Suppliers | Payment gateway, cloud, telecommunications | Are SLAs, incident contacts, and alternatives defined? |
| Users | Customers, partners, support teams | Are notifications, alternative channels, and guidance for in-flight transactions ready? |

Mapping must be updated whenever systems are added, suppliers change, data moves, key personnel change, or services expand. Outdated maps can create a false sense of security if they no longer reflect actual architecture and processes.

## Analyzing disruption scenarios

Scenarios help the organization test resilience under plausible conditions. Testing should not cover only single, predictable incidents. It must consider severe yet plausible events that combine multiple failure points or last longer than expected.

Example scenarios:

- a cloud region or foundational platform service becomes unavailable;
- an administrative account is compromised and the environment must be isolated;
- ransomware renders systems and online data backups unusable;
- a software update defect corrupts transaction processing;
- a SaaS supplier suffers an outage or security incident;
- telecommunications or power is lost at an operating site;
- key personnel are unavailable for an extended period;
- data is corrupted or integrity cannot be verified after recovery;
- an incident at a fourth-party/sub-supplier affects multiple services;
- multiple events occur concurrently, constraining response capacity.

For each scenario, identify the trigger, plausible progression, affected services and dependencies, duration of impact, detection capability, required decisions, and how the service could breach impact tolerance.

A useful description structure:

**Triggering event → affected components/dependencies → service degradation → consequences for users and the organization → thresholds at risk of breach → response/recovery options.**

Scenarios should be specific enough to test without trying to predict every step of an incident. The goal is to test decision-making and service continuity under difficult conditions.

## Strategies to strengthen operational resilience

No single measure guarantees resilience. Organizations must combine prevention, detection, response, recovery, and adaptation.

### Designing to reduce single points of failure

- eliminate or reduce reliance on a single component;
- isolate failure domains and limit blast radius;
- implement redundancy across necessary layers;
- avoid unnecessary sharing of credentials and administrative privileges;
- manage capacity and load limits;
- assess concentration risk at specific suppliers or cloud regions.

### Protecting data and recoverability

- maintain backups commensurate with criticality;
- protect backups against unauthorized modification or deletion;
- test data and application restore capabilities;
- ensure required keys, configurations, and documentation are available for recovery;
- verify integrity and perform reconciliation after recovery;
- define recovery procedures when primary accounts or environments are compromised.

### Strengthening detection capabilities

- monitor service health and dependency status;
- collect sufficient logs for investigation and impact scoping;
- alert on service thresholds and anomalous behavior;
- track capacity, latency, errors, and queues;
- define on-call contacts and escalation paths;
- verify that monitoring tools remain operational during an incident.

### Preparing alternative workarounds

- bounded, controlled manual procedures;
- alternative communication channels;
- backup suppliers or standby regions;
- load shedding or graceful degradation capabilities;
- procedures to prioritize transactions and customers;
- operating plans for staff or facility shortages.

Workarounds must undergo risk assessment. Uncontrolled manual processes can introduce fraud, errors, or privacy violations. An untested standby region may fail to perform when activation is needed.

## Business continuity and disaster recovery

Business continuity (BC) focuses on maintaining essential operations and services while a disruption is ongoing. Disaster recovery (DR) focuses on restoring systems, data, and infrastructure after an incident. Both capabilities must be designed together so the organization restores not just technology, but business outcomes.

A BCP typically describes:

- activation criteria and who has authority to declare;
- priority services and operations;
- roles, contacts, and communication mechanisms;
- alternative operating procedures;
- procedures for handling backlogs and queued transactions;
- how to notify users, customers, and partners;
- criteria for returning to normal operations.

A DR plan typically describes:

- systems, data, and environments to recover;
- dependency-based recovery sequence;
- backups, replication, and recovery points;
- RTO/RPO for each component;
- required permissions, keys, configurations, and documentation;
- executors and approval mechanisms;
- integrity and security verification steps;
- criteria for failing back to primary operations.

BCP and DR must share assumptions, contact lists, priority tiers, and service criteria. If a BCP calls for maintaining a service while DR recovers databases in a different order, the two plans can conflict. Recovery sequencing must be verified against end-to-end services and their dependencies.

### Business Impact Analysis (BIA)

BIA identifies which activities are critical, how disruption consequences escalate over time, and what resources are required to maintain or recover them. BIA must be conducted jointly with business owners and supporting teams.

Contents may include:

- services, activities, and outcomes to maintain;
- user groups and stakeholders;
- impact over time if the service is disrupted;
- transaction volumes or accumulated work backlog;
- dependencies on people, processes, data, technology, and suppliers;
- desired recovery times and tolerable data loss;
- minimum resources for temporary operation;
- relevant obligations and commitments.

Impacts should be assessed across multiple dimensions such as financial, operational, legal, privacy, customer, reputational, and safety. A service may not cause immediate financial loss in the first few hours yet still cause severe impact if data is lost or customers cannot exercise their rights or fulfill obligations.

## Incident management and crisis management

Incident management handles events and incidents at the operational level: detection, triage, coordination, containment, remediation, and recovery. Crisis management directs severe situations with wide impact requiring executive decisions, multi-party coordination, and consistent communications.

Operational resilience must link these two capabilities with BCP and DR:

1. **Detection:** identify anomalies, severity, and affected services.
2. **Triage:** classify whether the event is technical, cybersecurity, data, supplier, or physical; assess severity.
3. **Coordination activation:** designate an incident commander or lead; mobilize specialist teams.
4. **Service impact assessment:** compare actual status against impact tolerance and degradation thresholds.
5. **Option selection:** isolate, reroute load, degrade functionality, switch to workarounds, or activate BCP/DR.
6. **Crisis direction:** escalate when impact approaches/breaches tolerance or requires decisions on customers, legal matters, resources, or communications.
7. **Recovery:** verify security, data integrity, operational capacity, and dependency readiness.
8. **Return to normal:** transition services per plan, clear backlogs, reconcile, and communicate.
9. **Post-incident review:** analyze root causes, control effectiveness, and improvement actions.

During a cybersecurity incident, rapid recovery must not reintroduce a compromised environment into production. Scope must be verified, root causes eradicated, integrity checked, credentials rotated as needed, and enhanced monitoring maintained post-recovery.

### Incident governance mechanisms

The organization must clearly define:

- who has authority to declare a major incident or activate BCP/DR;
- who coordinates technical response and who coordinates business operations;
- who decides to degrade functionality or suspend a service;
- who approves failover to a standby environment;
- who owns internal and external communications;
- who assesses legal, contractual, and notification obligations;
- who confirms a service meets criteria to return to normal.

Roles must have designated deputies and out-of-band communication channels. If primary email, chat, or internal directories are affected, response teams need tested independent communication methods.

## Supplier management and third-party dependencies

Suppliers can be an integral part of critical services. Organizations must understand supplier resilience and the impact if a supplier goes down, suffers an attack, or cannot provide support.

Supplier assessments should examine:

- services and components provided by the supplier;
- criticality and substitutability;
- processing locations, data, and access rights;
- subcontractors and concentration points in the supply chain;
- BCP/DR capabilities and exercise results;
- committed RTO/RPO and SLAs;
- notification contacts and incident coordination;
- rights to receive reports, audits, or assurance evidence;
- data export, transition, and service exit capabilities.

Contracts should specify notification duties, recovery support, evidence preservation, information sharing, data handling, and joint exercise participation where appropriate. Supplier SLA commitments must be compared against the organization's service impact tolerances. If a supplier only commits to recovering over a period longer than the service tolerance, the organization needs alternative measures or architectural changes.

### Concentration risk and shared dependencies

Multiple services may rely on the same cloud provider, identity service, DNS platform, telecommunications carrier, or payment gateway. Using multiple regions or multiple accounts does not necessarily eliminate risk if they share the same control plane, subcontractor, or physical facility.

Organizations must identify:

- suppliers or platforms supporting multiple critical services;
- shared dependencies on identity, networking, DNS, keys, and configuration management;
- fourth-party/sub-suppliers with which the organization has no direct contract;
- limitations on service migration or data export;
- time and cost required for replacement;
- likelihood that multiple suppliers are affected simultaneously by a single event.

Supplier diversification can reduce concentration but also increases complexity, integration cost, and operational risk. Assess whether diversification genuinely creates independence and can be operated during an emergency.

## Testing and exercising operational resilience

Plans only demonstrate intent. Testing and exercises provide evidence of execution capability. Organizations must build a testing program based on criticality, scenarios, changes, and identified weaknesses.

Common formats:

- **Tabletop exercise:** role-holders discuss scenarios, decisions, information flows, and responsibilities.
- **Walkthrough:** step-by-step review of a plan to verify completeness and clarity.
- **Technical recovery test:** testing recovery of systems, data, configurations, and access.
- **Failover test:** shifting a service to a standby environment and verifying operation.
- **Backup restore test:** restoring data from backups and verifying integrity.
- **Supplier exercise:** joint exercises with suppliers and dependent parties.
- **Scenario-based resilience test:** simulating an event impacting multiple components and testing the service end-to-end.

Testing scope must match risk and be controlled to avoid unintended disruption. Testing in production requires approval, bounded scope, monitoring, and abort criteria. Failed results must be logged as remediation actions with assigned owners and deadlines.

### Designing test scenarios

A test scenario should specify:

1. the service and impact tolerance under test;
2. triggering event and assumptions;
3. affected dependencies and components;
4. start time and entry conditions;
5. test objectives and success criteria;
6. participating roles and decision authorities;
7. permitted data, environments, and scope;
8. how time, volume, and degradation are measured;
9. abort conditions and safety controls;
10. how evidence and post-test actions are recorded.

Do not measure only the time it takes to spin up standby servers. Verify that users can complete core functions, transactions are accurate, data is complete, security controls remain active, and support teams can handle issues.

## Governance and responsibilities

Operational resilience must be governed at executive level and implemented across business, technology, and support units. Service owners are accountable for outcomes and impact tolerances; technical teams are responsible for system capabilities; specialist functions advise and oversee; leadership decides on resources and risks exceeding delegated authority.

| Role | Key responsibilities |
|---|---|
| Board / Executive leadership | Approve direction, impact tolerance posture, resources, and oversee material risks |
| Service owner / business owner | Define critical services, impact tolerances, priorities, and business decisions |
| Resilience / BCM lead | Coordinate resilience framework, BIA, BCP, exercises, and reporting |
| IT / SRE / Platform owner | Design availability, backups, DR, monitoring, and recovery capabilities |
| Information Security | Assess security risks, protect data, respond to incidents, and verify clean recovery |
| Data owner / privacy / legal | Assess data impacts, privacy, obligations, and notification requirements |
| Procurement / vendor manager | Track supplier dependencies, contracts, capabilities, and evidence |
| Incident commander / crisis lead | Coordinate response and escalation during incidents |
| Risk owner | Accountable for residual risk and decisions within delegated authority |
| Internal audit / assurance | Independently assess design and effectiveness of governance, plans, and evidence |

One person may hold multiple roles in smaller organizations, but decision authority, deputies, and conflict-of-interest handling must be clear. The author of a plan should not be the sole source validating its effectiveness.

### Linking to risk management

Operational resilience must connect to the risk register and risk treatment workflows:

- record risks that could push services beyond impact tolerance;
- link risks to services, assets, and dependencies;
- identify preventive, detective, and recovery controls;
- assess inherent risk and residual risk;
- assign owners and remediation due dates;
- escalate risks exceeding risk appetite or thresholds;
- update after incidents, exercises, and changes.

Accepting a risk does not mean accepting violations of mandatory obligations. If risk cannot be reduced to the desired level, the organization must consider changing the service, limiting operations, strengthening workarounds, or escalating through governance.

## Metrics for tracking operational resilience

Metrics should tell the organization whether critical services remain within tolerance thresholds, which dependencies create risk, and whether recovery capabilities are verified. Combine outcome indicators, early warning indicators, and test evidence.

| Metric | Meaning | Interpretation notes |
|---|---|---|
| % of critical services with approved impact tolerance | Service governance coverage | Verify thresholds are grounded in BIA and accepted by owners |
| % of services with up-to-date dependency mapping | Visibility into supporting resources | Check coverage of sub-suppliers and shared failure points |
| Number of impact tolerance breaches | Disruptions exceeding limits | Analyze by service, root cause, and consequences |
| RTO/RPO achieved in tests | Technical recovery capability | Compare against end-to-end requirements and post-recovery data quality |
| % of tests/exercises meeting criteria | Plan effectiveness and execution capability | Do not just count exercises; examine objectives and findings |
| Number of overdue remediation actions | Unaddressed gaps | Prioritize actions affecting critical services |
| % of critical suppliers assessed for resilience | Supply-chain coverage | Verify capabilities and evidence, not questionnaires alone |
| Incident detection and coordination time | Ability to recognize and mobilize response | Examine triage and decision quality, not just speed |
| % of workarounds verified | Ability to sustain operations when primary fails | Check processes, staffing, data, and controls |
| Number of unaddressed critical single points of failure | Risk concentration level | Track plans to eliminate or mitigate impact |

Metrics require definitions, data sources, owners, cadence, alert thresholds, and actions on breach. A high test pass rate does not prove overall program effectiveness if scenarios are too easy or omit critical services and dependencies.

## Example: maintaining a payment service during a cloud region outage

An enterprise operates an online payment service. The service depends on a web application, APIs, transaction database, identity service, DNS, cloud platform, partner payment gateway, telecommunications, and operations staff. The service is classified as critical because customers and partners require continuous transaction processing.

During BIA, the service owner determines impact over time: transactions stall, customers cannot confirm payments, support load surges, and reconciliation mismatch risk grows. Impact tolerance is expressed through outage duration, unconfirmed transaction count, and data integrity requirements. Component RTO/RPO targets are set to support the service threshold.

Mapping reveals that applications and databases can fail over across regions, while DNS and certain identity functions still depend on shared services. The partner payment gateway uses asynchronous transaction processing. The team identifies this concentration point and adds communication plans, transaction status verification, and queue-handling procedures.

In a cloud region outage scenario, the incident commander assesses scope, the service owner decides to enter controlled degraded mode, technical teams activate DR, business teams notify customers, and support handles unconfirmed transactions. Before accepting new transactions, teams verify database consistency, partner transaction state, and logging functionality.

An exercise reveals that DNS caching persists longer than expected and several alerts fail to fire in the standby region. The team logs actions to adjust TTLs, add independent monitoring, and retest. Only after verifying these conditions is the plan marked as passed. This example illustrates that resilience is measured by service outcomes and alignment across technology, business, and partners.

## Example: ransomware affecting data systems

An organization detects that multiple servers cannot access data and finds signs of privileged account abuse. Technical teams must isolate environments to prevent lateral spread, yet isolation also disrupts several critical services.

The response team identifies affected services and data, activates cybersecurity incident procedures, and escalates as impact threatens to breach impact tolerance. The BCP identifies which activities can continue via alternative processes; DR prepares recovery from protected backups. Teams do not immediately restore into an unverified environment; instead, they first investigate scope, revoke compromised access, verify backup cleanliness, and check data integrity.

Business owners prioritize services by impact, legal/privacy assesses notification duties, and communications coordinates messaging for users and partners. Post-recovery, teams reconcile data, heighten monitoring, and evaluate weaknesses in access control, backups, and monitoring. Lessons are converted into tracked actions with owners and deadlines.

## Common mistakes

- **Focusing solely on infrastructure:** servers recover, yet the service remains down due to missing data, staff, processes, or suppliers.
- **Failing to identify critical services:** prioritizing recovery by system lists rather than user and business impact.
- **Setting impact tolerance to current capability:** thresholds reflect present technical limits rather than acceptable impact.
- **Confusing RTO/RPO with impact tolerance:** measuring component recovery without verifying end-to-end service outcomes.
- **Incomplete dependency mapping:** omitting sub-suppliers, shared services, or people dependencies.
- **Testing only one component:** failing to test business processes, data, partners, and communications.
- **Relying on unverified backups:** copies exist but cannot restore or lack integrity.
- **Failing to test independent communications:** primary communication channels fail alongside the service.
- **Ignoring concentration risk:** multiple services depend on a single platform or supplier.
- **Disconnecting BCP from DR:** technical recovery does not match business priority sequence.
- **Not exercising with suppliers:** assuming third parties will respond on time without verification.
- **Failing to track post-exercise actions:** findings are logged without owners or completion dates.
- **Measuring only exercise count:** failing to evaluate outcomes, degradation levels, and impact tolerance attainment.

## Operational resilience self-check

Before confirming a critical service has adequate resilience, verify that the service and required outcomes are defined; impact tolerance is justified and approved; BIA reflects impact over time; mapping covers people, processes, technology, data, facilities, and suppliers; disruption scenarios are realistic; single points of failure and concentration risks are assessed; BCP, DR, incident, and crisis management are linked; RTO/RPO support impact tolerance; workarounds have controls; suppliers have appropriate obligations and evidence; roles and decision authorities are clear; exercises test end-to-end services; remediation actions are tracked; and metrics reflect real effectiveness. If the organization cannot determine which services must be maintained, what level of disruption is acceptable, or how to prove recovery plans work, its operational resilience program lacks sufficient basis to protect critical services.
