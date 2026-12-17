# Incident Governance Scope

An anomalous login alert may involve only a single account, or it may be a sign of account takeover across multiple systems. An encrypted server may disrupt one application, cascading into impacts on sales processes, customer data, suppliers, and notification obligations. If an organization does not clearly define its incident governance scope, teams may overlook affected assets, duplicate investigations, delay escalation, or make decisions based on incomplete information.

**Incident governance scope** defines which types of events and incidents, assets, data, services, units, third parties, locations, activities, and decisions fall under the organization's incident governance system. The scope also clarifies boundaries of responsibility, cases requiring coordination with other processes, conditions for scope expansion, and approved limitations.

In the SECURITY_GOVERNANCE_RISK module, defining incident scope connects asset identification, impact assessment, risk appetite, compliance obligations, operational controls, and evidence. The organization needs to know which incidents must be managed, who has coordination authority, which resources can be mobilized, which information needs protection, and when escalation is required. This lesson focuses on how to establish a clear scope that can be applied consistently and adjusted when information changes.

## 1. What is Incident Governance Scope?

Incident governance scope is the set of boundaries and rules that determine which governance mechanism applies to an event or incident, which components need to be examined, and who is accountable. The scope must be described specifically enough for teams to recognize when to trigger the process, yet flexibly enough to expand when an investigation reveals a broader impact than initially expected.

The scope typically includes:

- **Incident types:** information security, privacy, data, technology, operational, vendor, or physical incidents that affect information assets.
- **Assets and services:** systems, applications, networks, devices, data, cloud platforms, business services, and supporting infrastructure.
- **Units and legal entities:** internal departments, branches, subsidiaries, or entities managed by the organization.
- **Third parties:** vendors, subcontractors, integration partners, and shared service providers.
- **Locations and environments:** offices, data centers, cloud environments, remote devices, and development, testing, and production environments.
- **Governance activities:** intake, triage, assessment, coordination, containment, recovery, notification, reporting, and lessons learned.
- **Authority:** who has the authority to trigger, command, approve actions, accept risk, and close incidents.
- **Information and evidence:** data to be collected, protected, shared, retained, and retrieved.
- **Conditions for expansion or handover:** indicators showing that an incident exceeds initial boundaries or requires a specialized process.

Scope is not merely a list of systems. It also defines responsibilities and decision-making authority throughout the handling process. A system may fall under the IT team's technical scope while affecting customer data, contractual obligations, and business operations; therefore, a cross-functional coordination mechanism is required.

## 2. Why Define the Scope?

A clear scope enables the organization to respond consistently and avoid missing related impacts. During an incident, time is often limited and initial information is incomplete. Without defined governance boundaries, teams may dispute responsibilities or wait for confirmation while risk continues to escalate.

Key objectives:

**Comprehensive identification:** determine the incident type, assets, data, services, and stakeholders that may be affected.

**Triggering the right process:** distinguish routine events, security incidents, service disruptions, data breaches, and emergency response situations.

**Defining responsibilities:** clarify the intake owner, coordinator, service owner, risk owner, and decision-making authority.

**Mobilizing resources:** identify the technical teams, vendors, legal, communications, HR, and leadership that need to participate.

**Meeting obligations:** identify obligations for notification, reporting, record preservation, or coordination with competent authorities.

**Protecting evidence:** determine what information must be collected, who has access, and how to preserve integrity.

**Managing residual risk:** record investigation limitations, unverified components, and risks that remain after recovery.

**Supporting improvement:** provide a basis for analyzing trends, recurring incidents, control gaps, and readiness levels.

An overly narrow scope may miss cross-system or third-party impacts. An overly broad scope without prioritization criteria may dilute resources. The scope must be designed according to risk and include a mechanism to expand when new evidence emerges.

## 3. Distinguishing Events, Alerts, Incidents, and Crises

Terms must be defined consistently to avoid over-triggering or overlooking critical indicators.

| Concept | Meaning | Example |
|---|---|---|
| Event | An observation or change that may relate to system operations | An account logs in successfully |
| Alert | A signal generated by a monitoring system or user that requires evaluation | Multiple failed logins from a single source |
| Security incident | An event or series of events indicating impact to confidentiality, integrity, availability, or security requirements | An account is compromised and accesses data without authorization |
| Privacy/data incident | An event that may affect personal data or data subject rights | A file containing personal information is shared in error |
| Service/operational incident | Service disruption or degradation exceeding defined operational thresholds | A transaction system fails to process requests |
| Crisis | A situation with severe, cross-functional, or prolonged impact requiring executive-level management | A widespread incident affecting essential operations and customer trust |

