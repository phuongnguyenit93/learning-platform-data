# Control dependency

Control dependency is a relationship in which one control requires one or more other controls, components, services, data, personnel, or processes to be designed, implemented, operated, monitored, or to produce evidence. When a dependent component is unavailable or loses effectiveness, the control relying on it may degrade or fail as well.

In the **SECURITY_GOVERNANCE_RISK** module, understanding control dependency helps an organization evaluate control effectiveness across the entire operational chain rather than viewing each control in isolation. A control can be well-designed yet still fail to meet its objective if it depends on a failing identity service, incomplete log sources, stale asset data, an inactive approval workflow, or a single staff team.

The goal of dependency analysis is to identify critical relationships, understand the consequences when a link fails, pinpoint common points of failure, and design ways to sustain effectiveness. Results must be linked to the risk register, control register, system architecture, owners, and operational evidence.

## 1. Why manage control dependencies?

Information security controls rarely operate independently. An access review process needs an accurate account list, manager data, a request management system, approvers, and a revocation process. If one component in the chain stops working, the review may fail to detect or remove excess privileges.

For example, an organization deploys a SIEM to detect anomalous logins. The SIEM needs log sources from identity systems, servers, and applications; time synchronization; detection rules; on-call analysts to handle alerts; and an investigation procedure. If logs are not forwarded, system clocks drift, alerts have no handler, or the procedure lacks authority to lock accounts, the detection and response objective will not be met.

Control dependency analysis helps to:

- Identify controls that cannot operate without supporting components.
- Detect single points of failure and shared dependencies.
- Assess cascading impacts when a control or service fails.
- Avoid evaluating effectiveness based on isolated documents or configurations.
- Identify which controls need redundancy, independent monitoring, or fallback procedures.
- Prioritize testing based on dependency impact.
- Improve accountability during audits or risk assessments.

Without managing dependencies, an organization may overestimate the effectiveness of multiple controls simultaneously because all rely on an unverified component.

## 2. Distinguishing control dependency from related relationships

Not every link between two controls is a dependency. Identify the nature of the relationship to choose the right management approach.

| Relationship | Meaning | Example |
|---|---|---|
| Dependency | Control A needs B to meet its objective or operate | Access review needs an accurate account list |
| Shared dependency | Multiple controls rely on the same component | MFA, SSO, and privilege revocation all rely on the identity service |
| Prerequisite | One activity must finish before another | Asset inventory before vulnerability scanning |
| Complementary control | Two controls support each other without one strictly needing the other to operate | Network segmentation and traffic monitoring |
| Compensating control | Alternative measure compensating an objective when the standard control cannot yet be met | Jump server with MFA instead of direct MFA on legacy servers |
| Inherited control | System or unit relies on a control provided by a platform or another unit | Application inherits data center physical protection from the provider |
| Correlation | Two controls or outcomes vary together due to a common cause | Multiple tools degrade together when the identity service fails |

A complementary relationship is not necessarily a dependency. For example, EDR and network segmentation both reduce lateral movement, yet each measure can still operate if the other stops. By contrast, a log-based detective control cannot work properly if the log source stops sending data.

## 3. Types of dependencies between controls

Dependencies can be categorized by the type of component a control relies upon.

| Dependency type | Description | Example |
|---|---|---|
| Technology/infrastructure | Needs systems, networks, servers, platforms, or devices | Firewall needs power, management network, and controller |
| Identity and access | Needs authentication services, accounts, keys, or privileges | Access approval workflow needs SSO and MFA |
| Data | Needs accurate, complete, and up-to-date data | Access review needs CMDB and HR rosters |
| Logging and monitoring | Needs logs, time sync, rules, and alerting systems | SIEM needs logs from applications and servers |
| Process | Needs procedures, approvals, handovers, and handling workflows | Privilege revocation needs offboarding process |
| Personnel and skills | Needs capable people, on-call schedules, and backups | SOC needs alert analysts |
| Vendor | Needs external services, support, data, or commitments | Vulnerability scanning service needs SaaS platform |
| Physical and environmental | Needs sites, power, physical access controls, or equipment | Surveillance cameras need power and storage |
| Governance and authority | Needs policies, appetite, approvers, or escalation mechanisms | Exceptions need authorized approvers |

