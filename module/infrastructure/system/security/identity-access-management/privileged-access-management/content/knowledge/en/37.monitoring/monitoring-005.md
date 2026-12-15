# Atypical time: detecting privileged access at unusual times

## 1. What does access time tell us in PAM?

An admin account logging into a server at 02:17 might be resolving an outage, performing an approved change, or having its credentials used by someone else. Looking at the clock alone is insufficient to distinguish those three cases. However, an access time that sharply diverges from the account's history is often a signal worth inspecting, especially when the account has permissions to modify sensitive infrastructure.

In Privileged Access Management (PAM) monitoring, **atypical time** is when a privileged action occurs at a timestamp deviating significantly from the expected activity schedule for that specific identity, role, system, and task type. Such actions can include requesting JIT privileges, checking out a secret from the vault, opening an admin session, elevating privileges, or executing operations inside an open session.

The goal is not to label every nighttime activity as an attack. The goal is to answer: **why does this identity need this privilege, on this resource, at this time; and is there supporting evidence?**

After this lesson, learners can:

- Distinguish off-hours activity, habit deviations, and grant-window violations.
- Build time baselines for administrators and service accounts.
- Normalize timestamps, time zones, and approval context to evaluate an event.
- Design alerts, investigations, and rule tuning while preserving audit evidence.

## 2. Three separate time questions to evaluate

### 2.1. Is it outside the defined operational schedule?

This is a policy or operational schedule question. For instance, the database admin team has routine shifts 08:00–17:00 in the operational time zone, while backup tasks have a daily 02:00–02:20 window.

A login at 22:15 may be outside normal shift hours. If the team is on call under a verified schedule, that activity can still be legitimate. Check on-call rosters instead of applying a single corporate business-hours calendar to the entire enterprise.

### 2.2. Does it differ from the identity's history?

This is a behavioral question. An employee who normally uses admin privileges only in the morning suddenly checking out credentials at 23:40 is a notable change, even if the organization runs 24/7 operations.

Conversely, someone who regularly works night shifts should not receive repeated alerts merely because their login falls outside headquarters business hours. Individual baselines must be compared against confirmed roles and shifts, not just the average across all employees.

### 2.3. Is it within the actually granted privilege window?

This is an access control question. A JIT grant valid from 23:00 to 00:00 does not permit opening a new session at 00:05, even if the account historically operates frequently at that hour. Familiar behavior never makes an expired privilege valid.

| Dimension | Comparison source | Example | Meaning |
|---|---|---|---|
| Outside operational schedule | Policy, on-call shifts, maintenance schedules | Admin work outside assigned shift | Requires checking exceptions or operational need |
| Behavioral deviation | Baseline of identity and peer group | Morning-only worker accesses at midnight | Risk signal needing additional context |
| Outside grant window | JIT grant, TTL, entitlement decision | Opening session after grant expired | Potential control violation requiring enforcement check |

Store the three outcomes separately. Never collapse them into a single `outside_business_hours` flag used for all decisions.

## 3. Choosing the right events and the right clock

### 3.1. Monitoring multiple stages of privileged usage

Tracking each stage separately catches cases that logging logins alone will miss:

| Stage | Events to observe | Time questions |
|---|---|---|
| Privilege request | Creating JIT request, requesting secret retrieval | Was the request created at an unusual time? |
| Privilege grant | Approval, issuing grant or short-lived credential | During which window is the privilege valid? |
| Usage start | Secret checkout, session open, privilege elevation | Did usage fall within the granted scope? |
| Active usage | Commands, configuration changes, sensitive operations | Were unusual operations run after shift or grant ended? |
| Termination | Session close, privilege revocation, post-use rotation | Did privileges and sessions end per policy? |

A session starting at 16:55 yet running a change command at 02:17 must be evaluated at the command timestamp, not assumed to have all session activity occur during business hours. Whether grant expiration forces open sessions to end or only blocks new sessions depends on control design; investigators must check the actual policy and behavior of that system.

### 3.2. Distinguishing event time from ingestion time

