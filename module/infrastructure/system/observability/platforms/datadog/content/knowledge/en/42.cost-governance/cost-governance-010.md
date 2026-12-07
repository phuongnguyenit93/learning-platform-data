# Setting Growth Alerts and Reviewing Unneeded Data

Observability costs shift with how systems generate, collect, and consume data. Customer growth can legitimately increase usage; a forgotten debug flag can draw a very similar upward curve. Good alerts help operations teams spot changes early, identify who is accountable, and decide what to adjust.

In Datadog, this involves metrics, logs, APM traces, infrastructure, and running checks. Governance aims to keep enough data to detect incidents and investigate errors and latency while avoiding paying for signals that no longer serve a concrete need. This lesson builds an operational loop: measure the right quantities, alert with context, review usage value, change in small scopes, and verify outcomes.

## 1. Two questions to answer together

Growth monitoring answers: "Which data or cost is rising, since when, and is it within plan?"

Data reviews answer: "Whom does this signal still help make which decision, at its current granularity and retention?"

Answering only the first generates noisy alerts with little action. Answering only the second misses sudden spikes between review cycles. Both activities share information on product, scope, owner, and usage purpose.

For example, logs double after a deployment. The team must distinguish at least three possibilities:

- Business traffic doubled while log volume per request stayed flat.
- Traffic stayed flat while the app started logging extra payloads or debug messages.
- The same source is being sent twice by two collection paths.

Three root causes can produce the exact same total usage figure yet lead to three different decisions: update capacity plans, fix emission config, or remove duplicate collection.

## 2. Identify the exact subject of an alert

Before opening the monitor builder, write a description complete enough for someone else to rebuild the measurement:

| Component | Question to answer | Illustrative example |
| --- | --- | --- |
| Product and usage dimension | Measuring ingestion, indexing, resources, or runs? | Logs ingested bytes |
| Unit | Bytes, GB, host, span, run, or currency? | Decimal GB |
| Scope | Which organization, environment, service, or team? | Payments team test organization |
| Window | Volume in one hour, current rate, or month-to-date? | Volume of each complete hour |
| Comparison baseline | Plan cap, same hour last week, or historical pattern? | Equivalent hours prior to change |
| Owner | Who investigates and who can fix the source? | Checkout service owning team |
| Response | What to do when threshold is breached? | Verify deploy and log level |

Labels in the table represent an operational design. Include tags in queries only when the source metric actually carries them; do not assume every estimated usage metric includes `service`, `env`, or `team`.

A phrase like "alert when Datadog rises 30%" lacks its measurement target. A complete statement reads: "Monitor ingested log volume in the selected scope; evaluate completed hourly windows; open an investigation when growth is significant against equivalent hours and the absolute increase is large enough to warrant action."

## 3. Use two signal layers with different update speeds

Datadog's estimated usage metrics support near real-time tracking and spotting post-deploy changes. They are estimates and may differ from billable usage. When querying this metric family, Datadog instructs using `sum` for space aggregation because data may split across multiple timeseries. For instance, `datadog.estimated_usage.hosts` reflects distinct hosts seen in the last hour. [Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/)

Accordingly, organize two layers:

| Layer | Operational purpose | Appropriate decision |
| --- | --- | --- |
| Fast-updating usage | Detect abnormal increases or drops in sources | Inspect deploys, collectors, tags, sampling, log levels |
| Billable usage and cost data | Reconcile outcomes by billing dimension and cycle | Review plans, attribution, and actual impact |

Do not ascribe invoice-level precision to the first layer. Do not wait for the second layer before investigating a fast-growing source.

