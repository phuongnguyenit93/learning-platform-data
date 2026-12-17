# Risk Owner and Action Owner

A single risk can span multiple departments, systems, and vendors. Information Security may identify the scenario, IT may implement technical measures, business operations may modify procedures, and Legal may advise on obligations. Without establishing who is accountable for managing the overall risk and who is responsible for completing each action, the risk register easily degrades into a list of issues with no one driving resolution. Two roles clarify this distinction: the **risk owner** and the **action owner**.

The **risk owner** is accountable for managing an assigned risk within their scope: understanding the scenario and impact, ensuring a treatment plan exists, tracking progress, reviewing residual risk, and escalating issues to the appropriate authority. The **action owner** is responsible for executing a specific action in the treatment plan—such as deploying MFA, updating access revocation workflows, testing recovery, or completing a vendor assessment. One risk can have multiple action owners, but each action needs one clear point of accountability.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, risk appetite definition, impact assessment, and response selection to residual risk monitoring. Separating risk owner and action owner connects governance decisions with actual execution: the overall accountable party maintains end-to-end visibility of the risk, while task implementers have concrete objectives, deadlines, and evidence requirements. This separation supports resource allocation, handling delays, proper-authority approvals, and accountability to leadership or auditors.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the responsibilities of the risk owner and action owner in risk management.
- Distinguish risk ownership from asset ownership, control operation, and action execution.
- Determine who is suitable to serve as risk owner based on authority, business understanding, and ability to manage impact.
- Assign an action owner to each action with clear scope, deliverables, deadlines, and completion criteria.
- Delineate responsibilities among the risk owner, action owner, control owner, asset owner, and other participants.
- Track progress and handle dependencies, delays, and action scope changes.
- Determine who holds authority to accept residual risk and when escalation is required.
- Document ownership, decisions, and evidence in the risk register.

## 1. Who is the Risk Owner?

The **risk owner** is an individual or role designated by the organization as accountable for managing a specific risk within their scope of authority. The risk owner ensures the risk is understood, assessed, treated, and monitored; coordinates with stakeholders; reviews changes that may increase or decrease risk levels; and escalates decisions to higher levels when exceeding their authority.

The risk owner does not necessarily execute every control or action directly. This person needs sufficient understanding of the affected operations, authority to mobilize or propose resources, ability to coordinate across units, and authority to bring issues to the appropriate decision-making level.

Examples:

- For an order service disruption risk, the head of the unit owning the service may serve as risk owner because they understand customer and business impacts.
- For a financial reporting misstatement risk caused by unauthorized data modification, the finance business lead or process owner may be assigned ownership under the governance model.
- For a customer data unauthorized access risk, the head of the unit responsible for the service or data may act as risk owner, while Information Security supports assessment and controls.
- For a critical vendor risk, the service owner or vendor relationship owner may be accountable for overall risk management.

### Ownership Means Accountability, Not Personal Blame

The term “owner” does not imply the person caused the risk or must resolve every root cause alone. A risk can stem from multiple conditions and multiple units. A risk owner is designated to ensure someone coordinates and stands accountable for management decisions—not to assign blame.

The risk owner is also not automatically the legal owner of the asset or authorized to accept every level of risk. Decision authority must follow the governance charter, delegation of authority matrix, risk appetite, and applicable obligations.

## 2. Who is the Action Owner?

The **action owner** is an individual or role assigned responsibility for completing a specific action to treat a risk, close a gap, or satisfy a governance condition. The action owner organizes the work, coordinates implementers, manages deadlines and dependencies, reports progress, supplies evidence, and provides early warning when an action is at risk of missing its deadline.

Examples:

- The IAM team lead is assigned as action owner for integrating employee offboarding access revocation with the HR system.
- The infrastructure manager serves as action owner for testing data recovery and recording the results.
- The procurement manager serves as action owner for adding security and incident notification clauses to vendor contracts.
- The business process owner serves as action owner for updating transaction approval steps and training staff.