**Event time** is when the action occurred at the source; **ingestion time** is when the monitoring system received the record. The two timestamps can differ due to network loss, queue backlogs, collector restarts, or batched log shipping.

If a session started at 14:00 yet logs only reached the SIEM at 02:00 the next day, using ingestion time to detect nighttime activity produces false alerts. Use verified event time for behavioral analysis; retain ingestion time to detect lag and evaluate monitoring health.

Never replace event time with log receipt time without explicit notation. If a source lacks reliable timestamps, results should express missing data, such as `time_quality=unknown`, rather than concluding with certainty that it is normal or anomalous.

### 3.3. Standardizing on UTC while preserving time-zone context

Every absolute timestamp should have an explicit offset and be normalized to UTC to join data across vaults, servers, JIT systems, and SIEMs. At the same time, preserve the original timestamp, source offset, and time zone used to interpret operational schedules.

For example, `2026-10-06T22:15:00+07:00` and `2026-10-06T15:15:00Z` represent the same instant. Never compare hour `22` directly against a schedule stored in UTC.

For a schedule like "08:00 operations team time", use an IANA time-zone identifier such as `Asia/Ho_Chi_Minh`, not just a location string or the analyzer machine's local time zone. Regions observing daylight saving time require proper time-zone libraries: some local hours do not exist and others occur twice. Schedules must specify how both edge cases are handled.

Evaluation time zones should come from managed operational profiles, such as the responsible team's shift or region. Do not automatically change baselines based on the IP location of each login; a new IP location itself may be the anomaly under investigation.

## 4. Minimal data for an explainable decision

A useful time alert must connect **requester**, **privileged account used**, **resource**, **session**, and **privilege window**. For shared accounts, history keyed solely by `root` or `administrator` is insufficient to attribute responsibility or build per-person habits.

| Data group | Illustrative fields | Purpose |
|---|---|---|
| Event identity | `event_id`, `source`, `action` | Trace back to raw record, prevent double counting |
| Time | `event_time_utc`, `ingested_at_utc`, original timestamp | Compute accurate time and identify late logs |
| Identity | `requester_id`, `privileged_account_id`, identity type | Distinguish user from target account |
| Resource | `resource_id`, environment, sensitivity level | Assess potential consequences |
| Session and privilege | `session_id`, `grant_id`, expiration, privilege scope | Connect behavior to actually granted privileges |
| Operational context | On-call shift, change or incident, task schedule | Verify reasons for off-schedule activity |
| Data quality | Clock health, lag, missing fields | Express confidence level of conclusion |

Example normalized event using synthetic identifiers only:

```json
{
  "event_id": "pam-event-7421",
  "source": "pam-session-gateway",
  "action": "privileged_session_started",
  "event_time_utc": "2026-10-06T15:15:00Z",
  "ingested_at_utc": "2026-10-06T15:15:04Z",
  "source_time": "2026-10-06T22:15:00+07:00",
  "requester_id": "operator-17",
  "privileged_account_id": "db-admin-managed-03",
  "identity_type": "human",
  "resource_id": "db-prod-03",
  "session_id": "session-7421",
  "grant_id": "grant-961",
  "operational_timezone": "Asia/Ho_Chi_Minh",
  "time_quality": "synchronized"
}
```

Never place passwords, private keys, access tokens, or secret contents into events for context enrichment. If detailed session investigation is needed, reference session recordings protected by separate access controls.

## 5. Building baselines for the right identity type

### 5.1. Administrators: work shifts and activity distribution

Baselines should combine known schedules with quality history. Useful dimensions include hour of day, day of week, holidays per operational calendar, action type, and resource group. Someone might open a dashboard in the evening yet only modify production configs during maintenance windows; do not learn one shared schedule for every behavior.

You can start with coarse time buckets—for example dividing the day into 30-minute bins and separating workdays from holidays. A sampling window of a few weeks is a starting choice for experimentation, not a fixed requirement. Organizations need enough shift and maintenance cycles for data to represent real work.

