# Cluster, Replica Identification Labels, and the Scope of `external_labels`

## Lesson Objectives

A system has two Prometheus instances scraping targets in the `prod-eu` cluster to increase availability. Each Prometheus has its own TSDB and writes data at nearly the same timestamps. The central backend receives two series:

```text
http_requests_total{cluster="prod-eu", replica="prom-a", job="api", instance="api-1:8080"} 1350
http_requests_total{cluster="prod-eu", replica="prom-b", job="api", instance="api-1:8080"} 1348
```

How does the backend know these two series are **two copies observing the same target**, rather than two independent services? Why might local PromQL on each Prometheus **lack** `cluster`/`replica` labels while remote queries have them? If an exporter already emits `cluster="staging"`, does `external_labels: {cluster: prod-eu}` overwrite it? When sending alerts to Alertmanager, should the replica label be kept?

These are the questions that determine the **identity and scope** of `global.external_labels`. Getting a single label wrong can break HA deduplication, double query traffic counts, produce duplicate alerts, or worse, **mistakenly merge data from different clusters**.

This lesson belongs to the **HA and Scalability** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. Within the overall scope of Prometheus operations—from scraping, discovery, relabeling, PromQL, rules, TSDB, and Grafana to performance/cardinality—this lesson focuses on **accurately identifying sources and replicas when exporting data/alerts externally**.

After this lesson, you will be able to:

1. Configure `global.external_labels` with proper semantics for `cluster`, `replica`, `environment`, `region`, and `shard`.
2. Explain accurately the scope of external labels across **local PromQL/TSDB**, **remote write**, **federation**, **remote read**, **Thanos sidecar**, and **Alertmanager**.
3. Distinguish external labels from `relabel_configs`, `metric_relabel_configs`, `write_relabel_configs`, rule `labels`, and `honor_labels`.
4. Understand the rule of **adding only when the series does not already have that label name**; never mistake it for "overwriting every label."
5. Design label sets with **shared cluster, distinct replica** for HA pairs, and **distinct shard** for true scrape partitions.
6. Recognize that external labels **are not** an automatic HA replication, sharding, tenant authorization, or deduplication mechanism.
7. Design `alert_relabel_configs` so replicas emit identical alert identities if Alertmanager needs to deduplicate them.
8. Explain why `labeldrop: replica` on remote write **is not equivalent** to query-layer deduplication and can cause duplicates/out-of-order errors.
9. Verify environment variables, stable label identity across restarts/rollouts, backend labels, target labels, and collision issues.
10. Run a lab with two Prometheus configs, simulate HA/dedup, and verify local–remote data before real deployment.

> **Version & vendor scope:** The `global.external_labels` configuration and the "only add when missing" principle follow [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/). How backends deduplicate, identify tenants, or organize external labels on object-store blocks depends on the system (Thanos, Cortex/Mimir, VictoriaMetrics, or another receiver) and its version. Hostnames, URLs, metric samples, and numeric results in this lesson are illustrative only.

## 1. What Are `external_labels` — and What Are They **Not**?

### 1.1. Definition

Per Prometheus, `global.external_labels` are **labels added to any time series or alerts when communicating with external systems**, including federation, remote storage, and Alertmanager.

Configuration example:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    cluster: prod-eu
    replica: prom-a
    region: eu-west
```

These three labels describe **the context of the Prometheus source** when data/alerts leave it. They are **not required** to exist as labels on every target and do not alter records already ingested in the local TSDB.

### 1.2. What `external_labels` Do

- Help remote backends identify **which cluster/region/environment** samples came from.
- Help HA query systems identify **which replica** scraped the same logical target.
- Help Thanos sidecar attach Prometheus identity to **block metadata** and query semantics.
- Are applied before `write_relabel_configs`, allowing write relabel rules to filter by `cluster`/`replica`.
- Are applied before `alert_relabel_configs` when sending alerts to Alertmanager, aiding routing/identification or allowing intentional removal on the alert path.
- Play a role in certain federation/remote-read paths, whose semantics must be verified per API/backend.

### 1.3. What `external_labels` Do **Not** Automatically Do

- **Do not add those labels to every local TSDB sample** so that local PromQL can always query them.
- **Do not modify existing labels** on a sample; do not arbitrarily override `cluster` or `job`.
- **Do not turn two Prometheus instances into a shared-disk database** or synchronize WAL/TSDB automatically.
- **Do not perform HA dedup**, choose a better replica, or prevent double counting.
- **Do not split scrape targets into shards**; explicit scrape/discovery/relabeling configuration is required to partition work.
- **Do not aggregate metrics**: `sum`, `rate`, and recording rules are separate concerns.
- **Do not replace access control** to a remote receiver: labels are not tenant authentication.
- **Do not automatically appear as labels** in alert expression output before outbound delivery; local evaluation still uses local labels.

### 1.4. Sample Flow Through Prometheus

```mermaid
flowchart TD
    A["Exporter /metrics"] --> B["Target relabeling"]
    B --> C["Scrape + metric relabeling"]
    C --> D[("Local TSDB")]
    D --> E["Local PromQL / recording rules"]
    D --> F["Remote write branch"]
    F --> G["Add missing external_labels"]
    G --> H["write_relabel_configs"]
    H --> I["Remote receiver"]
    D --> J["Thanos sidecar / federation"]
    J --> K["External labels at boundary / block metadata"]
    K --> L["Global query"]
    E --> M["Alerting rule evaluation"]
    M --> N["External labels + alert_relabel_configs"]
    N --> O["Alertmanager"]
```

This is a **conceptual diagram**; remote write, sidecar/federation, and alerting each have their own implementation steps. The key takeaway is that **local time series** and **labels used at the external boundary** belong to two distinct scopes.

### 1.5. Distinguishing Four Identity Layers

| Scope | Typical Labels | Who Controls It? | What Does It Identify? |
|---|---|---|---|
| **Target** | `job`, `instance`, `namespace`, `pod` | Service discovery, `relabel_configs` | The scraped endpoint. |
| **Local sample** | `__name__`, `job`, `instance`, `status`, `route` | Exporter, target labels, metric relabel, recording rules | A time series in local TSDB. |
| **Prometheus external** | `cluster`, `replica`, `region`, `shard` | `global.external_labels` | Prometheus source and external dataset scope. |
| **Backend/tenant** | Tenant ID/organization/ingestion partition | Receiver credentials, auth, backend config | Ingest/query/security boundary enforced by backend. |

**Do not conflate:** a label named `tenant` on a series is sender-declared data; it is not automatically an identity **authenticated by the receiver**.

## 2. Configuring `global.external_labels` and Single-Prometheus Scope

### 2.1. Placement in `prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    environment: production
    cluster: prod-eu
    replica: prom-a

scrape_configs:
  - job_name: api
    static_configs:
      - targets: ['api-1.internal:8080', 'api-2.internal:8080']
```

`global.external_labels` does not sit under `scrape_configs` or `remote_write`; it is a **Prometheus-instance-level** setting usable by **multiple external communication channels**.

Common mistake:

```yaml
# ANTI-PATTERN — wrong configuration level.
scrape_configs:
  - job_name: api
    external_labels:
      cluster: prod-eu
```

Do not use this section to attach labels per scrape job. To attach `cluster` to **local series of a specific job**, use target labels/`relabel_configs` appropriately.

### 2.2. Local Queries Do Not Necessarily Contain `cluster`/`replica`

Suppose the exporter does not emit those two labels. On local Prometheus A:

```promql
up{job="api"}
```

The local result may be:

```text
up{job="api", instance="api-1.internal:8080"} 1
up{job="api", instance="api-2.internal:8080"} 1
```

**Not necessarily**:

```text
up{cluster="prod-eu", replica="prom-a", job="api", instance="api-1.internal:8080"} 1
```

Meanwhile, at the **remote backend**, the same series may carry `cluster="prod-eu"` and `replica="prom-a"` after external-label processing.

Consequence: a local selector:

```promql
up{cluster="prod-eu"}
```

may return an **empty vector** even though `global.external_labels.cluster` is valid. To verify external labels on Prometheus, **you cannot rely solely on local PromQL**.

### 2.3. `sum by(cluster)` Locally Does Not Automatically Group by External Label

Example:

```promql
sum by (cluster) (rate(http_requests_total[5m]))
```

If all local series **lack `cluster`**, the aggregation merges them into a single group **without a cluster label**, rather than consulting `global.external_labels` and attaching cluster to the output.

To make local PromQL genuinely group by cluster, introduce `cluster` into **local series** upfront (appropriate target labels/instrumentation), or choose a designed and tested recorded-metric/label transformation strategy while avoiding identity collisions after aggregation.

### 2.4. Recording Rules Still Store Series with Local Label Semantics

Example:

```yaml
groups:
  - name: api-rates
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

The recorded metric is stored with labels from **the PromQL result and rule labels** (if declared). `external_labels` are not automatically local labels on the recorded metric. When the recorded series is remote-written, external labels may then be added on the outbound path.

If a recorded metric needs `cluster` locally, design explicit local labels/rule `labels`. Do not inject `replica` into a recorded rule just to "add external identity" when the backend already handles HA dedup—that easily breaks semantics.

### 2.5. Self-Monitoring `/metrics` and the Targets API Do Not Automatically Attach All External Labels

Prometheus `/metrics` exposes process metrics; another Prometheus scraping that endpoint sees scrape labels **per the observer's configuration**, rather than automatically inheriting the observed server's `external_labels`.

`/api/v1/targets` describes discovered/active target labels; it is not an API returning final remote-write output labels. To debug external labels, combine **effective configuration**, remote receiver queries, Thanos sidecar metadata, or Alertmanager payloads depending on the path.

### 2.6. One External-Label Set Across Multiple Endpoints

If:

```yaml
global:
  external_labels:
    cluster: prod-eu
    replica: prom-a

remote_write:
  - name: analytics
    url: https://analytics.example.invalid/api/v1/write
  - name: backup_remote
    url: https://backup.example.invalid/api/v1/write
```

then both destinations start from **the same global external-label set**, though each endpoint may have `write_relabel_configs` that alter labels or filter samples afterward. `external_labels` is not a **per-`remote_write`-entry** configuration.

**To add classification specific to one endpoint**, use that endpoint's `write_relabel_configs` with due attention to identity/tenancy, rather than changing global labels and unintentionally affecting federation/Alertmanager and other endpoints.

## 3. Precedence Rule: Add Labels Only When **Not Already Present**

### 3.1. Not a Global `override` Layer

Per Prometheus configuration, when communicating externally, **external labels are added only when a time series does not already have a label of the same name**. If the series already has that label name, the existing value is preserved and the external label of the same name is not applied to that series.

Example:

```yaml
global:
  external_labels:
    cluster: prod-eu
    environment: production
    replica: prom-a
```

| Local Sample Labels | External Labels Added | Labels Observed on Remote Path |
|---|---|---|
| `{job="api",instance="a"}` | cluster, environment, replica | `cluster="prod-eu",environment="production",replica="prom-a"` |
| `{cluster="prod-eu",job="api"}` | environment, replica | Preserves local cluster prod-eu |
| `{cluster="staging",job="api"}` | environment, replica | **Preserves local cluster staging**, does not change to prod-eu |
| `{environment="test",job="api"}` | cluster, replica | **Preserves local environment test** |
| `{replica="source-x",job="api"}` | cluster, environment | **Preserves local replica source-x**, does not change to prom-a |

