# Change risk

Change is a regular part of an organization's operations: deploying new systems, upgrading platforms, modifying configurations, changing access permissions, migrating data, adjusting processes, replacing vendors, or updating policies. Change can increase efficiency, reduce risk, and meet business needs, but it can also introduce vulnerabilities, service disruptions, data loss, obligation breaches, or weaken active controls.

**Change risk** is the likelihood that a proposed, approved, deployed, or operated change creates unintended consequences for the organization's objectives, assets, services, people, data, obligations, or control capabilities. Change risk management is the process of identifying, assessing, treating, approving, monitoring, and reviewing risk throughout the change lifecycle.

In SECURITY_GOVERNANCE_RISK, change risk connects change governance with information security risk management. Every change that affects systems, data, vendors, controls, or obligations must be reviewed according to its level of impact. The organization needs to understand what can go wrong, who is accountable, what measures must be in place before deployment, how to detect incidents, and how to recover when a change fails to achieve its intended result.

## 1. What is change risk?

Change risk arises when the current state of the organization is altered. A change may involve technology, configuration, process, organization, personnel, vendor, data, location, or operating model. Risk lies not only in the content of the change itself, but also in how the change is planned, tested, approved, deployed, and handed over.

Examples:

- Upgrading an IAM system may cause authentication failures or unintended privilege expansion.
- Changing firewall rules may disrupt services or open unnecessary ports.
- Migrating data to the cloud may create risks regarding storage location, access permissions, and vendor responsibilities.
- Changing an incident response process may delay escalation or notification.
- Replacing a service vendor may result in loss of traceability over data or evidence.
- Workforce restructuring may leave behind stale accounts or cause loss of control owners.

### Change is not limited to technical change

A change in policy or responsibility can also alter risk. For example, transferring exception approval authority to another management tier may change oversight levels, decision speed, and the potential for conflicts of interest. A product change may introduce new data, new customers, or new obligations.

### Change risk and post-change operational risk

Change risk includes risk during the state transition as well as risk created by the new state. A deployment may complete without errors, yet the new configuration still reduces monitoring visibility or creates long-term dependencies. Therefore, assessment does not stop at go-live.

## 2. Why manage change risk?

Disciplined change management enables an organization to achieve change objectives while keeping risk within acceptable limits.

- **Protect availability:** reduce the risk of service disruption and loss of recoverability.
- **Protect data:** prevent improper access, loss, unauthorized modification, or out-of-scope data transfers.
- **Maintain controls:** ensure existing controls are not unintentionally disabled or weakened.
- **Meet obligations:** identify affected legal, contractual, and policy requirements.
- **Reduce deployment incidents:** detect defects through reviews, testing, and rollback plans.
- **Clarify accountability:** define who proposes, who assesses, who approves, and who implements.
- **Support decision-making:** provide information on benefits, risks, options, and residual risk.
- **Establish traceability:** retain rationale, approvals, test results, and post-deployment decisions.

Without change risk management, an organization may deploy unassessed changes, overlook dependencies, lack recovery options, or fail to know who is accountable when an incident occurs.

## 3. Distinguishing change risk from related concepts

| Concept | Focus | Key Question |
|---|---|---|
| Change management | Managing change requests, assessment, approval, scheduling, deployment, and closure | Under what process is a change controlled? |
| Change risk | Risk created by a change or the way the change is executed | What can go wrong and what are the consequences? |
| Project risk | Risk affecting project objectives, schedule, cost, or deliverables | How might the project fail to meet its objectives? |
| Operational risk | Risk in day-to-day operations | How might routine operations fail? |
| Security risk | Risk affecting confidentiality, integrity, and availability | How might assets and information be compromised? |
| Configuration management | Managing the state and configuration changes of components | Which configuration is active and who changed it? |
| Release/deployment management | Promoting a release or change into the operating environment | How is a release deployed safely? |
| Business continuity | Maintaining or restoring operations during disruptions | How does the organization continue operating when an incident occurs? |

Change management is the governance mechanism; change risk is the risk substance that must be assessed within that mechanism. A complete change process can still manage risk poorly if the assessment questions are inappropriate or the evidence is unreliable.

## 4. Scope of changes to consider

The organization must determine which changes must go through the change management process and their corresponding level of assessment. Common categories include:

### Technology and infrastructure changes

- Servers, operating systems, networks, and security appliances.
- Cloud, containers, virtualization platforms, and SaaS services.
- Databases, data repositories, and backup systems.
- IAM, PAM, MFA, encryption keys, and certificates.
- Firewalls, DNS, VPNs, proxies, and API gateways.
- Monitoring tools, SIEM, EDR, and DLP.

