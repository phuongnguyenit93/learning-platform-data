# Distinguishing Federation from remote_write, remote_read, and TSDB Replication

An infrastructure runs independent Prometheus servers across two clusters. The operations team needs a region-wide total requests/s dashboard, wants to query 90 days of metrics, and wants to restore a local TSDB if a node loses its disk. **Federation**, **remote_write**, **remote_read**, and **TSDB snapshots/backups** all move or preserve Prometheus data, yet differ in **data path, semantics, completeness, and purpose**. Enabling just one of them does not solve all three requirements automatically.

This lesson belongs to the **Federation** chapter of `OBSERVABILITY_METRICS_PROMETHEUS`: practicing scraping, discovery, relabeling, time-series labels, PromQL, rules, TSDB, Grafana, cardinality, and performance. Focus: choosing the right mechanism, configuring two Prometheus tiers, and verifying data without mistaking federation for backups or local database replication.

**Learning objectives**

1. Describe federation as a **destination Prometheus pulling selected series from a source Prometheus** via **/federate**.
2. Understand **match[]**, unions across selectors, **honor_labels**, **honor_timestamps**, and the difference between a single scrape and full history.
3. Apply **hierarchical federation** and **cross-service federation**, knowing when to federate recording rules.
4. Accurately contrast **remote_write** (pushing samples), **remote_read** (query-time raw sample fetching), and **snapshot/TSDB backups**.
5. Preserve labels, Counter reset semantics, weighted ratios, histograms, and timestamps; spot duplicates under HA.
6. Estimate cost, operate securely, monitor freshness, troubleshoot errors, and verify RPO/RTO independently.
7. Run a lab with two leaves and one global Prometheus, solve quantitative exercises, and use an acceptance runbook.

## 1. Four Distinct Operational Questions

### 1.1. Need to Aggregate KPIs Across Multiple Sites

**Federation** fits when a global Prometheus needs a **selective set of metrics**—typically precomputed as recording rules by leaves—from multiple Prometheus servers owning different services or clusters. Global **scrapes** those series periodically and builds its own history from when collection begins. Leaves keep granular instance/pod detail for drill-down.

### 1.2. Need to Stream Metrics into a Centralized Store

**remote_write** turns Prometheus into a sender pushing samples from its WAL/queue pipeline to a protocol-compatible receiver. The receiver can retain history longer than local TSDB or serve its own query API; durability and HA belong to the receiver. Remote write **does not automatically clone local blocks, configs, or alert state**, nor does it backfill historical blocks existing before it was enabled.

### 1.3. Need to Query Raw Data Held in Another Backend

**remote_read** lets a Prometheus query engine fetch **raw samples/chunks matching selectors and time ranges** from a remote-read endpoint and **evaluate PromQL on the querying Prometheus**. It is neither federation scraping a few current values nor a mechanism restoring data into local TSDB. The Remote Read API protocol is not considered stable and can vary across versions.

### 1.4. Need to Recover a Local Database

**TSDB snapshots/backups** create local TSDB recovery points that must be copied offsite, restore-tested, and paired with separate backups of configs, rules, Alertmanager, and Grafana. Snapshots do not keep scraping if a node dies; likewise, remote_write and federation do not replace backups when the goal is restoring TSDB files.

### 1.5. Diagram of Transfer Directions

~~~mermaid
flowchart TB
  E["Exporter /metrics"] -->|"scrape"| A["Prometheus Leaf A: WAL + TSDB + rules"]
  A -->|"GET /federate?match[]=... (pull)"| G["Prometheus Global: own TSDB"]
  A -->|"remote_write (push)"| R["Remote storage backend"]
  Q["Querying Prometheus engine"] -->|"remote_read raw samples"| R
  A -->|"snapshot + offsite copy"| B["Backup repository"]
  B -. "controlled restore" .-> X["Restored Prometheus TSDB"]
  G --> D["Global dashboards"]
  R --> D
~~~

Global does not pull leaf WAL/blocks byte-for-byte. Remote receivers are not global federation Prometheus servers. Snapshots are not continuous sample streams.

### 1.6. Comparison Table

| Criterion | Federation | remote_write | remote_read | Snapshot/backup |
|---|---|---|---|---|
| Initiation | Global **pulls** | Sender **pushes** | Querying Prometheus **reads** | Operator/backup job |
| Endpoint | **/federate** with **match[]** | Receiver remote-write URL | Compatible **/api/v1/read** | **/api/v1/admin/tsdb/snapshot** |
| Data type | **Current values** of selected series | Stream of samples/labels and metadata | Raw history per query | TSDB state at snapshot time |
| Scope | Selectors on global | Local samples after write relabeling | Selectors/time/backend | Blocks/head per snapshot |
| Copies 30 days of existing raw history | **No** | Does not backfill from blocks | Reads if remote holds it | Restores backed-up portion |
| Automatically copies configs, rules, alerts | **No** | No | No | TSDB snapshot doesn't either |
| Retains all instance labels | Only if selected metrics keep them | Depends on send/drop rules | Depends on remote data | Matches backed-up raw data |
| Builds local TSDB at destination | Global stores scraped selected samples | Depends on backend | Does not materialize | Upon restore |
| Replicates two TSDBs byte-for-byte | **No** | No | No | Not continuously |
| Guarantees HA scraping/alerting | No | No | No | No |
| Risks | Sparse timestamps, staleness, double counting, broad selectors | WAL/backlog/lag/drops | Network/query cost/label mismatch | Stale backups / no offsite copy / untested restore |

**Key point:** a global Prometheus sharing KPI names with a leaf **does not prove** global holds all leaf samples, blocks, or rules.

## 2. How Does Federation Work?

### 2.1. GET `/federate` and `match[]`

Prometheus exposes **/federate**, returning **near-current samples of matching series**. At least one **match[]** parameter is required, each an **instant-vector selector**, for example:

~~~text
GET /federate?match[]=up{job="checkout"}
~~~

Example safe call in an authorized lab:

~~~bash
curl -fsS -G 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]=up{job="checkout"}'
~~~

Hypothetical exposition response:

~~~text
# TYPE up untyped
up{job="checkout",instance="checkout-1:9100"} 1 1735732800000
up{job="checkout",instance="checkout-2:9100"} 1 1735732800000
~~~

Exposition timestamps are in **milliseconds**; Prometheus HTTP Query API JSON outputs usually use **seconds**. These lines are illustrative examples, not real observations.

### 2.2. Multiple `match[]` Parameters Form a Union

~~~bash
curl -fsS -G 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}'
~~~

Both selectors combine via **union** of selected series, not AND/intersection. Regexes like **{__name__=~"service:.*"}** work when cardinality is vetted.

### 2.3. `match[]` Is Not an Arbitrary PromQL Expression

Valid: **up**, **{job="checkout"}**, **service:http_requests:rate5m**.

Misplaced in `match[]`: **sum(rate(http_requests_total[5m]))**, because that is a computation, not an instant-vector selector. To pull aggregated results, create a **recording rule** on the leaf and federate the recorded metric.

### 2.4. Federation Does Not Export Full TSDB History

A leaf may hold 90 days of samples, yet `/federate` **is not `/query_range` with start/end/step** and never streams 90 days of samples. Global builds history **from when it starts scraping selected series**, subject to its own cadence and scrape gaps.

Never claim “enabling federation gives global all 90 days of leaf data.” Any historical migration/backfill must be planned and tested outside federation.

### 2.5. Scrape Time and Sample Timestamp Differ

Suppose:

~~~text
Leaf scrapes app:        12:00:00 UTC
Leaf stores sample:      12:00:00 UTC
Global GET /federate:    12:00:35 UTC
Exposition from leaf:    value=120, timestamp 12:00:00 UTC
~~~

With **honor_timestamps: true**, global preserves the leaf-provided timestamp. With **honor_timestamps: false**, global uses its own scrape timestamp. Either way, federation never guarantees capturing every raw sample created between global scrapes.

Account for scrape jitter, timeouts, explicit source timestamps, staleness, and lookback when comparing values.

### 2.6. `honor_labels` Prevents Breaking Original `job`/`instance`

When global scrapes a leaf, server-side labels might be **job="federation"** and **instance="leaf-a:9090"**. Yet metrics from `/federate` already carry **job="checkout"** and **instance="checkout-1:9100"**.

With **honor_labels: true**, source sample labels win on collision. When false, colliding source labels get renamed to **exported_job** and **exported_instance**, while global's target `job`/`instance` take over.

Unintended renaming breaks grouping, legends, alerts, and drill-down links. **external_labels** follow separate rules outside `honor_labels` control; always inspect actual stored labels on global.

### 2.7. Coarse Scrape Intervals Do Not Preserve Full Sample Density

If the leaf scrapes every 15s while global scrapes `/federate` every 60s, global receives only samples present at each global scrape. A raw Counter gets sparsely resampled, missing intermediate points, handling resets differently, and producing different `rate` values than the leaf.

