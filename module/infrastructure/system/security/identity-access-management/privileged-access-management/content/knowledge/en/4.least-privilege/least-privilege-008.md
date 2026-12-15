# Time-Based Permissions

## 1. Objective and Context

In the **Least privilege** chapter, time-based permission restrictions add a critical question to authorization: beyond what can be done and on which resources, **when and until when** is the subject allowed to act?

With PAM, privileges of admin accounts, service accounts, and workloads must tie to real need. A permission fitting today's task may no longer be needed tomorrow. An operation allowed during a maintenance window may not be allowed outside it.

After this lesson, you can:

- Distinguish allowed access schedules, grant duration, credential lifetime, and session duration.
- Specify validity windows with clear start and end timestamps.
- Apply time bounds to one-time permissions, on-demand activations, and recurring schedules.
- Identify gaps caused by tokens, sessions, caches, and slow revocation mechanisms.
- Design evidence to confirm permissions were used and ended under proper conditions.

## 2. What Are Time-Based Permissions?

**Time-based permissions** are permissions whose validity conditions depend on time. Time constraints can bound start dates, expiration limits, active hours of day, maximum duration per activation, or a combination thereof.

A permission should be described by this tuple:

> **Subject → action → resource → time condition → other conditions → enforcement point.**

Example: an on-call engineer may restart service A in production during an activation lasting at most 30 minutes, strictly within an approved maintenance window, via the designated operational mechanism.

Time conditions do not replace permission scope. Granting system-wide admin privileges for a few minutes can still cause severe impact. Least privilege requires simultaneously constraining actions, resources, and time to match the task.

### 2.1. Common Restriction Forms

| Form | Meaning | Illustrative example |
| --- | --- | --- |
| Valid date range | Permission valid only between two timestamps | Technical support during an assigned contract period |
| One-time window | Permitted only within one defined interval | Maintenance from 22:00 to 23:00 on a specific date |
| Duration from activation | Permission lasts at most a duration from start | Maximum 30 minutes after successful activation |
| Recurring schedule | Each occurrence opens a permitted interval | A job allowed to run within a weekly window |
| Event-ended with hard cap | Ends when work completes or at cap, whichever comes first | Ends with the deployment run, never exceeding absolute cap |

Time values in this lesson serve purely as explanations. Real durations must reflect the task, impact level, enforcement capability, and operational requirements.

### 2.2. Work Schedules Do Not Automatically Create Privilege Needs

Someone working a night shift does not necessarily need admin privileges for the whole shift. A shift schedule can serve as a condition to request permissions, while activation must tie to a specific task.

Similarly, a maintenance schedule may permit making changes, without implying every team member needs full privileges for the whole window. Specify who, which operations, and which resources are allowed.

## 3. Distinguishing Easily Confused Lifetimes

| Object | What its lifetime means | What cannot be concluded from it alone |
| --- | --- | --- |
| Approval | Decision remains usable to activate or execute within scope | Whether permissions were successfully granted |
| Eligibility | Whether subject can still request or activate permission | Whether subject currently holds active permissions |
| Effective permission | Whether a grant still allows an action | Whether equivalent permissions exist from another source |
| Credential | Whether auth factor is still accepted | Whether the account or all sessions have ended |
| Account | Whether identity is usable per account state and mechanics | Whether old tokens or connections are revoked |
| Session | Whether one specific session stays active | Whether a new session can open via another path |
| Job schedule | When a task is expected to start | Whether the target system blocks actions outside schedule |

Password expiration is not necessarily account expiration. In some systems, it triggers a password-change prompt. Token expiration also does not implicitly cancel work already launched using that token.

Therefore, authorization docs must state which layer each limit applies to and which component enforces it.

## 4. Describing Validity Windows Accurately

### 4.1. Pick Clear Boundary Conventions

An easily verifiable convention is a half-open interval, inclusive start and exclusive end:

```text
Allow by time when:
    not_before <= trusted_time < expires_at
```

For a 22:00–23:00 window, permissions become valid at 22:00 and are no longer valid starting at exactly 23:00. This is an illustrative design convention; verify how each specific platform represents and evaluates timestamps.

Validate that `expires_at` is greater than `not_before`. Empty intervals, inverted bounds, or timestamps missing timezones must be handled explicitly rather than guessed and unintentionally granting access.

### 4.2. Prevent Late Activation from Exceeding Absolute Caps

When both a max duration and an approved window exist, the end time must obey both constraints. An illustrative model:

```text
effective_end = earliest_of(
    activation_time + approved_duration,
    approved_window_end,
    policy_expiration_cap
)
```

For example, if the window ends at 23:00 and max duration is 30 minutes:

- Activating at 22:12 ends at 22:42.
- Activating at 22:50 lasts only until 23:00.
- If unactivated by 23:00, that approval cannot start a new access session.

If more time is needed, obtain a proper extension decision. Do not silently compute a fresh window starting from a late activation time.

### 4.3. Separate Activation Deadline from Usage End

An approval may require starting before a cutoff, while permissions once started carry a separate end cap. Name and store these two timestamps separately if their meanings differ.

For example, activation is allowed at latest by 22:30 while all activity must end before 23:00. An activation attempt after 22:30 is invalid even though the overall window has not closed.

Do not leave an approval decision valid indefinitely for reuse on a task whose context has changed.

## 5. Timezones, Recurring Schedules, and Time Sources

### 5.1. Store Unambiguous Timestamps, Display in Context

A timestamp like "22:00 on the 10th" missing month, year, and timezone causes confusion across teams. Absolute timestamps need full dates and timezones or offsets.

Illustrative representation of the same instant:

```text
2026-12-10T22:00:00+07:00
2026-12-10T15:00:00Z
```

Systems can normalize absolute timestamps for processing and display them in the work context's timezone. Reports need enough detail for readers to reconcile, rather than showing a bare local time without context.

### 5.2. Recurring Schedules Differ from Absolute Instants

"22:00 local time every Friday" is a schedule rule, not a fixed instant. When schedules span regions with seasonal time shifts (DST), a local hour can repeat or be skipped on transition days.

Schedule design must specify timezone, transition handling, and how each occurrence resolves into concrete validity windows. Using a fixed offset does not always match the intent of a region's "local time."

Windows crossing midnight must also be clear: "Friday 23:00 to Saturday 01:00" avoids accidental input of an interval ending before it begins. Holiday rules or exceptions must be modeled in policy rather than inferred from general calendars.

### 5.3. Use Trustworthy Time Sources

Requesters must not determine whether permissions are still valid using their local machine clock. Enforcement components need trustworthy time sources and synchronization fitting the architecture.

Across multiple components, understand clock skew and processing latency. Do not add ad-hoc grace periods at each layer that stretch actual duration beyond what was approved.

If time uncertainty violates requirements, define policy for new grants and terminations. Clock failures should not default into permanent privileges.

## 6. Where Should Time Checks Be Placed?

### 6.1. UI Is Only Presentation

Hiding a button after 23:00 does not stop APIs or already-open sessions. Checks must sit at components able to decide or enforce access: target authorization, broker, task executor, or another suitable layer.

Clarify protection scope. If a broker only checks traffic going through it, direct paths holding equivalent permissions still need handling.

### 6.2. Scheduled Jobs Do Not Replace Access Checks

A scheduled job adding group members at window start and removing them at window end can assist management. Yet it depends on job execution, target connectivity, sync delay, and session state.

If the removal job fails, membership can linger unexpectedly. State reconciliation, alerting, and owners are needed; looking solely at a configured schedule does not guarantee enforcement.

### 6.3. Evaluate Each Usage per Actual Mechanism

Some platforms check permissions upon token issuance or session start; others check per request. Time-limiting methods must fit that model.