### Application and data changes

- Software version releases.
- Changes to source code, libraries, and third-party components.
- Schema, data flow, or API interface changes.
- Data migration, copying, retention, or deletion.
- Changes to authorization models or personal data processing.

### Process and control changes

- Modifications to policies, standards, or procedures.
- Changes to review and monitoring frequencies.
- Changes to approval steps or segregation of duties.
- Changes to incident response, backup, or recovery procedures.
- Changes to acceptance and escalation criteria.

### Organizational and personnel changes

- Restructuring business units or reassigning responsibilities.
- Changing asset, data, or risk owners.
- Changes involving personnel with privileged access.
- Outsourcing or transferring operations.
- Changes to work locations or remote work models.

### Vendor and contract changes

- Selecting, replacing, or terminating a vendor.
- Adding subcontractors.
- Changing data processing locations.
- Changing security clauses, SLAs, or audit rights.
- Changing service models or shared responsibilities.

### Business and product changes

- Launching new products or features.
- Expanding markets, customers, or distribution channels.
- Changing revenue models or business processes.
- Integrations, mergers, or acquisitions.
- Changing how data is used or automating decisions.

Not all changes require the same approval level. Scope and assessment depth must be based on impact, criticality, urgency, and related obligations.

## 5. Change classification

Classification helps select the appropriate workflow, assessment level, and approval authority. A common model consists of standard changes, normal changes, and emergency changes; the organization must define specific criteria suited to its environment.

| Change Type | Characteristics | Management Approach |
|---|---|---|
| Standard change | Repetitive, low risk, pre-assessed, with an approved standard procedure | Executed per predefined template, conditions, and scope; still logged and monitored |
| Normal change | Requires individual assessment and approval prior to deployment | Risk assessment, testing, planning, approval, and review |
| Emergency change | Must be executed rapidly to address an incident or mitigate a severe hazard | Expedited approval under delegated authority, rationale recorded, post-deployment review |

### A standard change is not a risk-free change

A change is only considered standard when it has an approved scope, conditions, instructions, and risk criteria. If conditions change or repeated incidents occur, returning the change to the normal change process should be considered.

### An emergency change is not a bypass of controls

Emergency situations may require shortening certain steps, but it is still necessary to identify the authorized approver, minimum scope, safeguards, decision records, and post-deployment review. Skipping all documentation eliminates accountability.

### High-impact changes

A change may require a board or higher governance tier when it affects critical systems, sensitive data, customer-facing services, legal obligations, critical vendors, or risk levels exceeding appetite.

## 6. Sources of change risk

Risk may arise from the content of the change, the deployment method, or the surrounding context.

### Design risks

- Incomplete or conflicting requirements.
- New architecture creating single points of failure or unassessed dependencies.
- Security controls not incorporated into the design.
- Underestimated data or user scope.
- Transition plans failing to account for edge cases.

### Deployment risks

- Executing in the wrong sequence or wrong environment.
- Lack of segregation of duties.
- Overly broad deployment privileges.
- Misconfiguration or using the wrong version.
- Failing to verify compatibility.
- Changing outside the change window or failing to notify stakeholders.

### Testing risks

- Testing does not cover critical scenarios.
- Non-representative test data.
- Test environment differs significantly from production.
- Test results are not independently reviewed.
- Critical defects are accepted without proper authority decision.

### Operational risks

- Operations teams are not trained or handed over.
- Monitoring fails to recognize the new state.
- Outdated documentation and runbooks.
- Insufficient support or standby capacity.
- No viable rollback option.

### External risks

- Vendors change services or APIs.
- New vulnerabilities emerge in dependent components.
- Regulations or contracts change.
- Environmental or infrastructure events affect plans.
- Dependency on a small number of external personnel or specialists.

## 7. Identifying risk across the change lifecycle

Risk must be reviewed at multiple points, because initial information can change as design and deployment progress.

| Stage | Identification Questions |
|---|---|
| Proposal | Why is the change needed? Are the objective and scope clear? |
| Analysis | Which assets, data, services, stakeholders, and obligations are affected? |
| Design | Do the new architecture, controls, and dependencies introduce risk? |
| Approval | Is residual risk within appetite? Who holds authority? |
| Testing | Have failure cases, security, and recovery been tested? |
| Deployment | Could there be disruption, data loss, or unintended changes? |
| Stabilization | Are indicators, alerts, and support personnel in place? |
| Closure | Did results meet objectives? Are there open risks or findings? |

### Identification techniques

