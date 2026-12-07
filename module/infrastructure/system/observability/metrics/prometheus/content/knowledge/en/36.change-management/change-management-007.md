# Migrating Histograms or Application Libraries with a Phased Roadmap and Comparison Data

## 1. Scenario: The New Library Reports Better p95, But Is the System Actually Faster?

The `checkout` service operations team is preparing to upgrade the metrics instrumentation library from an old version to a new version. In the old version, the application emits a **classic histogram** with bucket boundaries `0.1, 0.3, 1.0, +Inf` seconds; the new version adds a `0.85` bucket near the target latency region. After rollout, the dashboard reports p95 dropping from roughly `959ms` to `818ms`. The product manager concludes that performance improved by 15%; the SRE team suspects this is just a **change in interpolation error**.

Another case is even more dangerous: the new SDK accidentally drops slow requests when recording the histogram. On the dashboard, the p95 of the new metric drops sharply, yet `_count` and `_sum` no longer match the old metric. If alerts are cut over immediately, the system can report a **false green SLO**.

Within the **OBSERVABILITY_METRICS_PROMETHEUS** module, the operational scope covers scraping, discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. This topic belongs to the **Change Management** chapter: rolling out an instrumentation/histogram change to production **with a phased roadmap, baseline, comparison data, stop criteria, and rollback**.

**Core principle:** *a working new metric and a dashboard showing data do not prove measurement equivalence*. You must verify **the same observed population, the same unit and time window, full instance coverage, compatible count/sum, correct buckets/schema, explainable error, and uninterrupted alerting**.

### Learning Objectives

After this lesson, you will be able to:

1. Classify change types: client libraries, metric names, label contracts, bucket layouts, classic/native histograms, OTel mappings, and Prometheus/remote backend versions.
2. Establish a **measurement contract** before migration and define a golden traffic fixture.
3. Distinguish **measurement shifts caused by bucket modeling** from **application regressions** or **dropped observations**.
4. Compare count/sum/mean/latency SLO fractions between two histograms fed by the same event stream.
5. Calculate estimated p95 for old/new buckets and their error relative to true p95.
6. Write PromQL that preserves `le` for classic histograms and uses the right sample type for native histograms.
7. Build safe **shadow/dual instrumentation, canary, wave rollout, gates, and rollback**.
8. Verify metrics/alerts/recording rules/Grafana/remote write during the coexistence period.
9. Practice a Docker Compose lab with 2 replicas and 2 histogram families, including a negative test that drops observations on the candidate.
10. Write and read `promtool test rules` assertions, runbooks, checklists, and 30 exercises with answers.

## 2. Types of Changes Commonly Lumped Together as a "Library Upgrade"

| Change Category | Examples | Risks to Check |
| --- | --- | --- |
| **SDK/client library** | Java Micrometer, Prometheus client, Go client, Python client | Metric naming, HELP/TYPE, exemplars, counters, default buckets |
| **Bucket layout** | Adding a 0.85s bound next to 1s | Interpolated p95 shifts even when request durations are unchanged; higher cardinality |
| **Classic -> native** | Float `_bucket{le}` -> histogram samples on base metric | Sample type/query/schema/remote-write compatibility |
| **OTel Collector mapping** | Explicit-boundary histogram -> classic or NHCB/native | Units, temporality, resource attributes, `target_info` |
| **Labels** | `uri` -> `route`, `status` -> `status_class` | Series identity, aggregation, routing, dashboard selectors |
| **Units/names** | milliseconds -> seconds, `http_server_*` -> `http_*` | Artificial "1000x drop" and data gaps |
| **Scrape/protocol** | OpenMetrics, protobuf, native histogram negotiation | Payload support, errors, missing samples |
| **Rules/dashboards** | Switching `histogram_quantile` to the new family | Missing data, stale expressions, duplicate alerts |
| **Backend** | Prometheus version, Thanos/Mimir, Remote Write 1/2 | Type preservation, native support, partial results, tenant isolation |

There is no single "just check `up=1`" checklist for every category. If **units** change, normalize before comparing. If **events are identical but buckets differ**, a p95 shift is predictable; compare **count and sum** to detect dropped observations. If **both source code and SDK change together**, use traffic replay/canary or an independent tracing fixture rather than assuming both versions see the same set of requests.

## 3. Five Verification Layers in a Migration

A trustworthy "comparison" must state clearly **what is being compared**:

| Layer | Question | Evidence |
| --- | --- | --- |
| L0 — Source | Do both metrics measure the same request events or only two similar traffic groups? | Instrumentation flow, synthetic fixture, authorized trace/event sampling |
| L1 — Exposure | Does the SDK/exporter emit the right metric name/type/unit/labels? | Raw `/metrics`, client registry, schema tests |
| L2 — Ingestion | Does Prometheus ingest both families from all expected replicas? | `up`, `/targets`, `scrape_samples_*`, `/series` |
| L3 — Semantics | Are `_count`, `_sum`, SLO bucket fractions, and quantile estimates explainable? | PromQL compare, golden fixtures, `promtool test rules` |
| L4 — Operation | Do rules/alerts/dashboards/cost/rollback hold when shifting traffic? | Canary gates, SLO dashboards, audit, TSDB cardinality |

If L0 is wrong, "version A's p95 equals version B's p95" **is not a parity test**: they may be observing two different populations. If L1/L2 are wrong, L3 may compute over an incomplete dataset. If L3 passes but L4 is not ready, production alerts still cannot be cut over.

### Decision Flow Diagram

```mermaid
flowchart LR
  C["Contract + golden fixtures"] --> P["CI preflight"]
  P --> D["Dual export / shadow ingest"]
  D --> V{"Count + sum + coverage pass?"}
  V -->|"No"| STOP["Block promotion; rollback"]
  V -->|"Yes"| Q{"Quantile/error & SLO explainable?"}
  Q -->|"No"| DIAG["Review buckets, units, interpolation"]
  Q -->|"Yes"| CANARY["Canary + observability gates"]
  CANARY --> R{"Production gates pass?"}
  R -->|"Yes"| PROMOTE["Promote queries/alerts"]
  R -->|"No"| STOP
  PROMOTE --> REMOVE["Retire old metrics on schedule"]
```

## 4. The Measurement Contract Must Be Locked Before Comparing

Before changing any dependency, write a versioned **metric contract**:

```yaml
# Illustrative contract document, not prometheus.yml
metric_family:
  legacy: demo_http_request_duration_seconds
  candidate: demo_http_request_duration_v2_seconds
  type: classic_histogram
  unit: seconds
  event: one completed HTTP request (success and failure)
  population: checkout service, all replicas, non-health requests
  allowed_labels: [service, route, method, status_class]
  legacy_finite_buckets: [0.1, 0.3, 1.0]
  candidate_finite_buckets: [0.1, 0.3, 0.85, 1.0]
  slo_threshold_seconds: 0.3
  comparison_window: 5m
  evaluation_step: 30s
  rollback_owner: observability-oncall
```

### Items That Must Be Explicitly Defined

- **Observation event:** when is `observe(duration)` called? After the request finishes? Are timeouts/cancellations included? Do HTTP redirects/retries count per attempt?
- **Duration start/end:** measured from ingress to response completion or only the business handler? Monotonic clock or wall clock?
- **Population:** are health checks, internal routes, gRPC streams, async jobs, or shadow traffic excluded?
- **Units:** `_seconds` in seconds, not milliseconds disguised under an old name.
- **Labels:** do `method,route,status_class` have the same meaning and a bounded number of values?
- **Buckets:** is there a shared SLO boundary `le="0.3"` for direct good-ratio comparison?
- **Temporality:** classic histogram counters are cumulative; is OTel delta/cumulative conversion handled consistently?
- **Sink:** classic float bucket samples or native histogram samples; which stages in the pipeline support them?

The definition of **observed truth** also needs versioning. For p95, a nearest-rank statistic on a raw fixture can differ from a linearly interpolated percentile in Python/NumPy. You cannot call an SDK buggy merely because two libraries pick different percentile conventions without specifying the target definition.

## 5. Comparison Windows: Never Compare Different Times or Different Traffic

For a valid comparison, queries must use:

1. **The same evaluation timestamps** (`query_range` start/end/step or the same instant evaluation timestamp).
2. **The same range** such as `[5m]`, with enough samples for a stable `rate`.
3. **The same source population**; dual-exporting **one observation** into both legacy and candidate is ideal.
4. **The same set of instances**; do not let old have 10 replicas while candidate runs on 1 canary and then compare raw total counts.
5. **The same label grouping** once metric names and labels are normalized.
6. **The same ingestion path if possible**: query the API on the same Prometheus/backend to avoid skew from remote delays or partial responses.

### Two Different Comparison Models

**Dual instrumentation:** a single process calls `observe(duration)` for both metrics, so count/sum parity is expected after warm-up, provided both are scraped without dropped series.

**Canary A/B traffic:** the old and new versions receive **different requests**, so raw counts/sums are normally **not equal**; you must compare ratios and latency distributions after stratifying by route/status, accounting for traffic weighting, sample size, seasonality, and causal differences. **Never set `count_ratio=1`** between two independent A/B groups.

## 6. Classic Histograms, Native Histograms, and Summaries: Different Operations

A **classic histogram** exposes cumulative `_bucket{le}` counters, `_sum`, and `_count`. Each `le` bound is a separate time series within the same family.

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

A **native histogram** stores histogram samples directly on the base metric (without separate float `_bucket{le}` series for every bound); aggregation differs:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Counting and summing latency from native samples:

```promql
sum by (service) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
```

```promql
sum by (service) (
  histogram_sum(rate(http_request_duration_seconds[5m]))
)
```

A **Summary** can expose client-computed quantiles `{quantile="0.95"}`; you cannot average per-instance Summary quantiles to obtain global p95. A Summary's `_count`/`_sum` can be used for the mean when the contract matches, but its quantiles have different error properties than a Histogram.

### Easily Overlooked Differences

- Classic quantiles and native custom-bucket quantiles use **linear interpolation** within a bucket.
- Native histograms with **standard exponential buckets** use **exponential interpolation** in non-zero buckets; do not copy classic formulas blindly onto all native samples.
- **Native Histograms with Custom Buckets (NHCB)** may be produced by some ingestion paths converting classic/OTel explicit histograms into a native representation. Verify feature flags, Prometheus release, and backend support.
- `rate` must be applied before aggregation on **counter histograms** to handle per-series/per-source resets.
- When native histogram samples are ignored or converted by a backend, queries can become empty, missing, or yield different estimates; inspect warnings/info annotations, ingestion metrics, and supported protocols.

## 7. Golden Fixture: Two Replicas Sharing One Event Stream for Old and New

In the lab, we construct a **fixed synthetic event set** across two replicas with uneven traffic:

| Replica | Requests/cycle | 0.08s Events | 0.80s Events | Total duration |
| --- | ---: | ---: | ---: | ---: |
| A | 100 | 95 | 5 | 11.6s |
| B | 900 | 45 | 855 | 687.6s |
| **Fleet** | **1,000** | **140** | **860** | **699.2s** |

Under the **nearest-rank p95** definition for 1,000 observations, rank `ceil(0.95×1000)=950` falls in the 0.80s group:

\[
p95_{\text{exact}}=0.8000\,\mathrm{s}.
\]

True mean from the events:

\[
\overline{x}=\frac{140\cdot0.08+860\cdot0.8}{1000}=0.6992\,\mathrm{s}.
\]

SLO fraction ≤300ms (inclusive upper bound):

\[
f_{\leq0.3}=\frac{140}{1000}=0.14=14\%.
\]

**The input event data is treated as the lab's source of truth**, not "having identical p95 across both histograms." We will record **both legacy and candidate over the exact same set of events**, so count, sum, and good-ratio must match, even though quantile estimates may differ.

## 8. Explaining a p95 Shift Caused Solely by Bucket Layout

**Legacy** finite buckets: `0.1, 0.3, 1.0` seconds, plus `+Inf`. **Candidate** adds `0.85`:

| Upper bound `le` | Legacy fleet count | Candidate fleet count |
| --- | ---: | ---: |
| 0.1 | 140 | 140 |
| 0.3 | 140 | 140 |
| 0.85 | *no bucket* | 1000 |
| 1.0 | 1000 | 1000 |
| +Inf | 1000 | 1000 |

