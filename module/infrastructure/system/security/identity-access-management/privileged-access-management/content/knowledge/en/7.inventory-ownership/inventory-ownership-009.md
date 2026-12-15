# Review Frequency

## Lesson Objectives

In the **Inventory and ownership** chapter of **Privileged Access Management (PAM)**, **review frequency** defines when the accuracy of inventory, ownership, and privileged access needs must be re-examined.

A once-accurate record can grow stale when users change teams, workloads shift functions, resources are replaced, or roles expand. Therefore, review schedules must tie to risk levels and change events while generating evidence of what was actually confirmed.

This lesson applies to administrative accounts, service accounts, and sensitive infrastructure. After this lesson, you can:

- Distinguish review cadences from discovery schedules, credential rotation schedules, and privilege durations.
- Choose review intervals suited to impact, rate of change, and data quality.
- Combine periodic reviews, event-driven reviews, and continuous reconciliation.
- Manage due dates, failed review attempts, uncovered gaps, and overdue cases.
- Retain evidence supporting least privilege, JIT/JEA, credential management, audits, and incident response.

## 1. What Does Review Frequency Actually Control?

The goal of a review schedule is to bound how long drift can persist unexamined through an appropriate workflow. A schedule does not fix data or revoke privileges by itself; it establishes checkpoints and remediation accountability.

In PAM inventory, questions to re-answer include:

- Do this identity and resource still exist in the exact system?
- Is the owner still accountable and capable of confirming need?
- Does the business purpose still match current work?
- Have system scope and consuming workloads changed?
- Do effective privileges still match the task?
- Are credentials, entitlement paths, and sessions managed per current requirements?
- Is observation evidence sufficiently fresh and comprehensive?

Review frequency is not just a field reading "quarterly." You must know which objects the cadence applies to, which review type, who executes it, and what counts as complete.

### Four Elements to Define Separately

| Element | Meaning |
| --- | --- |
| Cadence | Repetition interval of periodic reviews |
| Trigger events | Changes forcing a review prior to the next scheduled cycle |
| Due date | Milestone by which the review must execute per defined rules |
| Completion criteria | Evidence and decisions required to close a review |

If a cadence exists without completion criteria, clicking a confirmation button may be mistaken for a thorough review.

## 2. Different Schedules Do Not Replace One Another

| Activity | Core Question | What Does It Not Automatically Prove? |
| --- | --- | --- |
| Discovery or inventory sync | Which identities, resources, and links are currently observed? | Owner confirmed need and privileges are appropriate |
| Ownership review | Who is accountable, and is accountability still valid? | Every technical privilege of the account was analyzed |
| Business purpose review | Which work still requires the identity or access path? | The current privilege set is minimal |
| Access review | Do effective capabilities match the task? | Old credentials and active sessions were handled |
| Credential rotation | How are credentials replaced and dependencies updated? | Target-side account privileges decreased |
| JIT grant expiration | Did temporary grants end as designed? | Activation eligibility and ownership remain appropriate |
| Session monitoring evaluation | How are sensitive actions traceable? | All direct access paths passed through session recording |

A system might run discovery daily, review ownership on one cadence, and review sensitive privileges on a shorter cadence. Schedules can be coordinated into a campaign while preserving scope and outcomes for each part.

For instance, a vault successfully rotating a password is no reason to update the "privileges reviewed" date. A collector reading an account today likewise does not prove an owner recorded last year remains valid.

## 3. Define the Review Unit Before Setting a Cadence

A due date only has meaning when bound to an explicit object and content. Reviews can occur at several levels:

- A privileged identity or account.
- A privilege assignment or eligible-to-activate entitlement.
- A workload and the identities it consumes.
- A system scope with resources, ownership, and dependencies.
- A set of credentials and related consumers.
- A time-bound exception.

Do not use one account's review outcome to automatically mark the entire system reviewed. Similarly, confirming a system's owner does not mean every service account inside has a valid owner.

### Scope Must Include Indirect Privileges

If access reviews only inspect direct roles, shorter intervals will not fix blind spots. Inspect paths such as nested groups, inheritance, trusts, credential retrieval rights, and ability to modify workloads running under stronger identities.

Each platform has its own privilege evaluation rules. In review records, document exactly which sources and conditions were checked, along with parts lacking sufficient data.

## 4. Choosing Cadence Based on Risk and Rate of Change

No single cadence suits all accounts and systems. Base decisions on applicable policy, impact level, and how likely drift is between reviews.

