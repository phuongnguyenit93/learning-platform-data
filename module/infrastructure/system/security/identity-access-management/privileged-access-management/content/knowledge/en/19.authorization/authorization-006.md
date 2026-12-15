# Time-Based Policy Conditions in PAM

## 1. What Are Time-Based Conditions?

**Time-based policy conditions** are authorization conditions that use timestamps, time intervals, or the freshness of a fact to decide whether an action is permitted.

In PAM, the same person, target, and role may be permitted at one time and denied at another. For example, an engineer may open a production diagnostic session only within an approved support window; a session launch privilege may be usable for only a few minutes; or a sensitive operation may require sufficiently fresh MFA evidence.

Time is one dimension of a decision and must be combined with:

- Valid identity and entitlement.
- Granted target, account, and task.
- Approval and segregation of duties.
- Device, access path, and credential conditions.
- Effective privileges on the target.
- Monitoring, session termination, and revocation evidence.

A valid access schedule does not automatically turn broad administrative privileges into least privilege. An expiring token also does not guarantee that sessions on the target terminate at the same time.

## 2. Do Not Collapse Every Time Limit into One Value

A PAM request may involve multiple time concepts:

| Concept | Question | Scope Typically Requiring Definition |
|---|---|---|
| Relationship or entitlement term | Is the subject still eligible for privileges? | Authorization evaluation and change events |
| Approval window | When can the decision be used or work executed? | These two meanings must be distinguished |
| Grant issuance window | When is the system allowed to create a grant? | Issuance step |
| Session launch privilege expiration | When can the launch entitlement be consumed to open a session? | Open step |
| Work window | During what interval is activity permitted? | May apply throughout the session |
| Absolute duration | What is the maximum lifetime of a session? | From a defined start point |
| Idle timeout | How long without activity before handling? | Per platform definition of activity |
| Authentication freshness | How old may MFA evidence be? | Session open or step-up operations |
| Credential or certificate expiration | When is the credential accepted by verifiers? | Authentication and corresponding revocation |
| Token or cookie expiration | Is the technical artifact still usable? | Per receiving system semantics |

For example, MFA evidence needing to be fresh within 5 minutes at session open does not implicitly mean the session may run for only 5 minutes. Conversely, a 30-minute permitted session does not make an expired approval valid again.

Each field needs a clear meaning, reference timestamp, enforcement point, and expiration behavior.

## 3. Identifying Evaluation Points

### 3.1. At Request Creation and Grant Issuance

At request creation, the system can check whether the proposed window is valid. This is an initial data and policy check.

At grant issuance, relevant conditions must be re-evaluated. A request valid upon submission may no longer be valid when the approver finishes or when the grant is created.

For example, a vendor's support engagement may have ended while the request was pending.

### 3.2. At Session Open

The gateway or enforcement point must verify that the session-open entitlement is still usable, matches the target, and matches the policy time.

"Opening a session" must be defined as which event:

- Receiving the request from the client.
- Accepting and consuming the launch entitlement.
- Starting authentication to the target.
- Confirming connection on the target.

These milestones can be separated by queuing, credential retrieval, networking, or authentication. Do not use the time the client clicked a button to prove another milestone occurred before the deadline.

If policy requires connection confirmation before a deadline, the architecture needs a way to check and handle half-open setups. If only entitlement consumption time is constrained, document that exact meaning.

### 3.3. During Sessions and When Executing Tasks

Some conditions apply only at the open step. Other conditions must hold throughout activity, such as terminating a session no later than the end of the work window.

Sensitive operations may require separate evaluation if supported by the platform. Do not claim per-command time enforcement based solely on a check prior to opening a shell.

### 3.4. On Reconnect, Resume, or Extension

Reconnecting is not necessarily a new business session. It may return to an existing shell or desktop.

Define which conditions are re-checked and which deadlines are retained. Do not reset the absolute duration timer merely because of a TCP reconnect or the user reopening a tab.

Extension is a change of time scope and must go through the corresponding workflow.

## 4. Representing Time Intervals Clearly

### 4.1. Use a Consistent Boundary Convention

A useful convention is the half-open interval:

~~~text
[start, end)

Permitted when:
start <= now < end
~~~

Under this convention:

- Exactly at `start`: inside the window.
- Immediately before `end`: still inside the window.
- Exactly at `end`: the window has ended.

Conventions must be consistent across policy engine, gateway, UI, and logs. If one place uses inclusive `end` while another excludes it, users may receive hard-to-explain boundary results.

