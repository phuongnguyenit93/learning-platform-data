# Representing SLIs, SLOs, and Error Budgets with Explicit Windows

A Grafana dashboard reports **`checkout` has a 99.95% success rate over the last 5 minutes**. An on-call engineer sees a horizontal line labeled "SLO 99.9%" and concludes the service **is meeting its monthly SLO**. That conclusion lacks sufficient basis: 5 minutes is a **short observation window**, whereas the SLO commitment may be evaluated over a **rolling 30-day** or **calendar-month** window. Likewise, remaining error budget cannot be calculated from one 5-minute `rate` point if the commitment is measured across all requests over 30 days.

A good SLO dashboard must answer four distinct yet related questions:

1. **SLI:** which exact user experience is being measured, and from which eligible events?
2. **SLO:** what target is set, over which **evaluation window**?
3. **Error budget:** how much has been spent and how much remains under the **exact same definition/window**?
4. **Burn rate:** how fast is budget currently being consumed, and how urgently should we investigate?

This lesson belongs to the **Metrics Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Throughout the module, learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning for incident analysis. This lesson focuses on **computing and displaying SLIs, SLOs, and error budgets with explicitly stated windows**, not merely picking colors and sleek panels.

After this lesson, you can:

- Define **eligible, good, and bad events** and an SLI with clear user, environment, service, route, and metric-source scopes.
- Distinguish **availability SLI**, **latency SLI**, **success ratio**, **SLO**, **error budget**, **budget consumed/remaining**, and **burn rate**.
- Select, describe, and pin **rolling 30d**, **calendar month**, **dashboard range**, **instant evaluation**, **rate window**, and **alert window**.
- Write PromQL computing windowed ratios, a bucket-based latency SLI, error budgets, and burn rates while handling missing data carefully.
- Choose **Time series, Stat, Gauge, Table, Bar gauge**, and annotations properly without mixing unit scales or hiding missing data.
- Design drill-down paths to **Prometheus Explore, Loki, and Tempo** to verify metric movements.
- Check common pitfalls such as `0/0`, counter resets, inconsistent status labels, double-counting, overly granular labels, sampling, timezones, and data gaps.
- Complete a lab with a reconciliation table, passing criteria, and dashboard handover template.

## 1. Concepts: What Does an SLI Measure, What Does an SLO Promise, and What Does an Error Budget Allow?

### 1.1. SLI — Service Level Indicator

An **SLI** is a quantitative measure reflecting service quality as explicitly defined. Examples:

- **Availability / success SLI:** fraction of eligible requests served successfully.
- **Latency SLI:** fraction of eligible requests completing within a chosen time threshold.
- **Freshness SLI:** fraction of data arriving sooner than an allowed lag.
- **Correctness SLI:** fraction of responses matching business verification checks.

Not every monitoring metric is an SLI. CPU usage, heap memory, or queue depth are valuable root-cause signals, but do not directly measure end-user experience unless explicitly defined as such.

### 1.2. SLO — Service Level Objective

An **SLO** is a target placed on an SLI **over a defined evaluation window**. Example:

> At least **99.9%** of eligible production checkout HTTP responses must not return 5xx errors **over every rolling 30-day window**.

A complete SLO specification must state:

| Attribute | Example |
| --- | --- |
| Subject | Checkout API, production, real users |
| Eligible events | HTTP responses with status codes counted per contract |
| Good events | Responses excluding 5xx per SLI convention |
| Bad events | Responses returning 5xx within eligible set |
| Objective | `99.9%` = `0.999` |
| Compliance window | `30d rolling`, not 5 minutes |
| Source | Consistently instrumented Prometheus counter |
| Exception handling | Rules excluding test traffic, health checks, or canceled requests if stated in contract |
| Reporting time | UTC evaluation time and From–To boundaries |

**SLO is not synonymous with SLA.** An SLA is an agreement that may include contractual or financial remedies; an SLO is an operational engineering objective. Dashboards must state accurately which objective type is displayed.

### 1.3. Error Budget

With an SLO of `99.9%`, the **allowable failure fraction** for an event-based SLO is:

\[
b=1-0.999=0.001=0.1\%.
\]

For `N` eligible requests in the window:

\[
\operatorname{BudgetAllowed}=N \times b
\qquad
\operatorname{BudgetSpent}=\operatorname{BadEvents}.
\]

And:

\[
\operatorname{BudgetRemaining}=
\operatorname{BudgetAllowed}-\operatorname{BudgetSpent}.
\]

Budget can go **negative** when errors exceed the allowance; preserve overspend details in reports even if a Gauge clamps its visual scale.

**Example:** a 30-day window has 1,000,000 eligible requests and 850 5xx errors:

| Metric | Value |
| --- | ---: |
| Eligible requests | 1,000,000 |
| Bad requests | 850 |
| Good requests | 999,150 |
| Observed SLI | **99.915%** |
| SLO | **99.9%** |
| Allowed errors | **1,000** |
| Budget spent | **850 errors** |
| Budget remaining | **150 errors** |
| Budget consumed % | **85%** |
| Budget remaining % | **15%** |

These are **hypothetical training numbers**, not a real system report. If total eligible requests fluctuate across a rolling window, allowed error count also shifts; never treat `1,000` as a constant budget across every month.

### 1.4. Burn Rate — Speed of Error Budget Consumption

Given objective `SLO`, allowable failure fraction is `b = 1 - SLO`. Given the **observed bad-event fraction** in a short window:

\[
\operatorname{BurnRate}
=\frac{\operatorname{BadEvents}/\operatorname{EligibleEvents}}
{1-\operatorname{SLO}}.
\]

- `Burn rate = 1x`: observed error ratio equals the maximum rate allowed by the SLO.
- `Burn rate = 2x`: observed error ratio is double the allowed rate.
- `Burn rate = 0x`: zero errors with a **valid, non-empty denominator**.
- `Burn rate = 14.4x`: observed error ratio is 14.4 times the allowed failure fraction.

**Burn rate is not "% of budget spent".** Burn rate is **relative consumption speed** during the observation window; budget consumed is the **cumulative share of budget lost** over the SLO window. Show both separately with clear time labels.

## 2. Defining the Denominator Properly: Which Events Count?

Mathematically valid division still produces a broken SLI if **numerator and denominator do not draw from the same event set**.

### 2.1. Good, Bad, and Eligible Must Eliminate Ambiguity

Suppose a team defines:

```text
Eligible = responses to user-initiated HTTP API requests
Bad      = eligible responses with HTTP status 5xx
Good     = eligible - Bad
```

Several edge cases require explicit decisions **before writing queries**:

| Event | Eligible? | Why a decision is needed |
| --- | --- | --- |
| HTTP 200 from user | Usually yes | Clear success for HTTP SLI |
| HTTP 500 from user | Usually yes, counted Bad | Server-side failure |
| HTTP 400 from bad client input | Possibly yes, often Good for server availability | Must match the SLI contract |
| HTTP 429 rate limit | Depends on product/contract | Can reflect degraded availability to users |
| Synthetic health checks | Usually excluded when measuring users | Prevent probes from skewing traffic |
| Client/proxy retries | Can count multiple attempts | Clarify attempt vs. user operation |
| Timeout without HTTP response | May be absent from response counters | Must be instrumented if impacting users |
| Lab/staging traffic | No in prod SLO | Never mix environments |
| Internal service-to-service calls | Depends on goal | May warrant a separate dependency SLI |

Never settle for "low 5xx looks good" as an SLI definition if most user failures are **uncounted timeouts**. Response counters capture only events that instrumentation actually records.

### 2.2. Identical Grain and Labels

For a **production service-level** SLI, aggregate numerator and denominator to the same grain:

```text
environment = prod
service     = checkout
population  = eligible user HTTP responses
window      = 30d rolling
```

If the numerator filters `route="/checkout"` while the denominator includes all routes, the SLI no longer answers "failure rate of `/checkout`". If multiple pods serve one request through a proxy, guard against counting the same request at multiple hops; summing two instrumentation layers does not produce a valid denominator.

### 2.3. Risks When Aggregating SLIs Across Services

Suppose two services:

| Service | Eligible | Bad | Success |
| --- | ---: | ---: | ---: |
| checkout | 1,000 | 10 | 99% |
| catalog | 99,000 | 99 | 99.9% |

Arithmetic mean of the two success percentages:

\[
\frac{99\%+99.9\%}{2}=99.45\%.
\]

Yet if the two request sets are disjoint and **validly combined** into one system SLI:

\[
1-\frac{10+99}{1000+99000}=99.891\%.
\]

The two values answer **two different questions**. An "All services" dashboard should never display a single system-wide SLO number by averaging per-service percentages without defined weighting and aggregation rules.

### 2.4. No Traffic Differs from 100% Success

If `EligibleEvents = 0` in the window, `Good/Eligible` is **undefined**, not 100%. Nor should it show 0% as if the service definitely failed. Track this as a separate telemetry/traffic state rendered as **No data / No eligible traffic** per the SLI contract.

## 3. Window Types: The Same Phrase "30 Days" Can Mean Different Things

### 3.1. Rolling SLO Window

**Rolling 30d** at time `T` examines events within the **30 days preceding `T`**. As time advances, the window start slides forward too. At `2026-12-08 12:00 UTC`, this spans roughly `2026-11-08 12:00 UTC` through evaluation time. Define boundary inclusivity and late-arriving data handling explicitly.

Key insight: a rolling 30d SLO chart over time evaluates **each point over a different 30-day lookback window**. It is not a chart of each individual day's error rate.

### 3.2. Calendar-Month SLO Window

A **Calendar month** has fixed start and end boundaries in a designated timezone, e.g., November 2026 UTC:

```text
From inclusive: 2026-11-01T00:00:00Z
To exclusive:   2026-12-01T00:00:00Z
```