For service KPIs, **compute `rate` over raw Counters at the leaf first**, then federate the recorded service-level rate rather than expecting global to run `rate` over sparse Counters with equal accuracy.

### 2.8. Native Histograms

Per current Prometheus docs, pulling **native histograms** over federation requires **scrape_native_histograms: true** on the global scrape job plus compatible Protobuf scraping. Responses may emit multiple metric families with the same name but differing float/histogram types, which generic non-Prometheus clients may fail to parse even though Prometheus supports them.

Never compute cluster-wide p95 by averaging leaf p95s. Keep distributions (classic histogram bucket rates or compatible native histograms) and aggregate properly before computing quantiles.

### 2.9. Securing `/federate`

The endpoint exposes topology, tenant/service labels, targets, request counts, and system internals. Never leave `/federate` public for convenience; enforce network controls, TLS/auth, least privilege, scrape timeouts, and tight selectors.

## 3. Hierarchical Federation: Leaves Keep Detail, Global Keeps KPIs

### 3.1. Two-Tier Model

~~~mermaid
flowchart TB
  EA["VN-A Apps / exporters"] --> LA["Leaf VN-A: raw + recording rules"]
  EB["VN-B Apps / exporters"] --> LB["Leaf VN-B: raw + recording rules"]
  LA -->|"GET /federate selected KPI"| G["Global: scrapes aggregates"]
  LB -->|"GET /federate selected KPI"| G
  G --> D["Global dashboard / SLO aggregates"]
  D -. "drill down" .-> LA
  D -. "drill down" .-> LB
~~~

Leaves keep granular `instance`/`pod` labels; global keeps only aggregated recorded series. This is **aggregation-level data reduction**, not TSDB backup or replication.

### 3.2. Recording Rules on Each Leaf

~~~yaml
groups:
  - name: federation-service-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{
              environment="production"
            }[5m])
          )
      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{
              environment="production",
              status_class="5xx"
            }[5m])
          )
~~~

`rate` runs **before `sum`** per Counter to catch individual instance resets. Keeping both **total rate** and **5xx rate** lets global compute traffic-weighted error ratios accurately.

### 3.3. Global Configuration

~~~yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "federation-aggregates"
    scrape_interval: 60s
    scrape_timeout: 15s
    metrics_path: "/federate"
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - '{__name__="service:http_requests:rate5m",environment="production"}'
        - '{__name__="service:http_requests_5xx:rate5m",environment="production"}'
    static_configs:
      - targets: ["leaf-vn-a.example.net:9090"]
        labels:
          source_cluster: "vn-a"
      - targets: ["leaf-vn-b.example.net:9090"]
        labels:
          source_cluster: "vn-b"
~~~

This is an illustrative lab config; substitute production DNS, TLS, and auth. **source_cluster** is added on global to separate leaves if source exposition lacks it. With **honor_labels: true**, any existing `source_cluster` from the source wins on collision, so align label conventions and verify post-scrape.

### 3.4. Querying on Global

~~~promql
sum by (service) (
  service:http_requests:rate5m{
    environment="production",
    source_cluster=~"vn-a|vn-b"
  }
)
~~~

Traffic-weighted overall error ratio:

~~~promql
sum by (service) (
  service:http_requests_5xx:rate5m{
    environment="production",
    source_cluster=~"vn-a|vn-b"
  }
)
/
on(service)
sum by (service) (
  service:http_requests:rate5m{
    environment="production",
    source_cluster=~"vn-a|vn-b"
  }
)
~~~

Never average per-cluster percentages when request volumes differ.

### 3.5. Why Federate Numerator and Denominator Instead of One Ratio?

| Cluster | Total rate/s | Error rate/s | Ratio |
|---|---:|---:|---:|
| vn-a | 100 | 1 | 1% |
| vn-b | 10 | 1 | 10% |

Unweighted mean = **(1%+10%)/2 = 5.5%**. True overall error ratio = **(1+1)/(100+10) = 2/110 ≈ 1.82%**. If global receives only pre-divided ratios per cluster, traffic volume weights are lost and global ratios cannot be computed accurately.

### 3.6. Labels Dropped During Aggregation Never Come Back

| Label | Raw at leaf | Recorded at leaf | Federated on global |
|---|---|---|---|
| instance/pod | Often present | Usually dropped | Cannot reconstruct |
| route | Often present | May be dropped | Cannot reconstruct |
| service | Present | Kept | Kept |
| environment | Present | Kept | Kept |
| source_cluster | Optional | Optional | Added from scrape target if non-colliding |
| replica | Needs HA config | Needs policy | Not deduplicated automatically |

If a dashboard needs per-pod drill-down, query the leaf or a raw-metrics store rather than searching for labels stripped by recording rules.

### 3.7. Global Cadence Can Miss Spikes

Leaf rules evaluate every 30s while global scrapes every 60s. Global **never receives both leaf results** between scrapes. A throughput peak appearing and disappearing within one 30s evaluation can be missed completely on global.

Place low-latency spike alerts close to the data source at an adequate cadence; global trends tolerate coarser resolution, documented in the metric contract.

### 3.8. Pre-Deployment Verification

1. Confirm leaf recording rules exist with valid units and labels.
2. Test source `/federate` on a small scope.
3. Verify **match[]** does not pull unintended raw histograms/counters.
4. Enable **honor_labels: true** and standardize `source_cluster`/`replica`.
5. Check global target **up**, last scrape timestamp, and scraped sample count.
6. Compare leaf vs. global at matching timestamps, accounting for cadence lag.
7. Verify ratios divide summed numerators by summed denominators rather than averaging ratios.
8. Keep HA, backups, and retention as independent protection layers.

## 4. Cross-Service Federation: Sharing Selected Data Between Two Systems

### 4.1. Example: One Service Needs Cluster Metrics

A **cluster capacity** Prometheus holds node/pod CPU and memory, while the checkout service Prometheus holds app requests and latency. The checkout team wants workload resource utilization or alerts linking throughput drops with CPU pressure.

Cross-service federation lets the service Prometheus **scrape selected metrics via `/federate`** from the cluster Prometheus. It neither syncs full storage nor transfers ownership of cluster targets to Checkout.

~~~mermaid
flowchart LR
  K["Cluster exporters"] --> C["Cluster Prometheus"]
  App["Checkout app metrics"] --> S["Checkout Prometheus"]
  C -->|"GET /federate selected resource metrics"| S
  S --> Q["Service queries + alerts"]
~~~

### 4.2. Selecting Clearly Scoped Recording Metrics

~~~yaml
scrape_configs:
  - job_name: "cluster-resource-federation"
    scrape_interval: 1m
    scrape_timeout: 15s
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__="namespace:container_cpu_usage:rate5m",namespace="checkout"}'
        - '{__name__="namespace:container_memory_working_set_bytes",namespace="checkout"}'
    static_configs:
      - targets: ["cluster-prometheus.example.net:9090"]
~~~

These are **hypothetical recording metric names**, not guaranteed defaults on every node exporter or kube-state-metrics setup. Create them, verify labels, and confirm source data exists first.

### 4.3. Do Not Break Join Keys

If CPU is recorded per namespace while HTTP traffic is per service, joining works only when the **namespace runs exactly one service** or CPU is already attributed per service. Syntactically matching queries do not guarantee matching populations or units.

Example when both recorded metrics group by `service`:

~~~promql
sum by (service) (
  service:cpu_usage:rate5m{namespace="checkout"}
)
/
on(service)
sum by (service) (
  service:http_requests:rate5m{namespace="checkout"}
)
~~~

Numerator is CPU seconds/second (cores); denominator is requests/second; quotient is CPU seconds/request if scopes align. Never call it latency or utilization %.

### 4.4. `match[]` Is Not an Authorization Boundary

Selectors in global config express **client requests**, not server-enforced access policies. If `/federate` is reachable over the network without authz, any caller can request different selectors. Multi-tenant data requires proxy/network/TLS/authz isolation, not a polite `match[]` line.

### 4.5. Cross-Service Federation Limitations

If an app needs monthly ad-hoc queries per pod/route or regional p99, federating a handful of recorded Gauges will not suffice. Nor will it restore the cluster Prometheus's local TSDB. It serves **selected current metrics** within cadence and resolution budgets, not full historical archiving.

## 5. How `remote_write` Differs from Federation in Data Flow and Time Coverage

### 5.1. Two Sample Paths

~~~text
Federation:
Leaf -> GET /federate scraped by Global on schedule
     -> selected current samples -> Global local TSDB

Remote write:
Leaf ingest -> local WAL -> per-destination reader/queue/shards
            -> HTTP push batches -> remote receiver/backend
~~~

Federation typically transfers one current sample per series per global scrape. `remote_write` processes the **ingestion sample stream** from WAL/queues without global polling.

### 5.2. Illustrative `remote_write` Config

~~~yaml
global:
  external_labels:
    cluster: "vn-a"
    replica: "prometheus-a"