Time resolution must also be clear. Data stored only to whole seconds cannot prove action ordering at millisecond granularity.

### 4.2. Representing Concrete Timestamps

Example hypothetical work interval:

~~~text
start = 2026-12-03T21:00:00+07:00
end   = 2026-12-03T22:00:00+07:00
~~~

The `+07:00` indicates that instant's offset. When processing, parse into instants using appropriate mechanisms rather than comparing display strings with different offsets as if they shared chronological order.

Normalized instants can be stored alongside display in the work time zone. Preserve enough information to verify the approver's original intent.

### 4.3. Input Validation

Reject a window that:

- Lacks a required time zone or interpretation rule.
- Has `end` not after `start`.
- Exceeds maximum policy limits.
- Falls outside permitted engagement, responsibility, or authorization windows.
- Has an unhandled format.
- Was altered by the client after approval.

A missing value should not default to infinite unless policy permits.

## 5. Time Zones, Recurring Schedules, and Midnight-Crossing Windows

### 5.1. Choose an Authoritative Time Zone

A schedule of "09:00 to 17:00" is insufficient. One must know whether that is the operations team's, target's, contract's, or requester's time.

Do not let browser time zones determine access if policy uses another time zone. Users changing machine settings must not alter allowed windows.

For recurring local-time schedules, a time zone identifier and calendar rules are usually needed. For a locked absolute interval, store concrete verifiable instants.

### 5.2. Recurring Schedules Differ from Absolute Intervals

A policy of "business days, 09:00–17:00 in the team's time zone" must resolve:

- Days of the week.
- Holidays or exception calendars if any.
- Applicable time zone.
- Regional time rule changes.
- Applicable targets and subjects.

Do not rely solely on a cron job toggling a rule as proof that out-of-hours actions are blocked. Enforcement points must still check policy or authoritative state.

### 5.3. Windows Crossing Midnight

A 22:00–02:00 window usually needs to be understood as ending on the following day. Simply checking "current hour greater than 22 and less than 02" yields broken logic.

Construct concrete intervals from the window's anchor date:

~~~text
Anchor date D:
  start = D at 22:00
  end   = D+1 at 02:00
~~~

Weekday rules must state which anchor date they apply to. The post-midnight portion belongs to the window that started earlier rather than turning into a brand-new schedule.

### 5.4. Regions with Seasonal Clock Changes

In regions with seasonal offset shifts, a local hour may not exist or may occur twice at transitions.

Policy must specify how ambiguous or nonexistent times are handled and verify actual libraries and platforms. Do not assume every local day has exactly 24 hours.

Time zone rules and schedule expansion must be governed. When rules or zone data change, assess impact on future windows rather than silently shifting approved scope.

## 6. Combining Multiple Time Conditions

### 6.1. Combine Only Limits Sharing the Same Meaning

If an action must fall within multiple intervals simultaneously, the valid interval is their intersection.

For intervals applying together to session open:

~~~text
S = max(start times applicable to session open)
E = min(end times applicable to session open)

Can open when:
S <= now < E

If S >= E:
no valid interval exists.
~~~

Non-time conditions must still be satisfied.

Do not put a limit checked only at open into the termination formula for a running session unless policy authorizes it. For example, the consumption deadline for a launch privilege is not automatically the deadline of an already validly opened session.

### 6.2. Session Duration and Absolute Deadlines

Suppose policy requires a session not to exceed the work window and a grant has a separate active-end milestone:

~~~text
session_deadline =
  min(
    session_start + max_session_duration,
    work_window_end,
    grant_active_until
  )
~~~

Include in the formula only limits that actually apply while the session is active. If a grant type lacks that `grant_active_until` semantics, do not infer it from another expiration field.

If the deadline is not after the valid start point, do not open the session and treat it as a normally granted session.

### 6.3. Idle Timeout Is a Different Limit

Idle timeout usually depends on a defined activity milestone:

~~~text
idle_deadline = last_qualifying_activity + max_idle_duration
~~~

Define whether "activity" comprises user input, target output, keepalives, or which event types. Depending on the platform, those may be handled differently.

Continuous output does not necessarily indicate user presence. Conversely, a long-running low-output task may still be valid. Policy should weigh the work and observability rather than assuming one timer fits all protocols.

Even with activity, absolute limits must still be enforced if required by policy.

## 7. Example Distinguishing Open Deadline from Session Run Deadline

