# After-hours command detection

## 1. Objectives and scope in PAM

In Privileged Access Management (PAM), a command may be completely familiar yet still warrant review if it appears at an inappropriate time. For example, a service status check at 09:00 during a work shift differs from the same operation at 02:00 from an administrative session lacking a corresponding on-call schedule or change ticket.

After-hours command detection compares command execution time against an established activity schedule for the exact identity, resource, and work type. The result produces a signal for investigation or policy application. It does not by itself prove the command is malicious, the user violated rules, or the account was compromised.

This lesson places timing signals in PAM context: human identities and service accounts, least privilege, Just-In-Time (JIT) access, Just Enough Administration (JEA), privileged sessions, and audit evidence. The goal is identifying which commands genuinely occurred outside permitted timeframes, handling real-world operational schedules, and preserving sufficient context for responders to decide.

After this lesson, learners can:

- Distinguish command execution time from session start time and log ingestion time.
- Build schedules handling timezones, workdays, overnight shifts, holidays, and maintenance windows.
- Reconcile exceptions by exact identity, resource, action type, and approval duration.
- Design detection outputs carrying rationale, policy versions, and missing-data states.
- Organize alerts and responses by risk while retaining evidence of legitimate activity.

## 2. "After-hours" relative to which schedule?

### 2.1. There is no single schedule for every account

A rule "after 18:00 is anomalous" makes sense only after defining which timezone that hour belongs to and which activity group it applies to. An enterprise with engineers across multiple countries, night shifts, backup jobs, and automation accounts needs multiple distinct schedules.

| Subject | Appropriate reference schedule | Additional checks needed |
|---|---|---|
| Business-hours administrators | Schedule of operational role and assigned resource scope | PAM session, MFA, source device, work ticket |
| Incident on-call responders | Assigned on-call shift and authorized handling scope | Is actor the actual on-call person, does the incident exist |
| Service accounts | Workload schedule or continuous-operation specification | Host identity, execution source, command type, schedule changes |
| Deployment accounts | Approved release window | Change ID, environment, permitted tasks |
| Emergency accounts | Break-glass policy and triggered situation | Rationale, verifier, duration, heightened monitoring |

A service account operating 24/7 must not be assigned its owner's business-hours schedule. Even so, "permitted to run 24/7" does not mean every command from that account is valid. A new interactive connection or an action outside workload duties remains a separate signal to detect.

### 2.2. Separate three questions

A clear design answers three questions independently:

1. Does the command fall within the normal operational schedule?
2. If not, does a valid exception cover this exact command?
3. Whether inside or outside the schedule, does the command show other risk indicators?

For example, a command at 20:00 may lie outside normal hours yet be covered by a valid maintenance window. The output should keep both facts: `outside_baseline=true` and `approved_exception=true`. Do not turn that event into "business hours," as doing so erases the audit trail of after-hours activity.

Conversely, a command at 10:00 may fit the schedule yet still use overly broad privileges. Timing signals do not replace checking privileges, action types, or target resources.

## 3. Minimal data model

The detector needs sufficient data to join commands with sessions and policies. A command string and one time column are usually insufficient.

| Group | Illustrative fields | Meaning |
|---|---|---|
| Event identity | `event_id`, `source_id` | Distinguishes events and originating sources |
| Time | `event_time`, `ingested_at` | When command occurred and when log was received |
| Session link | `session_id`, `grant_id` | Joins to PAM session and JIT privilege grant |
| Identity | `actor_id`, `effective_account`, `actor_type` | Who acted, which account was used, human or workload |
| Resource | `resource_id`, `environment` | Target host, database, or service |
| Action | `command_category`, `execution_result` | Action category and observed outcome |
| Context | `change_id`, `incident_id`, `source_device` | Change, incident, source device |
| Quality | `timestamp_quality`, `capture_mode` | Timestamp reliability and command capture method |

`actor_id` and `effective_account` are not synonymous. An engineer named An might use a shared administrative account through PAM. Checking only the shared account's schedule leaves the system unaware who executed the command or whether that person was on shift.

An illustrative normalized event:

```json
{
  "event_id": "evt-demo-001",
  "source_id": "pam-gateway-demo",
  "event_time": "2026-11-23T11:15:00Z",
  "ingested_at": "2026-11-23T11:15:03Z",
  "session_id": "session-demo-18",
  "grant_id": "grant-demo-18",
  "actor_id": "user-an",
  "effective_account": "ops-shared",
  "actor_type": "HUMAN",
  "resource_id": "app-prod-01",
  "environment": "PRODUCTION",
  "command_category": "SERVICE_STATUS_READ",
  "execution_result": "SUCCESS",
  "change_id": null,
  "incident_id": null,
  "timestamp_quality": "TRUSTED"
}
```

If policy uses the `Asia/Ho_Chi_Minh` timezone, the execution time above corresponds to 18:15 in policy local time. `ingested_at` shows the log arrived three seconds late; it must never substitute for execution time.

`command_category` is a label supplied by normalization or action classification. Do not accept self-declared labels from untrusted senders as truth. When classification capability is lacking, retain an unknown state and allow investigators to view evidence per access permissions.

## 4. Normalizing time before applying rules

### 4.1. Use execution time of each command

Suppose a PAM session opens at 17:20, while normal hours end at 17:30. A command running at 17:40 is still after-hours even though the session opened during work hours.

Similarly, a session opened at 07:50 with a command executed at 08:40 may fall inside a schedule starting at 08:30. Session open time is supplemental context, not a proxy for every command inside the session.

If a source provides only login time or session end time, the system can evaluate only the session. Do not report having accurately identified after-hours commands without command-level timestamps.

### 4.2. Preserve absolute instants and policy timezones

Store execution time as an instant with absolute meaning, such as a UTC timestamp with a `Z` suffix. When evaluating schedules, convert that instant into the policy-specified timezone.

Never take the timezone from a user's terminal as the basis for access rights. An operator can change personal machine settings, whereas permitted schedules must come from managed policies.

A decision record should retain:

- Raw timestamp and normalized timestamp.
- Policy timezone.
- Local time used during comparison.
- Schedule ID and version.
- Rationale for selecting that schedule for the identity and resource.

Regional timezone names express policies in civil time. Fixed offsets like `+07:00` suffice to represent a single instant, yet cannot fully replace a regional calendar whose offset can shift seasonally or historically.

### 4.3. Overnight shifts and holidays

For a shift from 22:00 Friday to 02:00 Saturday, the portion after 00:00 falls on calendar Saturday yet still belongs to the shift starting Friday. Rules must specify how shifts are anchored; you cannot simply check "Friday and hour greater than 22."

One way to express this in local time:

```text
If start < end:
    in shift when event date is shift start date
    and start <= event time < end

If start > end:
    in shift if:
      - exact shift start date and event time >= start
      or
      - exact next date and event time < end

If start == end:
    ambiguous configuration; do not silently infer a 24-hour shift
```

For holidays, decide explicitly whether a holiday closes the entire civil day or cancels the entire shift whose start date falls on the holiday. The two rules can yield different outcomes for overnight shifts. Pick one per operational need, document it in policy, and include it in verification test cases.

An approved window expressed via two concrete instants is far less ambiguous than a descriptive string like "Friday night." Convert approval requests into explicit start and end instants before enforcement.

### 4.4. Daylight saving time, late logs, and skewed clocks

In regions observing daylight saving time (DST), a local hour may not exist or may occur twice. When an event has a trustworthy instant, converting to local time still identifies the exact instant. However, policy must clarify whether a repeated hour covers both occurrences or only one.

A schedule expressed in civil time might cover both occurrences of a repeated hour. If operational needs permit only one specific occurrence, express that window using instants or verified offsets.

For late-arriving logs, evaluate by `event_time` while attaching a latency flag. For timestamps lacking offsets or with unknown source timezones, do not assume the processing server's timezone.

If a source clock shows signs of skew or timestamps lie anomalously in the future, return an untrusted time-quality state. "Unable to evaluate" must be a visible outcome, never silently turned into "in-hours."

## 5. Representing policies and exceptions

An illustrative policy for an application operations team:

```yaml
policy_id: pam-app-operators-hours
version: 7
timezone: Asia/Ho_Chi_Minh
scope:
  actor_group: app-operators
  environment: PRODUCTION
baseline:
  weekdays:
    - MONDAY
    - TUESDAY
    - WEDNESDAY
    - THURSDAY
    - FRIDAY
  start_local: "08:30"
  end_local: "17:30"
  interval: START_INCLUSIVE_END_EXCLUSIVE
  holiday_calendar: vn-operations-calendar
exception_requirements:
  approval_required: true
  match_actor: true
  match_resource: true
  match_command_category: true
  require_active_at_event_time: true
```

This is an illustrative structure for the lesson, not the schema of a specific PAM product.

With interval `[08:30, 17:30)`, a command at exactly 08:30 belongs to the schedule; a command at exactly 17:30 is outside the schedule. Consistently using start-inclusive, end-exclusive intervals avoids adjacent windows both claiming a boundary timestamp.

A maintenance exception needs more specificity than merely carrying a ticket ID:

```yaml
exception_id: exception-demo-42
change_id: change-demo-42
actor_id: user-an
resource_id: app-prod-01
command_categories:
  - SERVICE_STATUS_READ
start_at: "2026-11-23T11:30:00Z"
end_at: "2026-11-23T12:30:00Z"
approval:
  state: APPROVED
  approved_by: approver-demo
  approved_at: "2026-11-23T10:00:00Z"
revoked_at: null
```

The exception above covers only the exact person, resource, and action group, from 18:30 until before 19:30 in the policy timezone. A command at 18:15 is not covered. Commands on other resources are also not covered.

Real systems must check authoritative approval sources, whether the approver satisfies separation-of-duties rules, and whether the exception was revoked. A user merely typing a `change_id` into a session is insufficient to prove execution rights.

When processing late logs or replaying data, clarify which question the policy is answering:

- "At command execution time, did the user hold a valid exception?" requires approval and revocation states as of that time.
- "If the same behavior happened now, would it be permitted?" uses current policy and is a separate simulation.

Do not mix the two results to produce audit conclusions. A post-event retroactive approval can serve as a handling note, yet does not alter the fact that no corresponding approval existed at execution time.

## 6. Detection flow from command to alert

```mermaid
flowchart TD
    A[Receive command event] --> B[Normalize identity, resource, time]
    B --> C{Sufficient reliable data?}
    C -->|No| D[UNKNOWN and missing-data reason]
    C -->|Yes| E[Select policy active at event time]
    E --> F{Inside normal schedule?}
    F -->|Yes| G[IN_BASELINE]
    F -->|No| H[Check scoped exceptions]
    H --> I{Valid exception?}
    I -->|Yes| J[OUTSIDE_BASELINE_APPROVED]
    I -->|No| K[OUTSIDE_BASELINE_UNAPPROVED]
    D --> L[Store evidence and assess risk]
    G --> L
    J --> L
    K --> L
    L --> M[Investigate or respond per policy]
```

### 6.1. Processing sequence

The first step validates timestamp, identity, and resource. If the actor cannot be identified or no matching schedule exists, return `UNKNOWN` with rationale.

Next, select the policy. One person may belong to multiple groups; if multiple policies match and conflict, apply a predefined precedence rule. Do not arbitrarily pick the first policy returned by a query.

Next, compare against the normal schedule and exceptions. Exceptions must match scope and be active at command time. Only after obtaining timing results should other signals be combined to set alert severity.

Finally, record a traceable evaluation. If schedules change later, old evaluations must still explain why the system reached its decision at processing time.

### 6.2. Deduplication and reprocessing

A source may resend the same command event. Deduplicate using stable IDs combined with source identifiers, not solely by command string and timestamp. Two identical commands within the same second can be two real executions.

If re-evaluating upon supplemental data or rule changes, preserve evaluation versions and links to original events. Avoid creating multiple independent alerts for the same event simply because the pipeline re-ran.

When commands arrive out of order, still use their occurrence time. Late detections must state latency and impact explicitly: a command occurring two hours ago does not mean the session is still open to be terminated.

## 7. Java example: schedule classification and scoped exceptions

