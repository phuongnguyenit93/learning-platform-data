# Tracking Deadlines and Status

A learner emails a personal data access request late Friday. Support forwards the email to engineering on Monday; engineering replies that account verification is needed, while the storage vendor is checking backups. Two weeks later, the ticket is still labeled **“In Progress.”** Nobody is sure when the deadline clock started, who owns the next step, what has already finished, or whether the learner will receive a timely reply.

This is the core problem of **data subject rights request deadline and status tracking**. A sound workflow must show clearly **when the request arrived, which deadline applies, what step it is on, who owns it, what is blocking it, how far the decision has been executed, and what the requester has been told**.

This lesson belongs to the **Request Intake and Handling** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It connects request management with privacy protection across the full lifecycle: purpose specification, data minimization, transparent notice, data subject rights, *Privacy by Design*, sharing, retention, deletion, and privacy impact assessments.

> **Important Legal Boundary:** Rights types, response periods, day-counting methods, start triggers, extension eligibility, verification or clarification impacts, explanation duties, and exceptions differ under applicable laws. There is no universal day count or “clock pause” rule across every jurisdiction. Dates and day counts in the examples below are **hypothetical configurations for governance training**, not legal deadlines for any real service.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **statutory deadlines** from **internal SLAs/targets** and technical coordination milestones.
2. Identify key timeline events to store: intake, verification, classification, assignment, decision, execution, response, completion, and reopening.
3. Design clear processing statuses showing where a request stands without confusing **closing a ticket** with **full rights fulfillment**.
4. Model data structures for request records, right categories, scope, deadlines, owners, recipients, and evidence.
5. Configure pre-deadline alerts, overdue handling, backlog reporting, and escalation workflows.
6. Manage multi-right requests, verification/clarification dependencies, and vendor coordination.
7. Test workflows using realistic scenarios and explain outcomes transparently to data subjects.

## 2. Tracking Two Dimensions Properly: **Deadlines** and **Status**

A request may sit in “verifying” while already nearing its response deadline. Another request may have sent a timely reply while deletion in an auxiliary system remains unverified. Manage **independent dimensions**:

| Dimension | Core Question | Required Information |
| --- | --- | --- |
| **Deadline** | By when must a specific action happen under applicable rules and commitments? | Receipt timestamp, calculation rule, response due date, internal step targets, alerts, completion timestamps. |
| **Status** | Which workflow step is active and what is done? | Intake, verification, rights review, assignment, execution, awaiting result, response, completion. |
| **Decision** | Is the request granted fully, partially, or denied under what conditions? | Legal grounds, scope, exceptions, decision maker, evidence. |
| **Execution** | Have systems and recipients applied the decision? | Task list, API outcomes, recipient confirmations, re-checks. |
| **Communication** | What has the requester been informed of and when? | Acknowledgments, valid info requests, extension notices where applicable, outcome replies. |

**Never use a single `status=done` value to substitute for all five dimensions.** Seeing one step finish never proves the full right was fulfilled.

### 2.1. Distinguishing “Responded” vs. “Executed”

- **Responded:** the organization sent information or a decision to the requester in the required manner and timeframe.
- **Executed:** required operations within the decision scope have completed and been verified.
- **Case closed:** workflow holds evidence, outcomes, and any follow-up obligations or exceptions managed under rules.

These three moments can coincide, yet never assume they always do. Sending an email saying “we have deleted your data” while a queue or vendor still holds data slated for deletion can make the response inaccurate.

### 2.2. One Request Can Spawn Multiple Work Branches

An individual can simultaneously request data access, contact correction, and deletion of unneeded records. Each branch may invoke different rights/conditions, needing separate owners and evidence. The parent case can share a communication channel, yet **never mark everything successful just because one branch finished**.

## 3. Determining Deadlines from Applicable Rules

### 3.1. Do Not Start by Picking a Day Count in a Ticketing Tool

The first question is not “Should we set a 7- or 30-day SLA?” It is:

1. **Which right** and processing activity does the request concern?
2. **Which law, territory, organization type, and role** apply?
3. How do rules define **when the clock starts**?
4. Are periods measured in **calendar days, business days, months, hours**, or another unit?
5. Are there distinct milestones for **receipt acknowledgment**, substantive reply, extension notice, denial explanation, or other steps?
6. Under what conditions are extensions/adjustments permitted, who approves, and what evidence is required?
7. Does the request demand a dedicated procedure due to data sensitivity, children’s rights, or dispute nature?

Build a **vetted legal rules table** first, then automate deadline calculation. Never rely on a CRM’s default clock to claim compliance.

### 3.2. Distinct Milestones Often Confused

| Milestone Type | Meaning | Example |
| --- | --- | --- |
| Statutory response deadline | Time by which a reply/action is required under applicable rules. | Access response due under the determined rule. |
| Extension notice/decision deadline | Time by which notice must issue if an extension mechanism applies. | Communicating reasons and extra period under permitted conditions. |
| Internal intake target | Time for support to tag and triage. | Processing new intake within the right shift window. |
| Technical coordination target | Time for data/API teams to complete assigned tasks. | Extracting data inventory ahead of reply deadline. |
| Vendor turnaround target | Expected time for recipients to confirm execution scope. | Returning copy-reconciliation results per contract/workflow. |
| QA / case closure target | Time to finish verification and archiving. | Auditing execution after replying to the user. |

