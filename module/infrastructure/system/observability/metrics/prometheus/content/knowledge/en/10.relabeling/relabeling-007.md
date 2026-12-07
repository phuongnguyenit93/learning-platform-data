# `hashmod` for Sharding Targets Across Collectors

## Lesson objectives

In a large system, a single Prometheus instance may have to scrape too many targets, decode massive metric payloads, maintain numerous time series in its TSDB, and evaluate many PromQL expressions. One scaling option is to **partition the target list into chunks (*shards*) and assign each chunk to a Prometheus instance**. The `hashmod` relabeling rule assigns targets to shards via hashing and modulo division; a subsequent `keep` rule decides whether the current Prometheus scrapes that target.

This lesson belongs to the **Relabeling** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. This knowledge works alongside scraping, service discovery, label design, TSDB, recording/alerting rules, Grafana, PromQL queries, and performance/cardinality optimization. This lesson focuses on **target sharding**: splitting **targets to collect** across multiple Prometheus instances, rather than automatically splitting a single target's data into multiple pieces.

After this lesson, you will be able to:

1. Explain how `action: hashmod` uses `source_labels`, `separator`, `modulus`, and `target_label`.
2. Combine `hashmod` with `keep` to build two or more Prometheus scrapers with disjoint target sets.
3. Choose a stable hash key, understand target relabeling timing, and understand the roles of `__address__`, `job`, and `__tmp_*`.
4. Distinguish **sharding**, **high availability (HA)**, deduplication, federation, and remote write.
5. Verify target distribution, detect inconsistent configurations, and plan shard count increases or decreases.

## 1. Problem: when do we need to split targets?

Suppose the operations team has 600 APIs/exporters, each scraped every 15 seconds. If one server scrapes all targets, that server must handle all **scrape traffic**, **parsing**, **ingestion**, **WAL/TSDB**, **rule evaluation**, and **queries**. When series count, CPU, RAM, or disk hits limits, scrapes can stretch out or time out, while dashboard queries slow down.

One way to reduce load **per server** is to split the 600 targets into three parts:

| Collector | Shard | Expected target set (illustrative only) |
|---|---|---|
| Prometheus A | 0 | Roughly 200 targets |
| Prometheus B | 1 | Roughly 200 targets |
| Prometheus C | 2 | Roughly 200 targets |

The number 200 is an estimate if keys distribute fairly evenly, **not a guarantee of `hashmod`**. Some shards may receive more targets or heavier targets. For example, one endpoint exposing 200,000 series and another exposing only 200 series still count as **one target** each.

### 1.1. What does hashing solve?

Instead of manually maintaining three address lists, all Prometheus instances can receive **the same target set from service discovery** and run **the same hash**, then each server keeps only the slice assigned to it.

```mermaid
flowchart LR
    SD["Service discovery: all targets"] --> PA["Prometheus A: hashmod 3, keep 0"]
    SD --> PB["Prometheus B: hashmod 3, keep 1"]
    SD --> PC["Prometheus C: hashmod 3, keep 2"]
    PA --> A["Targets in bucket 0"]
    PB --> B["Targets in bucket 1"]
    PC --> C["Targets in bucket 2"]
    A --> TA[("TSDB A")]
    B --> TB[("TSDB B")]
    C --> TC[("TSDB C")]
```

Conceptually, **a target with the same hash key lands in the same bucket** across servers if they use the same algorithm, `modulus`, and label processing order. Thus, no central coordinator is needed to assign individual addresses in this basic model.

### 1.2. What capabilities does hashmod NOT provide automatically?

- **Does not automatically create high availability:** if Prometheus A goes down, bucket 0 targets **are not automatically picked up by B and C**.
- **Does not automatically unify queries:** Grafana pointing directly at Prometheus B sees only data stored by B, excluding metrics provided elsewhere.
- **Does not reduce system-wide cardinality:** total series across all targets still exist; they are simply distributed across multiple TSDBs.
- **Does not balance by series count or ingestion rate:** targets with unequal weight can overload one shard.
- **Not consistent hashing:** changing shard count usually shifts many targets to different shards, requiring a migration plan.

These are architectural limits to understand before deploying to production.

## 2. How does `hashmod` work?

Prometheus supports `hashmod` in relabeling syntax. Basic structure:

```yaml
relabel_configs:
  - action: hashmod
    source_labels: [__address__]
    modulus: 3
    target_label: __tmp_shard
```

Steps executed for **each target**:

1. Read values of labels in `source_labels` in declared order.
2. Join values using `separator`, defaulting to semicolon `;`.
3. Compute the hash of the joined string. Prometheus currently uses an **MD5**-based hash to generate a bucketing integer; you do not need to compute hash values by hand.
4. Compute the remainder modulo `modulus`, here `hash % 3`.
5. Write the result as a decimal string into `target_label`, here `__tmp_shard`.

With `modulus: 3`, the only possible results are **`"0"`, `"1"`, or `"2"`**.

| Attribute | Role | Key note |
|---|---|---|
| `action: hashmod` | Performs hashing and modulo division | It only **creates/writes the result label**; it does not drop targets yet. |
| `source_labels` | Selects key to distribute targets | Must be stable and identical across scrapers. |
| `separator` | Joins multiple source labels, default `;` | Different separator produces a different hash key. |
| `modulus` | Number of buckets | Must be a positive integer; typically matches total logical shards. |
| `target_label` | Where the bucket number is written | Use `__tmp_shard` so the temporary value does not become a TSDB label. |

Example joining two labels:

```yaml
relabel_configs:
  - action: hashmod
    source_labels: [job, __address__]
    separator: ";"
    modulus: 3
    target_label: __tmp_shard
```

If `job="api"` and `__address__="api-1:8080"`, the hash input is `api;api-1:8080`. Reversing the order to `[__address__, job]` creates a different input and **can change the bucket**. If a label does not exist, Prometheus treats its value as an **empty string** during concatenation; multiple targets missing the same key risk landing in the same bucket.

> `hashmod` **does not** distribute round-robin, does not depend on the order returned by discovery, and does not guarantee target 1 goes to shard 0 and target 2 to shard 1. Hash values are determined by **key content**.

## 3. Combining `hashmod` and `keep`: splitting across two servers

To select one subset of buckets, **two ordered rules** are needed:

```yaml
- action: hashmod
  source_labels: [job, __address__]
  modulus: 2
  target_label: __tmp_shard

- action: keep
  source_labels: [__tmp_shard]
  regex: "0"
```

The first rule sets `__tmp_shard` to `"0"` or `"1"`. The second keeps targets when the result equals `"0"` and drops the rest. Another Prometheus uses the **same hashmod** with `regex: "1"`.

### 3.1. Complete configuration for Prometheus A

Suppose both servers can reach three illustrative endpoints `api-1:8080`, `api-2:8080`, `api-3:8080`.

```yaml
# prometheus-a.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: example-prod
    shard: "0"

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080
          - api-3:8080
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        modulus: 2
        target_label: __tmp_shard
      - action: keep
        source_labels: [__tmp_shard]
        regex: "0"
```

### 3.2. Complete configuration for Prometheus B

```yaml
# prometheus-b.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: example-prod
    shard: "1"

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080
          - api-3:8080
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        modulus: 2
        target_label: __tmp_shard
      - action: keep
        source_labels: [__tmp_shard]
        regex: "1"
```

Both servers share **the exact same `job_name`, target set, hash key, `modulus`, scrape interval, discovery method, and all relevant relabel rules**. They differ only in the shard value kept and the external identifying label.

**Note:** `external_labels.shard` helps external systems such as remote write/query layers distinguish sources; it is **not** a variable automatically read by Prometheus to configure `hashmod`. To inject values from external config into `regex`, use a config management/templating system before Prometheus loads the file. Hostnames in the examples are illustrative and require live DNS/networking/endpoints to run.

### 3.3. Predicting outcomes without guessing hash values

Suppose after running `hashmod` we **observed** the following outputs (illustrative values, not asserting actual hashes of these hostnames):

| Target | `__tmp_shard` result | A keeps `0` | B keeps `1` |
|---|---|---|---|
| `api-1:8080` | `"0"` | Yes | No |
| `api-2:8080` | `"1"` | No | Yes |
| `api-3:8080` | `"1"` | No | Yes |

Crucially, **each target is kept by only one shard**, because the two conditions `hash % 2 = 0` and `hash % 2 = 1` are disjoint while covering all remainders. Target counts across the two servers **need not be equal**.

