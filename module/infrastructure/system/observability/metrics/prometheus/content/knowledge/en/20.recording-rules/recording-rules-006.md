# Cost of Storing Additional Series and Trade-Offs Against Query Cost

A **recording rule** in Prometheus precomputes a PromQL expression on a schedule and writes the result as **new time series**. Consequently, dashboards and alerts that frequently read the same expensive calculation can query much faster. However, precomputation is not free: the system must evaluate rules periodically, write additional samples to TSDB, maintain labels/index/WAL, and sometimes ship the new samples to remote storage.

The design question is not **"can we create a recording rule?"**, but **"how much query cost do we save compared to the added series, samples, evaluation CPU, and data lag we pay?"**. If a dashboard is rarely opened, a rule running continuously every 15 seconds can consume more resources than direct queries themselves. Conversely, if thousands of reads run the same **sum(rate(...))** expression across hundreds of thousands of series, a rule aggregating down to a few dozen series can substantially cut load.

This lesson belongs to the **Recording Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, connecting label design practice, PromQL, recording/alerting rules, TSDB, Grafana, remote write, and performance/cardinality control.

**After this lesson, you can:**

1. Explain recording rules as a form of **time-scheduled precomputed results** without confusing them with a query cache.
2. Estimate **new series count**, **samples/day**, approximate storage footprint, and impact on head, WAL, index, and remote write.
3. Compare **repeated direct-query CPU** against **periodic rule-evaluation CPU** using a quantitative model with explicit assumptions.
4. Design reasonable **grouping labels** and **intervals**; avoid creating nearly a full duplicate of raw source data.
5. Verify effectiveness via Prometheus self-metrics, A/B benchmarks, rule evaluation health, and Grafana observation.
6. Choose alternatives when recording rules are unprofitable, while protecting statistical correctness, SLOs, and troubleshooting capability.

## 1. What Does a Recording Rule Do to Your Data?

### 1.1. Direct Queries vs. Precomputing

Suppose the checkout endpoint emits a Counter by instance, route, method, and status:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

If many users open a Grafana panel and each panel refreshes continuously, this expression is recomputed at query timestamps. A recording rule can compute it once on a schedule:

~~~yaml
groups:
  - name: checkout-rates
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{environment="production"}[5m])
          )
~~~

Once Prometheus loads and evaluates the rule, the dashboard can use:

~~~promql
service:http_requests:rate5m{service="checkout"}
~~~

The new expression selects **stored rate samples**, rather than scanning raw Counter samples over the 5-minute window and aggregating on every query.

**What does not change:** the original **http_requests_total** metric continues being ingested and retained per retention policy as before. Creating a recording rule **does not delete**, **does not reduce source cardinality**, **does not cut scraped sample counts**, and **does not automatically switch panels** to the new metric.

### 1.2. Before-and-After Cost Diagram

~~~mermaid
flowchart TB
  A["Exporters / applications"] --> S["Scrape raw metrics"]
  S --> TS["Prometheus TSDB: raw series"]
  TS --> Q1["Direct query: rate + sum"]
  Q1 --> D1["Grafana / API / alerts"]
  TS --> EV["Rule evaluator: runs on interval"]
  EV --> NEW["Write new series to TSDB"]
  NEW --> Q2["Query recording rule name"]
  Q2 --> D2["Grafana / API / alerts"]
  NEW -.-> RW["Remote write if configured to send"]
~~~

The two paths incur different costs:

| Component | Direct query | With recording rule |
|---|---|---|
| Read raw series when opening dashboard | Yes, on every query | Usually reduced if panel only reads recorded results |
| Periodic rate/aggregation evaluation | No, except other consumers | **Yes**, even when nobody views |
| New series in local TSDB | No | **Yes** |
| New samples, WAL, chunks, index | No | **Yes** |
| New remote-write samples | No | **Possibly**, if pipeline ships the metric |
| Flexibility to change labels/time windows | High while raw data remains | Constrained by what was recorded |
| Result resolution | Driven by raw samples, query step | Bounded by rule interval and query step |
| Historical values before rule creation | Can compute from retained raw metrics | **Not present automatically** for new recording rules |

### 1.3. A Rule Is Not an On-Demand Cache

A typical cache only stores results after a query occurs, can expire, and depends on cache keys. A recording rule **runs proactively on a schedule**, even when zero dashboards are open. Results are **ingested into TSDB as new time series**, not merely held in query-engine memory.

Therefore, benefit analysis must include **all rule runs when nobody is watching**, and storage analysis must consider **every output labelset** multiplied by **evaluation frequency**.

### 1.4. Name and Label Group Form a New Data Contract

A recording rule creates new series under the name in **record:**. For instance:

~~~promql
service:http_requests:rate5m
~~~

is already a per-second rate metric, **not a Counter**. Do not use:

~~~promql
rate(service:http_requests:rate5m[5m])
~~~

to "compute request rate a second time"; you are taking `rate` of a Gauge-like result, destroying the original request-rate meaning.

A misnamed rule or one dropping **cluster/environment** labels can cause dashboards to mix services across clusters. Operational costs of recording rules include **maintaining label contracts**, not just disk bytes.

## 2. Four Cost Categories to Weigh

### 2.1. Cost Matrix

| Cost type | Driven by | Practical symptom | Measured by |
|---|---|---|---|
| **Rule evaluation CPU/RAM** | Repeated PromQL runs at `interval` | Slow rule evaluations, query contention, missed iterations | Rule self-metrics, query instrumentation |
| **Local TSDB storage** | Writing each output series on schedule | WAL, head chunks, index, compressed blocks, retention | Head series, samples appended, TSDB disk size |
| **Remote pipeline** | Shipping recorded series to remote backend | WAL/queue pressure, network traffic, backend ingestion and storage | Remote-write metrics, backend billing |
| **Consumer read cost** | Dashboards, alerts, API queries (direct/recorded) | Latency, CPU/query, samples touched, fanout | Benchmarks, query timings, dashboard load |
| **Lag/precision** | Evaluation cadence, late data, grouping | Stale values, no pre-rule history, lost dimensions | Raw vs. recorded comparison, lag, SLO checks |
| **Operations & governance** | Adding rule files, deployments, migrations | Broken rules, name collisions, schema churn, rollbacks | Tests, label reviews, runbooks |

Crucially: **do not directly add CPU-seconds to disk bytes** as though they share the same unit. To evaluate monetary break-even, convert CPU, storage, egress/remote ingest, and ops cost using your organization's infrastructure pricing. Without a cost conversion, use a **multi-criteria table** with acceptable budgets per resource type.

### 2.2. Time-Fixed Cost vs. Demand-Driven Cost

A recording rule running every minute executes roughly **1,440 evaluations per day**, whether dashboard opens are 0 or 10,000.

Direct queries scale with **consumer count**, **refresh rates**, **evaluation steps in range queries**, data scanned, and backend cache/query-frontend effectiveness. Thus:

- **Few users, cheap query** → precomputing likely not worth it.
- **Many users, heavy query, identical expression** → likely high payoff.
- **Heavy query returning hundreds of thousands of series** → recording rule can still be too costly due to high output cardinality.
- **Rarely read query needed for critical alerting** → stability/load isolation may justify it even without pure CPU break-even.

### 2.3. Precomputed Results Still Cost CPU to Query

A panel reading:

~~~promql
service:http_requests:rate5m
~~~

still performs label matching, reads stored samples, decompresses chunks, and transfers results to Grafana. It is **typically cheaper** than rate+sum over huge raw sets, yet **not free**.

If a dashboard asks for 30 days of data every 5 seconds, querying a recording rule still reads large sample counts depending on retention and evaluation interval. Never treat "recording rules make queries O(1)" as an algorithmic guarantee.

## 3. Output Series Count: The Single Most Important Cost Factor

### 3.1. Every Output Label Combination Is a Distinct Series

Suppose an app exports a Counter across:

| Label dimension | Assumed value count |
|---|---:|
| instance | 500 |
| route | 40 |
| method | 3 |
| status_class | 5 |

If every combination emits metrics, one Counter can create:

\[
500 \times 40 \times 3 \times 5=300,000\ \text{series}.
\]

**300,000** is the **maximum under a dense-data assumption**, not a claim every production system emits all combinations; many route/method/status combinations never occur. Measure actual cardinality before deciding.

A recording rule summing by service:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

may yield **1 series** if the selector matches one service. A rule by route:

~~~promql
sum by (service, route) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

may yield ~**40 series**. Yet a rule keeping instance, route, method, and status:

~~~promql
sum by (instance, route, method, status_class) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

can yield nearly **300,000 series**, almost duplicating the raw Counter set. While faster for certain queries, it adds huge ingestion/retention cost with **little cardinality reduction**.

### 3.2. Series Formula by Labels

For a recording rule whose output groups are keyed by retained labels:

\[
N_{\text{output}}=\text{number of distinct labelsets that actually produce results}.
\]

Without live data, you can estimate an upper bound:

\[
N_{\text{output}} \leq \prod_{i=1}^{k} |L_i|
\]

where **|L_i|** is the value count of retained label dimension `i`; this upper bound often **overestimates** because dimensions may correlate or sparse combinations do not exist.

For example, **service × environment × route** with 20 services, 3 environments, 40 routes:

~~~text
Upper bound = 20 × 3 × 40 = 2,400 series/rule
~~~

If each service only has 10 routes in one environment, real counts may be much lower. Never treat the Cartesian product as an exact prediction of active series.

### 3.3. Use PromQL to Estimate on Current Data

Before creating the rule, run the expression directly wrapped in `count` to measure output groups:

~~~promql
count(
  sum by (service, route) (
    rate(http_requests_total{environment="production"}[5m])
  )
)
~~~

If it returns **250**, the expression is expected to produce roughly **250 output series** at the queried timestamp. To see breakdown by service:

~~~promql
count by (service) (
  sum by (service, route) (
    rate(http_requests_total{environment="production"}[5m])
  )
)
~~~

These counts are **point-in-time snapshots**, not 30-day peaks. During rollouts, auto-scaling, or metric churn, output labelsets shift. Sample across multiple timestamps, peak hours, and deployments.

### 3.4. `by` and `without` Affect Both Cardinality and Meaning

~~~promql
sum by (service, route) (
  rate(http_requests_total[5m])
)
~~~

retains only `service`/`route`, whereas:

~~~promql
sum without (instance) (
  rate(http_requests_total[5m])
)
~~~

retains **every label except `instance`**, which may keep `method`, `status_class`, `pod`, `namespace`, `version`, `cluster`, and any newly added rollout labels. Output can easily exceed expectations after schema changes.

**`by(...)`** enforces a clear, stable result schema; **`without(...)`** is useful when intentionally keeping all remaining dimensions. Both are valid, provided cost is assessed against **actual source labels**.

Never strip **cluster, tenant, or environment** solely to cut series count if incompatible sources would be summed together. A cheap recording rule writing corrupted data creates higher operational costs than the resources saved.

### 3.5. A Rule Does Not Always Write the Same Series Count

An output group appears only when the expression returns a sample. If `rate` needs at least two samples and an instance just started, the group may be temporarily absent. If labelsets rotate, old and new series can occupy head/index simultaneously for a while even if only one set is active.

Storage sizing must distinguish **active output series**, **total unique series across retention**, and **series churn**. Two rules with identical active series at a moment can differ sharply in historical/index footprint if one rotates labels on every deploy.

## 4. From Series Count to Sample Volume and TSDB Footprint

### 4.1. First Formula: Samples Per Day

If a rule writes **N output series**, runs every **I seconds**, and every series emits a sample on each successful evaluation:

\[
\text{samples/day} \approx N \times \frac{86,400}{I}.
\]

With **R days of retention**, total samples over retention:

\[
\text{samples/retention} \approx N \times \frac{86,400\times R}{I}.
\]

This is a **steady-state estimate**. Absent output groups, failed rules, or continual churn change real sample volume and index/head costs.

### 4.2. Reference Table by Series Count and Interval

| Output series | Evaluation interval | Runs/day | Samples/day | Samples/30 days |
|---:|---:|---:|---:|---:|
| 100 | 60s | 1,440 | **144,000** | **4.32 million** |
| 500 | 30s | 2,880 | **1.44 million** | **43.2 million** |
| 1,000 | 60s | 1,440 | **1.44 million** | **43.2 million** |
| 10,000 | 60s | 1,440 | **14.4 million** | **432 million** |
| 10,000 | 30s | 2,880 | **28.8 million** | **864 million** |
| 10,000 | 15s | 5,760 | **57.6 million** | **1.728 billion** |

Simply lowering the interval from **60s** to **15s** multiplies ideal sample writes by **4×**, given constant output series and retention.

### 4.3. Estimating Compressed Blocks: 1–2 Bytes/Sample Is Only a Rule of Thumb

Prometheus Storage docs cite an average compression ratio of **roughly 1–2 bytes/sample** for sample data stored in TSDB, useful for rough sizing.

With **10,000 output series**, **30s** interval, **30-day** retention:

~~~text
Samples/day  = 10,000 × (86,400/30) = 28,800,000
Samples/30d  = 28,800,000 × 30 = 864,000,000

At 1 byte/sample ≈ 864,000,000 bytes ≈ 0.864 GB (base 10)
At 2 bytes/sample ≈ 1,728,000,000 bytes ≈ 1.728 GB (base 10)
~~~

This is a **sample-compression estimate only**, **not a complete disk forecast**. Actual footprint also includes:

- Index of metric names, labels, and series postings.
- WAL and checkpoints, head chunks, and head memory.
- Metadata and blocks currently undergoing compaction.
- Churn from rotating labels, short-lived series, and poorly compressible values.
- Replication, remote storage policies, and capacity headroom margins.
- Differences across sample types, especially **native histograms**.

Never treat 1–2 bytes/sample as a fixed billing rate for every backend or a total disk guarantee.

### 4.4. Why WAL, Head, and Index Also Grow

Prometheus writes samples into **head** and **WAL** for crash recovery before compacting them into TSDB blocks. Each new recorded labelset expands series identity tables, symbols/postings, and chunks. Series churn can make **unique series seen across retention** much higher than active series.

Data typically compacts into initial two-hour blocks and merges over time. During compaction, old and new blocks coexist temporarily, pushing peak disk above steady-state compressed block size.

Thus a rule with 10,000 output series updated every 30s **does not merely add a few GB of chunks**; it also impacts restart/WAL replay time, RAM, query index, and retention cleanup.

### 4.5. Remote Write Can Multiply Costs

If Prometheus ships new samples via **remote_write**, recorded series may also become ingested series at the remote backend, depending on **write_relabel_configs** and pipeline setup.

Check:

- Samples/second emitted by rules on Prometheus.
- Are those samples forwarded to the remote backend?
- Does the backend bill by samples, active series, GB stored, retention, or queries?
- Do multiple HA replicas evaluate and ship the same recording rules?
- Does the remote backend deduplicate properly by replica label?
- If rules already evaluate at another tier, are you materializing the same computation twice?

**Never assume rules only cost local disk.** Many organizations pay extra for remote backend ingestion and storage, and pricing models vary by vendor.

## 5. Query Cost: Input Scale and Reuse Factor

### 5.1. Where Are Direct Queries Expensive?

An expression:

~~~promql
sum by (service, route) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

may need to:

1. Identify series matching selectors from the index.
2. Read samples inside **[5m]** for each Counter series.
3. Handle missing samples, Counter resets, and extrapolation.
4. Emit rate samples at each evaluation timestamp.
5. Aggregate by **service, route**.
6. Return an instant vector or multiple points for a range query.

With 300,000 Counter series, the query can process huge sample volumes even if it returns only a few dozen route groups. Actual weight depends on index layout, cached blocks, RAM, scrape interval, matcher selectivity, query step, and query engine optimizations.

**Never infer CPU solely from output series count.** A sum over 300,000 input series returning a single number can still be expensive. Conversely, a simple query over a few dozen series rarely needs a recording rule.

### 5.2. Range Queries Evaluate Across Many Timestamps

Grafana commonly uses **range queries** for graphs:

~~~text
start = 10:00
end   = 11:00
step  = 30s
~~~

Over one hour there are roughly **121 evaluation timestamps** inclusive of endpoints per step convention. At each step, `rate+sum` evaluates data tied to a **[5m]** window.

Prometheus leverages caches, index lookups, and internal optimizations; never take 121 steps and claim cost is always exactly 121× an instant query. Still, that explains why **long range queries with fine steps** can cost far more than a single instant read.

When a panel switches to a recorded metric:

~~~promql
service_route:http_requests:rate5m
~~~