Histograms do not store every exact observation. Classic `histogram_quantile` assumes observations are uniformly distributed inside the bucket containing the target rank:

\[
\hat q=L+\frac{\phi N-C_{\text{before}}}{C_{\text{after}}-C_{\text{before}}}(U-L).
\]

Legacy p95 falls in bucket `(0.3,1.0]`:

\[
\hat p95_{\text{old}}=0.3+\frac{950-140}{1000-140}\cdot0.7
=0.9593023256\,\mathrm{s}.
\]

Candidate p95 falls in bucket `(0.3,0.85]`:

\[
\hat p95_{\text{new}}=0.3+\frac{950-140}{1000-140}\cdot0.55
=0.8180232558\,\mathrm{s}.
\]

| Measurement | Result | Error vs exact 0.80s |
| --- | ---: | ---: |
| Ground truth nearest-rank p95 | 0.8000s | 0ms |
| Legacy histogram estimate | ≈0.9593s | ≈159.3ms |
| Candidate histogram estimate | ≈0.8180s | ≈18.0ms |

**There is zero performance change in the fixture.** The ~141ms gap between legacy and candidate is a **change in estimation error**, not faster request handling. A rollout that shifts p95 due to bucket resolution must be annotated on dashboards, accompanied by justified alert threshold adjustments and preserved historical trend context.

## 9. The Most Important Gate: Count Parity and Sum Parity

In **dual instrumentation within the same process**, both Histogram families must receive **the same events**. Once counters have enough samples over the same query window, compare:

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Expect **close to 1**, with minor differences possible from scrape timing, resets, or ingestion/dropped series; within a same-process dual-export source, `_count` deltas are ideally equal. Set tolerance according to real load and collection mechanics—do not arbitrarily allow 20% event loss just because it is a canary.

