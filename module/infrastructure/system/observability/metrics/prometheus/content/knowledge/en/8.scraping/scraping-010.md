# Per-Instance Scraping and Risks of Placing a Load Balancer in Front of Metric Endpoints

## 1. Lesson Objectives

In **OBSERVABILITY_METRICS_PROMETHEUS** operations, Prometheus samples time-series metrics from applications and exporters via *scraping*. Each collection attempt is bound to a specific **target**. How targets are defined directly shapes metric semantics, PromQL accuracy, recording/alerting rules, Grafana charts, and data reliability in the TSDB.

A common architectural mistake is pointing Prometheus at a **load balancer** address or a **Kubernetes Service ClusterIP** instead of individual application instances. Behind that address, `/metrics` still returns HTTP 200 and dashboards still display numbers, yet successive scrapes may hit different processes. As a result, samples no longer represent a consistent time series, single-replica failures get hidden, and counter rate calculations break.

After this lesson, you will be able to:

1. Explain why process-level metrics must be scraped **per individual instance/replica**.
2. Identify the risks of round-robin, sticky sessions, and load-balancer health checks on `/metrics` endpoints.
3. Configure per-target scraping directly via `static_configs` or Kubernetes Pod discovery.
4. Write PromQL to check scrape coverage, spot disconnected targets, and investigate counter anomalies.
5. Distinguish an exporter genuinely emitting aggregated metrics from a load balancer merely routing requests to an arbitrary backend.

## 2. Prometheus Needs Targets with Stable Identities

Prometheus stores data as time series (*time series*). A series is uniquely identified by **metric name and full label set**. Each sample on a series has a timestamp and a value. Consider:

```text
http_requests_total{
  job="checkout",
  instance="10.10.0.21:8080",
  method="POST",
  route="/orders",
  code="200"
} 15230
```

`job` denotes the configured target group; `instance` defaults to the target address after target relabeling unless explicitly assigned. `method`, `route`, and `code` are dimensions supplied by instrumentation. When the same instance is scraped repeatedly, new samples follow previous samples on that same series.

This is especially critical for **counters** such as `http_requests_total` or `process_cpu_seconds_total`: a single process's value normally increases over time and resets to 0 on process restart. `rate()` tracks changes of a counter **within the same series** to estimate rate and handle observed resets. If a series stitches together samples from independent processes, the calculation no longer reflects a continuous counter.

Design rule:

> **A scrape target should represent a metric source with a stable identity and consistent semantics across scrapes.** For per-process metrics, that is typically a specific Pod, container, host, or exporter instance.

Not every metric is per-instance: an aggregating collector can emit cluster-wide figures. However, aggregation must be **performed intentionally by the metric producer** with consistent semantics—never accidentally induced by routing scrape requests across backends via a load balancer.

## 3. Two Similar-Looking Architectures with Very Different Outcomes

### 3.1. Common Anti-Pattern: Scraping Only the Load Balancer Address

```mermaid
flowchart LR
    P[Prometheus] -->|GET /metrics every 15s| LB[Load balancer<br/>checkout.example:8080]
    LB -->|scrape 1| A[Replica A<br/>counter A]
    LB -->|scrape 2| B[Replica B<br/>counter B]
    LB -->|scrape 3| C[Replica C<br/>counter C]
```

If Prometheus configures just **one** target `checkout.example:8080`, Prometheus only knows it is scraping that target. When the load balancer routes successive HTTP requests to A, B, then C, samples from distinct processes share the same `job` and `instance` labels of the load balancer target.

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets: ['checkout.example:8080']
```

This configuration may succeed at the HTTP layer, yet **is unsuitable for per-replica metrics**. Prometheus does not automatically know which backend answered unless the backend emits extra metadata and label design handles it intentionally.

### 3.2. Correct Pattern: Scrape Each Replica Directly

```mermaid
flowchart LR
    P[Prometheus]
    P -->|GET /metrics| A[Replica A<br/>10.10.0.21:8080]
    P -->|GET /metrics| B[Replica B<br/>10.10.0.22:8080]
    P -->|GET /metrics| C[Replica C<br/>10.10.0.23:8080]
    A --> SA[Series instance=A]
    B --> SB[Series instance=B]
    C --> SC[Series instance=C]