Not every month has 30 days. If the SLO contract specifies "UTC calendar month", PromQL `[30d]` **is not equivalent**. Use a query/reporting system computing exact monthly bounds or pin exact from–to bounds and aggregations.

### 3.3. Dashboard Range

The time picker ("Last 6 hours", "Last 7 days", or Absolute From–To) sets the **display/query span** of the dashboard. It **does not alter the SLO window** unless the SLI query explicitly uses that range.

For instance, a Stat querying `increase(...[30d])` still evaluates the 30-day lookback at evaluation time even when the dashboard shows "Last 1 hour". Conversely, a query using `[$__range]` changes statistical meaning whenever a viewer changes the time picker.

### 3.4. Rate Window / Short Window

A Time series using `rate(counter[5m])` computes each point over a **5-minute** window. It is great for spotting spikes, yet a single point never proves compliance or breach of a rolling 30d SLO.

### 3.5. Alert Windows

A burn-rate alert can check pairs like **1h and 5m**, or **6h and 30m**, to catch rapid, sustained budget burn. These are **incident detection windows**, not the primary SLO compliance window.

### 3.6. Dashboard Window Identification Table

| Suggested display title | Formula / window | Role |
| --- | --- | --- |
| `Checkout availability — 5m rolling` | `rate(...[5m])` at each timestamp | Live investigation |
| `Checkout SLI — 30d rolling (as of now)` | `increase(...[30d])` in instant query | SLO evaluation |
| `Checkout budget remaining — 30d rolling` | Budget from eligible/bad over same 30d | Budget risk decision |
| `Checkout burn rate — 1h` | 1h bad fraction / allowed fraction | Measure recent burn speed |
| `Checkout burn rate — 5m` | 5m bad fraction / allowed fraction | Catch immediate spikes |
| `Checkout November 2026 report — UTC` | Fixed 2026-11-01 to 2026-12-01 | Calendar-month report |

Put the **window in the title, subtitle/description, or legend**. Never label everything "Availability %" and force viewers to open the query editor to guess.

## 4. SLI/SLO/Budget 30d Reconciliation Table

We use a count-verified illustrative dataset:

| Service | Eligible requests / 30d | Bad requests / 30d | SLO |
| --- | ---: | ---: | ---: |
| checkout | 1,000,000 | 850 | 99.9% |
| inventory | 500,000 | 900 | 99.9% |
| payment | 400,000 | 100 | 99.95% |

### 4.1. Manual Calculation

| Service | Observed SLI | Allowed bad | Spent | Remaining | Budget consumed |
| --- | ---: | ---: | ---: | ---: | ---: |
| checkout | 99.915% | 1,000 | 850 | 150 | 85% |
| inventory | 99.820% | 500 | 900 | -400 | 180% |
| payment | 99.975% | 200 | 100 | 100 | 50% |

**Interpretation:**

- `checkout` is above its 99.9% SLO in the sample numbers, yet has only 15% of its 30d rolling budget left.
- `inventory` **has exhausted its budget** in the sample window; never color it green just because current RPS is high.
- `payment` has its own **99.95%** objective; never apply checkout's 99.9% target to it.
- Error budgets **expressed as bad-event counts** are valid only when the denominator reflects all eligible events under the same definition.

### 4.2. Core Formulas

For `N > 0`:

\[
\operatorname{SLI}=1-\frac{B}{N},\qquad
\operatorname{ErrorFraction}=\frac{B}{N},
\]

\[
\operatorname{BudgetAllowed}=N(1-SLO),\qquad
\operatorname{BudgetRemaining}=N(1-SLO)-B,
\]

\[
\operatorname{BudgetConsumedRatio}=
\frac{B}{N(1-SLO)},\qquad
\operatorname{BudgetRemainingRatio}=
1-\operatorname{BudgetConsumedRatio}.
\]

**Budget remaining ratio** can be negative when overspent, e.g., `-80%` for `inventory`. A Gauge may clamp min at 0 and show "budget exhausted"; companion Table/Stat panels should report **400 errors over / 180% consumed** so breach magnitude isn't lost.

### 4.3. Two Budget Types That Must Never Be Mixed

| SLO type | Eligible population | Typical budget interpretation |
| --- | --- | --- |
| **Event/request-based** | Eligible requests | Allows a fraction of bad requests out of total eligible |
| **Time/uptime-based** | Eligible time intervals | Allows a fraction of **non-compliant duration** out of total elapsed time |

For example, `99.9% uptime over 30d` allows `0.1% × 30 × 24 × 60 = 43.2 minutes` of downtime if **every minute is measured and downtime is explicitly defined**. It is **not** equivalent to `0.1% of requests` when traffic varies sharply by hour.

**Use minute budgets solely for time-based SLOs**; never present 43.2 minutes as the primary budget for an HTTP request-ratio SLO without an explicit traffic-conversion model.

## 5. PromQL Queries for Availability SLIs with Transparent Windows

The queries below assume a **counter `http_requests_total`** with labels `environment`, `service`, `status` where every eligible HTTP response is counted consistently. This is an **illustrative metric**, not a mandatory Prometheus/Grafana name. If your app emits `http_server_requests_seconds_count`, `http_requests_total{code=...}`, or another metric, check schema, labels, and definitions before adapting PromQL.

### 5.1. Total Request Rate for Operational Time Series

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

**Output:** requests/second, one series per service, at each range-query evaluation timestamp.

- Use **Time series**, unit `req/s` or Grafana equivalent.
- Each point's calculation window is `$__rate_interval`, interpolated by the Prometheus data source.
- Never call this "requests in 30 days".
- Never sum raw counters across pods before applying `rate`; counter resets must be handled per series.

### 5.2. HTTP 5xx Rate for Operational Time Series

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

**Output:** 5xx HTTP responses/second per service. If a service lacks `status` 5xx series in range, the query may **return no series** for it; never automatically treat that as measured 0.

### 5.3. Per-Timestamp Error Fraction and Success SLI in Time Series

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
on (service)
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Output is **error ratio on a 0–1 scale** (given valid numerator, denominator, and positive denominator). For a success SLI, express `1 - error_fraction` while keeping the same missing-data and zero-denominator handling. Direct query:

```promql
1 -
(
  sum by (service) (
    rate(http_requests_total{environment="prod",status=~"5.."}[$__rate_interval])
  )
  /
  on (service)
  sum by (service) (
    rate(http_requests_total{environment="prod"}[$__rate_interval])
  )
)
```

**Success SLI** output is also on `0–1`. `0.999` means **99.9%**, not `0.999%`.

**Important note:** this is an SLI curve over **sliding rate windows** at each timestamp. Never title this curve `"30d SLO"` when `$__rate_interval` may be 5 minutes, 15 minutes, or shift on zoom.

### 5.4. PromQL Label Matching Instead of Panel Joins

After `sum by(service)`, both sides share the `service` grain and identical evaluation timestamps. `on(service)` instructs PromQL to match per service before dividing.

If querying **multiple environments**, preserve `environment` on both sides and match `on(environment,service)`. Never let `service=checkout,env=prod` divide by `checkout,env=staging` just because the service name matches.

For critical SLO and alerting ratios, computing at the source (Prometheus or verified recording rules) is usually more reliable and reusable than running two queries A/B and Joining/Calculating inside each Grafana panel. Panel transformations affect display data only; they do not automatically become alert rule evaluation logic.

## 6. Computing SLI Over a Rolling 30-Day SLO Window

To measure the **ratio across all requests in the 30 days preceding evaluation time**, use `increase` counts on numerator and denominator over the **exact same window**, rather than averaging 5-minute percentage points.

### 6.1. Eligible Requests / Rolling 30d

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod"
    }[30d]
  )
)
```

Output is the **estimated counter increase over 30 days** at evaluation time; Prometheus `increase` extrapolates across scrape boundaries and is not necessarily an exact integer even when underlying events are counts.

### 6.2. Bad Requests / Rolling 30d

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[30d]
  )
)
```

If measuring good events positively instead of "non-5xx", explicitly list which codes count as good. **Never assume good = status 200 only** if the SLI contract counts 201, 204, or other codes as successes.

### 6.3. Rolling 30d SLI — Single Current Result Query

```promql
1 -
(
  sum by (service) (
    increase(http_requests_total{environment="prod",status=~"5.."}[30d])
  )
  /
  on (service)
  sum by (service) (
    increase(http_requests_total{environment="prod"}[30d])
  )
)
```

Run as **Instant** at current evaluation time to produce one value per service for **Stat**, **Table**, or **Gauge** ("30d rolling as of now"). This requires Prometheus to retain at least 30 days of continuous scrapes/coverage for the evaluated span.

If run as a **Range query** over 7 days of history, each point represents the **rolling 30d SLI as of that timestamp**. Adjacent points inherently share heavily overlapping 30d windows—each point is not an independent day or week.

### 6.4. Placing Short-Window and Long-Window Panels Side by Side

| Panel | Query semantics | Decision supported |
| --- | --- | --- |
| `5xx rate — 5m` | `rate(5xx[5m])` | Spot current spikes |
| `5xx fraction — 5m` | `rate(5xx[5m])/rate(total[5m])` | Gauge immediate severity |
| `SLI — rolling 30d` | `1-increase(5xx[30d])/increase(total[30d])` | Assess SLO compliance |
| `Budget remaining — rolling 30d` | `allowed_bad - bad_30d` | Inspect remaining error allowance |
| `Burn rate — 1h & 5m` | Corresponding error fraction / `(1-SLO)` | Prioritize alerts by burn speed |

Panel titles must reflect the differences. **Never compare the current 5 minutes against a 30d threshold and declare an immediate SLO breach**; equally, never point to a green 30d SLI to deny an ongoing outage.

### 6.5. 15 Days of Retention Cannot Prove a 30-Day SLO

