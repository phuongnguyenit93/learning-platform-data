# Risk Treatment Plan

## 1. What is a Risk Treatment Plan?

A **risk treatment plan** is a document capturing the decisions and actions an organization will execute to modify risk levels, along with accountable individuals, resources, deadlines, expected outcomes, and methods to verify effectiveness. The plan turns risk assessment outputs into assignable, trackable, and testable work.

In information security risk governance, identifying a scenario rated High only tells the organization it needs attention. To treat it, one must determine what will be done, why that measure is suitable, who holds decision authority, what budget and capabilities are needed, when it will complete, and whether residual risk is acceptable.

For example, an organization rates the risk of vendor administrative account takeover as High. The treatment plan might require migrating to just-in-time access, mandating MFA, restricting connection sources, logging privileged sessions, and running periodic reviews. Each action needs an owner, completion date, acceptance criteria, and evidence. Post-deployment, the organization reassesses the scenario to determine residual risk.

In the **SECURITY_GOVERNANCE_RISK** module, the treatment plan links risk assessment to risk appetite, control selection, accountability assignment, and residual risk tracking. Records must be clear enough for leadership to understand the decision, implementation teams to know the work, and audits to trace both rationale and results.

## 2. Objectives and Scope of the Plan

A solid treatment plan must meet these objectives:

- Bring risk within approved appetite or acceptance thresholds.
- Specify required measures and how they modify likelihood or consequences.
- Assign accountable owners and define decision rights.
- Ensure actions have managed resources, timelines, and dependencies.
- Define target outcomes and evidence used for verification.
- Clarify residual risk, monitoring methods, and acceptance authority.

A plan may cover a single risk, a group of risks sharing a treatment approach, or a control improvement program. Scope must specify relevant assets, processes, units, environments, vendors, and timeframes. If a program spans multiple risks, each risk still requires an individual link to avoid losing visibility over risk levels and accountability.

A treatment plan does not replace risk assessment records, policies, technical designs, project plans, incident response plans, or contracts. It links those documents and records treatment decisions at the risk level.

## 3. Risk Treatment Options

Organizations generally consider four primary treatment directions. Selection must rest on objectives, risk appetite, obligations, cost, timeline, and deployability.

| Option | Meaning | Example in Information Security |
|---|---|---|
| Avoid | Stop, do not start, or alter the risk-creating activity | Not placing sensitive data into a service lacking required protections; retiring end-of-support software |
| Modify / reduce | Implement controls to lower likelihood, reduce impact, or improve detection and recovery | Enabling MFA, restricting privileges, network segmentation, encryption, monitoring, and restore testing |
| Share / transfer | Allocate part of impact or financial responsibility via contracts, insurance, or agreements | Buying cyber insurance; service-level and incident-handling liability agreements with vendors |
| Retain / accept | Keep risk after weighing benefits, costs, and authority | Accepting minor disruption within approved limits, with monitoring and review dates |

Options can be combined. An organization may mitigate most of the risk, share part of financial losses, and accept residual risk. Contractual or insurance transfer never eliminates the organization's responsibilities regarding data, customers, legal obligations, and service continuity.

### 3.1. Selecting Measures by Risk Mechanism

Measures must act upon the causes, pathways, events, or consequences described in the scenario. If risk stems from overly broad access privileges, general awareness training alone may not suffice; adjust the permission model, review accounts, and monitor usage. If the primary consequence is service disruption, tightening authentication alone may fail to address recovery needs.

When choosing measures, ask:

1. At which step does the measure reduce likelihood?
2. How does the measure shrink the scope or severity of consequences?
3. How does the measure speed up detection, response, or recovery?
4. Do any new risks arise from the measure itself?
5. What evidence proves the measure is deployed and operating effectively?

## 4. Required Inputs Before Planning

Before drafting the plan, gather and confirm relevant information:

