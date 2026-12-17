# Emergency change

A security incident, severe defect, or risk of service disruption may force an organization to alter systems within a very short timeframe. Examples include disabling a compromised account, blocking a hazardous network flow, applying an emergency patch, restoring a configuration, or failing over services to a standby environment. Waiting through the full normal change workflow could expose the organization to further damage. However, rushing changes without impact assessment, access control, testing, and evidence preservation can also cause data loss, widespread outage, or introduce new vulnerabilities.

An **emergency change** is a modification to systems, applications, infrastructure, configurations, data, or processes that must be executed rapidly to address an identified urgent situation. The change may aim to restore service, contain an incident, reduce exploitation risk, protect data, or meet a verified very short deadline. Emergency workflows compress certain steps and wait times, yet must still preserve controls proportionate to risk and authority.

Within the SECURITY_GOVERNANCE_RISK module, emergency change governance links asset identification, impact assessment, response selection, operational control, and residual risk tracking. This lesson focuses on accurately qualifying emergency cases, rapid approval, safe deployment, rollback when needed, post-change review, and evidence retention for decision-making and audit.

## 1. What is an emergency change?

An emergency change is a change that cannot wait for regular approval and deployment schedules because delay could significantly increase impacts on security, data, operations, or organizational obligations.

Common examples include:

- Disabling accounts or credentials suspected of compromise.
- Blocking a connection or access flow posing an immediate threat.
- Applying a patch or mitigation for an actively exploited or high-impact vulnerability.
- Restoring a configuration after a change disrupts a critical service.
- Shifting load to a standby environment when the primary system is no longer safe or available.
- Modifying protection rules to halt ongoing unauthorized data access.
- Adjusting configurations to meet an emergency directive or verified mandatory deadline.
- Revoking exposed keys or certificates to limit continued misuse.

Not every request labeled urgent qualifies as an emergency change. A delayed project, a late business request, or a desire to release early does not automatically constitute an emergency. There must be basis showing that waiting for the standard process increases risk or causes unacceptable consequences.

An emergency change must clearly define:

1. What situation makes the change an emergency?
2. Which assets, services, data, or obligations are affected?
3. If not changed immediately, what are the potential consequences?
4. What will the change do, and what side effects might occur?
5. Who holds approval authority and who executes?
6. How will testing, monitoring, and rollback be handled?
7. What evidence must be preserved before, during, and after the change?
8. When must it be reviewed and outcomes confirmed?

## 2. Distinguishing emergency, urgent, and standard changes

Accurate classification prevents abuse of emergency workflows and ensures changes with sufficient lead time are prepared through normal processes.

| Change Type | Characteristics | Management Approach |
|---|---|---|
| Standard change | Repetitive, low risk, pre-assessed and pre-approved under a standard model | Executed per approved procedure, template, and boundaries |
| Normal change | Requires assessment, planning, and approval on the normal cycle | Impact assessment, testing, approval, and scheduled deployment |
| Urgent change | Needs expedited handling sooner than usual, yet still allows time for most normal workflow steps | Accelerated schedule while retaining appropriate control steps |
| Emergency change | Cannot wait for normal workflow because delay significantly increases impact or risk | Emergency flow, rapid approval per authority, and post-deployment review |

Labels and definitions may vary across organizations. What matters is consistent classification criteria, rather than allowing requesters to self-select labels without verification.

### Illustrative distinction

A software upgrade scheduled for next month is a normal change. If the vendor announces it must finish earlier due to end-of-support on the legacy version, it may be an urgent change if time remains for normal assessment and testing. If evidence indicates a vulnerability is actively exploited on a critical system requiring immediate mitigation, the situation may satisfy emergency change criteria.

## 3. How emergency change differs from incident response

Incident response and emergency change are closely related but are not the same activity.

- **Incident response** focuses on detecting, triaging, coordinating, containing, eradicating root causes, recovering, and learning from an incident.
- **Emergency change** manages a specific rapid modification executed to support response, mitigate risk, or restore service.

