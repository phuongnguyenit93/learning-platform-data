# Treatment Status

Within the **Risk Register** chapter, **treatment status** indicates which stage of the governance lifecycle a risk resides in and how far response activities have progressed. Status tells owners, managers, and oversight bodies what is complete, what is pending, which risks are lagging, and when decisions are required.

In the **SECURITY_GOVERNANCE_RISK** module, treatment status connects asset identification, impact assessment, response selection, and residual risk monitoring. A risk register delivers value when every record has a clear status, accountable owner, timeline, approved decisions, and current evidence. Status must reflect real-world posture, support governance decisions, and withstand audit scrutiny.

## 1. What is Treatment Status in a Risk Register?

**Risk treatment status** indicates the management progress of a risk record or its associated response plan. It answers: what is the organization doing about this risk, and what happens next?

Status does not replace the risk assessment itself. A record must track separately:

- **Risk rating:** severity per the assessment methodology—such as Low, Medium, High, or Critical.
- **Risk status:** current lifecycle stage of the risk record.
- **Treatment action status:** progress of each specific remediation task.
- **Control status / effectiveness:** how well controls are designed, deployed, and operating.
- **Acceptance status:** whether a risk acceptance decision has been submitted, approved, expired, or needs review.

For instance, a risk rated **High** can carry a status of **In treatment**, **Pending approval**, or **Accepted with time limit**. Risk rating expresses magnitude; status expresses governance progress. Never collapse both into one label.

## 2. Why Must Status Be Managed?

If a risk register records only titles and scores, the organization struggles to see who is acting, whether tasks are overdue, or which decisions remain pending. Well-managed status enables:

1. Tracking treatment progress from discovery through closure or acceptance.
2. Identifying accountability and who must take the next step.
3. Detecting stalled, overdue, or under-evidenced records.
4. Timely escalation of risks exceeding appetite or affecting critical assets.
5. Distinguishing deployed actions from verified actions.
6. Tracking residual risk after treatment measures finish.
7. Delivering consistent reporting to leadership, risk owners, and auditors.

Status is useful only when paired with clear definitions, transition criteria, updaters, and evidence. An arbitrarily chosen status field without criteria leads units to interpret states differently and distorts reporting.

## 3. Distinguishing Record Status from Action Status

One risk may require multiple treatment actions. Each action has its own progress while the risk record holds an overall status.

For example, an administrative account compromise risk may involve three actions:
- Enable MFA across all administrative accounts.
- Review and revoke unnecessary privileges.
- Test alerting for anomalous logins.

The first action may be complete, the second in progress, and the third blocked awaiting data. The overall risk record stays **In treatment** until all required actions finish, pass verification, and residual risk is reassessed.

| Tracked Object | Question | Example Statuses |
|---|---|---|
| Risk record | Which governance stage is the risk in? | New, Under assessment, In treatment, Monitoring, Closed |
| Treatment action | How far has the specific task progressed? | Not started, In progress, Blocked, Pending validation, Completed |
| Control | How well is the control designed and operating? | Not deployed, Deployed, Operating, Ineffective |
| Acceptance decision | Is risk acceptance approved and still valid? | Pending approval, Approved, Expiring, Expired, Revoked |

Never mark a risk record **Closed** simply because one action finished. Likewise, never assume a control is effective merely because its deployment task moved to **Completed**.

## 4. Reference Status Set for Risk Records

Organizations should tailor a status set to fit their workflows and tooling. The set below serves as a reference model; each status requires a definition and entry/exit criteria.