An alert is not automatically an incident. The intake team must evaluate reliability, scope, and impact. Conversely, an incident might not have generated an automated alert yet; reports from employees, customers, or vendors can still serve as triggers.

A crisis is generally a higher-level governance state, not a replacement for the technical incident record. An incident may be managed concurrently by incident response and crisis management mechanisms if impacts exceed thresholds.

## 4. Incident Types in Scope

The organization must define the types of incidents managed under policy. The catalog should cover the organization's actual risks and be reviewed when services, data, or operating models change.

### 4.1. Information Security Incidents

Examples:

- Unauthorized access or account takeover.
- Malware, ransomware, or destructive activity.
- Unauthorized data leakage, loss, or modification.
- Exploited vulnerabilities or disabled security controls.
- Denial-of-service attacks or activities causing service degradation.
- Loss of devices containing data or credentials.
- Misconfigurations exposing resources or granting inappropriate access.
- Insider privilege abuse or security policy violations.

### 4.2. Data and Privacy Incidents

Examples:

- Sending data to an unauthorized recipient in error.
- Loss of devices or storage media containing personal data.
- Accessing or using data beyond its intended purpose.
- Inappropriate modification, deletion, or disclosure of data.
- Failure to delete data following a verified request.
- Processing errors affecting data accuracy or accessibility.

A data incident may simultaneously be a security, privacy, contractual, or compliance incident. Processes must be linked to avoid isolated assessments that overlook obligations.

### 4.3. Technology and Operational Incidents

Examples:

- Hardware or software failures causing material disruption.
- Loss of network connectivity or platform services.
- Change errors causing data loss or functional impact.
- Backup failures or inability to restore.
- Data discrepancies affecting decisions or transactions.
- Outages of monitoring, authentication, or access control systems.

Not every operational error is a security incident. However, if an error can degrade controls, cause data loss, or affect critical assets, it must be reviewed under the relevant incident governance mechanism.

### 4.4. Third-Party and Supply Chain Incidents

Examples:

- A vendor reports a compromise.
- External service disruption affecting the organization's operations.
- A subcontractor accessing data outside its authorized scope.
- A vendor failing to meet security or notification commitments.
- Security issues in dependent software components or services.

The organization must define when an event at a vendor is treated as an organizational incident, when it is risk intelligence to be monitored, and how to verify the impact on internal assets.

### 4.5. Physical and Environmental Incidents

Examples:

- Loss of equipment, computers, or storage media.
- Unauthorized access to restricted areas.
- Fire, flooding, power outage, or environmental events affecting data centers.
- Equipment tampering or sabotage.

These events may be coordinated by physical safety or business continuity, but must link to security incident governance if they affect data, systems, or operational capability.

## 5. Defining Organizational and Legal Entity Boundaries

The scope must state clearly which organizations, legal entities, and units are governed. A corporate group may have multiple subsidiaries, branches, joint ventures, or shared service units. It should not be assumed that all fall under the same process or authority.

Questions to answer:

- Which legal entities does the policy apply to?
- Does it include branches, offices, and overseas entities?
- Do subsidiaries manage incidents independently or use the group mechanism?
- Which unit coordinates shared services?
- Who holds command authority when an incident affects multiple legal entities?
- What is the mechanism for sharing incident data across entities?
- Are there specific contractual or regulatory requirements for individual legal entities?

If an incident affects multiple legal entities, a joint coordination mechanism is required and owners must be clearly assigned for each entity's specific obligations. An internal decision by one unit should not automatically override the authority of another entity.

## 6. Defining Asset, System, and Service Scope

The scope must include components that can create, process, store, transmit, or support information assets. An asset inventory is a critical input, but must be supplemented with dependency relationships and owners.

Asset groups may include:

| Group | Examples |
|---|---|
| Applications | Web, mobile, APIs, business systems |
| Infrastructure | Servers, networks, storage devices, virtualization platforms |
| Cloud services | IaaS, PaaS, SaaS, tenants, and administrative accounts |
| Identity and access | IAM, SSO, MFA, privileged accounts |
| Data | Databases, data warehouses, backups, logs |
| Endpoints | Workstations, mobile devices, branch servers |
| Development tools | Repositories, CI/CD, registries, and secret stores |
| Monitoring systems | SIEM, EDR, log platforms, alerting |
| Physical infrastructure | Server rooms, data centers, network equipment |
| Supporting services | DNS, email, certificates, connectivity, and identity services |

