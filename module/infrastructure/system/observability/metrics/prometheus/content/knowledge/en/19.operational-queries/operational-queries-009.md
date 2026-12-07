# Reading Error Budget Burn Rate and Limits of Inference from Measured Data

## 1. Why Must Error Budget Be Read Alongside Measurement Evidence?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time series through scraping and service discovery, stores them in TSDB, evaluates PromQL, drives recording/alerting rules, and feeds Grafana. Those measurements support operational decisions: how well is the system meeting service objectives, how quickly are failures occurring, and how much **error budget** remains for accepting risk?

A red chart does not automatically mean an SLO is breached. Conversely, a green chart can hide a group of users unable to reach the service. In particular:

- **Burn rate** describes the *relative pace* of error budget consumption, not absolute error counts.
- **Budget consumed** describes *what share of the target period's budget has been spent*, which differs from burn rate.
- **Measured error ratio** reflects only requests/events that actually entered the **denominator** and were recorded.
- **Zero samples** does not mean "zero errors."
- The same 1% error rate can be **1 failed request out of 100** or **10,000 failed requests out of 1 million**: risk and statistical confidence differ dramatically.

**Learning outcomes:** you will be able to compute SLIs, SLOs, error budgets, burn rates, and budget consumed; write PromQL and multiwindow multi-burn-rate alerts; and state precisely what **cannot be inferred** from missing data, low traffic, interpolated histograms, or incomplete observation scope.

## 2. Five Concepts: SLI, SLO, Error Budget, Burn Rate, Budget Remaining

| Concept | Definition | Example |
| --- | --- | --- |
| **SLI (Service Level Indicator)** | Metric representing service quality from a defined perspective | Fraction of successful requests |
| **SLO (Service Level Objective)** | Quantified target with scope and measurement period | 99.9% of valid requests over 30 days must succeed |
| **Error budget** | Allowed failure allowance per SLO | 0.1% of eligible requests in the period |
| **Burn rate** | Ratio of budget consumption rate to the rate matching the target | 10× burn means error ratio is 10× the allowed error ratio |
| **Budget remaining** | Unspent share of the budget over the defined period | 40% of the 30-day budget remains |

An SLO must specify **what is counted**, **where it is counted**, **what counts as good/bad**, **the period length**, and **how missing data is handled**. You cannot merely write "API availability ≥ 99.9%" and pick `up` at random as the SLI.

### Example of a concrete contracted SLO

> Over every rolling 30-day window, at least 99.9% of valid HTTP requests passing through the `orders` service API gateway must succeed. Requests failing with 5xx, exceeding deadlines, or rejected by the gateway due to service-side failures count as **bad**; client requests violating schema contracts are excluded per the approved classification policy. Each logical request is counted once at the gateway.

This is a **hypothetical contract for study**. Another product may choose calendar-month windows, count every retry attempt, or classify `429` and client cancellations differently. The classification policy governs every downstream number.

## 3. Two Kinds of Error Budget to Distinguish

### A. Request-based SLO

Let:

- `N`: **eligible requests** in the period.
- `B`: **bad requests** in the same period.
- `G = N - B`: good requests.
- `S`: SLO target (e.g., `0.999`).

When `N > 0`:

\[
\mathrm{SLI}_{good}=\frac{G}{N}=1-\frac{B}{N}
\]

\[
\mathrm{AllowedBad}=(1-S)\times N
\]

\[
\mathrm{BudgetUsedFraction}=\frac{B}{(1-S)N}
\]

\[
\mathrm{BudgetRemaining}=1-\mathrm{BudgetUsedFraction}.
\]

**Note:** calculations depend on **actual request volume in the period**, not simply elapsed hours. If `N=0`, you cannot divide to claim a 0% error rate or 100% quality; that is a state of **no request evidence**.

### B. Time-based SLO

For a time-based SLO like "service available during 99.9% of minutes," the denominator is **total valid duration** in the period. Over 30 days (720 hours):

\[
\mathrm{AllowedUnavailableTime}
=(1-0.999)\times720h
=0.72h=43.2\ \text{minutes}.
\]

If the service is genuinely unavailable for 15 minutes per the measurement definition, it has spent roughly `15/43.2 ≈ 34.7%` of its time budget.

**The two SLO types are not equivalent.** An API can go down while receiving no requests; a request-based SLI cannot tell how many users would have tried to connect. Periodic synthetic probes observe availability from one network vantage point, without capturing every real user's experience.

## 4. Worked Numerical Example: Reading Budget Used and Remaining

Suppose in the current 30-day period, the service recorded:

| Quantity | Value |
| --- | ---: |
| Required SLO | 99.9% |
| Measured eligible requests | 2,000,000 |
| Measured bad requests | 1,200 |
| Good requests | 1,998,800 |
| Actual bad fraction | 0.06% |
| Actual good SLI | **99.94%** |
| Request-based allowed error budget | **2,000 bad requests** |
| Budget consumed | **1,200 / 2,000 = 60%** |
| Budget remaining | **800 requests**, or **40%** |

Here, **the SLI is meeting 99.9%**, yet the budget is nowhere near untouched. The system has already spent 60% of its permitted bad requests for the observed window.

### Budget is not a static bank account

In a **rolling 30-day window**, both `N` and `B` shift as:

- New requests enter the window and old requests age out.
- A major outage from 30 days ago **exits the window**.
- Traffic surges or drops, changing allowed bad counts.
- Eligible/bad definitions or recording systems change (requiring versioning).

Therefore `BudgetRemaining` can **increase** when an old incident ages out. Never treat it as "unused money saved forever." With calendar-month SLOs, period boundaries behave differently: you must compute from fixed month boundaries rather than `[30d]`.