The example below uses Java date/time types to illustrate a daytime office schedule and an exception verified by a trusted system. The example does not connect to PAM, execute commands, or self-grant privileges.

Scope is intentionally limited to `start < end` schedules, one normalized identity, one resource, and one command type. Overnight shifts, approval history, policy selection, and risk assessment must be handled in corresponding components in real systems.

```java
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

public class AfterHoursCommandDemo {

    enum ScheduleResult {
        IN_BASELINE,
        OUTSIDE_BASELINE_APPROVED,
        OUTSIDE_BASELINE_UNAPPROVED,
        UNKNOWN
    }

    record CommandEvent(
            String actorId,
            String resourceId,
            String commandCategory,
            Instant executedAt,
            boolean timestampTrusted) {
    }

    record DayCalendar(
            ZoneId zone,
            Set<DayOfWeek> workdays,
            LocalTime start,
            LocalTime end,
            Set<LocalDate> holidays) {

        DayCalendar {
            if (zone == null || workdays == null || start == null
                    || end == null || holidays == null) {
                throw new IllegalArgumentException("Missing calendar field");
            }
            if (!start.isBefore(end)) {
                throw new IllegalArgumentException(
                        "This example supports daytime windows only");
            }
            workdays = Set.copyOf(workdays);
            holidays = Set.copyOf(holidays);
        }

        boolean includes(Instant instant) {
            ZonedDateTime local = instant.atZone(zone);
            LocalTime time = local.toLocalTime();

            return workdays.contains(local.getDayOfWeek())
                    && !holidays.contains(local.toLocalDate())
                    && !time.isBefore(start)
                    && time.isBefore(end);
        }
    }

    // Input to this record must come from trusted approval resolution.
    // "approvedAtEventTime" includes approval/revocation history checks.
    record ApprovedWindow(
            String exceptionId,
            String actorId,
            String resourceId,
            Set<String> categories,
            Instant start,
            Instant end,
            boolean approvedAtEventTime) {

        ApprovedWindow {
            if (exceptionId == null || actorId == null || resourceId == null
                    || categories == null || start == null || end == null) {
                throw new IllegalArgumentException("Missing exception field");
            }
            if (!start.isBefore(end)) {
                throw new IllegalArgumentException("Invalid exception window");
            }
            categories = Set.copyOf(categories);
        }

        boolean covers(CommandEvent event) {
            return approvedAtEventTime
                    && actorId.equals(event.actorId())
                    && resourceId.equals(event.resourceId())
                    && categories.contains(event.commandCategory())
                    && !event.executedAt().isBefore(start)
                    && event.executedAt().isBefore(end);
        }
    }

    static ScheduleResult evaluate(
            CommandEvent event,
            DayCalendar calendar,
            List<ApprovedWindow> resolvedExceptions) {

        if (event == null || calendar == null || resolvedExceptions == null
                || event.executedAt() == null || !event.timestampTrusted()
                || event.actorId() == null || event.actorId().isBlank()
                || event.resourceId() == null || event.resourceId().isBlank()
                || event.commandCategory() == null
                || event.commandCategory().isBlank()) {
            return ScheduleResult.UNKNOWN;
        }

        if (calendar.includes(event.executedAt())) {
            return ScheduleResult.IN_BASELINE;
        }

        boolean approved = resolvedExceptions.stream()
                .anyMatch(window -> window.covers(event));

        return approved
                ? ScheduleResult.OUTSIDE_BASELINE_APPROVED
                : ScheduleResult.OUTSIDE_BASELINE_UNAPPROVED;
    }

    public static void main(String[] args) {
        DayCalendar calendar = new DayCalendar(
                ZoneId.of("Asia/Ho_Chi_Minh"),
                EnumSet.range(DayOfWeek.MONDAY, DayOfWeek.FRIDAY),
                LocalTime.of(8, 30),
                LocalTime.of(17, 30),
                Set.of());

        ApprovedWindow maintenance = new ApprovedWindow(
                "exception-demo-42",
                "user-an",
                "app-prod-01",
                Set.of("SERVICE_STATUS_READ"),
                Instant.parse("2026-11-23T11:30:00Z"),
                Instant.parse("2026-11-23T12:30:00Z"),
                true);

        CommandEvent duringWork = new CommandEvent(
                "user-an", "app-prod-01", "SERVICE_STATUS_READ",
                Instant.parse("2026-11-23T02:00:00Z"), true);

        CommandEvent beforeMaintenance = new CommandEvent(
                "user-an", "app-prod-01", "SERVICE_STATUS_READ",
                Instant.parse("2026-11-23T11:15:00Z"), true);

        CommandEvent duringMaintenance = new CommandEvent(
                "user-an", "app-prod-01", "SERVICE_STATUS_READ",
                Instant.parse("2026-11-23T11:45:00Z"), true);

        CommandEvent differentResource = new CommandEvent(
                "user-an", "db-prod-02", "SERVICE_STATUS_READ",
                Instant.parse("2026-11-23T11:45:00Z"), true);

        List<ApprovedWindow> exceptions = List.of(maintenance);
        System.out.println(evaluate(duringWork, calendar, exceptions));
        System.out.println(evaluate(beforeMaintenance, calendar, exceptions));
        System.out.println(evaluate(duringMaintenance, calendar, exceptions));
        System.out.println(evaluate(differentResource, calendar, exceptions));
    }
}
```