- Interviewing service owners, architects, operations, information security, and business stakeholders.
- Walking through the change flow from proposal to closure.
- Reviewing architecture diagrams, data flows, asset inventories, and dependencies.
- Analyzing past incidents and failed changes.
- Using checklists by change type.
- Conducting "what-if" scenario analysis.
- Developing relevant attack or disruption scenarios.
- Reviewing concurrent changes and deployment schedule conflicts.

### Clear risk statements

Risks should be described using a cause – event – consequence structure.

Example:

"Because the data conversion process lacks an independent reconciliation step, transaction data may be lost or duplicated during migration, leading to balance discrepancies and service disruption."

This phrasing helps identify required controls, evidence to collect, and the accountable owner.

## 8. Assessing change risk

Risk assessment must match the significance of the change and the organization's risk governance model. Qualitative, semi-quantitative, or quantitative methods may be used.

### Assessment factors

- Criticality of services and assets.
- Data sensitivity, volume, and lifecycle.
- New access permissions or changes to existing permissions.
- Complexity and novelty of the technology.
- Scope of affected users, business units, and customers.
- Number of dependent systems and vendors.
- Ability to detect errors before impact spreads.
- Recoverability and availability of fallback options.
- Legal, contractual, and deadline obligations.
- Experience, capability, and change history of the deployment team.
- Impact if the change fails or is exploited.

### Likelihood

Assess the likelihood that the change causes an unwanted event based on complexity, novelty, design quality, test results, dependencies, concurrent changes, and incident history.

### Impact

Assess consequences across multiple dimensions:

- Information confidentiality, integrity, and availability.
- Services and business operations.
- Customers, employees, and stakeholders.
- Legal, compliance, and contractual obligations.
- Financial impact and recovery costs.
- Reputation and trust.
- Human safety or environment, where applicable.

### Inherent, current, and residual risk

- **Inherent risk:** the risk level prior to considering controls.
- **Current risk:** the risk level within the context of controls active at the time of assessment.
- **Residual risk:** the risk level after accounting for planned or implemented measures as defined by the organization's methodology.

When assessing a change, explicitly state whether the rating reflects pre-deployment, transition phase, or post-implementation with new controls operating. Do not present a single score without specifying the state and assumptions.

### Example qualitative rating scale

| Level | Likelihood | Impact |
|---|---|---|
| 1 – Very Low | Unlikely under known conditions | Minor impact, easily recoverable, no effect on critical obligations |
| 2 – Low | Possible but improbable | Limited impact, mitigation readily available |
| 3 – Medium | Likely to occur within the change lifecycle | Significant impact on a service or user group |
| 4 – High | Multiple factors increase likelihood | Major impact, disruption, or obligations may be affected |
| 5 – Very High | High likelihood or clear indicators present | Severe, widespread, or difficult-to-recover impact |

This scale is illustrative only. The organization must define appropriate criteria and thresholds. For mandatory obligations or severe safety scenarios, a composite score must not obscure conditions that must be addressed.

## 9. Change impact assessment

A sound change risk assessment must identify the scope of impact and dependencies rather than looking solely at the component directly modified.

### Assets and services

- Which components are changing?
- Which services consume those components?
- Are there dependent downstream or upstream systems?
- Are production, development, and recovery environments affected differently?

### Data

- Is personal, financial, authentication, or sensitive data involved?
- Where is data created, copied, transformed, stored, or deleted?
- Do location, recipients, or processing purposes change?
- Are integrity checks and reconciliation required?

### Identity and access

- Who will receive new or modified permissions?
- Are service accounts, vendor accounts, and emergency accounts affected?
- Will MFA, PAM, and logging continue operating?
- Is there a risk that permissions persist longer than needed?

### Controls and obligations

- Which controls are modified, suspended, or replaced?
- Which legal, contractual, licensing, or certification obligations are affected?
- Are additional notifications, approvals, or assessments required?
- What evidence must be generated during and after the change?

### Operations and people

- What training or communication do users need?
- Does the support team have sufficient capacity?
- Do operating and response procedures need updating?
- Are there risks from staffing shortages, time constraints, or schedule conflicts?

## 10. Risk controls in change governance

Controls must be designed across each stage. Not every change requires the same set of procedures, but critical changes must have sufficiently strong controls.

### Before approval

- A change request exists with clear objectives and rationale.
- Scope, owners, and affected parties are identified.
- Risks and obligations are assessed.
- Dependencies and impacts are analyzed.
- Deployment, testing, and rollback plans are prepared.
- Resource estimates and deployment windows are defined.
- Success criteria and stop conditions are established.
- Authorized approvers are designated.

### During design and development

- Apply security by design and privacy by design where appropriate.
- Segregate environments and privileges.
- Manage source code, libraries, and configurations.
- Review designs and architectural changes.
- Perform security and privacy checks.
- Protect secrets, keys, and credentials.
- Manage test data.

