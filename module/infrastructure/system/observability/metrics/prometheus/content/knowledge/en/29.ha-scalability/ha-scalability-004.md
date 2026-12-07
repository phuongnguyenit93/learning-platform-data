# Deduplicating at the Query Layer or on a Supported Ingestion Backend

## 1. The HA Problem: Both Sources Are Right, Yet Total Requests Double

A production cluster runs two independent Prometheus instances for higher availability:

- Prometheus A and B scrape the same targets with the same configuration, such as `checkout:8080`.
- Both record `http_requests_total`, `up`, and `http_request_duration_seconds_bucket` into separate TSDBs.
- Grafana needs a single unified view if either Prometheus restarts or fails.
- Data may be read through a **query layer** such as Thanos Querier, or pushed by both Prometheus instances to a **remote-write receiver** such as Grafana Mimir.

Suppose both Prometheus instances observe the `checkout` service at an actual traffic rate of 1,000 requests/s. An HA-unaware aggregate query can calculate **2,000 requests/s**, because both replicas represent the exact same target set.

How do you keep two redundant monitoring sources while avoiding double counting?

There are two primary options:

1. **Query-time deduplication:** store/read data from multiple replicas, then have the query layer recognize the replica label and merge logically duplicate series before evaluating PromQL aggregations.
2. **Ingestion-time deduplication:** a remote-write receiver with an HA tracker elects one leader replica whose samples are accepted, discarding samples from the remaining replica; when the leader stops sending, it fails over to the other replica.

**The two mechanisms operate at different stages and require different labels and configurations; not every Prometheus setup or backend includes this capability automatically.**

This lesson belongs to the **HA and Scalability** chapter, directly covering **"Deduplicating at the Query Layer or on a Supported Ingestion Backend"** in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Content connects scraping, TSDB, PromQL, labels, recording/alerting rules, remote write, Grafana, and cardinality/performance concerns.

### Learning Objectives

After this lesson, learners will be able to:

- Explain how HA replicas differ from sharding and from internal backend replication.
- Recognize why a `sum` across two replicas can double-count.
- Design two external labels: one **shared cluster/HA group** label and one **distinct replica** label.
- Explain query-time dedup in **Thanos Querier**, `--query.replica-label`, `dedup` options, and the `penalty`/`chain` algorithms.
- Explain ingestion-time dedup in **Grafana Mimir HA tracker** (or a similarly capable receiver), leader election, and failover.
- Understand why Mimir defaults to `cluster` and `__replica__`, whereas Thanos can use `replica` per configuration.
- Distinguish HTTP `202 Accepted` when Mimir rejects a non-elected HA replica from true ingest errors.
- State the implications for storage cost, bandwidth, query CPU, continuity, RPO, and `rate` accuracy.
- Run an isolated lab with two Prometheus instances and Thanos Querier; compare `dedup=false`/`dedup=true`.
- Avoid wrong deduplication patterns such as `sum without(replica)`, dividing results by two, or using `max` instead of a backend HA tracker.
- Diagnose double-counted metrics, missing series, leader switches, label mismatches, mixed remote-write requests, out-of-order samples, and Grafana datasources lacking dedup.
- Select an architecture and deployment/verification checklist tailored to a real system.

## 2. "Duplication" Has Multiple Meanings; Only Some Are HA Duplicates

A Prometheus time series is identified by **metric name and label set**. Samples belonging to the series carry timestamps and values.

Example with two replicas:

```text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  cluster="prod-east",
  replica="a"
} 120000

http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  cluster="prod-east",
  replica="b"
} 120006
```

At the **Prometheus data model** level, these are **two distinct series** because `replica` differs. At the business level, they describe the same target/application, merely scraped by two redundant Prometheus instances.

### 2.1. Four Types of "Duplicates"

| Scenario | Suitable for HA Dedup? | Reason |
| --- | --- | --- |
| Two Prometheus instances scrape the same target and scope, differing in replica label | **Yes, if backend/query layer supports it** | Two redundant sources for the same logical signal |
| Two checkout instances serving distinct traffic | **No** | Two independent workloads; rates must be summed |
| Same counter sample resent via remote-write retries | Backend must handle idempotency/duplicate timestamps | Not necessarily related to HA replicas |
| Mimir stores one sample across multiple ingesters due to replication factor | **Not source HA dedup** | Internal replication for backend durability |

### 2.2. HA Is Not Sharding

**HA replication:** A and B scrape identical target sets; either can substitute when its partner fails.

**Sharding:** A scrapes targets 1–1000, B scrapes targets 1001–2000; data across shards differs, so **a shard must never be dropped like a replica**.

If HA dedup mistakenly configures two shards as one replica group, you will **lose real metrics**.

### 2.3. HA Does Not Mean Samples from A and B Are Identical

Two Prometheus instances normally scrape a few seconds apart and can face timeouts, jitter, restarts, WAL differences, or differing staleness markers. Do not expect byte-for-byte identical timestamps/values:

```text
A: t=10:00:00 v=100; t=10:00:15 v=120; t=10:00:30 v=142
B: t=10:00:04 v=104; t=10:00:19 v=126; t=10:00:34 v=147
```

Proper HA dedup recognizes that **two streams represent one logical signal**, rather than merely deleting samples sharing identical timestamps.

### 2.4. Dedup Must Follow Scope

An HA pair shares a logical signal only when business attributes match: `tenant`, `cluster`, `environment`, `job`, `instance`, `service`, and real metric labels. Only the `replica` label may distinguish two copies of **the same group**.

Two different clusters sharing `instance="api:8080"` must never be merged into one series merely because they share an instance name.

## 3. Why Running Two Prometheus Instances Alone Does Not Yield an Accurate Dashboard

```mermaid
flowchart TD
    E["Exporter checkout"] -->|"scrape"| PA["Prometheus A<br/>replica=a"]
    E -->|"scrape"| PB["Prometheus B<br/>replica=b"]
    PA --> Q["Query layer / backend"]
    PB --> Q
    Q --> G["Grafana"]
```

Putting both sources into the query path can expose both series to charts. If Grafana or PromQL sums them without knowing they are HA replicas, totals are wrong.

### 3.1. `up` Example

On a query layer without dedup:

```text
up{job="checkout",instance="checkout:8080",cluster="prod-east",replica="a"} 1
up{job="checkout",instance="checkout:8080",cluster="prod-east",replica="b"} 1
```

Query:

```promql
sum(
  up{job="checkout",cluster="prod-east"}
)
```

returns **2**, even though the goal is counting **one logical target that is up**.

Once the query layer recognizes `replica` and merges properly, only one logical series reaches PromQL evaluation, so `sum` returns **1**.

### 3.2. More Severe with Counters

Suppose each replica measures `rate(http_requests_total[5m]) ≈ 1000 requests/s` for the same checkout traffic. Without dedup:

```promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
```

can yield roughly **2000 requests/s**.

A clean-looking dashboard showing wrong numbers can mislead load assessments, SLO error budgets, autoscaling, and capacity planning.

### 3.3. Why Is `sum without(replica)` Not HA Dedup?

```promql
sum without(replica) (
  up{cluster="prod-east",job="checkout"}
)
```

`sum` **still adds both values 1 + 1 = 2**. It only removes `replica` from the grouping key rather than "picking one of the two."

Similarly:

```promql
sum without(replica) (
  rate(http_requests_total[5m])
)
```

still double-counts traffic whenever both A and B scrape.

### 3.4. Why Not Divide the Result by 2?

```promql
sum(rate(http_requests_total[5m])) / 2
```

This only happens to look right when exactly two replicas are running, no samples are missing, and both have identical scrape scope. If one replica goes down, you have 1,000 requests/s and dividing by 2 yields 500. With three replicas or label mismatch, division is even worse.

**Never hardcode a replica divisor to fix double counting.**

### 3.5. Why Is `max without(replica)` Only a Very Narrow Trick?

```promql
max without(replica) (
  up{job="checkout"}
)
```

with an instant 0/1 gauge `up` can yield 1 if either replica sees the target up. However:

- It picks the largest value rather than reconstructing a continuous time series.
- For counters, one replica may read higher due to scrape timing; taking max is not equivalent to merging samples.
- For histogram quantiles, taking max is not valid distribution aggregation.
- When a replica has stale, missing, or offset-cadence samples, per-timestamp selection can introduce discontinuities.
- Alerting semantics of `up` "at least one replica sees up" differ from `up` "target genuinely up from a deduplicated HA view."

Use PromQL operators for their intended semantics; **never call them a general-purpose HA dedup mechanism**.

## 4. Comparing Both Deduplication Locations

```mermaid
flowchart TD
    T["Application/exporter"] --> A["Prometheus A"]
    T --> B["Prometheus B"]
    A -->|"StoreAPI / objects / blocks"| Q["Thanos Querier"]
    B -->|"StoreAPI / objects / blocks"| Q
    Q -->|"Merge HA series at query time"| G["Grafana"]
    A -->|"remote_write"| M["Mimir Distributor + HA tracker"]
    B -->|"remote_write"| M
    M -->|"Elect one replica;<br/>drop other before storage"| S["Mimir Ingester/Storage"]
    S --> QM["Mimir Query API / Grafana"]
```

| Criterion | Query-Time (e.g., Thanos Querier) | Ingestion-Time (e.g., Mimir HA Tracker) |
| --- | --- | --- |
| When is one logical signal chosen? | When users/rulers execute queries | When receiver accepts remote-write requests |
| Can data from both A and B be stored? | **Yes**, separate sources usually retain both | **Usually only the elected replica** is ingested |
| How HA is identified | Replica label configured on query layer | Cluster + replica labels understood by receiver HA tracker |
| Primary goal | Mask duplicates and patch gaps on read | Avoid ingesting/storing duplicates from HA pair |
| Downstream storage cost | Can approach 2x if storing both raw copies | Reduces duplicate samples/series ingested |
| Outbound network from Prometheus | Depends on topology; both sources still hold data | Both senders still transmit requests/traffic to receiver |
| When leader/source fails | Query can read remaining replica data | HA tracker switches elected replica after timeout |
| Querying history of both | Often still possible | Non-elected samples were dropped and cannot be recovered from Mimir |
| Query-side config | Replica label, dedup enable/algorithm | Backend queries normally see series with replica label already stripped |
| Failover completeness | Depends on sample gaps/algorithm/StoreAPI availability | May incur a gap during election timeout |
| Built into core Prometheus | Does not automatically merge two remote sources | No Mimir HA tracker in Prometheus core |
| Use case | Thanos Querier/HA-aware query layer | Mimir/Cortex/receivers with explicit HA dedup |