| Assessment Dimension | Cadence Selection Question |
| --- | --- |
| Privilege impact | Can the account alter IAM, credentials, audits, sensitive data, or recovery mechanisms? |
| Blast radius | Do privileges apply to one resource or multiple systems and environments? |
| Volatility | How fast do personnel, workloads, roles, groups, and resources change? |
| Grant mechanism | Standing, conditional, JIT, JEA, or via intermediary identities? |
| Credential exposure | Are there many recipients, unmanaged copies, or shared credentials? |
| Ownership quality | Is an owner confirmed with backup contacts and handover mechanisms? |
| Observation coverage | Are failing sources, stale data, and unchecked paths known? |
| Finding history | Are excess privileges, overdue exceptions, or out-of-process changes recurring? |
| Operational dependencies | Are there rare tasks, recovery duties, or critical services needing special context? |

An account with short-lived credentials may still need frequent review if it assumes a very broad role. Rarely used emergency accounts still need review for ownership, usage conditions, and operational readiness.

### High Frequency Cannot Compensate for Weak Review Content

One team might confirm a list weekly relying solely on role names. Another team reviews less often yet analyzes effective privileges, confirms owners, and closes gaps. Quality cannot be judged by review count alone.

If schedules are too dense and cause reviewers to rubber-stamp lists without checking evidence, adjust organization, supporting data, and prioritization. Do not unilaterally stretch cadences due to staffing shortages without formal risk decisions and handling.

## 5. Combining Three Layers of Inspection

```text
Periodic review
    -> Re-check object set on committed schedule

Event-driven review
    -> Re-examine affected parts when significant changes occur

Continuous reconciliation or monitoring
    -> Detect drift and route into verification workflows

              Together feed into
                        |
                        v
     Decision + change + verification + evidence
```

### 5.1. Periodic Review

Periodic reviews catch changes that emitted no events, missed events, or unupdated records. They also create checkpoints to re-confirm accountability and need.

Maintain schedules for known objects and mechanisms to onboard new objects into schedules. Unclassified accounts should not be ignored merely because they lack an assigned cadence.

### 5.2. Event-Driven Review

| Event | What to Re-Examine |
| --- | --- |
| User transfers teams or ends duties | Purpose, groups, roles, and still-needed resource scope |
| Owner changes roles or becomes unreachable | Accountability, successor, and approval mechanisms |
| Workload changes function or environment | Business purpose, identity, credentials, and scope |
| Role or group expands | Principals and systems receiving new capabilities |
| Trust or identity-assumption mechanism changes | Source principals, conditions, and acquirable privilege scope |
| Project or migration ends | Remaining temporary privileges, accounts, credentials, and jobs |
| Additional consumer shares credential | Ownership, usage scope, and rotation dependencies |
| Signs of abuse appear | Investigate, preserve evidence, and contain impact per incident procedures |

Do not wait until the next periodic cycle to review privileges of someone who ended their duties. For active incidents, periodic reviews do not replace incident response.

### 5.3. Continuous Reconciliation

Tools can detect invalid owners, privilege increases, new resources, or out-of-catalog credentials. Those signals should generate verification tasks with accountable parties.

Do not turn every alert into automatic revocation if rules lack clarity and impact checks. Conversely, do not mark a review successful simply because one reconciliation run emitted zero alerts.

## 6. Example Schedule Construction by Risk Group

The table below is **hypothetical for an illustrative organization**, not a mandatory standard or verbatim recommendation:

| Group in Example | Hypothetical Periodic Cadence | Event-Driven Checks |
| --- | --- | --- |
| Rights to edit IAM, credentials, or broad production admin | Every 30 days | When roles, trusts, owners, or consumers change |
| Scoped production operational privileges | Every 90 days | When tasks, resources, or identities change |
| Narrowly scoped sensitive privileges in low-churn environments | Every 180 days | When environment, sensitivity, or privilege scope changes |

Numbers only illustrate tying cadences to classifications. In practice, organizations must define criteria, requirement sources, and authorized decision-makers.

### Multiple Requirements Applying to the Same Object

One account may simultaneously fall under periodic access review, ownership review, and an expiring exception. Do not pick the longest cadence to cover all obligations.

Maintain separate schedules by review type or run a unified campaign able to prove each part was satisfied. If an event only requires a trust review, its outcome does not automatically reset the full access review date.

### Missing Information Must Be Handled, Not Skipped

If an account's risk group is unknown, assign a pending-classification status and handler per workflow. Do not default it into the longest-interval group.

For accounts with unknown owners or unverified major administrative power, prioritize resolving gaps rather than waiting out a long cycle.

## 7. Calculating Due Dates with Clear Rules

Choose a calculation method and apply it consistently. Two common approaches mean different things:

| Scheduling Method | Characteristics | What Needs Control |
| --- | --- | --- |
| Fixed calendar milestones | E.g., review within each quarter or on fixed dates | Late reviews must not mask an already overdue cycle |
| Interval from valid completion | Next cycle bases on a review meeting criteria | Failed attempts, retries, or metadata-only edits must not reset the clock |

Distinguish **days** from **calendar months**. Three months does not always equal 90 days. If using monthly milestones, define rules for dates absent in target months. If using timestamps, maintain consistent timezones or standard UTC time.

### Illustrative Calculation Example

Suppose a review type uses every three calendar months from valid completion. A review completes on `2026-06-15`, making the next due date `2026-09-15` in the specified timezone.

If a role change on `2026-07-02` triggers an event-driven review, that event carries its own deadline per policy. Do not wait until `2026-09-15` to inspect that change.

If the event-driven review only evaluates the new role portion, the full review due date remains unchanged. It may only count as completing the periodic review when scope, evidence, and criteria truly cover the corresponding obligation.

### Prevent Administrative Actions from Slipping Deadlines

The following actions do not automatically create a valid review:

- Syncing data from sources.
- Reassigning the reviewer.
- Retrying a failed collection job.
- Editing due dates without rationale.
- Clicking confirm while mandatory data is missing.
- Extending exceptions without authorized re-review.

If overdue, preserve overdue history. When a late review completes, record the actual completion time and next cycle calculation; never alter history to look on time.

## 8. Defining When a Review Is Complete

A review requires scope, executor, evidence sources, conclusions, and unresolved items. Not every review must alter privileges; keeping privileges intact can be a valid, justified conclusion.

Two status flows can be separated:

```text
Review flow:
Due -> In progress -> Sufficient evidence and decision reached
                   -> Missing data / undecided

Finding remediation flow:
Finding -> Assigned owner -> Apply change -> Verify outcome
```

Per organizational workflow, a review may close once full decisions exist and findings are assigned. In that case, status must indicate open remediation work remains. Never interpret "review complete" as "all privileges reduced" or "zero risk remains."

If criteria require mandatory data that is missing, do not close a full review with a promise to add it later. Partial results, exceptions, or pending states can be recorded per approved mechanisms.

### Minimum Evidence to Define in Design

- Target object set and review type executed.
- Data snapshot timestamp, scope version, and used sources.
- Extent to which owner, purpose, and privileges were examined.
- Decision-maker and actual completion timestamp.
- Conclusion to retain, modify, revoke, switch mechanisms, or investigate further.
- Findings, remediation assignees, deadlines, and verification criteria.
- Data gaps, exceptions, and conclusion limitations.

If a review covers multiple accounts yet two lack evidence, store results per object or scope portion. Never let an overall status hide incomplete items.

## 9. Storing Timestamps Separately

| Milestone | Meaning | Mistake to Avoid |
| --- | --- | --- |
| Last data observation | When collector or source supplied data | Treating it as owner confirmation date |
| Last review attempt | When an execution attempt started | Treating failed attempts as complete |
| Last valid completed review | When corresponding scope met criteria | Applying narrow-scope review to entire system |
| Current due date | Obligation due per rules | Pushing forward when incomplete |
| Event occurrence time | When significant change occurred | Recording only detection time and losing lag visibility |
| Event recording time | When system or ops team learned of event | Assuming it always equals occurrence time |
| Finding remediation due date | When changes must apply and verify | Merging with review closure date |

The example below is an **illustrative review schedule record**, not a product configuration:

```yaml
review_schedule:
  id: pam-review-schedule-example-009
  subject_ref: production/orders-service-account
  review_type: inventory-ownership-and-access
  scope_ref: orders-production-scope
  cadence:
    policy_ref: internal-example-policy
    mode: calendar-months-after-valid-completion
    interval: 3
    timezone: Asia/Ho_Chi_Minh
  responsibility:
    primary_team: orders-operations
    escalation_team: platform-governance
  timestamps:
    last_observed_at: '2026-08-30T08:00:00+07:00'
    last_review_attempt_at: '2026-08-30T10:00:00+07:00'
    last_valid_review_completed_at: '2026-06-15T15:00:00+07:00'
    periodic_due_at: '2026-09-15T15:00:00+07:00'
  current_attempt:
    state: blocked-by-missing-evidence
    missing_source: target-permission-snapshot
  evidence_ref: protected-records/review-attempt-example-009
```

Fresh data on Aug 30 does not alter the valid completion on Jun 15. The Aug 30 attempt lacked required evidence and therefore did not generate the next cycle.