Expected output:

```text
IN_BASELINE
OUTSIDE_BASELINE_UNAPPROVED
OUTSIDE_BASELINE_APPROVED
OUTSIDE_BASELINE_UNAPPROVED
```

In the third case, the command occurs at 18:45, outside office hours yet inside a properly scoped exception. The fourth case keeps the same time and actor, changing only the resource; the exception no longer covers it.

`approvedAtEventTime` is not user-entered data. The exception resolution component must determine it from trusted approval sources and historical states. If that source is unreachable, represent "unable to verify exception" in the actual result model; never default an empty exception list to proof that no approval ever existed.

Likewise, `IN_BASELINE` speaks only to schedule. The example does not verify JIT grants, session validity, access rights, or command sensitivity. Those checks must still run independently.

## 8. From timing signals to priority level

After-hours is typically a factor elevating attention. Priority also depends on environment, action type, access source, and alignment with duties.

| Illustrative scenario | Timing outcome | Handling direction |
|---|---|---|
| Status read during scoped maintenance window | Out of schedule, has exception | Retain evidence and continue other checks |
| Status read out of schedule, no work context yet | Out of schedule, no verified exception | Request responder verify identity and purpose |
| Sensitive privilege change out of schedule, expired grant | Out of schedule plus privilege violation | High priority per response policy |
| Workload running per registered automation schedule | Within workload schedule | Evaluate behavior and host identity normally |
| Untrusted timestamp on critical resource | Unable to evaluate schedule | Investigate log quality alongside available signals |
| Validly activated break-glass | Per emergency policy | Heightened monitoring and separate post-audit |

Concrete priority levels are defined by the organization; this table is not a universal threshold set for every system.

Composite scores can order investigations, yet component reasons must be preserved. A single number poorly explains why two commands are handled differently.

Example:

```text
reason_codes:
  - OUTSIDE_BASELINE
  - NO_SCOPED_EXCEPTION_CONFIRMED
  - PRODUCTION_RESOURCE
  - JIT_GRANT_EXPIRED
```

`NO_SCOPED_EXCEPTION_CONFIRMED` is appropriate only after thoroughly checking trusted exception sources. If the source errors out, use a distinct code such as `EXCEPTION_LOOKUP_UNAVAILABLE` so responders do not mistake infrastructure errors for user violations.

Do not downgrade the risk of a sensitive action to low merely because a maintenance schedule exists. Time exceptions do not replace authorization to execute that command.

## 9. Response within a PAM system

### 9.1. Information needed inside an alert

A useful alert helps responders immediately grasp what happened and verify evidence:

```yaml
alert_type: PAM_COMMAND_OUTSIDE_BASELINE
event_id: evt-demo-001
session_id: session-demo-18
actor_id: user-an
effective_account: ops-shared
resource_id: app-prod-01
event_time: "2026-11-23T11:15:00Z"
policy_timezone: Asia/Ho_Chi_Minh
local_event_time: "2026-11-23T18:15:00+07:00"
baseline_description: "Monday–Friday, [08:30, 17:30)"
policy_id: pam-app-operators-hours
policy_version: 7
schedule_result: OUTSIDE_BASELINE_UNAPPROVED
reason_codes:
  - OUTSIDE_BASELINE
  - NO_SCOPED_EXCEPTION_CONFIRMED
evidence_reference: evidence-demo-001
```

This content is illustrative data. In deployment, evidence links must be access-controlled; alerts over general channels should not contain credentials, tokens, or full parameters that could carry sensitive data.

### 9.2. Choosing responses by authority and observability

You can start with logging and alerting, then gradually raise automation as schedules and exceptions prove reliable. Actions such as requiring step-up verification, revoking grants, or terminating sessions must follow approved response policies.

Distinguish post-execution detection from pre-execution control:

- Command logs sent after a command runs support only detection and subsequent response. Alerts cannot undo actions that already occurred.
- Blocking before execution requires an appropriate enforcement point on the action execution path and timely data to decide.
- Revoking privileges in a vault/provisioning store may not end an active session or valid token. You must know target-resource mechanisms and verify actual outcomes.

An after-hours read-only command should not always trigger immediate session termination. For sensitive actions, unattributed sessions, or signs of takeover, policy may require stronger responses.

For service accounts, abrupt termination can disrupt workloads. Choose responses suited to identity type, risk level, and established operational procedures.

### 9.3. Investigation sequence

Responders should join the event to the PAM session, confirm the actor, and reconcile on-call or change schedules at event time. Next, verify grants, command scope, resources, and relevant preceding/following events.

When confirming legitimate activity, document rationale and why the system did not recognize an exception. When confirming a violation, document response actions and verification outcomes.

Do not use alert-closure outcomes to permanently auto-expand schedules. One accepted late work session does not mean all future commands at the same hour are permitted.

## 10. Limiting noise without losing signals

### 10.1. Narrow, time-bounded exceptions

Prefer exceptions scoped to one identity, one resource set, and one action set. Avoid configuring "ignore all admin group activity after hours," as that removes the exact signal needing observation.

Exceptions need an accountable owner, expiration time, and rationale. Upon expiration, validity ends automatically per policy. If work recurs frequently, consider modifying official schedules via change management rather than extending exceptions indefinitely.

### 10.2. Behavioral history is only a reference

If someone frequently runs commands at 23:00, that is evidence of habit, not automatic proof of authorization.

History can inform schedule reviews or measure deviation relative to the user themselves. However, separate approved schedules from statistical baselines. Unauthorized behavior must not gradually become valid simply through repetition.

### 10.3. Group alerts while preserving individual commands

A session with hundreds of after-hours commands can generate excessive notifications. Group by session, identity, resource, and appropriate time interval to reduce notification volume.

Grouping alerts does not mean deleting evidence. Keep start/end timestamps, event counts, action categories, and links to individual commands. A new sensitive action inside the group must be able to elevate priority even if the group was notified earlier.

Grouping intervals are also not permitted windows. They are solely an operational presentation technique.

## 11. Edge-case test scenarios to anticipate

The table below uses the `Asia/Ho_Chi_Minh` office schedule, Monday through Friday, `[08:30, 17:30)`, unless noted otherwise.

