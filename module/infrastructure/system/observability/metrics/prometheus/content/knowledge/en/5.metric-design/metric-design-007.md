# Keeping Metric Names and Label Sets Consistent Across Application Versions

## 1. Why Do Metrics Need a Compatibility Contract Too?

In the **Metric Design** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, naming metrics and choosing labels does not end once an application starts emitting numbers. Applications are upgraded repeatedly, may run multiple versions side by side during rolling deployments, and replace Pods or targets via service discovery. Meanwhile, Prometheus keeps scraping, storing in TSDB, evaluating PromQL, running recording/alerting rules, and feeding Grafana. A seemingly minor change to a metric name or label can disrupt the entire monitoring pipeline.

**Core principle: treat metric names, measurement types, units, semantics, and label structures as a public data contract.** Versions providing the same measurement must uphold that contract; when an incompatible change is unavoidable, follow a tested and clearly communicated migration workflow.

For example, version v1 emits:

```text
checkout_http_requests_total{route="/orders/{id}",method="GET",code="200"} 450
```

Version v2 merely renames the `route` label to `endpoint`:

```text
checkout_http_requests_total{endpoint="/orders/{id}",method="GET",code="200"} 520
```

These are **not the same time series**. Series identity keys consist of **metric name + complete label set**. A dashboard filtering `route="/orders/{id}"` misses all v2 series; a recording rule `sum by (route)` can produce a group without a `route` label; alerts relying on the old selector can lose data even while the service is healthy and `up=1`.

After this lesson, you should be able to:

1. Describe the full contract of a metric family and classify compatible vs. breaking changes.
2. Explain the consequences of renaming metrics, changing labels, changing units, and shifting semantics across versions.
3. Instrument two side-by-side versions with a **stable metric schema**.
4. Verify before/after versions using `/metrics`, PromQL, rules, Grafana, and contract tests.
5. Plan a migration when names or labels cannot remain unchanged, avoiding double-counting, cardinality spikes, and lost alerts.

## 2. What Does a Metric Contract Include?

Names and label sets are the most visible parts, yet the complete contract goes further:

| Component | Example | Why Must It Stay Stable? |
| --- | --- | --- |
| Metric name | `checkout_http_requests_total` | Selectors, rules, and dashboards reference by name |
| Metric type | Counter | `rate`/`increase` expect Counter semantics; Gauge behaves differently |
| Quantity and definition | Completed requests, including 2xx/4xx/5xx | Switching from "started requests" to "completed requests" changes meaning even if the name stays |
| Unit | Requests (count), seconds for duration, bytes for memory | Changing milliseconds to seconds under the same name breaks charts and alert thresholds |
| Label key set | `route`, `method`, `code` | Part of series identity and the query API |
| Per-label meaning | `route` is router-supplied template | Turning it into raw URLs changes both series count and semantics |
| Value conventions | `code="200"`, `method="GET"` | Changing `code="200"` to `status="ok"` breaks selectors and aggregations |
| Finite value domain | `method∈{GET,POST,PUT,PATCH,DELETE,OTHER}` | Arbitrary values cause uncontrolled series and churn |
| Missing-data rule | Are Counter children zero-initialized? | No data differs from 0, affecting error ratios and alerts |
| Owner and consumers | Checkout team; dashboards, SLO rules, alerts | Coordination required whenever changing schema |

Example summary contract:

```yaml
# Specification document for discussion/testing, NOT Prometheus configuration.
name: checkout_http_requests_total
type: counter
unit: requests
meaning: "Total completed HTTP requests, including successes and failures"
labels:
  route:
    meaning: "Route template matched by router"
    example: "/orders/{id}"
  method:
    allowed_examples: ["GET", "POST", "PUT", "PATCH", "DELETE", "OTHER"]
  code:
    meaning: "HTTP status code as string, e.g., 200 or 500"
owner: "checkout"
```

The YAML above merely illustrates how to **document a contract**; do not add it to `prometheus.yml`. In real deployments, teams manage schemas via code review, service docs, CI checks, and dedicated metric inventories.

### HELP/TYPE and Naming Belong to the Contract Too

Application exposition might look like:

```text
# HELP checkout_http_requests_total Total completed HTTP requests in checkout.
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{route="/orders/{id}",method="GET",code="200"} 450

# HELP checkout_http_request_duration_seconds Request processing duration in seconds.
# TYPE checkout_http_request_duration_seconds histogram
checkout_http_request_duration_seconds_bucket{route="/orders/{id}",method="GET",le="0.1"} 440
checkout_http_request_duration_seconds_bucket{route="/orders/{id}",method="GET",le="+Inf"} 450
checkout_http_request_duration_seconds_sum{route="/orders/{id}",method="GET"} 15
checkout_http_request_duration_seconds_count{route="/orders/{id}",method="GET"} 450
```

This is an **illustrative excerpt**, not a full histogram dump: a real histogram includes the remaining buckets and possibly additional metadata. Keeping a Histogram's name/contract also means not silently altering its business dimensions or what duration is being timed.

