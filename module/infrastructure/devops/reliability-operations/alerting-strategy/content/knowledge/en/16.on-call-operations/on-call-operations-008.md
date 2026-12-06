# Tracking On-Call Load Across Shifts, Teams, and Time Zones

An on-call schedule can provide full 24-hour coverage yet still distribute work unfairly. One team may receive far more pages than others; a night shift may handle the bulk of incidents; or a team in another time zone may repeatedly inherit outages right at the end of their workday. Looking only at raw notification counts makes it hard to see who is truly carrying the load, which shifts are understaffed, and whether time-zone partitioning actually speeds up response or simply shifts burden onto another group.

In the DEVOPS_ALERTING_STRATEGY module, tracking on-call load supports service maintainability and operational health. The goal is to measure the workload absorbed by shifts, teams, and time zones; uncover imbalances or coverage gaps; and use evidence to tune schedules, staffing, alert quality, escalation, and handoffs. This lesson explains how to build a load measurement model, normalize event data, compare shifts and teams, organize follow-the-sun models, handle time zones, and run responsible reviews.

## 1. On-Call Load Is More Than Notification Counts

A single sent notification does not necessarily equal one unit of work. Alertmanager may re-send the same group at every `repeat_interval`; a single incident can trigger multiple alerts; a paging service may deduplicate pages; and a prolonged outage may span consecutive shifts. Conversely, an incident with very few notifications can consume hours of triage, coordination, and recovery.

Therefore, distinguish these units of measurement:

| Unit | Meaning | Answers What Question |
|---|---|---|
| Notification | One outbound transmission from the alerting system | Is a channel too noisy or repeating excessively? |
| Alert instance | One firing condition with a specific label set | How many signals are firing? |
| Page / interrupt | One demand for immediate on-call attention | How many times was the shift interrupted? |
| Incident | One outage managed as a unified work item | How many real incidents did the team handle? |
| Acknowledgement | Moment a responder claimed responsibility | Are pages picked up on time? |
| Engagement time | Active time responders spent handling incidents | How much effort did the workload consume? |
| Handoff | Transfer of tracking ownership between shifts or teams | Is carry-over work handed off cleanly? |

A dashboard counting only notifications misrepresents workload. For example, one incident emitting 30 notifications due to repeats and status updates is not equivalent to 30 separate incidents. Store both notification counts and incident counts, then pick the right metric for each question.

## 2. Define Measurement Goals Before Choosing Metrics

Load tracking informs several operational decisions:

- Sizing rotation headcount and shift length.
- Identifying chronically overloaded teams or time zones.
- Spotting night or weekend shifts absorbing a disproportionate share of incidents.
- Assessing whether alert noise, repeat notifications, or misrouting drive interruptions.
- Verifying whether follow-the-sun handoffs transfer incidents smoothly.
- Estimating staffing needs for major releases, peak seasons, or architecture migrations.
- Evaluating whether escalation policies trigger needless wake-ups.

Do not invent one composite metric to answer every question. Page count measures interruptions; incident count reflects incident volume; engagement time reflects effort; acknowledgment time reflects pickup speed; coverage gaps expose schedule risk. These metrics complement one another.

Before measuring, define scope: team, service, shift, time zone, severity tier, time range, and event unit. When comparing across groups, enforce identical definitions and filters to avoid false conclusions.

## 3. Building an On-Call Event Data Model

To analyze load by shift, you need to know when an event occurred, which team owned it, who accepted it, and how it was handed off. A minimal record can include:

| Field | Purpose |
|---|---|
| `incident_id` | Stable key to count unique incidents |
| `alert_fingerprint` or `alert_group_id` | Links alerts to incidents |
| `service` | Affected service |
| `owning_team` | Accountable team |
| `severity` / `priority` | Impact tier and handling order |
| `created_at` | When the incident/page was created |
| `first_notified_at` | When the first notification went out |
| `acknowledged_at` | When ownership was acknowledged |
| `engaged_at` / `resolved_at` | When active work began and ended |
| `primary_oncall` | Assigned responder/role at that time |
| `shift_id` | Shift responsible for intake |
| `timezone` | Time zone used for schedule analysis |
| `region` | Geographic scope or failure domain |
| `handoff_from` / `handoff_to` | Transferring and receiving teams or shifts |
| `deduplicated` / `repeat_count` | Deduplication or repeat metadata |
| `outcome` | Resolution outcome, false positive, actionable, etc. |

