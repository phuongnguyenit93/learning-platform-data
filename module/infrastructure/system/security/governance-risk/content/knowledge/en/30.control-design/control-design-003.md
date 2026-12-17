# Control frequency

Control frequency determines whether a control is executed continuously, per transaction, upon a triggering event, or on a specific time schedule. Frequency determines how long a risk can persist uncontrolled, when deviations are detected or prevented, the workload on operators, and the volume of evidence to retain. Therefore, frequency is a key attribute of control design that must be chosen based on objectives, risk scenarios, rate of change, and operational capacity.

In the SECURITY_GOVERNANCE_RISK program, control frequency must be tied to assets, risk scenarios, control objectives, control owners, scope, and effectiveness criteria. A well-designed control executed too infrequently can leave a long exposure window. Conversely, executing too frequently can generate cost, alert noise, and cause operators to skip important steps. A good frequency is one that is timely enough to achieve the control objective, sustainable to maintain, and backed by evidence demonstrating execution.

## 1. What is control frequency?

Control frequency is the cadence at which a control activity is performed within a defined scope. It can be described by time, by transaction, or by event. Examples:

- Every time a user logs in remotely, the system requires MFA.
- Every production configuration change request must be approved prior to deployment.
- Daily, the system reconciles backups against completion status.
- Weekly, the control owner reviews unhandled privileged access alerts.
- Monthly, the data owner confirms the list of users with access to sensitive data repositories.
- When an employee leaves or transfers positions, access rights must be adjusted upon the HR event.

Frequency must clearly specify **when**, **how often**, **over what scope**, and **who is responsible**. Phrases like “periodically” or “regularly” are insufficiently clear without a specific cycle or triggering condition.

### 1.1. Frequency is not the name of the control

“Access review” describes the control activity. “Monthly” describes the frequency. “IAM control owner” describes accountability. “Signed review report and revocation tickets” describes evidence. A complete control description must combine these elements.

| Attribute | Question | Example |
|---|---|---|
| Control objective | What outcome must be achieved? | Only individuals with valid business need access customer data |
| Control activity | What work is performed? | Review entitlement lists and revoke inappropriate permissions |
| Frequency | When or how often? | Monthly and upon role change |
| Scope | Who or which assets does it apply to? | User accounts and privileged accounts of production CRM |
| Owner / operator | Who is accountable and who executes? | Data owner is accountable; IAM operator generates reports |
| Evidence | How is execution proven? | Entitlement list, owner sign-off, and handling tickets |

### 1.2. Frequency affects the exposure window

For periodic controls, a deviation can appear right after one check and only be detected at the next. If improper access is granted right after a monthly review, that access can persist for nearly a month before the next check, unless another control detects it sooner.

For per-transaction or event-driven controls, activities are controlled right at the point of occurrence. For example, pre-payment approval can prevent invalid transactions from executing. However, this approach requires the system or process to reliably capture all in-scope transactions.

## 2. Distinguishing control frequency from related frequencies

In practice, several types of frequency are often conflated. They must be separated to avoid recording a testing schedule in place of a control execution schedule.

| Concept | Meaning | Example |
|---|---|---|
| Control execution frequency | How often the control activity is performed | Daily reconciliation of backup status |
| Monitoring frequency | How often control/risk status or metrics are observed | Dashboard refreshes every 5 minutes |
| Control testing frequency | How often independent checking or self-assessment of control effectiveness occurs | Quarterly sample testing |
| Review frequency | How often control design, scope, or need is re-examined | Review control when architecture changes and at least annually |
| Reporting frequency | How often results are aggregated and reported | Monthly control exception report |
| Risk assessment frequency | How often likelihood, impact, or risk rating is re-evaluated | Re-assess after major incidents or per cycle |

For example, a system may enforce MFA on every login, monitor login events continuously, test MFA configuration quarterly, and report MFA coverage monthly. These are four distinct schedules. Quarterly testing does not mean MFA is only enforced quarterly.