This rule matters greatly if **an exporter, federation source, or custom job** already emits `cluster`, `replica`, or `environment` with a different meaning. Setting external labels properly in YAML **will not automatically fix mislabeled source data**.

### 3.2. Two Ways to Prevent Collisions

**Approach A — use distinct label names for Prometheus-level identity.** For example, if the source emits `cluster` to denote a Kubernetes app cluster while external identity needs to identify the monitoring system:

```yaml
global:
  external_labels:
    prometheus_cluster: monitoring-prod-eu
    prometheus_replica: prom-a
```

However, backends like Thanos or Mimir may be configured to recognize replicas via **expected label names**. Renaming labels must be synchronized with receiver/query/sidecar configs rather than picking an unfamiliar name and expecting dedup to auto-detect it.

**Approach B — align the label contract with instrumentation/scraping.** Ensure `cluster` on the sample shares the exact same meaning as `external_labels.cluster`; if all sources must change, apply updates during scrape/relabeling or on the backend with a migration plan.

### 3.3. Do Not Use `honor_labels` to Force External Labels to Overwrite

Within `scrape_configs`, `honor_labels` resolves **conflicts between scraped data labels and server-side target labels** (such as `job`, `instance`). It **does not control** the precedence rule of `global.external_labels`.

```yaml
scrape_configs:
  - job_name: federated-upstream
    honor_labels: true
    metrics_path: /federate
    # ...
```

Regardless of whether `honor_labels` is `true` or `false`, external labels still apply only when the series **lacks that label** during external communication. Do not try to fix a `cluster` conflict by flipping a boolean without inspecting the data.

### 3.4. Why Are `job` and `instance` Usually Not External Labels?

`job`/`instance` identify the **scrape target**. If you set:

```yaml
global:
  external_labels:
    instance: prometheus-a
```

most samples already have `instance`, so the external label will not alter them. Local samples lacking `instance` may receive `instance="prometheus-a"` on the external path, creating inconsistent identities. To identify a replica, use a dedicated label such as `replica` or `prometheus_replica`.

### 3.5. "Empty Labels" and "Missing Labels" Need Testing

In Prometheus's label model, selectors may treat an empty label value equivalently to an absent label in certain matches. However, **external-label addition order and outbound label rewrites** must be verified on the actual version/data source, especially if a metric already carries a label of the same name with value `""`.

**Conservative approach:** never use empty identity labels. Never allow `cluster: ""` or `replica: ""` in production. Reject configs missing environment variables before rollout instead of relying on empty-label behavior for HA dedup.

## 4. How `external_labels` Differ from Other Relabeling Layers

### 4.1. Timing Comparison Table

| Mechanism | Where Declared | Target Object | When It Runs | Impact on Local TSDB? |
|---|---|---|---|---|
| `relabel_configs` | `scrape_configs` | Targets | Before scrape | Yes, alters targets/labels attached to samples |
| `metric_relabel_configs` | `scrape_configs` | Scraped samples | Before ingestion | Yes, alters/drops samples before local write |
| `global.external_labels` | `global` | Outgoing time series/alerts | Outbound boundary to external systems | Does not directly alter local TSDB |
| `write_relabel_configs` | Each `remote_write` | Outgoing remote samples | **After external labels** | Does not alter local; per-endpoint |
| `alert_relabel_configs` | `alerting` | Outgoing alerts | **After external labels** | Does not alter local metrics |
| Recording rule `labels` | `groups[].rules[]` | Recorded metric samples | Before saving recorded series | **Yes**, writes series with rule labels |
| Alerting rule `labels` | `groups[].rules[]` | Alert instances | During alert evaluation | Alters alert instance labels; affects route/dedup |

From this table: "needing `cluster` in local dashboards" is **a different requirement** from "needing `cluster` when shipping data to Thanos."

### 4.2. Example Using `relabel_configs` to Create Local `cluster`

```yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ['api-1.internal:8080']
    relabel_configs:
      - target_label: cluster
        replacement: prod-eu

global:
  external_labels:
    cluster: prod-eu
    replica: prom-a
```

With this static target, `cluster` is added **before scraping** to the target's label set, so local metrics can carry `cluster="prod-eu"`. During remote write, the same-named external label `cluster` does not overwrite it; the missing `replica` is added.

**Warning:** if you have hundreds of jobs, a `relabel_configs` entry on **one job** does not make `cluster` a local label across all jobs. That is valid if intended for only certain sources, but must be consistent when writing global PromQL.

### 4.3. Example of `write_relabel_configs` Filtering by External Cluster

```yaml
global:
  external_labels:
    cluster: prod-eu
    replica: prom-a

remote_write:
  - name: prod_metrics
    url: https://remote.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [cluster]
        regex: prod-eu
```

`write_relabel_configs` runs **after external labels**, so this rule can see `cluster="prod-eu"` even if the local TSDB lacks a `cluster` label. If a local series already carries `cluster="staging"`, that sample is **filtered out of remote write** because the external label does not overwrite it.

**Do not use this filter as the sole tenant security boundary.** Label values can originate from instrumentation or target relabeling; the receiver must still authenticate/authorize.

### 4.4. Dropping a Label at the Sender Does Not Perform Aggregation

Anti-pattern:

```yaml
remote_write:
  - url: https://remote.example.invalid/api/v1/write
    write_relabel_configs:
      - action: labeldrop
        regex: replica
```

Two Prometheus instances A and B send the same logical series:

```text
{cluster="prod-eu",replica="a",job="api",instance="api-1"} 1000
{cluster="prod-eu",replica="b",job="api",instance="api-1"} 1003
```

If `replica` is dropped at the **sender** on both, the receiver may see two writers pushing to **the same time-series identity**, causing duplicates/out-of-order errors or losing the ability to distinguish both sources. That is not deduplication. Rather, **preserve the replica label at ingestion** and let an HA-designed query/ingestion backend handle it.

### 4.5. Layer-by-Layer Conflict Inspection Order

```text
Scraped metric labels      → exporter / target honor_labels
Target relabeling          → relabel_configs
Sample relabeling          → metric_relabel_configs
Local TSDB                 → labels actually present
External boundary          → external_labels adds only missing labels
Remote destination branch  → write_relabel_configs may alter/drop labels afterward
Backend ingestion          → receiver labels, HA-dedup, tenant/auth policies
Backend query              → query dedup + selectors + aggregation
```

When a label differs from expectations on the backend, inspect **the entire chain**, not just one line under `global.external_labels`.

## 5. Designing `cluster`, `replica`, `environment`, and `region` Labels

### 5.1. Three Label Classification Questions

- **Same logical targets, two processes?** → Differ in `replica`, while `cluster`, `environment`, and `region` stay stable and compatible across the HA group.
- **Two genuinely different clusters?** → Differ in `cluster` (or appropriate source label) so they are never mistaken for two replicas of one dataset.
- **One cluster split into multiple disjoint scrape shards?** → Each shard needs a distinguishing identity (such as `prometheus_shard`); they are **not** equivalent replicas to deduplicate.

Example:

| Prometheus | Logical Cluster | Replica | Shard | Relationship |
|---|---|---|---|---|
| A | prod-eu | a | 0 | HA with B in shard 0 |
| B | prod-eu | b | 0 | HA with A in shard 0 |
| C | prod-eu | a | 1 | Different shard, targets differ from A/B |
| D | prod-eu | b | 1 | HA with C in shard 1 |
| E | prod-us | a | 0 | Different cluster, never dedup with A |
| F | staging-eu | a | 0 | Different environment, never dedup with A |

### 5.2. A/B Configuration Template

**Replica A:**

```yaml
global:
  external_labels:
    environment: production
    region: eu-west
    cluster: prod-eu
    prometheus_shard: "0"
    replica: prom-a
```

**Replica B:**

```yaml
global:
  external_labels:
    environment: production
    region: eu-west
    cluster: prod-eu
    prometheus_shard: "0"
    replica: prom-b
```

All **non-replica** labels must share the exact same values within the same HA group. The query backend must be configured with **the exact replica-label name**; `replica` is merely a convention, not magic auto-detected by every remote store.

### 5.3. Do Not Confuse "Two Replicas" with "Two Shards"

Two Prometheus instances scraping **non-overlapping target sets** is **sharding**. If given the same `cluster` and differing only in `replica` without a distinguishing shard label, the query layer may judge them as HA replicas and **incorrectly drop data**.

Two HA Prometheus instances normally scrape **the same logical targets**; snapshots at each replica may differ in timing and transient missed samples, yet they are two interchangeable sources for the same series set.

### 5.4. Minimal vs. Extended Label Sets

| Level | Suggested Labels | When Is It Sufficient? |
|---|---|---|
| Minimal | `cluster`, `replica` | Single unambiguous environment/region in backend; backend understands `replica`. |
| Multi-environment | `environment`, `cluster`, `replica` | Prod/staging exist where cluster names might overlap across environments. |
| Multi-region | `environment`, `region`, `cluster`, `replica` | Need to distinguish failure domains and multiple clusters. |
| Sharding + HA | Add `prometheus_shard` | Each shard scrapes a different partition; replicas of one shard share the shard ID. |
| Multi-tenant | Optionally add `tenant` per data contract | Requires **separate backend authorization**, not just a label. |

**Design around real identity** rather than stuffing every metadata attribute: too many labels complicate configs, increase remote label combinations, and make backend mapping/dedup harder to review.

### 5.5. Naming Must Be Stable and Have a Single Owner

Recommended:

- `cluster`: **logical** identifier of the monitored cluster, stable across restarts.
- `replica`: **instance/replica slot** ID distinguishing HA members; avoid random values that change on every Pod recreation if stable identity is desired.
- `region`: deployment region meaningful for data/query separation.
- `environment`: production/staging/lab per organizational policy.
- `prometheus_shard`: partition of targets owned by the instance.

Avoid using `pod_uid` as `replica` if it changes on every deploy unless the backend is explicitly designed for churn; constantly changing identities create extra series remotely and make HA dedup harder to trace.

### 5.6. Difference Between Instance Identity and Target Identity

`instance="api-1:8080"` is the **target**, while `replica="prom-a"` is the **Prometheus collector**. Do not set `replica` to a target hostname or use `instance` as a substitute for the HA label.

With a cluster of 100 targets, replica `prom-a` collects 100 `up` series (one per target), and replica `prom-b` collects 100 as well. The `replica` label lets the backend pair the 100 corresponding pairs, not just 1 sample for "the whole Prometheus."

## 6. Prometheus HA: External Labels Are a Prerequisite for Dedup, **Not** Dedup Itself

### 6.1. Two Independent Prometheus Architecture

```mermaid
flowchart LR
  T["100 targets of prod-eu"] --> A["Prometheus A"]
  T --> B["Prometheus B"]
  A --> DA[("Independent TSDB A")]
  B --> DB[("Independent TSDB B")]
  A -->|cluster=prod-eu; replica=a| R["Remote ingest / global query"]
  B -->|cluster=prod-eu; replica=b| R
  R --> Q["Proper HA dedup per backend"]
  Q --> G["Grafana / dashboards / SLO"]
```

This pair provides HA at the **collection** layer: if A fails to scrape, B can still scrape, provided they lie on sufficiently independent failure domains. **TSDBs A and B do not share a data directory.** Values/timestamps may differ due to unsynchronized scraping.

### 6.2. Without Dedup, `sum` Can Double Traffic

Over a 5-minute window, the remote backend holds:

```text
rate(http_requests_total{cluster="prod-eu",replica="a",job="api"}[5m]) ≈ 100/s
rate(http_requests_total{cluster="prod-eu",replica="b",job="api"}[5m]) ≈ 100/s
```