| Status | Meaning | Typical Transition Conditions |
|---|---|---|
| New | Risk just reported or discovered; triage incomplete | Moves to Under assessment once assigned an intake owner and preliminary scope |
| Under assessment | Verifying scenario, assets, impact, likelihood, and controls | Transitions when assessment suffices to set risk level and risk owner |
| Assessed | Record has confirmed assessment results | Moves to Treatment planned, Pending approval, or Accepted per workflow |
| Treatment planned | Defining response option, actions, resources, and deadlines | Transitions once plan is submitted for approval |
| Pending approval | Plan or acceptance decision awaiting authorized sign-off | Transitions per recorded decision |
| In treatment | Approved actions are being executed | Moves to Pending validation when actions finish |
| Pending validation | Implementer reports completion; design or operating check required | Moves to Monitoring or reassessment upon evidence |
| Monitoring | Measures verified; tracking effectiveness and residual risk | Moves to Closed, Active Acceptance, or Reopened when conditions trigger |
| Accepted | Residual risk accepted by authorized party | Continues monitoring until review date or assumption change |
| On hold / Blocked | Progress halted by dependency or missing decision | Resumes only once blocker is resolved and confirmed |
| Overdue | Mandatory milestone passed without completing action or decision | Requires escalation, remediation plan, or approved adjustment |
| Closed | Record meets workflow closure criteria | Reopens if new information or changes invalidate closure basis |
| Retired | Risk no longer applicable as asset, process, or activity ceased | Retain rationale and link to asset lifecycle record |

It is not mandatory to use every status above. Simpler workflows may combine certain stages, while minimally distinguishing **under assessment**, **in treatment**, **monitoring**, **accepted**, and **closed**.

**Overdue** is best represented as a flag or calculated condition derived from due dates rather than replacing the workflow status entirely. A record can simultaneously be **In treatment** and **Overdue**. This preserves visibility into the actual lifecycle phase while highlighting schedule slippage.

## 5. Status Set for Individual Treatment Actions

Each action requires its own status, completion criteria, and corresponding evidence.

| Action Status | Meaning | Evidence or Condition |
|---|---|---|
| Not started | Action logged but work has not begun | Assignee and target date recorded |
| Scheduled | Timing and resources confirmed | Implementation plan or schedule confirmed |
| In progress | Work actively underway | Progress updates, changes, or interim outputs |
| Blocked | Unable to proceed due to dependency, missing access, or lack of resources | Reason, party needed for support, and unblock plan |
| Pending validation | Implementer reports done; awaiting verification | Implementation outputs and technical evidence |
| Completed | Work satisfies completion criteria | Acceptance evidence or verifier sign-off |
| Cancelled | Action will no longer be executed | Cancellation rationale and replacement or reassessment decision |

An action should transition to **Completed** only when acceptance criteria are met. If the implementer merely reports “done” without verification results, **Pending validation** is more accurate.

If an action is cancelled, the risk does not vanish automatically. The risk owner must evaluate the cancellation's impact and select an alternative option or submit risk acceptance per authority.

## 6. Workflow for Updating Status Across the Risk Lifecycle

### Step 1: Log and Intake

The discoverer creates a record or submits details through established channels. Intake assigns an identifier and records discovery date, reporting source, related assets, and intake contact.

### Step 2: Classify and Assign Ownership

Determine risk category, preliminary scope, urgency, and affected units. Designate a risk owner and assessor. If no owner can be identified, escalate to assign accountability—never leave records in New indefinitely.

### Step 3: Assess and Confirm

Analyze the scenario, threats, vulnerabilities, likelihood, impact, existing controls, and risk rating. Record assumptions, data sources, and confidence levels. The risk owner confirms results or requests clarification.

### Step 4: Select Treatment Option

Evaluate avoid, mitigate, transfer/share, or accept. For each option considered, state rationale, costs, benefits, residual risk, and alignment with risk appetite.

### Step 5: Develop and Approve Plan

Translate the option into actions with assignees, deadlines, resources, dependencies, and completion criteria. Route to the proper authority. While awaiting decision, status must show clearly who is holding the decision and since when.

### Step 6: Implement and Update Progress

Implementers update actions at agreed milestones. If blocked or overdue, record root cause, impact, required support, and revised target date.

### Step 7: Verify and Reassess

Inspect evidence proving measures were deployed and operate effectively. Reassess likelihood, impact, and residual risk. Never lower risk ratings solely because a plan was marked complete.

### Step 8: Monitor, Accept, or Close

