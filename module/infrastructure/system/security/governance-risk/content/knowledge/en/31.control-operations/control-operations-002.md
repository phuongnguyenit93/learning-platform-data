# Executing at the Right Frequency

In the **Control Operations** chapter, executing at the right frequency means performing a control activity according to the designed and approved cadence, timing, or triggering event. Frequency needs to align with the control objective, risk level, rate of asset change, and ability to detect or prevent impacts before they exceed acceptable thresholds.

In the **SECURITY_GOVERNANCE_RISK** module, executing at the right frequency helps the organization ensure that information security controls operate consistently across critical assets and services. A control is only considered to be operating reliably when it has a clear execution schedule, accountable roles, recorded outcomes, addressed deviations, and verifiable evidence. Appropriate frequency supports risk reduction, maintains compliance, supplies data for the Risk Register, and demonstrates control effectiveness to leadership and auditors.

## 1. What is Executing at the Right Frequency?

**Control execution frequency** is the execution of a control according to the cadence defined in the control design or upon triggering events. Frequency may be expressed by time—such as continuous, daily, weekly, monthly, quarterly, or annually—or tied to events such as account creation, configuration changes, employee onboarding, alert detection, or before putting a system into production.

Examples:

- Reviewing privileged accounts every month.
- Reconciling critical access logs every day.
- Checking backups daily and testing restores quarterly.
- Reviewing access permissions when employees change roles or leave the organization.
- Scanning for vulnerabilities on schedule and after deploying major changes.
- Checking vendor access before granting it and upon contract termination.

Executing at the right frequency is not merely completing a task on some arbitrary day. The organization must define the allowed time window, the scope to be checked, outcome quality, handling of missed runs, and evidence proving completion.

## 2. Distinguishing Frequency, Deadline, and Trigger Timing

These three elements are often conflated in processes, leading to controls not being executed at the right time.

| Concept | Meaning | Example |
|---|---|---|
| Frequency | Repetition cadence of the control activity | Review access permissions every month |
| Deadline / due date | Latest point in time by which the activity must be completed | Complete the review before the fifth business day of the following month |
| Execution window | Timeframe within which execution is permitted to still meet the objective | Reconcile logs within 24 hours after the day ends |
| Trigger | Event that generates a control requirement | Review permissions when an employee transfers departments |
| Response time | Maximum time to begin or complete action after a signal | Investigate a critical alert within 30 minutes |
| Review cycle | Interval for re-evaluating the design and frequency of the control | Review access check frequency annually |

A control may be performed monthly yet require completion before a fixed date. Another control may have no fixed cadence and instead be triggered immediately when an event occurs. Therefore, the design must specify both the repetition cadence and the execution deadline.

## 3. Why Does Control Frequency Matter?

Frequency directly affects deviation detection capability, response speed, exposure levels, and operational costs.

- **Early detection:** checking frequently enough helps detect anomalous changes before consequences spread.
- **Reduced exposure time:** access or configuration controls reviewed on time limit how long improper permissions persist.
- **Meeting obligations:** certain policy, contractual, or regulatory requirements mandate specific inspection cycles.
- **Maintaining effectiveness:** controls can degrade over time as systems, users, and threats evolve.
- **Resource allocation:** reasonable frequency focuses effort on critical assets and risks.
- **Generating evidence:** schedules and execution results help prove the control operates as designed.

Too sparse a frequency allows deviations to persist for long periods and increases impact. Too dense a frequency creates costs, alerts, and manual work beyond processing capacity. The goal is to choose a cadence fast enough to address risks and obligations while remaining sustainable.

## 4. Types of Control Frequency

Organizations should classify control triggers to choose appropriate schedules and monitoring mechanisms.

| Execution Type | Description | Example |
|---|---|---|
| Continuous | Control runs constantly or in real time | Blocking non-compliant logins, monitoring configuration changes |
| Scheduled / periodic | Executed on a fixed cycle | Monthly access reviews, annual vendor reviews |
| Event-driven | Executed when an event is recorded | Revoking permissions upon employee resignation |
| Transaction-based | Executed per transaction or individual case | Approving privilege changes before granting |
| Sampling | Testing a representative sample per period | Sampling access provisioning records quarterly |
| Threshold-triggered | Executed when an indicator crosses a set level | Investigating when failed logins exceed a threshold |
| Hybrid | Combines periodic schedules with events or thresholds | Quarterly access reviews plus supplemental reviews after incidents |