**Internal targets typically must be earlier than statutory deadlines** to leave room for verification, exceptions, cross-system coordination, and drafting replies. Internal targets never alter statutory deadlines.

### 3.3. Waiting Statuses Do Not Automatically Pause Clocks

Statuses such as:

- `awaiting_identity_verification`
- `awaiting_user_clarification`
- `awaiting_vendor`
- `awaiting_legal_review`
- `blocked_by_system_failure`

**do not mean the statutory clock pauses automatically.** Any effect of these events on deadline calculation must be determined independently under applicable law.

Where regulations allow adjustment or extension, the record must capture **grounds, triggering event, timestamp, decision maker, notice duty, and revised due date**. Never overwrite the old deadline silently without preserving history.

### 3.4. Precision in Dates, Hours, and Timezones

Rules should explicitly specify:

- Does the clock run from **date of receipt, exact receipt timestamp, date of completeness**, or another statutory event?
- Does “one month” mean **one calendar month**, rather than hardcoding 30 days?
- How do deadlines falling on weekends or public holidays behave under governing law?
- Is the cutoff 00:00, end of day, or another statutory cutoff?
- Which timezone does the system compute and display in, and does display align with the jurisdictional context?
- Do multiple jurisdictions impose differing rules for one person or activity?

For example, systems may store standardized UTC timestamps in databases and render local time, yet **timezone conversion never dictates legal rules**. If law counts days in a specific locality, the calculator must reflect that.

## 4. Deadline Governance Model

### 4.1. Four Milestones to Manage Clearly

1. **`received_at`:** exact moment the organization actually received the request through an accepted channel.
2. **`applicable_rule_ref`:** reference to the context-specific vetted deadline rule.
3. **`response_due_at`:** exact due timestamp calculated by that rule.
4. **`response_sent_at`:** exact moment an appropriate response was actually sent.

Real workflows may track additional dates for extension decisions, execution, supplemental replies, or appeals. Tracking these four prevents confusing “when a ticket was opened” with “when the request was received.”

### 4.2. Store Both Due Date **and How It Was Calculated**

Storing `due_date = 2026-12-20` alone does not explain why that date was chosen. Retain **rule code, version, calculation inputs, adjustment decisions, and approver**.

Fictional illustrative record—not a legal deadline:

~~~yaml
request_id: DSR-DEMO-005
received_at: "2026-11-30T09:15:00+07:00"
rights:
  - access
deadline:
  rule_ref: INTERNAL_TRAINING_RULE_20_CALENDAR_DAYS
  rule_version: example_v1
  rule_source: hypothetical_training_policy_only
  response_due_at: "2026-12-20T09:15:00+07:00"
  time_zone: Asia/Ho_Chi_Minh
  extension_applied: false
  legal_validation_status: not_applicable_demo
owner: privacy_request_team
request_status: in_progress
response_sent_at: null
~~~

**This is a hypothetical internal rule illustrating tracking mechanics**, not a statement that law mandates 20 days. In production, `rule_ref` must point to an assessed, appropriate rule. Deadlines depend on governing calculation rules; never derive a universal formula from this sample.

### 4.3. Overall Deadline vs. Task Deadlines

If overall response has a due date, teams can set earlier internal targets:

| Task | Owner | Internal Target | Completion Evidence |
| --- | --- | --- | --- |
| Intake and triage | Support / Privacy | Early after receipt per workflow. | Identified request, right types, and channel. |
| Proportionate verification | Verification team | Early enough not to block downstream steps. | Method, result, data collected. |
| Data scope/source discovery | Data owners | Ahead of decision target. | Asset and recipient map to inspect. |
| Grounds/exception assessment | Privacy / Legal | Buffer remaining before response. | Approved opinion and processing scope. |
| Execution per decision | Engineering / Vendors | Ahead of completion target. | API outcomes, jobs, confirmations. |
| Verification and response | Case owner | Before applicable rule deadline. | QA outcomes and dispatched notice. |

Internal targets can flex by complexity, yet **never push out statutory deadlines to accommodate internal steps**.

## 5. Designing Understandable, Accountable Processing Statuses

Granular workflows reveal exactly where a request stalls. Yet too many statuses confuse staff updates and user tracking.

### 5.1. Core Status Set

| Suggested Status | Meaning | Transition Criteria |
| --- | --- | --- |
| `received` | Received via a valid organizational channel. | Receipt timestamp, request type, coordinator logged. |
| `triaging` | Classifying rights, purposes, and scope. | Triage completed or clarification need documented. |
| `verification_pending` | Proportionate verification needed before some actions. | Verification succeeded or inability-to-verify decision made. |
| `assessment_in_progress` | Reviewing grounds, exceptions, and handling scope. | Decision reached or specialist input requested. |
| `fulfillment_in_progress` | Teams executing decided actions. | Tasks report results or document dependencies. |
| `verification_of_fulfillment` | Verifying changes took actual effect. | Confirmed across sources and related systems. |
| `response_preparing` | Drafting accurate response. | Content reviewed, delivery channel ready. |
| `response_sent` | Response or notice sent within defined scope. | Check whether remaining follow-up tasks exist. |
| `closed` | Completed/recorded decisions and mandatory workflow steps. | Evidence exists; no unmanaged obligations remain. |
| `reopened` | New info, execution defect, or rework required. | Reason, timestamp, and affected deadlines logged. |

