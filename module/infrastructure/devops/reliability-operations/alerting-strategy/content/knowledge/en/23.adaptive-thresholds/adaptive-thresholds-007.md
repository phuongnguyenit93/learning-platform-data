# Controlling False Alarms During Valid Load Events

A sales campaign, registration opening, livestream, payday, or end-of-month batch job can cause sharp increases in request rate, CPU, connection counts, and queue depth. If alert thresholds rely solely on normal-day load levels, the system may flood warnings or pages even though operations are proceeding according to plan and the service continues to meet its SLOs. However, valid load does not mean safe load: an approved event can still exhaust connection pools, stretch queues, or cause errors for users.

In `DEVOPS_ALERTING_STRATEGY`, the goal is to distinguish fluctuations with a valid cause from signs that a service is losing its ability to serve. Event context must be added to baseline and adaptive-threshold evaluation while keeping guardrails for SLIs/SLOs, saturation, and user impact. A valid load event can change how capacity signals are interpreted; it must never be used as an excuse to disable all alerts for a service.

## 1. What Is a Valid Load Event?

A valid load event is a known activity with a verifiable source and scope that is expected to change demand or service usage patterns over a defined period. Examples include:

- Marketing running a campaign or releasing discount codes that drive higher website traffic.
- Ticket sales opening, course registration opening, or result announcements causing concurrent user spikes.
- End-of-day batch jobs, reconciliation, payroll runs, or reporting pipelines generating scheduled background load.
- An approved migration, reindex, or data backfill.
- A livestream or product announcement creating concentrated traffic at a specific time.
- A planned rollout or load test bounded to a specified environment.

To qualify as valid, an event must have an owner, start/end times, affected services and regions, a load forecast, a verification source, and a capacity plan. A traffic spike observed only in metrics without a verifiable source must never automatically be labeled a "planned event." Traffic from bots, abuse, credential stuffing, or retry storms can generate massive load without representing valid demand.

## 2. Distinguishing Valid Load from a Healthy Service

Two questions must be answered independently:

1. **Is the demand valid and expected?** Check event calendars, batch schedules, change records, traffic sources, owners, and scope.
2. **Is the service handling that demand safely?** Check success rates, latency, SLO burn, saturation, queue age, dependencies, and headroom.

An event can be valid yet still overload a service. For example, an approved ticket sale quintuples traffic, exhausting the database pool and driving up payment failures. That is a page-worthy incident even though the load driver is valid.

Conversely, CPU reaching 85% during a campaign can simply be expected utilization if p95 latency, error ratio, and queue age remain stable, autoscaling has headroom, and no resource limit is imminent. That signal may still deserve logging or capacity monitoring, without waking the on-call engineer.

## 3. Separating Demand, Capacity, and Service Impact Alerts

Do not use a single alert to represent three different concerns:

| Signal Group | Question | Examples | Usually Appropriate Response |
|---|---|---|---|
| Demand/load | Has incoming work changed unusually? | Request rate, event count, batch arrival rate, concurrency | Informational or capacity watch if load is valid |
| Capacity/saturation | Does the system still have capacity to process work? | CPU throttling, pool waiters, queue age, disk/network saturation | Ticket or page depending on saturation level and degradation speed |
| User impact / SLO | Are users experiencing slow, failing, or wrong results? | Error ratio, p95/p99, transaction success, SLO burn rate | Page per urgency and impact, even during a valid event |

Rising demand is a cause or context. Capacity saturation indicates the system is approaching or hitting limits. User impact is the outcome to protect. Alert routing should keep these three layers separate so an event label never inadvertently suppresses critical alerts.

## 4. Verifying Events Before Using Them as Alert Context

Verification sources can include change management, event calendars, marketing campaign systems, schedulers, batch orchestration, or internal workflows. An event record should contain:

| Field | Purpose |
|---|---|
| `event_ref` | Stable reference ID in the event management system |
| `event_type` | Campaign, batch, migration, launch, load test, etc. |
| `owner_team` | Team responsible for the plan and response |
| `services` | List of affected services or services expecting higher load |
| `regions` | Authorized region/cluster scope |
| `starts_at` / `ends_at` | Expected window in UTC |
| `expected_load_profile` | Request rate, concurrency, job arrival, or expected increase |
| `capacity_plan` | Prepared replicas, quotas, pools, queues, and headroom |
| `approval_ref` | Change/approval reference if required |
| `fallback_contact` | Person/team to contact if load exceeds plan |
| `confidence` | Certainty level of forecast or verification source |

Only approved events currently inside their active window may be used as context. Expired events must automatically become inactive; never keep a planned-load label indefinitely. If the event calendar source is unreachable or data is stale, set status to `unknown`—never assume the event remains valid by default.

## 5. Choosing Baselines Matched to the Load Type

A baseline describes normal or expected operating levels in a specific context. Good baselines compare equivalent periods rather than taking one global average across all hours and days.

| Load Pattern | Appropriate Baseline | Why |
|---|---|---|
| Business-hour traffic API | Same hour across equivalent business days | Avoids comparing peak hours with overnight hours |
| Website with weekly day-of-week cycle | Same weekday and hour slot across recent weeks | Weekends and weekdays behave differently |
| End-of-month batch jobs | Similar end-of-month runs and same job phase | Avoids comparing end-of-month reconciliation to normal days |
| Known-scale campaigns | Event-specific forecast and similar past campaigns | Demand can differ completely from normal baselines |
| New service or recently redesigned architecture | SLO/capacity model, canary, and comparable peer services | Short history cannot yield a stable learned baseline |
| Seasonal or holiday traffic | Comparable seasons/holidays adjusted for trend | Short recent windows may be unrepresentative |

Do not merge data across regions, routes, or tenant tiers with different behaviors if doing so distorts the baseline. A large region can mask spikes in a small region; a write API can have a very different profile from a read API.

## 6. Historical Window Length and Seasonality

Lookback windows must be long enough to cover repeating cycles, yet not so long that baselines lag behind genuine system changes.

- **Hours to days:** reacts quickly to recent changes, but is easily distorted by a recent incident or one unusual day.
- **Two to four weeks:** covers day-of-week cycles; suits workloads with fairly stable weekly behavior.
- **Multiple months:** useful for monthly trends, paydays, or seasonality, but requires handling drift and architectural shifts.
- **Comparable events:** use history from campaigns or batches of the same type, scale, and phase rather than raw calendar data.

A baseline for Monday 10:00 should compare against 10:00 on comparable Mondays. Comparing directly against a 24-hour average makes valid daytime traffic look anomalous solely due to day/night cycles.

For batch jobs, baselines should compare phase by phase: start-up, scan, transform, write, and drain. A job may generate CPU bursts during transform, while queue age or completion time is the signal reflecting business risk.

## 7. Using Same-Time Baselines

For metrics with weekly cycles, an `offset 1w` query compares current values to the same time last week. Example:

```promql
service:request_rate:rate5m
```

Comparing against the same time last week:

```promql
service:request_rate:rate5m
/
clamp_min(service:request_rate:rate5m offset 1w, 1e-6)
```

This is a single-week comparison—useful as a simple signal, yet vulnerable if the prior week held an unusual event. Dashboards can plot multiple historical series via `offset 1w`, `offset 2w`, `offset 3w`, and `offset 4w`, then compute medians/quantiles via recording rules or controlled transformations. Never label an average across an entire 28-day span as a "same hour of week" baseline: that window mixes peak and off-peak hours together.

Example rough baseline expression for a metric without strong seasonality:

```promql
quantile_over_time(
  0.5,
  service:request_rate:rate5m[14d] offset 1d
)
```