```

In this architecture, Prometheus registers **three targets**, each with its own identity. Failures on a single replica are observed independently; counters remain continuous and can be safely aggregated after computing per-series rates.

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - '10.10.0.21:8080'
          - '10.10.0.22:8080'
          - '10.10.0.23:8080'
        labels:
          environment: staging
          service: checkout
```

With this configuration, `up{job="checkout"}` appears three times, each with a distinct `instance`. One failing target reports `up=0` while the remaining targets stay at `up=1`.

## 4. Quantitative Consequence: Mixed Counters Corrupt `rate()`

Suppose replicas A and B both expose `http_requests_total{route="/orders"}`, yet they are **two independent counters**. A load balancer alternates responses to Prometheus while target and post-scrape labels stay unchanged:

| Timestamp | Actual responding backend | Backend's counter | Series seen by Prometheus |
| --- | --- | ---: | --- |
| 12:00:00 | A | 10,000 | `http_requests_total{instance="checkout.example:8080"}=10000` |
| 12:00:15 | B | 1,200 | `http_requests_total{instance="checkout.example:8080"}=1200` |
| 12:00:30 | A | 10,080 | `http_requests_total{instance="checkout.example:8080"}=10080` |
| 12:00:45 | B | 1,250 | `http_requests_total{instance="checkout.example:8080"}=1250` |

Prometheus sees **a single series** swinging from 10,000 down to 1,200, up to 10,080, and back down to 1,250. For counters, sharp drops get interpreted by `rate()`/`increase()` as counter resets. Resulting request rates reflect neither A nor B and produce bogus spikes.

Note: `rate()` cannot tell whether a drop came from a process restart or a load balancer switching backends. Even if backend B happened to have a larger counter than A so the series never decreased, the measurement is still wrong because it splices timestamps from two independent sources.

Query used once instances **are** scraped individually:

```promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

In the right model, `rate()` runs **before** `sum`, so each counter is evaluated on its own series. Once sources are already mixed behind a load balancer, changing aggregation order cannot recover per-replica samples that were lost or mislabeled.

### 4.1. Gauges and Histograms Are Affected Too

| Metric type | Symptom when scraped via load balancer | Why conclusions go wrong |
| --- | --- | --- |
| Counter: `http_requests_total` | Unexpected drops/jumps, absurd `rate()` swings | Independent counters spliced into one series |
| Gauge: `process_resident_memory_bytes` | Memory chart jumps between 90 MiB and 800 MiB | Each point samples a different replica, not one process's memory trend |
| Classic histogram: `http_request_duration_seconds_bucket` | Buckets go up and down violating monotonicity | Buckets from multiple processes mix; `histogram_quantile()` quantiles are wrong |
| `process_start_time_seconds` | Start time bounces back and forth | Looks like constant restarts when only backends rotated |
| `up` | Always `1` as long as the load balancer routes to at least one healthy backend | Fails to reflect health of all running replicas |

Classic histograms rely on cumulative buckets over time; each bucket behaves like a counter. Thus **histograms also require stable per-instance series** before taking bucket rates and aggregating:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

This is an example for **classic histograms**. With native histograms, representation and query syntax differ, yet the requirement for consistent source identity remains identical.

## 5. Load Balancers Hide Individual Replica Failures

Consider a Deployment with three replicas:

```text
checkout-a: /metrics OK
checkout-b: /metrics 500 error
checkout-c: /metrics OK
```

A load balancer with health checks can pull `checkout-b` out of the healthy pool. From Prometheus's view when scraping only the load balancer address:

```promql
up{job="checkout"}
```

Output may simply be:

```text
up{job="checkout",instance="checkout.example:8080"} 1
```

`up` means **the most recent scrape of the target succeeded**, not that every replica behind the load balancer is healthy. A backend ejected by health checks may never receive a scrape request, leaving its failure invisible on the shared target's `up`.

When scraping each replica directly, the result becomes:

```text
up{job="checkout",instance="10.10.0.21:8080"} 1
up{job="checkout",instance="10.10.0.22:8080"} 0
up{job="checkout",instance="10.10.0.23:8080"} 1
```

Now we see exactly which backend cannot be scraped. Still, `up=1` **does not guarantee the replica's business API is error-free**; `/metrics` can succeed while `/orders` returns 500. Business metrics such as error rates and latencies remain essential.

### 5.1. Do Not Confuse `up=0` with a Disappeared Target

If a replica remains in Prometheus's managed target list yet fails scrapes, `up` is typically `0`. If the replica vanishes from service discovery (e.g., Pod deleted), its `up` series can **disappear from instant queries** after staleness handling. Coverage checks must therefore combine `up` status with **discovered target count** and **desired replica count** from the orchestrator.

A shared load balancer obscures both situations: Prometheus sees a single logical target whether two or two hundred replicas sit behind it.

## 6. Can Sticky Sessions, Backend Self-Labeling, or Round-Robin Solve This?

**Sticky sessions / session affinity** can make Prometheus requests repeatedly hit one backend for a while, reducing source switching temporarily—yet it does not guarantee every replica is observed. Whenever a backend restarts, sessions expire, or routing tables update, the series starts receiving samples from another process. Even if stickiness worked perfectly, all unselected backends would be missed.

**Backends emitting their own `pod` or `backend_id` labels** can separate series across backends if preserved. Yet Prometheus still scrapes only **one** backend per cycle, leaving each series sparse and irregular. The target's `instance` label remains the load balancer address, and `up` still describes only the shared target. Adding labels does not guarantee all replicas are collected.

**Polling the load balancer multiple times** does not guarantee full backend coverage either, since backend selection policies, connection pooling, locality, and health checks can repeatedly favor certain backends. Prometheus is not built to "shake" a load balancer hoping to hit every replica.

**Fan-out from one request to all backends and concatenating responses** is not automatically valid either: without carefully handling series identity, duplicate samples, and counter/histogram semantics, the response can contain conflicting samples or double-counted metrics.

## 7. Configuring Direct Per-Instance Scraping

### 7.1. Static or Slowly Changing Infrastructure

For hosts or instances with relatively fixed addresses, use `static_configs` as in Section 3.2. To attach zone labels, group targets with distinct labels:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ['checkout-az1-1.internal:8080', 'checkout-az1-2.internal:8080']
        labels:
          service: checkout
          zone: az1
      - targets: ['checkout-az2-1.internal:8080']
        labels:
          service: checkout
          zone: az2
```

Hostnames are illustrative. Every target must resolve consistently to **one single instance**, not a multi-record DNS name rotating across processes from scrape to scrape.

When instance counts change frequently, avoid editing lists manually. Service discovery updates targets automatically and minimizes visibility gaps during scaling.

### 7.2. Kubernetes: Pod/Endpoint Discovery Instead of Scraping Service ClusterIP

A Kubernetes ClusterIP Service normally distributes traffic across backing Pods. If `targets` points only to `checkout.default.svc.cluster.local:8080`, Prometheus sees just **one Service address** and receives metrics from different Pods on different scrapes. That works for application traffic, not per-Pod metrics.

One self-configured Prometheus approach discovers **Pods** and selects the metric port named `metrics`. Example Pod with annotations and named port:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-example
  namespace: shop
  annotations:
    prometheus.io/scrape: "true"
spec:
  containers:
    - name: checkout
      image: example.invalid/checkout:demo
      ports:
        - name: metrics
          containerPort: 9090