It must be determined whether production, development, testing, backup, and vendor environments are in scope. Test environments may contain real data or production secrets and must not be excluded from scope solely due to a non-production label.

### Dependencies and Data Flows

An application may depend on identity, DNS, network, payment providers, storage services, and notification systems. The initial scope must identify critical dependencies so assessments can expand rapidly during an incident.

Dependency diagrams should show:

- Business services and supporting systems.
- Data flows between components.
- Integration points and service accounts.
- Vendors or subcontractors.
- Network zones and environments.
- Owners and points of contact.

It is unnecessary to list every technical component at configuration level in the scope policy. Details should be maintained in the asset inventory, architecture diagrams, and linked service records.

## 7. Defining Data Scope

Data must be classified by sensitivity, subject, purpose, and associated obligations. An incident may affect multiple data categories with different handling requirements.

Categories to consider:

- Personal data and sensitive data.
- Customer, partner, and vendor data.
- Financial, transaction, and accounting data.
- Trade secrets and intellectual property.
- Credentials, keys, and technical secrets.
- Logs, audit records, and monitoring data.
- Configuration data and metadata.
- Backups, snapshots, export files, and data in test environments.

The scope must identify data at rest, in transit, in processing, and in copies. During an incident, one should not inspect only the primary database; data may exist in caches, logs, emails, tickets, endpoints, repositories, or subcontractors.

A sound data inventory must link to the data owner, system owner, location, processing flows, retention period, and obligations. If information is incomplete, gaps must be recorded and assigned for verification.

## 8. Third-Party and Supply Chain Scope

A third-party incident can affect the organization even when the organization's own systems show no signs of compromise. For example, an identity provider may experience an outage; a storage provider may report unauthorized access; or a subcontractor may process data outside its authorized scope.

The scope must determine:

- Which vendors provide critical services.
- Which data or assets are shared.
- Direct and indirect access permissions.
- Subcontractors and dependency tiers.
- Channels for receiving incident notifications.
- Obligations to cooperate in investigations and provide evidence.
- The accountable owner on the organization's side.
- Mechanisms for impact assessment and escalation.

Three cases must be distinguished:

1. **Vendor incident with no impact on the organization yet:** record, verify, and monitor under the third-party risk process.
2. **Incident with potential impact on the organization's assets or data:** trigger assessment and coordinate investigation within the relevant scope.
3. **Incident that has affected or disrupted the organization's services:** manage as an organizational incident while coordinating with the vendor.

The organization should not wait for the vendor's final conclusion before assessing internal risk. It must use available information, clearly record uncertainty levels, and update as new evidence arrives.

## 9. Geographic, Environmental, and Temporal Scope

Incidents can cross geographic and environmental boundaries. A remote account, cloud service, or subcontractor in another region can still affect the organization's data and operations.

The scope must consider:

- Office, branch, and data center locations.
- Data storage and processing regions.
- Locations of employees or vendors accessing remotely.
- On-premises, cloud, hybrid, and SaaS environments.
- Production, staging, development, and test environments.
- Backup and disaster recovery regions.
- Time zones and timestamps when events occurred.
- Time window during which data or accounts were affected.

Time must be standardized in incident records, such as storing UTC timestamps alongside local time when needed. This helps correlate logs across systems and determine notification or reporting deadlines.

Temporal scope must also define the investigation window. An incident detected today may have started earlier; the investigation should not be limited to the time of the first alert if there are indicators of prior activity.

## 10. Operational Scope Across the Incident Lifecycle

Incident governance does not cover only containment or recovery. The scope must span the entire lifecycle to avoid accountability gaps.

