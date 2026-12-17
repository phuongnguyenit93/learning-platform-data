# Open Date and Review Date

## Introduction: Tracking a Risk at the Right Time

An operations team discovers that a payment system service account uses a static password and lacks a confirmed owner. The team logs the risk in the register on March 5, assigns an owner to remediate it, and sets a 30-day completion target. By April 4, the plan is still incomplete. Meanwhile, the vendor discloses a new vulnerability affecting the system's authentication component. If the risk register stores only the record creation date without a next review date, last review date, and update history, managers struggle to tell whether the risk was forgotten, the action is overdue, or the context has shifted.

**Open date** and **review date** are governance milestones that tell an organization when a risk entered the register, when it was last assessed or reconfirmed, and when it must be reviewed next. These timestamps support tracking risk age, review schedules, treatment deadlines, accountability, and escalation when risks change.

In the **SECURITY_GOVERNANCE_RISK** module, the risk register tracks risks from identification through treatment, acceptance, closure, or status transitions. Open date and review date must be managed alongside ownership, risk level, response plans, actions, evidence, and decisions. Doing so enables the organization to identify which risks require immediate attention, which are overdue for review, which actions are lagging, and which acceptance decisions are nearing expiration.

Dates in a risk register are not mere administrative metadata. They directly affect the organization's ability to demonstrate timely oversight and ensure decisions rest on current context. A future review date without an accountable person or early-review triggers will not guarantee effective risk management.

## 1. What Are Open Date and Review Date?

### 1.1. Open Date

The **open date** is the date a risk record is formally opened in the register under the organization's workflow. It marks the start of the record's managed lifecycle, typically tied to capturing the risk description, scope, identification source, interim or formal owner, and initial status.

The open date helps answer:

- When was the risk record brought into the management system?
- How long has the risk existed in the register?
- How long did it take from discovery to formal logging?
- Was the risk delayed during classification, owner assignment, or assessment?
- Has the record been sitting open for a long time without treatment or review?

The open date is usually recorded by the system or register administrator when the record is formally created. If the organization permits drafts, distinguish the draft creation date from the formal open date.

### 1.2. Identified Date and Recorded Date

The **identified date** is when the organization first discovers or recognizes the risk situation. The **recorded date** is when information is entered into the register or system. The open date may coincide with the recorded date, but does not necessarily match the identified date.

Example: the SOC detects anomalous access signs on March 2; the risk management team verifies and identifies the risk scenario on March 3; the record is entered into the system on March 4 and formally opened on March 5 after an owner is designated. These four milestones carry distinct meanings.

Do not backdate the open date to when an event occurred if the record was only opened later. If you need to store the event date or identification date, use a dedicated field to preserve accurate history.

### 1.3. Review Date

In a register, the term “review date” may refer to several milestones. To avoid confusion, define them separately:

- **Last review date:** the date the risk was most recently reviewed and reconfirmed or updated.
- **Next review date:** the scheduled deadline by which the next review must occur.
- **Review due date:** the latest date permitted by policy to complete a review cycle.
- **Actual review date:** the date the review was actually performed.

In casual conversation, “review date” sometimes refers to the next scheduled review. However, in management systems, name fields explicitly so users never confuse a completed review date with an upcoming due date.

### 1.4. Closed Date and Expiry Date

The **closed date** is when the record is closed per organizational criteria and authority. The **expiry date** may apply to a risk acceptance decision, exception, or interim measure. These two milestones are not synonymous:

- A risk may be closed when the cause or scenario no longer applies, or when closure procedures are approved.
- A risk acceptance decision may expire while the risk record remains open and requires further treatment.
- A remediation action may finish before the risk is closed, because residual risk must still be verified.

## 2. Date Milestones to Include in a Risk Register

A mature risk register should distinguish dates with different meanings. Not every organization needs every field, but every field used must have a clear definition and owner.

| Date Field | Meaning | Question Answered |
| --- | --- | --- |
| Identified date | Date the risk situation was first identified | When did the organization detect it? |
| Recorded date | Date information was entered into the system | When was the record logged in the register? |
| Open date | Date the record was formally opened | When did the record's managed lifecycle begin? |
| Assessment date | Date likelihood, impact, and risk level were assessed | As of what date were the ratings determined? |
| Last review date | Date of the most recent review | When was the risk last reconfirmed? |
| Next review date | Date when the next review is required | When must it be reviewed again? |
| Action due date | Deadline to complete a treatment action | When must the specific task finish? |
| Treatment target date | Target date to complete the treatment plan | When is the target risk level expected to be reached? |
| Acceptance expiry date | Expiration date of an acceptance decision | When must the acceptance decision be reviewed or renewed? |
| Closed date | Date the record was formally closed | When did the record conclude its lifecycle per workflow? |