the engine reads precomputed samples, avoiding repeated `rate` over raw Counters. Yet if a panel renders 30 days at a 10-second step while the rule runs every 60 seconds, querying dense steps **does not increase the real resolution of recorded samples**.

### 5.3. User Count and Refresh Cadence

Suppose an organization has:

- 40 users keeping a panel open for 30 minutes per day.
- Panel refreshes every 30 seconds.
- Each refresh triggers a corresponding datasource request.

Estimated requests/day:

~~~text
40 users × (30 minutes × 60 / 30 seconds)
= 40 × 60
= 2,400 requests/day
~~~

This models **one panel and one session pattern**, not an actual Grafana measurement. Dashboards may have multiple panels, template variables, query caches, or overlapping sessions. In reality, measure real datasource query volume, especially when Grafana query caching or a remote query frontend is active.

### 5.4. Precomputation Payoff Depends on Expression Sharing

| Situation | Likelihood recording rule helps | Reason |
|---|---|---|
| One user running ad hoc query monthly | Low | Rule runs continuously anyway |
| Many dashboards sharing **identical expression and grouping** | High | Share one precomputed result |
| Every dashboard customizes **route, environment, window** freely | Limited | Rule lacks flexibility; raw still needed |
| Alerts need the same request rate across many conditions | Potentially high | Alerts reuse a standardized metric |
| Basic query selecting a single Gauge | Low | Direct query is already cheap |
| Query with subqueries, many histogram buckets, large aggregation | Potentially high | Precomputing heavy work saves repeatedly |
| Raw queries already cached well by backend | Re-measure | Incremental precompute gain may be small |
| Rule output nearly equals raw cardinality | High risk | Adds heavy ingestion while still scanning big data |

### 5.5. When Direct Queries Remain Essential

Operators sometimes need to tweak queries during incident investigation:

~~~promql
sum by (instance, route, status_class) (
  rate(http_requests_total{job="checkout"}[1m])
)
~~~

If only a service-level recording rule exists, **instance** and **status_class** dimensions are gone and cannot be recovered from the service-level rate. Therefore keep raw metrics for debugging or add an appropriate intermediate aggregation level if demand repeats frequently enough.

Creating too many recording rules to anticipate every possible label/window combination inflates series and CPU. Materialize **only the aggregation levels genuinely reused**, rather than turning Prometheus into a system precomputing every conceivable grouping.

## 6. Break-Even Model: When Does a Recording Rule Pay for Itself?

### 6.1. Simple CPU Comparison Formula

Let:

- **Q**: queries per day for the expression under comparable conditions.
- **C_raw**: average CPU-seconds per direct raw query.
- **C_rec**: average CPU-seconds per query reading the recording rule.
- **E**: recording rule evaluations per day.
- **C_eval**: average CPU-seconds per rule evaluation.
- **C_store**: added storage/remote_write/operational cost, not yet converted to CPU.

Estimated CPU saved:

\[
\mathrm{CPU}_{saved/day}
=Q(C_{raw}-C_{rec})-EC_{eval}.
\]

Comparing CPU alone and assuming **C_raw > C_rec**, the break-even point is:

\[
Q_{break-even}=\frac{E\times C_{eval}}{C_{raw}-C_{rec}}.
\]

**Model limitations:** this formula omits contention effects, differing cache hit rates, direct TSDB write cost, and non-CPU benefits. Substituting **wall-clock duration** for CPU-seconds gives only a relative latency comparison, **not accurate CPU accounting**, since queries may parallelize or wait on IO.

### 6.2. Hypothetical Profitable Example

Suppose measurements or modeling for an expression yield:

~~~text
Rule interval = 60 seconds
E = 86,400/60 = 1,440 evaluations/day

C_eval = 0.25 CPU-seconds/evaluation
C_raw  = 0.35 CPU-seconds/direct query
C_rec  = 0.03 CPU-seconds/query over recorded series

Q = 2,400 queries/day
~~~

Calculation:

~~~text
CPU saved per query     = 0.35 - 0.03 = 0.32 CPU-seconds

Saved at 2,400 queries  = 2,400 × 0.32 = 768 CPU-seconds/day
Rule evaluation cost    = 1,440 × 0.25 = 360 CPU-seconds/day

Modeled net savings     = 768 - 360 = 408 CPU-seconds/day

CPU break-even          = 360/0.32 = 1,125 queries/day
~~~

At Q=2,400, the recording rule **appears CPU-beneficial** in this hypothetical model. Even then, factor in TSDB, WAL, remote backend, query caching, compaction overhead, and check lag/accuracy.

**Do not treat 0.25/0.35/0.03 CPU-seconds as real Prometheus benchmarks**: they are chosen purely to illustrate the model. Measure or ground estimates on your actual infrastructure.

### 6.3. Low-Usage Example: Not Breaking Even

Keep all cost assumptions identical but with only **600 queries/day**:

~~~text
Savings from skipping raw queries = 600 × 0.32 = 192 CPU-seconds
Rule evaluation                   = 360 CPU-seconds
Modeled net CPU effect            = 192 - 360 = -168 CPU-seconds/day
~~~

Here the rule **burns extra CPU**, before even counting storage. With low query volume, optimize the query, refresh rate, caching, or stick to direct queries first.

### 6.4. Adding Storage Into the Decision

Suppose the recording rule outputs 500 series and runs every 60 seconds:

~~~text
500 × 1,440 = 720,000 samples/day
30 days = 21,600,000 samples
Chunk sample data ≈ 21.6–43.2 MB (1–2 bytes/sample, rough)
~~~

This excludes label index, WAL, head, compaction, remote write, and series from other rules.

If a remote backend bills per ingested sample, 720,000 samples/day is a helpful budgeting input, yet **unit prices and dedup terms must come from your actual contract**. Do not invent per-million-sample prices.

### 6.5. Converting Resource Trade-Offs Into an Operational Decision

Rather than deciding from CPU alone, apply:

\[
\mathrm{Benefit}
=
\mathrm{Query\ cost\ avoided}
-
\mathrm{Rule\ evaluation}
-
\mathrm{Local\ storage}
-
\mathrm{Remote\ ingest/storage}
-
\mathrm{Operations\ overhead}.
\]

Terms must share consistent units (e.g., monthly cost or separate CPU/memory/disk budgets). Beyond arithmetic, require **hard constraints**: alerts do not breach SLO lag, output labels are right, rules do not miss evaluations continually, and critical diagnostic data is preserved.

### 6.6. Variables That Shift Break-Even

- **Shorter rule interval** → higher E, more evaluation CPU and written samples.
- **Higher Q** → greater reuse benefit of recorded metrics.
- **Narrow grouping keeping many output series** → storage and recorded query costs rise.
- **Strong query frontend/cache** → effective C_raw drops.
- **Growing raw input cardinality** → both C_eval and C_raw tend to rise.
- **Longer retention** → storage rises without raising daily evaluation CPU.
- **Multiple HA replicas evaluating rules** → local CPU scales per replica; remote storage depends on dedup.
- **Frequently changing expressions** → maintenance/migration overhead of recording rules rises.

## 7. Designing Label Groups: Checkout Example and Granularity Trade-Offs

### 7.1. Context

Suppose checkout has:

~~~text
100 instances
40 routes
3 HTTP methods
5 status classes
= up to 100 × 40 × 3 × 5 = 60,000 Counter series
~~~

Consumers have different requirements:

- Overall service traffic dashboard.
- Per-route traffic/error ratio dashboard.
- On-call identifying failing instances and statuses.
- SLO tracking 5xx ratio per route.

A rule keeping only **service** has tiny output yet cannot feed per-route dashboards. A rule keeping all labels gives full detail yet nearly doubles stored series.

### 7.2. Three Recording Levels

| Recording level | Grouping labels | Rough max output | Purpose |
|---|---|---:|---|
| Service | service, environment | 1 for checkout production | Overall throughput/SLO |
| Service-route | service, environment, route | ~40 | Per-endpoint panels and error ratios |
| Instance-route-method-status | instance, route, method, status_class, environment | ~60,000 | Ultra-fine debugging, heavy storage |

Choosing a 30-second interval for a rule with **60,000 series**:

~~~text
Samples/day = 60,000 × 2,880 = 172,800,000
Samples/30d = 5,184,000,000
Rough chunk bytes ≈ 5.184–10.368 GB (base 10)
~~~