Do not slice data into too many buckets when each account has few sessions. A hyper-detailed chart built from three logins creates an illusion of precision without sufficient evidence. For new or low-activity accounts, prioritize role schedules and policy, while explicitly noting that individual baselines lack sufficient data.

### 5.2. Service accounts: task schedules and allowed jitter

For workloads or service accounts, configured schedules usually matter more than business hours. Fetching a secret at 02:05 can be completely normal if a job is confirmed to run at 02:00 and startup times vary by a few minutes.

Baselines must additionally answer:

- Is the run schedule defined in UTC or a local time zone?
- Do multiple instances or regions run under the same account?
- How far can retries and backoff push activity outside the window?
- After the scheduler stops or a job is canceled, is the account still active?
- Is the event automated access by design or a human interactive login?

An interactive login into a service-only account is a distinct risk dimension; do not ignore it merely because the timestamp matches a job schedule. Similarly, a job running on schedule yet using out-of-scope privileges still requires handling under corresponding controls.

### 5.3. Emergency accounts and rarely used accounts

Break-glass accounts may be used very rarely and at any hour. Sparse history is insufficient to define a meaningful "normal hour". For this account type, the focus is detecting every usage, verifying the accountable person and emergency rationale, monitoring the session, and revoking or rotating per procedure.

An unusual time remains supplementary context, yet should not be the sole condition for detecting break-glass usage. Nor should emergency access paths be blocked merely because an employee time-of-day model scores high; emergency controls must be designed and tested separately.

### 5.4. Preventing baselines from learning wrongly

History does not equal legitimate activity. If all activities are fed into learning, prolonged abuse can gradually become "normal". Manage training data sources and periods under investigation, version baselines, and update them only with sufficient evidence.

Changes such as shift transfers, team moves, covering another region's on-call, or scheduler updates must be updated under change management. Never turn a user's single confirmation of "that was me" into a permanent exemption for all off-hours access.

## 6. Designing detection rules

### 6.1. Start with explainable conditions

An initial rule can flag events occurring outside verified operational schedules or in a rare time bucket of the appropriate baseline. Results should include concrete reason codes, such as:

```text
TIME_OUTSIDE_ASSIGNED_SHIFT
TIME_RARE_FOR_IDENTITY
TIME_OUTSIDE_SERVICE_SCHEDULE
TIME_OUTSIDE_ACTIVE_GRANT
TIME_CONTEXT_INCOMPLETE
```

Having reason codes helps on-call staff see whether the alert originated from policy schedules, behavioral models, or entitlement data. A single risk score cannot substitute for that explanation.

If using historical frequencies, bucket popularity can be estimated as the ratio of events in that bucket to total events in the comparison set. State clearly who the comparison set is, which action types, and which timeframe; handle sparse data and confidence levels properly.

For example, 2 out of 120 sessions falling in 00:00–04:00 shows nighttime activity is uncommon in that sample. It does not mean the probability that the next session is an attack equals a figure derived directly from that ratio. Assessing an attack requires investigation labels and other signals.

Time of day is cyclical: 23:55 is closer to 00:05 than to 12:00. Never take a linear average of 23 and 1 and conclude the usual hour is noon. Use time buckets or methods suited to cyclical data.

### 6.2. Approval windows must match scope

An open change ticket does not automatically explain every activity by the people involved. Verify actor, resource, privilege, action category, approval status, and validity window. A ticket created after the event is not proof that access was approved beforehand.

Half-open intervals `[start, end)` define clear boundaries: valid at start time and expired at end time. A 23:00–00:00 window crosses two calendar days; represent it with two full timestamps, not merely two hour numbers.

If clock skew or job startup tolerance is permitted, that tolerance must be specified, bounded, and recorded in results. Analysis tolerance must never silently extend credential TTLs or JIT privileges in the granting system.

### 6.3. Illustrative processing flow