An action owner needs to know clearly what outcome the action must produce, what scope is covered, who must participate, the deadline, and how completion is demonstrated. Placing a person's name next to a vague description like “enhance security” does not constitute manageable task assignment.

### One Action May Have Multiple Contributors

An action owner can coordinate multiple engineers, specialists, vendors, or supporting teams. However, the record needs one single point of final accountability for the action so situations do not arise where everyone participates yet no one owns completion.

If an item is too large, produces multiple independent deliverables, or spans multiple phases, split it into smaller actions. Each action needs its own owner, deadline, completion criteria, and evidence.

## 3. Distinguishing Risk Owner and Action Owner

The two roles are closely linked yet answer two distinct questions:

- **Risk owner:** Who is accountable for ensuring the risk is managed and appropriate decisions are made?
- **Action owner:** Who is responsible for completing the specific task assigned to treat the risk?

| Aspect | Risk Owner | Action Owner |
|---|---|---|
| Object of ownership | An assigned risk or group of risks | A specific treatment action or deliverable |
| Focus | Overall risk management and decision-making | Execution, coordination, and completion of the action |
| Primary responsibilities | Understand risk, select/propose treatment, monitor, and escalate | Plan details, implement, report progress, and provide evidence |
| Time horizon | Throughout the risk lifecycle | From action assignment until verification and closure |
| Cardinality | Each risk should have one formal risk owner | One risk may have multiple action owners across multiple actions |
| Decision authority | Per risk management authority; may submit risk acceptance | Per work execution authority; cannot implicitly accept risk |
| Outcome | Risk is properly managed, assessed, and reported | Action meets criteria, has evidence, and is verified |
| When delayed | Assess impact on the risk, adjust, or escalate | Explain root cause, propose remediation, and update completion forecast |

### Simple Example

A risk is logged: former employees' accounts may retain application access because the revocation workflow is unsynchronized.

- Risk owner: head of the unit owning identity management or the relevant service, accountable for ensuring the risk is addressed.
- Action owner 1: HR systems lead integrates termination events into the notification feed.
- Action owner 2: IAM team lead automates privilege revocation across in-scope applications.
- Action owner 3: Application owners review residual accounts and confirm results.
- Action owner 4: Information Security checks sample evidence and verifies control effectiveness per plan.

The risk owner tracks all actions, resolves dependencies, and determines whether residual risk is acceptable or must be escalated. Each action owner is accountable for their assigned deliverable.

## 4. Distinguishing from Other Ownership Roles

Multiple types of owners can appear in a risk record. Without clear definitions, organizations easily misassign responsibilities or assume one role covers everything.

| Role | Accountable / Responsible For | Does Not Automatically Mean |
|---|---|---|
| Risk owner | Managing a risk and related decisions within authority | Person who caused the risk, asset owner, or implementer of all actions |
| Action owner | Completing a specific treatment action | Risk owner or someone authorized to accept risk |
| Asset owner | Value, purpose, classification, and protection requirements of an asset | Risk owner for every risk touching that asset |
| Information / data owner | Business requirements and governance of information or datasets | Operator of the system storing the data |
| System owner | Scope, operation, configuration, and dependencies of a system | Business risk decision-maker in all cases |
| Control owner | Designing, maintaining, and monitoring a control | Risk owner for all risks the control supports |
| Control operator | Executing a control per defined schedule and procedure | Ultimately accountable for control design |
| Process owner | Objectives, efficiency, and governance of a business process | Sole risk owner for every risk within the process |
| Risk coordinator | Supporting methodology, aggregating, and updating risk records | Authorized to decide on or accept risks |

### Example of the Differences

A customer database has the customer business lead as data owner, the data platform manager as system owner, and the access control lead as control owner. Unauthorized access risk may be assigned to the service-owning executive as risk owner. Implementing access reviews may be assigned to the IAM team lead as action owner. These roles may sit within the same unit or different units, but responsibilities must be recorded separately.