remote_write:
  - name: "central"
    url: "https://metrics.example.net/api/v1/write"
    write_relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
    queue_config:
      capacity: 10000
      max_samples_per_send: 2000
      max_shards: 20
~~~

URLs, names, and limits are illustrative and must fit your receiver and security policies. **write_relabel_configs** ships only `production`, so staging data never reaches the remote backend from this sender. Never call the receiver a full mirror if configs intentionally filter metrics.

### 5.3. Remote Write Retains More Raw Samples, Yet Is Not a Backup

Remote write streams samples (floats, histograms, metadata per protocol), fitting long-term storage backends needing dense raw metrics. Still:

- Receivers can reject batches due to auth, quotas, or out-of-order errors.
- Queues can back up during network or receiver slowdowns.
- **The WAL horizon is finite**; tuning docs warn of sample loss during outages exceeding roughly **two hours**.
- Write relabeling drops series, and receivers have independent retention.
- Enabling `remote_write` today does not resend last month's compacted TSDB blocks.

Backends can offer strong durability and HA—properties of the backend, **not automatic guarantees of the `remote_write` protocol**.

### 5.4. Comparing Use Cases

| Goal | Federation | remote_write |
|---|---|---|
| Global needs only a few recorded KPIs | Usually good fit | Works, though needs a receiver |
| Long-term storage of nearly all raw samples | Unsuited under current-scrape design | Better fit with capable backend |
| Global runs PromQL/alerts on selected series | Yes | Only with a receiver/query engine |
| Sending data to multiple destinations | Global scrapes multiple sources | Sender configures multiple receiver queues |
| History already on disk before enabling | No automatic backfill | No automatic backfill |
| Restoring configs/WAL/TSDB blocks | No | No |
| Automatic scraper HA | No | No |

### 5.5. Both Can Be Used Together

A realistic architecture:

~~~text
Leaf:
  Scrapes raw metrics + evaluates rules
  Remote-writes data to long-term backend

Global:
  Federates a handful of service aggregates
  Queries local TSDB for overview dashboards

Long-term backend:
  Queries historical raw samples via its own query API
~~~

Identical metric names can differ in **timestamp cadence, labels/retention, and query source** between global and the long-term backend. Comparing figures requires matching time `T`, population, expression, and accounting for downsampling/deduplication.

### 5.6. No Blanket Performance Guarantee

Broad federation matchers force heavy source responses, high global ingestion, and RAM/network load. Filtered `remote_write` of a tiny subset may be lighter. Conversely, remote-writing most raw series drives WAL, queue, and receiver costs.

Optimize using measured **matched series, ingestion rate, payloads, scrape duration, queue lag, CPU/RAM, and backend capacity** rather than assuming one protocol is inherently cheaper.

## 6. `remote_read`: Query-Time Retrieval of Raw Backend History

### 6.1. Remote Read Fetches at Query Time

`remote_read` lets the **Prometheus query engine** pull raw samples/chunks from a backend matching selectors/time ranges and run PromQL on the querying Prometheus. It differs from federation scraping current values and from `remote_write` pushing on ingestion.

~~~mermaid
flowchart LR
  User["PromQL /api/v1/query"] --> E["Querying Prometheus"]
  E --> L["Local TSDB"]
  E -->|"Remote Read /api/v1/read"| R["Remote raw backend"]
  L --> E
  R --> E
  E --> Result["Vector / Matrix"]
~~~

### 6.2. Illustrative `remote_read` Config

~~~yaml
remote_read:
  - name: historical
    url: "https://metrics.example.net/api/v1/read"
    remote_timeout: 1m
    read_recent: false
    required_matchers:
      tenant: checkout
~~~

Verify backend protocol and config version support. **required_matchers** avoids remote calls when queries lack required equality matchers; it never replaces authentication, authorization, or tenant isolation.

### 6.3. Remote Read Does Not Build a Local TSDB Backup

`remote_read` **does not materialize remote raw samples into local TSDB** for directory backups; it fetches samples transiently along the query path. Queries depend on network stability, endpoint uptime, labels/retention, and query-engine memory. If the remote backend goes down, queries time out or return incomplete data.

For standalone local recovery, maintain explicit backup/restore procedures.

### 6.4. External Labels Have Special Rules

Prometheus Remote Read API docs note:

- Remote read servers may attach external labels to responses even when not stored in raw TSDB.
- Remote read callers send their own external labels as extra equality matchers and strip them from responses afterward.
- If caller and server external labels mismatch, queries return **empty** even though the backend holds the samples.

This config mismatch is often mistaken for a retention gap. Check labels on **both sides** before assuming data loss.

### 6.5. Remote Read Is Not the Backend's PromQL Query API

Many backends expose a **Prometheus-compatible `/api/v1/query(_range)`** for Grafana to query directly. That path is **Grafana → backend query engine**, distinct from **Prometheus → `/api/v1/read`**, which pulls raw samples for client-side PromQL evaluation.

For heavy queries, `remote_read` hits memory and network bottlenecks pulling raw samples back into Prometheus. Choose architectures matching workload and backend capabilities rather than treating `remote_read` as a distributed query engine.

### 6.6. When to Use `remote_read`?

- Backend already holds compatible raw history with API support.
- Local Prometheus queries must seamlessly span local and remote data per selector/time.
- Latency overhead, timeouts, label matching, and backend dependency are acceptable.
- Not confused with federation, archiving, or TSDB file restoration.

Need a few current KPIs: federation is often simpler. Need long-term archival of dense samples: `remote_write` + long-term backend fits better. Need local TSDB recovery: snapshot/backup.

## 7. Copying TSDBs and Snapshots Are Not Federation

### 7.1. What Does Local TSDB Store?

Prometheus stores samples across **head**, **WAL**, compacted blocks, indexes, and metadata. Each Prometheus owns its own local data directory; federation never copies these files from leaves to global.

~~~text
Local data directory
  <ULID-block>/chunks, index, meta.json, tombstones
  chunks_head/
  wal/
  wbl/              # if used by version
  snapshots/        # if snapshots created
~~~

Global ingests selected samples received via periodic **/federate** scrapes; it holds no byte-for-byte copy of leaf WALs or blocks.

### 7.2. TSDB Snapshots Are Recovery Points

Prometheus exposes a TSDB snapshot admin API that must be enabled carefully:

~~~text
--web.enable-admin-api
POST /api/v1/admin/tsdb/snapshot
~~~

Illustrative command in an **authorized lab**:

~~~bash
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
~~~

Snapshots land under `storage.tsdb.path/snapshots`. Option **skip_head=true** skips uncompacted in-memory head data. Always verify the latest restored sample timestamp rather than checking `status=success` alone.

A snapshot sitting on the same primary disk **is not an offsite backup** when a volume fails; copy snapshots to an independent failure domain with checksums/manifests, retention, security, and **restore drills** against a separate instance.

### 7.3. Never Hot-Copy a Live Ingesting TSDB Arbitrarily

While Prometheus rotates WALs and compacts blocks, copying raw files without a consistent snapshot risks corrupted or incomplete backups. Prometheus documentation recommends snapshots. Never mix leaf blocks/WALs into global's live data directory and call it replication.

For migrations/backfills, use supported tools/backends and verify timestamps, overlapping blocks, labels, and retention.

### 7.4. Snapshots Do Not Automatically Include Configs or Rules

| Artifact | Carried by Federation? | Protected by TSDB Snapshot? |
|---|---|---|
| Selected current samples | Yes | Within snapshot scope if already ingested |
| Leaf raw history | Incomplete | Yes, within snapshot scope |
| Local WAL/blocks | No | Restorable snapshot data |
| `prometheus.yml`, discovery configs | No | No |
| Alerting/recording rules | No | No |
| TLS/credentials | No | No |
| Alertmanager config/silences | No | No |
| Grafana dashboards/datasources | No | No |
| Manifests/PVC/networking | No | No |

Restoring an entire observability platform requires multiple backed-up artifacts and procedures, not TSDB snapshots alone.

### 7.5. Independent Retention Lifecycles

~~~text
Leaf local retention:      15 days
Global federation retention: 7 days
Remote backend retention: 365 days
Backup snapshot retention: 90 days
~~~

All four can hold simultaneously. Global keeps history from its own scrapes, lacking data prior to federation startup. Remote backends keep ingested samples. Snapshots capture state at snapshot time subject to head flags.

**Federation freshness**, **`remote_write` lag**, **backup RPO**, and **monitoring RTO** are four distinct concepts. A global sample fetched 30 seconds ago does not mean your TSDB backup has a 30-second RPO.

### 7.6. Leaf Crashes While Global Stays Up

Global keeps **only the selected samples it already ingested** until retention expires them; it does not take over scraping leaf exporters, nor does it hold leaf raw history or rules. Surviving leaf failures requires HA scrapers and redundant alerting. Restoring local TSDB requires offsite backups and tested restore procedures.