Query:

```promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

if executed **directly across two un-deduplicated raw streams**, can return ~200/s even though real traffic is only ~100/s.

### 6.3. `sum without(replica)` Is Not a Solution

```promql
sum without (replica) (
  rate(http_requests_total[5m])
)
```

This expression drops `replica` from the **grouping output**, yet still **sums both** rates, so it still double-counts. It is **aggregation**, not an HA dedup algorithm.

`avg without(replica)` or `max without(replica)` sometimes produce close numbers in simple cases, yet they are **not** equivalent to reliable HA dedup: replicas can go missing, have unsynchronized timestamps, resets, gaps, or differing histogram buckets/labels. Use a **real backend/query-layer dedup mechanism**.

### 6.4. Proper Dedup Requires Declaring the "Replica Label" to the Query Layer

In Thanos, Querier has an option to declare replica labels, for example:

```bash
# Illustrative Thanos Querier config syntax; StoreAPI targets must be configured separately.
thanos query \
  --query.replica-label=replica \
  --endpoint=thanos-sidecar-a.internal:10901 \
  --endpoint=thanos-sidecar-b.internal:10901
```

Thanos query layer treats `replica` as a label **permitted to be dropped when merging two HA sources**; the remaining labels—such as `cluster`/`prometheus_shard`—define the group. Depending on version, StoreAPI connection methods, flags, and dedup behavior can vary; consult **Thanos Query docs for the deployed version** rather than copying a single flag and assuming the whole system is HA.

Other remote-write backends may deduplicate **at ingest** or **at query time**, with different tenant/replica settings; `global.external_labels` does not automatically force them to deduplicate.

### 6.5. Example of a Wrong vs. Intention-Aligned Query

**Wrong:**

```promql
sum(rate(http_requests_total{cluster="prod-eu"}[5m]))
```

run against a source holding **two raw un-deduplicated streams** A/B.

**Architecturally right:** configure HA dedup in the backend/query layer, then run the same intended query on the **deduplicated datasource**:

```promql
sum(
  rate(http_requests_total{cluster="prod-eu"}[5m])
)
```

The PromQL text looks identical; **the difference lies in whether the queried datasource handles HA dedup**. Clearly label which Grafana datasources are raw vs. deduplicated.

### 6.6. Why Must a Shard Label Never Be Treated as a Replica Label?

A system splits 100 targets:

```text
Shard 0 → targets 1–50
Shard 1 → targets 51–100
```

The two shards **do not collect the same data**. If query dedup is configured with `prometheus_shard` as a replica label, the backend may discard part of the data thinking both shards are equivalent. `replica` is the label meant for **two interchangeable sources of the same shard**.

Right:

```text
HA group 0: cluster=prod-eu, shard=0, replica=a/b  → targets 1–50
HA group 1: cluster=prod-eu, shard=1, replica=a/b  → targets 51–100
```

### 6.7. Different Clusters Sharing `replica=a` Is Normal

`prod-eu/replica=a` and `prod-us/replica=a` are **two different groups** because `cluster` differs. `replica` need not be globally unique across all clusters as long as non-replica identity labels sufficiently distinguish them.

However, if two clusters emit series with the same `job`/`instance` and **the same external cluster by misconfiguration**, the backend may mistake them for HA equivalents and merge/dedup erroneously. This is why `cluster` must be treated as a **governance contract**, not decorative metadata.

### 6.8. HA Aids Availability, Not Automatically Data Completeness

When A and B scrape the same target, you may see:

- Both succeed, yet timestamps differ by a few seconds.
- A drops some scrapes, while B provides replacement samples.
- Both A and B lose the target or hit the same relabeling bug → both miss the metric.
- Both depend on the same route/network to the receiver → both suffer remote-write lag.
- One replica goes down, yet backend queries stay up via the other replica.

Therefore, measure **uptime/query completeness** and simulate single-replica failure rather than just checking `replicas=2` in Kubernetes.

## 7. Thanos: External Labels Are Also **Block Metadata**

### 7.1. Sidecar Propagates Prometheus Context

In the Thanos sidecar model:

```mermaid
flowchart LR
  A["Prometheus A: TSDB A"] --> S["Thanos Sidecar A"]
  S --> O[("Object storage blocks")]
  S --> Q["Thanos Querier / StoreAPI"]
  O --> G["Store Gateway"]
  G --> Q
  Q --> R["Thanos Query HTTP / Grafana"]
```

Per Thanos documentation, sidecar reads Prometheus's **external labels** to identify the source, and when uploading blocks writes them into `meta.json` under `thanos.labels`. Raw local Prometheus data does not necessarily carry those labels on every individual time series.

### 7.2. What Are External Labels in Block Metadata Used For?

Thanos can use them to:

- Identify the **producer/owner** of a block.
- Group blocks from the same source for valid compaction.
- Distinguish clusters/regions/shards when querying system-wide.
- Identify **replication labels** eligible for HA dedup.
- Support Store API filtering and query scoping in large clusters.

If `cluster` changes arbitrarily across restarts, historical blocks before/after may fall into **different identity groups**; consistency of querying/retention/compaction becomes hard to manage.

### 7.3. Thanos Requires Uniquely Identifying Labels

Thanos sidecar docs emphasize that external labels must provide a **unique identifier for a Prometheus source across the entire Thanos system**. With A/B in the same cluster, use distinct `replica` labels so A and B do not share identical external label sets.

```text
Thanos sidecar A: {cluster="prod-eu", replica="a"}
Thanos sidecar B: {cluster="prod-eu", replica="b"}
Thanos sidecar C: {cluster="prod-us", replica="a"}
```

Key-value pairs of A and B differ; C differs by cluster. If another shard also uses `cluster=prod-eu,replica=a`, add `shard` or another label to prevent collisions.

### 7.4. Simplified Prometheus + Sidecar Configuration

```yaml
# prometheus-a.yml
global:
  external_labels:
    cluster: prod-eu
    replica: prom-a
    prometheus_shard: "0"

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ['localhost:9090']
```

Thanos sidecar is typically configured with the Prometheus URL and the same source TSDB path:

```bash
# Illustrative — add appropriate auth/TLS, StoreAPI endpoint, and object-store config.
thanos sidecar \
  --prometheus.url=http://localhost:9090 \
  --tsdb.path=/var/lib/prometheus \
  --objstore.config-file=/etc/thanos/bucket.yml
```

This is **not a complete production manifest**. When uploading blocks, Thanos enforces specific requirements around block durations/compaction, retention, bucket credentials, and version compatibility. Do not run sidecar with just these few flags and assume data retention is safeguarded.

### 7.5. Sidecar Does Not Turn TSDB into Shared-Disk HA

Both Prometheus instances must have **separate local TSDB paths**; sidecar reads metadata/blocks from its paired Prometheus via supported mechanisms. Do not mount the same TSDB path for A and B to "save volumes." `external_labels` also do not grant multi-writer permission.

### 7.6. Do Not Conflate Prometheus `external_labels` with Labels Created by Thanos Receive

When using Thanos Receive, the receiver may also add labels for **the receiver itself** (such as `receive_replica`) in metadata to distinguish receive instances. That is not the Prometheus scraper's `replica`.

Use distinct label namespaces for **scraper replicas** and **receiver replicas** to avoid identity/HA grouping collisions. This also helps when debugging unexpected multiple streams in queries.

### 7.7. Common Pitfalls with Thanos

| Mistake | Consequence |
|---|---|
| Two sidecars advertise **the exact same full external label set** | Cannot distinguish the two block/StoreAPI sources. |
| Omitting `replica` on HA sidecar B | Query layer cannot pair the HA replicas properly. |
| Adding `shard` to the dedup replica labels list | Risk of mistakenly dropping data from another shard. |
| Changing `cluster` when moving nodes while the logical cluster is unchanged | Split identity; fragmented queries/metadata. |
| Setting `replica` to Pod UID changing on every rollout | Churn and difficulty tracking HA groups. |
| Local exporter already emits conflicting `cluster` | Outgoing series differ from Thanos meta/receiver expectations. |
| `sum` over raw A/B without query dedup enabled | Double counting. |

**Conclusion:** external labels are **identifying keys**, yet **Thanos/remote backends must be explicitly configured** to know which keys perform dedup and which partition data.

## 8. Alertmanager: When Should `replica` Be Dropped on the Alert Path?

### 8.1. Two HA Prometheus Instances Evaluating the Same Alert

Two Prometheus instances A and B run the same rule:

```yaml
groups:
  - name: api-alerts
    rules:
      - alert: ApiHighErrorRate
        expr: |
          (
            sum by (job) (rate(http_requests_total{status=~"5.."}[5m]))
            /
            sum by (job) (rate(http_requests_total[5m]))
          ) > 0.05
        for: 5m
        labels:
          severity: page
        annotations:
          summary: 'API error ratio > 5% for job {{ $labels.job }}'
```

Note: `$labels` are the **alert instance** labels derived from the expression; `$externalLabels` is used when explicitly referencing Prometheus's global labels in templates.

With external labels:

```yaml
# Prometheus A
global:
  external_labels:
    cluster: prod-eu
    replica: a

# Prometheus B
# external_labels: cluster=prod-eu, replica=b
```

When alerts are sent to Alertmanager, external labels are added. If alert A carries `replica=a` and B carries `replica=b`, **the alert label sets differ**, so Alertmanager may treat them as two separate alert instances; notification dedup/grouping may not work as expected.

### 8.2. `alert_relabel_configs` Runs **After External Labels**

Per Prometheus config docs:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets: ['alertmanager.internal:9093']
```

This rule **applies only to alerts on the Alertmanager outbound path**; it does not alter remote-write time series and does not delete `replica` from TSDB.

When both HA replicas send the same alert:

```text
Before alert_relabel:
  A: {alertname="ApiHighErrorRate",job="api",cluster="prod-eu",replica="a",severity="page"}
  B: {alertname="ApiHighErrorRate",job="api",cluster="prod-eu",replica="b",severity="page"}

After alert_relabel:
  A: {alertname="ApiHighErrorRate",job="api",cluster="prod-eu",severity="page"}
  B: {alertname="ApiHighErrorRate",job="api",cluster="prod-eu",severity="page"}
```

If all remaining labels match and they go to the same Alertmanager cluster/route, they can be processed as **the same alert identity** for notification dedup.

### 8.3. Dropping `replica` on **Alerts** Can Be Right, While Dropping It on **Metrics** Can Be Wrong

| Data Path | Desired Outcome | Common Rule |
|---|---|---|
| Remote-write HA metrics | Receiver/query knows which replica sent which samples | **Keep `replica`**, configure dedup at backend. |
| Thanos sidecar block metadata | Know which replica owns which blocks | **Keep `replica`** in external identity. |
| Alerts sent to Alertmanager | Two replicas firing the same alert **do not send repeat notifications** | Can use **`alert_relabel_configs: labeldrop replica`**. |
| Local queries/recording | Query accurately against labels present in local series | Do not assume external `replica` is present. |

Copying a "drop replica" recipe and pasting it into the wrong place (remote write instead of alert relabel) can break identity.

### 8.4. Alerts Must Still Distinguish Clusters

Do not do this:

```yaml
# ANTI-PATTERN if Alertmanager needs to distinguish prod-eu and prod-us.
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: 'cluster|replica'
```

Then alerts with the same `alertname`/`job` in `prod-eu` and `prod-us` can collapse into **the same identity** if no distinguishing label remains. Drop only the replica label when the two sources are genuinely **HA for the same logical alert**, preserving `cluster`/`environment` and critical partitioning labels.

