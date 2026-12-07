# Writing a Query Ladder from Selector to Aggregation and Metadata Label Enrichment

## 1. Project Problem Statement: From Business Questions to Verifiable PromQL

You are responsible for observing an e-commerce platform using **Prometheus** to scrape applications and **kube-state-metrics** to gather Kubernetes context. Operators want to know request rates, error ratios, and p95 latency for two services, which team owns each service, and which node/availability zone each Pod runs in when an incident happens.

Application business metrics initially carry only `namespace`, `service`, `pod`, `route`, and `status`. Kubernetes metadata metrics provide `node`, `label_team`, and `label_topology_kubernetes_io_zone`. Your task is not simply writing a short one-liner query: you must design **a testable, layered query suite** that avoids double counting, prevents silent data loss when metadata is missing, and avoids many-to-many errors.

This is a **Comprehensive Hands-On Project** in the **OBSERVABILITY_METRICS_PROMETHEUS** module, connecting scraping, discovery/relabeling, labels, PromQL, recording/alerting rules, TSDB, Grafana, and cardinality cost. The exact topic is: **Writing a query ladder from selector to aggregation and metadata label enrichment**.

### 1.1. Deliverables and Objectives

Learners must build:

1. Selectors matching only production environment series without accidentally matching staging namespaces.
2. Request rate queries per `namespace/service/pod` and per `service/status`.
3. Aggregations for traffic, error rate, and error ratio preserving grouping labels.
4. A p95 latency query from a **classic histogram** (when buckets exist) and explanation of sparse-sample cases.
5. Queries enriching `node` from `kube_pod_info` using `on(namespace,pod) group_left(node)`.
6. Queries enriching `team` from `kube_pod_labels`, normalizing label names with `label_replace` when needed.
7. Queries extending to `zone` from `kube_node_labels` and aggregating by team/zone.
8. Verification queries checking RHS uniqueness, missing metadata, label conflicts, and series/cardinality budgets.
9. Recording rules for reuse in Grafana and alerting without repeating expensive joins.
10. Unit tests with deterministic finite fixtures and hand-calculable numeric results, plus a live operational checklist.

### 1.2. Why Not Jump Straight to One Long Query?

A PromQL expression returning an empty vector could result from a wrong selector, missing samples in the window, a vector matching error, missing metadata, or zero traffic. Writing a monolithic multi-layer query upfront makes it hard to tell which layer failed.

The project workflow is:

~~~mermaid
flowchart LR
    A["Verify data contracts"] --> B["Selectors / inspect labels"]
    B --> C["rate / increase per series"]
    C --> D["sum by: traffic and errors"]
    D --> E["Vector matching with metadata"]
    E --> F["Team/node/zone aggregations"]
    F --> G["Recording rules"]
    G --> H["promtool tests"]
    H --> I["Grafana panels / alerting"]
    I --> J["Reconcile and query cost"]
~~~

**Principle:** every step has a clear invariant and an independent verification query. Never use `or vector(0)` to hide empty datasets when the contract expects real series.

## 2. Environment Context and Hand-Calculable Dataset

### 2.1. Lab Topology

Assume a Kubernetes cluster `cluster="retail-east"`, namespace `shop-prod`, two services, and three Pods:

| Pod | Namespace | Service | Node | Team | Zone |
| --- | --- | --- | --- | --- | --- |
| `checkout-a` | `shop-prod` | `checkout` | `node-east` | `commerce` | `zone-a` |
| `checkout-b` | `shop-prod` | `checkout` | `node-west` | `commerce` | `zone-b` |
| `payment-a` | `shop-prod` | `payment` | `node-east` | `billing` | `zone-a` |

Short Pod names are fixture conveniences for readability; real deployments often use long Deployment hash suffixes. `team`/`zone` labels originate from Kubernetes metadata and are not present directly on application time series. Data can be simulated using `promtool test rules`; no edits to production manifests are needed.

### 2.2. Metrics and Semantics

Assume the application exports this Counter:

~~~promql
demo_http_requests_total{
  namespace="shop-prod",
  service="checkout",
  pod="checkout-a",
  route="/checkout",
  status="200"
}
~~~

`demo_http_requests_total` is a **synthetic metric in this lesson**, not a built-in metric. In Java/Spring Boot, actual HTTP metrics might be `http_server_requests_seconds_count` with labels `uri/status/method`; before running in a real environment, inspect actual exporter output and update names/labels accordingly.

Kubernetes supplies these info gauges:

~~~promql
kube_pod_info{namespace="shop-prod",pod="checkout-a",node="node-east"}
~~~

~~~promql
kube_pod_labels{namespace="shop-prod",pod="checkout-a",label_team="commerce"}
~~~

~~~promql
kube_node_labels{node="node-east",label_topology_kubernetes_io_zone="zone-a"}
~~~

Info gauges typically carry **value 1** and several metadata labels (UID, IP, kubelet metadata, etc.). Verify that each metric/label exists in your kube-state-metrics version and check `--metric-labels-allowlist` for permitted Pod/Node labels. `kube_pod_info` carries `node`; `kube_pod_labels` emits `label_*` labels only per the allowlist, **not `label_team` by default**.

### 2.3. Steady 10-Minute Traffic Baseline

Assume counters increase steadily each minute with zero restarts and no missed scrapes:

| Pod | 2xx per min | 5xx per min | Total per min | Total requests/s | 5xx/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| checkout-a | 60 | 6 | 66 | 1.10 | 0.10 |
| checkout-b | 120 | 12 | 132 | 2.20 | 0.20 |
| payment-a | 30 | 3 | 33 | 0.55 | 0.05 |
| **Total** | **210** | **21** | **231** | **3.85** | **0.35** |

Hand calculation by service:

- `checkout`: `(60+120+6+12)/60 = 3.30 requests/s`, `(6+12)/60 = 0.30 errors/s`, error ratio `18/198 ≈ 9.0909%`.
- `payment`: `(30+3)/60 = 0.55 requests/s`, `3/60 = 0.05 errors/s`, error ratio `3/33 ≈ 9.0909%`.
- By `team`: commerce = 3.30 requests/s, billing = 0.55 requests/s.
- By `zone`: zone-a = 1.10 + 0.55 = **1.65 requests/s**, zone-b = **2.20 requests/s**.

Deterministic baseline numbers help spot double counting. If a query returns checkout=6.60/s, suspect duplicated HA scrape series or repeated metadata joins; if it drops to 1.10/s, suspect `checkout-b` was dropped by a selector or missing RHS metadata.

### 2.4. From Sample Data to Production

In production, Counters reset on Pod restarts, series turn stale, scrape intervals vary, traffic fluctuates, and Pods autoscale. The numbers above are **an oracle for this fixture**; never hardcode static numbers into production dashboards.

`namespace` and `pod` labels on application metrics must genuinely exist: often they are attached via scrape target relabeling rather than inside the exporter. `service` may come from the app or relabeling; check for collisions with Prometheus-injected or external labels. Never assume app metrics from a Pod automatically carry the exact same label schema as `kube_pod_info`.

## 3. Stage 0 — Exploring Data and Verifying Label Contracts

### 3.1. Four Questions Before Writing PromQL

**First:** Where are you querying? Local Prometheus, Thanos/Mimir, or a Grafana data source can expose identical metric names with different tenants, labels, and HA deduplication rules.

**Second:** What are the exact identifying keys? `namespace, pod` uniquely identifies a Pod in a single cluster, yet is **insufficient** when a backend stores multiple clusters with colliding Pod names. Add `cluster` to both sides of the join in that case.

**Third:** Do series have the expected names and types? `demo_http_requests_total` is a Counter, while `kube_pod_info`/`kube_pod_labels` are info Gauges. Never apply `rate()` to metadata Gauges.

**Fourth:** Is enough history present for `rate(...[5m])`? At least two matching samples are needed inside the range window. Instant queries right after starting a lab can return an empty vector even though the exporter works.

### 3.2. Bounded Metric and Label Discovery

~~~promql
demo_http_requests_total{namespace="shop-prod"}
~~~

~~~promql
count by(namespace,service,pod,status) (
  demo_http_requests_total{namespace="shop-prod"}
)
~~~

~~~promql
count by(namespace,pod,node) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

~~~promql
count by(namespace,pod,label_team) (
  kube_pod_labels{namespace="shop-prod",label_team!=""}
)
~~~

Run each query in Prometheus expression browser or Grafana Explore over a short window. Never start with `{__name__=~".+"}` across an entire TSDB under heavy load; broad wildcard queries spike query memory and CPU.

### 3.3. Verify Scraping Before Business Queries

~~~promql
up{job=~".*checkout.*"}
~~~

The `job` name is illustrative; get exact job names from the Targets/Service Discovery API of your backend. `up=1` proves target scraping succeeded, **not** that business metrics exist. `up=0` differs from a missing `up` series (undiscovered or stale target).

~~~promql
scrape_samples_scraped{job=~".*checkout.*"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job=~".*checkout.*"}
~~~

If the exporter emits a metric but Prometheus lacks it, inspect `metric_relabel_configs` and target labels. Do not copy `service="checkout"` from an app metric into an `up` selector unless target relabeling actually applies `service` to targets.

### 3.4. Scope to Cluster Before Joining

In a multi-cluster store:

~~~promql
demo_http_requests_total{
  cluster="retail-east",
  namespace="shop-prod"
}
~~~

And RHS:

~~~promql
kube_pod_info{
  cluster="retail-east",
  namespace="shop-prod"
}
~~~

When both sides carry `cluster`, always consider `on(cluster,namespace,pod)` rather than joining by `pod` alone. If app metrics lack `cluster` while KSM has it, fix instrumentation/scrape external labels or scrape architecture — **never** hardcode `cluster="retail-east"` onto unverified sources.

## 4. Stage 1 — Filtering Series by Selector Without Miscounting

### 4.1. Four Matcher Operators

| Matcher | Example | Meaning |
| --- | --- | --- |
| `=` | `namespace="shop-prod"` | Exact match |
| `!=` | `status!="200"` | Not equal; can also match missing labels |
| `=~` | `status=~"5.."` | RE2 full-string regex match |
| `!~` | `route!~"/internal/.*"` | Negative regex match; may include missing labels |

Prometheus label regex matchers are **full-string anchored**. `5..` matches three-character codes starting with `5`, such as `500`/`502`/`503`; `checkout|payment` selects strictly those two services.

### 4.2. Narrowing a Metric Family to the Analysis Set

~~~promql
demo_http_requests_total{namespace="shop-prod"}
~~~

This is a **cumulative Counter**, not requests/s. Each distinct combination of `pod,route,status` is a time series.

~~~promql
demo_http_requests_total{
  namespace="shop-prod",
  service="checkout",
  status=~"5.."
}
~~~

In the fixture, only two 5xx series remain (`checkout-a` and `checkout-b`). Never write `status!="200"` and call it “5xx”, because 3xx/4xx or series missing `status` would be misclassified.

### 4.3. Constraining Scope and Checking Required Labels

~~~promql
count by(namespace,service,pod,status) (
  demo_http_requests_total{namespace="shop-prod"}
)
~~~