## 5. Selecting the Right Risk Owner

Selecting a risk owner should be based on ability to manage impact and authority—not solely on who discovered the risk or who holds the deepest technical expertise.

### Understands Operations and Consequences

The assignee must understand the affected objectives, processes, services, customers, and assets. They must be able to explain why the risk matters, the consequences of inaction, and the trade-offs of changing operations.

### Holds Coordinating Authority or Access to Decision-Makers

The risk owner needs the ability to mobilize relevant units, propose resources, prioritize actions, and escalate issues to decision-makers. If they lack direct authority, a clear sponsorship and escalation path must exist.

### Holds Corresponding Business Accountability

Prioritize the person accountable for the affected service, process, or objective. A technical risk does not automatically belong to IT if the primary consequences fall on business operations. Conversely, risks on shared platforms may require ownership at the technology service management level, coordinating with consuming units.

### Can Sustain Ownership

The risk owner needs sufficient time, capability, and positional stability to track the risk. If the assignee is leaving their role or only temporarily involved, designate a backup and handover workflow.

### No Unmanageable Segregation-of-Duties Conflict

For risks tied to an activity operated by the same individual, the organization should consider independent review mechanisms or higher-level approval. This does not mean an operator can never be a risk owner; what matters is that risk acceptance decisions and effectiveness checks retain appropriate independence.

### Avoid Choosing an Owner Merely by Title

Seniority alone does not guarantee the person understands the scope or has the capacity to act. Designations must specify which risks fall under their ownership, their authority, responsibilities, and reporting expectations. An executive may own enterprise-level risks, while a process manager owns specific unit-level scenarios.

## 6. Selecting an Action Owner and Writing Assignable Actions

The action owner should be someone capable of organizing execution of a specific deliverable, accessing resources, and coordinating dependent parties.

### Criteria for Selecting an Action Owner

- Holds authority or ability to coordinate work within the action's scope.
- Understands the technology, process, or business workflow requiring change.
- Can access necessary personnel, budget, tools, and vendors.
- Can supply evidence and status updates on schedule.
- Has an escalation path when encountering blockers or scope changes.
- Never assign an action outside someone's authority without an executive sponsor.

### Actions Must Be Outcome-Oriented

A well-defined action should state:

1. **Verb and outcome:** implement, configure, review, update, test, verify, or train to produce a concrete result.
2. **Scope:** which systems, data, processes, units, account groups, or vendors are covered.
3. **Completion criteria:** verifiable conditions confirming the action meets requirements.
4. **Evidence:** configurations, logs, minutes, test reports, reconciliation lists, or approval sign-offs.
5. **Deadlines and milestones:** completion date, intermediate checkpoints, and dependencies.
6. **Resources and coordination:** participating teams, budget, tools, and decisions required.

Example:

- Vague: “Improve account controls.”
- Assignable: “The IAM team lead reviews all privileged accounts across the three in-scope production applications, confirms business owners for each account, revokes accounts no longer needed, and stores the reconciliation report and approvals by the agreed date.”

### Splitting Large Actions into Deliverables

“Deploy centralized access management” may involve design, integration, piloting, phased rollout, exception handling, and operations. If one person cannot manage all deliverables or if milestones carry separate dependencies, split it into distinct action items and assign an owner to each part. The risk owner continues tracking the overall plan.

## 7. Risk Owner Responsibilities Across the Risk Lifecycle

The risk owner does not appear only when the risk enters the register. Ownership spans identification, assessment, treatment, monitoring, and closure or transition.

