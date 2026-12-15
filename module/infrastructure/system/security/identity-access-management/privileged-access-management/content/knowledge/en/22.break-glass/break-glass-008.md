# Post-use notifications for break-glass privileges

## Lesson objectives

After completing this lesson, you will be able to:

- Explain why post-use notification is a mandatory control in break-glass workflows, even when the access caused no security incident.
- Determine who must receive notifications, what information belongs in them, and what belongs solely in the evidence system.
- Design fault-tolerant notification flows that track acknowledgments and escalate when unaddressed.
- Link notifications to privilege revocation, credential rotation, action reconciliation, and post-use review.
- Evaluate a break-glass use based on evidence rather than the operator's attestation.

## 1. Where does post-use notification sit in PAM?

Break-glass is an emergency privileged access mechanism used when normal authorization flows cannot handle a situation, such as central authentication outages or urgent recovery of a critical service. It may permit using backup accounts, retrieving emergency credentials, or activating a powerful role for a limited time.

In privileged access management, post-use notification is the proactive delivery of information about a break-glass usage to operations, security, and resource owners. Notifications must tell recipients what occurred, identify pending work, and point to evidence appropriate to their permissions.

A notification is more than “emergency account used.” It must answer:

1. Who used the privilege, on which resources, and for what reason?
2. When was the actual access interval?
3. What did the operator do and with what outcome?
4. What state are emergency privileges, sessions, and credentials currently in?
5. Who must acknowledge, who must review, and what is the handling deadline?

Effective post-use notifications bridge emergency action and accountability. They help organizations return to least privilege once the emergency passes.

### 1.1. Do not wait until closure to detect usage

In a complete design, privilege-activation alerts and anomalous-usage alerts fire immediately as events occur. Post-use notifications add outcomes, revocation status, and review duties; they do not replace real-time alerts.

Example:

- When emergency credentials are checked out: emit usage events and alerts per policy.
- When a session ends: send an initial summary notification.
- When revocation or rotation fails: send an urgent update and assign an owner.
- When reconciliation completes: send the review conclusion to accountable parties.

If a session exceeds permitted duration or a user fails to close it properly, the system must still detect and notify. Never depend solely on the user clicking a “finished” button.

### 1.2. Service recovery does not mean the privilege usage is closed

Suppose an engineer uses an emergency account to recover a database. Service returns, yet the emergency password has not rotated and a token created during troubleshooting remains valid.

A message stating “recovery succeeded, closed” masks residual risk. More accurate wording is:

> Service restored. Interactive session ended. Invalidation of derived tokens is unverified; IAM on-call is handling, with next update deadline logged in the record.

Notifications must separate service status from access privilege status.

## 2. Control objectives

### 2.1. Transparency and accountability

System owners need to know when normal access barriers were replaced by an emergency path. Security teams need enough facts to determine whether usage fit the situation.

Specifically, if multiple people can retrieve the same emergency credential, the target account name alone cannot establish accountability. Link the usage to the checkout identity, operator identity, and actual sessions.

If the operator cannot be identified, the notification must note that gap and open an investigation task. Never guess identity solely from an IP address or an on-call roster name.

### 2.2. Restoring control state

Emergency privileges must be revoked on time. Depending on the mechanism, restoration may involve:

- Expiring or removing temporarily activated roles.
- Terminating open sessions and checking out-of-band sessions.
- Revoking derived tokens, access keys, or certificates.
- Rotating disclosed passwords per account-appropriate procedures.
- Inspecting accounts, groups, or policies created during the session.
- Tracking owned exceptions if immediate completion is impossible.

Notifications ensure these tasks have owners and can be re-verified. Sending a notification does not perform revocation itself.

### 2.3. Detecting deviations and preserving evidence

The operator's report must be reconciled against logs, session recordings, and actual changes. Deviations such as accessing extra servers, creating out-of-scope accounts, or signing in after reported closure need review.

Not every deviation proves malicious behavior. However, unexplained deviations require an owner and must not vanish simply because a notification was delivered successfully.

## 3. When must post-use notifications be generated?

Triggers must be clear, auditable, and not reliant solely on human self-reporting.