| Scenario | Expected outcome | What to preserve |
|---|---|---|
| Monday command at 08:29:59 | Out of schedule | Do not round up to 08:30 |
| Monday command at exact 08:30:00 | In schedule | Inclusive interval start |
| Monday command at exact 17:30:00 | Out of schedule | Exclusive interval end |
| Session opened 17:20, command ran 17:40 | Out of schedule | Use command time |
| Command at 16:00, log arrived 20:00 same day | In schedule, lagged | Retain both event time and ingestion time |
| Command on a configured holiday | Outside normal schedule | Use exact holiday-calendar version |
| Command 18:45, scoped exception 18:30–19:30 | Out of schedule, has exception | Do not flip to in-baseline |
| Same time, resource outside exception | Out of schedule, uncovered by exception | Verify resource ID |
| Command at exact exception end time | No longer covered by exception | Exclusive interval end |
| Timestamp missing offset and source lacks timezone | Unable to evaluate | Do not guess timezone |
| Approval source unreachable | Exception not yet verified | Do not definitively conclude approval absent |
| Two sources resend same event ID from same origin | One event, deduplicated | Do not multiply real command counts |
| Workload account runs on its own schedule | Use workload schedule | Do not use owner's business-hours schedule |
| Shift 22:00–02:00, command 01:00 next day | Inside shift tail, if schedule permits | Shift anchor and holiday rule |
| Repeated local hour due to DST transition | Per published rule | Retain event instant and offset |

If schedules are missing or conflicting, outputs must state the reason. After-hours cannot be evaluated accurately without establishing the permitted schedule.

## 12. Evidence and effectiveness measurement

For auditing and incident response, preserve linkage among raw commands, normalized data, and decisions. Key details include timestamps, identity, effective account, session, grant, resource, command outcome, policy, and exception state used.

When full commands must be stored, enforce access controls because parameters can carry sensitive data. Redacted versions can be used for alerts while protected evidence serves investigations. Redaction must be logged; never silently replace raw evidence and claim the two versions are identical.

Metrics should surface both detection effectiveness and data quality:

| Metric | Interpretation |
|---|---|
| Schedule-evaluable command rate | Commands with deterministic outcome divided by total in-scope commands |
| `UNKNOWN` rate by reason | Pinpoints missing timestamps, schedules, identities, or exception sources |
| Detection latency | Interval from trusted event time to detection generation |
| Confirmed-violation alert rate | Requires investigation outcomes, not inferred from initial priority |
| Expired exceptions still in use | Indicates synchronization errors or duration-enforcement bugs |
| Business-valid alerts lacking context | Helps improve on-call and change-management integrations |

Do not measure only declining alert counts. Fewer alerts due to dropped logs or overly broad exceptions is a bad outcome even if dashboards look quieter.

When computing latency, separate events with untrusted source clocks. Negative or huge values may reflect timestamp bugs rather than true detector speed.

## 13. Applied exercise

An application operations team works Monday through Friday from 08:30 to before 17:30 `Asia/Ho_Chi_Minh`. User `user-an` holds a status-read exception on `app-prod-01` from 18:30 to before 19:30 on 2026-11-23. The approval source is verified and unrevoked during that interval.

Review these events:

| Event | Local time | Resource and context |
|---|---|---|
| A | 17:29 | Status read on `app-prod-01` |
| B | 17:40 | Same session opened at 17:00, status read on `app-prod-01` |
| C | 18:45 | Status read on `app-prod-01` |
| D | 18:45 | Status read on `db-prod-02` |
| E | 19:30 | Status read on `app-prod-01` |
| F | Unknown | Log has only a time string without offset; source timezone unknown |

Classify timing outcomes, state reasons, and propose information to include in alerts.

Explanation guide:

- A is within baseline; privilege and behavioral checks still apply.
- B is outside baseline because command time 17:40 is evaluated, not session open time alone.
- C is outside baseline yet covered by the scoped exception.
- D is outside baseline and the exception does not cover this resource.
- E is outside baseline and sits right at interval end, so the exception has expired.
- F requires `UNKNOWN` with reason missing time context; insufficient data to conclude in-hours or after-hours.

If another event is added at 18:45 with an action type different from status reading, verify the exception's action scope. Matching person, host, and hour alone is insufficient for coverage.

## 14. Key takeaways

After-hours command detection starts from permitted schedules, not from one fixed hour applied universally to everyone. Schedules must bind to identity, resource, timezone, and work type.

Evaluate each command by its reliable execution time. Keep outside-baseline outcomes, verified exceptions, and other risk indicators separate. When data is insufficient, return an undetermined state with rationale.

In PAM, this signal becomes effective only when joined with sessions, JIT grants, operation scope, on-call or change schedules, and evidence. A good result is an explainable, investigable decision paired with a response proportional to the action's risk.