If an extension is approved, record both original due date, new due date, decision-maker, and rationale. Do not erase original deadlines or edit past completion dates.

## 10. Scenario: Owner Changes Between Review Cycles

Suppose a system uses a full review schedule every three calendar months from valid completion. That is the rule in this illustrative scenario.

| Date | Event | How to Record |
| --- | --- | --- |
| 01/08 | Full review completes | Save result and next due date 01/11 |
| 10/09 | Owner transfers to another team | Trigger event-driven review on ownership and affected privileges |
| 12/09 | New owner accepts handover | Record accountability confirmation; do not assume all privileges reviewed |
| 01/11 | Target permission collection run fails | Keep old due date and missing items; do not mark complete |
| 03/11 | Data available for 8 of 10 objects | Record reviewed portion and two objects lacking sufficient evidence |
| 05/11 | Data complete; full review reaches decisions | Record late completion, open findings, and next cycle per rules |

### Lessons from the Scenario

The event-driven review on 12/09 addresses ownership without necessarily covering all duties of the periodic cycle. Failed collection runs do not reset the clock. Partial results must be represented explicitly.

Upon completion on 05/11, the next cycle can be scheduled per chosen rules while keeping evidence that the prior cycle ran late. If using fixed calendar milestones instead of completion-based intervals, the next milestone follows the corresponding fixed schedule.

Having a new owner also does not automatically revoke the previous owner's privileges. Inspect related grant relationships and credential or session states if privileges changed.

## 11. Organizing Execution So Schedules Remain Viable

### Assign Clear Decision-Makers

The service owner confirms need; the resource or platform owner helps evaluate privileges; the IAM/PAM team provides data and control mechanisms. One team may hold multiple roles, provided who is accountable for conclusions stays clear.

Do not hand reviewers a bare list of roles without context. Dossiers should include purpose, resources, changes since last review, entitlement sources, and notable findings.

If a reviewer leaves the organization or loses context, hand over the review. Reassigning the person does not make the prior review obligation vanish.

### Staggering Schedules and Prioritization

Campaigns can be batched into groups so all reviews do not fall due on a single day. Distribution must align with cadence rules and avoid silently extending maximum acceptable intervals.

When backlogs build up, prioritize by potential impact and urgency. A trust change on a broad admin account warrants different scrutiny than a description update on a test resource.

### Controlled Work Consolidation

Multiple events may affect the same account. They can consolidate into one work item if source events, inspection scope, and applicable deadlines are preserved. Do not let a less urgent new event overwrite an earlier deadline from an older event.

One comprehensive review can satisfy multiple obligations if evidence genuinely covers each obligation. Link the unified outcome to each corresponding schedule rather than simply moving all dates to the same day.

### Pre-Deadline Data Preparation

Before due dates, inspect data sources, reviewer identities, and unclear scope segments. Preparation cuts delays without counting as a completed review.

Collector permissions must also remain appropriately scoped. Do not grant full system-wide admin rights to collectors merely to simplify reviews.

## 12. Handling Overdue Cases and Exceptions

Overdue is a state to manage, not a reason to unilaterally alter due dates.

A handling flow can include:

1. Identify which reviews are overdue and which portions remain incomplete.
2. Distinguish root causes: missing reviewer, missing data, ownership dispute, or undecided.
3. Assess impact of lacking a conclusion.
4. Assign accountability, escalate, and apply appropriate measures per authority.
5. If exceptions are needed, store rationale, scope, deadline, and exit conditions.
6. Complete the review with actual evidence, then continue addressing findings.

No single automated response fits all overdue accounts. Immediately disabling a recovery identity or critical service account can cause operational impact. Keeping broad privileges indefinitely is likewise inadequate.

Interim measures may include restricting new privilege grants, increasing monitoring, narrowing usage paths, or other system-appropriate mechanisms. Accurately document which measures applied and which risks remain.

### Exceptions Do Not Make Reviews On Time

A decision accepting continued operation can allow planned remediation, but should not erase historical late status. Reports must distinguish reviewed, overdue, and handled under exception.

If issues recur, inspect data sources, assignments, and schedule viability. Changing cadences requires justification, never just making metrics look better.

## 13. Verifying Outcomes Related to PAM

Reviews can lead to retaining privileges, reducing privileges, changing ownership, splitting identities, or changing credential mechanisms. Each decision requires corresponding verification.

| Decision | Follow-Up Check Required |
| --- | --- |
| Retain privileges | Need, scope, conditions, and confirming parties are justified |
| Change owner | Accountability handover and old user/team privileges reviewed |
| Narrow privileges | Excess capabilities removed and valid tasks still run |
| Move to JIT | Activation conditions, duration, re-granting ability, and sessions handled |
| Move to JEA | Tasks, parameters, targets, and tool-modification ability genuinely constrained |
| Rotate credentials | Dependent parties switched and old credentials handled per objective |
| End of need | Related privilege paths, credentials, and sessions examined |

