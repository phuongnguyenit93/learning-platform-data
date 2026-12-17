# Risk Mitigation

Risk mitigation is the selection and implementation of measures to reduce the likelihood of a risk scenario occurring, reduce the severity of consequences when an event occurs, or reduce both simultaneously. In information security, measures may include process changes, access control, technical configurations, monitoring, training, backups, incident response, or vendor management.

In the **SECURITY_GOVERNANCE_RISK** module, risk mitigation translates assessment results into actions with owners, resources, deadlines, and evidence. The goal is to bring risk to a level aligned with the organization's risk appetite and tolerance while fulfilling mandatory obligations. A measure is considered effective only when it is properly designed, deployed across the right scope, and backed by evidence showing it operates as intended.

## 1. What is Risk Mitigation?

Risk mitigation is a risk treatment option focused on reducing exposure. An organization can act on:

- **Likelihood:** reducing the opportunity or conditions for a risk event to occur.
- **Impact:** limiting the scope, duration, or severity of consequences if the event occurs.
- **Detection and response capability:** recognizing events earlier, handling them faster, and preventing spread.
- **Recovery capability:** restoring operations, data, or services to reduce prolonged consequences.

For example, to mitigate the risk of employee account takeover, an organization may enforce MFA, reduce access privileges, conduct anti-phishing training, monitor anomalous logins, and establish account lockout procedures. MFA and training affect likelihood; monitoring shortens detection time; account lockout procedures limit impact.

Mitigation does not mean completely eliminating risk. Controls can fail, be bypassed, be misconfigured, or leave certain edge cases uncovered. After deployment, the organization must still assess residual risk, compare it against thresholds, and decide next steps.

## 2. Distinguishing Mitigation from Other Risk Treatment Options

Risk treatment is the process of selecting and executing an option to modify risk. Mitigation is one option among them.

| Option | Purpose | Example |
|---|---|---|
| Avoidance | Do not start or terminate an activity that creates risk | Not deploying a data collection feature if it cannot be adequately protected |
| Mitigation/reduction | Reduce likelihood or impact | Enabling MFA, network segmentation, backups, and monitoring |
| Transfer/sharing | Allocate part of losses or responsibilities to another party | Insurance, indemnification clauses, or outsourcing with clear liability allocation |
| Acceptance | Deliberately retain residual risk within limits and proper authority | Accepting a time-bound low risk with an owner and monitoring |

Transfer does not eliminate all responsibilities. For example, outsourcing system operations to a vendor does not automatically transfer all responsibility for data protection or organizational obligations. Insurance may cover part of financial losses but does not prevent incidents and does not necessarily cover all consequences.

Risk acceptance is likewise not an alternative for ignoring mandatory obligations. An organization cannot self-approve non-compliance with laws, licensing terms, or contract clauses if the obligation source does not allow exceptions.

A treatment plan may combine multiple options. For instance, an organization stops a high-risk feature, reduces access privileges on the remaining part, transfers some operational responsibilities to a vendor, and accepts time-bound residual risk within its authority.

## 3. When Should Mitigation Be Chosen?

Mitigation is appropriate when the organization still needs to perform an activity, yet the current risk exceeds appetite, tolerance, or leadership's desired level. It is also chosen when feasible measures exist to reduce likelihood or consequences.

Common indicators:

- The risk can be reduced through technical or procedural controls.
- The activity must continue because it delivers business value.
- Control gaps have been identified.
- Expected residual risk after planned measures can fall within thresholds.
- Implementation cost, timeline, and operational impact are manageable.
- Obligations or commitments require the organization to apply specific safeguards.

Mitigation should not be assumed as the best option by default. If risk cannot be reduced to an acceptable level, the organization must consider modifying the activity, avoiding the risk, or halting the related operation. If mitigation measures are not immediately feasible, interim controls, deadlines, and an authorized decision are required.

## 4. Starting from a Specific Risk Scenario