Not every tool exports all fields out of the box. Start with `incident_id`, `owning_team`, `severity`, timestamps, `shift_id`, and `outcome`, then enrich over time. Crucially, standardize how incidents map to shifts—especially when an outage begins near shift end and spans multiple shifts.

Protect responder privacy. Operational dashboards should aggregate by team, shift, and role; restrict individual-level records to coordination, coaching, or authorized incident reviews. Never use on-call load dashboards as individual performance leaderboards.

## 4. Choosing Foundational Metrics

Organize metrics into four groups:

**Volume and Interruption**

- Unique pages per shift.
- New incidents received.
- Firing alert groups and repeat notifications.
- Concurrent incidents.
- Percentage of pages occurring outside standard business hours.

**Intake and Handling Speed**

- Median and p90 acknowledgment time.
- Time from page creation to first responder acknowledgment.
- Time from acknowledgment to active engagement.
- Time to resolution and how long incidents stay open across shifts.
- Number of escalations before someone claims the page.

**Coverage Continuity**

- Minutes with an assigned primary on-call.
- Gaps between shifts.
- Ratio of pages claimed by primary versus secondary.
- Handoffs lacking clear acceptance.
- Incidents unowned at shift boundaries.

**Signal and Process Quality**

- Actionable page ratio.
- False-positive or non-actionable alert rate.
- Deduplicated or repeated notifications.
- Alerts missing owners/runbooks or hitting fallback routes.
- Reopened incidents or recurring pages after resolution.

Every metric must tie to an actionable decision. If nobody knows what to change when a metric rises, it only adds dashboard clutter.

## 5. Normalizing Load by Coverage Duration

Twelve pages during a 12-hour shift and twelve pages during an 8-hour shift do not represent equal intensity. Normalize pages or incidents by covered hours:

`page_rate = unique_pages / covered_hours`

`incident_rate = new_incidents / covered_hours`

Example:

| Shift | Coverage Duration | Unique Pages | Pages/Hour |
|---|---:|---:|---:|
| Shift A | 12 hours | 18 | 1.50 |
| Shift B | 8 hours | 10 | 1.25 |
| Shift C | 8 hours | 4 | 0.50 |

Shift A has both the highest total pages and the highest rate. Still, page rate omits complexity and duration. A shift with 4 severe incidents lasting hours can be heavier than a shift with 18 brief self-healing pages.

Normalize using *actual* covered duration rather than nominal schedule length. Account for mid-shift swaps, gaps, or concurrent secondary coverage. For shifts with multiple concurrent responders, measure per covered person-hour or per role-coverage hour, keeping the denominator consistent.

## 6. Counting Unique Incidents and Filtering Notification Noise

To measure incident count, count distinct `incident_id` values rather than notification deliveries. If your system lacks incident IDs, derive correlation keys from your incident platform or verified grouping logic. Alert fingerprints link alert instances, though they do not always map 1:1 to incidents—one incident can span multiple fingerprints, and the same fingerprint can recur across separate outages over time.

A clean data pipeline can:

1. Collapse repeat notifications belonging to the same alert group and incident.
2. Link related alerts to the incident ID when created.
3. Separate initial pages from ongoing incident updates.
4. Retain repeat counts as a separate metric to measure notification noise.
5. Track reopened or recurring incidents after closure.
6. Tag canceled pages, false positives, and test notifications.

Never delete repeat records from raw logs. They remain essential for measuring noise and tuning `repeat_interval`. Simply exclude repeats when counting unique incidents for workload.

