# Using Recording Rules or Pre-Aggregated Data When Expressions Are Repeated

## Lesson Objectives

An SRE team has ten Grafana dashboards all calculating the **HTTP 5xx error ratio** across services from Prometheus. Each dashboard independently runs a long PromQL expression computing multiple `rate()` and `sum by()` calls, sometimes differing slightly by a label or time window. One dashboard uses `[5m]`, another uses `$__rate_interval`; one panel merges regions while another accidentally mixes production and staging. Consequently, asking "what is checkout-api's current error ratio?" yields different answers across screens, query load spikes, and maintenance grows painful.

In such cases, consider **recording rules** in Prometheus/Grafana Mimir (or a compatible ruler) to precompute common expressions and persist outputs as **new time series**, or use **pre-aggregated data** via SQL/ETL/materialized views when the underlying source fits relational tables and standardized intervals better.

However, recording rules are not a "magic cache" making every query faster for free. They **shift compute cost from read time to periodic evaluation time**, store additional time series, introduce evaluation lag, and strip dimensions if aggregated too early. Choosing the wrong aggregation level can make a dashboard fast and clean yet leave it unable to investigate an anomalous route, region, or request subgroup.

This lesson belongs to the **Metrics Visualization** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module focuses on designing Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents.

After this lesson, you can:

1. Identify repeated expressions and decide when to keep direct queries vs. adopting **recording rules** or aggregate tables.
2. Explain the pipeline **raw metric → rule evaluation → recorded series → Grafana query** and how it differs from panel transformations.
3. Design Prometheus rule groups with `record`, `expr`, `interval`, and clear label semantics.
4. Preserve **metric type, rate window, unit, label set, and grain** when precomputing requests/s, errors/s, ratios, or histogram buckets.
5. Avoid common arithmetic pitfalls like **averaging ratios**, **averaging p95s**, mixing environments, or applying `sum` to non-additive data.
6. Evaluate **performance, query frequency, storage/cardinality, freshness, and evaluation lag** before optimizing.
7. Reuse recorded metrics across Time series, Stat, Table, alerts, and Grafana drill-downs.
8. Distinguish Prometheus/Mimir recording rules from **Grafana alert rules**, annotations, transformations, and query caching.
9. Build SQL aggregate tables/materialized views, understanding refresh cycles, buckets, late-arriving events, and source traits.
10. Reconcile raw expressions against recorded series in Explore/Query inspector, deploy safely, and run regression checks via provisioning.

> **Principle:** Optimization only adds value when pre-aggregated data still answers **the exact same question**. Recording a flawed formula, missing labels, or mismatched time window merely scales the error across more consumers.

---

## 1. Why Repeated Expressions Signal a Need to Review Query Architecture

A single calculation often gets duplicated across:

- System overview dashboards.
- Per-service detail dashboards.
- Regional error-ratio panels.
- Top-erroring services leaderboards.
- SLI/SLO and error budget dashboards.
- On-call summary pages.
- Alert rules sharing the same error-ratio definition.
- Pre/post-deployment comparison dashboards.

When multiple people edit copies independently, three problems emerge:

**1. Duplicated compute cost:** Nearly identical queries repeatedly scan the same large raw datasets, especially over long ranges, high series counts, many services, and frequent refreshes.

**2. Definition drift:** One place matches status `5..`, another matches `4..|5..`; one keeps `region`, another drops it; one computes error ratio over all requests, another filters public traffic only.

**3. Hard verification:** When numbers disagree, responders must hunt through dashboard JSONs, variables, transformations, panel queries, and alert rules to figure out which expression is the "source of truth".

A recording rule or pre-aggregated layer can **standardize formulas and reduce redundant computation**, while separating *reusing a definition* from *forcing one formula onto every need*. Deep-dive investigative dashboards may still require raw series.

### 1.1. Comparison Diagram

```mermaid
flowchart TB
  M["Prometheus / Metrics backend<br/>http_requests_total"] --> D1["Dashboard A<br/>rate + sum + ratio"]
  M --> D2["Dashboard B<br/>rate + sum + ratio"]
  M --> D3["Dashboard C<br/>rate + sum + ratio"]
  M --> A1["Alerting rule<br/>rate + sum + ratio"]

  M --> R["Recording rule group<br/>evaluates standard expression on schedule"]
  R --> S["Recorded series<br/>service:http_requests_5xx:ratio5m"]
  S --> G1["Dashboard A / B / C<br/>queries precomputed series"]
  S --> A2["Alert evaluation<br/>if logic matches"]
  M --> X["Explore raw metrics<br/>drill-down during investigation"]
```

These branches illustrate **two architectural options**, not advice to keep all duplicate raw queries while adding rules everywhere. Recording rules reduce read load only when consumers actually migrate to the precomputed series.

### 1.2. Understand the Calculation Semantics First

"Expressions look identical" is not enough. Ask:

- Does it represent a **rate**, **count**, **ratio**, **quantile**, or **gauge**?
- Is the `[5m]` or `[1h]` window part of the definition?
- Is the figure per service, region, or instance?
- Is near-instant freshness required, or is 30–60 seconds of lag acceptable?
- Do users need arbitrary ad hoc time-window queries or stored rule samples?
- Are any source metrics sampled, dropped, or stale?
- Who owns the definition and reviews it when instrumentation changes?

Never pre-record a `sum` of a metric before verifying whether summing that metric is mathematically valid.

---

## 2. Three Primary Approaches and Complementary Options

| Solution | Where computation runs | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Direct PromQL** | Prometheus/Mimir at query time | Flexible; filters and windows adjustable anytime | Can duplicate expressions and stress compute on heavy queries |
| **Recording rule** | Prometheus/Mimir ruler on `interval` | Reusable, standardized definition, simple queries | Adds series/storage, lag, drops dimensions if aggregated |
| **SQL materialized view / aggregate table** | Database, ETL/streaming processor | Controlled schema, buckets, business joins, scales for huge event logs | Needs refresh/ingest jobs, late-data handling, source consistency |
| **Grafana transformations** | Panel presentation layer | Quick to prototype, flexible per panel | No shared persistent metric; can repeat work and add browser/server load |
| **Backend query cache** | Depends on data source/architecture | Cuts repeated identical query cost without changing formulas | Cache invalidation, hit rate, TTL; does not standardize semantics |
| **Query refactoring / variables / library panels** | Dashboard/Grafana | Cuts config duplication and visual drift | Does not necessarily cut backend query execution cost |

**Recording rules and materialized views are different tools.** One persists **time series from PromQL evaluations**; the other persists **relational tables or buckets**. Pick based on source system, data shape, and analytical needs.

### 2.1. When to Keep Direct PromQL?

- Only one panel or lightweight query uses the expression.
- Viewers need to vary **rate windows** freely across `1m`, `5m`, `1h`.
- Investigators need unpredictable ad hoc label filtering.
- Fresh data is needed at exact Explore evaluation timestamps.
- The expression is experimental with unstable ownership/definition.
- Recording rule cost exceeds read savings.

### 2.2. When to Consider a Recording Rule?

- Many dashboards and alerts share **the exact same stable calculation**.
- Expressions are expensive across many series or histogram buckets.
- Backend query latency measurably degrades user experience.
- You want to standardize an SLI into one clean metric with clear labels and units.
- You can operate a rule evaluator, monitor rule health, and manage via GitOps.
- **Output grain/labels** and cardinality budgets are clearly bounded.

### 2.3. When to Consider an Aggregate Table?

- Raw source is **events or transactional rows** in SQL.
- You want 1-minute/5-minute buckets with custom business rules.
- You need joins with inventory, accounts, orders, or dimension tables.
- Running `COUNT`/`GROUP BY` across billions of raw rows on every load is too slow.
- Explicit refresh/batch/streaming lag is acceptable per contract.
- Consistency, backfills, and late-arriving events can be managed.

### 2.4. What Should NOT Be Pre-Recorded

Do not assume recording rules fit:

- Raw log text, raw traces, or sensitive payloads.
- Ad hoc on-call queries that constantly change.
- Full cross-product `service × pod × route × status × region × customer`.
- Lightweight queries run once a week.
- Computing p95 from other precomputed p95s after discarding histograms.
- Estimates lacking a contract on denominator or sample population.

---

## 3. What Does a Prometheus Recording Rule Actually Do?

A Prometheus **recording rule** evaluates a PromQL expression on a schedule and writes results as new time series under a metric name you define.

Example source:

```text
http_requests_total{
  environment="prod",
  service="checkout-api",
  instance="pod-a",
  status="200"
}
```

A rule can compute:

```promql
sum by (environment, service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

and store the output as:

```text
service:http_requests:rate5m{
  environment="prod",
  service="checkout-api"
}
```

Dashboards can then query:

```promql
service:http_requests:rate5m{
  environment="prod",
  service="checkout-api"
}
```

Key facts to remember:

1. **Rules do not alter raw counters.** They create new series from calculated results.
2. **Rules are not alerts.** `record:` entries trigger no alert conditions, notification policies, or contact points.
3. **Rules do not run on dashboard load.** They run on the evaluator's schedule.
4. **New series do not retain all raw labels.** Any label omitted from `by(...)` is dropped.
5. **Missing source series** can leave recorded metrics absent or containing NaN.
6. **Recorded data has its own freshness** governed by evaluation interval, rule health, ingestion, and query time.
7. **Not automatically visible across every data source.** Grafana must query the backend/tenant storing the recorded series.

### 3.1. Data Path

```mermaid
flowchart LR
  E["Exporter / app<br/>counter, histogram, gauge"] --> S["Prometheus scrape / ingest"]
  S --> TSDB["Raw time series"]
  TSDB --> R["Rule evaluator<br/>every 30s / 1m"]
  R --> REC["Recorded time series<br/>new name + output labels"]
  REC --> Q["Grafana datasource query"]
  Q --> P["Time series / Stat / Table"]
  REC --> AL["Alert rule consuming output<br/>after freshness testing"]
  TSDB --> EX["Explore raw series<br/>for drill-down"]