```text
evaluate_time(event):
    t = parse_and_normalize_source_timestamp(event)
    if t is invalid or source_clock_is_untrusted(event.source):
        return INDETERMINATE with TIME_CONTEXT_INCOMPLETE

    schedule = resolve_managed_schedule(
        event.requester_id, event.identity_type, event.resource_id
    )
    baseline = get_versioned_baseline(
        event.requester_id, event.action, event.resource_id
    )

    schedule_result = compare_with_schedule(t, schedule)
    behavior_result = compare_with_baseline(t, baseline)

    if action_requires_grant(event.action):
        grant_result = validate_grant_at_event_time(
            event.grant_id, event.requester_id,
            event.resource_id, event.action, t
        )
    else:
        grant_result = NOT_APPLICABLE

    context = verify_change_or_incident_at_event_time(event, t)
    reasons = collect_reasons(
        schedule_result, behavior_result, grant_result
    )

    return decision_with_evidence(
        reasons, context, data_quality,
        baseline.version, schedule.version
    )
```

This is pseudocode describing steps, not an API or configuration of a PAM product. `data_quality` in the output is the set of quality checks gathered while parsing timestamps and looking up context. When schedules or baselines are missing, comparison functions must return an appropriate undetermined state rather than assuming a match.

Missing a `grant_id` in a log is also insufficient to prove unauthorized access: that access path might not require a grant, or the pipeline might be dropping the field. Verify control requirements and source logs. If checks prove a mandatory grant expired yet a new session opened, that is a separate control-effectiveness finding, not just a rare-time alert.

### 6.4. Combining signals to prioritize investigation

Unusual timing usually carries more value alongside independent signs: unseen device, new production resource, higher-than-needed privileges, unusual authentication method, or high-impact operations. These signals must be verified; they do not automatically prove a single root cause.

| Situation | Initial assessment | Handling direction |
|---|---|---|
| Off personal schedule, matches confirmed shift, right grant and resource | Operational explanation exists | Record context, lower priority per policy |
| Off schedule, changed device, accessing new sensitive resource | Multiple risk dimensions | Prioritize checking user, grant, and session |
| Familiar hour yet using out-of-scope privileges | Entitlement issue still exists | Investigate per privilege controls; do not exempt because of time |
| Off schedule, late logs, untrusted source clock | Insufficient basis | Verify timestamps; open telemetry issue if needed |
| Break-glass used with active incident | Activity requiring tight monitoring | Verify identity and incident; follow emergency procedures |

A valid maintenance window can lower the anomaly weight from timing, yet must not erase raw evidence, disable other rules, or allow expansion to arbitrary resources.

## 7. An end-to-end scenario

The database admin team works standard shifts 08:00–17:00 `Asia/Ho_Chi_Minh`. Operator `operator-17` normally works this shift. On the evening of October 6, they are assigned a change on `db-prod-03` during:

```text
start = 2026-10-06T23:00:00+07:00
end   = 2026-10-07T00:00:00+07:00
scope = operator-17, db-prod-03, database-maintenance
```

The JIT grant for the work has the same scope and validity window. Examine the following events, with times shown in the same operational time zone:

| Event | Timestamp | Context | Assessment |
|---|---|---|---|
| A | Oct 6 22:15 | Opened session before change and grant window | Off shift, outside window; verify why the session was permitted |
| B | Oct 6 23:10 | Right person, resource, task, and grant | Historically rare yet has verified context |
| C | Oct 7 00:05 | Opened new session with expired previous grant | Outside window; not justified by prior change |
| D | Oct 7 02:17 | Backup service account accessed matching job and 02:00–02:20 scope | Nighttime yet matches service schedule |

For A, do not conclude a control failure solely from the normalized table. Investigators must verify whether another valid grant existed, whether the event was a successful session open or a denied attempt, whether timestamps are accurate, and whether the access path belonged to PAM.

For B, the matching change explains accessing at a rare hour. However, if the session uses a different privilege or pivots to another resource, re-evaluate scope rather than exempting the entire session.

For C, distinguish a new session from an existing session. If it is a successful new session with no other valid privilege, investigate both user behavior and post-expiration blocking enforcement. If it is merely a command within an older session, check expiration policy for active sessions and evaluate the action under that policy.

For D, verify the right workload and job; matching account name alone is insufficient. A human logging in interactively with the backup account at that exact minute must still be reviewed under identity and access-type rules.