**Decision point:** Never assume having multiple replicas remote-writing to one endpoint causes the backend to deduplicate by default. Check **the specific backend's** documentation and configuration.

## 5. Source Labeling Convention: Shared Cluster, Distinct Replica

Two external labels must be distinguished:

- **HA cluster ID:** identical across Prometheus replicas scraping the same target set.
- **Replica ID:** distinct across Prometheus replicas in the same HA cluster.

Convention example for Thanos Querier:

```yaml
# prometheus-a.yml — relevant config snippet
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east
    replica: "a"
```

```yaml
# prometheus-b.yml — relevant config snippet
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east
    replica: "b"
```

Sharing `cluster=prod-east` places both series into the same logical group once `replica` is stripped. Distinct `replica` labels let storage/query windows tell the two sources apart.

### 5.1. Mimir's Convention Uses Different Defaults

Grafana Mimir HA tracker currently defaults to:

- Cluster label name: `cluster`.
- Replica label name: `__replica__`.

Therefore, a default Mimir-compatible pair looks like:

```yaml
# Prometheus A sending to Mimir
global:
  external_labels:
    cluster: team-checkout-prod
    __replica__: "a"
```

```yaml
# Prometheus B sending to Mimir
global:
  external_labels:
    cluster: team-checkout-prod
    __replica__: "b"
```

Mimir allows overriding label names per tenant via `ha_cluster_label` and `ha_replica_label`; use `replica` instead of `__replica__` **only if the backend is configured to match**.

Do not blindly switch to `__replica__` for Thanos if Thanos Querier is configured with `--query.replica-label=replica`; label names must match end-to-end.

### 5.2. External Labels Do Not Overwrite Existing Labels

If raw series already carry `cluster="staging"`, while `global.external_labels.cluster="prod-east"`, Prometheus **keeps the existing `cluster` label** when sending externally. It does not rewrite it to `prod-east`.

Consequence: a single remote-write request can contain series with inconsistent `cluster` labels, causing Mimir HA tracker to behave unexpectedly if it relies on the first series's labels in the request.

Best practice is inspecting instrumentation/target relabeling and normalizing labels before relying on HA dedup.

### 5.3. Replica Labels Must Be Stable Yet Distinct

Never use:

- The same `replica=a` on both A and B.
- A shared load-balancer service hostname as replica ID.
- A dynamic timestamp/UUID regenerated on every startup.
- An exporter-emitted value changing per request.
- An overly broad label like `environment=production` as the sole HA group ID.

Two replicas sharing a replica label value may be treated by the backend as **the same source**, breaking HA election/dedup. Dynamic replica labels cause churn, generating new time-series identities and inflating cardinality.

### 5.4. Distinguishing Multiple HA Groups

```text
cluster=prod-east,  replica=a
cluster=prod-east,  replica=b

cluster=prod-west,  replica=a
cluster=prod-west,  replica=b
```

Groups `prod-east` and `prod-west` **must not merge with each other**, even though both use replicas a/b. In multi-tenant systems, HA group identity is normally scoped per tenant; never mix data/labels across tenants.

### 5.5. The Replica Label May Not Exist in Local TSDB

`global.external_labels` apply when Prometheus communicates externally and are not automatically written to every series in local TSDB. Querying:

```promql
up{replica="a"}
```

on local Prometheus A can return empty if `replica` is purely an external label. Yet Thanos Sidecar/`remote_write` will see that label on the outbound path.

## 6. Deduplicating at the Query Layer: The Thanos Querier Model

Thanos Querier receives data from multiple StoreAPI endpoints, such as:

- Thanos Sidecars for Prometheus A/B.
- Store Gateways reading object storage.
- Thanos Receive instances.
- Another Querier.
- Thanos Ruler exposing a compatible StoreAPI.

Querier knows which labels represent **replica identity**. When dedup is enabled, two series differing only by those replica labels are **merged into one logical time series** along the query path.

```mermaid
flowchart LR
    EA["Exporter"] --> PA["Prometheus A<br/>cluster=prod-east,replica=a"]
    EA --> PB["Prometheus B<br/>cluster=prod-east,replica=b"]
    PA --> SA["Thanos Sidecar A<br/>StoreAPI"]
    PB --> SB["Thanos Sidecar B<br/>StoreAPI"]
    SA --> Q["Thanos Querier<br/>--query.replica-label=replica"]
    SB --> Q
    Q -->|"dedup=true"| G["Grafana /api/v1/query"]
```

### 6.1. Command Example

```bash
thanos query \
  --http-address="127.0.0.1:19092" \
  --grpc-address="127.0.0.1:19103" \
  --query.replica-label="replica" \
  --endpoint="127.0.0.1:19101" \
  --endpoint="127.0.0.1:19102"
```

This is an **illustrative lab command**; StoreAPI endpoints 19101/19102 must already be running. In production, secure network/gRPC/HTTP TLS/auth per your design.

### 6.2. Two Ways to Compare Dedup Queries

Without dedup:

```bash
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="ha-demo"}' \
  --data-urlencode 'dedup=false'
```

With dedup:

```bash
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="ha-demo"}' \
  --data-urlencode 'dedup=true'
```

Thanos docs note `dedup` is enabled by default, **yet its effectiveness depends on properly configured replica labels**. If `--query.replica-label` is forgotten, do not assume dedup works merely because `dedup=true` was sent.

### 6.3. Ideal Output

```text
dedup=false:
  up{cluster="prod-east",replica="a",job="ha-demo",instance="checkout:8080"} 1
  up{cluster="prod-east",replica="b",job="ha-demo",instance="checkout:8080"} 1

dedup=true:
  up{cluster="prod-east",job="ha-demo",instance="checkout:8080"} 1
```

After dedup, the series no longer carries the `replica` label so users do not have to handle `a` and `b` separately. `sum by(cluster)(up{job="ha-demo"})` can now return the accurate count of logical targets.

### 6.4. Not Every Pair Differing Only by Replica Should Merge

If two sources hold different data due to broken sharding, differing `scrape_configs`, differing rules, label collisions, or wrong multi-cluster scopes, the query layer can mask real discrepancies. The "differs only by replica label" check is a structural rule; **it does not prove both sources truly monitor the same object**.

### 6.5. Think Through Metric Identity Before and After Merge

Before dedup:

```text
{cluster="prod-east",service="checkout",replica="a",...}
{cluster="prod-east",service="checkout",replica="b",...}
```

After dropping the replica label for grouping:

```text
{cluster="prod-east",service="checkout",...}
```

If `cluster` were also removed from query labels by misconfiguration, `prod-east` could merge with `prod-west`. **Configure only the exact replica label as allowed to vary**, never arbitrarily dropping workload-distinguishing labels.

## 7. Thanos Algorithms: `penalty` vs. `chain`, Not Generic "Pick Fastest"

Current Thanos Querier documentation describes two dedup algorithms for overlapping series.

| Algorithm | Idea | When Appropriate |
| --- | --- | --- |
| `penalty` (default) | Prefer one replica for a period; avoid overly frequent switching, applying a penalty window when patching gaps | **HA Prometheus replicas** scraping the same targets with offset timestamps |
| `chain` | Merges points 1:1 without penalty; useful when sources receive identical data | Certain receiver-replication deployments; **HA group dedup is unsupported** per docs |

### 7.1. Why `penalty`?

HA Prometheus A and B scrape a few seconds apart. If the query merger constantly alternates between samples from A and B, counter series can exhibit odd small steps or apparent resets from timing differences. The `penalty` algorithm limits constant "flapping" between sources, switching only when appropriate to fill a gap.

This **does not guarantee zero gaps ever**: when a replica stops, the penalty window, availability, and scrape timing still govern which points are returned.

### 7.2. Why Doesn't `chain` Replace `penalty` for HA?

`chain` merges closely aligned points with no penalty. Thanos docs explicitly state **deduplication of HA groups is not supported by chain algorithm**. It suits certain replicated receiver cases with matching sample identities/timestamps, not as a default for fixing HA pairs.

### 7.3. Related Parameters

```bash
# Explicitly select the default penalty algorithm.
thanos query \
  --query.replica-label="replica" \
  --deduplication.func="penalty" \
  --endpoint="127.0.0.1:19101" \
  --endpoint="127.0.0.1:19102"
```

Listen addresses must be added when running multiple Thanos services, as shown in the full lab later. Do not treat this abbreviated snippet as a production manifest.

### 7.4. Partial Responses Are Separate from Dedup

Thanos Querier implements **partial response** when a StoreAPI fails to return data. If configured to allow partial responses, queries can return results with a warning while omitting a source.

An `up=1` result or lower RPS after failover may stem from:

- A missing backend store/source.
- Partial response allowing store errors to be ignored.
- Dedup disabled or misconfigured replica labels.
- Gaps in the selected source.
- Querying only one replica.

**Enabling dedup does not turn a partial response into complete data.** Monitor StoreAPI availability and query warnings.

## 8. Should Query Dedup Happen Before or After `rate` and `sum`?

In an HA-aware query system like Thanos Querier, dedup runs at the storage/queryable layer to supply logical series to the PromQL engine. That differs from PromQL computing rates per replica first and merely stripping `replica` via `sum`.

### 8.1. Desired Evaluation Order

```text
Raw HA replica series A/B
          |
          v
Dedupe at query layer by replica label
          |
          v
One logical counter series
          |
          v
rate(...[5m]) per logical series
          |
          v
sum by(service)(...)
```

### 8.2. Do Not Simulate Dedup with `max(rate(...))`

```promql
max without(replica) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

This picks **the maximum rate** across replicas, which might suffice on one specific assumed dashboard, yet **is not equivalent to sample-level HA merging**: if a replica is missing or has a reset/gap, `max` introduces bias; if two series belong to different workloads due to label collision, it is even riskier.

### 8.3. Histograms and Percentiles

If both replicas scrape a service's histogram buckets, summing bucket rates across both replicas prior to dedup doubles counts/sums. `histogram_quantile` might coincidentally produce a similar percentile when every bucket scales uniformly, yet that **does not prove the query is right**; timing differences, partial failures, or service mixes break accuracy.

The right approach is handling replicas at the query/receiver layer first, then aggregating histogram buckets by `le`, `service`, and scope labels.

## 9. Deduplicating at the Receiver: Grafana Mimir HA Tracker

In the ingestion-time dedup model, Prometheus A and B both scrape and send `remote_write`. The receiver **identifies the HA pair** via cluster/replica labels, elects one accepted replica per HA group, and drops samples from the other replica.

```mermaid
flowchart LR
    E["Exporter checkout"] --> A["Prometheus A<br/>cluster=team-checkout,__replica__=a"]
    E --> B["Prometheus B<br/>cluster=team-checkout,__replica__=b"]
    A -->|"remote_write"| D["Mimir Distributor<br/>HA tracker"]
    B -->|"remote_write"| D
    D -->|"Accept elected replica"| I["Mimir Ingester/Storage"]
    D -->|"Drop standby samples"| X["Dedup event / 202"]
    I --> Q["Mimir Query API"]
    Q --> G["Grafana"]