For example, when an admin account compromise is detected, the incident response team coordinates investigation and scope assessment. An emergency change may be created to disable the account, revoke sessions, or rotate credentials. Incident response continues tracking compromise scope and impact; the change record captures the technical actions, approver, outcome, and impact.

A single incident may require multiple emergency changes. Conversely, an emergency change can also stem from a hazard that has not yet become an incident, such as mitigating before a verified risk deadline.

Change records must not replace incident records. Both records must be linked via reference IDs so events can be traced to decisions, changes, and response outcomes.

## 4. When can the emergency workflow be activated?

Organizations must define activation criteria so operators know when the emergency flow is justified.

Situations typically providing valid grounds:

- An active incident or credible indicators of asset compromise.
- A critical vulnerability at risk of exploitation in the operating environment.
- Critical system outage or degradation exceeding tolerance thresholds.
- An active configuration or change creating risk of data loss, unauthorized access, or incident spread.
- Need to isolate a component to protect other systems or data.
- Urgent mandate from a competent authority or verified obligation with an imminent deadline.
- Infrastructure or vendor outage requiring failover to maintain service.
- Keys, certificates, or credentials at risk of exposure requiring rapid revocation.

Reasons generally insufficient on their own:

- Wanting to meet project KPIs.
- Late submission by the requester.
- Release date already booked despite incomplete preparation.
- Vendor wanting a rapid change for their own convenience.
- Reluctance to wait for the regular approval meeting.
- Change delayed by poor planning.

If rationale is unclear, intake reviewers must request a description of delay consequences, urgency evidence, and required scope. Requests should neither be rejected nor approved automatically based solely on the requester's chosen label.

## 5. Principles for controlling emergency changes

Emergency workflows must be fast yet controlled. Apply the following principles:

### 5.1. Proportionate to risk

Assessment and approval scope must match impact level, complexity, and reversibility. Disabling a single account requires fewer formalities than altering enterprise-wide network routing or database structures.

### 5.2. Minimize scope

Modify only the components necessary to resolve the situation. Avoid bundling unrelated enhancements into the same emergency change, as that expands scope and complicates root-cause isolation if errors occur.

### 5.3. Clear authority

Approvers must sit within the authority matrix. For after-hours situations, designate on-call contacts or fallback approval mechanisms. Implementers must not self-approve all their own changes when policy requires separation.

### 5.4. Pre-check as feasible

Despite time constraints, perform feasible checks that do not elevate hazard. Use equivalent environments, syntax validation, peer review, configuration verification, and small-scope trials where possible.

### 5.5. Have rollback or impact mitigation plans

Before deployment, determine how to restore the prior state, switch to a fallback, or limit impact. If safe rollback is impossible, document this clearly and establish alternative mitigations.

### 5.6. Post-change monitoring

Monitor service health, errors, alerts, performance, and risk indicators post-deployment. Identify who receives alerts directly and define halt or rollback conditions.

### 5.7. Post-implementation review

Complete records, evaluate outcomes, identify side effects, and check temporary controls. If the change was approved under an emergency mechanism allowing post-action recording, review must occur within the prescribed timeframe.

### 5.8. No exemption from mandatory obligations

Urgency does not automatically waive legal, contractual, or mandatory requirements. If special situations must be handled, verify valid mechanisms and escalate to the proper authority.

## 6. Rapid pre-change risk assessment

Rapid assessment does not mean skipping assessment. The goal is to capture the minimum information required to choose a safe action under time constraints.

Core questions:

- Which assets and services are affected?
- What event or threat is underway?
- What are the consequences of not making the change?
- What is the smallest scope capable of achieving the objective?
- Does the change affect availability, integrity, or confidentiality?
- Are sensitive data or critical systems involved?
- Are there dependencies on vendors, shared systems, or other services?
- Could the change destroy evidence or hinder investigation?
- Can it be pre-tested or deployed incrementally?
- Can it be rolled back or switched to another option?
- Who holds decision authority and who must be notified?