| Phase | Activities | Expected Outcome |
|---|---|---|
| Preparation | Policies, roles, tools, training, exercises, and contacts | Response readiness |
| Intake | Receiving reports, alerts, and stakeholder information | Initial record |
| Triage | Determining type, severity, reliability, and preliminary scope | Activation decision |
| Assessment | Analyzing assets, data, impacts, and dependencies | Situational picture |
| Coordination | Assigning incident lead, response teams, and authority | Response plan |
| Containment | Limiting spread and reducing exposure | Immediate risk controlled |
| Eradication | Addressing root cause or compromised components | Safer operating condition |
| Recovery | Restoring services and verifying integrity | Controlled return to operation |
| Notification/reporting | Informing parties per obligations and authority | Evidence-based notification |
| Closure | Verifying closure criteria and residual risk | Record closed or moved to monitoring |
| Lessons learned | Analyzing causes, improving controls, and tracking actions | Insights and improvements |

Some phases may run in parallel. For example, notification may need to occur while investigation continues. The scope must define who coordinates and who approves to avoid waiting until all information is complete before fulfilling time-bound obligations.

## 11. Scope by Severity Level

Not every incident requires the same level of coordination. The organization should define classification tiers and activation thresholds appropriate to impact levels.

Factors that may be used for assessment:

- Impact on confidentiality, integrity, and availability.
- Data sensitivity and volume.
- Service criticality.
- Number of affected users, customers, or units.
- Likelihood of spread or recurrence.
- Degree of control over the situation.
- Legal, contractual obligations, and deadlines.
- Financial, reputational, and operational impact.
- Impact on human safety or physical facilities.
- Involvement of vendors or multiple legal entities.

### Illustrative Severity Scale

| Level | Characteristics | Suggested Governance Mechanism |
|---|---|---|
| Sev 1 – Critical | Widespread impact, critical assets, sensitive data, or essential operations; may exceed normal handling capacity | Activate incident command, executive escalation, cross-functional coordination, and frequent updates |
| Sev 2 – High | Significant impact on services or data, requiring coordination across multiple teams | Incident lead, specialized response teams, and management reporting |
| Sev 3 – Medium | Limited scope, controllable via existing processes | Dedicated team handles and monitors on schedule |
| Sev 4 – Low | Minor impact, already contained, or unconfirmed impact | Handle via standard process, log, and monitor if needed |

Level names and thresholds must be approved by the organization. They should not rely solely on user count or financial value. An incident affecting a single privileged account can be critical if that account controls a critical system.

## 12. Defining Boundaries Between Incident Response and Other Processes

Incident governance intersects with many processes without replacing all of them. Interfaces and handoff mechanisms must be defined.

| Related Process | Potentially Overlapping Work | Boundary to Clarify |
|---|---|---|
| Business continuity | Maintaining essential operations, fallback plans | BCP coordinates continuity; incident response handles the event and cause |
| Disaster recovery | Restoring infrastructure, data, and services | DR focuses on restoration; incident governance manages decisions, impact, and coordination |
| Crisis management | Managing severe situations at the organizational level | Crisis management handles strategy, communications, and executive resources |
| Problem management | Analyzing root causes and preventing recurrence | Problem management typically tracks issues after immediate urgency is controlled |
| Change management | Controlling changes needed for containment or recovery | Emergency change governs technical changes; incident response coordinates the incident context |
| Privacy management | Assessing personal data impact and related obligations | Privacy process handles assessment and notification per roles and authority |
| Legal/compliance | Interpreting obligations, record preservation, and reporting | Legal/compliance advises and tracks obligations; incident lead coordinates handling |
| Fraud investigation | Investigating fraud or abuse | Investigation team handles specialized work; incident governance coordinates system impact and risk |
| Physical security | Protecting facilities, equipment, and personnel | Physical security manages the physical scene; incident governance links information impacts |
| Vendor management | Coordinating vendors and contractual obligations | Vendor management manages the relationship; incident response coordinates the specific incident |

An incident may trigger multiple processes simultaneously. An overall coordinator and leads for each specialized workstream must be designated, while maintaining linked IDs across records.

## 13. Out-of-Scope Cases and How to Handle Them

The scope must describe cases excluded from a specific incident mechanism without creating blind spots where important information is ignored.

Examples that may not require full incident response activation:

- Alerts verified as legitimate activity.
- Routine support requests with no signs of security or service impact.
- Minor errors resolved within standard operational processes without crossing incident thresholds.
- Vulnerabilities logged in vulnerability management with no signs of exploitation or impact; however, they still require tracking under policy.
- Events belonging to another entity's scope that do not affect the organization's assets or obligations.

However, transition criteria are required. An alert initially considered a false positive may need to be reopened if new evidence emerges. An operational error can become an incident if impact exceeds thresholds or degrades security controls.