This returns time series counts per label combination, **not** request counts. If `service` or `pod` is missing, investigate instrumentation or target relabeling.

A global query:

~~~promql
demo_http_requests_total{service="checkout"}
~~~

may match staging and production or multiple clusters. In a multi-cluster backend, include `cluster` on both sides and retain it in `by`/`on`.

### 4.4. Empty/Missing Labels Do Not Equal 0

`label_team=~".*"` can match series that have no `label_team` at all. To require a genuinely non-empty metadata label:

~~~promql
kube_pod_labels{
  namespace="shop-prod",
  label_team!=""
}
~~~

If no data returns, inspect the kube-state-metrics allowlist and scrape targets. Do not inject `team="unknown"` before measuring missing-metadata rates.

## 5. Stage 2 — `rate`/`increase` Before Aggregation

### 5.1. Wrong: Summing Raw Counters

~~~promql
sum by(namespace,service) (
  demo_http_requests_total{namespace="shop-prod"}
)
~~~

Each Pod's Counter starts at zero at a different time and resets on Pod restarts. A sum of raw Counters **is not throughput**; a single Pod restart makes the total drop sharply.

### 5.2. Right: `rate()` Each Series, Then `sum()`

~~~promql
sum by(namespace,service,pod) (
  rate(
    demo_http_requests_total{namespace="shop-prod"}[5m]
  )
)
~~~

Expected per Pod:

| pod | requests/s |
| --- | ---: |
| checkout-a | 1.10 |
| checkout-b | 2.20 |
| payment-a | 0.55 |

Apply `rate()` **before** `sum()` so Counter resets are handled per series. Summing raw Counters first lets another Pod's traffic growth mask one Pod's reset.

### 5.3. Error Throughput per Pod

~~~promql
sum by(namespace,service,pod) (
  rate(
    demo_http_requests_total{
      namespace="shop-prod",
      status=~"5.."
    }[5m]
  )
)
~~~

Expected: `checkout-a = 0.10 errors/s`, `checkout-b = 0.20 errors/s`, `payment-a = 0.05 errors/s`. This is errors per second, not error percentage.

### 5.4. `increase()` Over a Time Window

~~~promql
sum by(namespace,service) (
  increase(
    demo_http_requests_total{
      namespace="shop-prod"
    }[5m]
  )
)
~~~

With steady fixture increments scraped every minute: `checkout = 3.30 × 300 = 990` requests/5m, `payment = 0.55 × 300 = 165`. In real systems, `increase` extrapolates across window boundaries, yielding fractional values that need not match integer ground-truth request counts exactly. Application tests compare snapshot deltas; PromQL tests require justified tolerance.

### 5.5. `rate` and `irate` Serve Different Purposes

~~~promql
rate(demo_http_requests_total{namespace="shop-prod"}[5m])
~~~

~~~promql
irate(demo_http_requests_total{namespace="shop-prod"}[5m])
~~~

`rate` averages across samples in the window and is smoother for dashboards and alerts. `irate` uses only the last two samples, revealing spikes while being much noisier; avoid it as a default stable alerting condition. Both require at least two samples in the window.

### 5.6. Counter Resets and Series Staleness

~~~promql
sum by(namespace,service,pod) (
  resets(
    demo_http_requests_total{namespace="shop-prod"}[30m]
  )
)
~~~

Do not misinterpret rollout resets as negative traffic. When a Pod disappears from service discovery, its series becomes stale and vanishes from instant queries; `rate()` does not emit 0 for a vanished Pod.

## 6. Stage 3 — `sum by`, `without`, `topk`, and Error Ratio

### 6.1. Traffic Rate by Service

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Fixture: `checkout = 3.30/s`, `payment = 0.55/s`. This outputs one series per `namespace/service` when sufficient samples exist.

### 6.2. Grouping by Status or Route

~~~promql
sum by(namespace,service,status) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

~~~promql
sum by(namespace,service,route) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

These breakdowns remain reliable only if `route` is a normalized template like `/orders/{id}`, not raw order IDs or request IDs.

### 6.3. Why `by` Is Usually Easier to Audit Than `without`

~~~promql
sum without(pod,instance,route,status,job) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

If new labels like `container`, `endpoint`, or `version` appear later, `without` silently retains them and multiplies series per service. For queries with fixed output contracts, prefer:

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

In multi-cluster backends, use `by(cluster,namespace,service)` to prevent mixing clusters.

### 6.4. Top 2 Pods by Requests/s

~~~promql
topk(
  2,
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
~~~

Expected: `checkout-b` 2.20/s, `checkout-a` 1.10/s. `topk(2, ...)` returns the global top 2 across the selected set, **not top 2 per namespace**. For top 2 per namespace, use:

~~~promql
topk by(namespace) (
  2,
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total[5m])
  )
)
~~~

In range queries, returned series membership can vary across steps.

### 6.5. `count` Is Not `sum`

~~~promql
count by(namespace,service) (
  demo_http_requests_total{namespace="shop-prod"}
)
~~~

With two status series per Pod, `checkout` = **4 series** and `payment` = **2 series**. Never report “4 requests”. To count Pods with active rate data, apply `count` after grouping by `pod`:

~~~promql
count by(namespace,service) (
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
~~~

Pods lacking enough samples for `rate` are excluded, unlike Kubernetes Pod inventory counts.

### 6.6. Error Ratio by Service

~~~promql
sum by(namespace,service) (
  rate(
    demo_http_requests_total{
      namespace="shop-prod",
      status=~"5.."
    }[5m]
  )
)
/
on(namespace,service)
sum by(namespace,service) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Both services yield roughly **0.090909** (0–1 ratio), or **9.09%** when multiplied by 100. Grafana offers unit `percentunit` for 0–1 values, or `percent` if multiplied by 100 in PromQL; never apply both and display 909%.

**Caution:** if no 5xx series exists at all, the numerator becomes an empty vector → the error ratio turns empty rather than 0. If denominator = 0, the ratio must not be treated as a valid 0%. Define clear policies for *no traffic* and *missing error counter*.

### 6.7. Conditional Zero-Fill Without Masking No Traffic

To return 0 when **traffic is positive yet no error series exists**, write it cleanly (best split into recording rules):

~~~promql
(
  (
    sum by(namespace,service) (
      rate(demo_http_requests_total{
        namespace="shop-prod",status=~"5.."
      }[5m])
    )
    /
    on(namespace,service)
    sum by(namespace,service) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  and on(namespace,service)
  (
    sum by(namespace,service) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    ) > 0
  )
)
or on(namespace,service)
(
  0 *
  (
    sum by(namespace,service) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    ) > 0
  )
)
~~~

Behavior:

- LHS returns the ratio when both numerator and denominator exist and total rate > 0.
- RHS returns **0** strictly for services with positive total rate when 5xx series are absent.
- Zero traffic or completely missing metrics → **No data**; telemetry outages are not masked as 0%.

This expression is verbose and computes the denominator three times; move base rates to recording rules in production. Always enforce a minimum request volume threshold before evaluating SLO error ratios, since a single error at low traffic creates wild ratio swings.

## 7. Stage 4 — Latency: Histogram p95 Is Not the Average of Pod p95s

### 7.1. Duration Metric Contract

With a **classic histogram**:

~~~promql
demo_http_request_duration_seconds_bucket{
  namespace="shop-prod",
  service="checkout",
  pod="checkout-a",
  route="/checkout",
  le="0.5"
}
~~~

each bucket Counter records **cumulative** observations ≤ `le`. Histograms also emit `_sum` and `_count`; these do not exist if instrumentation only exposes a Summary or disables histogram buckets.

### 7.2. p95 by Service

~~~promql
histogram_quantile(
  0.95,
  sum by(namespace,service,le) (
    rate(
      demo_http_request_duration_seconds_bucket{
        namespace="shop-prod"
      }[5m]
    )
  )
)
~~~

Correct order: `rate(_bucket[5m])` → `sum by(namespace,service,le)` → `histogram_quantile(0.95,...)`. Dropping `le` from classic histogram aggregation prevents reconstructing the distribution. The output is in **seconds** when metrics are recorded in seconds.

### 7.3. Wrong: Averaging Per-Pod p95 Values

Avoid:

~~~promql
avg by(namespace,service) (
  histogram_quantile(
    0.95,
    rate(
      demo_http_request_duration_seconds_bucket{
        namespace="shop-prod"
      }[5m]
    )
  )
)
~~~

Calculating quantiles per Pod gives each Pod's local p95, yet **averaging those p95s does not equal service-wide request p95**; busy and quiet Pods get equal weight. Aggregate bucket rates across the service first as in Section 7.2.

### 7.4. Mean Latency vs p95

~~~promql
sum by(namespace,service) (
  rate(
    demo_http_request_duration_seconds_sum{
      namespace="shop-prod"
    }[5m]
  )
)
/
sum by(namespace,service) (
  rate(
    demo_http_request_duration_seconds_count{
      namespace="shop-prod"
    }[5m]
  )
)
~~~

This gives mean seconds/request when count > 0, not p95. Apply a No data policy when histogram data is absent or observations equal zero.

### 7.5. Native Histograms and Summaries

For native histograms, `histogram_quantile` accepts histogram samples directly from `rate(native_histogram[...])`, without classic `le` bucket labels. For Summaries with `quantile` labels, quantiles cannot be summed or averaged across Pods. This project uses **classic histograms** to practice preserving `le` during aggregation and metadata joins.

## 8. Stage 5 — Enriching `node` from `kube_pod_info`

### 8.1. What Shape Is This Vector Matching Problem?

After Section 5.2, the left-hand side (LHS) has **one rate series per Pod**:

~~~text
{namespace="shop-prod",pod="checkout-a",service="checkout"} 1.10
{namespace="shop-prod",pod="checkout-b",service="checkout"} 2.20
{namespace="shop-prod",pod="payment-a",service="payment"} 0.55
~~~

The right-hand side (RHS):

~~~text
kube_pod_info{namespace="shop-prod",pod="checkout-a",node="node-east",uid="..."} 1
kube_pod_info{namespace="shop-prod",pod="checkout-b",node="node-west",uid="..."} 1
kube_pod_info{namespace="shop-prod",pod="payment-a",node="node-east",uid="..."} 1
~~~

We want to **keep the numeric value** from LHS and attach `node` from RHS. Because the info gauge equals 1, multiplying `*` preserves the LHS rate when metadata is valid.

### 8.2. Preserve the Pod Dimension Before Joining

~~~promql
sum by(namespace,service,pod) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

Aggregating too early:

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{namespace="shop-prod"}[5m])
)
~~~

drops `pod`. Without `pod`, you cannot safely join against `kube_pod_info`; redesign earlier stages to keep the join key intact.

### 8.3. Verify Metadata RHS Key Uniqueness

~~~promql
count by(namespace,pod) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

Each `namespace,pod` should have **exactly one** series; however, HA kube-state-metrics scraping, stale labels, node/UID changes, or colliding clusters can produce duplicates. Deduplicate identical mappings with:

~~~promql
max by(namespace,pod,node) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

**Important:** if one Pod simultaneously holds **two different `node` labels**, the expression above still yields two series for that `namespace,pod`, causing `group_left` to fail with a duplicate RHS error. Never “fix” this using `max by(namespace,pod)` because that drops the `node` label you need to enrich.

After deduplicating identical mappings, assert uniqueness:

~~~promql
count by(namespace,pod) (
  max by(namespace,pod,node) (
    kube_pod_info{namespace="shop-prod"}
  )
) > 1
~~~

This must return empty for the RHS key to be unique. If any series appear, investigate Pod name reuse, stale metadata, missing multi-cluster keys, or duplicated exporters — never ignore the error.

### 8.4. Formula for Enriching `node`

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
*
on(namespace,pod) group_left(node)
(
  max by(namespace,pod,node) (
    kube_pod_info{namespace="shop-prod"}
  )
)
~~~

Breakdown:

- `*` is vector-vector multiplication, multiplying LHS rates by the RHS info gauge 1.
- `on(namespace,pod)` matches solely on those two shared labels, ignoring `service`, `status`, `uid`, `instance`, etc.
- `group_left(node)` allows multiple LHS series to match one RHS series and **copies the `node` label from RHS** into the output.
- One RHS series per key is mandatory; `group_left` **forbids** multiple RHS series sharing a join key.
- If a Pod lacks RHS metadata, that Pod **disappears from the inner join result** (it does not become `node="unknown"` automatically).

Sample output:

| pod | service | node | requests/s |
| --- | --- | --- | ---: |
| checkout-a | checkout | node-east | 1.10 |
| checkout-b | checkout | node-west | 2.20 |
| payment-a | payment | node-east | 0.55 |

### 8.5. From Enriched Pods to Traffic by Node

~~~promql
sum by(namespace,node) (
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  *
  on(namespace,pod) group_left(node)
  (
    max by(namespace,pod,node) (
      kube_pod_info{namespace="shop-prod"}
    )
  )
)
~~~

Expected: `node-east = 1.65 requests/s`, `node-west = 2.20 requests/s`.

To break down by both node and service, change the outer sum to `sum by(namespace,service,node)`; remember this reflects traffic for **selected applications**, not total node CPU or every workload on the node.

### 8.6. Why Not `group_right(node)`?

The LHS holds business metric series (which may split by `service/route/status`), whereas the RHS holds **one info series per Pod**, and we want to pull a label from RHS. `group_left(node)` indicates higher or equal cardinality on the left. `group_right` expresses the opposite cardinality direction and does not fit here.

When sides are strictly 1:1 and no extra label needs copying from RHS, `on(...)` without a group modifier suffices. When adding `node` from RHS, `group_left(node)` is standard.

## 9. Stage 6 — Enriching `team` and Standardizing Label Names

### 9.1. Pod Labels Metadata Source

kube-state-metrics can emit:

~~~promql
kube_pod_labels{
  namespace="shop-prod",
  pod="checkout-a",
  label_team="commerce"
}
~~~

Its value is typically gauge 1. `label_team` **appears only if permitted via `--metric-labels-allowlist`**; never fabricate `team` from Pod names. Each Pod should carry one authoritative team label per Kubernetes policy.

### 9.2. Deduplicating Mappings and Detecting Multi-Team Conflicts

~~~promql
max by(namespace,pod,label_team) (
  kube_pod_labels{
    namespace="shop-prod",
    label_team!=""
  }
)
~~~

Check key uniqueness:

~~~promql
count by(namespace,pod) (
  max by(namespace,pod,label_team) (
    kube_pod_labels{
      namespace="shop-prod",
      label_team!=""
    }
  )
) > 1
~~~

Result must be empty if each Pod maps to one team. If two teams appear for one key due to stale label transitions or unseparated clusters, fix **data identity** rather than picking one arbitrarily.

### 9.3. Joining `team` Keeping `label_team`

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
*
on(namespace,pod) group_left(label_team)
(
  max by(namespace,pod,label_team) (
    kube_pod_labels{
      namespace="shop-prod",
      label_team!=""
    }
  )
)
~~~

In the fixture:

| service | pod | label_team | requests/s |
| --- | --- | --- | ---: |
| checkout | checkout-a | commerce | 1.10 |
| checkout | checkout-b | commerce | 2.20 |
| payment | payment-a | billing | 0.55 |

### 9.4. Aggregating by Team

~~~promql
sum by(namespace,label_team) (
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  *
  on(namespace,pod) group_left(label_team)
  (
    max by(namespace,pod,label_team) (
      kube_pod_labels{
        namespace="shop-prod",
        label_team!=""
      }
    )
  )
)
~~~

Expected: `commerce = 3.30/s`, `billing = 0.55/s`. If post-join totals fall below 3.85/s, a Pod is likely missing team metadata and got dropped.

### 9.5. Renaming `label_team` to `team` with `label_replace`

If dashboards expect `team` rather than KSM's `label_team` prefix:

~~~promql
label_replace(
  kube_pod_labels{
    namespace="shop-prod",
    label_team!=""
  },
  "team",
  "$1",
  "label_team",
  "(.+)"
)
~~~

This keeps the gauge value intact while creating/overwriting `team` on regex matches. Joining cleanly:

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
*
on(namespace,pod) group_left(team)
(
  max by(namespace,pod,team) (
    label_replace(
      kube_pod_labels{
        namespace="shop-prod",
        label_team!=""
      },
      "team", "$1", "label_team", "(.+)"
    )
  )
)
~~~

Output carries `team="commerce"` / `team="billing"`. Still verify uniqueness over `namespace,pod` after renaming. **Never** use `label_replace` to forge identity when Pod/namespace metadata is missing on app metrics.

### 9.6. `label_join` Only Concatenates Labels, It Does Not Join Series

~~~promql
label_join(
  sum by(namespace,service) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  ),
  "service_key", "/",
  "namespace", "service"
)
~~~

Output gains `service_key="shop-prod/checkout"` or `"shop-prod/payment"`. `label_join` **only concatenates labels already on the same series**; it never looks up metadata from another metric. Do not confuse it with arithmetic vector matching `on(...) group_left(...)`.

## 10. Stage 7 — Extending to Availability Zone via `kube_node_labels`

### 10.1. Why Two Matching Hops Are Needed

App metrics have `namespace/pod`, `kube_pod_info` maps Pod → `node`, and `kube_node_labels` maps `node` → zone label. The chain is:

~~~mermaid
flowchart LR
    A["Request rate<br/>namespace + pod"] -->|"on(namespace,pod)"| P["kube_pod_info<br/>pod → node"]
    P --> N["Request rate + node"]
    N -->|"on(node)"| L["kube_node_labels<br/>node → zone"]
    L --> Z["Request rate + node + zone"]
    Z --> S["sum by(zone)"]
~~~

You cannot join application rates straight to `kube_node_labels` if app metrics lack a shared node key.

### 10.2. Verify KSM Exposes Zone Labels

~~~promql
kube_node_labels{
  label_topology_kubernetes_io_zone!=""
}
~~~

kube-state-metrics converts the Kubernetes label `topology.kubernetes.io/zone` to Prometheus label `label_topology_kubernetes_io_zone` **only when enabled in the allowlist**. If absent, check KSM flags/allowlist rather than assuming all nodes belong to one zone.

Verify RHS uniqueness after deduplicating identical scrapes:

~~~promql
count by(node) (
  max by(node,label_topology_kubernetes_io_zone) (
    kube_node_labels{
      label_topology_kubernetes_io_zone!=""
    }
  )
) > 1
~~~

Must return empty when each node maps to one zone. In multi-cluster stores where node names repeat, include `cluster` on both sides.

### 10.3. Enriching Zone After `node` Is Attached

~~~promql
(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{
        namespace="shop-prod"
      }[5m])
    )
  )
  *
  on(namespace,pod) group_left(node)
  (
    max by(namespace,pod,node) (
      kube_pod_info{namespace="shop-prod"}
    )
  )
)
*
on(node) group_left(label_topology_kubernetes_io_zone)
(
  max by(node,label_topology_kubernetes_io_zone) (
    kube_node_labels{
      label_topology_kubernetes_io_zone!=""
    }
  )
)
~~~

These are two chained `*` operations with **different join keys**: hop one attaches `node`, hop two attaches zone via `node`. Do not include `namespace,pod` in the second `on(...)` because `kube_node_labels` has neither label.

### 10.4. Total by Zone

~~~promql
sum by(label_topology_kubernetes_io_zone) (
  (
    (
      sum by(namespace,service,pod) (
        rate(demo_http_requests_total{
          namespace="shop-prod"
        }[5m])
      )
    )
    * on(namespace,pod) group_left(node)
    (
      max by(namespace,pod,node) (
        kube_pod_info{namespace="shop-prod"}
      )
    )
  )
  * on(node) group_left(label_topology_kubernetes_io_zone)
  (
    max by(node,label_topology_kubernetes_io_zone) (
      kube_node_labels{
        label_topology_kubernetes_io_zone!=""
      }
    )
  )
)
~~~

Expected: `zone-a = 1.65 requests/s`, `zone-b = 2.20 requests/s`. To break down by service and zone, change the outer grouping to `sum by(namespace,service,label_topology_kubernetes_io_zone)`.

### 10.5. Multi-Cluster Warning: Node Names Are Not Globally Unique

Two clusters can both have a node named `node-east`. If a Thanos/Mimir query spans clusters and `kube_node_labels` holds two `node-east` series with different zones, `on(node)` fails or picks ambiguously.

Correct when both sides carry an authoritative `cluster` label:

~~~promql
on(cluster,node) group_left(label_topology_kubernetes_io_zone)
~~~

In the prior Pod join, likewise use `on(cluster,namespace,pod)` and preserve `cluster` in `sum by`. **Never invent a `cluster` label speculatively from a data source name** and attach it to unverified series.

### 10.6. Adding Context to Classic Histogram p95

To compute p95 by node or zone, enrich **per-Pod bucket rates** first, then aggregate buckets keeping `le`, and finally call `histogram_quantile`:

~~~promql
histogram_quantile(
  0.95,
  sum by(namespace,service,node,le) (
    (
      sum by(namespace,service,pod,le) (
        rate(demo_http_request_duration_seconds_bucket{
          namespace="shop-prod"
        }[5m])
      )
    )
    * on(namespace,pod) group_left(node)
    (
      max by(namespace,pod,node) (
        kube_pod_info{namespace="shop-prod"}
      )
    )
  )
)
~~~

This computes p95 **by node and service**. For p95 by zone, chain `kube_node_labels` before `sum by(namespace,service,label_topology_kubernetes_io_zone,le)`. **Never compute per-Pod p95 and average across a zone.** Native histograms use different syntax; do not assume classic `le` works for every histogram format.

## 11. Stage 8 — Complete Query Suite and Output Contracts

### 11.1. Questions and Matching Expressions