If Prometheus retains only 15 days of data, `increase(metric[30d])` evaluates over whatever partial data remains or returns incomplete series—**not proof of 30d SLO compliance**. Provision adequate retention (remote storage, verified recording rules, or a dedicated SLO system), check coverage, and mark `NOT_VERIFIED` when retention falls short.

Also note: changing label or metric names mid-30d window can drop part of a service's historical traffic. When updating instrumentation, plan migrations or document SLI continuity breaks.

### 6.6. Why Not Average 5-Minute SLIs?

Example:

| Window | Eligible | Bad | SLI |
| --- | ---: | ---: | ---: |
| 10:00–10:05 | 100 | 10 | 90% |
| 10:05–10:10 | 10,000 | 20 | 99.8% |

Mean of `90%` and `99.8%` is **94.9%**. Yet across the full 10 minutes:

\[
SLI=1-\frac{10+20}{100+10000}
\approx99.703\%.
\]

For an event-based SLO, **total good/eligible** (or total bad/eligible) yields the true population-wide ratio. Averaging window percentages only fits a separately defined question, never substituting for a 30d SLI.

## 7. Computing Error Budgets with PromQL

For `checkout`'s `99.9%` objective:

\[
1-SLO=0.001.
\]

The formulas below illustrate **a shared 99.9% SLO target across selected series**. When services have distinct SLOs (such as `payment` at 99.95%), never apply a blanket `0.001` factor to all services: use per-service SLO target metrics, separate rules, or separate queries per contract.

### 7.1. Allowed Bad Requests — Rolling 30d

```promql
0.001 *
sum by (service) (
  increase(http_requests_total{environment="prod"}[30d])
)
```

Output is **allowed error events given measured eligible volume**, not a percentage and not minutes.

### 7.2. Budget Spent — Rolling 30d

```promql
sum by (service) (
  increase(http_requests_total{environment="prod",status=~"5.."}[30d])
)
```

This is **measured/estimated bad requests from counters** over the same window. For audit-grade exact per-request accounting, account for extrapolation, sampling, and data gaps.

### 7.3. Budget Remaining — Remaining Allowed Errors

```promql
(
  0.001 *
  sum by (service) (
    increase(http_requests_total{environment="prod"}[30d])
  )
)
-
on (service)
sum by (service) (
  increase(http_requests_total{environment="prod",status=~"5.."}[30d])
)
```

Output is **remaining allowed bad events**. With the `checkout` sample numbers, this is ~**150**; for `inventory`, ~**-400**.

If a service's 5xx counter lacks series, subtraction may **return no result** for that service. Do not assume an absent row means zero errors. Require proper instrumentation and separate missing-data checks.

### 7.4. Budget Consumed — 0–1 Ratio

```promql
sum by (service) (
  increase(http_requests_total{environment="prod",status=~"5.."}[30d])
)
/
on (service)
(
  0.001 *
  sum by (service) (
    increase(http_requests_total{environment="prod"}[30d])
  )
)
```

`0.85` means **85% of budget spent**; `1.8` means **180% spent**, not 1.8%.

In Grafana, when displaying budget consumed ratio:

- Choose Unit **Percent (0.0–1.0)** so raw `0.85` renders as `85%`.
- Never clamp the raw query to 0–1 when overspend states must remain visible.
- On a full-budget Gauge, `Max = 1` can visually show hitting 100%, paired with a Table/Stat displaying **180% spent** for breached services.
- Title the panel `Budget consumed — rolling 30d (% allowed)`, never generically `Error rate`.

### 7.5. Budget Remaining — Ratio

```promql
1 -
(
  sum by (service) (
    increase(http_requests_total{environment="prod",status=~"5.."}[30d])
  )
  /
  on (service)
  (
    0.001 *
    sum by (service) (
      increase(http_requests_total{environment="prod"}[30d])
    )
  )
)
```

Raw `0.15` = **15% budget remaining**, while raw `-0.8` = **80% over budget**. Never clamp negative values to 0 before reporting; if a Gauge must clamp for visual layout, provide a companion field retaining exact negative values.

### 7.6. Computing Budgets in an External Aggregated Source

For **calendar months**, massive traffic, multiple Prometheus instances, or audit-exact history, computing everything via `increase[30d]` on every dashboard load may fall short:

- Month lengths vary.
- Post-close period snapshots are required.
- Counter resets, missing samples, and retention limits reduce certainty.
- Label renames mid-period complicate historical merges.
- 30-day queries over high cardinality are resource-intensive.

In those cases, design **recording rules**, data warehouse tables, dedicated SLO engines, or audited aggregate tables. Grafana should visualize **contracted window results** while documenting source and reproducibility.

## 8. Burn Rate and Short/Long Alerting Windows

Burn rate scales recent error fraction against target allowance. For a 99.9% SLO, allowable error fraction is `0.001`:

```text
Error fraction 0.001 (0.1%) → Burn rate 1x
Error fraction 0.002 (0.2%) → Burn rate 2x
Error fraction 0.0144 (1.44%) → Burn rate 14.4x
Error fraction 0.0 (0%)     → Burn rate 0x, given valid denominator
```

### 8.1. 5-Minute Burn Rate PromQL

```promql
(
  sum by (service) (
    rate(http_requests_total{environment="prod",status=~"5.."}[5m])
  )
  /
  on (service)
  sum by (service) (
    rate(http_requests_total{environment="prod"}[5m])
  )
)
/ 0.001
```

**Output unit is `x` (dimensionless multiple)**, not percent. In Grafana, use none/custom unit `x` with thresholds like `1`, `6`, `14.4` per alert policy; **never pick Percent (0.0–1.0)** and turn 14.4x into 1,440%.

### 8.2. 1-Hour Burn Rate

```promql
(
  sum by (service) (
    rate(http_requests_total{environment="prod",status=~"5.."}[1h])
  )
  /
  on (service)
  sum by (service) (
    rate(http_requests_total{environment="prod"}[1h])
  )
)
/ 0.001
```

In Time series, display `Burn 5m` and `Burn 1h` as **two series with window-labeled legends** and matching multiple units. The short window reacts fast yet is noisier; the long window is steadier yet slower—together they give context for triage.

### 8.3. Multi-Window, Multi-Burn-Rate Alerts

A common pattern for a **30-day** **event-based SLO** checks two window pairs:

| Severity | Long window | Short window | Illustrative burn threshold | Purpose |
| --- | --- | --- | ---: | --- |
| Fast, high impact | 1h | 5m | 14.4x | Catch severe rapid budget burn |
| Sustained, moderate impact | 6h | 30m | 6x | Catch prolonged substantial burn |

A standard rule structure triggers when **both the long and short windows** of a pair breach the threshold simultaneously, using consistent conditions and grouping. Numbers `14.4x` and `6x` here are **design examples**, not universal policies for every service.

Assuming roughly uniform traffic over a `720h` 30-day window, 14.4x sustained for 1h consumes roughly:

\[
14.4\times\frac{1}{720}=2\%
\]

of the equivalent time-uniform budget; 6x sustained for 6h consumes roughly:

\[
6\times\frac{6}{720}=5\%.
\]

**Limitation warning:** for **event-based SLOs** with volatile traffic, actual event budget consumed depends on **how many eligible requests** arrive in each period. Those percentages are intuition rules for steady traffic, **not a substitute for counting actual bad events / allowed budget across the window**.

### 8.4. Good Current SLO Can Still Have Severe Active Burn

Suppose `checkout` has 15% of its 30d budget remaining when an error spike drives 5m burn = 30x. `Rolling 30d SLI` may still sit above 99.9% because recent events have not yet flipped the 30-day total. Dashboards should present together:

- **Period SLI & budget** — overall compliance risk.
- **Short/long burn rates** — current damage velocity.
- **RPS and denominator** — statistical confidence and user impact.
- **Freshness/No data** — whether telemetry suffices to draw conclusions.

If 5m burn spikes on just a handful of requests, inspect **eligible count** and low-traffic rules so one isolated error doesn't misprioritize paging. Never delete the error signal; annotate low traffic and tune alert rules cleanly.

### 8.5. Alert Rules Do Not Read Panel Transformations

Grafana-managed alerting evaluates **the rule's own queries and server-side expressions**, not automatically inheriting panel transformations, Units/thresholds, or link behavior from a dashboard Time series.

If a panel displays burn rate accurately yet an alert disagrees, inspect Ref IDs, query windows, evaluation intervals, no-data behavior, label matching, SLO objective, reduction logic, and recording rules. **A red threshold line on a chart does not automatically create an alert.**

## 9. Latency SLOs: p95 Helps, Yet Does Not Replace Fraction Below Threshold

Suppose a latency SLO states:

> **99%** of eligible production checkout HTTP requests complete within **500 ms**, measured over a **rolling 30-day window**.

The SLI must be the **fraction of requests with duration ≤ 0.5 s** out of all eligible requests. It does **not** mean "p95 < 500 ms".

### 9.1. Why Not Use p95 Alone?

- p95 at 400 ms estimates the **95th percentile** of the measured distribution.
- A "99% requests ≤ 500 ms" SLO checks a **stricter percentile/compliance ratio**.
- p95 can stay below 500 ms while only **97%** of requests meet the threshold—still breaching a 99% SLO.
- Histogram-based p95 is an **interpolation estimate**; missing/mismatched buckets distort inferring threshold compliance.

When histograms exist, directly measuring the **count inside the threshold bucket** is clearer than inferring from p95.

### 9.2. Classic Histogram for Latency SLI — Short Window

Suppose classic histogram `http_request_duration_seconds_bucket` provides **`le="0.5"`** and `http_request_duration_seconds_count` tracks the same eligible set. Short rate-window query:

```promql
sum by (service) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      le="0.5"
    }[5m]
  )
)
/
on (service)
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Output is `0–1`, meaning "fraction of histogram observations ≤ 0.5 s in the 5-minute rate window". **Conditions**:

1. The histogram actually exposes `le="0.5"`; without it, this exact 500 ms query cannot be used verbatim.
2. Bucket and `_count` measure identical request populations, labels, environments, and routes.
3. Classic histogram `le` buckets are cumulative; never sum all buckets to get total.
4. Instrumentation does not drop timeouts/failed attempts inconsistently with the SLO definition.
5. Enough samples exist to compute `rate` with a non-zero denominator.

### 9.3. Latency SLI — Rolling 30d

```promql
sum by (service) (
  increase(
    http_request_duration_seconds_bucket{
      environment="prod",
      le="0.5"
    }[30d]
  )
)
/
on (service)
sum by (service) (
  increase(
    http_request_duration_seconds_count{
      environment="prod"
    }[30d]
  )
)
```

Display in Stat `Latency SLI ≤ 500 ms — rolling 30d` with Unit Percent (0.0–1.0) and a **99%** target line/source over the same window. If buckets retain `route` while denominator drops `route`, aggregate both to identical grain before dividing.

### 9.4. Latency Error Budgets Are Separate from Availability Budgets

With a 99% latency SLO, **1% of eligible requests may exceed 500 ms**. That is a **bad latency event budget**, separate from the 99.9% availability HTTP 5xx budget.

Example: out of 100,000 requests, 2,000 exceed 500 ms:

\[
LatencySLI = 1 - \frac{2000}{100000}=98\%.
\]

With a 99% SLO, allowed slow events = 1,000 and spent = 2,000 → **200% of latency budget consumed**. Even with zero HTTP 5xx errors, the latency SLO is breached.

Do not sum "availability errors" and "slow requests" into one combined budget when a single request can be both slow and 5xx; a combined SLO requires defining the **union** of bad events without double-counting.

### 9.5. Still Keep p95 on the Dashboard

A Time series panel `p95 latency — 5m rolling` remains valuable for operations:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod"
      }[5m]
    )
  )
)
```

Because the histogram records **seconds**, raw `0.8` equals **800 ms**. Choose an appropriate duration unit in Grafana; never put threshold `500` on a raw seconds field and think it means 500 ms. Native histograms use different PromQL syntax; verify actual metric type first.

Place p95 next to the latency SLI because they answer **complementary questions**: p95 tracks distribution trends, while the SLI checks **exact compliance within the SLO threshold**.

## 10. Time-Based Uptime SLOs: Budgets Measured in Minutes/Seconds

A service can be measured by **fraction of time available**, rather than fraction of HTTP requests. For instance, synthetic probes check an endpoint periodically:

```text
Target: 99.9% of observed intervals show the service available
Window: Rolling 30 days
Signal: Synthetic probe defined by operations team
Rule: What counts as pass, and how missing probe results are treated
```

### 10.1. Illustrative Uptime Budget

30 days contain:

\[
30 \times 24 \times 60 = 43\,200 \text{ minutes}.
\]

With allowed failure fraction `0.001`:

\[
BudgetDowntime = 43\,200 \times 0.001
= 43.2 \text{ minutes}
= 43 \text{ minutes }12 \text{ seconds}.
\]

This is a **downtime duration budget** assuming continuous observation and complete coverage. It **does not depend** on whether 10 requests or 10 million requests arrive during those 43 minutes.

### 10.2. Probe Sampling Does Not Automatically Equal Exact Duration

With a 0/1 gauge like `probe_success`:

```promql
avg_over_time(
  probe_success{
    job="synthetic-checkout",
    environment="prod"
  }[30d]
)
```

returns the **average of present 0/1 samples in the window**, not automatically the exact time-weighted uptime fraction. It approximates uptime only when:

- Probes execute on a uniform schedule.
- Every sample carries equal time weight.
- Unscraped/uningested periods **are not silently skipped as healthy time**.
- Probe scope and "success" criteria match the target experience.

If telemetry drops for one day, `avg_over_time` can still look high over the remaining samples. Never cite it as proof of 30d SLO compliance. Rigorous uptime accounting needs explicit coverage logic and unknown/downtime attribution per time bucket, often via a dedicated SLO engine or aggregated table.

### 10.3. Calendar-Month Windows Change the Downtime Budget

At `99.9%`:

| UTC calendar window | Minutes in period | Downtime budget |
| --- | ---: | ---: |
| 28-day month | 40,320 | 40.32 minutes |
| 30-day month | 43,200 | 43.2 minutes |
| 31-day month | 44,640 | 44.64 minutes |

If a contract uses calendar months in a non-UTC timezone, define **exact period boundaries**, especially across daylight saving transitions. Never display a hardcoded "43.2 minutes/month" for 28- or 31-day months.

### 10.4. One Dashboard Can Track Both SLO Types

| SLO | Budget unit | Core formula |
| --- | --- | --- |
| HTTP success 99.9% / 30d | Bad requests | `0.001 × eligible requests` |
| Synthetic uptime 99.9% / 30d | Unavailable seconds or minutes | `0.001 × eligible observation duration` |

Build **two separate panels** documenting each measurement model. A "Budget remaining" panel lacking units or window is dangerous because responders cannot tell whether **150 requests** or **15 minutes** remain.

## 11. Selecting Visualizations for Each SLO Question

Choose panel types based on **data structure and the reader's decision**.

| Question | Often suitable visualization | Required fields / units / labels |
| --- | --- | --- |
| Did SLI meet 30d SLO? | **Stat** + target threshold | 30d rolling SLI %, as-of time |
| How did SLI move over a few hours? | **Time series** | Success/error fraction with short rate window |
| Where is the SLO target? | **Reference line/threshold** on Time series or clear Stat | Target `0.999` on same scale as SLI |
| How much budget is spent? | **Gauge** or **Bar gauge**, with number | Budget consumed 0–1 (allowing >100%) |
| How much budget remains? | **Stat** and **Table** | Remaining ratio and remaining bad events |
| Which service is closest to exhausting budget? | **Table** sorted by consumed/remaining | `service`, objective, window, values, freshness |
| Which burn rate is climbing? | **Time series** with multiple windows | `5m`/`1h`/`6h` and unit `x` |
| Which change coincides with errors? | Time series + **Annotations list** | Deploy/rollback at exact event times |
| Which entities miss the latency SLI? | **Table / Time series** | Latency-good fraction and `≤500 ms` threshold |

### 11.1. Sample SLO Dashboard Layout

```text
Dashboard: Checkout SLO — Production
As-of evaluation: [UTC timestamp]
Reporting window: 30d rolling (independent of dashboard picker)

┌──────────────────┬──────────────────┬────────────────────┐
│ SLI 30d          │ SLO target       │ Budget remaining   │
│ 99.915%          │ 99.900%          │ 150 bad requests   │
└──────────────────┴──────────────────┴────────────────────┘

┌─────────────────────────┬───────────────────────────────┐
│ 5xx ratio — 5m rolling │ Burn rate — 5m / 1h          │
│ Time series             │ Time series; unit x           │
├─────────────────────────┼───────────────────────────────┤
│ RPS & 5xx/s             │ p95 latency — 5m             │
└─────────────────────────┴───────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ Table: per-service SLI/budget and latency SLI            │
├─────────────────────────────────────────────────────────┤
│ Annotations: deploy, rollback, maintenance              │
└─────────────────────────────────────────────────────────┘
```

Numbers above come from Section 4's sample dataset. **Display real evaluation timestamps and live data** in deployed dashboards. When telemetry is missing, never let a Stat show an old value as "current".

### 11.2. Stat: One Number Without Losing Definition

For 30d SLI:

- Query **Instant** to fetch one current value per service.
- Title: `Checkout success SLI — rolling 30d`.
- Unit: **Percent (0.0–1.0)** for raw `0.99915`.
- Description: eligible/bad definitions, source, as-of timestamp, SLO target.
- Thresholds use raw `0.999` on the 0–1 scale.
- Show **No data** when denominator is missing or source fails—never `"No value = 100%"`.

Stat is not a historical chart. When someone asks "when did it happen?", provide a link to a Time series or Explore with an explicit time range.

### 11.3. Time Series: Comparing Error Levels Over Time

An SLI/error-fraction Time series helps spot spikes and deploy-related shifts. Ensure:

- **Consistent units** on the shared Y-axis.
- Clear timezone on timestamps.
- Legends stating service/region and **rate window**.
- When series have different SLOs, do not draw a single misleading target line.
- Note how changing the time picker affects step and `$__rate_interval`.
- To compare 5-minute SLI against 30d SLI, use separate panels so viewers do not assume both lines have identical time semantics.

**Never plot success SLI (%) and burn rate (x) on the same axis without clear units and scales**, as shared colors/reference lines cause misreadings.

### 11.4. Gauge / Bar Gauge: Depicting Budget Consumption

A "Budget consumed — rolling 30d" Gauge can use:

```text
Raw value: 0.85
Unit: Percent (0.0–1.0)
Min: 0
Max: 1
Display: 85%
```

At 180% consumed, raw = `1.8`. A Gauge capped at 0–1 appears full at 100%, yet **must not be read as "barely exhausted"**; pair with a Stat/Table showing **180% spent** for breached services. Never use a Gauge to hide overspend severity.

When comparing services with different SLOs, **budget consumed ratio** normalizes them onto a common budget-usage scale, though you should still include **SLO target** and **eligible event volume** columns for context.

### 11.5. Table: Inspecting Both Numbers and Scope

An operational Table can include:

| Column | Checkout example | Why it matters |
| --- | --- | --- |
| Service | checkout | Identity |
| Environment | prod | Avoid mixing lab/staging |
| SLI target | 99.9% | Shows target scale |
| Observed SLI | 99.915% | Current compliance |
| Window | 30d rolling | Avoids calendar-month confusion |
| Eligible | 1,000,000 requests | Denominator magnitude |
| Bad | 850 requests | Actual errors |
| Budget allowed | 1,000 requests | Budget basis |
| Budget remaining | 150 requests | Remaining margin |
| Budget consumed | 85% | Utilization |
| Freshness | Data present up to check time | Prevents stale numbers |

Never use **`Mean`** across rows to get a service-wide or org-wide SLI when rows have different eligible volumes; aggregate numerators and denominators at the source per grain and authorization rules.

### 11.6. Colors, Thresholds, and Text

- Red when budget consumed ≥100% indicates "exceeded allowance" if data is valid.
- Green when SLI ≥ SLO reflects status **for the chosen window**, not proof there is no active outage right now.
- For p95 duration in raw seconds, a 500 ms threshold must be `0.5`.
- For error fraction in raw 0–1, 0.1% must be `0.001`, not `0.1`.
- Pair colors with explicit text—**"no data"**, **"insufficient traffic"**, **"over budget"**—never rely on color alone.

## 12. Windows and Grafana Variables: Automating Without Losing Meaning

### 12.1. `$__rate_interval` Is Not an SLO Window

In Prometheus data sources, Grafana provides `$__rate_interval` to pick a rate window aligned with query interval and scrape settings. It works well for operational trend charts, yet **is not "the length of the SLO period"**. SLO windows must be explicitly defined per contract: `30d rolling` or calendar month.

### 12.2. `$__range` Is Convenient Yet Dangerous in Panel Titles

A query:

```promql
sum(
  increase(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[$__range]
  )
)
```

computes the increase across the **interpolated dashboard time range**, where supported by the datasource. That fits a panel titled `"Requests in selected time range"`, yet **is not fixed at 30d rolling** when viewers switch the picker to 1h.

To report an **invariant 30d SLO regardless of the dashboard picker**, pin a `30d` window in the query/rule; if the panel intentionally tracks the picker, title it "selected range" and never call it an official SLO period.

### 12.3. Timezones and Absolute From–To for Calendar Reports

A calendar-month report must record:

```text
SLO: Checkout availability 99.9%
Reporting period: 2026-11-01T00:00:00Z
                 to 2026-12-01T00:00:00Z (exclusive)
Evaluation / report generated: [actual timestamp]
Eligible events: [definition + measured count]
Bad events: [definition + measured count]
Data source(s): [UID + scope]
```

A viewer's dashboard picker may display local timezone, yet **which events belong to the reporting period** must follow the official reporting timezone/calendar. Midnight in Vietnam and midnight UTC are different instants; never shift reporting boundaries just to match a shift handover.

### 12.4. Dashboard Variables and Access Scope

Variables like `environment`, `service`, and `region` make one dashboard reusable across scopes, but:

- Every SLI/SLO/budget metric must receive the **exact same interpolated variables** on numerator and denominator.
- Selecting **All services** may return multiple series; never collapse them into one combined SLO if services have different targets.
- If each service defines its own SLO, never let a `service` selector keep using a single hardcoded SLO constant.
- Links to Explore/Loki/Tempo must pass the exact `service`/`environment`/time window of the clicked row or point.
- Variables do not replace authorization in Prometheus/Loki/Tempo or Grafana.

### 12.5. Counter Resets and Scrape Gaps Cannot Be Fixed by Formatting

For counters, apply `rate` and `increase` per series before aggregating so resets are handled. Long scrape gaps can leave queries empty or unreliable. **Field options: No value = 0** changes display only and cannot restore lost measurements.

When reporting budgets, missing data source intervals should not be treated as "zero budget spent"; track telemetry gaps and apply appropriate reporting/alerting policies.

## 13. Drilling Down from SLO to Potential Root Causes

An SLO dashboard shows **objective compliance** and degradation speed. When burn rate rises, responders need links to evidence for the exact service, timestamp, and tenant.

### 13.1. Investigation Workflow

```mermaid
flowchart TD
    A["30d SLI + budget remaining"] --> B{"Low budget or fast burn?"}
    B -->|Yes| C["5m + 1h 5xx ratio / RPS"]
    B -->|No| D["Check latency SLI and companion signals"]
    C --> E["Lock down service, route, region, time window"]
    D --> E
    E --> F["Prometheus Explore: raw counters and labels"]
    F --> G["Loki Explore: logs in same window"]
    G --> H{"Real trace_id present?"}
    H -->|Yes| I["Tempo: inspect request/spans and dependencies"]
    H -->|No| J["Investigate logs, metrics, and instrumentation"]
    I --> K["Correlate deploys, annotations, runbook"]
    J --> K
    K --> L["Record hypothesis + evidence + state"]
```

### 13.2. From Time Series to Prometheus Explore

When 5m burn spikes at 09:12:

1. Lock down **`service`/`environment`/`region`**, recording timestamp and time picker range.
2. Check **eligible requests/s** and **bad requests/s** in the same window.
3. Inspect the interpolated query to confirm `status=~"5.."`, route filters, and labels.
4. Check target scrape/retention and sample freshness; flag low confidence if samples are missing.
5. Verify 30d SLI and budget at a **specific evaluation timestamp**, rather than trusting a range-reduced Stat.

Create clear Data links or Panel links such as `"Open metrics in Explore"`, carrying time range and filters where supported.

### 13.3. From Metrics to Loki

Illustrative LogQL query:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

This finds **log lines containing `timeout`**, not an automatic source for HTTP SLIs. When linking to Loki, map Prometheus `service` to `service_name` if Loki labels differ, keep source/tenant/Time aligned, and account for ingest lag and line limits.

A 5xx spike can occur without matching logs due to sampling, log levels, crashes before logging, or broken pipelines. Never treat `No logs` as proof of `No HTTP errors`.

### 13.4. From Loki to Tempo

When a log contains a valid `trace_id`, open the trace via linked traces/derived fields/data links supported by Grafana/Loki/Tempo. An illustrative TraceQL search:

```traceql
{ resource.service.name = "checkout" }
```

This TraceQL searches service traces; it **does not open a specific Trace ID**. Viewing a request waterfall requires a real trace ID from the source, the target data source UID/tenant, and the right time window. Traces may be sampled; a 2 s span duration **does not** mean service-wide p95 is 2 s.

### 13.5. Annotations: Change Markers Are Not Causal Proof

Placing deploy, rollback, and maintenance annotations onto burn rate/5xx/p95 Time series lets responders compare timings. Example:

```text
09:05  Deploy checkout v2.4.1
09:12  5xx rate and burn rate spike
09:18  Rollback completed
09:23  5xx rate drops
```

This sequence **suggests what to investigate**, without proving the deploy caused the errors. Verify:

- Whether query time windows and metric freshness delayed the observed curve shift.
- Whether the release touched the exact affected `service`/`region`/`route`.
- Whether logs, traces, and dependency metrics corroborate the hypothesis.
- Whether concurrent changes occurred (traffic spikes, network disruptions, DB maintenance).

### 13.6. Links Must Keep Incident Windows and SLO Windows Separate

A link from a burn point at 09:12 should open a **narrow investigation window around 09:12**—e.g., 09:00–09:30 UTC—not blindly dump 30 days of raw logs. Meanwhile, the period SLI Stat must continue reporting the **rolling 30d as-of timestamp** compliance window without changing budget definitions to match the narrow link.

Practice uses two time scopes:

- **Incident evidence window:** short window framing the event for metrics/logs/traces.
- **SLO accounting window:** rolling 30d or calendar month for budget accounting.

If a link passes only one scope, clearly document the other scope and reference time.

## 14. No Data, Low Traffic, and Source Discrepancies

### 14.1. Distinguish Four States

| State | Example | Appropriate presentation |
| --- | --- | --- |
| **Measured SLI meeting SLO** | 1M eligible, 850 bad, target 99.9% | `99.915%`, 15% budget left |
| **Measured SLI breaching SLO** | 500k eligible, 900 bad, target 99.9% | `99.82%`, 180% budget spent |
| **No eligible traffic** | Total events = 0 | `N/A / No traffic`, never 100% |
| **Missing/broken telemetry** | Prometheus timeout, scrape gap, missing series | `Unknown / No data` or missing-data alert |

In Grafana, handle null, NaN, ±Inf, Query errors, and empty series semantically—never simply set **`No value = 0%`** or **`No value = 100%`** to keep dashboards looking full.

### 14.2. Absent Error Counter Series Before Any 5xx Occurs

Some systems emit `status="500"` series only after that status code actually occurs. If a service has zero 5xx, `sum(rate(...{status=~"5.."}))` can return an **empty vector**, even while total requests are actively measured.

Operationally, you may want to display 0 bad events when **instrumentation guarantees complete response-code coverage without data loss**. In that case, apply a verified policy to synthesize a zero series matching the service, or use fully initialized good/bad metrics.

Illustrative PromQL fallback **only when source conditions are verified**:

```promql
(
  sum by (service) (
    rate(http_requests_total{environment="prod",status=~"5.."}[5m])
  )
)
or on (service)
(
  0 *
  sum by (service) (
    rate(http_requests_total{environment="prod"}[5m])
  )
)
```

The right branch creates a `service`-labeled zero from the denominator **when the denominator has series**. This fallback does not prove the total metric captured all requests or that targets are healthy. **Never scatter `or vector(0)` everywhere**, because an unlabeled zero fails to match labels and hides broken telemetry.

### 14.3. Zero Denominator

With 0 eligible events, `0/0` is undefined. How queries/visualizations render NaN/Inf varies by source and field type; desired product behavior should be:

```text
0 Eligible in window:
  SLI                = N/A (not enough traffic)
  BudgetAllowed      = 0 events per formula
  BudgetConsumed     = N/A when budget denominator = 0
  BurnRate           = N/A when denominator absent
```