If residual risk is accepted, record decision, approver, expiration, and review conditions. If reduced to an acceptable level meeting closure criteria, save evidence and close the record. If ongoing monitoring is needed, maintain Monitoring status with indicators and review schedules.

### Step 9: Reopen Upon Change

Reopen the record if new incidents occur, controls fail, asset scope expands, risk breaches thresholds, or assessment assumptions become invalid. Retain links to prior history and reopening rationale.

Overall flow:

~~~mermaid
flowchart TD
    A["New"] --> B["Under assessment"]
    B --> C["Assessed"]
    C --> D["Treatment planned"]
    D --> E["Pending approval"]
    E -->|Approved| F["In treatment"]
    E -->|Revision requested| D
    E -->|Risk accepted| G["Accepted"]
    F --> H["Pending validation"]
    H -->|Unsatisfactory| F
    H -->|Verified| I["Monitoring"]
    G --> I
    I -->|Meets closure criteria| J["Closed"]
    I -->|Risk changes| K["Reopened"]
    K --> B
    F -->|Blocked or overdue| L["Escalate and unblock"]
    L --> F
~~~

## 7. Status Transition Rules and Control Gates

Every status change requires explicit conditions. The table below illustrates key control gates.

| Status Transition | Minimum Condition | Reference Confirmer |
|---|---|---|
| New → Under assessment | Preliminary description, scope, and intake owner exist | Coordinator or risk manager |
| Under assessment → Assessed | Scenario, assets, impact, likelihood, and risk owner exist | Assessor and risk owner |
| Assessed → Treatment planned | Risk level and decision needs established | Risk owner |
| Treatment planned → Pending approval | Actions, resources, deadlines, and target residual risk defined | Risk owner or submitter |
| Pending approval → In treatment | Valid approval decision and prerequisites satisfied | Approver or controlled workflow |
| In treatment → Pending validation | Implementer submits completion evidence | Action owner |
| Pending validation → Monitoring | Verification confirms control meets criteria and risk reassessed | Control owner or independent verifier |
| Monitoring → Accepted | Residual risk acceptance approved by proper authority | Risk owner and approver |
| Monitoring → Closed | Closure criteria met, evidence stored, no mandatory open actions | Risk owner per workflow |
| Closed → Reopened | New data or changes invalidate closure basis | Risk owner or risk manager |

Never permit status changes solely by picking a dropdown value. At critical gates, the system should enforce required fields, documents, or sign-offs before allowing transition.

## 8. Managing Overdue, Blocked, and Escalated Items

A delayed record is not just a schedule issue. While a risk persists unaddressed, the organization may exceed appetite or remain exposed to threats.

### Overdue

An action is overdue when its due date passes without meeting completion criteria. Record:
- Original due date and current due date.
- Days overdue.
- Reason for delay and impact on the risk.
- Accountable person and parties needed for support.
- Interim compensating measures while awaiting completion.
- Leadership level notified and related decisions.

Never erase original due dates upon extension. Preserve original date, revised date, approver, and rationale.

### Blocked

An action is blocked when unable to proceed due to technical dependencies, budget shortfalls, missing permissions, vendor delays, or external decisions. The record must state unblocking conditions and who can resolve them.

### Escalation

Escalate when:
- Risk exceeds approved appetite or limits.
- Critical actions are overdue or prolongedly blocked.
- Signs of an active incident appear or impact rises rapidly.
- Compensating controls fail.
- Owners are unresponsive or lack authority.
- Exceptions or acceptance decisions near expiration without a follow-up plan.
- Risks span multiple units, customers, or mandatory obligations.

Escalations must specify the issue, impact severity, decision needed, recipient, response deadline, and evidence. Never send a bare “overdue” alert without stating the expected action.

## 9. Managing Risk Acceptance Status

Risk acceptance is a distinct governance decision—not a default bucket when no one acts. Records must clearly state:
- Inherent risk and residual risk.
- Rationale for acceptance and alternatives evaluated.
- Authorized approver.
- Scope and validity period of acceptance.
- Compensating controls or monitoring indicators.
- Conditions triggering reassessment of the decision.
- Expiration date and person accountable for tracking.