If checks occur only at session start, decide how the session itself is capped or terminated. If permissions live inside tokens, verify lifetime, scope, and platform revocation support.

Knowing only a role's expiration does not reveal when all target actions will be denied.

## 7. Tokens, Credentials, Caches, and Sessions

### 7.1. Do Not Issue Access Media Outliving Approved Constraints

If a permission ends at 23:00 while a token issued at 22:55 permits access until 23:55, time bounds can be bypassed at the token-usage layer unless another mechanism checks and blocks on time.

Design the relationship between permission lifetime and auth-factor lifetime. One approach is capping token lifetime within allowed bounds, paired with re-checks or revocation per target capabilities.

If delegation occurs, child permission duration must also respect source permission limits per policy. A short-lived permission must not become a basis to mint long-lived permissions beyond approved scope.

### 7.2. Decision Caches Must Preserve Expiration Conditions

An "allow" result cached for 15 minutes becomes stale if the permission has only two minutes left. Cache reuse must inspect permission expiration and changes that invalidate decisions.

Do not rely purely on a generic TTL. Caching components must retain and evaluate proper expiration conditions and handle revocation or permission-change events per design.

If immediate revocation sync is impossible, latency limits must be known and acceptable. A promise of instant revocation cannot rest on caches honoring stale decisions for long intervals.

### 7.3. Credential Rotation Is Not Permission Revocation

Rotating a password or secret addresses the authentication factor. It does not remove roles assigned to the account and may not terminate already-authenticated sessions.

Conversely, removing permissions does not ensure exposed credentials are useless on other resources. PAM must manage permissions, credentials, and sessions within the same task context.

### 7.4. Idle Timeout Differs from Absolute Timeout

**Idle timeout** ends a session after an inactivity period. **Absolute timeout** caps total session duration even while users remain active.

A session generating continuous activity may never hit idle timeout. Therefore, idle timeout alone fails to enforce a privileged window that must end at a fixed timestamp.

## 8. Expiration, Early Cancellation, and Extensions

### 8.1. Distinguish Policy Expiration from Confirmed Revocation

Reaching expiration means policy no longer allows usage. Confirmed revocation means the corresponding technical mechanism achieved the required outcome.

These two instants can diverge if platforms propagate changes slowly, sessions linger, or revocation calls fail. Track this gap and do not close records as completed while target state remains unknown.

### 8.2. Early Cancellation

Early task completion, role transfers, or compromise indicators may all require ending access early. Designs relying solely on waiting for tokens to expire differ fundamentally from designs supporting active revocation.

Document those limits and choose appropriate durations, session mechanics, and mitigations. During incidents, check for changes or alternative access means created to sustain access.

### 8.3. Controlled Extensions

Extensions must re-verify need, scope, new end time, and remaining valid conditions. Record the deciding person or policy along with rationale and before/after timestamps.

Do not let a session auto-extend simply because the user is still active. For workloads, a job still running is insufficient if it exceeded bounds or altered approved scope.

Automated extensions may be allowed under explicit policy, subject to conditions and caps. Unlimited continuous extensions lacking oversight effectively make permissions permanent.

## 9. Multiple Permission Sources and Overlapping Schedules

An account may receive the same capability from direct grants, groups, JIT roles, and resource policies. Expiring one grant does not ensure actions are denied if another source still allows them.

In one illustrative model, an action remains permitted whenever a matching valid grant exists. However, combining rules and deny precedence vary by platform; never apply this model blindly across all systems.

What must be checked is **effective permissions across all sources**, not just the status of one request.

Example:

| Source | Time | Scope |
| --- | --- | --- |
| Grant A | 22:00–22:30 | Restart service A |
| Grant B | 22:20–22:45 | Restart service A |
| Permanent admin group | No task window | Broader server permissions |