## 8. Labels, HA Replicas, and Double-Counting

### 8.1. Two Independent Clusters vs. Two HA Replicas

- **VN-A, VN-B:** two leaves scraping disjoint populations; global can sum them when source labels distinguish them cleanly.
- **HA A/B in the same cluster:** two Prometheus servers scraping **the exact same population** for redundancy. Summing both streams on global doubles traffic.

### 8.2. Double-Counting Example

~~~text
Replica A: {service="checkout",replica="a"} -> 100 req/s
Replica B: {service="checkout",replica="b"} -> 100 req/s
~~~

A global query:

~~~promql
sum by (service) (
  service:http_requests:rate5m{service="checkout"}
)
~~~

returns **200 req/s** when actual workload is **100 req/s**. **`sum without(replica)`** still sums both observations—it is not HA deduplication.

### 8.3. Label Purposes

| Label | Purpose |
|---|---|
| `cluster`/`source_cluster` | Distinguishes populations for aggregation |
| `replica` | Distinguishes HA duplicate streams of the same population |
| `environment`/`tenant` | Scopes data and isolation |
| `service`/`namespace` | Workload business grouping |
| `job`/`instance` | Target identity; requires appropriate `honor_labels` |

Never drop `replica` on both streams just to force identical labelsets: that triggers duplicate/out-of-order sample errors and ambiguous values. HA deduplication requires a query/backend dedup layer or verified active-source selection.

### 8.4. `honor_labels` and `source_cluster`

If global sets `source_cluster` on the scrape target while source series already carry a different `source_cluster`, **honor_labels: true** lets the source sample label win on collision.

Check three points: **raw `/federate` exposition**, **global target labels**, and **global ingested series**. Audit metric relabeling and external labels. Maintain one label contract with clear ownership to avoid uncontrolled multi-layer overrides.

### 8.5. No Cross-Source Transactional Snapshots

Leaf A and leaf B scrape and evaluate seconds apart, and global scrapes leaves on its own schedule. A global sum at `T` is not an atomic cross-database transaction; account for lookback, staleness, lagged data, and business windows.

### 8.6. Metric Dedup and Alert Dedup Are Separate Problems

Two HA Prometheus servers can send alerts to an Alertmanager HA cluster. Alertmanager deduplicates notifications by alert labels and grouping—entirely separate from metric HA deduplication in query/storage layers. External label `replica` can alter alert identity; configure `alert_relabel_configs` appropriately.

Alertmanager sending one notification **does not mean** federation dropped one of the two duplicate metric streams.

### 8.7. Never Create Uncontrolled Bidirectional Federation

~~~text
A scrapes selected metrics from B /federate
B scrapes selected metrics from A /federate
~~~

If either side matches metrics previously imported from the other, sample loops and exploding cardinality result. Enforce an **upward DAG/tree**, allowlist recording rules, and prevent federated metrics from looping back to sources.

### 8.8. Series Count Does Not Prove Complete History

~~~promql
count by (source_cluster, replica) (
  service:http_requests:rate5m
)
~~~

reports current series counts by label, not whether every historical sample reached global. Check source inventory, timestamps, scrape health, and gaps.

## 9. Cardinality, Cost, and Freshness of Federation

### 9.1. Estimating Incoming Global Samples

Suppose **10 leaf Prometheus servers**, each exposing **200 recorded series**, scraped by global **every 60s**:

~~~text
Global active series S ≈ 10 × 200 = 2,000
Samples/day ≈ 2,000 × 86,400/60 = 2,880,000
~~~

If each leaf exposed **50,000 raw series**:

~~~text
S ≈ 10 × 50,000 = 500,000
Samples/day ≈ 500,000 × 1,440 = 720,000,000
~~~

These are ideal sample-slot counts, not real disk bytes or RAM: histogram sample sizes, series churn, missed scrapes, and compression alter actual footprints. Still, it highlights why allowlisting recording rules keeps global vastly leaner than pulling every raw pod metric.

### 9.2. `/federate` Consumes Work on Both Source and Global

When global calls `GET /federate`, the source scans matched series and renders exposition payloads. Broad regex selectors spike source index, network, and CPU load while forcing global to parse and ingest large payloads.

~~~yaml
params:
  "match[]":
    - '{__name__="service:http_requests:rate5m"}'
    - '{__name__="service:http_requests_5xx:rate5m"}'
~~~

Allowlisting these two KPIs beats pulling all metric families and dropping unwanted ones on global. Global metric relabeling **never eliminates the cost of payloads already built and sent by the source**.

### 9.3. Scrape Limits and Timeouts

~~~yaml
scrape_configs:
  - job_name: federation-kpi
    metrics_path: /federate
    scrape_interval: 60s
    scrape_timeout: 15s
    honor_labels: true
    sample_limit: 20000
    body_size_limit: 20MB
    params:
      "match[]":
        - '{__name__="service:http_requests:rate5m"}'
    static_configs:
      - targets: ["leaf-a:9090"]
~~~

Limits above are illustrative; tune to your version and real volume. Exceeding a limit causes **the entire scrape to fail**, rather than accepting the first 20,000 samples.

### 9.4. Two Meanings of `up` on Global

~~~promql
up{job="federation-kpi",instance="leaf-a:9090"}
~~~

reflects **global scraping the leaf**. If federation also selects raw:

~~~promql
up{job="checkout",instance="checkout-1:9100"}
~~~

that series reflects **the leaf scraping the checkout exporter**. One `up=1` does not prove both tiers are healthy. Monitor both the federation endpoint and expected source target lists.

### 9.5. Useful Monitoring Metrics

~~~promql
scrape_duration_seconds{job="federation-kpi"}
~~~

~~~promql
scrape_samples_scraped{job="federation-kpi"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="federation-kpi"}
~~~

~~~promql
scrape_body_size_bytes{job="federation-kpi"}
~~~

Names and availability vary slightly by version. If scrape duration approaches timeout or sample counts jump unexpectedly after a rollout, inspect regex/`match[]` filters and cardinality before endlessly raising timeouts and limits.

### 9.6. Sample Freshness and Absence

~~~promql
time() - timestamp(
  service:http_requests:rate5m{source_cluster="vn-a"}
)
~~~

measures the age of the sample selected at evaluation `T`. Yet once a series goes stale or disappears, the expression returns **empty** rather than a huge age. For mandatory services:

~~~promql
absent(
  service:http_requests:rate5m{
    service="checkout",
    source_cluster="vn-a"
  }
)
~~~

Monitoring hundreds of services requires an expected inventory, not assuming present series represent everything.

### 9.7. Rescraping Raw Counters Sparsely Distorts Rates

If the leaf scrapes a raw Counter every 15s while global federates it every 5 minutes and evaluates **`rate(counter[5m])`**, the window lacks enough samples and misses resets and peaks.

Usually prefer:

~~~text
Leaf raw Counter 15s
  -> rate(raw_counter[5m]) per instance
  -> sum by(service) recording rule every 30s
  -> Global /federate selected recorded rate every 60s
  -> Global sum and weighted ratios across clusters
~~~

A recorded rate is a Gauge-like speed, not a Counter. Never apply `rate` a second time or sum raw rate samples like request counts without preserving units and time weights.

### 9.8. Histogram Quantiles Cannot Merge from Leaf p95s

~~~text
leaf A p95 = 0.2 s
leaf B p95 = 1.0 s
(0.2+1.0)/2 = 0.6 s
~~~

**0.6s is not the p95 across all requests.** With classic histograms sharing compatible bucket bounds, federate leaf-computed bucket rates (keeping `le`) and sum distributions before calling `histogram_quantile`:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
~~~

Native histograms require pipelines and versions supporting native sample types. Without HA deduplication, merging buckets also risks double-counting.

### 9.9. Recording Rule Trade-Offs

Leaf rules add rule-evaluation CPU and local series; global federation adds HTTP scraping, index/TSDB, and query load. Measure raw series, recorded output series, rule duration, scrape duration, global storage growth, and metric correctness before deciding.

Good optimization preserves tenant/cluster isolation labels and resolution needed for SLOs/alerts; never cut load by stripping critical business dimensions.

## 10. Runbook When Federation Returns Missing, Duplicate, or Slow Data

### 10.1. Symptom Table