These fields should never be collapsed into a single “Date” column. With only one generic date column, users overwrite previous dates, lose timestamps, or confuse action deadlines with review cycles.

### 2.1. Example of Milestones for One Risk

An unauthorized access risk scenario identified via a vendor assessment:

| Milestone | Illustrative Date | Interpretation |
| --- | --- | --- |
| Identified date | 03/03/2026 | Discovered vendor uses shared support accounts |
| Recorded date | 04/03/2026 | Entered information into the risk management system |
| Open date | 05/03/2026 | Record formally opened and assigned an owner |
| Assessment date | 06/03/2026 | Assessed likelihood, impact, and inherent risk |
| Last review date | 06/03/2026 | Initial review after opening |
| Action due date | 20/03/2026 | Deadline to create named accounts and enable MFA |
| Next review date | 05/04/2026 | Follow-up review after implementation phase |
| Acceptance expiry date | 31/03/2026 | Expiration of interim acceptance if controls are incomplete |

Dates are illustrative only. In practice, date rules must follow organizational policy and risk severity.

## 3. Setting the Open Date Properly

The open date must reflect when the record formally enters active management. Organizations should define clearly which event establishes the open date.

### 3.1. Criteria for Opening a Risk Record

A record can be opened once it has at minimum:

- An initial description of the risk situation.
- Relevant assets, services, processes, or objectives.
- Identification source or reason for entry.
- Accountable unit or role for intake.
- Initial status and preliminary priority.
- Tracking identifier.

It is not necessary to finish the entire detailed assessment before opening the record. For risks requiring rapid action, open the record in a “Newly identified” state and complete the assessment, owner confirmation, and plan within defined SLAs. Avoid delaying logging simply because not all data is available yet.

### 3.2. Distinguishing Drafts from Official Records

If the system supports drafts, track separate states and timestamps:

- `Draft created date`: date the draft was created.
- `Submitted date`: date submitted for review or triage.
- `Open date`: date the record was accepted into the official register.

An unconfirmed draft may be excluded from official risk age statistics, but the time from identification to opening should still be monitored to catch intake bottlenecks.

### 3.3. Never Modify the Open Date to Reset Risk Age

The open date is a historical milestone. When a risk is reassessed, transferred to a new owner, or re-rated, never overwrite the open date with the current date. Altering the open date distorts risk age and obscures how long the risk has persisted.

If the original open date was entered incorrectly, use a formal correction workflow: retain the old value, new value, reason, modifier, and timestamp. Never silently overwrite it.

## 4. Determining the Next Review Date

The next review date is the deadline by which the risk owner or assigned role must conduct the next review. It should be set based on risk level, rate of contextual change, obligations, control effectiveness, and internal policy.

### 4.1. Periodic Review Cycles

Organizations can define maximum review intervals by risk level. Illustrative example:

| Residual Risk Level | Reference Review Interval | Purpose |
| --- | --- | --- |
| Very High / Critical | Monthly or more frequently as required | Close monitoring and verification of actions/conditions |
| High | Quarterly | Reconfirm risk level, controls, and treatment plan |
| Medium | Semi-annually | Check changes and control progress |
| Low | Annually | Reconfirm context and continued validity of assessment |

This is a schedule design example, not a universal mandatory cadence. Organizations must set intervals based on risk appetite, industry obligations, materiality, and oversight capacity. A low risk tied to mandatory obligations or rapidly changing assets may still require more frequent reviews.

### 4.2. Rules for Calculating the Next Date

A simple rule adds the approved interval to the actual completion date of the latest review:

\[
\text{Next review date} = \text{Actual review date} + \text{Review interval}
\]

Example: if a risk is actually reviewed on April 10 and the maximum interval is 90 days, the next review date may be set to July 9 or per the organization's date calculation rules. Standardize calendar days versus business days, holiday handling, and time zones.

Do not calculate every subsequent review date from the original open date. After each review, update the next schedule from the actual review date or the date specified by workflow rules.

### 4.3. Choosing the Earlier Date When Multiple Deadlines Apply