After target relabeling, `__tmp_shard` is stripped from the final label set because it begins with `__`. `job` and `instance` remain usable for querying retained targets.

## 4. Splitting into three or more shards: conditions for proper partitioning

With `N` shards, the general rule for server `i` is:

```text
bucket(target) = hash(key(target)) mod N
prometheus_shard_i_scrapes(target) if bucket(target) == i
0 <= i < N
```

**Example with three shards:** all three servers must set `modulus: 3`, with corresponding `keep`:

| Shard | `modulus` | `regex` in `keep` rule | Bucket range |
|---|---|---|---|
| Prometheus A | `3` | `"0"` | `0` |
| Prometheus B | `3` | `"1"` | `1` |
| Prometheus C | `3` | `"2"` | `2` |

Each server uses the same block:

```yaml
relabel_configs:
  - action: hashmod
    source_labels: [job, __address__]
    modulus: 3
    target_label: __tmp_shard
  - action: keep
    source_labels: [__tmp_shard]
    regex: "2" # Only on Prometheus C; A is "0", B is "1"
```

Conditions for a target to be monitored by **exactly one** shard:

1. All three servers observe **the same target list** from discovery at the given moment (in practice discovery updates have propagation lag).
2. Label processing steps prior to `hashmod` are **equivalent** across all three servers.
3. `source_labels`, `separator`, and `modulus` are **identical**.
4. Each logical shard picks a **distinct** `keep.regex` value, and every remainder from `0` to `N-1` has an assigned server.
5. No subsequent `keep`/`drop` rule inadvertently removes targets on one server.

If bucket `2` is kept by both B and C, targets are **scraped twice**. If no server keeps bucket `1`, targets landing in that bucket are **not scraped**. If one server sets `modulus: 2` while others set `modulus: 3`, bucket numbers lose shared meaning and **duplicate or missing** targets can occur.

### 4.1. Why choose `__address__` instead of `instance`?

During **target relabeling**, Prometheus already has `__address__` (address from discovery). Meanwhile, `instance` **is usually populated from `__address__` by default only after relabeling finishes**, if not set beforehand. Therefore a rule:

```yaml
- action: hashmod
  source_labels: [instance]
  modulus: 3
  target_label: __tmp_shard
```

may receive **an empty value for many targets** if no earlier rule set `instance`. Consequence: those targets share the same hash value, and most or all targets may pile into **one shard**. Use `__address__` or create a non-empty source label **before** the hash step.

To identify each target by both job and address, `[job, __address__]` is usually an easy-to-explain choice. If the same endpoint is scraped by multiple jobs with different configs, including `job` distributes **each job-target pair** rather than sending all jobs for one address to the same shard.

### 4.2. What happens if IP/port changes?

If the key relies on `__address__` and a Pod is recreated with a new IP, the hash key changes so the new target may be assigned to a different shard. **This is not a bug** in hashing: targets are identified by their input keys.

To minimize shard migration when addresses change, you can pick a more stable key available from discovery. Still, you must preserve **uniqueness** among targets to scrape. For instance, if 20 Pods share one `service` and you hash solely on `service`, all 20 Pods land on one shard; hashing on Pod name or UID distributes differently, though UIDs also change when Pods are recreated. No single key is optimal for every system.

## 5. Using `hashmod` with Kubernetes service discovery

Kubernetes has a frequently changing Pod list. A scrape job can discover Pods, filter Pods opted in via annotation, check for a port named `metrics`, and then use `hashmod` to distribute eligible targets:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    scrape_interval: 15s
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      # Scrape only Pods annotated with prometheus.io/scrape=true
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep

      # Select only container ports declared with name metrics
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep

      # Convert needed metadata into regular labels
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: (.+)
        target_label: app

      # Partition all selected targets into 3 shards
      - action: hashmod
        source_labels: [job, __address__]
        modulus: 3
        target_label: __tmp_shard

      # This server is responsible for shard 0
      - action: keep
        source_labels: [__tmp_shard]
        regex: "0"