Good controls cannot be chosen if the risk is described too broadly. A scenario should state the asset, event, enabling conditions, and consequences to objectives.

A useful structure is:

**Threat source or cause → vulnerability/condition → event → affected asset → consequence.**

Example:

> An attacker uses stolen credentials to access an employee account with customer data export permissions. Because the account lacks MFA and export permissions are overly broad, data may be accessed or exfiltrated without authorization, impacting privacy, contractual obligations, and organizational reputation.

This scenario provides a basis for selecting measures:

- MFA addresses the use of stolen credentials.
- Privilege restriction and export controls reduce the volume of data that can be taken.
- Anomalous data-download alerts support early detection.
- Account lockout and incident response procedures limit access duration.
- Encryption and sharing controls can reduce certain consequences depending on the access path.

If the register only states "data leak risk," the implementation team will struggle to know whether to prioritize protecting accounts, applications, data, or sharing processes. A clear scenario helps target controls to the actual causes and consequences.

## 5. Defining Mitigation Objectives

Before selecting measures, define the desired outcome. Objectives should tie to risk level, assets, scope, and verifiable criteria.

Example objectives:

- Reduce unauthorized access to customer data.
- Limit the number of records exportable in a single session.
- Detect anomalous access within the target timeframe.
- Restore critical services within the approved RTO.
- Ensure all in-scope privileged accounts are managed and reviewed.
- Bring residual risk down to a level aligned with risk appetite and applicable obligations.

The objective should not merely be "deploy tool X." Purchasing and installing a tool is a project output; the governance outcome is reduced exposure and controls operating effectively.

A strong objective typically states:

1. The risk or scenario to be addressed.
2. In-scope assets, systems, and subjects.
3. The likelihood or impact to be reduced.
4. Target level or desired outcome criteria.
5. Deadline and accountable owner.
6. Evidence used for verification.

## 6. Selecting Controls That Address Root Causes

A measure has value only when it addresses the cause or reduces the consequences of a scenario. Controls should not be chosen simply because a tool is popular or easy to buy.

Controls can be grouped by function:

| Control Type | Role | Example |
|---|---|---|
| Preventive | Prevents an event or reduces likelihood | MFA, least privilege, secure configuration, training |
| Detective | Identifies events or deviations | SIEM, alerts, access reviews, anomaly detection |
| Corrective | Fixes state or removes weaknesses | Vulnerability patching, access revocation, configuration remediation |
| Responsive | Limits incident scope and duration | Endpoint isolation, account lockout, response procedures |
| Recovery | Restores data and operations | Backups, redundancy, recovery drills |

A single control can span multiple categories depending on how it is used. For example, network segmentation can prevent lateral movement and limit impact when one zone is compromised. What matters is clearly stating how the control modifies the scenario.

## 7. Evaluating Control Options

For each option, evaluate expected effectiveness, implementation feasibility, and lifecycle cost.

Reference criteria:

- Degree of likelihood or impact reduction.
- Coverage across assets, users, data, and environments.
- Integration capability with current architecture.
- Complexity and required operational capability.
- Procurement, deployment, operation, and maintenance costs.
- Time to operationalize.
- Impact on user experience and business workflows.
- New risks introduced by the measure itself.
- Ability to provide evidence and test effectiveness.
- Dependency on vendors or key personnel.

Options can be compared in a table:

| Criterion | Option A | Option B |
|---|---|---|
| Likelihood reduction | High/medium/low per assessment | High/medium/low per assessment |
| Impact reduction | How consequence scope is limited | How consequence scope is limited |
| Implementation time | Estimate and dependencies | Estimate and dependencies |
| Lifecycle cost | CapEx and OpEx | CapEx and OpEx |
| Business impact | Changes to users and workflows | Changes to users and workflows |
| Effectiveness evidence | Metrics, logs, testing | Metrics, logs, testing |
| Residual risk | Scenario can still occur | Scenario can still occur |