Suppose an illustrative policy has:

~~~text
Work window:             [21:00, 22:00)
Launch privilege window: [21:10, 21:20)
Max session duration:    30 minutes
MFA at open:             no older than 5 minutes
Display time zone:       UTC+07:00
~~~

In this example, the "launch privilege window" constrains only the open milestone defined by policy; it is not directly the session end deadline.

### 7.1. Opening at 21:19:30

If all other conditions pass and the open milestone is confirmed at 21:19:30:

~~~text
Duration limit:   21:49:30
Window limit:     22:00:00
Session deadline: 21:49:30
~~~

At 21:20, the launch privilege can no longer be used for a new open. An already validly opened session does not automatically terminate then under this example's semantics.

If business requirements demand all sessions stop at 21:20, policy must express a corresponding active-execution limit.

### 7.2. Requesting Open Exactly at 21:20:00

Under the half-open interval convention, the request is no longer within the launch privilege window. Valid credentials or an unfinished work window do not make an expired launch privilege valid again.

If connection setup spans a boundary, apply the exact defined checkpoint rather than taking client-sent time instead of gateway-confirmed time.

### 7.3. Another Request Approved to Open at 21:50

Suppose another launch privilege is valid for that time:

~~~text
Duration limit:   22:20
Window limit:     22:00
Session deadline: 22:00
~~~

The session can operate only until the end of the window. Do not grant a full 30 minutes extending beyond approved work scope.

This is an alternative scenario with a separate launch privilege, not reusing a single-use privilege consumed earlier.

## 8. Decision and Enforcement Architecture

~~~mermaid
flowchart LR
    U["Request with identity, target, and action"] --> P["Policy evaluation point"]
    T["Governed time source"] --> P
    A["Entitlement, approval, and schedule"] --> P
    P --> G["Scoped grant or launch entitlement"]
    G --> E["Gateway or enforcement point"]
    T --> E
    E --> R["Target and effective privileges"]
    E --> L["Session and expiration evidence"]
    R --> L
    S["Timer and reconciliation mechanism"] --> E
~~~

Roles may reside across multiple components:

- **Policy evaluation point** determines conditions and outcomes at a point in time.
- **Grant or launch entitlement** carries granted scope.
- **Enforcement point** checks privileges and applies actions.
- **Timer** assists in handling exact deadlines.
- **Reconciliation mechanism** detects delayed or missed expirations.
- **Target** executes privileges and may have its own session lifecycle.

A scheduled job deleting expired grants is a supporting mechanism, not the sole barrier preventing overdue grant usage. If the job runs late, enforcement points must still understand expiration by design.

Similarly, a token with an expiration field helps little if recipients do not check it or use incorrect semantics.

## 9. Time Sources and Clock Skew

### 9.1. Do Not Trust Client-Declared Time

Clients can send request timestamps to assist UI and correlation, but access must be decided using authoritative time sources per architecture.

Users changing laptop clocks must not make tokens or grants stay valid longer.

### 9.2. Managing Skew Between Components

The policy engine, gateway, authentication source, and target may use different clocks. Manage synchronization, measure skew, and define behavior when time is untrusted.

If a tolerance margin is permitted, understand its effect on both start and end boundaries. Do not silently add a "grace period" to every deadline.

For strict windows, widening boundaries may violate intent. Conservative handling or denial during unverifiable states may be required per defined policy.

### 9.3. Calendar Time vs. Elapsed Duration Measurement

Absolute instants are needed to coordinate windows across systems. Monotonic clocks can help measure durations within one process without wall-clock jumps skewing counters.

However, a process's monotonic value cannot be used across nodes or after restarts. Design durable deadline persistence and reconciliation against governed time.

Do not let backward clock adjustments or failovers accidentally extend a session indefinitely.

## 10. Grants, Tokens, and Credentials

### 10.1. Bind Time to Exact Scope

Session-open privileges should bind relevant facts, such as:

~~~text
Subject
Target and account or role
Granted action
Start and expiration instants
Usage count if any
Related request or approval
Policy version or conditions to reconcile
~~~

Recipients must verify validity using system mechanisms. Clients must not modify timestamps or targets to expand privileges.

### 10.2. Token Expiration Differs from Session Expiration

An expired token can block new requests if the recipient checks properly. An already-established session may have its own state and deadline.

If the goal is stopping the session at a point in time, mechanisms must enforce that deadline at the appropriate session or target layer. Do not merely attach an expiration to a token and infer all activity stopped.