```

To adapt this job for shard `1` or `2`, change only the `keep.regex` condition and external replica/shard identifying labels; **keep all other rules identical**. Live environments require configured RBAC, Kubernetes API access, DNS/Pod IP reachability, network policies, and metrics endpoints. If a Pod does not declare a port named `metrics`, the port `keep` rule will drop it even if the app opens another HTTP listener.

### 5.1. Rule ordering determines the hash key

In the example above, filtering and label assignments run **before** hashing. If your config rewrites `__address__`, apply that rewrite consistently:

```yaml
relabel_configs:
  - source_labels: [__address__]
    regex: '(.+):8080'
    target_label: __address__
    replacement: '$1:9090'
    action: replace

  - action: hashmod
    source_labels: [job, __address__]
    modulus: 3
    target_label: __tmp_shard

  - action: keep
    source_labels: [__tmp_shard]
    regex: "1"
```

This only illustrates rewriting port 8080 to 9090 in a lab—**do not apply mechanically** to all targets. The hash key in this example is the **final rewritten address**. If two Prometheus servers exist and one hashes before rewriting the address while the other hashes after, their results can diverge.

### 5.2. `__meta_*` exists only during target relabeling

Metadata labels such as `__meta_kubernetes_namespace` are present during **target relabeling**, then stripped from target labels after this stage unless copied to a regular label. For example:

```yaml
- action: hashmod
  source_labels: [__meta_kubernetes_namespace, __address__]
  modulus: 3
  target_label: __tmp_shard
```

This rule is valid in `relabel_configs` because both metadata and address are available then. However, using the same expression in `metric_relabel_configs` after scraping will not find `__meta_kubernetes_namespace` intact; it is **not** the right way to partition targets before scraping.

## 6. How does splitting targets differ from splitting time series?

The same relabeling format can appear at different stages, with very different impacts:

| Configuration location | Data processed | Effect when using hashmod/keep |
|---|---|---|
| `scrape_configs[].relabel_configs` | **Targets before HTTP scrape** | Splits targets across Prometheus servers; can reduce requests and ingestion per server. |
| `scrape_configs[].metric_relabel_configs` | **Samples after scrape, before ingest** | Filters received series; endpoints still serve requests and payloads; does not transfer target scraping responsibility. |
| `remote_write[].write_relabel_configs` | **Samples prepared for remote write** | Selects series sent to an external backend; does not change Prometheus scraping or local TSDB storage. |
| `alert_relabel_configs` | **Alerts before sending to Alertmanager** | Modifies alert label sets; does not distribute targets. |

**This lesson's scope is the first row.** If the goal is to split HTTP/parse/ingest work across multiple machines, place `hashmod` + `keep` in **target relabeling** inside `scrape_configs`.

### 6.1. Why cannot metric relabeling replace target sharding?

Suppose an endpoint returns 10,000 samples every 15 seconds. Both Prometheus instances scrape the full payload, then each uses `metric_relabel_configs` to keep half the samples. Both still **fetch and parse the exact same 10,000 samples**, so scrape overhead per machine is barely divided. That can trim local ingestion for a metric subset, but it is not target sharding.

Conversely, with target sharding, an unselected Prometheus **does not send HTTP scrapes** to that target. Per-target scrape cost is distributed, though a single very heavy target can still overload its assigned shard.

### 6.2. Cardinality and real-world costs

Suppose the entire system has 900,000 active time series split across three shards:

- Ideally, each shard holds roughly 300,000 series.
- In reality, targets differ in series count; distribution by target count can diverge sharply from distribution by series count.
- A single target's metrics still generate series per `metric name + labels` combination. Exposing `user_id`, `session_id`, or raw URLs still causes cardinality to surge.
- If each shard has **two HA replicas**, total system-wide scrape/TSDB cost **increases** because each replica actively scrapes its shard's data independently.

To optimize, combine target sharding with label design, histogram bucket selection, `scrape_interval`, sample limits, retention controls, and TSDB load monitoring. `hashmod` does not replace those decisions.

## 7. Target sharding does not mean high availability

### 7.1. One server per shard: still a single point of failure

```mermaid
flowchart TB
  D["Same target list"] --> S0["Shard 0 / Prometheus A"]
  D --> S1["Shard 1 / Prometheus B"]
  D --> S2["Shard 2 / Prometheus C"]
  S0 --> T0[("TSDB A")]
  S1 --> T1[("TSDB B")]
  S2 --> T2[("TSDB C")]