```

Mimir defaults to `cluster` to identify the HA Prometheus group within a tenant and `__replica__` to distinguish replicas. The elected replica might be A; as long as A keeps sending per election policy, B continues sending, yet B's data does not need to be stored.

### 9.1. What Labels Do Accepted Data Carry?

Mimir **strips the replica label on ingest** and **retains the cluster label**. Thus, stored series typically look like:

```text
up{cluster="team-checkout-prod",job="checkout",instance="checkout:8080"} 1
```

without `__replica__="a"` or `"b"`. This keeps **series identity stable** when the elected source changes. Do not treat the absence of `__replica__` in query results as a bug.

### 9.2. Prometheus A/B Need No Scrape Leader

A and B still scrape independently, write separate local TSDBs, and send samples from separate WALs. Election by the **receiver** only means one source is accepted for storage; the receiver does not stop scraping on the standby source.

### 9.3. Important Differences

- Downstream ingest/storage cost drops because only one source is stored.
- **Both senders still transmit HTTP `remote_write`**, so network egress and sender CPU do not automatically halve.
- Dropped standby samples **cannot be queried retroactively from Mimir** if the elected source later develops a gap.
- Switching the elected replica incurs a delay during which samples may be missing.
- The HA tracker must be enabled explicitly, rather than just adding labels and expecting the backend to guess HA pairs.

## 10. Example: Two Prometheus Instances Sending to One Mimir Tenant

Common scrape targets section (same logical target set):

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets: ["checkout.internal:8080"]
```

The target is a placeholder; real service discovery and relabeling are needed to guarantee **A/B scrape the same scope**, not two differing target sets.

### 10.1. Source A

```yaml
global:
  external_labels:
    cluster: team-checkout-prod
    __replica__: "a"

remote_write:
  - name: metrics-mimir
    url: "https://mimir-write.example.net/api/v1/push"
    authorization:
      credentials_file: "/etc/prometheus/secrets/mimir-write-token"
```

### 10.2. Source B

```yaml
global:
  external_labels:
    cluster: team-checkout-prod
    __replica__: "b"

remote_write:
  - name: metrics-mimir
    url: "https://mimir-write.example.net/api/v1/push"
    authorization:
      credentials_file: "/etc/prometheus/secrets/mimir-write-token"
```

**Note:** URLs are illustrative; ingest paths are published by your provider/gateway. Authentication may require tenant headers or other identity mechanisms. The `cluster` label is metadata/HA-group identity, **not a credential or tenant authorization**.

### 10.3. Do Not Mix `replica` and `__replica__` Arbitrarily

If Thanos Querier is configured with `--query.replica-label=replica`, sources must use `replica` or update the flag. If Mimir HA tracker uses default `__replica__`, sources must send `__replica__` or configure `ha_replica_label` on the backend. **Label names are a contract between source and dedup system.**

### 10.4. External Labels and Local TSDB

`global.external_labels` add labels only when Prometheus communicates externally and the series lacks that key; they do not automatically appear in local TSDB `/api/v1/query`. Therefore, an empty local `up{__replica__="a"}` query does not prove remote-write requests lack the label.

## 11. Enabling the HA Tracker on Mimir 3.x

Configuration excerpt per current Mimir docs:

```yaml
# Mimir YAML snippet, NOT a complete deployment file.
limits:
  accept_ha_samples: true

distributor:
  ha_tracker:
    enable_ha_tracker: true
    kvstore:
      store: memberlist
```

This must be combined with proper Mimir deployment, tenants, authentication, memberlist/KV, ingesters, and object storage. From Mimir 3.0 onward, docs recommend/default to memberlist for the HA tracker; **Cortex and older Mimir versions may use another KV backend**.

### 11.1. Corresponding Flags/Options

```text
-distributor.ha-tracker.enable=true
-distributor.ha-tracker.cluster=cluster
-distributor.ha-tracker.replica=__replica__
```

Mimir also allows per-tenant label overrides:

```yaml
limits:
  accept_ha_samples: true
  ha_cluster_label: cluster
  ha_replica_label: __replica__
```

Do not paste two separate `limits` blocks into real YAML expecting them to merge automatically. These are **separate explanatory snippets**; integrate them into one valid configuration structure when deploying.

### 11.2. Pre-Production Checklist

1. Finalize HA group identity with the owners of the Prometheus pairs.
2. Ensure A/B share the same cluster ID and have distinct replica IDs.
3. Confirm real metrics **have no conflicting cluster/replica labels**.
4. Enable the tracker for the right tenants.
5. Verify KV coordination health and elected replica.
6. Push a canary through both senders.
7. Query remotely to verify one logical series without the replica label.
8. Run a controlled failover test and measure sample gaps.
9. Monitor ingest rejection reasons, not solely HTTP 2xx.

## 12. HTTP 202 Accepted: Not Necessarily an Error

Per Mimir docs, when a batch from a **non-elected** replica is discarded, the distributor may return:

```text
HTTP 202 Accepted
replicas did not match, rejecting sample: replica=b, elected=a
```

This indicates HA dedup is working; the sender receives a 2xx response and does not necessarily retry. Samples from B **are not stored**, per policy.

| HTTP Code | Possible Meaning | Handling |
| --- | --- | --- |
| 200/2xx from elected source | Backend accepted payload | Query canary and verify ingest health |
| 202 non-elected replica | Properly deduplicated per elected state | Do not alert as an error just because it is not 200 |
| 400 too many HA clusters | `max-clusters` quota or label churn | Check group naming and quotas |
| 400 invalid/out-of-order | Other sample/label/protocol error | Inspect receiver logs and source identity |
| 401/403 | Authentication/tenant authorization | Check secrets, tokens, scopes |
| 429 | Rate limit | Check quotas, retry/backoff |
| 5xx | Receiver/ingester/gateway failure | Check backend health |

**HTTP 202 does not prove the standby's data was saved.** Query the canary from the elected replica; a 202 response specifically states the standby was discarded.

### 12.1. What If the Whole Pipeline Returns 2xx Yet Queries Have No Data?

You may be seeing 202s from standby while the true elected source lacks samples or is being filtered. Alternatively, the tenant/datasource may be wrong, remote-write WAL may lag, receiver indexing may lag, or metrics may be dropped by `write_relabel_configs`. Diagnose using **elected status + sample rate + actual remote query**.

## 13. Failover of the Elected Replica

Illustrative timeline:

| UTC | A (elected) | B (standby) | Mimir |
| --- | --- | --- | --- |
| 10:00:00 | sending | sending | Accepts A |
| 10:00:15 | sending | sending | Accepts A |
| 10:00:20 | A stops sending | B still sending | B not yet elected |
| 10:00:35 | offline | sending | Waiting for failover conditions |
| 10:00:50 | offline | sending | May elect B after timeout |
| 10:01:05 | offline | sending | B accepted |

Timestamps are **examples**, not measurements. Per Mimir docs, `ha_tracker_failover_timeout` defaults to roughly **30 seconds** since last seeing the elected replica; actual timing depends on timestamps, KV updates, and scrape/send cadence.

### 13.1. One Scrape May Be Lost During Switchover

With a 15s scrape interval and defaults, Mimir docs estimate roughly one scrape is typically missed during failover. Thus, docs recommend a `rate` window of at least **4 × scrape interval**, e.g., `rate(metric[1m])` for 15s scrapes.

This is a **practical guideline, not a guarantee against sample loss**. Long network outages, queue lag, or data skew can widen the gap.

### 13.2. Elected Replica Status Does Not Always Match Pod Status

Pod A may still be running and scraping exporters fine while its remote write is backed up or disconnected. From Mimir's perspective, A stopped sending, so B can be elected. The HA tracker evaluates **data arriving at the receiver**, not merely Pod `up`/liveness.

### 13.3. A Recovering Leader Does Not Necessarily Reclaim Election Immediately

When A returns, Mimir may keep B elected until B stops sending/times out or election conditions trigger. This intentionally reduces flapping; never hardcode an assumption that "A is always primary."

### 13.4. Non-Elected Samples Are Not Backfilled Automatically

If standby B held samples while A was dead before Mimir elected B, those samples were dropped per policy. They may still exist in **local TSDB B** within retention, yet are not automatically recovered into Mimir from requests that received 202/dropped. Complete reconstruction requires a separate backfill workflow controlling duplicates/out-of-order timestamps.

## 14. Cases Where the HA Tracker Fails to Deduplicate Properly

### 14.1. Missing Either Label

Mimir by default accepts samples **lacking both cluster and replica labels** without deduplicating them. Thus, if `__replica__` is missing or raw source labels conflict, the backend can store two logical streams instead of picking one.

### 14.2. Two Senders Sharing the Same Replica Identity

Both A and B using `__replica__="a"` prevents the receiver from telling sources apart. Both senders may be accepted under one identity, causing conflicting samples. Fix the labels rather than tuning `max_shards` or failover timeout.

### 14.3. Two Shards Posing as HA Replicas

If A scrapes east targets and B scrapes west targets, yet both receive `cluster="same-HA-group"`, Mimir can **drop all data from one real shard**. Eligibility for an HA group requires **logically overlapping scrape scope**, not just sharing a team name.

### 14.4. `write_relabel_configs` Stripping the HA Label

```yaml
# WRONG configuration when the receiver needs __replica__:
remote_write:
  - url: "https://mimir-write.example.net/api/v1/push"
    write_relabel_configs:
      - action: labeldrop
        regex: "__replica__"
```

`write_relabel_configs` runs **after external labels**, so it can delete the exact label just added. Avoid applying `labeldrop` to "reduce cardinality" without assessing loss of HA identity.

### 14.5. A Single Request Mixing HA Groups

Mimir docs note the default HA tracker optimizes by inspecting **only the first series's cluster/replica labels in a remote-write request**, applying that decision to the entire batch. This assumes all series in a batch share the same HA identity.

If a metrics proxy/federation setup mixes multiple groups in one request:

```text
series[0]: up{cluster="east",__replica__="a"}
series[1]: up{cluster="west",__replica__="b"}
series[2]: up{job="standalone"}
```