A single control can have multiple dependency types. For instance, a patch management control needs asset data, scanning tools, patch repositories, change windows, approvers, and operations teams.

## 4. Direct versus indirect dependencies

A direct dependency is a component a control uses immediately to perform its activity. An indirect dependency is a component sitting behind one or more intermediary layers that still affects the outcome.

For example, an access approval workflow may depend directly on a request management system. That system in turn depends on an identity service, database, network, and email service. If the identity service fails, approvers cannot sign in; if email fails, notifications may not reach handlers.

When mapping, track both types:

- Components directly called or used by the control.
- Underlying platform services and data sources supporting those components.
- Vendors or subcontractors operating the services.
- Personnel and procedures needed to maintain or recover them.
- Administrative privileges and authentication mechanisms of each component.

Listing only direct components can miss common points of failure buried deeper in the architecture or supply chain.

## 5. Serial and parallel dependency relationships

Examine how components work together to determine whether a control can keep operating when one component fails.

**Serial dependency:** components must operate in sequence. If an essential link fails, the overall function may fail to meet its objective.

Example: log source → collector → SIEM → alert rule → analyst → response process.

**Parallel dependency:** multiple components or alternative paths exist, potentially allowing operation to continue if one fails. However, verify that redundant options are truly independent and switchable.

Example: two independent monitoring sources or two separately protected administrative access paths.

Do not assume having two components equates to redundancy. If both share the same power supply, administrative account, network, vendor, or configuration store, a common fault can still bring both down.

## 6. Shared controls and inherited controls

A **shared control** is provided across multiple systems, units, or services. An **inherited control** is a control that a system or unit relies upon as operated by a platform, parent organization, or vendor.

For example, a cloud provider may operate physical security and power controls for many customers. Applications deployed on that platform can inherit part of those controls. However, the application remains responsible for configurations, access rights, data, logs, and control layers within its own scope.

When relying on shared or inherited controls, record:

- Providing unit or party.
- Objective and scope of the provided control.
- Receiving system or unit.
- Responsibilities of provider and consumer.
- Assurance evidence and validity period.
- Conditions, limitations, and remaining responsibilities.
- Notification method when the control changes or fails.

Do not treat a vendor's certificate or assurance report as proof that all organizational controls are satisfied. Reconcile service scope, reporting period, exceptions, and customer-side responsibilities.

## 7. Defining control objectives and boundaries

Before analyzing dependencies, establish which objective the control protects. A single control name may encompass multiple activities and objectives.

For example, “access management” can include:

- Verifying requester identity.
- Checking business need.
- Approving access.
- Provisioning access on systems.
- Periodic access reviews.
- Revoking access on role change or offboarding.
- Monitoring privileged activity.

Each activity may have different dependencies. Approving access needs managers and role info; provisioning needs IAM; reviews need account and entitlement lists; revocation needs HR data and handover procedures.

Define the control's boundaries, inputs, outputs, frequency, owner, and effectiveness criteria. This prevents attributing the entire effectiveness of a complex process to a single tool or operations group.

## 8. Mapping control dependencies

A dependency map describes which control needs which components, how critical the relationship is, and what happens when a component stops working.

A minimum map should include:

| Field | Meaning |
|---|---|
| Control ID | ID of the control being analyzed |
| Dependent component | Component the control relies upon |
| Dependency type | Technology, data, personnel, process, vendor, etc. |
| Relationship | Serial, parallel, shared, inherited, etc. |
| Criticality | Importance level of the dependency |
| Failure scenario | How the dependency could fail |
| Impact | Effect on the control objective |
| Fallback | Alternative option upon failure |
| Owner | Component owner and control owner |
| Evidence | Evidence of relationship and effectiveness |
| Review date | Most recent verification date |