```

If B fails, bucket `1` targets are not automatically taken over by A or C: `hashmod` has no leader election, health checking to reassign buckets, or WAL/TSDB synchronization. Feeding all targets from one discovery source only ensures servers **know** the list—not that they **cover** targets belonging to a failed server's bucket.

### 7.2. Two independent replicas per shard

To increase availability, run **two Prometheus servers per shard**, both using **the same keep bucket**:

| Logical shard | Replica A | Replica B | Scraped bucket |
|---|---|---|---|
| `0` | `prom-0a` | `prom-0b` | `hash % 3 = 0` |
| `1` | `prom-1a` | `prom-1b` | `hash % 3 = 1` |
| `2` | `prom-2a` | `prom-2b` | `hash % 3 = 2` |

```mermaid
flowchart TB
    SD["Targets from discovery"] --> A["Shard 0: replica A + B"]
    SD --> B["Shard 1: replica A + B"]
    SD --> C["Shard 2: replica A + B"]
    A --> QA["Query / remote storage"]
    B --> QA
    C --> QA
    QA --> G["Grafana / system-wide query"]
```

Within each pair, both replicas scrape the same target set (actual scrape schedules are not strictly synchronized). Each server must use its **own TSDB path and volume**, and should be separated across nodes/zones per fault-tolerance requirements. This is **scrape redundancy**: if one replica stops, the shard's remaining replica keeps collecting.

### 7.3. `shard`, `replica` labels, and deduplication

Example identification for replica `prom-1a`:

```yaml
global:
  external_labels:
    cluster: production
    shard: "1"
    replica: prom-1a
```

Replica `prom-1b` uses the same `cluster` and `shard: "1"`, but `replica: prom-1b`. These labels help external receivers distinguish sources; `external_labels` does not merge two TSDBs into one shared store.

If both replicas send the same metrics to a remote write/unified query backend, the backend must have appropriate **HA deduplication**. Otherwise, `sum(rate(...))` across both replicas can double-count traffic. Deduplication also requires consistent labels, timestamps, and query-layer settings.

With identical alerting rules on both replicas, Alertmanager can receive two copies of an alert. For both copies to be recognized as one logical alert, a common design is **dropping `replica` in `alert_relabel_configs`** before sending:

```yaml
# Applied identically on both replicas of the same shard.
alert_relabel_configs:
  - action: labeldrop
    regex: replica
```

Ensure all other important labels stay identical and alert labels uniquely identify incidents; replicas must not accidentally strip labels separating distinct alerts. `alert_relabel_configs` affects only **alerts sent to Alertmanager**, not TSDB labels or remote write series. Additionally, rules run on **the shard's local data**: a rule summing across an entire service will not see targets on other shards unless evaluated through an aggregation layer.

### 7.4. System-wide querying and Grafana

When each Prometheus holds only a slice of targets, a Grafana datasource pointing solely to `prom-0a` cannot accurately answer "Total requests/sec across all targets in all three shards" from that local TSDB.

There are ways to build a unified query layer, such as an aggregation system like **Thanos**, **Grafana Mimir**, or a remote-write backend capable of querying all data. Federation can also be used for selective aggregation, though it **is not a silver bullet** replacing storage/sharding and deduplication features.

When using such solutions, verify:

1. Can it read **all shards**?
2. Does it detect and exclude **HA duplicates** when querying?
3. Are `cluster`, `shard`, and `replica` labels applied consistently?
4. Is data protected by replicas or external storage if one shard fails?

## 8. Increasing or decreasing shard count: a non-trivial change

Suppose you run two shards (`modulus: 2`) and need to scale to three (`modulus: 3`). If configs are updated machine by machine, during the transition some targets will:

- Be scraped **under both old and new configs**, causing temporary duplicate data.
- **Not be scraped anywhere** if a server holding an old bucket stops before the new server is ready.
- Shift to a different TSDB; history on the new server **does not automatically include** data already recorded on the old server.

Even if `source_labels` stays identical, `hash(key) % 2` and `hash(key) % 3` produce different buckets. Therefore, **changing `modulus` redistributes the entire target set**, not merely adding a machine to handle "the overflow".

### 8.1. Controlled migration approach

1. **Measure load before changing:** target count, samples/s, head series, CPU, RAM, scrape duration, rule count, and query load per shard.
2. **Prepare the new N configuration** across all nodes using identical discovery, hash key, relabel rules, and bucket assignments.
3. **Launch or deploy the full new scraper set** before shutting down the old set; verify networking, RBAC, volumes, Alertmanager, and query backend.
4. **Verify target coverage:** from both sets, compare active targets and expected counts; account for overlapping scrapes during cutover.
5. **Cut over query/remote write/rule sources** to the new config in a controlled way; ensure the backend understands the `shard` label shift and avoids double-counting.
6. **Shut down the old config only after** new shards are verified healthy; continue monitoring for gaps, duplicates, and scrape health.

No shard-count transition is completely zero-impact across all architectures. A parallel overlap phase **preserves coverage** at the cost of requiring duplicate handling; stopping old servers first risks gaps. An orchestrator or dedicated sharding solution can ease operations, but verify its exact behavior.

### 8.2. Why is `hashmod` not consistent hashing?

With modulo N, when N changes, the remainder changes for most keys. Consistent hashing is designed so only a fraction of keys move when node count changes; `hashmod` is simply **hash modulo division** and offers no such property.

Choose shard count based on projected capacity, growth plans, and resource limits. Do not resize N repeatedly within a day due to short-term traffic fluctuations.

## 9. Verifying and monitoring target distribution

A YAML config passing syntax checks can still distribute targets wrongly due to empty source names or servers observing different discovery state.

### 9.1. Check configuration before loading

```bash
promtool check config /etc/prometheus/prometheus.yml
```

This command checks schema and referenced rule files within the tool's capabilities; it **cannot compute the exact runtime target set** while Kubernetes/Consul changes, nor verify that every shard has been deployed.

### 9.2. Observing active targets

On **each Prometheus**:

- **Status → Configuration:** verify active config, `modulus`, and `keep.regex`.
- **Status → Service Discovery:** inspect discovered targets, pre/post relabeling label sets, and dropped targets.
- **Status → Targets:** verify retained targets, `Last Scrape`, `Last Error`, and status.
- **PromQL:** use `up` to check configured targets and scrape status; combine with expected target data to spot missing targets.

Example on one shard:

```promql
# How many targets currently have an up series in the job?
count(up{job="api"})