## 5. Burn Rate: Comparing Measured Error Pace Against Allowed Error Rate

Let `e=1-S` be the SLO's allowed error fraction, and `r_W` the bad-request ratio measured over window `W`:

\[
r_W=\frac{B_W}{N_W},\qquad
\mathrm{BurnRate}_W=\frac{r_W}{e}.
\]

For a 99.9% SLO, `e=0.001=0.1%`:

| Measured error ratio in window | Burn rate | Interpretation |
| --- | ---: | --- |
| 0% | 0× | Zero errors **among measured requests**, assuming valid denominator |
| 0.05% | 0.5× | Half the target allowed error rate |
| 0.1% | 1× | Exactly matching the allowed error rate |
| 0.6% | 6× | Failing 6× faster than target pace |
| 1.44% | 14.4× | Failing 14.4× faster |
| 5% | 50× | Very high error rate relative to SLO |
| 100% | 1,000× | All **measured eligible requests** are bad |

**Burn rate is a dimensionless ratio.** `14.4` does not mean 14.4% failed requests: for a 99.9% SLO, it corresponds to **1.44% errors**.

```mermaid
flowchart TD
    A["SLO = 99.9%"] --> B["Allowed error fraction e = 0.001"]
    C["Bad requests / eligible requests<br/>in window W"] --> D["Observed error ratio r_W"]
    B --> E["burn_rate = r_W / e"]
    D --> E
    E --> F["Assess urgency<br/>and select multiwindow alerts"]
    C --> G["Count bad and total across full SLO period"]
    B --> H["Allowed bad = e × total_period"]
    G --> I["Used budget = bad_period / allowed bad"]
    H --> I
```

## 6. Why 14.4× Over One Hour Is Not Always 2% of Budget Consumed

The **Google SRE Workbook – Alerting on SLOs** uses illustrative thresholds such as:

- **14.4× over 1 hour**, corresponding to roughly **2% of a 30-day budget** under uniform time burn.
- **6× over 6 hours**, roughly **5% of a 30-day budget** under the same assumption.
- **1× over 3 days**, roughly **10% of a 30-day budget**.

Reference calculation:

\[
\mathrm{BudgetSpentFraction}_{\mathrm{uniform}}
\approx \mathrm{burn}\times\frac{\Delta t}{T}.
\]

With `T=720 hours` and `Δt=1 hour`, `14.4 × 1/720 = 0.02` = 2%.

**For request-based SLOs, however, this conversion assumes** requests arrive fairly evenly over time (or request units follow a stable background rate). By actual request counts, the exact share of period budget consumed during slice `W` is:

\[
\mathrm{SpentShareOfPeriodBudget}
=\frac{B_W}{(1-S)N_{\mathrm{period}}}
=\mathrm{BurnRate}_W \times \frac{N_W}{N_{\mathrm{period}}}.
\]

### Counterexample during a traffic spike

Suppose a **30-day period** has 2 million eligible requests total, giving a budget of 2,000 bad requests. During one peak hour there are **100,000 requests** with a **1.44%** error ratio:

```text
Bad requests in peak hour           = 100,000 × 0.0144 = 1,440
Peak hour burn rate                 = 0.0144 / 0.001 = 14.4×
Full-period budget                  = 0.001 × 2,000,000 = 2,000
Period budget spent in that 1 hour  = 1,440 / 2,000 = 72%
```

**Not 2%, but 72%** in this traffic-spike example. Conversely, an ultra-quiet hour with the same 14.4× burn consumes far fewer bad requests.

Takeaway: **use burn-rate alerts to detect urgency**, yet when answering "how much of the period's SLO budget was spent?", use **total bad events and valid denominator across the whole period**. For time-based SLOs measured in equal time slots, the duration formula applies more directly.

## 7. Metric Contract Design: Counting Requests Properly Before PromQL

For consistency across examples, assume each API gateway exposes a Counter:

```text
# HELP slo_requests_total Number of eligible logical requests by SLO outcome.
# TYPE slo_requests_total counter
slo_requests_total{cluster="prod-hcm",service="orders",instance="gw-1",result="good"} 812340
slo_requests_total{cluster="prod-hcm",service="orders",instance="gw-1",result="bad"} 725
slo_requests_total{cluster="prod-hcm",service="orders",instance="gw-2",result="good"} 900120
slo_requests_total{cluster="prod-hcm",service="orders",instance="gw-2",result="bad"} 480
```

The metric contract must explicitly state:

1. **Each logical request is counted once** at the chosen measurement boundary (e.g., API gateway)—not simultaneously at frontend, backend, and proxy.
2. `result="good"` or `result="bad"`, never both; eligible requests are not silently dropped.
3. Gateway timeouts and failures prior to backend HTTP statuses are classified per the SLO definition.
4. Counter `result="bad"` is **zero-initialized** on every replica at startup so "no errors yet" still produces a valid series.
5. Labels `cluster`, `service`, `instance`, and `result` are finite sets; never attach `request_id`, `user_id`, or dynamic URLs.
6. When replicas restart, Counters reset independently; PromQL must apply `rate` **before** `sum`.
7. Any `unknown` or dropped events are not silently omitted from the denominator to advertise a 100% SLI; handle them explicitly.

This is a **hypothetical metric for this lesson**; it is not automatically built into every Prometheus, Spring Boot, or exporter setup.

## 8. PromQL: Measuring Total Requests/Second and Bad Requests/Second

### Total eligible requests/second

```promql
sum by (cluster, service) (
  rate(slo_requests_total{result=~"good|bad"}[5m])
)
```