| Stage | Risk Owner Responsibilities | Outputs or Evidence |
|---|---|---|
| Identification | Confirm the risk is in scope and the scenario is meaningful to objectives | Risk statement, scope, and owner recorded |
| Assessment | Ensure impact, likelihood, controls, and assumptions are examined | Assessment results and rationale |
| Prioritization | Compare against risk appetite, thresholds, and criticality | Priority level and escalation requests if needed |
| Option selection | Evaluate avoid, mitigate, share, or accept within authority | Treatment decision and rationale |
| Planning | Ensure actions have owners, deadlines, resources, and criteria | Risk treatment plan |
| Implementation | Track action owners, dependencies, progress, and blockers | Status reports and unblock decisions |
| Verification | Ensure evidence exists and appropriate effectiveness checks occur | Design/operating verification results |
| Reassessment | Review residual risk and impact of changes | Updated assessment, acceptance or escalation decision |
| Monitoring | Monitor indicators, exceptions, incidents, and review triggers | Risk reports and follow-up actions |
| Closure or handover | Confirm closure conditions, transfer owner, or archive record | Closure/handover approval and decision history |

The risk owner may delegate data updates or meeting scheduling, but must not let overall accountability become blurred. If the risk owner changes, conduct a formal handover covering the scenario, assessment, decisions, open actions, and next review date.

## 8. Action Owner Responsibilities Across the Action Lifecycle

The action owner is responsible for turning treatment decisions into verifiable outcomes.

### Upon Receiving the Action

Confirm understanding of the objective, scope, completion criteria, deadline, resources, dependencies, and authority. If the action is unfeasible or poorly defined, raise it immediately with the risk owner to adjust before starting.

### Execution Planning

Break the work into steps, identify implementers, schedule tasks, manage dependencies, apply change controls, and manage implementation risks. For actions affecting production systems, data, or critical services, follow existing change approval and deployment workflows.

### Progress and Issue Reporting

Report status at the agreed cadence. If there is a risk of missing the deadline, budget shortfall, unmet dependency, or scope change, the action owner must report early, stating the root cause, impact, and options. Do not wait until the due date to report that the action cannot be completed.

### Providing Evidence

Submit evidence to the risk owner or verifier. Evidence must demonstrate that the exact in-scope target was addressed, criteria were met, and provenance is traceable. A standalone configuration screenshot may be insufficient if it omits system identity, timestamp, scope, or operator.

### Handover and Closing the Action

Upon completion, the action owner updates the outcome, attaches evidence, documents exceptions, and hands over to operations if needed. An action is closed under the workflow only when the designated verifier or approver accepts the outcome. An action owner marking “done” does not automatically mean the risk has been reduced or is acceptable.

## 9. Relationship Among Risk Owner, Action Owner, and Control Owner

A risk may be treated by improving one or more controls. In that case, distinguish the person managing the risk, the person executing the project/action, and the person sustaining the control post-deployment.

| Role | Before Change | During Implementation | After Change |
|---|---|---|---|
| Risk owner | Confirms need and treatment option | Tracks risk, makes decisions, or escalates issues | Assesses residual risk and monitors trends |
| Action owner | Defines deliverables, plan, and resources | Executes change, tests, and saves evidence | Hands over results, resolves open defects |
| Control owner | Defines control requirements and operating criteria | Participates in design, testing, and acceptance | Maintains, monitors, and reports control effectiveness |
| Control operator | Describes how the control is currently executed | May participate in testing or training | Executes the control per schedule and procedure |

For example, the action owner deploys a privileged access management tool. Once the project ends, the control owner is responsible for operating the provisioning, review, and revocation processes; control operators execute daily tasks. The risk owner continues monitoring whether the control effectively reduces the target risk scenario.

Never conclude a deployment project without someone accepting operational ownership of the control. An installed tool without an operating budget, monitoring owner, or alert-handling procedure may fail to deliver sustained effectiveness.

## 10. Sample RACI for Risk and Action Management

RACI helps delineate who executes (**Responsible**), who holds final accountability (**Accountable**), who provides input (**Consulted**), and who receives updates (**Informed**).