the HA decision for `series[0]` may misapply to `series[1]`/`series[2]`. This is not hypothetical; Mimir docs specifically warn against non-standard federation/proxies.

### 14.6. Per-Series HA Dedup Is Experimental

In applicable versions, Mimir offers:

```text
-distributor.ha-tracker.per-sample-dedupe
```

or per tenant:

```yaml
limits:
  ha_tracker_per_sample_dedupe: true
```

Each series undergoes individual HA inspection, useful when requests mix labels. This is **experimental**; verify version, performance, and policy before deployment. Standardizing labels/request scopes upstream remains preferable.

### 14.7. Too Many HA Clusters

Dynamic `cluster` values using Pod UID/restarts force Mimir to track many HA groups, potentially exceeding quota and returning `400 err-mimir-tenant-too-many-ha-clusters`. Use stable HA group IDs per deployment/target set and adjust quotas only when genuinely warranted.

## 15. Election State Requires KV Coordination

A Mimir deployment with multiple distributors must agree on the elected replica. If each distributor elected a different one, both A and B could get stored simultaneously, breaking single-logical-series semantics.

The KV tracker provides election/heartbeat state per tenant+cluster:

- Currently elected replica.
- Timestamp of most recent data from the elected replica.
- Metadata needed to fail over upon timeout.
- Coordination across multiple distributors/scaling events.

### 15.1. Do Not Use In-Memory Local KV in Multi-Node Production

An `inmemory` backend helps with lab testing, but does not replace real coordination. Use the KV backend recommended for your specific version, monitoring quorum/partitions/latency.

### 15.2. Cortex Differs Slightly from Mimir

Cortex also features a **distributor HA tracker** with cluster/replica labels, yet Cortex architecture docs describe Consul/etcd KV and warn that memberlist is unsupported in that branch. Mimir 3.x docs recommend memberlist.

Never copy a Mimir config blindly onto an unverified Cortex binary.

## 16. Backend Replication Is Not Source HA Dedup

A Mimir system can store each accepted sample on multiple ingesters via a replication factor. That is **internal durability replication**, not storing both streams from a Prometheus HA pair.

| Layer | Multiple Copies Of What? | Handled By |
| --- | --- | --- |
| Prometheus A/B | Two scrapes of the same logical target | HA dedup at query/receiver |
| Mimir ingesters | Multiple copies of one accepted sample | Mimir replication/quorum |
| Object storage regions | Multiple copies of blocks/objects | Backup/DR/storage policy |
| Grafana query services | Multiple stateless query endpoints | Load balancing/HA without creating double metrics |

Setting `replication_factor=3` does not enable the HA tracker. Enabling the HA tracker does not replace backend replication/durability.

## 17. Thanos Receive and Thanos Query Are Not Mimir HA Tracker

Thanos Receive ingests remote-write traffic, routes/shards, and can replicate samples per design. Thanos Querier performs **query-time** replica dedup. Do not assume every receiver elects one HA Prometheus source like Mimir.

Comparing the topologies:

```text
Prometheus HA A --> Sidecar A --> Thanos Query
Prometheus HA B --> Sidecar B --> Thanos Query

or

Prometheus remote_write --> Thanos Receive --> StoreAPI --> Thanos Query
```

With Thanos Querier, `--query.replica-label` is essential. With Mimir, `distributor.ha_tracker` elects replicas. Thanos `chain` targets other overlapping sample cases and **does not support HA group dedup** per Thanos docs.

Never manually merge blocks from two Prometheus replicas into one TSDB directory to "avoid duplicates": overlapping ranges and compaction semantics can corrupt data.

## 18. Storage, Network, and Query Costs

Suppose 250,000 active series are scraped every 15 seconds by **each** replica.

\[
250\,000/15 \approx 16\,667\ \text{samples/s/replica}
\]

Two HA replicas generate roughly:

\[
2\times 16\,667\approx 33\,334\ \text{samples/s}
\]

One replica produces approximately:

\[
16\,667\times86\,400 \approx 1.44\ \text{billion samples/day}
\]

| Component | Query-Time Storing Both A/B | Ingest-Time Accepting One Source |
| --- | --- | --- |
| Local scrape CPU/TSDB | Both Prometheus still scrape | Both still scrape |
| Outbound `remote_write` | Architecture-dependent; if both send, ~2x | Both A and B still send ~2x |
| Long-term stored samples | Can approach 2x | Near 1x, discarding standby |
| Query compute | Overhead to read/merge replica samples | No need to merge two stored copies |
| Patching historical gaps from B | Possible if B's samples remain | Cannot recover discarded B samples |
| Operations | StoreAPI/dedup/partial results | KV/election/tenant/timeouts |

Numbers are **sample-count estimates**, not storage billing bytes. Compression, native histograms, indexes, WAL, ingester replication, retention, and pricing vary.

### 18.1. Saving Samples Does Not Mean Saving 50% of Cost

Backends have compute/storage/quota across multiple dimensions; Mimir still processes inbound traffic from both instances. Therefore, never claim "halving the bill" prior to real measurement.

### 18.2. Query-Time Costs More Storage Yet Retains More Historical Data

When A loses scrapes over a window, B's data can remain available for Thanos Query to patch gaps. Conversely, if Mimir dropped B before detecting A's failure, that window from B no longer exists in the backend.

### 18.3. Dedup Does Not Guarantee Exact Fidelity

Both models can face gaps, timestamp skew, counter jumps, or partial responses. Choose based on data completeness, cost, failover window, and query SLO targets.

## 19. Recording Rules and Alertmanager Are Separate Layers

### 19.1. Both Prometheus Instances Can Evaluate the Same Rule

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(service) (
            rate(http_requests_total[5m])
          )
```

A and B generate recording series independently in their local TSDBs. Query/ingest HA dedup can collapse them into one logical metric, **yet** if rule expressions or evaluation timings diverge, dedup cannot fix inconsistent semantics.

### 19.2. Grafana, Thanos Ruler, and SLO Alert Queries Need the Right Datasource

If Grafana points to a non-deduplicating endpoint, RPS may double. If Thanos Ruler queries Thanos Querier with dedup disabled, alert thresholds can also be skewed. Verify query targets across dashboards as well as global recording/alerting rules.

### 19.3. Alertmanager Notification Dedup Is Not Metric Dedup

Alertmanager deduplicates/groups **alerts** from multiple Prometheus instances to avoid duplicate notifications. It does not alter TSDB metrics for Grafana/Thanos/Mimir.

`alert_relabel_configs` can strip the replica label on alerts so HA alerts share label sets, yet doing so **does not** fix double-counted `sum(rate(...))` in the query path.

### 19.4. Three Data Paths with Replica Labels

| Data Path | Role of Replica Label | Where Does Dedup Happen? |
| --- | --- | --- |
| Thanos metrics | Distinguishes stored streams | Thanos Querier |
| Mimir `remote_write` metrics | Election from HA pair | Mimir Distributor |
| Alert notifications | May need replica stripped on alert labels | Alertmanager/grouping |
| Local Prometheus TSDB | External replica label usually absent on raw samples | No automatic HA dedup |

## 20. Query-Time Dedup Lab: Two Prometheus Instances and Thanos Querier on Loopback

The lab goal is **visually confirming** that two independent Prometheus instances hold two copies of the same logical metric, while a Thanos Querier configured with a replica label returns **one logical series** when `dedup=true`.

Commands below are meant for learners on a **Linux/WSL lab machine with Prometheus, `promtool`, Thanos, and `curl` binaries**. Workers **do not execute the lab** on the repo. The lab requires no object-storage bucket or production credentials, and all HTTP/gRPC addresses bind strictly to `127.0.0.1`.

### 20.1. Lab Architecture

```mermaid
flowchart TD
  A["Prometheus A<br/>19090<br/>cluster=ha-lab,replica=a"] -->|"self-scrape A /metrics"| TA["TSDB A"]
  A --> S1["Thanos Sidecar A<br/>StoreAPI 19101"]
  B["Prometheus B<br/>19091<br/>cluster=ha-lab,replica=b"] -->|"scrape A /metrics"| TB["TSDB B"]
  B --> S2["Thanos Sidecar B<br/>StoreAPI 19102"]
  S1 --> Q["Thanos Querier<br/>HTTP 19092"]
  S2 --> Q
  Q -->|"dedup=true / false"| C["curl query client"]
```

**Minimizing dependencies:** both A and B scrape Prometheus A's `/metrics` endpoint at `127.0.0.1:19090`, so both observe **the exact same job/instance/target set**. A scrapes itself and B scrapes A; minor jitter may occur, providing a true HA-style duplicated dataset to verify query dedup.

**Lab limitation:** stopping A also stops the shared target A, so this is **not** a full simulation of failover after losing a primary scrape node. To test production-like HA, replace the shared target with an **independent third-process exporter** scraped by both Prometheus instances. This lab verifies only data identity and Thanos Query mechanics, not production RPO/RTO.

### 20.2. Create a Separate Directory

```bash
LAB="/tmp/prometheus-ha-dedup-lab"

test ! -e "$LAB" || {
  echo "Lab already exists; choose a new, clean path" >&2
  exit 1
}

mkdir -p "$LAB/a-data" "$LAB/b-data"
```

Never use `rm -rf` to wipe an existing folder automatically. Never point `--storage.tsdb.path` at a production TSDB or a directory used by another writer.

### 20.3. Prometheus A Configuration

Create `$LAB/prom-a.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    replica: "a"

scrape_configs:
  - job_name: shared-exporter
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

### 20.4. Prometheus B Configuration

Create `$LAB/prom-b.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: ha-lab
    replica: "b"

scrape_configs:
  - job_name: shared-exporter
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

**Comparison:** all `scrape_configs` match; only the replica label differs. This is a prerequisite for the query layer to treat both sources as HA replicas of the same metrics.

### 20.5. Validate YAML

```bash
promtool check config "$LAB/prom-a.yml"
promtool check config "$LAB/prom-b.yml"
```

Fix any errors before starting. Do not treat config check as a test of Thanos StoreAPI/protocol compatibility.

### 20.6. Start Prometheus A

In terminal A:

```bash
prometheus \
  --config.file="$LAB/prom-a.yml" \
  --storage.tsdb.path="$LAB/a-data" \
  --web.listen-address=127.0.0.1:19090
```

### 20.7. Start Prometheus B

In terminal B:

```bash
prometheus \
  --config.file="$LAB/prom-b.yml" \
  --storage.tsdb.path="$LAB/b-data" \
  --web.listen-address=127.0.0.1:19091