This expression takes the median over a 14-day window ending one day ago; it does not filter by matching weekday/hour. Use it only when the metric is normalized or intra-window cycles do not cause large distortions. For clear seasonality, build baselines by equivalent time slots or use dedicated models/recording rules.

## 8. Using Robust Statistics Instead of Simple Means

A short spike or past incident can pull up a mean and widen baselines excessively. Median and median absolute deviation (MAD) are far more resilient to outliers:

\[
\text{Median} = \operatorname{median}(x_1, x_2, \ldots, x_n)
\]

\[
\text{MAD} = \operatorname{median}(|x_i - \text{Median}(x)|)
\]

For metrics where high values are anomalous, a reference statistical upper threshold can be:

\[
T_{upper} = \text{Median} + k \times 1.4826 \times \text{MAD}
\]

The factor 1.4826 scales MAD to approximate standard deviation when data is nearly normal. Calibrate `k` to your false-positive budget, metric type, and service criticality. Request rates are often right-skewed or seasonally distributed; never assume a normal distribution fits by default.

Other options include historical percentiles, EWMA, Holt-Winters, or seasonal forecasting models. Greater complexity is not automatically better: verify stability, explainability, update lag, and missing-data behavior.

## 9. Baselines Must Have Safety Limits

Adaptive baselines identify expected operating levels, yet must never raise every threshold indefinitely as load climbs. Use two layers:

1. **Adaptive threshold:** detects deviations from the current context's baseline.
2. **Hard guardrail:** fixed or SLO/capacity-approved limits that never loosen based on history.

For example, for CPU you can track deviations relative to an event baseline while keeping hard saturation thresholds, CPU throttling, queue age, and user-impact alerts active. For latency, SLO limits must remain intact; never let p95 double during a campaign and allow the model to learn high latency as normal.

For metrics where high values are bad, adaptive thresholds can be capped by a hard ceiling. For metrics where low values are bad, enforce a lower guardrail. Exact formulas depend on the metric; what matters is that baselines never override SLO targets or safety boundaries.

## 10. Never Learn Baselines from Incident-Contaminated Data

If a model updates baselines continuously during a service outage, it can learn the outage as normal. Define which data is allowed into training/updates:

- Exclude confirmed incident intervals or severe SLO violations.
- Tag maintenance, load tests, migrations, and abnormal events.
- Do not feed data from failed rollouts or degraded regions into healthy baselines.
- Retain valid event data separately if building event-specific profiles, and only when that event met SLOs without dangerous saturation.
- Require review whenever a baseline jumps abruptly or climbs continuously.
- Store model/window versions so threshold changes remain explainable.

Do not automatically delete every spike from history. A spike may be real demand useful for capacity planning. Classify history into `normal`, `planned event`, `incident`, `maintenance`, and `unknown`, each with its own usage policy.

## 11. Evaluating Valid Load via Forecasts vs. Actuals

Event plans usually include forecasts, yet actual load can diverge. Compare:

- Actual request rate/concurrency against phase-by-phase forecasts.
- Worker/queue arrival rates against completion rates.
- CPU/memory/network utilization against the capacity plan.
- Autoscaling desired replicas against ready replicas and scale-up time.
- Database connection usage against pool limits and database capacity.
- Error ratio, p95/p99 latency, and business success against SLOs.
- Traffic distribution across regions/AZs against routing plans.

If actual load significantly exceeds forecast, the event may still be valid while the capacity plan is no longer adequate. Alert on forecast deviation and headroom. If actual load is below forecast yet error ratios climb, the cause likely lies in a dependency or regression rather than overload.

### Example

A campaign forecasted 20,000 requests/minute, but actual traffic hits 35,000. CPU reaches 90%, the autoscaler requests more replicas, yet only half of new replicas become Ready. Queue age rises and p95 latency approaches SLO. The event is valid, but scaling capacity is falling behind. Page the owner if SLOs or deadlines are threatened while addressing autoscaling/capacity.