A single risk may carry multiple review obligations: periodic cycle, acceptance expiration, action deadline, contractual requirement, or exception expiration. The system can surface the earliest due date for reminders while keeping each field separate.

Example:

- Periodic `Next review date`: June 30.
- `Acceptance expiry date`: June 15.
- `Action due date`: June 10.

June 10 is the earliest deadline for the action; June 15 is the acceptance decision deadline; June 30 is the periodic review schedule. Never collapse all three into a single date.

## 5. Event-Driven Reviews

Periodic cycles alone cannot address every change. A risk can shift substantially immediately after its latest review. Therefore, organizations need an **event-driven review** mechanism.

### 5.1. Events That Must Trigger Early Review

- A new incident or near miss related to the scenario.
- Significant changes in threats, attack techniques, or campaigns.
- Newly disclosed vulnerabilities or evidence of active exploitation.
- Changes to assets, data, systems, or service scope.
- Deployment of new technologies, integrations, or vendors.
- Changes to processes, key personnel, or access privileges.
- Control failures, disablements, reduced coverage, or audit findings.
- Test or drill results showing lower resilience than assumed.
- Changes to legal, regulatory, or contractual obligations, or risk appetite.
- Acceptance decisions or exceptions nearing expiration.
- New losses, metrics, or evidence altering the assessment.

### 5.2. Handling a Trigger Event

When a trigger occurs:

1. Log the event, source, and time of discovery.
2. Identify affected risks and assets.
3. Assess urgency and whether immediate action is needed.
4. Assign the person responsible for the review.
5. Update the assessment, controls, assumptions, and plans as needed.
6. Record the actual review date and the reason for the out-of-cycle review.
7. Set a new next review date per policy rules.
8. Escalate if the risk exceeds thresholds or requires decisions beyond current authority.

If a trigger indicates an active incident, initiate the incident response workflow in parallel. Updating the risk register does not replace containment, evidence preservation, or mandatory notifications.

### 5.3. Do Not Wait for the Scheduled Cycle

For example, a vulnerability risk on a remote access gateway has its next review scheduled for quarter-end. When the vendor discloses an actively exploited vulnerability affecting the organization's system, the owner must immediately reassess based on urgency. The original periodic schedule may stay in history, while the new actual review date and trigger are logged separately.

## 6. Tailoring Review Cycles to Risk Level and Characteristics

Do not rely solely on the composite score to set review frequency. Other factors can increase review needs:

- Criticality of the service or data.
- Volatility of threats and technology.
- Rate of change in the environment and vendors.
- Uncertainty in data and assumptions.
- Control posture and number of active exceptions.
- Expiration dates of risk acceptance decisions.
- Regulatory, contractual, or policy mandates.
- Implementation timeline of treatment measures.

### 6.1. High-Uncertainty Risks

A risk rated Medium with incomplete data, weak assumptions, or unclear scope may need earlier review than a risk with the same score backed by solid evidence. Review schedules should reflect both risk severity and assessment confidence.

### 6.2. Fast-Changing Dependency Risks

Risks tied to cloud services, public APIs, vendors, or active threat campaigns can shift rapidly. Set shorter intervals or automated triggers from relevant intelligence feeds.

### 6.3. Low Risks with Mandatory Obligations

A risk may score Low on an internal matrix yet carry contractual or regulatory review, reporting, or control mandates. Maximum intervals must satisfy applicable obligations and cannot be skipped due to a low score.

### 6.4. Accepted Risks

Accepted risks still require review. Acceptance decisions should record duration, conditions, approver, risk owner, and reassessment triggers. If the decision expires before the periodic review date, address it prior to expiration.

## 7. What Must Be Examined During Each Review

A review should never consist solely of bumping a date forward. Reviewers must confirm whether the risk remains valid, whether its level changed, and whether prior decisions still hold.

### 7.1. Confirm Scenario and Scope

- Does the risk still exist or has it changed?
- Have related assets, data, services, or units changed?
- Are the causes, threats, and consequences still accurate?
- Are there newly introduced assets or dependencies not yet recorded?
- Do assessment boundaries and assumptions need adjustment?

### 7.2. Update Likelihood and Impact

- Have new events, near misses, or data emerged?
- Has exposure or exploitability changed?
- Has impact on customers, services, data, or obligations changed?
- Are there new cascading consequences or severity levels?
- Do ratings still match approved criteria?

### 7.3. Verify Controls