# How many targets had a successful most recent scrape?
sum(up{job="api"})

# Targets still kept that failed to scrape?
up{job="api"} == 0

# Ingestion load / series count in local TSDB
prometheus_tsdb_head_series
```

`count(up)` includes targets with `up=0`; `sum(up)` sums 0/1 values, thus counting only successfully scraped targets. If a target **was dropped by relabeling**, it does not appear in `up`; inspecting a single shard never reveals full coverage.

### 9.3. Checking via the API

You can query the API on each instance:

```bash
curl -sS 'http://prometheus-a:9090/api/v1/targets?state=active'
curl -sS 'http://prometheus-b:9090/api/v1/targets?state=active'
```

Substitute real scraper hosts. The API returns active targets with `discoveredLabels`, `labels`, `scrapeUrl`, and `health`. Across multiple shards, extract a **normalized target key** (e.g., `job` + `scrapeUrl` or final uniquely identifying label set) and verify two conditions:

1. **No missing targets:** the union of active target sets across shards covers **all expected targets after common filter rules**.
2. **No unintended duplicate scrapes:** the intersection of active target sets from **two different logical shards** is empty; if multiple replicas belong to the **same shard**, intersection is **expected**.

When comparing, allow for service discovery lag: two servers do not necessarily receive the same Kubernetes snapshot at the exact same instant. Re-check over a stable window once lists settle.

### 9.4. Do not verify by querying `__tmp_shard` in the TSDB

If `target_label` is `__tmp_shard`, that label is **intermediate within relabeling**, so it is stripped after target relabeling. The query:

```promql
up{__tmp_shard="1"}
```

normally returns no shard results because that label **is not stored in the TSDB**. Verify via **Service Discovery/Targets** or use `external_labels.shard` in an external query layer that preserves that label.

If you genuinely need a shard label on every local time series, you can intentionally use a regular label, though that adds cardinality/analysis dimensions and causes series churn if targets move shards. In many architectures, identifying labels from `external_labels` suffice for external backends.

## 10. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| All targets land on one shard | `source_labels` absent, e.g., `instance` not set yet during target relabeling | Use `__address__` or create hash source before `hashmod`; check discovered labels. |
| No targets on one server | Wrong `keep.regex`, or an earlier rule dropped targets | Check bucket value, regex, relabel order, and target coverage. |
| One target scraped by two different shards | Two servers use different `modulus`/hash key, or same `keep.regex` | Sync shared config, vary only keep bucket, check intersection of active sets. |
| Some targets omitted | Missing scraper for some bucket, diverging discovery data, or shard down | Verify all buckets have scrapers, SD consistency, and shard availability. |
| Chart gaps after changing `modulus` | Targets moved TSDBs, query layer misses new shard, or downtime | Perform controlled migration, unify queries, monitor gaps. |
| Grafana shows only partial API data | Datasource points to only one local Prometheus | Use unified query layer; check deduplication if HA. |
| Request rates double-counted | Backend aggregates both HA replicas without deduplication | Configure external labels/replica and proper dedup rules. |
| Target counts balanced yet RAM skewed | Some targets emit far more series/buckets than others | Measure samples/series per target, rebalance heavy groups appropriately. |
| Used `metric_relabel_configs` yet still double-scraping | Splits samples post-scrape rather than splitting targets pre-HTTP | Place hashmod/keep in `relabel_configs`. |
| Two shards get different results despite same `modulus` | Different separator, source_labels order, address rewrite, or pre-hash config | Share one config template/version and compare inputs per server. |
| `hashmod` assigns targets to shards "with no receiver" | `modulus` larger than deployed shard count without mapping extra remainders | Every bucket must have a responsible server or intentional mapping. |

### 10.1. Regex in `keep` is full-string anchored

Prometheus evaluates regexes using relabeling rules, defaulting to **full-string match**. Since buckets are written as decimal strings, `regex: "1"` matches only bucket 1; it **does not** match bucket 10 or 11. With `modulus: 12`, one server can take multiple buckets using regex:

```yaml
- action: keep
  source_labels: [__tmp_shard]
  regex: "0|1|2"