```

Wait until both scrape target A several times.

### 20.8. Verify Each Prometheus Has Its Own `up`

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="shared-exporter"}'

curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="shared-exporter"}'
```

On each Prometheus, the value should normally be `1` for instance `127.0.0.1:19090` when healthy. **Local** `up` normally lacks `cluster`/`replica` when those labels come solely from external labels.

### 20.9. Start Thanos Sidecar A

In a third terminal:

```bash
thanos sidecar \
  --prometheus.url="http://127.0.0.1:19090" \
  --tsdb.path="$LAB/a-data" \
  --grpc-address="127.0.0.1:19101" \
  --http-address="127.0.0.1:19201"
```

Omits `--objstore.config-file` because this lab needs only **StoreAPI access to live Prometheus**, without uploading blocks to object storage. Check `thanos sidecar --help` and version compatibility; production with long-term buckets requires additional compaction/object-storage and security config.

### 20.10. Start Thanos Sidecar B

In a fourth terminal:

```bash
thanos sidecar \
  --prometheus.url="http://127.0.0.1:19091" \
  --tsdb.path="$LAB/b-data" \
  --grpc-address="127.0.0.1:19102" \
  --http-address="127.0.0.1:19202"
```

Sidecar must read the external labels from its paired Prometheus. If an error indicates missing external labels, check `global.external_labels` and config/version; **never assign identical replica labels on A and B to work around it**.

### 20.11. Start Thanos Querier

In a fifth terminal:

```bash
thanos query \
  --http-address="127.0.0.1:19092" \
  --grpc-address="127.0.0.1:19103" \
  --query.replica-label="replica" \
  --endpoint="127.0.0.1:19101" \
  --endpoint="127.0.0.1:19102"
```

Querier must see both StoreAPI endpoints; if not ready, check sidecar logs and readiness. All ports remain loopback-only.

### 20.12. Query with `dedup=false`

```bash
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="shared-exporter"}' \
  --data-urlencode 'dedup=false'
```

Expect **two** series differing only in `replica=a` / `replica=b`, sharing `cluster=ha-lab`. Timestamps/values may differ by a few seconds between scrapes.

### 20.13. Query with `dedup=true`

```bash
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="shared-exporter"}' \
  --data-urlencode 'dedup=true'
```

Expect **one logical series** with the `replica` label absent from the output.

### 20.14. Comparing `count` Clearly

```bash
# While both stores and scrapes are healthy:
curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=count(up{job="shared-exporter"})' \
  --data-urlencode 'dedup=false'

curl -G -fsS 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=count(up{job="shared-exporter"})' \
  --data-urlencode 'dedup=true'
```

Illustrative expectations:

```text
dedup=false -> 2
dedup=true  -> 1
```

If both stores are not yet ready, one source lacks samples, label identities differ from expectations, or another query frontend sits in front, counts may differ from 2/1. Inspect source labels and endpoints before blaming Thanos dedup.

### 20.15. Testing Rate of a Real Counter

Prometheus A itself exposes metrics like `prometheus_http_requests_total` on `/metrics` (names/labels depend on version). Both A and B scrape **the same exporter A**.

Once enough samples exist:

```promql
sum(
  rate(prometheus_http_requests_total{
    job="shared-exporter"
  }[2m])
)
```

Compare results for `dedup=false` and `dedup=true` at **the exact same evaluation timestamp**. Do not expect an exact 2x factor because the two replicas sample at offset times/counter changes, yet `dedup=false` typically counts both logical copies.

### 20.16. Simulating Loss of One Source

In the lab, **stop Prometheus B and Sidecar B**, leaving A running so the `/metrics` target remains alive. Observe that `dedup=true` queries still return the logical series from A as long as Thanos Query sees StoreAPI A.

Stopping **Prometheus A** in this simple lab would also kill the shared exporter, causing B to scrape `up=0`; that is not an ideal HA test. To test killing either Prometheus in a production-like lab, move the shared target onto an independent third-process exporter.

### 20.17. What This Lab Does Not Test

This lab demonstrates series dedup with Thanos Query, **not**:

- Mimir HA tracker election.
- Thanos object-store compaction/retention/backups.
- Multi-AZ failover networking.
- Alertmanager alert dedup.
- StoreGateway/index cache/long-range query performance.
- Production RPO/RTO.
- Native histogram sample merge behavior.

Use this lab as a foundation before running integration tests in real staging.

### 20.18. Finishing the Lab

Stop lab processes cleanly from their terminals. Never delete TSDB directories while Prometheus/sidecar are reading/writing, and never expose unauthenticated HTTP/gRPC ports onto public networks.

## 21. Mimir-Oriented Lab: Ingestion-Time Dedup in Authorized Staging with HA Tracker

There is no need to install Mimir on a personal machine just to understand its semantics. If your organization has an **authorized Mimir staging environment**, configure two test Prometheus instances with Mimir's default external labels:

```yaml
# Sender A
global:
  external_labels:
    cluster: ha-lab-ingest
    __replica__: "a"
```

```yaml
# Sender B
global:
  external_labels:
    cluster: ha-lab-ingest
    __replica__: "b"
```

Then send identical test data to **the same tenant** via `remote_write`; permissions, URLs, and credentials must be supplied by the staging owner.

### 21.1. Inspecting Election Status

Mimir provides an administrative status endpoint for the HA tracker:

```text
GET /distributor/ha_tracker
```

This page shows the elected replica for HA groups. Access it only via an authorized internal/authenticated path; **never expose management endpoints publicly** just for convenience.

### 21.2. Inspecting 202s for Non-Elected Replicas

Check redacted receiver logs/metrics without printing tokens. While A is elected, B's requests may receive `202` with a replica-mismatch/elected message. This is **expected** dedup behavior.

### 21.3. Querying the Canary via the Mimir Query API

Use the query URL/endpoint published by the provider; for example, a deployment might expose:

```bash
curl -G -fsS \
  'https://mimir-query.example.net/prometheus/api/v1/query' \
  --data-urlencode 'query=up{cluster="ha-lab-ingest",job="shared-exporter"}'
```

This is only a **query URL sample** without credentials; running against a real system requires valid auth/read tenant configuration. Expect one logical series after the backend strips the replica label.

### 21.4. Practicing Elected Failover

In **isolated staging**, stop the remote-write stream from elected source A per the runbook, or stop process A **without killing the shared exporter**. Keep B sending continuously. Observe the tracker switching the elected replica after timeout, measuring missed samples and query recovery time.

Then bring A back and observe it is not necessarily re-elected immediately. **Never drill by stopping production Prometheus**, deleting PVCs, or altering real tenant routing.

### 21.5. Acceptance Table

| Step | Expected |
| --- | --- |
| HA tracker enabled on right tenant | Elected replica recorded |
| Valid A/B external labels | Same cluster ID, distinct replica IDs |
| Non-elected sends | May get 202 and samples dropped per policy |
| Query data | Replica label absent from stored series |
| Elected fails | B becomes elected within expected window |
| After failover | Queries continue; measure gaps/rates instead of assuming zero loss |
| Both A and B lost | No new data, appropriate alert fires |
| Tracker KV failure | Monitoring/diagnostics active; does not accept duplicate copies erroneously |

## 22. Failover Behavior of Both Strategies

### 22.1. Query-Time Thanos: When A Misses an Interval

```text
Time:       t0    t1    t2    t3    t4    t5
Replica A: 100   110   ---   ---   150   160
Replica B: 101   112   122   132   152   162

Thanos Query: can merge to partially fill A's missing window
```

In practice, the `penalty` algorithm uses a window to prevent flapping, so **every gap is not guaranteed to be patched instantaneously**. Data from both sources must remain on StoreAPIs and queries must not suffer silent partial responses.

### 22.2. Ingest-Time Mimir: A Elected, B Dropped

```text
Time:       t0    t1    t2    t3    t4    t5
A elected: 100   110   ---   ---   ---   ---
B standby: drop  drop  drop  drop  152   162
Mimir data: 100  110   ---   ---   152   162
```

While Mimir still considers A elected, B's samples are dropped. After election switches, B becomes the accepted source. **Dropped samples from B cannot be pulled back from Mimir** merely because they were once sent by the sender.

### 22.3. Rate Windows and Counter Resets

If `rate(metric[1m])` misses too many samples around failover, it may return empty or fluctuate. A wider window increases the likelihood of sufficient samples, while smoothing brief spikes. Choose the `rate` window per scrape interval/SLO and test in practice.

### 22.4. Failover Does Not Guarantee Exact Continuity

Both query-time and ingestion-time dedup can experience:

- Timestamp skew between A and B.
- WAL/remote-write lag.
- Network partitions.
- Staleness after target downtime.
- Changed scrape labels/targets.
- Differing counter resets across sources.
- Receiver/backend query partial responses.
- Scrape timing on the newly elected replica.

Measure **coverage/gaps/late samples and correctness** rather than checking only for HTTP 200.

## 23. Monitoring HA Dedup: Observe Source, Query, and Receiver

### 23.1. Source Prometheus Tier

- `up` for monitored targets.
- `scrape_duration_seconds` and `scrape_samples_scraped`.
- `prometheus_tsdb_head_series` and WAL/head/disk health.
- Remote-write pending/retry/failed and highest sent timestamps (metric names depend on version).
- Process/pod readiness, restarts, and network egress.
- Comparing sampling cadence/counter rates of A and B for the same target.

### 23.2. Thanos Query Tier

Track the following via actual Thanos metrics/logs:

- Number of **available** StoreAPI endpoints per cluster/replica.
- Query latency, concurrent queries, and timeouts.
- StoreAPI gRPC errors, disconnections, and partial responses.
- Query sample/series cardinality before/after HA-aware dedup.
- Canary queries with `dedup=false` vs. `dedup=true` (in lab/staging).
- Gap duration when one source is down.
- Actual replica labels and external labels advertised by StoreAPI.

**Never invent unverified Thanos metric names.** Names and labels can change between versions; check `/metrics`.

### 23.3. Mimir HA Tracker Tier

- HA tracker enabled on the right tenants.
- Elected replica per cluster and election switch counts.
- KV/memberlist health, latency, and communication.
- Non-elected requests/samples dropped by reason.
- HA cluster count against quota.
- Ingest accepted samples/s and rejected samples/s.
- Queue backlogs on both Prometheus A and B.
- Latest end-to-end canary queryable from Mimir.

Mimir includes an option to expose a metric showing the elected replica:

```yaml
distributor:
  ha_tracker:
    enable_elected_replica_metric: true
```

Mimir docs note this metric is **disabled by default because it can cause high cardinality**. Do not enable it globally across all tenants without evaluating need and cost.