Directed diagrams can be used to represent this. Arrows must follow a clear convention, such as pointing from the control to the component it needs. Avoid diagrams that merely depict architecture without showing the control objective and failure consequences.

~~~mermaid
flowchart TD
    A[Anomalous login detection control] --> B[Log sources]
    A --> C[Detection rules]
    A --> D[SOC analysts]
    B --> E[Identity service]
    B --> F[Servers and applications]
    C --> G[Configuration and use-case repository]
    D --> H[Response procedure]
    H --> I[Account lockout privilege]
    I --> E
~~~

The diagram shows the detective control depends on log sources, rules, analysts, and response procedures. If alerts are generated yet analysts lack privileges or the lockout procedure fails, the objective of reducing exposure time is still missed.

## 9. Assessing dependency criticality

Not all dependencies are equally important. Determine how severely component failure degrades the control objective.

Evaluate using factors such as:

- Essentiality to control execution.
- Availability of alternative components.
- Duration the control can operate while the dependency is disrupted.
- Scope of affected assets and processes.
- Extent to which other controls depend on the same component.
- Detectability of failures in the dependent component.
- Recovery time and complexity.
- Independence of fallback options.
- Consequences for risks, obligations, and operations.

For example, email may serve as the notification channel for an approval workflow. If email goes down, requests can still be processed via the work management portal. Here, email has an alternative path. But if the approval system sends notifications only via email with no queue or inspection UI, that dependency can become critical.

## 10. Single points of failure and common-cause failures

A single point of failure (SPOF) is a component whose failure eliminates an important function because no sufficiently effective alternative exists.

A common-cause failure occurs when a single cause makes multiple components or controls fail simultaneously.

Examples:

- Multiple authentication controls relying on a single identity service.
- Two monitoring systems routing alerts through a single channel.
- Backups and production data both subject to deletion by the same account.
- Two redundant network paths passing through one device or physical route.
- Multiple controls using the same unmaintained asset inventory.

An SPOF is usually an irreplaceable individual component; common-cause failure emphasizes a shared cause impacting multiple components. A single component can be both an SPOF and a common-cause failure point.

When identified, determine acceptability, backup options, failure detection methods, and accountable owners. Do not assume every SPOF must be eliminated; some may remain due to cost or architecture, provided they are assessed, approved, and appropriately monitored.

## 11. Cascading impact analysis

When a dependency fails, impacts can propagate from an underlying component to multiple controls and onward to assets and business processes.

Example:

1. The identity service goes down.
2. SOC analysts cannot sign in to the SIEM.
3. Alerts are still generated but go unhandled in time.
4. Account lockout and device isolation workflows slow down.
5. An attacker gains additional access time.
6. Multiple systems and datasets may be impacted.

Analysis must determine:

- Initiating component and failure condition.
- Directly impacted controls.
- Downstream dependent controls.
- Time before detection and fallback activation.
- Scope of increased risk.
- Consequences for assets, processes, and obligations.
- Points where propagation can be stopped or limited.

Do not stop at describing technical chains. Translate findings into consequences for control objectives and organizational risks.

## 12. Circular dependencies and hard-to-observe relationships

Some dependencies form loops, where one control or service needs a second to operate, while the second needs the first.

For example, an administrative account recovery workflow needs email for verification; email uses the very identity platform experiencing the outage. Without an independent verification path, the organization may be unable to recover administrative access when needed.

Other circular dependency patterns:

- SIEM recovery needs the key management system, while key management needs the SIEM to grant access.
- Incident response needs the ticketing platform, while ticketing needs the disrupted network or identity service.
- Configuration backups need an admin account, which can only be restored from the failing system.

Identify emergency activities that may need to operate when normal systems are unavailable. Emergency procedures should have independent yet tightly protected access, verification, approval, and logging mechanisms.