- **R – Responsible:** directly executes the work or coordinates producing the output.
- **A – Accountable:** holds final accountability for the activity's outcome; there should be one clear A per activity.
- **C – Consulted:** provides input before or during execution.
- **I – Informed:** receives updates on progress or results.

The matrix below is illustrative and should be adapted to the organization's structure and delegation matrix:

| Activity | Risk Owner | Action Owner | Control Owner | Risk / Security | Authorized Leadership |
|---|---|---|---|---|---|
| Confirm scenario and business impact | A | I | C | R/C | I |
| Assess risk level and controls | A | C | C | R | I or C |
| Propose treatment option | A/R | C | C | C | I or C |
| Approve plan within authority | A | C | C | C | I |
| Approve above authority or accept high risk | R/C | I | C | C | A |
| Develop detailed action plan | C | A/R | C | C | I |
| Implement action | I/C | A | R/C | C | I |
| Maintain control post-deployment | I/C | C | A | C | I |
| Verify action evidence | A/C | R | C | R/C or assurance | I |
| Assess residual risk | A/R | C | C | C | I or A if above threshold |
| Report overdue risks | A/R | R/C | C | C | I or A by severity |

RACI does not replace formal approval authority. Distinguish the proposer, independent verifier, and risk acceptor. For severe risks, having the risk owner self-assess and self-approve may not satisfy independence requirements; a higher approval tier or assurance mechanism is needed.

## 11. Recording Risk Owner and Action Owner in the Risk Register

The risk register should reflect ownership at both the risk level and the action level. Avoid having a single “Owner” column for all responsibilities, as readers cannot tell who manages the risk versus who executes the work.

### Risk-Level Fields

- Risk ID and risk statement.
- Affected objectives, assets, processes, and units.
- Risk owner and owner's unit.
- Backup/delegate or escalation path when the owner is absent.
- Likelihood, impact, and risk rating assessments.
- Existing controls and control owners.
- Treatment option and selection rationale.
- Residual risk, acceptance authority, and decision date.
- Status, review date, and update triggers.

### Action-Level Fields

- Action ID and linked Risk ID.
- Action description and expected deliverable.
- Action owner and executing unit.
- Contributors, change approvers, and dependencies.
- Start date, completion deadline, and intermediate milestones.
- Priority, resources, and status.
- Completion criteria and required evidence.
- Verification status, verifier, and closure date.
- Delay reasons, extension approvals, and risk impact.

### Sample Record

| Field | Example |
|---|---|
| Risk ID | R-IAM-021 |
| Risk statement | Because the access revocation workflow is unsynchronized, terminated employees' accounts may retain application access, leading to unauthorized access to internal data. |
| Risk owner | Director of HR and Identity Platform Services |
| Current assessment | High per internal rating scale |
| Treatment | Mitigate by integrating termination events, automated revocation, and access reviews |
| Action ID | A-IAM-021-01 |
| Action | Integrate termination feed from HR into IAM system and verify revocation across in-scope applications |
| Action owner | IAM Team Lead |
| Due date | Approved date in the plan |
| Completion criteria | In-scope accounts reconciled; privileges revoked within SLA; sample test passed; exceptions have owner and deadline |
| Evidence | Integration results, revocation logs, test report, and exception list |
| Verifier | Control owner or assurance function per workflow |
| Residual risk | Reassess after verifying control effectiveness and scope |

The example does not prescribe universal ratings or timelines for all organizations. Values must be determined per approved methodology, risk appetite, and plans.

## 12. Tracking Progress and Handling Overdue Actions

Actions can slip due to budget constraints, vendor dependencies, competing priorities, architectural changes, or unrealistic initial criteria. Monitoring should enable early detection of impacts on the risk.

### Action Statuses Need Clear Definitions