### 23.4. Monitoring Data Freshness

Use a **regularly updating** canary metric to compare the latest sample timestamp in the remote backend against current time. Never pick a metric emitted only when traffic arrives and mistake idle periods for remote-write failure.

Example over a queried series:

```promql
time() - timestamp(
  up{cluster="team-checkout-prod",job="checkout"}
)
```

The result is the age of the sample picked by the query engine, **not full DR RPO/RTO**. Across multiple instances, group/aggregate properly and alert on disappeared targets using `absent` or inventory checks.

### 23.5. Data Correctness Canary

Compare these properties:

| Check | Purpose |
| --- | --- |
| Separate raw `up` A/B | Confirm both sources scrape the same target |
| Thanos query `dedup=false` | Verify replicas carry two distinct label sets |
| Thanos query `dedup=true` | Verify logical series count |
| Mimir query on same metric | Only one series after ingestion HA tracking |
| `rate` across failover | Measure skew/gaps |
| Historical range queries | Prove continuity, not just an instant sample |
| Backend HA tracker status | Know elected replica and switches |
| Grafana/Thanos Ruler datasources | Avoid accurate dashboards paired with misconfigured rules |

## 24. Cardinality and Cost from Replica Labels

Without dedup, a raw metric with 50,000 logical series in an HA pair can create **100,000 series identities** because each replica forms its own label set.

Query-time dedup presents a single logical view while storage may still retain both copies. Ingest-time dedup strips the replica label before storing, reducing stored series identities.

### 24.1. Do Not Try to Cut Cardinality by Stripping Labels Before Dedup

If the backend needs `__replica__` to elect a source, dropping it in `write_relabel_configs` breaks the feature. If Thanos Querier needs `replica` yet StoreAPI omits it, query-time dedup will not occur.

**The replica label is a necessary cost to tell two sources apart prior to dedup.**

### 24.2. Cluster Label Values Must Be Specific Enough

`cluster=prod` is too broad if multiple HA groups scrape different targets. An HA group identifier can combine stable region/team/Prometheus deployment IDs, e.g., `cluster=payments-prod-east`. Never make it a value that changes per restart.

### 24.3. Dynamic Labels Cause Series Churn

`cluster=podUID` or `replica=timestamp` creates new identities after every deployment, complicating comparison/retention and risking exceeding the tenant's HA cluster limit. Standardize in infrastructure config, not metric instrumentation.

## 25. Correctness Questions Across Metric Types

### 25.1. Gauge

Two replicas measure `node_memory_MemAvailable_bytes`; summing them doubles available memory for the same node. Proper query dedup yields one logical memory value; using `max` depending on query intent may not match due to time skew.

### 25.2. Counter

An application counter resets on the exporter while A and B scrape it. Picking the max of counter values can mask resets or favor a lagging replica. For `rate`, proper handling requires HA-aware sample merging and counter-rate semantics, not `sum(rate(A)+rate(B))/2`.

### 25.3. Classic Histogram

Both replicas scrape `_bucket{le="..."}` for a service. Each logical bucket series must be deduplicated **before** summing rates by `le`/`service`. Otherwise, counts/sums double; `p95` might appear reasonable under uniform scaling, yet cannot be trusted.

### 25.4. Native Histogram

Native histograms use a distinct sample type. Verify that your query/receiver path genuinely supports native histograms and their HA dedup semantics, rather than assuming so because float `up` deduplicates fine. Prometheus/Thanos/Mimir versions vary in histogram compatibility.

### 25.5. Recording Metrics

Two Prometheus instances can evaluate the same recording rule at slightly different timestamps. HA dedup can yield one logical recorded series, yet if rule versions differ, data will not be equivalent. Keep rule definitions/intervals identical across the HA pair and verify outputs during rollouts.

## 26. Access Control, Tenant Isolation, and Networking

HA dedup is not a security mechanism:

- Cluster labels do not replace tokens/IAM.
- Replica labels do not grant write access.
- The backend HA tracker must sit **behind or inside an authenticated/authorized path** per provider architecture.
- Thanos Query/StoreAPI communicate over gRPC; require TLS/mTLS/network policies outside loopback.
- Dashboard query APIs need tenant scoping and read authorization.
- Multi-tenant backends must never let tenant A query tenant B's data solely via label selectors.

Use HTTPS/TLS, credentials files/secret mounts, least-privilege RBAC, audit logs, and network segmentation. Never commit passwords/tokens into config examples or test using production credentials.

### 26.1. When the HA Tracker Has Coordination Errors

Do not disable authentication to debug; inspect memberlist/KV networking, elected status, and redacted logs. If forced to roll back the HA tracker in production, immediately assess dual storage and query double counting before changing configs.

### 26.2. Do Not Expose Management Endpoints Publicly

Endpoints like `/distributor/ha_tracker` and Thanos Sidecar HTTP/gRPC are operational; expose them only internally or behind a proper gateway. Never substitute loopback lab URLs for production topology.

## 27. Choosing an Architecture by Operational Goals

There is no single universally optimal dedup approach. Choose based on **data SLOs, storage budget, query latency, gap-filling needs, tenant count, and existing stack**.

| Question | Favors Query-Time (Thanos Querier) | Favors Ingest-Time (Mimir HA Tracker) |
| --- | --- | --- |
| Need history of **both** HA replicas to patch gaps? | Often advantageous | Standby data is not stored |
| Want to shrink samples remote storage ingests? | Not a primary advantage | **Yes**, when HA pairs dominate ingest |
| Already run StoreAPI/Thanos Sidecars and object storage? | Leverages Thanos Query | Requires evaluating architecture shift cost |
| Already run Grafana Mimir/Cortex with distributors? | Possible via extra query layer, yet complex | Uses native receiver HA tracker if supported |
| Many query users and long-range historical queries? | Requires sizing queriers + store backend | Simpler query side with one stored series |
| Acceptable small gap during leader failover? | Keeps both sources to minimize gaps | Must measure election gap |
| Want simpler Grafana PromQL? | Query layer provides deduped view | Backend query sees only one logical series |
| Receiver supports true ingest HA dedup? | Not required | **Mandatory** |
| Mixed HA/non-HA labels within single requests? | Requires validating series/store labels | Watch Mimir first-series caveat / experimental per-series |
| Need per-tenant/HA tracker status configuration? | Thanos Query replica-label policy | Mimir tenant/cluster election policy |
| Need to know whether A or B supplied a data point? | Can inspect raw replicas with `dedup=false` | Standby historical points are usually gone |

### 27.1. What If a Team Uses Both Thanos and Mimir?

Multiple dedup layers can exist, yet you should never **blindly enable all of them and trust the result**. For example, if a Mimir pipeline strips `__replica__` at ingest and feeds into Thanos Query downstream, there are no longer two HA replica series left for Thanos to deduplicate on that label.

Conversely, if Thanos stores both A and B in object storage, merging them upstream into one stream and stripping replica labels prematurely prevents Thanos Query from distinguishing the two original sources.

Diagram **the actual data flow** and pinpoint where each series is merged or dropped.

### 27.2. When Is Dedup Unnecessary?

If A and B **shard** disjoint target sets, they must not be deduplicated against each other. If only one Prometheus exists, or the backend ingests only one elected source through another mechanism, there may be no HA duplicates to resolve. Avoid adding replica labels and HA trackers merely because "it looks like a production config."

### 27.3. Accurate Metrics Matter More Than Tool Choice

Set measurable acceptance criteria:

- Post-dedup RPS/error rates match independent application/business telemetry.
- Losing one HA replica leaves dashboards usable.
- Zero double counting while both are healthy.
- Failover gaps stay within acceptable thresholds.
- Query latency and backend storage costs fit the budget.
- Every tenant/cluster/source identifying series is handled consistently.

## 28. HA Dedup Troubleshooting Table

| Symptom | Common Cause | First Check |
| --- | --- | --- |
| Thanos `dedup=true` yet two series appear | Missing `--query.replica-label` or labels differ beyond replica | Raw label sets with `dedup=false` |
| `sum(up)` jumps from 1 to 2 | Querier dedup disabled / Grafana datasource switched | `dedup` param, datasource URL |
| Two HA Prometheus share `replica=a` | Replica ID not unique | Effective external labels of A and B |
| Dedup merges two distinct clusters mistakenly | Missing or dropped cluster/tenant label | Label sets in StoreAPI/query response |
| Thanos query shows gap despite B having data | Penalty window, backend unavailable, partial response | Raw A/B ranges, StoreAPI warnings |
| Thanos Query sees no StoreAPI | gRPC port/TLS/discovery/sidecar readiness | Sidecar logs, endpoints, and `/-/ready` |
| Mimir still stores both replicas | HA tracker disabled, wrong label names, missing labels | HA tracker enabled/tenant, sample labels |
| Mimir returns HTTP 202 to B | B is not elected; dedup is working | Elected replica status |
| Mimir returns 400 too-many-clusters | Cluster ID churn/quota | Group naming, tracker cluster count |
| Entire shard disappears | Two shards assigned to the same HA cluster | Scrape scope of each Prometheus |
| Mimir stores only part of a batch | Non-uniform HA labels, first-series shortcut | Inspect full batch/mixed requests |
| Slow Mimir failover | Tracker timeout/KV/network lag | Elected timestamps, KV health |
| Prometheus sender 401/403 | Auth/tenant issue, not HA tracker | Secrets/IAM/gateway |
| Remote Write pending rises | Slow backend/network, not necessarily scrape | Queue/lag/retries |
| Abnormally low query values after failover | Gaps, missing elected data | Historical canary/time range |
| Counter rate spikes on source switch | Timestamp skew/counter samples/series identity | Raw A/B counter progression |
| Grafana returns two p95/series | Forgot dedup or grouped by replica | Query params and label grouping |
| Global alert false positives | Ruler queries non-dedup source | Rule datasource / Thanos Query flags |
| Alertmanager sends two notifications | Alert `replica` label not handled | Alertmanager routing/alert relabel (distinct from metric dedup) |
| Local Prometheus lacks `replica` label | Configured only in `external_labels` | Query external endpoint/StoreAPI |
| Backend ingests native histogram yet queries fail | Data type/receiver/dedup compatibility | Actual native histogram query |
| Long-term stored data roughly doubles | Retaining both A and B without ingest dedup | Query-time vs. ingest-time architecture |
| HA tracker elected state flaps | KV instability, delayed traffic | Tracker logs, network partitions |

### 28.1. If a Query Returns Empty, Did Dedup Delete the Data?