## 8. Crafting alerts so on-call teams can act

An alert stating only "after-hours login" usually forces the on-call analyst to hunt down all the data. Alerts should provide UTC and operational timestamps, action, actual identity, privileged account, resource, schedule-deviation reasons, grant check results, and contextual evidence.

Example concise notification:

```text
Identity: operator-17
Action: opened admin session to db-prod-03
Time UTC: 2026-10-06 15:15:00 UTC
Operational time: 2026-10-06 22:15:00 Asia/Ho_Chi_Minh
Reason: outside assigned shift; earlier than change window
Related grant: grant-961; verify validity at event time
Time quality: synchronized source; ingestion lag 4 seconds
References: event pam-event-7421, session session-7421
```

If a session emits many similar events, alerts can be grouped by identity, resource, session, and timeframe. Alert grouping only reduces repeated notifications; it must not delete events or ignore new higher-impact behaviors inside the same session. Avoid merging all resources of a shared account into one overly broad alert.

## 9. Investigation and response workflow

### Step 1: Confirm events and time quality

Read raw records to determine action, success or failure outcome, event time, and ingestion time. Check clock health, time-zone conversions, and duplicate records. When timestamps are uncertain, hold an undetermined state and use appropriate reference sources instead of dropping the alert.

### Step 2: Verify the person or workload actually using privileges

Connect the session to the requester, auth flow, device, or workload identity. For shared privileged accounts, PAM or entitlement-system evidence is needed to determine the operator; never attribute based solely on server username.

If contacting the admin is needed, use verification channels managed by the organization, not solely the suspect session itself. User confirmation is one piece of evidence to cross-check against work scope and logs.

### Step 3: Cross-check schedule, privileges, and work

Inspect shifts, changes, incidents, and grants at event time. Confirm who approved, when, which resource, which privileges, and for what duration. Evidence must reflect the state effective at access time; a ticket edited later is insufficient to reconstruct past state.

### Step 4: Inspect the related sequence of behaviors

Place events on a timeline: authentication, privilege request, secret checkout, session open, elevation, operations, termination, and revocation. Look for changes in resource, access method, privilege, or device. Determine whether direct access paths bypassing PAM exist if logs show discrepancies between gateway and target systems.

### Step 5: Respond based on evidence and impact

Depending on findings, actions may include requiring additional verification, increasing monitoring, seeking follow-up approval, revoking grants, terminating sessions, or placing credentials into exposure handling. Terminating sessions or rotating credentials must consider service impact and follow authorized runbooks.

Do not automatically lock every account merely for operating at a rare hour. Automation can apply to clearly defined conditions—for example, a request outside privilege windows must be rejected by the granting mechanism—whereas concluding abuse from off-hours behavior requires proportional evidence.

### Step 6: Conclude and feed back into monitoring

Record outcomes such as explained valid activity, suspicious activity needing further investigation, confirmed abuse, or insufficient data. If it is a new shift, update managed schedules; if it is a telemetry bug, fix the data source; if it is a one-time exception, set an expiration date rather than permanently widening the baseline.

## 10. Evidence and decision reproducibility

For auditing or incident response, you must be able to explain why a timestamp was evaluated as it was at detection time. An evidence package should contain:

- Raw records or controlled references to source, event ID, and session ID.
- Original timestamp, UTC-normalized value, operational time zone, and clock health.
- Versions of schedules, baselines, and rules used; completeness of historical samples.
- Scope and status of grants, changes, or incidents at event time.
- Reason codes, related signals, conclusion, and human or system handler.
- Response actions, execution timestamps, and post-response verification outcomes.

Manage evidence read access under least privilege. Admin session contents may hold sensitive data; do not copy entire contents into tickets or broad alert channels. Retain decision and configuration change histories with retention periods aligned to organizational policy.

## 11. Simulation practice

### 11.1. Preparing synthetic data

No real credentials or production access needed. Create a synthetic event set with a common UTC convention, covering two identity types: an admin with shifts 08:00–17:00 and a backup service with a window 02:00–02:20 in `Asia/Ho_Chi_Minh`. Declare a change and grant for the admin from 23:00 to 00:00 crossing into the next day.