Ending grant A at 22:30 does not guarantee losing restart capability. Grant B may remain valid, while the permanent group renders both time limits moot.

With shared accounts, one user expiring while another stays authorized also creates binding issues. Holding permissions on the shared account hides who can still use sessions or credentials. Individualized identities, sessions, or grants linked per person and task are needed.

## 10. Long-Running Tasks and Validity of Started Actions

A crucial question is whether permissions must stay valid at start, throughout execution, or at specific checkpoints.

For example, a data export accepted before expiration continues transferring data afterward. A deployment job may already have altered state before permissions ended. Rejecting new requests does not undo changes already made.

Design must define:

- Which operations need acceptance only within the window versus continuous enforcement while running.
- Safe stopping or completion handling upon expiration.
- Who holds authority to continue, extend, or roll back.
- Evidence of acceptance, start, end timestamps, and outcomes.

Do not assume severing every connection mid-flight is always right. Abrupt interruption can corrupt data or impact availability. If a task requires safe completion mechanics, design and document their scope rather than letting sessions linger unbounded outside policy.

## 11. End-to-End Example: Service A Maintenance

### 11.1. Request and Constraints

An engineer may restart service A during the 22:00–23:00 window on a specific date, in a defined timezone. Each activation lasts at most 30 minutes and must begin before 22:40. Permissions exclude editing security policies, reading other services' secrets, or creating new accounts.

The engineer activates at 22:12. Calculated end time is 22:42. Continuing afterward requires a valid extension; the overall window remaining open until 23:00 does not auto-extend the activation.

### 11.2. Illustrative Specification

The pseudocode below describes policy, not deployment configuration:

```text
Scope:
  subject = assigned_engineer
  action = restart_service
  resource = service_A
  environment = production

Activation conditions:
  request is_approved and not_cancelled
  trusted_time within approved_window
  trusted_time before activation_deadline
  identity and scope still match approved_content

On activation:
  record timestamp permissions actually take_effect
  compute end_time across all relevant limits
  issue access_media matching those limits
  record grant_id to correlate sessions and actions

During usage:
  enforce time_checks at designated_layer
  bind action and resource to grant_id
  log result, target, and timestamp

On termination:
  block new_access under grant_id
  handle sessions, tokens, and permissions per target_mechanism
  confirm outcome or log error requiring_handling
```

If permissions propagate slowly to targets, know which timestamp starts the duration clock and avoid exceeding absolute caps. If approval is canceled mid-activation, handle already-created permissions rather than merely flipping portal request status.

### 11.3. Edge Cases to Define Upfront

| Scenario | Desired outcome in this model |
| --- | --- |
| 21:59 admin action submitted | Outside window, not executed |
| 22:12 valid activation | Allowed to start, ends at 22:42 |
| 22:42 new action sent under old grant | No longer valid per boundary convention |
| 22:45 activation requested with initial approval | Past 22:40 activation deadline |
| Token still accepted by target after 22:42 | Identify enforcement gap and handle per design |
| Another role still grants same action | Account for effective permissions from that source; do not claim full loss |
| Revocation unconfirmed at target | Keep status needing attention; do not report full completion |

This table clarifies behaviors needed in policy. It does not replace mapping and verifying actual target system mechanisms.

## 12. Time-Based Permissions for Service Accounts and Workloads

Workloads may need permissions for a run, scheduled job, or deployment phase. Tie permissions to workload identity, purpose, resource, and run ID rather than relying solely on the clock hitting a certain hour.

For instance, a valid pipeline receives short-lived access media while deploying application A. The issuer checks run identity and conditions; expiration or extension must follow task policy.

Questions to answer include:

- If a run is canceled, how are permissions and tokens handled?
- If a pipeline reruns, is it a fresh grant or continuation?
- If a scheduled job runs delayed, can it execute outside the window?
- If a job is running when the window closes, what is the safe completion mechanism?
- Who can change schedules, edit execution code, or expand limits?
- If credential issuance fails, does it fall back to uncontrolled permanent credentials?