- **Risk profile:** risk ID, topic, scenario, causes, event, consequences, and scope.
- **Assessment results:** inherent or current risk level, likelihood, impact, confidence, and assumptions.
- **Appetite and thresholds:** criteria defining which levels require treatment, which can be retained, and which tier approves acceptance.
- **Existing controls:** description, owner, scope, operating status, and effectiveness evidence.
- **Mandatory requirements:** legal obligations, contracts, standards, policies, and customer commitments.
- **Deployment context:** architecture, dependencies, vendors, staffing capacity, budget, and ongoing changes.
- **Prior decisions:** exceptions, risk acceptances, open actions, and change history.

If data is incomplete, record gaps and assign someone to verify. For risks with severe consequences or active indicators, interim protective actions may be needed while verification continues. Urgent measures must not stall simply because paperwork is incomplete.

## 5. Treatment Planning Process

### Step 1. Confirm Risk and Treatment Objective

Confirm scenario, assets, affected objectives, current risk level, and acceptance criteria. State the desired target state: reduce likelihood, reduce impact, improve detection, boost recovery capability, or eliminate the risk-creating activity.

Objectives should be concrete and verifiable. Example: "Reduce unauthorized access risk on vendor administrative accounts by permitting only approved sessions with MFA and auto-revoking privileges upon completion" is clearer than "strengthen account security."

### Step 2. Define Target Risk Level

Target level is the risk state the organization aims to reach after executing measures. Objectives must align with approved appetite and acceptance thresholds. They may be defined via qualitative labels, quantitative metrics, or operational criteria.

Not every risk must drop to Low. Some risks may be accepted at Medium if within appetite and monitored; certain mandatory obligations or human-safety impacts may be unacceptable even with low matrix scores. State rationale and approval tier clearly.

### Step 3. Identify Causes and Control Points

Analyze pathways in the scenario to locate intervention points. A scenario can offer multiple control points: reducing threat-actor access likelihood, blocking action success, detecting anomalies, limiting blast radius, or recovering services.

Prioritize measures addressing root causes or risk-creating conditions. Compensating controls such as extra monitoring may be necessary when systems cannot be altered immediately, provided limits and durations are documented.

### Step 4. Develop Options

Present one or more viable options. For each option, describe benefits, costs, timelines, resources, dependencies, operational impacts, and new risks. Compare retaining, mitigating, avoiding, or sharing where relevant.

Do not pick measures just because technology is new or popular. Options must fit the asset, criticality, operating capacity, and root causes of the risk.

### Step 5. Assess Feasibility and Prioritize

Evaluate expected risk reduction, cost, timeline, complexity, deployability, and dependencies. Weigh both control benefits and lifecycle maintenance costs.

When resources are constrained, prioritize by risk level, appetite exceedance, mandatory obligations, urgency, risk-reduction potential, and dependency chains. One action may be a prerequisite for several others; sequence accordingly.

### Step 6. Assign Owners and Resources

Every action must have a primary accountable individual or role, collaborators, resources, and decision rights. Distinguish:

- **Risk owner:** accountable for managing the risk and overseeing the overall plan.
- **Action owner:** responsible for completing a specific action.
- **Control owner:** responsible for designing, operating, and supplying control evidence.
- **Approver:** authorized to approve resources, changes, or risk acceptance.

One person may hold multiple roles in smaller organizations, provided responsibilities are clearly recorded. Avoid listing generic department names without identifying an individual accountable for follow-through.

### Step 7. Define Milestones and Completion Criteria

Break the plan into actions with tangible deliverables, start dates, due dates, dependencies, and acceptance criteria. For long-term actions, define intermediate milestones to track progress and lower risk during the wait.

Completion criteria must specify verifiable evidence. For instance, "MFA enabled" requires an account coverage report, exception list, and test results; "recovery tested" requires the scenario, actual duration, test data, and a pass/fail conclusion.

### Step 8. Approve the Plan