## 13. Assessing data dependencies

Many controls rely on data to determine scope, make decisions, or substantiate effectiveness. Missing, inaccurate, or stale data can cause controls to fail without an obvious technical error.

Examples:

- Access reviews based on an incomplete account list.
- Patch management based on a CMDB missing servers.
- Data classification based on inaccurate labels.
- Vendor checks based on an outdated contract list.
- Exception tracking based on unmaintained expiration dates.

Verify:

- Is the data source reliable and governed?
- Is data complete in scope, accurate, and current?
- Is it reconciled against independent sources?
- Who is accountable for data quality?
- Are missing or anomalous data detected?
- When data is unavailable, does the control have an alternative?

An automated control may succeed technically yet yield wrong outcomes if input data is incomplete. Therefore, data quality is part of control effectiveness.

## 14. Dependencies on personnel and capability

Controls can rely on people with specialized skills or authority. If only one person can execute, approve, or recover, their absence can halt the control.

Consider:

- Are qualified backups available?
- Is operational documentation complete and current?
- Is access provisioned per individual?
- Are segregation of duties and peer checks in place?
- Do on-call schedules meet required response times?
- Is knowledge concentrated in a vendor or single individual?
- Are drills conducted when key personnel are unavailable?

Dependency-reduction measures include cross-training, documentation, handover plans, task rotation, backups, and escalation workflows. Never solve this via shared accounts or sharing credentials, as that undermines individual accountability.

## 15. Dependencies on vendors and external services

A control may be delivered by a vendor or require external services to function. For instance, a SaaS vulnerability scanner requires cloud services, credentials, network connectivity, and technical support.

Consider:

- Service scope and components the vendor is responsible for.
- SLAs, support hours, and recovery commitments.
- Subcontractors and underlying platforms.
- Incident and service-change notification methods.
- Data exportability and vendor transition capability.
- Control evidence, assurance reports, and exceptions.
- Reliance on geographic regions or shared infrastructure.
- Ability to sustain controls when the vendor is unavailable.

Do not treat outsourcing as transferring total control accountability. The organization must still define its own responsibilities, monitoring methods, and plans when services fail to meet expectations.

## 16. Verifying dependencies and control effectiveness

Dependency maps must be verified against actual evidence. Design diagrams or vendor documents are only one input.

Verification methods:

- Interviewing control owners and operations teams.
- Reconciling architecture against actual configurations and connection flows.
- Inspecting asset lists, accounts, log sources, and integrated services.
- Reviewing contracts, SLAs, and vendor responsibility matrices.
- Checking logs, alerts, and handling procedures.
- Testing when a dependent component is disrupted in a controlled environment.
- Drilling fallback and recovery procedures.
- Sampling control executions during the period.

Distinguish three dimensions:

1. **Design:** are dependencies identified and addressed in the control design?
2. **Implementation:** are backup options and monitoring mechanisms applied across the right scope?
3. **Operation:** when a dependency fails or degrades, does the control continue meeting its objective or switch properly to the fallback?

Testing only while components operate normally provides no evidence of fault tolerance. Test under approved, appropriate failure scenarios.

## 17. Designing to reduce dangerous dependencies

Not every dependency must be eliminated. Some dependencies are necessary and sensible. The goal is to reduce dependencies that create unacceptable risk or lack handling plans.

Design principles:

- Avoid having multiple critical controls depend on a single component if consequences are unacceptable.
- Separate administrative privileges and authentication mechanisms for critical components.
- Maintain independent log sources or monitoring paths where appropriate.
- Maintain manual or offline procedures for emergency operations.
- Protect configuration data and backups from the same deletion privileges.
- Maintain alternatives for critical vendors or services.
- Document procedures and train backups.
- Design graceful degradation when supporting components are unavailable.
- Monitor dependency health and alert before controls lose effectiveness.