For example, an incident emitting 12 notifications over 2 hours counts as 1 incident, 12 notifications, and 1 initial page if it caused one wake-up. If each repeat wakes the responder again, track actual interrupts separately.

## 7. Measuring Load by Shift and Time of Day

To compare shifts fairly, define crisp shift boundaries and assign each incident to the shift responsible for initial intake. Useful slices include:

- Day, evening, and night shifts.
- Weekdays, weekends, and holidays.
- Short shifts, long shifts, and overlapping handoff windows.
- Shifts grouped by region or on-call team.
- Shifts running primary and secondary concurrently.

Do not assign incidents solely by creation timestamp. An incident created right before shift end and acknowledged only in the next shift may reveal handoff friction or coverage gaps. Store `shift_at_created`, `shift_at_first_page`, `shift_at_acknowledged`, and `shift_at_engaged` when deeper diagnosis is needed.

Reports should show both volume and outcomes. For instance, night shifts might see fewer incidents yet higher p90 acknowledgment latency—reflecting staffing, sleep disruption, daytime-team dependencies, or difficulty reaching specialists. Never infer root cause from a single metric alone.

## 8. Comparing Load Across Teams

Teams own varying numbers of services, criticalities, and traffic volumes. Comparing raw page counts between Team A and Team B can mislead if one runs 3 internal tools and the other operates 20 customer-facing services.

Analyze across multiple dimensions:

- Incidents per service-week or service-month.
- Pages per covered on-call hour.
- Engagement hours per team.
- Severe and concurrent incident counts.
- Actionable alert ratio.
- Percentage of pages triggering escalation.
- Percentage of incidents handed off to another team.
- Load originating from shared dependencies.

When comparing, separate outages in owned services from outages caused by shared dependencies or platforms. One team may absorb heavy paging simply because a central dependency degrades; attribute intake responsibility and remediation effort properly instead of blaming the first team paged.

When multiple teams join one incident, record the primary owner and participating teams. Do not sum the entire incident as separate independent outages for each team without distinguishing shared engagement, or organization-wide totals will double-count.

## 9. Analyzing Load Across Time Zones

Time zones govern waking hours, work schedules, holidays, and collaboration windows. A team in `Asia/Ho_Chi_Minh` may receive pages during normal work hours while a team in `America/Los_Angeles` sleeps; conversely, nighttime alerts for one region often align with daytime work in another.

Key practices:

- Store event timestamps in UTC or with explicit offsets.
- Store the shift's IANA time zone (e.g., `Asia/Ho_Chi_Minh`, `Europe/Berlin`, `America/Los_Angeles`).
- Convert to local time when evaluating shift timing and rest disruption.
- Never hardcode fixed offsets like `UTC+7` for regions observing daylight saving time.
- Track local public holidays, weekends, and DST transition dates.
- Separate the responder's time zone from the service or hosting region's time zone.

Never convert all timestamps to a single time zone and discard the original zone. UTC orders and correlates system events; IANA time zones interpret local human schedules accurately.

## 10. Daylight Saving Time and Shift Boundaries

In DST-observing regions, local clocks jump forward or fall back. Springing forward skips an hour of local wall time; falling back repeats an hour. If a schedule stores only `"01:30"` without a time zone and offset, the system cannot tell which occurrence is meant.

Prevent drift by:

- Using IANA time zone identifiers rather than city labels or static UTC offsets.
- Storing shift start/end boundaries as offset-aware timestamps or UTC.
- Labeling offsets or DST indicators when rendering ambiguous local times.
- Verifying how your scheduling tool handles shifts spanning DST transitions.
- Auditing schedules, escalation timers, and quiet hours ahead of each DST change.
- Never manually adding or subtracting an hour without verifying the time zone's rules.

An 8-hour shift by elapsed wall-clock time can appear as 7 or 9 local hours across a DST switch. Use actual elapsed hours when computing rates while preserving local schedules to assess fairness and responder experience.

## 11. Organizing Follow-the-Sun Across Regions