| Symptom | Possible cause | First check |
|---|---|---|
| Global `up` for leaf = 0 | HTTP/TLS/auth/network/timeout/scrape limit | Global Targets and `lastError` |
| Leaf has metric, global doesn't | Bad `match[]`, missing rule, relabel drop | Source `/federate` response |
| `job` changed from `checkout` to `federation` | `honor_labels` false | `exported_job`/`exported_instance` |
| Missing `source_cluster` label | Target/source label collision | Exposition and target labels |
| Throughput doubled | Two HA replicas not deduplicated | `count by` replica/source |
| No data before federation enabled | No historical backfill | Timestamp when global job started |
| 30s spike missing | Global scrape interval too coarse | Compare source/global timestamps |
| Counter `rate` on global empty | Too few points in range window | Raw sample interval |
| `/federate` scrape times out | Too many matched series / overloaded source | Duration, samples/body size |
| Global scrape healthy, one KPI absent | Union selector, yet KPI didn't match | Test individual `match[]` |
| A series went stale | Leaf rule/scrape stopped outputting | `timestamp`, `absent`, source `up` |
| Native histogram missing | Incompatible scrape config/Protobuf | `scrape_native_histograms`, versions |
| Global p95 skewed | Averaged p95 or mismatched bucket schemas | Bucket rates and `le` labels |
| Remote backend has raw history, global doesn't | Different data paths and retentions | Datasource and ingest history |
| Leaf down silenced alerts | No HA rule evaluator | HA scraper/Alertmanager topology |

### 10.2. Step 1 — Record Immutable Context Across Tests

~~~text
Global Prometheus version + scrape job
Source Prometheus version / endpoint
Exact match[] selectors
honor_labels, honor_timestamps, source_cluster
Source metric name, labels, unit
Global time T, source time T, expected series
Scrape interval, rule interval, timeouts, limits
Grafana datasource / tenant / query type
~~~

Never compare a source query at an old `T` with a global query at `now` and blame bad data. Record timestamps, filters, backends, and cadence offsets clearly.

### 10.3. Step 2 — Inspect Global `/targets`

Open Global's Targets view and inspect **health**, last scrape, last error, and scrape duration. Query:

~~~promql
up{job="federation-kpi"}
~~~

If the target is down, debug HTTP/TLS/auth/proxy/timeout/limits. If UP, still inspect data for each **`match[]`**: the source may return HTTP 200 while matching zero expected series.

### 10.4. Step 3 — Call Source `/federate` with the Same Selector

~~~bash
curl -fsS -G 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}'
~~~

Verify metric name, labels, timestamp, value, and sample type. If empty, query the metric on the leaf via PromQL instant query near `T` and check rule evaluation health.

Never use a wildcard matcher across all series just to debug a single KPI.

### 10.5. Step 4 — Inspect All Label Layers

Compare three views:

1. Series from source exposition.
2. Discovered/static target labels on global.
3. Series ingested on global.

Watch for `honor_labels` issues, labels renamed to **`exported_job`**, `source_cluster` collisions, metric relabeling, or misapplied external labels. Never “fix” by summing without labels and merging tenants or replicas.

### 10.6. Step 5 — Compare Timestamps and Cardinality

~~~promql
timestamp(
  service:http_requests:rate5m{
    service="checkout",
    source_cluster="vn-a"
  }
)
~~~

Using **`time()-timestamp(...)`**, source rule cadence, and global scrape interval, check whether global samples lag behind source or went stale. If global lost the series, the age query goes empty; pair with expected inventory/absence alerts.

A metric recorded every 30s while global scrapes every 60s misses intermediate source points—this is **expected by design**, not an engine bug.

### 10.7. Step 6 — Pinpoint the First Failing Tier

~~~text
Exporter data
 -> Leaf scrape / raw TSDB
 -> Leaf recording rule
 -> Source /federate
 -> Global HTTP scrape
 -> Global TSDB labelsets/timestamps
 -> Global PromQL
 -> Grafana transformations / formatting
~~~

If the leaf rule lacks the metric, do not touch Grafana. If `/federate` works yet global lacks it, check scrape jobs, labels, and limits. If raw PromQL works yet Stat panels differ, check transformations and units.

### 10.8. Step 7 — Isolate HA Issues Separately

~~~promql
count by (service, source_cluster, replica) (
  service:http_requests:rate5m
)
~~~

Clarify: do two streams represent the same target workload or two distinct clusters? If HA replicas, enforce deduplication in the backend/query layer or clear single-source selection. Never assume aggregating away `replica` solves it.

### 10.9. Step 8 — Find the Bottleneck

For slow source `/federate`: matched series `S`, regexes, response body size, CPU, TSDB, and network/proxy. For failed global scrapes: timeouts, body/sample limits. For slow global queries: global head series, `query_range` steps, aggregation/grouping.

Raising limits endlessly risks exhausting RAM/CPU on both source and global, disrupting local alerts. Optimize selectors and recording rules before scaling resources safely.

### 10.10. Step 9 — Test One Change in a Lab or Clone

Example sequence:

1. Fix selector/metric name accuracy.
2. Enable `honor_labels` if source `job`/`instance` was overwritten.
3. Lock down `source_cluster`/`replica` conventions.
4. Keep numerator/denominator for weighted SLOs.
5. Shrink `match[]` cardinality if global needs KPIs only.
6. Adjust cadences considering spike resolution.
7. Establish separate HA/failover handling if needed.

After every change, compare **labelsets + sample timestamps + units + numeric values**. Never treat a smaller response as a success if a cluster or required service dropped out.

### 10.11. Step 10 — Document Incident Notes and Rollback

~~~text
INCIDENT:
  Missing/incorrect metric:
  Source and global identities:
  Exact match[] and scrape job:
  Source exposition:
  Global up, scrape duration, last error:
  Labels/timestamps before and after:
  Data gap or duplicate:
  Root cause:
  Corrective change:
  Verified business value:
  HA/backup/retention implications:
  Rollback path:
~~~

A solid postmortem separates **correctness of federated data**, **historical query capability**, and **local TSDB recovery capability**. Those are three independent checks.

## 11. Architectural Decision Scenarios

### 11.1. Need Total CPU/Requests Across Multiple Clusters

Choose federation of **recording rules** when you want near-current overview numbers, low series counts, and drill-down back to leaves. Verify `source_cluster` labels so populations never mix.

### 11.2. Need 365 Days of Raw Metrics

Choose `remote_write` to a backend with matching retention, durability, and query APIs. If local retains 15 days, 7-day global federation cannot serve as a long-term raw archive. Monitor WAL backlog, remote ingestion lag, and failure policies.

### 11.3. Need to Query Remote Raw History from One Prometheus

Evaluate `remote_read` if the backend supports it, measuring network, CPU, query limits, and external label matching. Alternatively, point Grafana directly at the remote backend's compatible query API—never confuse that with the `remote_read` protocol.

### 11.4. Need to Recover a Prometheus After Disk Loss

Take consistent TSDB snapshots, copy offsite, back up configs/rules, and run restore drills. Never point federation at a dead server expecting WALs/blocks to rebuild themselves.

### 11.5. Need Alerts to Continue When Leaf A Dies

Deploy **Leaf B as an independent HA scraper/rule evaluator** plus Alertmanager HA if required, with routing/query failover. Global federation still displays previously ingested history, yet cannot scrape A's exporters.

### 11.6. Global Must Catch a 20-Second Incident

A 60s global scrape interval will not reliably catch 20s spikes. Place alerts on the leaf or design suitable metrics, windows, and resolutions; never alter units or average values to mask lost resolution.

### 11.7. Two HA Replicas Emit Identical Data

Never sum all labelsets into total throughput. Use an HA dedup/replica label policy and clarify where deduplication happens. Never use `sum without(replica)` in place of deduplication.

### 11.8. Need Region-Wide p95

Never average leaf p95s. Preserve distributions (classic histogram buckets with `le` or compatible native histograms), aggregate properly before `histogram_quantile`, and enforce shared bucket schemas.

### 11.9. Need Minute-Exact Data for Billing Reports

Federation across independent scrape timestamps can drop points or leave gaps; validate business requirements for completeness, dedup, time alignment, Counter resets, and raw/recorded sources. Never promise per-request billing accuracy from 60s global snapshots without verification.

### 11.10. Need Per-Tenant Data Isolation

Client-side `match[]` is not server-side authz. Enforce network, TLS, auth, and tenant isolation rather than exposing `/federate` broadly across environments. Remote backends likewise need independent authz and tenant controls.

## 12. Hands-On Lab: Two Leaves and One Global Prometheus

### 12.1. Goal, Prerequisites, and Safety

This lab has two modes:

- **Manual calculation from hypothetical numbers:** requires no running Prometheus.
- **Authorized lab:** deploy one global Prometheus scraping two test leaves with small metrics/recording rules and zero impact on production.

Never enable the TSDB admin API or delete/mount production data to run a lab. Never open `/federate` publicly or run selectors sweeping millions of raw series on production sources.

### 12.2. Hypothetical Topology

~~~text
Applications:
  checkout-vn-a: targets scraped by Leaf A
  checkout-vn-b: targets scraped by Leaf B

Leaf A:
  URL: http://leaf-a:9090
  local raw scrape: 15s
  recording rules: every 30s
  source_cluster at global: vn-a

Leaf B:
  URL: http://leaf-b:9090
  local raw scrape: 15s
  recording rules: every 30s
  source_cluster at global: vn-b