Bill Overview distinguishes estimated cost to date from projected end-of-month total while letting you filter by billing dimension and billing period. When using that page, keep usage dimensions and comparison periods consistent to tie outcomes back to alerts. [Bill Overview](https://docs.datadoghq.com/account_management/plan_and_usage/bill_overview/)

Cloud Cost monitors require Cloud Cost Management setup. Monitor types based on finalized billing data carry a 48-hour evaluation delay under current documentation. Separate real-time capabilities for estimated cost sources do not mean all Datadog cost data updates instantaneously. [Cloud Cost Monitor](https://docs.datadoghq.com/monitors/types/cloud_cost/)

In runbooks, document the latest timestamp each data source covers. If a change occurred this morning, cost charts not yet reflecting it may simply reflect data latency.

## 4. Pick detection types by the question to answer

Datadog offers threshold monitors against fixed limits and change monitors for absolute or percentage shifts. Time aggregation inside a monitor can be average, min, max, or sum; that choice determines the value compared against the threshold. [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/)

The following table guides usage-governance design, not default settings:

| Need | Approach | What to verify |
| --- | --- | --- |
| Clear plan limit | Threshold | Are threshold units and windows exact? |
| Detect step jumps after changes | Change | Is the prior baseline representative? |
| Usage has daily or weekly rhythm | Anomaly | Is there stable history and periodicity? |
| Need lead time before planned limit | Forecast | Is the trend durable enough to project? |
| New source lacking history | Initial threshold plus manual review | Who tunes it after observation? |

You do not need every monitor type on every product. Start from the highest-priority question and add monitors when a specific visibility gap appears.

An absolute threshold spots scale; a change signal spots growth speed. If both route to the same place, note they may describe the same event so teams do not launch two separate investigations.

## 5. Distinguish space aggregation from time aggregation

Suppose at one point in time, usage splits across three independent series representing three sub-scopes. Summing series asks: "What is the total across these scopes right now?"

Then, averaging those summed points over an hour asks a different question: "During that hour, what was the average scale?"

Example planned configuration for a gauge metric:

```text
Source metric: datadog.estimated_usage.hosts
Display query: sum:datadog.estimated_usage.hosts{*}
Scope: selected organization, data scope verified
Space aggregation: sum
Time aggregation: average
Illustrative evaluation window: 1 hour
Illustrative threshold: greater than 120 hosts
```

The threshold 120 solely explains how to read it. Here, breaching means the query's average value across the window exceeded 120. It does not mean every point exceeded 120, is not total host-hours, and is not end-of-period billable hosts.

For rate data, obtaining total volume in a window requires converting accurately by time and metric type. For data already expressed as interval volume, summing a second time improperly skews results. Before using `sum`, rollups, or count/rate conversions, inspect source metadata and descriptions.

A practical sanity check is picking a short window with known volume, calculating a manual reference value, and comparing against the query. If 10 minutes produced roughly 1 GB yet the query returns 60 GB, fix the aggregation before setting thresholds.

## 6. Combine relative growth and absolute impact

For two equivalent windows, let:

```text
U_now  = usage in current window
U_base = usage in reference window
Delta  = U_now - U_base

Growth_percent = 100 × Delta / U_base, when U_base > 0
```

Example:

| Baseline | Current | Increase | Growth | Operational note |
| --- | --- | --- | --- | --- |
| 0.01 GB/hr | 0.03 GB/hr | 0.02 GB/hr | 200% | High percentage, tiny scale |
| 100 GB/hr | 130 GB/hr | 30 GB/hr | 30% | Absolute increase worth investigating |
| 0 GB/hr | 2 GB/hr | 2 GB/hr | Undefined | New source, inspect separately |

An illustrative policy may require both relative growth and absolute increase to reach actionable levels. This is business logic that must map into query capabilities or combined monitors; do not assume a percentage threshold input box automatically enforces an absolute floor.

If a combined condition cannot yet be expressed cleanly, use one explainable alert and put the secondary check into the runbook's triage step. Document that so responders understand why an alert gets deprioritized.

Never replace a zero denominator with an arbitrary tiny number just to keep division running. When baseline is zero, handle as a new source; when baseline lacks data, handle as missing data.

## 7. Compare equivalent windows

A valid comparison window matches in length, time of day, scope, and data status. Comparing the first 10 minutes of the current hour against the entire prior hour fabricates a drop. Comparing Monday peak against early Sunday morning can trigger false alarms.

In practice:

1. Select completed windows per the measured source.
2. Use the same timezone and time conventions.
3. Keep scope and groupings unchanged.
4. Check whether deploys, campaigns, batch schedules, or holidays distorted the reference window.
5. Document known exceptions with explicit end dates.

A two-day campaign should not become an excuse to mute alerts indefinitely. Adjust plans or triage scopes temporarily, provided you know when normal rules resume.

For month-to-date cumulative totals, values inherently climb over time and reset at month boundaries. Directly comparing last month's final value with this month's start answers the wrong question. Separate daily increments, period-to-date totals, and projections; label each chart clearly.

## 8. Use anomaly and forecast when baseline data fits

Anomaly monitors use historical data and can model trends plus daily or weekly seasonality. New metrics may perform poorly because they lack history. The editor provides Historical View and Evaluation Preview to observe model behavior before choosing trigger conditions. [Anomaly Monitor](https://docs.datadoghq.com/monitors/types/anomaly/)

For strongly periodic usage, inspect periods where teams already know the cause: a normal day, a buggy deploy, and a planned traffic spike. Ask whether the proposed setup helps responders distinguish those three cases. If every week pages on the same legitimate batch job, revisit scope and reference cadence.

Forecast monitors project future values with confidence bounds; they suit sustained trends or recurring patterns better. Evaluation Preview displays both historical data and projected paths, revealing expected threshold crossings. [Forecast Monitor](https://docs.datadoghq.com/monitors/types/forecasts/)

A forecast showing usage hitting plan limits in a week buys time to investigate. That projection still assumes behavior continues similarly. One change to sampling, schedules, or tag values can invalidate prior assumptions.

Do not interpret every forecast curve as an invoice forecast. Discussing costs requires billing units, commitments, included allowances, and actual cost data. Technically, start by forecasting usage quantities and stating that limitation explicitly.

## 9. Leave reaction lead time before hitting plan limits

Thresholds help only when teams still have time to act. Simple planning equation:

```text
Required lead time =
  data latency
  + detection and triage time
  + investigation time
  + change rollout time
  + verification time
```

These components must reflect how the team actually operates. A config tweak taking minutes differs from an instrumentation fix needing a release pipeline.

If data grows 10 units per day and fixing it takes three days, alerting right at the limit arrives too late. Set earlier warning thresholds or add trend tracking to preserve runway. This plans under an assumed growth rate and does not guarantee the rate holds steady.

Separate alerts for business-hours review from cases needing immediate paging. Legitimate usage growth needing budget updates can enter a review queue. Unbounded logging loops paired with operational degradation may need immediate escalation. Responders must know escalation criteria.

## 10. Design freshness, no-data, and recovery handling

Falling usage can mean successful optimization, yet it can also mean collectors stopped sending. Thus, a falling chart needs checks confirming data still arrives on schedule and observability features still work.

For each source, define:

| State | How to read | Action |
| --- | --- | --- |
| Fresh data present, usage dropped as expected | Likely outcome of change | Run quality checks |
| Latest datapoint too old | Current usage unknown | Inspect collection pipeline or emitter |
| Query has no series after filter edit | Possible scope or tag error | Verify query and scope |
| Source decommissioned as planned | Intentional change | Close out after verifying dependencies |
| Cost flat, usage dropped | May await update or differ in billing rules | Check right cycle and billing dimension |

Datadog supports evaluation delay to shift the evaluation window back by a configured lag. Use it when source latency is justified, and re-verify window semantics afterward. [Monitor Configuration](https://docs.datadoghq.com/monitors/configuration/)

Never backfill missing data with zeros just to keep charts smooth. Treat absence as zero only when source semantics allow it and reporting health is confirmed.

Recovery needs clear meaning too. For thresholds, you can set recovery thresholds lower than alert thresholds where supported, then check previews and actual configs. Process-wise, require an observation period before closing work. A recovered monitor does not prove root cause was fixed or signal quality remains intact.

## 11. Group by scopes with actionable ownership

An organization-wide alert detects total spikes yet hides who should fix them. Alerting per pod or request spawns too many short-lived groups.

Choose scope by who actually holds edit authority:

- Service owners can change log levels or instrumentation for their service.
- Platform teams can fix shared collection pipelines and tag standards.
- Organization admins can investigate billing dimensions and top-level attribution.
- Check owners can review test schedules and coverage.

If source data carries matching dimensions, group by them. If not, keep the monitor at the level the source supports and add drill-down links to richer datasets. Never build plausible-looking filters that fail to match the metric: empty queries silence signals instead of routing accountability.

Each monitor needs a primary owner and a fallback queue when ownership is unassigned. An "unallocated" or missing-team value should trigger ownership cleanup, never be read as zero usage.

## 12. Notifications must contain the next decision

An alert saying only "high usage" forces responders to rebuild full context. Useful content includes metric, scope, window, baseline, start time, and first step.

The template below is illustrative; bracketed placeholders must be replaced with values or template variables supported by the active monitor type:

```text
Title: Ingestion growth requires review — [scope]

Metric: [usage unit, data source]
Evaluation window: [time, timezone, delay]
Current: [value and unit]
Baseline: [value, reference window]
Increase: [absolute and percentage if defined]
Data covered through: [timestamp or source link]

Assigned owner: [team]
Known context: [deploy, batch, campaign if any]
First step: verify scope, freshness, and changes near growth onset.
Investigate: [usage dashboard] [runbook] [change history]
Done criteria: root cause clear, action owned,
usage stabilized, and quality checks passed.
```

Never place log payloads, credentials, or user data inside cost notifications. A scoped query link suffices for authorized responders to continue.

Re-notification rules should tie to unfinished work. Once someone acknowledges and works an issue, post progress and next check-in time. Prevent duplicate alerts from causing teams to tweak sampling or filters independently without coordination.

## 13. Six-step growth investigation runbook

### Step 1: verify the measurement

Check the metric or cost table, unit, scope, latest timestamp, aggregation, and window. Cross-check against a suitable control source, such as event counts at the source or an alternate view of the same quantity.

If the query is wrong, fix the measurement and document why. Never start cutting data just to push an inaccurate chart below threshold.

### Step 2: isolate contributors

Split totals across available dimensions to find the biggest growth contributors. Look at both absolute scale and delta. A large steady service is often less relevant than a small service spiking suddenly.

Keep an ungrouped total line as a control. When changing groupings or filters, check whether parts reconcile to the total under identical conditions. Discrepancies can reveal missing tags, wrong scopes, or measurement shifts.

### Step 3: compare against business demand

Compare against requests, jobs, transactions, or active resources. Pick a denominator sharing scope and window:

```text
Data intensity =
  data volume in window
  / work units in same window
```

This is a diagnostic indicator. It does not replace billable usage. When the denominator is zero or missing, never output a fake ratio; inspect background emitters, non-request jobs, or data gaps.

If requests rose 80% and logs rose 85%, growth is likely demand-driven. If requests stayed flat while logs rose 200%, check log volume per unit of work first.

### Step 4: correlate timestamps with changes

Look for deploys, config changes, new collectors, new tags, new schedules, or expanded environment scopes. Time coincidence is a hypothesis to test, not proof of causality.

For example, a new tag may appear right when custom metrics surge yet hold very few distinct values. Check cardinality or the active usage model's units and actual emitters.

### Step 5: choose one small measurable change

Record the target, before/after configs, expected outcome, stop criteria, and rollback steps. Prefer dropping a verified duplicate path or disabling debug logging on one service before rolling out broad policies.

Avoid editing multiple layers simultaneously unless essential: cutting app logs, altering indexes, and changing retention at once obscures what caused which effect.

### Step 6: verify and close the loop

Observe usage after sufficient windows and latency delays; run pre-defined quality checks. Then reconcile against billing data once that source updates.

Close with root cause, changes applied, affected scope, owner, and evidence. When growth is legitimate, closing can mean updating budgets and thresholds with rationale and next review date.

## 14. Build a candidate list for data review

Not every optimization candidate causes a spike. Redundant sources can sit flat at high levels for months. Hence, run periodic reviews outside alerting.

Metrics Catalog shows metadata, tags, sources, and related assets; it helps locate large or fast-growing metrics. Query Activity flags metrics unqueried over 30, 60, or 90 days. However, a metric still counts as used if present in an asset even when that asset was not queried recently. [Metrics Catalog](https://docs.datadoghq.com/metrics/catalog/)

Use those signals to gather candidates, then collect more evidence:

| Candidate sign | Hypothesis to verify | Who to involve |
| --- | --- | --- |
| No recent queries | Need expired or usage cycle is long | Owner and on-call |
| Metric has many new tag values | Overly granular dimension exists | Instrumentation team |
| Debug logs steadily high | Temporary flag never expired | Application team |
| Same event arrives via two paths | Duplicate collection | Platform team |
| Decommissioned test environment | Collector or test schedule still running | Environment owner |
| Traces or logs only for an old investigation | Temporary need ended | Investigation lead |
| Periodic check hitting legacy routes | Test no longer represents live flow | Experience owner to protect |

A metric unqueried for 90 days can still support rare incidents, quarterly reports, or untriggered runbooks. Conversely, a dashboard holding a metric does not mean every tag on that metric must stay. Reviews must drill down to actual needs.

## 15. Check dependencies before proposing to stop collection

For each candidate, answer four question groups.

**Who uses it and when?** Identify owners, on-call staff, incident responders, and periodic jobs. Check non-UI consumers such as APIs or external reporting systems if used.

**Which decisions depend on the data?** Do any monitors, SLOs, notebooks, dashboards, reconciliations, or runbooks rely on it? Is this the sole sample catching rare errors or slow paths?

**What granularity must remain?** Do you truly need per-request, per-instance, or fast-churning tags? Can service, normalized route, or deployment region still answer the questions?

**Are there agreed retention obligations?** Check active data-retention policies and internal commitments. If unclear, mark the candidate awaiting clarification rather than assuming deletion is safe.

Distinguish three actions: stopping new data generation, changing how new data is indexed, and handling existing data. Each carries different effective timing, permissions, and consequences. A config edit today does not erase existing copies or restore past uncollected data.

## 16. Choose the right adjustment layer

Not every action touches the metric triggering the alert. Before editing, write: "Which quantity is this change expected to reduce, and at which layer?"

### Reduce generated or duplicate data

If the same event sends twice, verify one path has sufficient coverage and reliability, then remove the duplicate. If apps emit unneeded debug logs, narrowing at the source impacts differently from merely altering downstream searchability.

Required evidence includes sample comparison events, each path's route, and preserved critical fields. Two identical-looking events are not duplicates if they mark two distinct business steps.

### Narrow indexed tags for custom metrics

Metrics without Limits decouples ingestion and indexing, letting you pick which tags stay queryable. Excluded tags can no longer filter or group in corresponding queries. Review dependent queries before saving; check units of the active billing model. [Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/)

For instance, the owner confirms a latency metric only needs service and region analysis, while a build-run tag serves no consumer. That is a candidate for narrowing dimensions. Measure both target usage and answerability of agreed queries instead of watching only total drops.

### Adjust log indexing

Exclusion filters omit logs from an index; excluded logs can still pass through Live Tail, generate metrics, or archive per configuration. Thus, cutting indexed logs does not block logs prior to ingestion. Index and exclusion filter order also governs which logs are processed. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/)

If the alert fires on ingestion, evaluate cutting before data enters Datadog. If the issue is indexing, inspect the appropriate index layer. Either way, specify protected event types and post-change checks; never deploy broad filters solely because they drop charts quickly.

### Adjust APM retention or ingestion

Retention filters process spans after ingestion and do not alter data the Agent sends to Datadog. Cutting ingestion requires appropriate ingestion controls. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Before cutting, choose rare errors, slow traces, and business flows that must remain investigable. Track ingestion and indexing separately to confirm changes hit the intended target.

### Review check schedules and scopes

For team-configured periodic or CI checks, review frequency, locations, and target environments. Retired paths may be removal candidates; critical checkout flows may only need schedule adjustments.

Assess impact on failure detection time and coverage. Fewer runs cut usage yet lengthen time before catching an outage. Record that tradeoff in decisions rather than reporting only the drop.

## 17. Prioritize by demonstrable benefit

Rank candidates using four factors:

| Factor | Evidence to gather |
| --- | --- |
| Avoidable scale | Usage of the exact dataset and window |
| Residual value | Consumers, decisions, and scenarios needing the data |
| Certainty | Verified root cause vs. guess |
| Execution cost | Engineering time, coordination, verification, and rollback |

An owned duplicate source driving major ingestion while adding no unique data usually ranks first. A small dataset serving rare errors with unclear ownership and no fallback needs deeper investigation first.

Do not take a percentage drop on one metric and apply it to the entire bill. Usage cuts might sit inside committed capacity or affect only one billing dimension. In technical reports, separate "reduced generation," "reduced recorded usage," and "observed cost change."

To estimate costs upfront, use your organization's current terms and document assumptions. Without cost numbers, you can still prioritize by avoidable data volume and observability value; no need to invent unit prices.

## 18. Document changes thoroughly for reconciliation

Every decision should have a brief record, for example:

```text
Candidate: checkout debug payload
Owner: Payments team
Review reason: post-deploy usage spike; debug need ended
Scope: verified service and environment
Target metric: logs ingestion, GB/hour
Baseline: completed hours with comparable traffic prior to change

Checked dependencies:
- related monitors/SLOs
- dashboards, notebooks, and common queries
- incident runbooks and other consumers
- data-retention policies applicable to scope

Change: revert log level and disable debug payload at source
Expectation: cut debug volume; preserve critical business events
Pre-test: small scope, comparable against suitable control group
Stop criteria: loss of critical events or broken investigations/alerts
Rollback: restore pre-change source configuration
Verification schedule: after sufficient usage windows and cost data updates
```

Config rollback preserves future data; it cannot recreate events dropped during the change window. Hence, "we have rollback" never justifies skipping protection criteria.

Never leave a "temporary" note standing alone. Record expiration date, owner, and action at expiration. Temporary configs easily become permanent when no one owns turning them off.

## 19. Verify both data volume and observability quality

Agree on a verification table before making changes:

| Verification axis | Example evidence |
| --- | --- |
| Target usage | Volume in exact scope drops after processing delay |
| Business demand | Requests or jobs did not drop unexpectedly in lockstep |
| Critical signals | Chosen error types and slow flows remain observable |
| Dependent queries | Required filters/groupings still return accurate results |
| Incident detection | Related monitors and SLOs keep meaningful data |
| Cross-signal investigation | Log-to-trace correlation examples still work |
| Collection health | No gaps or failing emitters |
| Cost | Reconciled against exact billing dimension once updated |

For rare errors, seeing zero errors during a quiet few hours proves nothing. Use permitted test cases in suitable environments or known error samples still inside query retention. Never cause real production errors just to test a cost change.

Reasonable completion criteria read: "Target usage dropped across comparable windows; no identified consumer broke; protected observability scenarios passed; owner signed off; cost reconciliation scheduled with assignee."

If usage fell while losing an essential investigation segment, mark failed and trigger stop criteria. Never rewrite criteria after viewing charts just to call a change successful.

## 20. Illustrative scenario: logs rise after deploy

Numbers below are hypothetical for analysis practice. Convention: 1 GB equals one billion bytes.

A service handles about 100,000 requests per hour. Before deploy, logs run 0.8 GB/hour; after deploy, 1.6 GB/hour across multiple completed windows. Request counts and instance counts hold steady.

Compute the increase:

```text
Delta = 1.6 - 0.8 = 0.8 GB/hour
Growth = 100 × 0.8 / 0.8 = 100%

Before: 0.8 × 1,000,000,000 / 100,000 = 8,000 bytes/request
After:  1.6 × 1,000,000,000 / 100,000 = 16,000 bytes/request
```

Log intensity doubled while core demand stayed flat. This prioritizes checking log generation and collection paths.

The team has an illustrative alert rule: review when window volume exceeds 1.2 GB/hour and increase over reference window reaches actionable scale. Values are verified via usage charts and source cross-checks, not inferred from event counts found in an index.

Investigation workflow:

1. Verify source timestamps, scope, and completed windows.
2. Isolate the spike to the relevant service using scope-supported data.
3. Cross-check deploy timestamps and config edits.
4. Discover debug payload enabled to troubleshoot an earlier issue.
5. Owner confirms debug need ended; business events and error logs have separate paths to keep.
6. Test reverting config in small scope, verifying protected events and dependent queries.
7. Expand once evidence passes, then watch usage at comparable load.

After the fix, logs return to roughly 0.85 GB/hour. The team does not promise a 46.875% bill cut from the numbers 1.6 and 0.85 alone. They record avoided usage, wait for updated cost sources, and reconcile separately against billing dimensions.

Had the change been made purely via index exclusions, ingestion would have stayed high. This illustrates why identifying the right layer to cut precedes picking configuration knobs.

After closing, the team adds owners and expiration dates for similar debug flags. Thresholds stay active to catch recurrences; reference baselines are reviewed once systems settle into a steady state.

## 21. Run a periodic review session

Review cadence depends on team velocity. An illustrative schedule pairs weekly trend checks with monthly deep-dives on candidates. Slower-changing teams can pick another cadence, provided it catches forgotten temporary flags early enough.

Prepare a short list ordered by expected impact. Every row should finish the meeting with a clear status:

| Status | Meaning | Next action |
| --- | --- | --- |
| Keep | Clear need and owner | Record rationale; revisit when needs shift |
| Adjust | Verified redundant portion | Create scoped change with verification |
| Stop creating/sending | Need ended, dependencies handled | Execute per agreed plan |
| Awaiting clarification | Missing owner or evidence | Assign person and deadline to clarify |
| Time-bound exception | Temporary need persists | Record expiration date and end criteria |

Review lists should not contain only spiking sources. Include large steady sources, unowned data, and expiring temporary configs. Conversely, skip reviewing every metric if major items remain unresolved.

Track completed items and post-change usage/quality evidence. Long candidate lists without execution owners yield no improvement.

## 22. Keep dashboards decision-focused

A compact governance dashboard can include:

- Total usage by key dimension, each tile stating unit and window.
- Top-contributing scopes alongside a control total line.
- Markers for deploys, collection edits, or temporary configs.
- Freshness indicators and pipeline health.
- A demand indicator explaining legitimate growth.
- Post-change quality verification results.
- Links to cost data with source update status.

Never sum bytes, hosts, and test runs into one usage total. For a unified view, show separate tiles or use cost data sharing one currency and period.

Place guardrails right beside charts to prevent misreading: "estimated," "hourly," "period cumulative," "complete through day...," or "filtered scope." Clear labels stop viewers from comparing a current point against a full-month total.

## 23. Practice exercise with a small dataset

Complete this exercise on paper or in a spreadsheet without touching real Datadog configurations.

Suppose three sources exist:

| Source | Baseline usage | Current | Business demand | Initial evidence |
| --- | --- | --- | --- | --- |
| A | 2 GB/hr | 4 GB/hr | Requests doubled | Planned campaign |
| B | 0.5 GB/hr | 2 GB/hr | Requests flat | Deploy changed log level |
| C | 10,000 custom metric units | 10,500 units | Load steady | Large metric unqueried recently |

Tasks:

1. Calculate absolute and relative increases for A and B; do not mix C's units into log totals.
2. Pick which source to investigate for growth first and justify.
3. For C, list missing evidence needed before proposing metric or tag removal.
4. Write a proposed monitor config in plain terms: source, scope, unit, aggregation, window, threshold, owner, no-data, and recovery.
5. Draft one alert notification and the first three runbook steps.
6. Propose the smallest change for B, with quality-preservation criteria and stop conditions.
7. Identify which source requires follow-up cost data checks and when that data becomes sufficiently up to date.

A sound analysis prioritizes B to address rising data intensity; tracks A against campaign plans and post-campaign return; and treats C as a dependency-review candidate without grounds to stop collection yet.

Deliverables are explainable, verifiable decisions. Illustrative thresholds are not verbatim recommendations for other organizations.

## 24. Common design pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Percentage alerts on tiny baselines | Noisy alerts with tiny impact | Factor in absolute increases and new-source handling |
| Using monthly totals as hourly rates | Misleading thresholds, noisy resets | Separate window increments from period cumulatives |
| Summing gauges over time as resource counts | Totals inflate purely from more datapoints | Check metric type and output unit |
| Filtering by tags absent from source | Empty queries or missing scope | Check actual dimensions |
| Watching only falling usage | Broken collection pipelines go unseen | Check freshness and quality |
| Treating "unqueried" as enough to delete | Breaks consumers or rare-incident data | Verify owners and dependencies |
| Changing indexes to fix ingestion | Target metric stays high | Pick the right control layer |
| Cutting multiple layers at once | Hard to isolate cause and effect | Stage changes with controls |
| Treating forecasts as guaranteed bills | Decisions built on false assumptions | Note model, period, scope, and latency |
| No expiration on temporary configs | Redundant data keeps accruing | Attach owner and end schedule |
| Closing tickets when monitor goes green | Root cause or dependencies left unhandled | Enforce agreed done criteria |

Growth alerts have value when they trigger owned, evidence-backed investigations. Data reviews have value when they trim waste while preserving detection, investigation, and operations. Every change must connect observed metrics to root causes, interventions, and verified outcomes.