### 8.5. Alert Rule `labels` and `external_labels` Differ

An alert rule can set its own:

```yaml
labels:
  severity: critical
  team: platform
```

These are **alert instance labels**. External labels are added along the Alertmanager outbound path if the key is not already present. If an alert rule already sets `replica` with another meaning, the external `replica` may not be added. To prevent that, avoid reusing external identity label names for semantically different alert rule fields.

In alerting templates, Prometheus also provides `$externalLabels` to explicitly read global external labels when composing annotations, yet **templates themselves do not alter alert identity**:

```yaml
annotations:
  summary: 'High errors in {{ $externalLabels.cluster }} / {{ $labels.job }}'
```

### 8.6. Alertmanager Grouping Is Not Automatically Dedup

Alertmanager provides `group_by`, grouping, inhibition, routing, and notification dedup. If two alert instances differ in `replica`, they may land in **the same notification group** yet remain **two alerts** inside that group. Do not equate "only one message" with "only one alert identity."

When testing, inspect:

- Alert labels before and after `alert_relabel_configs`.
- How many alert instances the Alertmanager API/UI receives.
- How `group_by` and routes behave.
- If only one Prometheus is firing while the other has not reached `for` due to scrape timing, do not force both alert states to stay locked in step.

### 8.7. Two HA Directions Differ

**Metrics HA:** needs to know replicas so the query layer picks valid samples and avoids double counting.

**Alerting HA:** the same alert emitted by multiple evaluators may need a **stable label identity** for notification dedup. The two pipelines should apply **different replica-label rules at their respective stages**.

## 9. Federation: `external_labels` Outbound, `honor_labels` Inbound

### 9.1. Purpose of Federation

Federation lets an **upstream** Prometheus pull selected series from one or more **downstream** Prometheus instances via `/federate`. It is a hierarchical aggregation/monitoring mechanism; it does not automatically provide Thanos-Query-style HA dedup.

```mermaid
flowchart TD
  A["Prometheus A prod-eu"] -->|/federate| F["Prometheus global"]
  B["Prometheus B prod-us"] -->|/federate| F
  F --> G["Global PromQL"]
```

Source Prometheus instances can attach `cluster` to distinguish exported data over federation. The upstream Prometheus must avoid accidentally overwriting/replacing source-provided labels.

### 9.2. Scraping `/federate` per Official Documentation

Example configuration on the **upstream Prometheus**:

```yaml
scrape_configs:
  - job_name: federate
    scrape_interval: 30s
    honor_labels: true
    metrics_path: /federate
    params:
      'match[]':
        - '{job="api"}'
        - '{__name__=~"job:.*"}'
    static_configs:
      - targets:
          - prometheus-eu.internal:9090
          - prometheus-us.internal:9090
```

`honor_labels: true` preserves labels emitted by the **federation source endpoint** instead of letting the upstream Prometheus's target labels overwrite colliding names. However:

- It **does not** enable automatic HA dedup.
- It **does not** force upstream `external_labels` to overwrite source labels.
- It **does not** invent unique identities for sources if downstream Prometheus instances use identical external labels.

### 9.3. Distinguish Federation Source Labels from Collector Labels

Suppose `prometheus-eu` returns:

```text
up{job="api",instance="api-1",cluster="prod-eu"} 1
```

Global Prometheus stores the series with `cluster="prod-eu"` received from federation. If it also declares:

```yaml
global:
  external_labels:
    cluster: monitoring-global
```

when it **remote-writes the series that already has `cluster="prod-eu"`**, the source value is kept because same-named external labels **do not override**. If a federation source **lacks** `cluster`, Global Prometheus's outbound path may attach `monitoring-global`.

This can leave the final label set **inconsistent**. Establish a clear **naming contract**: `source_cluster` vs. `monitoring_cluster`, or ensure upstream metadata is emitted consistently.

### 9.4. Federation Should Not Be Used to Blindly Mix Two HA Replicas

If a global Prometheus scrapes `/federate` directly from both A and B of the same logical cluster, then stores both streams **without a replica label**, it can generate duplicates/collisions or double results. Federation merely pulls data; **it does not perform Thanos-like dedup**.

To achieve HA across multiple sources, use an appropriate observability architecture (HA query layer/remote backend or intentional federate source selection) while preserving cluster/replica identity.

### 9.5. Conditional Use of Federation for Global Aggregates

One option to reduce sample volume on the upstream Prometheus is federating only **aggregated recording rules** from source Prometheus instances. Still preserve critical cluster/source labels so two sources do not emit identical recorded metric names and labels.

`global.external_labels` aids identity on export, while **deciding which metrics are federated** belongs to `match[]` selectors and upstream scrape configuration.

## 10. Remote Read and External-Label Matching

### 10.1. Remote Read Does Not Share Remote Write's Simple Semantics

Prometheus supports `remote_read` so the local query engine can query samples from a remote server via the corresponding API. Per the [Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/), external labels also affect **request selectors** and **response labels**:

- A Prometheus **exposing remote read** may attach external labels to returned series at response time; they **are not stored in local TSDB**.
- A Prometheus **querying remote read** may add its own external labels to equality matchers, then strip them from the response per API semantics.
- If external labels on both sides are incompatible, queries may **return no data** even though the remote backend holds samples.

These details refute the oversimplified claim that "external labels appear only in remote write." Official scope covers **remote read and federation/alerts** as well, with distinct rules per direction.

### 10.2. `filter_external_labels` in `remote_read`

Example:

```yaml
remote_read:
  - url: https://read.example.invalid/api/v1/read
    filter_external_labels: true
```

Current configuration docs state `filter_external_labels` defaults to **true**: using external labels as selectors when sending remote-read requests. If the querying Prometheus has the wrong cluster label, requests can filter out all data from the remote backend.

**It is not recommended** to flip this to `false` directly in production just to "make queries return data" without evaluating multi-cluster separation/tenant isolation. Verify expected labels at both the receiver and the querying side.

### 10.3. Mismatch Example

```text
Querying Prometheus external_labels:
    cluster = prod-eu

Remote store only has:
    cluster = prod-us

Remote read request adds equality filter cluster=prod-eu
    → may return an empty result.
```

Hence, an empty remote-read query does not automatically mean "raw samples were lost." Check effective external labels of the querying Prometheus, the filter setting, and actual labels in the remote store.

### 10.4. Safety Boundaries

Not all vendors support the Remote Read API identically; parameters/query backends may vary across releases. Do not copy a remote-write or Thanos-sidecar recipe directly onto remote read without verifying support and desired semantics.

## 11. Environment Variables, Kubernetes, and `replica` Stability

### 11.1. The `replica` Label Should Be a Stable Identity for an HA Slot

When running a two-replica Kubernetes StatefulSet, Pod names may be:

```text
prometheus-main-0
prometheus-main-1
```

These names normally stay stable by ordinal across Pod recreations. Pod name can serve as `replica` if aligned with the query/remote contract. Avoid using `POD_UID`/random per-restart values as labels unless you have a plan to manage churn.

### 11.2. Prometheus Config Supports Referencing Environment Variables

In recent Prometheus configuration docs, `external_labels` can reference environment variables as `$VAR` or `${VAR}`; undefined variables are replaced with an empty string, and a literal `$` can be escaped with `$$`.

Example:

```yaml
global:
  external_labels:
    cluster: ${CLUSTER_NAME}
    replica: ${POD_NAME}
    environment: ${ENVIRONMENT}
```

**This does not mean** the YAML file is always pre-rendered by Helm/`envsubst`. Distinguish:

- Environment variables substituted by the **Prometheus config parser** on load in supported versions.
- Helm/Operator templates generating final configs differently.
- Other config fields/flags that **do not** support substitution like external labels; do not overgeneralize.

### 11.3. Example Pod Env from Downward API

Illustrative Pod snippet:

```yaml
containers:
  - name: prometheus
    image: prom/prometheus:<validated-version>
    env:
      - name: POD_NAME
        valueFrom:
          fieldRef:
            fieldPath: metadata.name
      - name: CLUSTER_NAME
        value: prod-eu
      - name: ENVIRONMENT
        value: production
    args:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
```

This snippet **is not a complete Kubernetes manifest**; you need a Deployment/StatefulSet, RBAC, headless service, separate PVCs, container resources, and scrape configs per your deployment model.

Combined with `prometheus.yml` in section 11.2, Pod 0/1 replicas are substituted via their respective environments.

### 11.4. Undeclared Variables: A Severe Failure Mode

If config has:

```yaml
global:
  external_labels:
    cluster: ${CLUSTER_NAME}
    replica: ${POD_NAME}
```

yet `POD_NAME` is absent from the container environment, `replica` risks evaluating to an empty string per documented substitution semantics. If both replicas collapse to the same identity (or lack an effective label), Thanos/remote backends may fail to recognize them as two distinct sources.

**Preflight checks must block this failure**, for example:

1. Verify environment variables exist inside the container.
2. Inspect effective config at `/api/v1/status/config` (authorized management path).
3. Verify labels arriving at the receiver/Thanos StoreAPI, not just templates.
4. Configure alerts or deployment guards when cluster/replica is empty or duplicated.

### 11.5. Helm/Operator Often Uses Its Own Orchestration Layer

With Prometheus Operator, configuration may stem from custom resources, Helm chart values, and templates/controllers. Field/CRD names change across chart/operator versions, so do not invent an arbitrary `externalLabels` field expecting every chart to honor it.

Do:

- Check **the values/CRD schema for the exact deployed version**.
- Inspect the rendered config actually loaded into Prometheus.
- Compare A/B for **same cluster, different replica**, ensuring both do not fall back to one default value.
- Never set the replica label to a shared service name used by both Pods.

### 11.6. Do Not Let Pod Relocation Shift `cluster`

`region`/`cluster` should reflect **the meaningful metric source**, not an arbitrary node name. When a Pod reschedules onto another node while still scraping the same logical `prod-eu` cluster, deriving `cluster` from the node causes remote storage to create **a new series identity** and breaks HA grouping.

However, if genuinely moving Prometheus to a **different region or cluster** with a different target set, identity must reflect the new source. Do not freeze labels when the system's actual scope has changed.

### 11.7. Empty-Valued Variables Must Be Caught Before Rollout

Never use `replica: ""` or `cluster: ""` as production defaults. In multi-replica deployments, env-var errors often surface only in backend dedup/Thanos block metadata or alert routing—**too late** without config validation.

Release pipelines should run config validation in CI/k8s preflight and verify two distinct external label sets before enabling query HA.

## 12. Label Change Lifecycle: Why a Migration Plan Is Necessary

### 12.1. Remote Series Identity Is the Full Label Set

In the Prometheus data model, a time series is identified by **metric name plus full label set**. If a label in remote output changes:

```text
BEFORE:
  http_requests_total{cluster="prod-eu",replica="a",job="api"} ...

AFTER:
  http_requests_total{cluster="production-eu",replica="a",job="api"} ...
```

at the remote backend these can become **two distinct identities** with separate historical time windows. Changing a label does not "rename" historical data in TSDB/object storage.

### 12.2. What Does Renaming `cluster` Affect?