| Situation | Notification action | What to clarify |
|---|---|---|
| Session closes normally | Send initial usage summary | Work outcome, touched resources, revocation status |
| Temporary privilege expires | Send expiry-triggered summary | Is there proof the session ended or only that grant time expired? |
| User disconnects | Generate notification with incomplete-verification status | Are target sessions or processes still alive? |
| Credential retrieved without observed sign-in | Send credential-disclosure notice | Never conclude the credential went unused |
| Usage detected outside PAM controls | Alert immediately and open reconciliation record | Actual actor, reason for bypass, impact scope |
| No closure event past expected deadline | Emit overdue alert and escalate | Who is checking; is forced termination required? |
| Revocation or rotation fails | Send appropriately prioritized update | Which privileges remain active, mitigations, update deadline |
| Suspicious activity found in review | Transition to incident response process | Preserve evidence and restrict recipients to need-to-know |

### 3.1. Checkout does not prove use, yet still creates risk

If an emergency password was displayed to someone, treat the credential as having left protected custody even without observed sign-in logs.

The notification can state:

> Credential retrieval recorded. No matching session found in currently available logs. Reconciling target system logs and performing rotation per policy.

Do not write “unused, no action needed” merely because PAM recorded no session. The user might connect directly, logs might be delayed, or a data source might be missing.

### 3.2. One privilege use may span multiple sessions

One emergency grant may open multiple SSH sessions, admin UI logins, and API calls. Therefore, maintain a shared usage ID alongside child session IDs.

A summary notification is only complete in scope when it accounts for known sessions and un-reconciled portions. Closing the first session does not mean every session in that use has ended.

## 4. Who must receive notifications?

Recipient lists must reflect accountability, resource criticality, and actual context.

| Role | Purpose of receiving | Post-receipt responsibility |
|---|---|---|
| Service or resource owner | Confirm business need and impact | Assess change scope and recovery outcome |
| On-call operations team | Continue technical handling | Track incomplete items and verify services |
| Security team or SOC | Detect abuse and investigate anomalies | Reconcile log sources, triage alerts |
| PAM/IAM operators | Restore privileged controls | Verify revocation, rotation, and privilege lifecycle |
| Independent reviewer | Assess appropriateness of the use | Log conclusion, exceptions, and remediation tasks |
| Operator who used privileges | Provide explanation and answer clarifications | Supply details; never self-approve own conclusion |
| Audit or compliance | Track policy obligations | Access records per permissions; need not receive all real-time alerts |

### 4.1. Assign an accountable owner, not just a mailing list

A distribution list like `security@example.invalid` does not guarantee someone acts. Assign a concrete task owner or a queue backed by an on-call roster and pickup rules.

Notifications must link to a record showing:

- Who or which team owns the review.
- Who handles privilege revocation failures.
- Response deadline and escalation timing.
- Alternates when the primary recipient is unavailable.

Addresses and resources in this lesson are illustrative data.

### 4.2. Review requires appropriate independence

Operators must account for their actions, yet they should not be the sole judge declaring their own usage valid and closed.

For sensitive systems, both the service owner confirming business need and a security reviewer evaluating privileged actions may be required. These are distinct duties; an “acknowledged” click does not replace both evaluations.

### 4.3. Distribute on a need-to-know basis

A broader group may receive a short notice that emergency access occurred. Only authorized handlers should view account names, resources, actions, or sensitive evidence.

If content touches an internal investigation, coordinate recipient lists with the incident lead. Never default to sending full investigation details to everyone on shift.

## 5. Notification content: actionable and traceable

A useful notification should include the following data groups.

### 5.1. Identity and context

- Break-glass usage ID.
- Notification event ID and revision number.
- Related incident ID, change request, or emergency record.
- Impacted service, environment, and resource scope.
- Operator identity and privileged account used.
- Rationale for emergency path, plus reconciliation status.

If no incident ID existed during the emergency, link a record afterward while preserving the original event. Backfilling records must never alter actual usage timestamps.

### 5.2. Timing and outcomes

- Activation or checkout timestamp.
- Start and end timestamps of known sessions.
- Detection, notification creation, and dispatch timestamps.
- Clear timezone or UTC offset.
- Work outcome and remaining impact.
- Key actions presented at sufficient detail for reviewers to locate relevant evidence.

For instance, `2026-11-26T02:15:00Z` and `2026-11-26T09:15:00+07:00` represent the exact same instant. Avoid writing just “09:15” when teams span timezones.

If end time is unknown, leave it undetermined; never substitute notification send time as session end time.

### 5.3. Control restoration status

Notifications must split individual outcomes instead of using one blanket “done” label.