For each event, compute four outcomes separately: schedule match, baseline deviation, grant validity if required, and time quality. Then document reasons, explanatory context, and recommended actions.

### 11.2. Test cases to verify

| Test data | Expected outcome |
|---|---|
| Admin session at 10:00 matching shift and privilege | No off-hours reason from shift schedule |
| Admin session at 23:10 with matching change and grant | Retains baseline-deviation flag; records verified explanation |
| Session at same hour yet on a different resource | Prior change does not explain new scope |
| New session exactly at grant `end` timestamp | Falls outside `[start, end)` interval |
| Events before and after midnight within same window | Processed using full timestamps without inverting hour order |
| Event at 14:00 received at 02:00 next day | Behavior evaluated at 14:00; lag recorded separately |
| Timestamp without offset and no source timezone config | Insufficient basis to normalize; do not assume analyzer timezone |
| New account with only two historical sessions | Do not draw strong conclusions from sample-starved personal baseline |
| Backup job at 02:05, matching workload and scope | Matches service schedule despite off-hours timing |
| Interactive login with backup account at 02:05 | Valid schedule does not exempt access-type anomaly |
| Re-sent record with same event ID | Does not emit duplicate alert; event remains traceable |

If the system serves regions with daylight saving time, add cases for repeated or skipped hours. Verify handling aligns with published schedules rather than depending arbitrarily on the test runner's machine timezone.

### 11.3. Practice completion criteria

Learners must explain each outcome with concrete data, reproduce time conversions, and state missing information. An "undetermined due to missing reliable timestamp" result is right when data is insufficient; picking an arbitrary time zone to force a definitive conclusion is methodologically wrong.

## 12. Measuring effectiveness and avoiding common mistakes

Track alert volume, rate of alerts with sufficient context, handling time, and log source coverage. Among investigated alerts with clear outcomes, calculate the actionable alert rate as defined by operations. Separate undetermined cases; never treat them implicitly as true or false positives to polish metrics.

To assess detection capability, rely on known synthetic scenarios and confirmed incidents. Observing a dashboard with zero alerts does not prove good detection; collectors may have stopped sending data or sources may be unintegrated.

| Design mistake | Consequence | Fix |
|---|---|---|
| One business-hours schedule for all accounts | Noise for on-call teams and automated services | Segment by identity type, shifts, and job schedules |
| Using ingestion time as access time | False alerts when logs arrive late | Preserve and check event time; measure lag separately |
| Trusting any open change ticket | Overly broad exemptions | Match person, resource, task, and validity window |
| Taking history as proof of authorization | Normalizes unauthorized behavior | Separate baselines from entitlement and policy checks |
| Suppressing all alerts during maintenance | Misses signals outside change scope | Adjust only reasons tied to the verified window |
| Auto-locking on a single time signal | Disrupts legitimate operations | Use conditional responses proportional to evidence |
| Not versioning baselines | Cannot explain past decisions | Record versions and evidence at evaluation time |

## 13. Knowledge self-check

**Should someone who regularly works night shifts always trigger alerts for accessing at 02:00?** No. Compare against verified shifts and appropriate baselines. Privileges, resources, and actions must still be verified independently.

**Does a change from 23:00 to 00:00 legitimize a new session at 00:05?** No. Valid privileges must exist at session-open time; user history or an ended change does not automatically extend privileges.

**Can an event during a familiar hour be dangerous?** Yes. Abusers can operate during normal hours; time is only one monitoring dimension and never replaces least privilege, authentication, grant checks, or action monitoring.

**What is the most important information in an "unusual time" alert?** Reliable timestamps, actual identity, baseline or schedule compared against, active privileges, work scope, and evidence explaining the difference. Without these elements, alerts are hard to handle properly.

Atypical time detection has value when it formulates a concrete, verifiable investigative question. In PAM, outcomes must link timing to the operator, granted privileges, and actual work, so you can catch privilege abuse while supporting legitimate operations.