"Vendor is solely responsible" should not be recorded as a reason to exclude an incident from scope when the organization's services or data are affected. The organization must still assess its own impact and obligations.

## 14. Criteria for Activation and Scope Expansion

Initial scope is often based on incomplete information. It is necessary to define which events require expanding the investigation, mobilizing additional teams, or escalating.

Indicators for expansion:

- Discovery of additional related accounts, devices, or systems.
- Signs of data access beyond the initial scope.
- Affected assets depending on other systems.
- Vendor or subcontractor confirming broader impact.
- Incident spreading to other legal entities, regions, or customers.
- Increasing severity or inability to contain as planned.
- Emergence of new notification or reporting obligations.
- Signs of impact on human safety, essential operations, or crisis conditions.
- New evidence altering initial assumptions.
- Containment measures creating secondary impacts on other services.

### Expansion Rules

When credible indicators appear, the incident lead must:

1. Record the evidence and rationale for expansion.
2. Identify newly involved assets, data, units, or stakeholders.
3. Assess severity and impact.
4. Mobilize corresponding owners and specialists.
5. Update plans, information recipients, and deadlines.
6. Link newly triggered records or processes.
7. Notify authorized management according to thresholds.

There is no need to wait for full proof before expanding the assessment if waiting could increase damage. However, suspected scope must be distinguished from confirmed scope, with information confidence clearly noted.

## 15. Authority and Responsibility Boundaries

Governance scope must answer who holds decision-making authority and the limits of each role.

| Role | Responsibility Within Scope |
|---|---|
| Board of Directors / appropriate committee | Oversees major incidents and risks exceeding limits per governance model |
| Executive leadership | Provides resources, strategic decisions, and approvals within authority |
| Incident commander / incident lead | Coordinates overall response, sets priorities, and maintains the situational picture |
| Incident manager | Manages process, records, status, meetings, and escalation |
| Security lead / SOC | Analyzes alerts, conducts technical investigation, and proposes security measures |
| Service owner | Assesses service impact, makes operational decisions within delegated scope |
| Data owner | Identifies data and impact, coordinates handling and data preservation |
| Privacy officer / legal | Advises on privacy, contractual, notification, and record preservation obligations |
| GRC / compliance | Tracks risks, obligations, evidence, and reporting |
| Communications | Prepares external communications per approval |
| Human resources | Handles employee-related issues and internal communication channels |
| Vendor management | Coordinates obligations and information from third parties |
| Technical / operations teams | Executes containment, changes, recovery, and verification |
| Internal audit | Conducts independent post-incident review per assigned scope |

The incident commander does not automatically hold authority to accept all risks, disclose all data, or determine all legal obligations. The authority matrix must specify which actions can be taken immediately, which require approval, and which require escalation.

## 16. Defining Information and Sharing Scope

Incident records may contain personal data, credentials, architecture diagrams, vulnerabilities, customer information, and legal documents. Not every participant needs access to all information.

Determine:

- Who can view the overall record?
- Who can view technical evidence or sensitive data?
- Who is authorized to share with vendors, customers, or external bodies?
- Which communication channels are approved?
- Is it necessary to separate investigation records, governance records, and communications records?
- How are record accesses and changes logged?
- What information must be anonymized, minimized, or restricted when reporting?

The principle of least privilege must apply without impeding responsible personnel from performing their duties. When evidence must be shared, define the purpose, minimum scope, basis, approver, and secure transmission channel.

Personal email, unapproved messaging tools, or public repositories should not be used to transfer sensitive incident evidence. Sharing must follow security, privacy, and records management policies.

## 17. Scope of Notification and Reporting Obligations

An incident may trigger notification obligations to customers, partners, competent authorities, data subjects, or insurers. Governance scope must define who is responsible for identifying and coordinating these obligations.

Questions to consider:

- Which legal or contractual obligations apply?
- Which event triggers the obligation?
- When does the clock start?
- Who verifies scope and impact level?
- Who prepares, reviews, and approves the content?
- Who are the recipients and what are the delivery channels?
- Are follow-up updates required?
- Where are transmission proofs and receipts stored?

Do not guess deadlines or legal thresholds. Verify sources, legal entities, jurisdictions, data processing roles, and specific clauses with legal or competent specialists.

