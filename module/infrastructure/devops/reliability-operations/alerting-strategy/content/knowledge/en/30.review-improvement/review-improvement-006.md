# Analyzing Off-Hours On-Call Pages and Notification Load

A team can meet every SLA and still suffer an unsustainable off-hours alert burden. Constant phone buzzes, multiple notifications for the same incident, warnings elevated into pages, or one responder taking the bulk of calls all erode focus and raise the risk of missing real outages. To improve things, you must measure wakeups, notifications handled, interruption time, and the share of alerts that genuinely require action.

This lesson belongs to the **Review and Improvement** chapter of the `DEVOPS_ALERTING_STRATEGY` module—designing actionable operational alerts grounded in service health signals, SLOs, and user impact. The focus is analyzing off-hours pages and notifications using normalized data, understanding load across teams/shifts and incident types, and selecting noise-reduction steps that protect incident detection.

After this lesson, you can:

- Define "off-hours" accurately using on-call schedules, time zones, and holidays.
- Distinguish voice calls, pages, push notifications, SMS, update notifications, and unique incidents.
- Measure wakeups, notification load, handling time, and load distribution.
- Normalize metrics by shift count, responder count, and service traffic.
- Diagnose root causes of high load such as duplicate alerts, flapping, misrouting, or poorly tuned thresholds.
- Build dashboards, periodic reports, and verifiable improvement backlogs.

## 1. Distinguishing On-Call Pages from Notification Load

Do not use a single "alert count" number to represent all forms of interruption. One incident can generate multiple notifications, multiple retries, and a voice call; conversely, one notification can carry multiple grouped alerts.

| Concept | Meaning | Example |
|---|---|---|
| Alert instance | One firing condition for a specific label set | `CheckoutErrorRateHigh` in region `ap-southeast-1` |
| Notification event | One dispatched message | A Slack message, email, push, or SMS |
| Page | High-urgency notification requiring responder reaction | Critical push or page via paging system |
| Voice call | Actual phone call placed to the responder | Automated call from paging provider |
| Incident | One outage managed as a single handling unit | `INC-4821` linking multiple related alerts |
| Escalation | Routing or expanding notifications to the next tier/responder | No ACK within timeout, so calls primary/secondary |
| Repeat / retry | Re-sent or reminder notification | Alert still firing so provider calls again after 10 minutes |

For example, a database connectivity incident may fire 8 alert instances. Notification policy groups them into one page, after which the provider calls twice because the responder has not acknowledged yet. This is one incident, one initial notification group, and two voice calls. Counting 8 alerts as 8 incidents or two calls as two outages inflates incident figures; counting only incidents ignores the real call burden.

Therefore, maintain separate views:

- **Incident load:** count of independent outages requiring handling.
- **Notification load:** count of notifications sent across channels.
- **Interruption load:** count of times responders are interrupted, especially off-hours calls and pages.
- **Workload duration:** time from pickup to mitigation/closure, where reliably measurable.

These metrics complement one another. Never add emails, Slack digests, and voice calls into a single "wakeup" total when they impose very different interruption levels.

## 2. Defining Off-Hours Using On-Call Schedules

"Off-hours" must be computed from the working hours and on-call schedule active when an event occurred. Never assume every event after 18:00 or before 09:00 is off-hours for every team.

A definition should specify:

- Team or schedule time zone, e.g., `Asia/Ho_Chi_Minh`.
- Working hours by day of week.
- Weekends, public holidays, and published team holidays.
- Shift start/end times and handoff boundaries.
- Backup rotations, primary/secondary roles, and temporary overrides.
- Which shift receives credit for events right on a shift boundary.

In global operations, one engineer may be working daytime hours in their time zone while a service experiences a midnight outage in another region. On-call load reports should use the time zone of the schedule receiving the page; user-impact reports can use the service or customer time zone. Document the convention directly on the dashboard.