### 2.1. Continuous control and continuous monitoring

A continuous control is applied continuously or on every occurrence of an in-scope condition, such as a policy engine automatically denying a non-compliant request. Continuous monitoring is the continuous observation of states or events to detect changes, deviations, or signs of anomalies. A control can run continuously yet lack adequate monitoring; conversely, a system can continuously monitor a process where the control activity itself still runs only on a schedule.

### 2.2. Scheduled execution and event-driven execution

Scheduled controls run at defined times or cycles. Event-driven controls are triggered by specific changes or conditions, such as employee offboarding, onboarding a new asset, a vendor changing access rights, or discovering a critical vulnerability. Many controls need both: periodic reviews for population-wide checks and event-driven actions for timely response.

## 3. Control frequency models

Not every control suits a daily or monthly schedule. One or a combination of the models below can be selected.

| Model | Description | Suitable examples | Considerations |
|---|---|---|---|
| Continuous / always-on | Continuous enforcement or evaluation mechanism | Policy enforcement, blocking insecure configurations | Requires failure monitoring, bypass checks, and platform dependencies |
| Per transaction / per request | Executed on each transaction or request occurrence | Payment approval, access check prior to access | Must cover all transaction flows and fail safely |
| Event-driven | Triggered upon a defined event | Revoke privileges when an employee leaves | Must receive complete events and have a handling SLA |
| Real-time / near real-time | Processed immediately or close to event time | Token checks, blocking anomalous access | Must define acceptable latency |
| Batch | Processed in grouped batches | Nightly reconciliation of transactions or account lists | Latency depends on batch collection and run timing |
| Daily | Performed every day or every business day | Checking critical jobs, reviewing high-priority alerts | Must define holidays and completion cutoff times |
| Weekly | Performed weekly | Reviewing exception queues or temporary privileges | May be unsuitable for privileges with high immediate impact |
| Monthly | Performed monthly | Confirming role-based access entitlements | Must define data cutoff dates and response deadlines |
| Quarterly | Performed quarterly | Control owner reviews, checking low-volatility configurations | May be too infrequent for fast-changing assets or risks |
| Annual | Performed annually | Re-examining policies or overall program review | Does not replace ongoing operational control activities |
| Ad hoc / on demand | Performed upon specific request or indicator | Assessment prior to a special change | Must define who can trigger and response timeframes |

These cycles are descriptive options, not mandatory standard schedules. Organizations must choose based on risk, external requirements, rate of change, and operational capacity.

## 4. Factors determining frequency

Frequency must be designed according to risk and control objectives. A control may need per-transaction execution for a payment system, whereas another may only need quarterly review if the asset changes rarely and has other protective layers.

### 4.1. Severity of risk

If a deviation can cause major consequences, impact sensitive data, critical services, or mandatory obligations, the window of undetected deviation must be tightly bounded. This typically leads to per-transaction, event-driven, or shorter-cycle execution.

### 4.2. Rate of change of the controlled object

Access rights, cloud configurations, vendor accounts, and APIs can change continuously. A low-volatility asset inventory may suit monthly or quarterly reviews if event-based update mechanisms exist. Frequency must reflect actual rate of change rather than relying solely on fixed calendars.

### 4.3. Generation rate and exposure level

If thousands of transactions occur daily, sample-based or batch controls must be assessed for whether critical events could be missed. For actions capable of causing immediate damage, checking before or at transaction time is usually preferable to checking a week later.

### 4.4. Detection capability via other controls

A periodic control can be supported by continuous monitoring or event-driven alerts. When detective layers are reliable and fast-acting, the organization can re-evaluate the cadence of some manual activities. However, frequency should not be extended merely on the assumption that a dashboard is running; evidence must show alerts are handled and cover the right scope.

### 4.5. Legal, regulatory, and contractual requirements