Global:
  URL: http://global:9090
  /federate leaf scrape: every 60s
  selected names:
    service:http_requests:rate5m
    service:http_requests_5xx:rate5m
~~~

If exact DNS/ports are absent in your lab, adapt to your permitted environment and log the actual config. These are simulated figures, not a live topology.

### 12.3. Exercise A — Computing Numerator and Denominator

Suppose after each leaf recording evaluation:

| Cluster | Total requests/s | 5xx requests/s | Ratio |
|---|---:|---:|---:|
| VN-A | 100 | 1 | 1% |
| VN-B | 10 | 1 | 10% |

Accurate global error ratio:

~~~text
All errors/s   = 1+1 = 2
All requests/s = 100+10 = 110
Error ratio    = 2/110 = 0.0181818... = 1.82%
~~~

**Answer:** never pick **5.5%** (the simple mean of both ratios) because traffic is unequal. When one cluster is missing, the ratio still evaluates yet **the population is incomplete**; alert on missing sources rather than calling the result region-wide.

### 12.4. Exercise B — What Does Source `/federate` Return?

Call an authorized source:

~~~bash
curl -fsS -G 'http://leaf-a:9090/federate' \
  --data-urlencode 'match[]={__name__="service:http_requests:rate5m"}' \
  --data-urlencode 'match[]={__name__="service:http_requests_5xx:rate5m"}'
~~~

Check metric names, sample values, timestamps, and labels. Matching the wrong recording metric name returns an HTTP 200 response with zero series—not TSDB corruption.

### 12.5. Exercise C — Verifying Labels

After global scrapes, compare labelsets:

~~~text
Source leaf sample:
  service="checkout", environment="production"

Global expected:
  service="checkout", environment="production",
  source_cluster="vn-a"
~~~

If global shows **job="federation-aggregates"** while the source metric carried **job="checkout"**, check `honor_labels` and whether the source actually carried `job`. Do not add `job` to a recorded metric already reduced via `sum by(service)` if the source lacked it.

### 12.6. Exercise D — Calculating Sample Density

Suppose:

~~~text
Leaf rule every 30s:    2 points/minute/series
Global scrape every 60s: 1 selected point/minute/series
~~~

A global series does not hold both leaf points per minute. If a 20s spike appears in only one leaf evaluation and subsides, global can miss it if scrape times don't overlap. **Takeaway:** never rely on a 60s global metric to catch every 20s spike.

### 12.7. Exercise E — Comparing Local and Global at `T`

Query source:

~~~promql
service:http_requests:rate5m{service="checkout"}
~~~

Query global:

~~~promql
service:http_requests:rate5m{
  service="checkout",source_cluster="vn-a"
}
~~~

Inspect **`timestamp()`** to confirm whether you are comparing the exact same sample or adjacent samples. With `honor_timestamps: true` and an already-scraped recent sample, timestamps match; before global's next scrape, global looks older.

Never compare a dashboard at `now` with a source from 5 minutes ago and claim federation returned wrong numbers.

### 12.8. Exercise F — Intentionally Disabling `honor_labels` in a Lab Clone

In a **lab-only** copy, set:

~~~yaml
honor_labels: false
~~~

and select a source metric carrying `job`/`instance`. Observe collisions moving source labels to `exported_job`/`exported_instance` while global's target `job`/`instance` take over.

Restore **`honor_labels: true`** and explain the impact on PromQL grouping. If your recorded metric lacks `job`/`instance` because of `sum by(service)`, test with a source metric that **actually has colliding labels** rather than concluding the option had no effect.

### 12.9. Exercise G — Two Replicas Monitoring the Same Workload

Suppose Leaf A and HA Leaf A2 both scrape VN-A and emit the same recorded throughput:

~~~text
A  => source_cluster="vn-a", replica="a" -> 100 req/s
A2 => source_cluster="vn-a", replica="b" -> 100 req/s
~~~

If global sums both un-deduplicated streams, VN-A reports 200 req/s instead of 100. **Task:** explain why dropping `replica` via `sum without(replica)` still sums 100+100, and propose backend deduplication or single-source selection.

### 12.10. Exercise H — Distinguishing Three History Sources

Suppose:

~~~text
Leaf local retention:     30 days
Global federation started: today
Global retention:          7 days
Remote backend retention: 365 days
~~~

**Answer:** global does not magically contain the 30 days prior to today despite leaf TSDB history; the remote backend retains only what was actually ingested (assuming `remote_write` ran cleanly beforehand). Restoring local TSDB still requires dedicated snapshots/backups.

### 12.11. Exercise I — Using Snapshots When Disk Fails

If Leaf A loses its disk while global holds 7 days of aggregated samples:

- You can query the aggregated history already ingested by global.
- You cannot recover dropped raw pod/instance samples from global.
- You cannot restore `prometheus.yml`/rules/Alertmanager from federation.
- You need offsite snapshot backups plus config/rule backups to rebuild A.
- HA scraper B, if present, can keep collecting while A recovers.

**Never call global a full standby replica of Leaf A.**

### 12.12. Exercise J — Choosing `remote_read` for the Right Requirement

If an analytics Prometheus needs raw samples from a remote backend over 90 days, **`remote_read`** fits when endpoint/version support exists; verify labels, memory/network, and query timeouts. If Grafana points straight to the backend's query API, direct querying is another option.

Federated selected samples do not backfill 90 days and cannot replace `remote_read`/long-term query paths here.

### 12.13. Exercise K — Native Histograms

If a leaf stores native histograms yet global `/federate` misses native samples, check:

- Prometheus versions on both sides.
- `scrape_native_histograms: true` on global's federation scrape job.
- Protobuf scrape/exposition compatibility.
- Sample types, mixed families, and raw source values.
- Query functions/histogram aggregations with matching semantics.

Never convert a histogram into a float mean/p95 and claim distribution fidelity was preserved.

### 12.14. Exercise L — Detecting Missing Source KPIs

On Global:

~~~promql
up{job="federation-aggregates"}
~~~

can stay 1 because HTTP scraping of the leaf works, even while checkout's recorded metric vanished due to a leaf rule failure. Add absence checks for expected services and inspect leaf rule evaluation failures. **Healthy HTTP never proves selected metrics exist.**

### 12.15. Lab Report Template

~~~text
LAB / INCIDENT:
  Source Prometheus / Global Prometheus:
  Exact match[] selectors:
  Leaf rule interval / Global scrape interval:
  Source metric / labels / sample timestamp:
  Global metric / labels / sample timestamp:
  Source and global scrape health:
  Expected numerator/denominator:
  Aggregated output:
  Data gap / HA duplicate check:
  Remote archive requirement:
  TSDB restore requirement:
  Conclusion:
~~~

You complete the lab once you distinguish **selected current data** from **raw historical samples**, and clearly state when to use federation, `remote_write`, `remote_read`, or snapshots without conflating them.

## 13. Knowledge-Check Exercises with Answers

### 13.1. Exercise 1 — Defining Federation

**Question:** Global Prometheus scrapes Leaf A's `/federate`. Is it running `remote_write` or `remote_read`?

**Answer:** **Neither.** It is a pull scrape via `/federate`, pulling selected instant series into global's local TSDB. `remote_write` pushes from WAL/queues; `remote_read` fetches raw samples at query time.

### 13.2. Exercise 2 — Is `match[]` Mandatory?

**Question:** Is calling `/federate` without `match[]` valid for exporting “all metrics”?

**Answer:** No. Documentation requires at least one **`match[]`** instant-vector selector. Do not call the endpoint unparameterized expecting a full dump.

### 13.3. Exercise 3 — Multiple Selectors: AND or OR?

**Question:** `/federate` receives `match[]=up{job="checkout"}` and `match[]={__name__="service:http_requests:rate5m"}`. Does it pull only series matching both?

**Answer:** No. Multiple **`match[]`** parameters form the **union** of selected series, not the intersection.

### 13.4. Exercise 4 — PromQL Expressions Inside `match[]`

**Question:** Can `sum(rate(http_requests_total[5m]))` be used directly as `match[]`?

**Answer:** No, because `match[]` requires an **instant-vector selector**, not a computation expression. Create a leaf recording rule, then select the rule's metric name.

### 13.5. Exercise 5 — 30 Days of Local History

**Question:** Leaf has 30 days of TSDB; global enables federation today. Does global immediately hold 30 days of history?

**Answer:** No. Global stores only samples it scrapes and ingests once the job starts. `/federate` does not replay raw historical samples.

### 13.6. Exercise 6 — `honor_labels=false`

**Question:** Source metric has `job="checkout"`, `instance="api-a:9100"`. Global scrapes leaf with `job="federation"`, `instance="leaf-a:9090"`, `honor_labels: false`. What happens?

**Answer:** Colliding source labels move to **`exported_job`/`exported_instance`**, while global's scrape target labels take over `job`/`instance`. Set `honor_labels: true` to preserve source identity in federation.

### 13.7. Exercise 7 — `honor_timestamps`