Similarly for total duration in seconds:

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_sum[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_sum[5m])
)
```

Expect **close to 1** if units and duration boundaries match. If the sum ratio is off by 1000x while the count ratio is 1, suspect **milliseconds vs. seconds**. If count drops while the mean drops sharply, suspect **missing slow requests** or differing filters.

### Why Checking p95 Alone Is Not Enough

Two very different distributions can yield a **similar p95**, especially with coarse buckets. A new SDK might record 50% of requests and still produce a p95 near 0.8s, leaving a percentile-only dashboard blind to data loss. **Observation-count parity** is a mandatory gate before interpreting quantile changes.

### Division by Zero and No-Data

PromQL division by zero can yield `+Inf`/`NaN`; if the denominator series is absent, the result can be empty. **Never coerce missing/no-data into `ratio=1`.** Release criteria must check simultaneously:

- `up` for all expected source instances;
- both old and new `_count` present, per instance;
- sufficient request throughput for a meaningful comparison;
- ratio within tolerance once data is sufficient.

For low-traffic environments, compare `increase(...[30m])` or scheduled synthetic probes. If an SLO must hold under low traffic, evaluate statistical methods and independent event sources rather than relying solely on a `rate[5m]` rule.

## 10. Mean Parity: Detecting Unit Changes or Dropped Events

Classic Histogram mean per service:

```promql
sum by (service) (
  rate(demo_http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Candidate:

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_sum[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
```

If both Histograms receive the **same observations** in seconds, both means must match within measurement precision. On the fixture, both equal **0.6992s**.

### Failure Signatures via Count/Sum Pairs

| Count ratio new/old | New mean vs. old | First clue |
| ---: | --- | --- |
| ≈1 | ≈1 | Possible count/mean parity; still verify buckets/labels |
| ≈1 | ≈1000x | Unit shifted seconds<->ms or measuring a different code span |
| ≈0.15 | Sharply lower | Likely dropping slow requests or narrower new scope |
| ≈2 | Close to old | Candidate `observe` called twice / duplicate ingestion |
| ≈1 | Moderately different | Different duration timing boundaries or different event distribution |
| No samples | No samples | Wrong metric naming/ingestion/relabeling; cannot conclude |

**Do not substitute mean parity for the bucket contract.** Two different distributions can share the same mean and count while differing in p95, tail mass, and SLO fractions. Parity requires multiple independent lines of evidence.

## 11. SLO Threshold Fraction: An Invariant Reference Across Bucket Changes

Both legacy and candidate in the fixture have the `le="0.3"` bucket:

```promql
sum by (service) (
  rate(
    demo_http_request_duration_seconds_bucket{
      le="0.3"
    }[5m]
  )
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Candidate:

```promql
sum by (service) (
  rate(
    demo_http_request_duration_v2_seconds_bucket{
      le="0.3"
    }[5m]
  )
)
/
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
```

Expect **0.14** in both families. This is the **fraction of requests with duration ≤300ms**, distinct from "p95 = 300ms".

### If the Candidate Drops the SLO Boundary Bucket

Suppose the new SDK produces bounds 0.25 and 0.5 but omits 0.3. You cannot count ≤300ms directly and exactly from that classic histogram. `histogram_fraction` can produce an interpolated estimate, which is not equivalent to an exact bucket at 0.3. If the SLO relies on an exact threshold, keep that boundary in the contract or adopt another approved measurement design.

### Should SLO Alerts Change When the p95 Model Changes?

If the SLO is `99% of requests ≤300ms`, it is better to alert on **`bad ratio = 1 - good ratio`** over the window with a burn-rate policy (plus minimum traffic and coverage checks). Do not arbitrarily tweak p95 alert thresholds just to fake "parity" after changing histogram resolution. Different measurements serve **different goals**: percentiles aid latency diagnosis, while threshold fractions govern SLO accounting.

## 12. Multi-Instance Results: Never Average p95

In the fixture, A handles 100 events and B handles 900 events. Legacy per-instance estimated p95:

- A is about `0.100s`;
- B is about `0.963s`.

Averaging those two numbers gives about `0.532s`, which is **not** the fleet p95. Even weighting by request counts does not equal fleet p95. You must aggregate bucket rates in the proper order:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Similarly for candidate:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_v2_seconds_bucket[5m])
  )
)
```

**`rate` before `sum`** handles per-source counter resets. Preserve `le` so the classic histogram retains all cumulative bounds. If old and new families are combined inside one aggregate solely because they share the `service` label, the same events will be **double-counted**.

### Canary Is a Different Population Problem

When only 1 out of 10 replicas emits candidate metrics, do not compare fleet-wide `sum(rate(candidate_count))` against `sum(rate(old_count))` and conclude candidate dropped 90%. Compare **on the canary instances themselves** (old/new dual-exported from the same source), or normalize canary vs. control traffic according to measurement design and stratification; keep `instance`/deployment identity until equivalence is proven.

## 13. Label Contract: Different Label Names Mean Different Datasets

Suppose the legacy HTTP library emits:

```text
http_server_requests_seconds_count{
  method="GET",uri="/orders/{id}",status="200",exception="None"
} 1000
```

The new library might emit:

```text
http_server_request_duration_seconds_count{
  http_request_method="GET",
  http_route="/orders/{id}",
  http_response_status_code="200",
  service_name="checkout"
} 1000
```

This is an **illustration of potential schema changes**, not a claim that every version of Micrometer/Spring Boot/OTel emits those exact names. For real tooling, **inspect raw `/metrics` and release notes for the exact dependency version**. Having matching counts alone is insufficient if scope, labels, or event definitions differ.

### Verifiable Mapping

| Legacy | Candidate | Action |
| --- | --- | --- |
| `uri` with route template | `http_route` | Normalize names and check that **values** match |
| `status="200"` | `http_response_status_code="200"` | Explicit mapping, avoiding loss of 4xx/5xx |
| `exception` string | `error_type` enum | May not be one-to-one; requires contract sign-off |
| `method` | `http_request_method` | Validate allowed HTTP methods |
| `instance` by Pod | New instance by sidecar endpoint | Establish source equivalence before comparing |
| Raw path containing IDs | Route template | This is a **cardinality bug fix**, not a simple rename |

### Pitfalls of `label_replace` During Mapping

PromQL `label_replace` can create a new target label, but it does not merge series automatically or understand route semantics. On many-to-one mappings, check counter aggregation, duplicate series, retained labels, and high-cardinality risk. It is better to normalize **in instrumentation or the Collector** and test `/metrics` and TSDB before relying on query-time tricks in production.

### A Clean Contract Excludes PII

Labels like `user_id,request_id,trace_id,session_id,full_url` are unsuitable for metric series; use finite values such as route templates, status classes, methods, and services. Library migrations are a chance to detect and fix dynamic labels, but you must measure cardinality and alert coverage impact rather than silently changing labels mid-rollout.

## 14. Java/Spring Boot, Micrometer, and OpenTelemetry: Verify Directly Instead of Guessing from Library Names

With Java Spring Boot/Micrometer, measurements can flow from `Timer`/`DistributionSummary` to Prometheus exposition or OTel instrumentation. When upgrading dependencies, verify:

- Is the histogram actually **enabled**? Did default buckets, percentile histograms, or SLO buckets change?
- In **what unit** does `Timer` export durations to Prometheus? Does the metric already carry the `_seconds` suffix?
- Did metric or tag names change across versions or OpenTelemetry semantic conventions?
- Does a request call `record()` **exactly once**, including on exceptions or cancellations?
- Does the Prometheus client registry have duplicate metric descriptors between old and new SDKs?
- Are **two instrumentation middlewares** measuring the same request and double-counting?
- Does the exporter support OpenMetrics/native histograms and content negotiation with the running Prometheus?
- For CPU/memory, do dual metrics push label cardinality or scrape payload size over budget?

### Dual Instrumentation Pseudo-Code Example

```java
// Pseudo-code, not a complete Micrometer class.
void onRequestFinished(double elapsedSeconds, Route route, Status status) {
    // Two differently named instruments receive the EXACT same computed duration.
    legacyHistogram.observe(elapsedSeconds, route.template(), status.group());
    candidateHistogram.observe(elapsedSeconds, route.template(), status.group());
}
```

**Invariant:** compute elapsed duration **once** from a monotonic timer, then record the same value into both. If each Histogram starts and ends its own timer at different moments, sum/mean parity gets noisy from instrumentation overhead; document any source of divergence.

### OTel Temporality and Attribute Transformation

OTel explicit-bucket histograms can be translated into classic or NHCB histograms; OTel exponential histograms can become native histograms depending on receiver, feature flags, and version. Check cumulative vs. delta temporality, resource attribute promotion, service identity, and `target_info`. "The Collector received data" alone does not prove the Prometheus backend ingested the new sample type or that Grafana queries support it.

Official references: https://prometheus.io/docs/practices/histograms/ and https://prometheus.io/docs/guides/opentelemetry/.

## 15. Classic -> Native Histogram: A Dedicated Compatibility Plan

Native Histograms can reduce the number of float bucket series for a histogram family, but they do not guarantee **lower cardinality from dynamic labels**, do not guarantee smaller error in every case, and do not enjoy identical support across all backends.

### Four Layers to Verify

1. **Source SDK:** do the client library and exposition protocol actually emit native histogram samples? Are zero bucket, schema/resolution, and reset hints correct?
2. **Prometheus scrape/ingestion:** do the binary, version, and feature configuration ingest that sample type? Is classic converted to native custom buckets (NHCB) at ingest?
3. **Remote storage:** protocol version, receiver capabilities, type compatibility, downsampling/conversion policies?
4. **Query/rules/Grafana:** do `histogram_quantile`, `histogram_sum`, `histogram_count`, `histogram_fraction`, and range queries operate properly on histogram samples, not just floats?

### Why Quantile Comparisons Need Schema-Aware Tolerance

Classic/custom buckets use **linear interpolation**; native standard exponential buckets use a different model in non-zero buckets. Therefore, a **reasonable difference in p95** can stem from resolution/modeling rather than a latency regression. Decisions still rely on a ground-truth event fixture, count/sum parity, and SLO fractions with suitable boundaries.

### Essential Native Queries

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

```promql
sum by (service) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
```

```promql
sum by (service) (
  histogram_sum(rate(http_request_duration_seconds[5m]))
)
```

```promql
histogram_fraction(
  -Inf,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

`histogram_fraction` can **estimate** when 0.3 does not align with a boundary of the native schema. Do not claim the ≤300ms percentage is as exact as a classic bucket explicitly instrumented at 0.3s.

## 16. Gated Migration Roadmap Instead of a Fleet-Wide Big Bang

A roadmap applicable to both bucket-layout and client-library changes:

| Phase | Action | Verification Gate Before Advancing |
| --- | --- | --- |
| P0 — Inventory | List metrics, labels, SDK/Prometheus/backend versions, SLIs, alerts | Owner, acceptance criteria, baseline, and rollback defined |
| P1 — CI fixture | Run synthetic events, unit tests, schema/golden output | Count/sum/threshold/quantile error tests PASS |
| P2 — Staging dual | Record old/new on the same events without touching source dashboards | Both exposed/ingested, parity and cost within budget |
| P3 — Canary 1–5% | Enable candidate on a subset of replicas/traffic; legacy stays authoritative | Source/route coverage, zero errors, canary parity |
| P4 — Gradual rollout | Increase canary 10->25->50->100% by policy | Gates re-checked each wave; independent rollback |
| P5 — Query/alert promotion | Controlled switch of rules/dashboards to new family | New SLIs/alerts accurate, old retained as fallback |
| P6 — Shadow hold | Keep old/new coexisting for a defined observation window | No rollback triggers fired, costs acceptable |
| P7 — Retire legacy | Stop emitting old metric and remove migrated dependencies | No dashboard/rule/alert/consumer still depends on old |

Percentages and durations are **planning examples**, not Prometheus defaults. For a payment-processing service or critical alerting, you may need a longer canary and SLO owner approval.

### Separate Two Axes of Change

**Library rollout** (new binary/code) and **dashboard/query cutover** (new measurement semantics) are two distinct actions. Keeping them in separate release/change tickets or behind two feature flags makes rollback simple: queries can revert immediately to legacy without rolling back application binaries. Conversely, once the library stops emitting the old metric, a query rollback may no longer work.

### Never Auto-Advance Just Because HTTP 200 Returned

Success from a deployment controller, `up=1`, or `prometheus_config_last_reload_successful=1` is a **necessary** condition, not sufficient. Require proof: complete sources, valid metrics, old/new parity, SLO/tail alignment, alerts, cardinality, query/remote backend checks, and timeline logs.

## 17. Dual Instrumentation and Shadowing: Emit Twice, Count One Request Set

During migration, legacy and candidate are **two measurements of the same observation set**, not "two halves of traffic." Use **two different metric names** to avoid duplicate metadata/series collisions:

```text
demo_http_request_duration_seconds_bucket{le="0.3",...}
demo_http_request_duration_v2_seconds_bucket{le="0.3",...}
```

### Engineering Rules

1. Record **one computed duration** into both Histograms before the response lifecycle ends.
2. Share the same **route template/method/status** and decision on whether to record the request.
3. Keep the old Histogram serving production alerts/dashboards until candidate passes qualification.
4. Give candidate its own metric name; never override or overwrite the old Histogram family.
5. Never sum `old_bucket` and `new_bucket` together and mistake it for doubled traffic.
6. Do not attach `metric_version=GitSHA` labels to all business metrics on every rollout unless cardinality budget allows it.
7. Give canary instances distinct **process identity** so per-source comparison is possible, not only fleet aggregates.

### Cost of Dual Export

With an old classic Histogram having 3 finite buckets, each labelset has 3+1+2=**6 series**; the 4-finite-bucket candidate has **7 series**. During the dual period, the same labelsets hold **13 series** versus 6 previously—more than double the series for that histogram. This is a time-bounded trade-off to buy **comparison evidence**.

For a service with many routes, statuses, and replicas, 7 extra series per labelset can substantially increase Head/WAL/remote-write throughput. Enforce a **dual instrumentation TTL** and budget so shadow metrics do not linger indefinitely.

## 18. Designing Gates with Concrete Measurements

A change proposal can define gates like this:

| Gate | Measurement | Example PASS Criteria |
| --- | --- | --- |
| G1 — Availability | `up`, expected targets, scrape failures | 100% of expected canary endpoints reporting data |
| G2 — Count parity | `sum(rate(new_count))/sum(rate(old_count))` | 0.99–1.01 when traffic is sufficient |
| G3 — Mean parity | `mean_new - mean_old` | Absolute difference ≤25ms |
| G4 — SLO fraction parity | `good_ratio_new - good_ratio_old` at 0.3s | Absolute difference ≤0.5 percentage point |
| G5 — Quantile error | Compare old/new p95 against **golden event truth** | Candidate error within approved bound |
| G6 — Tail | `+Inf`, p99, highest finite bound, native schema | No unexpected out-of-range mass |
| G7 — Cost | TSDB Head series, created rate, scrape bytes, CPU/RSS | Within dual-period budget |
| G8 — Operational continuity | Alerts, recording rules, Grafana, remote backend | No no-data, duplicate alerts, or silent loss |

**Thresholds such as 1%, 25ms, and 0.5pp are illustrative.** When two Histograms receive the same event once with the same duration, count/sum drift in a deterministic fixture should be essentially zero; loosen tolerances for asynchronous scraping only with documented measurement justification.

### Failed Gates Must Trigger Actions

A useful change plan states clearly:

```text
G1 fail  -> hold rollout; fix discovery/scrape/ingest
G2 fail  -> hold; check missed or double-called observe()
G3 fail  -> hold; check units/timer boundaries/truncation
G4 fail  -> hold; check SLO bucket and route population
G5 fail  -> review buckets/resolution/model; do not assume performance regression
G7 fail  -> shrink candidate scope / roll back dual instrumentation
G8 fail  -> restore old queries/rules, verify end-to-end
```

**Gates are not a permanent green badge:** each wave brings a new source inventory and time window; after a rollback, verify that queries/alerts returned to the active family with uninterrupted data.

## 19. PromQL Comparison Normalized by Service

The expressions below assume classic Histograms **dual-exported on the same requests** with identical `service` labels.

### A. Raw Observation Throughput

```promql
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
```

### B. Observation-Count Ratio

```promql
sum by (service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

### C. Mean Absolute Delta in Seconds

```promql
(
  sum by (service) (
    rate(demo_http_request_duration_v2_seconds_sum[5m])
  )
  /
  sum by (service) (
    rate(demo_http_request_duration_v2_seconds_count[5m])
  )
)
-
(
  sum by (service) (
    rate(demo_http_request_duration_seconds_sum[5m])
  )
  /
  sum by (service) (
    rate(demo_http_request_duration_seconds_count[5m])
  )
)
```

### D. SLO Good-Ratio Delta

```promql
(
  sum by (service) (
    rate(demo_http_request_duration_v2_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(demo_http_request_duration_v2_seconds_count[5m])
  )
)
-
(
  sum by (service) (
    rate(demo_http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(demo_http_request_duration_seconds_count[5m])
  )
)
```

### E. Estimated p95 Delta (Not a Performance Delta)

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_v2_seconds_bucket[5m])
  )
)
-
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

In the fixture, expect around `-0.141279s`. A negative delta **does not prove the service got faster** when buckets differ. Check against the 0.8s golden truth and count/sum/threshold parity to tell them apart.

### F. When Labels Differ, Normalize Scope First

If old uses `uri` and new uses `http_route`, `sum by(service)` can catch gross population mismatches while **masking per-route bugs**. Before promotion, check parity per route and per status after mapping semantics; if a one-to-one map is impossible, mark the migration as a **breaking measurement change** and do not enforce automated `parity=1` on non-equivalent dimensions.

## 20. Recording and Alerting Rules for the Dual Period

In production, a recording rule group can track both old and new measurements before cutover:

```yaml
groups:
  - name: histogram-migration-parity
    interval: 30s
    rules:
      - record: service:migration_count_ratio:5m
        expr: |
          sum by (service) (
            rate(demo_http_request_duration_v2_seconds_count[5m])
          )
          /
          sum by (service) (
            rate(demo_http_request_duration_seconds_count[5m])
          )

      - record: service:migration_mean_delta_seconds:5m
        expr: |
          (
            sum by (service) (
              rate(demo_http_request_duration_v2_seconds_sum[5m])
            )
            /
            sum by (service) (
              rate(demo_http_request_duration_v2_seconds_count[5m])
            )
          )
          -
          (
            sum by (service) (
              rate(demo_http_request_duration_seconds_sum[5m])
            )
            /
            sum by (service) (
              rate(demo_http_request_duration_seconds_count[5m])
            )
          )

      - record: service:migration_p95_legacy_seconds:5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(demo_http_request_duration_seconds_bucket[5m])
            )
          )

      - record: service:migration_p95_candidate_seconds:5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(demo_http_request_duration_v2_seconds_bucket[5m])
            )
          )

      - record: service:migration_good_ratio_legacy:5m
        expr: |
          sum by (service) (
            rate(demo_http_request_duration_seconds_bucket{le="0.3"}[5m])
          )
          /
          sum by (service) (
            rate(demo_http_request_duration_seconds_count[5m])
          )

      - record: service:migration_good_ratio_candidate:5m
        expr: |
          sum by (service) (
            rate(demo_http_request_duration_v2_seconds_bucket{le="0.3"}[5m])
          )
          /
          sum by (service) (
            rate(demo_http_request_duration_v2_seconds_count[5m])
          )

      - alert: HistogramMigrationCountMismatch
        expr: abs(service:migration_count_ratio:5m - 1) > 0.01
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Histogram observation count mismatch for {{ $labels.service }}"

      - alert: HistogramMigrationMeanMismatch
        expr: abs(service:migration_mean_delta_seconds:5m) > 0.025
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Histogram mean delta exceeded tolerance for {{ $labels.service }}"
```

**Limitations:** example alerts require a minimum traffic floor, source coverage checks, and a default no-data policy before production use. When both `_count` series are empty, a ratio expression **does not fire automatically**; never interpret that as PASS. Tolerances here are lab assumptions. Recording rule names use colons following the standard derived-series naming convention.

### Another Essential Alert

If the rollout runs on only a subset of instances, build **per-instance parity on the canary cohort** or against an external inventory. A `sum by(service)` rule can hide a bug on instance A behind surplus observations on instance B. Release gates must inspect both **fleet-wide** and **per-instance** views.

## 21. Dashboard and Alert Continuity When Changing Measurement Definitions

A migration dashboard should show panels on the **same timeframe**:

| Panel | Old | Candidate | Meaning |
| --- | --- | --- | --- |
| Observations/s | `rate(old_count)` | `rate(new_count)` | Event parity |
| Duration sum/s | `rate(old_sum)` | `rate(new_sum)` | Unit/timer parity |
| Mean | Sum / Count | Sum / Count | Prevents p95 from masking differences |
| SLO good ratio | `le=0.3` / Count | `le=0.3` / Count | Contract threshold |
| p50/p95/p99 | `histogram_quantile` old buckets | Candidate buckets/native | Observe model error |
| Source coverage | expected instances / `up` | expected candidates | Block partial fleet |
| Cost | TSDB series/WAL/CPU/RSS | Incremental shadow costs | Prevent overdue dual instrumentation |
| Alerts | Old rules active | Candidate rules shadow | Validate both before cutover |

### Marking the Transition Point

When candidate p95 estimates ≈818ms vs. legacy ≈959ms with unchanged events, add a **deployment annotation**: "Metric quantile model changed; historical p95 not directly comparable." Do not connect the two series as one continuous line implying a performance improvement once the estimator or bucket schema changed.

### Two-Step Alert Cutover

1. Keep the **old alert authoritative**, running the candidate rule in shadow/preview only (without paging on-call).
2. Once parity, canary, and threshold tests pass, promote the **authoritative rule** to candidate and verify Alertmanager routing/deduplication. Retain fallback to the old rule throughout the rollback window.

Avoid firing both old and new alerts with identical labels/routing if that would **double-page** for one incident. Also do not delete the old metric immediately after cutover while dashboards, consumers, or long-window rules still depend on it.

## 22. Hands-On Lab: Two Replicas, Two Histograms, One Cutover Point

The lab uses Docker Compose with:

- **`demo-a`** generates 100 observations every 5 seconds: 95 fast at 0.08s, 5 slow at 0.80s.
- **`demo-b`** generates 900 observations every 5 seconds: 45 fast at 0.08s, 855 slow at 0.80s.
- Each exporter emits **the same observations into two Histogram families**: legacy (coarse) and candidate (fine).
- **Prometheus** scrapes both exporters, scrapes itself, and evaluates recording/alerting rules.
- **`CANDIDATE_DROP_SLOW`** is a flag simulating a **new SDK instrumentation bug**. Default `false`; when enabled on B only, candidate drops the 855 slow observations per burst. Old metrics stay unchanged, and the gate must fail before promotion.

```mermaid
flowchart LR
  A["Exporter A\n100 events/burst"] --> P["Prometheus"]
  B["Exporter B\n900 events/burst"] --> P
  A --> OLD["Legacy Histogram"]
  A --> NEW["Candidate Histogram"]
  B --> OLD
  B --> NEW
  OLD --> P
  NEW --> P
  P --> RULES["Parity rules & alerts"]
  RULES --> GATE{"Count / mean / SLO parity?"}
  GATE -->|"PASS"| PROMOTE["Candidate promotion"]
  GATE -->|"FAIL"| ROLLBACK["Hold / rollback"]