### 10.3. Credential Expiration Differs from Grant Expiration

An expired PAM grant does not automatically rotate a static password. An expired SSH certificate usually affects new authentications per server checks rather than guaranteeing existing shells terminate.

If a user already received a secret, checkout expiration does not retrieve their copy. Handle credential lifecycles, acceptance points, and off-PAM paths by design.

Short lifetimes reduce exposure windows for an access capability, but do not replace scope controls or revocation plans.

## 11. Illustrative Policy

~~~yaml
# Pseudocode expressing intent, not a product configuration.
policy:
  id: production-diagnostics-time-example
  subject_group: approved-diagnostics-engineers
  target_group: approved-production-targets
  action: open_privileged_session

  work_window:
    start_inclusive: "2026-12-03T21:00:00+07:00"
    end_exclusive: "2026-12-03T22:00:00+07:00"
    applies_while_session_active: true

  launch_window:
    start_inclusive: "2026-12-03T21:10:00+07:00"
    end_exclusive: "2026-12-03T21:20:00+07:00"
    evaluation_event: verified_session_open
    permitted_uses: 1

  authentication:
    max_evidence_age_at_open_seconds: 300
    accepted_profile: verified_privileged_profile

  session:
    max_duration_seconds: 1800
    reset_absolute_duration_on_resume: false
    check_current_policy_on_resume: true
    deadline_action: terminate_under_supported_design

  evidence:
    record_time_source_and_decision: true
    record_deadline_and_action_results: true
~~~

Numbers are merely examples. `verified_session_open` must map to a concrete event the system can genuinely confirm.

If a product checks only upon receiving the request, one cannot claim enforcement of "open confirmed before deadline" without additional design. If target session termination has limitations, document the exact scope of `deadline_action`.

Identity, privilege, approval, target, and credential conditions must still be evaluated beyond the time portion in the example.

## 12. Extensions and Policy Changes

### 12.1. Extensions Are Scope Changes

An active user may need more time, but that request must be evaluated per defined workflow.

Specify:

- Who may request and who holds approval authority.
- Whether target, role, or task type changes.
- Whether MFA and approval conditions need refreshing.
- Which session receives the new deadline.
- Whether extension has been enforced and recorded.

Do not let client keepalives or reconnects act as silent extensions.

### 12.2. Do Not Overwrite Approval History

If approved time changes, retain versions or equivalent history. Auditors must know which window was originally granted and who authorized changes.

Do not overwrite an old timestamp and erase evidence that a session exceeded its prior scope before extension.

### 12.3. Tighter or Looser Policies

When policies change, define rules for issued grants and open sessions.

A loosening change should not automatically extend old grants without an authorizing mechanism. A tightening change also does not instantaneously affect every target without an enforcement flow.

Define effective times, re-check points, latency, and handling for unconfirmed items.

### 12.4. Races Between Expiration and Extension

If a timer is terminating a session while an extension decision is processed, mechanisms are needed to keep state consistent.

Grant versions or conditional updates may be needed per system capabilities. An old callback must not close a session using a validly superseded deadline; conversely, a delayed extension response must not reopen a session revoked by another decision.

Do not use "last write wins" if it ignores authority or current state.

## 13. Blackout Windows, Exceptions, and Emergencies

Allowed schedules may intersect change freezes, other maintenance, or active restrictions.

Policy must define combining rules. For example, an organization may specify that blackout windows block routine operations while exceptions require separate authority and scope. Do not assume all policy engines share the same precedence.

A time-based exception needs:

- Reason and task.
- Subject and target.
- Role or operation.
- Start and end times.
- Authorizing party.
- Additional conditions and evidence.
- How access closes after use.

If break-glass is used, record it accurately as an emergency path per policy. Do not edit regular schedules so all operations expand together, and then forget to restore them.

When exceptions expire, enforce checks at usage points and handle granted privileges per system semantics.

## 14. Enforcing Expiration in Distributed Systems

### 14.1. Timers Can Lag or Be Lost

Restarts, failovers, queues, or network interruptions can delay expiration handling.

Stored deadlines must be recoverable and overdue sessions reconciled. Do not recalculate "30 minutes from now" after a restart for a session already running beforehand.

Issuance and session-open points must also check expirations so a lagging scheduler does not keep granting overdue access against policy.

### 14.2. Expiration When Control Plane Disconnects

A gateway or target may keep operating when the control plane is unreachable. Determine:

- Which deadlines and conditions were pushed to the enforcement point.
- Whether that point can enforce them autonomously.
- Whether new sessions may open from cached data.
- How revocation state is ingested upon reconnection.
- How evidence is buffered and forwarded.

Do not assume either that every session stops or that every session continues indefinitely.

### 14.3. Expiration Outcomes by Layer

A report can distinguish:

~~~text
Grant: expired, no new requests granted.
Session launch entitlement: no longer usable.
Gateway: blocked interaction and executed termination.
Target: logoff confirmed or awaiting confirmation.
Background tasks: separate status per observability scope.
Credentials: handled per corresponding lifecycle.
~~~

Closing a network stream does not reverse changes already made. Nor may it stop tasks detached from the session.

If the goal requires target termination, appropriate enforcement and confirmation mechanisms are needed. Where unavailable, mark `PENDING` or `UNKNOWN` rather than rolling into `PASS`.

## 15. Evidence and Time Incident Handling

Each significant decision should be reconcilable against:

- Evaluation instant and time source.
- Time zone or normalization method.
- Applicable policy and version.
- Relevant intervals or deadlines.
- Subject, target, and action.
- Outcome with reason.
- Actual grant or session deadline.
- Expiration action and confirmation timestamp.
- Changes, extensions, and remaining unknowns.

Full secrets or tokens need not be stored to prove time conditions. Use IDs linking controlled data sources.

When disputing "the user entered before expiration," distinguish button click, request receipt, entitlement consumption, target authentication, and open confirmation. Reconcile against the exact milestone specified by policy.

If a clock or time zone was misconfigured, do not merely fix the clock and discard history. Assess which decisions may have been affected, preserve needed data, and identify items requiring remediation.

## 16. Verifying Boundaries and Failure Cases

| Scenario | Outcome to Confirm |
|---|---|
| Just before start | No privilege use before allowed milestone |
| Exactly at start | Evaluated inside window per convention |
| Just before end | Evaluated per defined checkpoint and resolution |
| Exactly at end | No longer inside half-open interval |
| Client changes clock or time zone | Access unchanged per authoritative time source |
| Same instant displayed with different offsets | Consistent outcome after normalization |
| Midnight-crossing window | Correct anchor date and end date |
| Ambiguous or nonexistent local time | Verified behavior per policy and library |
| Request pending past deadline | Submission time not substituted for actual evaluation time |
| Stale MFA with fresh token | Authentication freshness checked accurately |
| Launch deadline passed while validly opened session has duration left | Both limits' semantics handled properly |
| Late open near end of window | Does not exceed active-work deadline |
| Reconnect or failover | Does not reset absolute limit |
| Lagging scheduler | Does not keep issuing overdue grants |
| Mid-session restart | Restores old deadline, grants no silent extra time |
| Extension racing expiration timer | Consistent outcome per version and authority |
| Credential expired while session still active | Do not infer all activity stopped |
| Gateway terminated while target unclear | Separate state kept for unconfirmed portion |

Verification must use authorized times, identities, and resources. Simulations or test environments can validate boundaries; do not alter production clocks solely to reproduce a test case.

Metrics to track include out-of-window decisions, lag from deadline to enforcement outcome, sessions extended after reconnect, overdue grants still used, and expiration actions awaiting confirmation.

Counts of grants with timestamps do not suffice to prove policy effectiveness. Behavior at usage points and outcomes upon expiration must be verified.

## 17. Applied Exercise

A vendor is approved for work from 22:00 to 02:00 the next day. Session launch privileges are usable only in the first 10 minutes; maximum session duration is 60 minutes. The system checks time only at request submission. Upon reconnect, the gateway resets the 60-minute counter. A periodic job deletes expired grants without tracking sessions on targets.

Identify:

1. How time zone and anchor date should be recorded.
2. How launch limit, work window, and session duration differ in meaning.
3. At which milestones a long-pending request should be re-evaluated.
4. Whether reconnect should reset the deadline.
5. If a session starts near 02:00, how its end time must be calculated.
6. What deleting the grant proves and does not prove.
7. What mechanisms are needed when scheduler, gateway, or control plane experiences disruption.
8. What evidence helps reconcile a decision at an expiration boundary.

A testable design must explicitly state time intervals, evaluation milestones, time sources, enforcement layers, and expiration outcomes. Only when these concepts are separated cleanly does policy accurately restrict both privilege issuance and duration of privileged use as intended.