Insufficient evidence. Check whether source targets scraped data, tenant selection, query timestamps, StoreAPI availability, receiver ingestion, filters/labels, retention, and partial responses. An empty query does not prove HA dedup "deleted data."

### 28.2. If a Query Returns Two Series, Inspect Labels Rather Than Count Alone

Example:

```text
up{cluster="prod-east",replica="a",job="api"} 1
up{cluster="prod-east",replica="b",job="api"} 1
```

can be HA duplicates.

However:

```text
up{cluster="prod-east",replica="a",job="api",instance="api-1"} 1
up{cluster="prod-east",replica="b",job="api",instance="api-2"} 1
```

are not the same logical target because `instance` differs. If two sources are supposed to match yet have differing instance sets, fix scrape configuration/target discovery before "forcing" dedup.

### 28.3. If Mimir Logs Many 202s

A healthy active HA pair naturally causes requests from the non-elected source to receive 202. Do not lump all 202s into an HTTP error budget alongside 5xx. Equally, **do not ignore all 202s**: verify the elected source still supplies fresh data and storage/query canaries show no gaps.

## 29. Runbook 1: Grafana RPS Doubles After Rollout

Scenario: after upgrading the query layer, the `checkout requests/s` dashboard jumps from 1,000 to nearly 2,000, while request logs and business metrics remain unchanged.

### Step 1 — Inspect the Actual Query and Datasource

Record the dashboard panel query:

```promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Verify whether Grafana's datasource points to Thanos Query API or local Prometheus A/B, and whether load balancers/service URLs or query parameters recently changed.

### Step 2 — Inspect Raw Series with Dedup Off

On staging Thanos Query or an authorized environment:

```bash
curl -G -fsS 'https://thanos-query.example.net/api/v1/query' \
  --data-urlencode 'query=http_requests_total{service="checkout"}' \
  --data-urlencode 'dedup=false'
```

Address is illustrative; real auth from your organization is required. Compare `cluster,replica,job,instance` labels without printing credentials to logs.

### Step 3 — Compare with Dedup On

```bash
curl -G -fsS 'https://thanos-query.example.net/api/v1/query' \
  --data-urlencode 'query=http_requests_total{service="checkout"}' \
  --data-urlencode 'dedup=true'
```

If logical series count drops from two to one per target, the mechanism works. If not, check `--query.replica-label` and any other labels differing between A and B.

### Step 4 — Compare RPS at the Exact Same Timestamp

Compare at one fixed timestamp:

```bash
T='2026-12-06T03:10:00Z'
Q='sum(rate(http_requests_total{service="checkout"}[5m]))'

curl -G -fsS 'https://thanos-query.example.net/api/v1/query' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T" \
  --data-urlencode 'dedup=false'

curl -G -fsS 'https://thanos-query.example.net/api/v1/query' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T" \
  --data-urlencode 'dedup=true'
```

The illustrative timestamp must be replaced with one where sources hold data. Comparing identical `time`, `rate` window, and labels eliminates noise from executing queries A and B at different instants.

### Step 5 — Find the Configuration Change

- Did Thanos Querier start missing its replica label?
- Did the Grafana datasource send `dedup=false`?
- Does the new Thanos Query point to endpoints of the same StoreAPI multiple times?
- Did source external labels change after a rollout?
- Was the HA pair assigned wrong cluster/replica values?
- Does Ruler query a different endpoint than Grafana?

### Step 6 — Fix at the Right Layer

Fix the query dedup flag/StoreAPI/replica label configuration per policy and test rollback. **Never** add `/2` to production PromQL or delete labels to make charts "look pretty."

### Step 7 — Acceptance

- Raw sources A and B remain healthy.
- Query `dedup=false` returns 2 properly labeled sources.
- Query `dedup=true` returns 1 logical series.
- RPS/errors/latency align with the independent baseline.
- Grafana and Ruler both use the right query layer/settings.

## 30. Runbook 2: Mimir HA Tracker Enabled Yet Data Still Doubles

Scenario: Mimir ingestion/active series are abnormally high, queries show both A/B series, or out-of-order errors appear.

### Step 1 — Verify the HA Tracker Is Effective

Read owner-approved Mimir config/runtime overrides to ensure:

```yaml
limits:
  accept_ha_samples: true

distributor:
  ha_tracker:
    enable_ha_tracker: true