### Bad requests/second

```promql
sum by (cluster, service) (
  rate(slo_requests_total{result="bad"}[5m])
)
```

### 5-minute error ratio

```promql
sum by (cluster, service) (
  rate(slo_requests_total{result="bad"}[5m])
)
/
sum by (cluster, service) (
  rate(slo_requests_total{result=~"good|bad"}[5m])
)
```

### 5-minute burn rate for a 99.9% SLO

```promql
(
  sum by (cluster, service) (
    rate(slo_requests_total{result="bad"}[5m])
  )
  /
  sum by (cluster, service) (
    rate(slo_requests_total{result=~"good|bad"}[5m])
  )
) / 0.001
```

**An output of 6 means 6× burn**, not six requests/second. Rates were computed **per instance** before `sum by(cluster,service)` so rolling pod restarts handle Counter resets cleanly.

### Why not divide raw Counters?

```promql
# NOT the error ratio of the last 5 minutes:
sum by (service) (slo_requests_total{result="bad"})
/
sum by (service) (slo_requests_total{result=~"good|bad"})
```

That gives the cumulative ratio **since current Counters started** and skews whenever replicas restart at different times. Windowed SLIs require `rate` or `increase` with proper semantics.

## 9. Empty-Vector Traps, Zero Traffic, and Zero Denominators

Some metrics emit `result="bad"` **only after the first error occurs**. Without pre-initialization, numerator `sum(rate(...{result="bad"}[5m]))` can be **empty** rather than 0, wiping the entire division off the dashboard.

### Preferred design

Instrument **both `good` and `bad` from process startup**, starting the `bad` Counter at 0. Once two scrapes and traffic exist, an error ratio of **0** genuinely means **zero bad requests observed** in the window.

### Fallback when the contract is verified

If pre-initialization is not possible, and only when remaining Counters genuinely cover **every eligible request**, you can anchor a zero series from the denominator:

```promql
(
  sum by (cluster, service) (
    rate(slo_requests_total{result="bad"}[5m])
  )
  or on (cluster, service)
  (
    0 * sum by (cluster, service) (
      rate(slo_requests_total{result=~"good|bad"}[5m])
    )
  )
)
/
sum by (cluster, service) (
  rate(slo_requests_total{result=~"good|bad"}[5m])
)
```

`or on(cluster,service)` inserts 0 only for **groups whose denominator exists while numerator is absent**. It never revives vanished groups. Still, if the bad metric disappeared due to an **instrumentation bug or relabeling drop**, this expression **hides the bug**; pair it with health alerts and independent contract checks.

### Zero denominator differs from missing data

If Counters still scrape yet **zero requests occurred**, denominator rate equals 0 and `0/0 = NaN`. If all metrics went stale, the expression returns an **empty vector**. Neither proves "the service is meeting 100% SLO."

```promql
# Show error ratio only for groups with measured traffic.
(
  sum by (cluster, service) (
    rate(slo_requests_total{result="bad"}[5m])
  )
  /
  sum by (cluster, service) (
    rate(slo_requests_total{result=~"good|bad"}[5m])
  )
)
and on (cluster, service)
(
  sum by (cluster, service) (
    rate(slo_requests_total{result=~"good|bad"}[5m])
  ) > 0
)
```

When traffic is 0, panels should display **No observations/No data** per policy rather than forcing 0% errors. Never insert a synthetic denominator via `clamp_min(..., 1)` without understanding how it distorts low-traffic ratios.

## 10. Measuring Period Error Budget Consumed with PromQL

If Prometheus retains **all 30 days completely** and Counters follow the contract, you can estimate:

```promql
# Share of 30-day budget consumed; 1.0 = 100% of budget.
sum by (cluster, service) (
  increase(slo_requests_total{result="bad"}[30d])
)
/
(
  0.001 *
  sum by (cluster, service) (
    increase(slo_requests_total{result=~"good|bad"}[30d])
  )
)
```

Reading results:

- `0.25`: roughly **25% of error budget** consumed across measured requests.
- `1.00`: **100% of budget** consumed.
- `1.40`: **140% of budget** consumed (40% over budget); `BudgetRemaining` is negative.
- `NaN` or empty result: verify denominator, absent data, function behavior, and period coverage.

### Critical limitations of this query

1. `increase()` handles resets, yet **extrapolates at window boundaries**; results can be non-integers and are **not exact counts** when scrapes are missed.
2. `[30d]` is a **rolling window**, not a "calendar month."
3. If Prometheus retention is shorter than 30 days, only **partial data** exists; the query cannot recover expired requests.
4. Rolling deploys, label changes, counting changes, or duplicate identity sources skew statistics.
5. Querying 30 days across many Counter series can be **very expensive**; avoid running it across all production on small steps repeatedly.
6. Output misses client timeouts, gateway drops, or unrecorded requests if instrumentation omits them.

**Therefore:** PromQL is great for investigation and estimation, while **official error budget accounting** dashboards typically rely on an SLO accounting pipeline with explicit time boundaries, data provenance, and missing-data/late-arrival rules.

## 11. Multiwindow Multi-Burn-Rate Alerts: Catching Active Budget Burn

Following the **Google SRE Workbook**, a common starting point for a **99.9% / 30-day SLO** is:

| Tier | Long window | Short window | Burn threshold | Error ratio threshold | Idea |
| --- | --- | --- | ---: | ---: | --- |
| Fast page | 1 hour | 5 minutes | **14.4×** | **1.44%** | Catch severe outages |
| Medium page | 6 hours | 30 minutes | **6×** | **0.6%** | Catch sustained errors |
| Ticket | 3 days | 6 hours | **1×** | **0.1%** | Catch slow prolonged burn |