**Question:** Leaf sample at 12:00:00; global scrapes at 12:00:40. With `honor_timestamps: true` and source emitting timestamps, which timestamp does global record?

**Answer:** It preserves **12:00:00** from the source. With `false`, it stamps global's scrape time. Inspect actual sample timestamps and config to verify.

### 13.8. Exercise 8 — Sparse Federation Scrapes

**Question:** Leaf scrapes the app every 15s; global scrapes `/federate` every 60s. Does global receive four raw samples/minute/series?

**Answer:** No. Each `/federate` call selects the current sample under instant-vector semantics rather than streaming intermediate 15s points between global scrapes.

### 13.9. Exercise 9 — Weighted Error Ratio

**Question:** VN-A 100 req/s with 1 error/s; VN-B 10 req/s with 1 error/s. Combined error ratio?

**Answer:** **2/110 ≈ 1.82%**, not `avg(1%, 10%) = 5.5%`. Federate numerator and denominator so global computes a weighted ratio.

### 13.10. Exercise 10 — Metric Already Dropped `instance`

**Question:** Leaf recording rule `sum by(service)` drops `instance`, and global later wants to drill down to `instance` using the federated metric. Possible?

**Answer:** No. Dropped labels cannot be reconstructed. Query raw data on the leaf or a backend storing raw metrics.

### 13.11. Exercise 11 — Cross-Leaf p95

**Question:** Leaf A p95=0.2s, Leaf B p95=1s. Is regional p95 guaranteed to be 0.6s?

**Answer:** No. The quantile of a merged distribution is not the mean of quantiles. Merge bucket rates or compatible histogram samples first, then run `histogram_quantile`.

### 13.12. Exercise 12 — Global Missing Native Histograms

**Question:** Source has native histograms, yet global `/federate` doesn't receive them. What to check?

**Answer:** Both server versions, **`scrape_native_histograms: true`** on the global federation job, Protobuf scraping, and response sample types. Never assume non-Prometheus clients parse mixed families properly.

### 13.13. Exercise 13 — `remote_write` vs. Federation

**Question:** Who initiates the connection: global scraping leaf, or leaf pushing to receiver?

**Answer:** Federation is **pulled by global** via `/federate`. `remote_write` is **pushed by the sender** from WAL/queues. Both differ in filtering and time coverage.

### 13.14. Exercise 14 — Does `remote_read` Store a Local TSDB?

**Question:** Querying Prometheus uses `remote_read` against backend R. Does it keep a local copy of TSDB files to restore after disk failure?

**Answer:** No. `remote_read` fetches raw samples/chunks transiently for query execution, not automatic backups or materialization.

### 13.15. Exercise 15 — Remote Query API vs. `remote_read`

**Question:** Grafana sends `query_range` straight to backend R's Prometheus-compatible API. Is that the `remote_read` protocol?

**Answer:** No. Grafana calls the backend's **Query API**, whereas `remote_read` is a Prometheus query engine reading raw samples via `/api/v1/read`.

### 13.16. Exercise 16 — `remote_write` History Before Enabling

**Question:** You enable `remote_write` today; the local leaf holds 30 days of compacted blocks. Does the receiver automatically get those 30 days?

**Answer:** No. Remote write does not re-export prior compacted blocks. Backfill/import requires separate tooling if supported by the backend.

### 13.17. Exercise 17 — WAL Horizon and Backups

**Question:** Remote receiver goes down for 6 hours; leaf local retention is 15 days. Will the `remote_write` WAL definitely replay all 6 hours upon recovery?

**Answer:** No. Remote-write tuning docs note sample-loss risk for outages exceeding roughly two hours. Long local retention does not make the WAL an infinite queue; monitor for data gaps.

### 13.18. Exercise 18 — Snapshot on the Same Disk

**Question:** Server A calls the snapshot API cleanly, leaving the snapshot on A's own volume, which later suffers total disk failure. Is the backup safe?

**Answer:** No. Copy offsite with integrity checks, retention, and restore drills in a separate failure domain. Global federation does not replace this step.

### 13.19. Exercise 19 — `skip_head`

**Question:** Snapshot uses `skip_head=true`. Can the newest samples be missing?

**Answer:** Yes. Uncompacted in-memory head data may be omitted. Check the newest sample timestamp after restore against your RPO.

### 13.20. Exercise 20 — HA Double-Counting

**Question:** Two HA Prometheus servers A/B both scrape 100 req/s. Global federates both and sums the rate. What value appears?

**Answer:** Roughly **200 req/s** if both streams are ingested without deduplication. `sum without(replica)` still sums both; HA dedup or single-source selection is required.

### 13.21. Exercise 21 — Alert Deduplication

**Question:** Alertmanager sends only one notification from two HA Prometheus servers. Are global metrics definitely deduplicated?

**Answer:** No. Alertmanager deduplicates alerts by alert labels, completely separate from metric sample deduplication in queries/backends.

### 13.22. Exercise 22 — Conflicting Labels

**Question:** Global static target sets `source_cluster=vn-a`, yet the source metric carries `source_cluster=unknown`, with `honor_labels=true`. Which value wins?

**Answer:** **`unknown`** from the source metric takes precedence on collision. Align label contracts and verify both source exposition and global labels.

### 13.23. Exercise 23 — Cost of Selected Metrics

**Question:** 10 leaves, 200 recorded series/leaf, global scrapes every 60s. Approximate samples/day?

**Answer:** `10 × 200 × (86,400/60)` = **2,880,000 samples/day** assuming no gaps or label collisions. This is sample count, not disk bytes.

### 13.24. Exercise 24 — Cost of Raw Metrics

**Question:** 10 leaves, 50,000 raw series/leaf, global scrapes every minute. Samples/day?

**Answer:** `10 × 50,000 × 1,440` = **720,000,000 samples/day** in an ideal model. Narrow `match[]` if only KPIs are needed; check cardinality and source load.

### 13.25. Exercise 25 — Two Meanings of `up`

**Question:** Global's `up` for the federation target is 1, while raw `up` for checkout is 0. Contradiction?

**Answer:** No. Global successfully scrapes the leaf Prometheus, while the leaf fails to scrape the checkout exporter. Two `up` metrics monitor two distinct hops.

### 13.26. Exercise 26 — Empty Freshness Query

**Question:** `time()-timestamp(service_metric)` returns empty; can you conclude age = 0s and healthy?

**Answer:** No. The series may be stale or absent. Inspect source scrapes/rules, expected inventory, and use `absent()` for mandatory series.

### 13.27. Exercise 27 — Federation Loops

**Question:** A federates every metric from B, and B federates every metric from A. Risk?

**Answer:** Data loops, mutated labels, duplicated ingestion, and exploding cardinality/CPU. Enforce a one-way tree/DAG and metric allowlists.

### 13.28. Exercise 28 — Choosing the Combined Solution

**Question:** Need a global dashboard of 100 KPIs, a 365-day raw archive, and local TSDB recovery for server A. Is federation alone enough?

**Answer:** No. Combine **federation for selected KPIs**, **`remote_write` to a durable 365d backend**, and **TSDB snapshots/offsite backups + configs/rules + restore drills**. HA scrapers and query failover must also be designed if availability requires them.

### 13.29. Pass Criteria

Learners succeed when they can articulate:

- Federation pulls selected current series; it does not copy raw history.
- `remote_write` pushes samples, `remote_read` fetches raw query data, and snapshots are restore artifacts.
- `match[]` parameters are unioned selectors, not PromQL expressions.
- `honor_labels`/`honor_timestamps` govern labels and timing on global.
- HA metrics and alerts require deduplication at separate layers.
- Weighted SLO ratios, histogram p95s, and Counter resets must not be mis-aggregated.
- RPO/RTO, retention, and sample freshness must be verified independently.

## 14. Acceptance Checklist and References

### 14.1. Choosing the Right Mechanism

- [ ] Clarified the business question: selected KPIs, long-term raw history, querying a historical backend, or restoring local TSDB?
- [ ] Distinguished federation (**pull**), `remote_write` (**push**), `remote_read` (**query-time raw fetch**), and snapshot (**backup artifact**)?
- [ ] Understood federation does not backfill history prior to scraping?
- [ ] Avoided calling `remote_write` a full TSDB backup or `remote_read` local TSDB replication?
- [ ] If HA scraping/alerting is required, designed independent replicas, Alertmanager HA, and query failover separately?
- [ ] If RPO/RTO apply, specified which data and capabilities must recover?

### 14.2. Source `/federate` and Scrape Job Checks