### Rapid assessment template

| Field | Required Content |
|---|---|
| Change ID | Unique change identifier |
| Incident/Risk ID | Linked incident or risk identifier |
| Emergency rationale | Event, threat, and consequence of waiting |
| Assets/scope | Affected systems, environments, data, and business units |
| Objective | Desired outcome |
| Change description | Components, configurations, or processes to change |
| Expected impact | Effects on services, data, security, and dependencies |
| Deployment risk | Errors, outage, data loss, or side effects |
| Testing | Pre- and post-deployment checks |
| Rollback | Conditions, executor, and procedure |
| Monitoring | Metrics, alerts, and observation window |
| Authority | Requester, reviewer, and approver |
| Evidence | Records to retain and storage location |

If complete data cannot be gathered, clearly state assumptions and limitations. For changes carrying severe consequences or poor reversibility, missing critical details may warrant selecting a lower-impact temporary measure rather than deploying a broad change.

## 7. Classifying urgency and risk level

Urgency level and change risk level are distinct concepts.

- **Urgency** indicates how fast delay causes consequences.
- **Change risk** indicates what impact deploying the change itself might cause.
- **Current risk** indicates the hazard the organization seeks to address.
- **Residual risk** indicates risk remaining after the change and associated controls.

A situation may be highly urgent while the planned change has low deployment risk—for instance, disabling an identified account. Another situation may also be urgent while the change carries high deployment risk—for instance, modifying shared configuration across multiple services. In such cases, opt for phased rollout, heightened checks, and prepared rollback.

A guiding matrix may be used:

| Urgency | Deployment Risk | Suggested Approach |
|---|---|---|
| High | Low | Rapid approval, narrow-scope deployment, verify outcome |
| High | High | Choose lower-impact temporary mitigation if available; require higher authority, extra checks, and close monitoring |
| Medium | Low | Consider urgent or streamlined normal flow per policy |
| Medium | High | Thoroughly assess options; do not use emergency label to bypass testing |
| Low | Any | Use appropriate normal or standard process |

The matrix is purely a guide. Organizational policy must specify concrete thresholds, authorities, and conditions.

## 8. Roles and responsibilities

An emergency change typically requires coordination across operations, security, service owners, and management. Accountabilities must be clear even under tight turnaround times.

| Role | Responsibility |
|---|---|
| Requester | Describes event, objective, scope, and emergency rationale |
| Change owner | Coordinates record, plan, and change outcome |
| Implementer | Executes change strictly within approved scope and plan |
| Change approver | Reviews and approves per emergency authority |
| Service owner | Assesses business impact and confirms operability |
| Risk owner | Assesses current and residual risk within assigned scope |
| Information security | Advises on security impact, mitigations, and monitoring requirements |
| Incident commander | Coordinates incident response when the change is part of incident handling |
| Emergency CAB or on-call group | Supports cross-functional evaluation when organizational mechanism requires |
| Post-deployment verifier | Inspects outcomes, evidence, and impact |
| GRC/compliance | Tracks obligations, exceptions, evidence, and reporting |
| Executive authority | Decides on critical issues, resources, or risk exceeding limits |

In smaller organizations, one individual may hold multiple roles. Nevertheless, maintain reasonable segregation for high-impact changes. If the implementer also acts as approver due to emergency conditions, rationale and subsequent independent review must be recorded per policy.

### Illustrative RACI

| Activity | Change owner | Operator | Security | Service owner | Approver | Incident commander |
|---|---|---|---|---|---|---|
| Define rationale and scope | A/R | C | C | C | I | C |
| Rapid impact assessment | R | C | R | A/R | I | C |
| Approve change | C | I | C | C | A/R | C |
| Execute change | A | R | C | C | I | C |
| Post-change monitoring | A | R | R | R | I | C |
| Rollback decision | R | C | C | A/R | C | C |
| Post-implementation review | R | C | C | C | I | C |

