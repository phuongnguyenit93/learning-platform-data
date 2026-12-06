# Controlling Changes to Metric Names, Labels, and Units

In **DEVOPS_ALERTING_STRATEGY**, measurement telemetry is a contract between the application emitting signals and the systems consuming them for observability, SLO evaluation, and paging on-call engineers. A seemingly minor change—renaming a metric, altering a label, or switching units from milliseconds to seconds—can leave dashboards blank, skew query results, silently break alerts, or route incidents to the wrong team.

Accordingly, metric names, data types, semantics, units, and label sets must be governed like a public interface with active consumers. Every change requires an owner, compatibility review, migration plan, and post-deployment verification. The most important rule is **never change the meaning of an existing time series while keeping the same name and structure so consumers assume the data remains unchanged**.

## 1. Metrics Are a Data Contract

In Prometheus, a time series is uniquely identified by its metric name together with its full set of label key-value pairs. For example:

```text
http_requests_total{
  service="checkout",
  environment="production",
  method="POST",
  status="500"
}
```

The name `http_requests_total` denotes cumulative request count; labels slice the data by service, environment, method, and status code. Alerting systems can compute error ratios by aggregating these series. Dashboards, recording rules, SLOs, filters, long-term storage, and analytics tools may all depend on the same contract.

A metric definition should document at least:

- **Name and meaning:** the measured quantity, measurement scope, and which events modify the value.
- **Type:** counter, gauge, histogram, or summary; for counters, clarify cumulative semantics and reset behavior.
- **Unit:** seconds, bytes, requests, ratio, or another standard unit; specify bucket units for histograms.
- **Labels:** label names, meanings, valid value sets, and expected cardinality limits.
- **Owner and consumers:** the producing team plus all dashboards, alert rules, recording rules, SLOs, and integrations using it.
- **Operational commitments:** criticality level, missing-data behavior, and change-notification workflow.

Metric names and labels should express stable concepts rather than transient implementation details. If an application swaps libraries or refactors code without changing measurement meaning, the metric contract usually does not need to change.

## 2. Controlling Metric Name Changes

Metric names appear directly inside PromQL queries, recording rules, dashboards, alerts, and runbooks. Renaming a metric causes queries referencing the old name to stop matching new series. Historical data under the old name remains, yet does not automatically merge into the new name.

### When a Rename May Be Required

- The quantity's meaning changed materially—for example, previously counting send attempts and now counting successful deliveries.
- The event scope changed—for example, from requests received to requests completed.
- The unit changed and keeping the old name would make historical and new data unsafe to compare.
- The metric type or counter/gauge semantics changed such that existing queries misinterpret values.
- The old name no longer reflects the quantity accurately or violates agreed naming conventions.

Even fixing a typo must be treated as an interface change if multiple consumers already depend on the existing name. Never assume a metric name is merely an internal code detail.

### Naming Conventions

Choose consistent, searchable names that state what is being measured. In Prometheus, names generally use lowercase, underscores between words, and unit suffixes for physical quantities, such as:

| Quantity | Suggested Name | Meaning |
|---|---|---|
| Processing duration | `request_duration_seconds` | Duration measured in seconds |
| Memory usage | `process_memory_bytes` | Size measured in bytes |
| Total requests | `http_requests_total` | Cumulative request counter |
| Active connections | `database_connections` | Gauge representing connections at measurement time |
| Queued events | `queue_messages` | Gauge representing current items in queue |

Names must match their actual nature. For example, an instantaneous requests-per-second value should not be named like a cumulative `_total` counter; rates are usually derived from counters via `rate()` or `irate()` at query time. Never change metric names just to embed team names or hostnames, as those dimensions belong in labels.

### Never Reuse an Old Name for a New Meaning

Suppose `request_duration_seconds` previously measured end-to-end time from receiving a request to sending the response, but after a change it measures only internal application processing time. Although both use seconds, the two quantities no longer share the same meaning. Keeping the old name makes trend charts and SLOs appear continuous even though the definition shifted.

Create a metric with a name describing the new quantity, update the contract, and migrate consumers to the new name. Historical values across two metrics should be compared only after verifying they measure the same concept or applying a reliable conversion.