Standard suffixes clarify the quantity type: `_total` for Counter, `_seconds` for duration, `_bytes` for bytes. Changing a measurement from milliseconds to seconds is a change that can silently break alerts even when label names stay completely untouched.

## 3. What Does "Keeping the Same Label Set" Mean Across Multiple Versions?

Suppose v1 and v2 both emit:

```text
checkout_http_requests_total{route="/orders/{id}",method="GET",code="200"} 125
checkout_http_requests_total{route="/orders/{id}",method="GET",code="200"} 18
```

These two lines share **the same schema**, yet they come from **two different targets**. When Prometheus scrapes them, it typically attaches target labels like `job` and `instance`:

```text
checkout_http_requests_total{job="checkout",instance="api-v1:8080",env="prod",route="/orders/{id}",method="GET",code="200"} 125
checkout_http_requests_total{job="checkout",instance="api-v2:8080",env="prod",route="/orders/{id}",method="GET",code="200"} 18
```

They are **two separate series because `instance` differs**, which is completely normal. "Keeping the label set consistent" does **not** mean every target shares the same `instance` value or every Counter holds the same sample value. What must stay consistent are **label names, definitions, units, emission sources, and value conventions** so PromQL can aggregate v1 and v2 under one model.

Target-lifecycle labels like `instance` or `pod` naturally change during rollouts. What must not change arbitrarily is how **business dimensions** (`route`, `method`, `code`) or platform labels (`env`, `cluster`) are represented.

### Lifecycle Diagram

```mermaid
flowchart LR
    A["App v1<br/>metric + standard labels"] --> P["Prometheus scrape<br/>adds job/instance/env"]
    B["App v2<br/>metric + standard labels"] --> P
    P --> T["TSDB: series per target"]
    T --> Q["PromQL: rate then sum by(service, route)"]
    Q --> R["Recording/Alerting rules"]
    Q --> G["Grafana"]
    X["If v2 changes route -> endpoint"] -.-> Y["Selector and grouping diverge<br/>schema migration required"]
    X -.-> B
```

**Normal case:** a rolling deployment from v1 to v2 scales v1 replicas down and v2 replicas up; service-level queries stay accurate when both versions keep the same metric definitions. **Dangerous case:** part of the fleet emits `route` while another part emits `endpoint`; route dashboards silently show only a fraction of traffic without raising an obvious error.

## 4. Classifying Compatible Changes vs. Breaking Changes

| Change from v1 to v2 | Classification | Rationale / Action |
| --- | --- | --- |
| Counter keeps incrementing on the same events, same metric and labels | **Compatible** | Different sample values are normal |
| Adding instrumentation for a genuine new route template | Usually compatible if within contract | Adds series as the route dimension grows under control |
| Renaming `route` to `endpoint` | **Breaking** | Label key changes; selectors and grouping break |
| Changing `route="/orders/{id}"` to `route="/orders/:id"` | **Value-domain breaking** | Queries filtering specific routes stop matching |
| Adding `version="v2"` to every metric that lacked it | **Identity breaking** | Every v2 series differs from v1, increasing churn and cardinality |
| Dropping `code` to have fewer labels | **Breaking** | Loses error-rate computation; risks series collisions |
| Switching latency unit from seconds to milliseconds while keeping `_seconds` | **Semantic breaking** | Alerts/p95 can be off by 1,000x |
| Switching Counter to Gauge under the same name | **Type breaking** | `rate` loses validity |
| Changing "completed requests" to "received requests" | **Semantic breaking** | Behavior on timeouts/exceptions changes even though schema looks identical |
| Replacing classic histogram with another histogram type without checking downstream | Needs dedicated compatibility plan | Existing `_bucket` queries or quantile calculations may break |
| Refining HELP phrasing while keeping the exact meaning | Usually compatible | Still review/test metadata |
| Adding an entirely new metric without modifying old ones | Usually compatible | Monitor resulting cardinality and resource impact |

A "compatible" change does not skip testing. Adding a new route still adds series, potentially adding lines to dashboards or altering service error breakdowns. Adding values to a label with an **allowlisted domain** also requires review if alerts or dashboards assume a fixed taxonomy.

### New Labels Are Not Automatically Optional

In time series, a label is not an "optional" field like in some JSON APIs. If v1 lacks `region` while v2 adds `region="ap-southeast-1"`, samples from v1 and v2 have **different identity keys**. If v2 later omits that label on a subset of requests, each combination with and without the label spawns separate series, making aggregation unpredictable.

Data-model edge case: a label with an **empty value** is equivalent to that label not existing in Prometheus identity. Do not rely on that edge case to design migrations; using meaningful labels with tightly controlled sources is far clearer.

## 5. Do Not Put Application Version on Every Metric Just to Know "Which Release"

A common temptation is:

```text
# v1
checkout_http_requests_total{service="checkout",version="v1",route="/orders/{id}"} 200

# v2
checkout_http_requests_total{service="checkout",version="v2",route="/orders/{id}"} 10
```