Short-lived credentials do not solve everything if a workload can repeatedly re-request overly broad permissions without need and scope checks. Issuance and renewal mechanisms matter just as much as each token's lifetime.

## 13. Evidence, Monitoring, and Inventory

### 13.1. Evidence Must Separate Plan from Reality

| Group | Information to retain |
| --- | --- |
| Intended policy | Window, timezone, duration, activation deadline, and absolute cap |
| Decision | Approving person or policy, scope, and rationale |
| Activation | Request time, effective confirmation time, grant ID |
| Usage | Identity, action, resource, result, and session or run ID |
| Extension, cancellation | Reason, decision-maker, before and after timestamps |
| Termination | Policy expiration, revocation operations, confirmation time, remaining errors |
| Gaps | Latency, sync errors, log loss, or target mechanism limitations |

Never log passwords, keys, or tokens in evidence. Use credential IDs and management references to correlate without copying secrets.

### 13.2. Signals to Monitor

Useful signals include overdue grants lacking revocation confirmation, out-of-window access, consecutive extensions, credentials outliving permissions, unusual schedule changes, and permanent permission sources nullifying time limits.

Cross-check PAM, vault, identity systems, and targets where possible. A portal reporting "expired" while the target logs succeeded actions requires investigation, not dismissal just because the request closed.

Reducing active permission time is a measurable improvement, yet does not map directly to a fixed risk-reduction percentage. Impact still depends on permissions, resources, identities, and enforcement quality.

## 14. Common Mistakes

| Misconception | Proper understanding |
| --- | --- |
| Having an end time in the ticket is enough | Enforcement and confirmation must exist at relevant layers |
| Allowing logins only during work hours is least privilege | Still need action, resource, and actual-need bounds |
| Role expiration ends all sessions | Inspect tokens, caches, sessions, and target revocation |
| Idle timeout replaces fixed end time | Continuous activity can evade idle timeout |
| Short-lived tokens always mean short-lived privileges | Re-issuance and permanent permission sources must also be controlled |
| Scheduled group-removal job prevents overstaying | Jobs can fail; reconcile and handle residual state |
| Local times always convert via a fixed offset | Regional schedules and absolute instants have distinct semantics |
| One grant expiring ensures capability is gone | Check all active permission sources |
| Extension is just technical continuation needing no decision | Extensions alter how long privileges exist |
| Expiration automatically undoes performed actions | Changes and started jobs need separate handling policies |

## 15. Applied Exercise

A team grants an admin role from 22:00 to 23:00 via a scheduled job. Users obtaining tokens at 22:55 can use them until 00:55. Allow decisions are cached for 20 minutes. Some members still hold equivalent rights via a permanent group. The schedule omits timezone, and the removal job occasionally fails.

Analyze:

1. Which layers have mismatched lifetimes?
2. Why does a role-assignment schedule fail to enforce the 22:00–23:00 window?
3. How should token issuance and caching be redefined?
4. How do permissions from the permanent group affect revocation conclusions?
5. Which timestamps and evidence need to be added?
6. If a legitimate task is still running at 23:00, what design decision is needed before operations?

**Guidance:** constrain usage at enforcement layers, align credential/token lifetimes and caches, cross-check other permission sources, and specify unambiguous timezones. Record both policy expiration and revocation confirmation. For long jobs, define stopping, safe completion, or authorized extension mechanisms; do not leave this implicitly decided by an open session.

## 16. Takeaways

Time-based permission is an authorization condition that must be clearly specified and enforced. It covers start times, end times, schedules, durations, and handling changes during a task's lifecycle.

In PAM, trace the whole chain from approval through target permissions, credentials, tokens, sessions, and revocation evidence. Combining time bounds with least privilege and JEA keeps permissions valid strictly within actual need, rather than being merely an expiration date shown in the UI.