This excludes TSDB head/WAL/index/remote backends. Meanwhile, the 40-series rule writes only **115,200 samples/day** — a **1,500× difference in samples** at the same interval.

### 7.3. Choose Grouping Dimensions Matching Real Consumers

A label group to consider:

~~~promql
sum by (service, environment, route) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

To compute error ratios by route, record numerator and denominator separately:

~~~promql
sum by (service, environment, route) (
  rate(http_requests_total{
    job="checkout",
    environment="production",
    status_class="5xx"
  }[5m])
)
~~~

~~~promql
sum by (service, environment, route) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

Then divide the two rates on identical labels. Never save **`avg(error_ratio_per_instance)`**, because accurate service-wide ratios require **total errors / total requests** weighted by traffic.

### 7.4. When Should You Also Pre-Record the Computed Ratio?

Three options:

1. **Record numerator and denominator**, divide at query time. Two series sets stored; flexible for multiple alerts/dashboards and error analysis.
2. **Record only the ratio**, if most consumers need only the ratio and fewer output series are desired. However, the ratio alone cannot reconstruct error counts, denominators, or source data health.
3. **Record numerator, denominator, and ratio**, convenient for diverse consumers at the cost of a third series set plus evaluation/storage.

There is no universal winner. If dividing two recorded metrics is cheap, adding a third ratio rule may not justify storage. If many dashboards/alerts repeat the division constantly or need a standardized ratio API contract, the third rule can help.

### 7.5. Which Labels Should Never Enter Output?

Labels such as **request_id**, **session_id**, raw URLs, `user_id`, or pod UID inflate cardinality and may expose sensitive data. Source metric labels should be bounded right at instrumentation time.

A rule:

~~~promql
sum without (instance) (
  rate(http_requests_total[5m])
)
~~~

retains every other label, potentially including **pod, route, status, method, deployment**, and even new labels added post-rollout. Do not assume it leaves only service level; inspect real labels.

On the other hand, **never drop `cluster`/`environment`/`tenant`** just to cut series when sources must remain isolated. A recorded metric mixing production and staging or multiple tenants produces wrong numbers regardless of storage savings.

## 8. Configuring Recording Rules with Explicit Budgets

### 8.1. Example Rule File

Suppose raw metrics carry **cluster, environment, service, route, status_class** and you need two rates for production checkout:

~~~yaml
groups:
  - name: checkout-precompute
    interval: 1m
    limit: 500
    rules:
      - record: service_route:http_requests:rate5m
        expr: |
          sum by (cluster, environment, service, route) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )

      - record: service_route:http_5xx_requests:rate5m
        expr: |
          sum by (cluster, environment, service, route) (
            rate(http_requests_total{
              job="checkout",
              environment="production",
              status_class="5xx"
            }[5m])
          )
~~~

**Assumptions:**

- Raw metrics actually carry the **cluster** label inside Prometheus queries. Global **external_labels** do not appear automatically on raw samples in local PromQL, so never list `cluster` in `by` assuming Prometheus pulls it from `external_labels`.
- Rules compute **`rate` before `sum`**, handling Counter resets per series.
- **`interval: 1m`** means each rule in the group runs every minute, not on every scrape.
- **`limit: 500`** caps the series one recording rule may emit per evaluation (group-level limit), not a permanent 500-series disk quota.
- The second rule may emit no sample for a route lacking a 5xx series; never assume an absent route error rate equals 0%.

### 8.2. Important Warning About `limit`

If output series count exceeds **`limit`** in the rule group config, Prometheus **does not keep the first 500 series and drop the rest**. Per docs, an evaluation exceeding the limit fails with an **error**, all output series for that evaluation are discarded, and **no stale markers are written** in that case.

Hence **`limit` is not a sampling or auto-truncation feature**. Set `limit` above your real upper bound with headroom, alert on evaluation failures, and proactively fix grouping/cardinality if approached.

### 8.3. Linking Rules in Prometheus Config

Example in a separately managed Prometheus config:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - "/etc/prometheus/rules/checkout.yml"

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8080"]
~~~

This is a **standalone example**, not a complete production config: you need discovery, TLS/auth, cluster/environment labels, proper targets, and environment security policies.

Real configs may specify a per-group interval, where **group `interval`** takes precedence over global **`evaluation_interval`**.

### 8.4. Reading the Recorded Metric

Once the rule evaluates successfully:

~~~promql
service_route:http_requests:rate5m{environment="production"}
~~~

and 5xx ratio by route:

~~~promql
service_route:http_5xx_requests:rate5m
/
on(cluster, environment, service, route)
service_route:http_requests:rate5m
~~~

Matching requires both sides to emit all listed labels. If numerator is absent, ratio may be absent rather than 0. If denominator equals 0, division yields no usable ratio.

**Do not apply `rate()` again** to a recording metric named **`rate5m`**: it is an estimated rate, not a raw Counter.

### 8.5. Naming Rules with Intent

Prometheus convention typically uses **`level:metric:operations`**, e.g., **`service_route:http_requests:rate5m`**. Names can follow organizational standards, yet should guarantee:

- Reading the name reveals grouping level, source metric, operation, and window.
- Rate results do not carry Counter **`_total`** suffixes.
- Distinct names exist for 1m, 5m, 30m rates when consumers distinguish them.
- Accompanying docs cover selectors/environment/cluster and preserved labels.
- No other rule creates colliding output name + labelset.

Changing grouping labels or metric definitions should be treated as a **data contract change** because old and new recorded series coexist in retention.

## 9. Trade-Offs in Resolution, Freshness, and Query History

Recording rules cut query costs by **writing computed values at discrete timestamps**. That differs from every query scanning raw samples and evaluating expressions at requested timestamps.

### 9.1. Evaluation Interval Is the Base Resolution of Recorded Series

Suppose:

~~~text
Scrape interval       = 15 seconds
Rule evaluation       = 60 seconds
PromQL in rule        = rate(http_requests_total[5m])
Grafana query step    = 15 seconds
~~~

Raw Counters may have a sample every 15 seconds, yet the recording rule **only writes one rate sample every 60 seconds** per active output series. When Grafana queries the recorded metric at 15-second steps, it does not recompute rates from raw Counters at unrecorded ticks.

In instant-vector lookups, a timestamp between two evaluations picks the latest recorded sample within lookback. Charts easily show **flat step segments**, not fresh 15-second rate information.

**Do not conclude** that because a panel refreshes every 15 seconds, a 60-second recording rule analyzes traffic shifts at 15-second resolution. Stored data resolution is set by the **rule interval**.

### 9.2. Fast Charts and Fast-Reacting Alerts May Need Different Data

If a traffic spike lasts only **20 seconds**, a rule evaluating every **60 seconds** may miss the peak or capture only the smoothed effect of a 5-minute rate. An alert reading a 60-second recorded metric can also lag by an extra evaluation cycle compared to direct queries.

Example data path:

~~~text
Scrape samples       every 15s
Rate window          [5m]
Recording rule       every 1m
Alerting evaluation  every 1m
Alert for            5m
~~~

Total time from event to alert **is not simply 5 minutes**. It includes the 5-minute window, scrape delay, next rule evaluation, next alert evaluation, and the `for` hold duration. Pick intervals based on SLOs and incident-detection needs, not disk alone.

### 9.3. Conditional Guidelines for Choosing Interval

| Purpose | Commonly considered interval | Trade-off |
|---|---|---|
| Long-term trend dashboard, non-urgent | 1–5 minutes | Fewer samples/CPU, misses brief fluctuations |
| Operational dashboard refreshing regularly | 30–60 seconds | Balanced trade-off, depends on scrape |
| Fast-reacting alert | Possibly 15–30 seconds or raw query | Higher CPU/storage; must test latency |
| Hourly/daily capacity reporting | Can use sparser recorded aggregates | Fewer points, loses detail and drill-down |
| Forensic pod/route investigation | Raw queries / fitting retention | Not replaceable by service-level rules |

These are **not mandatory values**. A 15-second rule interval makes little sense if raw scrapes happen every 60 seconds and `rate` lacks samples; conversely, a 5-minute rule fails an alert requiring 2-minute detection.

### 9.4. Late-Arriving Data and `query_offset`

When raw samples ingest slowly (e.g., remote write receivers or lagging pipelines), a rule evaluating at current time may miss recent data. Prometheus supports **`query_offset`** on rule groups to shift query evaluation timestamps into the past.

Illustrative example only:

~~~yaml
groups:
  - name: delayed-source
    interval: 1m
    query_offset: 2m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

Enable offset only after measuring ingestion lag and understanding its impact on **freshness**. A 2-minute `query_offset` makes dashboards/alerts reading the recorded metric **lag at least roughly that duration** behind newest raw data. It does not fix missing targets or broken Counter instrumentation.

### 9.5. New Rules Have No Automatic History

When deploying a recording rule today, recorded series normally contain samples **only from evaluations after enabling the rule**, rather than regenerating 30 days of history from raw TSDB.

Hence:

~~~promql
service:http_requests:rate5m[30d]
~~~

may have only a few hours of samples even when the raw Counter has 30 days retained. Never read a 30-day chart on a newly created recorded metric and assume traffic 30 days ago was 0.

Prometheus supports a **recording rule backfill** procedure via `promtool`/TSDB blocks, yet it requires careful planning around history, overlapping blocks, rule dependencies, and data safety; **never run backfill in production** without checking version documentation and backup procedures.

### 9.6. Recorded Rates Cannot Restore Raw Counters

A recorded metric like:

~~~promql
service:http_requests:rate5m
~~~

is an **aggregated average rate** at each evaluation. You cannot restore exact raw Counters per instance/status once those labels were dropped.

Likewise:

~~~promql
increase(service:http_requests:rate5m[1h])
~~~

is **semantically wrong** because `increase` expects a Counter, whereas rate values rise and fall normally. **`avg_over_time(recorded_rate[1h])`** can provide the mean of scheduled recorded samples, yet does not automatically equal the raw Counter's 1-hour rate across resets, gaps, or uneven time weights.

If consumers need exact multi-window queries or long-term SLOs, retain raw data or design dedicated rules preserving observation counts and numerators/denominators.

## 10. Hidden Costs That Can Make Recording Rules Backfire

### 10.1. Multiple Intervals and Multiple Levels for the Same Metric

Suppose a team materializes 4 label-dimension groups, each across 3 windows **`[1m]`**, **`[5m]`**, **`[30m]`**:

~~~text
4 grouping levels × 3 rate windows = 12 recording rules
~~~

If each rule returns 2,000 series:

~~~text
12 × 2,000 = 24,000 active output series
~~~

At a 30-second interval:

~~~text
24,000 × 2,880 = 69,120,000 samples/day
~~~

An "aggregated so surely cheap" design can still generate massive new data. Instead, share a few rules for common use cases and run specialized queries directly over raw metrics.

### 10.2. Churn and Label Schema Changes

Suppose a rule retains the **`pod`** label and every rollout creates new pod names. Even with only 1,000 concurrent pods, multiple deployments produce thousands of **historical series identities**.

Stable labels like **service, route, environment** keep churn low. If pod-level incident response is needed, plan retention and raw query capability deliberately. Never keep `pod_uid` or deployment hashes just because they exist if they are not part of the metric's intended dimensions.

### 10.3. Two HA Prometheus Replicas May Evaluate and Ship the Same Rule

In an HA pair, each Prometheus typically scrapes and evaluates recording rules independently for resilience if one replica fails. Under remote write, both output series may be distinguished by a **`replica`** label.

If the remote backend does not deduplicate properly, recorded samples may be stored twice; if the backend performs HA dedup, understand replica selection criteria and billing rules. **Never use `sum without(replica)`** as deduplication: it adds the numbers and double-counts.

### 10.4. Colliding Output Names or Labelsets

Two different rules both specifying:

~~~yaml
record: service:http_requests:rate5m
~~~

and producing **identical labelsets at the same timestamp** can trigger duplicate-sample errors or ingestion conflicts. Even when rule files are syntactically valid, overlapping names and labels cause operational errors or confusing data.

During reviews, inspect all related **recording rule names + output labels + rule groups** across the system, not just individual expressions in isolation.

### 10.5. Recording Rules Do Not Reduce Raw Ingestion

If the root problem is TSDB overload from Counters carrying **`user_id`** or raw URLs, a rule aggregating by service **does nothing to reduce** scraped raw series. It adds another layer of series on top.

Fix cardinality in the application/exporter/discovery or apply controlled metric relabeling prior to ingestion if that data is truly unneeded. **Never use recording rules to paper over unbounded source labels.**

### 10.6. Native Histograms Have Different Costs Than Float Samples

A native histogram sample contains complex bucket structures compared to a single float sample. Do not blindly apply the **1–2 bytes/sample** rule of thumb to histogram samples.

If a recording rule:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

outputs **native histogram samples**, output series count may stay low yet per-sample size and schema/bucket processing costs differ from floats. Conversely, classic histograms create many float **`_bucket`** series per `le`, multiplying cardinality when `le` is kept.

Check backend version, native histogram support, bucket layout compatibility, and measure actual bytes rather than counting series alone.

## 11. Alternatives Before Materializing

### 11.1. Optimize Selectors and Grouping of the Original Query

An overly broad query:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

may scan every tenant/cluster. If only production checkout is needed:

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

proper source filtering reduces input series and latency **without adding any stored series**. Check matchers, regexes, labels, and time ranges before deciding to precompute.

### 11.2. Tune Dashboard Refresh and Step

If a 30-day summary panel only shows long-term trends, refreshing every 10 seconds makes little sense. Raising refresh interval, choosing an appropriate query step, or consolidating duplicate panels cuts load.

Use Grafana's Query Inspector and datasource metrics to measure real request counts. A dashboard with 30 panels each running the same expression may benefit from shared query consolidation or caching before adding new recording rules.

### 11.3. Caching at Query Frontend / Remote Backend

A backend with a query frontend, caching, or dedup can serve repeated range queries much faster. Direct query costs on local Prometheus do not necessarily represent effective costs via Thanos/Mimir/Cortex or managed services.

**Decision rule:** create recording rules only based on evidence from the real query path consumers hit, rather than comparing an uncached local benchmark against a cached path under different conditions.

### 11.4. Adjust Rule Frequency/Level Instead of Dropping It Completely

If a 15-second rule writes too many samples, re-evaluate latency needs and raise the interval to 30 or 60 seconds. If a rule retains too many labelsets, group **`by(service,route)`** instead of keeping all instance/status labels.

Do not lengthen intervals excessively just to "save disk" when metrics feed fast incident-detection alerts. Re-measure SLO windows, lag, and operational needs.

### 11.5. Choose the Right Evaluation Tier

In multi-Prometheus environments:

- **Local Prometheus rules:** close to raw data, lower query fanout when consumers hit local instances; still evaluate on every replica.
- **Centralized backend rule evaluator:** can aggregate across multiple clusters if architecture supports it, though ingestion lag/HA dedup and remote query costs apply.
- **Federation:** can pull pre-aggregated series from lower tiers; requires clear label identity and source tracking.
- **Dashboards querying remote backend directly:** flexible yet can incur repeated query cost.

There is no universal mandate that all recording rules run locally or remotely. Pick the tier based on data ownership, SLOs, cost, retention, dedup, and label consistency.

### 11.6. Remote-Write Filtering Requires Care

In reviewed environments, you can configure **`write_relabel_configs`** to exclude specific recording metrics from shipping to a remote backend:

~~~yaml
remote_write:
  - url: "https://metrics.example.invalid/api/v1/write"
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "service_route:http_requests:rate5m|service_route:http_5xx_requests:rate5m"
        action: drop
~~~

**This is only a configuration example**, not an action performed here. It illustrates dropping **two recorded metric names** from the remote-write stream when remote-backend consumers **do not need** them. If remote Grafana/alerts rely on them, dropping breaks them.

Write relabeling runs **before sending to the remote endpoint** and after external labels apply; it **does not delete locally stored series** and does not retroactively delete already-sent remote data. Test on canary and confirm consumer needs before applying.

## 12. Measuring Rule Cost with Self-Metrics and A/B Benchmarks

### 12.1. Gather a Baseline Before Enabling Rules

Over a span covering both peak and off-peak hours, record:

- Raw series count scanned by selectors and expressions.
- Query latency p50/p95/p99 on the real datasource path.
- Queries/day, refresh rates, steps, and time ranges.
- Prometheus/query-frontend CPU/RAM/IO pressure.
- Active head series and samples-appended rate.
- Block sizes, WAL/head usage, and remote-write backlog.
- Slow queries, timeouts, and missed alert evaluations.