```

With Mimir/ruler or remote-write architectures, exact ingest/storage paths differ. Never assume Grafana can read a recorded metric if the ruler writes to a different tenant/backend than the panel's datasource.

### 3.2. The New Metric Name Is a Contract

The name:

```text
service:http_requests:rate5m
```

states it is the **HTTP request rate aggregated by service over a 5-minute window**. Colons `:` are commonly used in recording rule naming conventions, though names must comply with your backend's metric naming rules.

Never name a `rate` output `http_requests_total`, because `_total` implies a counter. A recorded `rate` series must never be passed into `rate()` a second time by habit.

### 3.3. Metric Types and Valid Operations

| Source data | Usually valid operations | Avoid |
| --- | --- | --- |
| Counter `http_requests_total` | `rate`, `increase`, summing rates across needed dimensions | `rate(rate(...))` like a counter; summing mixed-unit rates |
| Gauge `queue_depth` | Sum or max by entity if meaningful | `rate` without clear rate semantics |
| Classic histogram `_bucket` | `rate`, then sum bucket rates keeping `le` | Averaging per-pod precomputed p95s |
| Duration sum/count | `sum(rate(_sum)) / sum(rate(_count))` | Unweighted mean of averages |
| Error ratio | Numerator rate / denominator rate in same scope | Summing ratios or mixing denominators |
| Distinct users per shard | Explicit distinct/sketch definition | Summing overlapping distinct counts |
| Log line count | Counting log lines over window | Calling it HTTP request count without mapping |

---

## 4. Starting with Standardized Metric Definitions

For consistent examples, suppose the application emits counter:

```text
http_requests_total{
  environment="prod",
  service="checkout-api",
  instance="checkout-api-pod-a",
  status="500"
}
```

Labels `environment`, `service`, `instance`, and `status` are an **example schema** only. Real systems may use `code`, `status_code`, or `http_status`; inspect raw metrics before copying queries.

### 4.1. HTTP Requests/s

```promql
sum by (environment, service) (
  rate(
    http_requests_total{environment="prod"}[5m]
  )
)
```

Meaning: total **HTTP requests/second** per service and environment, estimated from counter samples over a 5-minute window.

### 4.2. HTTP 5xx Requests/s

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

Meaning: 5xx HTTP requests/second at the exact same grain.

### 4.3. Error Ratio

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Assuming both sides have valid samples, identical scope, and a positive denominator, the ratio is a **0–1 fraction**. `0.038` renders in Grafana as `3.8%` with Unit **Percent (0.0–1.0)**.

### 4.4. Do Not Confuse Error Ratio with Error Rate

- **Error rate:** `5xx requests/second`, e.g., 3.8 req/s.
- **Error ratio:** `5xx / all requests`, e.g., 0.038 or 3.8%.
- **Error count:** failed requests in a window, e.g., 150 in 5 minutes.

The name `error_rate` is notoriously ambiguous between ratio and rate. In recording rules, choose names and descriptions clarifying scale, unit, and denominator.

### 4.5. Zeros and Missing Series

If an exporter emits `status="500"` only after the first error, the numerator may **lack a series**, rather than holding numeric zero. Upon division, that service may yield no output series.

Never assume `missing numerator = 0%` universally. Verify:

- Are counters pre-initialized for all statuses?
- Are scrapes/targets healthy?
- Does the denominator have traffic?
- Does `status=~"5.."` match instrumentation?
- How should null/missing values be displayed or alerted separately?

---

## 5. Designing a Rule Group and Three Reusable Recording Rules

A common pattern pre-records **two base components** and optionally records the ratio if heavily reused.

### 5.1. Illustrative Prometheus Rules YAML

```yaml
groups:
  - name: service-http-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(
              http_requests_total{environment="prod"}[5m]
            )
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (environment, service) (
            rate(
              http_requests_total{
                environment="prod",
                status=~"5.."
              }[5m]
            )
          )

      - record: service:http_requests_5xx:ratio5m
        expr: |
          service:http_requests_5xx:rate5m{
            environment="prod"
          }
          /
          service:http_requests:rate5m{
            environment="prod"
          }