Continuous controls do not mean humans must manually inspect every event continuously. An automated system can enforce rules continuously, while operators review alerts according to SLAs. Design must separate the frequency of the technical mechanism, monitoring frequency, and alert resolution deadlines.

## 5. Selecting Frequency Based on Risk

Frequency should not be chosen merely because a unit is used to doing things monthly or because a template exists. Frequency must reflect the risk the control is tasked with addressing.

Factors to consider:

1. **Asset criticality:** critical systems and data typically require more frequent controls.
2. **Likelihood and rate of change:** rapidly changing permissions, configurations, and data require corresponding detection mechanisms.
3. **Threat level:** environments with high attack risk may require continuous monitoring or frequent checks.
4. **Impact if the control fails:** risks affecting customers, obligations, or essential operations require short detection times.
5. **Effectiveness of other controls:** are there automated or compensating controls reducing the need for manual checks?
6. **Mandatory requirements:** policies, contracts, or regulations may set minimum frequencies.
7. **Operational capability:** are staffing, tools, data sources, and time sufficient to sustain the schedule?
8. **History of deviations and incidents:** recurring errors or audit findings may require increasing frequency.
9. **Acceptable detection lag:** how long can the organization tolerate before knowing a control failed?
10. **Dependencies and business windows:** activities may only be feasible during maintenance windows or after data finalization.

A useful principle is that frequency must be sufficient to keep exposure time within acceptable limits. If unauthorized access could cause major damage within hours, quarterly access checks will not suffice to detect changes occurring between cycles.

## 6. Determining Frequency by Control Objective

Start by asking what outcome the control must achieve, then determine when it must run to achieve that outcome.

| Control Objective | Frequency Design Approach | Example |
|---|---|---|
| Prevent unauthorized actions | Before or at the time of action | Approval before granting administrative permissions |
| Detect anomalous changes | Continuous or at short intervals | Alerting upon privileged group changes |
| Confirm permissions remain appropriate | Periodic and upon HR changes | Quarterly access reviews and upon role transfers |
| Maintain recovery capability | Frequent checks and periodic testing | Daily backup job checks, quarterly restore tests |
| Meet vendor requirements | Pre-contract, periodic, and upon change | Annual vendor assessment and prior to renewal |
| Ensure secure configuration | Continuous drift detection and periodic review | Daily configuration scans, quarterly baseline reviews |
| Remediate vulnerabilities | By severity and remediation deadline | Daily tracking of overdue critical vulnerabilities |

Frequency must be tied to scope. For example, "quarterly access review" must specify whether it covers all accounts or only privileged, service, vendor accounts, or a specific group of systems. If scope is unclear, the organization might complete the schedule while missing critical portions.

## 7. Designing an Executable Control Schedule

A good control schedule needs to translate frequency into concrete operational milestones.

Each schedule should define:

- Control ID and objective.
- In-scope assets, systems, data, or units.
- Frequency and triggering events.
- Cycle start date and period calculation rules.
- Execution window and completion deadline.
- How holidays, weekends, and maintenance schedules apply.
- Standard time zone and handling of systems running across multiple regions.
- Operator, reviewer, and approver.
- Data sources and tools used.
- Pass criteria, deviation criteria, and actions upon failure.
- Required evidence and retention period.

For example, a monthly access review control may specify:
- Cycle runs from the first to the last day of the month.
- Account list is extracted on the first business day of the following month.
- System owners complete the review within three business days.
- Unneeded permissions are revoked within the defined deadline.
- The reviewer confirms the list, decisions, and revocation evidence.
- Records are stored with the control ID and review period.

The schedule needs rules for when source data is not ready, operators are on leave, systems are down, or due dates fall on holidays. Deadlines should not be shifted automatically without rules and an audit trail.

## 8. Executing at the Right Frequency for Continuous Controls

Continuous controls typically rely on automated tools, yet still require schedule governance and monitoring.

Examples:
- IAM systems automatically enforce password and MFA policies at login.
- Monitoring tools detect unauthorized configuration changes in real time.
- DLP systems inspect data flows during data transfer actions.
- Endpoint management tools evaluate protection status on short intervals.
- SIEM analyzes events continuously and generates alerts per rules.