| Component | Potential Impact |
|---|---|
| Remote series index | New label sets; historical series with old cluster remain per retention. |
| Thanos block metadata | Blocks before/after have different external identities, affecting grouping/compaction/queries. |
| Grafana variables | Dashboards filtering `cluster="prod-eu"` may lose new data. |
| Recording/alerting backend | Queries/rules filtering the old cluster stop matching the new source. |
| Alertmanager routing | Alerts with the new cluster may hit different routes/teams if routing depends on it. |
| HA dedup | If replica A switches before B, during transition the backend may view them as **two logical groups**. |
| Remote retention/cost | Temporary series churn from dual historical sets; billing may change. |

### 12.3. Changing `replica` Also Has a Cost

If one HA member changes from `replica=a` to `replica=prom-a-2026` while the other stays `replica=b`:

- The backend may recognize A under a new identity.
- Thanos/remote query dedup may still function if the replica label is configured and remaining labels stay consistent, yet label history, metric inventory, and alerts may be impacted.
- If `replica` changes **on every restart**, active series churn rises and root-cause tracing gets harder.
- If the change collides with B's value, data loses source differentiation.

Do not rename `replica` merely for "prettier names" or switch to Pod UID without a plan.

### 12.4. A Safe Label Migration Process

1. **Inventory:** identify all consumers of `cluster`/`replica`/`environment`/`prometheus_shard` across queries, dashboards, alert rules, recording rules, remote backends, and Thanos.
2. **Contract:** agree on new names, scope, values, uniqueness, and target groups.
3. **Compatibility plan:** update dashboard variables/alerts/query selectors to accept both old and new labels during the transition window (if operationally valid).
4. **Staged rollout:** update one HA group or cluster first; avoid changing multiple groups simultaneously.
5. **Validate:** inspect effective config, remote labels, Thanos StoreAPI metadata, query dedup on/off, and Alertmanager label identity.
6. **Observe:** monitor missing series, duplicates, remote sent/failed, query outputs, and cardinality.
7. **Rollback:** revert to old config on error; note that samples/blocks already written under the new label **do not automatically revert to the old label**.
8. **Retire:** remove old selectors and transition logic only after legacy data/dependencies are no longer needed.

### 12.5. Do Not Alter One Replica's `external_labels` Mid-Outage to "Rescue Data"

If A has a network outage, changing `cluster` on B to "imitate A" generally does not fix an HA outage. It risks collisions or moves B into another identity group. Instead, investigate remote-write queues/receivers, data paths, and query dedup.

## 13. Observing and Verifying Labels at the Right Layer

### 13.1. Commands to Inspect Config and Runtime Flags

```bash
prometheus --version
promtool check config /etc/prometheus/prometheus.yml

# On an authorized instance.
curl -fsS 'http://localhost:9090/api/v1/status/config'
curl -fsS 'http://localhost:9090/api/v1/status/flags'
```

`promtool check config` validates **schema and syntax**. It does not know whether two replicas share the same `replica` or whether a backend mixes clusters. Therefore, inspect **actual loaded values** and **external outputs**.

### 13.2. Check Local Queries First

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}'
```

If the local response lacks `cluster`/`replica` even though `global.external_labels` is configured properly, **do not treat it as an error**. That is local TSDB scope.

### 13.3. Check the Remote Write Receiver Next

If a remote backend query API is available:

```promql
up{cluster="prod-eu"}

count by (cluster, replica, job) (
  up{job="api"}
)
```

Looking per replica, verify series have:

- `cluster` matching the logical cluster.
- `replica` differing between A and B.
- `job`/`instance` matching the same targets during HA tests.
- Consistent `environment`/`region`/`prometheus_shard`.
- No labels that should be unique dropped by `write_relabel_configs`.

If the remote query is empty, check delivery paths/protocols/tenants and propagation delay before blaming external labels.

### 13.4. Inspect Label Values at the Backend

Sample query:

```promql
count by (cluster, replica) (
  up{job="api"}
)
```

Seeing both A and B in the same cluster is **evidence that two series groups exist**, **not yet proof that backend HA dedup works properly**. Query via **raw datasource** and via **dedup-enabled query layer** to compare series counts and totals. An `up` metric can differ 0/1 between replicas due to scrape timing, so inspect across a time range as well.

### 13.5. Thanos StoreAPI and Query

In Thanos, inspect the Stores/StoreAPI metadata page or supported monitoring endpoints:

- Are there exactly two sidecar sources for one HA group?
- Are A and B's external label sets unique?
- Do `cluster` and `prometheus_shard` match across the right HA group?
- Does `replica` differ and is Querier configured with `--query.replica-label=replica`?
- Do queries with `dedup=true` and `dedup=false` differ **as expected**?

**Do not equate `stores = 2` with having HA**: if one store points to a different shard, deduplicating them drops data.

### 13.6. Inspect Alerts in Alertmanager

Verification steps:

1. Create a low-risk test alert in a **lab environment**.
2. Check whether Prometheus A/B emit identical `alertname`/`job`/`cluster`/`severity` and differing `replica` before the outbound stage.
3. Verify `alert_relabel_configs` ran and inspect final alert labels received by Alertmanager.
4. Verify **same alert identity** where dedup is expected; do not confuse with same notification group.
5. If alerts from `prod-eu` and `prod-us` merge together, check whether `cluster` or `environment` was accidentally dropped.

Never fire real notifications to the whole team just to verify label matching.

### 13.7. Detecting Label Collisions

A simple verification table:

```text
Source          cluster      shard    replica     Meaning
Prom A          prod-eu       0       prom-a      HA shard 0
Prom B          prod-eu       0       prom-b      HA shard 0
Prom C          prod-eu       1       prom-a      shard 1
Prom D          prod-eu       1       prom-b      shard 1
Prom E          prod-us       0       prom-a      different cluster
```

If Prom C actually scrapes shard 1 yet lacks the `shard` label, its external labels collide completely with Prom A (`prod-eu/prom-a`) even though they are different sources. Fix the **label identity contract** before trusting query outputs.

## 14. Troubleshooting Playbook for External Labels

### 14.1. Scenario: Series Exists Locally, Remote Lacks `cluster=prod-eu`

**Inspection order:**

1. Does the local scrape have samples? If not, do not debug external labels first.
2. Is effective `global.external_labels.cluster` actually `prod-eu`?
3. Does the local sample already carry a **different** `cluster` from exporter/scrape? If so, external labels will not overwrite it.
4. Did `write_relabel_configs` drop or replace `cluster`?
5. Is the remote receiver returning 4xx/5xx, showing high pending/retries, or using the wrong tenant selector?
6. Is the Grafana datasource pointing to the right backend/tenant/time range?
7. Did Thanos sidecar metadata/query layer receive external labels properly?

### 14.2. Scenario: Remote Shows Two Series, Total Request Rate Doubles

1. Verify whether **two HA replicas** are scraping the same logical targets.
2. Compare raw queries per `replica`; if each shows ~100/s and raw sum is ~200/s, that is double counting.
3. Check whether query/ingest HA dedup is enabled on the **proper backend**.
4. With Thanos, check `--query.replica-label` and the query parameter `dedup`.
5. Ensure `shard` was not mistakenly set as a replica label.
6. Do not patch with `sum without(replica)` or `labeldrop replica` at the sender.

### 14.3. Scenario: Two Replicas Appear as One Single Source

1. Verify A and B have **two separate TSDBs** and both send data.
2. Check `replica` in **effective config**, not only the Helm template.
3. Check whether env vars evaluated empty or both used a hardcoded `POD_NAME`.
4. Check whether `write_relabel_configs` dropped `replica`.
5. Verify whether the backend is **deduplicating properly** or **colliding into one time series**.
6. Inspect alerts and remote metrics separately: some dedup query systems intentionally hide `replica`, so seeing one line is **not an error** if raw sources remain unique.

### 14.4. Scenario: Alertmanager Sends Two Identical Notifications

1. Inspect alert labels from A/B at the receiver.
2. If they differ only in `replica`, consider `alert_relabel_configs: labeldrop replica` (per routing requirements).
3. If they also differ in `pod`, `source`, `prometheus`, or other labels, dropping `replica` alone will not unify alert identity.
4. Inspect Alertmanager clustering, grouping, dedup, resend intervals, and post-relabel labels.
5. Ensure `cluster`/`environment` are retained so alerts across distinct clusters do not merge mistakenly.

### 14.5. Scenario: Old Dashboards Suddenly Show No Data After Rollout

1. Check when `cluster` or `environment` changed.
2. Test old and new selectors separately:

```promql
up{cluster="prod-eu"}
up{cluster="production-eu"}
```

3. Verify whether the remote backend still holds historical series under the old label.
4. If dashboards must span the migration, use transitional variables/matchers while avoiding accidental double counting when both labels overlap in time.
5. If reverting a bad change, roll back the config and document the window recorded under the new identity; do not expect all history to rename back to the old label.

### 14.6. Scenario: Thanos Dedup Drops a Shard

1. List scrape target partitions per shard.
2. Inspect `shard`/`prometheus_shard` in each source's external labels.
3. Check whether Querier's replica-label config accidentally includes `shard`.
4. Under a proper architecture, only replicas of **the same shard** are equivalent.
5. If shards were merged, fix the dedup configuration and re-verify series/target counts rather than altering raw labels without a migration plan.

### 14.7. Scenario: Federation Produces Unexpected `exported_*` Labels

When an upstream Prometheus scrapes `/federate` and encounters source labels colliding with its own target labels, the default `honor_labels=false` renames certain source labels to `exported_<name>`. Federation typically sets `honor_labels=true` to preserve upstream labels; also verify upstream external labels already provide unique identities.

This is a **scrape label conflict**, not a sign that `external_labels` were lost or need forced overriding.

## 15. HA and Multi-Cluster Scaling: Identity, Failure Domains, and Cost

### 15.1. Two Processes Do Not Equal Two Failure Domains

If A and B use separate TSDBs yet run on the same node sharing one disk/network path, a single node/storage failure can kill both. External labels distinguish **replicas**, but do not:

- Spread Pods across distinct nodes/availability zones.
- Create independent network routes.
- Provision separate storage/WAL disks.
- Synchronize rule state or handle network partitions.
- Automatically increase remote-write backend throughput.

True HA requires designing **independence across scrape sources, storage, networking, receivers, alerting, and querying**.

### 15.2. To Scale Ingestion, Partition Targets

When a single Prometheus lacks CPU/RAM/disk to scrape many targets, deploy multiple shards, each scraping an **assigned target subset**. For HA, typically run two replicas per shard.

```mermaid
flowchart LR
  T["Targets of prod-eu"] --> P["Partition by target identity"]
  P --> S0["Shard 0: targets A–M"]
  P --> S1["Shard 1: targets N–Z"]
  S0 --> A0["prom s0-replica A"]
  S0 --> B0["prom s0-replica B"]
  S1 --> A1["prom s1-replica A"]
  S1 --> B1["prom s1-replica B"]
  A0 --> R["Global query / receiver"]
  B0 --> R
  A1 --> R
  B1 --> R
```

External-label contract:

```text
Prom s0/A: cluster=prod-eu, shard=0, replica=a
Prom s0/B: cluster=prod-eu, shard=0, replica=b
Prom s1/A: cluster=prod-eu, shard=1, replica=a
Prom s1/B: cluster=prod-eu, shard=1, replica=b
```

**Important:** `external_labels.shard=0` only **states that the source belongs to shard 0**; it does not automatically partition targets. Target assignment is done via scrape configs, discovery/relabeling, or operator sharding features. If both shard 0 and shard 1 scrape all targets, changing the `shard` label alone **doubles** data instead of splitting load.

### 15.3. Stable Partitioning Rules

A target hashing strategy using `hashmod` in `relabel_configs` can assign targets:

```yaml
# Conceptual example for shard 0 of 2; each shard must use
# a distinct keep value and the same stable hash key.
relabel_configs:
  - source_labels: [__address__]
    action: hashmod
    modulus: 2
    target_label: __tmp_hash
  - source_labels: [__tmp_hash]
    action: keep
    regex: "0"