- Are controls still deployed and covering the intended scope?
- Is there evidence of operation during the period?
- Are there new exceptions, failures, audit findings, or remediation actions?
- Do controls depend on systems or vendors that have changed?
- Does residual risk need reassessment?

### 7.4. Check Treatment Plans

- Which actions finished with supporting evidence?
- Which actions are delayed or blocked?
- Are treatment targets and resources still realistic?
- Do options, owners, or deadlines need adjustment?
- Does transition risk require compensating controls?

### 7.5. Verify Decisions and Accountability

- Is the risk owner still in the right role?
- Are risk acceptance decisions or exceptions still valid?
- Is residual risk within appetite?
- Is escalation or a new decision required?
- Have the next review date and triggers been defined?

## 8. Review Workflow and Date Updates

A review workflow may include:

1. **Scheduling:** the system or GRC focal point generates a list of risks coming due.
2. **Notification:** send requests to owners and data contributors.
3. **Preparation:** collect incidents, metrics, asset changes, control evidence, and action statuses.
4. **Review:** the owner reassesses the scenario, likelihood, impact, controls, and residual risk.
5. **Consultation:** specialist units confirm areas within their remit.
6. **Decision:** confirm risk level, adjust plans, accept, or escalate per authority.
7. **Recording:** update last review date, outcomes, reviewer, and evidence.
8. **Rescheduling:** set next review date per cycle and triggers.
9. **Follow-up:** close completed actions or continue tracking, reminding, and escalating as needed.

### 8.1. Review Statuses

| Status | Meaning |
| --- | --- |
| Not scheduled | No review schedule set |
| Scheduled | Next review date set |
| Due soon | Approaching deadline per reminder threshold |
| In review | Gathering data and conducting review |
| Reviewed | Review completed and results recorded |
| Overdue | Past deadline without completion |
| Escalated | Escalated due to overdue status or risk level |
| Suspended / On hold | Paused with documented reason and authority |

Status must reflect actual progress. Sending a reminder email or opening a ticket does not mean a review is complete.

### 8.2. When May Last Review Date Be Updated?

Only update `last review date` when a review cycle has genuinely been completed per criteria—for example, when the accountable party has checked the scenario, risk level, controls, and actions and recorded the result. Opening the record or sending a request to the owner does not constitute a completed review.

For a partial review, log the date and scope of the reviewed portion in history or a dedicated field. Do not update the overall risk's `last review date` if material elements remain unexamined.

### 8.3. When Should Next Review Date Be Set?

Set `next review date` after:

- Determining the current risk level and appropriate cycle.
- Checking mandatory deadlines and decision expiration dates.
- Identifying triggers to monitor.
- Assigning the accountable person and notifying them.

The next date should not exceed the maximum interval set by policy or obligations. If insufficient information prevents setting a schedule, document the reason, interim decision-maker, and deadline to supply missing data.

## 9. Managing Overdue Reviews and Risk Age

An overdue review does not automatically mean the risk level increased, but the organization has lost the opportunity to verify whether its assessment remains valid. Thus, overdue status is a governance concern that must be tracked.

### 9.1. Risk Age

Risk age is the elapsed time from the open date to a reference date, typically the current date or reporting date:

\[
\text{Risk age} = \text{Reference date} - \text{Open date}
\]

Example: a record opened on January 1 and reported on April 1 has an age of roughly 90 days based on calendar days. Standardize date calculation rules and time zones.

Risk age is not the same as overdue review days. A risk may remain open for a long time while being reviewed on schedule; conversely, a newly opened risk may already be overdue if policy mandates an early initial review.

### 9.2. Review Overdue Days

Calculate as:

\[
\text{Review overdue days} = \max(0,\ \text{Reference date} - \text{Next review date})
\]

If the reference date has not passed the next review date, overdue days equal 0. Once past, the value shows how many days late per organizational calendar rules.

### 9.3. Action Age and Overdue Actions

Risk review dates differ from action due dates. A risk may be reviewed on time while its treatment action is overdue; conversely, an action may finish early while the risk still awaits review to verify residual risk.

Track separately:

- `Risk age`: age of the risk record.
- `Review overdue days`: days late on review.
- `Action overdue days`: days late on action.
- `Acceptance days remaining`: days left before an acceptance decision expires.

### 9.4. Reminder and Escalation Rules

An example internal policy might set:

- Remind the owner 14 days before due date.
- Send a second reminder 7 days before due date.
- When past due without review, switch status to Overdue and notify management.
- After a defined overdue threshold, escalate to GRC focal point or unit leadership.
- For Critical risks, notify immediately if schedule or trigger compliance is at risk.

These thresholds are illustrative. Organizations must define timelines based on severity, capacity, and obligations. Never allow the system to auto-extend review dates merely to clear overdue flags.

## 10. Managing Review Schedules and Action Schedules Separately

One risk often carries multiple actions with varying deadlines. The review date is for examining overall posture; an action due date is the deadline for a specific task.

Example:

| Task | Assignee | Deadline | Purpose |
| --- | --- | --- | --- |
| Enable MFA for admin accounts | IAM Owner | Apr 15 | Reduce takeover likelihood |
| Audit service accounts | Application Owner | Apr 20 | Identify exceptions and privileges to revoke |
| Test login alerting | SOC | Apr 25 | Verify detection effectiveness |
| Comprehensive risk review | Risk Owner | Apr 30 | Update residual risk and decisions |

Completing the first action on April 15 does not mean the entire risk has been reviewed. The owner must verify outcomes, update control posture, and reassess residual risk before marking the review complete.

## 11. Impact of Date Changes and Audit Trail

Dates in the risk register form part of the audit trail. Every meaningful change requires preserved history.

### 11.1. Cases Requiring History Logging

- Correcting an open date due to data entry error.
- Changing the next review date.
- Completing an early review due to a trigger.
- Extending a review date or action deadline.
- Changing the review interval due to altered risk level or obligations.
- Extending or revoking a risk acceptance decision.
- Closing, reopening, or superseding a risk record.

### 11.2. Audit Trail Contents

History should capture:

- Field changed.
- Prior and new values.
- Actor and timestamp.
- Reason and rationale.
- Approver if the change requires approval.
- Links to related meeting minutes, tickets, or decisions.

### 11.3. Example of Changing Next Review Date

The initial next review date was June 30. On June 10, a similar incident occurred, prompting an early review on June 12. After completing the review, the owner set the next review date to July 12 because a new control required verification after one month.

The record should preserve:

| Event | Value |
| --- | --- |
| Next review date before trigger | 30/06/2026 |
| Trigger | Similar incident on 10/06/2026 |
| Actual review date | 12/06/2026 |
| Outcome | Enhanced monitoring, testing new control |
| New next review date | 12/07/2026 |
| Reason for change | Verify control effectiveness post-incident |

Never delete the old schedule. History explains why the organization adjusted the cadence and proves the review was event-triggered.

## 12. Responsibilities for Open Dates and Review Dates

| Role | Responsibilities |
| --- | --- |
| Identifier / Submitter | Records identification date, source, and initial details |
| Risk register administrator | Checks mandatory fields, assigns ID, opens record, and tracks schedules |
| Risk owner | Confirms content, completes reviews, and proposes next review date |
| Asset / service owner | Supplies scope, change, and impact data |
| Control owner | Supplies evidence on control status and effectiveness |
| GRC / risk management function | Defines intervals, sends reminders, monitors overdue items, and aggregates reports |
| Unit management | Resolves overdue items, ensures resources, and handles escalations |
| Risk approver | Approves changes or risk acceptance within authority when needed |
| Internal audit | Audits record completeness, accuracy, and traceability |

Never assign review accountability to a shared mailbox or “the whole team.” Each record requires one individual or role holding final accountability, even when multiple units collaborate.

## 13. Data Field Design and System Rules

The risk register system must enforce consistent entry, validation, and reminders for date milestones.

### 13.1. Minimum Fields

| Field | Suggested Data Type | Rules |
| --- | --- | --- |
| `identified_date` | Date | Not after `recorded_date` unless documented reason exists |
| `recorded_at` | Timestamp | Automatically recorded upon record creation |
| `open_date` | Date | Immutable after opening without correction workflow |
| `assessment_date` | Date | Tied to assessment version |
| `last_review_date` | Date | Updated only when review completes |
| `next_review_date` | Date | Mandatory for open records per policy |
| `action_due_date` | Date or field in action register | Managed separately per action |
| `acceptance_expiry_date` | Date | Mandatory if risk acceptance is time-bound |
| `closed_date` | Date | Populated only when record is validly closed |
| `review_status` | Enum | Follows defined review statuses |
| `review_owner` | User/Role | Person accountable for review |
| `review_trigger` | Enum/Text | Reason for periodic or event-driven review |