## 12. Tiering Alerts During Active Events

A reference response matrix:

| Event Context | Resource Signal | User Impact / SLO | Classification and Action |
|---|---|---|---|
| Verified | High CPU, headroom intact, queue stable | SLIs normal | Informational/capacity watch; no page |
| Verified | Rising CPU/pool usage and shrinking headroom | SLIs still normal | Ticket or warning with owner; monitor closely |
| Verified | Queue age rising, autoscaling lagging | Business deadline at risk | Page per journey/job urgency |
| Verified | Pool exhausted or dependency saturated | Error ratio/latency breaches SLO | Page despite valid event |
| Unverified | Traffic spike, unknown source | SLIs starting to degrade | Do not mark planned; investigate as anomaly |
| Ended | Resources still high or queue not drained | SLIs not yet recovered | Keep alerting; event expiry grants no exemption |
| Verified | Actual load far above forecast | No SLO breach yet, headroom nearly gone | Capacity warning/ticket; escalate if degradation accelerates |

## 13. Creating Time-Bounded Event Context

An event context metric can indicate that a service/region is inside an approved load window. Example:

```text
planned_load_event_active{
  service="checkout",
  region="region-a",
  event_class="campaign",
  owner_team="checkout-oncall"
} 1
```

Metrics should carry only non-sensitive metadata; never put high-cardinality event IDs on every time series. Event references and forecast details belong in annotations or an event catalog system.

Rules for event context:

- Emit `1` only after verification/approval and once `starts_at` is reached.
- Automatically revert to `0` after `ends_at` plus any defined grace period.
- Expose freshness or event-source health metrics to catch stale context.
- Match service/region scope accurately; never tag an entire module when only one region has an event.
- Handle overlapping events cleanly; one event ending must never turn off context for another still-active event.
- Never allow applications to self-declare event context from request headers or client-controlled labels.

If the event catalog is unreachable, never auto-loosen thresholds. Keep hard guardrails active and set context state to `unknown`.

## 14. Using Event Context to Downgrade Capacity Alerts Without Masking User Impact

High resource usage during an event can be classified as an informational alert when other health conditions remain good. Illustrative PromQL:

```promql
(
  service:cpu_utilization:ratio > 0.85
)
and on (service, region)
(
  planned_load_event_active == 1
)
and on (service, region)
(
  service:error_ratio:rate5m < 0.01
)
and on (service, region)
(
  service:p95_latency_seconds:rate5m < 0.5
)
and on (service, region)
(
  service:queue_oldest_age_seconds < 30
)
```

This generates a signal for "high CPU during event while service remains responsive." It can route to a dashboard/capacity watch or a ticket per policy. Recording rule names and labels must be defined consistently.

User-impact alerts must exist independently without relying on `planned_load_event_active`:

```promql
(
  service:error_ratio:rate5m > 0.02
)
or
(
  service:p95_latency_seconds:rate5m > 1
)
or
(
  service:queue_oldest_age_seconds > 120
)
```

In production, separate alerts by SLI and urgency, apply multi-window/burn-rate rules for SLOs, and add appropriate `for` durations and sample-volume guards. Numbers here are illustrative only. Never add `unless planned_load_event_active` to an SLO page to ignore errors during an event. Valid load does not reduce users' right to working service.

## 15. Applying Inhibition and Grouping with Proper Scope

Grouping can consolidate multiple instances in the same event/service/region to reduce duplicate notifications. Pick labels reflecting shared ownership and action; avoid grouping two regions with different capacity, dependencies, or owners.

Inhibition should suppress child alerts only when a higher-level alert represents the same root cause within the same failure domain. For instance, a "CPU high on pod" alert may be inhibited by a confirmed "node saturation" alert. Never inhibit SLO, business-failure, or queue-deadline alerts simply because event context is active.

Silences apply only to known scopes with an owner, reason, and expiration. An event calendar must never auto-create broad service-wide silences. If time-bounded suppression is needed for a specific noisy signal, keep independent user-impact alerts active and verify post-event.