Weighted or composite scores must not obscure mandatory conditions. If a measure is a legal requirement or contractual obligation, high cost does not automatically allow skipping it; the organization must find an appropriate way to meet it or handle it through a valid mechanism.

## 8. Distinguishing Existing, In-Progress, and Planned Controls

When planning, record control status accurately to avoid reporting risk lower than reality.

- **Existing control:** already designed and deployed; operational effectiveness must be verified before crediting risk reduction.
- **New control in progress:** work has started, but full scope is not yet covered or operations are not yet stable.
- **Planned control:** only in a plan or proposal, not yet deployed.
- **Verified control:** supported by evidence showing design, deployment scope, and operation meet defined criteria.

A planned control must not be counted as having already reduced risk. If an MFA rollout will finish next month, current risk must still reflect unprotected accounts until deployment and verification are complete.

Reports should clearly separate inherent risk, current risk, actual residual risk, and target residual risk after the plan. This helps approvers understand both the current state and expected outcomes.

## 9. Determining Design, Implementation, and Operating Effectiveness

A control must be assessed across three dimensions:

1. **Design:** does the measure address the actual causes or consequences of the scenario?
2. **Implementation:** has the measure been applied to the right assets, systems, users, and environments?
3. **Operation:** does the measure function consistently, at the right cadence, and produce expected results?

For example, a policy mandating quarterly access reviews is design evidence. A list of systems configured with review cycles is partial implementation evidence. Completed review records, owner sign-offs, revocation tickets, and sample checks are evidence supporting operating effectiveness evaluation.

| Status | How to Reflect It |
|---|---|
| Inadequate design | Do not expect the control to mitigate the target scenario |
| Adequate design, not deployed | Log the plan; do not lower current risk rating |
| Partially deployed | Credit effectiveness only for verified scope |
| Deployed, no operating evidence | Note limitations; do not assume full effectiveness |
| Operating with evidence | Assess reduction based on results and coverage |
| Exceptions or failures present | Adjust effectiveness rating, add actions, or apply compensating controls |

Checking that a tool is simply "turned on" is not enough. One must verify what the tool covers, whether alerts are handled, whether exceptions are controlled, and whether accountable people perform their duties properly.

## 10. Combining Multiple Control Layers

Defense in depth uses multiple complementary measures so that a single control failure does not immediately lead to severe consequences. Layers should have clear objectives and avoid total reliance on a single point of failure.

Example for mitigating ransomware risk:

- Identity management and MFA reduce the likelihood of account takeover.
- Vulnerability patching and secure configuration reduce entry points.
- Network segmentation limits spread.
- EDR and monitoring detect anomalous activity.
- Independent backups support data recovery.
- Response plans guide containment, investigation, and recovery.

Multiple layers do not automatically guarantee security. If every layer depends on the same administrative account or identity platform, a single shared compromise could disable them all. Independence, dependencies, administrative privileges, and failure resilience must be verified.

## 11. Prioritizing Measures by Risk Level

Organizations often face many risks and limited resources. Prioritization must be grounded in risk level, obligations, impact, and urgency.

Factors to consider:

- Current residual risk relative to appetite and thresholds.
- Severity if the event occurs.
- Legal, contractual, or licensing obligations.
- Critical assets and processes affected.
- Exploitability and current exposure.
- Velocity at which the risk could escalate.
- Feasibility, timeline, and implementation cost.
- Dependencies and risks caused by delay.
- Certainty of supporting evidence.

Priorities may be categorized as critical, high, medium, and low, provided criteria are defined. Risks with severe consequences or mandatory obligations may require immediate handling even if a composite score is not high.

Prioritization should not be based solely on low cost or quick deployment. An easy measure that fails to address the primary cause will not reduce risk as intended.

## 12. Building a Risk Treatment Plan

A risk treatment plan converts selected options into manageable and verifiable tasks.

The plan should include:

- Risk ID and scenario description.
- Treatment objective and current risk level.
- Selected measures and rationale.
- New controls or changes to existing controls.
- Risk owner and action owners for each task.
- Scope, deployment milestones, and deadlines.
- Budget, personnel, tools, and dependencies.
- Implementation risks and interim controls.
- Acceptance criteria and required evidence.
- Expected residual risk and post-deployment verification method.
- Approver, status, and reporting cadence.

Example:

| Action | Owner | Deadline | Completion Evidence |
|---|---|---|---|
| Enable MFA for privileged accounts | IAM | Per approved plan | Scope coverage report, config, and test results |
| Review CRM access privileges | CRM Owner | Per project cycle | Permission list, sign-offs, and revocation tickets |
| Configure bulk data export alerts | SOC/InfoSec | Per approved plan | Alert rules, testing, and handling logs |
| Compromised account lockout drill | Incident Response | Post-deployment | Drill minutes and improvement actions |

Deadlines must be determined according to risk level, capacity, and applicable obligations; the table only illustrates assignment structure, not a mandatory schedule.

## 13. Defining Responsibilities in Mitigation Activities

Risk mitigation requires coordination across roles. Full responsibility should not be pushed onto the information security team if the risk originates in a business process or asset belonging to another unit.

| Role | Responsibility |
|---|---|
| Risk owner | Accountable for the risk, selects or submits treatment options, and monitors residual risk |
| Asset/System owner | Defines protection requirements, asset scope, and coordinates deployment |
| Control owner | Designs, operates, and provides evidence on controls |
| Implementing unit | Completes planned actions, reports blockers and results |
| Information security | Advises on measures, technical standards, monitoring, and appropriate challenge |
| Risk/Compliance management | Supports methodology, consolidates, tracks, and reports |
| Procurement/Legal | Supports contracts, obligations, and vendor terms |
| Approving authority | Approves resources, exceptions, and risk acceptance per authority |
| Internal audit | Evaluates independently; does not take operational ownership of controls it will later audit |

An action may have different people executing the work and holding ultimate accountability. A RACI matrix can clarify roles, provided every outcome has a single accountable owner and clear handoff points.

## 14. Cost-Benefit Assessment

Mitigation cost is more than just the tool purchase price. Full lifecycle costs must be accounted for:

- Procurement, licensing, or subscriptions.
- Integration and deployment.
- Personnel for operation, monitoring, and support.
- Maintenance, upgrades, testing, and training.
- Transition and downtime costs during deployment.
- Vendor lock-in and exit costs.
- Opportunity costs from workflow changes or reduced convenience.

Benefits may include reduced likelihood, reduced loss when an event occurs, shorter recovery time, met obligations, and increased trust. If the organization uses an ALE model, expected loss reduction can be referenced, provided assumptions and uncertainties are documented.

\[
\text{Estimated Net Benefit}
=
\text{Expected Loss Reduced}
-
\text{Control Cost}
\]

This provides only a financial perspective. Decisions must also weigh mandatory obligations, human safety, non-financial impacts, risk appetite, and strategy. A necessary measure should not be discarded merely because estimated financial benefit appears lower than cost.

## 15. Managing Risks Introduced by Mitigation Measures

A new control can introduce other risks. Examples:

- MFA causing mass account lockouts if recovery procedures are not ready.
- Monitoring tools collecting excessive personal data.
- Network segmentation disrupting business connectivity if rules are wrong.
- Centralized backups creating an attractive target for attackers.
- Outsourced security services creating new vendor dependencies.
- Overly rigid approval controls slowing down essential operations.
- Excessive alerts causing fatigue and missed critical alerts.

Before deployment, assess impacts on architecture, processes, privacy, availability, operability, and other controls. Test in an appropriate scope with a rollback plan and authorized change approval.

After deployment, monitor both the original risk and new risks. A measure is beneficial only when overall risk reduction outweighs the risks and costs it introduces.

## 16. Phased Deployment and Change Control

For critical systems, broad changes should not be applied without assessing impact. Deployment can proceed in phases:

1. Define pilot scope and success conditions.
2. Prepare environments, data, and rollback plans.
3. Pilot with a representative group or system.
4. Test functionality, performance, security, and business impact.
5. Record defects, exceptions, and feedback.
6. Adjust configurations or procedures.
7. Approve expansion in waves.
8. Monitor post-deployment and confirm stability.

Every change must follow the organization's change management process. If measures involve privileged access, sensitive data, or critical services, verify approvals, segregation of duties, deployment windows, and failure recovery steps.

Completing installation should not be equated with completing mitigation. Verify that the control is properly configured, covers the intended scope, and delivers target outcomes.

## 17. Interim Controls and Handling Delays

Long-term measures may not be immediately deployable due to budget, vendor, or architectural dependencies. In such cases, evaluate interim controls to reduce risk during the wait.

For example, before completing MFA across all accounts, the organization can restrict administrative access via VPN or controlled jump hosts, reduce the number of privileged accounts, increase monitoring, and require access verification. Interim controls must have an owner, scope, expiration date, and replacement plan.

When an action is delayed:

- Update status and reason.
- Assess whether current risk has increased.
- Verify whether interim controls remain effective.
- Report to proper authority if thresholds are exceeded or obligations are impacted.
- Adjust resources, scope, or plans.
- Record the new target completion date and accountable owner.

Risk levels must not be lowered automatically simply because a plan exists or a deadline was extended.

## 18. Determining Residual Risk After Mitigation

After deployment, the organization must reassess risk based on controls that are actually operating.

Steps:

1. Confirm the scenario and scope remain valid.
2. List deployed controls.
3. Inspect design, deployment scope, and operating effectiveness.
4. Record exceptions, weaknesses, and dependencies.
5. Reassess likelihood.
6. Reassess impact.
7. Apply approved criteria or matrix.
8. Compare residual risk against appetite and thresholds.
9. Identify additional treatment or submit for acceptance per authority.
10. Record review date and reassessment trigger events.

Distinguish expected residual risk from actual residual risk. Expected levels are calculated during planning; actual levels are determined only after controls are deployed and backed by appropriate evidence.

If a control covers only 80% of in-scope accounts, its effectiveness cannot be credited to 100%. If a control works well yet the impact of an incident remains severe, residual risk may still be high.

## 19. Accepting Residual Risk and Authority

When residual risk falls within permissible limits, the risk owner may submit it to the authorized party for acceptance review. The decision must rest on full information and must not be interpreted as the risk having disappeared.

The acceptance record should state:

- Scenario, assets, and scope.
- Risk levels before and after treatment.
- Deployed controls and evidence of effectiveness.
- Remaining risk and boundaries.
- Rationale for accepting rather than treating further.
- Person accountable for monitoring.
- Approving authority and basis of authority.
- Duration, conditions, and review schedule.
- Events that invalidate the decision or trigger reassessment.

Risk acceptance must not be used to bypass mandatory obligations. If risk exceeds appetite, further treatment, activity restrictions, or escalation to higher governance levels is required.

## 20. Monitoring Measure Effectiveness

Mitigation must be monitored after entering operation. Metrics should reflect control outcomes and exposure levels, not just the count of activities performed.

Reference metrics:

| Category | Metric | Meaning |
|---|---|---|
| Coverage | Percentage of in-scope assets/accounts under control | Identifies missed scope |
| Effectiveness | Percentage of critical controls passing checks | Evaluates operation |
| Detection | Mean time to detect events | Measures recognition capability |
| Response | Time to lock accounts / isolate devices | Measures speed of impact containment |
| Remediation | Percentage of actions completed on time | Tracks plan execution |
| Exceptions | Number of overdue or unapproved exceptions | Identifies lingering risk |
| Outcomes | Number of repeat incidents or loss per scenario | Evaluates risk trend |
| Recovery | Percentage of restore tests meeting RTO/RPO | Verifies recovery capability |