| Status | Suggested Meaning | Update Condition |
|---|---|---|
| Planned | Assigned but not yet started | Owner, scope, deadline, and plan exist |
| In progress | Actively being executed | Progress update and next milestone recorded |
| Blocked | Halted by an unresolved dependency or missing decision | Reason, impact, and unblocker recorded |
| At risk | Likely to miss deadline or fail criteria | Forecast, remediation options, and decision date recorded |
| Completed – pending verification | Action owner reports done, awaiting verification | Evidence and completed scope submitted |
| Verified / Closed | Outcome verified and accepted per workflow | Criteria met, evidence stored, and closer recorded |
| Cancelled / Replaced | Action cancelled or replaced by another action | Rationale and approval recorded; risk reassessed |

Status names may vary across systems, but must be clearly defined. Do not use “Completed” for both self-reported completion by the action owner and independently verified completion.

### When an Action Risks Missing Its Deadline

The action owner should notify the risk owner before the due date if a delay is foreseeable. Information should cover root cause, completed work, remaining work, dependencies, risk impact, acceleration or fallback options, and revised completion forecast.

The risk owner evaluates whether the delay pushes the risk above appetite, breaches obligations, or invalidates interim controls. If so, apply temporary compensating measures, adjust scope, add resources, or escalate. Granting an extension does not automatically make the risk acceptable.

### Managing Exceptions and Alternative Actions

If the original action proves unfeasible, the action owner must not unilaterally close it or alter the objective. Present alternative options, impacts, deadlines, and revised criteria to the risk owner. If the change increases residual risk, obtain approval per delegation of authority.

### Tracking Proportional to Risk Level

Reporting frequency should match severity, rate of change, and delay magnitude. High risks or imminent obligations require more frequent tracking than low-impact actions. Do not wait for a scheduled periodic meeting if signs of immediate exposure appear.

## 13. Residual Risk and Acceptance Authority

Completing an action does not mean the risk has disappeared. Controls may not cover the entire scope, may fail under certain conditions, or may only reduce likelihood without eliminating consequences.

### Responsibilities of the Risk Owner

The risk owner ensures residual risk is assessed after actions and controls are verified. They review the risk level against appetite, exceptions, dependencies, non-financial impacts, and mandatory requirements. If within their authority, the risk owner may propose or approve per policy. If exceeding authority, escalate to the authorized decision-maker.

### Action Owners Do Not Implicitly Hold Risk Acceptance Authority

An action owner can confirm technical work is complete, but cannot decide unilaterally that the organization should continue bearing the risk. Someone executing a measure does not necessarily possess the perspective or authority to weigh business impacts, obligations, and risk appetite.

### Conditions for Risk Acceptance Decisions

A risk acceptance record must state the scenario, residual risk level, rationale, options considered, approver, duration, conditions, and review triggers. Acceptance may be time-bound or contingent on additional controls. Never use risk acceptance to bypass mandatory obligations or conceal incomplete actions.

### When Escalation is Required

- Risk exceeds approved appetite or thresholds.
- Potential for severe impact on people, customers, or critical services.
- Legal or contractual obligations are at risk of non-compliance.
- Critical actions are overdue or interim controls fail.
- Disagreement exists regarding impact level, scope, or acceptance authority.
- Risk owner lacks authority or resources to address the risk.

## 14. Changing Risk Owner or Action Owner

Ownership must be maintained through staff turnover, organizational restructuring, or action transfers to another unit.

### Changing the Risk Owner

Changes require approval per policy and a handover record. The incoming owner must receive:

- Risk statement, objectives, assets, and scope.
- Current assessment, assumptions, and evidence.
- Existing controls, control owners, and exceptions.
- Treatment plan, open actions, action owners, and deadlines.
- Approved decisions, residual risk, and acceptance conditions.
- Recent incidents, changes, and review triggers.

Do not merely swap names in the risk register without confirming the new owner understands and accepts accountability.

### Changing the Action Owner

The outgoing action owner must hand over status, remaining tasks, dependencies, documentation, evidence, decisions, and schedule risks. The incoming owner confirms acceptance of the task and deadline. If the transfer introduces delays or alters criteria, the risk owner evaluates the impact.