Do not defer every remediation step to the next review cycle. Urgent findings require dedicated deadlines. If changes applied without verification, maintain that pending state instead of marking remediated.

Credentials and sessions have different lifecycles across platforms. Revoking a grant does not automatically guarantee all tokens or sessions lost capability; nor should one assume tokens always keep privileges until expiration. Plans must rest on actual mechanics.

## 14. Measuring Review Schedules with Clear Denominators

Useful metrics include:

- Number of review obligations due in the period.
- On-time completion rate.
- Count completed late and count still overdue.
- Count of partial outcomes or attempts blocked by missing data.
- Percentage of objects with conclusions per campaign.
- Count of unapplied or unverified findings.
- Count of change events not yet linked to required reviews.

### Example Metric Calculation

Suppose **12 review obligations are due** in the period, all sharing the same defined counting unit:

| Outcome | Obligation Count |
| --- | --- |
| Completed on time | 9 |
| Completed late | 2 |
| Incomplete past due | 1 |

On-time completion rate is **9/12 = 75%**. Total completion rate at reporting time is **11/12**, roughly **91.7%**. Both metrics answer different questions.

If a review produces unresolved findings, report them separately. Never lump "assigned to owner" into verified-complete findings.

### Avoid Shifting Denominators to Mask Gaps

An unreachable account still belongs in the appropriate scope. Do not drop failing objects from a campaign and report 100%. If scope genuinely changes, save the decision, version, and rationale.

Do not mix account counts, grant counts, and system counts in one ratio without defining the unit. One account with multiple review types can generate multiple obligations; explain that clearly.

For dynamic scopes, save the object set at freeze milestones and rules for mid-cycle additions or removals. Results at one point in time do not prove all subsequently created resources have been reviewed.

## 15. Protecting and Retaining Evidence

Schedule and review records should link:

1. Cadence rules and policy version used.
2. Target objects, scope, and review type.
3. Original due dates, due date changes if any, and rationale.
4. Attempts, missing data, and triggering source events.
5. Confirming party, decision, and actual timestamp.
6. Remediation work items, exceptions, and verification results.

Inventory and entitlement records can reveal architecture, administrative paths, and sensitive resources. Restrict read/write permissions, protect history, and retain per applicable policy. Never place passwords, tokens, or private keys in review records.

An auditor must be able to reconstruct why a schedule was chosen, which cycles slipped, and which decisions remain unexecuted. A single confirmation date cannot substitute for that evidence chain.

## 16. Self-Assessment Scenario

An organization mandates reviewing all privileges of release accounts quarterly. Collectors sync daily. Mid-quarter, an account receives IAM-editing rights and the previous owner transfers teams. At quarter-end, the reviewer merely confirms the new owner and marks the entire review complete.

### Points to Catch

- Daily sync does not prove privileges were evaluated.
- IAM-editing rights constitute a change requiring event-driven review and may alter risk classification.
- Owner team transfer requires accountability handover and reviewing related privileges.
- Confirming the new owner does not cover reviewing all privileges.
- Completion status must reflect actual evidence scope.

### Remediation Approach

Separate confirmed ownership from unreviewed privileges. Add an evaluation of effective privileges, IAM-editing need, entitlement conditions, and related indirect paths. Record overdue obligations, assign finding remediation, and re-evaluate cadence based on current risk levels.

If IAM editing does not belong to release duties, create a privilege-reduction change with proper verification. If a separate valid need exists, document the task and corresponding controls instead of keeping broad privileges under one generic confirmation.

## 17. Review Frequency Design Checklist

- Clearly define target objects and review content types.
- Choose cadences based on risk, churn, and applicable requirements.
- Establish trigger events prior to periodic cycles.
- Document deadline calculation rules, timezones, and handling of fixed vs. completion-based schedules.
- Distinguish fresh data, attempts, and valid completed reviews.
- Define completion criteria and representation of partial results.
- Designate reviewers, escalation contacts, and missing-data accountability.
- Retain original deadlines and overdue history when extending or completing late.
- Separate review completion from verified remediation.
- Measure using auditable units, denominators, and scopes.

Review frequency delivers value when it catches drift on time and forces inventory, ownership, and privilege needs to be re-examined with evidence. Effective schedules combine **risk-based cadences, change events, and traceable outcomes**, rather than merely adding confirmation dates to a catalog.