This creates **two series families by version label**. Adding version can make sense if the team genuinely needs release-by-release latency/error comparisons, yet it raises cardinality and rollout churn. Not every metric needs a version label. If version is part of your metric contract, maintain it intentionally rather than adding/dropping it ad hoc between releases.

An alternative is a dedicated build-info metric:

```text
# HELP checkout_build_info Build information for the running checkout process.
# TYPE checkout_build_info gauge
checkout_build_info{version="2.1.0",revision="a1b2c3"} 1
```

Here, `version`/`revision` live in **one managed info metric**, while request, latency, and queue-depth metrics keep stable business label sets. When scraped, shared `job`/`instance` labels tie each target to its running version.

On deployment dashboards, you can display build info in a dedicated panel or join vectors carrying matching target labels. Do not arbitrarily multiply/divide request metrics by build info without understanding vector matching, because wrong joins can duplicate rows, drop data, or skew ratios.

## 6. Lab: Two Versions Running Concurrently with a Unified Metric Schema

This lab uses **Python**, the `prometheus-client` library, and Prometheus for observation. Two processes simulate checkout v1/v2 sharing the same metric names and label names, while a third process intentionally breaks the label name to observe the fallout. Run strictly in a test environment; never expose lab ports publicly.

### Step 1 — Create the Simulated Application

Create `contract_demo.py` in your personal lab directory:

```python
import argparse
import time

from prometheus_client import Counter, Gauge, Histogram, start_http_server

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, required=True)
parser.add_argument("--version", required=True)
parser.add_argument("--schema", choices=["stable", "broken"], default="stable")
args = parser.parse_args()

# Only broken mode renames the business label.
route_label = "route" if args.schema == "stable" else "endpoint"

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Total completed HTTP requests in checkout.",
    [route_label, "method", "code"],
)
DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Time to complete HTTP requests in seconds.",
    [route_label, "method"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)
BUILD = Gauge(
    "checkout_build_info",
    "Information about the checkout application build.",
    ["version"],
)
BUILD.labels(version=args.version).set(1)

# Pre-initialize known finite label values.
for code in ("200", "500"):
    REQUESTS.labels("/orders/{id}", "GET", code).inc(0)

# Demo: HTTP metrics served on host loopback only.
start_http_server(args.port, addr="127.0.0.1")
print(f"checkout {args.version}: port={args.port}, schema={args.schema}")

n = 0
while True:
    n += 1
    code = "500" if n % 10 == 0 else "200"
    REQUESTS.labels("/orders/{id}", "GET", code).inc()
    DURATION.labels("/orders/{id}", "GET").observe(
        0.12 if code == "500" else 0.02
    )
    time.sleep(1)
```

The code intentionally initializes `code=200` and `code=500` counter children at 0 upfront so rate queries have data after a few scrapes. Latencies are simulated values for demonstration; do not draw real performance conclusions from them. Both processes maintain independent Counters, so at any instant v1 and v2 cumulative values need not match.

### Step 2 — Run Two Versions Sharing the Same Contract

Run each command in a separate terminal:

```bash
python -m pip install prometheus-client
python contract_demo.py --port 8011 --version v1 --schema stable
```

```bash
python contract_demo.py --port 8012 --version v2 --schema stable
```

Verify:

```bash
curl -fsS http://127.0.0.1:8011/metrics
curl -fsS http://127.0.0.1:8012/metrics
```

Both endpoints publish `checkout_http_requests_total` and `checkout_http_request_duration_seconds` with identical `route`/`method`/`code` labels. Only `checkout_build_info` carries `version="v1"` or `version="v2"`. Cumulative counts rise independently.

### Step 3 — Scrape Both Versions

Minimal config example when **Prometheus and both Python processes run on the same host**, or append this job to an existing `prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: checkout-contract
    static_configs:
      - targets: ["127.0.0.1:8011", "127.0.0.1:8012"]
        labels:
          service: checkout
          env: lab
```

If Prometheus runs inside a container, `127.0.0.1` refers to the container itself, **not the host**. Use an endpoint/hostname reachable from the container. Run `promtool check config prometheus.yml` if available, reload config, and verify `/targets`: both `checkout-contract` targets should be `UP`.

### Step 4 — Prove Queries Stay Unified Across the Rollout

Run each query separately in the Prometheus UI:

```promql
# Which build version does each target run?
checkout_build_info{job="checkout-contract"}
```

```promql
# Which Counter series does each instance expose?
count by (instance, route, method, code) (
  checkout_http_requests_total{job="checkout-contract"}
)
```

```promql
# Total requests/sec by service and route, spanning both versions.
sum by (service, route) (
  rate(checkout_http_requests_total{job="checkout-contract"}[1m])
)
```

```promql
# 5xx ratio by service once series have enough samples.
sum by (service) (
  rate(checkout_http_requests_total{job="checkout-contract",code=~"5.."}[1m])
)
/
sum by (service) (
  rate(checkout_http_requests_total{job="checkout-contract"}[1m])
)
```