## 16. Preventing Baselines from Drift Due to Prolonged Events or Model Shifts

A multi-day campaign can gradually push up a rolling baseline. Left unchecked, the system treats event load as permanent normal and misses later capacity degradation.

Safeguards:

- Use separate event-specific baselines without overwriting normal baselines.
- Time-bound event profiles and require owner confirmation to extend.
- Preserve normal baselines for post-event comparison and capacity planning.
- Monitor drift: steadily rising baselines, sharp median/MAD shifts, or growing forecast errors.
- Never update models from incident periods or when SLO burn exceeds limits.
- Post-event, verify queue drain, resource recovery, and latency before closing out.
- If traffic patterns change permanently from product growth, create a reviewed new baseline version rather than silently adapting minute by minute.

## 17. Handling Low Traffic and Sample Size

At low traffic, a few failed requests cause error ratios to swing sharply. A 50% rate from 2 requests is not equivalent to 50% from 20,000 requests. Require sample-volume guards, confidence intervals, or longer windows to curb false positives.

However, do not let minimum traffic thresholds hide alerts on vital transactions. A low-frequency yet high-impact journey, such as admin authentication or high-value payments, needs dedicated SLIs/business signals. Synthetic probes also detect failures when organic traffic is low.

Count-based baselines require checking distributions and exposure. Comparing raw request counts across two days with differing durations or user bases can mislead; use rates per second, per active user, or per eligible transaction where appropriate.

## 18. Dashboards for Valid Load Events

An event-aware dashboard should have four sections:

1. **Event context:** event ref, owner, approval, start/end, event class, expected load profile, and calendar-source health.
2. **Demand vs. forecast:** actual request rate/concurrency, arrival rate, campaign phase, traffic source, and forecast deviation.
3. **Capacity/headroom:** CPU/throttling, memory, pool usage, queue depth/age, autoscaler desired/ready replicas, and database/storage/network limits.
4. **Service health:** success/error ratio, p95/p99, business completions, SLO burn rate, synthetic checks, and dependency health.

All panels must share the same timezone, service/region scope, and time range. Annotate event start/end, deployments, scaling actions, and incidents on timelines. Dashboards must clearly indicate when event metadata is stale or missing; never let an empty panel look like "no event."

## 19. Runbook Before, During, and After Events

### Before the Event

1. Verify event owner, timing, services, regions, and approval.
2. Select normal baselines and comparable event baselines; document forecasts and confidence.
3. Check SLOs, capacity, autoscaling, quotas, database pools, queues, and dependencies.
4. Prepare dashboards, synthetic probes, escalation contacts, and fallbacks.
5. Run approved load tests or rehearsals within authorized scope.
6. Confirm alert routing: demand/capacity warnings reach owners while user-impact pages remain active.

### During the Event

1. Compare actual load against forecast across each phase.
2. Monitor SLIs/SLOs, saturation, queue age, autoscaling readiness, and dependencies.
3. Separate valid load surges from abnormal sources or abuse.
4. Escalate response if user impact, deadlines, or hard guardrails are breached.
5. Record scaling actions, traffic shifts, threshold changes, and approvers.
6. Never extend event context without owner confirmation.

### After the Event

1. Confirm the event window ends and context expires automatically.
2. Monitor queue drain, retry backlogs, resource recovery, and SLIs.
3. Restore thresholds and routing per policy; leave no stale suppressions behind.
4. Verify alerts fire and resolve properly with no stale context metrics.
5. Compare forecast against actuals, documenting bottlenecks and capacity gaps.
6. Update event-specific baselines under review; keep incident data out of healthy baselines.

## 20. Common Mistakes