## 3. Controlling Label Changes

Labels partition data along meaningful dimensions. Labels like `service`, `environment`, `region`, `method`, and `status_code` are helpful when value sets are controlled. However, every unique label combination creates a separate time series, and rapid series growth drives up storage, query, and operational costs.

### Adding, Removing, or Renaming Labels

| Change | Potential Impact | How to Handle |
|---|---|---|
| Adding a label | Creates more series along the new dimension; can raise cardinality and alter aggregation results | Validate value set, cost, and any queries assuming a specific label set |
| Removing a label | Removes a slice dimension; previously distinct series may merge in aggregations | Confirm consumers no longer need the dimension; migrate queries and dashboards before stopping emission |
| Renaming a label | Filters, vector joins, and grouping clauses matching the old name break | Treat as a breaking change; emit both names during a transition window if needed |
| Changing label meaning | Same key holds different semantics, corrupting historical analysis and routing | Revise contract; introduce a new label or new metric if meanings are incompatible |
| Changing value formatting | Creates parallel series groups, e.g., `prod` and `production` coexisting | Standardize values and update queries that may encounter both forms |

Adding a label does not always break PromQL selectors immediately: selectors omitting the new label still match. Nevertheless, aggregations, vector matching, recording rules, and alert grouping counts can change. For instance, `sum by (service)` collapses by service, whereas a query preserving the new label outputs more series. Always verify actual output on critical queries.

### Keeping Cardinality Within Bounds

Metric cardinality is the total number of distinct label combinations generating time series. With 10 regions, 5 methods, 6 status codes, and 1,000,000 `user_id` values, potential combinations explode. Unbounded or continuously changing labels routinely cause problems:

- `user_id`, `session_id`, `request_id`, emails, or transaction IDs.
- Raw URLs containing IDs, query strings, or user-supplied data.
- Arbitrary error messages, stack traces, or dynamically generated filenames.
- Timestamps, random numbers, or per-request unique strings.

Instead of raw URLs, use route templates like `/orders/{order_id}`. Instead of individual user IDs, use a small bounded classification dimension if truly necessary. For HTTP statuses, choose standard codes or buckets such as `2xx`, `4xx`, `5xx` depending on query needs. Never put personal data or secrets into labels.

For labels used in alerting, favor stable, actionable dimensions: `service`, `team`, `environment`, `region`, or bounded business groups. Per-request labels can spawn thousands of separate alerts, breaking grouping and obscuring a shared incident.

### Standardizing Label Names and Values

Establish consistent conventions for casing, delimiters, defaults, and unknown values. For example, pick one standard value for production instead of mixing `prod`, `production`, and `prd`. Do not alternate between `status` and `status_code` for the same concept across comparable metrics.

Avoid emitting empty, missing, or arbitrary placeholder labels when consumers distinguish those states. Explicitly define how `unknown`, `other`, or not-applicable fields are represented and keep those values semantically stable.

## 4. Controlling Units and Data Types

Units are part of a metric's meaning. The number `250` could mean 250 milliseconds, 250 seconds, 250 bytes, or 250 requests. Changing units without renaming the metric or updating all consumers can skew alert thresholds by orders of magnitude.

### Using Consistent Base Units

Use seconds for durations and bytes for sizes. Reflect the unit in the metric name, such as `request_duration_seconds` and `cache_size_bytes`. Convert units before emitting or at a strictly controlled instrumentation layer, and enforce one consistent convention across the system.

Example conversion from milliseconds to seconds:

\[
250\text{ ms} = 0.25\text{ s}
\]

If an existing alert threshold was 300 ms, the equivalent threshold in seconds is 0.3 s. Never switch a metric to seconds while leaving `> 300` in place, or the alert will virtually never trigger.

### Never Mix Units Under One Metric Name

Suppose one application version emits `request_duration_seconds` in milliseconds while a newer version emits the same metric name in seconds. During a rolling deployment, collectors scrape both values into the same metric family. Aggregations become meaningless because series no longer share one unit.