Some external requirements explicitly mandate cycles, deadlines, or triggering events. These requirements are minimum compliance baselines. Internal schedules may be stricter based on risk, but must not delay or replace mandatory obligations.

### 4.6. Nature of the control

Some automated controls enforce on every event; some controls require human review and judgment. The frequency of manual activities must account for preparation time, record volume, approval time, and backup availability.

### 4.7. Operational capacity and cost

Overly frequent cycles can drain resources, produce rubber-stamping, or degrade review quality. Consider automation, risk-based tiering, justified sampling, or responsibility allocation to maintain feasibility. Do not reduce frequency solely to save effort if residual risk exceeds acceptable limits.

### 4.8. Incident history and testing results

If a control frequently detects deviations, accumulates many exceptions, or has previously failed, consider increasing frequency, changing triggers, or redesigning the control. If multiple consecutive cycles find no deviations, that does not automatically justify reducing frequency; check inspection quality, scope, and detection capability first.

### 4.9. Dependencies and response time

If a control depends on vendors, batch jobs, data sources, or approvers, execution schedules must account for dependency latency. For event-driven controls, define the maximum time from event occurrence to action completion.

## 5. Process for selecting control frequency

A structured process ensures the chosen frequency is well-founded and defensible.

```mermaid
flowchart TD
    A[Define objective and risk scenario] --> B[Describe control activity and scope]
    B --> C[Determine when prevention or detection is needed]
    C --> D[Assess rate of change and exposure level]
    D --> E[Consider obligations, dependencies, and operational capacity]
    E --> F[Select execution model and cadence]
    F --> G[Set SLA, owner, and evidence]
    G --> H[Test timeliness and feasibility]
    H --> I[Approve and implement]
    I --> J[Monitor results and re-review frequency]
    J --> D
```

### 5.1. Step 1 – Define objective and scenario

State the asset, objective, cause, event, and consequence. Frequency must serve a specific objective, such as preventing unauthorized provisioning before a user gains access or detecting stale accounts within a bounded timeframe.

### 5.2. Step 2 – Describe the control activity

Specify the exact action, enforcement point, target objects, scope, and outputs. Without knowing precisely what the control checks, choosing a sensible frequency is very difficult.

### 5.3. Step 3 – Determine required intervention timing

Ask whether the control must prevent an event before it occurs, check at transaction time, react upon change, or review an existing state. Determine the maximum delay the organization can tolerate before a deviation creates consequences.

### 5.4. Step 4 – Assess volatility and volume

Estimate transaction volume, change frequency, provisioning rate, asset count, and event occurrence rate. Historical data can help identify peak hours, volatility cycles, or review timings.

### 5.5. Step 5 – Consider obligations and other control layers

Identify mandatory requirements, dependent controls, monitoring, alerting, and response. A control's frequency should not be designed in isolation from other layers in the control framework.

### 5.6. Step 6 – Select cadence and trigger

Choose continuous, per-transaction, event-driven, batch, or scheduled execution. For schedules, specify cycle, cutoff date, completion deadline, and holiday handling. For events, specify event source, trigger condition, SLA, and handling when events are not received.

### 5.7. Step 7 – Define owner, SLA, and evidence

Assign accountable owner, operator, backup, and escalation path. Define maximum completion time, required evidence, storage location, and verification method.

### 5.8. Step 8 – Test and approve

Test whether the frequency is fast enough to meet the objective, covers all targets, and can be executed reliably. Approvals must record rationale, assumptions, and re-review date.

### 5.9. Step 9 – Monitor and adjust

Track on-time completion rate, detected deviations, handling times, workload, and missed executions. Adjust when risks, assets, architecture, obligations, or control effectiveness change.

## 6. Selecting frequency by control activity type

Certain activity types have typical frequency characteristics. These are design suggestions that must be tailored to actual risk and scope.