These statuses are **reference designs**, not statutory lists. Capture outcomes like **partially fulfilled**, **not fulfilled under exception**, **withdrawn**, or **ineligible** in a dedicated decision field; never overload a single status string with everything.

### 5.2. Work Status and Rights Status Can Differ

For example, a case is in `response_preparing`, while a vendor deletion task remains `vendor_pending`. If the parent record omits the unverified portion, UIs may falsely report “completed.”

A practical model separates:

- **Overall case status:** current coordination stage.
- **Per-right/purpose status:** decision and fulfillment state.
- **Task status:** specific engineering, recipient, or procedural step.
- **Communication status:** notices sent/unsent, clarifications awaited.
- **Deadline status:** on track, due soon, overdue, responded appropriately.

### 5.3. Illustrative State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Triaging
    Triaging --> VerificationPending: Verification needed
    VerificationPending --> Assessment: Sufficient verification
    Triaging --> Assessment: Sufficient info
    Assessment --> Fulfillment: Decision requires execution
    Assessment --> ResponsePreparing: Decision ready to reply
    Fulfillment --> VerifyFulfillment
    VerifyFulfillment --> ResponsePreparing: Verified outcomes
    VerifyFulfillment --> Fulfillment: Remediation needed
    ResponsePreparing --> ResponseSent
    ResponseSent --> Closed: Closure criteria met
    Closed --> Reopened: Discrepancy / new info found
    Reopened --> Assessment
~~~

**State transitions never automatically alter statutory deadlines.** Every transition must record actor, timestamp, and reason; exceptional transitions require controls.

### 5.4. Never Turn “Waiting” into a Final State

`awaiting_vendor` and `awaiting_legal_review` can serve as **blocker reasons** or subtask statuses. They require:

- Who/which unit is awaited.
- Specific item to finish.
- Follow-up date.
- Impact on overall deadline.
- Escalation path if the dependency fails to reply.

Without these fields, waiting states simply let tickets sink out of sight.

## 6. Transition Rules and Completion Gates

### 6.1. Inputs, Outputs, and Owners per State

To prevent ping-ponging tickets, define:

| Transition | Checked Exit Criteria | Accountable Owner |
| --- | --- | --- |
| Received → Triaging | Channel, timestamp, and case owner identified. | Intake team. |
| Triaging → Assessment | Right types, preliminary scope, and needed verification identified. | DSR coordinator. |
| Assessment → Fulfillment | Valid decision and concrete execution tasks exist. | Authorized approver per delegation. |
| Fulfillment → Verify | Tasks reported results or documented remaining items. | Execution lead. |
| Verify → ResponsePreparing | Suitable evidence and factual reply content verified. | QA / Privacy. |
| ResponsePreparing → ResponseSent | Content and delivery channel verified. | Case owner. |
| ResponseSent → Closed | Case obligations met; any residual items have owners and dates. | Case owner / reviewer. |

Adjust criteria by right type. A valid reasoned refusal follows a different path than cross-system erasure, yet both require **decisions and evidence**.

### 6.2. Case Closure Is Not Metric Decoration

Never close early just to shrink open-ticket counts or dodge overdue metrics. If mandatory duties remain incomplete, track them via active cases or owned follow-up tasks rather than losing visibility.

Conversely, do not force every case to show deleted records before closing. Requests can properly resolve through data access, rectification, justified exception notices, or other measures under applicable law.

## 7. Managing Verification or Clarification Delays

### 7.1. Proportionate Identity Verification

An access request may require verification to prevent leaking data to others. Yet **demanding government IDs in every case** creates barriers, gathers sensitive data, and elevates risk.

Consider:

- Is the sender logged in through an authenticated channel?
- How sensitive is the requested data?
- Can verification rely on lower-data methods?
- Do legal representation or children’s cases require authority checks?
- Where is verification data kept, for how long, and who sees it?

### 7.2. How Does Verification Affect Deadlines?

Separate two aspects:

- **Operational:** waiting for input delays dependent downstream tasks.
- **Legal:** whether clock starts shift or extensions apply is determined strictly by applicable law.

Never assume “the user hasn’t sent ID yet so the clock stops.” If a concrete rule affects deadlines, record **grounds, event, timestamp, and calculation**, and communicate clearly.

### 7.3. Clarifying Overly Broad Requests

“Give me all data” can be handled by checking records or requesting reasonable scoping under law. Clarification narrows scope but **never permits indefinite delay**.

Clear question example:

> Would you like data relating to your learning account, completion history, support records, or all data within applicable rights scope? We will explain what can be provided and how it is handled.

Never demand users know database table names, vendor names, or legal jargon just to be accepted.

## 8. Multiple Rights and Scopes in One Case

### 8.1. Never Lump Distinct Rights Under One Arbitrary Deadline

Suppose a learner writes:

> “I want to see data about me, fix my name on the certificate, and stop getting promo emails.”

At least three branches exist:

| Branch | Handling Questions | Potentially Involved Systems |
| --- | --- | --- |
| Data access | What data is in scope; is third-party data present? | Accounts, study history, support, analytics. |
| Rectification | Is the current name wrong; which source is authoritative? | Profiles, certificates, synced copies. |
| Stop marketing | Consent withdrawal or objection under applicable grounds? | Mailing lists, ad tools, vendors. |

Each branch may carry **distinct deadlines, evidence, and outcomes**. Replies can be combined or staggered per request, provided scope and deadlines are governed accurately.

### 8.2. Duplicate and Supplemental Requests