### Before deployment

- Execute functional, integration, performance, and security testing.
- Verify backups or recovery options.
- Confirm approvals and deployment conditions.
- Verify checklists and runbooks.
- Notify users and support teams.
- Confirm monitoring and alerting are ready.
- Designate who has authority to halt or rollback.

### During deployment

- Execute according to the approved plan and window.
- Record implementers, timestamps, and deployment steps.
- Restrict privileges and monitor privileged activities.
- Verify each control point or checkpoint.
- Halt when safe conditions are no longer met.

### After deployment

- Verify services and data.
- Monitor logs, alerts, and metrics.
- Verify permissions and configurations.
- Confirm user and operational acceptance.
- Address defects and exceptions.
- Conduct a post-implementation review.
- Update documentation, assets, risks, and controls.

## 11. Change authorization and approval

Approval must be proportionate to risk and impact. A low-risk, standardized change may be approved through delegated mechanisms; a change affecting critical services or obligations requires a higher authority tier.

### Key roles

- **Change requester:** the person who proposes and states the objective of the change.
- **Change owner:** the person accountable for coordinating and delivering the change outcome.
- **Technical owner:** the person responsible for technical aspects and design.
- **Risk owner:** the person accountable for the associated risk.
- **Control owner:** the person operating affected controls.
- **Security/privacy reviewer:** assesses information security and privacy.
- **Service owner:** assesses impact on services and users.
- **Change authority/CAB:** the approving authority based on change type and risk level.
- **Implementer:** the person executing the deployment.
- **Verifier:** the person verifying post-deployment results.

### Segregation of duties

Requesters should not self-approve and self-verify success for high-impact changes. Critical changes require independent review of risk, testing, or outcomes. If a small organization cannot fully separate roles, compensating controls such as additional monitoring, management approval, and post-deployment review are required.

### Change Advisory Board (CAB)

A CAB is an advisory group or forum that reviews changes according to the organization's model. The CAB may include representatives from operations, information security, architecture, business, service management, and relevant stakeholders. The CAB does not replace the approval accountability of the designated authority.

## 12. Deployment and rollback plans

The deployment plan must describe how to transition from the current state to the desired state, the control conditions, and how to handle unsatisfactory outcomes.

### Deployment plan

- Component and environment scope.
- Versions, configurations, or data to be changed.
- Sequence and duration of each step.
- Implementers and verifiers.
- Required access permissions and tools.
- Deployment window and notifications.
- Checkpoints and go-ahead criteria.
- Monitoring and metrics during deployment.
- Dependencies and external conditions.

### Rollback plan

Rollback is a plan to return a system or service to a previous stable state or a defined alternative state. The plan must:

- Define trigger conditions.
- Identify who holds authority to decide on rollback.
- Describe recovery steps.
- Identify which data requires restoration or reconciliation.
- Estimate expected duration and impact.
- Verify data and schema compatibility.
- Ensure usable backups or snapshots are available.
- Document the point of no return and alternative options.
- Define post-rollback verification methods.

### Rollback is not always straightforward

A data or schema change may not be reversible simply by restoring the previous application version. New transactions may have occurred, data may have been transformed, or external parties may have received information. In such cases, forward-fix, reconciliation, selective recovery, or compensating processes are required.

### Stop conditions

Mandatory stop conditions must be defined prior to deployment—for example, errors exceeding thresholds, unreconciled data, critical security alerts, loss of monitoring visibility, or inability to verify integrity.

## 13. Testing changes

Testing reduces error probability but does not eliminate risk entirely. Testing scope must reflect objectives, complexity, dependencies, and consequences of failure.

### Types of testing

- Unit tests and integration tests.
- Functional and regression testing.
- Performance and load testing.
- Security and configuration testing.
- Access control and segregation of duties testing.
- Data migration and reconciliation testing.
- Backup, restore, and failover testing.
- Compatibility and integration testing.
- User acceptance testing (UAT).
- Operational and response procedure testing.

### Security testing

Depending on the change, this may require:

- SAST/DAST or source code review.
- Dependency and library scanning.
- Cloud and network configuration checks.
- Verification of MFA, IAM, and privileged access.
- Log and alert verification.
- Secrets and key management checks.
- Authorization and data access control testing.

### Data testing

For migrations or schema changes, verify:

- Total record counts and completeness.
- Consistency between source and target.
- Key relationships and data constraints.
- Boundary values and malformed data.
- Post-migration access permissions.
- Preservation of required metadata and history.
- Recoverability if conversion fails.

### Acceptance criteria