```

This is an **example Prometheus rule file**, not guaranteed to load verbatim into every Mimir/Grafana UI. On another ruler, API structure and rule namespace/group config may differ.

### 5.2. Purpose of Each Rule

| Rule | Unit | Grain | Reuse |
| --- | --- | --- | --- |
| `service:http_requests:rate5m` | requests/s | `environment`, `service` | Traffic panels, ratio denominator |
| `service:http_requests_5xx:rate5m` | errors/s | `environment`, `service` | Error traffic, ratio numerator |
| `service:http_requests_5xx:ratio5m` | 0–1 fraction | `environment`, `service` | Error ratio panels, some alerts |

Note that `:ratio5m` specifies the **measurement window**, not a guarantee that the latest sample is at exact `now`.

### 5.3. Evaluation Order Within a Rule Group

In Prometheus rule groups, rules are generally evaluated sequentially per configuration; this allows later rules in the same group to reference earlier recording rules according to version semantics. However, verify **evaluation order, group interval, rule failures, and available input data** on your real backend.

To avoid intra-group chaining dependencies, you can compute the ratio directly from the raw expression, trading off repeated computation. Base the choice on operability and measured cost, not merely shorter YAML.

### 5.4. Why `interval: 30s`?

This is an **illustrative number**, not a universal best default. Pick interval based on:

- Scrape interval and data availability.
- Backend query latency.
- Ingest/remote-write lag.
- Freshness needed by dashboards and alerts.
- Rule count and output series count.
- Ability to finish evaluation well before the next tick.
- Storage cost.

If scrapes occur every 60 seconds while a rule runs every 5 seconds, evaluations repeatedly read the same stale samples, adding zero new information. If a rule runs every 10 minutes, a "Current" Stat may lag behind on-call expectations.

### 5.5. Syntax Checks Do Not Equal Semantic Checks

With Prometheus, you can run an environment-appropriate rule validator, such as:

```bash
promtool check rules service-rules.yml
```

This is a **reference command for authorized pipelines**, not a command executed in this lesson. Valid YAML/PromQL **does not** prove the query uses the right service scope, label set, denominator, or alert semantics.

---

## 6. Naming, Labels, and Ownership for Recorded Metrics

### 6.1. A Metric Naming Convention

One common format is:

```text
<aggregation-scope>:<base-metric>:<operation-and-window>
```

Examples:

```text
service:http_requests:rate5m
service:http_requests_5xx:rate5m
service:http_requests_5xx:ratio5m
service_region:http_requests:rate5m
service:http_request_duration_seconds_bucket:rate5m
```

No single naming convention is mandatory across every organization. What matters is that **readers can tell granularity, unit, and calculation**, with full details recorded in the metric contract.

### 6.2. Keep Labels Needed for Decisions

The rule:

```promql
sum by (environment, service) (
  rate(http_requests_total[5m])
)
```

retains `environment` and `service`, dropping `instance`, `status`, and `route`.

That works if the question is:

> "Total requests/s per service in each environment?"

Yet it fails if a dashboard needs per-**region** curves, or if alerts route to a **region owner**.

### 6.3. Aggregation Is Irreversible

A series produced by `sum by(service)` **contains no `pod` or `status` breakdown**. Grafana transformations or display names cannot reconstruct dropped dimensions.

Two-tier design solution:

1. Pre-record service-level metrics for Overviews/SLOs.
2. Keep raw metrics for Explore/drill-down.
3. If region-level breakdowns are also heavily used, consider a separate `by(environment,service,region)` recording rule.
4. Add new tiers only when justified by demand and cardinality budget.

### 6.4. Do Not Keep Every Label "Just in Case"

If a source has:

```text
environment × service × instance × route × status × region × customer_id
```

recording nearly full cardinality eliminates aggregation benefits and adds duplicate storage and query costs.

Specifically avoid volatile labels:

- Raw request paths with IDs.
- `user_id`/`customer_id` without explicit requirement and access control.
- `trace_id`.
- `request_id`.
- Per-request UUIDs.
- Dynamic deployment/pod IDs when the target grain is `service`.

### 6.5. Never Alter a Label's Meaning

If source `environment` contains both prod and staging, never attach static label `environment="prod"` to a rule aggregating **both**. That relabels staging traffic as production.

Static labels added via rule config should be used only when confirmed valid by the source contract. Static labels can also override or collide with output labels depending on backend; verify final values.

### 6.6. Rule Ownership and Versioning

A recorded metric powering ten dashboards should document:

- **Owner team**.
- Query definition and purpose.
- Instrumentation source.
- Output unit.
- Label contract.
- Rate and evaluation windows.
- Destination data source/tenant.
- Expected freshness.
- Change and deprecation policy.

When changing grain or semantics, consider a **new metric name** or versioned migration rather than silently changing the formula under ten dashboards.

---

## 7. Consuming Recorded Metrics in Grafana

Once the rule evaluator writes series and the datasource can query them, panels simply query the new metric.

### 7.1. HTTP 5xx Error Time Series

```promql
service:http_requests_5xx:ratio5m{
  environment="prod",
  service=~"${service:regex}"
}
```

Here:

- `${service:regex}` is **Grafana dashboard variable interpolation**, valid inside Grafana query contexts.
- The recording rule itself **never references** the user's `$service` variable.
- Unit: **Percent (0.0–1.0)**.
- Display name should clarify the service or matching label.
- Visual thresholds (e.g., 2%/5%) aid reading, though thresholds **do not act as alert rules**.

### 7.2. Regional Panels

If the recorded metric contains only `service, environment`, picking `region` in a dropdown cannot magically return per-region splits. Options:

- Query raw metrics directly with `region`.
- Or build a dedicated recorded metric retaining `region`.
- Or clearly title it "All regions" and omit misleading region filters.

**Never deceive viewers with an active-looking dropdown whose underlying metric already dropped that dimension.**

### 7.3. Summary Stats

A Stat can read a recorded ratio with Reduce `Last` or `Last (not null)`. Verify:

- Does the series have recent values?
- Is rule evaluation delayed or failing?
- Which evaluation timestamp is the panel querying?
- Is a stale value lingering in green?
- With multiple services, is the Stat returning one field or picking the intended service?

**`Last (not null)` does not guarantee freshness.**

### 7.4. Ranking Tables

```promql
topk(
  10,
  service:http_requests_5xx:ratio5m{
    environment="prod"
  }
)
```

This picks the **Top 10 ratios in the vector** at evaluation time. If services lack traffic, have non-finite ratios, or lack numerator series, the result is not "Top 10 across all expected services".

For a snapshot Table, Instant queries often fit best. With Range Time series, `topk(10, ...)` re-evaluates at every step, so more than 10 distinct services can appear across the chart.

### 7.5. Pair with Traffic to Avoid Misinterpretation

100% errors on 1 request vs. 4% errors on 100,000 requests carry vastly different impact. Tables should display together:

- Error ratio fraction.
- HTTP 5xx requests/s.
- Total requests/s.
- Service/region/team.
- Data freshness and health when available.

When merging fields via Transformations, align grains and timestamps and check nulls/cardinality. Recording rules do not guarantee Grafana `Join by field` succeeds automatically.

### 7.6. Data Links to Detail

- Click service in Table → service detail dashboard.
- Click ratio spike → Explore/Loki logs in that exact time range.
- From log with `trace_id` → Tempo trace.
- Compare deploy annotations before/after spikes.

**A recorded ratio remains an aggregated metric**; it does not hold a single `trace_id` for all counted HTTP requests.

---

## 8. Recording Rules and Alert Rules Are Independent Concepts

| Rule type | Output | Purpose |
| --- | --- | --- |
| **Recording rule** | One or more recorded time series | Reuse calculations, standardize metrics, cut read query cost |
| **Alerting rule** | Alert instances/states per condition | Detect abnormal conditions and route notifications |
| **Dashboard panel threshold** | Colors/visual styling | Aid human scanning; does not alert |
| **Annotation query** | Markers/regions on dashboards | Add event context; does not alert |

An alerting rule **can** consume a recorded metric:

```promql
service:http_requests_5xx:ratio5m{environment="prod"} > 0.05
```

Yet threshold comparison alone is incomplete:

- Is traffic sufficient?
- Is the source missing or erroring?
- Is the recorded series fresh enough?
- Are pending and recovery policies configured?
- Do labels and routing reach the right owner?
- Do rules align on interval and window?

### 8.1. Freshness Skew Impacts Alerting

Suppose:

- Raw counter scraped every 15 seconds.
- Recording rule evaluates every 60 seconds.
- Alert rule evaluates the recorded metric every 30 seconds.

The alert rule can re-evaluate **the exact same recorded sample twice**, not receiving fresh data every 30 seconds. This delays detection or misleads operators about onset time.

Account for end-to-end latency: **source measurement → ingest → recording evaluation → alert evaluation**, rather than inspecting a single interval setting.

### 8.2. Avoid Accidental Circular Dependencies

If recording rule A reads from a remote system depending on rule B, and B reads A, you can create invalid or nondeterministic evaluation dependencies. Keep dependency graphs acyclic and monitor failed evaluations.

### 8.3. Grafana-Managed Recording Rules May Differ from Prometheus Rule Files

Support for creating/managing recording rules inside the Grafana UI, Prometheus/Mimir ruler, or other backends depends on version and deployment topology. Never assume clicking **create alert rule in Grafana** installs a Prometheus recording rule.

Confirm **where the evaluator executes and where recorded series persist**, then configure via the appropriate tool.

---

## 9. Metric Windows Differ from Rule Evaluation Schedules

### 9.1. Three Distinct Time Parameters Often Confused

| Parameter | Example | Meaning |
| --- | --- | --- |
| **Rate window** | `[5m]` | Counter history span used to compute each sample |
| **Rule evaluation interval** | `30s` | How often the evaluator writes a new output sample |
| **Dashboard query step/resolution** | `1m` or range-dependent | Timestamps at which frontend/backend samples the recorded series for plotting |

They **do not play the same role**.

A `:rate5m` recorded metric can emit samples every 30 seconds while a long-range dashboard fetches points every 2 minutes. The chart shows fewer points, yet each sample still reflects a 5-minute rate window.

### 9.2. Rate Window Is Not the Dashboard's "Last 5 Minutes"

On a 24-hour dashboard, every point of `service:http_requests:rate5m` estimates the rate over the **5 minutes preceding that point's evaluation timestamp**.

Never `SUM` 2,880 daily `rate5m` samples and call the result daily requests. Windows overlap heavily, and rate samples have units of requests/second, not counts.

### 9.3. Evaluation Schedule vs. Latest Value

A rule running every minute might:

- Write a sample at 14:05:00.
- User opens dashboard at 14:05:45.
- Latest recorded sample is still 14:05:00.
- Raw counter source already has newer scrapes up to 14:05:30.

This lag is **expected architectural latency**, not necessarily a bug.

### 9.4. Evaluation Duration

If a rule group takes 80 seconds to evaluate on a 30-second interval, evaluations queue/skip or overload backends depending on implementation. Monitor **rule evaluation duration, failures, missed iterations, and output series counts**.

Never shrink intervals aggressively just to plot denser points when backends cannot keep up.

### 9.5. Caching, Downsampling, and Recording Rules

- **Recording rule:** Proactively precomputes an expression on a schedule, persisting new series.
- **Query cache:** Reuses prior query responses via TTL/key without creating new metrics.
- **Downsampling:** Stores/queries long-term history at coarser resolution; semantics can differ from raw queries.
- **Dashboard aggregation/Reduce:** Presentation-time calculations, non-persistent.

Never lump all of these together as "recording rules", nor assume identical freshness and unit semantics.

---

## 10. Correct Calculations: Ratios from Numerators and Denominators

### 10.1. Pitfall: Averaging Per-Pod Ratios

Two pods example:

| Pod | Requests in 5m | Errors in 5m | Error ratio |
| --- | ---: | ---: | ---: |
| pod-a | 100 | 10 | 10% |
| pod-b | 900 | 9 | 1% |

Averaging the two ratios:

\[
(10\% + 1\%) / 2 = 5.5\%
\]

True service-wide error ratio:

\[
(10+9)/(100+900)=19/1000=1.9\%
\]

**5.5% is wrong** when the goal is the ratio across all requests.

### 10.2. Principle: Sum Components First, Then Divide

Structurally sound PromQL:

```promql
sum by (environment, service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (environment, service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

Avoid:

```promql
avg by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
  /
  rate(http_requests_total[5m])
)
```

as a default pattern: differing `status` labels prevent vector matching, and even if per-pod ratios matched, unweighted `avg` misrepresents the service-level population.

### 10.3. Should You Pre-Record Numerator and Denominator?

Benefits:

- Reuse requests/s across traffic panels.
- Reuse errors/s across error count/rate panels.
- Ratio computed cleanly from same-grain components.
- Easier debugging since numerator and denominator can be inspected independently.
- Enables minimum-traffic floors in alert rules.

However, if only the ratio is needed and nothing consumes the components, persisting all three series triples storage without proportional benefit. Measure real usage first.

### 10.4. Counter Resets and `rate()`

Counters reset on restarts. PromQL `rate`/`increase` handle resets per Prometheus semantics; never replace `rate` with manual `last - first` subtraction across SQL counter snapshots and assume equivalence.

### 10.5. Zero or Missing Denominator

If denominator = 0, the SLI ratio is undefined. If numerator is missing, the result may be absent. Display and alerting rules must distinguish:

- Zero requests.
- Missing metrics.
- Requests present with observed zero errors.
- Instrumentation that omits error series before any error occurs.

Never reflexively apply `clamp_min(denominator, 1)` to force 0% when traffic is absent; that changes the measurement question.

---

## 11. Histograms: Record Bucket Rates, Never Arbitrarily Merge Percentiles

### 11.1. Why Percentiles Resist Simple Aggregation

Suppose:

- Pod A served 100 requests, p95 = 200 ms.
- Pod B served 10,000 requests, p95 = 900 ms.

You cannot conclude service-wide p95 is:

\[
(200+900)/2=550\text{ ms}
\]

Percentiles do not combine or average linearly across groups. Storing only per-pod p95 while discarding histograms **destroys the data needed to reconstruct service-wide p95**.

### 11.2. Classic Prometheus Histograms

Classic histograms expose `_bucket` series with `le`. Example rule pre-recording per-service **bucket rates**:

```yaml
groups:
  - name: service-latency-histograms
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (environment, service, le) (
            rate(
              http_request_duration_seconds_bucket{
                environment="prod"
              }[5m]
            )
          )
```

The rule retains:

- `environment`.
- `service`.
- `le`, mandatory for classic histogram buckets.

### 11.3. Computing p95 at Query Time

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m{
      environment="prod"
    }
  )
)
```

Output unit is **seconds** if the source histogram instruments seconds. Grafana can render ms via duration Units; the raw number stays seconds unless numerically scaled.

### 11.4. Why Not Pre-Record p95 for Every Service, Region, and Route?

If reporting strictly requires service-level p95, precomputing that single quantile under valid conditions can work. Yet if other dashboards need:

- p99.
- p50.
- Per-region breakdowns.
- Per-route breakdowns.
- Multiple windows.

recording only p95 forfeits changing percentiles or aggregations. Recording bucket rates retains flexibility **in exchange for bucket-level cardinality**.

### 11.5. Native Histograms Do Not Use Classic Formulas Verbatim

Prometheus native histograms use distinct structures and aggregation syntax compared to classic `_bucket`. Where native histograms are enabled, write `rate`, `sum`, and `histogram_quantile` matching native histogram rules. Never run `sum by(le)` on native histograms lacking classic `le` labels.

### 11.6. Audit Bucket Schemas

- Do all merged series share matching bucket boundaries?
- Is the `+Inf` bucket present?
- Are observations in seconds or milliseconds?
- Does `service × region × le` cardinality fit budget?
- Do uninstrumented requests skew percentiles?

---

## 12. Cardinality and Storage Cost of Recording Rules

Recording rules cut **repeated complex read costs**, while adding persistent time series that must be stored and managed.

### 12.1. Estimating Sample Volume

Suppose a recorded metric produces **5,000 series**, running every **30 seconds**.

One day has:

\[
24\times60\times60/30=2880\text{ evaluations}
\]

If every series produces a sample per evaluation:

\[
5000\times2880=14{,}400{,}000
\]

Roughly **14.4 million samples/day** for one recorded metric. Over 15 days, that reaches **216 million samples** before accounting for compression, metadata, replication, indexing, and series churn.

This estimates sample count, **not exact gigabytes or billing cost**, which depend on backend storage engines and retention policies.

### 12.2. Cardinality Reduction Tips

1. Keep only dimensions answering repeated questions, e.g., `environment, service`.
2. Drop `instance`/`pod` if service totals suffice.
3. Add a separate region rule only if region breakdowns are truly needed rather than keeping every dimension everywhere.
4. Never retain raw paths with IDs, `request_id`/`trace_id`, or `user_id`.
5. Measure series counts before and after enabling rules.
6. Periodically audit metric names and unused recorded series.
7. Never choose evaluation intervals shorter than freshness needs purely for "smoother lines".

### 12.3. Measuring Actual Cardinality

Reference query:

```promql
count(service:http_requests:rate5m)
```

Compare against source scope:

```promql
count(
  count by (environment, service) (
    http_requests_total{environment="prod"}
  )
)
```

However, these two expressions need not match at every instant: raw metrics may exist before the rule runs, or label sets may go stale/missing. Treat this as a **diagnostic hint**, not an absolute invariant when sources drop series.

### 12.4. Measure Both Write and Read Performance

Do not measure dashboard load speed alone. Track:

- Dashboard P50/P95 query latency before and after.
- Query backend CPU/memory.
- Rule group evaluation duration.
- Missed/failed evaluations.
- Newly generated output samples and series counts.
- TSDB/remote-write ingestion rate.
- Storage/retention and cost.
- Number of dashboards/users actually consuming the recorded metric.
- Freshness of recorded samples at read time.

If a dashboard loads 0.1 seconds faster at the cost of millions of unused samples, the optimization is not worth it.

---

## 13. Freshness: Recorded Series Are Periodic Snapshots of a Calculation

### 13.1. Timeline Trace

```text
14:00:00  app increments counter
14:00:15  Prometheus scrape
14:00:30  Prometheus scrape
14:01:00  Recording rule evaluates
14:01:05  Recorded series becomes queryable
14:01:10  User opens Grafana
```

Timestamps above are illustrative; real pipelines add remote-write, ingest, ruler queue, and network latency.

### 13.2. Lag Does Not Equal Wrong Math

A panel querying raw PromQL at a different evaluation time than a recording rule can return slightly different values because:

- Sliding 5-minute windows align to different timestamps.
- Latest recorded sample reflects the previous evaluation tick.
- Backend ingested newer samples since the last rule run.
- Ruler missed or delayed its schedule.
- Grafana range/step picked different evaluation points.
- One backend applies query caching or downsampling.
- Rule expression changed between evaluations.

Compare using **identical evaluation timestamps** and matching available source data.

### 13.3. Surface Staleness Explicitly

A recorded series remains queryable within lookback even after the ruler stops emitting samples. If a Grafana Stat uses `Last (not null)`, an old number can sit there in green.

Design monitoring panels for:

- Last sample timestamp of the recorded metric.
- Rule health or evaluator status.
- Sample age / freshness thresholds.
- Scrape and ingest health.
- Explicit missing vs. zero states.

Never report "system healthy" from a ratio recorded 20 minutes ago.

### 13.4. Compounding Lag with Alerting

If a recording rule runs every 1 minute, an alert rule runs every 1 minute, and `for` pending is 5 minutes, detection takes longer than an alert reading raw metrics directly. Verify **end-to-end detection latency**, especially for critical pages.

Never optimize a dashboard with a recording rule if it silently breaks alerting sensitivity requirements.

---

## 14. SQL / Materialized Views: When Source Data Is an Event Table

Not all aggregations belong in Prometheus. When an application stores transactional events in PostgreSQL and dashboards need business metrics, use **materialized views** or aggregate tables.

### 14.1. Problem

Table `http_request_events` holds millions of rows:

| occurred_at (UTC) | environment | service | status_code | request_id |
| --- | --- | --- | ---: | --- |
| 14:00:02 | prod | checkout-api | 200 | req-001 |
| 14:00:04 | prod | checkout-api | 503 | req-002 |
| 14:00:05 | prod | payment-api | 200 | req-003 |

Every time Grafana opens a Table for "HTTP requests and error ratio by service/minute", SQL scans and groups massive row counts.

An aggregate table bucketed by **minute, environment, service** cuts scan cost when schemas and cadences match.

### 14.2. Sample Materialized View in PostgreSQL

Example for PostgreSQL 14+ supporting `date_bin`, pinned consistently to UTC instants:

```sql
CREATE MATERIALIZED VIEW service_http_requests_1m AS
SELECT
  date_bin(
    INTERVAL '1 minute',
    occurred_at,
    TIMESTAMPTZ '1970-01-01 00:00:00+00'
  ) AS bucket_start,
  environment,
  service,
  COUNT(*)::bigint AS requests,
  COUNT(*) FILTER (
    WHERE status_code BETWEEN 500 AND 599
  )::bigint AS errors