| Activity | Commonly suitable frequency to consider | Rationale and conditions |
|---|---|---|
| User authentication | Every access or when session risk changes | Verify at access point to prevent unauthorized access |
| Sensitive transaction approval | Every transaction prior to execution | Prevent invalid transactions before impact occurs |
| Privilege grant or modification | Every access request and every HR/role change event | Privileges must be appropriate immediately upon change |
| Access review | Cycle based on criticality, plus triggers on change | Detect lingering or unneeded permissions |
| Secure configuration management | Continuous automated checks or per change; periodic reviews | Configurations can change rapidly and drift post-deployment |
| Production change approval | Every change prior to deployment | Control at the point of change |
| Patch management | Based on severity and remediation SLA; re-assess upon new advisories | Exposure and threats evolve over time |
| Log and alert review | Continuous or per SLA based on alert severity | Reduce detection and response time |
| Backup verification | Per job; consolidated daily or appropriate-cycle review | Must know immediately when a job fails to fix before next backup window |
| Restore testing | Scheduled and after major changes | Prove recovery capability, not just backup job success |
| Vendor assessment | Prior to onboarding, upon major changes, and risk-based cycle | Risk varies with service, data, and dependency level |
| Awareness training | At onboarding, upon role change, and periodically per program | Knowledge must be maintained and refreshed |

Do not apply the same cycle to every account, asset, or vendor. Tiering can be based on criticality, data sensitivity, privileged access, Internet exposure, and deviation history.

## 7. Frequency by risk and criticality

A practical approach is to tier targets and choose corresponding cadences, then validate with operational data. The table below illustrates the reasoning, not a mandatory schedule:

| Target group | Characteristics | Frequency design approach to consider |
|---|---|---|
| Very critical | Sensitive data, admin privileges, essential services, or severe impact | Control per access/transaction or event-driven; continuous monitoring; short-cycle reviews |
| Critical | Significant impact on operations or customers | Event-driven combined with periodic schedule; more frequent reviews and testing than standard assets |
| Standard | Limited impact, moderate volatility | Periodic cycle aligned with changes and other control layers |
| Low / low volatility | Low-sensitivity assets, small scope, easily recoverable | Longer cycle may fit if change triggers and risk-level evidence exist |

### 7.1. Increasing frequency upon anomalies

Triggers that may require increasing frequency or immediate review:

- Discovery of an incident, near miss, or control failure.
- Asset reclassified as critical or handling more sensitive data.
- Increase in privileged rights or access scope.
- Major changes in architecture, vendors, or data flows.
- Emergence of high-severity threats or vulnerabilities.
- Continuous controls detecting deviations or rising overdue rates.
- Changes in legal, contractual, or customer requirements.

### 7.2. Reducing frequency requires justification

Extending a cycle may be considered if the target becomes less volatile, automated controls become more reliable, data shows low deviations over a sufficient period, and residual risk remains within limits. The decision requires impact assessment, approval, and a re-review date. Do not reduce frequency merely because consecutive cycles found no issues if inspection quality or scope has not been verified.

## 8. Designing schedules for event-driven controls

Event-driven controls are often missed because documentation only names the trigger without describing how events are received, processed, and evidenced.

An event-driven design must define:

- **Event source:** system or role generating the event.
- **Trigger condition:** specific condition requiring the control to run.
- **Detection / receipt time:** when the organization becomes aware of the event.
- **Execution SLA:** maximum time to complete the control.
- **Owner / fallback:** handler and backup when unavailable.
- **Failure handling:** how lost, delayed, or duplicate events are handled.
- **Evidence:** event ID, receipt time, processing time, outcome, and exceptions.

For example, when HR confirms an employee's termination, the IAM system receives the event and revokes access within the defined timeframe. Checks must cover direct accounts, privileged accounts, tokens, active sessions, and entitlements in integrated applications. If HR fails to send the event, the organization needs an independent reconciliation to detect active accounts.

### 8.1. Events must have clear SLAs