Each metric needs a definition, formula, data source, owner, cadence, and action threshold. A good metric must trigger action when results fall short.

"Number of tools installed" or "number of training sessions held" should not serve as the sole proof of effectiveness. Verify whether users completed training, configurations cover the scope, alerts are processed, and risk has actually decreased.

## 21. Evidence of Mitigation Activities

Evidence enables managers, oversight functions, and audits to verify that measures are deployed and operating.

Evidence may include:

- Treatment option selection decisions and resource approvals.
- Treatment plans with owners, deadlines, and completion criteria.
- Control designs, configurations, and deployment documentation.
- Lists of in-scope assets, accounts, or systems.
- Change tickets, approvals, and test results.
- Logs, monitoring reports, and handled alerts.
- Sample inspection results or independent assessments.
- Training records, drill records, and user feedback.
- Residual risk assessments and acceptance decisions.
- Monitoring metrics, exceptions, and corrective actions.

Evidence requires provenance, timestamp, scope, creator or approver, and traceability. A single point-in-time configuration screenshot does not prove continuous control operation. Combine configuration data, logs, and appropriate test results.

## 22. Practical Example: Mitigating Account Takeover Risk

An enterprise uses a CRM system containing customer data. Assessment shows several employee accounts lack MFA, data export permissions are broad, and login alerts are not monitored continuously.

**Scenario:** An attacker obtains credentials via phishing, logs into an employee account, and exports customer data.

**Mitigation objective:** Reduce the likelihood of successful takeover, limit exportable data volume, and shorten detection time.

**Measures:**

1. Enable MFA for in-scope user and privileged accounts.
2. Review and restrict permissions by role.
3. Separate view, edit, and export permissions.
4. Alert on data downloads exceeding thresholds or logins under anomalous conditions.
5. Establish account lockout and investigation procedures.
6. Train users to recognize phishing and report promptly.

**Implementation:** IAM configures MFA; the CRM owner approves roles; SOC monitors alerts; business units confirm access needs.

**Verification:** Inspect account inventories, MFA reports, permission matrices, export logs, alert test results, and handling tickets.

**Residual risk:** Risks of session hijacking, service accounts, or vendor access may still exist. These cases must be recorded and handled separately. Do not conclude the risk is gone just because MFA is enabled.

## 23. Practical Example: Mitigating Ransomware and Service Disruption Risk

An order-processing system faces the risk of ransomware encrypting data and halting operations.

**Objective:** Reduce the likelihood of malware intrusion and spread, while ensuring data and services can recover within approved targets.

**Preventive measures:**

- Patch vulnerabilities and manage secure configurations.
- MFA for administrative accounts and remote access.
- Restrict write and administrative privileges.
- Segment networks across user, server, and backup zones.
- Protect email and endpoints.

**Detective and responsive measures:**

- EDR and anomalous behavior monitoring.
- Alerts for mass encryption activity.
- Endpoint isolation and account lockout procedures.
- Investigation playbooks and incident notification procedures.

**Recovery measures:**

- Independent backups protected against unauthorized modification.
- Periodic restore testing.
- Documented recovery sequence for dependencies.
- Drills to restore service operations.

Results must be verified through patch reports, MFA configurations, segmentation rules, EDR logs, backup logs, and restore test results. If the entire service chain has not been tested for recovery, state the limitation clearly and do not assume RTO has been achieved.

## 24. Overall Risk Mitigation Process

A practical process can be executed in the following steps:

1. Confirm scenario, assets, scope, and current risk level.
2. Define objectives to reduce likelihood or impact.
3. Analyze root causes, existing controls, and gaps.
4. Propose control options or operational changes.
5. Evaluate effectiveness, cost, timeline, dependencies, and new risks.
6. Select an option and identify approval authority.
7. Build a plan with owners, resources, deadlines, and evidence.
8. Deploy, test, and manage changes.
9. Verify design, deployment scope, and operating effectiveness.
10. Assess residual risk and compare against appetite.
11. Treat further or submit for acceptance per authority.
12. Monitor metrics, exceptions, and reassessment trigger events.