To avoid daylight saving time bugs, store timestamps in UTC and convert using IANA time zones (such as `America/Los_Angeles`) at report time. Never store fixed offsets like `UTC-7` for schedules observing DST. When schedules live in a paging provider, prefer pulling actual shift records from the provider rather than reconstructing them from office-hour calendars.

### Categorizing by Time and Shift Type

Useful groupings include:

| Group | Interpretation |
|---|---|
| Business hours | Within the team's published working hours |
| After-hours weekday | Outside working hours on weekdays |
| Weekend / holiday | Weekends or holidays on the team's calendar |
| Scheduled on-call shift | Any time the responder is actively on shift, including business hours |
| Unscheduled interruption | Urgent call/notification outside scheduled duty or expected ownership |

A page during a night shift is off-hours on-call load; a page at 14:00 on a workday is still on-call load, though not off-hours. Keep `is_on_call_shift` and `is_after_hours` as separate attributes if you want to analyze both total on-call load and off-hours burden.

## 3. Identifying Data Sources and Event Models

Common sources include paging providers, incident management tools, Grafana/Alertmanager notification histories, on-call schedules, ticketing systems, and deployment/change logs. Each source captures part of the lifecycle; establish join keys before aggregating.

A minimal event model can include:

| Field | Purpose |
|---|---|
| `event_id` | Unique ID of notification/call/action |
| `occurred_at` | Event timestamp in UTC |
| `event_type` | `page_sent`, `voice_call`, `push_sent`, `acknowledged`, `resolved`, `escalated` |
| `incident_id` | Unique incident ID if present |
| `alert_fingerprint` | Links to alert instance |
| `notification_group_id` | Links to grouped notification |
| `recipient_id` | Internal recipient identifier with restricted access |
| `team` / `service` | Responsible team and service |
| `severity` | Urgency at dispatch time |
| `channel` | `voice`, `push`, `sms`, `email`, `chat`, `webhook` |
| `delivery_result` | `delivered`, `failed`, `cancelled`, `unknown` |
| `schedule_id` / `shift_id` | Active on-call shift at event time |
| `environment` / `region` | Impact scope |
| `source` | Grafana, Alertmanager, paging provider, or incident platform |

Include `acknowledged_at`, `resolved_at`, `closed_at`, or store them as distinct events to compute durations. Never rely solely on a mutable current `status` field for historical reporting, as status gets overwritten.

### Correlating Events Without Double Counting

Prefer stable keys in this order:

1. `incident_id` managed by the incident system.
2. `dedup_key` or incident key shared between alerting and the paging provider.
3. `notification_group_id` grouping alerts in one dispatch.
4. `alert_fingerprint` identifying an alert instance.
5. `event_id` counting individual dispatches or calls.

Never infer a unique incident solely from `alertname`; multiple independent incidents can fire the same alert rule. When `incident_id` is absent, build correlation rules on service, environment, region, time, and fingerprint, and mark them as estimates. Avoid merging two unrelated incidents simply because they happened close together.

## 4. Metrics for Measuring Off-Hours Load

A strong dashboard does more than count total calls. Track at least these metric groups:

| Metric | Calculation | Meaning |
|---|---|---|
| After-hours voice calls | `voice_call` events confirmed delivered/rung off-hours | Actual phone calls to responders |
| After-hours pages | Off-hours pages excluding non-urgent messages per definition | Responder wakeup burden |
| After-hours incidents | Distinct `incident_id` values paged off-hours | Independent off-hours outages |
| Notifications per incident | Total notification events divided by incident count | Degree of repetition/grouping |
| Repeat-call rate | Repeat calls after first call divided by incidents with voice calls | Whether ACK or routing triggers re-calling |
| Escalation rate | Escalated incidents divided by paged incidents | How often backup tiers are needed |
| Acknowledgement time | `acknowledged_at - first_page_at` | Time until responder takes ownership |
| Resolution time | `resolved_at - first_page_at` | Time from page until alert clears (not necessarily full fix time) |
| Unactionable rate | Pages classified as needing no action divided by reviewed pages | Alert signal quality |
| Off-hours interruption duration | Estimated total interruption time under a published convention | Time burden, not just counts |