“Revoke immediately when an employee leaves” may be insufficiently clear. Define when the SLA clock starts—for example, when HR confirms termination date, when notification is received, or at shift end—along with maximum duration, time zone, and after-hours handling.

### 8.2. Event-driven controls still need periodic reconciliation

Event-driven controls can miss cases if event sources are incomplete or integrations fail. Periodic reconciliation between HR rosters, accounts, and access rights helps catch unprocessed events. This is a supplementary layer, not an excuse to skip event-processing SLAs.

## 9. Manual, semi-automated, and automated frequencies

Automation level affects how frequently a control can run, but does not automatically prove effectiveness.

| Execution mode | Characteristics | Advantages | Risks to manage |
|---|---|---|---|
| Manual | Humans execute on schedule or event | Flexible, handles complex context and exceptions | Late, missed, errors, staffing reliance |
| Semi-automated | System collects and checks, human reviews or approves | Reduces manual effort while preserving human judgment | Approvers may rubber-stamp; input data may be flawed |
| Automated | System enforces rules or executes actions automatically | Consistent, fast, and can run per event | Widespread misconfiguration, platform reliance, hard to handle exceptions |

For automated controls, specify job run frequency, data refresh timing, latency, retries, error handling, and alert recipients. A job running hourly against input data synced only daily does not effectively provide hourly control over fresh data.

## 10. Defining SLAs, completion times, and due dates

Frequency is verifiable only when the organization defines the start and end times of each execution.

### 10.1. Defining execution windows

For example, “daily” may mean every calendar day, every business day, or every 24-hour cycle. “Monthly” may mean the last business day of the month, a fixed date, or within N days of the data cutoff date. Specify calculation rules so different units do not interpret them inconsistently.

### 10.2. Distinguishing frequency from completion SLA

Frequency defines how often a control must run. Completion SLA defines how long an execution has to finish from its start milestone. For example, an access grant event arises upon request; the control requires approval before access is granted. A monthly review schedule may have a completion SLA of five business days from the list cutoff date.

### 10.3. Handling holidays and special cases

Rules must specify:

- Which business days, holidays, and calendar apply, and in which time zone.
- If a due date falls on a holiday, whether it shifts earlier or later.
- Handling for after-hours events or maintenance windows.
- Backups when the owner is absent.
- Emergency mechanisms and retroactive approvals if policy allows.
- How missed or late executions are recorded.

Do not silently push out due dates when a control is not executed. Every schedule exception requires justification, approval, and evidence.

## 11. Evidence of execution frequency

Evidence must show the control ran on the right cadence, across the right scope, by the right person, and what outcome was produced.

An execution record may include:

| Field | Content |
|---|---|
| Control ID | Unique control identifier |
| Execution ID | Identifier for the specific execution instance |
| Scheduled period | Period or event to be controlled |
| Scope / population | Objects checked or processed |
| Trigger / start time | Event or start timestamp |
| Due time / SLA | Completion deadline |
| Completion time | Actual completion timestamp |
| Operator / approver | Executor and approver if applicable |
| Result | Pass, fail, exception, partial, or defined status |
| Exception / finding | Detected deviations and linked IDs |
| Evidence reference | Link to logs, reports, tickets, or minutes |
| Review / sign-off | Confirmation by owner or tester |

For example, monthly access review evidence needs the complete account list at the cutoff date, data owner confirmation, denied or flagged entitlements to revoke, handling tickets, completion date, and verifier. An email saying “review done” is insufficient without scope and outcome.

### 11.1. Integrity of evidence

Evidence must be stored with access control, retention period, and change history. For automated logs, protect system clocks, administrative privileges, and source integrity. For manual evidence, identify preparer, approver, and timestamp.

## 12. Metrics for evaluating frequency execution

Metrics help determine whether a control runs on schedule and delivers useful outcomes. On-time metrics must be combined with quality and scope.