RACI must be adapted to internal procedures. Every activity must have clear accountability; the matrix does not replace the authority matrix or incident command procedures.

## 9. Emergency approval

Emergency approval must proceed rapidly through authorized channels—such as the change management system, on-call tooling, logged phone calls per procedure, or fallback approval mechanisms.

Minimum approval request content should include:

- Emergency reason and justification.
- Affected assets, systems, and scope.
- Objective and change description.
- Risk of not acting.
- Deployment risk.
- Pre- and post-change checks.
- Rollback plan or fallback measures.
- Implementer and target execution time.
- Approver and approval timestamp.
- Notification channels and recipients.

Long documentation is not always needed before immediate containment, but the decision must be recorded traceably. If policy permits immediate protective action prior to formal approval completion, trigger conditions, authorized activators, and deadlines for supplemental logging/approval must be predefined.

### Pre-approval versus post-action logging

Organizations should distinguish:

**Pre-approval:** authorized approver reviews and approves before the change executes. This is preferred whenever time and conditions allow.

**Controlled immediate action mechanism:** under specified situations, on-call staff or commanders may perform immediate protective actions to halt damage, then log, notify, and obtain retrospective review/approval within the internal deadline.

Do not let the second mechanism become the default for all changes. Record why waiting was impossible, decision-maker, minimum scope, timestamp, outcome, and subsequent review.

## 10. Pre-deployment testing

Emergency changes may lack time for full test suites like normal changes, but must select the highest-value checks within available time.

Applicable checks may include:

- Syntax or configuration validity checks.
- Peer review for rapidly verifiable changes.
- Testing in an equivalent environment if available.
- Verifying affected scope and objects.
- Checking dependencies and compatibility.
- Confirming backups or restorable state.
- Trialing on one node or partial scope before broader rollout.
- Verifying the change does not destroy needed logs or evidence.

### When full testing is not possible

Explicitly record:

1. Which checks were executed.
2. Which checks were skipped and why.
3. Risks arising from missing tests.
4. Mitigations applied during deployment.
5. Who accepted the limitation and under what authority.
6. Supplemental checks to complete post-change.

Do not describe a change as fully tested if only basic verification ran. Use precise wording so decision-makers understand the actual assurance level.

## 11. Deployment and rollback plans

The deployment plan must specify sequence, scope, implementers, and stop conditions. For emergency changes, plans should be concise yet sufficient to avoid ad-hoc actions.

A plan may cover:

- Current state and running version/configuration.
- Exact scope to be modified.
- Implementers and observers.
- Deployment sequence.
- Intermediate checkpoints.
- Expected duration and impact window.
- Success verification criteria.
- Stop or rollback conditions.
- Contact methods on failure.
- Data and log preservation methods.

### When is rollback needed?

Consider rollback when:

- Service degrades beyond defined thresholds.
- The change causes critical errors or spreading impact.
- Post-deployment checks fail.
- New risks arise exceeding the change's benefit.
- State or integrity cannot be verified.
- Safe conditions to continue are no longer met.

Not all changes are reversible. For example, key revocations, data modifications, or component isolation may require dedicated recovery procedures rather than direct reversal. Where rollback is impossible, identify mitigations, backup restoration, failover, or safe-state maintenance.

### Verifying rollback capability

Prior to deployment, ask:

- Is there a backup or pre-change configuration state?
- Is the backup reliable and usable?
- Would rolling back reintroduce the hazard being mitigated?
- Can data be restored without overwriting valid changes?
- Who holds authority to decide and execute rollback?
- Does recovery time fit service objectives?

## 12. Safe change execution

During deployment, implementers must adhere to approved scope and log key steps.

Operational principles:

- Use authorized, traceable individual accounts.
- Never share credentials via unauthorized channels.
- Restrict modifications to defined scope.
- Log start time, end time, and executor.
- Capture pre- and post-change states when appropriate.
- Verify results at predefined checkpoints.
- Halt if unintended impacts arise.
- Notify immediately if the plan becomes unsuitable.
- Preserve relevant logs, alerts, and evidence.
- Do not bundle unrelated improvements into the same change.