Diversification is not always better. Multiple platforms can increase complexity, cost, misconfigurations, and attack surface. Weigh dependency-reduction benefits against new risks introduced by a multi-platform design.

## 18. Designing fallbacks and degraded modes

A fallback plan must specify how the control operates when a key dependency is unavailable.

A plan may include:

- Switching to a tested redundant component.
- Using an alternative data source or monitoring channel.
- Switching to a bounded, logged manual procedure.
- Temporarily reducing functionality or restricting access scope.
- Activating emergency accounts under dedicated controls.
- Increasing manual check or monitoring frequency during disruption.
- Pausing high-risk activities if protection objectives cannot be maintained.

Define activation criteria, decision authority, usage duration, evidence to retain, and return-to-normal procedures. Manual fallbacks must not become unbounded control bypass paths.

If a control cannot continue operating safely when a dependency fails, clearly define stop conditions or obtain risk acceptance per authority.

## 19. Dependency controls in identity architecture

Identity services are often a shared dependency for multiple controls: user authentication, privilege management, access approvals, session monitoring, and privilege revocation.

An identity incident can cause two types of consequences:

- Loss of availability: legitimate users cannot access services or operations teams cannot perform tasks.
- Loss of access control: administrative accounts are compromised or authentication policies are altered.

Measures to consider:

- Separate identity platform admin accounts from daily-use accounts.
- Protect emergency accounts with approval, monitoring, and post-use review.
- Limit administrative privileges by scope and task.
- Maintain a privilege revocation procedure when the primary identity service fails.
- Maintain independent log sources or verification mechanisms.
- Test service outage scenarios and administrative access recovery.
- Control configuration changes and trust relationships between systems.

Check whether applications depend on the same tenant, domain, vendor, or identity sync mechanism. Multiple distinct applications do not equate to independent control domains.

## 20. Dependency controls in monitoring and response

Security monitoring is a control chain with many dependencies. The chain may comprise event sources, collection, transport, storage, analysis, alerting, handlers, and response procedures.

If a log source drops, the SIEM may still appear healthy while losing visibility into that system. If alerts fire without on-call staff or authority to act, detection capability fails to translate into response capability.

Define:

- Critical log sources and coverage levels.
- Mechanisms to detect when a log source stops sending.
- Time synchronization and log integrity.
- Alert rules and periodic testing.
- On-call schedules, backups, and response times.
- Authority to isolate, lock accounts, or block connections.
- Alternative communication channels when primary platforms fail.
- Investigation and evidence preservation procedures.

A strong monitoring control also detects loss of its own monitoring capability. If the system cannot report that a log source went silent, blind spots can persist unnoticed.

## 21. Dependency controls in backup and recovery

Backups have value only when data can be restored under required conditions. This process depends on source data, backup schedules, accounts, encryption keys, storage infrastructure, recovery software, documentation, and personnel.

Questions to verify:

- Are backups independent from the production environment?
- Are backup admin accounts segregated?
- Are encryption keys accessible if the primary system fails?
- Are data and configurations needed for recovery complete?
- Does the recovery system share the same vendor or fault zone?
- Can operators execute recovery when the primary identity service is unavailable?
- Have end-to-end restores been tested and actual RTO/RPO measured?

For example, backups complete successfully, yet decryption keys reside solely in the production key management system. If production is compromised or down, the organization may be unable to decrypt copies. Key and access dependencies must be included in the recovery map.

## 22. Managing dependencies in the control supply chain

A control can depend on multiple distinct vendors. For example, an outsourced monitoring service uses a cloud platform, a subcontractor storing logs, and an external identity service. Failure at any link can degrade control outcomes.

Organizations must:

- Identify vendors and the functions they provide.
- Record critical subcontractors where possible.
- Assess shared dependencies across multiple vendors.
- Define responsibilities and handoff points in contracts.
- Specify incident and service-change notifications.
- Require operational evidence and appropriate assurance reports.
- Test data export, transition, and continuity of monitoring.
- Assess replaceability or service termination feasibility.