| Metric | Understanding or formula | Meaning |
|---|---|---|
| On-time execution rate | Number of on-time completions / total due executions | Measures execution discipline |
| Missed execution rate | Number of unexecuted instances / total due executions | Detects control gaps |
| Late execution rate | Number of completions after SLA / total due executions | Measures delay |
| Average completion delay | Total delay time / number of late instances | Measures average lateness |
| Event response time | Time from event receipt to control completion | Measures event-driven responsiveness |
| Scope coverage | Objects controlled / total in-scope objects | Detects population omissions |
| Exception rate | Exceptions / executions or controlled objects | Tracks deviations and adjustment needs |
| Evidence completeness | Executions with complete evidence / total executions | Measures provability |
| Control failure rate | Failed control executions / total executions | Measures control outcome |

### 12.1. Example calculation of on-time execution rate

In one quarter, an access review control must run three times, each covering all production CRM accounts. Two runs finished within SLA; one run finished two days late.


\[
\text{On-time execution rate} = \frac{2}{3} \times 100\% = 66.7\%
\]

The metric shows the execution schedule was not fully met. However, it is also necessary to examine whether the late review allowed improper permissions to persist longer, whether scope was complete, and whether detected deviations were remediated. Do not look solely at on-time rates while ignoring control quality.

### 12.2. Trend tracking and tiering

Analyze by control owner, asset type, criticality, control type, and unit. An overall 98% completion rate can mask a critical control that is consistently late. Dashboards should show missed counts, overdue age, linked risk levels, and corrective action status.

## 13. Handling exceptions and off-schedule controls

A missed or late execution must be recorded and assessed for impact, never deleted from metrics to preserve KPIs.

The handling process should include:

1. Record the missed period or event, discovery time, and scope.
2. Identify the root cause: staffing shortage, job error, data source, dependency, unfeasible schedule, or design flaw.
3. Assess the exposure window and potentially impacted risk scenarios.
4. Implement compensating controls or immediate actions if required.
5. Notify the risk owner and management per thresholds.
6. Complete the missed activity if still valuable, recording the actual execution date.
7. Perform root-cause analysis and update plans, resources, or design.
8. Track until corrective actions are verified.

### 13.1. Do not backdate make-up executions

If a control is executed late, evidence must reflect the actual date performed. Never record dates as if the activity occurred on time. Completing it late can reduce ongoing risk, but does not erase the missed control event.

### 13.2. When to escalate

Escalate when a critical control is missed, a deviation could cause severe consequences, the same control is repeatedly late, data sources are unavailable, or the owner does not respond. Define escalation thresholds, recipients, and response deadlines in procedures.

## 14. End-to-end example: CRM access review frequency

An organization uses a CRM storing customer data. Employees, vendors, and integration accounts have different privileges. The control objective is to ensure access remains aligned with job duties and is revoked when no longer needed.

### 14.1. Scenario and control objective

**Risk scenario:** Because access rights are not updated when employees transfer roles or vendor contracts end, individuals without ongoing business need can continue accessing and extracting customer data.

**Control objective:** All CRM access rights must align with roles, be approved, and be revoked within defined timeframes upon change.

### 14.2. Multi-layered frequency design

| Activity | Frequency / trigger | Rationale |
|---|---|---|
| Provisioning approval | Every request, prior to grant | Prevent unjustified access right at provisioning |
| Privilege adjustment | Every role transfer or duty change event | Prevent legacy permissions from lingering |
| Privilege revocation | Upon offboarding, contract end, or loss of need, per SLA | Minimize active time of stale accounts |
| Standard user access review | Monthly or risk-approved cycle | Detect lingering entitlements and deviations missed by events |
| Privileged account review | Shorter cycle and upon change events | High-impact privileges require tighter checks |
| Account reconciliation | Daily or on a schedule aligned with source data | Detect accounts mismatched with HR/vendor rosters |

Specific cycles must be validated against risk assessments, account counts, HR/IAM integration capabilities, and obligations. The table illustrates how per-transaction, event-driven, and periodic controls work together.