If scope expansion is found necessary, the change owner must reassess and request supplemental approval via the emergency mechanism. Do not unilaterally alter goals or scope simply because deployment has begun.

## 13. Post-deployment monitoring

After executing the change, verify both the primary objective and side effects.

Monitoring items:

- Is the service operating within acceptable limits?
- Was the protective or recovery goal achieved?
- Are there new errors, alerts, or anomalous behaviors?
- Are dependent systems operating correctly?
- Are logs and monitoring visibility intact?
- Are data, integrity, or access permissions affected?
- Are temporary controls still effective?
- Are follow-up changes or rollback needed?

### Monitoring plan

| Element | Content |
|---|---|
| Service metrics | Availability, errors, latency, or component health |
| Security metrics | Alerts, anomalous access, auth failures, or unexpected changes |
| Scope | Affected systems, users, data, and dependencies |
| Frequency | Continuous, event-driven, or at defined intervals |
| Monitors | Operations, SOC, or service owners |
| Action thresholds | Criteria to continue, halt, roll back, or escalate |
| Monitoring duration | Period proportionate to change type |
| Evidence | Dashboards, logs, tickets, check results, and confirmations |

Monitoring duration must fit impact. A simple configuration adjustment may need brief verification; changes to platforms or critical databases may require monitoring across multiple operational cycles.

## 14. Post-implementation review (PIR)

Post-implementation review evaluates whether the change achieved its goal, followed appropriate controls, and created unintended impacts.

Questions to answer:

1. Did the change properly resolve the emergency situation?
2. Did actual scope match approved scope?
3. Who executed it and when?
4. Which tests were completed and which remain missing?
5. Did any errors, outages, or side effects occur?
6. Was rollback needed, and was it effective?
7. How have current and residual risks changed?
8. Do any temporary controls need to become permanent controls?
9. Do any documents, configurations, or procedures need updating?
10. Are there lessons to apply to future changes?

Reviews must be completed within mandated timeframes by appropriate roles. For high-impact changes, someone who did not directly execute the change should inspect the evidence. Review outcomes may confirm completion, require supplemental remediation, or open new issues.

## 15. Managing emergency changes during an incident

When an emergency change is part of incident response, coordinate change management and incident management to prevent conflicting directives.

Clarify:

- Who is the incident commander or incident coordinator?
- Who is responsible for approving the change?
- Which actions aim at containment versus recovery?
- Which changes could impact forensic evidence?
- When is isolation needed instead of direct repair?
- Who monitors service impact?
- What information must be escalated to legal, compliance, or leadership?
- Which changes must link to the same incident record?

In some situations, evidence preservation matters alongside recovery. For instance, before altering system state, teams may need to capture required details per the response plan. However, evidence collection must not delay necessary protective actions when hazards are active; balancing decisions must be made by authorized roles within the incident process.

Each change needs its own ID linked to the Incident ID. The incident record shows the overall picture; the change record documents content, approval, execution, and verification of each individual change.

## 16. Handling after-hours emergency changes and on-call models

Risks do not occur solely during business hours. Organizations with critical services must define after-hours intake, approval, and support mechanisms.

An on-call model must clarify:

- Channels for submitting emergency requests.
- Operations and security on-call roles.
- Fallback authorized approvers.
- How to verify the requester's identity.
- How to communicate if the change management tool is unavailable.
- How to record decisions and timestamps.
- Escalation mechanisms if approvers are unreachable.
- Deadlines for entering formal records after using fallback channels.
- Shift handover procedures.

Do not use untraceable shared accounts to execute after-hours changes. If fallback channels are used, preserve traces of decision-maker and executor, then transfer details into the formal record system.

## 17. Access control and segregation of duties

Emergency changes often demand elevated privileges and rapid execution, increasing risks of misuse or error.

Appropriate measures include:

- Using named individual accounts with appropriate permissions rather than shared accounts.
- Enforcing strong authentication for administrative access.
- Granting time-bound temporary privileges.
- Logging sessions and critical actions.
- Requiring a second reviewer for high-impact changes when feasible.
- Restricting permissions by system and scope.
- Revoking temporary privileges immediately upon completion.
- Reconciling accounts and access sessions post-change.
- Independent review when an implementer also approves under exception mechanisms.

If immediate action is required to prevent harm, policy may allow an on-call person to execute predefined operations. However, those rights must be bounded, monitored, and reviewed afterward. Emergency privileges must not turn into unchecked standing admin rights.

## 18. Vendor-executed emergency changes

Vendors may need to change platforms, configurations, or services to address incidents. The organization must still understand scope and impact on its own assets, data, and services.

Determine:

- Which components is the vendor changing and why?
- Are the organization's services or data affected?
- Are processing locations, access permissions, or subcontractors changing?
- What checks has the vendor performed?
- Is advance notice possible or only post-change notification?
- Are rollback or mitigation options available?
- What must the organization inspect or verify post-change?
- Are notification, contractual, and evidence obligations met?

In shared services, vendor changes may affect many customers without giving the organization direct control. Rely on agreed contract terms, service reports, notification channels, and monitoring mechanisms. Do not assume vendor notifications equate to internal impact assessment by the organization.

## 19. Managing records and evidence

Emergency change records must enable others to reconstruct rationale, decisions, scope, actions, and outcomes.

A minimum record should contain:

| Field | Content |
|---|---|
| Change ID | Unique change identifier |
| Incident/Risk ID | Linked incident or risk ID |
| Requester | Person requesting the change |
| Change owner | Coordinator and accountable owner |
| Emergency rationale | Event and consequences of delay |
| Assets/scope | Systems, environments, data, and dependencies |
| Change description | Before state, proposed change, and after state |
| Impact assessment | Current risk, deployment risk, and side effects |
| Approval | Approver, authority, date, and time |
| Deployment plan | Steps, implementers, and milestones |
| Testing | Pre/post checks and limitations |
| Rollback | Conditions and procedures |
| Monitoring | Metrics, thresholds, and monitors |
| Outcome | Success, failure, partial, or rolled back |
| Post-implementation review | Findings, lessons, and follow-up actions |
| Evidence | Logs, tickets, screenshots, configs, approvals, and record links |
| Status | Requested, Approved, Implemented, Validated, Closed, or internal status |

Evidence needs source, timestamp, creator, scope, and traceability. If fallback channels were used, retain communications per policy. Do not alter or delete history merely to make records look neater; add supplemental entries and preserve audit trails.

## 20. Closing emergency changes

A change must not close simply because technical execution finished. Verify objectives and documentation obligations are fulfilled.

Closure criteria may include:

- Change executed within approved scope or deviations documented.
- Emergency objective achieved or alternative option decided.
- Services and dependent systems verified.
- Post-deployment tests completed to an appropriate level.
- No unassigned defects or side effects remain open.
- Temporary privileges and related secrets addressed.
- Monitoring and alerts restored or updated.
- Rollback plan closed or status recorded.
- Records and evidence stored.
- Residual risk assessed and transferred to the proper owner.
- Post-implementation review completed or scheduled with an accountable owner.

If technical changes finished but issues remain—such as missing evidence, insufficient testing, or unreplaced temporary controls—keep the record in pending verification status rather than closing completely.

## 21. Metrics for evaluating the emergency change process

Metrics should reflect processing speed and control quality. Do not optimize speed alone at the expense of errors, failed changes, or missing evidence.