| Question | Transformation | Output Labels |
| --- | --- | --- |
| Which series exist? | Counter selector | Raw labels |
| Requests/s per Pod? | `rate → sum by(namespace,service,pod)` | namespace/service/pod |
| 5xx errors by service? | `status=~"5.." → rate → sum` | namespace/service |
| Error ratio? | `error rate / total rate` | namespace/service |
| p95 latency? | `rate(_bucket) → sum by(...,le) → histogram_quantile` | namespace/service |
| Which node hosts each Pod? | Per-pod rate `* on(namespace,pod) group_left(node) kube_pod_info` | namespace/service/pod/node |
| Which team owns each Pod? | Per-pod rate `* on(namespace,pod) group_left(label_team) kube_pod_labels` | namespace/service/pod/label_team |
| Traffic by team? | Aggregate enriched Pod rates | namespace/label_team |
| Traffic by zone? | Enrich Pod→Node→Zone, aggregate | zone (or namespace/zone) |
| Which Pods lack metadata? | `unless on(namespace,pod)` | namespace/service/pod |
| Duplicate RHS mappings? | `count by(join key) > 1` | join key |
| Metadata coverage rate? | Base count vs enriched count | By namespace |

This table defines the contract for panels and recording rules; in multi-cluster setups, expand keys with `cluster` everywhere applicable.

### 11.2. Joining Both Team and Node in One Expression

~~~promql
(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{
        namespace="shop-prod"
      }[5m])
    )
  )
  * on(namespace,pod) group_left(node)
  (
    max by(namespace,pod,node) (
      kube_pod_info{namespace="shop-prod"}
    )
  )
)
* on(namespace,pod) group_left(label_team)
(
  max by(namespace,pod,label_team) (
    kube_pod_labels{
      namespace="shop-prod",
      label_team!=""
    }
  )
)
~~~

Output carries both `node` and `label_team` for every Pod present in both metadata metrics. If `checkout-a` loses its team label, it **disappears** even though node info exists — use anti-joins to surface that gap.

### 11.3. Aggregating by Team and Node

~~~promql
sum by(namespace,label_team,node) (
  (
    (
      sum by(namespace,service,pod) (
        rate(demo_http_requests_total{
          namespace="shop-prod"
        }[5m])
      )
    )
    * on(namespace,pod) group_left(node)
    (
      max by(namespace,pod,node) (
        kube_pod_info{namespace="shop-prod"}
      )
    )
  )
  * on(namespace,pod) group_left(label_team)
  (
    max by(namespace,pod,label_team) (
      kube_pod_labels{
        namespace="shop-prod",
        label_team!=""
      }
    )
  )
)
~~~

Expected:

| label_team | node | requests/s |
| --- | --- | ---: |
| commerce | node-east | 1.10 |
| commerce | node-west | 2.20 |
| billing | node-east | 0.55 |

Total equals 3.85/s. If it reads 4.95 or 7.70/s, do not call it a traffic surge; inspect for duplicate scrapes or broken joins.

### 11.4. When Both Node **and** Zone Breakdowns Are Needed

Do not paste a huge nested query into 20 Grafana panels. Long expressions help during learning; in operations, materialize intermediate recording rules with stable output labels and chain lightweight joins on top. Still avoid recording full cross-products like `namespace/service/pod/node/team/zone/status/route` that explode TSDB series and write volume.

### 11.5. Assigning Units per Query

- `rate(requests_total)` → requests/second.
- `increase(requests_total[5m])` → requests over 5 minutes.
- `error_rate/total_rate` → ratio 0–1; use `percentunit` in Grafana.
- `histogram_quantile(0.95,...)` → seconds when buckets are in seconds.
- `count(...)` → number of time series, not requests/s.
- `count by(namespace,pod) (kube_pod_info) > 1` → conflicting key count, not total cluster Pods.

Never assign identical units to error ratio, throughput, and latency simply because all three are floats.

## 12. Stage 9 — Anti-Joins, Missing Labels, and Preventing Double Counting

### 12.1. Finding Pods with Request Rates Missing `kube_pod_info`

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
unless on(namespace,pod)
(
  kube_pod_info{namespace="shop-prod"}
)
~~~

`unless` is a **set operator**; it does not multiply values or use `group_left`. It returns LHS series **lacking a matching RHS key**. Expected on a healthy fixture: empty vector.

If `checkout-b` appears here, check KSM scrape/discovery, Pod inventory, rollout timing, RBAC/allowlist/namespace filters, and labels. Never read this output as `checkout-b` having 0 traffic — it indicates missing metadata.

### 12.2. Finding Pods Missing Team Labels