| Control | Example statuses | Evidence to reference |
|---|---|---|
| Temporary roles | Revoked or pending verification | Role removal event and effective permission check |
| Access sessions | Closed, still open, or un-reconciled | Session IDs and target log sources |
| Disclosed credentials | Rotated or handling in progress | Rotation job ID and verification result |
| Derived tokens or keys | Revoked or inventory incomplete | Identifier list and revocation outcome |
| Out-of-scope changes | None detected, exception logged, or unreviewed | Change records and reviewer conclusion |
| Evidence | Available, partially missing, or still collecting | Access-controlled evidence index |

“Revocation command sent” does not guarantee “effectively revoked.” With certain mechanisms, issued sessions or tokens still need separate handling. Notifications must reflect verified facts rather than inferring from a single API success code.

### 5.4. Action requests

Recipients must clearly know what they must do:

- Acknowledge receipt of the record.
- Review action scope.
- Verify an incomplete control.
- Explain a deviation or supply evidence.
- Accept an exception under authority or request further action.

Each action item needs an owner and a deadline. Sending merely “for awareness” makes it hard to tell an audited privilege use from an ignored email.

## 6. What must stay out of notification channels

Exclude the following from emails, chat channels, or broad ticket descriptions:

- Passwords, private keys, tokens, recovery codes, or other credentials.
- Pre-signed URLs granting session recording access without proper authentication.
- Full command outputs that could contain secrets, personal data, or customer data.
- Full session recordings attached to broad distribution lists.
- Sensitive investigation details exceeding a recipient's need-to-know.

Include only reference IDs and links to evidence systems enforcing authentication, authorization, and access logging. Never copy secrets into notifications even after rotation.

### 6.1. Sanitizing free-text input fields

Usage reasons and operator notes are often user-entered. They can inadvertently contain passwords, control characters, HTML, or `@everyone` strings causing unintended effects.

When constructing notifications:

1. Preserve the raw original in an appropriately protected evidence source.
2. Generate a summary stripped of sensitive data.
3. Encode or escape for the output format.
4. Cap length and never interpret free text as commands or system markup.

If a secret is discovered sent to a broad channel, execute the exposure response workflow. Deleting a message does not prove all copies disappeared.

## 7. Separating delivery, acknowledgment, and conclusion

A frequent design bug is using one `notification_status=done` field for the whole workflow.

Separate at minimum:

- **Created:** notifiable event persisted durably.
- **Handed off to channel:** provider or target system accepted dispatch request.
- **Acknowledged by owner:** accountable person confirmed taking ownership.
- **Reviewed:** assigned person examined the record and logged a conclusion.
- **Remediated and closed:** closure conditions met or remaining exceptions validly accepted.

A 200 OK from an email API proves one technical delivery hop. It does not prove recipients read or accepted the content.

### 7.1. Tracking two separate state flows

The notification flow and review flow relate yet should not merge into one.

```text
Notification flow:
Created → Sending → Channel accepted → Handler acknowledged
                  ↘ Send failed → Retry / backup channel / escalate

Review flow:
Pending review → Under review → Remediation active → Re-verified → Closed
                              ↘ Incident indicators → Incident response workflow
```

A record may be acknowledged yet unreviewed. Review might also begin while a secondary delivery channel is still failing. Tracking two flows prevents misreading actual status.

### 7.2. Acknowledgments must bind to identity

An “acknowledge” button in the case system should require authentication and record who confirmed, when, their role, and acceptance scope.

Do not treat email link-scanners hitting a URL as human acknowledgment. State-changing actions must be built so automated link pre-fetching cannot create false confirmations.

## 8. Deadlines, priorities, and escalation

No single deadline fits all organizations. Set targets based on asset criticality, residual privilege likelihood, and real on-call schedules.

Illustrative internal policy example:

| Situation type | Notification target | Pickup target | Overdue handling |
|---|---|---|---|
| Normal session end on critical asset | Within 5 minutes of end event | Within 30 minutes | Escalate to backup on-call |
| Revocation failed or unknown open session | Alert immediately on detection | Within 10 minutes | Page on-call and update record |
| Credential exposed without matched session | Notify immediately on gap detection | Within 15 minutes | Assign PAM/IAM and security to reconcile |
| Usage review without anomalies | Complete on defined schedule | Claimed before due time | Escalate to accountable owner |

These numbers illustrate policy design only, not industry standards or universal SLAs.

Deadlines need clear starting clocks. For instance, post-close notification latency starts at recorded session end, while failed-revocation alert latency starts when failure is detected.