```

Hashing on `__address__` has a trade-off: if target addresses change after Pod rollouts, targets can shift shards; if higher stability is needed, pick an appropriate target identity key. `__tmp_hash` is a temporary filtering label, not an external label.

Two replicas in the same shard must share **identical target partitioning rules** (hash key/modulus/keep value), differing only in `replica` for HA. Each other shard uses its corresponding `keep` regex.

### 15.4. Why Does `environment` Still Matter Even When Cluster Names Are Unique?

An organization has cluster names:

```text
eu-west-1
us-west-1
```

yet the same cluster name might be reused in lab environments or infrastructure rebuilds. Unless `cluster` is globally unique by contract, adding `environment` or a governed tenant/organization identity prevents accidental data merging.

Avoid relying on random server hostnames as cluster IDs when the logical data source remains stable across failover.

### 15.5. Scope of `region` and `zone`

If A and B sit in two availability zones yet scrape **the same logical targets**, you may want to record the Prometheus process's location for incident analysis. However, placing `zone=a` on A and `zone=b` on B in **external labels**, while query dedup strips only `replica`, causes **remaining `zone` differences** to prevent both streams from being **treated as the same HA group**.

Consider:

- Including `zone` in the label dedup policy if the backend supports it **and** you explicitly treat it as a replication indicator.
- Or storing zone in **inventory/process metadata** rather than on series identities requiring dedup.
- Or keeping a unified `source_region` in external labels while tracking collector placement in separate metrics.

Do not attach arbitrary node metadata to external labels if stable HA dedup is the goal. **Labels remaining after stripping `replica` must match across replicas** of the same logical source.

### 15.6. Global Queries Differ from Local Queries in Cost/Cardinality

Two HA replicas can create twice as many **raw series remotely** before dedup (depending on backend). Enabling query-layer dedup reduces visible series for users, yet:

- Storage/ingestion may still retain both raw copies.
- Index, network, blocks, and metadata can consume resources for both.
- Query planning/store fan-out depends on cluster/shard labels and StoreAPI metadata.
- A broken tenant/region design can force queries to scan far more data.

External labels help queries **filter scope**, but do not automatically shrink remote storage bills or local TSDB cardinality.

## 16. Security, Tenancy, and Label Contracts

### 16.1. Labels Are Not Proof of Identity

A sender can declare:

```yaml
global:
  external_labels:
    tenant: acme
    cluster: prod-eu
```

That **does not** prove the sender is authorized to write to tenant `acme`. The backend needs TLS/auth, tenant isolation, authorization, and scoped tokens. Never rely on a `tenant="acme"` matcher as the sole security boundary when any client able to send samples can spoof the label.

### 16.2. Do Not Rewrite Labels to Arbitrarily "Switch Tenants"

```yaml
# ANTI-PATTERN if applied to remote write without review.
write_relabel_configs:
  - target_label: tenant
    replacement: shared
```

A broad `replace` can collapse data from multiple tenants into a single identity/namespace or cause collisions. You need a verified mapping contract, and the receiver must still enforce permissions.

### 16.3. External Labels May Be Visible to Many Readers

Labels such as `cluster`/`environment`/`tenant` can appear in:

- Remote metrics, query results, dashboards, and query logs.
- Thanos block metadata/StoreAPI.
- Alerts sent to Alertmanager and notification templates.
- Federation responses.
- API outputs of observability components.

Never put secrets, passwords, private tokens, customer emails, or personal data in `external_labels`. Choose operationally meaningful IDs that expose no secrets.

### 16.4. Distinguish Static Labels from High-Cardinality Labels

`cluster="prod-eu"` and `replica="prom-a"` are usually fixed per instance, so they themselves do not cause local TSDB to generate a new label value per request. However:

- 1,000 clusters × 3 replicas steeply multiply **sources** and remote series groups.
- If `replica=pod_uid` changes on every rollout, remote active series churn rises.
- If `tenant` comes from uncontrolled user data, multi-tenant and cost risks arise.

True cardinality and storage must be measured at the **remote receiver**; external labels do not alter local sample counts.

### 16.5. Contracts Should Have Owners, Not Just YAML

| Label | Logical Owner | Identification Rule | Who Uses It? |
|---|---|---|---|
| `cluster` | Platform/SRE | Stable logical cluster code | Global dashboards, Thanos, alert routes |
| `environment` | Deployment platform | Fixed production/staging/lab | Access control, dashboards |
| `region` | Infrastructure | Metric source region | Disaster recovery, query filters |
| `replica` | Prometheus operator/StatefulSet | Unique within HA group, stable by slot | HA dedup, diagnostics |
| `prometheus_shard` | Scrape topology controller | Same ID across replicas of the same partition | Query grouping, shard debugging |
| `tenant` | Auth/receiver layer | Authenticated by backend, never trust raw label alone | Billing, auth, retention |

A solid plan documents **who may modify** these labels, the review process, dashboard/alert impact, and rollback procedures.

### 16.6. Avoid Naming Collisions with Application Labels

If an exporter already uses `replica` to denote "database replica shard id," having Prometheus also use `replica` as collector identity causes a conflict. Because of the "add only if absent" rule, external `replica` **will not override**, easily confusing HA dedup.

Solutions:

1. Audit label names across application metric families.
2. Define a collector label namespace, such as `prometheus_replica`, and configure the backend accordingly.
3. Or rename the application label during scrape/metric relabeling if a valid migration and semantics exist.
4. Never sacrifice a business-meaningful label just to force a generic convention without evaluating downstream impact.

### 16.7. Contrast with `--web.external-url`

`--web.external-url` configures **the public URL/path of the Prometheus web UI** and affects generated links/URLs; it **does not play a role equivalent to `global.external_labels`**.

Starting with the word "external" does not make them the same kind of identity.

## 17. Lab: Verifying External Labels with Two HA Prometheus Instances

> **Safety scope:** Execute only in an **authorized lab environment**. Never stop production Prometheus/Alertmanager/Thanos to test. URLs, hosts, and metric values below are examples; substitute real environment values. This exercise can also be completed via config and query comparison if no separate receiver is available.

### 17.1. Goals and Success Criteria

Prepare:

- **Prometheus A** with local TSDB A and `external_labels.replica=a`.
- **Prometheus B** with local TSDB B and `external_labels.replica=b`.
- Both share `external_labels.cluster=lab-eu` and scrape the same test target set.
- Optionally, a **test remote receiver** or **test Thanos sidecars/Querier** to observe external labels applied outbound.
- Do not share a TSDB data directory between A and B.

Checks to demonstrate:

1. Local queries do not necessarily carry external `cluster`/`replica`.
2. Outgoing/remote queries carry full `cluster`/`replica` labels.
3. Without dedup, two HA copies can coexist simultaneously.
4. With proper backend query-layer dedup, the two copies represent **one logical series**, without doubling metrics.
5. Alertmanager can receive the same alert identity after `alert_relabel_configs` while remote samples still retain `replica`.

### 17.2. Prometheus A Configuration

```yaml
# /tmp/prom-a.yml — lab only.
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    environment: lab
    cluster: lab-eu
    replica: a

scrape_configs:
  - job_name: "shared-test"
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Start A if the lab machine has the binary and a running test exporter:

```bash
prometheus \
  --config.file=/tmp/prom-a.yml \
  --storage.tsdb.path=/tmp/prom-a-data \
  --web.listen-address=:9090
```

### 17.3. Prometheus B Configuration

```yaml
# /tmp/prom-b.yml — lab only.
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    environment: lab
    cluster: lab-eu
    replica: b

scrape_configs:
  - job_name: "shared-test"
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Start B with a **different data dir** and port:

```bash
prometheus \
  --config.file=/tmp/prom-b.yml \
  --storage.tsdb.path=/tmp/prom-b-data \
  --web.listen-address=:9091
```

Two servers on the same lab host can share scraping `127.0.0.1:9100`. When running in containers across different namespaces or hosts, `127.0.0.1` inside each instance **does not** point to the same target; use actual target DNS/IPs.

**Warning:** two Prometheus instances on the same lab host do not provide HA against host failure; this only verifies identity/labels.

### 17.4. Checking YAML and Local APIs

```bash
promtool check config /tmp/prom-a.yml
promtool check config /tmp/prom-b.yml

curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9091/api/v1/status/config'

curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="shared-test"}'

curl -G 'http://127.0.0.1:9091/api/v1/query' \
  --data-urlencode 'query=up{job="shared-test"}'
```

Expected if no local target labels `cluster`/`replica` exist: each local query shows `up{job="shared-test",instance="127.0.0.1:9100"}`, without necessarily showing `cluster` and `replica`. Even if the exporter is down, `up=0` remains a useful sample; testing label logic does not require `up=1`.

### 17.5. Checking Remote Write

If the lab has a compatible remote receiver, add **the same** entry to A and B:

```yaml
# Add under the root of each instance's prometheus.yml.
remote_write:
  - name: lab_remote
    url: http://127.0.0.1:9200/api/v1/write
```

`127.0.0.1:9200` is strictly a **placeholder**; you must run a dedicated receiver on that port with proper isolation and auth rather than assuming one exists.

Query the remote backend for the same time window:

```promql
count by (cluster, replica, job, instance) (
  up{job="shared-test"}
)
```

If the remote receiver received data from both A and B, expect **two series sets** matching `replica=a` and `replica=b`, both with `cluster=lab-eu`. Locally they still do not necessarily carry these labels.

### 17.6. When the Backend Supports Query Dedup

If a test Thanos Querier is available:

```bash
# Illustrates two valid lab Thanos StoreAPI endpoints only.
thanos query \
  --http-address=127.0.0.1:19192 \
  --endpoint=127.0.0.1:10901 \
  --endpoint=127.0.0.1:10911 \
  --query.replica-label=replica
```

Sidecars or StoreAPI servers must already be validly running/configured; **a standalone Querier command does not create two Stores**.

Test equivalent queries with `dedup=false` and `dedup=true` (per version API/UI). Expect the two raw streams to become one logical stream at the query layer when cluster/targets/other labels match and `replica` is properly configured.

### 17.7. Testing Collisions by **Reasoning**, Not by Dumping Bad Data into Production

Suppose B accidentally also sets:

```yaml
external_labels:
  cluster: lab-eu
  replica: a
```

Build a table showing A and B no longer have unique labels; predict how Thanos sidecar/remote backends can misidentify them, then fix before sending bulk data. **Do not intentionally cause corruption by pushing two writers with colliding identities into a real receiver.**

### 17.8. Testing a Local Sample with Conflicting `cluster`

Add to a **test** job on A:

```yaml
static_configs:
  - targets: ["127.0.0.1:9100"]
    labels:
      cluster: other-source
```

With that source, the local sample already carries `cluster="other-source"`. During remote write, `global.external_labels.cluster=lab-eu` **does not overwrite it**. Inspect which `cluster` the remote sample keeps; note why a single Prometheus can send series carrying different `cluster` labels.

Never apply this in production if the backend assumes all series from one Prometheus belong to the same cluster.

### 17.9. Testing Alert Identity in the Lab

Declare the same test alert rule on A and B, for example:

```yaml
groups:
  - name: identity-lab
    rules:
      - alert: IdentityLabTest
        expr: up{job="shared-test"} == 1
        for: 0m
        labels:
          severity: info
        annotations:
          description: "Lab use only; do not route to production paging."