Follow-the-sun rotates active incident ownership across time zones so each region works during local daytime hours. This model succeeds only with overlap windows, clear ownership rules, and disciplined handoffs.

Illustrative handoff loop:

~~~text
Asia team
  | handles during local hours
  v
Handoff: incident state + owner + next action
  |
  v
Europe team
  | takes over and updates progress
  v
Handoff: unresolved risks + escalation trigger
  |
  v
Americas team
  | continues during local hours
  v
Handoff back to Asia
~~~

Align on:

- Who holds primary incident ownership at every point in time.
- Which team owns intake during overlap windows between two regions.
- Minimum handoff content: state, impact, actions tried, next action, deadline, and escalation trigger.
- How high-severity incidents proceed if the incoming region misses handoff confirmation.
- Synchronous and asynchronous communication channels.
- Rules for returning ownership if deep team-specific expertise is required.

Never drop an incident solely because one region's workday ended. If the incoming team has not confirmed takeover, the outgoing team continues under agreed fallback procedures or escalates to the duty manager.

## 12. Measuring Handoff Quality Across Shifts and Teams

Strong handoffs eliminate duplicated triage and prevent dropped context. Track:

- Percentage of handoffs with confirmed owner acceptance.
- Time from handoff request to acknowledgment.
- Incidents lacking a next action or deadline.
- How often the receiving team asks for already-known facts.
- Incidents losing updates or owners across shift switches.
- Escalations caused by unreachable receiving teams.
- Time from handoff to next concrete action.

A handoff record should include incident ID, service, severity, impact, current state, timeline, actions tried, outcomes, remaining risks, next action, new owner, deadline, and contact channels. For firing alerts or rapid error budget burn, require live synchronous confirmation rather than leaving a passive note in a ticket.

Never measure handoff completion merely by whether a message was sent. Handoff finishes only when the recipient understands the state, confirms accountability, and knows the next step.

## 13. Designing Weighted Load Scores Cautiously

Raw incident counts do not always capture effort. One P1 outage can engage multiple engineers for hours, whereas a self-healing warning takes minutes. Organizations may build an internal weighted load score to spot trends, provided formulas are transparent and never used as personal performance ratings.

Simple illustrative model:

`weighted_load = (page_count × w_page) + (incident_hours × w_time) + (escalation_count × w_escalation)`

Here `w_page`, `w_time`, and `w_escalation` are tuned internally for staffing allocation. This is not a universal standard and does not replace component metrics.

An alternative is tracking three separate axes: interruption count, engagement hours, and concurrent incidents—which is easier to explain than a single blended score. Whenever displaying a weighted score, show the formula, units, time window, and component breakdown.

Never treat page counts or weighted scores as evidence of individual engineer quality. Load depends on service ownership, alert hygiene, severity, release cadence, incident complexity, and backup availability.

## 14. Assessing Busyness and Concurrent Incident Capacity

A shift with moderate page counts can still overwhelm responders if incidents overlap. To gauge real busyness, track:

- Maximum concurrent open incidents.
- Unacknowledged paging incidents.
- Total engagement minutes per shift.
- Time fragmented by incoming pages while working another incident.
- Incidents escalated to secondary or incident commander.
- Share of incidents requiring multiple teams.

Rough occupancy estimate:

`engagement_occupancy = engaged_minutes / available_oncall_minutes`

For example, if a primary logs 180 engagement minutes during an 8-hour shift, occupancy is 37.5%. Remember this is approximate: engagement minutes can overlap across concurrent incidents, and `available_oncall_minutes` should consistently reflect shift conventions for breaks or non-incident duties. Never combine multi-person engagement minutes against a single-person denominator inconsistently.

Low occupancy does not prove a rotation is overstaffed; responders must remain ready for sudden surges. Sustained high occupancy warns of understaffing, alert noise, or chronic outages. Pair occupancy with concurrency, page rates, response times, and team feedback.

## 15. Detecting Imbalances and Review Triggers