When units change, rename the metric to represent the new contract or normalize in a compatibility layer so stored data always shares one unit. Never allow two versions to emit conflicting units under the same name during a rollout.

### Preserving Metric Types and Semantics

- **Counter:** strictly increases or resets to 0 on process restart. Use `rate()` or `increase()` to compute rates or deltas over a window. Do not turn a counter into a gauge while keeping the old name and query assumptions.
- **Gauge:** rises and falls, such as open connections or current queue length. Do not blindly apply `rate()` to every gauge.
- **Histogram:** records distributions across cumulative buckets, typically exposing `_bucket`, `_sum`, and `_count` series. Bucket boundaries must share the measured quantity's unit.
- **Summary:** provides client-calculated counts, sums, and quantiles; cross-instance aggregation differs from histograms.

Switching from a histogram to a summary—or altering counter/gauge semantics—invalidates existing queries and SLOs. Treat such changes as contract updates requiring controlled review and migration.

### Changing Histogram Units

For duration histograms, a name like `request_duration_seconds` tells consumers buckets are in seconds. Switching to milliseconds requires converting every bucket boundary, not just renaming the metric. A bucket `le="0.5"` previously meant 0.5 seconds; rewriting only the label as `le="500"` without updating the contract breaks quantile interpretation.

Queries like `histogram_quantile()` depend on bucket layout and units. After changes, verify calculated quantiles, total durations, observation counts, and aligned SLO thresholds.

## 5. Assessing Impact on Alerting and Routing

A metric change does not end at dashboards. Audit the full data path to on-call responders:

1. **Collection:** do exporters, instrumentation, scrape targets, OpenTelemetry pipelines, or transformers receive the new name, type, and unit properly?
2. **Storage:** do time-series databases, remote write, federation, and relabeling rules keep or rename any labels?
3. **Queries:** do PromQL expressions, recording rules, dashboards, SLIs, and error budget calculations reference the changed metric or label?
4. **Alerting:** do trigger conditions, hold durations, output labels, and annotations remain accurate?
5. **Routing:** are labels such as `service`, `team`, `severity`, or `environment` preserved so receiver selection, grouping, and inhibition still work?
6. **Runbooks and integrations:** do dashboard links, remediation guides, reports, and external integrations still reference legacy names?

In particular, alert labels often drive alert fingerprints, grouping, and inhibition. Renaming `team` to `owner` while Alertmanager routes or inhibition rules still match `team` can send alerts to a default receiver or break inhibition. Changing identifying labels on an active alert can make it appear as a new alert, triggering duplicate notifications.

Distinguish **metric labels** from **alert labels**. Metric labels identify time series; alert rules may aggregate or map them onto alert labels. Not every metric label belongs on an alert. Keep the labels needed to identify service, environment, owning team, and blast radius, and exclude high-cardinality dimensions from alerts.

## 6. Executing Compatible Changes in Phases

For changes capable of breaking consumers, roll out in phases to allow comparison and rollback.

### Phase 1: Inventory Dependencies

Locate every reference to the changing metric, label, or unit: application code, exporters, recording rules, alert rules, dashboards, SLOs, routes, inhibitions, runbooks, and reports. Identify owners and reviewers for each consumer.

### Phase 2: Define the New Contract

Document name, meaning, type, unit, labels, valid value sets, and expected cardinality. Explicitly highlight differences from the previous contract. For unit or semantic changes, specify to what extent the new metric is comparable to historical data.

### Phase 3: Dual-Emit if Appropriate

For renames, the application can emit both old and new names during a transition period provided both share the exact same meaning and compatible units. A compatibility recording rule can also derive the old name from new data if mapping preserves semantics and labels.

For example, when migrating from `checkout_requests_total` to `http_requests_total`, if both measure the exact same event set, dual emission may run temporarily. Transition queries must avoid summing both metrics, which would double-count:

```promql
# New query once the new metric is verified
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

If a temporary compatibility expression is needed, `or` can pick whichever series exists per group, provided you verify both sources never coexist for the same group and time range. Never add old and new metrics directly when they represent the same events.

Dual emission under the same metric name is unsafe when two versions emit conflicting units or meanings. In that case, assign a distinct metric name for the new contract and migrate consumers in a controlled manner.

### Phase 4: Migrate Consumers and Compare

Update recording rules, alert queries, SLIs, dashboards, routes, inhibitions, and runbooks. During parallel emission, compare counts, rates, quantiles, and alert outputs between the two versions. Explain every discrepancy via definitions or sampling rather than ignoring differences because charts look roughly similar.

### Phase 5: Deprecate the Legacy Contract

Retire old metrics or labels only after confirming no critical consumers depend on them, new alerts behave accurately, and sufficient observation time has elapsed. Document the removal date, related app release, and rollback procedure if issues surface.

## 7. Example: Unit and Threshold Change

Suppose a checkout service previously emitted latency in milliseconds as `checkout_latency_ms`. Engineering standardizes on seconds and renames it to `checkout_request_duration_seconds`.

| Component | Before Change | After Change |
|---|---|---|
| Metric | `checkout_latency_ms` | `checkout_request_duration_seconds` |
| Unit | milliseconds | seconds |
| Equivalent alert threshold | p95 > 300 ms | p95 > 0.3 s |
| Dashboard | Y-axis labeled ms | Y-axis labeled s |
| SLO | Complete under 300 ms | Complete under 0.3 s |

The post-migration histogram query might be:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(checkout_request_duration_seconds_bucket[5m])
  )
)
```

Before switching alerts, confirm the new histogram includes suitable buckets around 0.3 seconds, every instance emits seconds, the query returns seconds, and thresholds are updated. If a subset of instances still emits milliseconds under the new name, percentiles will be corrupted even though the query is syntactically valid.

## 8. Testing Metric Contract Quality

Changes should be validated before broad rollout and again in production. Useful checks include:

- **Exposition check:** metrics have expected names, types, units, and label sets; no duplicate names carry conflicting meanings.
- **Cardinality check:** series counts per metric and per label stay within expected bounds; no labels hold IDs or arbitrary payloads.
- **Unit check:** sample values and buckets use the right unit; conversions produce known results (e.g., 250 ms equals 0.25 s).
- **Query check:** PromQL and recording rules return expected data, units, and label groupings; aggregations do not inadvertently double-count.
- **Alert check:** sample inputs verify trigger conditions, recovery, severity, and annotations.
- **Routing check:** alert labels match receivers, grouping, and inhibition; test both missing and newly introduced label values.
- **Dashboard and SLO check:** axis units, thresholds, percentiles, and error budget calculations stay accurate post-change.
- **Production comparison:** monitor series counts, quantile values, error ratios, and fired alerts during dual-emission before retiring the old contract.

For a visual sanity check on latency metrics: if a dashboard displays p95 as `0.25` while the axis label still reads `ms`, viewers may misread 250 ms as 0.25 ms. Validation must cover both numeric values and unit presentation.

## 9. Pre-Release Review Checklist

Before merging or deploying metric changes, verify:

- [ ] A clear rationale exists and the contract owner has approved the change.
- [ ] The new name accurately reflects quantity, type, and unit.
- [ ] Labels are standardized, finite-valued, and free of sensitive data or per-request identifiers.
- [ ] Cardinality and storage cost impact have been evaluated.
- [ ] All dependent queries, recording rules, dashboards, SLIs, and alert rules have been identified and updated.
- [ ] Alert labels, routing, grouping, and inhibition continue working properly.
- [ ] A plan covers dual emission, comparison, deprecation, and rollback if needed.
- [ ] Tests validate units, types, values, cardinality, and alert behavior.
- [ ] Runbooks and on-call documentation have been updated.

After release, watch for query errors, missing metrics, cardinality spikes, silent or noisy alerts, and mismatches between dashboards and business signals. If two versions emit incompatible units or meanings under the same name, restore a safe contract immediately before continuing the migration.

Governing changes to metric names, labels, and units keeps historical data interpretable, preserves alert semantics, and gives on-call engineers trustworthy signals. Treat every modification as a consumer-facing contract update backed by tests and a clear migration plan.