FROM http_request_events
GROUP BY 1, 2, 3;
```

Output:

| bucket_start | environment | service | requests | errors |
| --- | --- | --- | ---: | ---: |
| 14:00 | prod | checkout-api | 1200 | 18 |
| 14:00 | prod | payment-api | 650 | 4 |
| 14:01 | prod | checkout-api | 1350 | 45 |

These counts come from **events stored in SQL** and do not automatically match Prometheus `rate()` when instrumentation, sampling, or time boundaries differ.

### 14.3. Refresh Is Not Automatic

Standard PostgreSQL materialized views do not update automatically as raw tables receive new rows. Schedule a job/cron/ETL to refresh:

```sql
REFRESH MATERIALIZED VIEW service_http_requests_1m;
```

This can re-scan and recompute large datasets at significant cost. `REFRESH MATERIALIZED VIEW CONCURRENTLY` imposes specific unique-index and view requirements; never assume adding `CONCURRENTLY` makes it incremental or guaranteed to work.

For near-continuous updates, consider **aggregate tables maintained by ETL/streaming pipelines** or continuous aggregates where supported by your database engine, rather than full-table refreshes every minute.

### 14.4. Querying the Materialized View from Grafana

```sql
SELECT
  bucket_start AS "time",
  service,
  SUM(errors)::double precision
    / NULLIF(SUM(requests), 0) AS error_ratio,
  SUM(requests) AS requests,
  SUM(errors) AS errors
FROM service_http_requests_1m
WHERE $__timeFilter(bucket_start)
  AND environment = 'prod'
GROUP BY bucket_start, service
ORDER BY bucket_start, service;
```

Watch out for:

- `NULLIF(...,0)` guards against zero denominators.
- Provided all raw requests are recorded, zero errors can yield `0` from `COUNT FILTER`.
- If ETL drops a slice of data, the view may **lack buckets altogether**; never default-fill with 0.
- This query returns **per-minute** ratios; a 5-minute ratio must aggregate **`SUM(errors)/SUM(requests)`** across five buckets rather than `AVG`ing five ratio values.
- A 1-minute bucket count is not identical to `rate(counter[1m])` because sources and measurement semantics differ.

### 14.5. Late-Arriving Events and Backfills

An event occurring at 14:00 yet written to the database at 14:04 changes the 14:00 bucket once the view refreshes.

Define explicitly:

- Does event time or ingest time assign the bucket?
- Refresh cadence.
- Watermark/delay tolerance for late data.
- Backfill policy.
- When a bucket is considered "finalized".
- Duplicate `event_id` checks.
- Retention for raw vs. aggregate tables.

Never define freshness solely as "the refresh job ran"; verify against raw ingestion timestamps and post-refresh counts.

### 14.6. SQL Views vs. Recording Rules

| Dimension | Prometheus recording rule | SQL materialized aggregate |
| --- | --- | --- |
| Source | Time series and PromQL | Relational SQL/events |
| Output | New time series | Rows/columns/buckets |
| Evaluation | Ruler interval | Refresh/ETL cadence |
| Cardinality | Metric label sets | `GROUP BY` key combinations |
| Counter rates | Built-in PromQL functions | Requires explicit counter/time logic |
| Backfill | Depends on TSDB/ruler/replay | Depends on jobs/materialized view |
| Inventory joins | Limited by vector matching/labels | Natural SQL `JOIN`s with keys |
| Data latency | Evaluation + source lag | Ingestion + refresh |
| Grafana usage | Prometheus/Mimir datasource | PostgreSQL/SQL datasource |

---

## 15. Aggregating Across Loki and Tempo: Count the Right Subject

### 15.1. Repeated Loki Log Metric Queries

Suppose many dashboards count log lines containing `"timeout"` per service over 5 minutes:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "timeout" [5m]
  )
)
```

The output is **log lines in the window**, not failed HTTP requests. If a single request writes three lines or logs are sampled/dropped, counts do not match requests.

Loki rulers and integrated deployments may support recording/alerting rules via their own mechanisms. When considering them:

- Verify your Loki version and ruler support the desired rule type.
- Confirm where recorded metrics/remote-writes land.
- Confirm tenant permissions.
- Document labels and output unit as **log lines/5m**.
- Never plug this metric into a request error ratio whose denominator counts requests without valid population alignment.

### 15.2. Tempo and `metrics-generator`

Tempo focuses on traces. When dashboards repeatedly query latency/service graphs, the right source may be **span metrics / service graph metrics** emitted by `metrics-generator` or an equivalent pipeline into a metrics backend.