Plans must be approved per the delegation mechanism. Approvers must understand current risk, objectives, costs, expected residual risk, deadlines, and exceptions. If the plan requires major changes or risk acceptance beyond authority, escalate prior to committing execution.

### Step 9. Execute, Monitor, and Update

Track progress, resolve dependencies, and update evidence. When scope, cost, timeline, or expected effectiveness shifts materially, the risk owner must revisit the plan and submit adjustments for approval. If an action misses criteria, do not mark it complete merely because the due date arrived.

### Step 10. Reassess and Handle Residual Risk

Once controls are deployed and backed by evidence, reassess likelihood and impact using the same prior methodology. Determine residual risk, compare against appetite, and request acceptance if needed. If remaining risk still exceeds thresholds, add measures, alter operations, or escalate for a decision.

```mermaid
flowchart TD
    A[Confirm record and risk level] --> B[Set objective and target risk level]
    B --> C[Analyze causes and control points]
    C --> D[Develop and compare options]
    D --> E[Select measures and assign owners]
    E --> F[Approve plan and resources]
    F --> G[Deploy and gather evidence]
    G --> H[Reassess residual risk]
    H --> I{Within appetite?}
    I -- Yes --> J[Submit for acceptance and monitor]
    I -- No --> C
```

## 6. Structure of a Treatment Plan

A practical plan typically contains these information groups:

| Information Group | Content to Record |
|---|---|
| Identification | Risk ID, title, scenario, scope, and owner |
| Assessment basis | Current risk level, likelihood, impact, assumptions, and assessment date |
| Objective | Target risk level, required outcomes, and selection rationale |
| Treatment decision | Avoid, mitigate, share/transfer, retain/accept, or combined |
| Actions | Description, deliverables, priority, status, and acceptance criteria |
| Responsibilities | Risk owner, action owner, control owner, collaborators, and approver |
| Resources | Budget, staffing, tools, vendors, and time |
| Schedule | Start date, due dates, intermediate milestones, and dependencies |
| Verification | Evidence, testing method, verifier, and results |
| Residual risk | Expected level, actual level, assumptions, and acceptance decision |
| Monitoring | KRIs, alert thresholds, reporting cadence, and review conditions |
| Approvals | Approver, date, conditions, duration, and change history |

Not every plan needs the same level of detail. For minor risks, a concise record may suffice. For critical systems or risks exceeding appetite, greater detail on resources, verification, dependencies, and authority is required.

## 7. Prioritizing Actions and Managing Dependencies

One risk may require multiple actions, not all of which need to start simultaneously. Prioritize based on:

- Current risk level and degree of appetite exceedance.
- Impact on sensitive data, critical services, customers, and obligations.
- Likelihood of an event occurring while awaiting remediation.
- Expected risk reduction and measure reliability.
- Implementation time and availability of interim measures.
- Dependencies across teams, systems, contracts, and vendors.
- Implementation cost and long-term operating cost.

For example, to enable just-in-time access for vendors, an organization might first need to standardize identities, integrate a privileged access management system, and approve workflows. While awaiting integration, require manual per-session approvals, restrict connection sources, and review logs daily. Interim measures need an owner, expiration date, and replacement condition.

Distinguish **emergency actions**, **interim measures**, and **long-term solutions**. Interim measures must not persist indefinitely without reassessment and re-approval.

## 8. Estimating Effectiveness, Cost, and Feasibility

When comparing options, weigh both risk reduction and execution costs. Costs may include:

- Initial investment costs: software, hardware, consulting, integration, and migration.
- Operating costs: licenses, staffing, monitoring, maintenance, and training.
- Change costs: deployment downtime, workflow changes, and user support.
- Dependency costs: vendors, platforms, scarce skills, or long-term contracts.
- Opportunity costs: resources unable to support other work during deployment.

Effectiveness can be described by likelihood reduction, consequence reduction, shorter detection time, faster recovery, or improved obligation compliance. Without sufficient quantitative data, use qualitative criteria and document assumptions. Do not cite precise percentage risk reductions without supporting methodology and evidence.