~~~mermaid
flowchart TD
    A[Confirm scenario and risk level] --> B[Set mitigation objective]
    B --> C[Analyze causes and gaps]
    C --> D[Propose measures]
    D --> E[Evaluate effectiveness, cost, and new risks]
    E --> F[Select option and approve]
    F --> G[Build plan, assign owners]
    G --> H[Deploy and test]
    H --> I{Do controls meet criteria?}
    I -->|Not yet| J[Remediate or adjust]
    J --> H
    I -->|Met| K[Verify operation]
    K --> L[Assess residual risk]
    L --> M{Within appetite and thresholds?}
    M -->|No| D
    M -->|Yes| N[Accept per authority]
    N --> O[Monitor and reassess]
    O --> C
~~~

The process needs defined stop points and escalation conditions. If controls fail criteria or risk exceeds thresholds, do not close the plan simply because the project ended.

## 25. Common Mistakes

- Choosing tools before clearly describing the risk scenario.
- Focusing solely on likelihood reduction while neglecting impact and recovery.
- Treating mitigation as total elimination of risk.
- Counting planned controls as operating controls.
- Confirming only that a tool is installed without checking scope and effectiveness.
- Assigning full responsibility to the information security team.
- Ignoring new risks introduced by new controls.
- Prioritizing by low cost instead of risk level and obligations.
- Lacking owners, deadlines, or acceptance criteria.
- Failing to prepare interim controls when plans slip.
- Lowering risk scores before obtaining evidence.
- Accepting residual risk beyond authority or without an expiration date.
- Failing to monitor metrics, exceptions, and incidents post-deployment.
- Closing actions before verifying real-world results.

## 26. Mitigation Plan Self-Review Checklist

| Question | Required Evidence or Action |
|---|---|
| Are the scenario and scope clear? | Risk description, assets, systems, and processes |
| Are mitigation objectives measurable? | Likelihood, impact, scope, or time criteria |
| Do measures address the right causes? | Link between scenario, weaknesses, and controls |
| Were multiple options considered? | Comparison of effectiveness, cost, time, and dependencies |
| Are existing and new controls distinguished? | Design, deployment, and operation status |
| Were risks introduced by controls examined? | Impact, privacy, and availability assessments |
| Are owners and authorities clear? | Risk owner, control owner, approver |
| Does the plan have resources and deadlines? | Budget, staffing, milestones, and dependencies |
| Are acceptance criteria specific? | Testing, scope coverage, and evidence |
| Is there an interim plan if delayed? | Compensating controls, deadlines, and escalation |
| Has residual risk been reassessed? | Operating evidence and risk matrix |
| Is the acceptance decision properly authorized? | Approval record and expiration date |
| Is post-deployment monitoring in place? | Metrics, thresholds, reports, and review schedule |

## 27. Learning Outcomes Self-Check

Upon completing this lesson, learners should be able to:

1. Explain risk mitigation and distinguish it from avoidance, transfer/sharing, and acceptance.
2. Write specific risk scenarios as a basis for control selection.
3. Define objectives to reduce likelihood, impact, or recovery time.
4. Select appropriate preventive, detective, corrective, responsive, and recovery measures.
5. Evaluate control effectiveness, cost, feasibility, dependencies, and new risks.
6. Distinguish existing, in-progress, planned, and verified controls.
7. Assess design, deployment, and operating effectiveness.
8. Create a treatment plan with owners, resources, deadlines, and acceptance criteria.
9. Determine residual risk and submit for acceptance under proper authority.
10. Monitor effectiveness using metrics, evidence, and reassessment trigger events.

Risk mitigation helps organizations turn risk assessments into actionable and verifiable measures. When controls are selected based on scenarios, assigned owners, deployed across the right scope, and verified with evidence, organizations can responsibly reduce exposure, explain residual risk, and adjust actions as context changes.