~~~promql
(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
unless on(namespace,pod)
(
  kube_pod_labels{
    namespace="shop-prod",
    label_team!=""
  }
)
~~~

Any Pod missing `team` in Kubernetes or blocked by the KSM allowlist surfaces here. Separate missing-metadata alerts from app-down/scrape-down alerts; do not auto-page production until owner policies and allowlists are deployed properly.

### 12.3. Comparing Series Counts Before and After Joins

Run both queries:

~~~promql
count(
  sum by(namespace,service,pod) (
    rate(demo_http_requests_total{namespace="shop-prod"}[5m])
  )
)
~~~

~~~promql
count(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  * on(namespace,pod) group_left(node)
  max by(namespace,pod,node) (
    kube_pod_info{namespace="shop-prod"}
  )
)
~~~

Expected: 3 and 3. Dropping to 2 means missing Pod metadata; duplicate RHS causes a **query error** rather than returning 4. Seeing 6 before the join (e.g., undeduplicated HA ingest) must be fixed at ingest/dedup, not disguised with `group_left`.

### 12.4. Wrong: Using `max by(namespace,pod)` to “Fix” Duplicate RHS Nodes

~~~promql
max by(namespace,pod) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

This strips `node`, breaking `group_left(node)` and dropping the label you wanted. When two conflicting mappings share one key, fix identity, metadata staleness, or HA dedup policy, or add an explicit disambiguating key like `cluster`/`uid` **if genuinely present on both sides**.

### 12.5. Conditional `unknown` Fallback

If a dashboard must preserve Pods lacking metadata rather than silently dropping them, an *illustrative* `or` fallback combines enriched and unmatched series:

~~~promql
(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  * on(namespace,pod) group_left(node)
  max by(namespace,pod,node) (
    kube_pod_info{namespace="shop-prod"}
  )
)
or on(namespace,pod)
label_replace(
  (
    sum by(namespace,service,pod) (
      rate(demo_http_requests_total{namespace="shop-prod"}[5m])
    )
  )
  unless on(namespace,pod)
  kube_pod_info{namespace="shop-prod"},
  "node", "unknown", "pod", ".+"
)
~~~

Enriched Pods keep their real node; unmatched Pods receive `node="unknown"`. **Always display a separate metadata-coverage alert** so fallbacks never mask a dead KSM instance. With complex multi-cluster labels, prefer dedicated missing-coverage recording rules over sprawling inline fallback queries.

### 12.6. Never Use `or vector(0)` Blindly

~~~promql
sum(rate(demo_http_requests_total[5m])) or vector(0)
~~~

This returns zero when the entire data source disappears, making Grafana show 0 traffic during a collector outage. Zero-fill only for **explicitly valid cases** (e.g., source exists, total rate > 0, no errors logged yet) while keeping missing-data alerts active.

### 12.7. Join Cardinality and Query Cost

`group_left` does not multiply cardinality indefinitely when RHS keys are unique, yet **join evaluation cost** still scales with scanned series. Do not drag `pod,route,status,method,instance,container,node,team,zone,customer_id` into the final output when a dashboard only asks for traffic by team. Aggregate down to `namespace,pod` before joining to shrink LHS, then aggregate to `namespace,team` afterward. Avoid joining against RHS series whose UID/labels churn rapidly without tracking staleness gaps.

## 13. Stage 10 — Time Alignment, Identity, and Experimental `info()`

### 13.1. Vector Matching Happens at Evaluation Time

One side may compute `rate(counter[5m])` over historical samples, while the metadata RHS is an instant vector selected at **evaluation timestamp**. It does not retroactively re-tag historical slices if a Pod or its labels changed mid-window.

For example, if a Pod changed from `label_team="commerce"` to `"platform"` during a rollout and both label sets remain visible within Prometheus's lookback window before turning stale, RHS temporarily holds two series for the same `namespace,pod`, causing a duplicate-match error. That is a **metadata identity transition issue**, not a signal of doubled traffic.

### 13.2. Keep Identity Keys Consistent End-to-End

Across multiple clusters, `namespace,pod` is no longer unique. Ensure an authoritative `cluster` label exists across app metrics, `kube_pod_info`, `kube_pod_labels`, and `kube_node_labels`, then use:

~~~promql
on(cluster,namespace,pod) group_left(node)
~~~

and for the zone step:

~~~promql
on(cluster,node) group_left(label_topology_kubernetes_io_zone)
~~~

If app metrics lack `cluster`, switching to `on(cluster,namespace,pod)` yields an empty vector. Never guess and inject cluster names manually in queries; fix scrape/external-label pipelines or separate data sources cleanly.

### 13.3. Only Join on `uid` If Both Sides Carry It

`kube_pod_info` usually includes `uid`, whereas app metrics often do not. Joining `on(namespace,pod,uid)` works only when both app rates and metadata emit identical Pod UIDs. If a Pod name is quickly reused without UID matching, stale/new metadata can overlap briefly; solve this via clean identity labels from the start rather than regex hacks on Pod names.

### 13.4. `info()` Does Not Replace Every `group_left`

Some Prometheus releases provide the experimental `info()` function:

~~~promql
info(
  rate(http_server_request_duration_seconds_count[5m]),
  {k8s_cluster_name=~".+"}
)
~~~

Per Prometheus docs, `info()` currently targets `target_info` and **joins on `job,instance` by default** — it does not automatically join `kube_pod_labels` by `namespace,pod`. Many builds require `--enable-feature=promql-experimental-functions`. Verify version and feature flags first; this project intentionally uses `on/group_left` so learners control exact join keys.

### 13.5. Never Parse Team/Owner from Pod Names

`label_replace` transforms existing labels; it cannot synthesize missing metadata. Even though Deployment Pods share prefixes before hash suffixes, extracting `team` or `namespace` from `pod` strings breaks easily on hyphens, ownership changes, or CronJob Pods. Always rely on proper Kubernetes labels and test coverage.

## 14. Stage 11 — Recording Rules: Keeping Output Contracts Stable

### 14.1. Benefits and Costs

Queries from Stages 8–12 repeatedly evaluate `rate` and metadata joins. Recording rules store clean metric names with stable labels for fast dashboard and alert reuse. Each rule, however, writes **additional TSDB series**, and recording every cross-product of `route/status/pod/node/team/zone` drives heavy cardinality. Record only the dimensions needed for SLAs and troubleshooting.

### 14.2. Illustrative `shop.rules.yml`

Learners can create a **standalone lab file** named `shop.rules.yml` (this is an instructional template; this lesson does not create external files inside the repository workspace):

~~~yaml
groups:
  - name: shop-query-project
    interval: 1m
    rules:
      - record: shop:http_requests:rate5m
        expr: |
          sum by(namespace,service) (
            rate(demo_http_requests_total{
              namespace="shop-prod"
            }[5m])
          )

      - record: shop:http_errors:rate5m
        expr: |
          sum by(namespace,service) (
            rate(demo_http_requests_total{
              namespace="shop-prod",status=~"5.."
            }[5m])
          )

      - record: shop:http_requests_pod:rate5m
        expr: |
          sum by(namespace,service,pod) (
            rate(demo_http_requests_total{
              namespace="shop-prod"
            }[5m])
          )

      - record: shop:http_requests_with_node:rate5m
        expr: |
          shop:http_requests_pod:rate5m
          * on(namespace,pod) group_left(node)
          max by(namespace,pod,node) (
            kube_pod_info{namespace="shop-prod"}
          )

      - record: shop:http_requests_team:rate5m
        expr: |
          sum by(namespace,label_team) (
            shop:http_requests_pod:rate5m
            * on(namespace,pod) group_left(label_team)
            max by(namespace,pod,label_team) (
              kube_pod_labels{
                namespace="shop-prod",label_team!=""
              }
            )
          )

      - record: shop:http_requests_zone:rate5m
        expr: |
          sum by(label_topology_kubernetes_io_zone) (
            shop:http_requests_with_node:rate5m
            * on(node) group_left(label_topology_kubernetes_io_zone)
            max by(node,label_topology_kubernetes_io_zone) (
              kube_node_labels{
                label_topology_kubernetes_io_zone!=""
              }
            )
          )

      - record: shop:http_error_ratio:ratio5m
        expr: |
          shop:http_errors:rate5m
          /
          on(namespace,service)
          shop:http_requests:rate5m
~~~

The rules aggregate to service/Pod before metadata joins, keeping TSDB series modest. Note `shop:http_requests_zone:rate5m` sums **all services** per zone; to slice by service or cluster, retain those labels in outputs and match clauses.

Rules inside one group evaluate sequentially; dependent rules produce outputs once upstream inputs have sufficient samples and group evaluation succeeds. Across multiple groups in production, coordinate evaluation order carefully so downstream queries never read unpopulated series.

### 14.3. Validate Syntax Before Testing Values

~~~bash
promtool check rules shop.rules.yml
~~~

This checks rule file syntax only — not RHS key uniqueness or numeric outputs. Run `promtool test rules` with fixtures next. Note `shop.rules.yml` uses Prometheus `groups:` syntax; a Kubernetes `PrometheusRule` CR wraps rules in `apiVersion/kind/metadata/spec.groups` and cannot be passed raw to `promtool check rules`.

### 14.4. Alerting on Error Ratio from Recorded Metrics

Illustrative alert rule fragment inside an appropriate lab rule group:

~~~yaml
- alert: ShopErrorRatioElevated
  expr: |
    (shop:http_error_ratio:ratio5m > 0.05)
    and on(namespace,service)
    (shop:http_requests:rate5m > 0.5)
  for: 5m
  labels:
    severity: warning
    team: platform-observability
  annotations:
    summary: "High 5xx ratio on {{ $labels.service }}"
    description: "Error ratio {{ $value }} (0-1 scale)"
~~~

These thresholds are for practice, **not default SLOs**. `for: 5m` requires the condition to stay true continuously across evaluations, rather than simply extending the `rate[5m]` window. `team` here identifies the alert rule owner, not Pod owner metadata automatically; owner-based routing requires separate tested routing configuration.

### 14.5. Separate Signal for Missing Metadata

Alert fragment for Pods emitting app metrics without node mappings:

~~~yaml
- alert: ShopPodContextMissing
  expr: |
    shop:http_requests_pod:rate5m
    unless on(namespace,pod)
    kube_pod_info{namespace="shop-prod"}
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Node mapping missing for {{ $labels.pod }}"
~~~

Place this only inside a rule group's `rules:` list. If KSM goes down completely, this anti-join fires across all Pods, so pair it with KSM target-down monitoring. Conversely, if app metrics vanish, the anti-join stays empty — always monitor expected app/target presence independently rather than relying solely on missing-metadata alerts.

## 15. Stage 12 — Deterministic `promtool` Unit Tests

### 15.1. Why Test PromQL with Synthetic Fixtures?

Live production metrics fluctuate every second, making exact assertions difficult. With `promtool test rules`, you supply deterministic Counter progressions, info gauges equal to 1, and expected outputs. This **unit-tests rule logic**, without replacing Kubernetes integration tests.

### 15.2. Creating the Test File

In an isolated sandbox alongside `shop.rules.yml` from Section 14.2, create `shop.rules.test.yml`:

~~~yaml
rule_files:
  - shop.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - interval: 1m
    input_series:
      - series: 'demo_http_requests_total{namespace="shop-prod",service="checkout",pod="checkout-a",route="/checkout",status="200"}'
        values: '0+60x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="checkout",pod="checkout-a",route="/checkout",status="500"}'
        values: '0+6x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="checkout",pod="checkout-b",route="/checkout",status="200"}'
        values: '0+120x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="checkout",pod="checkout-b",route="/checkout",status="500"}'
        values: '0+12x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="payment",pod="payment-a",route="/pay",status="200"}'
        values: '0+30x10'
      - series: 'demo_http_requests_total{namespace="shop-prod",service="payment",pod="payment-a",route="/pay",status="500"}'
        values: '0+3x10'

      - series: 'kube_pod_info{namespace="shop-prod",pod="checkout-a",node="node-east"}'
        values: '1x10'
      - series: 'kube_pod_info{namespace="shop-prod",pod="checkout-b",node="node-west"}'
        values: '1x10'
      - series: 'kube_pod_info{namespace="shop-prod",pod="payment-a",node="node-east"}'
        values: '1x10'

      - series: 'kube_pod_labels{namespace="shop-prod",pod="checkout-a",label_team="commerce"}'
        values: '1x10'
      - series: 'kube_pod_labels{namespace="shop-prod",pod="checkout-b",label_team="commerce"}'
        values: '1x10'
      - series: 'kube_pod_labels{namespace="shop-prod",pod="payment-a",label_team="billing"}'
        values: '1x10'

      - series: 'kube_node_labels{node="node-east",label_topology_kubernetes_io_zone="zone-a"}'
        values: '1x10'
      - series: 'kube_node_labels{node="node-west",label_topology_kubernetes_io_zone="zone-b"}'
        values: '1x10'

    promql_expr_test:
      - expr: 'shop:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'shop:http_requests:rate5m{namespace="shop-prod",service="checkout"}'
            value: 3.3
          - labels: 'shop:http_requests:rate5m{namespace="shop-prod",service="payment"}'
            value: 0.55

      - expr: 'shop:http_errors:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'shop:http_errors:rate5m{namespace="shop-prod",service="checkout"}'
            value: 0.3
          - labels: 'shop:http_errors:rate5m{namespace="shop-prod",service="payment"}'
            value: 0.05

      - expr: 'shop:http_requests_team:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'shop:http_requests_team:rate5m{namespace="shop-prod",label_team="commerce"}'
            value: 3.3
          - labels: 'shop:http_requests_team:rate5m{namespace="shop-prod",label_team="billing"}'
            value: 0.55

      - expr: 'shop:http_requests_zone:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'shop:http_requests_zone:rate5m{label_topology_kubernetes_io_zone="zone-a"}'
            value: 1.65
          - labels: 'shop:http_requests_zone:rate5m{label_topology_kubernetes_io_zone="zone-b"}'
            value: 2.2
~~~

`0+60x10` generates 11 points from minute 0 to minute 10 starting at 0 and increasing by 60 each minute. `1x10` repeats gauge value 1 across 11 points. At `eval_time: 10m`, `rate(...[5m])` has full samples and evaluates in per-second units.

`fuzzy_compare: true` tolerates tiny IEEE floating-point ULP rounding differences, not logic mistakes. Use it only per compatible Prometheus docs; never relax tolerances blindly to force failing ratio or doubling bugs to pass.

### 15.3. Running and Interpreting Results

~~~bash
promtool check rules shop.rules.yml
promtool test rules shop.rules.test.yml
~~~

Passing unit tests proves the rules compute expected outputs **on that fixture**; it does not prove live cluster KSM has the label allowlist enabled or live Prometheus loaded the rules. On failure, compare both expected vs actual labels and values — a single dropped label fails even when the numeric value matches.

### 15.4. Essential Negative Tests to Add

A mature test suite also covers:

1. **Missing Pod team**: remove one `kube_pod_labels` series, confirm `shop:http_requests_team:rate5m` drops and the anti-join flags the Pod.
2. **Missing node**: remove `kube_pod_info` for `payment-a`, confirm `zone-a` drops to `checkout-a` only and metadata coverage falls.
3. **Duplicate mapping**: two `kube_pod_info` series with distinct nodes for one `namespace,pod`; runtime queries fail with duplicate RHS, which tests must catch rather than double-summing.
4. **Counter reset**: mid-window reset sequence on one Counter; confirm `rate` shows neither negative dips nor spurious spikes.
5. **Stale metric**: series ending with `stale` in expanded notation; confirm outputs disappear cleanly.
6. **Staging isolation**: inject high `demo_http_requests_total{namespace="shop-staging"}`; production rules must stay unaffected.
7. **Multi-cluster**: add colliding Pod names with different `cluster` labels; confirm join keys require `cluster`.
8. **Zero 5xx**: no 5xx numerator series; ratio stays empty unless a verified zero-fill policy applies.
9. **Zero total traffic**: min-traffic-guarded alert stays silent.
10. **Node zone change**: RHS node changes zone over time; inspect staleness/identity conflict.

Keep negative scenarios cleanly separated into independent test groups with comments explaining missing data or expected errors; when asserting PromQL engine runtime errors, use a compatible API/staging harness rather than assuming `promtool` always asserts query errors cleanly.

### 15.5. Never Edit the Fixture to Fit a Broken Query

If `checkout` outputs `6.6` instead of `3.3`, trace duplicate ingest, missing HA deduplication, or faulty aggregation. If a Pod vanishes in a join, inspect RHS keys and presence. Never change the oracle from `3.3` to `2.2` just to silence a failing test without explanation.

### 15.6. Raw Series vs Recorded Series Count

The fixture contains:

- 6 Counter series: 3 Pods × 2 statuses.
- 3 `kube_pod_info` series.
- 3 `kube_pod_labels` series.
- 2 `kube_node_labels` series.

Recording rules add new metric families. With many Pods and labels in production, recorded output counts scale rapidly; estimate cardinality per `by(...)` clause and monitor budget overruns.

## 16. Stage 13 — Verifying via Prometheus API and Grafana

### 16.1. Testing Each Expression via Prometheus HTTP API

Assuming a test Prometheus runs at `localhost:9090` scraping lab targets or loaded fixtures:

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=sum by(namespace,service) (rate(demo_http_requests_total{namespace="shop-prod"}[5m]))' \
  | jq '{status, resultType:.data.resultType, result:.data.result}'
~~~

Assert:

- HTTP 200 and JSON `"status": "success"` (note queries can succeed yet return an empty list).
- `data.resultType == "vector"` for instant queries.
- Exact expected labels and series count.
- JSON sample values are strings — parse numerically when comparing.
- Fresh sample timestamps and intended evaluation timestamp.
- Any API warnings/infos contain no partial-result or histogram warnings.

### 16.2. Range Queries with Step and Window

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode \
  'query=sum by(namespace,service) (rate(demo_http_requests_total{namespace="shop-prod"}[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=30s' \
  | jq '{status,resultType:.data.resultType,result:.data.result}'
~~~

Timestamps above are **illustrative**; use actual run bounds. `step=30s` sets evaluation step cadence without altering underlying scrape intervals; at each step, `rate[5m]` still reads the trailing 5-minute range.

### 16.3. Minimum Grafana Dashboard

| Panel | Query / Recorded Metric | Unit | Grouping |
| --- | --- | --- | --- |
| Total traffic | `shop:http_requests:rate5m` | req/s | service |
| 5xx traffic | `shop:http_errors:rate5m` | errors/s | service |
| 5xx ratio | `shop:http_error_ratio:ratio5m` | percentunit (0–1) | service |
| Traffic by team | `shop:http_requests_team:rate5m` | req/s | label_team |
| Traffic by zone | `shop:http_requests_zone:rate5m` | req/s | zone |
| Per-Pod troubleshooting | `shop:http_requests_pod:rate5m` | req/s | namespace/service/pod |
| Node mapping | `shop:http_requests_with_node:rate5m` | req/s | node/pod |
| Missing metadata | Anti-join metric/query | count or No data | namespace |
| p95 latency | Classic histogram query from Section 7 | seconds | service |

Never use `vector(1)` to fake presence of business metrics. A passing Grafana data source health check proves basic API connectivity only; always inspect **Query Inspector** to examine expanded queries, time ranges, steps, returned frames, and real labels.

### 16.4. Dashboard Variables and Matchers

If `$namespace` supports multi-select or All, use regex matchers:

~~~promql
sum by(namespace,service) (
  rate(
    demo_http_requests_total{
      namespace=~"$namespace"
    }[$__rate_interval]
  )
)
~~~

`$__rate_interval` is a **Grafana macro**, not valid standalone PromQL in Prometheus's native UI. Use explicit `[5m]` in fixture tests so numeric oracles stay fixed. When comparing Grafana against the Prometheus API, capture the **macro-expanded query** first.

When `$namespace` permits All/multi-select, avoid exact match `namespace="$namespace"` and watch Grafana escaping for regex metacharacters.

### 16.5. Checklist When a Dashboard Shows No Data

- Are app and KSM targets UP with fresh samples?
- Do data sources share the same cluster, tenant, and namespace?
- Are at least two samples present inside `[5m]`?
- Do per-Pod rates return data while enriched joins return empty? Check RHS presence.
- Does the join return a many-to-many error? Check duplicate RHS keys.
- Were recording rules loaded on the queried Prometheus instance?
- Do Grafana data source UID, backend URL, auth/tenant headers, and time range match?
- Are Grafana panel transformations hiding fields or altering units?
- Is the data source Prometheus server, Agent Mode, or a remote store? Agent Mode does not serve local PromQL queries like server mode.

## 17. Runbook: Empty Results, Many-to-Many Errors, or Mismatched Numbers

### 17.1. Isolating the First Failing Layer

~~~mermaid
flowchart TD
    A["Final query wrong or empty"] --> B{"Base selector has data?"}
    B -->|"No"| C["Exporter, scrape, tenant, labels, time range"]
    B -->|"Yes"| D{"Per-Pod rate has data?"}
    D -->|"No"| E["Window, two samples, reset, staleness"]
    D -->|"Yes"| F{"sum by(service) right?"}
    F -->|"No"| G["Double scrape, HA dedup, status filters"]
    F -->|"Yes"| H{"RHS metadata has data?"}
    H -->|"No"| I["KSM target, allowlist, namespace"]
    H -->|"Yes"| J{"RHS unique on join key?"}
    J -->|"No"| K["Duplicate mapping, uid, cluster, stale info"]
    J -->|"Yes"| L{"Result keeps Pod, team, node?"}
    L -->|"No"| M["Anti-join missing, info gauge, join keys"]
    L -->|"Yes"| N["Recording rules, Grafana UID, range, step"]
~~~

Always identify the **smallest expression where the output diverges** instead of tweaking outer layers while source metrics are already absent.

### 17.2. Duplicate Series on the RHS

Typical PromQL error:

~~~text
found duplicate series for the match group on the right hand-side
many-to-many matching not allowed: matching labels must be unique on one side
~~~

Run:

~~~promql
count by(namespace,pod) (
  kube_pod_info{namespace="shop-prod"}
) > 1
~~~

If two KSM replicas emit identical Pod → node mappings, deduplicate with:

~~~promql
max by(namespace,pod,node) (
  kube_pod_info{namespace="shop-prod"}
)
~~~

Then confirm each `namespace,pod` maps to **one node**. If two distinct nodes still exist, never force `max by(namespace,pod)` and erase `node` — fix identity, staleness, or add authoritative `cluster`/`uid` keys.

### 17.3. Totals Drop After Joining

Pre-join `checkout = 3.30/s`, while post-team-join shows `1.10/s`. Check which Pods lack team labels:

~~~promql
sum by(namespace,service,pod) (
  rate(demo_http_requests_total{
    namespace="shop-prod"
  }[5m])
)
unless on(namespace,pod)
kube_pod_labels{
  namespace="shop-prod",label_team!=""
}
~~~

If `checkout-b` shows `2.20/s`, that is **missing metadata**, not a traffic drop. Check Pod labels, kube-state-metrics allowlist, scrapes, and staleness.

### 17.4. Totals Double After Switching Backends

If `checkout` suddenly reads `6.60/s`, verify whether two Prometheus HA replicas scrape the same target without backend deduplication. Two series with identical `namespace/service/pod` and differing `replica` labels double under `sum by(namespace,service)`.

Never cover this up with `max by(namespace,service,pod)` arbitrarily: configure proper HA deduplication/replica handling in the backend and verify against raw scrape data.

### 17.5. Team Label Missing

~~~promql
kube_pod_labels{namespace="shop-prod"}
~~~

If `kube_pod_labels` exists without `label_team`, inspect KSM `--metric-labels-allowlist`, actual Pod labels, RBAC, and cluster labels. `label_replace` cannot materialize missing source labels, and parsing team names from Pod names without an enforced contract is fragile.

### 17.6. p95 Shows No Data While Request Rate Looks Normal

Check histogram buckets:

~~~promql
count by(namespace,service,le) (
  demo_http_request_duration_seconds_bucket{
    namespace="shop-prod"
  }
)
~~~

Maybe classic histograms are disabled, metric names differ, scrapes hit sample drops, or native histograms are emitted instead. Never average per-Pod p95 as a substitute for service p95.

### 17.7. Error Ratio Is Empty When Zero Errors Occur

`status=~"5.."` series may **never have been initialized**. An empty numerator returns an empty ratio, not 0%. Pre-register bounded error statuses during instrumentation or apply **denominator > 0 conditional zero-fill** while alerting separately if required metrics disappear.

### 17.8. Numerator and Denominator Labels Mismatch

Dividing `sum by(service)` by `sum by(namespace,service)` returns empty under default matching. Do not patch it with `on(service)` if that merges staging and production; align both sides to `by(namespace,service)`.

### 17.9. Joining a Pod Against Another Cluster's Metadata

In multi-cluster queries, identical `namespace,pod` pairs exist across clusters. Use `on(cluster,namespace,pod)` when both sides carry authoritative `cluster` labels; never join on `pod` alone or strip `cluster` from KSM just to suppress errors.

### 17.10. Grafana Differs from Prometheus API

- Grafana data source UID targets another tenant or backend.
- Time range, step, or `$__rate_interval` differs from direct API tests.
- `$namespace` expands to an unintended regex.
- Panel transformations filter or re-aggregate outside PromQL.
- Recording rules have not evaluated enough samples yet.
- Query backend returned partial data or warnings.

Align **expanded query, start/end/step, data source, and labels** before modifying expressions.

### 17.11. Do Not Mask No Data with Zero

~~~promql
sum(rate(demo_http_requests_total[5m])) or vector(0)
~~~

During an exporter or collector outage, this paints 0 requests/s and hides downtime. Pair critical metrics with presence/target-health alerts rather than turning missing data into 0.

### 17.12. Queries Slow Down After Adding `group_left`

1. Tighten selectors by `namespace` and `cluster`.
2. Compute `rate` and aggregate to Pod level **before** joining.
3. Deduplicate RHS cleanly per real key without mixing namespaces.
4. Materialize shared dimensions via recording rules when multiple panels query the same joins.
5. Inspect query duration, scanned samples, and cardinality.
6. Eliminate broad wildcard regexes and high-cardinality labels.
7. Never raise query memory/sample caps as a first reflex.

## 18. Safe Operations: Cardinality, Cost, and Security

### 18.1. Series Count Across Stages

| Stage | Fixture Series Count | Production Scaling Factor |
| --- | ---: | --- |
| Raw Counter | 6 | Pods × route × status × method × instance |
| Per-Pod rate | 3 | Pods × namespace × service |
| Per-service rate | 2 | Namespace × service |
| Per-Pod enriched node | 3 | 1 RHS mapping per Pod |
| Per-team rate | 2 | Team × namespace |
| Per-zone rate | 2 | Zone (when summing all services) |

Aggregating **before joining** shrinks LHS series, while recording per-Pod metrics still writes new TSDB series. Never record full combinations like `pod,route,status,method,instance,node,zone,team,user_id` when dashboards only ask for traffic per team.

### 18.2. Which Context Belongs at the Source?

Instrumentation should attach stable, bounded labels (`service`, `environment`, route templates, status classes). Cluster placement and ownership labels often live in Kubernetes metadata joined at query time. Because runtime joins raise query cost and fail on missing/stale metadata, recording rules act as a middle ground whose storage cost and coverage must be monitored.

### 18.3. Never Expose Sensitive Data in Labels

Never put user IDs, order IDs, emails, API keys, secret annotations, or random trace IDs into metric labels. Configure kube-state-metrics label allowlists minimally (e.g., only approved `team`/`zone` labels); Prometheus APIs, Grafana, and remote storage retain label values over long windows.

### 18.4. Maintain Authoritative Cluster and Tenant Labels

With Thanos/Mimir or multi-cluster backends:

- Verify tenant isolation and authentication on each data source/backend.
- Never join metadata across clusters/tenants on matching Pod names alone.
- Confirm scrape configs, external labels, and remote relabeling preserve join keys.
- Never rely on `group_left` as a substitute for HA deduplication.
- Remember historical KSM metadata disappears after Pods are deleted.
- Respect query latency budgets; avoid broad regex scans under heavy TSDB load.

### 18.5. Recording Metric Naming Convention

~~~text
shop:http_requests:rate5m           requests/s, namespace+service
shop:http_errors:rate5m             errors/s, namespace+service
shop:http_error_ratio:ratio5m       ratio 0-1, namespace+service
shop:http_requests_pod:rate5m       requests/s, namespace+service+pod
shop:http_requests_with_node:rate5m requests/s, +node
shop:http_requests_team:rate5m      requests/s, namespace+label_team
shop:http_requests_zone:rate5m      requests/s, zone
~~~

These names are project conventions, not built-ins. Document exact label contracts and units so query authors never confuse error ratio with error rate or series counts.

### 18.6. Query and Metadata Quality SLIs

~~~text
coverage = Pods with both app rate and node/team metadata
           / Pods with app rate

freshness = evaluation_time - latest sample timestamp

correctness = output labels + values match test contract

latency = HTTP API elapsed time / dashboard query duration
~~~

Computing metadata coverage denominator *after* an inner join strips unmatched Pods from **both numerator and denominator**, yielding a fake 100% score. Always use the base per-Pod query as the denominator and anti-joins to pinpoint gaps.

## 19. Twelve Self-Directed Tasks and Acceptance Criteria

Run these tasks first in an isolated fixture or lab. In production, issue read-only queries only and never modify relabeling or KSM allowlists without change review. Each deliverable must state the expression, output labels, unit, expected values, and a redacted query result snapshot.

### Task 1 — Selector by Namespace and Service

**Goal:** select only `checkout` inside `shop-prod`, excluding staging.

~~~promql
demo_http_requests_total{
  namespace="shop-prod",
  service="checkout"
}
~~~

**PASS:** exactly 4 Counter series in the fixture (2 Pods × 2 statuses); raw Counters are not confused with throughput.

### Task 2 — 5xx Rate by Pod

~~~promql
sum by(namespace,pod) (
  rate(demo_http_requests_total{
    namespace="shop-prod",status=~"5.."
  }[5m])
)
~~~

**PASS:** `checkout-a = 0.10/s`, `checkout-b = 0.20/s`, `payment-a = 0.05/s`.

### Task 3 — Rate by Service

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{
    namespace="shop-prod"
  }[5m])
)
~~~