Each test case must have expected results, pass/fail criteria, a reviewer, and evidence. Critical defects must not be bypassed solely for schedule reasons. If an exception must be accepted, the risk, compensating controls, expiration date, and approval authority must be explicitly recorded.

## 14. Emergency changes and post-event management

Emergency changes typically arise when responding to incidents, actively exploited vulnerabilities, data loss hazards, or severe disruptions. The goal is to reduce impact rapidly while maintaining control.

### Before execution

- Identify the reason for urgency and the risk level of delay.
- Define the minimum necessary change scope.
- Obtain approval via the delegated emergency mechanism.
- Consult appropriate technical and information security roles.
- Document the plan, risks, minimum testing, and stop conditions.
- Identify implementers, monitors, and communication recipients.

### During execution

- Maintain communication channels and monitoring.
- Record steps, timestamps, and actual changes made.
- Check results at checkpoints.
- Halt or switch options when safe conditions fail.

### After execution

- Complete remaining documentation and approvals per policy.
- Verify configurations and services.
- Verify that the risk has been mitigated.
- Conduct a post-implementation review.
- Document deviations, root causes, and lessons learned.
- Update documentation and baselines.

### Preventing emergency changes from becoming a shortcut

If a team repeatedly uses emergency changes for work that could have been planned, analyze root causes such as poor capacity management, unsuitable release schedules, lack of standard procedures, or business pressure. Emergency change frequency is an indicator that must be tracked.

## 15. Change risk in Agile and DevOps environments

Frequent release environments do not eliminate the need for risk management. Small changes, automation, and continuous deployment still require appropriate controls.

### Controls integrated into pipelines

- Source code review and change approval.
- Automated quality and security checks.
- Library and dependency scanning.
- Configuration and secrets checks.
- Automated and regression testing.
- Phased or canary deployments.
- Post-release metric and alert monitoring.
- Rollback mechanisms or feature toggles.

### Feature flags and progressive delivery

Feature flags, canary, or blue-green deployments can limit blast radius and enable observation before broad rollout. However, toggle permissions, flag states, cross-version data compatibility, and post-release cleanup plans must be managed.

### Concurrent change risk

Multiple small changes can interact and create major impact. Organizations must manage deployment schedules, dependencies, freeze windows when needed, and the ability to pinpoint which change caused an incident.

### Do not equate automation with approval

Pipelines can automate testing and deployment, but risk criteria, approval authority, and stop conditions must still be defined. Automating the wrong rules can amplify errors very rapidly.

## 16. Integrating change risk with governance processes

Change risk connects to many other processes. Organizations must establish checkpoints so that changes do not break alignment across activities.

### Asset and configuration management

Update asset inventories, owners, versions, standard configurations, and dependency relationships after changes. Without updates, monitoring and response may rely on stale data.

### Risk management

Reassess risks when a change affects causes, likelihood, impact, or control effectiveness. Update the risk register and acceptance decisions as needed.

### Compliance management

Identify affected legal, contractual, licensing, privacy, and standard obligations. Changes must not deploy before mandatory conditions are met or a proper authority decision is obtained.

### Vendor management

Assess changes to vendors, subcontractors, data locations, APIs, and shared responsibilities. Update clauses, evidence, and monitoring plans.

### Incident and continuity management

Ensure incident response, backup, disaster recovery, RTO/RPO, and emergency contact procedures match the new state.

### Privacy management

Changes to processing purposes, data categories, data subjects, data flows, or recipients may require privacy impact assessments and updates to data subject notices per applicable obligations.

### Evidence management

Identify required logs, test records, approvals, conversion results, and operational evidence to retain. Update retention periods and storage locations when architecture changes.

## 17. Changes affecting risk appetite and acceptance

A change may push risk levels beyond appetite or render prior acceptance decisions obsolete.

### When reassessment is needed

- The change increases data scope or user count.
- Compensating controls are removed or degraded.
- New dependencies increase concentration risk.
- Potential impact increases because the service becomes critical.
- Applicable obligations or criteria change.
- New risks fall outside prior acceptance scope.

### Approval conditions

Approval records must demonstrate:

- Pre-change and post-change risk.
- Options considered.
- Existing and additional controls.
- Residual risk and rationale for acceptance.
- Risk owner and approval tier.
- Conditions, expiration, and re-review triggers.
- Post-deployment monitoring plan.

Change approval must not be treated as implicit acceptance of all resulting risks. If residual risk exceeds authority or appetite, escalate or revise the option.

## 18. Post-implementation review

A post-implementation review (PIR) is a post-deployment review activity aimed at determining whether the change achieved its objectives, whether controls operate, and whether risk remains within limits.

### Questions to answer