Avoid rigid universal thresholds across all teams. Instead, establish review triggers such as:

- A shift's page rate sits well above the team's multi-week baseline.
- One region absorbs most after-hours pages while other regions sit idle.
- One team repeatedly receives incidents for services it does not own.
- Concurrent incidents exceed agreed handling capacity.
- Non-actionable page ratios spike after alert rule changes.
- p90 acknowledgment latency climbs during night or weekend shifts.
- Handoffs go unacknowledged or incidents frequently become unowned.
- A service emits repeat notifications without state changes.

Compare against baselines for matching shift types, seasonality, and coverage models. Major releases or platform outages cause short-term spikes; examine multi-week trends and explanatory events before changing headcount.

When imbalance appears, diagnose root causes in order: alert quality, routing/ownership, service reliability, capacity, schedule design, staffing, and handoff workflow. Adding engineers to a rotation helps when needed, yet fixing one noisy rule or misrouted alert often cuts load far faster.

## 16. What an On-Call Load Dashboard Should Show

An effective dashboard combines executive overview with drill-downs:

| Dashboard Section | Contents |
|---|---|
| Org overview | New incidents, unique pages, engagement hours, and concurrent incidents |
| By team | Pages/coverage hour, incident count, ACK p50/p90, escalations |
| By shift | Day/evening/night load, weekends, shift start and end spikes |
| By time zone | Load by local hour, DST transitions, overlaps, and coverage gaps |
| By service | Top paging services, actionable ratios, notification repeats |
| Handoffs | Unclaimed incidents, ACK times, missing next actions |
| Alert quality | False positives, unowned alerts, fallback routes, suppression, and repeats |
| Coverage | Primary/secondary assignments, gaps, and understaffed shifts |

Support filtering by service, team, severity, region, shift type, and date range. Display both absolute counts and normalized rates—percentages alone hide tiny denominators.

Annotate major releases, maintenance windows, outages, and roster changes so viewers do not misinterpret spikes. Document metric definitions and data sources directly on every dashboard.

## 17. Example: Comparing Load Across Three Teams and Time Zones

Suppose over one week three regional rotations provide equal coverage hours:

| Team / Time Zone | Covered Hours | Unique Pages | Incidents | Engagement Hours |
|---|---:|---:|---:|---:|
| Asia / Asia-Ho_Chi_Minh | 168 | 42 | 18 | 24 |
| Europe / Europe-Berlin | 168 | 28 | 15 | 20 |
| Americas / America-Los_Angeles | 168 | 35 | 17 | 31 |

Page rates:

- Asia: 42 / 168 = 0.25 pages/coverage-hour.
- Europe: 28 / 168 ≈ 0.167 pages/coverage-hour.
- Americas: 35 / 168 ≈ 0.208 pages/coverage-hour.

Rough engagement occupancy over total coverage hours:

- Asia: 24 / 168 ≈ 14.3%.
- Europe: 20 / 168 ≈ 11.9%.
- Americas: 31 / 168 ≈ 18.5%.

These numbers alone do not prove the Americas team is overloaded. Also examine severity, incident complexity, concurrent responders on shift, local hours, concurrency, and whether shared incidents were counted across multiple teams. If Americas handled prolonged incidents caused by a shared dependency, review dependency ownership and cross-team support.

The calculation surfaces the right questions to investigate: why Asia saw more pages, why Americas spent more engagement hours, and whether incident timing aligns with team readiness across zones.

## 18. Periodic On-Call Load Review Cadence

A weekly or monthly review can follow this sequence:

1. Verify completeness of incident, page, shift, and time-zone data.
2. Separate repeat notifications from unique incidents.
3. Calculate pages per coverage hour, incident rates, and engagement time.
4. Slice results by team, shift, holiday, and time zone.
5. Inspect concurrent incidents, escalations, and incomplete handoffs.
6. Correlate against releases, maintenance, and major outages.
7. Diagnose load drivers: alert noise, routing, reliability, staffing, or handoffs.
8. Assign actions with owners and deadlines—fixing rules, updating ownership, adding overlap, or adjusting schedules.
9. Track impact in the following cycle.
10. Document decisions and rationale so schedules are never altered based on a single anomalous week.