**PASS:** `checkout = 3.30/s`, `payment = 0.55/s`, with no `pod` label retained.

### Task 4 — Namespace-Wide Traffic

~~~promql
sum by(namespace) (
  rate(demo_http_requests_total{
    namespace="shop-prod"
  }[5m])
)
~~~

**PASS:** `shop-prod = 3.85/s`; explain why summing service rates also gives `3.85/s`.

### Task 5 — Top 2 Pods

~~~promql
topk(
  2,
  sum by(namespace,pod) (
    rate(demo_http_requests_total{
      namespace="shop-prod"
    }[5m])
  )
)
~~~

**PASS:** `checkout-b = 2.20/s` and `checkout-a = 1.10/s`; explain why `topk(2,...)` is not top 2 per service.

### Task 6 — Error Ratio

~~~promql
sum by(namespace,service) (
  rate(demo_http_requests_total{
    namespace="shop-prod",status=~"5.."
  }[5m])
)
/
on(namespace,service)
sum by(namespace,service) (
  rate(demo_http_requests_total{
    namespace="shop-prod"
  }[5m])
)
~~~

**PASS:** both `checkout` and `payment` ≈ `0.090909` (9.09%); distinguish `percentunit` from `percent` and explain why zero-traffic denominators must not default to 0%.