When designing continuous controls, it is necessary to define:
- Data collection frequency and maximum latency.
- Does the system function if a telemetry source is lost?
- Are rules updated and tested periodically?
- Who receives alerts and what is the resolution deadline?
- How are duplicate or false alerts handled?
- Is there a mechanism to detect if the monitoring tool itself stops or is misconfigured?
- Are logs time-synchronized and protected from tampering?

If a tool stops sending data, a "no alerts" state does not prove that no events occurred. Controls are needed for data source availability, heartbeats, event queues, and alerts when telemetry is disrupted.

## 9. Executing at the Right Frequency for Periodic Controls

Periodic controls typically require coordination among operators, input data, and validators.

An operational cycle should include these steps:

1. **Scheduling:** create periodic tasks, assign owners, and set completion deadlines.
2. **Data preparation:** extract lists or reports from authoritative sources.
3. **Scope validation:** verify that data includes all assets, accounts, transactions, or units requiring review.
4. **Execution:** apply the control procedure as instructed.
5. **Recording results:** mark as pass, fail, exception, or inconclusive.
6. **Deviation handling:** create corrective actions, assign owners, and set due dates.
7. **Verification:** the assigned reviewer confirms results and evidence.
8. **Archival:** store records by control ID, period, and version.
9. **Tracking:** monitor due actions and include results in reporting.

Sending reminder emails should not be treated as evidence that the control was executed. Evidence must reflect the actual procedure, data examined, results, and deviations found.

## 10. Event-Driven Control Execution

Some activities must be executed immediately when an event occurs and cannot wait for the next periodic cycle.

| Event | Control to Trigger | Timing |
|---|---|---|
| New employee onboarding | Role-based provisioning and approval | Before accessing resources |
| Employee role transfer | Review, modify, or revoke old permissions | When the change takes effect |
| Employee termination | Revoke permissions and retrieve devices | Per the defined termination time |
| Critical configuration change | Review, approval, and post-change verification | Before and after deployment |
| Vendor onboarding or offboarding | Due diligence, access provisioning, revocation, and data handling | Before start and upon termination |
| Critical alert detection | Investigation, triage, and response | Per the alert severity SLA |
| Information security incident | Preserve evidence, contain, and assess impact | Immediately when response process triggers |
| Legal or contractual change | Review requirements and related controls | Within the transition period |

Event-driven controls require reliable trigger sources. For example, access revocation upon employee termination depends on accurate HR data and integration between HR, IAM, and operations teams. If the event source arrives late, the control might execute accurately against received data yet still fail to meet the protection objective.

## 11. Handling Missed or Late Executions

A missed control is a signal requiring evaluation, rather than simply marking it complete late and moving on.

When a missed control cycle is detected, it is necessary to:
1. Identify the missed period, scope, and when the control should have completed.
2. Record the root cause: staffing shortage, data error, tool outage, vendor dependency, or unfeasible schedule.
3. Assess the duration during which assets went unmonitored/unchecked.
4. Determine whether immediate make-up execution is needed.
5. Assess risks arising during the missed period.
6. Notify and escalate according to impact severity.
7. Create corrective actions for the root cause.
8. Retain an audit trail of the missed period, decisions, and handling results.

Retroactive evidence should not be fabricated as if the control occurred on schedule. If late make-up execution is performed, the actual date, reason for delay, and results must be recorded. This ensures reports accurately reflect operating effectiveness.

### 11.1. When is Make-Up Execution Needed?

Make-up execution may be appropriate when the activity still holds value and can reduce the risk of the missed period. However, making up the work does not erase the fact that the control missed its deadline.

For example, if last month's access review was missed, the organization can perform the review immediately, check change logs during that interval, and revoke inappropriate permissions. Records must still note that the prior cycle was late and include an impact assessment.

### 11.2. When Must Escalation Occur?

Escalation is required if the missed control relates to:
- Critical assets or data.
- Legal or contractual obligations.
- Critical vulnerabilities or indicators of compromise.
- Privileged access.
- Controls responsible for preventing or detecting severe incidents.
- Repeated misses or lack of resources to perform make-up execution.

## 12. Multi-Period Controls and Cycle Calculation Rules

Phrases like "monthly," "quarterly," or "every 90 days" can lead to different calculations if not defined.

| Description | Points to Clarify |
|---|---|
| Monthly | Fixed day of the month, Nth business day, or interval since prior execution? |
| Quarterly | Calendar quarter, fiscal quarter, or every three months from start date? |
| Every 90 days | Calendar days or business days? Handling of leap years and time zone changes? |
| Annually | Calendar year, fiscal year, or 12 months from prior execution? |
| Continuous | What is the maximum collection and processing latency? Are any outage windows allowed? |
| Event-driven | What is the event source, when does the SLA clock start, and what if the event arrives late? |