Example formulas:

\[
\text{Repeat-call rate} =
\frac{\text{Incidents with two or more calls}}
{\text{Incidents with at least one call}}
\times 100\%
\]

\[
\text{Notifications per incident} =
\frac{\text{Total notification events}}
{\text{Linked unique incidents}}
\]

\[
\text{After-hours page rate} =
\frac{\text{After-hours pages}}
{\text{After-hours on-call shifts}}
\]

State denominators clearly. "Pages per shift" supports cross-month comparisons when shift counts change; "pages per person" can help but misleads if rotations are uneven. Never compare raw call counts across teams with different headcounts, service counts, or ownership scopes.

## 5. Measuring Load Fairly Across People, Teams, and Shifts

Load analysis should drive system improvements and protect responder health—never rank or blame individuals. Someone receiving more pages may cover a high-traffic service, sit on a busy holiday shift, or serve as secondary escalation when primaries miss acks.

Helpful normalizations:

- **Per on-call shift:** pages or calls per eligible shift.
- **Per on-call hour:** pages per actual duty hour, useful when shift lengths vary.
- **Per service exposure:** pages per service-week or traffic volume when assessing alert quality relative to service scale.
- **Per incident:** repeat notifications/calls per incident.
- **Team distribution:** load spread across shifts and primary/secondary roles, not just team totals.

For example, Team A receives 30 pages across 30 shifts in a month; Team B receives 20 pages across 10 shifts. Team A's raw total is higher, yet its average is 1 page/shift compared to 2 pages/shift for Team B. Still inspect severity, duration, and responder headcount for full context.

Do not publish individual leaderboards based on page counts. When auditing rotation fairness, aggregate by team/shift first; access person-level data only with a valid operational purpose, proper permissions, and transparency to engineers. Follow applicable privacy, retention, and labor policies.

## 6. Analyzing Trends and Distributions, Not Just Averages

On-call load is usually skewed: many shifts are quiet, some have one page, and a few nights see major outages generating bursts of calls. Averages hide those overload spikes.

Track:

- Weekly/monthly totals and 4–12 week trend lines.
- Median and 90th/95th percentile pages per shift.
- Shifts with at least one page and shifts exceeding an internal burden threshold.
- Share of incidents producing more than one call.
- Distribution by hour of night, day of week, holiday, and handoff window.
- Load share by severity, service, region, and alert source.
- ACK and escalation times by time window, avoiding averages alone.

Compare year-over-year or like-for-like periods to adjust for seasonality, major releases, traffic campaigns, or holidays. A month with rising pages might reflect a 50% traffic jump; inspect error rates, request volume, incident counts, and pages per shift before concluding alert quality degraded.

### Detecting Abnormal Spikes

A simple starting rule compares this week's off-hours pages against the median of the prior 8 weeks. Rolling baselines can trigger internal alerts when exceeding relative thresholds, while guarding against small-number swings in low-shift cohorts.

Example:

```text
baseline = median(after_hours_pages_per_week over previous 8 complete weeks)
alert if current_week_pages > max(2 * baseline, baseline + 5)
```

This is an illustrative heuristic, not a universal threshold. When baseline equals 0, the additive term prevents a meaningless multiplication; specific events still warrant review. With sparse data, inspect individual incidents and use longer windows instead of treating a single bump as a trend.

## 7. Diagnosing Root Causes of High Load

When off-hours load climbs, classify each page/incident by its underlying or immediate notification trigger:

| Cause Group | Symptom | Improvement Direction |
|---|---|---|
| False positive alert | Firing condition reflects no real impact | Fix SLI, filter invalid traffic, tune thresholds |
| Unactionable alert | Recipient has no step to take or no owner | Move to dashboard/ticket or add runbook/owner |
| Duplicate alert | Multiple rules report the same symptom | Grouping, deduplication, incident-scoped inhibition |
| Flapping | Alert toggles firing/resolved repeatedly | Tune `for`, recovery hold, window, and hysteresis |
| Repeat notification | One incident causes multiple pages/calls due to missing ACK or short repeat interval | Check delivery, ACK flow, retries, and repeat policy |
| Misrouting | Pages hit the wrong team or bad escalation | Standardize labels, notification policy, and schedules |
| Dependency cascade | One upstream fault floods downstream alerts | Root-cause alerting, bounded inhibition |
| Capacity/resilience gap | Capacity or dependency truly degrades off-hours | Improve reliability, capacity planning, and failover |
| Notification path fault | Provider retries repeatedly, lags, or drops ACKs | Check integration, webhooks, credentials, and provider status |

Do not auto-label a page "false positive" just because the responder made no production change. Verification pages still have value when ruling out severe risk. Use classification values such as `actionable`, `non_actionable`, `duplicate`, `expected_maintenance`, `test`, and `unknown`; review `unknown` entries instead of defaulting them to noise.

## 8. Example Query Aggregating Off-Hours Notifications

Assume data is normalized into `paging_events`, where each row is a send/receive or action event with UTC timestamps, and `on_call_shifts` stores shifts with IANA time zones. Weekly off-hours calls by team can be computed as:

```sql
SELECT
  date_trunc('week', e.occurred_at AT TIME ZONE s.timezone) AS local_week,
  e.team,
  COUNT(*) FILTER (
    WHERE e.event_type = 'voice_call'
      AND e.delivery_result = 'delivered'
  ) AS delivered_voice_calls,
  COUNT(DISTINCT e.incident_id) FILTER (
    WHERE e.event_type IN ('voice_call', 'page_sent')
      AND e.delivery_result = 'delivered'
  ) AS paged_incidents,
  COUNT(*) FILTER (
    WHERE e.event_type = 'page_sent'
      AND e.delivery_result = 'delivered'
  ) AS delivered_pages
FROM paging_events e
JOIN on_call_shifts s
  ON e.shift_id = s.shift_id
WHERE e.occurred_at >= :start_utc
  AND e.occurred_at < :end_utc
  AND e.is_after_hours = TRUE
GROUP BY 1, 2
ORDER BY 1, 2;
```

This query assumes `is_after_hours` was precomputed from the schedule and time zone active at event time. If absent, join shift and business-hour calendars, convert timestamps via IANA time zones, and evaluate time windows. Never apply `AT TIME ZONE` with a fixed offset for DST-observing schedules.

Counting caveats:

- `COUNT(*)` in `delivered_voice_calls` counts each delivered/rung call event. If the provider logs multiple events per call, filter to the final event or group by `call_id`.
- `COUNT(DISTINCT incident_id)` counts paged incidents, not alert instances. Exclude `NULL` incident IDs or surface them in an "unlinked" bucket so missing links are visible.
- `delivered_pages` counts page dispatches; one incident can generate multiple dispatches.
- To measure distinct human interruptions, incorporate device/provider delivery or ack events and define clearly whether "delivered" means push accepted, phone rung, or call answered.

### Computing Load per On-Call Shift

After aggregating events, join with the shifts table to calculate interruptions per shift:

```sql
SELECT
  s.team,
  s.shift_id,
  s.primary_oncall_id,
  COUNT(*) FILTER (
    WHERE e.event_type IN ('page_sent', 'voice_call')
      AND e.delivery_result = 'delivered'
      AND e.is_after_hours = TRUE
  ) AS after_hours_interruptions
FROM on_call_shifts s
LEFT JOIN paging_events e
  ON e.shift_id = s.shift_id
WHERE s.shift_start_utc >= :start_utc
  AND s.shift_end_utc < :end_utc
GROUP BY s.team, s.shift_id, s.primary_oncall_id
ORDER BY after_hours_interruptions DESC;
```

This query is illustrative; if one notification triggers both `page_sent` and `voice_call`, summing both counts two interruption events. Keep the two columns separate or build an `interruptions` table with one row per defined interruption event. Never add the two event types without an explicit rule.

