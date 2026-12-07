# Downtime, Maintenance Windows, and Mute Scope

A database upgrade may cause an application to return errors for a few minutes even when the operations team prepared ahead. If every monitor sends notifications like an unexpected incident, on-call responders receive many known alerts. However, muting too broadly can let a payment error in another region slip by in silence.

In Datadog, designing a downtime starts from the question: **during which time window, which alerts are expected, and who is responsible for watching that impact?** This lesson belongs to notification routing: deciding which notifications are temporarily paused is part of delivering signals to the right people at the right time.

After this lesson, you will be able to:

- Distinguish downtime, maintenance windows, and mute actions.
- Select specific monitors and alert groups to target.
- Schedule one-time or recurring windows with explicit timezones.
- Anticipate notifications at start, end, and recovery.
- Verify the system and alerting capability after maintenance using evidence.

Service names, tags, metrics, monitor IDs, schedules, and change request IDs in this lesson are self-constructed examples. Illustrative configurations must be replaced with data from the practice environment.

## 1. Identify Exactly What Is Being Temporarily Paused

### 1.1. A maintenance window is an operational agreement

A maintenance window is the timeframe when a team plans to execute a change: OS patching, instance replacement, application version upgrade, or database role failover. This window describes the work and expected impact.

Example:

> From 22:00 to 22:45 Vietnam time, the Checkout team upgrades the database serving `checkout-api` in region `ap-southeast-1`. Some requests may be slow or fail during cutover. The on-call team monitors dashboards and has a rollback plan.

A maintenance window can include multiple steps: preparation, traffic shifting, change execution, verification, and recovery. Not every step needs muting, and not every monitor on the service should be muted.

### 1.2. Downtime is a configuration affecting notifications

Downtime suppresses notifications for what falls inside its scope; monitors continue evaluating and transitioning states. Muting does not make error conditions disappear. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

This creates two independent questions:

| Question | Evidence to inspect |
| --- | --- |
| Is the service actually failing or slow? | Metrics, logs, traces, test results, and monitor state |
| Is the operations team notified automatically? | Active downtime, mute scope, and notification settings |

In the example, the application may be returning real errors during the upgrade. Downtime merely reflects the decision that the team already knows this impact and is watching directly.

### 1.3. Muting is an action requiring a reason and expiration

When saying "muted the system," explicitly state the target:

- Mute a specific monitor.
- Mute one group of a multi-group monitor.
- Mute a set of monitors selected by monitor tags.
- Mute until a defined timestamp or on a defined recurring schedule.

Saying "system muted" is insufficient for handoff. The next shift needs to know which scope is silent and who will check when the window ends.

A useful maintenance record can be written as:

```text
Change: CHG-DEMO-042
Service: checkout-api
Environment: prod
Region: ap-southeast-1
Work: upgrade database serving checkout
Window: 22:00–22:45 Asia/Ho_Chi_Minh
Expected symptom: elevated latency and connection errors during cutover
Mute intent: only expected technical alerts for the scope above
Owner: Checkout team, on-call engineer for the change
Validation: test API succeeds, traffic returns, no remaining connection errors
Rollback decision: evaluate at 22:25 if errors exceed expected duration
```

This is a human record template, not a Datadog configuration schema.

## 2. Design Scope in Two Layers

### 2.1. Monitor selection layer and group selection layer