```

This is an example of one scraper handling three buckets. Verify regexes across all servers do not overlap and cover all remaining buckets. With HA, replicas of the same logical shard **intentionally** use identical regexes.

### 10.2. Avoid using low-cardinality/shared labels as hash keys

Suppose targets have `environment`, `cluster`, `job`, and `__address__`. Choosing `source_labels: [environment]` gives every target in `production` the same key and same bucket. Choosing `[job, __address__]` allows each endpoint in each job to be distributed individually.

**Design the key around the unit you want to distribute.** To keep all endpoints of one service on the same shard for local recording rules, you can consider hashing by service label, though this **balances load worse** if one service is huge. For broader load balancing, hashing by stable target address/ID is a better choice.

## 11. Practice exercise: designing three shards and one HA pair

**Context:** a system has 120 targets in job `api`, all discovered identically by three Prometheus instances A/B/C. Later, replica A2 must be added for shard 0. The goal is for each target to be scraped **once across three logical shards**, then **twice in shard 0 for redundancy**.

### 11.1. Requirements

1. Write the shared `relabel_configs` to compute `hash(job, __address__) % 3` into `__tmp_shard`.
2. Choose the corresponding regexes on A, B, and C; explain why you do not need to compute MD5 of the 120 targets by hand.
3. State the condition ensuring a target is not scraped by both B and C.
4. Add A2 as a standby replica for shard 0 without changing buckets of A, B, and C.
5. Describe how Grafana queries requests/second across **all 120 targets**.
6. Propose procedures when one server fails and when scaling from three to four shards.

### 11.2. Sample solution

**Shared rules on all servers:**

```yaml
relabel_configs:
  - action: hashmod
    source_labels: [job, __address__]
    separator: ";"
    modulus: 3
    target_label: __tmp_shard
  - action: keep
    source_labels: [__tmp_shard]
    regex: "0"