Then:

- Traces remain for individual request debugging.
- Span metrics are queried as time series and can use recording rules if needed.
- Verify pipeline sampling and aggregation semantics.
- Never treat sampled traces as the service's full population.
- Never average a few span durations into service-wide p95 request latency.

### 15.3. Respect Signal Boundaries

| Signal | Data to retain | When to aggregate |
| --- | --- | --- |
| **Metrics** | Counters, gauges, histograms, proper labels | When stable calculations are heavily reused |
| **Logs** | Events/text, metadata, timestamps | When needing log-event counts/rates/trends with clear semantics |
| **Traces** | Trace/span IDs, dependency trees, durations | When pipelines emit well-defined span metrics/summaries |
| **Annotations** | Deploy/rollback/maintenance events | Usually not recording metrics; query event sources directly |

A recording rule **never replaces** retaining logs and traces for root-cause analysis.

---

## 16. Verifying Recording Rules Against Raw Expressions in Explore

### 16.1. Goal

Prove `service:http_requests_5xx:rate5m` accurately reflects its underlying raw expression, and `service:http_requests_5xx:ratio5m` computes the right fraction.

### 16.2. Query A — Raw Expression

```promql
sum by (environment, service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
```

### 16.3. Query B — Recorded Metric

```promql
service:http_requests_5xx:rate5m{
  environment="prod"
}
```

### 16.4. Reconciliation Workflow

1. Open **Explore** on the exact Prometheus/Mimir datasource holding recorded series.
2. Select an **absolute time range** spanning multiple evaluations.
3. Run A and B in separate queries.
4. Check labels: `environment` and `service` appear identically on both.
5. Check units: both represent errors/second.
6. Compare values at the exact timestamps written by the recording rule—never compare an arbitrary instant against a sample recorded a minute earlier.
7. Check for services present only in A or only in B.
8. Inspect evaluation delays, stale outputs, and query errors.
9. Verify against the **actually deployed rule expression**, not merely documentation.
10. Repeat checks across traffic spikes, low traffic, restarts, and missing series.

### 16.5. Numeric Comparison with Deliberate Tolerance

Due to floating-point arithmetic, sample alignment, and rate extrapolation, minor differences can arise. Depending on requirements, a check might use:

\[
|a-b| \le \varepsilon_\text{abs}
+ \varepsilon_\text{rel}\max(|a|,|b|)
\]

However, **large discrepancies from mismatched evaluation timestamps, label scopes, windows, or missing series must never be excused with an overly wide tolerance**.

### 16.6. Quick PromQL Diff Check

When both share identical label sets and aligned evaluation timestamps, compare:

```promql
abs(
  service:http_requests_5xx:rate5m{environment="prod"}
  -
  sum by (environment, service) (
    rate(
      http_requests_total{
        environment="prod",
        status=~"5.."
      }[5m]
    )
  )
)
```

Keep in mind an instant query right now may subtract the previous recorded sample from a live raw evaluation. Differences do not automatically prove broken logic; for rigorous QA, **evaluate at the exact timestamp of a rule sample** using source data available at that instant.

### 16.7. Critical Question: Is the Rule Emitting Series Yet Stale?

`count(recorded_metric)` confirms series exist in the evaluation lookback, not that samples are fresh. Combine with checks on last-sample timestamps and evaluator health metrics for your environment.

A stale recorded metric remains visible during lookback even while the raw query has already shifted.

---

## 17. Query Inspector: Measure Before and After, Never Optimize by Feel

### 17.1. Establish a Baseline

On a dashboard with multiple panels sharing a long expression:

- List panels and RefIDs.
- Record interpolated query text after variable substitution.
- Freeze time range, step, query mode, and `Max data points`.
- Use **Query inspector** and backend metrics to measure query latency/request counts.
- Record returned series and point counts.
- Note any errors, timeouts, or query cost metrics if supported.
- Confirm which expressions are genuinely identical.

Never assume a PromQL query is expensive just because it has many parentheses.

### 17.2. After Switching to the Recorded Metric

Switch a pilot group of panels to:

```promql
service:http_requests_5xx:ratio5m{
  environment="prod"
}
```

Then:

1. Keep identical time range and presentation settings.
2. Compare output values against baseline across known services.
3. Re-measure query latency and response size.
4. Confirm series counts remain accurate.
5. Check freshness and evaluation lag.
6. Monitor ruler load and storage impact.
7. Update dashboard descriptions with the metric definition.

### 17.3. Avoid Unfair Comparisons

Never benchmark the raw query over Last 30 days against the recorded query over Last 15 minutes and claim a speedup. Never change time range, `Max data points`, panel transforms, and data sources in the same test without recording it.

If backend caching exists, run repeated tests under controlled cache conditions; a single fast screenshot cannot justify architectural decisions.

### 17.4. Performance Can Actually Degrade

If recorded output cardinality rivals raw cardinality and rules are heavy, you pay periodic evaluation and storage overhead for dashboards nobody opens. Not every recording rule is an optimization.

---

## 18. Re-Checking Formulas After Instrumentation Changes

An application upgrade may rename labels:

```text
status      → status_code
service     → service_name
environment → cluster_environment
```

Direct dashboard queries may get fixed quickly, while legacy recording rules keep querying the old selectors. Then:

- Recorded series stop updating.
- Downstream alert rules go No Data or stale.
- Dashboards using `Last (not null)` cling to old numbers.
- On-call cannot tell whether the breakage is in instrumentation or the rule layer.

### 18.1. Data Source Contract

Document:

- Metric name and type.
- Required labels.
- Status label values (`500` vs. `5xx`).
- Histogram unit and buckets.
- Scrape interval and retention.
- Ownership and service mapping.
- Counter restart behavior.

### 18.2. Tested Change Workflow

When modifying underlying queries:

1. Inspect new raw series in Explore.
2. Update recording rules in staging.
3. Run syntax checks.
4. Reconcile raw vs. recorded across labels and windows.
5. Monitor output series count and evaluation duration.
6. Audit all dashboards and alerts consuming the metric.
7. Deploy with rollback readiness and monitor source health.

### 18.3. Never Silently Change Units Under the Same Metric Name

If `service:http_requests_5xx:ratio5m` returned fraction `0.038` and you edit the rule to multiply by 100 (`3.8`), dashboards configured with Unit Percent (0.0–1.0) break and alerts with threshold `0.05` misfire.

Treat such changes as **breaking changes**. Introduce a new version/metric name or execute a coordinated migration.

---

## 19. Recording Rules Across Multiple Environments and Tenants

### 19.1. The Same Service Can Exist in Both Prod and Staging

A recording rule omitting `environment` during aggregation mixes both:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

If the source holds multiple environments, the output claims `"checkout-api"` while summing prod and staging. Production dashboards can no longer filter by `environment`.

Usually prefer:

```promql
sum by (environment, service) (
  rate(http_requests_total[5m])
)
```

or an explicit selector if the rule is strictly production-only.

### 19.2. Multiple Tenants

In multi-tenant Mimir/Loki deployments, rulers and storage isolate by tenant. Never assume a recording rule in tenant A writes to or can be queried from tenant B.

Verify:

- Ruler tenant context.
- Datasource credentials/org.
- Rule namespace/group.
- Remote-write destination if used.
- Viewer permissions.
- Per-tenant retention and rate limits.

### 19.3. Same Metric Name Across Multiple Tenants

`service:http_requests:rate5m` may exist in several tenants with completely different data. When comparing dashboards, always record **datasource UID, tenant, and environment**; metric name alone never proves identical datasets.

### 19.4. Provisioning and Portability

Never hardcode a staging data source UID in a production dashboard. Promoting across environments requires:

- Deploying rules in the target backend.
- Pointing datasources to the right tenant.
- Matching exact recorded metric names in dashboard queries.
- Pointing alert rules to the right source.
- Aligning notification policies if rules feed alerts.
- Testing freshness and permissions.

---

## 20. Common Design Patterns

### 20.1. Pattern A — "Shared Numerator/Denominator"

Use when the same error ratio appears in many places, and traffic/error rates are also displayed individually.

```text
raw http_requests_total
  ├── service:http_requests:rate5m
  └── service:http_requests_5xx:rate5m
                   │
                   └──── ratio = errors / requests
```

Pros: easy component debugging; eliminates duplicate expensive raw sums. Con: multiple recorded series to manage.

### 20.2. Pattern B — "Final SLI Ratio"

Record the ratio directly into one new metric consumed across most dashboards.

Pros: trivial queries, standardized SLI definition. Con: loses window/denominator flexibility; if 5xx series are absent, ratio output may vanish.

### 20.3. Pattern C — "Bucket Rates First, Quantile Later"

Record `sum by(le,service) rate(_bucket[5m])`, computing p95/p99 at query time.

Pros: reusable histogram buckets; flexible quantile choice. Con: higher bucket series count and storage.

### 20.4. Pattern D — "Regional Layer"

Record by `environment,service,region` when many dashboards compare regions, keeping raw metrics for pod-level drill-down.

Pros: preserves region for on-call triage. Con: cardinality scales with region count.

### 20.5. Pattern E — "SQL Bucket Aggregate"

Use for business events and tables needing IDs, joins, and statuses.

Pros: matches relational schemas; exact event counts possible. Con: refresh lag, late arrivals, compute cost, and different semantics from counter rates.

### 20.6. Pattern F — "Do Not Pre-Record; Optimize the Query"

When only one dashboard runs a light query:

- Filter source labels early.
- Keep range/step reasonable.
- Avoid querying unrendered series.
- Reuse via variables and panel design.
- Leverage caching where appropriate.

Never default blindly to recording rules.

---

## 21. Verifiable Decision Workflow