Without a baseline, it is hard to prove a new rule helped or hurt. Lower CPU during quieter traffic does not prove the recording rule caused the drop.

### 12.2. Useful Self-Metrics

Common Prometheus versions expose metrics such as:

~~~promql
prometheus_tsdb_head_series
~~~

to view series count in head; and:

~~~promql
sum(
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

to estimate samples appended per second. This metric may carry a **`type`** label or other labels depending on version; use **`sum`** when you only want total across all sample types.

For rule groups:

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_rule_group_interval_seconds
~~~

~~~promql
increase(prometheus_rule_group_iterations_missed_total[1h])
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[1h])
~~~

Meaning:

- **`last_duration_seconds`**: duration of the most recent group evaluation, labeled by group.
- **`interval_seconds`**: configured group cadence.
- **`iterations_missed_total`**: iterations skipped because an evaluation ran long.
- **`evaluation_failures_total`**: recorded rule evaluation failures.

Metric names may be added/changed across Prometheus versions and evaluator modes; verify against your actual **`/metrics`** endpoint and selectors rather than assuming every backend exposes identical names.

### 12.3. Monitoring Duration/Interval

When both metrics share compatible group labels, a useful ratio is:

~~~promql
(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
) > 0.8
~~~

The value 0.8 is an **illustrative early-warning threshold**: if a group spends almost its entire interval evaluating, the risk of missed iterations climbs. Still, groups differ in workload and timing fluctuates; observe across multiple cycles and consider jitter/concurrency.

If a group evaluation exceeds its interval, Prometheus may skip subsequent evaluations until the active run finishes or times out. This creates **gaps in recorded series** and increments **`prometheus_rule_group_iterations_missed_total`**.

### 12.4. Directly Checking Output Cardinality

Once the rule is enabled, count active output series:

~~~promql
count(service_route:http_requests:rate5m)
~~~

And by service:

~~~promql
count by (service) (
  service_route:http_requests:rate5m
)
~~~

Compare against the pre-enablement prediction:

~~~promql
count(
  sum by (cluster, environment, service, route) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

Use **identical selectors, evaluation timestamps, and present data** when comparing, as absent groups can stem from scrape failures or unrun rules. A count at one timestamp does not rule out historical churn.

### 12.5. Inspecting Rule Details via API

Prometheus exposes an HTTP API listing rules. Lab example:

~~~bash
curl -sS "http://localhost:9090/api/v1/rules?type=record"
~~~

Fields like rule state, last evaluation, group, and expression show whether the rule is loaded. Never rely solely on the recorded metric having data to assume the rule is currently healthy: historical samples can linger within lookback or retention after failures.

### 12.6. Setting Up a Sound A/B Benchmark

Perform on a **lab/canary or authorized environment**:

1. Run the raw original expression across chosen timestamps and time ranges.
2. Measure query latency and, where instrumented, CPU/query, peak memory, and samples touched.
3. Enable the recording rule with planned grouping and interval.
4. Wait for enough recorded samples for the comparison window; exclude timestamps before rule creation.
5. Run the recorded selector on the same datasource and matching time range/step.
6. Compare values and output labels, noting differences from evaluation cadence/lookback.
7. Measure rule evaluation cost and increases in samples appended/disk/remote_write.
8. Repeat during peak hours, varied cache states, and concurrent client loads.
9. Compute CPU break-even alongside storage/alert latency in one table.
10. Roll back on canary if the rule triggers missed evaluations or loses SLO coverage.

**Do not equate lower latency with saved CPU.** A query can run faster via concurrency or caching without reducing total system CPU/work. For monetary cost, measure against actual backend billed units.

## 13. Safe Deployment: From Rule File to Testing and Rollback

### 13.1. Do Not Create a Rule Before Agreeing on Its Contract

Before deploying, summarize concisely:

~~~text
Source: http_requests_total
Counter resets: yes, rate before sum
Selector: job=checkout, environment=production
Rate window: 5m
Grouping: cluster, environment, service, route
Evaluation interval: 1m
Expected output cardinality: ~40–80 series
Consumers: traffic panels, error ratio, several alerts
Data retention: per TSDB/remote backend config
Freshness SLO: tolerates recorded values lagging up to ~1 rule cycle
~~~

Numbers are illustrative. For real environments, pull numbers from inventory/datasources and agree on acceptable thresholds.

### 13.2. Validate Rule YAML and PromQL Syntax

After learners create the rules file **in their own environment**, run:

~~~bash
promtool check rules /etc/prometheus/rules/checkout.rules.yml
~~~

This checks rule-file syntax/structure. **PASS does not mean cost is reasonable, labels are right, ratio statistics are valid, or remote write is safe.**

In an authorized Prometheus deployment, rule files must be referenced by **`rule_files`** and reloaded via a supported mechanism. Load rules only after review and testing; never edit production configs outside the deployment process.

### 13.3. Unit Test Rules Using Counters with Known Rates

These are **two standalone YAML samples** for learners to use in a lab. Rule file assumed named **checkout.rules.yml**:

~~~yaml
groups:
  - name: checkout-test
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

Unit test placed in a separate lab file, e.g., **checkout.test.yml**:

~~~yaml
rule_files:
  - checkout.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{job="checkout",service="checkout",instance="a"}'
        values: '0+60x10'
      - series: 'http_requests_total{job="checkout",service="checkout",instance="b"}'
        values: '0+120x10'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 3
~~~

Explanation: series A grows **60 requests/min ≈ 1 request/sec**; B grows **120 requests/min ≈ 2 requests/sec**. Expected total rate is **3 requests/sec** once enough samples exist in the `[5m]` window.

Test command in the lab environment:

~~~bash
promtool test rules checkout.test.yml
~~~

This lesson **executes no commands** and **creates no test YAML files inside the assigned repository**. In real environments, add tests for Counter resets, missing data, new labels, and zero-denominator ratios.

### 13.4. Canary and Rollout Criteria

On a Prometheus canary or authorized staging environment:

1. Confirm raw metrics contain all required labels.
2. Run the raw source expression directly to count output groups.
3. Install the rule at the planned interval; verify status via Prometheus UI/API.
4. Monitor rule duration, failures, and missed iterations.
5. Compare recorded vs. raw results at compatible evaluation timestamps.
6. Observe delta in head series, sample append rate, and remote write.
7. Verify Grafana/alerts do not lose series due to label changes.
8. Verify rollback readiness before expanding deployment scope.

Never turn a new rule on across all HA replicas at once and blame its cost on a total disk spike without isolation; establish a baseline, identify rule origin, and control rollout scope.

### 13.5. Watch Failure Signals

Post-deploy, monitor at least:

~~~promql
increase(prometheus_rule_evaluation_failures_total[1h])
~~~

~~~promql
increase(prometheus_rule_group_iterations_missed_total[1h])
~~~

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_tsdb_head_series
~~~

If a group continually slips its cadence, causes may include:

- Source query too heavy, stretching group execution beyond interval.
- Group contains many sequential rules; splitting by purpose can ease bottlenecks while respecting dependencies.
- TSDB/remote backend under IO/RAM pressure.
- Expression produces more output series than expected or fails matching.
- Source query lacks sufficient samples due to scrape/remote ingestion lag.

Fix the root cause rather than merely raising rule-monitoring alert thresholds.

### 13.6. Rollback Does Not Delete Historical Data Immediately

When removing a recording rule or renaming a metric, old series remain in TSDB until retention expires and lifecycle cleanup runs. Instant queries may still pick up old samples within lookback/staleness depending on timing, version, and state.

Rollback steps should include:

- Reverting rule config and reloading safely.
- Switching dashboards/alerts back to raw queries or valid metrics.
- Checking whether other rules depend on the removed recorded metric.
- Watching the old series after stopping writes to confirm no new samples arrive.
- Never manually deleting blocks/WAL to "immediately free" a few MB from a recording rule, which risks losing real data or corrupting TSDB.

## 14. Runbook: Recording Rule Wastes Resources or Produces Wrong Data

### 14.1. Symptom and Investigation Table

| Symptom | Possible cause | Verification action |
|---|---|---|
| Disk grows after enabling rule | Many output series, overly short interval, WAL/index/remote | Compute samples/day, measure head/blocks/WAL |
| CPU stays high despite dashboards switching to recorded metric | Heavy rule evaluation, other raw queries still running | Measure rule duration and actual query traffic |
| Recorded metric has no series | Rule not loaded, empty expression, failed eval | Rules API, direct expression, self-metrics |
| Rule produces partial series then vanishes | Exceeded group limit or query error | Check rule evaluation error/limit |
| Grafana shows lower values than raw | Rule lacks history, lag, different grouping | Compare timestamps, windows, labelsets |
| Alerts fire slower than before | Evaluation cadence, `query_offset`, `for`, freshness | Build scrape→rule→alert timeline |
| Recorded values doubled in remote | Misconfigured HA dedup or two tiers writing | Inspect replicas and remote sources |
| One route disappears | Counter lacks samples, rate needs two points, missing numerator | Run raw selector, `count_over_time` |
| Output series jump after rollout | Rule keeps `version`/`pod`/`deployment` labels | Inspect label schema and grouping |
| Query changing `[5m]` to `[1h]` diverges from recorded | Rule materialized 5m window only | Build proper query/raw; never re-rate gauge |
| Averaged ratio is wrong | Averaged per-instance ratios | Sum numerators and denominators then divide |
| Head series climbs yet disk blocks do not grow immediately | New samples reside in head/WAL | Track across compaction cycles |
| Remote storage bill rises | Recorded samples shipped via `remote_write` | Check write relabeling, billed ingest, retention |
| Rule skips cycles | Evaluation > interval | Check missed iterations and group duration |

### 14.2. Step 1 — Find Who Actually Reads the Expression

If a rule materializes a rarely used query, low output count alone does not justify keeping it. Audit Grafana dashboards, alerting rules, backend query logs/metrics, and refresh schedules. Distinguish **panel requests** from **evaluation steps** and **cache hits**.

If multiple consumers read the same recorded metric yet actually need different groupings/windows, they may be consuming inaccurate results. Performance gains never compensate for inaccuracy.

### 14.3. Step 2 — Measure Output Series Instead of Guessing

~~~promql
count(service_route:http_requests:rate5m)
~~~

~~~promql
count by (service) (
  service_route:http_requests:rate5m
)
~~~

If a rule keeps nearly raw-equivalent labels, strip unneeded dimensions. First ask consumers whether `route`/`status`/`instance` are truly required and which labels are mandatory to isolate environments/clusters.

If cardinality jumped due to a new release label, **`without(instance)`** may have kept it. Inspect schemas before/after rollout.

### 14.4. Step 3 — Measure Storage and WAL Over Multiple Cycles

Comparing disk size right before and right after adding a rule is misleading: samples have not fully moved from head/WAL into blocks, and compaction can temporarily spike disk usage.

Measure:

- Total sample ingestion rate and per-source rates if instrumented.
- Active head series and churned series.
- Disk blocks, WAL, and memory-mapped head chunks.
- Remote-write queue/pending backlog and backend ingestion.
- Storage usage across several compaction/retention cycles.

Never use **1–2 bytes/sample** to predict exact WAL or total TSDB disk size.

### 14.5. Step 4 — Inspect Evaluation Failures and Missed Intervals

If a group evaluation takes longer than its interval, Prometheus may skip the next cycle. Never try to fix this by **lowering the interval to "get more samples"**: that raises pressure and triggers even more missed iterations.

Cut expression cost, group over fewer labels, or raise the interval if freshness SLOs allow. If a group holds independent rules, consider splitting groups and re-measuring; if rules depend sequentially, preserve dependency ordering.

### 14.6. Step 5 — Compare Recorded Data Meaning Against Raw

Raw query:

~~~promql
sum by (service, route) (
  rate(http_requests_total{
    job="checkout", environment="production"
  }[5m])
)
~~~

Recorded query:

~~~promql
service_route:http_requests:rate5m{environment="production"}
~~~

Compare groups and values at rule evaluation timestamps. If recorded values lag by one tick, check `interval` and `query_offset`. If recorded output lacks `cluster`, the input metric may lack `cluster` or grouping dropped it.

Do not apply a **new `rate()` to a recorded rate metric**, and never use **`or vector(0)`** to mask every missing case.

### 14.7. Step 6 — Conclude on Cost and Correctness

A change passes acceptance when:

1. Raw expression and recorded metric measure **the same quantity** within the defined scope.
2. Grouping labels are right and never merge tenants/clusters.
3. Consumer query cost drops visibly or stability improves.
4. Rule evaluation, ingestion, WAL, storage, and remote backend stay within budget.
5. No notable evaluation failures/missed iterations occur.
6. Data lag meets dashboard/alerting requirements.
7. Rollback is ready and sufficient raw data remains for investigation.

## 15. Quantitative Exercises and Scenarios with Answers

### 15.1. Exercise 1 — Sample Count for 500 Series, 60s Interval

**Prompt:** a rule emits 500 steady series, evaluates every 60 seconds, 30-day retention. Compute samples/day and samples/30 days.

**Answer:**

~~~text
86400/60 = 1440 evaluations/day
500 × 1440 = 720,000 samples/day
720,000 × 30 = 21,600,000 samples/30 days
~~~

Using the rough 1–2 bytes/sample guideline, compressed sample data is roughly **21.6–43.2 MB** (base 10), **excluding index/WAL/head/compaction and remote storage**.

### 15.2. Exercise 2 — Impact of Lowering Interval from 60s to 15s

**Prompt:** still 500 output series, interval changed to 15 seconds. By what factor does sample cost rise?

**Answer:**

~~~text
86400/15 = 5760 evaluations/day
500 × 5760 = 2,880,000 samples/day
Increase factor = 2,880,000 / 720,000 = 4×
~~~

If each evaluation runs an equally heavy expression, rule evaluation CPU can also rise nearly **4×**, though exact scaling depends on caching, concurrency, and sample volume.

### 15.3. Exercise 3 — A Rule Recording Nearly Full Raw Cardinality

**Prompt:** raw Counter has up to 100 instances × 40 routes × 3 methods × 5 status classes. A rule keeps all dimensions and runs at 30s. Compute maximum series and daily samples under a dense model.

**Answer:**

~~~text
100 × 40 × 3 × 5 = 60,000 output series
86400/30 = 2,880 evaluations/day
60,000 × 2,880 = 172,800,000 samples/day
~~~

Over 30 days: **5.184 billion samples**. Such a rule may speed up per-series rate queries yet creates massive recorded ingestion; deploy only with strong justification.

### 15.4. Exercise 4 — Comparing Service-Route Level vs. Full Dimension Level

**Prompt:** from the dataset above, if only route-level throughput is needed for one service with 40 routes, the rule keeps **service,route**. Compare samples/day at 30s against keeping all dimensions.

**Answer:**

~~~text
Service-route: 40 × 2880 = 115,200 samples/day
Full grouping: 60,000 × 2880 = 172,800,000 samples/day

Ratio = 172,800,000 / 115,200 = 1,500×
~~~

This assumes all routes and raw combinations exist; measure real counts by counting output groups.

### 15.5. Exercise 5 — CPU Break-Even

**Prompt:** a rule runs at 60s, costing 0.25 CPU-s per evaluation. One direct query costs 0.35 CPU-s; one recorded query costs 0.03 CPU-s. How many queries/day are needed to break even on **CPU**?

**Answer:**

~~~text
Rule evaluations/day = 1,440
Rule CPU cost = 1,440 × 0.25 = 360 CPU-s

CPU saved/query = 0.35 - 0.03 = 0.32 CPU-s
Break-even Q = 360 / 0.32 = 1,125 queries/day
~~~

At Q=1,125, the model breaks even on CPU **before accounting for storage and remote write**. Overall net gain requires factoring those in. These CPU figures are purely exercise assumptions.

### 15.6. Exercise 6 — Same Rule Stored Remotely

**Prompt:** 500 series, 60s interval, remote backend bills per ingested sample. Roughly how many new samples can be shipped daily with no write relabeling and all rules remote-written?

**Answer:** roughly **720,000 samples/day for one Prometheus**, under ideal continuous output series. With two HA replicas and a backend billing both without dedup, pre-dedup volume nearly doubles; actual billed counts depend on backend mechanics.

Never multiply prices blindly without knowing billing and dedup terms.

### 15.7. Exercise 7 — SLO Needs Necessary Labels

**Prompt:** a system has two clusters both running `service="checkout"`. Is creating:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

the best way to minimize series?

**Answer:** No, if clusters must be reported and alerted separately. The query **merges both sources** by dropping `cluster` from the grouping key. You can use:

~~~promql
sum by (cluster, environment, service) (
  rate(http_requests_total[5m])
)
~~~

after confirming raw metrics **actually carry `cluster`/`environment` labels**. A modest increase in series count is intentional to keep semantics intact.

### 15.8. Exercise 8 — Averaging Ratios

**Prompt:** A has 1 error/1,000 requests (0.1%), B has 5 errors/10 requests (50%). Can you record **`avg(instance_error_ratio)`** as the service-wide error ratio?

**Answer:** No. The unweighted average is 25.05%, whereas true request-weighted error ratio is **(1+5)/(1000+10) ≈ 0.594%**. Record numerator and denominator rates separately and divide after aggregating; never materialize a statistically invalid ratio just because it looks cheaper.

### 15.9. Exercise 9 — Querying History After Adding a Rule

**Prompt:** raw Counters are retained 30 days; a new rule was deployed 2 hours ago. Can a panel querying the recorded metric over 30 days accurately read the days before the rule existed?

**Answer:** **Not automatically.** New rules only have samples from evaluations after enabling. For history, query raw data or follow a tested, dedicated backfill plan. Never zero-fill the entire prior period and call it zero traffic.

### 15.10. Exercise 10 — `limit` Lower Than Output Cardinality

**Prompt:** a rule has **`limit: 100`** while the expression returns 150 series. Does Prometheus store the first 100 series?

**Answer:** No. Per docs, rule evaluation fails with an error and output series for that run are discarded. **`limit` is not `topk(100)`**. If you genuinely only want top N, design an explicit `topk` expression accepting shifting membership and churn consequences.

### 15.11. Exercise 11 — Choosing an Option When Few Dashboards Query

**Prompt:** a rule costs 360 CPU-s/day to run; switching a query to recorded saves 0.32 CPU-s. The organization runs only 100 queries/day. Should the rule be deployed to save CPU?

**Answer:**

~~~text
Savings = 100 × 0.32 = 32 CPU-s/day
Cost = 360 CPU-s/day
Net = 32 - 360 = -328 CPU-s/day
~~~

On CPU alone, the rule is **unprofitable** in the model. Optimize direct queries, refresh rates, or caching instead. You might still use it for critical alert reliability, provided you explicitly justify it as an **operational priority**, not CPU savings.

### 15.12. Exercise 12 — Discrepancy from Evaluation Interval

**Prompt:** raw scrapes every 15s, rule records every 60s, Grafana plots at a 15s step. Can the recorded metric be read as a fresh rate computation every 15s?

**Answer:** No. The rule writes only one sample every 60s per output group. Grafana can plot intermediate steps using the latest sample within lookback, without reconstructing sub-minute variation from raw Counters. If sub-minute detail is needed, query raw or use a shorter interval at higher cost.

### 15.13. Exercise 13 — Interpreting a Missed-Evaluation Alert

**Prompt:** after adding a rule, **`prometheus_rule_group_iterations_missed_total`** climbs and group duration often exceeds `interval`. Should you lower the interval to capture more data points?

**Answer:** No. Lowering the interval schedules runs even more tightly and worsens missed iterations. Investigate query cost, series count, group dependencies, and resource saturation. Raise the interval if freshness SLOs permit, drop unnecessary output dimensions, optimize the expression, or split independent groups.

### 15.14. Exercise 14 — Budgeting Multiple Rules

**Prompt:** 12 independent rules, each yielding 2,000 output series, all on a 30s interval. Compute active output series and samples/day assuming continuous data.

**Answer:**

~~~text
Series = 12 × 2,000 = 24,000
Evaluations/day = 86,400/30 = 2,880
Samples/day = 24,000 × 2,880 = 69,120,000
~~~

Note that if two rules accidentally write identical metric name + labelsets, collisions occur; 24,000 assumes **distinct series identities**.

### 15.15. Exercise Completion Criteria

Learners can compute samples/retention, identify groupings that explode output cardinality, apply the CPU break-even formula with its caveats, recognize remote/HA costs, select cadences by requirement, and explain why recording rules never lighten TSDB storage for raw metrics.

## 16. Operational Checklist, Conclusion, and References

### 16.1. Checklist Before Adding a Recording Rule

- [ ] Is the expression genuinely reused by multiple consumers or a measured bottleneck?
- [ ] Do you have baseline query counts, latencies, CPU, and cache behavior?
- [ ] Do raw metrics have accurate labelsets, types, and units?
- [ ] For Counters, is **`rate` before `sum`** applied?
- [ ] Do you need to record **numerator/denominator**, ratio, or all three?
- [ ] Is grouping aligned to real needs, avoiding high-cardinality labels?
- [ ] Are **`cluster`/`environment`/`tenant`** preserved where needed for data isolation?
- [ ] Measured output group counts via PromQL across multiple timestamps?
- [ ] Calculated samples/day and samples/retention from the interval?
- [ ] Does disk estimate account for WAL/head/index, compaction, and safety margin?
- [ ] Does the remote backend ingest recorded samples, and how does it bill/dedup?
- [ ] Computed CPU break-even or built a multi-criteria table covering storage/operations?
- [ ] Does rule evaluation lag meet alert/SLO freshness targets?
- [ ] If sources lag, is `query_offset` intentionally designed?
- [ ] Checked **`limit`** and failure behavior rather than expecting output truncation?
- [ ] Verified naming conventions, collision avoidance, and output labels?
- [ ] Unit tests, `promtool check`, canary, and rollback plan ready?
- [ ] Enabled self-metrics for rule duration, missed iterations, failures, and TSDB growth?
- [ ] Is raw data retained long enough for debugging and ad hoc queries?
- [ ] Confirmed nobody expects new recorded metrics to magically hold pre-creation history?

### 16.2. Key Takeaways to Remember

- **Recording rules trade repeated query CPU for periodic evaluation CPU plus the cost of writing additional series.**
- Rules **neither replace nor delete raw metrics**; TSDB continues storing raw Counters/Gauges alongside new output series.
- New series count is governed by **output metric name + labelsets**, so **`by`/`without`** directly drives both cardinality and business correctness.
- Simplest sample estimate is **N series × 86,400/interval**, multiplied by retention. Actual bytes must be measured because WAL/head/index and remote write differ from compressed chunks.
- **1–2 bytes/sample** is Prometheus's rough compressed-sample guideline, not a total disk guarantee, especially for native histograms.
- Rules run **even when nobody views dashboards**; payoff grows as expensive expressions are read frequently by many consumers.
- CPU break-even is only **one piece** of the decision, not equivalent to money, latency, or reliability.
- Short intervals increase sample density and evaluation frequency, while overly sparse intervals lose resolution and add freshness lag.
- **`limit`** protects by raising an evaluation error when output is too large, **not** by retaining the first N series.
- New recording rules **do not automatically carry history** prior to deployment; never apply `increase` to a recorded rate as if it were a Counter.
- Keeping the system stable requires **measuring before/after**, controlling HA dedup, query cost, TSDB growth, and always having a rollback path.

### 16.3. Official Sources for Verification and Further Study

1. [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `record` syntax, `interval`, `limit`, `query_offset`, missed iterations, `promtool check rules`, and loading rule files.
2. [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): `level:metric:operations` naming, aggregating numerators/denominators before dividing, and label strategies.
3. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB head/WAL/chunks/index, compaction, retention, 1–2 bytes/sample guideline, and backfill.
4. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`/`increase`, Counter resets, and native histogram behavior.
5. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `by`/`without` aggregation, vector matching, operators, and histogram sample handling.
6. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, subqueries, and evaluation timestamps.
7. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): global `evaluation_interval`, `rule_files`, `remote_write`, and `write_relabel_configs`.
8. [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): checking rule files and unit testing with `promtool test rules`.
9. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query`, `query_range`, rules API, result labels, and errors.
10. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity and labels.
11. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): units, metric names, and avoiding unbounded labels.
12. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): impact on `expr`/`for` and labels when alerts read recording metrics.
13. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): proper latency aggregations, bucket cardinality, and quantiles.
14. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): query editor, dashboards, template variables, and displaying PromQL.

**Lesson scope:** focuses on **the cost of additional stored series from recording rules and trade-offs against query cost**, illustrated through grouping, interval, TSDB/remote write, dashboard, and alert scenarios. Benchmark numbers in the lesson are explicitly marked **hypothetical**; rollout decisions must rely on real measurements from your running Prometheus and backend, not solely on estimation formulas.