```promql
# p95 latency from classic histogram, preserving le when summing buckets.
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(checkout_http_request_duration_seconds_bucket{job="checkout-contract"}[1m])
  )
)
```

For Counters, **compute `rate` before `sum`** so per-instance resets are handled properly. For classic histograms, keep `le` in the aggregation before `histogram_quantile`. `rate` needs at least two samples; if you just launched the lab, wait across a couple more scrapes before evaluating.

Expected outcome: both instances appear individually, yet aggregations by `service,route` combine traffic from both v1 and v2 seamlessly. That is the goal of a stable metric contract.

### Step 5 — Intentionally Introduce a Breaking Change

In a third terminal, run:

```bash
python contract_demo.py --port 8013 --version v3 --schema broken
```

Add target `127.0.0.1:8013` to the **same `checkout-contract` job**, reload, and wait for scraping. v3 keeps the same metric name, yet emits `endpoint` instead of `route`.

Check with each query:

```promql
# Series with a non-empty route label:
count by (instance) (
  checkout_http_requests_total{job="checkout-contract",route!=""}
)
```

```promql
# Series missing route (since ="" matches absent labels too):
count by (instance) (
  checkout_http_requests_total{job="checkout-contract",route=""}
)
```

```promql
# Series using endpoint:
count by (instance, endpoint) (
  checkout_http_requests_total{job="checkout-contract",endpoint!=""}
)
```

```promql
# Query meant for all versions, now showing a group missing route:
sum by (service, route) (
  rate(checkout_http_requests_total{job="checkout-contract"}[1m])
)
```

Expected outcome: v3 lacks `route`; `sum by(service,route)` produces a group **without a `route` label** alongside `route="/orders/{id}"`. A dashboard filtering `route="/orders/{id}"` silently misses v3 traffic. Never check `up=1` alone and assume telemetry compatibility.

**Lab cleanup:** stop the three Python processes with `Ctrl+C`, remove the lab job from your Prometheus config, or stop the lab Prometheus server. Do not wipe production TSDBs to clean up an experiment; old series naturally go stale and age out with retention.

## 7. Automated Contract Testing Between Versions

Label regressions often slip into production because business unit tests still pass. You can add a **contract test** in CI to catch unintended changes to metric names, types, HELP text, label keys, or bucket counts.

### 7.1. Comparing Exposition at the Family and Sample Level

Example `verify_metric_contract.py` comparing two running v1/v2 endpoints:

```python
from urllib.request import urlopen
from prometheus_client.parser import text_string_to_metric_families

URL_V1 = "http://127.0.0.1:8011/metrics"
URL_V2 = "http://127.0.0.1:8012/metrics"

def contract(url):
    with urlopen(url, timeout=5) as response:
        exposition = response.read().decode("utf-8")

    result = {}
    for family in text_string_to_metric_families(exposition):
        if not family.name.startswith("checkout_"):
            continue
        # Version belongs to build info metadata, not the
        # business Counter/Histogram schema being compared.
        if family.name == "checkout_build_info":
            continue

        # Skip auxiliary _created samples; compare sample names and LABEL KEYS.
        sample_shapes = {
            (sample.name, tuple(sorted(sample.labels.keys())))
            for sample in family.samples
            if not sample.name.endswith("_created")
        }
        result[family.name] = {
            "type": family.type,
            "help": family.documentation,
            "samples": tuple(sorted(sample_shapes)),
        }
    return result

old = contract(URL_V1)
new = contract(URL_V2)

if old != new:
    only_old = sorted(set(old) - set(new))
    only_new = sorted(set(new) - set(old))
    changed = sorted(k for k in set(old) & set(new) if old[k] != new[k])
    raise AssertionError(
        f"Metric contract changed: removed={only_old}, "
        f"added={only_new}, modified={changed}"
    )

print("PASS: Metric types, HELP, sample names and label keys match.")
```

With the lab's v1 and v2 endpoints running, this check expects **PASS**. If you point `URL_V2` at `http://127.0.0.1:8013/metrics` (the intentionally `broken` version), the Counter/Histogram label key sets differ and the test expects **FAIL**.

This test is only a **starting point**: it does not verify business semantics, actual units, **label value** bounds, histogram bucket policies, or how libraries emit metrics under every branch. On larger systems, use test fixtures that exercise all standard label children, validate allowed value domains, bucket boundaries, naming/units, and test PromQL rules against simulated data. Never compare Counter numeric values across versions since each process increments independently.

### 7.2. Combining `promtool` and Rule Tests

Where `promtool` is installed:

```bash
# Validate Prometheus configuration.
promtool check config prometheus.yml

# Validate rule syntax if the project has a rules.yml file.
promtool check rules rules.yml

# Validate exposition formatting from an endpoint.
curl -fsS http://127.0.0.1:8011/metrics | promtool check metrics
```

These commands verify syntax and basic conventions, **not** that two versions preserve metric meaning. Pair them with contract tests and unit tests on the PromQL/alert expressions your organization depends on. After a schema change, a rule that remains **syntactically valid** yet returns an empty vector is a serious compatibility failure.