```

If using a lab Alertmanager, configure:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets: ["127.0.0.1:9093"]
```

Both alert instances can be recognized as **the same identity after relabeling** if all other labels match. Never pair this rule with real paging routes.

If no lab Alertmanager is available, verify **the label-set table** before/after relabeling logically instead of claiming live delivery was verified.

### 17.10. Practice Results Table

| Check | Expected | Evidence to Record |
|---|---|---|
| Effective A external labels | `cluster=lab-eu,replica=a` | Config API |
| Effective B external labels | `cluster=lab-eu,replica=b` | Config API |
| Local A/B `up` | Target sample present, external labels not necessarily present | Local query |
| Remote raw `up` | Both A and B present with two replica labels | Receiver query |
| Dedup on | One logical stream, cluster identity preserved | Thanos/global query |
| Dedup off | Both raw replicas visible | Thanos/global query |
| Local cluster conflict | Preserves local label, no override | Controlled sample test |
| Outbound alerts | Replica can be dropped on alert path only | Lab Alertmanager labels |
| Changing replica config | May create a new identity in backend | Label queries before/after |

### 17.11. Lab Completion Criteria

Learners must be able to explain:

- Why `external_labels` appear remotely yet not necessarily locally.
- Why `cluster` matches and `replica` differs in an HA pair.
- Why `shard` must not be deduplicated like `replica`.
- Why `alert_relabel_configs` can drop `replica` while `write_relabel_configs` should not.
- Why changing an external label mid-rollout is an **identity migration**, not just editing a string.
- How to prove behavior from the config API, remote labels, Thanos StoreAPI/query, or actual Alertmanager.

## 18. Twenty Exercises with Solutions

**General assumptions:** two Prometheus instances A and B scrape the same logical targets when a question refers to "HA replicas"; a source with a different `cluster` is not an HA replica unless specified. Questions rely on standard Prometheus `global.external_labels` semantics and an **explicitly configured** Thanos/remote-write backend when dedup is required.

### 18.1. Exercise 1 — Why Does a Local Query Lack `cluster`?

Prometheus A has:

```yaml
global:
  external_labels:
    cluster: prod-eu
    replica: a
```

Local query:

```promql
up{cluster="prod-eu"}
```

returns an empty vector. Does that prove `external_labels` failed to load?

**Solution:** **no**. External labels apply when communicating with external systems and are not automatically stored onto every local time series. Check `/api/v1/status/config` and remote receiver/sidecar labels to confirm. Local queries should start with `up` or selectors actually present in TSDB.

### 18.2. Exercise 2 — Do External Labels Override a Sample That Already Has `cluster`?

Local sample:

```text
up{job="api",cluster="staging"} 1
```

External:

```yaml
external_labels:
  cluster: prod-eu
  replica: a
```

**Solution:** the outbound sample **keeps `cluster="staging"`**, while receiving `replica="a"` if absent. External `cluster` **does not overwrite** local `cluster`. Fix the source label or update the naming contract if this conflict is unintended.

### 18.3. Exercise 3 — Does `honor_labels=true` Force an Override?

You add `honor_labels: true` to the scrape job expecting external `cluster="prod-eu"` to overwrite local `cluster="staging"`. Outcome?

**Solution:** no. `honor_labels` governs conflicts between scraped labels and target labels at the scrape stage, and has no effect on the external-label **only add if absent** rule.

### 18.4. Exercise 4 — Which Labels Must Match and Which Must Differ Between Two HA Prometheus Instances?

Two Prometheus instances scrape the exact same 20 targets in `prod-eu`. A has `cluster=prod-eu,replica=a`. How should B be configured?

**Solution:** B should have `cluster=prod-eu,replica=b`, keeping all other HA grouping labels (`environment`, `shard`, source region, etc.) consistent. Both must have **separate TSDBs**. Backend/query dedup must recognize `replica` as the indicator, rather than deduplicating merely because two streams share a metric name.

### 18.5. Exercise 5 — Two Independent Clusters Sharing `replica=a`?

A: `cluster=prod-eu,replica=a`; C: `cluster=prod-us,replica=a`. Must C change its replica value?

**Solution:** not necessarily. `replica` must be unique **within the same HA group**, while `cluster` distinguishes groups. If the receiver/Thanos query drops `replica` while preserving `cluster`, A and C remain two distinct logical sources.

### 18.6. Exercise 6 — Two Shards Mistaken for Replicas

Prometheus S0 scrapes targets 1–50; S1 scrapes 51–100. Both have `cluster=prod-eu` and `replica=a/b`, **without a shard label**. The backend deduplicates by `replica`. Risk?

**Solution:** S0 and S1 are not two copies of the same series set, but **two different partitions**. If label sets collide after dropping `replica` or metadata identity is insufficient, the query layer may merge/hide data erroneously. Attach `prometheus_shard=0/1`, ensure target assignment is truly disjoint, and deduplicate replicas **only within the same shard**.

### 18.7. Exercise 7 — Does `sum without(replica)` Fix Double Counting?

Both replicas report ~100 requests/s. Raw query:

```promql
sum without (replica) (
  rate(http_requests_total[5m])
)
```

returns ~200/s. Is the PromQL buggy?

**Solution:** PromQL is **correctly summing two streams**; the mistake is using aggregation in place of HA dedup. You must query a backend configured for dedup or use a proper HA ingest mechanism; `sum without` does not pick a single substitute series.

### 18.8. Exercise 8 — What Flag Does Thanos Need?

Thanos Query connects to two Stores for A and B, yet queries still return both `replica=a` and `replica=b` series. What should you check?

**Solution:** check whether Querier has `--query.replica-label=replica`, whether the request has `dedup=true`, and whether StoreAPI external labels share the same `cluster` and matching non-replica labels. If `region/zone` differs alongside `replica`, Querier may not group them together. Verify per version rather than flipping a single boolean.

### 18.9. Exercise 9 — Should `replica` Be Dropped via `write_relabel_configs`?

```yaml
remote_write:
  - url: https://remote.example.invalid/api/v1/write
    write_relabel_configs:
      - action: labeldrop
        regex: replica
```

Two HA instances send the same metrics. Does this configuration perform dedup?

**Solution:** **no**. It strips the distinguishing key from both streams, risking duplicates/out-of-order errors and losing per-replica diagnostics. Dedup must occur at the query/ingestion backend per proper HA protocol.

### 18.10. Exercise 10 — Why Can `replica` Be Dropped Before Alertmanager?

Prometheus A and B share an alert rule and identical labels except `replica`. If both send to Alertmanager, how can they yield the same alert identity?

**Solution:** use `alert_relabel_configs` after external labels:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
```

Drop `replica` only on the **alert path**, keeping `cluster` and labels that distinguish real incidents. Do not apply the same rule to the remote-write sample path.

### 18.11. Exercise 11 — Dropping Both `cluster` and `replica` on Alerts

A rule:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: 'cluster|replica'
```

**Question:** if `prod-eu` and `prod-us` both fire `ApiHighErrorRate{job="api"}`, what can happen?

**Solution:** they can collapse into **the same label identity** if no label remains to distinguish clusters. Alertmanager may mistakenly merge incidents from two regions. Drop only the replica label of the two HA evaluators, keeping `cluster`/`environment`/`tenant` needed to distinguish alerts.

### 18.12. Exercise 12 — Local Recording Rule `sum by(cluster)`

Local samples lack a `cluster` label, while `global.external_labels.cluster=prod-eu`. Query:

```promql
sum by (cluster) (
  rate(http_requests_total[5m])
)
```

produces a series lacking `cluster`. Why?

**Solution:** local PromQL sees only the label set **inside local TSDB**. `external_labels` do not automatically appear in results before writing a recording rule. If local grouping by `cluster` is needed, attach `cluster` to local samples via target relabeling or appropriate rule logic.

### 18.13. Exercise 13 — `write_relabel_configs` Filtering by External Cluster

Local samples lack `cluster`; external `cluster=prod-eu`. Rule:

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [cluster]
    regex: prod-eu
```

**Question:** is the sample kept on the remote branch?

**Solution:** **yes**, provided no other rule drops the sample: external labels are applied **before write relabeling**, so `cluster` is already present when the rule runs. If a local sample has `cluster=staging`, it fails to match and is dropped.

### 18.14. Exercise 14 — Federation and `honor_labels`

Global Prometheus scrapes `/federate` from `prod-eu` Prometheus, where the source provides `cluster=prod-eu`. Why does federation usually set `honor_labels: true`?

**Solution:** to preserve labels emitted by the federation source, preventing collisions with the upstream collector's target labels that produce `exported_*` or unwanted overwrites. However, `honor_labels` does not perform HA dedup and does not turn upstream external labels into an override layer.

### 18.15. Exercise 15 — Remote Read Filtering the Wrong Cluster

Querying Prometheus has `external_labels.cluster=prod-eu` and `remote_read.filter_external_labels=true`. The remote store contains only `cluster=prod-us`. What may the query return?

**Solution:** potentially **empty** because the querying Prometheus appends its external labels as equality matchers for remote read; the remote store has no matching cluster. Check labels and filter settings before concluding remote samples were lost.

### 18.16. Exercise 16 — Missing `POD_NAME` Variable

Config:

```yaml
global:
  external_labels:
    cluster: prod-eu
    replica: ${POD_NAME}