- [ ] Source Prometheus `/federate` endpoints reachable over permitted channels?
- [ ] `match[]` always includes at least one valid selector?
- [ ] Every selector is an instant-vector selector, never a PromQL calculation?
- [ ] Multiple `match[]` parameters understood as a **union** of selected series?
- [ ] Avoided broad regexes that leak data or spike payloads/CPU?
- [ ] Leaf recording rules use accurate metric names and labels?
- [ ] Global sets `metrics_path: /federate` and `honor_labels: true` where source labels must stay intact?
- [ ] Verified `honor_timestamps` and actual sample timestamps?
- [ ] Verified native histogram/Protobuf compatibility before federating native samples?
- [ ] Scrape interval, timeout, `body_size_limit`, and `sample_limit` sized to workload?
- [ ] Source HTTP auth/TLS and network isolation block unauthorized metric reads?
- [ ] Distinguished global federation target `up` from leaf exporter `up`?

### 14.3. Label, Recording Rule, and Correctness Checks

- [ ] `cluster`/`source_cluster`, `tenant`/`environment`/`service` follow clear contracts?
- [ ] `honor_labels` does not mask unintended collisions with source labels?
- [ ] `job`/`instance` not unexpectedly rewritten to `exported_job`/`exported_instance`?
- [ ] Leaf recording rules compute `rate` on Counters **before `sum`** with accurate reset handling?
- [ ] Never called `rate` again on a recorded-rate Gauge?
- [ ] Global SLOs federate numerator and denominator instead of averaging ratios?
- [ ] Regional quantiles preserve histogram distributions / `le` buckets properly?
- [ ] Explicitly documented dimensions dropped by aggregation?
- [ ] Data gaps and missing services caught via expected inventory / `absent` checks?
- [ ] Compared source vs. global labels, timestamps, sample values, and units at aligned times?
- [ ] No federation loops A→B→A feeding data back to sources?

### 14.4. HA and Double-Counting Risks

- [ ] Distinguished independent clusters from HA replicas scraping identical targets?
- [ ] When federating two HA replicas, tested and verified deduplication/failover design?
- [ ] Never used `sum without(replica)` as HA deduplication?
- [ ] Never blindly dropped `replica` causing duplicate/out-of-order ingestion?
- [ ] Checked query/backend metric deduplication separately from Alertmanager alert deduplication?
- [ ] When Leaf A dies, Leaf B continues scraping, querying, and alerting independently?
- [ ] Global/Grafana can still query via failover source if required?
- [ ] Monitored dead federation sources even after series turn stale?

### 14.5. History, Durability, and DR

- [ ] Documented leaf, global, remote backend, and backup repository retentions separately?
- [ ] Never assumed leaf history was copied simply because global queries show a KPI?
- [ ] Implemented snapshot/backup mechanisms wherever local TSDB recovery is required?
- [ ] Copied snapshots offsite with integrity checks, never leaving them on the same volume only?
- [ ] Understood `skip_head` impact on snapshot coverage?
- [ ] Backed up `prometheus.yml`, rule files, discovery configs, secrets, and Alertmanager/Grafana configs separately?
- [ ] Executed restore drills into clean data directories and measured real RPO/RTO?
- [ ] If long-term raw history is needed, tested `remote_write`/backend throughput, lag, retention, and loss scenarios?
- [ ] If using `remote_read`, verified remote label matching and query memory/network/timeouts?
- [ ] Never confused backup RPO with federation or `remote_write` sample lag?

### 14.6. Recurring Operational Checklist

- [ ] Source rule evaluations free of missed or failed runs?
- [ ] Global scrape success/latency and sample counts monitored?
- [ ] Global TSDB active series, disk, and resource growth within budget?
- [ ] Alerts fire if a selected KPI vanishes even while the federation target stays `up`?
- [ ] Global `match[]` and leaf recording rule configs version-controlled?
- [ ] New clusters adopt proper `source_cluster`/`replica` labels without mixing tenants?
- [ ] Regression tests cover weighted error ratios and p95 distributions?
- [ ] Incident/failover drills run in authorized environments?
- [ ] Rollback procedures and owners documented for every endpoint, rule, and store?
- [ ] Production configs never altered merely for unapproved lab tests?

### 14.7. Quick Selection Table

| Goal | Suitable tool/pattern | Do NOT promise |
|---|---|---|
| Region-wide dashboard of a few KPIs | Hierarchical federation of recording rules | Full raw history |
| Service needing cluster resource metrics | Scoped cross-service federation | All cluster metrics |
| Multi-month retention of dense raw samples | `remote_write` + durable backend | Zero sample loss across every outage |
| Querying remote raw history from local Prometheus | `remote_read` if backend supports it | Creates local backup files |
| Grafana querying a remote backend directly | Prometheus-compatible query API | Is the `remote_read` protocol |
| Restoring local TSDB after disk loss | Snapshot + offsite backup + restore drill | Snapshot includes configs/rules automatically |
| Keeping alerts alive when a leaf fails | HA scrapers/rule evaluators + Alertmanager | Federation provides HA automatically |
| Avoiding double-counted replicas | Verified HA dedup/failover | `sum without(replica)` deduplicates |
| Region-wide error ratio SLO | Federate summed error/total rates, then divide | Mean of ratios is valid |
| Region-wide p95 latency | Merge histogram distributions before quantile | Averaging leaf p95s is valid |
| Ad-hoc querying of all raw pod metrics | Query leaves or capable long-term backend | Federating a few KPIs suffices |
| Prolonged remote receiver outage | Gap monitoring and backfill procedure if supported | Infinite WAL retries |

### 14.8. Design and Acceptance Report Template

~~~text
Module: OBSERVABILITY_METRICS_PROMETHEUS
Architecture:
  Leaf instances / failure domains:
  Global Prometheus:
  Remote backend (if any):
  Backup repository (if any):
  Alertmanager / Grafana query routes:

Business semantics:
  KPIs and units:
  Raw source metrics:
  Leaf recording rules:
  Required dimensions:
  Expected clusters/tenants:

Federation:
  Source /federate URLs:
  match[] selectors:
  honor_labels / honor_timestamps:
  Global scrape interval / timeout / limits:
  Expected series and sample cadence:
  HA replica dedup policy:

Other data paths:
  remote_write receivers / retention / lag:
  remote_read backend and matchers:
  TSDB snapshots / RPO / RTO:
  Config/rules backup:

Verification:
  Source and global labels/values/timestamps:
  Missing metrics and gaps:
  Double count checks:
  Histogram/weighted ratio checks:
  Target up and scrape-duration:
  Restore drill, if required:
  Rollback and reviewers:
~~~

Never mark an architecture **PASS** if evidence is missing for any mandatory item; record **NOT VERIFIED** or **CONDITIONAL** with remaining prerequisites.

### 14.9. Official Prometheus Documentation

1. [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical/cross-service federation, `match[]`, `honor_labels`, and native histograms.
2. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `honor_labels`, `honor_timestamps`, `metrics_path`, `params`, `remote_write`, and `remote_read`.
3. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): head/WAL/blocks, snapshots, retention, and remote protocols.
4. [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): raw sample/chunk retrieval, `external_labels`, and non-stable API status.
5. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shards, retry/backpressure, and sample-loss risk across long outages.
6. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, TSDB snapshot admin endpoint, and query/status APIs.
7. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recording rule definitions and group evaluation.
8. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, lookback, timestamps, staleness.
9. [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `on`/`ignoring`, and vector matching.
10. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `timestamp`, `histogram_quantile`, and Counter semantics.
11. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): rule evaluation and alert behavior.
12. [Prometheus — Alertmanager High Availability](https://prometheus.io/docs/alerting/latest/high_availability/): HA notification/dedup vs. metric dedup.
13. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): histogram sample model and compatibility.
14. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): sample push direction and protocol.
15. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): newer format, metadata/histograms, and interoperability.
16. [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): scrape + `remote_write` without full local query/rule features.
17. [Prometheus — Federation and monitoring design overview](https://prometheus.io/docs/introduction/overview/): independent server scrape/TSDB/rules architecture.
18. [Prometheus — Prometheus command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): flags such as admin API and remote-write receiver.

### 14.10. Related Grafana Documentation

19. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): PromQL querying via data sources and separating local vs. remote sources.
20. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Range/Instant/Both, query inspector, and macros.
21. [Grafana — Panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): inspecting actual queries, data frames, and timestamps.

**Version note:** Recent Prometheus releases support native histograms over Federation given proper scrape config and Protobuf negotiation; mixed sample types can still challenge external clients. The Remote Read API is not yet marked stable, and Remote Write 2.0 support depends on sender/receiver versions. Before deploying, verify docs and behavior for the **exact source, global, and backend versions** you run.

**Conclusion:** **Federation** is the mechanism where a **Prometheus pulls selected current series from another Prometheus via `/federate`**, typically for hierarchical or cross-service aggregated views. **`remote_write`** pushes sample streams to a backend, **`remote_read`** fetches raw samples at query time, and **TSDB snapshots/backups** create recoverable database checkpoints. None of the first three data paths replicates local TSDBs byte-for-byte or creates HA scraping/alerting automatically. A sound architecture proves **accurate labels, accurate values, accurate timestamps, and zero double counting**, alongside **independent retention, backups, and failover** tailored to operational needs.