Dedicated decision statuses can be used:

| Acceptance Status | Meaning |
|---|---|
| Not submitted | No acceptance request submitted |
| Pending | Submitted, awaiting decision |
| Approved | Approved within defined scope and timeframe |
| Rejected | Denied; alternative treatment option required |
| Expiring | Approaching review or expiration date |
| Expired | Decision no longer valid |
| Revoked | Decision withdrawn due to changed conditions or assumptions |

When a decision expires, the record does not automatically move to **Closed**. The risk owner must reassess the risk and submit the next plan. Where risk exceeds limits or involves mandatory obligations, internal acceptance cannot substitute for compliance requirements.

## 10. Status Data Fields in the Risk Register

A risk register should capture enough fields to track status, accountability, timelines, and evidence. These can be organized into the following groups.

| Group | Data Fields | Purpose |
|---|---|---|
| Identification | Risk ID, risk title, record version | Lookup and historical linking |
| Classification | Risk category, asset, service, criticality | Scope and prioritization |
| Assessment | Inherent rating, current rating, residual rating, risk appetite | Track risk levels across stages |
| Accountability | Risk owner, action owner, control owner, updater | Establish responsibility |
| Status | Risk status, action status, acceptance status | Separate record, task, and decision progress |
| Timelines | Identified date, assessment date, start date, due date, review date | Track record age and overdue status |
| Planning | Treatment option, actions, dependencies, resources, completion criteria | Track execution |
| Decision | Approver, approval date, conditions, rejection or extension rationale | Prove authority |
| Monitoring | KRI, thresholds, frequency, measurements, and alerts | Track risk level shifts |
| Evidence | Links to documents, logs, tests, confirmations | Support verification and audit |
| Closure | Closure reason, reassessment result, confirmer, closed date | Prove closure conditions |
| History | Before/after statuses, timestamps, modifier, rationale | Reconstruct treatment history |

Not all fields need to reside in one flat table. Risk Register, Treatment Plan, Control Register, and Approval Log can be separate tables linked by stable IDs so users can trace complete history.

## 11. Roles and Responsibilities for Updating Status

| Role | Responsibilities |
|---|---|
| Discoverer / Reporter | Supplies initial details and new factual updates |
| Risk manager / coordinator | Validates records, standardizes statuses, and sends milestone reminders |
| Risk owner | Accountable for assessment, plan, overall progress, and residual risk |
| Action owner | Updates progress and supplies evidence for assigned actions |
| Control owner | Confirms control design, deployment, and operating effectiveness |
| Approver | Approves plans, exceptions, or risk acceptance within authority |
| Unit leadership | Resolves resources, dependencies, and above-authority items |
| Risk governance function | Aggregates trends, checks data quality, and produces reports |
| Internal audit | Independently assesses record reliability and evidence within scope |

Implementers can update action progress, while the risk owner remains accountable for the risk's overall status. Separating these permissions prevents data-entry personnel from unilaterally declaring a risk controlled.

## 12. Update Cadence and Freshness Rules

Update frequency should depend on risk level, rate of change, and treatment stage.

| Level or Situation | Reference Frequency | Rationale |
|---|---|---|
| Critical risk or signs of active threat | Per developments, potentially daily or more often | Rapid decisions and continuous tracking needed |
| High risk in treatment | Weekly or per action milestone | Early detection of delays and scope shifts |
| Medium risk | Per governance cadence, e.g., monthly | Track progress and controls |
| Low risk under monitoring | Per appropriate cadence, e.g., quarterly | Keep current at reasonable cost |
| Time-bound acceptance decision | Per decision conditions and prior to expiration | Prevent decisions lapsing unreviewed |
| Blocked or overdue action | Upon changes and at escalation checkpoints | Track unblocking and risk impact |

These intervals are illustrative. Organizational policy must set practical schedules aligned with risk severity and operational capacity.