```mermaid
flowchart TD
  A["Repeated expression spotted<br/>across dashboards/alerts"] --> B{"Identical semantics and<br/>labels/window?"}
  B -- "No" --> C["Standardize definition first<br/>never pre-record drift"]
  B -- "Yes" --> D{"Does query add real cost<br/>or need consistency?"}
  D -- "No" --> E["Keep direct query<br/>use config reuse/hygiene"]
  D -- "Yes" --> F{"Primary source?"}
  F -- "Metrics time series" --> G["Recording rule<br/>Prometheus / Mimir / ruler"]
  F -- "SQL events" --> H["Materialized view<br/>ETL / aggregate table"]
  F -- "Logs / traces" --> I["Define valid metric signal<br/>before choosing aggregate layer"]
  G --> J["Choose grain, labels,<br/>window, interval, unit"]
  H --> J
  I --> J
  J --> K["Verify raw vs. aggregate<br/>correctness + freshness"]
  K --> L{"Accurate and effective?"}
  L -- "No" --> M["Fix definition / rollback<br/>or keep direct query"]
  L -- "Yes" --> N["Gradual rollout + monitor<br/>rules, storage, dashboards"]
```

### 21.1. Decision Criteria Require Numbers

Write a brief decision record:

| Item | Example |
| --- | --- |
| Expression | Service-level 5m HTTP 5xx ratio |
| Consumers | 12 panels, 3 alert rules |
| Baseline query cost | Measured via Query inspector/backend |
| Problem | High latency and duplicated definitions |
| Solution | Pre-record per-service requests/s and errors/s |
| Grain | `environment`, `service` |
| Evaluation | 30s, sustainable by backend |
| Freshness target | Meets internal dashboard/alert SLA |
| Series budget | Projected vs. actual series count |
| Retained raw data | Raw counters kept for drill-down |
| Testing | Raw vs. recorded, missing series, restarts |
| Owner | Observability team |
| Rollback | Revert panels/queries to raw expression |

This is a reasoning aid, not a mandatory system configuration file.

---

## 22. Case Study 1 — Ten Dashboards All Computing Error Ratio

### Scenario

Ten Grafana dashboards and three alert rules compute per-service 5xx ratios. Two dashboards use 1m, most use 5m, and some merge regions, leaving operations struggling to reconcile figures.

### Investigation

1. Inventory all expressions and consumers.
2. Separate 1m vs. 5m queries: do they actually represent the same SLI?
3. Standardize on 5m error ratio for overview dashboards.
4. Set `environment,service` as the common grain.
5. Estimate expected recorded series count.
6. Create rules for requests/s and 5xx errors/s.
7. Optionally create `ratio5m`.
8. Reconcile raw vs. recorded across services and timestamps.
9. Migrate panels in batches while watching performance and freshness.
10. Keep dedicated 1m queries for deep drill-downs if genuinely needed.

### Expected Outcome

- Overview dashboards share one definition.
- Single point of control for the query contract.
- Simpler panel queries.
- Measurably lower read load **when verified**.
- Raw metrics preserved for deep investigation.

**Do not label old 1m/5m dashboards "wrong"** if they answered intentionally different questions.

---

## 23. Case Study 2 — Recorded Ratio Breaks Regional Dashboard Filtering

### Scenario

Rule:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

is named `service:http_requests:rate5m`. A dashboard includes a `region=ap-southeast-1` dropdown, yet the recorded metric lacks the `region` label.

### Symptom

Users switch regions and the chart stays completely unchanged for the whole service. Responders mistakenly think region had zero effect on traffic.

### Root Cause

The rule **dropped `region` during aggregation**. A dropdown cannot restore a discarded dimension.

### Fix

- If per-region views are common, build a `by(environment,service,region)` rule.
- If rare, keep raw metric queries on detail panels.
- Update the panel title to "all regions" if showing service totals.
- Remove or disable the ineffective region dropdown on summary panels.

### Lesson

**Query speed must never come at the cost of a chart lying about the filter promises made by the UI.**

---

## 24. Case Study 3 — Recording Rule Generates Excessive Series

### Scenario

A rule keeps `service,instance,route,status,region`. Dashboards only need per-service error ratio, yet the rule writes hundreds of thousands of series.

### Symptoms

- High ruler query CPU.
- Spiking storage ingest.
- Negligible dashboard speedup.
- Frequent slow rule group evaluations.
- Occasional query timeouts.

### Remediation

1. Inspect actual label combination counts.
2. Compare dashboard needs against retained labels.
3. Switch the overview rule to `sum by(environment,service)`.
4. Keep raw series or a separate region-level rule for investigation.
5. Re-measure series count, evaluation duration, query latency, and storage.
6. Safely deprecate and remove the bloated recorded metric once consumers migrate.

### Lesson

**Recording rules are not free; cardinality is an architectural design constraint.**

---

## 25. Case Study 4 — Averaging Per-Pod p95 Corrupts Service p95

### Scenario

A dashboard needs service p95 latency. A team writes a per-pod p95 recording rule and averages it via `avg by(service)` to avoid querying multi-bucket histograms.

### Problem

Percentiles do not aggregate linearly. Pods carry different traffic volumes and histogram shapes; averaging pod p95 values does not represent request-level p95.

### Fix

- For classic histograms, aggregate **bucket rates** keeping `le` and `service`.
- Apply `histogram_quantile` to the properly aggregated bucket rates.
- Or precompute a valid service-level p95 directly from the combined distribution if only one quantile is ever needed.
- Never `avg` per-pod quantile outputs.
- Verify seconds/ms units and populations.

### Lesson

**Not every expensive calculation can be "split by pod and averaged back together".**

---

## 26. Case Study 5 — Recorded Metric Has Data Yet Stopped Updating

### Scenario

A rule group fails evaluation at 14:02. At 14:15, a Grafana Stat still renders `Last (not null)` of `service:http_requests_5xx:ratio5m = 0.003` in green.

### Risk

Viewers believe current error ratio is 0.3%, even though the ruler produced zero output for the past 13 minutes.

### Diagnosis

1. Check the latest sample timestamp on the recorded series.
2. Check rule group health, failures, and missed evaluations.
3. Check backend/source availability.
4. Run the raw query directly in Explore.
5. Verify whether Stat Reduce is holding a stale value.
6. Inspect No Data/Error/missing-instance policies on alerts consuming the recorded metric.

### Fix

- Fix the evaluator/query failure.
- Add freshness and ruler health monitoring.
- Display stale data as `stale/N/A` rather than Healthy.
- Assess impact on downstream alerts reading the recorded series.

---

## 27. Case Study 6 — SQL Materialized View Looks "Slow" After Deployment

### Scenario

A business dashboard reads a per-minute materialized view of orders. After a deploy, new orders fail to appear on the dashboard for 10 minutes.

### Checks

- Are new rows arriving in the raw events table?
- Is the view refresh job running?
- Did refresh hit errors or locks?
- Does the summary table contain recent buckets?
- Are timezone and bucket boundaries aligned?
- Are there late-arriving events?
- Is the Grafana query targeting the right view and source UID?

### Conclusion

This may reflect **aggregate data freshness**, not a visualization bug. Define refresh SLAs, monitor job health, and alert when aggregates go stale.

---

## 28. Case Study 7 — Fixed Ratio Query While Alerts Keep Using Legacy Metric

### Scenario

A direct PromQL error-ratio query was updated to exclude `/healthz` from the denominator. The dashboard was updated, yet alerts still read the legacy recorded ratio metric.

### Consequences

- Dashboard displays a higher error ratio.
- Alert rule evaluates a lower error ratio.
- On-call thinks alerting is broken.
- SLO definitions diverge.

### Workflow

1. Audit contracts and queries across dashboards, recorded metrics, and alerts.
2. Finalize policy on whether health checks count.
3. Assess impact and backward compatibility.
4. Update the recording rule or introduce a new versioned metric.
5. Test side-by-side in staging/canary.
6. Roll out alert and dashboard updates together.
7. Watch for no-data gaps and historical discontinuities during cutover.
8. Document the definition-change date for long-term trend analysis.

### Lesson

**A recorded metric is an internal data API.** Changing semantics can be a breaking change for downstream consumers.

---

## 29. Case Study 8 — Premature Optimization of an Already-Cached Query

### Scenario

A short PromQL expression repeats across panels. A team adds a new recording rule, yet query latency barely budges while ingest volume rises.

### Investigation

- What were the initial cache hit rate and query cost?
- Was the expression actually called often?
- Did the backend already cache/optimize it?
- Did multiple consumers actually use the rule output?
- What are the cardinality and evaluation interval?
- Would dashboard query cleanup or reuse suffice without persistent series?

### Decision

If a recording rule yields no measurable consistency or performance benefit, **decommission it cleanly** once consumers are verified clear. Never keep an extra data tier solely because "it already exists".

---

## 30. Case Study 9 — Recorded Metric Used as Denominator with Mismatched Window

### Scenario

Numerator uses `service:http_requests_5xx:rate5m`, while denominator uses `service:http_requests:rate1h`. The panel author divided them because both have unit requests/s.

### Problem

Matching units is not enough: **measurement windows differ**. During traffic spikes, a 1-hour average rate diverges sharply from the 5-minute rate; the ratio no longer measures "5xx within the same 5 minutes".

### Fix

- Match numerator and denominator rate windows, or define multi-window SLOs explicitly.
- Encode windows in metric names/contracts.
- Check label sets.
- Compare against raw expressions at identical evaluation times.
- Never rely on Grafana Unit formatting alone.

---

## 31. Case Study 10 — Loki Timeout Logs Turned into "Error Requests" on Dashboard

### Scenario

A team creates a recording rule from Loki `count_over_time({service="checkout-api"} |= "timeout" [5m])` and names it `checkout_error_requests_5m`.

### Problem

One request can emit multiple log lines, retry logs, or be sampled/dropped. Log line count **is not** failed HTTP request count. The dashboard misled viewers and alert rules about population.

### Fix

- Rename metric/description to `timeout_log_lines_5m` if that is what it actually measures.
- To count HTTP error requests, use request-level counters or deduplicated events with unique request IDs.
- Document source semantics on the dashboard.
- Never divide log counts by HTTP request rates without a verified 1:1 mapping.