Do not assess only direct vendors. If multiple vendors rely on the same underlying platform, the organization may still face a common point of failure.

## 23. Quantifying and ranking dependency criticality

Organizations can use qualitative or semi-quantitative scales to prioritize dependencies. Avoid fabricating precise-looking scores when data is insufficient.

An illustrative scale:

| Level | Description | Indicators |
|---|---|---|
| 1 – Low | Low-importance dependency, easy to replace | Tested alternative exists, limited impact |
| 2 – Medium-low | Has impact but sustainable short-term | Recovery or switchover relatively simple |
| 3 – Medium | Control degrades significantly if dependency fails | Limited alternatives or requires coordination |
| 4 – High | Multiple critical controls or services impacted | Hard to replace, long recovery time |
| 5 – Critical | Dependency is a common point of failure; failure loses multiple control objectives | No sufficiently effective independent option |

Priority scores can be built from importance, impact scope, replaceability, and recovery time. If using a formula, define scales, weights, and thresholds; never add arbitrary points.

A dependency can carry high criticality despite low failure probability if failure consequences are severe. Evaluate likelihood and impact together, alongside mandatory requirements.

## 24. Testing control fault tolerance

Testing verifies whether a control continues achieving its objective when a key dependency suffers an incident. Tests must be planned, approved, and conducted within safe boundaries.

Test types:

- Disable or isolate a log source in a test environment to verify source-loss alerts.
- Simulate identity service unavailability to test emergency procedures.
- Check fallback access paths and privilege revocation capabilities.
- Test data recovery when primary management systems are unavailable.
- Drill vendor non-response within SLA timeframes.
- Test manual procedures when ticketing or email platforms fail.
- Test failover to redundant components and failback.

Results must document objective, scope, conditions, executor, expected outcome, actual outcome, discovered issues, and corrective actions. Do not run disruptive tests on production systems without approval and appropriate safeguards.

## 25. Change management impacting dependencies

Dependencies can shift when the organization upgrades systems, switches vendors, consolidates platforms, changes personnel, or adjusts processes.

For every significant change, review:

- Which controls use the modified component?
- Are new dependencies created?
- Are old dependencies removed or replaced?
- Do privileges, data, logs, and processes change?
- Do backup controls remain independent?
- Do evidence and metrics need updating?
- Is re-testing needed before closing the change?

Dependency maps should be updated alongside architecture records and the control register. Do not wait for annual reviews if a change substantially alters how controls operate.

## 26. Monitoring dependency health

Organizations should monitor the health of critical dependencies, not just the status of primary controls.

Metrics may include:

| Metric | Meaning |
|---|---|
| Dependency availability | Availability rate of the dependent service |
| Data freshness | Currency of input data |
| Log source coverage | Percentage of log sources sending data as required |
| Dependency failure count | Number of times a dependency failed or degraded |
| Mean time to detect dependency failure | Time to detect an inactive dependency |
| Fallback success rate | Rate of successful fallback activations |
| Recovery time | Time to restore the dependency |
| Critical single points | Number of unaddressed single points of failure |
| Overdue dependency reviews | Number of critical dependencies not reviewed on schedule |
| Evidence completeness | Completeness of evidence on dependencies and controls |

Each metric needs a definition, data source, owner, frequency, threshold, and action upon breach. High availability alone does not prove a dependency is safe without testing backups and rare high-severity failures.

## 27. Linking control dependencies to risk and control registers

Dependencies should be managed via structured references rather than free-text notes alone.

A dependency record may include:

~~~yaml
dependency_id: DEP-000128
control_id: CTL-000208
dependent_component_id: SVC-000014
dependency_type: identity
relationship: critical
description: Access review process requires identity service to authenticate reviewers
failure_scenario: Identity service unavailable prevents reviewers from accessing the tool
impact: Access review and privilege revocation are delayed
fallback: Approved emergency process with independent logging
dependency_owner: identity_service_owner
control_owner: access_review_owner
review_date: 2026-12-03
~~~