| Metric | Meaning |
|---|---|
| Emergency changes per period | Tracks frequency and trends |
| Properly classified emergency change rate | Evaluates application of emergency criteria |
| Request-to-decision time | Measures approval speed |
| Approval-to-deployment time | Measures execution capability |
| Change success rate | Measures deployment outcome |
| Rollback rate | Flags design or testing issues |
| On-time post-implementation review rate | Measures control completion |
| Records with sufficient evidence rate | Measures traceability |
| Changes causing incidents or side effects | Tracks deployment risk |
| Repeat emergency changes for the same root cause | Flags unresolved underlying issues |
| Overdue post-review actions | Tracks incomplete improvements |

Analyze metrics by criticality, change type, system, and business unit. Increasing emergency change volume may stem from a high-incident environment, or from inefficient normal processes or abused emergency criteria.

### Record completeness rate

Can be calculated as:

~~~text
Record completeness rate =
(Number of emergency changes with all mandatory fields and evidence
 / Total emergency changes closed in the period) x 100%
~~~

Organizations must define "sufficient" clearly per policy and change type. Do not use this rate to incentivize box-ticking form completion; evidence must have quality and substantiate conclusions.

## 22. Common mistakes

**Labeling as emergency to bypass workflow.** Trigger criteria and authorized verification are required.

**Only logging after execution without an authorized mechanism.** Pre-approval actions are only valid when policy defines conditions, authorized roles, and review deadlines.

**Skipping impact assessment.** A change fixing one risk can create others like data loss or outage.

**Not bounding scope.** Adding unrelated improvements increases complexity and obscures root cause.

**Lacking a rollback option.** Identify recovery or mitigation methods prior to deployment, especially for irreversible changes.

**Skipping tests due to time pressure.** Select minimum high-value checks and note untested areas explicitly.

**Not coordinating with incident response.** Can destroy forensic trails or produce conflicting directives.

**Failing to revoke temporary privileges.** Emergency privileges become lasting weaknesses if unreviewed.

**Closing records immediately after actions.** Verify services, controls, evidence, and residual risks.

**Ignoring root causes.** If the same emergency change recurs, improve design, maintenance, planning, or operational capacity.

## 23. Practical example: disabling a compromised admin account

A customer management system detects anomalous activity from an administrative account. The security team has credible grounds to suspect credentials were leaked and the account may continue accessing data.

### 23.1. Situation and objective

The goal is to block further unauthorized access, protect data, and preserve investigative capability. This situation warrants emergency action because waiting for regular approval schedules could escalate damage.

### 23.2. Rapid assessment

| Item | Illustrative Assessment |
|---|---|
| Assets | Admin account, customer system, and associated data |
| Current risk | Unauthorized access or data modification |
| Change | Disable account and revoke active sessions per procedure |
| Deployment impact | May interrupt legitimate administrative tasks |
| Checks | Verify account, owner, and backup admin accounts |
| Monitoring | Monitor logins, access, and related alerts |
| Rollback/fallback | Grant temporary access to verified valid admin after validation |
| Evidence | Detection event, approval, disable timestamp, and logs |

### 23.3. Execution and verification

The authorized approver per the response process confirms the action. Operations executes the change within necessary scope. Security verifies account state, active sessions, and post-action alerts. The service owner confirms continued operational capability using another valid account.

The change record links to the incident record. Following containment, the team continues investigation, assesses impact scope, rotates related secrets if needed, and reviews related accounts or integrations.

### 23.4. Post-implementation review

Verify the account remains disabled, related access is addressed, no unintended side effects occurred, and valid admins can operate. If shared service accounts or integrations depended on the disabled account, handle them as dedicated tasks with owners.

## 24. Practical example: emergency vulnerability remediation on a critical service

A public-facing service runs a software component warned by the vendor to have a critical vulnerability. Security confirms the deployed version falls within affected scope. The vendor releases a patch, though updating may affect compatibility.

### Decisions required

- Verify version, scope, and impact severity.
- Assess exploitability and current risk level.
- Review the patch and temporary mitigations.
- Identify an equivalent test environment.
- Assess impact on services and dependencies.
- Approve under emergency authority.
- Prepare rollback or fallback to temporary mitigations.
- Deploy by prioritized scope and monitor.