- **Silencing all alerts during a campaign:** hides checkout failures and SLO breaches alike.
- **Assuming approved events are safe events:** overlooks insufficient capacity.
- **Using one baseline across all hours:** generates seasonal false positives.
- **Training baselines during outages:** gradually treats degraded states as normal.
- **Accepting unverified event labels:** lets abnormal traffic self-declare as planned load.
- **Lacking expiry on event context:** leaves suppression active after the event ends.
- **Merging multiple regions into one baseline:** hides regional incidents or load skew.
- **Watching only CPU:** misses pool wait times, queue age, database latency, or business failures.
- **Watching only error ratios:** small sample sizes distort ratios and hide rare critical transactions.
- **Skipping forecast deviation checks:** actual load far exceeds plans without notice.
- **Failing to restore thresholds post-event:** leaves loosened thresholds active without review.
- **Using silences instead of event context:** loses audit trails, ownership, and distinction between suppression and resolved alerts.

## 21. Testing False-Alarm Controls During Events

Tests must verify both reduced false positives and preserved detection of real incidents:

1. **Valid campaign, healthy service:** raise test traffic; verify demand/capacity informational alerts appear without paging solely on request rate.
2. **Valid campaign with high CPU:** confirm capacity alerts carry event context while hard saturation guardrails remain active.
3. **Valid campaign causing SLO violation:** push p95/error ratio past limits; verify pages still fire despite active event context.
4. **Forecast exceeded:** drive actual load above plan; confirm forecast-deviation alerts notify owners.
5. **Unapproved event:** trigger a traffic spike without event context; verify the system does not auto-label it as planned.
6. **Expired event:** keep load high past `ends_at`; verify context becomes inactive and normal alert logic resumes.
7. **Stale event metadata:** stop the calendar source; confirm context turns `unknown` and thresholds do not loosen.
8. **Overlapping events:** run two differently scoped events; verify one ending does not disable active context for the other.
9. **Prolonged batch job:** push queue age past deadlines; verify business-impact paging fires despite valid scheduling.
10. **Retry storm/abuse:** inject traffic surges without an event source; confirm classification as an anomaly.
11. **Low sample volume:** inject a few failed requests; confirm sample guards block ratio pages while synthetic/business-critical checks catch errors.
12. **Baseline contamination:** inject incident windows into test data; verify training excludes or tags them rather than learning incidents as normal.
13. **Regional imbalance:** spike only one region; verify baselines and event context do not spill into other regions.
14. **Recovery:** end the event and restore SLIs; verify thresholds, routing, and event dashboards return to standard state.

After drills, measure non-actionable pages, mistakenly suppressed SLO incidents, forecast errors, queue deadline misses, stale event contexts, percentage of events with owners, and post-event config restoration time. The goal is fewer pages from expected load without missing user-facing incidents.

## 22. Load Event and Alert Policy Specification Template

```text
Event reference / event type:
Owner team / approver / fallback contact:
Service / environment / region:
StartsAt / EndsAt (UTC):
Verification source and approval status:
Expected request rate / concurrency / job arrival:
Phases and time-based forecasts:
Normal baseline used for comparison:
Event-specific baseline and reference data:
Forecast confidence / acceptable error margin:
Capacity plan / headroom / autoscaling readiness:
Database, pool, queue, and dependency limits:
Non-negotiable SLI/SLO hard guardrails:
Reclassified resource thresholds:
Demand / capacity / user-impact alerts:
Routing and escalation owners:
Escalation or paging conditions:
Event context expiry and stale-metadata handling:
Dashboards, runbooks, and synthetic probes:
Event close-out plan and threshold restoration:
Test scenarios and results:
Post-event forecast, bottleneck, and follow-up review:
```

Before letting event context influence alerting, verify the event source and owner; pick baselines matching cycle, service/region, and load class; separate demand from capacity and user impact; preserve SLOs and hard guardrails; time-bound context; exclude incidents from training data; and test that pages still fire when users are impacted. A valid load event explains why the system is busier than usual, but only service health evidence proves users are being served safely.