**Two windows per alert tier**: thresholds must be exceeded in **both the long and short windows**. The long window confirms significant error volume; the short window confirms the budget is still actively burning now. Once the outage ends, the short window clears the alert much faster than a long window alone.

These numbers are **reference starting points, not mandatory standards**. Low-traffic services, daily batch workloads, or time-based SLOs may need custom thresholds and measurements.

```mermaid
flowchart TD
    A["1h error ratio"] --> C{"Both 1h and 5m > 1.44%?"}
    B["5m error ratio"] --> C
    D["6h error ratio"] --> F{"Both 6h and 30m > 0.60%?"}
    E["30m error ratio"] --> F
    C -->|Yes| P["Page: severe burn"]
    F -->|Yes| P
    C -->|No| S["Evaluate other alert tiers"]
    F -->|No| S
```

## 12. Recording Rules Usable for Multiwindow Burn Calculations

Suppose every source label set includes `cluster` and `service`, `result="good|bad"` metrics are pre-initialized, and data is steady. Illustrative rule file:

```yaml
groups:
  - name: slo-request-rates
    interval: 30s
    rules:
      - record: slo:requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[5m])
          )
      - record: slo:bads:rate5m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[5m])
          )

      - record: slo:requests:rate1h
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[1h])
          )
      - record: slo:bads:rate1h
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[1h])
          )

      - record: slo:requests:rate30m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[30m])
          )
      - record: slo:bads:rate30m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[30m])
          )

      - record: slo:requests:rate6h
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[6h])
          )
      - record: slo:bads:rate6h
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[6h])
          )
```

These recording rules store **per-second rates**, not raw Counters. Each rule applies `rate` per instance Counter before summing by `cluster,service`, preventing rolling restarts from looking like fake resets on summed Counters.

### One paging alert covering two burn tiers

```yaml
groups:
  - name: slo-burn-alerts
    interval: 30s
    rules:
      - alert: ServiceErrorBudgetFastBurn
        expr: |
          (
            (
              (slo:bads:rate1h / slo:requests:rate1h) > 0.0144
              and on (cluster, service)
              (slo:bads:rate5m / slo:requests:rate5m) > 0.0144
            )
            or
            (
              (slo:bads:rate6h / slo:requests:rate6h) > 0.006
              and on (cluster, service)
              (slo:bads:rate30m / slo:requests:rate30m) > 0.006
            )
          )
        labels:
          severity: page
        annotations:
          summary: "High SLO burn: {{ $labels.cluster }}/{{ $labels.service }}"
          description: "Verify SLI, request volume, and measurement source before acting."
```

**Operational caveats:** this example assumes a **99.9% request-based SLO**, comparing error ratios against `0.0144` and `0.006` (never compare `14.4` directly against an error ratio). Denominators must have traffic and non-`NaN` values; missing-data/target alerts must remain **independent**.

Do not add `for: 1h` simply because the long window is 1 hour: that delays incident detection. A very short `for` after testing may reduce jitter, though any `for` adds latency.

### Validate before loading

```bash
promtool check rules /etc/prometheus/slo-rules.yml
```

After deploying via your authorized workflow, verify recorded series, labels, and alerts in the Prometheus UI. Never run reload commands or edit production config solely to practice a lesson.

## 13. Why Multiwindow Alerts Do Not Replace Telemetry Health Checks

Multiwindow alerts **fail to fire** when:

- No requests arrive in the short window: ratio becomes `NaN` or empty.
- The entire job drops out of service discovery: Counters get no new samples and `rate` turns empty.
- Instrumentation stops emitting `result="bad"`: numerator disappears, and a flawed zero fallback outputs 0%.
- Recording rule evaluations lag or fail due to overload.
- Prometheus/Alertmanager is down; nothing evaluates alerts.
- Client/gateway tiers suffer failures while backend metrics look fine.

**Add telemetry health alerts** along the collection path:

```promql
# Target monitored yet scrape failed.
up{job="api"} == 0

# Completely missing api target.
absent(up{job="api"})

# Required SLO metric missing on an UP target.
(up{job="api"} == 1)
unless on (job, instance)
slo_requests_total{job="api",result="good"}

# Raw Counter sample count in window.
count_over_time(slo_requests_total{job="api",result="good"}[10m])
```

These expressions hold only when `job/instance` on `up` and the Counter denote the **same target**, `good` is always initialized, and inventory expectations apply. `absent(up{job="api"})` misses one vanished replica out of ten if nine remain; monitor **expected replica counts**.

## 14. Low Traffic: One Error Can Create a Massive Burn Rate

Suppose a service receives only **10 requests per hour** and one fails:

```text
Bad/total       = 1/10 = 10%
SLO             = 99.9%; error allowance = 0.1%
Burn rate       = 10% / 0.1% = 100×
```

Assuming a steady 10 requests/hour over 30 days, total volume is ~7,200 requests and the budget is ~**7.2 bad requests**. A single failed request spent ~**13.9% of the period's budget**. That is not necessarily a systemic outage; it might be an isolated client, network, or service glitch—yet under the SLO contract it carries heavy weight.

### Why can a 10% ratio be inferentially unstable?

- Small sample count: one more failure jumps the ratio from 10% to 20%.
- Ten requests are not a reliable random sample of all user behavior.
- A business-hours-only job may have **zero requests** in the past 5 minutes.
- Retries or multi-request batches make observations non-independent.
- One missed scrape can leave too few points in the window, making `rate` empty.