Notifications may need to be made before investigation concludes. Governance scope must allow sending substantiated preliminary information and updating later, if aligned with applicable obligations. Verified obligations should not be delayed solely because full technical conclusions are not yet available.

## 18. Determining Severity and Prioritization by Impact

Scope must link to a severity classification method to coordinate resources consistently. An incident that is small in volume but affects critical accounts or data may require high priority.

Assessment dimensions:

- **Confidentiality:** has data been accessed or disclosed without authorization?
- **Integrity:** has data or configuration been altered, destroyed, or corrupted?
- **Availability:** has a service been disrupted or degraded?
- **Scope:** how many systems, users, customers, and legal entities may be affected?
- **Criticality:** is the asset or process critical?
- **Exploitability/continuation:** is the threat ongoing or spreading?
- **Obligations:** are there notification, reporting, or preservation obligations?
- **Recoverability:** can it be restored and verified within an acceptable timeframe?

A composite score should not mask a single severe factor. For example, a small number of affected records containing privileged credentials can create very high risk.

Severity must be updated as new information arrives. Records should preserve the initial level, changes, rationale, and approver to explain why priorities were adjusted.

## 19. Investigation Scope and Evidence Preservation

Investigations must define the questions to answer, timeframe, systems, data, and evidence sources. An overly broad scope can exhaust resources; an overly narrow one may miss signs of lateral movement.

An investigation plan should define:

- Hypotheses or investigation questions.
- Systems and assets to inspect.
- Timeframe to examine.
- Log sources, devices, data, and personnel to interview.
- Collectors, custodians, and analysts.
- Methods to preserve integrity and chain of custody.
- Access restrictions and sharing rules.
- Conditions for expanding or concluding the investigation.

### Evidence Preservation

Evidence may include logs, disk images, network captures, emails, tickets, configurations, vendor notices, and statements. Record the source, collection timestamp, collector, method, storage location, and transfers.

If litigation or formal investigation is possible, coordinate with legal and authorized personnel on preservation requirements. Do not delete or alter relevant data before determining preservation obligations.

Investigation scope may change with new findings. Each expansion must record the rationale, information source, and newly involved assets.

## 20. Incident Governance Scope Statement Template

A scope statement can be written following this structure and tailored to the organization:

~~~text
Scope Name:
Information Security and Operational Incident Governance Scope

Objective:
Intake, assess, coordinate, handle, recover, and learn from events
that may affect the organization's assets, data, services, or
obligations.

Applicable Entities:
Legal entities, units, employees, contractors, and vendors specified
in applicable policies and contracts.

Assets:
Applications, infrastructure, networks, data, devices, cloud platforms,
identities, supporting services, and related information assets.

Incident Types:
Information security, data/privacy, technology/operational,
third-party, and physical incidents affecting information assets.

Activities:
Preparation, intake, triage, assessment, coordination, containment,
eradication, recovery, notification, closure, and improvement.

Responsibilities:
Per the approved role matrix, authority limits, and escalation mechanisms.

Boundaries:
BCP, DR, crisis, privacy, legal, fraud, and vendor management processes
are linked via coordination mechanisms and record IDs.

Exclusions:
Excluded cases must have documented rationale, an approver, and an
appropriate handover contact.

Review:
Upon organizational, asset, service, or obligation changes, or after
major incidents and on an approved schedule.
~~~

This template is a reference framework, not a ready-made declaration. The organization must replace placeholders with actual legal entities, systems, services, roles, and rules.

## 21. Managing Assumptions, Limitations, and Unknowns

When an incident is newly detected, information may be missing or conflicting. The scope must distinguish:

- **Confirmed:** supported by evidence.
- **Suspected:** indicators exist, but insufficient basis to conclude.
- **Undetermined:** necessary information is not yet available.
- **Out of assessed scope:** not examined due to a specific decision or limitation.
- **Not applicable:** basis shows the component or obligation is unrelated.

Do not equate "not detected" with "not affected." If logs are incomplete or a vendor has not provided data, record the limitation and assess the impact of missing information.

Assumptions require a verifier and a re-check deadline. For example, a team might temporarily assume a test environment contains no real data, but must verify data inventories and flows before excluding that environment from investigation.

## 22. Scope Changes and Version Management

Scope may change when the organization expands services, merges, deploys new technology, changes vendors, or discovers gaps. Change management is needed so all teams use the same version.

An update process may include:

1. Propose the change and state the rationale.
2. Identify affected units, assets, data, and processes.
3. Assess impact on roles, authority, tools, and obligations.
4. Consult relevant owners.
5. Approve per the governance mechanism.
6. Update policies, inventories, diagrams, and guidelines.
7. Communicate and train affected teams.
8. Verify applicability and store the version.

During an active incident, the incident lead may need to expand handling scope immediately when credible indicators arise. Long-term policy updates can happen afterward, but expansion decisions within the incident record must be logged immediately.

## 23. Scope Coverage Metrics

Metrics help evaluate whether the scope is comprehensive and operational. Reference metrics include:

| Metric | Meaning |
|---|---|
| Percentage of critical assets with owners and incident contacts | Measures ability to identify accountable personnel |
| Percentage of critical services with mapped scenarios and dependencies | Measures understanding of technical/business scope |
| Percentage of critical vendors with clear incident contacts and obligations | Measures third-party coordination readiness |
| Percentage of incident types with trigger criteria | Measures classification clarity |
| Percentage of incidents reclassified after intake | May indicate unclear initial criteria or changing inputs |
| Time from detection to preliminary scope determination | Measures ability to form a situational picture |
| Number of incidents revealing off-inventory assets | Identifies asset management gaps |
| Percentage of records with traceable sources and evidence | Measures accountability |
| Number of scope expansions due to missed dependencies | Identifies mapping issues |
| Percentage of scope improvement actions completed on time | Measures improvement effectiveness |

Do not set a zero target for scope expansions. Good investigations uncover new impacts and expand promptly. Distinguish justified expansion due to new information from late expansion due to poor preparation or missed known assets.

## 24. Practical Example: Administrative Account Incident

An organization detects anomalous activity on a cloud platform administrative account. Initially, the alert involves only one account. Upon analysis, the team discovers the account has access to multiple tenants, data stores, and deployment tools.

### 24.1. Initial Scope

- Administrative account and login sessions.
- Cloud tenant where the alert originated.
- Authentication and administrative activity logs.
- Account owner and operations team.
- Directly potentially affected systems.

### 24.2. Expanded Scope

Upon determining the account has cross-tenant privileges, expand to:

- Related tenants and resources.
- Data stores and storage services.
- Deployment pipelines and secret stores.
- Service accounts or tokens potentially accessed.
- Logs, configurations, and changes during the investigation window.
- Managed support vendors if related permissions exist.
- Customer data and notification obligations that may be triggered.

### 24.3. Roles

The incident lead coordinates; SOC analyzes indicators; cloud operations revokes permissions per approval; service owners assess impact; legal and privacy verify obligations; GRC tracks risk and evidence; leadership is escalated to if impact exceeds thresholds.

### 24.4. Records to Capture

Records must separate confirmed affected resources, suspected resources, unexamined components, and rationale. If logs for one tenant are incomplete, that tenant cannot be concluded unaffected simply because no indicators were seen.

## 25. Practical Example: SaaS Vendor Incident

A SaaS vendor reports unauthorized access activity in their environment. The organization uses the service to store support tickets and some customer data.

Governance scope to examine:

- The organization's tenant and configuration on the SaaS service.
- Data types, fields, and attachments.
- Employee accounts, administrators, and API integrations.
- Access logs, data export history, and configuration changes.
- Relevant subcontractors and storage regions.
- Exposure window and affected customers/units.
- Contractual, notification obligations, and evidence request rights.
- Options to restrict access, export data, or transition services.

If the vendor has not confirmed whether the organization's data was accessed, the status must be recorded as under assessment, not unaffected. The organization should request information per contract, review its own logs, identify related data and accounts, assess risk, and update as new evidence emerges.

## 26. Common Pitfalls

**Scoping only by primary systems.** Data, copies, service accounts, subcontractors, and supporting systems may be overlooked.

**Treating every alert as an incident.** Triage and verification are needed to allocate resources appropriately.

**Waiting for full confirmation before expanding.** When credible indicators exist, expand assessment promptly and clearly mark suspected items.

**Excluding vendors from scope.** Third-party incidents can affect the organization's data, services, and obligations.

**Failing to distinguish incident response from BCP, DR, and crisis management.** Processes can run in parallel; clear coordinators and boundaries are required.

**Failing to define authority.** Response teams may hesitate to act or make decisions beyond their authority.