**Never force budget consumed to 0%** when there are no requests; readers might mistake inactivity for healthy full-traffic operation with zero errors.

### 14.4. Low Traffic and Thresholds

One failed request in a 2-request window yields a **50% error fraction**, or 500x burn against a 99.9% SLO. That number is mathematically exact for that tiny sample yet **statistically unstable**; alerting may need minimum eligible-traffic gates or combined long/short windows.

Conversely, high traffic burns far more **actual error budget events** at the exact same burn ratio as low traffic. Therefore, burn Time series need an accompanying **eligible requests** panel/tooltip and predefined alerting rules.

### 14.5. Counter Resets, Label Changes, and Duplicates

A 30d SLI can be corrupted by:

- Aggregating raw counters before `rate`/`increase`, miscalculating across pod restarts.
- Renaming `status` to `code` mid-period, dropping half the history.
- Counting requests at both ingress and app and summing them (double counting).
- Splitting a service into new names per deployment, altering grain mid-window.
- Mixing synthetic health checks with user requests.
- Dropping counter samples during remote-write/network outages.
- Grouping numerator by `route` while grouping denominator by `service`.
- Insufficient 30d retention or unannounced recording rule edits.

Before declaring an actual SLO breach, audit **source data, metric contracts, instrumentation change history, and coverage**.

### 14.6. `up` Does Not Replace User SLIs

Prometheus's `up` metric measures **target scrape success** (from Prometheus's vantage point), not end-user request success. `up = 1` does not guarantee `checkout` returns valid HTTP responses; `up = 0` might mean an unreachable exporter/collector rather than total service outage. Use `up` as a **freshness/telemetry signal**, never as an availability SLI unless the SLO is explicitly defined on scrapes.

## 15. Maintenance, Alerting, and SLO Dashboard Provisioning

### 15.1. Exclusion Windows Must Be in the Contract

Some organizations define explicit rules for announced maintenance, force majeure, or internal traffic. **Never silently erase bad events** merely because a "maintenance" annotation exists.

If an SLO excludes specific traffic or intervals, you must have:

1. An approved exclusion definition.
2. Source data sufficient to distinguish eligible/ineligible events and timestamps.
3. Consistent query or pipeline exclusion across good, bad, and total.
4. Audit/provenance tracking rule changes.
5. Clear footnotes on reports.

Maintenance annotations provide **context**, not an automatic command to alter the denominator.

### 15.2. Inspect Alert Rules Separately

| Component | Dashboard | Grafana-managed alert rule |
| --- | --- | --- |
| Evaluation timestamp | Time picker / Instant query | Rule's scheduled evaluation cadence |
| Query / expressions | Panel queries / transformations | Rule queries and server-side expressions |
| No-data policy | Shows N/A or No data | Configured No Data/Error state handling |
| Threshold | Visual thresholds/colors | Actual alert firing condition |
| Labels | Legend/series/variables | Rule instance labels and routing |
| Notification | Current viewer | Authorized contact points/notification policies |

If burn rate crosses threshold on a panel without triggering a notification, do not assume Grafana is broken. Check whether **an alert rule exists using identical query, window, and objective, and is actively evaluating**, along with pending periods, no-data handling, and notification routing.

### 15.3. Provisioning and Grafana Version Changes

An SLO dashboard managed via JSON/provisioning can lose accuracy across environments even when import succeeds:

| Component | Check after import/provisioning |
| --- | --- |
| Data source UID | Target Prometheus/Loki/Tempo matches right tenant/environment |
| Metric names/labels | Counter and histogram schemas match definition |
| PromQL macros | `$__rate_interval`, `$__range` interpolate as intended |
| SLO window | 30d rolling vs. calendar; did not silently shift |
| SLO target | 99.9% vs. 99.95% per service |
| Raw/formatter units | 0–1 vs. 0–100, seconds vs. ms, `x` vs. percent |
| Ref IDs and expressions | Input/output fields intact |
| Thresholds and overrides | Raw scales and labels consistent |
| Alert rules | Managed at separate rule layer; never assume bundled with dashboard |
| Data links/permissions | Viewers can drill down to authorized sources |
| Retention and freshness | Full 30 days retained without missing samples |

After deploying, run **a reconciliation dataset** like Section 4 and verify in Explore. Never just check that the dashboard opens and Stats look green.

### 15.4. Permissions and SLO Scope

Dashboard variables like `service`, `tenant`, or `environment` ease navigation; they **do not enforce access controls** handled by data sources/backends. Never expose metrics leaking customer traffic, tenant error rates, or sensitive identifiers to unauthorized users.

An organizational SLO must have an **owner** and a reliable data source. When tightening a target from 99.9% to 99.95%, historical comparisons must record which target applied at each date rather than retroactively recoloring history against the new target without notes.

### 15.5. Reports Must Store Enough Data for Reproducibility

For a conclusion like "checkout met/breached 30d SLO", the minimum record includes:

```text
SLI name             : Checkout HTTP success
Eligible events      : User HTTP responses, defined scope
Bad events           : Eligible responses with 5xx
SLO objective        : 99.9%
Window type          : Rolling 30d
Evaluation as-of     : [ISO 8601 UTC timestamp]
Source               : [Prometheus UID / recording rule]
Selectors            : [service=checkout, environment=prod, ...]
Eligible count       : [measured]
Bad count            : [measured]
SLI observed         : [calculated]
Budget allowed       : [calculated]
Budget spent         : [measured]
Budget remaining     : [calculated, may be negative]
Burn windows         : [5m, 1h, 30m, 6h if configured]
Data quality         : [coverage, sample freshness, known gaps]
Owner/next action    : [team and investigation reference]
```

Never place credentials/secrets into reports or shared URLs. For unverified data, mark **`NOT_VERIFIED`**; never present hypothetical numbers as production measurements.

## 16. Investigation Scenario: 30-Day SLO Still Passing While Burn Rate Spikes

**Lab assumptions:** production `checkout` has a 99.9% availability SLO over rolling 30 days. At shift start, the dashboard shows:

| SLO metric (as of 09:00 UTC) | Value |
| --- | ---: |
| Eligible requests in 30d | 1,000,000 |
| Bad 5xx requests in 30d | 850 |
| 30d SLI | 99.915% |
| SLO target | 99.9% |
| Budget allowed | 1,000 bad requests |
| Budget spent | 850 |
| Budget remaining | 150 |
| Budget consumed | 85% |

Per these numbers, the 30-day SLO **has not breached as of 09:00**, yet remaining budget is thin. Responders must not assume the system is safe just because the Stat is green.

### 16.1. Event Timeline and Short Windows

Hypothetical annotations:

```text
09:05 — Deploy checkout v2.4.1 started
09:08 — Deploy completed
09:12 — HTTP 5xx ratio spikes
09:18 — Rollback completed
09:24 — Recovery check
```

At 09:15, the operational dashboard shows illustrative values:

| Metric / query window | Value | Interpretation |
| --- | ---: | --- |
| 5xx fraction / 5m | 1.8% | Error ratio over short window |
| Burn rate / 5m | 18x | `1.8% / 0.1%` |
| 5xx fraction / 1h | 1.5% | Error ratio over longer window |
| Burn rate / 1h | 15x | `1.5% / 0.1%` |
| 30d SLI at 09:00 | 99.915% | Pre-event snapshot, **no longer the as-of 09:15 state** |

If policy checks the **1h/5m pair both exceeding 14.4x**, burn rates of 15x and 18x satisfy the **arithmetic condition of the example**, assuming complete data, aligned timestamps, matching labels, and an active configured rule. Never claim a notification fired without inspecting alert rules and routing.

### 16.2. Why Is 30d Still Passing While the Situation Is Critical?

30d SLI reflects the **entire observed 30-day population**. It moves slowly once millions of good requests sit in history. 5m/1h burn reflects **recent error ratio multiple times above allowance**, warning that remaining budget will be exhausted rapidly if sustained.

For an **event-based budget**, the 150 remaining errors at 09:00 **do not stay static** as traffic arrives. At 09:15, you must re-query **30d eligible/bad counts as of 09:15** to compute the updated remaining budget; never take 18x burn and subtract "budget minutes" as if a request-based SLO were an uptime budget.

### 16.3. Correct Investigation Order

1. Record as-of timestamps of all Stats. Never mix 09:00 budget snapshots with 09:15 burn rates.
2. Verify PromQL 5xx numerator and denominator across identical `service`, `prod`, and 5m/1h windows.
3. Inspect RPS/eligible counts to gauge traffic volume during the burn spike.
4. Compare deploy annotations and time ranges in Grafana; do not immediately claim causation.
5. Open Loki logs for `checkout` across 09:00–09:30 UTC, checking error counts, trace IDs, and ingest delay.
6. With real trace IDs, open Tempo to examine spans and dependency calls.
7. Compare `checkout` metrics against `inventory`/`payment` (if sharing dependencies) to determine localized vs. systemic errors.
8. If authorized, open runbooks/incident management following on-call and production change procedures.
9. After rollback, monitor **short and long burn rates**, updated as-of 30d SLI, and remaining budget.
10. Document observed facts separately from unverified hypotheses.

### 16.4. Evidence-Based Conclusion

You can write:

> "Checkout met its 30d SLO as of 09:00 with a 99.915% SLI and 150 bad requests remaining in budget. After deployment, 5m and 1h windows at 09:15 show burn rates of 18x and 15x, indicating an error rate well above allowance. Current as-of data, logs/traces, and post-rollback recovery must be verified before concluding root cause."

Do not write:

> "SLO is passing, so there is no incident" or "Deploy definitely caused every error because the annotation sits right before the spike."

**SLIs/SLOs guide risk decisions, while logs/traces and cross-checks supply technical evidence of root cause.**