A low-cost option that misses the primary cause can create an illusion of treatment while risk remains high. A technically strong option exceeding operating capacity may fail post-deployment. Evaluate both design effectiveness and maintainability.

## 9. Verifying Implementation and Control Effectiveness

Completing tasks does not mean controls are effective. Distinguish:

1. **Design:** controls are designed to address appropriate causes or consequences.
2. **Implementation:** controls are configured, issued, or put into operation across the intended scope.
3. **Operation:** controls are executed regularly, per procedure, with accountable owners.
4. **Effectiveness:** evidence demonstrates controls achieve objectives under real conditions.

For example, an organization deploys MFA for administrative accounts. Implementation evidence may include policy configuration and account coverage reports. Operating evidence may include authentication logs and exception reports. Effectiveness evidence may include login test results, account recovery workflow tests, and confirmation that no privileged accounts remain outside control scope.

Appropriate evidence types include:

- System configurations, controlled configuration snapshots, deployment reports, and asset lists.
- Logs, alerts, exception handling records, and periodic review results.
- Technical test results, drills, recovery tests, and independent assessments.
- Approved procedures, training materials, attendance logs, and sign-off records.
- Contracts, service agreements, vendor reports, and third-party assessment results.
- Acceptance minutes, change approvals, and control owner sign-offs.

Every piece of evidence needs provenance, creation date, scope, verifier, and storage location. Protect logs and documents according to sensitivity while maintaining version history for audits.

## 10. Residual Risk Assessment and Acceptance Decisions

Upon completing actions, the risk owner must reassess the scenario. Residual risk levels must rest on deployed controls and effectiveness evidence. If an action remains unfinished, record its status clearly and do not credit its full expected effect.

Reassessment steps include:

1. Confirm deployed control scope.
2. Inspect design, deployment, and operating evidence.
3. Reassess likelihood and impact using identical criteria.
4. Record assumptions, limitations, and confidence levels.
5. Compare residual risk against appetite and acceptance thresholds.
6. Submit to the proper authority to accept, require further treatment, or alter the activity.

A risk acceptance decision must include at minimum:

- Residual risk ID and description.
- Risk rating and assessment rationale.
- Acceptance rationale and related benefits or constraints.
- Properly authorized approver.
- Acceptance duration or review date.
- Monitoring conditions, KRIs, and reportable thresholds.
- Additional actions if conditions shift or risk increases.

Risk acceptance does not mean the risk vanished. If risk exceeds appetite or breaches mandatory obligations, an internal decision cannot override those obligations. Escalate, alter the activity, or apply appropriate measures.

## 11. Practical Example: Treating Vendor Administrative Account Risk

### 11.1. Context and Initial Assessment

An organization hires a software vendor to support its order-processing system. The vendor uses remote support accounts with access to production servers. Accounts have MFA, yet remain permanently enabled; access does not auto-expire after sessions; logs are captured, yet lack an off-hours review process.

Risk scenario: if vendor credentials are leaked or misused, unauthorized individuals could log in, alter configurations, or disrupt the order-processing system.

Current rating is categorized as **High** by the team under the internal matrix. This rating is illustrative lesson data; real organizations must use approved scales, evidence, and risk appetite.

### 11.2. Objective and Treatment Options

The objective is to reduce unauthorized access likelihood and limit the duration and blast radius if an account is abused. The team evaluates three options:

| Option | Description | Assessment |
|---|---|---|
| A | Keep standing accounts, increase log monitoring | Fast to deploy, yet leaves privileges active outside actual need |
| B | Just-in-time access, per-session approval, MFA, and source restrictions | Directly addresses access duration and scope; requires integration and workflow changes |
| C | Terminate vendor remote access and shift to on-site support | Eliminates one access path, yet raises time, cost, and may slow incident fixes |