## 9. Building an On-Call Load Dashboard

A weekly/monthly review dashboard can be organized into rows:

**Load Overview:**

- Off-hours voice calls.
- Off-hours pages.
- Unique paged incidents.
- Pages per on-call shift and per on-call hour.
- Repeat-call and escalation rates.

**Distribution:**

- By team, service, severity, region, and alert source.
- By hour of day, day of week, and holiday.
- By primary/secondary role and shift count.
- Median, p90, and shifts exceeding internal load thresholds.

**Alert Quality:**

- Actionable / non-actionable / duplicate / unknown breakdown.
- Notifications per incident.
- Incidents with two or more calls.
- On-target ACK rate.
- Flapping alerts and alerts missing owners/runbooks.

**Trends and Impact:**

- 4–12 week comparisons.
- Off-hours load before and after an alert rule or routing change.
- Top page-generating services.
- Error rates, SLO burn rates, and traffic over the same period for context.

Dashboards should filter by time, team, service, environment, region, and severity, and display the active time zone. Every panel description should document the metric, source, and denominator. Avoid exposing personal identifiers to viewers who do not need them.

## 10. Turning Analysis into Concrete Improvements

Once high-load sources are identified, convert findings into a backlog with owners, priorities, and verification metrics. For example:

| Finding | Improvement Action | How to Verify Outcome |
|---|---|---|
| One incident triggers 6 calls due to missed ACK | Inspect push delivery, schedules, escalation timers, and backup flow | Repeat-call rate and calls/incident drop; missed incidents do not rise |
| 30% of pages are duplicates for same cause | Fix grouping/dedup/inhibition and correlation labels | Notifications per incident drop while root alerts still deliver |
| One rule flaps multiple times nightly | Tune window, `for`, recovery hold, and minimum data conditions | Repeated firing/resolved cycles drop; detection delay stays within SLO |
| Pages frequently hit the wrong team | Standardize `team`, service owner, and routing policies | Reassignment rate drops; faster ACK by the right team |
| Off-hours warnings place voice calls | Adjust severity/channel; page only when impact crosses threshold | Voice calls drop while critical incidents remain detected |
| One service drives most of the load | Improve reliability, capacity, dependencies, or deploy hygiene | Pages per service-week drop and SLOs improve |
| Classification data missing | Add incident ID, reason codes, event types, and shift IDs | Share of `unknown` events drops |

Each change needs a clear hypothesis. For example: "Grouping by `service`, `region`, and `alertname` will cut duplicate notifications by at least 30% without increasing missed critical incidents." Post-deployment, compare over a long enough window under matching conditions rather than looking solely at notification reductions.

### Setting Guardrails for Page Reduction

Cutting call counts is never the sole goal. Monitor concurrently:

- Count of critical incidents detected.
- Time from error onset to page.
- ACK and escalation times.
- Incidents missed or first reported by users.
- SLOs, error budgets, and impact levels.
- False-resolution rates or overly long alert suppression.

If pages drop yet severe outages are detected slower, the change weakened the system. The objective is removing unnecessary notifications so every remaining page carries high actionability.

## 11. Periodic On-Call Load Review Process

A review session can follow this sequence:

1. **Validate data:** check provider exports, incident mappings, schedules, time zones, and delivery statuses. Note any data gaps.
2. **Inspect overall trends:** compare pages, voice calls, incidents, and pages/shift against prior weeks.
3. **Find hotspots:** identify services, alert rules, time windows, or notification types driving heavy load.
4. **Review sample incidents:** inspect incidents with multiple calls, escalations, or slow ACKs; read timelines and reason codes.
5. **Classify causes:** actionable, duplicate, flapping, routing, provider, maintenance, or unknown.
6. **Pick improvements:** define rule, policy, runbook, capacity, or schedule changes; assign owners and due dates.
7. **Set guardrails:** specify metrics that must not degrade, such as critical detection latency, missed incidents, and SLOs.
8. **Evaluate post-change:** compare before and after in equivalent windows and record results.