```

This manifest only **illustrates metadata and ports**, not a production deployment config. `example.invalid` is a placeholder image, not runnable. In real systems, Pods are typically managed by a Deployment or equivalent controller.

The Prometheus job can use:

```yaml
scrape_configs:
  - job_name: checkout-pods
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /metrics
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [shop]
    relabel_configs:
      # Keep only Pods explicitly opting in via annotation.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"
      # Keep only the container port named metrics.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics
      # Attach context labels for querying by Pod/namespace.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

In `role: pod` mode, Prometheus discovers targets by Pod IP and matching port. After relabeling, individual targets might be `10.244.1.10:9090`, `10.244.1.11:9090`, and `10.244.2.15:9090`. Default `instance` usually corresponds to each `PodIP:port`, while `pod` and `namespace` enable Pod-level inspection.

**Operational prerequisites:**

- Prometheus must have RBAC permissions to read discovery objects from the Kubernetes API and network routing to Pod IPs/metric ports.
- NetworkPolicies, TLS config, and endpoint authentication must allow the scraper to connect.
- Port name `metrics` and annotations must stay consistent across workloads; a wrong `keep` rule can drop targets before any scrape occurs.
- Pods are created/deleted during rollouts, so the target set changes. A missing Pod in instant `up` queries may stem from discovery/relabeling rather than scrape failure.
- Never attach unbounded labels such as request ID, user ID, or trace ID to metrics. Pod labels help debugging, yet monitor series growth at large scale.

When using **Prometheus Operator**, you can use `PodMonitor` or `ServiceMonitor` to specify Pod/endpoint selection so the operator generates scrape configs. These are **operator CRDs**, not native fields inside Prometheus's `scrape_configs`. With a properly configured `ServiceMonitor`, the controller discovers **the individual endpoints behind the Service** rather than scraping a load-balanced ClusterIP; always verify actual targets in the Prometheus UI.

### 7.3. Dynamic IP Platforms Outside Kubernetes

The same principle applies to EC2/VM autoscaling, other container orchestrators, or service meshes: use discovery to obtain **individual node/instance/endpoint addresses** (or dedicated per-source exporters). If DNS or a service registry returns only a VIP in front of a load balancer, it does not supply individual backend identities.

Prometheus supports multiple SD mechanisms plus `file_sd_configs` for dynamic target lists. Regardless of mechanism, inspect the generated target list **after target relabeling**; a config that looks like it discovers multiple endpoints can still accidentally collapse them onto one address or identical label set.

## 8. Right Labels Enable Right Analysis

Once each replica is a separate target, label design should separate **source identification** from **business aggregation**:

| Label | Purpose | Notes |
| --- | --- | --- |
| `job` | Scrape job group | Usually shared across targets of the same type |
| `instance` | Scrape endpoint identity | Defaults to target address; must distinguish independent metric sources |
| `service` | Business service name | Used for dashboard and alert aggregation |
| `namespace`, `pod` | Kubernetes workload context | Useful for Pod debugging; Pods have short lifecycles |
| `zone`, `cluster` | Infrastructure topology | Useful for correlating zone/cluster issues |
| `route`, `method`, `code` | Application-emitted HTTP metric dimensions | Use route templates (`/orders/{id}`), avoid raw URLs with IDs |

**Avoid dropping instance-identifying labels too early.** If multiple targets emit the same metric name with identical labels after relabeling, Prometheus cannot separate sources, causing sample collisions or corrupted analysis. Using `sum without(instance, pod)(...)` inside a **PromQL query** is fundamentally different from stripping `instance` before storage: query-time aggregation operates on cleanly separated series.

Example aggregate HTTP 5xx ratio across all replicas, assuming the exporter exposes `http_requests_total` with `code`:

```promql
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

The denominator needs traffic within the window; when zero or missing data occurs, handle the undefined state explicitly in dashboards/rules. Never treat `no data` as `0% errors` without an explicit operational definition.

## 9. How to Verify Per-Replica Scraping in Practice

### 9.1. Inspect Targets and Service Discovery

In the Prometheus UI:

1. Open **Status → Targets** to inspect **target count**, `endpoint`, `labels`, `UP/DOWN` state, duration, and scrape errors.
2. Open **Status → Service Discovery** if using SD to compare targets before and after relabeling.
3. Compare active target counts against expected replica counts from your Deployment, autoscaling group, or infrastructure inventory.

If five Pods are running while Prometheus shows **one target** pointing to `checkout.default.svc:9090`, revisit the architecture. Conversely, seeing five targets does not automatically prove all five Pods are right: check for duplicate targets, stale targets, or wrong ports.

### 9.2. PromQL Checks for Status and Coverage

**List scrape status per target:**

```promql
up{job="checkout-pods"}
```

**Count targets currently visible to Prometheus:**

```promql
count(up{job="checkout-pods"})
```

**Count targets scraping successfully:**

```promql
sum(up{job="checkout-pods"})
```

Since `up` normally takes only `0` or `1`, summing `up` yields the number of targets whose latest scrape succeeded; `count()` yields the number of `up` series currently present in instant query results. If target lists change or a target disappears, counts can drop without showing an extra `up=0`.

**View only failing replicas:**

```promql
up{job="checkout-pods"} == 0
```

**Status per Pod, if `pod` label is attached:**

```promql
max by (namespace, pod) (up{job="checkout-pods"})
```

If a Pod exposes multiple scraped targets/ports, `max` indicates at least one target in the Pod succeeded—**not that every endpoint in the Pod is healthy**. To inspect every endpoint, retain `instance` or container/port labels.

**Check scrape failure rate over 10 minutes per target:**

```promql
avg_over_time(up{job="checkout-pods"}[10m])
```

When an `up` series exists throughout the window, a value near `1` means almost all scrapes succeeded; near `0` means most failed. This averages **recorded samples**, not replicas missing from discovery. When targets vanish, this metric alone cannot prove all replicas are still present.

**Spot abnormal counter resets by instance:**

```promql
sum by (instance) (
  resets(http_requests_total{job="checkout-pods"}[30m])
)
```

`resets()` reflects drops detected under counter rules; legitimate restarts also cause resets. Unusually high reset counts, especially when scraping through a load balancer, are an investigation clue **rather than sole proof** of backend swapping.

### 9.3. Cross-Check Against Desired Replica State

Prometheus cannot deduce how many Pods should exist from a single load-balancer `up` series. In Kubernetes, you can scrape `kube-state-metrics` if deployed and query its metrics, or compare directly against Deployment status via the Kubernetes API. For example, `kube_deployment_spec_replicas` and `kube_deployment_status_replicas_available` measure different aspects of replica count and do not replace checking actual scrape targets.

Coverage alerts must distinguish: **registered target DOWN**, **target missing from discovery**, and **replica not ready**. These are three different conditions and may require three separate data signals to alert accurately.

## 10. Migration Procedure: Moving from Load-Balancer Scraping to Per-Instance

Suppose the current config is:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ['checkout.example:8080']
```

To migrate cleanly and verifiably to per-replica scraping:

1. **Identify metric types:** if the exporter produces per-process metrics (request counters, CPU, GC, memory, HTTP histograms), every replica needs its own endpoint. Document URLs, network topology, and current replica counts.
2. **Find the true discovery source:** pull endpoint/Pod/node lists from the orchestrator. Verify each address maps to one specific process or exporter; do not confuse Service/VIP IPs with Pod IPs.
3. **Design labels:** keep `job`/`service` stable, let `instance` distinguish targets, and add `namespace`, `pod`, `cluster`, `zone` as needed. Never put raw URLs with user IDs into labels.
4. **Switch the job to per-instance targets:** use `static_configs`, `kubernetes_sd_configs`, `file_sd_configs`, or the corresponding operator. During transition, avoid letting both old and new jobs scrape the same source and get double-counted in dashboards/rules without clear separation.
5. **Validate configuration:** run `promtool check config prometheus.yml`. Reload via your deployment workflow, verify reload status, and inspect post-relabeling targets.
6. **Verify metrics and alerts:** check `up` target counts against expected replicas; check `rate`, `histogram_quantile`, and recording rules group by the right labels.
7. **Monitor resources:** moving from one target to many increases total samples/s, series counts, CPU, and TSDB size. Tune intervals, labels, and retention accordingly.

### 10.1. Updating Dashboards and Recording Rules During Migration

If a panel previously queried:

```promql
rate(http_requests_total{job="checkout"}[5m])
```

After switching to per-instance scraping, the query returns **multiple series**. A total service traffic panel should use:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

To isolate misbehaving replicas, preserve `instance`:

```promql
sum by (instance) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
)
```

Apply `rate()` **before** summing counters across multiple processes. If `job` or `service` labels changed, update filters accordingly so charts neither go blank nor accidentally sum both old and new jobs.

## 11. When Is a Single Shared Endpoint Still Acceptable?

Not every shared endpoint is wrong. Distinguish **randomly picking a backend** from a **well-defined aggregated metric source**.

| Case | Assessment | Conditions to verify |
| --- | --- | --- |
| Load balancer distributes `/metrics` to an arbitrary replica | **Unsuitable** for per-instance metrics | Mixed data / hidden replicas; switch to per-backend scraping |
| Exporter/collector **genuinely aggregates** cluster-wide metrics and exposes stable series | Can be suitable | Sound aggregation rules, no double-counting, consistent labels/timestamps, clear failover behavior |
| Multiple collector replicas return **the exact same logical dataset** from a shared source | Consider only when behavior is guaranteed | Consistency across replicas, semantics unchanged across failovers, no duplicate/jumping counters |
| Load balancer in front of **Prometheus HTTP API / Grafana datasource** for user queries | A separate concern from scrape targets | Handle HA, query consistency, and architectural deduplication |
| Load balancer in front of a **remote write** receiver | Ingestion path, does not fix scraping | Routing/sharding, retries, deduplication, and receiver ingestion semantics |

For instance, an exporter measuring total orders from a **shared database** can expose a system-wide value. Yet if each exporter replica also emits its own process-uptime counter and a load balancer switches replicas, those process values will still jump erratically. Analyze label and metric semantics from the source, not from the URL shape.

In addition, **blackbox exporter** can be scraped via a single exporter endpoint to probe many external targets via the `target` parameter; when configured properly, each probed target carries its own identifying label. That is active probing from an exporter, not reading per-process metrics through the probed applications' load balancer.

## 12. Performance and Safety in Per-Instance Scraping

Monitoring every replica normally increases target counts. With `N` targets, each yielding `S` ingested samples per scrape at interval `T` seconds, approximate sample ingestion rate is:

```text
samples_per_second ≈ N × S / T
```

For example, a service with **60 replicas**, each returning roughly **2,000 samples** after filtering, scraped every **15 seconds**:

```text
60 × 2,000 / 15 ≈ 8,000 samples/s
```

This is a sample throughput estimate only; it excludes HTTP reading, parsing, WAL, TSDB indexing, remote write, and internal metadata series. Rather than hiding behind a load balancer to cut load, manage metric volume, design clean labels, pick sensible intervals, shard scrape scope, or adopt appropriate storage architecture.

Operational guidelines:

- Expose metric endpoints only to required networks/scrapers; enforce NetworkPolicies, firewalls, TLS, or auth as appropriate.
- Avoid `request_id`, `user_id`, and paths containing continuously changing IDs; cardinality growth creates ongoing per-series cost.
- Monitor `scrape_duration_seconds` and per-target sample counts; a slow exporter degrades data reliability for **that target**.
- Keep `scrape_timeout` no larger than the effective interval. Adjust intervals per workload tier without sacrificing per-replica visibility.
- In HA Prometheus setups, multiple Prometheus replicas scrape the same targets for high availability; configure replica labels and deduplication at aggregation/remote storage. That is completely different from putting a load balancer in front of application targets.

## 13. Hands-On: Fixing Configuration for a Four-Replica Service

### Scenario

The `inventory` service runs four instances, each exposing process metrics on port `9100`:

```text
inventory-1.internal:9100
inventory-2.internal:9100
inventory-3.internal:9100
inventory-4.internal:9100
```

Currently Prometheus scrapes only `inventory.service.internal:9100`, a hostname pointing to a load balancer. The dashboard shows `up=1`, yet `rate(inventory_requests_total[5m])` occasionally spikes wildly. One replica fails frequently without triggering any scrape alert.

**Tasks:**

1. Explain why `up=1` does not prove all four replicas are healthy.
2. Rewrite `scrape_configs` to scrape each instance individually with a `20s` interval and `6s` timeout.
3. Write PromQL queries to count present targets, count targets whose latest scrape succeeded, and calculate total requests/second.
4. If an instance is removed from discovery, does `up=0` automatically appear for that instance?
5. When scaling to 40 replicas, why should you move to service discovery and which resource metrics should you monitor?

### Reference Solution

**Configuration:**

```yaml
scrape_configs:
  - job_name: inventory
    scrape_interval: 20s
    scrape_timeout: 6s
    static_configs:
      - targets:
          - 'inventory-1.internal:9100'
          - 'inventory-2.internal:9100'
          - 'inventory-3.internal:9100'
          - 'inventory-4.internal:9100'
        labels:
          service: inventory
```

**PromQL:**

```promql
# Targets currently visible in instant queries
count(up{job="inventory"})
```

```promql
# Targets whose latest scrape succeeded
sum(up{job="inventory"})
```

```promql
# Total request rate for the service; assumes metric is a counter
sum(rate(inventory_requests_total{job="inventory"}[5m]))
```

Lines starting with `#` are documentation comments. When entering expressions into a UI supporting only single expressions, paste the PromQL expression without comments. `up=1` on the load-balancer target only confirms **one scrape request to the shared endpoint succeeded**; it never checked each replica.

When an instance disappears from discovery, that target's `up` series drops out of instant queries via staleness; **`up=0` does not appear automatically** once the target is no longer scraped. Scaling to 40 replicas makes automatic discovery essential to update targets without manual file edits. Monitor total targets, samples/s, series counts, scrape duration, CPU/memory, WAL, TSDB disk space, and remote write if enabled.

### Verification Before Signing Off

After running `promtool check config prometheus.yml` and reloading via your deployment process, confirm **Status → Targets** displays four separate targets. Verify each has its own `instance` label and actually reaches four distinct processes. In a **lab environment**, you can temporarily shut down one instance's endpoint to verify only that instance's `up` transitions to `0` while the healthy targets stay `1`.

## 14. Key Takeaways

**Load balancing business traffic and per-instance metric scraping solve two different problems.** When a single `/metrics` address sits behind a load balancer routing across processes, Prometheus splices independent counters into one series, hides failing replicas, and corrupts PromQL math. The reliable design is discovering, scraping, and preserving the identity of **each individual target**, then **aggregating in PromQL** once separate series are cleanly stored. For metric sources genuinely aggregated on the exporter side, verify consistency and logical identity explicitly before scraping via a single endpoint.

### Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `static_configs`, `relabel_configs`, Kubernetes SD, and target resolution.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): semantics of `job`, `instance`, and `up`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `resets()`, `histogram_quantile()`, and rules for counters.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): designing metrics and operationally meaningful labels.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor` and `PodMonitor` when using Prometheus Operator.