```

Remember that individual tenants can have overrides; enabling globally does not mean every tenant inherits it if runtime overrides differ.

### Step 2 — Check A/B Labels

Prometheus A and B must share `cluster` and differ in `__replica__` under Mimir defaults. If sources use `replica`, configure the backend to recognize that name.

Inspect **remote-write payload labels** via source configs/redacted receiver logs/metrics rather than local queries alone, because external labels may not appear locally.

### Step 3 — Check Label Collisions

Do raw samples already carry `cluster` or `__replica__` prior to external labels? Did `write_relabel_configs` drop or overwrite them? Does a mixed batch contain non-uniform series?

### Step 4 — Check Elected State

Use `/distributor/ha_tracker` or corresponding monitoring to inspect the elected replica. If the tracker elects nothing for that cluster, check missing labels, cluster names, and KV/coordination.

### Step 5 — Inspect HTTP Codes by Reason

B should receive `202` while A is elected. If both consistently get 200, HA tracker may be disabled, requests may lack HA labels, or the backend may be routing requests elsewhere. Do not rely on HTTP codes alone—check actual stored samples.

### Step 6 — Check Mixed Requests

If federating multiple clusters into one Prometheus before remote writing, Mimir's default first-series optimization can misclassify batches. Evaluate separating senders/scopes or testing experimental per-series HA dedup per version; avoid enabling untested features in production.

### Step 7 — Verify Failover

Stop the elected sender in staging and measure `ha_tracker_failover_timeout` and gaps. Confirm B becomes elected, queries continue after timeout, the replica label is stripped on stored series, and no double counting occurs.

## 31. Architecture Transitions and Handling History When Changing Dedup Strategies

### 31.1. Migrating from Query-Time to Ingest-Time

Previously the system stored:

```text
up{cluster="prod-east",replica="a",job="api"}
up{cluster="prod-east",replica="b",job="api"}
```

After enabling Mimir HA tracker, new writes store:

```text
up{cluster="prod-east",job="api"}
```

This is a **schema/label-identity change across time**, not merely sample savings. On a backend combining old and new data, historical queries may see the old replica label while new samples omit it.

Plan query-window migrations, datasource cutovers, old data retention, and historical dedup handling. Do not assume dashboards/rules/alerts will produce unchanged output across a label schema shift.

### 31.2. Migrating from Ingest-Time to Query-Time

If Mimir previously discarded standby data, switching to Thanos Query **cannot reconstruct historical standby samples** from Mimir storage. From the point forward where A and B are stored independently with proper replica labels, query-time dedup can operate.

### 31.3. Rolling Rollouts Must Not Create Split-Brain IDs

If only half of source replicas change `cluster`/`replica`, the backend can temporarily treat them as two HA groups or two logical series. Schedule rollouts, compare sample identities before/after, and prepare canary and rollback plans.

### 31.4. Run Two Query Views in Parallel to Verify

In staging, prior to cutover:

- Raw A/B view without dedup.
- Deduplicated view under the old strategy.
- Deduplicated view under the new strategy.
- Independent baseline from application request logs, exporter counts, or traffic gateways.

Compare identical timestamps/windows and document discrepancies. Never use a single deduplicated query as the sole "ground truth" for a new strategy.

## 32. Pre-Deployment Checklist for HA Dedup

### 32.1. Confirming Proper Scope

- [ ] Two Prometheus instances are **HA replicas scraping the same target set**, not sharded workloads.
- [ ] Scrape configs, target discovery, and recording rules are equivalent.
- [ ] Shared, stable cluster/HA group ID; distinct replica IDs.
- [ ] Clear owner/tenant and read/write permissions.
- [ ] `prod-east` and `prod-west` are not merged into one HA group when targets differ.
- [ ] External labels are not overwritten with misleading meanings by raw labels.
- [ ] Dynamic timestamps/Pod UIDs are not used as cluster/replica IDs.

### 32.2. If Using Thanos Query

- [ ] Both Sidecars/StoreAPI endpoints are ready and advertise proper external labels.
- [ ] `--query.replica-label` matches source label names.
- [ ] `dedup=true` is effective in Grafana/Thanos Ruler.
- [ ] `dedup=false` is available for inspecting raw A/B during troubleshooting.
- [ ] `penalty` algorithm used for HA pairs; do not switch to `chain` just because it sounds fast.
- [ ] StoreAPI availability, query warnings, and partial responses monitored.
- [ ] No extraneous labels cause A and B to be treated as different workloads.
- [ ] Failover, gaps, and sample correctness tested.

### 32.3. If Using Mimir HA Tracker

- [ ] HA tracker enabled on distributors for the right tenants/overrides.
- [ ] `cluster`/`__replica__` (or custom names) match remote-write samples.
- [ ] Both A and B send to the proper receiver/tenant with valid auth.
- [ ] KV coordination/memberlist configured properly for the version.
- [ ] HTTP 202 from non-elected replicas recognized as expected dedup, not counted as generic errors.
- [ ] Stored series have the replica label stripped and the cluster label preserved.
- [ ] No mixed HA groups in requests when using default first-series optimization.
- [ ] If experimental per-series mode is required, compatibility/performance tested.
- [ ] Timeout and failover data gaps stay within acceptable bounds.
- [ ] Tracker status, KV, rejection reasons, and canaries monitored.

### 32.4. End-to-End Correctness

- [ ] Real RPS does not double when both sources are healthy.
- [ ] When one replica stops, logical metrics persist after failover window.
- [ ] Counter `rate` is not severely distorted around source switches.
- [ ] Histogram buckets/native samples preserve semantics.
- [ ] Rules/alerts/global Grafana all use the proper backend/query path.
- [ ] Error budget/SLI baseline cross-checked independently.
- [ ] No uncontrolled duplicates written to remote storage.
- [ ] Rollback/config versions and on-call runbooks documented.
- [ ] Isolated lab executed prior to production changes.

## 33. Practice and Reasoning Exercises with Answers

### Exercise 1 — Detecting Double Counting

Two HA replicas both measure 1000 RPS. A query `sum(rate(...))` through a non-deduplicating backend yields ~2000 RPS. Why?

*Answer:* Because two series represent the same logical workload; each replica contributes ~1000 to the sum.

### Exercise 2 — Why Is `sum without` Not Enough?

```promql
sum without(replica) (
  up{job="checkout"}
)
```

returns 2 when both replicas are healthy. Is this a PromQL bug?

*Answer:* No. `sum without` only changes the grouping key; it does not pick one replica.

### Exercise 3 — Is Dividing by 2 Always Right?

*Answer:* No. When one replica goes down, dividing by 2 under-reports falsely; replica counts can also vary or have gaps.

### Exercise 4 — Two Different HA Clusters

Should `cluster=prod-east,replica=a` and `cluster=prod-west,replica=b` be deduplicated together?

*Answer:* No, because they monitor different workloads/clusters.

### Exercise 5 — Two Shards Assigned to the Same HA Cluster

A scrapes half the targets, B scrapes the other half; Mimir HA tracker elects A and drops B. Consequence?

*Answer:* Metrics for B's half of the targets are lost. Only HA-dedup replicas sharing the same logical target set.

### Exercise 6 — Mimir Default Labels

What are the default HA labels?

*Answer:* `cluster` and `__replica__`, configurable otherwise per tenant.

### Exercise 7 — Thanos Labels

Thanos Query runs `--query.replica-label=replica`, yet sources emit `__replica__`. Will dedup work properly?

*Answer:* Not automatically. Label names must match between sources and query config.

### Exercise 8 — HTTP 202 from a Non-Elected Mimir Source

B sends samples and receives 202 because A is elected. Should B retry until it gets 200?

*Answer:* No. That is expected HA dedup; verify elected A keeps ingesting and queries have data.

### Exercise 9 — Failover Gap

Mimir source A stops sending; B keeps sending yet is dropped until timeout. Is zero missed points guaranteed?

*Answer:* No; a gap can occur. Measure data and choose an appropriate `rate` window.

### Exercise 10 — Can Thanos Query-Time Fill a Gap?

A misses data during 10:05–10:06 while B has it; how can Thanos Querier dedup help?

*Answer:* It can use B to patch some gaps depending on `penalty`, StoreAPI availability, and sample timing. Not every single point is guaranteed.

### Exercise 11 — The `chain` Algorithm

Should `--deduplication.func=chain` be used for all Prometheus HA pairs?

*Answer:* No. Thanos docs state `chain` does not support HA group dedup and is meant for suitable overlapping receive streams.

### Exercise 12 — Mimir Missing Replica Label

A and B have `cluster` but lack `__replica__`. Will the default Mimir tracker deduplicate?

*Answer:* No; when one of the HA labels is missing, samples may be accepted without deduplication.

### Exercise 13 — Mixed Request

One remote-write request contains the first series from `east/a` and subsequent series from `west/b`. Why is this dangerous?

*Answer:* Default Mimir HA tracker optimizes by deciding based on the first series, assuming all HA labels match. Subsequent series may be mishandled.

### Exercise 14 — Per-Series Dedup

What solution does Mimir offer for mixed batches?

*Answer:* The experimental `ha_tracker_per_sample_dedupe` feature in applicable versions, requiring testing; standardizing request scope remains preferable.

### Exercise 15 — Backend Replication Factor

Mimir stores each accepted sample across 3 ingesters. Does that mean HA tracker must be enabled to avoid 3x values?

*Answer:* No. That is internal backend storage replication, not duplicate sources A and B.

### Exercise 16 — Divergent Recording Rules Across Replicas

A and B run two different versions of `service:http_requests:rate5m`. Will query dedup produce one accurate series?

*Answer:* No; the query layer only merges streams and cannot repair differing rule logic. Synchronize rule definitions.

### Exercise 17 — Alertmanager Dedup

Alertmanager merged two alerts with identical labels. Grafana RPS is still doubled. Why?

*Answer:* Alertmanager deduplicates alert notifications, not metric samples.

### Exercise 18 — Conflicting External Label

Raw series carry `cluster=staging`, with external label `cluster=production`. On `remote_write`, which value is sent?

*Answer:* `cluster=staging` is preserved because external labels do not overwrite existing keys.

### Exercise 19 — Thanos Lab

Query `count(up{job="shared-exporter"})` with `dedup=false` and `dedup=true`. When both instances are healthy, what is expected?

*Answer:* Roughly 2 and 1 when sources share the same target identity and Thanos Query sets `--query.replica-label=replica`.

### Exercise 20 — Choosing by Data Retention Needs

A team requires retaining samples from both A and B to inspect historical gaps and accepts higher storage cost. Which approach?

*Answer:* Query-time dedup via Thanos/an HA-aware query layer better fits retaining both sources; still verify correctness/cost.

### Exercise 21 — Choosing by Cost

A team uses Mimir, wants to cut stored active series from HA duplicates, and accepts a small failover gap. Which approach?

*Answer:* Mimir ingestion-time HA tracker, with matching labels, KV coordination, 202 monitoring, and failover drills.

### Exercise 22 — Double-Counted p95

Why can `p95` still look plausible when histogram buckets are double-counted?

*Answer:* If all buckets scale by the same factor, relative bucket ratios can stay similar; yet counts/sums, missing-source skew, and correctness remain wrong. Dedup before computing `p95`.

## 34. In-Depth Interview Questions

**Q1.** How does query-time dedup differ from ingestion-time dedup?

*Hint:* Query layer merges stored replicas vs. receiver electing one source prior to storage; differing data retention/gaps/costs.

**Q2.** Why does `sum without(replica)` fail to eliminate HA duplicates?

*Hint:* It sums both values and only strips the label.

**Q3.** Why do 2 Prometheus HA replicas need both cluster and replica labels?

*Hint:* Cluster groups common sources; replica identifies redundant source so distinct clusters are not merged.

**Q4.** Which flag does Thanos Querier use to recognize the replica label?

*Hint:* `--query.replica-label`, plus the HTTP query `dedup` parameter.

**Q5.** How do `penalty` and `chain` differ?

*Hint:* `penalty` avoids flapping between HA scrapes; `chain` is for certain replicated receive streams and does not support HA group dedup.

**Q6.** How does Mimir HA tracker differ from Mimir storage replication?

*Hint:* Deduplicating HA Prometheus sources before ingest vs. replicating accepted samples across ingesters.

**Q7.** Why can Mimir return HTTP 202 without it being an error?

*Hint:* Non-elected replica batches are discarded per HA policy.

**Q8.** Why is a KV store needed for the HA tracker?

*Hint:* Coordinating election state across multiple distributor nodes.

**Q9.** When A dies while B stays alive, are 0 samples always lost?

*Hint:* No; timeouts, sample timing, and remote-write lag create gaps.

**Q10.** What risk arises when Mimir inspects only the first series in a request?

*Hint:* Batches mixing HA groups require consistency or experimental per-series dedup.

**Q11.** How can you prove query-time dedup is active?

*Hint:* Compare `dedup=false`/`dedup=true` on the same expression/timestamp, checking replica labels and logical series count.

**Q12.** Does a dashboard showing a single series prove HA data is accurate?

*Hint:* Not yet. You might be seeing only one store/replica, missing labels, partial responses, or receiver drops. Baseline and failover tests are needed.

## 35. Summary and Official References

### 35.1. Key Takeaways

1. **HA replicas** are multiple Prometheus instances scraping the same target set; do not confuse them with **shards** scraping disjoint sets.
2. Two time series differing only by replica label can represent one logical signal; without dedup, `sum(rate(...))` typically **double-counts**.
3. **`sum without(replica)` is not HA dedup**, and `max` or dividing by 2 fails across counters/histograms/gaps.
4. **Query-time Thanos Querier** merges replicas via `--query.replica-label`, `dedup=true`, and the `penalty` algorithm for HA-style sources.
5. **Thanos `chain` must not replace `penalty` for HA groups** per docs; it suits certain overlapping receiver streams.
6. **Ingest-time Mimir HA tracker** elects a replica via `cluster`/`__replica__`, drops standby samples, and strips the replica label on storage while retaining `cluster`.
7. **Mimir HTTP 202 non-elected** represents normal dedup; never turn all 202s into errors, nor treat 202 as proof standby data was stored.
8. **Failover can introduce a data gap** due to election timeout; measure in staging and use `rate` windows covering enough samples.
9. **Missing HA labels or inconsistent labels** can disable dedup or drop real data; mixed requests require special care.
10. **Cost:** query-time stores both sources (higher storage/query cost, can patch historical gaps); ingest-time reduces stored samples (dropped standby data cannot be recovered).
11. **Alertmanager dedup differs from metric dedup**, and Mimir storage replication is a separate layer as well.
12. **Validate with real data:** query canaries, inspect raw/dedup series, fail one source in a controlled test, measure gaps, verify RPS/SLOs, and monitor the backend.
13. **Security:** HA labels do not replace tenant authorization; endpoints need TLS/auth/network policies, and debug/status pages must not be exposed publicly.
14. **STEP 4 NEW** confirms only that the lesson was written and reviewed; it does not imply live lab execution or expert Content QA was performed.

### 35.2. References

- [Thanos — Querier/Query](https://thanos.io/tip/components/query.md/): `--query.replica-label`, `dedup`, `penalty`/`chain`, StoreAPI aggregation, partial response.
- [Thanos — Sidecar](https://thanos.io/tip/components/sidecar.md/): Prometheus connection, TSDB path, StoreAPI, external labels, and object storage options.
- [Grafana Mimir — Configure high-availability deduplication](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/): elected replicas, `cluster`/`__replica__`, timeouts, HTTP 202, per-series caveats, KV tracker.
- [Grafana Mimir — Configuration parameters](https://grafana.com/docs/mimir/latest/configure/configuration-parameters/): `enable_ha_tracker`, `accept_ha_samples`, `ha_cluster_label`/`ha_replica_label`, failover and metric options.
- [Grafana Mimir — HTTP API](https://grafana.com/docs/mimir/latest/references/http-api/): `/distributor/ha_tracker` status endpoint and query APIs.
- [Grafana Mimir — Helm HA deduplication](https://grafana.com/docs/helm-charts/mimir-distributed/latest/run-production-environment-with-helm/configure-helm-ha-deduplication/): distributed Mimir/Helm per-tenant config.
- [Cortex — Architecture](https://cortexmetrics.io/docs/architecture/): distributor HA tracker, elected replica/labels, and version-specific KV backends.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `external_labels`, `remote_write`, write relabeling, and scrape settings.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time-series identity, sample types, and labels.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `max`, and `without`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): counter rate, resets, and histogram functions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): consistency of recording series across replicas.
- [Prometheus — Alerting](https://prometheus.io/docs/alerting/latest/overview/): alerting pipeline and Alertmanager distinct from metric dedup.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queues/WAL/lag/backpressure when both HA replicas remote-write.
- [Thanos — Security](https://thanos.io/tip/operating/security.md/): securing StoreAPI/Query/sidecar in real network environments.