The team selects Option B as the primary solution while using heightened monitoring as a transition measure. Option C is kept in reserve if the vendor fails control conditions or risk still exceeds appetite.

### 11.3. Illustrative Action Plan

| ID | Action | Owner | Deadline | Completion Criteria and Evidence |
|---|---|---|---|---|
| A1 | Review account list, privileges, and server scope accessible by the vendor | System owner | Week 1 | Account list and permission matrix confirmed; exceptions approved |
| A2 | Require per-session approval and just-in-time access provisioning | PAM team | Week 3 | Unapproved sessions rejected; rights auto-expire; grant/revoke logs saved |
| A3 | Restrict connection sources and enforce MFA across all support accounts | Infrastructure and IAM teams | Week 3 | MFA coverage report, access rules, and tests from unauthorized sources |
| A4 | Configure off-hours login alerts and log review | InfoSec monitoring center (SOC) | Week 4 | Alerts tested; on-call rotation, handling workflow, and test records in place |
| A5 | Run privilege revocation and suspected vendor compromise drill | System owner and vendor | Week 5 | Drill minutes, revocation time, check results, and improvement points |

Weekly milestones are illustrative only. Actual plans require concrete calendar dates, assigned individuals, resources, and dependencies. While awaiting A2 completion, the organization may require manual per-session approvals, limit access windows, and review logs after every session.

### 11.4. Verification and Residual Risk Acceptance

Post-deployment, the team verifies all support accounts fall under MFA scope; access is granted per request and auto-revoked; connections from unauthorized sources are blocked; off-hours alerts route to on-call staff; and revocation drills meet target times.

Suppose reassessment shows likelihood drops from High to Low, while impact remains High because a single successful session can still impact production systems. Residual risk maps to Medium on the matrix. The risk owner submits this level to the proper authority against appetite, records conditional acceptance, and continues tracking KRIs. If drills fail or out-of-scope accounts surface, reopen the plan and reassess.

## 12. Tracking Plan Progress and Effectiveness

Plans must track both execution progress and control outcomes. An on-time action that fails to achieve effectiveness remains an issue requiring resolution.

Tracking metrics may include:

- On-time action completion rate.
- Overdue action count and days overdue.
- Rate of actions with complete acceptance evidence.
- Rate of critical controls tested.
- Open exception count and duration.
- Count of residual risks exceeding appetite.
- Shifts in scenario-related KRIs.
- Number of actions requiring rework due to failing criteria.

Do not report completion percentages alone. Reports must highlight which actions missed criteria, root causes, impact on risk level, decisions needing support, and next update dates.

### 12.1. Action Statuses

Statuses can be standardized for consistent reporting across teams:

| Status | Meaning |
|---|---|
| Planned | Identified but not yet started |
| In progress | Currently being deployed |
| Blocked | Blocked by a dependency or pending decision |
| Implemented | Deployed, awaiting verification or sign-off |
| Verified | Tested with evidence meeting criteria |
| Deferred | Postponed by authorized decision with rationale and review date |
| Cancelled | Cancelled by documented decision; impact on risk must be assessed |

Use **Verified** only after completion criteria are checked. If an action is deferred or cancelled, evaluate its impact on risk levels and update the plan.

## 13. Managing Changes, Exceptions, and Overdue Actions

Treatment plans can change when budgets are cut, vendors slip schedules, architectures shift, or measures fall short. Every material change must be logged with rationale, impact, proposer, and approver.

When an action is overdue:

1. Identify root cause and delay duration.
2. Assess whether current risk has risen during the wait.
3. Define interim measures and effective timeframe.
4. Update owners, resources, and revised completion dates.
5. Escalate if risk exceeds thresholds or changes exceed authority.

Exceptions require scope, rationale, compensating controls, approver, expiration date, and closure conditions. Avoid open-ended exceptions or auto-renewals without reassessment.

## 14. Treatment Plan Template