## 17. SLO Dashboard Diagnostic Checklist

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Stat shows 99.99% while 5xx spikes | 30d SLI smooths brief incidents | Open 5m/1h error fraction and burn rate |
| Switching picker to 1h changes "30d SLO" | Query uses `$__range` or wrong Range reduce | Inspect PromQL and evaluation mode |
| Payment SLO shown same as checkout | Hardcoded 99.9% target for all services | Check per-service targets |
| Budget remaining shows negative | Budget overspent or wrong formula | Verify eligible, bad, and objective by hand |
| Gauge full at 100% while Table says 180% | Gauge capped at Max=1 | Keep Stat/Table displaying overspend |
| Error budget says 43.2 min on HTTP request SLO | Confused time-based vs. event-based budget | Check denominator and budget unit |
| 5% error fraction yields 0.95% SLI | Mixed 0–1 and 0–100 / wrong Unit | Inspect raw value and formatter |
| Burn 14.4 displays as 1,440% | Set Percent unit instead of multiple `x` | Use multiple unit and matching thresholds |
| `rate` returns No data on zoom | Window too short or scrape gaps | Check `$__rate_interval` and scrape interval |
| Counter drops after restart, budget wildly negative | Summed raw counters before `rate`/`increase` | Apply `increase`/`rate` per series before aggregating |
| Service with zero 5xx disappears from Table | Bad series doesn't exist; empty vector match | Check status series and zero-fallback policy |
| Service loses SLI when total events = 0 | Zero denominator | Display No eligible traffic / N/A |
| Stat keeps showing numbers after collector outage | `Last not null` picks stale sample | Check sample freshness and scrape status |
| 30d budget shows numbers despite 15d Prometheus retention | Incomplete window coverage | Check retention and historical coverage |
| One route's 5xx ratio abnormally low | Numerator filters route; denominator does not | Compare selectors and grain |
| Latency SLI shows no data | Histogram lacks `le="0.5"` bucket | Check real buckets and seconds unit |
| Low p95 yet 99% latency SLO breached | Confused p95 with good-request fraction | Measure `≤500 ms` bucket / `_count` |
| Org-wide SLI unexpectedly low/high | Averaged per-service percentages | Sum numerators/denominators if contract permits |
| High burn rate during tiny RPS | Tiny denominator, volatile ratio | Inspect eligible count and long/short windows |
| Alert not firing despite red panel burn | Panel threshold differs from alert rule | Read rule query/eval/no-data/notification |
| SLI changes suddenly after import | Different data source UID/label/schema/window | Compare Explore inputs and live config files |
| Loki/Tempo links open wrong error window | Lost time range or label mapping | Inspect actual link URL and target time picker |
| Budget "resets" on the 1st of the month | Calendar-month report labeled rolling 30d | Compare reporting period and boundary rules |
| 100% SLO when datasource is empty | `No value`/zero fallback masks data gap | Check raw series, Query Inspector, and source |

### 17.1. Layered Debugging Workflow

**Layer 1 — SLI contract:** eligible, good/bad, target, grain, exceptions, and metric owner.

**Layer 2 — Windows:** rolling vs. calendar, From–To, as-of evaluation, query step, and rate window.

**Layer 3 — Source:** counter/histogram labels, scrape quality, retention, missing series, status values.

**Layer 4 — Math:** numerator/denominator, matching, zeros, budget allowed/spent/remaining, weighted ratios.

**Layer 5 — Grafana:** Instant/Range, transforms/expressions, field types, Unit/thresholds, panel title/description.

**Layer 6 — Operations:** burn alerts, annotations, drilldown links, alert routing, permissions, provisioning.

If Layer 1 hasn't clarified eligible events, **do not start by tweaking threshold colors**. If Layer 2 has the wrong window, even exact arithmetic answers the wrong SLO question.

### 17.2. Verification Table After Joins/Transforms

When a Table uses queries A (total), B (bad), C (target) plus transformations:

| Step | Input condition | Output check |
| --- | --- | --- |
| A/B Instant | Same evaluation timestamp and window; one row/service | Eligible and Bad have exact labels |
| Join by service | Unique `service` within scope | No lab/prod mixing; no duplicated rows |
| Attach SLO target | Service-specific SLO | `payment` uses 99.95%, not 99.9% |
| Calculate SLI | Eligible > 0 | `1 - Bad/Eligible` numerically exact |
| Calculate budget | Target in 0–1 scale | `Allowed = Eligible × (1 - Target)` |
| Calculate remaining | Allowed and Bad at same grain | Remaining may be negative |
| Organize fields | Calculation fields preserved | Units, labels, link IDs intact |
| Sort/Limit | Numeric `budget consumed` field | Sort before Limit for accurate Top N |

A simpler alternative is **computing SLO metrics at the source** and letting the Table strictly render them. Avoid complex transformation chains that obscure debugging when valid recording rules or aggregated tables exist.

## 18. Hands-On Exercise: Building an SLI/SLO/Error Budget Dashboard in Grafana

### Goal and Preparation

In an authorized **Grafana lab**, build a dashboard for `checkout` containing:

- Stat **HTTP success SLI — rolling 30d**, target `99.9%`.
- Stat **Budget remaining — rolling 30d** (bad requests count and ratio).
- Time series **5xx fraction — 5m** and **Burn rates — 5m, 1h**.
- Table checking eligible/bad/allowed/spent/remaining for at least two services.
- If a histogram exists, a **Latency SLI ≤500ms — rolling 30d** panel; otherwise mark `NOT_VERIFIED`.
- Data links to Explore preserving time range/service; annotations if valid lab events exist.

**Critical condition:** if the Prometheus lab **lacks 30 days of data**, never pretend a 30d SLO query is verified. Perform the math on Section 4's sample dataset and mark PromQL/visualization pieces `NOT_VERIFIED` where metrics or retention are absent. Do not induce production errors to generate bad data; do not create production alerts in this exercise.

### Part A — Write the SLI Contract Before Opening the Dashboard

1. Record service name, environment, owner, and eligible routes/traffic.
2. Record Bad definition (e.g., 5xx HTTP responses); clarify handling of 4xx, timeouts, and retries.
3. Choose `99.9%` SLO for `checkout` and **30d rolling**; note this is a lab assumption, not a company SLA.
4. Record metric source (`http_requests_total` or real metric), `service`/`environment`/`status` labels, and data source UID.
5. Check `30d` queryability, retention, and counter resets/recording rules.
6. Document differences among **30d SLO window**, **dashboard picker**, and **5m/1h rate windows**.

### Part B — Compute by Hand Against Reconciliation Data

7. For `checkout`: eligible = 1,000,000, bad = 850. Compute good = 999,150.
8. Compute SLI = `1 - 850/1,000,000 = 0.99915 = 99.915%`.
9. Compute allowed = `1,000,000 × 0.001 = 1,000 bad events`.
10. Compute remaining = `1,000 - 850 = 150 bad events`.
11. Compute consumed = `850/1,000 = 0.85 = 85%`, remaining ratio = 15%.
12. For `inventory`: eligible = 500,000, bad = 900, target 99.9%. Compute consumed = 180% and remaining = -400.
13. For `payment`: eligible = 400,000, bad = 100, target 99.95%. Compute allowed = 200, consumed = 50%, SLI = 99.975%.
14. Test eligible = 0 and bad = 0; record SLI and consumed/burn as `N/A`, never fabricating 100%.
15. Compare 99.915% success SLI against 99.9% target; explain why "passing as-of" **does not guarantee** no active incident.

### Part C — Verify PromQL Against Real Sources If Available

16. Open Prometheus Explore, locate the real HTTP counter, and inspect labels, metric type, and scrape cadence.
17. Run per-service request rate with `rate(...[$__rate_interval])`, picking a range suitable for Time series.
18. Run per-service 5xx rate with matching labels and rate window; check a service lacking 5xx series.
19. Compute error fraction and success fraction; check raw values and matching timestamps/denominators.
20. Run Instant `increase(...[30d])` for as-of eligible requests if retention suffices.
21. Run `increase(...[30d])` for Bad, checking identical labels/window and flagging missing samples.
22. Compute observed rolling 30d SLI and compare against that service's own target.
23. Compute allowed, spent, remaining, and consumed ratio; do not compare numbers directly against the sample dataset when real data differs.
24. When comparing multiple services, test `payment`'s distinct target rather than applying 99.9% globally.
25. Record Query Inspector details: interpolated PromQL, Ref IDs, Instant/Range, as-of timestamp, data source UID.

### Part D — Configure Visualizations

26. Create Stat `Checkout SLI — rolling 30d`: Percent (0.0–1.0), raw threshold = `0.999`.
27. Create Stat `Budget remaining — rolling 30d` showing bad events; describe eligible-based calculation.
28. Create Gauge/Bar gauge `Budget consumed — rolling 30d`, paired with a Table preserving >100% overspend where applicable.
29. Create Time series `5xx fraction — 5m rolling` with Percent unit and legend stating `5m`.
30. Create Time series `Burn rate — 5m / 1h` with multiple unit `x`, never Percent unit.
31. Add request-rate and error-rate panels/legends so denominators/traffic remain visible.
32. If a matching classic histogram exists, build 30d `Latency SLI ≤500 ms` from `le="0.5"` and `_count`; state latency SLO target, e.g., 99%.
33. Add 5m p95 latency via `histogram_quantile` for investigation, never substituting it for the latency SLI.
34. If Grafana supports annotations and real lab events exist, overlay deploy/rollback markers on Time series; verify event timestamps.
35. Add data links from Table service rows to Prometheus Explore or detail dashboards, preserving environment and incident time range.

### Part E — Intentionally Test Window and Unit Mismatches