---

## 32. Lab 1 — Creating and Verifying a Basic Recording Rule

**Goal:** Turn a repeated PromQL expression into a semantically sound recorded metric.

**Preparation:** Test Prometheus/Mimir environment with raw `http_requests_total` and rule management access per org workflow. Never edit production without authorization.

**Tasks:**

1. Run raw `sum by(environment,service)(rate(http_requests_total[5m]))` in Explore.
2. Record units, label sets, series count, and timestamps.
3. Design metric name `service:http_requests:rate5m`.
4. Create a rule group with a backend-supported interval.
5. Run syntax validation in your pipeline if available.
6. Deploy to staging and confirm new series appear.
7. Compare raw vs. recorded at matching evaluation timestamps.
8. Record freshness and interval.
9. Attach the recorded metric to a test Time series panel.
10. Keep raw metric links available on the dashboard for drill-down.

**Passing criteria:** Metric name, units, labels, values, and freshness are clear; syntax check alone is never treated as sufficient proof of correctness.

---

## 33. Lab 2 — Measuring Performance and Cost

**Goal:** Prove an optimization produces net benefit.

**Tasks:**

1. Pick two or three dashboards running the same heavy expression.
2. Lock time range, `Max data points`, and filters.
3. Measure baseline query latency.
4. Create the corresponding recorded variant in staging.
5. Measure post-migration query latency.
6. Measure evaluation duration and new series count.
7. Estimate samples/day from cardinality and interval.
8. Compare source CPU/query load and storage.
9. Verify freshness against SLA.
10. Write a metric-backed conclusion: keep or roll back.

**Passing criteria:** Never declare "recording rules are faster" from one screenshot or mismatched test conditions.

---

## 34. Lab 3 — Valid vs. Invalid Ratio Aggregations

**Data:**

| Pod | Requests | Errors |
| --- | ---: | ---: |
| pod-a | 100 | 10 |
| pod-b | 900 | 9 |

**Tasks:**

1. Compute per-pod ratios.
2. Compute the mean of the two ratios.
3. Compute the ratio from summed errors and summed requests.
4. Explain why `5.5%` differs from `1.9%`.
5. Write PromQL structured as `sum by(service)(rate(errors)) / sum by(service)(rate(all))`.
6. Choose which output labels to keep.
7. Name the recorded ratio clearly with its window.
8. Check zero/missing denominator behavior.

**Passing criteria:** Never confuses average-of-ratios with population-weighted ratio.

---

## 35. Lab 4 — Histogram Buckets and p95

**Goal:** Avoid invalid service p95 calculations.

**Tasks:**

1. Identify histogram metric `http_request_duration_seconds_bucket`.
2. Verify `le` label and seconds unit.
3. Create expression `sum by(le,environment,service)(rate(_bucket[5m]))`.
4. Apply `histogram_quantile(0.95, ...)` per service.
5. Test with one low-traffic region and one high-traffic region.
6. Do not average the two per-region p95s.
7. Compare raw histogram query against recorded bucket rates.
8. Check resulting series/bucket count.

**Passing criteria:** Explains why distributions/buckets must be preserved when aggregating percentiles.

---

## 36. Lab 5 — SQL Materialized Aggregates and Refresh

**Goal:** Understand aggregate table freshness.

**Tasks:**

1. Start from an events table with `occurred_at,service,status_code`.
2. Create a view/materialized view in an authorized test environment.
3. Bucket per minute in UTC.
4. `COUNT(*)` requests and `COUNT(*) FILTER` 5xx errors.
5. Query the view from a Grafana Table/Time series.
6. Insert late events into an older bucket.
7. Confirm the view remains unchanged until refresh.
8. Run refresh per staging workflow.
9. Compare raw events against aggregate counts.
10. Document the freshness contract and why it differs from Prometheus rates.

**Passing criteria:** Distinguishes event time, refresh time, and display time; never labels batch views "real time".

---

## 37. Lab 6 — Staged Rollout and Rollback

**Goal:** Ensure multiple consumers never suffer silent formula changes.

**Tasks:**

1. List all dashboards and alerts using the raw query.
2. Record data source UID/tenant and metric contract.
3. Create recorded rule v1 in staging.
4. Build a side-by-side comparison panel (raw vs. recorded).
5. Test missing series, no traffic, and counter resets.
6. Test a service with regional data.
7. Check alert thresholds and No Data policies if adopting the new metric.
8. Switch one canary dashboard to the recorded metric.
9. Measure performance/freshness; verify no labels were lost.
10. Roll back the canary if discrepancies arise.
11. Broaden rollout only after all checks pass.
12. Document owners and deprecation policy.

**Passing criteria:** Correctness verified before broad rollout, with a working path back to the raw query.

---

## 38. Troubleshooting Table When Recorded Metrics Disagree

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Grafana shows No Data for recorded metric | Rule not running, wrong datasource/tenant, or wrong selector | Check rule health, metric name, UID |
| Recorded metric returns old numbers | Evaluation lag/failure, Stat `Last not null` | Inspect last sample timestamp |
| Ratio > 100% | Mismatched numerator/denominator, labels, window, or unit | Inspect raw components and vector matching |
| Dashboard cannot filter by region | Rule dropped `region` label | Check `sum by(...)` and output labels |
| Recorded series count spikes | Kept high-cardinality labels | Count series and label combinations |
| Alerts fire late after adopting recorded metric | Added evaluation interval and ingest lag | Measure end-to-end detection lag |
| SQL aggregate lacks recent data | Materialized view unrefreshed | Check refresh job and lag |
| 14:00 bucket changes later | Late-arriving events | Check watermark and backfill rules |
| Service p95 wrong | Averaged pod/region p95s | Aggregate histogram buckets properly |
| Ratios differ across dashboards | One uses 5m, another uses 1h | Compare full queries and labels |
| Recorded metric vanishes after app upgrade | Instrumentation renamed metrics/labels | Inspect raw metric names and types |
| Rule eval slow | Overly broad query, cost, or cardinality | Check evaluation duration and failures |
| No latency improvement | Raw query was light or well-cached | Run controlled benchmark; check reuse |
| Service missing error ratio | Absent numerator series | Check scrapes and zero-series contract |
| Series mixes prod and staging | Rule aggregated without `environment` | Fix selectors and aggregation |
| Histogram missing `le` | Wrong `group by` or bucket type | Keep `le` for classic histograms |
| Percent shows 380% instead of 3.8% | Query scaled fraction to 0–100 | Inspect raw values and Unit |
| Mimir ruler writes to wrong tenant | Misconfigured storage/remote-write routing | Check ruler tenant and datasource |
| Alerts query legacy metric name | Unmigrated consumer | Audit alert rules and dashboard refs |
| Loki count labeled "requests" | Counted log lines instead | Rename to log lines and document contract |
| Panel transforms differ from recorded metric | Non-equivalent pipelines | Compare raw, transform, and eval steps |
| Cascading rule group failures | Inter-rule dependencies | Inspect rule order, failures, and dependency graph |
| Rule evaluates identical sample repeatedly | Evaluation faster than ingest | Compare scrape/record intervals and freshness |

---

## 39. Self-Check Questions

### Question 1 — Definition

What is a recording rule, and how does it differ from setting Thresholds on a Grafana panel?

### Question 2 — Placement of Computation

An identical PromQL expression appears in 15 dashboards and two alert rules. What must you evaluate before adding a recording rule?

### Question 3 — Choosing the Source

You have millions of order events in PostgreSQL and need counts per service/minute. Is a Prometheus recording rule always the first choice?

### Question 4 — Recorded Values

A rule runs `rate(counter[5m])` at a 30s evaluation interval. Is the output metric a counter, a gauge-like rate, or a window count?

### Question 5 — Two Windows

Does the metric name `service:http_requests:rate5m` mean the dashboard is showing the Last 5 minutes?

### Question 6 — Rules vs. Dashboard Variables

Can a Prometheus rule file read `${service:regex}` directly from a viewer's Grafana dropdown?

### Question 7 — Ratios

Pod A has 100 requests and 10 errors; pod B has 900 requests and 9 errors. What is the true service error ratio?

### Question 8 — Averaging Ratios

If you average pod A and B's ratios, what do you get, and why is it wrong for a service-level SLI?

### Question 9 — Histograms

Can you take the average of p95 across three pods and call it service-wide p95?

### Question 10 — The `le` Label

Which label must a classic histogram recording rule retain so `histogram_quantile` works properly?

### Question 11 — `region` Label

If a `sum by(service)` rule drops `region`, can a dashboard `region` variable recover regional detail?

### Question 12 — Cardinality

A rule emits 5,000 series every 30 seconds. Roughly how many samples does it write per day if no samples are missing?

### Question 13 — Freshness

A Stat reads a recorded series and shows a green `Last (not null)` value. Is it guaranteed to be live current data?

### Question 14 — Alerting

A recording rule outputs `ratio5m`. Does it automatically page on-call when ratio > 5%?

### Question 15 — Evaluation

A rule evaluates every 1 minute while an alert reading it evaluates every 30 seconds. Does the alert receive fresh data on every evaluation?

### Question 16 — No Data

The 5xx numerator lacks series because the exporter hasn't initialized them yet. Can you always treat the ratio as 0?

### Question 17 — PromQL Labels

Numerator uses `sum by(service,status)` while denominator uses `sum by(service)`. Is dividing them safe?

### Question 18 — Unit

A recorded ratio has raw value `0.038`. Which Unit in Grafana displays `3.8%`?

### Question 19 — Low Traffic

A service gets 1 request and 1 error. Should an alert checking `recorded ratio > 5%` always page P1?

### Question 20 — Query Inspector

To prove a recording rule improved speed, which variables must you control in before/after comparisons?

### Question 21 — No Net Benefit

If a raw query is lightweight and rarely run, is creating a recorded series always better?

### Question 22 — SQL Refresh

A materialized view exists, and the raw events table receives new rows. Does the view update immediately on its own?