The organization must choose one consistent rule and apply it across schedules, reports, and automation tools. If a policy requires "every 90 days," it should not be reinterpreted as "once per quarter," as the two methods can create different time gaps.

Last execution date, next due date, and days since last execution should be tracked. When a period is missed, the cycle should not automatically reset from the late completion date if that creates a longer gap than intended; rescheduling rules must be defined.

## 13. Selecting Frequencies for Control Domains

The frequencies in this table are illustrative examples for design. Organizations must adjust according to policy, applicable obligations, criticality, data, and operational capability.

| Control Domain | Reference Frequency or Trigger | Rationale |
|---|---|---|
| Privileged accounts | Per-request provisioning control; periodic review monthly or quarterly | High privileges can cause major impact |
| Standard user accounts | HR event-driven and periodic review per risk level | Permissions change with roles and needs |
| Critical system logs | Continuous collection; alert review per SLA | Need rapid detection of anomalous events |
| Backups | Scheduled per RPO; check results every run; periodic restore tests | Ensure data can be recovered |
| Vulnerabilities | Scheduled scans and post-change; track remediation per severity | Attack surface changes frequently |
| Secure configuration | Automated drift detection; periodic baseline review | Limit persistence of insecure configurations |
| Critical vendors | Pre-contract due diligence; continuous monitoring per SLA; periodic and pre-renewal review | Third-party risk shifts with services |
| Awareness training | At hiring, periodically, and upon role or threat changes | Maintain appropriate understanding and behavior |
| Incident response plan | Periodic review, post-incident, and after major changes | Ensure procedures remain relevant |
| Disaster recovery | Periodic technical testing and planned exercises | Confirm actual recovery capability |

Examples should not be copied as rigid rules without assessing context. A transactional system with high change velocity and high impact may require more frequent reviews than a rarely changing internal system.

## 14. Role Assignment in Control Operation

Frequency can only be achieved when responsibilities are clearly delineated.

| Role | Responsibilities |
|---|---|
| Control owner | Defines objective, scope, frequency, pass criteria, and evidence; monitors overall effectiveness |
| Control operator | Performs activity on schedule or trigger, records results, and reports deviations |
| Reviewer | Checks completeness, accuracy, and evidence of the execution |
| Approver | Approves outcomes or exceptions within authority |
| Asset / system owner | Provides asset information, scope, and dependencies |
| Risk owner | Assesses impact when a control is missed or fails; decides risk treatment within authority |
| GRC / control assurance | Tracks schedules, aggregates metrics, checks record quality, and reports |
| IT / Security Operations | Maintains tools, data sources, automated schedules, and fixes technical errors |
| Unit manager | Ensures resources, resolves dependencies, and addresses overdue items |
| Internal audit | Independently evaluates control design and operation within scope |

The operator does not necessarily have to be the control owner. Separating roles prevents situations where one person executes, self-verifies, and self-concludes that a control is effective without proper oversight.

## 15. Evidence for Each Execution

Evidence must prove that the control was executed in the right period, within the right scope, and following the right procedure. A simple checkmark or "Completed" status alone is usually insufficient.

An execution record should contain:

| Field | Content |
|---|---|
| Control ID | Stable control identifier |
| Execution ID | Unique identifier for the execution instance |
| Control period | Specific month, quarter, date, or trigger |
| Scope | Assets, systems, accounts, transactions, or units checked |
| Timestamp | Start and completion times, time zone |
| Operator | Person or service account that executed |
| Procedure | Steps or rules applied |
| Data source | Input report, system, or dataset |
| Result | Pass, fail, exception, not applicable, or inconclusive |
| Deviations | Description of findings, severity, and ticket links |
| Reviewer | Independent or authorized validator |
| Evidence | Logs, reports, screenshots, queries, or minutes |
| Follow-up actions | Owner, due date, and remediation status |

Evidence needs attribution, timestamps, scope, and appropriate access permissions. For automated evidence, information about rule versions, jobs, configurations, or queries that produced the output must be preserved.

## 16. Checking Execution Quality

Completing on schedule does not guarantee meeting the control objective. Execution quality must also be checked.