This is an illustrative example, not a mandatory schema. Organizations must standardize IDs, allowed values, relationships, and update permissions.

Useful linkages:

- Control ID ↔ Dependency ID.
- Dependency ID ↔ Service/Asset ID.
- Control ID ↔ Risk ID.
- Dependency ID ↔ Vendor ID.
- Control ID ↔ Evidence ID.
- Dependency ID ↔ Incident ID.
- Treatment action ↔ Dependency ID.

Linkages enable tracing which risks rise when a dependency fails and which controls require testing after an incident.

## 28. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Control owner | Defines objective, dependencies, and control effectiveness |
| Dependency owner | Manages the dependent service or component |
| Asset/System owner | Provides architecture, scope, and operational information |
| Service owner | Tracks SLAs, availability, and recoverability |
| Vendor owner/procurement | Manages contracts and vendor dependencies |
| Risk owner | Assesses risk impact and decides treatment |
| Information security | Advises on control architecture, assesses common failure points, and monitors |
| Business continuity/IT operations | Builds fallback plans, recovery, and conducts drills |
| Risk management | Aggregates critical dependencies, thresholds, and reporting |
| Internal audit | Independently evaluates map quality and evidence |

A dependency may have a different service owner than the control owner. Clearly define who maintains the component, who assesses impact, and who decides when the control cannot meet its objective.

## 29. Practical example: dependencies of an access review control

An organization runs quarterly access reviews for its CRM system. The objective is to confirm users retain only needed privileges and revoke excess ones.

**Primary control:** business owners review user lists, roles, and privileges; managers approve; IAM executes changes.

**Dependencies:**

- Employee rosters and employment status from HR.
- Account and entitlement catalogs from CRM/IAM.
- Role management and business owner metadata.
- Workflow system to route and record approvals.
- Identity service for reviewers to sign in.
- IAM team to execute privilege revocation.
- Logs to prove actions completed.

**Failure scenario:** HR data fails to update terminated employees. Consequently, the review list omits accounts needing revocation. The workflow completes on schedule yet the output is incomplete, leaving former accounts active.

**Remediation measures:**

1. Reconcile HR data against independent account inventories.
2. Alert when an account lacks an employee ID or valid status.
3. Assign an owner responsible for updating source data.
4. Sample accounts after each review cycle.
5. Track reconciliation rates and privilege revocation times.
6. Maintain an emergency process to lock accounts upon detecting terminated staff.

This example shows a control can complete procedurally yet remain ineffective if input data is unreliable.

## 30. Practical example: dependencies of a security monitoring control

A SOC uses a SIEM to detect anomalous logins and alert on suspicious behavior.

**Dependency chain:** log sources → collectors → transport → storage → analytics rules → alerts → SOC analysts → response procedures → action privileges.

**Scenario:** logs from the identity service stop forwarding, yet the SIEM does not detect source loss. The SOC still sees an active dashboard, unaware of anomalous login events.

**Impact:** prolonged monitoring blind spot; compromised accounts can remain in use; detection and response times increase.

**Measures:**

- Configure heartbeat alerts for each critical log source.
- Monitor latency, event counts, and completeness.
- Maintain independent monitoring of pipeline health.
- Drill log-source loss and verify alerting.
- Define handling procedures when a log source goes down.
- Periodically verify SIEM platform privileges and access.

Test results must demonstrate not only that the SIEM ingests logs, but also that it detects log loss and alerts are handled on time.

## 31. Control dependency management process

A practical process can be implemented as follows:

1. Identify the control and target objective.
2. Identify required inputs, outputs, components, data, personnel, and services.
3. Classify dependencies as direct, indirect, shared, inherited, serial, or parallel.
4. Map dependencies and identify owners for each.
5. Assess criticality, replaceability, and recovery time.
6. Build failure, common-cause, and cascading-impact scenarios.
7. Define backup controls, degraded modes, or stop conditions.
8. Test fault tolerance and gather evidence.
9. Record residual risk, thresholds, and treatment actions.
10. Monitor dependency health and update upon changes.