### 14.3. Defining SLAs and evidence

Access requests must be approved before granting. Termination events must generate revocation tickets, storing event receipt time and completion time. Monthly reviews must retain the complete population, owner confirmations, and tickets handling inappropriate privileges.

### 14.4. Re-reviewing frequency

If many lingering privileges are discovered between review cycles, it may be necessary to increase frequency, improve event integration, or add automated reconciliation. If privileges rarely change while HR/IAM sources are reliable and triggers are handled promptly, the organization may consider another overall review cadence, provided it is justified and approved.

## 15. Common mistakes when designing control frequency

- **Writing only “periodically”:** failing to specify cycle, start milestone, and completion deadline.
- **Using the same frequency for all assets:** ignoring criticality, data sensitivity, and rate of change.
- **Confusing testing schedule with execution schedule:** quarterly testing does not mean the control only needs to run quarterly.
- **Using only periodic schedules for immediate events:** failing to revoke access promptly when employees leave or change roles.
- **Not defining SLAs:** knowing an event occurred without knowing how quickly it must be handled.
- **Ignoring holidays and time zones:** different units interpret due dates differently.
- **Assuming automation means continuous:** an hourly job running on daily-synced source data.
- **Not verifying population:** on-time reports that omit a group of accounts or assets.
- **Increasing frequency without increasing capacity:** creating backlogs and rubber-stamp execution.
- **Reducing frequency merely because no errors were found:** overlooking limitations of the checking method.
- **Not recording missed runs:** distorting KPIs and hiding exposure windows.
- **Not reviewing when risk changes:** continuing old schedules even after assets or threats have changed.

## 16. Frequency design self-check

When building or reviewing a control, ask yourself:

- Are the control objective and risk scenario clearly defined?
- Should the control run per transaction, event-driven, continuously, or on a schedule?
- Does the frequency bound the exposure window to an acceptable level?
- Have asset, privilege, configuration, and data volatility been considered?
- Are there legal, contractual, or SLA obligations specifying timeframes?
- Have execution frequency, monitoring frequency, and testing frequency been distinguished?
- Are triggers, event sources, SLAs, time zones, and holidays clear?
- Are scope and controlled population verifiable?
- Have owner, operator, backup, and escalation mechanisms been assigned?
- Is there evidence for each execution and a history of missed runs?
- Is the frequency feasible given resources and workload?
- Are there conditions to increase, decrease, or re-review frequency when risk changes?

## 17. Applied exercise

An enterprise operates a CRM system with 1,200 user accounts, 35 privileged accounts, and 18 vendor accounts. Currently, access is reviewed quarterly. Over the past two quarters, the organization found several transferred employees still holding old privileges; two vendor accounts remained active after contracts ended. The IAM system can receive HR events but is not yet integrated with vendor contract offboarding.

Complete the following:

1. Define the risk scenario and control objective for the access review activity.
2. Distinguish which activities must run per request, event-driven, and on a schedule.
3. Propose suitable frequencies for standard accounts, privileged accounts, and vendor accounts; state rationale.
4. Define event source, trigger, and SLA for employee role transfers or offboarding.
5. Propose how to control vendor accounts without automated integration.
6. Specify evidence to retain per execution and how to measure on-time execution rate.
7. Propose triggers to increase frequency or escalate when lingering privileges are found.
8. Explain how to re-evaluate frequency after integrating IAM with the vendor management system.

A sound plan should combine pre-grant approval, event-driven handling upon personnel/contract changes, and periodic reviews to catch missed events. SLAs and evidence must be defined for each flow.

Control frequency is a design decision that directly governs how long a risk can persist before being prevented or addressed. When frequency is chosen based on objectives, criticality, rate of change, obligations, and operational capacity, an organization can balance timeliness with sustainability. Documenting cadence, triggers, SLAs, scope, owner, and evidence makes controls verifiable, supports effectiveness evaluation, and enables adjustments as the risk context evolves.