Users may send identical requests via email and form. Avoid spawning two unlinked cases sending conflicting replies, yet never **erase the original receipt timestamp** during merging.

Link messages, intake sources, actual timestamps, and merge reasons. If new content arrives, assess whether it **supplements the existing case** or forms **a separate request** under rules and context.

### 8.3. Multi-Jurisdictional Cases

If systems serve users across regions, never default to the shortest or longest period as a single global legal rule. Store **applicable framework, determination basis, configured rule, and specialist escalation triggers**.

A global internal SLA remains useful operationally, without replacing regional and right-specific compliance evaluation.

## 9. Data Maps, Copies, and Recipients Drive Progress

An erasure or access request reaches far beyond the primary profile table.

### 9.1. Where Data Can Live

| Asset Group | Examples | Progress to Track |
| --- | --- | --- |
| Primary database | Accounts, progress, grades. | Identify data and applicable rights rules. |
| Analytics warehouse | Usage events, inferred scores, reports. | Check linkage, purpose, and identifiability. |
| Messaging systems | Marketing emails and service alerts. | Separate purposes; update choices or rights. |
| User files | Photos, assignments, support tickets. | Check third-party data and access controls. |
| Logs/traces | Account IDs, IPs, action metadata. | Review security/ops duties and exceptions. |
| Caches/queues | Temp copies, queued jobs, retries. | Prevent reapplying stale data or states. |
| Backups | Historical snapshots. | Manage retention, restore rules, and direct-edit exceptions. |
| QA/dev environments | Production copies, debug dumps. | Locate lingering real personal data. |
| Vendors | Infra, analytics, support, AI tools. | Define roles, coordination duties, confirm execution. |

Not every asset falls within every right or requires instant deletion. **The mandatory task is verifying exact scope, grounds, obligations, and status per task**, avoiding sweeping generalizations.

### 9.2. Managing Partner Delays

A vendor may need time to reconcile its systems, yet vendor latency **never automatically extends the organization’s statutory deadline**. Dispatch early, enforce contract/SLA workflows, track internal targets, assign owners, and maintain escalation paths.

### 9.3. Outcomes Must Carry Confidence Levels

Distinguish:

- `task_submitted` — request dispatched to system.
- `task_acknowledged` — system/recipient confirmed receipt.
- `task_processed` — recipient reported execution.
- `task_verified` — appropriate evidence or verification confirmed.
- `task_failed` — error, no outcome.
- `task_exception_review` — exception raised requiring review.

An API returning HTTP 202 usually signals async acceptance; **never treat it as proof that data was deleted or corrected**.

## 10. Dashboards and Pre-Deadline Alerts

A useful dashboard surfaces **what needs action next**, not merely total ticket counts.

### 10.1. Queues to Monitor

| Queue | Meaning | Action |
| --- | --- | --- |
| **Newly received, untriaged** | Risk of dropped channel or missed right. | Assign triage and calculate deadline. |
| **In progress, time remaining** | Owned and planned. | Track milestones; avoid last-minute rush. |
| **Due soon** | Decision or next step needed promptly. | Prioritize and review missing items. |
| **Overdue** | Exceeded an applicable deadline rule. | Escalate, resolve, log root cause and remediation. |
| **Awaiting verification/clarification** | Dependent on requester or verification step. | Track reminder dates and statutory clock impact. |
| **Awaiting specialist/vendor** | Internal or external dependency. | Assign follow-up owner. |
| **Responded, execution unverified** | Risk of premature closure or inaccurate reply. | Reconcile remaining work and manage obligations. |
| **Reopened requests** | New data or discrepancy discovered. | Log reason and review new/old deadlines properly. |

### 10.2. Metrics Worth Measuring

- **Open requests by right, purpose, and complexity.**
- **Requests lacking a determined deadline rule**, needing urgent triage.
- **On-time response rate under applicable rules**, distinct from internal closure rate.
- **Overdue counts and overdue duration**, segmented by root cause.
- **Wait times across verification, decision, engineering, and vendors.**
- **Rate of requests backed by complete execution evidence** where execution applies.
- **Reopen rate**, task failures, or data resurrection events.
- **Volume involving third-party data**, exceptions, or multiple jurisdictions.

Never race for “fastest closure” if that incentivizes baseless denials, wrong-person deliveries, or skipped systems.

### 10.3. Time-Remaining Alerts

Reminders can trigger at illustrative thresholds like 50%, 75%, or 90% of internal time elapsed, or a set number of days before the computed deadline. These are **illustrative operational thresholds**, not statutory milestones.

Alerts should contain:

1. Request ID and implicated rights.
2. Rule-based deadline and timezone.
3. Current status and accountable owner.
4. Blocking task or pending decision.
5. Link to the access-controlled case record.
6. Escalation level and expected action.

Never paste full request text, verification documents, or sensitive data into broad internal Slack/email alerts.

## 11. Handling Near-Due and Overdue Requests

### 11.1. Near-Due Is Not the Time to Edit Deadlines

If a case awaits a vendor or legal decision, the owner should:

- Audit what is genuinely missing and what scope can finish now.
- Raise priority and escalate ownership as needed.
- Check whether valid extension rules or mandatory notices apply.
- Prepare truthful communication on scope and outcomes per rules.
- Log causes, owners, and next-step remediation plans.

**Never toggle `extended=true` to hide overdue alerts** without confirmed legal grounds and notice procedures.

### 11.2. Once Overdue