If events arrive late, retain both event time and system receipt time. Never alter raw event timestamps to improve latency metrics.

## 9. Designing fault-tolerant notification flows

### 9.1. Durable persistence before dispatch

A common implementation pattern persists the end event durably and lets a separate worker handle dispatch.

```text
PAM source / target system
          │
          ▼
Persist usage event and correlation IDs
          │
          ▼
Create durable notification request
          │
          ▼
Route recipients → Send → Log result → Track acknowledgment
          │                     │
          │                     └→ Failure: retry, backup channel, escalate
          ▼
Link review record and evidence
```

When saving usage results and creating notification requests occur in one transactional system, an outbox pattern reduces the risk of saving successfully while dropping notifications. Across separate systems, reconciliation jobs are needed to catch events lacking dispatch requests.

Never design systems where email failures skip privilege revocation. Controls must be monitored separately with failure-handling owners.

### 9.2. Expect duplicate deliveries and handle idempotency

When a delivery service times out, the caller may not know if the prior request succeeded. Retries can generate duplicate alerts.

A processing key like the following helps:

```text
usage_id + notification_type + revision + recipient_route
```

This key identifies re-sends of the exact same message. Never key solely on `usage_id` for everything, because updates on failed revocation or review conclusions are new content requiring delivery.

Distinguish:

- Re-sending the same revision due to transport errors.
- Sending a new revision because new facts arrived.
- Sending an escalation to a different recipient.
- Coalescing identical notifications to cut noise.

A user replying twice should not close the record twice. Pickup and closure operations must check current state too.

### 9.3. Bounded retries and escape hatches

Retry pipelines need:

- Exponential backoff and retry/time caps.
- Classification between transient errors and config errors.
- Dead-letter queues or failed-delivery worklists.
- Operator alerts when critical notifications stall.
- Replay capability after fixes while preserving failure history.

An unmonitored dead-letter queue merely moves missed items from an inbox to another hidden spot.

### 9.4. Backup channels when primary infrastructure is affected

Situations triggering break-glass may simultaneously break identity systems, chat tools, or normal ticketing portals.

For critical assets, prepare backup notification paths usable when primary dependencies fail—such as managed on-call phone rosters or independent paging systems.

Backup channels still need content limits. A phone call might only instruct the responder to pick up a case ID; never read passwords or send session recordings over personal channels.

If forced to log manually during an outage, backfill records upon recovery with original times, verification sources, and late-entry reason. Never pretend the system auto-dispatched on time.

### 9.5. Catching missed events

Reconcile periodically across:

- Credential checkouts.
- Emergency role activations.
- Break-glass sign-in logs on target systems.
- PAM-recorded sessions.
- Corresponding notifications and review records.

Goal: spot “used without notification,” “notified without session,” and “marked closed while access persisted.”

Reconciliation sources need appropriate independence. If all data comes solely from one PAM proxy, proxy bypasses may remain invisible.

## 10. Example events and notification template

### 10.1. Minimal structured event

The JSON below illustrates internal post-session data. It is not a vendor-specific standard format.

```json
{
  "schema_version": 1,
  "event_id": "bg-event-0081",
  "usage_id": "bg-use-0042",
  "notification_type": "POST_USE_SUMMARY",
  "revision": 1,
  "occurred_at": "2026-11-26T02:15:00Z",
  "recorded_at": "2026-11-26T02:15:08Z",
  "actor_id": "person-017",
  "privileged_account_ref": "account-bg-db-01",
  "resource_refs": ["db-prod-example"],
  "incident_ref": "INC-EXAMPLE-42",
  "session_refs": ["session-example-01"],
  "outcome": "SERVICE_RESTORED",
  "control_state": {
    "session_termination": "VERIFIED",
    "temporary_role_revocation": "NOT_APPLICABLE",
    "credential_rotation": "PENDING",
    "derived_credentials_review": "PENDING"
  },
  "review": {
    "queue": "security-duty",
    "ack_due_at": "2026-11-26T02:45:00Z",
    "review_state": "OPEN"
  },
  "evidence_ref": "evidence-index-example-42"
}
```

Identifiers here are references. When rendering notifications for a specific channel, include only fields that the target audience is permitted to view.

A `NOT_APPLICABLE` status needs a valid basis in the record—for instance, this use relied on a static credential without activating a temporary role. Never use it merely because data hasn't been collected yet.

### 10.2. Post-use notification template