An execution can be evaluated against these criteria:
- On period and within the execution window.
- Complete scope, without omitting assets or subjects.
- Complete input data with a clear source.
- Procedure followed using the correct version.
- Results evaluated against approved criteria.
- Deviations recorded and routed for handling.
- Evidence is retrievable and protected from unauthorized modification.
- Reviewer possesses appropriate authority and independence.

If an account list used for review omits service accounts or vendor accounts, the review may be on schedule yet incomplete in scope. If a backup job runs successfully but restore capability is not tested, the organization has not proven data can be used when needed.

## 17. Automating Schedules and Execution Monitoring

Control management systems can automatically generate tasks, send reminders, collect results, and alert on overdue items. Automation reduces omissions but also introduces risk if schedules or configuration data are incorrect.

Capabilities to consider:
- Generating schedules based on frequency and start date.
- Auto-assigning operators by role.
- Pre-deadline reminders and overdue escalations.
- Creating event-driven tasks from HR, IAM, CMDB, or change systems.
- Collecting results via API, SIEM, IAM, EDR, backup, or other platforms.
- Detecting jobs that fail to run, fail execution, or lack data.
- Logging history of changes to schedules, owners, and criteria.
- Generating reports by Control ID, period, unit, and risk level.

The automation mechanism itself must be checked:
- Time synchronization and time zones.
- Handling of holidays and fiscal calendars.
- Detecting disabled or altered jobs.
- Controlling administrative access to schedules and rules.
- Retaining execution logs and results.
- Does re-running prevent duplicate record creation?
- When an integration breaks, who is accountable and within what timeframe is it resolved?

A job's success status should not be treated as the sole evidence. Input data, outputs, and error alerts must be verified to prove the control actually meets its objective.

## 18. Managing Frequency Exceptions

There may be cases where a control cannot run on schedule due to system downtime, missing data, owner absence, or external dependencies. Any variance from the approved frequency must be managed.

An exception record should capture:
- Control ID and affected period.
- Original frequency or deadline.
- Reason execution is not possible.
- Affected scope and duration.
- Risk arising from missing the cycle.
- Compensating measures.
- Accountable owner and approver.
- Deadline to restore the standard schedule.
- Evidence and review date.

Exceptions should not be used to legitimize repeated skipping of controls. If a schedule is unfeasible, the control owner needs to revisit the design, resources, or automation. If changing frequency increases risk or violates mandatory requirements, it must be escalated to the proper authority.

## 19. Example: Monthly Privileged Account Review

An enterprise operates a payment system and customer database classified as critical. Privileged accounts can change when staff switch teams, vendors provide support, or new projects deploy.

**Control objective**

Ensure only accounts with valid need and approval maintain privileged permissions; permissions no longer needed are revoked promptly.

**Frequency design**

- Provisioning: per request, must be approved before granting.
- Revocation: triggered by HR events or contract termination.
- Periodic review: monthly for privileged accounts on critical systems.
- Login monitoring: continuous, alerting per approved rules.

**Monthly execution process**

1. IAM team extracts the privileged account list from the authoritative source.
2. Control operator reconciles against HR rosters, vendor lists, and in-scope systems.
3. Asset owner or delegate confirms each account is still needed.
4. Accounts lacking justification or no longer needed have revocation requests created.
5. IAM team executes revocations and retains logs.
6. Reviewer checks a sample or all cases against designed criteria.
7. Control owner confirms results, deviations, and open actions.
8. Period records are archived with execution date, participants, and evidence.

**Handling delays**

If the validator is absent, records must route to an authorized backup. If IAM data is incomplete, the unverified scope must be noted, risk assessed, and escalated when critical accounts are involved. Do not mark complete before verifying the list.

**Evidence**

Retain timestamped account lists, confirmation results, revocation tickets, IAM logs, review evidence, and approvals. Reports must show total in-scope accounts, accounts reviewed, orphaned accounts without owners, and permissions revoked.

This example shows that monthly periodic controls must combine with event-driven controls and continuous monitoring. A monthly cycle does not replace immediate revocation when an employee resigns.

## 20. Metrics for Evaluating Execution Frequency

Metrics need to reflect timeliness, coverage, quality, and remediation outcomes.