Include team representatives and schedule managers in reviews. If one team constantly receives work outside its ownership, fix routing or ownership agreements instead of simply padding their rotation.

## 19. Fairness, Privacy, and Sustainability Principles

On-call load data influences schedules and human workload. Use it responsibly:

- Compare groups with comparable scope, coverage hours, and service tiers.
- Publish metric definitions and intended usage openly.
- Never use raw page counts to rank individual engineers.
- Distinguish load caused by service reliability from load caused by broken routing or processes.
- Restrict personal data access and retention windows per policy.
- Give on-call teams context and voice to explain unusual spikes.
- Fold qualitative feedback on fatigue, rest, and recovery into reviews.
- Audit night, weekend, and holiday distribution across multiple cycles, not a single week.
- Structure backup/secondary roles so one responder never juggles multiple severe incidents alone.

A schedule covering all 24 hours can still be unsustainable if one group consistently takes night shifts or awkward handoffs. Fairness does not mean identical page counts for every team; it means balancing capacity, ownership, local time, complexity, and rest.

## 20. Validating the Load Model Before Staffing Decisions

Before using dashboards to reshape rotations, validate these edge cases:

- One incident emitting multiple repeat notifications: incident count increments by 1; notification count tracks actual sends.
- One incident spanning two shifts: verify initial-owner attribution and per-shift engagement tracking.
- One incident engaging multiple teams: ensure organization-wide totals do not count it as multiple independent incidents.
- Page escalating to secondary after timeout: verify final claimant/role and escalation timestamps.
- Shift crossing midnight: group by `shift_id`, not calendar date alone.
- Shift in a DST-observing zone: distinguish elapsed hours from local wall-clock schedules.
- Unacknowledged handoff: verify ownership gaps are surfaced.
- Deduplicated alerts: never conflate notifications with interrupts or incidents.
- Reopened incidents: handle reopenings consistently per incident policy.
- Service ownership transfers: historical load remains tied to the owner at the time of the event.

Spot-check aggregated dashboard numbers against source incident timelines. If dashboard outputs cannot be reconciled against schedules, incident records, and notification logs, do not use them for staffing changes yet.

## 21. Checklist for Managing On-Call Load Across Shifts and Time Zones

**Data and Definitions**

- Are notifications, alert instances, pages, and incidents separated clearly?
- Are `incident_id` and `shift_id` stable?
- Are timestamps stored in UTC with IANA time zones?
- Are owner, severity, acknowledgment, engagement, and handoff logged?
- Are repeat notifications and reopened incidents categorized cleanly?

**Load Analysis**

- Are pages per coverage hour and incident rates calculated?
- Are engagement time and incident concurrency tracked?
- Are day/night shifts, weekends, and holidays analyzed separately?
- Are team/service comparisons normalized with fair denominators?
- Is shared-incident load separated from directly owned incident load?

**Coverage and Handoffs**

- Are primary and secondary roles assigned continuously?
- Are handoff overlaps and incoming owners clearly defined?
- Have DST transitions, local hours, and holidays been verified?
- Do fallback routes activate if a receiving team misses acknowledgment?
- Do open incidents carry next actions, deadlines, and escalation triggers?

**Governance and Improvement**

- Are periodic reviews held with team representatives?
- Are anomalous spikes annotated with context?
- Are metrics used to improve systems rather than rank individuals?
- Are personal access controls and data retention enforced?
- Does every improvement item have an owner and deadline?

Tracking on-call load across shifts, teams, and time zones reveals the real workload behind raw notifications. When you separate pages from incidents, normalize by coverage duration, account for engagement and handoffs, handle timestamps and time zones cleanly, and review metrics in team context, schedules can be tuned with evidence—yielding continuous coverage, fairer workload distribution, and sustainable incident response.