- Did the change achieve its approved objectives and scope?
- Did any errors, incidents, disruptions, or deviations occur?
- Are data and configurations accurate, complete, and intact?
- Are new controls implemented and operating?
- Are monitoring and alerts functioning?
- Can users and operations work with the new state?
- Have documentation, runbooks, asset inventories, and the risk register been updated?
- Does residual risk differ from the pre-deployment assessment?
- Are there follow-up actions or lessons to apply?

### PIR timing

A PIR may occur immediately after deployment for high-risk changes, after a stabilization period, or on a defined schedule. Do not wait so long that logs or evidence are no longer available.

### PIR outcomes

- Confirm change success.
- Identify issues requiring remediation.
- Propose control or documentation updates.
- Reassess residual risk.
- Identify lessons for similar changes.
- Close the change when criteria are met.

## 19. Managing change records and evidence

Change records must be sufficient for another person to understand why the change was made, who approved it, what was assessed, what the outcome was, and the post-deployment state.

### Records to retain

- Change ID and description.
- Requester, change owner, and service owner.
- Rationale, objectives, and scope.
- Classification and risk level.
- Affected assets, data, systems, and dependencies.
- Information security, privacy, and compliance assessments.
- Approved option and selection.
- Test results and review evidence.
- Deployment plan, rollback plan, and stop conditions.
- Approvers and approval timestamps.
- Deployment logs and verification results.
- Incidents, exceptions, and subsequent decisions.
- PIR results and open actions.

### Evidence quality

Evidence must include source, timestamp, scope, creator, and traceability. Standalone screenshots may fail to prove the full process or period. For critical changes, retain linked system logs, tickets, test results, and approvals.

### Protecting records

Change records may contain configurations, vulnerabilities, architecture diagrams, customer data, or technical secrets. Restrict access, protect integrity, and retain per the evidence retention policy.

## 20. Metrics and monitoring for change risk

Metrics help track change governance quality, but schedule metrics must be combined with quality and risk outcomes.

| Metric | Meaning | Note |
|---|---|---|
| Percentage of changes with risk assessment | Assessment coverage | Must inspect assessment quality |
| Percentage of changes with proper authority approval | Governance discipline | Cross-check roles and timestamps |
| Percentage of changes passing tests | Testing quality | Do not only count pass status |
| Change failure rate | Objective achievement rate | Define failure consistently |
| Number of change-related incidents | Operational impact | Analyze severity and root cause |
| Emergency change rate | Reliance on emergency process | Track trends and drivers |
| Rollback rate | Rate of changes requiring rollback | Do not automatically treat every rollback as a failure |
| On-time PIR rate | Post-deployment review rate | Prioritize high-risk changes |
| Open security findings post-deployment | Risk backlog | Track deadlines and compensating controls |
| Documentation/asset update rate | Handover quality | Verify actual data |
| Number of undocumented changes | Out-of-process change rate | Investigate causes and scope |
| Corrective action completion rate | Issue resolution effectiveness | Must verify outcomes |

### Leading and lagging indicators

Leading indicators help spot issues before consequences occur, such as the rate of changes lacking risk assessments or the number of unverified dependencies. Lagging indicators reflect events that already happened, such as incidents, rollbacks, or obligation breaches caused by changes.

Do not optimize a single metric in isolation. For instance, reducing the rollback rate by disallowing rollbacks can increase impact when deployments fail.

## 21. Change risk management process

A reference workflow can be implemented in twelve steps.

### Step 1: Log the request

Create a change ID, state the rationale, objective, scope, requester, and desired timing.

### Step 2: Classify the change

Determine whether it is standard, normal, or emergency; criticality level; and related systems and services.

### Step 3: Analyze impact

Identify affected assets, data, users, vendors, processes, obligations, and dependencies.

### Step 4: Identify and assess risks

Describe scenarios, likelihood, impact, existing controls, and residual risk.

### Step 5: Define treatment options

Select controls, testing, phased deployment, rollback, monitoring, and compensating measures.

### Step 6: Conduct specialist reviews

Obtain input from information security, privacy, legal, compliance, architecture, and operations as appropriate to the scope.

### Step 7: Approve

Submit to the authorized person or board; record conditions, exceptions, and expiration dates.

### Step 8: Prepare for deployment

Finalize the plan, schedule, staffing, permissions, backups, communications, and stop conditions.

### Step 9: Test

Execute appropriate tests, verify results, and resolve defects prior to go-live.

### Step 10: Deploy and monitor

Execute per plan, record activities, monitor metrics, and trigger rollback if needed.

### Step 11: Post-implementation review

Verify objectives, controls, data, documentation, risks, and open actions.

### Step 12: Close and improve

Close the change when criteria are met, update records, and document lessons learned.