## 8. Safe Migration When Metric or Label Renaming Is Unavoidable

Keeping an old schema forever is not always possible. For instance, an organization may standardize from `http_server_duration_milliseconds` to `http_server_request_duration_seconds`, or rename `endpoint` to `route` across services. Treat this as a **consumer-facing API change**, not a simple internal refactor.

### 8.1. The Expand → Migrate → Contract Workflow

```mermaid
flowchart LR
    A["Audit contract and consumers"] --> B["Expand: support new read path<br/>while keeping old data"]
    B --> C["Migrate: update PromQL,<br/>rules, dashboards, alerts"]
    C --> D["Verify across mixed fleet"]
    D --> E["Contract: remove old path<br/>once zero dependencies remain"]
```

Detailed workflow:

1. **Inventory:** where is the old metric/label used—Grafana dashboard variables, recording/alerting rules, SLO burn-rate alerts, API clients, remote-write exports, or analysis notebooks?
2. **Define the new schema:** name, type, unit, labels, value catalog, no-data policy, owner, and cutover criteria.
3. **Set the coexistence window:** how long will the fleet run mixed v1/v2, how far back must dashboards read history, and when is it safe to retire the old contract?
4. **Prepare compatible read paths:** update dashboards/rules or introduce a tested compatibility recording rule. Explicitly test rollouts, restarts, and missing targets.
5. **Roll out the application safely:** monitor both names/schemas during transition, watching series counts and scrape health.
6. **Verify end-to-end:** cross-check against source-of-truth metrics, verify total traffic and breakdowns, check firing/no-data alerts and Grafana panels.
7. **Remove the old schema:** only once no consumers depend on it; never wipe the TSDB to "hide" a change, as historical data remains until retention expires.

### 8.2. Dual-Publish: Useful Yet Easy to Double-Count

During a transition period, an application can expose both the old and new names:

```text
# Old — serving legacy consumers only.
checkout_http_requests_total{route="/orders/{id}",code="200"} 500

# New — same underlying quantity, new name/labels.
checkout_requests_completed_total{endpoint="/orders/{id}",status_code="200"} 500
```

This keeps legacy consumers working while new ones migrate gradually. Yet these are **two series families measuring the exact same event**; accidentally summing both **double-counts traffic**. Scrape payloads, WAL/TSDB storage, and remote storage costs also climb during dual-publish. Set a firm retirement date and an accountable owner; never let synonymous metric names linger indefinitely without need.

For Histograms, be especially careful when dual-publishing buckets; normalize bucket definitions and units before comparing or uniting them. Never add p95s from two sources or average two independent quantiles.

### 8.3. Query-Time Compatibility Is a Bridge, Not a Schema Replacement

A temporary workaround when migrating **only a label name** from `endpoint` to `route` is `label_replace`:

```promql
# Copy endpoint into route on the legacy branch's result vector.
label_replace(
  rate(checkout_http_requests_total{endpoint!=""}[5m]),
  "route", "$1", "endpoint", "(.+)"
)
```

Note: this expression **adds a `route` label** to the result vector while retaining `endpoint`; it does not modify stored TSDB data. You can subsequently group via `sum by(service,route)` if the measurement sources **do not overlap**, though you must prove no request or target is counted twice. If a target emits both schemas simultaneously or a `rate[5m]` window straddles a label change, merging both branches can **double-count or cause spikes**.

If a version changes **semantics** or **units**, `label_replace` cannot help at all. Converting milliseconds to seconds requires proper unit conversion in the pipeline/recording rule and consistent naming; changing how requests are counted means adopting the new semantics and potentially accepting a break in historical continuity.

### 8.4. When Should You Create a New Metric Name?

**Creating a new metric name** is the clean choice when:

- The unit changes and the old name already encodes a different unit.
- The definition of the counted event changes fundamentally (e.g., attempted vs. completed).
- The metric type changes from Gauge to Counter or vice versa.
- Latency distribution representation shifts in a way incompatible with existing queries.

Renaming still creates new series and requires migration, yet it is far **more transparent** than keeping the old name while silently shifting its meaning. Codify this policy: **same name = same semantics and unit; incompatible changes require publishing a new contract**.

## 9. Impact on PromQL, Recording Rules, and Alerts

### 9.1. Unmatched Selectors Are Easy to Miss

An old alert:

```promql
sum by (service, route) (
  rate(checkout_http_requests_total{code=~"5..",route!=""}[5m])
)
```

If v2 emits `endpoint` instead of `route`, `route!=""` filters out every new series. The alert slowly **loses signal** as v1 Pods drain away, even while the service throws 500 errors. `up=1` never guarantees metrics are emitted under the old names and labels.

### 9.2. Recording Rules Must Maintain Their Output Contract

```yaml
groups:
  - name: checkout-recording
    interval: 30s
    rules:
      - record: service_route:checkout_http_requests:rate5m
        expr: |
          sum by (service, route) (
            rate(checkout_http_requests_total{route!=""}[5m])
          )
```