### Question 23 — Late Arrival

An event occurred at 14:00 yet ingested into SQL at 14:04. How must an aggregate pipeline handle it?

### Question 24 — Loki

`count_over_time` of timeout logs equals 20. Can you call this 20 timed-out HTTP requests?

### Question 25 — Tempo

Traces are sampled. Can you compute service-wide p95 from a few spans and claim it represents all requests?

### Question 26 — Label Changes

The app renames `status` to `status_code`. What must you update across recording rules and dashboards?

### Question 27 — Breaking Change

A ratio rule switches output from `0.038` to `3.8` while keeping the same metric name. What is the risk?

### Question 28 — Multiple Tenants

The same recorded metric name exists in tenants A and B. Are data and permissions guaranteed identical?

### Question 29 — Backfill

A recording rule is added today. Does Grafana automatically get accurate recorded series for the past three months?

### Question 30 — Flexible Quantiles

If you want to switch from p95 to p99 on a recorded metric later, which format should you precompute?

### Question 31 — Query Step

A recording rule writes samples every 30s, while a Last 7d dashboard fetches points every 2m. Does the rule only run every 2m?

### Question 32 — Ownership

Who is responsible when multiple teams share a recorded metric and instrumentation changes schema?

### Question 33 — Missing Instance

A service vanishes from both raw metrics and recorded queries. Can the recorded metric alone detect that an expected service lost telemetry?

### Question 34 — Storage

A rule speeds up dashboards yet creates hundreds of thousands of extra series. Should you judge success purely from dashboard latency?

---

## 40. Reference Answers

1. Recording rules evaluate PromQL on a schedule and store outputs as new series; panel Thresholds alter presentation only and send no alerts/notifications.
2. Check semantics, consumer count, query cost, grain/labels, window, storage/cardinality, freshness, ownership, ruler support, and QA/migration plan.
3. No. SQL materialized views/aggregate tables or ETL fit better when source data is relational event rows.
4. It is a **requests/s rate** (gauge-like derived series), not a counter or window count.
5. No. `rate5m` denotes the **5-minute measurement window at each evaluation**; the dashboard may span 24 hours or 7 days.
6. No. `${service:regex}` belongs to Grafana's query context and is not interpolated by the Prometheus ruler.
7. `(10 + 9)/(100 + 900) = 19/1000 = 1.9%`.
8. `(10% + 1%)/2 = 5.5%`, wrong because pods handled unequal request volumes; sum numerators and denominators first, then divide.
9. No. Quantiles are not additive; merge distributions/histograms properly, then compute quantiles.
10. Preserve `le` alongside required dimensions; classic histograms require buckets for quantile interpolation.
11. No. Aggregation discarded `region`; query raw data or create a separate region-scoped rule.
12. `5,000 × (86,400 / 30) = 14,400,000` samples/day.
13. No. `Last (not null)` can hold stale values; verify timestamps, evaluator health, and source health.
14. No. You need an alert rule, lifecycle config, and notification routing/contact points.
15. No. It may read the same recorded sample twice; account for intervals and freshness.
16. Not by default. Absent series differs from numeric zero; verify instrumentation/scrape/traffic policies.
17. Not safe by default. Vector matching can fail or yield wrong grain; aggregate both sides to identical labels first.
18. **Percent (0.0–1.0)**; raw `0.038` displays as `3.8%`.
19. Not by default. Consider low-traffic floors, sustained duration, SLOs, user impact, and service tier.
20. Match data source, query scope, time range, `Max data points`, query step, cache state, and series count; measure rule/storage load too.
21. No. Evaluation and storage costs can outweigh benefits; keep direct queries or caching/config reuse.
22. No. Standard PostgreSQL materialized views require explicit refresh; other engines provide dedicated continuous aggregates.
23. Define event-time bucketing, refresh/recompute/backfill/watermark policies, and late-data audits.
24. No. Those are log lines, which can repeat per request and suffer sampling/dropping.
25. No. Sampling and span semantics may not represent the full request population; use appropriate metrics/distributions.
26. Update rule selectors, verify raw sources, output labels, freshness, dashboards/alerts, and migration steps.
27. Scale-breaking change: panel Units and alert thresholds break badly; introduce a new version/name or migrate consumers in lockstep.
28. No. Tenants, data sources, retention, permissions, and backends/rulers may differ.
29. No. New recording rules normally emit samples from deployment forward. Historical backfilling requires dedicated backend tooling, not automatic availability.
30. Precompute histogram buckets/compatible distributions preserving required dimensions, then run quantile functions at query time.
31. No. The rule still evaluates every 30s (if healthy); the 2m dashboard step controls only read/display resolution.
32. The metric/observability contract owner team manages versioning, QA, communication, and consumer migrations.
33. Not reliably. Without an expected inventory or telemetry-completeness check, a service can vanish silently from both source and rule output.
34. No. Evaluate overall read/write impact, series count, evaluation health, storage, freshness, and correctness.

---

## 41. Pre-Deployment Checklist for Recording Rules or Aggregated Data

### 41.1. Definition and Usage

- [ ] Clear goal established: **reuse, performance, consistency, or standardized aggregates**.
- [ ] Verified expressions truly duplicate work rather than merely sharing similar panel titles.
- [ ] Defined metric type, unit, numerator/denominator, and rate window.
- [ ] Distinguished requests/s, request counts, and error ratios.
- [ ] Finalized output grain and retained labels.
- [ ] Inventoried all consuming dashboards and alerts.
- [ ] Assigned owner, freshness SLO, and deprecation policy.

### 41.2. Logic and Correctness

- [ ] Counters apply `rate`/`increase` with proper reset handling.
- [ ] Ratios divide summed numerators by summed denominators over identical populations, never averaging ratios wrongly.
- [ ] Histogram quantiles derive from merged distributions/buckets, never averaged per-pod p95s.
- [ ] Clear policies defined for Null, No Data, zero, and zero traffic.
- [ ] Recorded metric never silently changes scale or unit under an existing metric name.
- [ ] `environment`/`service`/`region` labels preserved where needed.
- [ ] Log-line metrics are not masquerading as HTTP request counters.
- [ ] Prod/staging and distinct tenants are never merged unintentionally.
- [ ] Raw vs. recorded results reconciled at identical evaluation timestamps/windows.
- [ ] Test suite covers missing series, counter restarts, and schema changes.

### 41.3. Performance and Operations

- [ ] Baseline query latency and series count measured before changes.
- [ ] Rule evaluation interval matches scrape/ingestion cadence and freshness goals.
- [ ] Rule group health, failures, and missed evaluations monitored.
- [ ] Output cardinality and daily samples stay within budget.
- [ ] Post-optimization query latency measured under identical conditions.
- [ ] Storage, remote write, retention, and tenant limits accounted for.
- [ ] Mechanism exists in Grafana to spot stale recorded metrics.
- [ ] Polling interval not shrunk excessively just for smoother curves.
- [ ] Considered query caching or keeping direct queries where recording adds no net value.

### 41.4. Grafana and Alerting

- [ ] Grafana datasource points to the **exact backend/tenant** storing recorded series.
- [ ] Panel Units match raw outputs (e.g., Percent 0.0–1.0).
- [ ] Dashboard variables filter only labels actually retained in recorded metrics.
- [ ] Explore/Query inspector outputs are fully explainable.
- [ ] Dashboards retain drill-down links to raw metrics, Loki, and Tempo.
- [ ] Panel Transformations are not mistaken for ruler evaluation logic.
- [ ] Alert rules consuming recorded metrics verified evaluation lag and No Data handling.
- [ ] Recording rules are not confused with notification policies or alert rules.
- [ ] Never assumed a panel query works verbatim inside every alert evaluator.

### 41.5. Change Management

- [ ] Rule files and provisioning stored in version control properly.
- [ ] Query syntax and semantics verified in staging.
- [ ] Canary rollout applied to a small subset of panels first.
- [ ] Rollback plan exists to revert to original queries.
- [ ] Data source UIDs, tenants, and metric names verified across environment promotions.
- [ ] Metric contract documentation references raw source locations.
- [ ] All consumers audited before retiring a metric.
- [ ] Runbooks, alert queries, and panel descriptions updated when definitions change.

---

## 42. Summary

**Recording rules** shine when a well-defined PromQL calculation is heavily reused and needs standardization or lower read cost. They persist aggregated outputs as **first-class time series with their own names, labels, intervals, and lifecycles**. Treat every recorded series as a **data product backed by a contract**: exact metric type, window, unit, labels, freshness, and owner.

**Pre-aggregated SQL data** fits better when the source is relational event/transaction tables requiring time buckets, exact event counts, or business joins. Manage refresh schedules, late arrivals, unique keys, and backfills; never equate SQL bucket counts with Prometheus counter rates.

**Grafana** is the visualization and consumption layer. Strong dashboards use recorded metrics for common overviews, retain raw sources for deep dives, expose clear units/freshness, link cleanly to logs and traces, and never mistake a faster-loading line for a more accurate number.

A sustainable workflow:

**Detect duplication → define metric contract → measure baseline cost → pick aggregation layer → design labels/window → reconcile raw vs. aggregate → monitor freshness/cardinality → roll out gradually → monitor and maintain.**

---

## 43. References

These official docs help verify syntax and capabilities for your specific backend and Grafana versions. Exercises do not require production changes or assume every tool is installed:

- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Best practices for recording rules](https://prometheus.io/docs/practices/rules/)
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Standard options and units](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Alerting fundamentals](https://grafana.com/docs/grafana/latest/alerting/fundamentals/)
- [Grafana Mimir documentation](https://grafana.com/docs/mimir/latest/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — Metrics-generator](https://grafana.com/docs/tempo/latest/metrics-generator/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [PostgreSQL — CREATE MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-creatematerializedview.html)
- [PostgreSQL — REFRESH MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-refreshmaterializedview.html)
- [PostgreSQL — Date/time functions](https://www.postgresql.org/docs/current/functions-datetime.html)