The fix is **not pretending low-traffic errors don't matter**. Align the SLO and impact policy using **actual request counts**, longer windows, event-level telemetry, synthetic checks, and tailored page vs. ticket tiers. For critical transactions, **a single failure** can still merit a page per business needs.

### Read burn rate alongside request volume

On dashboards, never plot ratios alone; include:

```promql
# Estimated eligible requests over 1h, by service.
sum by (cluster, service) (
  increase(slo_requests_total{result=~"good|bad"}[1h])
)

# Estimated bad requests over 1h, by service.
sum by (cluster, service) (
  increase(slo_requests_total{result="bad"}[1h])
)
```

`increase()` is an **extrapolated estimate with reset handling**, not an exact audit tally if scrapes drop. For formal auditing, use deduplicated request logs/event records.

## 15. Computing SLIs from HTTP Status: 5xx Does Not Equal Every Bad Request

A common operational query:

```promql
sum by (service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
```

This is the **5xx ratio among requests recorded by the Counter**, **not automatically the official SLO error ratio**. It can miss:

- Client timeouts before the app writes an HTTP response.
- Requests blocked at load balancer, ingress, gateway, or DNS/TLS.
- Requests where the app returns HTTP `200` with an error payload.
- Canceled requests: good or bad depends on the contract.
- HTTP `429` or `4xx` caused by overload: may fall under the SLO despite not being 5xx.
- Sampled requests or partial traffic coverage.

Status labels may be named `code`, `status`, or `status_code` depending on instrumentation. **Do not adjust regexes without checking actual label names and contracts**. If the goal is user-perceived quality, measure at an appropriate boundary (gateway/edge plus synthetic/RUM monitoring) rather than backend handlers alone.

## 16. Retries, Caching, and Multi-Tier Measurement Cause Double-Counting or Mask Errors

Suppose a client sends **1 logical request**, and the gateway makes **3 backend attempts**: the first two return 503, the third returns 200.

| Measurement point | Requests | Bad | SLI interpretation |
| --- | ---: | ---: | --- |
| Backend attempts | 3 | 2 | 66.7% attempt failure rate |
| Gateway logical request | 1 | 0 (if within deadline) | Final experience succeeded |
| Gateway logical request, deadline missed | 1 | 1 | User saw an error despite final backend 200 |

Every metric can be **accurate at its own layer**, yet a user-facing SLO must choose **one** consistent counting boundary. Never sum gateway Counters with backend Counters and call it "total requests."

Likewise, fast cache hits can raise the overall SLI while an uncached route fails badly. Break out `route`/`region`/`tier` when separate SLOs exist—while never putting `user_id`/`request_id` in labels causing unbounded cardinality.

## 17. Weighted Aggregation Can Hide a Severely Broken Cohort

Suppose a single service receives traffic:

| Region | Eligible requests | Bad | Error ratio |
| --- | ---: | ---: | ---: |
| Region A | 100,000 | 100 | 0.1% |
| Region B | 100 | 50 | **50%** |
| **Total** | **100,100** | **150** | **≈ 0.1499%** |

Looking only at the total, the system shows an error ratio near 0.15%. Yet **50% of requests in Region B are failing**. A fleet-only dashboard completely masks a severe cohort outage.

### Computing the global ratio properly

\[
r_{\mathrm{global}}=
\frac{B_A+B_B}{N_A+N_B}
=\frac{150}{100100}\approx0.1499\%.
\]

Never compute `(0.1% + 50%)/2` as the global error rate: that unweighted mean of ratios is wrong whenever volumes differ.

### PromQL by cohort

```promql
sum by (cluster, service, region) (
  rate(slo_requests_total{result="bad"}[5m])
)
/
sum by (cluster, service, region) (
  rate(slo_requests_total{result=~"good|bad"}[5m])
)
```

**Split by `region` only if the metric actually carries `region`** and every request maps consistently to one region. Whether SLO commitments are fleet-wide or per-region governs official paging; cohort dashboards still help prevent blind spots for smaller segments.

## 18. Latency SLO: Histogram Fraction Differs from p95

A latency SLO might specify:

> **95% of eligible requests complete in ≤ 300 ms.**

If a classic histogram has an exact `le="0.3"` bucket, measure the **good latency ratio**:

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

For non-negative durations and complete Counter data, **bad fraction** is `1 - good fraction`:

```promql
1 -
(
  sum by (service) (
    rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
```

**Requirement:** the histogram must observe the full eligible population. If timed-out requests never call `observe`, the histogram omits the worst latencies. Record timeouts at the request-entry boundary or use an event-level success/failure metric.

### Native histogram