### Turnover or Unplanned Absence

For critical risks and actions, designate a backup or interim intake mechanism. Review ownership rosters whenever staffing, organizational structure, or vendor contracts change.

## 15. Metrics for Monitoring Ownership Quality

Metrics should evaluate the capability to manage risks and complete actions—not merely count filled-in name fields.

| Dimension | Reference Metric | Meaning |
|---|---|---|
| Risk owner coverage | Percentage of material risks with a designated and confirmed risk owner | Measures clarity of management accountability |
| Ownership quality | Percentage of risk owners with coordinating authority or clear escalation paths | Detects nominal/token owner assignments |
| Action owner coverage | Percentage of open actions with an action owner, deadline, and completion criteria | Measures ability to translate decisions into tasks |
| Timeliness | Percentage of actions completed on time and count of overdue actions | Tracks execution capability |
| Evidence quality | Percentage of actions verified as meeting criteria on first submission | Assesses clarity and execution quality |
| Blocker resolution | Time from reporting blocked/at risk to decision | Assesses ability to clear dependencies |
| Risk review | Percentage of risks reviewed by risk owner on schedule | Tracks continuous ownership |
| Authorized acceptance | Percentage of acceptance decisions with valid approver and expiration | Controls decision authority |
| Handover | Percentage of owner changes with confirmed handover records | Maintains continuity |

Every metric requires a denominator definition, data source, frequency, threshold, and owner. A high on-time action completion rate does not prove risk decreased; also examine evidence quality, control effectiveness, and residual risk levels.

## 16. Practical Scenario: Terminated Employee Account Risk

An organization uses multiple applications to process customer and financial data. When an employee leaves, HR sends notifications to IT via a periodic list. Several vendor-operated applications fall outside the automated revocation flow. An inspection discovers a terminated employee's account still retains active access.

### Identifying the Risk and Risk Owner

Risk statement:

> Because termination notifications and privilege revocation workflows do not fully cover internal applications and external services, former employees' accounts may retain access to unnecessary data or functions, leading to unauthorized access, modification, or disclosure of information.

The executive responsible for identity management services or the HR-to-access process owner is designated as risk owner under the governance model. They confirm application scope, impact, risk level, and treatment approach.

### Decomposing Actions and Assigning Action Owners

| Action ID | Action | Action Owner | Illustrative Completion Criteria |
|---|---|---|---|
| A-01 | Reconcile terminated employee list against accounts in in-scope applications and revoke residual access | IAM Team Lead | List reconciled; unneeded accounts disabled/revoked; exceptions logged |
| A-02 | Add termination events to the HR–IAM integration feed | HR Systems Manager | Test events transmit accurately and generate revocation tasks per approved rules |
| A-03 | Establish application inventory and vendor revocation points of contact | Vendor Manager | Service roster, owners, and contractual revocation confirmations documented |
| A-04 | Implement periodic residual account review control | IAM Control Owner | Procedure, frequency, scope, operator, and review evidence established |
| A-05 | Test control effectiveness post-deployment | Assurance / InfoSec function as assigned | Sample test passes criteria; findings logged and addressed |

The risk owner monitors dependencies across HR systems, IAM, application owners, and vendors. If an action owner is blocked by a missing application inventory, the risk owner coordinates application-owning units or escalates to management.

### Verification and Reassessment

Action owners submit reconciliation lists, revocation logs, integration test results, and review evidence. The verifier checks samples and scope. The risk owner reassesses likelihood and impact once controls operate, reviews remaining service accounts or exceptions, and submits risk acceptance if exceeding authority.

Closing action items does not automatically close the risk. The risk owner must confirm the scenario has been reduced to an appropriate level or escalate the decision to an authorized authority.

## 17. Practical Scenario: Multi-Unit Dependent Remediation Actions