The YAML example below depicts a plan detailed enough for tracking. Illustrative values must be replaced with real data and decisions.

```yaml
treatment_plan_id: RTP-EXAMPLE-01
risk_id: RSK-THIRD-PARTY-ACCESS-01
title: Reduce unauthorized access risk via vendor accounts
scope:
  - Remote support accounts
  - Order-processing production servers
current_risk:
  likelihood: High
  impact: High
  overall: High
treatment_objective: >-
  Restrict support access to approved sessions with strong authentication,
  automated privilege revocation, and off-hours login detection.
target_residual_risk:
  overall: Medium
  rationale: Target falls within threshold requiring risk owner and authorized authority review
treatment_decision: Reduce
actions:
  - action_id: A1
    description: Review accounts, privileges, and server scope
    owner: System owner
    status: Planned
    due_date: 2026-12-10
    deliverables:
      - Confirmed account inventory
      - Permission matrix and exception records
    acceptance_criteria:
      - All support accounts have assigned owners
      - Access privileges are restricted to need
    evidence:
      - Access review report
      - Owner sign-off minutes
  - action_id: A2
    description: Just-in-time provisioning and per-session approval
    owner: Privileged Access Management team
    status: Planned
    due_date: 2026-12-24
    dependencies:
      - A1
    acceptance_criteria:
      - Unapproved sessions are rejected
      - Privileges auto-expire after session
    evidence:
      - System configuration
      - Grant and revocation logs
  - action_id: A3
    description: Off-hours login alerts and on-call workflow testing
    owner: InfoSec monitoring team
    status: Planned
    due_date: 2026-12-31
    acceptance_criteria:
      - Test alerts route to on-call staff
      - Handling logs and response times recorded
    evidence:
      - Alert test results
      - Drill minutes
risk_owner: Order-processing service owner
approver: Authorized management tier per risk appetite
resources:
  budget: Pending confirmation
  teams:
    - System owner
    - Privileged Access Management
    - Information Security Monitoring
milestones:
  - Access review completed
  - Just-in-time access deployed
  - Alerts and drill verified
residual_risk_assessment:
  status: Pending
  likelihood: Not yet reassessed
  impact: Not yet reassessed
  approval: Pending approval
monitoring:
  indicators:
    - Number of off-hours access sessions
    - Percentage of support accounts with just-in-time access
    - Time to revoke access during incidents
  review_trigger:
    - Unauthorized login detected
    - Critical action overdue
    - Vendor access scope changed
last_updated: 2026-12-03
```

Dates and statuses in the example merely illustrate structure. Do not copy them into live records without verification. Due dates must align with project schedules and resource capacity; target risk levels must be confirmed by proper authority.

## 15. Governance Roles and Responsibilities

Treatment plans must align with organizational governance mechanisms:

- **Board of directors or equivalent oversight body:** oversees critical risks, risk appetite, and cases needing senior-level decisions.
- **Executive management:** approves direction, resources, and resolves priority conflicts across units.
- **Risk owner:** holds overall accountability for the risk, plan, reporting, and residual risk assessment.
- **Action owner:** executes assigned actions, updates progress, and provides deliverables.
- **Control owner:** operates controls post-deployment, tracks effectiveness, and stores evidence.
- **Information security team:** advises on measures, technical requirements, testing, and monitoring.
- **Risk management:** guides methodology, checks consistency, and aggregates the plan portfolio.
- **Legal, compliance, and procurement:** supports obligations, contract clauses, and vendor management as needed.
- **Internal audit:** independently assesses processes and evidence within its mandate.

The risk owner is accountable for tracking treatment yet does not necessarily implement every measure personally. Ensure approvers hold authority matching the risk level, budget, and impact of the decision.

## 16. Common Mistakes in Treatment Planning