```

**The logical diagram** shows two families; in Compose, **each exporter exposes a single `/metrics` endpoint** containing both old and new metrics. The commands below are instructions for learners to run in an isolated lab; **they are not outputs executed by a worker**.

### Expected Results by Phase

| State | Candidate count / old count | Mean candidate - old | Candidate p95 |
| --- | ---: | ---: | ---: |
| Valid parity, all events recorded | ≈1.000 | ≈0s | ≈0.818s |
| Candidate B intentionally drops 855 slow events | ≈0.145 | ≈-0.594s | ≈0.098s |
| Candidate B restored | ≈1.000 | ≈0s | ≈0.818s |

The failure case demonstrates how **candidate p95 looks "dramatically improved" while actually losing 85.5% of fleet observations**. The count parity gate blocks the migration.

## 23. Creating Directories and Defining Lab Files

Your workstation needs Docker Engine/Desktop, Docker Compose V2, `curl`, and a terminal (Windows PowerShell may require adjusting Bash commands).

```bash
mkdir -p prometheus-histogram-migration-lab/app
mkdir -p prometheus-histogram-migration-lab/config
cd prometheus-histogram-migration-lab
```

Layout:

```text
prometheus-histogram-migration-lab/
├── compose.yaml
├── app/
│   └── exporter.py
└── config/
    ├── prometheus.yml
    ├── rules.yml
    └── migration.test.yml
```

### Lab Images and Security

| Image | Purpose | Limits |
| --- | --- | --- |
| `python:3.12-alpine` | Synthetic exporters using Python stdlib | No real customer requests |
| `prom/prometheus:v3.5.0` | Prometheus server + promtool | Pinned tag; production should pin digest |

Prometheus host port `127.0.0.1:9090` is strictly local; exporters publish no host ports. There is no Remote Write, Alertmanager receiver, admin API, or credentials. Do not reuse TSDB volumes from other labs or production.

### Contract for Synthetic Observations

```text
METRIC_LEGACY = demo_http_request_duration_seconds
METRIC_NEW    = demo_http_request_duration_v2_seconds
COMMON_LABELS = service, replica
UNIT          = seconds
PERIOD        = 5 seconds / burst
LEGACY_BUCKETS   = 0.1, 0.3, 1.0, +Inf
CANDIDATE_BUCKETS= 0.1, 0.3, 0.85, 1.0, +Inf
EXPECTED_FLEET_COUNT_PER_BURST = 1000
EXPECTED_FLEET_SUM_PER_BURST   = 699.2 seconds
EXPECTED_GOOD_COUNT_LE_0_3     = 140
```

The synthetic exporter does not receive real HTTP traffic to generate events; it models **cumulative snapshots** from uptime for easy manual calculation. Real production instrumentation must guarantee each event is recorded exactly once without relying on rounded 5s intervals.

## 24. Python Exporter: Dual Histogram on the Same Source with a Regression Flag

Create `app/exporter.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

REPLICA = os.getenv("REPLICA", "a")
PROFILES = {
    "a": (95, 5),     # 100 observations / burst
    "b": (45, 855),   # 900 observations / burst
}
if REPLICA not in PROFILES:
    raise ValueError("REPLICA must be 'a' or 'b'")

FAST, SLOW = PROFILES[REPLICA]
BUG_DROP_SLOW = (
    os.getenv("CANDIDATE_DROP_SLOW", "false").lower() == "true"
)
START = monotonic()
BURST_SECONDS = 5.0
FAST_SECONDS = 0.08
SLOW_SECONDS = 0.80
SERVICE = "checkout"

# Boundaries as strings for stable le labels.
LEGACY_BOUNDS = ("0.1", "0.3", "1.0")
CANDIDATE_BOUNDS = ("0.1", "0.3", "0.85", "1.0")
LEGACY_NAME = "demo_http_request_duration_seconds"
CANDIDATE_NAME = "demo_http_request_duration_v2_seconds"


def histogram_lines(name, bounds, bursts, n_fast, n_slow):
    labels = f'service="{SERVICE}",replica="{REPLICA}"'
    count_per_burst = n_fast + n_slow
    sum_per_burst = n_fast * FAST_SECONDS + n_slow * SLOW_SECONDS
    lines = [
        f"# HELP {name} Synthetic request durations in seconds.",
        f"# TYPE {name} histogram",
    ]

    for bound in bounds:
        limit = float(bound)
        events_within = (
            (n_fast if FAST_SECONDS <= limit else 0)
            + (n_slow if SLOW_SECONDS <= limit else 0)
        )
        lines.append(
            f'{name}_bucket{{{labels},le="{bound}"}} '
            f"{bursts * events_within}"
        )

    lines.append(
        f'{name}_bucket{{{labels},le="+Inf"}} '
        f"{bursts * count_per_burst}"
    )
    lines.append(f"{name}_sum{{{labels}}} {bursts * sum_per_burst:.6f}")
    lines.append(f"{name}_count{{{labels}}} {bursts * count_per_burst}")
    return lines


def generate_metrics():
    bursts = max(0, int((monotonic() - START) // BURST_SECONDS))
    lines = histogram_lines(
        LEGACY_NAME, LEGACY_BOUNDS, bursts, FAST, SLOW,
    )

    candidate_slow = 0 if BUG_DROP_SLOW else SLOW
    lines.extend(
        histogram_lines(
            CANDIDATE_NAME,
            CANDIDATE_BOUNDS,
            bursts,
            FAST,
            candidate_slow,
        )
    )

    # This is a Gauge describing expected workload, not a business Counter.
    labels = f'service="{SERVICE}",replica="{REPLICA}"'
    lines.extend([
        "# HELP demo_migration_expected_per_burst Expected observations.",
        "# TYPE demo_migration_expected_per_burst gauge",
        f"demo_migration_expected_per_burst{{{labels}}} {FAST + SLOW}",
    ])
    return ("\n".join(lines) + "\n").encode("utf-8")


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        body = generate_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), MetricsHandler).serve_forever()
```

### Why the Bug Flag Affects Only the Candidate

With `CANDIDATE_DROP_SLOW=true` on replica B:

- Legacy B still records `45 fast + 855 slow = 900` observations/burst.
- Candidate B records only `45 fast`, dropping 855 slow.
- Legacy and candidate A both record all 100.
- Total candidate count becomes 145, while old count stays 1,000.
- Candidate total duration per burst becomes `11.6 + 3.6 = 15.2s`, while old remains 699.2s.

This is an **intentional instrumentation bug in synthetic data** that neither slows down nor drops real requests. Through it, the count, sum, mean, and SLO gates catch the fault even when a candidate p95 chart looks better.

### Do Not Infer Exact Numbers from the First Few Seconds

Each process computes bursts from its own monotonic uptime. Exporters A and B start slightly apart and Prometheus scrapes have jitter; `rate(...[5m])` also extrapolates, so live results will **converge toward** golden values over a full window rather than matching every decimal digit immediately. The `promtool` unit fixture provides deterministic verification.

## 25. Configuring Prometheus to Scrape Both Sources and Load Rules

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 30s
  external_labels:
    cluster: histogram-migration-lab

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-migration
    scrape_interval: 5s
    scrape_timeout: 3s
    static_configs:
      - targets:
          - demo-a:8000
          - demo-b:8000
```

`external_labels.cluster` supports remote/federation identity; in local TSDB, it is not automatically attached to every queried raw instant series, so the lab rules group by `service` rather than assuming `cluster` is injected onto every sample.

### Checking Target Coverage

```promql
up{job="demo-migration"}
```

Expect both `instance="demo-a:8000"` and `"demo-b:8000"` to equal 1 after startup. A p95 query returning a single scalar does not prove both sources are still present; maintain expected inventory (exactly 2 targets in this lab).

### Changes Never to Make Silently

Never use `metric_relabel_configs` to drop `le="+Inf"`, `_sum`, or `_count` from only one metric family. Never drop `replica`/`instance` such that source counters collide. Never enable remote receiver or admin APIs for this lab.

## 26. Docker Compose with One-Variable Negative Testing

Create `compose.yaml`:

```yaml
services:
  demo-a:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      REPLICA: a
      CANDIDATE_DROP_SLOW: "false"
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  demo-b:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      REPLICA: b
      CANDIDATE_DROP_SLOW: "false"
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-a
      - demo-b

volumes:
  prometheus-data:
```

### Important Details

- `prometheus-data` belongs strictly to this lab's Compose project, never attached to a production volume.
- `./config:/etc/prometheus:ro` holds both `rules.yml` and `migration.test.yml` so `promtool` runs inside the image while Prometheus loads only `rule_files: /etc/prometheus/rules.yml`.
- Exporters define no host `ports`, avoiding extra exposed HTTP endpoints.
- `depends_on` does not guarantee exporters are ready before the first scrape; brief transient `up=0` values may appear.
- `--web.enable-lifecycle` and admin APIs are left disabled; changing environment variables on `demo-b` requires recreating the container via Compose, not reloading Prometheus configuration.
- Changing `CANDIDATE_DROP_SLOW` **in the lab** requires recreating the container so the Python process picks up the new value.

## 27. Preflight: Finalizing Rules, Validating, and Starting the Lab

Create `config/rules.yml` using the **full `groups: ...` YAML from Section 20**, not isolated PromQL snippets. This file defines six recording rules and two alerts:

```text
service:migration_count_ratio:5m
service:migration_mean_delta_seconds:5m
service:migration_p95_legacy_seconds:5m
service:migration_p95_candidate_seconds:5m
service:migration_good_ratio_legacy:5m
service:migration_good_ratio_candidate:5m
HistogramMigrationCountMismatch
HistogramMigrationMeanMismatch
```

### Validate Configuration Using the Same Prometheus Image

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules.yml
```

If any step fails, do **not** run the lab, push to production, or edit expected values to force a pass. `docker compose config` validates Compose syntax, while `promtool` checks Prometheus config/rules; neither replaces runtime semantic tests.

### Start

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=70 prometheus
docker compose logs --tail=40 demo-a
docker compose logs --tail=40 demo-b
```

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

**Never confuse readiness with parity.** Prometheus can be ready while `demo-a` or `demo-b` is DOWN, the candidate Histogram is dropped by relabeling, or recording rules have no output yet due to insufficient samples.

### Inspect Raw Exposition via a Container

```bash
docker compose exec demo-a python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

Confirm both legacy and candidate `_bucket`, `_sum`, and `_count`, along with labels `service="checkout",replica="a"` and `le="+Inf"`. In production, never dump raw label values containing PII or secrets into CI logs.

## 28. Baseline Experiment: Building the Parity Table Before Changing Anything

Once enough scrape samples fill the `[5m]` window and rules have evaluated, query:

```promql
service:migration_count_ratio:5m
```

```promql
service:migration_mean_delta_seconds:5m
```

```promql
service:migration_p95_legacy_seconds:5m
```

```promql
service:migration_p95_candidate_seconds:5m
```

```promql
service:migration_good_ratio_legacy:5m
```

```promql
service:migration_good_ratio_candidate:5m
```

### Lab Golden Expectations

| Rule | Expectation after warm-up |
| --- | ---: |
| Count ratio new/old | Close to **1** |
| Mean delta candidate-legacy | Close to **0s** |
| Legacy p95 estimate | Close to **0.959302s** |
| Candidate p95 estimate | Close to **0.818023s** |
| Legacy good ratio at ≤0.3s | Close to **0.14** |
| Candidate good ratio at ≤0.3s | Close to **0.14** |

### Check Per-Instance Before Trusting Aggregates

```promql
sum by (instance, service) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
/
sum by (instance, service) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