A service disruption risk is rated High because the backup system has never undergone recovery testing. The risk owner is the service-owning executive. The treatment plan involves upgrading storage infrastructure, updating backup procedures, testing recovery, and training on-call operations staff.

Assigning all of this to a single action owner without separating deliverables makes progress hard to track. The organization can assign:

- Infrastructure manager as action owner for storage upgrades and replication configuration.
- Operations process owner as action owner for updating backup schedules and procedures.
- Application team lead as action owner for testing data consistency after recovery.
- Operations manager as action owner for training, drills, and shift handovers.

The risk owner coordinates dependencies and sequencing: full recovery testing cannot occur until configuration and test data are ready. Action owners must align on integration milestones, success criteria, and evidence storage. If one item slips and threatens the overall plan target, the risk owner evaluates resources, interim measures, and escalation.

Post-deployment, the control owner assumes ongoing backup operations and periodic testing schedules. The risk owner tracks recovery outcomes, target recovery times, and residual risk. Action owners can close their project tasks after handover, while risk management and control ownership continue.

## 18. Common Mistakes

**Using one Owner column for both risks and actions.** Readers cannot tell who holds overall accountability versus who executes individual tasks. Separate fields are needed for risk owner and action owner.

**Defaulting the risk discoverer to risk owner.** The discoverer may be an information security specialist lacking authority to manage the affected operations. Select the owner based on business accountability and authority.

**Assigning risk ownership to IT merely because the risk involves technology.** Consequences may fall on customers or business processes. Identify the person accountable for the affected objective and coordinate with IT.

**Assigning an action owner without concrete deliverables.** Vague actions are difficult to track and verify. Specify scope, criteria, deadline, and evidence.

**Having multiple action owners without a single point of contact.** Multiple participants do not equal clear accountability. Each action needs one primary owner and a list of contributors.

**Confusing the action owner with the control owner.** A control implementer may finish their task after the project ends; the control owner must continue sustaining the control. Conduct a clear handover.

**Assuming completing an action means the risk is treated.** The action may be ineffective, insufficient in scope, or unverified. Reassess residual risk.

**Letting the action owner self-accept the risk.** Task implementers do not implicitly hold authority to decide how much risk the organization retains. Follow the delegation of authority matrix.

**Failing to give early notice when an action is delayed.** Delays can invalidate interim controls or push risks above thresholds. Action owners must escalate early and risk owners must assess the impact.

**Changing owners without handover.** Incoming owners may not know assumptions, decisions, and open actions. Require a handover record and acknowledgment of accountability.

**Measuring ownership by counting populated names.** A name alone does not prove the person holds authority or actively tracks the risk. Evaluate authority, action quality, evidence, and risk management outcomes.

## 19. Self-Check Questions

1. What elements of the risk lifecycle is the risk owner accountable for?
2. How does an action owner differ from a risk owner in terms of ownership object and expected outcomes?
3. Why is the person who discovers a risk not necessarily the appropriate risk owner?
4. What attributes must a risk treatment action have to be assignable and verifiable?
5. Distinguish risk owner, action owner, and control owner using an MFA deployment example.
6. If an action owner reports an action cannot finish on time, what information must be communicated and assessed?
7. Why does completing an action not equate to accepting or closing the risk?
8. Who holds authority to accept residual risk and when is escalation required?
9. When the risk owner changes, what information must be handed over?
10. Construct an example featuring one risk owner and at least three action owners for the same risk.

## Conclusion

The risk owner is accountable for managing the risk across its lifecycle—from confirming scenarios and assessments to selecting options, tracking actions, reviewing residual risk, and escalating decisions. The action owner is responsible for completing a specific action with clear scope, deliverables, deadlines, resources, and evidence. A single risk may have multiple actions and multiple action owners, but requires one formal risk owner to coordinate overall governance. Clearly distinguishing both roles from asset owners and control owners enables the organization to translate treatment decisions into trackable, verifiable, and accountable work—while ensuring residual risk acceptance follows proper authority.