~~~mermaid
flowchart TD
    A[Identify control and objective] --> B[List dependent components]
    B --> C[Classify and map]
    C --> D[Assess criticality and common failure points]
    D --> E[Build failure scenarios]
    E --> F[Design fallback or degraded mode]
    F --> G[Test and verify evidence]
    G --> H{Control still meets objective?}
    H -->|Yes| I[Monitor dependency health]
    H -->|No| J[Add controls or change architecture]
    J --> F
    I --> K[Review upon change or incident]
    K --> B
~~~

This process should involve business, control, system, and vendor owners. If the objective cannot be sustained when a dependency fails, clearly document the risk level and submit for authorized decision.

## 32. Common mistakes

- Listing only tools without defining control objectives.
- Confusing complementary controls with mandatory dependencies.
- Recording only direct dependencies while ignoring underlying services.
- Treating two redundant components as independent despite sharing a fault source.
- Failing to evaluate input data quality.
- Overlooking personnel, process, and authority dependencies.
- Treating vendor certificates as sufficient evidence for all inherited controls.
- Failing to check whether log sources drop or stop sending.
- Failing to test fallback options when dependencies fail.
- Missing circular dependencies in emergency procedures.
- Failing to update maps after architecture or vendor changes.
- Evaluating controls individually without analyzing cascading impacts.
- Lacking owners and escalation thresholds for critical dependencies.
- Treating normal component operation as proof of control fault tolerance.

## 33. Control dependency self-review checklist

| Question | Required evidence or action |
|---|---|
| Are the control objective and boundaries clear? | Description of objective, inputs, outputs, and scope |
| Have direct and indirect dependencies been identified? | Architecture, data, process, and vendor maps |
| Have dependency relationships been classified? | Dependency type and relationship type |
| Are there shared dependencies or single points of failure? | Relationship diagram and common-cause scenarios |
| Is input data quality verified? | Source, completeness, accuracy, and freshness |
| Are personnel and authority dependencies clear? | Role matrix, on-call schedules, and backups |
| Are vendor dependencies managed? | Contracts, SLAs, subcontractors, and evidence |
| Are fallback plans or degraded modes defined? | Runbooks, activation criteria, and decision authority |
| Are backup options genuinely independent? | Test results and shared-dependency analysis |
| Has failure of the dependency been tested? | Plan, results, and corrective actions |
| Are metrics tracking dependency health? | Data sources, thresholds, and alerts |
| Are owners and escalation paths clear? | Control owner, dependency owner, and risk owner |
| Is the map updated after changes? | Change history, verification date, and approval |
| Is residual risk documented? | Assessment, decision, and treatment plan |

## 34. Learning outcome self-check

Upon completing this lesson, learners should be able to:

1. Explain control dependency and distinguish it from complementary, inherited, compensating, and correlated controls.
2. Identify dependencies across technology, identity, data, processes, personnel, vendors, and environment.
3. Distinguish direct, indirect, serial, parallel, and shared dependencies.
4. Map dependencies across controls, services, and supporting components.
5. Identify single points of failure, common causes, circular dependencies, and cascading impacts.
6. Evaluate data quality and effectiveness of dependent components.
7. Design fallback options, degraded modes, and stop conditions.
8. Verify effectiveness through testing, logs, and operational evidence.
9. Link dependencies to the risk register, control register, and owners.
10. Monitor metrics and update maps upon changes.

Control dependency shows that a control's effectiveness relies on the entire supporting network behind it. When an organization identifies direct and indirect relationships, checks common failure points, tests fallback options, and assigns clear owners, it can evaluate real control effectiveness and reduce the risk of multiple protective layers failing from a single cause.