### Task 7 — p95 from Classic Histogram

Write Section 7.2's query and confirm `le` is present on bucket inputs. **PASS:** returns p95 per `namespace/service` in seconds without averaging Pod p95s; if no bucket fixture exists yet, do not invent numeric p95 values.

### Task 8 — Pod → Node Join

Use Section 8.4's query with `group_left(node)`. **PASS:** `checkout-a/node-east = 1.10`, `checkout-b/node-west = 2.20`, `payment-a/node-east = 0.55`, keeping all three Pod series intact.

### Task 9 — Pod → Team Join

Use Section 9.4 or 9.5. **PASS:** `commerce = 3.30/s`, `billing = 0.55/s`. If KSM's label allowlist is missing, report missing metadata rather than parsing team from Pod names.

### Task 10 — Pod → Node → Zone

Use Section 10.4. **PASS:** `zone-a = 1.65/s`, `zone-b = 2.20/s`; verify total equals `3.85/s` and RHS uniqueness on `node`.

### Task 11 — Negative Cases

In the fixture:

1. Remove `kube_pod_labels` for `checkout-b`; anti-join outputs `checkout-b`.
2. Add two differing node mappings for `checkout-a`; `group_left` errors on duplicate RHS.
3. Add large staging traffic; production rate stays unchanged.
4. Inject a Counter reset; `rate` produces no absurd negative values.
5. Remove all 5xx series; ratio triggers the no-data/zero-fill policy explicitly.
6. Add multi-cluster colliding Pod names; joins require `cluster` in matching keys.

**PASS:** each case specifies expected outcomes and explains why `or vector(0)` must not hide errors.

### Task 12 — Packaging and Testing Recording Rules

1. Create `shop.rules.yml` from Section 14.2 in the lab.
2. Create `shop.rules.test.yml` from Section 15.2.
3. Run `promtool check rules shop.rules.yml`.
4. Run `promtool test rules shop.rules.test.yml`.
5. In a live lab Prometheus, inspect `/api/v1/rules` and recorded labels.
6. Plot recorded metrics in Grafana panels and compare with raw queries.
7. Measure query cost/series count and configure metadata coverage monitoring.

**PASS:** unit tests match numeric oracles, labels match contracts, no duplicate RHS occurs, and Grafana never hides missing data. Never report full Kubernetes integration PASS from `promtool` fixture runs alone.

### 19.1. General Acceptance Criteria

| ID | Criterion | Expected Outcome |
| --- | --- | --- |
| A1 | Metric names/labels match contract | Zero unexpected/dynamic labels |
| A2 | Prod selector excludes staging | Zero staging series |
| A3 | `rate` before aggregation | Handles resets; no negative rates |
| A4 | Request rate per Pod/service | 1.10/2.20/0.55 and 3.30/0.55 |
| A5 | Error rate/ratio units right | 0.30/0.05 errors/s and ~9.09% |
| A6 | Node/team enrichment | All 3 Pod mappings intact, gauge=1 |
| A7 | Zone enrichment | zone-a=1.65, zone-b=2.20 |
| A8 | RHS uniqueness on joins | Zero duplicate keys |
| A9 | Metadata coverage | Missing Pods surfaced cleanly |
| A10 | Multi-cluster safety | `cluster` in keys where required |
| A11 | `promtool` checks | Rule syntax + numeric tests pass |
| A12 | Grafana parity | Same data source, labels, units, range |
| A13 | Query cost | Bounded series, zero label explosion |
| A14 | Security | Zero PII/secrets in labels |
| A15 | Documentation | Owner, version, formulas, rollback documented |

### 19.2. Acceptance Report Template

~~~text
Project: PromQL query ladder + metadata enrichment
Env/cluster/tenant:
Prometheus and kube-state-metrics versions:
Scrape interval and evaluation time:
Raw metric and labels:
RHS metrics/label allowlists:
Selector result count:
Per-Pod rate values:
Per-service rate/error ratio:
Node/team/zone enrichment outputs:
Join RHS duplicate-key checks:
Missing metadata anti-join outputs:
Rule file validation/unit tests:
Grafana query inspector and unit settings:
Query latency/cardinality:
Negative cases:
PASS / FAIL / INCONCLUSIVE:
Evidence, owner, rollback:
~~~

If KSM label allowlists or a live Prometheus instance are unavailable, report **INCONCLUSIVE** for live runtime integration while grading `promtool` fixtures separately. Never alter production systems merely to force a workshop pass.

## 20. Self-Check Questions with Answers

### Question 1 — Is a Selector Equal to Requests/s?

`demo_http_requests_total{namespace="shop-prod"}` returns rising Counter values. Can you directly assign unit `req/s` to that panel?

**Answer:** No. Raw Counters hold cumulative counts; use `rate(counter[window])` for per-second throughput or `increase` for change across the window.

### Question 2 — Regex for 5xx Statuses

Is `status!="200"` equivalent to `status=~"5.."`?

**Answer:** No. `status!="200"` matches 201/3xx/4xx and even series missing `status`; use `status=~"5.."` per contract for three-digit 5xx codes.

### Question 3 — Namespace Isolation

Is filtering solely on `service="checkout"` safe in a multi-namespace backend?

**Answer:** No. Filter explicitly by `namespace` (and `cluster/tenant` when shared) whenever service names repeat across environments.

### Question 4 — `rate` First or `sum` First?

Why is `sum(rate(counter[5m]))` better than `rate(sum(counter)[5m])`?

**Answer:** `rate` detects resets per individual Counter series before aggregation; summing raw Counters beforehand lets one replica's growth hide another's reset.

### Question 5 — Too Few Samples

Only one scrape sample falls inside `[5m]`. Can `rate` return empty?

**Answer:** Yes. `rate` needs at least two valid samples; choose a range window appropriate for your scrape interval and query timestamp.

### Question 6 — Must `increase` Always Be an Integer?

In the fixture, checkout handles 990 requests/5m. In production, must `increase()` always return an exact integer?

**Answer:** No. Extrapolation across boundaries often yields floating-point values; use appropriate tolerances or app event logs if exact counts are required.

### Question 7 — Service Rate Calculation

Checkout-a = 1.10/s, checkout-b = 2.20/s. Total checkout rate?

**Answer:** 3.30 requests/s.

### Question 8 — Namespace Total

Checkout = 3.30/s, payment = 0.55/s. Shop-prod total?

**Answer:** 3.85 requests/s.

### Question 9 — 5xx Errors per Service

Checkout-a = 0.10/s, checkout-b = 0.20/s, payment-a = 0.05/s. Service error rates for checkout and payment?

**Answer:** Checkout = 0.30 errors/s; payment = 0.05 errors/s.

### Question 10 — Ratio vs Percent

Checkout sees 0.30 errors/s out of 3.30 requests/s. What is the error ratio?

**Answer:** Roughly 0.090909 = 9.09%. Configure Grafana unit `percentunit` when displaying 0–1 ratios.

### Question 11 — Zero Denominator

With zero traffic, should the error rate be treated as 0% or insufficient data?

**Answer:** Define policy clearly — normally **insufficient traffic / No data** for SLOs rather than treating `0/0` as healthy 0%.

### Question 12 — Unregistered `status="500"`

The app has not registered an error Counter yet, so the numerator returns empty. Does `error_rate/total_rate` return 0%?

**Answer:** Not automatically. Dividing an empty vector produces empty; apply conditional zero-fill only when the source and denominator are verified healthy.

### Question 13 — What Does `count` Measure?

What does `count(demo_http_requests_total)` return in the fixture?

**Answer:** 6 series (3 Pods × 2 statuses), not 231 requests/minute.

### Question 14 — Top 2 Pods

Which two Pods have the highest throughput?

**Answer:** `checkout-b` (2.20/s) and `checkout-a` (1.10/s).

### Question 15 — Service p95

Why must `le` stay in the aggregation of classic histogram buckets?