### Management flow

~~~text
Change request
       |
       v
Classification and scoping
       |
       v
Impact analysis and risk assessment
       |
       v
Select controls, testing, and rollback
       |
       v
Review and approval
       |
       v
Preparation and deployment
       |
       v
Monitor / halt / rollback if needed
       |
       v
PIR, update records, and close
~~~

## 22. Roles and responsibilities

| Role | Typical Responsibilities |
|---|---|
| Change requester | States the need, rationale, and desired outcome |
| Change owner | Coordinates records, assessments, scheduling, deployment, and closure |
| Service owner | Assesses impact on services and users |
| Risk owner | Assesses and is accountable for residual risk |
| Control owner | Identifies affected controls and evidence |
| CISO/InfoSec | Reviews security risks, architecture, and technical controls |
| Privacy/legal/compliance | Assesses obligations and data/regulatory impacts |
| Technical owner/architect | Assesses design, dependencies, and technical options |
| Change authority/CAB | Approves or advises per authority |
| Implementer | Executes the change per plan |
| Verifier | Verifies results, controls, and closure criteria |
| Internal audit | Independently assesses the change governance mechanism |

### Illustrative RACI

RACI stands for Responsible (executes), Accountable (ultimately accountable), Consulted, and Informed.

| Activity | Change owner | Service/technical owner | InfoSec/compliance | Risk owner | Change authority |
|---|---|---|---|---|---|
| Log and classify | R | C | C | C | I |
| Impact analysis | R | R | C | A/C | I |
| Risk assessment | C | C | R/C | A | I |
| Define testing and rollback | R | A/R | C | C | I |
| Approve change | C | C | C | C | A |
| Deploy | A/C | R | I/C | I | I |
| Post-deployment verification | R | R | C | C | I |
| Close change | R | C | C | A/C | I |

RACI must be tailored to organizational size and structure. For high-risk changes, avoid allowing implementers to self-approve and self-verify all outcomes.

## 23. Practical example: firewall rule change

### Context

The operations team needs to open a new connection flow between the payment application and the reconciliation service. The change can improve operations but also risks expanding the attack surface.

### Risk identification

- Opening incorrect source or destination addresses.
- Using broader ports than required.
- Rules persisting longer than needed.
- Failing to log or monitor traffic.
- Impacting other services sharing the same appliance.
- Lacking a recovery option if the change causes disruption.

### Controls

- Verify the application owner and flow purpose.
- Apply least privilege for addresses, ports, and protocols.
- Obtain independent approval per process.
- Test in an appropriate environment.
- Log the change and verify post-deployment configuration.
- Set a review date or automatic expiration if the rule is temporary.
- Maintain a rollback plan and designated stop authority.

### Fieldwork and evidence

Records include the ticket, flow diagram, risk assessment, approval, test results, before/after configurations, deployment logs, and verification results. Post-deployment, the monitoring team inspects traffic and alerts.

### PIR

Post-implementation review confirms the flow operates properly, does not exceed approved scope, and has an owner. If the rule is temporary, verify timely revocation.

## 24. Practical example: cloud data migration

### Context

An organization migrates customer data and transaction records from an on-premises system to a cloud platform. The change impacts data, architecture, vendors, access permissions, and recovery plans.

### Key risks

- Data is missing, duplicated, or malformed.
- Data is stored in a location incompatible with obligations.
- Overly broad cloud access permissions.
- Exposed encryption keys or secrets.
- Logs do not cover migration activities.
- Legacy and new applications are inconsistent.
- Backups or rollbacks cannot restore data state.
- Vendors or subcontractors are inadequately assessed.
- Users and operations teams are untrained.

### Controls and testing

- Inventory and classify data.
- Verify data flows and storage locations.
- Assess vendors and shared responsibilities.
- Test migration on a representative data copy.
- Reconcile record counts, checksums, and consistency.
- Check IAM, MFA, encryption, logs, and alerts.
- Test backup, restore, and reverse migration plans.
- Require go/no-go approval against defined criteria.

### Go/no-go criteria

Deploy only when test data meets criteria, access permissions are verified, logs are active, backups are restorable, obligations are assessed, and the authorized person approves residual risk.

### Post-deployment

Monitor performance, errors, alerts, data completeness, and user feedback. Conduct PIR and update architecture diagrams, asset inventories, the risk register, and vendor monitoring plans.

## 25. Managing unauthorized or out-of-process changes

Unauthorized changes can arise from emergency actions, process gaps, overly broad permissions, or deliberate control circumvention.

### Indicators