This rule produces output series retaining `service` and `route` for dashboards expecting those two dimensions. If new inputs lack `route`, the rule cannot repair them because it only reads series that have `route`. A recording rule returning an empty vector is **not automatically turned into zero by Prometheus**. During migrations, verify both input and output presence—not just valid YAML syntax.

If aggregating by instance, keep `instance` in the result. If aggregating by service, ensure both versions follow the same `service` convention and do not double-count requests.

### 9.3. Business Error Alerts Need Companion Telemetry Alerts

Example service 5xx error rate alert:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          sum by (service) (
            rate(checkout_http_requests_total{code=~"5.."}[5m])
          ) > 5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout has high 5xx errors"

      - alert: CheckoutMetricSchemaMismatch
        expr: |
          (up{job="checkout-contract"} == 1)
          unless on (job, instance)
          checkout_http_requests_total{job="checkout-contract",route!=""}
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout target UP but missing metric with route label"
```

The thresholds and `for` windows above are **lab assumptions**. `CheckoutMetricSchemaMismatch` is only suitable when the contract guarantees **every UP target emits at least one Counter series with a non-empty `route` label**. If the app does not initialize child metrics until the first request arrives, that alert can false-fire; pre-initialize finite label sets or emit a dedicated presence/schema metric. Nor does that rule catch targets missing completely from discovery; pair it with expected target count and `up` checks.

For Counters, `rate` requires enough samples in the window; a freshly deployed instance may lack data initially. Never slap on `or vector(0)` unconditionally to mask broken selectors; that turns "lost telemetry" into a deceptive "zero errors."

### 9.4. Grafana Must Inspect Continuity Across Deployments

A reliable dashboard should include:

| Panel | Question | Check During Version Upgrade |
| --- | --- | --- |
| Request rate by service/route | Is traffic from all versions included? | Cross-check total traffic against reference source; look for empty `route` |
| 5xx rate and error ratio | Did errors jump or did data vanish? | Check numerator/denominator and `code` labels |
| p95 latency | Do histogram buckets share unit/meaning? | Verify bucket labels and aggregation logic |
| Target health | Is the fleet still scraping cleanly? | `up`, target counts, discovery labels |
| Build info | Which version is each target running? | `checkout_build_info` by `job`/`instance` |
| Telemetry/schema drift | Are targets UP yet missing contract metrics? | Compare `up` against expected metric series |

A continuous line across a deploy timestamp on a graph does not prove it came from **one** series; aggregations can mask label changes. During review, inspect raw queries before, during, and after rollout.

## 10. Labels from Instrumentation, Discovery, and Relabeling: Who Owns What?

The application is not the sole owner of the final label set; Prometheus attaches part of it from target configuration.

```mermaid
flowchart TD
    A["Instrumentation<br/>route/method/code"] --> E["Combine metric and target labels"]
    B["Discovery/static_configs<br/>env/cluster/service"] --> C["relabel_configs<br/>normalize target"]
    C --> E
    E --> D["metric_relabel_configs<br/>filter/adjust samples"]
    D --> F["TSDB<br/>metric name + final labels"]
    F --> G["PromQL/rules/Grafana"]
```

| Stage | Appropriate Labels | Risk Across Versions |
| --- | --- | --- |
| Application | `route`, `method`, `code`, `outcome` | New SDK/framework alters field or route template |
| Platform/static config | `service`, `env`, `cluster`, `team` | Config release changes `env="production"` to `env="prod"` |
| Discovery/relabel | `job`, `instance`, normalized target metadata | Changing relabel rules alters every series identity |
| Metric relabel | Drop/rename sample labels pre-ingest | `labeldrop` causes previously distinct series to collide |
| PromQL | `sum by(service,route)` | Changing input labels shifts or drops result groups |

**Assign one authoritative owner** per dimension—e.g., the router owns `route`, Prometheus config owns `env`. If an app emits `env="prod"` while target config sets `env="production"`, outcome depends on `honor_labels` and scrape conflict resolution. Never rely on conflicts to pick labels; standardize at the source and verify the label set **post-ingestion**.

Internal service-discovery labels like `__meta_*` exist for relabeling and are not stored in the TSDB by default. If you need a stable label from metadata, explicitly map it to a regular label and govern its values. Never dump dynamic UIDs or uncontrolled annotations into metrics.

### Changing Target Labels Breaks Many Metrics at Once

For example, changing a static config label from:

```yaml
labels:
  service: checkout
  env: production
```

to:

```yaml
labels:
  service: checkout
  env: prod
```

Every series from targets carrying that `env` label changes **identity**. Even without touching a single line of application code, dashboards filtering `env="production"` lose live data. Therefore, a metric contract must document both **application-emitted labels** and **scrape-pipeline labels**.

## 11. Cardinality and Churn During Schema Changes

Keeping schemas stable benefits both reliability and cost. Suppose a metric has:

```text
15 route templates
 4 methods
 5 status codes
20 instances
 2 environments