```text
Subject: [Break-glass][Review Required] bg-use-0042 — example database service

Usage rationale:
Service recovery while normal administrative access flow was unavailable.

Operator:
person-017; identity linked to checkout and session session-example-01.

Scope:
db-prod-example; privileged account account-bg-db-01.

Timing:
Start: 2026-11-26T02:00:00Z
Recorded session end: 2026-11-26T02:15:00Z

Outcome:
Service restored. Detailed change scope stored in the record.

Control restoration:
- Session termination: verified.
- Credential rotation: in progress.
- Derived token/key check: reconciliation incomplete.

Action required:
- Security on-call acknowledge before 2026-11-26T02:45:00Z.
- PAM team handle rotation per linked task.
- Service owner confirm impact and change scope.
- Independent reviewer log conclusion before deadline in record.

Record and evidence:
INC-EXAMPLE-42 / evidence-index-example-42
Access via internal portal with authentication and authorization.

Note:
Record remains open. This notice does not confirm full revocation of all privileges.
```

Subsequent updates must highlight what changed, e.g., “revision 2: credential rotation verified; token inventory still pending.” Avoid sending unversioned summaries that let recipients mistake stale notices for current status.

## 11. Operational workflow from closure to case close

### Step 1: Identify event and scope

The system logs the end or overdue event, attaches the usage ID, and links known sessions.

If data is incomplete, state what is unknown. Missing one session recording is not a reason to hold back all notifications until everything arrives.

### Step 2: Execute and verify privilege restoration

PAM/IAM and operators handle access termination, privilege revocation, and credential rotation per real mechanisms.

If actions might disrupt service, coordinate controlled execution with owners. Never mark complete just because work was handed off to another team. While waiting, records must reflect persisting privileges and owners.

### Step 3: Send initial summary

The system builds notices from structured data, sanitizes free text, and selects recipients by service, environment, and risk.

Initial summaries state known outcomes, open items, and next update deadlines.

### Step 4: Pickup and escalation

On-call staff claim tasks under their own identities. When overdue, the system escalates per schedules and logs every delivery attempt.

Channel failures and unresponsive recipients are separate problems; distinguish them to fix root causes.

### Step 5: Independent review

Reviewers reconcile:

- Emergency rationale against the real incident.
- Duration and access scope against handling needs.
- Operator explanation against logs and session recordings.
- Direct changes against spawned accounts, tokens, jobs, or configs.
- Revocation evidence against effective post-cleanup privileges.
- Log gaps and unexplained exceptions.

If incident indicators surface, switch to response workflows. Post-use notifications remain for tracking yet do not replace investigation case files.

### Step 6: Log conclusion and closure conditions

Close only after an authorized party records a conclusion and fixes are verified—or residual exceptions are accepted per policy with clear scope and expiry.

Post-use review does not retroactively validate unauthorized access. If behavior failed break-glass criteria, the conclusion must say so and trigger appropriate action.

### Step 7: Update stakeholders and archive evidence

Closure notices state final status, reviewer, and any ongoing follow-ups. Records are retained per organizational policy with proper access controls and integrity verification.

Never delete failed delivery history, edits, or escalations just to keep records tidy.

## 12. Real-world scenario: service recovers yet rotation fails

An on-call engineer uses a break-glass account to fix database configuration while normal privilege provisioning is disrupted.

Illustrative timeline:

| Time UTC | Event | Meaning for notifications |
|---|---|---|
| 02:00 | Emergency credential checkout | Trackable usage started |
| 02:03 | Admin session opens | Link session to operator |
| 02:12 | Service operates again | Business outcome achieved |
| 02:15 | Session ends | Generate post-use summary |
| 02:16 | Password rotation fails | Send priority update; record remains open |
| 02:20 | On-call claims remediation | Record identity of remediation owner |
| 02:35 | Rotation finishes and verifies | Update control status |
| 03:00 | Review spots newly created admin token | Expand revocation scope; stay open |
| 03:15 | Token revoked, re-check finishes | Facts ready for reviewer conclusion |

In this case, three wrong responses exist:

1. Sending “completed” at 02:15 just because the session ended.
2. Sending nothing until 03:15 while waiting for everything to finish.
3. Sending an alert at 02:16 without assigning an owner or tracking acknowledgment.

Proper handling sends timely summaries, states open items, updates on changes, and closes only after review. Recipients see both recovery success and remaining access risk.