**Equating undetected with unaffected.** Missing logs or vendor data is a limitation that must be recorded.

**Failing to manage sensitive information.** Over-sharing records can create an additional incident.

**Failing to update scope when assets or services change.** Outdated policies and inventories may fail to reflect reality.

**Failing to document exclusion rationale.** Future reviewers cannot tell why an asset or obligation was omitted from assessment.

## 27. Scenario Exercise

An enterprise uses a cloud platform to run a customer portal. The platform integrates with an internal identity system, an email delivery service, a payment gateway, and an operations support vendor. SOC detects a service account generating numerous anomalous API requests. Initially, it is unclear whether this activity is an integration bug or unauthorized access.

Current information:

- The service account has read permissions to customer data.
- Some API tokens are stored in the deployment pipeline.
- The support vendor has scheduled remote access.
- API gateway logs are complete, but logs from a secondary service have not synced yet.
- It has not been determined whether data was exported externally.

### Tasks

1. Identify events, alerts, and conditions that could constitute an incident.
2. Establish the initial scope covering assets, data, systems, units, and third parties.
3. Identify dependencies to include in an expanded scope.
4. Distinguish confirmed, suspected, and undetermined elements.
5. Determine roles and authorities to activate.
6. List related processes that may run concurrently.
7. Identify notification or reporting obligations to check.
8. Propose evidence to preserve and sharing restrictions.
9. Define conditions for scope expansion or escalation.
10. Propose criteria for closing the incident and monitoring residual risk.

### Analysis Hints

The initial scope should include the service account, API gateway, readable customer data, related tokens, deployment pipeline, identity system, and logs. Because the account can access customer data, both confidentiality and potential data export must be assessed.

The support vendor and secondary services must be included in the assessment due to access rights or dependency relationships. Missing logs do not prove absence of activity; record the limitation, request data from relevant sources, and evaluate preservation options.

The incident lead coordinates; SOC and cloud operations investigate; the data owner assesses data types; legal/privacy verifies obligations; the vendor owner coordinates with the vendor; leadership is escalated to if severity or obligations exceed thresholds. Emergency change may be triggered if tokens need revocation or permissions restricted immediately, while maintaining a separate incident record.

The incident should only be closed when scope has been assessed appropriately, anomalous activity is controlled, data impact is determined or limitations documented, obligations are handled, evidence is preserved, and residual risk has an owner.

## 28. Self-Check

**Question 1.** What does incident governance scope define?

- A. Only the name of the alerted system.
- B. Incident types, assets, data, units, third parties, activities, responsibilities, and governance boundaries.
- C. Only the SOC on-call roster.
- D. Only service recovery time.

Answer: **B**. Scope must cover boundaries, responsibilities, authority, and coordination conditions.

**Question 2.** Does an alert automatically become an incident?

Answer: **No**. Reliability, impact indicators, and activation criteria must be evaluated. However, the alert must be processed through intake and triage.

**Question 3.** Why must subcontractors be considered in scope?

Suggested answer: Subcontractors may store data, operate components, or hold access rights. An incident at their end can affect the organization's assets and obligations.

**Question 4.** If logs from a secondary system are unavailable, can we conclude that system is unaffected?

Answer: **No**. This is an evidence limitation. Record its status as undetermined, seek alternative sources, and assess the risk of missing information.

**Question 5.** Does incident response replace BCP and DR?

Answer: **No**. Incident response coordinates handling the event; BCP maintains operations and DR restores technology. Processes can coordinate in the same situation.

**Question 6.** When should scope be expanded?

Suggested answer: When credible indicators arise of other affected assets, data, units, regions, or vendors; when severity increases or new obligations are triggered.

**Question 7.** Why must confirmed, suspected, and undetermined items be distinguished?

Suggested answer: So decision-makers understand information reliability, avoid over-concluding, and identify what requires further investigation.

**Question 8.** When should an incident scope record be updated?

Suggested answer: When new evidence emerges, severity changes, affected assets or stakeholders expand, new obligations are triggered, or the organization changes services, assets, and operating models.

---

Incident governance scope helps an organization know which events require handling, which assets and stakeholders must be examined, who holds coordination authority, and when to expand or escalate. When scope is risk-based and linked to asset inventories, obligations, processes, and evidence, the organization can respond consistently, avoid missing impacts, and clearly account for what has been confirmed as well as remaining limitations.