### Illustrative plan table

| Stage | Activity | Evidence |
|---|---|---|
| Verification | Cross-check version and affected scope | Asset inventory, vendor advisory |
| Assessment | Determine risks and options | Rapid assessment, security input |
| Preparation | Check compatibility and rollback plan | Test results, deployment plan |
| Approval | Confirm rationale and authority | Approval record |
| Deployment | Apply patch or selected mitigation | Change log |
| Verification | Check version, service, and protection state | Post-deployment check results |
| Monitoring | Monitor errors, alerts, and performance | Monitoring reports |
| Review | Evaluate outcomes and record completion | Post-implementation review minutes |

If immediate updating is impossible, assess and approve temporary mitigations, expiration dates, and exit criteria. Do not treat applying a temporary workaround as eliminating risk entirely.

## 25. Case study exercise

An online transaction system begins logging surging authentication errors after a configuration change deploys. Simultaneously, the SOC receives alerts about anomalous access. Operations proposes restoring the prior configuration, while security wants to temporarily restrict an access flow to reduce hazard.

### Tasks

1. Determine whether this is an incident, an emergency change, or both.
2. Identify assets, data, services, and dependencies to examine.
3. Distinguish the risk of inaction from risks of each change option.
4. Propose minimum required information before deciding.
5. Identify approver, executor, and incident coordinator.
6. Propose pre-checks, post-monitoring, and rollback conditions.
7. State records to link and evidence to retain.
8. Identify items to review post-deployment.

### Analysis hints

This situation may be both an incident and require one or more emergency changes. The incident record captures developments and coordinates response; change records document configuration restoration or access flow restriction.

Determine whether the prior configuration change relates to the authentication errors, whether anomalous alerts indicate an attack, and whether restoration reintroduces a previously fixed hazard. Authorized leaders must weigh the least impactful option to halt harm and maintain service.

Checks may include verifying configuration state, testing authentication within appropriate scope, inspecting access rights, and watching alerts. Rollback or stop conditions must be predefined. Post-deployment, verify error rates, assess incident scope, check integrity, and update residual risk.

## 26. Knowledge check

**Question 1.** When should the emergency change process be used?

- A. When the requester wants to finish work faster.
- B. When evidence shows waiting for the normal process could significantly increase impact or risk.
- C. When a project is behind schedule.
- D. When avoiding keeping change records.

Answer: **B**. Urgency must be substantiated and classified per organizational criteria.

**Question 2.** Does an emergency change eliminate impact assessment and approval authority requirements?

Answer: **No**. The workflow may be compressed, yet appropriate assessment, authorized approval, checks, monitoring, and evidence remain required.

**Question 3.** How does incident response differ from emergency change?

Suggested answer: Incident response coordinates overall incident handling; emergency change manages a specific modification executed to contain, mitigate, or recover.

**Question 4.** Why separate urgency level from deployment risk?

Suggested answer: A highly urgent situation may still require a high-risk change. Teams must weigh the hazard of waiting against the hazard of the change and select appropriate controls.

**Question 5.** When can approval be logged after the action?

Suggested answer: Only when policy predefines a controlled immediate action mechanism, trigger conditions, authorized personnel, scope, and deadlines for supplemental review/approval.

**Question 6.** Does an emergency change need a rollback plan?

Suggested answer: Rollback capability or alternative mitigations must be determined. For irreversible changes, clearly document this and prepare recovery or impact-containment methods.

**Question 7.** What conditions must be met before closing the record?

Suggested answer: Objectives verified, service stable, post-deployment tests completed, temporary privileges resolved, evidence stored, residual risk assigned to an owner, and post-implementation review completed or scheduled under an approved plan.

---

Emergency change governance enables organizations to act swiftly against hazards while retaining accountability and traceability. When urgency is verified, scope is bounded, authority is clear, checks and rollbacks are prepared, outcomes are monitored, and records are reviewed post-deployment, organizations can minimize incident impacts without creating new governance gaps.