Each update should record:
- Timestamp and updater.
- Previous and new status.
- Reason for change.
- New progress or evidence.
- Changes in risk level, scope, or assumptions.
- Next action, assignee, and deadline.

Even when nothing changed, a periodic confirmation such as “reviewed, no change” proves the record was checked on schedule. Never leave old statuses sitting unconfirmed without knowing whether they represent current reality or stale data.

## 13. Conditions for Closing and Reopening Records

### Closure Conditions

A record should be closed only when:
1. Risk and scope are clearly defined.
2. Mandatory actions are complete or covered by a valid alternative decision.
3. Implementation and verification evidence is stored.
4. Residual risk has been assessed.
5. Residual risk is within permissible limits or properly accepted by authorized authority.
6. No unresolved exceptions, obligations, or mandatory actions require keeping the record open.
7. Risk owner or authorized delegate confirms closure.
8. Closure rationale and date are recorded in history.

Closing a record does not mean the risk can never return. If context shifts or controls degrade, reopen the record or open a linked successor record.

### Reopening Conditions

Reopen a record when:
- A similar incident recurs.
- A control previously deemed effective fails subsequent testing.
- Asset, data, or service scope expands.
- Vendors change or new dependencies emerge.
- New threats or vulnerabilities alter the scenario.
- Residual risk breaches appetite or thresholds.
- An acceptance decision expires, is revoked, or loses valid assumptions.
- Audit findings show the record was closed on insufficient grounds.

When reopening, preserve prior history, log the rationale, and link new events or evidence. Never wipe history to make the record appear continuously open.

## 14. Example: Tracking Treatment Status of a Critical Server Vulnerability Risk

An organization detects a critical vulnerability on a server processing customer data. The server is classified critical and connects to core business systems.

**Logging and Assessment**

A record is created with Risk ID, affected server, vulnerability description, discovery source, system owner, and risk owner. Initial status is **New**, moving to **Under assessment** as InfoSec verifies versions, exploitability, and impact scope.

Once assessment finishes, the record moves to **Assessed** rated High. The risk owner selects mitigation via patching plus interim measures while awaiting the maintenance window.

**Planning and Approval**

The plan comprises three actions:
- Test the patch in a staging environment.
- Deploy the patch during the maintenance window.
- Scan to verify remediation and run post-deployment functional tests.

Each action has an owner, due date, dependencies, and acceptance criteria. The record moves to **Pending approval** and transitions to **In treatment** only after change approval is granted.

**Progress Updates**

Patch testing finishes. Production deployment slips due to a vendor dependency, so that action is flagged **Blocked** and **Overdue**. The risk owner documents root cause, impact, compensating controls such as restricted access and heightened monitoring, and escalates to unit leadership.

**Verification and Monitoring**

Once patched, implementers submit change logs and scan results. The control owner confirms the vulnerability is remediated, yet the record remains **Pending validation** until independent checks pass. After reassessing residual risk, the record moves to **Monitoring**.

If residual risk is acceptable and no mandatory actions remain, the risk owner may propose closure per workflow. If the vulnerability recurs or the patch introduces defects, the record reopens linked to new test results.

This example shows why individual action progress, overall risk status, and risk rating must be tracked separately. Installing a patch alone does not prove the risk is treated; verification and reassessment are mandatory.

## 15. Status Reporting and Dashboards

Dashboards should help viewers quickly grasp workload, progress, risk backlogs, and decision points. Useful views include:

- Records by status and risk level.
- Actions in progress, blocked, overdue, or pending validation.
- Records lacking a risk owner or action owner.
- High/Critical risks lacking an approved plan.
- Acceptance decisions expiring soon or already expired.
- Record age and dwell time in each status.
- On-time action completion rate.
- Reopened records and root causes.
- Residual risks exceeding appetite or thresholds.
- Records lacking timely updates or evidence.

Dashboards must support drill-down to underlying records. A total count of **In treatment** records obscures severity unless broken down by risk rating, age, and action status.

Clearly define rate denominators. For example, on-time completion rate should divide by actions due within the period—not all open actions—if the latter skews results.