| Metric | Reference Measurement | Meaning |
|---|---|---|
| On-time execution rate | Runs completed within window / total runs due in period | Measures schedule compliance |
| Missed rate | Runs not executed / total runs due | Detects interrupted controls |
| Scope coverage rate | Subjects checked / total in-scope subjects | Measures completeness |
| Evidenced execution rate | Runs with compliant evidence / total runs reported complete | Measures verifiability |
| Deviation detection rate | Runs finding deviations / total runs executed | Tracks control outcomes; requires contextual analysis |
| Deviation resolution time | Time from detection to remediation or decision | Measures processing speed |
| Automated job success rate | Runs succeeded and verified / total expected runs | Measures automation reliability |
| Frequency exception rate | Periods waived or rescheduled / total periods due | Tracks variance from design |
| Recurrence rate | Repeated deviations with same root cause / total deviations | Evaluates root cause remediation effectiveness |
| Detection lag | Time from deviation occurrence to detection | Evaluates exposure from control cadence |

Denominators, data sources, measurement periods, and handling of not-yet-due items must be defined. A high completion rate does not necessarily prove control effectiveness if scope is missing or results go unverified. A high deviation detection rate may indicate strong detection or a problematic environment; evaluate alongside severity and trends.

## 21. Reviewing and Adjusting Frequency

Frequency needs to be revisited when operating conditions change. An old schedule should not be kept merely because it has been used for years.

Events triggering a review:
- Asset criticality is upgraded or downgraded.
- Incidents, audit findings, or repeated violations occur.
- Missed execution rates rise or resources become insufficient.
- Technology or automation tools change.
- Threats or exploitation speeds change.
- New legal, customer, or contractual requirements arise.
- Business processes or vendors change.
- Other controls are added or removed.
- Data shows current frequency does not detect deviations early enough.

When increasing or decreasing frequency, it is necessary to:
1. Describe the issue and evidence leading to the proposal.
2. Assess impact on detection capability and exposure time.
3. Check mandatory requirements and risk appetite.
4. Determine cost, resources, and automation feasibility.
5. Submit for approval at the appropriate authority level.
6. Update control documentation, schedules, and systems.
7. Notify operators and reviewers.
8. Monitor post-change results to confirm the new frequency is appropriate.

Frequency must not be reduced solely to lower workload without an impact assessment. Nor should frequency be increased without defining who processes the output, as doing so can create larger alert and ticket backlogs.

## 22. Common Mistakes

- **Writing only "periodically" without defining the cycle:** operators do not know the completion date or window.
- **Failing to distinguish frequency from deadline:** activities run monthly without a clear completion cutoff.
- **Choosing frequency by habit:** ignoring criticality and risk velocity.
- **Using periodic schedules for immediate events:** improper permissions or incidents persist until the next review cycle.
- **Not defining scope:** completing the schedule while missing accounts, systems, or vendors.
- **Treating job success as control effectiveness:** failing to verify input data and outcomes.
- **Not detecting stopped jobs:** lacking heartbeats or telemetry source monitoring.
- **Marking completion retroactively:** distorting compliance history and reporting.
- **Extending schedules without approval:** creating gaps where controls do not run as designed.
- **Not handling missed periods:** deviations persist without risk assessment.
- **Ignoring time zones and holidays:** automated schedules run at the wrong time or miss windows.
- **Not reviewing frequency:** design no longer fits current environments and threats.
- **Measuring only timeliness:** ignoring quality, coverage, and control effectiveness.

## 23. Self-Check on Frequency Design and Operation

When designing or reviewing a control, check:

1. Are the control objective and addressed risk clearly defined?
2. Is the frequency continuous, periodic, event-driven, transaction-based, or threshold-triggered?
3. Are due dates, execution windows, time zones, and holiday rules clear?
4. Is the scope of assets, data, accounts, or transactions complete?
5. Does the frequency align with criticality, rate of change, and impact if missed?
6. Are the operator, reviewer, and accountable owner clear?
7. Are data sources and tools monitored for completeness and availability?
8. Do outcomes have pass criteria, deviation criteria, and follow-up actions?
9. Do missed or late runs have a process for recording, risk assessment, and escalation?
10. Does evidence prove correct period, scope, and execution quality?
11. Do metrics measure timeliness, coverage, quality, and detection lag?
12. Are there review triggers and cycles to adjust frequency when context changes?

Executing at the right frequency keeps controls operating steadily and aligned with the pace of risk change. When schedules are clearly defined, responsibilities are assigned, scope is verified, results are validated, and missed periods are handled transparently, the organization can maintain control effectiveness, reduce exposure time, and demonstrate operation according to design.