## 13. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Notifying only the user who used privileges | Lacks independent oversight | Add owners, on-call, and reviewers per accountability |
| Relying solely on self-reported closure | Misses overdue or out-of-band sessions | Combine deadlines, target logs, and reconciliation |
| Notifying only “break-glass used” | Recipients do not know what to act on | Add scope, control status, owners, and deadlines |
| Merging delivery with reviewed | Closes early before anyone inspects | Track notification and review states separately |
| Posting passwords or recordings into chat | Expands data exposure | Use access-controlled evidence references |
| Retries spawning duplicate records | Fragments ownership and causes alert fatigue | Use correlation IDs, revisions, and processing keys |
| Using break-glass account to edit notification history | User can hide traces | Restrict edits/deletes and store trails independently |
| Checking PAM alone | Misses direct sign-ins bypassing PAM | Reconcile target system log sources |
| Never testing backup channels | Process fails right during emergencies | Drill identity, email, or ticketing outages |
| Long reviews without updates | Stakeholders wrongly assume work finished | Set owners and next update checkpoints |

## 14. Testing the notification workflow

Testing should use suitable drill environments and accounts, avoiding production credentials just to test messaging.

### 14.1. Scenarios to test

- Normal usage builds right correlation IDs and recipient groups.
- Duplicate end events do not spawn two separate review records.
- A new update about failed revocation is not mistakenly deduplicated.
- An end event arriving before a start event is kept and reconciled properly.
- Email or chat outage triggers retries, escalation, and preserved history.
- Lack of acknowledgment assigns work to the backup on-call.
- Privilege activation lacking an end event still spawns inspection work.
- Credential checkout missing sign-in logs reports unverified rather than auto-closing.
- Direct sign-in to break-glass account gets caught via target logs.
- Unauthorized users cannot view session recordings from notification links.
- Free-text inputs containing secrets or markup neither leak data nor trigger mass mentions.
- During primary identity outages, backup channels still support accountable pickup by design.

### 14.2. Evidence of a successful test

A drill must leave a linked trail spanning source event, notification request, delivery outcome, recipient acknowledgment, review record, and closure result.

For failure tests, success does not mean every send succeeded. Success means the failure was detected, zero records were lost, someone claimed ownership, and recovery procedures worked as planned.

## 15. Tracking metrics

Metrics should reflect control capability rather than just counting sent messages.

- **Notification coverage:** notified uses versus detected and reconciled uses in period.
- **Creation and dispatch latency:** event time to request creation and to channel acceptance; split both to spot bottlenecks.
- **Pickup time:** from action needed until an owner claims the task.
- **Overdue review rate:** records lacking conclusions past policy deadlines.
- **Unverified revocation count:** privileges, sessions, or credentials still awaiting verification.
- **Unattributed usage count:** highlights accountability gaps.
- **Escalation rate:** helps assess on-call schedules and recipient routing.
- **Unhandled failed notifications:** backlog in dead-letter queues or backup channels.

Coverage denominators must not come solely from the notification system itself; that misses uses never routed into dispatch. Compare against reconciled usage events.

When reporting latency, check tails or appropriate percentiles rather than averages alone. A few delayed notices on residual privileges matter more than many fast routine notices.

## 16. Self-practice exercises

### Exercise 1: Fix an incomplete notification

Original message:

> Emergency account used to fix an error. System is running again. Please note.

Add usage ID, operator, scope, timing, revocation status, evidence, and action requests. If revocation of derived tokens is unknown, clearly mark the unknown and assign an owner.

### Exercise 2: Handle missing acknowledgments

A notification was accepted by the email service yet nobody claimed it past deadline.

Design an escalation branch with backup rosters, backup channels, and escalation history. Explain why repeatedly resending the same email fails to solve the problem.

### Exercise 3: Decide whether a record may close

Record facts:

- Service restored.
- PAM-recorded session ended.
- Password rotated.
- One direct sign-in cannot be linked to an identity.
- Operator self-confirmed everything is done.

Not yet eligible to conclude review complete. Clarify the direct sign-in, reconcile session scope, and have an independent accountable party log the conclusion. If an exception must be accepted, follow organizational authority, time limits, and exception tracking.

## 17. Key takeaways

Break-glass post-use notifications must turn emergency access into a traceable record with accountable owners and clear closure conditions.

Notifications must reflect verified states, including incomplete items. Successful delivery, recipient acknowledgment, and reviewer conclusion are distinct milestones. Only by linking them to privilege revocation evidence can organizations verify extraordinary privileges stayed in scope and were fully handled after the emergency.