Expect a ratio near 1 for both `demo-a` and `demo-b`. If an instance lacks candidate metrics, the per-instance query may **omit that row** rather than returning 0. Cross-check against expected inventory `up{job="demo-migration"}` and the `_count` series in both families.

### Testing the SLO Boundary Is Exact Compared to p95 Parity

In the fixture, the p95 estimates **differ intentionally**, while the good-ratio at the `0.3s` boundary stays constant. This proves **you should never set a gate requiring "old p95 must equal new p95"** for a bucket layout migration. The right gate is: count/sum/good-ratio parity **and** candidate p95 within a pre-defined error bound against the event fixture.

## 29. Negative Test: Making Candidate Look "Artificially Fast" by Dropping Slow Observations

**Compose lab only.** In `compose.yaml`, under service `demo-b`, change:

```diff
  demo-b:
    environment:
      REPLICA: b
-     CANDIDATE_DROP_SLOW: "false"
+     CANDIDATE_DROP_SLOW: "true"
```

Apply only to `demo-b`:

```bash
docker compose up -d --force-recreate demo-b
docker compose ps
```

Recreating triggers a **counter reset** in both legacy and candidate for B. For the first few minutes, `rate(...[5m])` mixes pre-reset and post-reset samples; wait for fresh scrapes and a clean window to inspect steady state.

### Expected Outcome After Warm-Up

Legacy A+B still emits 1,000 observations/burst; candidate emits only:

\[
100 + 45 = 145\ \text{observations/burst}.
\]

Therefore:

\[
\text{count ratio}_{new/old}=145/1000=0.145.
\]

Candidate mean:

\[
\overline{x}_{new}=\frac{11.6 + 45\cdot0.08}{145}
=15.2/145\approx0.104828\mathrm{s}.
\]

Mean delta:

\[
0.104828-0.6992\approx-0.594372\,\mathrm{s}.
\]

New SLO good-ratio:

\[
140/145 \approx 0.965517=96.55\%,
\]

whereas legacy stays at 14%. The candidate p95 estimate drops **dramatically**, to around 0.098s because the 95th percentile rank falls inside the lowest bucket (only 5 slow requests remain on A).

### Conditions That Must FAIL

- `HistogramMigrationCountMismatch` must evaluate **true** with ratio 0.145, firing after `for: 2m`.
- `HistogramMigrationMeanMismatch` must evaluate **true** with delta ≈-0.594s.
- `service:migration_good_ratio_candidate:5m` diverges sharply from legacy, even though candidate p95 looks great.
- B's per-instance ratio is about `45/900=0.05`, while A stays ≈1.
- **Do not cut over production SLO alerts to candidate** in this state.

### Why This Is a Strong Negative Test

If a dashboard only checks whether "candidate p95 is lower than old p95," it will **reward a buggy SDK** for dropping slow observations. Count/mean/threshold parity and per-instance coverage catch the defect before on-call sees a false healthy SLO.

## 30. Restore and Rollback: Keep Old Authoritative Until Gates Are Green

Restore `demo-b` to:

```yaml
environment:
  REPLICA: b
  CANDIDATE_DROP_SLOW: "false"
```

Then run:

```bash
docker compose up -d --force-recreate demo-b
docker compose ps
```

Once counter windows stabilize, verify:

```promql
service:migration_count_ratio:5m
```

```promql
service:migration_mean_delta_seconds:5m
```

```promql
up{job="demo-migration"}
```

Count ratio must return close to 1, mean delta close to 0, and both targets UP. Never treat an alert returning to inactive as full proof: confirm **sufficient candidate series emissions, SLO good-ratio, per-instance parity, and release state**.

### Practical Rollback Procedure

1. **Hold further rollout**; record instance/version/build flags, the issue, and the time window.
2. **Keep old metrics/rules authoritative** while they remain the trusted source.
3. If the candidate SDK causes resource or functional issues, roll back the canary binary or feature flag; if only the new queries are wrong, roll back recording/alerting/dashboard rules first.
4. Re-validate `promtool`, active config/alerts, source coverage, and PromQL parity.
5. Confirm old alert routing still works without duplicate paging or no-data blind spots.
6. Archive golden fixtures, failed gate evidence, and the incident in the change record.
7. Retry only after a fix, regression tests, and owner review; never auto-advance rollout waves.

### Two Things That Are Not Rollbacks

**Never delete TSDB/WAL** to erase candidate series; historical data remains valuable for audit and investigation. **Never replace the old p95 threshold with a convenient number** just to mask interpolation error without an approved SLO policy change.

## 31. `promtool test rules`: Positive Fixture with Exact Observations

Live Compose has scrape jitter, so rules check against tolerances. To build a deterministic gate, `promtool test rules` evaluates 1-minute counter sequences without needing live exporters.

### File Setup Instructions

Create `config/migration.test.yml` referencing the **`rules.yml` file from Section 20**. The test file has two groups: positive (all observations present) and negative (candidate B drops slow events).

In the positive group, `'0+95x10'` means 11 samples starting at 0 and incrementing by 95 every minute from 0m to 10m. At `eval_time: 10m`, `rate[5m]` has sufficient input samples. Counter sample values omit `job` labels because `sum by(service)` in the rules does not depend on `job`; in production, filter strictly by job/tenant to avoid mixing unrelated metrics.

```yaml
rule_files:
  - /etc/prometheus/rules.yml

evaluation_interval: 1m

tests:
  - name: positive-dual-export-parity
    interval: 1m
    input_series:
      # Legacy A: 95 fast, 5 slow, total 100
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"}'
        values: '0+95x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"}'
        values: '0+95x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="a",le="1.0"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_seconds_sum{service="checkout",instance="a"}'
        values: '0+11.6x10'

      # Legacy B: 45 fast, 855 slow, total 900
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="b",le="0.1"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="b",le="0.3"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="b",le="1.0"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_seconds_count{service="checkout",instance="b"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_seconds_sum{service="checkout",instance="b"}'
        values: '0+687.6x10'

      # Candidate A, adds bound 0.85, still 100 events
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="0.1"}'
        values: '0+95x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="0.3"}'
        values: '0+95x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="0.85"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="1.0"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_sum{service="checkout",instance="a"}'
        values: '0+11.6x10'

      # Candidate B, adds bound 0.85, still 900 events
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="0.1"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="0.3"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="0.85"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="1.0"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_v2_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_v2_seconds_count{service="checkout",instance="b"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_v2_seconds_sum{service="checkout",instance="b"}'
        values: '0+687.6x10'

    promql_expr_test:
      - expr: 'service:migration_count_ratio:5m'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 1

      - expr: 'round(1000 * service:migration_mean_delta_seconds:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 0

      - expr: 'round(1000 * service:migration_p95_legacy_seconds:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 959

      - expr: 'round(1000 * service:migration_p95_candidate_seconds:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 818

      - expr: 'round(100 * service:migration_good_ratio_legacy:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 14

      - expr: 'round(100 * service:migration_good_ratio_candidate:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 14

    alert_rule_test:
      - eval_time: 10m
        alertname: HistogramMigrationCountMismatch
        exp_alerts: []
      - eval_time: 10m
        alertname: HistogramMigrationMeanMismatch
        exp_alerts: []
```

### Why Assert Integer Milliseconds?

`rate` and `histogram_quantile` use floating-point arithmetic; asserting dozens of decimal places can trip on implementation rounding. `round(1000*p95)` captures what matters: **959ms and 818ms**, while `round(100*good_ratio)` confirms **14%**. In production, use numeric tolerances defined by SLO/canary policy rather than relying solely on `round`.

## 32. `promtool` Negative Fixture: Missing 855 Slow Observations on B

**Append the second test group under `tests:`** in `config/migration.test.yml` (at the same indentation level as `positive-dual-export-parity`). Do not start a second YAML document and do not declare `rule_files` twice.

```yaml
  - name: negative-candidate-drops-slow-observations
    interval: 1m
    input_series:
      # Legacy A and B still have all observations.
      - series: 'demo_http_request_duration_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_seconds_sum{service="checkout",instance="a"}'
        values: '0+11.6x10'
      - series: 'demo_http_request_duration_seconds_count{service="checkout",instance="b"}'
        values: '0+900x10'
      - series: 'demo_http_request_duration_seconds_sum{service="checkout",instance="b"}'
        values: '0+687.6x10'

      # Candidate A has all 100; candidate B keeps only 45 fast.
      - series: 'demo_http_request_duration_v2_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'
      - series: 'demo_http_request_duration_v2_seconds_sum{service="checkout",instance="a"}'
        values: '0+11.6x10'
      - series: 'demo_http_request_duration_v2_seconds_count{service="checkout",instance="b"}'
        values: '0+45x10'
      - series: 'demo_http_request_duration_v2_seconds_sum{service="checkout",instance="b"}'
        values: '0+3.6x10'

    promql_expr_test:
      - expr: 'round(1000 * service:migration_count_ratio:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 145

      - expr: 'round(1000 * service:migration_mean_delta_seconds:5m)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: -594

    alert_rule_test:
      - eval_time: 10m
        alertname: HistogramMigrationCountMismatch
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
            exp_annotations:
              summary: "Histogram observation count mismatch for checkout"

      - eval_time: 10m
        alertname: HistogramMigrationMeanMismatch
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
            exp_annotations:
              summary: "Histogram mean delta exceeded tolerance for checkout"
```

### Intentional Scope of the Negative Fixture

The negative group declares only `_count`/`_sum` because it verifies count/mean parity and alerts; do not expect p95 recording rules to produce output here since no bucket series are supplied. **Never cite an empty p95 as evidence that an SDK is buggy**; positive expected values on count/mean are what make the test meaningful.