**Answer:** `histogram_quantile` needs bucket upper-bound labels to interpolate distributions; dropping `le` destroys histogram structure.

### Question 16 — Averaging p95s

Can you average the p95 values of two Pods to get service p95?

**Answer:** No. Aggregate bucket rates across the service before computing the quantile; Pods handle different traffic shares.

### Question 17 — Pod → Node Join Key

App rates carry `namespace,pod,service`; `kube_pod_info` carries `namespace,pod,node,uid`. Minimum join key in one cluster?

**Answer:** `on(namespace,pod)` with unique RHS; add `cluster` across multiple clusters.

### Question 18 — Role of `group_left(node)`

What does `group_left(node)` do?

**Answer:** Allows multiple LHS series to match one RHS series and copies `node` from RHS into the result — while still forbidding duplicate RHS keys.

### Question 19 — Why Multiply?

Why does multiplying request rate by a metadata gauge preserve the numeric rate?

**Answer:** Info gauges carry value 1, so `rate × 1 = rate` — provided gauge semantics and RHS presence are verified.

### Question 20 — Missing Metadata

`checkout-b` has 2.20/s on LHS but is absent from `kube_pod_info`. What happens in the join?

**Answer:** `checkout-b` drops out of the inner arithmetic join; detect missing mappings using `unless on(namespace,pod)`.

### Question 21 — Duplicate Nodes

One Pod has two RHS node series sharing `namespace,pod`. Which node does `group_left` pick?

**Answer:** Neither — the query fails with a duplicate RHS error. Fix uniqueness/identity rather than masking it with `max by(namespace,pod)`.

### Question 22 — Deduplicating Identical Metadata

Two kube-state-metrics replicas report the exact same Pod → node mapping. Is `max by(namespace,pod,node)` valid?

**Answer:** Yes, because info gauges are 1 and grouping includes `node`, eliminating identical duplicates while still exposing conflicting mappings.

### Question 23 — Missing `label_team`

Why might `kube_pod_labels` omit `label_team` even though the Kubernetes Pod has a `team` label?

**Answer:** kube-state-metrics exports Pod labels only when listed in `--metric-labels-allowlist`; also check target scrapes, RBAC, and version.

### Question 24 — `label_replace` Limits

Can `label_replace(kube_pod_labels,...,"team","$1","label_team","(.+)")` recreate a `team` label that does not exist in source data?

**Answer:** No. It only transforms existing labels that match the regex.

### Question 25 — `label_join` Limits

Is `label_join` a vector join between two metrics?

**Answer:** No. It concatenates label values **within a single series**; use `on/group_left` to enrich labels from another metric.

### Question 26 — Two-Hop Zone Join

Why can't app rates join directly with `kube_node_labels` on `namespace,pod`?

**Answer:** Node metrics carry `node`, not `namespace/pod`; you must map Pod → `node` via `kube_pod_info` first, then `node` → zone.

### Question 27 — Zone Calculation

`node-east` runs `checkout-a` (1.10/s) and `payment-a` (0.55/s); `node-west` runs `checkout-b` (2.20/s). Rates for zone-a and zone-b?

**Answer:** `zone-a = 1.65/s`, `zone-b = 2.20/s`.

### Question 28 — Multi-Cluster Node Collisions

Two clusters both contain a node named `node-east`. Is `on(node)` safe?

**Answer:** No. Use `on(cluster,node)` with consistent `cluster` labels on both sides without mixing tenants.

### Question 29 — Fewer Series After Join

Three Pods exist pre-join, two post-join. Did Prometheus lose app request metrics?

**Answer:** Not necessarily. One Pod may be missing RHS metadata and got dropped by the inner join; verify with anti-join and source counts.

### Question 30 — Experimental `info()`

Does default `info()` replace joining `kube_pod_labels` on `namespace,pod`?

**Answer:** Currently no: this experimental function targets `target_info` on `job,instance` by default and requires checking version/feature flags.

### Question 31 — Recording Rules and Series Cost

Do recording rules increase TSDB series and sample writes?

**Answer:** Yes. Recording rules write evaluated series back into TSDB, so record only necessary dimensions.

### Question 32 — `promtool check` vs `test`

Does `promtool check rules` PASS prove `zone-a = 1.65/s`?

**Answer:** No. Run `promtool test rules` with `input_series` and `exp_samples`, or test live against ground truth.

### Question 33 — `promtool` Input Shorthand

What does `0+60x10` at a 1m interval generate?

**Answer:** 11 samples from minute 0 to 10 increasing by 60 each minute, representing an ideal rate of 1/s.

### Question 34 — No Data vs Zero

Why can `sum(rate(metric[5m])) or vector(0)` be dangerous in monitoring?

**Answer:** It turns missing metrics from exporter/TSDB failures into 0, disguising outages as zero traffic. Use conditional zero-fill only when backed by policy and verified sources.

### Question 35 — HA Double Counting

If a backend stores two replica streams making `checkout = 6.60/s` instead of `3.30/s`, how should you resolve it?

**Answer:** Fix HA deduplication policy, replica labels, and ingest pipeline rather than abusing `max` over Pod rates.

### Question 36 — Whole-Project PASS Criteria

Grafana renders traffic and team properly, while anti-joins reveal `checkout-b` lacks node metadata. Can you report full PASS?

**Answer:** No. The contract requires complete node/zone enrichment, so report the gap and fail/inconclusive that check rather than letting passing panels hide it.

## 21. Query Suite Acceptance Checklist

### Selectors and Input Data

- [ ] `demo_http_requests_total` verified as a Counter with expected label schema.
- [ ] Selectors restrict `namespace` (and `cluster/tenant` where applicable).
- [ ] No staging leakage from omitting `namespace`.
- [ ] Metric/label names taken directly from exporters or TSDB, never guessed.
- [ ] At least two samples exist in the rate window.
- [ ] `up`/Targets checked to separate scrape failures from missing metrics.
- [ ] No request IDs, order IDs, user IDs, or tokens in labels.
- [ ] `status=~"5.."` aligns with the 5xx error contract.
- [ ] All test measurements record evaluation time, range/step, and fixture source.

### Computation and Aggregation

- [ ] `rate` applied per Counter before `sum`.
- [ ] `increase` understood as extrapolated window delta, not guaranteed exact integers.
- [ ] `sum by(namespace,service)` never accidentally drops `namespace`.
- [ ] In multi-cluster stores, `cluster` preserved across aggregations.
- [ ] Error numerator and denominator share matching key labels.
- [ ] Error ratio units (0–1 vs percent) configured consistently.
- [ ] `denominator=0` never treated as healthy 0% errors.
- [ ] Clear no-data policy defined when error Counters are unregistered.
- [ ] `topk` semantics checked per desired scope/timestamp.
- [ ] `count` reflects series/Pod count, not request count.
- [ ] Classic histograms preserve `le` for p95.
- [ ] Pod p95 values never averaged to approximate service p95.

### Metadata Enrichment and Series Preservation

- [ ] `kube_pod_info` carries `namespace,pod,node` with info gauge values.
- [ ] `kube_pod_labels` carries allowlisted `label_team` aligned with owner policy.
- [ ] `kube_node_labels` carries allowlisted zone labels.
- [ ] RHS unique by `namespace,pod` for Pod→Node/Team joins.
- [ ] RHS unique by `node` or `cluster,node` for Node→Zone joins.
- [ ] Duplicate KSM HA scrapes deduplicated cleanly without hiding conflicting mappings.
- [ ] `on(...) group_left(...)` matches keys properly without misusing `group_right`.
- [ ] Per-Pod rates aggregated before joining to limit LHS cardinality.
- [ ] Joins preserve Pod counts: pre-join and post-join totals reconciled.
- [ ] `unless` anti-joins active for Pods missing node or team metadata.
- [ ] Missing metadata surfaced explicitly (or marked Unknown/FAIL), never silently zeroed.
- [ ] `label_replace` only transforms existing source labels.
- [ ] `label_join` never confused with cross-metric vector matching.
- [ ] Historical Pod rescheduling and staleness transitions accounted for.
- [ ] Multi-cluster Pod/node collisions tested with `cluster` keys.

### Recording Rules, Tests, and Grafana

- [ ] Rules file obeys metric contract without recording wasteful label cross-products.
- [ ] `promtool check rules` PASSES on valid Prometheus rule syntax.
- [ ] `promtool test rules` uses deterministic fixtures and hand-calculable numeric oracles.
- [ ] Fixtures cover 3 Pods, 2 services, 2 teams, 2 nodes, and 2 zones.
- [ ] Numeric checks match `checkout=3.30`, `payment=0.55`, `zone-a=1.65`, `zone-b=2.20`.
- [ ] Negative tests cover missing metadata, duplicate keys, resets, zero traffic, and staging isolation.
- [ ] Rule evaluation errors and latency monitored.
- [ ] Grafana data source UID/tenant/backend verified.
- [ ] Query Inspector matches expanded expression, time range, and step.
- [ ] Dashboard units separate req/s, error ratio, and seconds.
- [ ] Panels never turn No data into 0 during exporter/TSDB failures.
- [ ] Recorded series and query costs fit cardinality and latency budgets.
- [ ] Full PASS declared only after live runtime integration verification, not unit fixtures alone.

**Summary:** An operational PromQL suite follows a clear chain: **tight selectors → `rate` per Counter → aggregation along clear dimensions → vector matching with unique metadata → context aggregation → conservation checks against lost/doubled series → recording rules and automated tests**. Fixture numbers serve solely as lesson oracles; in real environments always verify labels, timestamps, KSM allowlists, cluster identity, HA deduplication, and query cost. Above all, **missing metadata or empty query results never imply zero traffic**.

## 22. References

- [Prometheus — Querying basics: instant/range vector, labels, staleness, and metric selectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Operators: vector matching, on/ignoring, group_left/group_right, aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Query functions: rate, increase, resets, histogram_quantile, label_replace, label_join, info](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Query examples: HTTP error ratios, histogram queries](https://prometheus.io/docs/prometheus/latest/querying/examples/)
- [Prometheus — Histograms and summaries best practices](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Data model and naming](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Unit testing for rules, input_series, promql_expr_test, fuzzy_compare](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Recording rules and evaluation groups](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules, for semantics and result vectors](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — HTTP API: query, query_range, rules, targets, and warnings](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Service discovery and relabeling configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Metric and label naming best practices](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Experimental info function limitations and target_info keys](https://prometheus.io/blog/2025/12/16/introducing-info-function/)
- [kube-state-metrics — Pod metrics: kube_pod_info/kube_pod_labels and labeling](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/metrics/workload/pod-metrics.md)
- [kube-state-metrics — Node metrics: kube_node_labels](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/metrics/cluster/node-metrics.md)
- [kube-state-metrics — CLI arguments and metric labels allowlist](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/developer/cli-arguments.md)
- [Prometheus Operator — ServiceMonitor and PodMonitor API](https://prometheus-operator.dev/docs/api-reference/api/)
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana — Prometheus query editor and rate interval macros](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Kubernetes — Recommended app labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/)