Do the following:

1. Never hide or alter receipt dates to erase overdue trails.
2. Confirm applicable rights, deadlines, and actual reply duties.
3. Escalate to decision makers, prioritize execution, and halt ongoing harm.
4. Log root causes, systems, or blocking dependencies.
5. Notify the requester or relevant authorities where legally required.
6. Complete remaining tasks, verify, and run root-cause prevention.

A late response **must never be logged as on-time** merely because a UI lets staff edit `response_sent_at`.

### 11.3. Controlled Deadline Adjustments

Where a regulation genuinely permits extension or adjustment, record:

~~~yaml
deadline_adjustment:
  request_id: DSR-DEMO-005
  adjustment_type: example_extension_if_legally_permitted
  legal_rule_ref: must_be_validated
  triggering_facts_ref: case_specific_evidence
  approved_by: authorized_reviewer
  decision_at: null
  original_due_at: "2026-12-20T09:15:00+07:00"
  revised_due_at: null
  notice_required: to_be_assessed
  notice_sent_at: null
  audit_event_ref: null
~~~

This is strictly an **illustrative structure**. Extension rules vary across legal regimes; never populate `revised_due_at` to push deadlines unless governing rules allow it.

## 12. Governance Data: Parent Case, Right Branches, and Subtasks

Operational systems need **structured data**, not free-text ticket comments alone.

### 12.1. Parent Case Record

Useful fields:

| Field | Meaning |
| --- | --- |
| `request_id` | Stable request ID. |
| `subject_ref` | Access-controlled data subject reference. |
| `requester_role` | Verified direct subject or representative. |
| `received_at`, `source_channel` | Intake timestamp and channel. |
| `applicable_rule_ref` | Governing deadline rule. |
| `response_due_at` | Calculated and confirmed due timestamp. |
| `owner_id`, `escalation_owner` | Operational owner and escalation contact. |
| `overall_status` | Current coordination step. |
| `communication_state` | Whether receipt, clarification, decision, and reply were sent. |
| `privacy_risk_flags` | Sensitive data, children, high impact, third-party data. |
| `audit_ref` | Change history and protected evidence location. |

### 12.2. Right/Purpose Branches

~~~json
{
  "case_id": "DSR-DEMO-005",
  "rights": [
    {
      "right_type": "access",
      "scope": ["learning-account", "learning-progress"],
      "decision": "under_review",
      "fulfillment": "not_started",
      "response_due_at": "2026-12-20T09:15:00+07:00"
    },
    {
      "right_type": "rectification",
      "scope": ["certificate-display-name"],
      "decision": "approved_for_correction",
      "fulfillment": "in_progress",
      "response_due_at": "2026-12-20T09:15:00+07:00"
    }
  ],
  "common_owner": "privacy-request-team",
  "example_only": true
}
~~~

Two branches sharing a deadline in this example **do not prove they always share statutory deadlines**. Actual rules may produce different deadlines per right.

### 12.3. Subtasks

~~~yaml
task_id: DSR-DEMO-005-T03
request_id: DSR-DEMO-005
right_type: rectification
system_ref: certificate-service
action: update_approved_display_name
owner: certificate-service-team
status: processing
internal_target_at: "2026-12-10T17:00:00+07:00"
result_ref: null
verified_at: null
blocking_reason: null
~~~

Avoid storing the new name string or proof documents inside task-tracking payloads if systems only need a **reference to protected data**.

### 12.4. Administratively Immutable Event History

A sound timeline appends events instead of rewriting past lines to “look clean”:

~~~json
[
  {
    "event_id": "evt-01",
    "request_id": "DSR-DEMO-005",
    "event_type": "received",
    "at": "2026-11-30T09:15:00+07:00",
    "actor_role": "intake",
    "evidence_ref": "secure-intake-reference"
  },
  {
    "event_id": "evt-02",
    "request_id": "DSR-DEMO-005",
    "event_type": "assigned",
    "at": "2026-11-30T10:10:00+07:00",
    "actor_role": "privacy-requests",
    "evidence_ref": "assignment-reference"
  }
]
~~~

This illustrates format; “immutability” must be enforced via write permissions, versioning, change controls, and log protection. Keep unnecessary personal data out of events.

## 13. Controlled Automation

### 13.1. What to Automate?

Automation can assist with:

- Generating request IDs and capturing intake timestamps from channels.
- Preliminary triage and flagging complex cases.
- Calculating deadlines from vetted, versioned rule tables.
- Dispatching tasks by system inventory.
- Sending pre-deadline reminders and escalations.
- Tracking asynchronous task states.
- Blocking closure when mandatory evidence is absent.
- Drafting responses from approved outcomes.
- Detecting resurrected stale states or failed tasks.

These helpers cut operational error yet **must never auto-decide legal grounds, exceptions, or denials** based solely on an AI tag.

### 13.2. Deadline-Check Pseudocode

~~~typescript
type DeadlineStatus = "unknown" | "on_track" | "due_soon" | "overdue";

function classifyDeadline(input: {
  dueAtMs: number | null;
  nowMs: number;
  alertWindowMs: number;
  responseCompleted: boolean;
}): DeadlineStatus {
  if (input.dueAtMs === null) return "unknown";

  // Assumes deadline was calculated under appropriate legal rules.
  // responseCompleted must rely on valid response evidence,
  // not merely a ticket moved to "closed".
  if (input.responseCompleted) return "on_track";

  if (input.nowMs > input.dueAtMs) return "overdue";
  if (input.dueAtMs - input.nowMs <= input.alertWindowMs) {
    return "due_soon";
  }
  return "on_track";
}
~~~