```

Across the servers, vary only `keep.regex` as shown:

| Server | Retained bucket |
|---|---|
| A | `"0"` |
| B | `"1"` |
| C | `"2"` |
| A2 (HA of A) | `"0"` |

A2 must share identical discovery, target labels, and relabel logic with A, but have its **own TSDB** and distinct `replica` label. In the unified backend, configure deduplication between A/A2. B and C can similarly receive companion replicas if full HA is required.

You do not need to predict each target's bucket beforehand: once live discovery runs, Prometheus computes the hash automatically. What you must verify is that **the union of A/B/C active target sets equals the discovered set after shared filters**, and **the intersection between different logical shards is empty**. Overlap between A and A2 is **expected**.

To view total requests/second across all targets:

```promql
sum(rate(http_requests_total{job="api"}[5m]))
```

This query is accurate for **the whole system** only when run against a datasource covering **all shards and deduplicating HA replicas**. Running it directly on A sees only bucket 0. The `http_requests_total` metric is illustrative and must actually be instrumented and exposed by the application.

**When a server fails:** A2 continues scraping shard 0; if B fails without B2, shard 1 loses collection. `hashmod` does not fail over shard 1 to A/C automatically.

**When scaling to four shards:** prepare full `modulus: 4` configurations, deploy buckets 0..3, monitor coverage, migrate query/rule/remote-storage sources under control, then retire the old shard set. Never just add D with `regex: "3"` while A/B/C still run `modulus: 3`.

### 11.3. Self-assessment questions

**Question 1.** Does `hashmod` automatically drop targets after computing the hash?

**Answer:** No. It writes the remainder to `target_label`; you must pair it with `keep` or `drop` to select targets.

**Question 2.** In `relabel_configs`, why should you not hash on `instance` by default?

**Answer:** `instance` is typically assigned only after target relabeling if not set earlier. Many targets may lack that label during hashing and share an empty input.

**Question 3.** What values does `modulus: 4` return?

**Answer:** `"0"`, `"1"`, `"2"`, `"3"`. There is no `"4"`.

**Question 4.** Why must two replicas of the same shard use the same `regex`?

**Answer:** So they scrape the same target subset for redundancy. They maintain separate TSDBs and require proper query/alert deduplication.

**Question 5.** When changing `modulus: 2` to `modulus: 3`, are existing targets guaranteed to stay in the same buckets?

**Answer:** No. Modulo remainders change, reassigning many targets. A controlled full-configuration migration is required.

**Question 6.** With 300 targets, are three shards guaranteed to get exactly 100 targets each?

**Answer:** No. Hashing distributes expected counts relatively evenly with diverse keys, but does not guarantee equal target counts or equal CPU/RAM load.

**Question 7.** Does using `metric_relabel_configs` to keep 50% of scraped series reduce HTTP scrapes to targets?

**Answer:** No. Metric relabeling runs after scraping; target sharding requires `relabel_configs` before scraping.

**Question 8.** Can a local query on shard 1 automatically sum traffic across shards 0 and 2?

**Answer:** No. You must use a datasource/query layer covering all shards or an appropriate federation/aggregation design.

## 12. Key takeaways

- `hashmod` hashes the string joined from `source_labels`, takes the remainder modulo `modulus`, and writes the result to `target_label`. **It does not drop targets on its own**; use `keep` or `drop` to decide.
- To **partition targets before scraping**, place `hashmod` + `keep` in `scrape_configs[].relabel_configs`. Use keys available during target relabeling such as `__address__`, optionally combined with `job`. Avoid relying on unset `instance`.
- Every shard must use **identical discovery, hash key, separator, modulus, and preceding relabel steps**; only the kept bucket differs across logical shards.
- The temporary `__tmp_shard` label is stripped from final labels; verify via Service Discovery/Targets and API rather than expecting `up{__tmp_shard="..."}` queries in the TSDB.
- **Sharding distributes load**, whereas **HA duplicates scraping within each shard**. Data across shards/replicas can be aggregated accurately only with an appropriate query layer and deduplication.
- **Changing shard counts reshuffles distribution**, risking gaps or duplicates during cutover; execute controlled rollouts and verify coverage.
- `hashmod` does not solve label cardinality or heavy individual targets; continue optimizing instrumentation, histograms, scrape intervals, TSDB, and query/alerting rules.

## References

- [Prometheus — Configuration / relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `source_labels`, `separator`, `modulus`, `target_label`, `hashmod` action, and relabel timing.
- [PromLabs — Hashing and Sharding on Label Values](https://training.promlabs.com/training/relabeling/writing-relabeling-rules/hashing-and-sharding-on-label-values/): `hashmod` combined with `keep` examples for target partitioning.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation scope limits on data queryable by the local server.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): remote write costs and behavior.
- [Prometheus — Querying API / Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): target lists, discovered labels, and final labels.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): label practices and cardinality.