Distinguish calendar dates from timestamps. Dates are calendar milestones independent of time-of-day; timestamps capture exact instants and require time zones. For multi-region systems, store timestamps in a uniform standard and display per user or policy time zone.

### 13.2. Data Validation Rules

The system should flag or block:

- Empty `open_date` on opened records.
- `last_review_date` set in the future without special justification.
- Missing `next_review_date` on open risks where policy requires it.
- `next_review_date` exceeding maximum allowed interval.
- Missing `closed_date` when status is Closed.
- `closed_date` preceding `open_date`.
- Missing `acceptance_expiry_date` for time-bound acceptance.
- Action dates detached from an Action ID and owner.
- Changes to key dates without creating an audit trail entry.

Some rules admit valid exceptions, such as historical data migration or time zone offsets. Exceptions must be documented and approved through governance mechanisms.

### 13.3. Automated Reminders and Dashboards

Dashboards can display:

- Risks coming due for review.
- Overdue reviews broken down by risk level.
- Risks missing a `next_review_date`.
- Risks missing an owner.
- Acceptance decisions nearing expiration.
- Overdue treatment actions.
- Long-unreviewed risks.

Automation needs recipient confirmation, handling for staff departures/role transfers, and escalation when unacknowledged. Automated reminder emails do not replace owner accountability.

## 14. Metrics for Monitoring Open Dates and Reviews

Several metrics help evaluate the operational quality of the risk register:

| Metric | Calculation / Meaning | Governance Question |
| --- | --- | --- |
| Risk age | Reference date minus open date | Which risks have persisted the longest? |
| Identification-to-open time | Open date minus identified date | Are there delays in logging risks? |
| Review on-time rate | Reviews completed on time / reviews coming due | Are owners adhering to schedules? |
| Overdue review count | Records past review due date | How large is the backlog? |
| Average / median overdue days | Mean / median days late | What is the typical delay and skew? |
| No next review date | Open risks lacking a review schedule | Are records slipping outside scheduled oversight? |
| Acceptance expiry overdue | Expired acceptance decisions unaddressed | Are risks relying on lapsed approvals? |
| Review completion time | Time from review start to completion | Is the review workflow dragging out? |
| Review-trigger response time | Time from trigger event to review start | How quickly does the organization react to change? |

Metrics need definitions, scope, reporting periods, data sources, and owners. Inspect distributions by risk level, unit, asset type, and owner rather than relying solely on an organization-wide average.

### 14.1. Caution When Interpreting Metrics

High risk age does not automatically indicate poor governance; a risk may persist long term while being reviewed on schedule with a reasonable plan. Conversely, low age does not guarantee sound management.

A high review on-time rate likewise does not prove review quality. Sample records to verify whether reviewers updated scenarios, controls, evidence, and decisions—or merely bumped the date.

Never incentivize owners to set excessively long intervals to inflate on-time rates. Intervals must match risk levels and policy limits; changing an interval requires rationale and authority.

## 15. Real-World Scenario: Managing Review Schedules for Vendor Access Risk

A vendor provides remote support for the CRM system. An initial assessment reveals shared support accounts, non-time-bound access privileges, and infrequent log reconciliation. A risk is opened for tracking.

**Step 1 — Identify and Open the Record.** The vendor control team discovers the issue on March 3, 2026. The record is logged on March 4 and formally opened on March 5. The register stores `identified_date`, `recorded_date`, and `open_date` separately.

**Step 2 — Assess and Assign Ownership.** The CRM service owner is assigned risk ownership; the CISO advises on controls; vendor management coordinates contract and access updates. Initial assessment rates residual risk High due to shared accounts and weak monitoring.

**Step 3 — Set Actions and Review Schedule.** The organization assigns creation of named accounts by March 20, MFA enablement by March 25, and log integration by March 30. Because the risk is High, `next_review_date` is set to April 5 to verify progress and initial effectiveness.

**Step 4 — Trigger Occurs.** On March 18, the vendor discloses a security incident affecting its remote support platform. Rather than waiting until April 5, the owner triggers an early review, working with the SOC to verify logs and inspect access scope.

**Step 5 — Log the Out-of-Cycle Review.** The actual review completes on March 19. The record logs the trigger, new data, verification results, and decision to suspend access pending full inspection. `last_review_date` updates to March 19; the prior April 5 schedule stays in history.