| Mistake | Consequence | How to Improve |
|---|---|---|
| Writing only "enhance security" | Impossible to assign tasks or verify results | Write concrete actions, deliverables, and acceptance criteria |
| Picking tools before understanding scenarios | Measures miss primary root causes | Link each action to a step in the scenario |
| Not setting a target risk level | Unclear when treatment is sufficient | Check appetite and clearly define acceptance criteria |
| Not assigning an action owner | Tasks fall through cracks or get passed around | Assign one accountable contact per action |
| Lacking budget and resources | Plan is infeasible or repeatedly delayed | Estimate resources and approve before committing |
| Ignoring dependencies | Downstream actions stall over unfinished prerequisites | Log dependencies, milestones, and interim measures |
| Equating deployment with effectiveness | Risk is understated even when controls fail to work | Verify design, deployment, operation, and effectiveness |
| Lowering risk rating before actions finish | Residual risk fails to reflect reality | Reassess only based on controls with evidence |
| Accepting risk without proper authority | Decision is invalid under governance | Identify approval tier and record decision trail |
| Not setting expiration dates for exceptions | Interim measures become permanent states | Set expiration dates, closure criteria, and review schedules |
| Reporting only completion percentages | Masks ineffective actions | Track deliverables, evidence, risk levels, and KRIs |

## 17. Practice Exercise

An online appointment-booking company stores customer contact details and schedules. Risk assessment rates unauthorized API access risk as High because several endpoints lack rate limiting, anomalous logs go unhandled off-hours, and service accounts hold broad data-read permissions. Executive leadership requires a treatment plan for the upcoming quarter.

Build a plan covering these requirements:

1. Write the treatment objective and target risk level, explaining rationale.
2. Propose at least three treatment actions linked to causes and consequences.
3. Identify the risk owner, action owners, and control owners.
4. Sequence order, dependencies, and interim measures while waiting.
5. Provide acceptance criteria and evidence for each action.
6. Propose tracking metrics and escalation conditions.
7. Describe how to assess residual risk and seek acceptance approval.

**Analysis hints:** Objectives may be reducing unauthorized access likelihood and capping data scope readable by service accounts. Actions include rate limiting and authentication at the API gateway; reviewing and narrowing service account privileges under least privilege; setting up alerts and off-hours on-call handling; testing endpoints and drilling credential revocation. Interim measures such as blocking unneeded endpoints, daily log reviews, and capping read scope are needed while awaiting full rollout. Evidence includes gateway configs, permission matrices, logs, test outputs, alert tickets, and acceptance sign-offs. The risk owner is the service owner; action owners may come from API, IAM, and SOC teams. Post-deployment, reassess likelihood and impact, inspect remaining accessible data scope, compare against appetite, and submit to proper authority for a decision.

## 18. Checklist Before Closing a Plan

- [ ] Scenario, scope, and current risk level are confirmed.
- [ ] Treatment objective and target risk level align with appetite.
- [ ] Treatment option is justified and explainable.
- [ ] Each action has deliverables, an owner, a deadline, and resources.
- [ ] Dependencies, intermediate milestones, and interim measures are clearly recorded.
- [ ] Acceptance criteria and evidence are verifiable.
- [ ] The plan is approved under proper authority.
- [ ] Action statuses accurately reflect progress and verification results.
- [ ] Risk is reassessed once controls are operating.
- [ ] Residual risk is compared against appetite and accepted under proper authority if required.
- [ ] KRIs, review schedules, exceptions, and plan-reopening conditions are defined.
- [ ] Decision records and evidence are retained, protected, and retrievable.

## 19. Conclusion

A treatment plan turns risk assessment results into decisions and actions with accountable owners, resources, deadlines, and verification criteria. Plans must begin from scenarios and risk appetite, select measures fitting causes and consequences, manage dependencies, verify control effectiveness, and assess residual risk. When decisions are approved under proper authority, actions carry evidence, and metrics are monitored, the organization can demonstrate systematic risk governance and remain accountable to leadership, customers, or audits.