This snippet illustrates **classifying against an already-determined deadline**; it neither computes statutory deadlines nor handles extensions or late-response history. For compliance metrics, store **actual response timestamp** and compare against the deadline governing that phase.

### 13.3. Gating Case Closure

A business rule can require:

~~~text
Before transitioning to CLOSED:
  - Reviewed decision exists for every right/scope.
  - Status and evidence exist for mandatory tasks.
  - Appropriate response content and sent timestamp exist.
  - Remaining exceptions have grounds and an accountable owner.
  - No mandatory tasks remain abandoned.
  - Closure decision logged with actor and timestamp.
~~~

Never force all tasks to report `deleted`, since access, rectification, and objection fulfill differently. Completion gates must **depend on right type and valid decision**.

### 13.4. Automated Reminders Do Not Replace Human Ownership

An owner must watch alerts, coordinate work, and resolve exceptions. A system firing 10 emails with nobody accountable will still miss deadlines.

## 14. Privacy by Design for the Tracking System Itself

Rights tracking tools often hold sensitive details: deletion reasons, disputes, verification documents, or third-party data. **A privacy workflow must protect the personal data it collects while operating.**

### 14.1. Essential Controls

- Collect only data needed to identify, verify, and handle the request.
- Use **references to secure stores** instead of copying full profiles into tickets.
- Restrict access by task and role; do not expose sensitive data to all support staff.
- Redact content in alert notifications or broad summary tables.
- Enforce retention/deletion criteria on case files, logs, and verification materials.
- Protect data sent to ticketing vendors, assistive AI, or reporting tools.
- Restrict CSV exports of request lists holding real personal details.
- Audit access logs and handle incidents per procedure.

### 14.2. Never Retain Verification Documents Indefinitely

If ID documents or family-proof records were inspected to verify a representative, consider storing only the **verified outcome/method** and proper reference instead of full document copies. Retaining evidence requires valid grounds, duration, and proportionate access controls.

### 14.3. Never Use AI to Decide Rights Unchecked

AI tools can suggest request types or summarize tasks, yet inputs may hold sensitive data. Assess purpose, vendor, processing conditions, accuracy, and authorized human review. A model output saying “invalid” **is never sufficient grounds to deny a right**.

## 15. Assigning Accountability and Escalation

| Role | Primary Duty | What to Monitor |
| --- | --- | --- |
| Intake contact | Log receipt timestamp, recognize intent, route accurately. | Unclassified requests or missed channels. |
| Rights request coordinator | Manage parent case, deadlines, right branches, dependencies. | Near-due requests, missing rules, unowned tasks. |
| Privacy / Legal lead | Determine law, grounds, exceptions, extensions where applicable. | Pending decisions, emerging legal issues. |
| System / Data owner | Identify real data and processing locations. | Unchecked stores, third-party data, copies. |
| Software / Data engineer | Execute rights in APIs, DBs, queues, and dashboards. | Failed jobs, pending confirmations, data resurrection. |
| Security | Support verification and secure case records. | Spoofing risks, access controls, incidents. |
| Vendor management | Coordinate recipients and track replies. | Slow vendors, unverified scopes. |
| QA / Quality control | Verify execution outputs match scope. | Tasks reporting success while data stays unchanged. |
| Escalation authority | Unblock near-due, overdue, or exception issues. | Urgent decisions and resourcing. |

Responsibility mapping must fit organizational structure. Crucially, **every request always has one overall coordinating owner**, even when dozens of people execute subtasks.

### 15.1. Practical Escalation Rules

Consider configuring:

- Deadline rule undetermined → escalate to specialists immediately; never default to a long deadline.
- Task unassigned → alert work managers.
- Vendor wait exceeds internal milestone → escalate to vendor manager and case owner.
- Little time left without legal decision → prioritize appropriate review.
- Overdue or reply discrepancy detected → notify authority and trigger remediation.
- Risk of wrong-person disclosure → engage security/incident flow; never rush an unverified export to beat a deadline.

Escalation timing need not be identical across all cases; calibrate by **sensitivity, complexity, and remaining time**.

## 16. End-to-End Scenario: Access and Progress Rectification Request

### 16.1. Context

At **09:15 on 30/11/2026 (Vietnam time)**, a learner submits:

> “I want to know what data of mine is stored and fix my name on my certificate. I also want to know whether the system uses my study progress for employee performance reviews.”

This potentially implicates:

- Learner data access.
- Rectifying certificate display name.
- Transparency/explanation request regarding purposes and recipients.
- Potentially other rights if the learner adds an objection.

### 16.2. Selecting a Rule in This Example

Assume **strictly for governance training** that a hypothetical internal policy sets a **20-calendar-day reply target from receipt**, configured as **09:15 on 20/12/2026**. This is not a statutory milestone; owners must still determine actual legal deadlines before production use.

The team sets earlier internal targets:

| Hypothetical Milestone | Task | Rationale |
| --- | --- | --- |
| 30/11 | Log request, triage, assign case owner. | Preserve receipt timestamp. |
| 02/12 | Complete proportionate verification and scoping. | Supply verified inputs for processing. |
| 05/12 | Finalize list of systems and records to evaluate. | Allow time across multiple sources. |
| 10/12 | Fix certificate name and check primary copies. | Leave buffer for QA. |
| 14/12 | Review disclosure conditions, exceptions, third-party data. | Avoid wrong disclosure or incomplete explanation. |
| 17/12 | Prepare and verify final reply. | Retain buffer before hypothetical target. |
| 20/12 | Hypothetical internal target. | Never substitutes for statutory deadlines. |

These dates are an **illustrative schedule**, not mandatory for all units or scenarios.

### 16.3. Actual Timeline

| Date | Event | Status / Action |
| --- | --- | --- |
| 30/11 | Email received and assigned ID. | `received`; receipt timestamp saved. |
| 01/12 | Support triages access + rectification + purpose explanation. | `triaging`; branches created. |
| 02/12 | User verified via appropriate channel. | Verification done; receipt timestamp unchanged unless law permits. |
| 04/12 | Progress records also found in analytics warehouse. | Added data discovery/analytics task. |
| 08/12 | Certificate service updates name, yet old PDF remains in exports. | Rectification branch not marked done while in-scope copies linger. |
| 11/12 | Owner reviews disclosable data and third-party data. | Access branch under assessment. |
| 15/12 | QA confirms copy handling and accurate outputs. | `verification_of_fulfillment`. |
| 17/12 | Reply reviewed and sent per actual outcomes. | `response_sent`; delivery proof stored. |
| Later | Closed once criteria and residual tasks are governed. | `closed` if closure rules pass. |

Against the hypothetical 20/12 target, replying on 17/12 meets the internal schedule. **This does not itself prove statutory compliance**, which requires applying real legal rules and checking substantive reply content.

### 16.4. What If a Partner Replies Slowly?

Suppose certificate data sits at a vendor that has not finished reconciliation by 16/12:

1. Check request scope and recipient obligations.
2. Escalate under contract/runbook rules.
3. Check statutory deadlines and valid adjustment rules; never push deadlines merely because “vendor pending.”
4. Communicate only provable outcomes; never promise copies are fixed before confirmation.
5. Assign an owner and remediation plan for the missing part.

### 16.5. What If a Discrepancy Appears After Closure?

Two weeks later, the learner still sees the old name on a downloaded certificate. **Reopen or create a linked remediation record** per workflow, inspect caches/copies, and assess impact on the earlier response. Never erase past request history just to make statuses look tidy.

## 17. Additional Scenarios

### A. Marketing Email Flagged Off, Yet Queued Job Still Sends

A user objects to ads. The ticket closes after toggling `marketing_allowed=false`, while an email queue holds a scheduled campaign. Check execution-time job filters, opt-out sync at recipients, and verified outcomes. **UI state never proves an objected processing activity actually stopped.**

### B. Deletion Request Sent in Chat Goes Unlogged

A user writes “Please delete my account” inside a support chat. The agent replies with generic instructions without logging a rights case. Establish intent recognition across appropriate channels, preserve intake timestamps, and route cleanly without demanding legal jargon.

### C. Verification Stalls Over Unneeded Document Demands

A logged-in learner requesting their own account data is told to upload a government ID photo, leaving the ticket “awaiting user” for weeks. Audit required assurance, over-collection risk, and **statutory deadline impact**; never presume all wait time counts against the user.

### D. Request Includes Third-Party Data

A learner requests support chat transcripts containing instructor and classmate details. Assess access rights, others’ data protection, redaction feasibility, and response deadlines. Never dump raw files just to close tickets fast.

### E. Representative Requesting Child’s Data

Someone claiming to be a parent asks for a child’s entire interaction history. Verify authority proportionately, evaluate law, the child’s best interests, and scope; never presume unlimited representative access. Status must show **verifying or assessing**, never assuming automatic extensions just for complexity.

### F. Backup Restore Resurrects Old Data

A correction succeeded on the primary database, then a backup restore reintroduces the old address. Enforce restore procedures that replay rights-driven changes, catch discrepancies, and re-apply fixes. Closing a case must never blind the organization to resurfaced defects.

## 18. Common Operational Errors

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting one fixed deadline across all countries and rights. | May breach applicable duties. | Configure by law, right, context, and vetted rule version. |
| Starting clock from when staff opened the ticket. | Loses actual request receipt timestamp. | Track `received_at` separately from `created_at`. |
| Treating “awaiting verification” as auto-pausing the clock. | Risk of unintended overdue breach. | Separate operational status from statutory deadline math. |
| Silently editing due dates when near-due. | Destroys history and justification. | Log decisions, reasons, versions, and before/after dates per rules. |
| Folding multiple rights into one `in_progress` tag. | Cannot see which branch finished or stalled. | Track right branches and subtasks. |
| Closing cases after sending a receipt acknowledgment. | Users mistakenly think rights are fulfilled. | Separate acknowledgment, decision reply, and execution. |
| Closing upon HTTP 202 from deletion service. | Work may still sit in queues. | Track actual completion and verify appropriately. |
| Having system owners without a parent case owner. | Tasks get passed in circles. | Assign a coordinator owning deadlines and communication. |
| Extending deadlines automatically when vendors lag. | May lack legal extension grounds. | Escalate, review rules, follow controlled adjustment workflow. |
| Measuring only ticket closure rate. | Incentivizes premature closure over quality. | Track deadline adherence, verified execution, defects, and reopens. |
| Putting sensitive data in reminder emails. | Creates extra copies and exposures. | Send IDs, statuses, and secure portal links only. |
| Letting AI auto-deny rights requests. | Decisions risk errors, lack grounds, and defy explanation. | Require accountable humans and specialist review. |
| Ignoring replayed jobs after backup restores. | Old data or halted purposes reappear. | Version control, replay guards, post-restore QA. |