## 16. Metrics for Evaluating Status Management Quality

| Metric | Reference Measurement | Meaning |
|---|---|---|
| Owner coverage rate | Records with risk owner / total open records | Measures accountability clarity |
| On-time record update rate | Records confirmed in period / records due for update | Measures data currency |
| On-time action rate | Actions completed on time / actions due in period | Measures execution effectiveness |
| Overdue action rate | Overdue actions / open actions | Surfaces backlogs |
| Mean time in status | Total time in status / records passing through status | Identifies workflow bottlenecks |
| Overdue pending-approval rate | Records waiting past threshold / records pending approval | Evaluates decision bottlenecks |
| Verified completion rate | Completed actions with verified evidence / actions reported done | Measures acceptance rigor |
| Reopened record rate | Reopened records / records closed in period | Evaluates closure quality and context shifts |
| Expired acceptance rate | Expired unreviewed acceptance decisions / decisions coming due | Detects risks lacking valid governance decisions |
| Unescalated appetite breach rate | Appetite breaches lacking escalation / total appetite breaches | Evaluates adherence to reporting paths |

Metrics must be read in context. A high reopen rate may stem from shifting conditions or weak closure criteria. A high overdue rate may indicate resource constraints, external dependencies, or unrealistic plans. Diagnose root causes before setting improvement targets.

## 17. Evidence and Change History

The system must capture enough audit trail to reconstruct the treatment journey. On every status transition, record:
- Record ID and modified object.
- Previous status and new status.
- Actor and timestamp.
- Reason for transition.
- Decision or approver if required.
- Links to evidence.
- Next action and deadline.

Evidence may include assessment reports, treatment plans, approvals, change tickets, system logs, scan results, test records, monitoring reports, and risk acceptance records.

Update and approval permissions must be controlled. Prevent implementers from editing history, deleting overdue flags, or altering approval dates without leaving a trace. Corrections for data entry mistakes must go through an audited workflow with documented reasons.

## 18. Common Mistakes in Status Management

- **Conflating status with risk level:** using “High” in place of treatment progress.
- **Tracking only overall status:** failing to see which individual actions are lagging or blocked.
- **Marking complete without verification:** lacking evidence that controls genuinely operate.
- **Closing records as soon as a plan is approved:** skipping implementation and residual risk assessment.
- **Treating silence as acceptance:** moving records to Accepted without a valid decision.
- **Dropping due-date history:** extensions wipe out visibility into original slippage.
- **Failing to assign owners:** backlogs accumulate with no accountable person.
- **Creating too many statuses:** users fail to understand nuances and update inconsistently.
- **Omitting transition criteria:** each unit invents its own interpretation of statuses.
- **Failing to reopen records on new data:** the risk register falls out of sync with current risk.
- **Building count-only dashboards:** hiding severity, age, and pending decisions.
- **Not updating after vendor or asset changes:** statuses and plans rely on stale assumptions.

## 19. Self-Check for Status Management Processes

When building or reviewing a risk register, check:

1. Are record status, action status, risk rating, and acceptance status tracked separately?
2. Does each status have a clear definition and entry/exit criteria?
3. Does every record have a risk owner and every action have an action owner?
4. Are identified dates, assessment dates, deadlines, and review dates retained?
5. Do overdue and blocked items capture reasons, resolvers, interim measures, and escalation paths?
6. Do acceptance decisions capture approvers, scope, duration, and review conditions?
7. Do completed actions require evidence and appropriate independent verification?
8. Does closing a record require residual risk assessment and proper-authority confirmation?
9. Is there a mechanism to reopen records when incidents, controls, or contexts change?
10. Do dashboards and metrics accurately reflect progress, age, risk severity, and evidence quality?

Managing treatment status transforms the risk register from a static log into an active coordination and oversight tool. When statuses are clearly defined and backed by owners, timelines, decisions, and evidence, the organization can spot bottlenecks, escalate promptly, verify treatment effectiveness, and account credibly for residual risk.