```promql
1 - histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Native `histogram_fraction` usually **interpolates across bucket resolutions**, so 300 ms is not necessarily an exact bucket count. Classic buckets aligned **exactly to the SLO threshold** can be cleaner for counting "how many slow requests," provided all events are instrumented. For native histograms, know the bucket schema and estimation error.

### Why not use p95 directly as "budget consumed"?

`histogram_quantile(0.95, ...)` estimates a **latency value**, not the **count of threshold-violating requests**. It cannot be summed across replicas or days by averaging p95s. When error budget is defined by the **fraction of requests over 300 ms**, compute **bad/total** rather than guessing budget consumed from a single p95 figure.

## 19. Time-Based Availability: `up` Is Not User Availability

Prometheus generates the `up` metric:

- `up=1`: target scrape succeeded.
- `up=0`: target still monitored, scrape failed.
- `up` **absent**: no matching series at that timestamp (e.g., target removed from discovery).

```promql
avg_over_time(up{job="api"}[24h])
```

yields only the **fraction of observed `up` samples equal to 1**. It does not equal "24h user availability" because:

- Prometheus itself can suffer downtime; missing scrape slots are **not counted as 0**.
- A successful metrics scrape does not prove HTTP business transactions succeed.
- A target removed from discovery drops both `up=0` and `up=1`.
- Sample density varies whenever scrape intervals change.

For time-based SLOs, define health from **probes/transactions representing user experience**, recording one observation per time slot with explicit handling for unknown slots—never substituting backend `up`.

### Synthetic monitoring still has limited scope

Blackbox Exporter `probe_success` reflects **probing from one vantage point**; it does not guarantee every network, region, or user account sees identical behavior. Deploy multiple vantage points if required by the SLO, and define how missed probes are scored.

## 20. Data Gaps and Timing Skew Distort Burn Rates

| Measurement/TSDB flaw | How charts look | Interpretation risk |
| --- | --- | --- |
| Target down while Counter goes stale | Empty error ratio | False belief: "0% errors" |
| Replica dropped from discovery | Sums still show remaining replicas | Masks broken slice of fleet |
| Metrics carry stale explicit timestamps | Live query misses events | Wrong timestamps; undercounts errors |
| Remote write delayed | Central backend lacks recent tail | Alerts fire late or miss completely |
| Missed scrapes | `rate` lacks samples or extrapolates | Skewed error ratio and volume |
| `result="bad"` not pre-initialized | Numerator absent | No series ≠ 0 errors |
| Clock skew / wrong query timezone | Incident shifted on Graph | Misaligned incident correlation |
| Counter reset from restart | Raw Counter drops | `rate` handles if kept per-instance |
| `service` label renamed | Series split or merged | Inconsistent period budget |
| Native histogram mixed sample types | Series dropped with warnings | Latency SLI omits part of population |

### Checking sample freshness

```promql
time() - timestamp(up{job="api"})
time() - timestamp(slo_requests_total{result="good"})
```

Both return the age of the **sample chosen by the instant selector**, not the time of the latest user request. If a series went stale, output is **empty**; `present_over_time(metric[10m])` checks presence in the window, though it also **does not prove the metric is currently live**.

### Checking sample coverage

```promql
count_over_time(up{job="api"}[30m])
sum_over_time(up{job="api"}[30m])
```

`count_over_time` counts `up` samples (including 0s), while `sum_over_time` sums 0/1 values. Neither proves all expected scrape cycles succeeded; compare against the scrape schedule, expected target count, and Prometheus health.

## 21. Reading Burn Rate in Grafana: Recommended Dashboard Structure

An SLO dashboard can organize panels into:

| Panel | Content | How to read |
| --- | --- | --- |
| **Current SLI** | Period and short-window good/total | Meeting target? Pair with sample volume |
| **Burn 5m, 1h, 30m, 6h** | Per-window error ratio divided by allowance | Current budget consumption speed |
| **Requests / Bad count** | `increase` or event counts from SLO system | Absolute impact scale |
| **Budget used / remaining** | Period bad / period allowed bad | Remaining headroom under SLO contract |
| **Traffic and cohort** | Request volume, region, route, tier | Catch small cohorts hidden in aggregates |
| **Telemetry health** | `up`, target counts, metric presence, remote lag | Know whether data is missing |
| **Annotations** | Deploys, outages, config/label changes | Correlate incidents with changes |

### Display guidelines

- Burn rate uses **× units**, not percentages.
- Error ratio is **% bad requests**; budget used is **% of budget**—label legends clearly so they aren't confused.
- Put p95 in **seconds/milliseconds**; never share a dual axis with 14.4× burn implying a linear link.
- Display **No data** distinctly from **0**; avoid unchecked "null as zero" settings.
- For calendar-month SLOs, panels must align to month boundaries; default "last 30 days" is not equivalent.
- Keep timezones explicit when matching incident logs: Prometheus evaluates in Unix time / RFC3339 API strings while Grafana often uses browser timezone.

## 22. Runbook Workflow: When Burn Rate Exceeds Threshold

```mermaid
flowchart TD
    A["High burn rate / SLO page"] --> B["Confirm active SLO period,<br/>eligible & bad contract"]
    B --> C{"Sufficient data and traffic?"}
    C -->|No| D["Telemetry-health incident:<br/>up, targets, missing series, ingest lag"]
    C -->|Yes| E["Determine error ratio<br/>and absolute bad count"]
    E --> F["Break down by region, route,<br/>tier, and deployment"]
    F --> G{"Client impact confirmed?"}
    G -->|Yes| H["Mitigate impact: rollback,<br/>reroute, scale per runbook"]
    G -->|Unclear| I["Cross-check gateway logs,<br/>traces, and synthetic monitoring"]
    H --> J["Monitor 5m/1h burn,<br/>period budget, and health"]
    I --> J
    D --> J