Do not ask responders to write long notes for every notification. Use short reason codes, structured incident forms, or automated event linking; ask for extra notes only on unusual actions or classifications. The goal is usable data without adding administrative toil to on-call engineers.

## 12. On-Call Team Health and Personal Data Governance

Sustained high on-call load degrades focus, fragments sleep, and raises error rates. Reports should help managers spot when a team or rotation needs engineering fixes, broader coverage, or schedule adjustments. Never use notification data as an individual productivity score.

Sound practices include:

- Publish the purpose of collecting and using on-call data.
- Aggregate by team/shift for trend analysis; restrict access to person-level data.
- Do not store call contents or audio recordings unless backed by a specific approved policy and basis.
- Pseudonymize responder IDs in analytics when direct identity is unnecessary.
- Enforce retention and deletion rules under internal and legal policies.
- Watch for uneven load distribution and shifts with consecutive interruptions.
- Provide channels for on-call feedback on alert fatigue without blaming responders for system-generated noise.

If one person consistently takes more pages than peers, inspect rotation fairness, service ownership, escalation paths, and workload stability before drawing conclusions about the individual. The goal is shaping alerting design and staffing so on-call load remains sustainable long term.

## 13. Common Analysis Mistakes

- **Counting alert instances as incidents:** one outage fires many alerts and inflates incident counts. Use incident IDs or dedup keys for unique outages.
- **Counting notifications as calls:** push, email, and voice impose different interruption levels. Separate channels.
- **Ignoring repeat calls:** one incident can place multiple calls via ACK retries or provider retries. Analyze call IDs and escalation timelines.
- **Hardcoding off-hours windows:** breaks across time zones, holidays, and global rotations. Use live schedules and IANA time zones.
- **Comparing raw team totals:** ignores shift count, headcount, service count, and traffic. Normalize by shift/hour/exposure.
- **Looking only at averages:** hides a few severely overloaded shifts. Track medians, p90/p95, and distributions.
- **Labeling every no-action page a false positive:** ignores valuable verification alerts. Use a taxonomy and evidence review.
- **Raising thresholds unconditionally to cut pages:** delays outage detection. Track SLOs and missed incidents alongside volume.
- **Ranking individuals with personal data:** drives blame and hurts data quality. Focus aggregation on systems and teams.
- **Ignoring data gaps:** load may appear to drop merely because a provider export failed. Monitor completeness and delivery failures.

## 14. Pre-Publication Checklist for Off-Hours Load Reports

- [ ] Off-hours are defined by on-call schedules, working hours, holidays, and time zones.
- [ ] Timestamps are stored in UTC and converted using IANA time zones.
- [ ] Alert instances, notifications, pages, voice calls, escalations, and incidents are kept distinct.
- [ ] Records carry event ID, incident/dedup key, channel, delivery result, and shift ID.
- [ ] Retries or multi-event calls are not counted as separate calls.
- [ ] Incidents, notifications, pages, and voice calls are reported separately.
- [ ] Comparisons normalize by shifts/hours and traffic context.
- [ ] Medians, percentiles, and distributions are examined alongside totals and averages.
- [ ] Classifications separate actionable, duplicate, flapping, routing, provider, and unknown.
- [ ] Dashboards document metric definitions, denominators, time zones, and missing-data alerts.
- [ ] Every improvement carries an owner, hypothesis, outcome metric, and SLO guardrail.
- [ ] Page reductions do not raise missed critical incidents or detection latency.
- [ ] Responder data enforces access limits, retention, and purpose restrictions.
- [ ] Periodic reviews and post-change verifications are active.

On-call load analysis becomes meaningful when you know **how many independent outages occurred, how many times responders were genuinely called or woken up, how load was distributed, and which root causes can be fixed**. When data is normalized by incident, channel, and schedule, teams can cut unnecessary notifications, protect rest time, and preserve fast detection and response for severe incidents.