- Configurations changed without a ticket.
- Privileged accounts executing actions outside change windows.
- Production versions not matching release records.
- Firewall or IAM rules lacking an owner.
- Systems modified by an unapproved vendor account.
- Logs showing changes with no corresponding record.

### Response

1. Verify the change, timestamp, actor, and scope.
2. Assess impact on services, data, and controls.
3. Preserve logs and evidence.
4. Contain or isolate risk when necessary.
5. Escalate to owners and relevant functions.
6. Determine whether rollback or forward fix is needed.
7. Investigate root cause and accountability.
8. Update records, risk assessments, and corrective actions.

Do not automatically roll back every unauthorized change; improper rollback can worsen impact. Decisions must be based on technical state, risk level, and authority.

## 26. Factors that increase change risk

Several factors can increase likelihood or impact:

- Large, complex, or unprecedented changes.
- Dependencies across multiple systems or vendors.
- Lack of an equivalent test environment.
- Sensitive data or critical services.
- Short deployment windows or peak load times.
- Concurrent changes across multiple systems.
- Lack of documentation, specialists, or verifiers.
- Deployment privileges concentrated in one individual.
- Incomplete testing or unresolved defects.
- No tested rollback or backup.
- One-way data conversion.
- Complex notification or approval obligations.
- Lack of vendor transparency or unreliable evidence.
- History of failed changes or recurring incidents.

These factors can serve as tiering criteria to determine review depth.

## 27. Managing changes by portfolio and dependency

Individual changes can be assessed separately, but multiple changes occurring together can create aggregate risk.

### Tracking concurrent changes

- Schedule changes affecting the same service or platform.
- Identify dependencies and deployment sequence.
- Check for configuration and resource conflicts.
- Avoid multiple high-risk changes impacting the same failure point simultaneously.
- Maintain a coordinator and integration windows.

### Cascading impacts

For example, an IAM change disrupts authentication, blocking operations from accessing the monitoring system; simultaneously, a network change disrupts the management channel. Individually, each change might be rated low, yet combined they obstruct incident response.

### Portfolio-level governance

For major programs, aggregate changes by service, asset, vendor, deployment schedule, and risk level. Changes sharing common causes or dependencies must be assessed together.

## 28. Limitations and common mistakes

- **Treating all changes equally:** failing to scale controls to risk.
- **Assessing only before approval:** ignoring risks emerging during deployment and operations.
- **Looking only at technical impact:** overlooking data, privacy, contracts, and people.
- **Generic risk descriptions:** failing to specify cause, event, and consequence.
- **Schedule-driven approval:** accepting risk without evidence.
- **Lack of segregation of duties:** implementers self-approving and self-verifying.
- **Non-representative testing:** environments or data differing materially from production.
- **Paper-only rollbacks:** untested or incompatible with data changes.
- **Abusing emergency changes:** turning emergency processes into routine practice.
- **Ignoring concurrent changes:** overlooking dependencies and combined impacts.
- **Failing to update records:** stale asset inventories, configurations, and risk registers.
- **Closing changes immediately after go-live:** skipping stabilization monitoring.
- **Measuring only success rate:** overlooking minor incidents, exceptions, and recurring issues.
- **Failing to manage out-of-process changes:** missing unauthorized actions.
- **Failing to verify remediation:** closing findings based solely on verbal confirmation.

## 29. Change risk checklist

Prior to approving or deploying a change, verify:

- Change objective, rationale, and scope are clear.
- Change type and criticality are determined.
- Assets, services, data, and dependencies are identified.
- Security, privacy, compliance, and operational risks are assessed.
- Risk and control owners are designated.
- Treatment options and residual risks are documented.
- Testing has defined criteria and evidence.
- Deployment and approval privileges are appropriately segregated.
- Deployment plan, rollback plan, and stop conditions are prepared.
- Backups and recoverability are verified.
- Users, operations, and vendors are notified when required.
- Post-deployment monitoring and alerts are ready.
- Authorized approver has approved.
- Post-deployment outcomes are verified.
- PIR and open actions are tracked.
- Documentation, assets, configurations, and the risk register are updated.

## 30. Conclusion

Change risk is the risk arising when an organization modifies technology, data, processes, personnel, vendors, or operating models. Risk can emerge across design, approval, testing, deployment, and post-change operations. Therefore, change governance must integrate risk assessment, information security, privacy, compliance, and continuity.

An effective process clearly defines scope and change type, assesses likelihood and impact, selects controls, delegates approval authority, conducts testing, plans rollbacks, monitors deployment, and performs post-change reviews. Records must demonstrate rationale, decisions, evidence, and residual risk. When change risk is managed throughout the lifecycle and aggregated across dependencies, the organization can execute controlled changes, maintain resilience, and protect information security risk governance objectives.