```

### Concrete steps

1. **Identify the active SLO policy:** 99.9% or 99.95%, request-based or time-based, rolling or calendar window.
2. **Verify telemetry source:** label sets, Targets, scrape cadence, freshness, query API warnings/infos, and running recording rules.
3. **Read both numerator and denominator:** absolute errors, request volume, and whether ratio is `NaN` or empty.
4. **Check multiple windows:** 5m/1h and 30m/6h to tell an ongoing incident from trailing recovery.
5. **Slice by cohort:** cluster, region, route template, customer tier where contracts and cardinality allow.
6. **Cross-check other measurements:** gateway logs, traces, RUM, and synthetic probes; note blind spots in each source.
7. **Pinpoint cause:** deploy, upstream, DNS, quota, overload, data pipeline; never assume every 5xx originates inside the service itself.
8. **Mitigate per runbook:** rollback, shed load, reroute, or isolate regions based on evidence, avoiding risky unverified changes.
9. **Re-evaluate period budget consumed** from period-wide data, not extrapolated directly from one 5m spike.
10. **Run postmortem / refine SLO** if instrumentation missed events or the contract failed to reflect user pain.

**Note:** a burn-rate alert is a triage and prioritization signal, not automatic grounds to block releases unconditionally. Release freezes or production changes follow specific service policies and operational ownership.

## 23. Which "Consumption" Question Fits Which Metric?

| On-call question | Metric to inspect | What cannot be inferred directly |
| --- | --- | --- |
| "Is the current error rate severe?" | 5m/1h error ratio, burn rate | Exact % of period budget lost |
| "How much budget was spent this period?" | Period-wide **bad and total**, SLO allowance | From a single `rate[5m]` |
| "Has the outage stopped?" | Short windows, last-error timestamp, verified experience | From a slow-decaying long window |
| "Which users are impacted?" | Cohort metrics, gateway logs, RUM, traces | From fleet-wide `sum(rate(5xx))` |
| "Is the API healthy?" | User-facing SLIs + telemetry health | From `up=1` |
| "Are there truly zero errors?" | Numerator 0 with valid denominator and full coverage | From an empty vector |
| "p95 breached SLO, so how much budget is spent?" | Fraction of requests **above threshold** | From p95 alone |
| "Are we still allowed to release?" | SLO policy, budget, rollout risk, business context | From 14.4× burn in isolation |

## 24. Inference Limits to State Explicitly Alongside Measurements

### 24.1. Observed population may not cover all users

A backend API counts only requests **that reached its handler**. Users hitting DNS/TLS errors, gateway drops, or pre-handler disconnects may **never be counted**. When stating "99.94% success," qualify it as "**among requests measured at boundary X**."

### 24.2. Aggregated metrics do not prove causation

An error spike right after deployment is a **temporal correlation**, not proof the deployment caused it. Confirm with traces, logs, diffs, dependency errors, traffic shifts, and controlled validation.

### 24.3. Percentiles cannot be added

Two replicas' p95s **cannot** be averaged into a fleet p95. Even with histograms, quantiles depend on bucket resolution; never convert a p95 figure into budget consumed without knowing **how many requests crossed the threshold**.

### 24.4. Missing telemetry cannot default to good

During severe outages, metrics pipelines often fail first. **No data is not 0 errors.** Every SLO needs an unknown-data policy: exclude from denominator, score as bad, or isolate as unknown. Each choice alters numbers and must be published.

### 24.5. Sampling and event dependence

If sampling 1% of traces to estimate error rates, know the sampling strategy; **tail-based sampling** biases toward errors so trace ratios **do not represent total traffic**. Prometheus Counters counting all events at the instrumentation boundary are better suited for request-counting SLIs unless samples are dropped.

### 24.6. SLOs do not capture business criticality equally

100 failed requests from a flagship customer and 100 failed automated polls count equally under pure request-count budgets. That is an **SLO definition choice**, not a math flaw. Differentiated weighting requires agreed per-tier or per-journey SLOs.

### 24.7. Late-arriving data and retroactive changes

Remote-write lag, backfills, or explicit counter timestamps can change historical charts after the fact. Specify when **period SLO figures finalize**, how late data is handled, and acceptable lag.

### 24.8. Reported numbers are no more accurate than the sensors

`rate()`/`increase()` sample and extrapolate; classic/native histograms approximate distributions; synthetic probes observe only from deployed vantage points. Never report an SLI as "99.99987% exact" when sampling and sensors lack the resolution to support that precision.

## 25. Practice Exercises with Answers

### Exercise 1 — Period budget

**Prompt:** 99.9% SLO; 2,000,000 eligible requests, 1,200 bad. Find allowed bad, used fraction, and remaining fraction.

**Answer:** Allowed = **2,000**, used = **60%**, remaining = **40%** (800 bad requests assuming N stays at this period's count).

### Exercise 2 — 6× burn rate

**Prompt:** 99.9% SLO and 0.6% error ratio over 30 minutes. What is the burn rate?

**Answer:** `0.006 / 0.001 = 6×`. Do not confuse with 6% bad requests.

### Exercise 3 — Does "14.4×/1h = 2%" always hold?

**Answer:** It is only an approximation **assuming steady time/traffic distribution**. For request-based SLOs, the period budget share spent in one hour is `bad_requests_1h / (0.001 * total_requests_period)`. If that hour sees 36× normal traffic, far more than 2% of the budget is spent.

### Exercise 4 — Why is `0/0` not 0% errors?

**Prompt:** Zero requests in 5 minutes; both total rate and bad rate equal 0.

**Answer:** `0/0` is `NaN`; there is no request evidence to score good/bad SLIs. Show no traffic/no observations and rely on health probes if availability must still be tested.

### Exercise 5 — Bad counter series absent

**Prompt:** `rate(slo_requests_total{result="bad"}[5m])` is empty while total rate > 0.

**Answer:** The bad Counter may not be pre-initialized, or instrumentation/relabeling dropped it. Pre-initialize `bad=0` at the source; apply zero fallback only once the metric contract and coverage are **verified**, alongside missing-metric alerts.

### Exercise 6 — Counting requests vs. attempts

**Prompt:** Gateway handles one logical request; backend makes three attempts (503, 503, 200), returning 200 within deadline.

**Answer:** Under the gateway contract, user-facing good is **1/1**, while backend attempt success is **1/3**. Never merge the two datasets or switch counting boundaries mid-SLO-period.

### Exercise 7 — Why does a severely broken region look faint fleet-wide?

**Prompt:** Region A has 100,000 requests / 100 bad; Region B has 100 requests / 50 bad.

**Answer:** Global ratio = `150/100100 ≈ 0.1499%`; Region B alone is **50%**. Build cohort dashboards and regional SLOs when needed rather than averaging two ratios unweighted.

### Exercise 8 — When does the 14.4× tier page?

**Prompt:** 1h error ratio is 2%, 5m error ratio is 0.2%, SLO is 99.9%. Does the 14.4× window pair trigger?

**Answer:** No. The 1h window (2%) exceeds **1.44%**, yet the 5m window (0.2%) **does not exceed 1.44%**. The fast pair sees that error burn has subsided; still check slower tiers and root cause.

### Exercise 9 — Is p95 a count of bad requests?

**Answer:** No. p95 is an **estimated latency value**, not a count of threshold-violating requests. For a ≤300ms SLO, use fast/total request counts or `histogram_fraction`, accounting for bucket error.

### Exercise 10 — Does `up=1` mean the SLO is met?

**Answer:** No. It means only that scraping the monitored target succeeded. Gateway, DNS, client timeouts, and business failures can still occur.

### Exercise 11 — Can rolling 30d budget remaining go back up?

**Answer:** Yes. As old errors exit the window or new good traffic increases the denominator, budget used can drop. Always state the **period and denominator** clearly.

### Exercise 12 — Missing scrapes and error ratio

**Prompt:** During a severe outage, Counters vanish and Grafana shows `No data`. Should you force error ratio to 0 to suppress alert noise?

**Answer:** No. Surface a telemetry/availability failure per policy and investigate scraping/ingestion; `No data` does not mean zero errors.

### Exercise 13 — Request-based vs. time-based budget

**Prompt:** 99.9% uptime SLO over 30 days, actual downtime 15 minutes. What share of the time budget was spent?

**Answer:** Allowed downtime = **43.2 minutes**; spent `15/43.2 ≈ 34.7%`. You cannot use this same calculation for a request-based budget without request volumes.

### Exercise 14 — Why isn't `sum(increase(counter[30d]))` automatically the official figure?

**Answer:** Extrapolation, possible retention gaps, resets/label changes, and pre-instrumentation events affect it. Official SLO figures require a clear accounting source and finalization policy.

## 26. Operational Checklist Before Trusting an Error Budget Number

1. Is there an **SLI contract** defining eligible, good, bad, measurement boundary, and SLO period?
2. Is the SLO **request-based or time-based**, rolling 30d or calendar month?
3. Is the budget calculated from **period request volume** or time units?
4. Is burn rate computed as **error ratio / (1-SLO)** without mixing up percentage scales?
5. Have you separated instantaneous burn rate from **period budget used/remaining**?
6. When saying "2% budget in 1 hour," did you state the uniform-traffic assumption?
7. Are **bad counts and total counts** read alongside the ratio?
8. Are bad/good Counters **pre-initialized** so series exist before the first error?
9. Are `rate`/`increase` applied **per Counter** before aggregating?
10. Do `cluster, service, instance, result` labels have a stable, collision-free contract?
11. Do numerator and denominator count the **exact same population and timeframe**?
12. When the denominator is 0, are **no traffic**, `NaN`, and missing series separated?
13. Are retries, cache hits, gateway drops, and client timeouts classified cleanly?
14. Is `5xx` truly sufficient to represent **bad requests** under your SLO?
15. For latency SLOs, are you using **request fractions** instead of inferring budget from p95?
16. Does the classic histogram have a bucket at the SLO threshold, or is it interpolating?
17. For native histograms, are resolution and `histogram_fraction` approximation understood?
18. Are regional/route/tier dashboards available so fleet aggregates do not hide small cohorts?
19. Do multiwindow burn alerts pair long + short windows with thresholds matching the SLO?
20. Are independent health alerts configured for **`up=0`**, vanished targets, missing metrics, and rule evaluation?
21. Is there a plan for low-traffic services so random single-request ratios do not page?
22. Have data delay, clock skew, staleness, and remote-write lag been checked?
23. Does Prometheus TSDB retention cover the full displayed SLO window?
24. Do stakeholders understand `increase` is an estimate rather than an audit-exact ledger?
25. Is **No data kept distinct from zero** in Grafana and recording rules?
26. Are data provenance, finalization timing, and historical restatement policies documented?
27. Before blocking releases or rolling back, is **user impact** confirmed across multiple sources?
28. Do dashboard conclusions state the **limitations of the measurement source**?

**Summary:** Error budgets are far more than "99.9% uptime" and a green line. Reading consumption accurately requires **counting bad and eligible events across the same SLO period**, separating **instantaneous burn rate** from **period budget spent**, and verifying Prometheus coverage alongside complementary signals. Multiwindow burn-rate alerts excel at prioritizing response; however, **low traffic, missing data, sampling, histogram interpolation, retries, cohort skew, and request-based vs. time-based differences** bound what you can safely conclude. Good observability gives you not only a number, but also **whose boundary it measures, over what interval, and what remains unobserved**.

### References

- [Google SRE Workbook – Alerting on SLOs: burn-rate and multiwindow alerts](https://sre.google/workbook/alerting-on-slos/)
- [Google SRE Workbook – Implementing SLOs](https://sre.google/workbook/implementing-slos/)
- [Prometheus – Query functions: rate, increase, histogram_fraction](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Querying basics: range, lookback, and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Operators: aggregation, vector matching, and set operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Histograms and summaries: latency buckets](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