----------------
15 × 4 × 5 × 20 × 2 = 12,000 max combinations
```

This is a **hypothetical combinatorial ceiling** for one metric name when all combinations appear. Adding a `version` label across 3 releases can multiply the ceiling to **36,000**; actual counts are usually lower depending on concurrent versions, yet rollout churn still grows.

If a classic histogram has 10 finite bucket boundaries, each label combination can emit **11 bucket series (including `+Inf`) + `_sum` + `_count` = 13 series**. Across all 12,000 combinations, that could reach **156,000** series. That is the classic histogram estimation model; native histograms use a different representation.

Renaming `route` to `endpoint` does not permanently double active series forever, yet during rollout old and new series coexist in history and the TSDB head. With dual-publish, concurrent series rise more sharply because each app emits two datasets. After rollout, old history remains in the TSDB until retention expires.

Track these indicators:

```promql
# Prometheus head series count at observation time.
prometheus_tsdb_head_series
```

```promql
# Samples scraped from targets.
scrape_samples_scraped{job="checkout-contract"}
```

```promql
# Scrape duration and target status.
scrape_duration_seconds{job="checkout-contract"}
```

```promql
up{job="checkout-contract"}
```

```promql
# Current Counter series by instance.
count by (instance) (
  checkout_http_requests_total{job="checkout-contract"}
)
```

`prometheus_tsdb_head_series` covers all of Prometheus, not just one job. Also inspect per-metric/per-instance series counts to isolate rollout growth.

## 12. Metric Contract Review Checklist Before Deployment

### Before Merging Code

1. **Metric name:** kept identical with the same meaning? Any unit suffix or prefix change lacking a migration plan?
2. **TYPE:** Counter/Gauge/Histogram unchanged? Did a client library upgrade alter metadata output?
3. **Semantics:** request started or completed? Any change in error/timeout/cancellation rules?
4. **Units:** seconds, bytes, or 0–1 ratio? Which units do alert thresholds expect?
5. **Labels:** any added, removed, renamed, or **normalized value** changes? Any unbounded user/request values?
6. **Label ownership:** owned by app, platform, or relabel? Any `env`, `service`, `job` collisions?
7. **Histogram:** buckets, `le` labels, histogram type, and quantile computation still compatible with existing queries?
8. **No data:** are fixed-label metrics zero-initialized, or emitted only after the first event? Could missing-metric alerts false-fire?
9. **Consumers:** have all dashboards, rules, Alertmanager routes, and downstream readers been checked?
10. **Cardinality:** do projected series counts, churn, scrape duration, and storage costs fit within budget?

### During Rolling Deployment

1. Check `up` and running v1/v2 target counts; do not inspect build info while ignoring scrape health.
2. Inspect raw `/metrics` exposition on at least one instance of each version.
3. Compare query results by `service`, `route`, `code`, and histogram p95.
4. Watch for empty route/label groups, empty selector results, or alerts unexpectedly falling silent.
5. Monitor series/sample counts and scrape duration; watch for dual-publish load.
6. Cross-check against transaction logs/metrics to confirm zero dropped or double-counted traffic.

### After Rollout

1. Verify the entire fleet emits the approved schema.
2. Inspect dashboards across **before–during–after** deployment windows, not merely the latest instant query.
3. Confirm recording/alerting rules no longer reference retired names or labels unintentionally.
4. Remove compatibility layers/dual-publish once safe.
5. Document contract updates, cardinality effects, and lessons learned for future releases.

## 13. Investigation Runbook When a Version Upgrade Drops Metrics

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| `up=1` yet dashboard shows no traffic | Metric name, label, or selector changed | Diff `/metrics` between v1/v2; run raw selector and inspect new labels |
| Traffic by route shows only a fraction of real load | Mixed `route`/`endpoint` fleet | Run `count by(instance)`, filtering `route!=""` and `route=""` |
| Recording rule exists yet stops updating | Empty input vector, wrong aggregation grouping | Evaluate the rule's `expr` directly; check for no-data |
| 5xx alert stops firing after deploy | `code` renamed to `status` or values shifted | Inspect Counter on endpoint and `code=~"5.."` selector |
| p95 latency jumps/drops 1,000x | Milliseconds ↔ seconds mix-up | Inspect metric name, units, exporter code, and thresholds |
| Counter rate suddenly turns empty | New series lacks enough samples, labels changed, target lost | Check `up`, `count_over_time`, scrape interval, and labels |
| TSDB series surge during rollout | Added `version`, dual-publish, dynamic labels | Check metric-family counts, head series, and churning labels |
| Query doubles counts after migration | Summing both old and new metrics for the same event | Separate sources; query only one canonical source at a time |
| Duplicate label errors after `labeldrop` | Two distinct series collapsed onto one identity | Fix instrumentation/relabeling; Prometheus does not sum samples |
| `up=0` or target vanishes | Endpoint/network/discovery failure, not necessarily schema drift | Check target scrapes and relabeling before blaming metric contracts |

**Practical debugging sequence:**

1. **Isolate the version:** use inventory or `checkout_build_info` to pinpoint which release changed the signal.
2. **Compare the source:** diff metric names, TYPE, HELP, sample labels, and example values on `/metrics` between v1 and v2.
3. **Verify the pipeline:** `/targets`, `up`, discovery, `relabel_configs`, and `metric_relabel_configs`—did anything rewrite labels?
4. **Test raw queries:** query without aggregation to confirm series exist; only then run `rate`, `sum by`, or `histogram_quantile`.
5. **Assess data quality:** enough samples, missing series, or duplicates/double-counting during parallel runs?
6. **Restore the contract:** restore a compatible schema or execute a clean migration rather than merely tweaking Grafana panel colors.
7. **Verify post-fix:** re-check error rates, SLOs, rules, alerts, Grafana, and TSDB cost; codify the case as a regression test.

## 14. Self-Assessment Exercises

### Exercise 1 — Identifying Compatible Changes

Evaluate these five changes:

1. v2 keeps `checkout_http_requests_total{route,method,code}` while the Counter grows faster due to higher traffic.
2. v2 changes `route="/orders/{id}"` to `route="/orders/:id"`.
3. v2 adds a `git_sha` label to every request metric.
4. v2 edits HELP from "HTTP requests handled" to "Completed HTTP requests," with unchanged logic.
5. v2 keeps `checkout_request_duration_seconds` but starts emitting milliseconds.

**Suggested answers:** (1) compatible; (2) breaking change on label values; (3) changes series identity and creates churn; (4) usually non-breaking if merely clarifying accurate semantics; (5) severe semantic breaking change due to unit mismatch with metric name.

### Exercise 2 — Explaining Missing Dashboard Traffic During Rollout

Out of 10 checkout replicas, 6 v1 replicas emit `route` and 4 v2 replicas emit `endpoint`. The dashboard query is:

```promql
sum by (service, route) (
  rate(checkout_http_requests_total{route="/orders/{id}"}[5m])
)
```

**Question:** Does the dashboard reflect full traffic? How do you verify?

**Suggested answer:** No: `route="/orders/{id}"` only matches series carrying `route`, skipping v2 replicas lacking it. Compare raw metrics and target counts by label:

```promql
count by (instance) (checkout_http_requests_total{route!=""})
```

```promql
count by (instance) (checkout_http_requests_total{endpoint!=""})
```

Check `up` and per-version data; never blindly merge two schemas unless sure they do not double-count overlapping events.

### Exercise 3 — Choosing a Migration Strategy

A team wants to replace `checkout_processing_time_milliseconds` with `checkout_request_duration_seconds`. Propose the steps:

1. Publish the new contract with unit seconds, exact definition, metric type, and standardized labels.
2. Test both old and new metrics in staging; verify unit conversion and schema.
3. Prepare updated dashboards/rules and define any needed dual-publish or compatibility window.
4. Roll out gradually, compare values, and avoid summing two measurements of the same event.
5. Retire the old metric once zero consumers remain, without deleting TSDB history.

**A complete answer** should explain why you cannot simply keep the `_milliseconds` name while switching values to seconds, and why queries cannot average p95 values from two differently scaled histograms.

### Exercise 4 — Writing a Contract Test

Building on the lab, add assertions ensuring:

- HTTP Counter samples **always** have exact label keys `route`, `method`, and `code`.
- No HTTP Counter sample contains `request_id` or `endpoint`.
- `checkout_build_info` may vary in `version` **without changing** request metric schemas.

**Hint:** iterate over samples from `text_string_to_metric_families`, compare `set(sample.labels.keys())` against expected sets, and fail on drift. Use fixtures exercising both success and 5xx paths so no label child is missed.

### Exercise 5 — Post-Release Monitoring

Suppose after deployment, TSDB head series jump by 30% and latency dashboards show a group missing `route`. Choose the first investigative steps.

**Hint:** inspect one v1 and one v2 target at `/metrics`; compare metric names, labels, and build info to verify whether `route` changed; then run `count by(instance,route)` and `prometheus_tsdb_head_series`. Resource growth may stem from dual-publish or label changes, though evidence is needed before blaming it solely—rule out traffic shifts and unrelated jobs too.

## 15. Conclusion: Metric Schemas Are APIs Requiring Maintenance

Keeping names and label sets consistent **is not about making every version emit identical numbers**, but about ensuring data across versions can be queried, aggregated, and alerted under **one shared contract**. Metric name, type, unit, meaning, label keys, and value domains all belong to that contract. When schemas remain stable, Pod replacements, scaling replicas, or deploying v2 simply adds expected per-target series while PromQL, Grafana, and recording/alerting rules monitor the service smoothly across releases.

Whenever an incompatible change is unavoidable, follow **inventory consumers → define new schema → bounded compatibility layer → migrate queries/rules → verify mixed fleet → retire old contract**. At every stage, monitor for missing data, double-counting, cardinality spikes, and TSDB cost. Treating metrics like versioned APIs with regression tests keeps Prometheus a trustworthy source of operational truth as your system evolves.