```

Yet the container lacks environment variable `POD_NAME`. What can happen?

**Solution:** Prometheus docs state undefined variables evaluate to an **empty string** in external-label configs on supported versions. Both replicas can collapse to the same/empty identity. Catch this with preflight env checks, effective config inspection, and remote label checks rather than trusting Helm templates alone.

### 18.17. Exercise 17 — Why Is Pod UID a Poor Replica Label?

After every rollout, replica A receives a new Pod UID; external `replica` uses that UID. Even though it scrapes the same logical targets, what is the consequence?

**Solution:** the remote identity label changes continuously, causing series churn and destabilizing grouping/queries/dashboards/alerts. Use a stable name/slot (e.g., StatefulSet ordinal) where architecturally appropriate; the backend must distinguish A/B and tolerate approved rollouts.

### 18.18. Exercise 18 — Differing Zones Prevent Thanos Dedup

A and B scrape the same `prod-eu` targets, yet A has `zone=az-a`, B has `zone=az-b`, alongside `replica=a/b`. Thanos Querier sets only `--query.replica-label=replica`. What might happen?

**Solution:** after dropping `replica`, **`zone` still differs**, so the two series do not share the same label set and may fail to deduplicate as expected. Evaluate whether `zone` truly belongs in query identity or only in collector metadata; adjust labeling/dedup policy intentionally per backend rather than deleting `zone` haphazardly.

### 18.19. Exercise 19 — Where Does Thanos Block Metadata Store External Labels?

Prometheus local TSDB blocks do not automatically store `replica` on every sample. Thanos sidecar uploads blocks and the learner sees `replica` in metadata. Is there a contradiction?

**Solution:** no. Thanos sidecar uses external labels to populate **`thanos.labels` block metadata in `meta.json`** at the Thanos layer for grouping/compaction/querying. That does not mean Prometheus local samples carried `replica`. Distinguish local TSDB from Thanos metadata.

### 18.20. Exercise 20 — Does Renaming `cluster` Mid-Rollout Rename History?

Prom A/B previously used `cluster=prod-eu`. During rollout, A switched to `cluster=production-eu` while B had not yet switched. After rollback, under which key does the remote store hold data from the changeover period?

**Solution:** samples A sent during the label change may belong to **identity `cluster=production-eu`**. Rollback affects only new samples and does not retroactively rename historical data. During the mismatch, A and B may leave the same HA group, causing double counting/gaps in queries. You need a migration plan checking both labels and the transition window.

### 18.21. Capstone Exercise — Designing Two-Shard, Two-Region HA

An organization runs:

```text
prod-eu: 2 shards × 2 replicas = 4 Prometheus
prod-us: 2 shards × 2 replicas = 4 Prometheus
staging-eu: 1 shard × 2 replicas = 2 Prometheus
```

**Requirements:**

1. Choose a unique external label set for each process.
2. Specify which label the backend deduplicates and which labels must be preserved to distinguish shards/clusters.
3. State the condition for two Prometheus instances to qualify as replicas.
4. Configure alert labels so HA pairs do not emit duplicate notifications.
5. Describe a pre-production verification check.

**Sample solution:**

| Environment | Cluster | Shard | Replica A | Replica B |
|---|---|---|---|---|
| production | prod-eu | 0 | `replica=a` | `replica=b` |
| production | prod-eu | 1 | `replica=a` | `replica=b` |
| production | prod-us | 0 | `replica=a` | `replica=b` |
| production | prod-us | 1 | `replica=a` | `replica=b` |
| staging | staging-eu | 0 | `replica=a` | `replica=b` |

Each row represents **two processes**, totaling 10 processes. External labels comprise `environment,cluster,prometheus_shard,replica`. Query HA dedup should use **`replica`** as the indicator; retain `environment/cluster/prometheus_shard` as remaining identity. A and B in the same row must scrape the same logical target partition with separate replicas and TSDB directories.

If both Prometheus instances evaluate an alert for the same target, use `alert_relabel_configs` to drop `replica` on outbound alerts (keeping `cluster`/`shard`/`environment` as needed). Configure Thanos Query or remote HA dedup separately for metrics.

**Verification:** pull all 10 effective configs and verify 10 unique full label sets; query raw vs. dedup on/off per cluster/shard; kill a **lab replica** (not production) and confirm the logical series stays queryable; inspect Alertmanager labels so `prod-eu`/`prod-us` alerts do not merge.

## 19. Pre-Production `external_labels` Review Checklist

### 19.1. Semantics and Scope

- [ ] `global.external_labels` is placed **at the global level** in `prometheus.yml`.
- [ ] Meanings of `cluster`, `replica`, `environment`, `region`, and `prometheus_shard` verified per contract.
- [ ] Understood that external labels are added **only when the series lacks a label of that name**.
- [ ] `honor_labels` is not relied upon to make external labels override.
- [ ] Local `/api/v1/query` or recording rules are not expected to automatically expose all external labels.
- [ ] If a local `cluster` label is required, it is added via target labels/relabeling or tested rule labels.
- [ ] Recognized that `write_relabel_configs` runs **after external labels** and can modify/drop external identity per endpoint.
- [ ] Recognized that `alert_relabel_configs` runs **after external labels**, dedicated to the alert path.
- [ ] Federation accounts for `honor_labels=true` and source/collector identities.
- [ ] Remote read accounts for `filter_external_labels`, equality matchers, and backend compatibility.
- [ ] `global.external_labels` is not confused with `--web.external-url` or HTTP tenant credentials.

### 19.2. HA Labels and Sharding

- [ ] Each Prometheus HA replica has its **own local TSDB path/PVC**, no shared writer.
- [ ] Both replicas of an HA group scrape **the same logical target partition**.
- [ ] `replica` differs across HA members and remains stable across normal restarts/rollouts.
- [ ] `cluster`/`environment`/`prometheus_shard` and non-replica labels match across members of the same HA group.
- [ ] Two independent logical clusters **do not share easily confused external identities**.
- [ ] Disjoint shards carry distinct `prometheus_shard` labels with genuinely disjoint scrape assignments.
- [ ] Backend/query is configured with **the exact replica label name**, not assuming defaults.
- [ ] `--query.replica-label` **does not** accidentally include shard/environment labels.
- [ ] If `zone` differs between A and B, impact on HA grouping/dedup has been evaluated.
- [ ] `labeldrop replica` is not used in remote write just to "save series."
- [ ] `sum without(replica)` or `avg without(replica)` is not used as an HA dedup substitute.
- [ ] Tested **raw vs. dedup enabled** queries and verified data when one replica is lost.

### 19.3. Alerting and Routing

- [ ] Same alert from two HA replicas shares consistent labels after outbound relabeling.
- [ ] If using `alert_relabel_configs: labeldrop replica`, it drops only on the **alert** path without breaking metrics/blocks.
- [ ] `cluster`, `environment`, or identity labels are preserved so alerts from distinct clusters do not merge.
- [ ] Alertmanager routing/grouping/dedup verified on actual alert instances.
- [ ] A notification group is not confused with an alert instance; a group can hold multiple alerts.
- [ ] Alert rule labels do not attach `replica` with a meaning different from collector identity.
- [ ] Templates using `$externalLabels` verified against needs without treating annotation text as identity.
- [ ] Monitoring alerts when one or both Prometheus replicas lose the ability to send alerts.

### 19.4. Thanos, Remote Backends, and Historical Data

- [ ] Thanos sidecar advertises a **unique** external label set per source.
- [ ] Sidecar metadata `thanos.labels` distinguished from local TSDB sample labels.
- [ ] All expected sidecars/StoreAPIs appear in Thanos Query/StoreAPI inventory.
- [ ] Query layer knows the exact replica label and does not confuse shards.
- [ ] If using Thanos Receive, **scraper replica** and **receiver replica** identities are kept distinct.
- [ ] If remote-writing to a backend other than Thanos, **that vendor's specific dedup mechanism** is verified.
- [ ] External labels alone are not assumed sufficient for HA, storage replication, or access isolation.
- [ ] Recognized that changing `cluster`/`replica` creates a **new remote time-series identity**, not renaming history.
- [ ] Migration plan exists for dashboards/alerts/recorded metrics when labels change.
- [ ] Plan handles historical series/blocks carrying old labels within the retention window.
- [ ] Remote raw replica costs, cardinality, ingestion, and query fan-out reviewed.

### 19.5. Deployment, Security, and Config Validation

- [ ] `cluster`/`replica` configs originate from an authoritative source, not hardcoded strings reused across Pods.
- [ ] `POD_NAME`/`CLUSTER_NAME` variables are fully defined and never substitute to empty strings.
- [ ] `promtool check config` run against the **effective configuration file**.
- [ ] `/api/v1/status/config` inspected per replica, not only Helm values.
- [ ] Remote query labels and Thanos/Alertmanager verified where applicable.
- [ ] No secrets or sensitive customer identifiers placed in `external_labels`.
- [ ] Tenant access enforced at **receiver authentication/authorization**, not merely label matchers.
- [ ] Label changes reviewed for impact on HA dedup, routing, billing, and dashboards.
- [ ] Clear rollback plan and migration start/close timestamps defined.
- [ ] Independent monitoring and procedures detect duplicate/missing series.

## 20. Summary: Five Principles Not to Confuse

### 20.1. External Labels Are Identity at the Boundary

`global.external_labels` **do not automatically rewrite every local series**. They let Prometheus describe the source when exporting data/alerts externally. Local queries see **labels actually ingested locally**; remote write, federation/remote read, and Thanos/Alertmanager each have corresponding external-label semantics.

### 20.2. Add When Missing, Never Override

If a local sample carries `cluster="staging"`, global external `cluster="prod-eu"` does not turn it into production. When designing labels, audit conflicts across exporters, target relabeling, recording rules, and backend stages.

### 20.3. Cluster, Replica, and Shard Mean Different Things

`cluster` (plus `environment`/`region` if needed) identifies **the logical source**; `replica` distinguishes **HA members of the same logical source**; `shard` distinguishes **disjoint target partitions**. Dedup must strip/evaluate only **replica identity**, never merging shards or clusters arbitrarily.

### 20.4. Metrics HA and Alert HA Do Not Handle `replica` Identically

**Metrics** normally keep `replica` up to backend/query dedup. **Alerts** can strip `replica` in `alert_relabel_configs` so HA evaluators emit a single alert identity. **Never** copy a labeldrop rule from the alert path onto the remote sample path by mistake.

### 20.5. Label Change = Data Identity Change

Editing `cluster`, `replica`, or `shard` can spawn new series, new block metadata groups, missing data in dashboard filters, altered alert routes, and temporary breaks in HA dedup. Treat it as a **data contract change**, tested with a migration plan.

### 20.6. Reference Diagram

```text
             Prometheus A                     Prometheus B
       external: cluster=prod-eu         external: cluster=prod-eu
                 replica=a                        replica=b
                 shard=0                          shard=0
                    │                                │
           Scrape same targets               Scrape same targets
                    │                                │
           Separate local TSDB               Separate local TSDB
                    │                                │
         ┌──────────┴────────┐            ┌──────────┴────────┐
         │                   │            │                   │
     Remote write      Alertmanager   Remote write       Alertmanager
     keep replica      drop replica   keep replica       drop replica
         │                   │            │                   │
         └────────────┐      └────────────┴──────┐            │
                      ▼                           ▼            │
              Global query/HA dedup       Alertmanager identity ◄┘
              (replica indicators only)   (keep cluster, drop replica)
                      │                           │
                 Grafana/SLO                Notification dedup
```

**Takeaway:** external labels tell systems **where data belongs and which replica sent it**, yet do not by themselves make the system **know how to deduplicate, authorize access, or preserve completeness**. Design the topology properly and verify end-to-end.

## 21. Official References

### Prometheus

- [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global.external_labels` for federation/remote storage/Alertmanager; add only if absent; `honor_labels` independence; `write_relabel_configs` and `alert_relabel_configs` running after external labels; environment variables in external labels.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time-series identity via metric name and label set; why changing a label creates a new series.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): `/federate`, `match[]`, and why `honor_labels: true` is chosen.
- [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): external labels on both sides of remote read, request matchers, and response labels.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert instance labels, `$labels`, `$externalLabels`, and rule definitions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recorded series computed from PromQL with dedicated rule labels.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label selectors, instant/range vectors, and evaluation semantics.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`/`without` as aggregation, not HA dedup.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/config`, `/api/v1/query`, and verifying runtime/config.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): single-node local TSDB and lack of shared-writer support.

### Thanos and Kubernetes

- [Thanos — Querier/Query](https://thanos.io/tip/components/query.md/): global query view, `--query.replica-label`, `dedup`, and grouping HA replica series.
- [Thanos — Sidecar](https://thanos.io/tip/components/sidecar.md/): Prometheus sidecar external-label uniqueness, block uploads, StoreAPI, and TSDB requirements.
- [Thanos — Storage, External Labels](https://thanos.io/tip/thanos/storage.md/): `meta.json`, `thanos.labels`, block owners, replica/group labels, and compactor/query semantics.
- [Kubernetes — Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/): passing Pod name or metadata into environment variables for Prometheus config.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): stable Pod ordinals, `volumeClaimTemplates`, and stateful HA identity.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC ownership and why sharing one TSDB data dir is not HA.

**Mastery criterion:** given a `cluster/replica` pair, you must be able to determine **whether they are two replicas or two distinct sources**, predict which labels exist at **local/remote/alert** layers, verify dedup against **real sources**, and explain the impact of changing an external label before proposing a rollout.