36. Change time picker from 1h to 24h. Confirm **Instant 30d rolling SLI** preserves its 30d definition; note whether as-of shifted.
37. Test an equivalent query using `$__range` in a lab panel; demonstrate it becomes "selected range" and requires renaming the title.
38. Switch rate window between `[5m]` and `[1h]` on a test chart; explain why the curves differ.
39. Try Unit Percent (0–100) on raw `0.99915` and observe it renders inaccurately compared to Percent (0.0–1.0); revert it.
40. Try raw burn = `14.4` with Percent mistakenly selected; prove unit must be `x`.
41. On test data, assign bucket duration `0.8` seconds and display ms; verify `800 ms`, with a 500 ms threshold matching raw `0.5 s`.
42. Test a service spanning two regions or deployments; verify labels/Joins do not duplicate eligible/bad counts.

### Part F — Test Missing Data and Handover

43. Test when Bad numerator has no series: never turn empty dashboards into "0% errors" unless a verified zero policy exists.
44. Test when eligible = 0: SLI and burn must never appear as 100% or 0x.
45. Inspect stale samples/No data/scrape gaps in the lab if present; never induce outages.
46. Reconcile Table figures against independent PromQL or hand calculation at the exact same as-of time.
47. Check dashboard after save/reload: titles, query windows, units, thresholds, and data links remain intact.
48. If provisioning is used in the lab, export/import per version and re-verify data source UIDs, labels, recording rules, and SLO objectives.
49. Explicitly note what ran against live data vs. `SIMULATED` or `NOT_VERIFIED`.
50. Complete the report sheet below and confirm zero production changes or out-of-scope actions.

### Practice Results Sheet

| Item | Record |
| --- | --- |
| Grafana version / Prometheus UID | … |
| Service, environment, owner | … |
| SLI eligible/good/bad definition | … |
| SLO objective and evaluation period | … |
| Rolling vs. calendar, timezone | … |
| Evaluation as-of (ISO 8601 UTC) | … |
| Query rate windows and step | … |
| 30d eligible / bad counts | … |
| Observed SLI and SLO target | … |
| Budget allowed / spent / remaining | … |
| Budget consumed (%) | … |
| Burn 5m, 1h, 30m, 6h if applicable | … |
| Latency bucket and threshold (if any) | … |
| Data quality: retention, freshness, gaps | … |
| Do Gauge/Table retain >100% overspend? | PASS / FAIL |
| Are 0–1, 0–100, seconds, `x` units correct? | PASS / FAIL |
| Does alert rule match query/policy? | PASS / FAIL / NOT_VERIFIED |
| Do Loki/Tempo/Explore links keep context? | PASS / FAIL / NOT_VERIFIED |
| Post save/reload/provisioning | PASS / FAIL / NOT_VERIFIED |
| Final result | PASS / FAIL / NOT_VERIFIED |

**Passing criteria:** learner accurately computes SLI and allowed/spent/remaining budget on sample data; explains why 5m SLI differs from 30d SLI; builds panels with explicit Units/windows, explains burn rates, and handles missing data properly; never calls p95 a 99% latency SLI and never converts request-based budgets into downtime minutes.

## 19. Self-Check Questions

**1. How do SLIs and SLOs differ?**  
An SLI is a **quantitative quality indicator** derived from data; an SLO is an **objective for that indicator over an explicit period**, e.g., 99.9% non-5xx eligible responses over rolling 30 days.

**2. Is a 99.95% 5-minute success Stat enough to conclude a rolling 30d 99.9% SLO is met?**  
No. The two use different windows; the SLI must be evaluated over the contracted **rolling 30d** window.

**3. What is the error budget definition for an event-based 99.9% success SLO?**  
Allowable bad events equal **0.1% of eligible events**, i.e., `N × 0.001`. It is not automatically 43.2 downtime minutes.

**4. Checkout has 1,000,000 requests, 850 bad, and a 99.9% target. How much budget remains?**  
Allowed 1,000, spent 850, remaining **150 bad requests**; budget consumed **85%**.

**5. Does Budget consumed = 180% mean the numbers are broken?**  
Not necessarily. It means bad events exceeded the allowance by **80%**; report the breach and preserve the overspend figure in Tables/Stats.

**6. Does Burn rate = 14.4x mean 14.4% of the budget was spent?**  
No. Burn rate is the **observed bad-event ratio / allowable bad ratio** in the observation window; % budget consumed uses counts across the full SLO window.

**7. Why can a green rolling 30d SLI coincide with a very high 5m burn rate?**  
Because 30d holds massive historical event volume, so the long-term indicator shifts slowly; the 5m window reflects an incident unfolding right now.

**8. What are the 1h/5m and 6h/30m alert pairs for?**  
Long/short pairs verify **sustained severity** and filter brief noise; they do not replace the official SLO compliance window.

**9. In a calendar-month report, can you substitute `increase(counter[30d])`?**  
Not automatically. Months have 28/29/30/31 days and fixed timezone boundaries; rolling 30d is not a calendar month.

**10. If the dashboard picker is 1h, does an Instant query `increase(counter[30d])` measure only 1h?**  
No, the selector still looks back 30 days from the query's evaluation timestamp. Distinguish query windows from dashboard ranges.

**11. When can `$__range` make a panel title wrong?**  
When the panel says "30d SLO" yet the query uses the variable picker length (which can switch to 1h or 7d); either rename the title or pin the SLO window.

**12. Why not take the Mean of two SLI percentages across windows with vastly different traffic?**  
Because event-based SLOs measure good/bad across **total eligible events**; simple means of window percentages ignore request weighting.

**13. If Eligible = 0 and Bad = 0, is success SLI equal to 100%?**  
No. Zero denominator makes the ratio undefined; show N/A / No eligible traffic.

**14. Does an absent 5xx series in PromQL prove zero errors?**  
No. Series may be uninitialized, scrapes failing, or selectors wrong; use zero fallback only with verified instrumentation contracts and source checks.

**15. Can a "99% requests ≤ 500ms" SLO be evaluated solely from p95 < 500ms?**  
No. You must measure the **fraction of observations below the threshold** in the right window, such as `le="0.5"` / `_count` in a classic histogram.

**16. What does histogram `le="0.5"` mean?**  
In a classic seconds histogram, that cumulative bucket counts observations with duration **≤ 0.5 seconds** (assuming valid instrumentation). It is not p50 and must never be blindly summed with other buckets.

**17. Can you sum the 5xx error budget and latency SLO budget into a single system budget?**  
Not by default. One request can be both 5xx and slow; distinct SLOs have separate definitions/budgets unless combined via an explicit non-double-counting union rule.

**18. Roughly how much downtime does a continuous 30-day 99.9% uptime SLO allow?**  
**43.2 minutes** (43 minutes 12 seconds), assuming time-based definition and complete measurement coverage. Never apply this to request-based SLOs.

**19. Is `avg_over_time(probe_success[30d])` guaranteed to be exact time-weighted uptime?**  
No. It averages present samples; verify probe cadence, coverage, and handling of missing intervals.

**20. For raw success SLI `0.99915`, which Unit should be used?**  
**Percent (0.0–1.0)** so it renders as 99.915%; the 99.9% target on the raw scale is `0.999`.

**21. What Unit should raw burn rate `14.4` use?**  
A multiple **`14.4x`**, not a percentage.

**22. Why should negative budget values not be hidden?**  
Because negative values show **overspending past the error allowance**; clamping a Gauge at 0/100% hides breach severity.

**23. Does an alert rule automatically inherit a Grafana panel's red threshold?**  
No. Alerting maintains separate queries, evaluation windows, rule expressions, and routing.

**24. Does a deploy annotation right before a 5xx spike prove the deploy caused the errors?**  
No. Investigate time windows, dependencies, logs, traces, traffic, and concurrent changes.

**25. To reproduce "30d SLO passed" a month later, what must be recorded?**  
Eligible/bad definitions, objective, window type, **evaluation timestamp**, source/UID, labels, counts, coverage, query/recording rule, and timezone.

## 20. Standard Pre-Handover Checklist for SLO Dashboards

Minimum checks:

| Criterion | Verification question |
| --- | --- |
| Definition | What experience does the SLI measure; are eligible/bad clear? |
| Target | Which service's SLO—99.9% or 99.95%? |
| Window | Rolling 30d, calendar month, or selected range? |
| As-of | Is the UTC evaluation timestamp clearly shown? |
| Math | Numerator/denominator on identical event sets and grain? |
| Budget | Units in requests, minutes, or % of budget? |
| Raw scale | Percent 0–1/0–100, burn `x`, seconds/ms accurate? |
| Missing data | No traffic, absent series, gaps, and errors separated? |
| Reconciliation | Are eligible/bad counts or recording rule sources shown for auditing? |
| Coverage | Sufficient retention for full period; no silent instrumentation changes? |
| Drilldown | Links preserve service/environment/time to Explore/Loki/Tempo? |
| Alerting | Rules match definitions with proper no-data policies? |
| Permissions | No unauthorized tenant data or credentials leaked? |
| Provisioning | UIDs, schemas, fields, units, and thresholds intact after import? |

If any item cannot be verified, mark **`NOT_VERIFIED`** or note the limitation in the panel description. **Never color an SLO green merely because a query returned a high number when the denominator/source is unconfirmed.**

## Takeaways

**An SLI is measured quality; an SLO is an objective paired with a window; an error budget is allowable failure; burn rate is consumption speed within an observation window.** Grafana dashboards should present **rolling 30d SLI (or official SLO period), objective, budget allowed/spent/remaining, short/long burn, and measured traffic volume** together, each with clear units and timestamps. Never substitute 5 minutes for a monthly window, request budgets for downtime minutes, p95 for threshold compliance ratios, or missing data for success. Compute over identical eligible events, verify queries at source, keep auditable figures in Tables, and combine Prometheus–Loki–Tempo with annotations for investigation. **An SLO metric is trustworthy only when viewers know who it describes, how it was measured, over which window, and what unit the remaining budget actually uses.**