Datadog applies monitor selection first, then filters by group scope. Monitor tags are metadata attached to monitors; they are independent of data tags. Multiple monitor tags selected together use an `AND` relationship. [Scoping Downtime](https://docs.datadoghq.com/monitors/guide/scoping_downtimes/).

This decision can be modeled as:

```text
Intended mute scope
    = selected monitors
      intersected with matching alert groups
      while the downtime is active
```

This model is for planning. When acting for real, you must also confirm permissions to mute and the executing account's preview results.

```mermaid
flowchart TD
    A[Monitor list] --> B[Select specific monitors or monitor tags]
    B --> C[Monitors belonging to the maintenance]
    C --> D[Filter group scope]
    D --> E[Groups whose notifications are paused]
    F[Schedule and timezone] --> E
    G[Permissions of downtime creator] --> E
```

Getting only the first layer right can mute non-maintenance regions. Thinking only about the second layer while picking the wrong monitor tags can miss monitors that needed muting.

### 2.2. Sample scenario with four monitors

Suppose the system has these monitors:

| Illustrative monitor | Monitor tags | Grouping in example |
| --- | --- | --- |
| M1: Checkout latency | `team:checkout`, `maintenance:db-upgrade` | `service,region` |
| M2: Database connection errors | `team:checkout`, `maintenance:db-upgrade` | `service,region` |
| M3: Payment processing errors | `team:payments` | `service,region` |
| M4: End-to-end purchase flow check | `team:checkout`, `coverage:customer-journey` | Per test design |

In the exercise, the team wants to mute M1 and M2 in `ap-southeast-1`. M3 must keep alerting capability. M4 is kept as a signal watching for unexpected impact across the whole purchase flow.

A sensible selection for this scenario is:

```text
Monitor selector:
  team:checkout
  maintenance:db-upgrade

Group scope:
  service:checkout-api AND region:ap-southeast-1
```

The two monitor tags in the example are attached directly to M1 and M2. The `region` tag in group scope is matched against the groups the monitor actually evaluates. You cannot conclude coverage solely because a host in that region carries the tag.

### 2.3. Expected scope reconciliation table

| Hypothetical monitor / group | Desired outcome | Design rationale |
| --- | --- | --- |
| M1, `checkout-api`, `ap-southeast-1` | Mute | Expected latency during upgrade |
| M2, `checkout-api`, `ap-southeast-1` | Mute | Connection errors already monitored directly |
| M1, `checkout-api`, `eu-west-1` | Keep notifications | This region is not under maintenance |
| M3, `payment-api`, `ap-southeast-1` | Keep notifications | Another service must remain protected |
| M4, end-to-end purchase flow | Keep notifications per plan | Need visibility into impact exceeding expectations |

This table is the team's own acceptance criteria. When preview differs from the table, explain the discrepancy before starting the change.

### 2.4. Grouping determines controllable granularity

Suppose M1 tracks a practice metric:

```text
avg(last_5m):avg:lab.checkout.latency_ms{env:prod} by {service,region} > 800
```

In this example, each `service,region` pair can be handled separately. The `lab.checkout.latency_ms` metric is self-defined, not a built-in Datadog metric.

If a monitor computes only a single combined value across all regions, maintenance can shift that combined value. Then a requirement to "mute just one region" must be reviewed alongside how the monitor aggregates data. Do not treat a group scope string as a way to invent groups the monitor does not yet have.

How to handle a misaligned design:

1. Identify what the monitor is alerting on.
2. Check actual groups and present tags.
3. Decide whether muting the whole monitor during this window is acceptable.
4. If long-term separation is needed, plan a separate monitor configuration change.
5. Keep an independent signal to detect unexpected impact during maintenance.

Adjusting a monitor is a monitoring design decision needing clear justification; do not rush edits solely to make a downtime preview look right.

## 3. Write Group Scopes Clear Enough to Verify

### 3.1. Common scope patterns

In group scopes, Datadog supports `AND`, `OR` value sets on the same key, `*` wildcards, and syntax-compliant exclusions. `OR` across two different keys requires splitting into separate downtimes. [Scoping Downtime](https://docs.datadoghq.com/monitors/guide/scoping_downtimes/).

| Illustrative group scope | Intent in exercise |
| --- | --- |
| `service:checkout-api AND region:ap-southeast-1` | One service in one region |
| `env:(dev OR staging)` | Two non-production environments |
| `host:checkout-worker-*` | Hosts matching an agreed prefix |
| `env:* -env:prod` | Has environment tag, while excluding production |
| `*` | All groups belonging to the selected monitor set |

Do not use `*` simply because tags have not been identified yet. An asterisk represents a decision to broaden scope, which must be justified by a list of intended targets.

For instance, `host:checkout-worker-*` may fit replacing all Checkout workers. Yet if the team replaces only one worker, that scope is wider than the work. Picking the specific host helps reviewers understand the true impact.

### 3.2. When to split into multiple downtimes

The following requirement has two fundamentally different branches:

```text
Mute groups service:checkout-api
OR groups host:legacy-db-01
```

Instead of trying to craft a hard-to-verify expression, create two downtimes with the same change ID:

- Downtime A for Checkout monitors and groups.
- Downtime B for related database monitors and host.

Splitting also lets the database downtime end earlier if the database recovers before the application. Each downtime should carry the same owner details and maintenance record reference for easy cross-checking.

### 3.3. Avoid unsupported inferences

A monitor tagged `team:checkout` does not prove all its groups belong to Checkout. Likewise, a service whose data contains `env:prod` does not prove the monitor carries an `env:prod` monitor tag.

Keep three lines distinct in records:

```text
Monitor tags: used to select monitor objects.
Query/filter: defines which data is evaluated.
Alert groups: defines which targets receive alert states.
```

During maintenance, these lines may share key names yet perform different roles.

## 4. Schedule According to Real Work Timing

### 4.1. Start and end must serve the change plan

A 22:00–22:45 window does not mean muting from morning "just to be sure not to forget." Conversely, if the change includes traffic draining that causes errors at 21:55, starting the mute at 22:00 may miss expected impact.

Sample allocation for the Checkout scenario:

| Vietnam time | Expected activity | Operational decision |
| --- | --- | --- |
| 21:50 | Capture baseline state, verify owner and scope | Have not begun impactful steps yet |
| 22:00 | Begin cutover | Downtime starts on schedule |
| 22:05–22:20 | Upgrade and restart components | Monitor errors, latency, connections |
| 22:25 | Go/no-go rollback checkpoint | Do not wait until window end to decide |
| 22:30–22:40 | Verify traffic and business flows | Gather recovery evidence |
| 22:45 | End window | Confirm alerting capability and hand off |

This is an example division of responsibilities. Durations must match the deployment characteristics and recovery behavior of the specific system.

### 4.2. Distinguish display timezone from scheduling time

In API v2, one-time schedules use UTC timestamps with zero offset. Recurring schedules use `schedule.timezone` and `start` without UTC offset; `display_timezone` is the display timezone. [Schedule a downtime](https://docs.datadoghq.com/api/latest/downtimes/schedule-a-downtime.md).

Conversion example for Vietnam:

```text
22:00 Asia/Ho_Chi_Minh  <=> 15:00Z same day
22:45 Asia/Ho_Chi_Minh  <=> 15:45Z same day
```

When handing off across countries, write both the timezone name and the UTC timestamp. A line stating only "10 PM" is easily misread as the reader's local time.

For schedules in regions with daylight saving transitions, inspect occurrences around DST change dates. Do not convert once to UTC and assume local hours stay identical year-round.

### 4.3. Recurring schedules need a stable work scope

Recurring downtimes fit when both the work and scope truly recur: for instance, a staging data cleanup job on Sunday nights. `RRULE` describes recurrence cadence; start time and duration are declared separately. [Downtime Examples](https://docs.datadoghq.com/monitors/downtimes/examples/).

Example schedule design for staging:

```json
{
  "timezone": "Asia/Ho_Chi_Minh",
  "recurrences": [
    {
      "start": "2027-01-03T22:00",
      "duration": "45m",
      "rrule": "FREQ=WEEKLY;BYDAY=SU;COUNT=4"
    }
  ]
}
```

This is only the `schedule` portion of an illustrative config. Check the occurrences displayed by the UI rather than reading only the RRULE string.

Four maintenance runs can be a better choice than an indefinite schedule while a team tests a new process. After four runs, the owner reviews the impact before renewing.

Muting outside business hours is a separate operational policy. If a service still serves customers overnight, owners being off work does not turn after-hours errors into ignorable errors.

## 5. Understand Exactly What Happens When the Window Ends

### 5.1. Scheduled expiration and manual cancellation behave differently

By default, a downtime expiring while a monitor is still ALERT, WARNING, or NO DATA triggers a new notification; manual cancellation by default does not emit that immediate notification. End options can alter this behavior. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

In the maintenance record, decide upfront:

```text
If the window ends while the monitor is still failing:
  The on-call team must receive a signal to continue handling.

If work finishes early and downtime is canceled:
  Whoever ends it must verify status and hand off directly.
```

Do not use "canceled mute" as proof that a notification was sent.

### 5.2. Recovery can occur while downtime is active

For an alert that started before downtime, the first recovery during downtime is still sent by default. The `mute_first_recovery_notification` option can suppress that notification. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

This matters when external systems rely on recovery to close open items. Teams should check the closure mechanism of their integrations before choosing to mute recovery.

Self-constructed example:

```text
21:50  Monitor fires ALERT, on-call responder receives notification.
22:00  Downtime begins to perform repair.
22:15  Error condition disappears, monitor transitions to OK.
22:45  Downtime ends.
```

Here, the responder must understand the 22:15 recovery is a monitor evaluation result. They still need to verify completion criteria for the change, such as business queries and traffic returning.

### 5.3. After unmuting, future notifications still need consideration

Expiration or cancellation of downtime allows configured recovery and renotify messages to resume. Forcing status to resolved does not fix source data; groups can return to failing states. [Prevent alerts from Monitors that were in downtime](https://docs.datadoghq.com/monitors/guide/prevent-alerts-from-monitors-that-were-in-downtime/).

Thus, closing procedures should verify data instead of trying to make monitors look green:

- Do metrics have fresh post-change data points?
- Have request counts returned to meaningful levels?
- Do logs still show connection errors or timeouts?
- Does a test transaction trace pass through the right dependencies?
- If a group previously lost data, has the cause of missing data been resolved?

If data still shows errors, make a decision to continue investigating or roll back. A monitor remaining ALERT after maintenance is actionable information, not an obstacle to hide.

### 5.4. Build an expectation table before maintenance

The following table is a test script for the example; final delivery outcomes also depend on downtime options and monitor settings:

| Scenario | What to observe | Executor decision |
| --- | --- | --- |
| OK before window, error occurs inside window | State changes yet scoped notifications are muted | Track impact vs. plan |
| Error persists past expiration | Expiration notification behavior | Hand over handling responsibility |
| Error existed before window then recovers | First recovery and recovery mute setting | Check closure integration |
| Ended early via manual cancel | Current state and cancel notification option | Direct handoff if needed |
| An out-of-scope group fails | Notification capability of control group | Treat as unexpected incident |

An expectation table helps distinguish "received no message as planned" from "received no message due to misconfiguration."

## 6. Create Downtime via UI from Prepared Records

### 6.1. Prepare target lists before opening the form

For the Checkout scenario, prepare:

```text
Must mute:
  M1 / checkout-api / ap-southeast-1
  M2 / checkout-api / ap-southeast-1

Must keep notifying:
  M1 / checkout-api / eu-west-1
  M3 / payment-api / ap-southeast-1
  M4 / end-to-end purchase flow check

Timeframe:
  22:00–22:45 Asia/Ho_Chi_Minh

Owner and evidence:
  CHG-DEMO-042
  Checkout dashboard
  logs and traces of test transaction
```

The control list is just as important as the mute list. If everything goes silent, you need evidence proving the silence matched the right scope.

### 6.2. Fill out the form and inspect the preview

A practice workflow can proceed as follows:

1. Open the Downtimes management page and choose create schedule.
2. Select specific monitors or prepared monitor tags.
3. Enter the group scope matching the change.
4. Use **Preview affected monitors** and cross-check the target list.
5. Set schedule, start time, end time, and timezone.
6. Write a message including owner, reason, scope, and change ID.
7. Check recovery and end-notification options.
8. Review overall settings before saving in an authorized practice environment.

Previews may be scoped by mute permissions. Monitors created or edited later to match the scope can join an already scheduled downtime. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Consequently, a schedule created days ahead of deployment needs re-checking near start time. The deployment might add monitors or alter tags, changing the matching target set from when it was scheduled.

When only one monitor is affected, selecting that monitor directly is usually easiest to verify. When many monitors follow a stable tag convention, selecting by monitor tags helps manage the set. This is a situational design choice; there is no rule that every downtime must use the same selector type.

### 6.3. Write messages sufficient for handoff

```markdown
Checkout database maintenance — CHG-DEMO-042

Scope: checkout-api / prod / ap-southeast-1.
Window: 22:00–22:45 Asia/Ho_Chi_Minh.
Expected impact: elevated latency and connection errors during cutover.
Owner: Checkout team on-call engineer.
Rollback checkpoint: 22:25.
Completion checks: business API succeeds, traffic returns,
no new connection errors, and monitors evaluate on fresh data.
References: change ticket, dashboard, and runbook links for practice environment.
```

A downtime message should explain the alert pause. Detailed error-handling runbooks can be linked appropriately.

Datadog supports downtime lifecycle notifications to configured destinations. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/). Therefore, a test creation can generate real notifications; in exercises, use appropriate test destinations and send only when participants know the intent.

### 6.4. Do not generalize from a single mute button

After acting on a monitor page, check related downtimes instead of looking only at an icon. Clicking unmute on a monitor does not delete existing downtime schedules. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

For instance, you may have ended a short manual mute you created, while a weekly maintenance schedule remains active. When needing to end a specific suppression, identify the exact downtime and its schedule.

## 7. Read API Configurations Without Missing Scope

### 7.1. One-time payload for one monitor

The payload below illustrates a future window from 22:00 to 22:45 Vietnam time. `123456789` is a hypothetical ID, not to be used as a real ID.

```json
{
  "data": {
    "type": "downtime",
    "attributes": {
      "monitor_identifier": {
        "monitor_id": 123456789
      },
      "scope": "service:checkout-api AND region:ap-southeast-1",
      "display_timezone": "Asia/Ho_Chi_Minh",
      "schedule": {
        "start": "2027-01-17T15:00:00Z",
        "end": "2027-01-17T15:45:00Z"
      },
      "message": "CHG-DEMO-042: upgrade Checkout DB; owner Checkout team; verify recovery before ending.",
      "mute_first_recovery_notification": false,
      "notify_end_types": [
        "expired"
      ],
      "notify_end_states": [
        "alert",
        "warn",
        "no data"
      ]
    }
  }
}
```

Here, end notifications are explicitly declared. Do not read `notify_end_states` as monitor evaluation thresholds: it selects which states trigger end-of-downtime notification behavior.

Key parts for readers to cross-check:

| Part | Question when reading payload |
| --- | --- |
| `monitor_identifier` | Which monitor belongs to the change? |
| `scope` | Which monitor groups should be muted? |
| `schedule` | Are start and end clearly defined? |
| `display_timezone` | In which timezone do operators see the schedule? |
| `message` | Can the owner and change record be located? |
| `notify_end_types`, `notify_end_states` | What notifications are expected when the window ends? |

Schemas and optional fields live in [Schedule a downtime](https://docs.datadoghq.com/api/latest/downtimes/schedule-a-downtime.md). This lesson shows the payload only to learn reading and design; it does not execute requests to create downtimes.

### 7.2. When selecting a monitor set by tags

Replace the monitor identifier with:

```json
{
  "monitor_tags": [
    "team:checkout",
    "maintenance:db-upgrade"
  ]
}
```

Compare this with the M1–M4 table earlier. The question to answer is not "is the JSON valid?" but "which monitors currently hold both of these tags?"

Automated deployment also needs the same records and verification criteria as manual actions. API success creating a downtime does not prove the monitor set matches the maintenance.

### 7.3. Look up downtime by ID to reconcile

API v2 provides operations to list, read, update, cancel downtimes, and view downtimes matching a monitor. [Downtimes API](https://docs.datadoghq.com/api/latest/downtimes/).

Read-only lookup example, with host and ID to be replaced per practice account:

```bash
curl --request GET \
  "https://<DATADOG_API_HOST>/api/v2/downtime/<DOWNTIME_ID>" \
  --header "DD-API-KEY: $DD_API_KEY" \
  --header "DD-APPLICATION-KEY: $DD_APP_KEY"
```

Read the response to verify selector, scope, schedule, and message. When using automation, save the downtime ID into the change record so ending operations target the exact object.

Use the API hostname matching your Datadog site. Do not paste the web app hostname into the URL assuming it is also the API hostname.

There is no need to create another downtime to inspect an existing one. Start with existing details, creator, and schedule.

## 8. Handle Overlapping Scopes and Permissions

### 8.1. One group can be affected by multiple schedules

Suppose two plans exist:

```text
D1:
  Checkout database upgrade work
  22:00–22:45
  checkout-api / ap-southeast-1

D2:
  Network maintenance work in the same region
  22:30–23:00
  a set of related network and application monitors
```

At 22:45, the database owner ends D1. If D2 also affects the group being checked, inspect D2 before concluding the group can notify normally again.

In handoffs, record each downtime's name and ID rather than just writing "unmuted." Tracking individual schedules prevents teams from accidentally ending each other's maintenance.

For the first recovery, the recovery-suppression option stacks: if any overlapping downtime enables that option, the first recovery is muted. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

That is why recovery choices should be documented when multiple teams operate concurrently.

### 8.2. Distinguish matching scope from accounts permitted to mute

With downtime access controls in Preview, effects depend on the creator's permissions; previews reflect those permissions too. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

In the example, Checkout may get the scope right yet lack permission to mute Network monitors owned by another team. In that case, broadening the scope expression will not fix permissions.

A clear handoff looks like:

```text
Checkout responsible for:
  confirming M1 and M2, Checkout groups, schedule D1.

Network responsible for:
  confirming Network monitors, schedule D2.

Change coordinator:
  reconciling timing, active guardrail signals,
  and end-of-window verification results.
```

If preview omits expected monitors, check permissions alongside tags and grouping. Do not assume an empty preview always means no monitors are involved.

## 9. Keep Observability Signals While Notifications Are Muted

### 9.1. Use metrics, logs, and traces to track impact

For Checkout, you can prepare a dashboard showing:

- Request volume to see if traffic has returned.
- Error rate and latency by region to separate maintenance targets from control groups.
- Connection counts or database resource state relevant to the system.
- Logs of connection errors, timeouts, and service retries.
- Traces of test transactions to spot dependencies still running slow.

These signals inform continue, rollback, or completion decisions. Thresholds and durations must suit the specific service; sample panels do not replace agreed operational criteria.

One successful test transaction is helpful yet limited evidence. It does not prove all traffic, all payment methods, and all user segments are stable.

### 9.2. Muting a Synthetic monitor differs from pausing the test

Muting a Synthetic monitor only pauses notifications; the test continues running. Pausing a test stops execution, altering observed data. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

In the Checkout scenario, the team may want the purchase flow check to keep running to observe recovery progress. Thus, decisions about notifications must be separated from decisions on whether to continue executing tests.

If a test is paused to avoid impacting an upgrading system, the record must note who will re-enable it and evidence from the first run afterward. A gap in results cannot be read as all transactions succeeding.

### 9.3. Downtime and SLO corrections are two separate decisions to verify

SLO status corrections adjust how SLOs are calculated during a chosen window. Datadog can suggest creating corrections from downtimes based on monitor tags; configurators still must review scope and apply them. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections).

Therefore, do not treat muting alerts as proof the maintenance interval was excluded from SLO reports.

In the Checkout record, you can document:

```text
Notifications:
  temporarily muted expected technical group.

Impact measurement:
  retained error, latency, and transaction data during change window.

SLO:
  handled per policy agreed with service consumers;
  if corrected, document scope and rationale separately.
```

This lets the team answer both questions after the change: which notifications were paused and what service quality customers experienced.

### 9.4. Do not use muting as a collection cost-control measure

A silent window is not proof metrics, logs, or traces stopped being sent. If the goal is reducing cost, analyze telemetry volume and collection settings separately.

During maintenance, data is often vital evidence for investigating emerging failures. Decisions to cut data must weigh recovery verification needs, rather than looking solely at reduced notification counts.

## 10. Practice Exercise: Design a Controlled Maintenance Window

The exercise below can be done on paper or in a test organization. There is no need to cause production errors.

### 10.1. Prepare the scenario

Use the M1–M4 model and record CHG-DEMO-042. State clearly:

```text
Change target:
  checkout-api / prod / ap-southeast-1

Expected phenomena:
  elevated latency and connection errors during cutover

Phenomena that must keep being detected:
  Payment errors
  Checkout errors in other regions
  Purchase flow errors exceeding expected scope

Timeframe:
  22:00–22:45 Asia/Ho_Chi_Minh
```

Build a table of groups to mute and control groups. If you do not yet know which groups a monitor has, record that as missing information; do not jump to concluding the scope is right.

### 10.2. Design two configurations to compare

**Option A**:

```text
Select M1 and M2 as specific monitors.
Group scope: service:checkout-api AND region:ap-southeast-1
```

**Option B**:

```text
Select monitor tags:
  team:checkout
  maintenance:db-upgrade
Group scope: service:checkout-api AND region:ap-southeast-1
```

Discussion questions:

- Which option is easier to verify for a small change involving just two monitors?
- If monitor M5 is added after scheduling, who checks whether it belongs in the window?
- If M2 loses the `maintenance:db-upgrade` tag, which option changes its target set?
- If the creator lacks permissions on M2, what evidence reveals the missing piece?

There is no need to pick one universally right option for every case. Point out the conditions making the chosen option fit this specific change.

### 10.3. Anticipate three progressions over time

| Hypothetical progression | Questions to answer |
| --- | --- |
| Checkout recovers at 22:20, all checks pass | End early or not; who hands off and checks other downtimes? |
| At 22:40 connection errors persist | Extend with rationale or roll back; who decides before 22:45? |
| At 22:10 Payment fails in another region | Are control alerts still active and who handles it? |

For each progression, write one line on the data to inspect and one line on the accountable person. The goal is clarifying actions after signals, not merely noting monitor state.

### 10.4. Verify restoration of notification capability

After an authorized exercise in a test environment:

1. Check which downtimes still affect the monitors or groups.
2. Check fresh data and current state of relevant monitors.
3. Compare end-notification options with actual progression.
4. Test a controlled sample alert scenario if required by the plan.
5. Record results and close the record once evidence is sufficient.

If sending a test notification, treat it as a destination check. It does not prove downtime scope and evaluation conditions worked accurately during the maintenance sequence.

## 11. Troubleshooting When Mute Behavior Differs from Expectations

### 11.1. Still receiving alerts during the window

Start from the concrete notification: which monitor, which group, what time, and what state?

| Point to reconcile | Hypothesis to test |
| --- | --- |
| Monitor ID | A similar monitor was not included in the selector |
| Monitor tags | A tag is missing from the selected combination |
| Actual group | `region` or `service` differs from the record |
| Schedule and timezone | Notification fell outside the active window |
| Permissions | Monitor matched scope yet creator lacked permission to mute |
| Notification type | Recovery or lifecycle message mistaken for a new alert |

Do not broaden scope immediately after the first notification. First determine whether it belonged to the intended mute set. It might be the very guardrail signal the plan wanted to preserve.

### 11.2. No alerts after maintenance

Break the investigation into layers:

```text
1. Is fresh data arriving for evaluation?
2. Did the monitor condition actually cross the threshold?
3. Does the group inspected match the expected notification?
4. Is another downtime still taking effect?
5. Are notification settings and destinations appropriate?
6. Is the end behavior examined expiration or manual cancellation?
```

For example, if the app has not started receiving traffic again, a low error rate may accompany very few requests. If one downtime ended yet a recurring schedule just began, looking solely at the ended schedule misses context.

### 11.3. Preview differs from the record list

A useful discrepancy should be recorded concretely:

```text
Expected: M1 and M2.
Preview: M1 only.
Scope not yet concluded complete.
Need to check: M2 tags, M2 groups, permissions on M2.
```

If preview includes M4 unexpectedly, check whether M4 accidentally received the maintenance group's monitor tag. After finding the cause, fix it consistently with the tag's long-term meaning; do not add or remove tags arbitrarily without knowing what else uses them.

### 11.4. Work finished yet monitor is not OK

Compare when fresh data arrived, the evaluation window, and actual symptoms. A just-completed change may not yet be fully reflected in the data the monitor uses.

Whoever closes maintenance should record evidence certainty:

```text
22:34: application is up, test request succeeded.
22:36: live traffic returned.
22:40: no new connection errors appearing in checked scope.
22:43: relevant monitors reviewed against fresh data.
```

These timestamps are logging examples, not mandatory wait times for every monitor.

## 12. Managing Downtime as Part of the Operational Lifecycle

### 12.1. Avoid letting exceptions become permanent state

A long-running downtime can hide an obsolete monitor, an unresolved incident, or missing ownership. Monitor Quality can flag monitors muted or partially muted for over 60 days. [Monitor Quality](https://docs.datadoghq.com/monitors/quality/).

This product threshold is not a target to wait for before reviewing. Teams can review earlier on their deployment cadence, especially schedules with no end date.

For every recurring schedule, maintain:

- An active accountable owner.
- Why the work still recurs.
- Whether service and environment scopes remain accurate.
- Exit criteria or review date.
- Whether guardrail signals still have watchers during the window.

If the reason for muting is a noisy monitor, create a task to fix the alert design with an assigned owner. Renewing mutes repeatedly without addressing the issue erodes monitoring value.

### 12.2. Record enough for future investigation

A good closing record could look like:

```text
CHG-DEMO-042 — completed

Actual window: 22:00–22:43 Asia/Ho_Chi_Minh.
Target: checkout-api / prod / ap-southeast-1.
Downtime: ID of the schedule used.
Completion: canceled early after checks, notification option noted.
Evidence: dashboard, logs, and test transaction trace.
Monitors still failing: none within checked scope.
Out-of-scope groups: Payment and control Checkout region checked.
Other schedules: reconciled, remaining active schedules noted separately if any.
Handoff owner: Checkout team on-call engineer.
```

If items remain unverified, state them plainly alongside who continues checking. "Maintenance time ended" and "all checks completed" are two milestones that can differ.

### 12.3. Acceptance criteria for a downtime design

A design is ready for execution when the implementer can answer:

1. Which work causes the known impact?
2. Which monitors and which groups must be muted?
3. Which out-of-scope alerts must remain active?
4. Are schedule, timezone, and end time clear?
5. How are recovery and end-of-window notifications expected to behave?
6. Who watches the data while notifications are muted?
7. If work runs long or unexpected failures appear, who makes the call?
8. What evidence confirms the service and alerting capability have returned?

These answers make downtime a verifiable operational decision. Metrics, logs, traces, and monitor states continue supplying evidence; mute scope defines which notifications are temporarily paused while the team executes a change.