### Running Tests with `promtool` in the Same Image

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/migration.test.yml
```

If it passes, it proves **the rules match the specified fixtures** in the test engine; it does not by itself prove the production SDK, Collector, or remote write path. If it fails, investigate actual vs. expected, syntax/version mismatches, group evaluation order, labels, time windows, and interpolation—**never tweak expected values to hide a regression**.

Reference: https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/

## 33. Production Canary: Comparison Criteria and Coverage Before Each Wave

In the lab, both A and B dual-export to achieve fleet-wide parity. In production, migrations usually enable the candidate on **a subset of canary replicas**, so **G1 coverage** must be checked against the actual set of sources emitting the candidate.

### The Right Canary Model

Suppose a service runs 20 replicas and only 2 canary replicas dual-export. Then:

- **Old** has data from 20 replicas.
- **Candidate** has data from 2 replicas.
- The global candidate/old ratio approximates the canary's traffic share, **not** 1.
- Looking only at the global ratio triggers a false failure because scopes differ.

**Proper check:** isolate the instance identity of the 2 canaries and compare old/new **on those exact two instances**. You can expose an inventory metric `migration_canary_target_info{service,instance}=1` from a trusted deployment controller, or pass the canary instance list into a release-synchronized allowlist selector.

Example when `rollout_group="canary"` exists on both legacy and candidate metrics on canary pods:

```promql
sum by (service) (
  rate(
    demo_http_request_duration_v2_seconds_count{
      rollout_group="canary"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    demo_http_request_duration_seconds_count{
      rollout_group="canary"
    }[5m]
  )
)
```

**Use this only when `rollout_group` is consistently attached to both families.** If old lacks that label, the old selector returns empty—never treat that as parity. If canary instances rotate over time, manage label churn and stale series within the window.

### Per-Instance Gate Prevents "Canceling Errors"

```promql
sum by (service, instance) (
  rate(demo_http_request_duration_v2_seconds_count[5m])
)
/
sum by (service, instance) (
  rate(demo_http_request_duration_seconds_count[5m])
)
```

If instance B's candidate under-counts while instance A's candidate over-counts, the fleet aggregate can hover near 1 even when **both** are broken. Always inspect the distribution of per-instance ratios and counts of invalid/missing sources, not only a single `sum by(service)` number.

### When A and B Actually Receive Different Traffic

If the new library version runs on canary pods **without dual-export**, you lack a same-population parity guarantee. Use **request cohorts**, route/status stratification, traffic allocation logs, confidence intervals, and independent source verification. With low canary traffic, p99 may lack enough observations for a reliable estimate; extend the measurement window or run controlled load—do not combine quantiles from two populations.

## 34. Cutting Over Queries/Alerts and Retiring the Old Metric at the Right Time

Promotion should be a separate, easily reversible change—not a single commit that also deletes old metrics.

### Stage A — Shadow Dashboard

Keep the existing production dashboard as the authoritative reference; add candidate panels clearly labeled `shadow_p95_candidate`, old/new count ratio, mean delta, SLO ratio delta, and expected canary instances. Document explicitly that **candidate p95 can differ due to bucket resolution**.

### Stage B — Shadow Alerts

Evaluate candidate rules without paging. Compare Pending/Firing states against old rules over identical evaluation windows; if candidate alerts differ due to SLO thresholds or bucket layout, investigate using fixtures. Avoid sending duplicate alerts for one incident or silencing the candidate in a way that hides missing monitoring coverage.

### Stage C — Promote the Authoritative Source

Once gates PASS and owners approve:

1. Switch canonical recording rules to the candidate expression, keeping **clear output names/units** and recording the change revision.
2. Switch alerting rules and page routing to candidate, verifying Alertmanager receivers/deduplication and absence checks.
3. Update Grafana datasources/panels, variables, Explore queries, reports, and downstream consumers.
4. Place a deployment annotation on dashboards: **measurement implementation changed**.
5. Keep fallback old queries throughout the rollback window and monitor the cost impact of dual instrumentation.

### Stage D — Retire Old Producers and Consumers

Only after zero downstream dependencies remain, stop emitting the old metric in applications/SDKs. Even after emission stops, old series remain in TSDB blocks up to retention; never try to backfill or merge them as candidate data. If historical SLO comparisons are needed, use the dual-run overlap period to mark the discontinuity and display **two separate series**, never joining them as one continuous estimator.

### Recording Rule Naming Principle

A derived metric `service:request_duration:p95_seconds` may keep its name when the underlying estimator changes **if the semantic contract stays clear** and change records/dashboards note the method change. However, when historical p95 estimates are not directly comparable, consider a versioned derived metric during transition and deprecate the old one properly instead of silently changing the formula while treating historical charts as apples-to-apples.

## 35. Failures Beyond Bucket Layout: SDK, OpenTelemetry, and Backends

During a library migration, check at least these failure modes:

| Symptom | Possible Cause | Evidence to Collect |
| --- | --- | --- |
| Count ratio ≈2 | Middleware instruments twice, duplicate scrape targets | Raw `/metrics`, target inventory |
| Count ratio <<1 | Candidate drops exceptions/timeouts, narrower recording scope | Source code, per-instance counts |
| Count ratio 1, mean delta x1000 | Units ms vs. seconds | Metric HELP/name, raw sum |
| P95 differs while count/sum/good ratio match | Bucket interpolation/resolution | Boundary sets, golden truth |
| P95 differs sharply and good ratio differs | Population/filter/SLO bucket mismatch | Raw events, route/status contract |
| One Pod missing candidate | Canary not deployed, SDK flag off, relabel drop | `/targets`, `/series`, release events |
| Both old/new absent after upgrade | Scrape/protobuf/OpenMetrics negotiation failure | Scrape logs, content types, `up` |
| Native samples lost in remote backend | Backend/protocol/native support mismatch | Backend ingest errors, query type |
| Candidate metrics duplicate labels | Cardinality/labelmap, naming collision | TSDB status top labels, scrape errors |
| Historical p95 step-change at promotion | Measurement changed, not latency | Deployment annotation, dual-run truth |
| Series created rate surges | Dynamic labels or more buckets | `scrape_series_added`, TSDB Head |
| Alert absent while dashboard p95 exists | Rules reference old name/label, wrong group/`for` | `/api/v1/rules`, `/api/v1/alerts` |

### Native Schema and Remote-Write Corner Cases

- A native histogram can have its schema resolution reduced to fit storage/backend limits; p95 need not be bitwise identical between source and long-term queries.
- Mixed float and native samples in one time series or range can trigger warnings or omitted results depending on the function and Prometheus version. Read API warnings/info rather than treating an empty vector as 0ms.
- When classic histograms are ingested as **native custom-bucket histograms** in a backend, the `le` label may no longer exist as float series. Do not keep `sum by(le)(rate(..._bucket))` and blame the data.
- With OTel delta temporality, Collector conversions, stateful aggregators, or restarts can alter counter-like histogram semantics, introducing resets or overcounts. Run golden tests end-to-end across the pipeline.
- `histogram_fraction` estimates when the threshold misses bucket boundaries; preserve exact SLO count contracts with the right schema.
- Never send both classic and native representations of **the same observations** into one downstream aggregator and count them as two independent traffic streams.

### When Candidate Exists on Only Part of the Population

A range query can span mixed old/new labelsets or metric types within a deployment wave, so a syntactically valid p95 can cover only a **subset of sources**. Source coverage, expected replica inventory, and per-route counts must act as separate gating signals.

## 36. Cost of Changing Histograms: Cardinality, Payload, Queries, and TSDB

A classic Histogram with `B` finite buckets typically generates **B+3 series per label combination**: `B` finite bucket series, one `+Inf`, one `_sum`, and one `_count`.

In the lab:

| Family | Finite buckets | +Inf | Sum/Count | Series/labelset |
| --- | ---: | ---: | ---: | ---: |
| Legacy | 3 | 1 | 2 | **6** |
| Candidate | 4 | 1 | 2 | **7** |
| Dual total | 7 | 2 | 4 | **13** |

With 200 replicas × 20 route templates × 5 status classes = 20,000 labelsets:

\[
\text{Legacy}=20{,}000\times6=120{,}000\ \text{series}.
\]

\[
\text{Candidate}=20{,}000\times7=140{,}000\ \text{series}.
\]

\[
\text{Dual}=260{,}000\ \text{series for the same logical family}.
\]

Adding a `user_id` or raw URL label to every bucket multiplies series by the number of distinct IDs; that is an **instrumentation anti-pattern**, not something switching to native histograms can cure by itself.

### Cost Gate Dashboard

Monitor:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
scrape_samples_scraped{job="demo-migration"}
```

```promql
scrape_samples_post_metric_relabeling{job="demo-migration"}
```

along with CPU/RSS/cgroup memory, WAL, remote-write throughput, and query duration. `prometheus_tsdb_head_series` is **Prometheus's total series count**, not just the candidate Histogram. To isolate migration growth, check TSDB Status top metric families, per-source sample counts, and rollout timestamps.

### Native Is Not Free

Native histograms can reduce **the count of classic float bucket series**, yet each histogram sample still encodes buckets and schema metadata with its own serialization, backend, and query characteristics. Measure actual memory, WAL, storage, and query overhead in a real deployment instead of assuming a universal "native is always N× lighter" rule.

### Ongoing Cost of Dual Instrumentation

An open-ended dual-run keeps both old and new series alive, inflating scrape payloads and TSDB footprint. The change record must specify the **shadow expiration date/condition**, owner, rollback window, dashboards still using old metrics, and retirement plan. Otherwise a "safe migration" turns into a permanent cardinality liability.

## 37. Runbook When Migration Measurements Are Wrong or Alerts Diverge

### Diagnostic Order

1. **Identify the change:** who deployed, when, and which versions/digests of the SDK, exporter, Prometheus, Collector, and backend—plus which metrics/contracts—changed?
2. **Isolate the source:** do both Histograms measure identical requests or A/B canary traffic? Verify expected instances and service/route/status dimensions.
3. **Inspect raw exporter output:** HELP/TYPE, units, `le` buckets, `_count`/`_sum`, `+Inf`, labels, and how many times `observe` is invoked.
4. **Verify ingestion:** `up`, `/targets`, `/series`, scraped samples, metric relabeling, native scrape protocol, and Remote Write warnings.
5. **Compute parity:** count ratio, mean delta, and good-ratio delta over the same window; inspect per-instance values so opposite errors do not cancel out.
6. **Evaluate percentiles:** compare against golden event truth, bucket bounds, interpolation, and quantile definitions; never conclude an app got faster solely from a lower p95.
7. **Check alerts/rules:** `promtool check rules` and `test rules`, `/api/v1/rules`, `/api/v1/alerts`, and Alertmanager routing.
8. **Check resources:** TSDB series count, creation rate, scrape payload, RSS/CPU, remote queues, and backend query performance.
9. **Contain:** hold rollout and query cutover; keep or revert to old authoritative rules if candidate gates fail. If the SDK slows down the app or breaks business behavior, roll back the application binary or feature flag.
10. **Verify recovery:** source availability, old SLO/alerts, parity after fixes, dashboards/reporting, no-data checks, and rollback windows.
11. **Audit:** record metrics, timestamps, fixtures, change approvals, and affected rule paths without dumping secrets or PII.
12. **Prevent recurrence:** add unit tests, CI schema/label budgets, canary gates, and documentation covering bucket changes and quantile discontinuities.

### Symptom-to-Action Table

| Evidence | First Action | What Not to Do |
| --- | --- | --- |
| `up=0` on canary | Fix scrape/ingest; do not evaluate parity on missing sources | Coerce no-data into ratio=1 |
| `count_ratio=0.145`, low candidate p95 | Block migration; investigate dropped observations | Call it a latency improvement |
| `count_ratio=1`, mean delta ×1000 | Check unit conversion | Scale alert thresholds 1000× without review |
| Count/mean/good ratio match, p95 differs | Check bucket interpolation against fixture | Roll back blindly just because p95 is not equal |
| Candidate only on 10% of replicas | Compare inside canary cohort | Compare candidate fleet count against full old fleet |
| Native p99 differs from classic | Check schema/resolution/data type | Average per-instance p99 |
| Alertmanager pages twice | Check duplicate old/new routing | Disable all monitoring |
| TSDB Head grows under dual export | Measure against budget; narrow scope / retire on schedule | Delete WAL or drop critical metrics |
| Remote backend lacks native support | Roll back ingest/query cutover or keep classic path | Claim source latency is zero |
| Old metric turned off too early | Restore old exporter/rules or switch to tested fallback | Leave no-data alerts silently blind |

### Minimum Evidence to Close an Issue

Record in the change log: **release revision, source population, included instances, time windows, count/sum/mean/threshold/quantile comparisons, expected truth, error budget, cost delta, alert behavior, rollback outcome, and owner approval**. Do not dump raw customer IDs or full confidential configs to prove a measurement gate passed.

## 38. Exercises and Answers: Evidence-Based Migration Evaluation

All scenarios use the lesson's synthetic fixture or clearly stated mock data. Never present these numbers as production reports.

### Exercise 1 — Which Gates Must PASS Before p95?

Old and new Histograms inside one process are each recorded once per HTTP request. Which measurements need parity before comparing p95?

**Answer:** Observation `_count`, duration `_sum`, mean `rate(_sum)/rate(_count)`, good-ratio at the SLO boundary, and instance coverage. p95 can differ due to bucket resolution.

### Exercise 2 — Two A/B Groups with Different Traffic Shares

Old receives 90% of traffic and candidate receives a 10% canary. Global count ratio ≈0.11; can you conclude the candidate dropped 89% of events?

**Answer:** **No.** The two populations differ. You must dual-export the same traffic on canary instances or normalize cohorts/traffic before applying parity gates.

### Exercise 3 — Ground Truth p95

A has 95 observations at 0.08s and 5 at 0.8s; B has 45 at 0.08s and 855 at 0.8s. What is the fleet nearest-rank p95?

**Answer:** Total 1,000, with 140 fast and 860 slow; rank `ceil(0.95×1000)=950` falls in the slow group -> **0.8000s**.

### Exercise 4 — Mean Duration

Compute the mean of 140 requests at 0.08s and 860 requests at 0.8s.

**Answer:** `(140×0.08+860×0.8)/1000=699.2/1000=0.6992s`.

### Exercise 5 — Interpolated Legacy p95

Legacy cumulative counts are 140 at `le=0.3` and 1000 at `le=1.0`. What is estimated p95?

**Answer:** `0.3+(950-140)/(1000-140)×(1.0-0.3)≈0.959302s`. Differs from true 0.8s because the bucket is wide.

### Exercise 6 — Candidate p95

Candidate adds bucket `le=0.85` with cumulative count 1000. What is estimated p95?

**Answer:** `0.3+(950-140)/(1000-140)×(0.85-0.3)≈0.818023s`.

### Exercise 7 — Before/After Error

True p95=800ms, legacy estimate≈959.3ms, candidate≈818.0ms. What are the absolute errors?

**Answer:** Legacy ≈**159.3ms**, candidate ≈**18.0ms**. Candidate is closer to truth **in this fixture**; do not infer the application actually sped up.

### Exercise 8 — "SDK Upgrade Cut 141ms"

A dashboard shows candidate p95 141ms lower with unchanged events. Is this sufficient proof of a performance improvement?

**Answer:** **No.** The gap is explained by bucket layout and interpolation; you need ground-truth events or independent measurement to prove latency changed.

### Exercise 9 — SLO Compliance Ratio

Bucket `le="0.3"` counts 140 out of 1,000 requests. What is the good-ratio?

**Answer:** `140/1000=0.14=14%`, with an inclusive upper boundary. When old and new share the same boundary and events, the ratio must match.

### Exercise 10 — Missing the SLO Boundary

The new SDK emits only buckets 0.25 and 0.5, dropping 0.3. Can you read the exact fraction of requests ≤0.3s from the classic Histogram?

**Answer:** **No.** You need the 0.3s bound or an equivalent observation/count source; interpolation gives only an estimate, not an exact threshold count.

### Exercise 11 — Count Parity with 1000x Mean Skew

Both families have count ratio ≈1, but candidate mean is 1000× larger. What do you inspect first?

**Answer:** Units (milliseconds vs. seconds), metric name/HELP, timer start/end points, and `_sum` scaling—never bump the SLO threshold 1000× to mask the bug.

### Exercise 12 — SDK Recording Twice

Candidate `_count` is double legacy while the mean is nearly identical. What are the likely causes?

**Answer:** Instrumentation middleware or `observe()` callbacks triggered twice, or duplicate scrape targets/ingestion. Inspect the request lifecycle, registry, and scrape discovery rather than assuming request traffic doubled.

### Exercise 13 — Fleet Parity Hiding Per-Pod Bugs

Candidate on instance A drops 10% of events while instance B records 10% extra, leaving the fleet count ratio near 1. Is the gate sufficient?

**Answer:** **No.** You must check count/sum/good-ratio per source/route/status alongside source coverage; opposite-sign bugs can cancel out when aggregated.

### Exercise 14 — Classic PromQL p95

Write the fleet p95 expression for the legacy Histogram grouped by service.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

`rate` must precede `sum` to handle counter resets, keeping `le` for the classic histogram.

### Exercise 15 — Never Average Percentiles

Replica A p95 estimate ≈0.1s and B ≈0.963s, with requests A:B=100:900. Is the average ≈0.532s the fleet p95?

**Answer:** **No.** Percentiles are non-linear across subsets. Bucket rates must be summed by `service,le` before calling `histogram_quantile`.

### Exercise 16 — Native Histogram p95

Write the native p95 PromQL for `http_request_duration_seconds` grouped by service.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Do not reference float `_bucket{le}` when the input consists of native histogram samples.

### Exercise 17 — Native Histogram Observation Rate

Which function returns observations per second from a native Counter Histogram?

**Answer:**

```promql
histogram_count(rate(http_request_duration_seconds[5m]))
```

Apply `rate` on the histogram before `histogram_count` to preserve native Counter histogram reset semantics.

### Exercise 18 — Replacing a Histogram with a Summary

The new library exposes only per-instance Summary quantiles `{quantile="0.95"}`. Can you average them to get fleet p95?

**Answer:** **No.** Client-side Summary quantiles do not aggregate into a global quantile. If fleet p95 is required, keep/configure a valid Histogram or use an authorized raw-observation source.

### Exercise 19 — Dual Instrumentation Cost

Legacy has 3 finite bucket boundaries and candidate has 4. How many classic series per labelset exist when emitting both families?

**Answer:** Legacy `3+1(+Inf)+2(sum/count)=6`, candidate `4+1+2=7`; total **13 series/labelset**, excluding extra exporter metadata.

### Exercise 20 — 20,000-Labelset Budget

A system has 200 replicas × 20 routes × 5 status classes. At most how many classic series does dual instrumentation create for one logical Histogram?

**Answer:** 20,000 labelsets × 13 = **260,000 series** if all label combinations exist. Measure Head/WAL/query costs and enforce a dual-run TTL.

### Exercise 21 — Canary Coverage and Count Ratio

Old runs on 20 replicas while candidate dual-exports on 2 replicas. Should you alert on `candidate_count/old_count < 0.99` when both sums span the full fleet?

**Answer:** **No.** That ratio compares two different populations. Compare old and new only on **those same two canary replicas**, or design randomized traffic cohorts with normalization and confidence intervals.

### Exercise 22 — Dropping Slow Observations

In the lab negative test, candidate B keeps only 45 fast events and drops 855 slow events while A stays intact. What is the candidate/old count ratio?

**Answer:** Candidate=`100+45=145`, old=`100+900=1000`, ratio `145/1000=0.145`. The count parity gate must FAIL.

### Exercise 23 — Candidate Mean After Regression

In the negative test, candidate A sum=11.6s, B sum=3.6s, and candidate count=145. What are the candidate mean and its delta vs. legacy?

**Answer:** Mean=`15.2/145≈0.104828s`; legacy mean=0.6992s; delta≈**-0.594372s**. This is a severe bias caused by dropped observations.

### Exercise 24 — False Good SLO

Under failure, candidate has 140 observations ≤300ms out of 145 total; old has 140/1000. What is the candidate good-ratio?

**Answer:** `140/145≈96.55%`, versus legacy **14%**. This is not a performance gain but **855 lost slow events**. Count/sum coverage gates are required before changing alerts.

### Exercise 25 — No Data in PromQL

The count ratio expression returns an empty vector after rollout. Can you treat ratio as 1 to let the gate pass?

**Answer:** **No.** Input series might be missing, one family dropped, samples insufficient, or a target absent. Use an explicit no-data failure/coverage rule rather than coercing missing data into healthy.

### Exercise 26 — Remote Backend Lacking Native Histogram Support

The source emits native histograms, but the remote backend stores only classic floats / lacks support for the new sample type. The new dashboard returns empty. Action?

**Answer:** Hold query cutover, inspect version/protocol/schema/ingestion errors; roll back to a supported source/representation or upgrade the backend via canary. Never treat an empty p95 as 0ms.

### Exercise 27 — Label `uri` Renamed to `http_route`

Legacy stores route templates in `uri`; candidate uses `http_route`. Is `sum by(service)` count ratio ≈1 sufficient?

**Answer:** **No.** Label mappings and values must be verified per route and status, especially for error/unknown cases and PII/raw paths. Aggregation can hide grouping bugs on an individual route.

### Exercise 28 — Golden `promtool` Test

In the positive fixture, what are the expected values of `round(1000×p95_old)`, `round(1000×p95_candidate)`, and `round(100×good_ratio)`?

**Answer:** **959, 818, and 14**. Also count ratio=1, mean delta≈0, and neither parity alert fires.

### Exercise 29 — When Can the Old Metric Be Turned Off?

You switched the Grafana dashboard to candidate, but a critical alert on another Prometheus server still queries the legacy family. Can you delete the old metric?

**Answer:** **No.** You must inventory all downstream consumers, alerts, recording rules, remote backends, and rollback needs. Retire only after gates/approval and zero remaining dependencies.

### Exercise 30 — Writing a Complete Migration Plan

List at least 10 steps to upgrade a Histogram/client library for a service with a critical SLO.

**Answer:** (1) inventory consumers/versions; (2) lock the metric measurement contract; (3) define golden fixtures and tolerances; (4) test source SDK/exporter and PromQL/`promtool`; (5) ensure native/OTel/backend compatibility if applicable; (6) dual-export identical events in staging; (7) verify count/sum/mean/good-ratio parity; (8) explain p95 error via ground truth; (9) canary per source with expected replica coverage; (10) measure cardinality/CPU/RSS/WAL/remote costs; (11) run wave rollouts with stop gates; (12) promote rules/dashboards/alerts in a separate change; (13) maintain a rollback window and old authoritative fallback; (14) retire old once consumers migrate; (15) run post-check audit and archive evidence.

## 39. Production Checklist: Comparison Data, Gates, and Rollback

### A. Locking the Measurement Contract and Baseline

- [ ] Owners for metrics, SLOs, recording/alerting rules, and the change window are assigned.
- [ ] Confirmed whether the migration is **bucket layout**, **SDK**, **units/names/labels**, **classic/native**, **OTel mapping**, **backend**, or a combination thereof.
- [ ] Legacy and candidate metric families/names are documented in the contract and version history.
- [ ] The `observe` event is explicitly defined (completed requests, retries, failures, timeouts, cancellations).
- [ ] All durations are measured in **seconds** after normalization; do not trust the `_seconds` suffix blindly.
- [ ] Labels have finite value sets, excluding raw `request_id`, `trace_id`, `session_id`, `customer_id`, or full URL/query strings.
- [ ] Explicit mapping exists between old and new labels (`uri`/`route`, `status`/`status_class`, `method`).
- [ ] A golden fixture of raw events exists with quantile definition and exact known truth.
- [ ] Old/new bucket boundaries, `+Inf`, `_sum`, `_count`, and SLO thresholds are documented.
- [ ] Comparison sources and time windows are defined to avoid comparing disjoint request sets.
- [ ] Baseline exists for series cardinality, scrape sample count, TSDB Head, RSS, CPU, and remote backend load.
- [ ] Release notes / dependency BOM gathered for SDK, exporter, Collector, Prometheus, and Grafana.
- [ ] Acceptance tolerances are locked **before running tests**, not adjusted after seeing results.

### B. SDK / Exporter / Ingestion Preflight

- [ ] Each HTTP request is instrumented **exactly once per Histogram family**.
- [ ] Dual old/new metrics receive the **exact same duration and recording decision** in the same process.
- [ ] Raw `/metrics` exposes accurate metric names, HELP/TYPE, units, labels, and bucket schema.
- [ ] Classic bucket counts are **non-decreasing with `le`**, include `+Inf`, and `+Inf` matches `_count`.
- [ ] Candidate histograms retain boundaries needed for SLO threshold accuracy or an approved equivalent.
- [ ] Labels across both families avoid naming collisions without double-counting one observation.
- [ ] No scrape metric relabel rule silently drops `_count`/`_sum`/`+Inf` on one side.
- [ ] Prometheus/client SDK versions support the intended exposition protocol / OpenMetrics / protobuf.
- [ ] `promtool check config` and `promtool check rules` PASS on the target version.
- [ ] `promtool test rules` PASS on both positive and negative fixtures without arbitrary expected edits.
- [ ] Zero exporter scrape failures or duplicate metric-descriptor/labelset errors.
- [ ] For OTel, histogram temporality, resource attribute mapping, and `target_info` are verified.
- [ ] For native histograms, sample types/schema, source support, and Remote Write/receiver support are tested end-to-end.
- [ ] API warnings/info annotations checked for monotonicity, incompatible native schemas, and mixed sample types.

### C. Data Parity and SLO Gates

- [ ] Old/new `_count` rates are compatible **on the same instances** under dual-export.
- [ ] Old/new `_sum` rates and units are compatible.
- [ ] Mean delta is computed via `rate(_sum)/rate(_count)`, never by averaging p95.
- [ ] SLO fraction at `le=0.3` (or official boundary) achieves parity on the same population.
- [ ] Classic `histogram_quantile` uses `sum by(service,le)(rate(..._bucket[5m]))`.
- [ ] Native `histogram_quantile` uses histogram samples without faking absent float buckets.
- [ ] Instance p95 values are never averaged or weighted-averaged to approximate global p95.
- [ ] Comparisons share identical start/end/step/window and sufficient sample counts.
- [ ] Old and new are compared per instance and per route/status to prevent aggregate masking.
- [ ] **Empty vector / NaN / zero traffic** are never coerced into a PASS gate.
- [ ] Missing instances are detected against expected inventory, not just `sum(up)` of visible targets.
- [ ] p95/p99 differences are documented with golden truth and interpolation/schema models.
- [ ] When candidate buckets change, old and new p95 are not arbitrarily forced to match.
- [ ] For threshold-based SLOs, direct counts/ratios exist alongside percentile lines.
- [ ] Candidate signals never declare the service faster before count parity passes.
- [ ] When dual-exporting only on canaries, compare old/new on the **canary population**, not fleet-wide.

### D. Canary / Wave Rollout and Operational Checks

- [ ] Approval sequence defined: P0 Inventory -> CI -> Staging -> Canary -> Waves -> Promotion -> Retirement.
- [ ] Canary rollout cohort, version/digest, and stable source identity are recorded.
- [ ] Gates G1–G8 specify thresholds, owners, on-fail actions, and pause/rollback policies.
- [ ] Each wave verifies count/sum/mean/SLO/quantiles alongside source availability and cost.
- [ ] Deployment has a concrete rollback action for the application binary/feature flag.
- [ ] Recording rules and dashboards have an independent rollback action decoupled from SDK rollout.
- [ ] Old SLO alerts remain authoritative during the shadow period; candidate alerts do not double-page.
- [ ] Alertmanager routing, silences, `for` states, and no-data policies are verified.
- [ ] Grafana panels carry an annotation when estimator/bucket models change.
- [ ] Recording rules/dashboards/drilldowns target the right datasource, cluster, and timezone.
- [ ] Remote write/storage, query caches, and tenant isolation do not skew scope between sides.
- [ ] Canary hold time is long enough to observe tail and rare failures, not just a few fast minutes.
- [ ] Continuous alerts monitor missing sources and count ratio mismatches.
- [ ] Production query results are cross-checked against the exact instance/backend, not an arbitrary load-balanced endpoint.

### E. Cardinality and Performance Budget

- [ ] Dual-series overhead calculated from finite buckets + `+Inf` + `_sum` + `_count`.
- [ ] Measured `prometheus_tsdb_head_series` and `head_series_created_total` before and after.
- [ ] Measured `scrape_samples_scraped`, payload size, and exporter scrape duration.
- [ ] Measured CPU/RSS/cgroup memory, Go heap/GC, and remote write queue/WAL impact.
- [ ] No label cardinality spike from rollout-group, GitSHA, or user IDs across all samples.
- [ ] For native histograms, actual sample bytes/chunks/query cost measured rather than assumed cheaper.
- [ ] Dual-export TTL and retirement budget recorded in the change ticket.
- [ ] If the cost gate fails, canary scope can be reduced or candidate instrumentation rolled back.
- [ ] TSDB retention is never shortened and WAL is never deleted as a shortcut for dual-series budget overruns.
- [ ] Query/recording rule performance tested against production-representative source sizes.

### F. Lab Fixtures and Negative Tests

- [ ] `docker compose config`, `promtool check config`, and `check rules` PASS.
- [ ] Both exporters A and B are UP; never evaluate parity while a source is missing.
- [ ] A emits 95 fast + 5 slow, B emits 45 fast + 855 slow per burst.
- [ ] Legacy and candidate emit identical counts/sums when `CANDIDATE_DROP_SLOW=false`.
- [ ] Count ratio ≈1, mean delta ≈0, and SLO good ratios ≈0.14.
- [ ] True p95 is 0.8s, legacy estimate ≈0.9593s, candidate ≈0.8180s.
- [ ] Positive `promtool` test asserts rounded p95 959/818ms and good-ratio 14%.
- [ ] Positive test triggers neither parity alert.
- [ ] Negative fixture candidate B records only 45 fast, dropping 855 slow.
- [ ] Negative count ratio ≈0.145 and mean delta ≈-0.594s.
- [ ] Negative test causes both count and mean mismatch alerts to fire per `for`.
- [ ] Candidate p95 drop in the negative test is **never** treated as a performance gain.
- [ ] Restore flag to `false`, recreate `demo-b`, and confirm full fresh samples.
- [ ] Never use lab flags to drop real requests/metrics in production.
- [ ] Do not expose exporter/Prometheus ports publicly, include PII/secrets, or attach production volumes.
- [ ] Numbers in this guide are expected synthetic outcomes, not live outputs executed by the author.

### G. Retirement, Audit, and Prevention

- [ ] Complete inventory exists of consumers: Grafana, alerts, recording rules, reports, Remote Write, external queries.
- [ ] Candidate query/alert promotion is approved separately from SDK rollout.
- [ ] Old metrics stay available through the rollback window; never deleted in the cutover commit.
- [ ] At retirement, p95 history across two different estimators is not stitched into one continuous latency line.
- [ ] Historical old data has clear retention and ownership; never destroy TSDB/WAL to "clean up" early.
- [ ] Change record captures timeline, source scope, numeric parity, quantile error, cost delta, and owner approval.
- [ ] Failed migration postmortems include negative fixtures plus code/policy fixes.
- [ ] CI guards against label/schema/unit regressions and protects SLO threshold boundaries.
- [ ] Dual instrumentation has a hard sunset deadline to avoid indefinite double costs.
- [ ] Publishing docs or writing YAML is never mistaken for having completed a production migration.

## 40. Official Documentation, Lab Teardown, and Summary

### A. Prometheus Histogram Documentation

- **Histograms and summaries — classic/native models, aggregating percentiles, accuracy vs. bucket shape, NHCB, and OTel:** https://prometheus.io/docs/practices/histograms/
- **Metric Types — classic Histogram `_bucket`/`_sum`/`_count` layout and native histogram samples:** https://prometheus.io/docs/concepts/metric_types/
- **Querying Functions — `histogram_quantile`, `histogram_count`, `histogram_sum`, `histogram_fraction`, `rate`, and data quality warnings:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Native Histograms specification — schema, zero bucket, reset semantics, interpolation, and custom buckets:** https://prometheus.io/docs/specs/native_histograms/
- **Querying Basics — range vectors, staleness, native/float sample behavior:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Instrumentation best practices — metric semantics, count/sum, labels, and aggregation:** https://prometheus.io/docs/practices/instrumentation/
- **Metric and Label Naming — units, label-value budgets, and stable schemas:** https://prometheus.io/docs/practices/naming/

### B. Prometheus Documentation on CI, Rules, and Operations

- **Unit testing for rules — `promtool test rules`, `input_series`, `exp_samples`, alert expectations:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **Recording rules — rule group structure, expressions, validation, and naming:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Alerting rules — `for`, labels/annotations, and template evaluation:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Configuration — scrape, metric relabeling, feature flags, and remote write:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **HTTP API — `/api/v1/query`, `query_range`, targets, series, rules, and warnings/info:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Storage/TSDB — Head, WAL, retention, blocks, and lifecycle:** https://prometheus.io/docs/prometheus/latest/storage/
- **Remote Write tuning — queues, buffers, and ingestion cost:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus Security Model — securing HTTP/Query APIs and data surfaces:** https://prometheus.io/docs/operating/security/

### C. SDK, OTel, and Grafana Documentation

- **Prometheus as OpenTelemetry backend — resource attribute promotion, translation, `target_info`, and histogram mapping:** https://prometheus.io/docs/guides/opentelemetry/
- **OpenTelemetry Collector configuration — pipelines/processors/exporters:** https://opentelemetry.io/docs/collector/configuration/
- **OpenTelemetry Metrics — metric instruments, temporality, and aggregation:** https://opentelemetry.io/docs/specs/otel/metrics/
- **Micrometer — reference documentation:** https://docs.micrometer.io/micrometer/reference/
- **Spring Boot — observability guidance (per application version):** https://docs.spring.io/spring-boot/reference/actuator/observability.html
- **Grafana Prometheus datasource:** https://grafana.com/docs/grafana/latest/datasources/prometheus/
- **Grafana Alerting:** https://grafana.com/docs/grafana/latest/alerting/

### D. Version and Scope Caveats

`latest` URLs change across releases; do **not** assume every feature exists in your running SDK, Prometheus, OTel Collector, or remote backend. Before production:

1. Capture actual `prometheus_build_info`, `/api/v1/status/buildinfo`, SDK/Collector/remote backend versions, and deployment image digests.
2. Verify whether the client library can emit classic, native, NHCB, or Summary and which protocol is negotiated at scrape time.
3. Run `promtool` matching the target server version—not just the newest binary on a laptop.
4. Verify `histogram_quantile` against the **right sample type** and inspect warnings/info annotations.
5. Verify temporality/unit conversion and resource label promotion across OTel—not just HTTP 200 on the receiver.
6. Express quantile error budgets in **milliseconds/seconds**, never saying "p95 is 95% accurate."
7. Never use averaged per-instance quantiles or a low candidate p95 as proof of performance before `_count` achieves parity.
8. Never mix classic and native samples—or two representations of the same observation—into a single count total without checking semantics.
9. Snippets, measurements, and flags in this lab are **expected instructions**, not proof of execution on a learner's host or end-to-end production runs.

### E. Stopping the Lab and Managing Data

Inside `prometheus-histogram-migration-lab`:

```bash
docker compose down
```

This stops containers and networks while keeping the `prometheus-data` volume by default. To retry from a clean state, use a new Compose project or remove only the verified lab-owned named volume. Never delete TSDB/WAL in production or shared Prometheus environments to "go back to legacy." If `CANDIDATE_DROP_SLOW=true` was enabled, reset it to `false` in Compose before your next run.

### F. Ten Key Takeaways

1. **Migrations require a metric contract:** event population, units, labels, thresholds, buckets, source instances, and owners.
2. **Dual-export must measure identical events** if you expect count/sum parity. Different canary A/B traffic needs another comparison method.
3. **Complete observations beat a pretty p95:** a candidate dropping slow observations can make p95 plunge erroneously.
4. **Different old/new p95 is not automatically a regression** when bucket resolution, interpolation, or schema changes; check against golden ground truth.
5. **SLO threshold boundaries** measure good/bad ratios directly and can be more stable than quantile estimates.
6. **`rate` before `sum` and keep `le`** for classic histograms; native histograms have their own sample type and functions.
7. **Per-instance parity + expected source coverage** stop aggregates from hiding bugs.
8. **Dual instrumentation multiplies series and payload** and needs an approved budget, stop gates, and a retirement date.
9. **Dashboard/alert promotion must stay separate from library rollout**, with shadowing, no-data checks, versioned audits, and rollback.
10. **Retire legacy only after all consumers move off**; annotate discontinuities across historical metrics and quantile estimators.

### G. Golden Fixture Results to Store in the Change Record

| Check | Valid parity | Candidate regression |
| --- | ---: | ---: |
| Count events/burst (legacy) | 1000 | 1000 |
| Count events/burst (candidate) | 1000 | 145 |
| Candidate/legacy count ratio | **1.000** | **0.145** |
| Legacy mean | 0.6992s | 0.6992s |
| Candidate mean | 0.6992s | ≈0.104828s |
| Mean delta | ≈0s | ≈-0.594372s |
| Legacy good ratio ≤0.3s | 14% | 14% |
| Candidate good ratio ≤0.3s | 14% | ≈96.55% |
| Exact p95 of event fixture | 0.8000s | **Not the same population** |
| Legacy histogram p95 estimate | ≈0.9593s | ≈0.9593s |
| Candidate histogram p95 estimate | ≈0.8180s | ≈0.0984s |
| Promotion gate | **Eligible to PASS** after other checks | **FAIL — hold/rollback** |

**Conclusion:** **Migrating histograms or application libraries with a phased roadmap and comparison data** is fundamentally a **measurement correctness governance problem** before it is a dependency rollout problem. A reliable path locks the contract and golden events up front, dual-exports on identical observations, checks **count/sum/mean/SLO fractions/source coverage**, evaluates **p95/p99 accounting for bucket/native interpolation error**, then canaries per source and expands through rollback-gated waves. Dashboards, recording/alerting rules, and consumers switch only after the candidate passes semantic checks, cardinality stays on budget, and fallback works. If a new SDK drops p95 to 98ms by ignoring 855 slow requests, **that is an instrumentation regression**, not a product win. Measuring accurately, backing claims with evidence, and keeping a rollback path are the ultimate standards for a safe Prometheus change.