**Step 6 — Update Next Schedule.** Following review, the owner sets `next_review_date` to March 26 to verify access restoration conditions. Action deadlines continue to be tracked separately rather than replaced by the new review date.

**Step 7 — Verify and Decide.** On March 26, the organization inspects named accounts, MFA, session-based access, and logs. If evidence passes, residual risk is reassessed. If not, access remains restricted and the risk is escalated.

**Step 8 — Sustain Monitoring.** Once controls stabilize, the review interval can be adjusted per risk level and policy. The interval change decision, approver, and rationale are retained.

This scenario demonstrates that periodic review dates are a governance ceiling, never an excuse to delay action when new events arise. Open date, actual review date, next review date, and action deadlines must remain separate to reflect accurate history.

## 16. Evidence for Governance and Audit

To demonstrate effective management of open dates and review schedules, organizations should retain:

- Procedures defining `identified_date`, `recorded_date`, `open_date`, and review fields.
- Risk records with ID, open date, owner, and status.
- Identification sources and timestamped discovery evidence.
- Review schedules by risk level and rationale for interval selection.
- Reminders, assignments, and owner acknowledgments.
- Review records containing actual date, scope examined, outcome, and confirmer.
- Control evidence, incidents, changes, and data relied upon during reviews.
- History of `next_review_date` changes and justifications.
- Lists of overdue risks and escalation evidence.
- Acceptance decisions, expiration dates, and renewal/revocation logs.
- Treatment actions, completion deadlines, and closure evidence.
- Metric reports on risk age, on-time reviews, and overdue reviews.

An auditor should be able to trace from a dashboard down to the source record, from the record to review logs, and onward to decisions and evidence. Retaining only a latest-date field without history limits accountability.

## 17. Common Mistakes

- **Using one date field for everything.** Open date, review date, action deadline, and closure date get conflated.
- **Setting open date to the incident date.** Records may be opened later; keep event dates separate.
- **Resetting open date after each review.** Risk age is artificially reset and history is corrupted.
- **Updating last review date just for sending a reminder.** Update it only when a review genuinely finishes.
- **Setting next review date out of habit.** Cadence ignores risk level, obligations, or rate of change.
- **Reviewing only on calendar schedules.** Incidents, vulnerabilities, or material changes fail to trigger early reassessment.
- **Confusing review due date with action due date.** An overdue task gets hidden behind a distant review date.
- **Extending dates without rationale or approval.** Overdue items are masked rather than resolved.
- **Failing to track expiring acceptance decisions.** Risks continue relying on lapsed approvals.
- **Assigning no single clear owner.** Notifications go to a group mailbox while no one owns completing the review.
- **Closing risks when actions finish without verification.** Residual risk remains unassessed.
- **Not retaining change history.** It becomes impossible to explain why review schedules shifted.
- **Measuring only on-time review rate.** Records may be rubber-stamped without substantive assessment.

## 18. Self-Check for Managing Open Dates and Review Dates

When reviewing a risk register, ask:

1. Are identified date, recorded date, and open date clearly separated?
2. Does the open date accurately reflect when the record formally opened?
3. Does every open risk have an owner and a next review date?
4. Are review cycles based on risk level, obligations, and volatility?
5. Do triggers exist for early review when incidents, vulnerabilities, or changes occur?
6. Is `last_review_date` updated only when a review actually finishes?
7. Do reviews examine scenarios, likelihood, impact, controls, and actions?
8. Are action dates, acceptance expiry dates, and review dates managed separately?
9. Are overdue risks reminded, escalated, and documented with reasons?
10. Do schedule changes retain prior values, new values, rationale, and approvers?
11. Can dashboards pinpoint overdue risks and expiring acceptance decisions?
12. Do records hold enough evidence to reconstruct history and withstand audit scrutiny?

If any answer is unclear, identify the missing data field, rule, accountability, or evidence and assign remediation under governance mechanisms.

## Conclusion

The open date establishes when a risk record formally enters active management; identified date and recorded date explain the lag between discovery and register entry. Review dates must be separated into last review date, next review date, and actual completion date. Action milestones, acceptance expiration dates, and closure dates must likewise be managed independently.

Review intervals should reflect risk level, obligations, uncertainty, and pace of contextual change. Organizations must pair periodic schedules with early-review triggers, record substantive review outcomes, track overdue items, and preserve change history. When every milestone has a clear definition, owner, rule, and evidence trail, the risk register becomes a traceable governance tool that surfaces neglected risks and keeps decisions anchored in current reality.