## 19. Self-Check Questions

**Question 1.** A user sends a request on Friday, and staff create the ticket on Monday. Can Monday automatically serve as the clock start?

**Hint:** Never infer from ticket creation time. Preserve actual receipt time and determine start rules under applicable law.

**Question 2.** A case sits in `awaiting_vendor`. Can 10 extra days automatically be added to the statutory deadline?

**Hint:** No. Waiting is an operational status; extensions require valid legal grounds, conditions, decisions, and notices under rules.

**Question 3.** Why does `status=closed` fail to prove a request was fulfilled?

**Hint:** Decisions, execution evidence, queue/recipient checks, or substantive replies may still be missing.

**Question 4.** A request combines access and rectification. Why track two branches?

**Hint:** Data scope, conditions, systems, completion criteria, and deadlines may differ; finishing one does not finish the other.

**Question 5.** A “data deleted” email went out, yet the deletion service only returned HTTP 202. What is needed?

**Hint:** HTTP 202 may merely acknowledge task acceptance. Verify real execution per workflow and avoid claiming completion unverified.

**Question 6.** Why save the deadline rule ID and version in addition to the calculated due date?

**Hint:** To explain calculation grounds, track regulatory updates, audit exceptions, and prove deadlines were not altered arbitrarily.

**Question 7.** Internal target is 15 days while applicable statutory deadline differs. Which should be tracked?

**Hint:** Track both while keeping them distinct; internal targets aid planning without replacing statutory obligations.

**Question 8.** An erasure request cleared the primary database, yet QA copies still hold real data. Why must copies be examined?

**Hint:** Data maps and rights scope may cover non-production environments; evaluate copy handling under concrete conditions.

**Question 9.** A non-account user requests data collected indirectly. Should the system drop it for lacking a user ID?

**Hint:** No. Accept intake, verify proportionately, and search relevant sources under applicable rights.

**Question 10.** When should a case be flagged `overdue`?

**Hint:** When the applicable deadline computed under valid rules passes without fulfilling the corresponding obligation—not merely based on work-task labels.

**Question 11.** Why must overdue cases never be auto-hidden or purged from dashboards?

**Hint:** Remediation, accountability, and root-cause analysis depend on visibility; hiding tickets masks unfulfilled obligations.

**Question 12.** Why do rights-tracking records themselves need retention policies and access controls?

**Hint:** They can hold sensitive details, verification documents, and rights content; minimize, protect, and retain/delete per purpose and obligations.

## 20. Deadline and Status Tracking Checklist

Before operating or closing a data subject rights request, check:

- [ ] Recorded **actual receipt date/time** and channel separately from ticket creation time.
- [ ] Identified subject/representative and applied proportionate verification.
- [ ] Classified right types, purposes, scope, and independent branches where needed.
- [ ] Determined governing law, role, territory, and applicable deadline rule.
- [ ] Saved rule ID/version, calculation method, timezone, and confirmed due date.
- [ ] Never used waiting statuses to pause or extend statutory deadlines automatically.
- [ ] Where valid changes/extensions occurred, logged grounds, decision, before/after dates, and notices.
- [ ] Assigned overall case owner, branch owners, and escalation contacts.
- [ ] Tracked case, decision, execution, and communication statuses independently.
- [ ] Defined outputs, internal targets, and required evidence for tasks.
- [ ] Configured pre-deadline alerts, overdue reports, and clear escalation paths.
- [ ] Mapped databases, logs, caches, queues, backups, QA/dev, and recipients when needed.
- [ ] Distinguished accepted, reported-processed, and **verified** execution tasks.
- [ ] Handled duplicates, supplements, reopens, and scope edits without losing history.
- [ ] Timestamped receipt acknowledgments, info requests, decisions, and responses.
- [ ] Ensured replies accurately reflect outcomes and applicable exceptions/limits.
- [ ] Blocked marking complete just because one branch or service reported success.
- [ ] Enforced access controls and retention/deletion schedules on cases, verification data, and logs.
- [ ] Built detection for stale state resurfacing after retries, syncs, or restores.
- [ ] Reviewed workflow health via deadline adherence, backlogs, reopens, and execution gaps.
- [ ] Escalated activities needing impact assessments or special regulatory review.
- [ ] Assigned owners, follow-up dates, and remediation for any work remaining post-response.

This checklist supports coordination and auditing; **it never replaces legal analysis, rights evaluation, or live system verification**.

## 21. Conclusion

**Deadline and status tracking ensures a rights request never gets lost between teams or falsely marked complete just because a ticket turns green.** Organizations must manage intake timestamps, applicable deadlines, task states, decisions, execution outcomes, evidence, and data subject replies simultaneously.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, this workflow is only trustworthy when anchored to **data maps, purposes and legal bases, transparency, minimization, Privacy by Design, subject rights, recipient governance, retention, and deletion**. Good alerting reduces late replies, yet never replaces accountable individuals evaluating requests and verifying outcomes.

**Whenever opening a rights case, ask: “What is the true receipt timestamp, which rule sets the deadline, who owns the next step, what has genuinely finished, and what must the requester be told?”**
