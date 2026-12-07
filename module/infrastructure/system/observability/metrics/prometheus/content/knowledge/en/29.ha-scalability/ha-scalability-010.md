# Verifying Failover and Avoiding Treating Local TSDB as a Distributed Database

A system runs two Prometheus Servers, A and B. Both scrape the same target list and evaluate the same recording and alerting rules, yet they use **two separate disks and two independent TSDBs**. When A crashes, B continues scraping and alerting. However, after A restarts, an operator querying A directly sees **a data gap** during its downtime. Checking B's UI, that gap does not exist. So does the system actually have HA? Should you copy B's WAL to A, attach a single shared PVC to both Pods, or put a load balancer in front of A and B so data "syncs automatically"?

**No.** Prometheus can achieve **high availability for collection and alerting** through independently running replicas, but **local TSDB is not a distributed database with replication or consensus**. Two Prometheuses do not transfer blocks or WAL segments between each other, do not elect a leader, do not guarantee that querying individual replicas returns identical data, and do not automatically reconstruct missing history on a recovered replica. To get a **unified query experience**, you need an appropriate query/merge/deduplication layer (such as Thanos Querier with replica labels); to get **durable, global, or long-term storage**, you must design a dedicated backend or remote storage layer while accounting for that backend's own limits and fault tolerance.

This lesson belongs to the **HA and Scalability** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus across scraping/discovery/relabeling, TSDB and PromQL, recording/alerting rules, remote storage, Grafana, and cardinality and performance control. The focus is on **verifying failover with real evidence** and avoiding jumping from "two Pods exist" to "we have a distributed TSDB."

**Key rule:** define **what is failing over**—scraping, rule evaluation, notification, query access, query completeness, historical durability, or an entire availability zone—and test each item independently. A system can pass a "Pod B is still Running" check while still failing data completeness, duplicate alerts, or recovery.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **HA for ingestion/scraping** from a **replicated distributed database** and **durable long-term storage**.
2. Explain why each Prometheus Server maintains its own **Head, WAL, blocks, retention, and sample history**, even when both replicas scrape the same targets.
3. Design two independent replicas: shared scrape scope and rules, separate storage and failure domains, and external labels identifying each source.
4. Test **query continuity** when one replica goes down, and recognize gaps when querying the failed replica directly.
5. Distinguish a simple load balancer, sticky sessions, and **query aggregation with HA deduplication**.
6. Spot **double counting** when summing data across two replicas, avoiding confusing HA duplicates with distinct traffic partitions.
7. Understand Alertmanager HA: sending alerts to every peer, gossip, notification deduplication, and its **fail-open** principle without an exactly-once guarantee.
8. Distinguish `replicas` from `shards` in Prometheus Operator: one provides HA, while the other partitions targets to scale out.
9. Build a failure-domain matrix, define **RPO/RTO** around real requirements, and observe them through safe tests.
10. Write runbooks verifying failover, recovery, backup/restore, query freshness, alert deduplication, and rollback conditions.

## 2. How Two Prometheus Replicas Actually Work

```mermaid
flowchart TB
    APP["Targets /metrics: service A, B, C"] --> S1["Prometheus A: scrape + rules"]
    APP --> S2["Prometheus B: scrape + rules"]
    S1 --> T1["TSDB A: Head, WAL, blocks, PVC A"]
    S2 --> T2["TSDB B: Head, WAL, blocks, PVC B"]
    S1 --> AM["Alertmanager HA cluster"]
    S2 --> AM
    T1 --> Q["Query layer with HA dedup"]
    T2 --> Q
    Q --> G["Grafana / global PromQL"]
```

There is no sync arrow from TSDB A → TSDB B. Both replicas **pull samples independently from exporters** and write to **separate TSDBs**. If A loses power, B does not need to "claim leadership" to begin scraping: **B has been scraping all along**. This is **active-active collection**, not a primary/standby pair with storage replication.

| Component | Property | Do Not Assume |
|---|---|---|
| Scraping on A and B | Each process actively scrapes | One replica scrapes on behalf of the other |
| Local Head/WAL | Separate per process/TSDB path | Two WALs synchronize automatically |
| Local blocks/retention | Separate per disk/volume | A block appearing on A also appears on B |
| Rule evaluation | Each Server evaluates independently | Pending/firing state is shared via Raft |
| External labels | Attach identity when talking externally | Identical label sets imply data replication |
| Alertmanager HA | Gossips silences/notification state | Replicates the entire TSDB or guarantees strictly one notification |
| Query aggregator | Merges/deduplicates data when configured | Writes missing samples back into TSDB A |
| Remote storage | Separate storage system with its own protocol | Durable/consistent by default without explicit design |

### 2.1. Losing One Replica: What Remains and What Is Lost?

Suppose A is down from 10:00 to 10:10 while B stays healthy:

```text
Time            A local TSDB             B local TSDB
09:59           Has samples              Has samples
10:00–10:10     No new appends           Still appending
10:10           Resumes appending        Still appending

Querying A directly: 10-minute gap.
Querying B directly: complete data for those 10 minutes (if B scraped cleanly).
Merged query A+B with dedup: can bridge A's gap using B.
```

**The word "can" matters:** the query layer must be able to reach B, have matching identity/replica labels, and apply proper dedup semantics; B must also actually hold the samples. A system does not achieve its global RPO/RTO simply because A and B share the same deployment template.

### 2.2. Losing Both Replicas

If both A and B go down from a shared power zone, network partition, credential expiry, or Kubernetes node pool outage, **neither replica scrapes anything**, no matter how many Grafana dashboards exist. No query layer can reconstruct samples that were never written. The fix is not "adding another replica label", but **separating failure domains and monitoring independently**.

## 3. Do Not Treat Local TSDB as a Distributed Database

Official Prometheus documentation states that **local storage is not clustered or replicated**. TSDB operates as a **single-node** database:

- The Head ingests incoming samples and tracks active series.
- The WAL records an append log for local recovery when the process restarts.
- Blocks, indexes, and chunks hold historical data compacted on a local lifecycle.
- Retention deletes blocks according to **each replica's own** policy.
- Snapshots can support backups, but backup/restore is a **separate operational workflow**, not live replication.

### 3.1. Wrong Assumptions to Eliminate

| Assumption | Why It Is Wrong |
|---|---|
| "Setting `replicas: 2` makes local TSDB replicated." | The Operator creates two separate processes and volumes without replicating TSDB |
| "A Kubernetes Service load-balancing A/B returns complete data." | A Service typically routes each request to **one** backend |
| "B has samples from when A was down, so A will catch up on restart." | There is no local block/WAL replication A ← B |
| "Attaching one RWO PVC to two Pods gives storage HA." | Concurrent TSDB writers on the same path are unsupported and risk errors/locking/corruption |
| "Enabling remote write guarantees a durable distributed TSDB." | Sender, receiver, queues, retention, quotas, and HA dedup still require design |
| "Thanos Querier deduplication means A was backfilled." | Deduplication happens at **query time**, without modifying source data |
| "Alertmanager HA is distributed storage for metrics." | It handles routing and deduplicating **alert notifications**, not storing Prometheus samples |

### 3.2. WAL Is Not a Cross-Node Replication Protocol

When A restarts, **A reads only A's own WAL** to recover local appends that had not yet compacted into blocks; A never pulls B's WAL. Never `rsync` `wal/`, `chunks_head/`, or `index` directories between two live TSDBs hoping to merge them into one database. Doing so can corrupt Head state, indexes, series refs, and block compaction.

### 3.3. Purpose-Built Backups

Prometheus exposes a **TSDB snapshot API** when explicitly enabled. Snapshots/backups restore state as of a point in time, incurring an **RPO equal to the interval between the snapshot and the failure**; they do not provide real-time query HA on their own. Running manual backups in production requires permissions, storage budget, security controls, and tested restore procedures.

**Never run `kubectl cp` on a live TSDB directory being written to and call it a consistent snapshot.** Use the proper snapshot API or a backup procedure supported by your storage layer.

## 4. Distinguishing Availability, Consistency, and Durability

A production monitoring service typically requires at least these criteria:

| Property | Technical Question | Required Evidence |
|---|---|---|
| **Collection availability** | Is at least one collector still scraping targets? | `up` and scrape freshness on the surviving replica |
| **Query availability** | Can users still query through the shared endpoint? | Query layer routes to healthy sources, HTTP succeeds, data is valid |
| **Data completeness** | Are samples present across the required outage window? | Compare timestamps, gaps, expected samples, and labels |
| **Alert delivery** | Are critical alerts still sent when A stops? | Rules firing on B, Alertmanager peers receiving and notifying |
| **Historical durability** | Can history still be read if a disk or zone is lost? | Backups/remote storage, restore drills, retention policies |
| **Correct aggregation** | Are numbers being double-counted from A and B? | Compare raw queries against a deduplicated baseline |
| **Recovery** | How long until the system returns to normal? | RTO measured in drills, not merely Pod Ready |

**Successful failover at one layer does not prove the others succeeded.** For example, Grafana may still return HTTP 200 while a chart is missing 10 minutes of data; that achieves **query availability without data completeness**.

## 5. Failure Domains: Avoid HA Sharing a Single Point of Failure

Both replicas should differ across the dimensions that could bring them down simultaneously:

| Scope | Failure Examples | Mitigation |
|---|---|---|
| Process/Pod | Crash, OOM, bad startup flags | Independent replicas, proper readiness/liveness probes |
| Node | Reboot, disk full, kernel/network failure | Anti-affinity, separate PVs/disks, placement on distinct nodes |
| Availability zone | Power/zone loss | Topology-aware Pod and storage placement |
| Cluster control plane | API server outage or bad rollout | Ensure scrapers keep running when API is impaired; recovery plan |
| Network path | Both share one failing NAT/proxy/DNS path | Redundant paths, tested from each replica |
| Credentials/expiry | Shared scrape/remote token expires | Secret rotation, staging tests, expiry alerts |
| Configuration | Bad rule/relabel/selector deployed to both A/B | Canarying, validation, phased rollout and rollback |
| Receiver/query | Both A and B healthy, shared remote backend down | Dedicated query/receiver HA; focus on shared dependencies |
| Operator/automation | Controller rolls out two Pods with the same broken image/args | Version pinning, change windows, and emergency rollback |

**Anti-affinity is a helpful prerequisite, not proof of HA.** Two Pods on separate nodes inside the same AZ, behind the same storage gateway, or sharing the same network path to targets still suffer from **correlated failure**.

## 6. Two Independent Replicas: Illustrative Configuration

Suppose both A and B scrape the same exporter targets and use the same rule files, while carrying **distinct external replica labels**.

**Prometheus A — primary config:**

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-eu1
    prometheus_replica: a

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
            - alertmanager-3:9093
```

**Prometheus B:** uses **the exact same configuration above** except:

```yaml
global:
  external_labels:
    cluster: production-eu1
    prometheus_replica: b
```

This snippet shows **only the difference**, not a complete standalone config file for B: B must include the exact same `scrape_configs`, `rule_files`, and Alertmanager list as A, while using its own `storage.tsdb.path`/volume at startup. To prevent configuration drift, render A and B from a single reviewed template and diff only the fields permitted to differ.

### 6.1. Role of `external_labels`

`cluster` identifies the same logical cluster/data group; `prometheus_replica` identifies distinct replicas for querying or remote storage. External labels are applied when communicating with external systems such as remote storage, Thanos sidecar, or federation; they **do not automatically appear on every local instant-vector query**.

If A and B share **both** the same `cluster` and the same `prometheus_replica`, backends may fail to tell the two sources apart. If you assign different `cluster` values to two replicas of **the same cluster**, the query layer may treat them as **two separate clusters** and skip deduplication.

### 6.2. Why `alert_relabel_configs` Drops the Replica Label

In this example, both Prometheuses evaluate the same rule against the same targets and share `cluster`. The external label `prometheus_replica` makes outbound alerts differ, causing Alertmanager to treat them as **two separate alert instances**.

`alert_relabel_configs` runs **after external labels are attached**, so:

```yaml
alert_relabel_configs:
  - action: labeldrop
    regex: prometheus_replica
```

ensures both alerts share an identical identifying label set **before delivery**. Do not drop `cluster` if alerts with the same name from different clusters represent truly distinct incidents. And **never apply `labeldrop` inside `metric_relabel_configs`** just to deduplicate alerts: that alters TSDB/metric labels and is not equivalent to alert-only relabeling.

### 6.3. Separate Storage at Startup

```bash
# Example lab startup for A and B; requires separate configs, ports, and data paths.
prometheus \
  --config.file=/lab/prometheus-a.yml \
  --storage.tsdb.path=/lab/data-a \
  --web.listen-address=127.0.0.1:9090

# Another terminal:
prometheus \
  --config.file=/lab/prometheus-b.yml \
  --storage.tsdb.path=/lab/data-b \
  --web.listen-address=127.0.0.1:9091
```

These commands are strictly for a **lab** environment with prepared configs and write permissions. **Never** point both `--storage.tsdb.path` flags at the same directory. Running on the same host only demonstrates process-failure behavior; it **does not** prove node- or zone-level HA.

## 7. HA Is Not Primary/Standby Leader Election

Active-active Prometheus A/B collection needs no leader-election mechanism to scrape:

```text
T0: A scrapes every 15s; B also scrapes every 15s.
T1: A goes down; B keeps scraping on schedule without waiting for promotion.
T2: A returns; A resumes scraping while B continues scraping.
```

"Failover" means several distinct things here:

- **At the ingestion layer:** no scrape-ownership transfer is needed if the other replica has been scraping all along.
- **At the query layer:** the query endpoint/aggregator must shift to B's data when A is lost.
- **At the notification layer:** the Alertmanager cluster must keep receiving alerts from B and routing them.
- **At storage recovery:** A **does not** automatically fill its historical gap; you must query B, query the long-term backend, or run a controlled backfill.

**Never design a test that waits for a Prometheus leader to change state**, because no consensus leader exists to switch in this basic HA model.

## 8. Is a Simple Load Balancer Enough for Query HA?

An LB can detect that A is down and route new requests to B:

```text
Grafana ──LB──┬─ Prometheus A (10-minute data gap right after restart)
              └─ Prometheus B (complete data across the same 10 minutes)
```

Once A restarts cleanly, the LB can send one request to A and the next request to B. The result:

- Dashboards **jump or show gaps** depending on which backend answered.
- `increase`/`rate` expressions across the two sources have slightly different timestamps and scrape jitter.
- A single query hitting A **is not automatically merged** with B's data.
- A `/api/v1/query_range` request hits one specific backend and cannot backfill that backend's gaps.

**Sticky sessions** can reduce flicker on refresh, but they do not provide HA deduplication or data completeness. An LB remains useful for **HTTP availability**, not as a replacement for a unifying query layer.

### 8.1. When Is LB + Sticky Sessions Acceptable?

For dashboards that do not require merged historical data where operators understand each replica is an independent source, sticky sessions can serve as a limited workaround. Document it explicitly as **"best-effort query HA; failover gaps are possible"**, never advertising it as a replicated TSDB.

### 8.2. Why Querying Individual Replicas Can Differ Even Without an Outage

Both replicas scrape the same targets, but **not at the exact same instant**: response timing, scrape jitter, transient network errors, target labels, and local rule evaluation state can differ. Consequently, the two TSDBs hold **samples at different timestamps and values**, especially for fast-changing metrics or counter resets. Direct A-vs-B queries are not a test of "two byte-identical copies."

## 9. Query Layer With HA Dedup: What Problem Does It Solve?

A query layer such as **Thanos Querier** queries multiple Prometheus replicas (via Thanos sidecar/StoreAPI) and performs **deduplication by replica label**. Instead of forwarding each request solely to A or B, Querier pulls required data from both sources and **merges corresponding series** using its configured algorithm.

```mermaid
flowchart LR
    P["Grafana / API client"] --> Q["Thanos Querier: merge + dedup"]
    Q --> SA["Thanos sidecar A / StoreAPI"]
    Q --> SB["Thanos sidecar B / StoreAPI"]
    SA --> A["Prometheus TSDB A"]
    SB --> B["Prometheus TSDB B"]
```

Conceptual Thanos Querier configuration example:

```bash
thanos query \
  --http-address=0.0.0.0:9090 \
  --endpoint=sidecar-a:10901 \
  --endpoint=sidecar-b:10901 \
  --query.replica-label=prometheus_replica
```

**This illustrates how the query layer is wired**, not a complete production deployment guide: sidecars, endpoint DNS/TLS, labels, and API compatibility must all be in place. Each Prometheus carries external labels `cluster=production-eu1` and `prometheus_replica=a` or `b` accordingly.

### 9.1. Deduplication Happens at Read Time, Not via Data Replication

A service-level series emitted by two replicas can look like:

```text
http_requests_total{cluster="production-eu1",
                    service="checkout",
                    prometheus_replica="a"} 1000

http_requests_total{cluster="production-eu1",
                    service="checkout",
                    prometheus_replica="b"} 1001
```

Once Querier knows `prometheus_replica` is the **replica label**, it can merge both streams and use B's data across the interval A missed. This does **not** update A with samples for the missed timestamps. Querying TSDB A directly still shows the gap.

### 9.2. Skipping Deduplication Causes Double Counting

Suppose each replica scrapes the same service traffic and records a rate of ~100 req/s. If the raw result contains:

```text
{cluster="production-eu1",prometheus_replica="a",service="checkout"} 100
{cluster="production-eu1",prometheus_replica="b",service="checkout"} 100
```

Then:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

can yield ~200 req/s **when querying a non-deduplicated HA source**, even though real traffic is ~100 req/s. Ensure **HA deduplication occurs properly at the query layer or receiver before aggregation** (depending on the product/architecture). Do not solve this by blindly applying `max` across all sources, because `max` does not preserve semantics across all metric types, counter resets, and shard splits.

### 9.3. Testing Deduplication On and Off

Some query layers such as Thanos Querier accept a `dedup` parameter in the query API. In a **lab environment running Thanos**, run the same selector with deduplication off and on:

```bash
curl -sS --get 'http://querier-lab:9090/api/v1/query' \
  --data-urlencode 'query=http_requests_total{service="checkout"}' \
  --data-urlencode 'dedup=false'

curl -sS --get 'http://querier-lab:9090/api/v1/query' \
  --data-urlencode 'query=http_requests_total{service="checkout"}' \
  --data-urlencode 'dedup=true'
```

This is a **Thanos Query endpoint feature**, not a standard parameter that local Prometheus Server instances are required to support. Expected behavior (with two properly labeled HA sources): **dedup off → two series; dedup on → one logical series**. Inspect the actual data and series identities before concluding: two replicas with mismatched scrape coverage can legitimately yield distinct series.

### 9.4. Deduplication Does Not Guarantee Perfect Data

- If **both A and B stop scraping** over the same period, Querier cannot synthesize samples from nothing.
- If external labels are misconfigured, Querier may either merge two independent sources **that must stay separate** or fail to recognize matching replicas.
- If one source goes stale, gets network-blocked, or has clock skew, results can differ from expectations.
- Thanos provides multiple deduplication/merging strategies; algorithms may prefer one source and fall back after a delay to avoid rapid replica flapping.
- Deduplication **does not replace HA for Querier or StoreAPI itself**, nor does it provide long-term durability without an appropriate storage backend and backups.

### 9.5. Querying by `region` vs. by `replica`

`region`/`cluster` are typically **business/source partitions** that must remain distinct in queries. `prometheus_replica` is the **HA identity** used for deduplication. Never configure `region` as the replica label if each region scrapes distinct traffic: Querier would merge away cross-region data and undercount total traffic.

## 10. Federation Does Not Automatically Solve All HA Problems

Hierarchical federation allows an upper-tier Prometheus to scrape metrics from lower-tier Prometheuses via `/federate`. However, if the parent scrapes **both HA replicas** without selection or deduplication rules, data can still **duplicate**.

| Architecture | When A Goes Down | What Is Still Needed |
|---|---|---|
| Parent federates only A | Parent loses A's data during outage | Switch target to B or add failover |
| Parent federates both A+B | Data continues from B | Distinguish replicas and avoid double counting |
| Parent federates via LB over A/B | Requests hit a single backend | Gaps/jitter on switch, not a true merge |
| Thanos Querier with HA dedup | Bridges gaps from B | Proper replica label config and StoreAPI reachability |
| Remote-write backend with HA tracking | Drops duplicates at ingestion | Enable/verify matching producer/receiver HA policy |

**Do not confuse "aggregated data" with "replicated data."** A recording rule on a parent computing `sum by(service)` across two undeduplicated replica streams will **double** the sample rate. Proper practice is verifying data lineage and HA identity before aggregating.

## 11. Does Remote Write Automatically Deliver Storage HA?

Both A and B can `remote_write` to a shared backend:

```text
Prometheus A ──remote_write──┐
                              ├── Central Receiver / TSDB
Prometheus B ──remote_write──┘
```

This creates **two write streams** from parallel scrape sources. The backend must decide:

- Does it accept both streams as separate series with distinct labels?
- Does it perform **ingestion-time HA dedup/tracking** per cluster/replica pair?
- Does it reject duplicate or out-of-order samples for the same labelset?
- Are quotas, tenants, and throttling sized for two writers?
- What durability, replication, and retention guarantees apply?

Backends such as Mimir, Cortex, Thanos Receive, and managed metrics services differ in their HA, deduplication, storage, and multi-tenancy models. **Never assume every remote receiver includes an HA tracker or automatically deduplicates.** Read the specific product/version docs and test end-to-end.

### 11.1. Remote Write Does Not Turn Local TSDB Into a Distributed TSDB

Remote write reads newly ingested data and ships it over WAL queues, shards, and batches to the receiver. Successfully pushing to a receiver does **not** mean A and B share local WAL or blocks. If the receiver suffers a prolonged outage, backlogs, WAL retention limits, and missing backend data remain real risks. Always **separate local HA goals** from **central storage durability goals**.

### 11.2. Do Not Accidentally Drop Replica Identity

```yaml
global:
  external_labels:
    cluster: production-eu1
    prometheus_replica: a
```

The `prometheus_replica` label tells the backend or query layer which source produced the data. If `write_relabel_configs` drops or overwrites this label without an alternative HA-tracking mechanism, the backend can encounter colliding label sets or fail to deduplicate properly. Conversely, if raw metrics already contain a label with the same name, external labels **do not always overwrite it**; verify the actual labels arriving at the receiver.

## 12. Alerting HA: Two Prometheuses Sending Alerts to Alertmanager

Both Prometheus replicas **evaluate rules independently**. Recommended practice is configuring each Prometheus to send alerts to **every Alertmanager instance** in the cluster rather than through a single load balancer:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
            - alertmanager-3:9093
```

When A goes down, B keeps evaluating rules and sending alerts (provided B has sufficient data). Alertmanager peers exchange silences and notification state over **gossip** to curb duplicate notifications. However, **Alertmanager HA does not sync Prometheus alert-rule pending state** and **does not replicate metrics TSDB**.

### 12.1. Alertmanager Cluster Is Not a Consensus Quorum

Alertmanager HA does not require a Raft leader to dispatch notifications. Its documentation describes a **fail-open** model: during a network partition or split-brain, it prioritizes **not dropping critical alerts**, accepting potential **duplicate notifications**. The goal is **at-least-once delivery**, not an exactly-once guarantee under every failure.

**Never set "strictly one email under every network partition" as an absolute HA criterion.** Practical acceptance criteria allow bounded duplicates or rely on downstream idempotency while preventing missed critical pages.

### 12.2. Losing an Alertmanager Peer

```text
Prometheus A ──alert──► AM1, AM2, AM3
Prometheus B ──alert──► AM1, AM2, AM3

AM1 down:
  AM2/AM3 still receive and dispatch alerts.
  Silences/notification state remain shared within the cluster per protocol.
```

However, if Prometheus is configured to send only to AM1 via a non-redundant endpoint, Alertmanager HA is not being leveraged properly. Verify the actual Alertmanager target list and peering health, not just Pod counts.

### 12.3. Losing One Prometheus Can Affect Alert Timing

A rule with `for: 5m` must observe the condition continuously for 5 minutes **per individual process**. A and B evaluate on slightly offset schedules; if A dies, B may be in `pending` or `firing` according to its own timeline. Never promise millisecond-exact preservation of `for` state across failover. Test real alerts in the lab and measure notification timing.

### 12.4. Alert Identities Must Match

Keep `cluster` distinct when sources represent separate clusters; drop the replica label on the **alert path** using `alert_relabel_configs` when two HA replicas should produce the same alert identity. If B uses a different rule name, severity, or service label than A, Alertmanager treats them as different alert instances; gossip cannot fix label mismatches.

## 13. Self-Monitoring Layer: Who Detects When Prometheus Vanishes?

A Prometheus instance cannot evaluate its own rules **after its process stops**. This becomes especially dangerous if both replicas go down together:

- `up{job="prometheus"}==0` inside A cannot run once A is dead.
- B can detect A's loss if **B scrapes A** and target A stays in discovery.
- Yet if both A and B die together, you need an **independent monitor** outside the pair.

Design:

```mermaid
flowchart LR
    X["External Prometheus / blackbox"] --> A["Prometheus A /-/ready + metrics"]
    X --> B["Prometheus B /-/ready + metrics"]
    X --> Q["Global Querier / health"]
    X --> AM["Alertmanager peer health"]
```

The **external monitor** can be a third Prometheus in a separate failure domain, an external blackbox/exporter probe, or a standalone monitoring service. Choose based on acceptable blast radius and risk.

### 13.1. `up` Alone Cannot Detect Targets Dropped From Discovery

`up{job="prometheus-ha"}=0` indicates a target is in the scrape list whose scrape failed. If the target disappears completely from service discovery or a selector breaks, the `up` series can **vanish** instead of writing a new 0 sample. Pair it with an expected inventory, an explicit static target list, `absent()`, or external blackbox checks.

### 13.2. Example Alert for Missing Replica

On an **independent** monitor holding a fixed list of two targets (A and B):

```yaml
groups:
  - name: external-prometheus-ha-monitor
    rules:
      - alert: PrometheusHAReplicaUnavailable
        expr: |
          (
            sum(up{job="prometheus-ha"} == bool 1)
            or vector(0)
          ) < 2
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Fewer than 2 healthy Prometheus replicas"
          description: "Inspect targets A/B and coverage; do not treat this as a query dedup test."
```

In this example **expected=2 is fixed**, and each target emits one `up` series. If the job spans multiple clusters or many exporter targets, filter and count per group accurately rather than applying a global threshold of 2. Adding `or vector(0)` keeps complete sample loss from being misread as "no data, do not fire"; the independent monitor must itself remain able to evaluate and dispatch alerts.

### 13.3. Separate Liveness From Data Completeness

`/-/ready` returning HTTP 200 only states that the process can serve API traffic per its readiness check. It does **not** prove all targets are scraped completely, TSDB has no missing samples, or global query-layer deduplication works properly. Combine application synthetic series, scrape success, query freshness, and expected target checks.

## 14. Prometheus Operator: `replicas` Differs From `shards`

Per the Prometheus Operator API:

- `spec.replicas` is **the number of replicas per shard** for HA within each shard.
- `spec.shards` is **the number of target partitions** to scale horizontally.
- The total number of Prometheus Pods managed by the Operator in the standard model is **`replicas × shards`**.

```yaml
# Illustrative CRD snippet, not a complete production manifest.
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
spec:
  replicas: 2
  shards: 3
```

Conceptually this creates **6 Prometheus Pods**, arranged as **3 shards** with **2 replicas** each. Each shard scrapes its assigned subset of targets; the two replicas inside the same shard **scrape overlapping scope for HA**.

```text
Shards                Replicas                       Pod Count
shard 0       prometheus-0-a, prometheus-0-b          2
shard 1       prometheus-1-a, prometheus-1-b          2
shard 2       prometheus-2-a, prometheus-2-b          2
Total                                                 6
```

**Never assume all 6 Pods scrape every target.** Operator sharding distributes targets via discovery labels and specific configuration; inspect each shard's generated config and live targets.

### 14.1. Scaling Replicas Does Not Scale Global Ingestion Capacity

Increasing `replicas: 1 → 2` for a single shard roughly **doubles scraping work** across the same target set for redundancy. It does not split series counts per replica in half. With expensive exporters or tight quotas, measure the extra load imposed on exporters and the network.

### 14.2. Scaling Shards Splits Load While Making Queries Harder

Increasing `shards: 1 → 3` partitions targets across shards to cut Head size and cardinality **per process**, yet global queries must now merge data **across all three shards**. This is still not a replicated TSDB. Losing every replica of shard 1 costs coverage for shard 1's targets even while shards 0 and 2 stay healthy.

### 14.3. Changing Shards Requires a Migration Policy

Operator documentation notes that changing shard counts alters target distribution **without automatically migrating historical TSDB blocks** between old and new shards. Scaling shards down can drop query access to history residing on removed shards unless a retention or query-layer strategy preserves them. Some Operator versions offer **shard retention** options via feature gates/policies; verify your exact API version rather than assuming the feature exists.

### 14.4. Anti-Affinity and Storage

Operator and Kubernetes support anti-affinity, topology spread constraints, and StatefulSets, yet you must verify that **each Pod binds a separate PVC/TSDB path** and actual node placement is spread out. Writing `replicas: 2` in YAML does not prevent two Pods from landing on the same node if scheduling rules are misconfigured.

## 15. HA and Scalability Are Two Orthogonal Axes

| Architecture | High Availability | Ingestion Load Sharing | Global Querying |
|---|---|---|---|
| 1 Prometheus Server | Single point of failure | No | Within local scope |
| 2 replicas scraping identically | Tolerates loss of one replica | **No** reduction per process | Needs query layer or backend selection |
| 3 shards, 1 replica each | No redundancy if a shard fails | Splits target load | Requires query aggregation |
| 3 shards × 2 replicas | Redundancy within each shard | Splits load by shard | Requires merge **and** HA dedup |
| 2 replicas + remote write | Collection redundancy | Does not necessarily split load | Depends on receiver/query architecture |
| Thanos sidecar + Querier | Improves query completeness | Does not directly reduce scrape load | Provides merged/deduped querying |

**Do not swap `replicas` for `shards` and call it "more HA."** Shards solve capacity, while replicas solve availability within a shard; combining them requires compatible querying and operations.

## 16. Define Failover Criteria Before Running Tests

Every verification case must record its **starting baseline**, **injected fault**, **supporting evidence**, **acceptance thresholds**, and **recovery/rollback procedure**. Never ask merely "did B survive a restart?"

| Component | Example Lab Pass Criterion | What Not to Assume |
|---|---|---|
| Scraping | B keeps `up=1` for critical targets throughout A's outage | Local TSDB A has no gap |
| Query availability | Global Querier returns B's data while A is unreachable | Any arbitrary single backend has complete history |
| Query completeness | No gap in synthetic metric via global query from losing A alone | Both A and B hold byte-identical timestamps |
| Deduplication | Duplicated workload scrape appears as one logical source | Every backend deduplicates automatically |
| Alerting | B keeps evaluating alerts and AM peers dispatch notifications | Exactly-once notification under all conditions |
| Recovery | A restarts and resumes scraping and rule evaluation | A automatically backfills the 10 missed minutes |
| Storage | A's data survives a process restart on the same PVC | Survives losing node + disk + PVC together |
| Failure domain | Losing one node/zone does not stop both replicas | Protected against shared config mistakes |

### 16.1. Record RPO and RTO per Service

- **RPO (Recovery Point Objective):** acceptable data loss per business requirements. On local A, a 10-minute scrape outage typically leaves an **unfilled 10-minute gap** inside A. On a **global A+B query**, observed RPO can be much lower if B scraped continuously and is queried properly.
- **RTO (Recovery Time Objective):** time until the desired capability recovers; measure **HTTP querying**, **meaningful data return**, and **alert delivery** separately rather than Pod `Running` phase alone.
- **Detection time:** how long until the external monitor detects A is down?
- **Failover gap:** was data truly lost in the global view, or only delayed by a scrape/refresh cycle?

**RPO/RTO for distributed monitoring is never a single number** when capabilities depend on different failure domains and dependencies.

### 16.2. Example Numerical Targets (Drill Only)

```text
Scrape interval:                   15s
Synthetic Counter exporter:        increments steadily at 1/s
Duration of A outage:              5 minutes
Global query availability target:  recovers in <=60s after query layer detects A down
Alert delivery target:             <=3 minutes after observable firing condition
Global view data-loss target:      not missing the entire 5 minutes while B is healthy
```

Thresholds like **<=60s** and **<=3 minutes** are drill assumptions, not Prometheus/Thanos guarantees or universal SLO defaults. Choose values based on monitoring criticality, timeouts, query-layer caches, and Alertmanager routing configuration.

## 17. Preparing an HA Lab Without Production Kubernetes

A safe lab can run Prometheus A and B as **two processes with separate TSDB directories**, an exporter generating a steadily incrementing counter, and a third monitoring service or Thanos Querier if testing a merged view.

### 17.1. Sample Test Dataset

Exporter output:

```text
# HELP lab_events_total Total generated events
# TYPE lab_events_total counter
lab_events_total{service="demo"} 12345
```

This is sample exposition text. In a lab, use a real exporter whose counter rises over time; serving a static file stuck at `12345` will not verify continuity or rate calculation.

Required observations:

- Both A and B scrape `lab_events_total` and `up{job="lab-exporter"}`.
- Each process has its own data path, port, and instance identity.
- If using a query aggregator, `cluster` matches while `prometheus_replica` differs.
- A and B scrape identical target sets with no relabeling drift; logs are collected for both.
- A clean procedure exists to stop **only A** and restore A without touching the exporter or B.
- An **independent vantage point** records time series and health state for both.

### 17.2. Validate Configs Before Running

```bash
prometheus --version
promtool check config /lab/prometheus-a.yml
promtool check config /lab/prometheus-b.yml
```

The two configs must intentionally differ in `global.external_labels.prometheus_replica`, web listen address, TSDB path, and lab endpoint details; they **must not differ** in scrape scope or rule selectors when modeling full HA duplicate scraping.

### 17.3. Why You Cannot Share `localhost` Across Kubernetes Pods

Inside two containers in separate Pods, `127.0.0.1` refers only to each Pod's own loopback network namespace, not the peer replica. Hostnames like `prom-a:9090` and `prom-b:9090` are **hypothetical lab service DNS names**; verify actual Kubernetes Services or port-forwards before using them.

## 18. Baseline Before Fault Injection

**T0** must capture both A and B healthy, any query layer healthy, and application targets reporting `up=1`. Save outputs from each source individually:

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="lab-exporter"}'

curl -sS --get 'http://127.0.0.1:9091/api/v1/query' \
  --data-urlencode 'query=up{job="lab-exporter"}'
```

Query the Counter and its rate:

```promql
lab_events_total{service="demo"}
```

```promql
rate(lab_events_total{service="demo"}[5m])
```

Wait at least **multiple scrape intervals** before inspecting `rate`: a counter with only one sample in the window cannot yield a rate estimate.

### 18.1. Capture `query_range` to Prove Continuity

```bash
# Use Unix timestamps for start/end matching the actual recorded lab window.
# The numbers below only illustrate API syntax and must be replaced with real times.
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_events_total{service="demo"}' \
  --data-urlencode 'start=1800000000' \
  --data-urlencode 'end=1800000600' \
  --data-urlencode 'step=15s'
```

**Distinguish API `step` from scrape interval:** `step=15s` defines the timestamps at which the query expression is evaluated; it **creates no new samples**. A range query using an instant selector can return stale-free older values via lookback; to check true freshness, inspect **sample timestamps** and `timestamp(...)`, not just point counts in Grafana.

### 18.2. Record the Baseline Table

| Checkpoint | Source | Query HTTP | `up{job="lab-exporter"}` | Counter Timestamp | Alert Firing? |
|---|---|---|---|---|---|
| T0 | A | *Measured* | *Measured* | *Measured* | *Measured* |
| T0 | B | *Measured* | *Measured* | *Measured* | *Measured* |
| T0 | Global Querier | *Measured* | *Measured* | *Measured* | *Measured* |

If no global query layer exists, state explicitly **"unified view not deployed"**; never claim full query failover just because two URLs (A and B) exist.

## 19. Simulating A Down: Only in a Lab or Approved Scope

**Never stop processes, delete Pods, or inject network partitions in production without change approval, a rollback plan, and an owner.** In a lab, you may stop **only manually launched process A**; the exact command depends on how it was started.

```bash
# In the terminal running lab Prometheus A:
# Press Ctrl+C to send SIGINT and stop process A gracefully.
# Leave Prometheus B and the exporter running.
```

Then observe:

1. **A's query endpoint** becomes unreachable or fails readiness.
2. **B's endpoint** still serves queries and continues appending `lab_events_total` samples.
3. **Global Querier** continues returning the metric from B if reachable and deduplication is configured properly.
4. **External monitor** detects A is down within the detection SLO.
5. **Alerting:** if an alert condition is firing, B keeps sending alerts to Alertmanager.
6. **Event log:** record `T_fail`, `T_detect`, `T_global_healthy`, and any failed batches or queries.

### 19.1. Avoid Injecting False Shared Failures

If the exporter shares a process or node with A and stops alongside A, B also loses the target—turning the drill away from **"losing only Prometheus A."** The exporter must run independently.

### 19.2. Querying B While A Is Down

```bash
curl -sS --get 'http://127.0.0.1:9091/api/v1/query' \
  --data-urlencode 'query=lab_events_total{service="demo"}'
```

The counter keeps climbing on B; if B's endpoint returns HTTP 200 with an **empty** vector because of a scrape or selector bug, the test **fails**.

### 19.3. Do Not Manually Sum A and B Without Deduplication

Never manually sum:

```promql
sum by (service) (
  rate(lab_events_total[5m])
)
```

over a backend holding **two equivalent sources** without HA deduplication: the result will roughly double. Use a query layer configured with replica labels and test `dedup=true/false` (if supported by the product) to verify.

## 20. Recovering A: Data Continuity Is Not Query Availability

Once the outage window ends, restart **A** using the **same TSDB path A** (not B's). Verify:

1. A detects and replays its local WAL according to A's own WAL.
2. A returns HTTP 200 again with pre-outage history plus new post-restart data.
3. **The period when A was off** contains no newly added samples, unless a specialized external backfill mechanism was configured.
4. B retains continuous samples across that entire interval.
5. Global Querier continues showing a single logical series if HA deduplication works.
6. Service traffic does not suddenly double when A comes back.
7. Alerts, silences, and notification routing do not flap unexpectedly outside policy.

### 20.1. Illustrative Gap Window

```text
A:
08:58 ● ● ● ●
08:59 ● ● ● ●
09:00 -- A down --
09:01 [no writes]
09:02 [no writes]
09:03 [no writes]
09:04 -- A up --
09:05 ● ● ● ●

B:
08:58 ● ● ● ●
08:59 ● ● ● ●
09:00 ● ● ● ●
09:01 ● ● ● ●
09:02 ● ● ● ●
09:03 ● ● ● ●
09:04 ● ● ● ●
09:05 ● ● ● ●
```

**An instant selector with lookback can carry an old sample forward temporarily if no staleness marker exists**; a `query_range` checking values alone can make a chart appear unbroken. To prove **no new samples were recorded**, inspect timestamps, `count_over_time` over the source range, and test over windows extending past the lookback delta. Never take "an unbroken line chart" as definitive proof.

### 20.2. Distinguishing Local History Loss From Temporary Unqueryability

- While A is down, **HTTP endpoint A is unavailable**.
- After A returns, the query endpoint works, yet **samples from the outage remain missing in A**.
- B and the global query layer can deliver superior **data completeness** if B collected cleanly.
- If both A and B were down, the system holds no samples for that window; no query layer can reconstruct them.

**Never conclude that TSDB A "healed its own history" just because a shared Grafana datasource shows a continuous line.** Grafana may be reading B or a deduplicated view.

## 21. Testing Each Failover Layer Separately

| Injected Fault | What Must Continue | What Cannot Be Expected Automatically |
|---|---|---|
| Stop process A | B scrapes and dispatches alerts | Local A gaining samples while stopped |
| Stop A, query via LB | HTTP queries fail over to B | LB merging B's data back into A |
| Stop A, query via Querier | B supplies data; dedup view bridges A's gap | Querier copying blocks from B to A |
| Stop Thanos sidecar A | Querier can still read B | A's TSDB fixing the broken sidecar |
| Stop Alertmanager peer 1 | Remaining peers dispatch notifications | Exactly-once delivery under a gossip partition |
| Network partition A ↔ target | B still scrapes over an independent path | A automatically proxying scrapes through B |
| Loss of node hosting A | B still runs on another node | A's PVC being cloned from B |
| Loss of entire AZ hosting A/B | Monitoring continues only via another cluster | Two replicas in the same AZ surviving a zone outage |
| Remote write receiver down | Local A/B TSDBs continue operating | Remote backend immediately holding samples or replaying forever |
| Shared bad config on A/B | Canary/rollback limits blast radius | Both replicas fixing identical YAML mistakes themselves |

### 21.1. Single Faults vs. Correlated Faults

Inject **one fault at a time** to prove basic failover. Then separately test critical **correlated failures**: losing an entire node pool, a shared auth secret, DNS, or a bad release rollback. Network partitions and zone-loss drills require proper recovery capability and explicit approvals.

### 21.2. Do Not Turn Production Into a Chaos Playground

Showing a test command in a lesson does not authorize running `kubectl delete pod` or blocking production networks. Use a representative staging or lab environment tolerant of synthetic traffic with clean recovery. When production validation is warranted, use a change window with the observability owner and tightly bound the blast radius.

## 22. Measuring RTO and Freshness Accurately With Timestamps

Suppose A goes down at `T_fail` and global queries continue returning data from B. Quantify:

```text
T_fail          : timestamp when process A stops serving/scraping
T_detect        : external monitor reports A down
T_global_ok     : global query returns accurate data from B
T_A_restart     : process A starts again
T_A_scrape_ok   : A completes a successful scrape again
```

Measured delays:

```text
Detection delay       = T_detect - T_fail
Global query recovery = T_global_ok - T_fail
A collection recovery = T_A_scrape_ok - T_A_restart
```

These formulas are **measurement definitions**, not guarantees that Prometheus meets any specific numbers.

### 22.1. Checking Freshness of a Series

```promql
time() - timestamp(up{job="lab-exporter"})
```

This expression uses the **timestamp of the sample selected by the query**; once the series turns stale or exits lookback, the series **disappears** rather than producing an infinitely growing delay. Pair it with alerts checking for expected series being **missing/absent**.

### 22.2. Do Not Confuse Counter Values With Timestamps

`lab_events_total` rising from 10,000 → 10,100 proves the exporter generated more events, yet if Prometheus did not scrape for 5 minutes, that increase appears as a single step jump **once scraping resumes**. A Counter value alone does *not* prove Prometheus captured samples continuously between reads.

To verify sample continuity and check for gaps, use:

```promql
count_over_time(
  lab_events_total{service="demo"}[5m]
)
```

This returns the count of **actual raw samples inside the range vector** at evaluation time, not event counts. With steady 15s scrapes, 5 minutes contains roughly 20 samples depending on window boundaries and jitter; losing a couple of scrapes does not automatically mean total monitoring blindness.

### 22.3. Classifying Gaps

| Gap Type | Symptom | Automatically Bridged by Query Dedup? |
|---|---|---|
| A process down, B scrapes cleanly | Gap only in A | **Can be bridged in queries** using B |
| Exporter down, both A/B fail scrapes | Concurrent `up=0`; app metrics stale | No real data exists to fill |
| Network failure only A→exporter | Gap in A; B receives data | Query dedup can use B |
| Query layer only sees A | Global query loses B despite healthy B | No; fix StoreAPI/discovery |
| Both A/B lose local TSDB | Both local histories lost | Query dedup cannot invent data |
| Remote receiver backlog after outage | Remote freshness lags | Backend queries lag; not a local TSDB HA property |

## 23. Dashboards Proving HA Actually Works

A good HA dashboard separates **individual replicas** from the **logical cluster view**. Minimum panels:

| Panel | Data Source | How to Interpret |
|---|---|---|
| Prometheus A/B scrape health | External monitor `up` | Is each replica's endpoint reachable? |
| HTTP readiness A/B | Blackbox/Service probes | Are API endpoints responding? |
| App scrape `up` per A/B | Direct query to each replica | Which replica is still scraping targets? |
| App sample freshness | Per-replica timestamp metrics | Are fresh samples arriving on schedule? |
| Query availability | Thanos Querier / global API | Are global requests succeeding? |
| Dedup on/off series count | Query layer | Are two replicas being double-counted? |
| Query errors/latency | Querier / Grafana datasource | Are merges/queries timing out or incomplete? |
| TSDB Head/append rate per replica | Each Prometheus self-metrics | Are processes healthy and appending samples? |
| Alert firing per replica | Rules API/alert metrics | Does B still evaluate rules when A is down? |
| Alertmanager peer health | Cluster/status metrics | Can peers route notifications? |
| Remote-write queue/backlog | If using a remote backend | Are samples lagging or dropping on the remote path? |
| PVC free bytes/disk errors | Node/storage metrics | Do separate volumes have space and healthy I/O? |

### 23.1. Example PromQL on the Independent Monitor

```promql
# External monitor scrapes both A and B under a dedicated job.
up{job="prometheus-ha"}
```

```promql
# Scrape failure ratio per Prometheus over 5m
# (meaningful only while the up series exists).
1 - avg_over_time(up{job="prometheus-ha"}[5m])
```

```promql
# Count of replicas currently scraped successfully.
# Assumes one fixed pair; verify expected inventory separately.
sum(up{job="prometheus-ha"} == bool 1)
```

```promql
# Sample append rate per process scraped by the external monitor.
rate(
  prometheus_tsdb_head_samples_appended_total{
    job="prometheus-ha"
  }[5m]
)
```

**Label warning:** when Prometheus scrapes exporters itself versus when an external monitor scrapes Prometheus A/B, `job` and `instance` labels may differ. Do not copy `job="prometheus-ha"` into another deployment and mistake an empty vector for zero; verify actual labels in your datasource.

### 23.2. Never Sum Both Replicas' Ingestion Metrics as Real Workload Traffic

If A and B both ingest 10,000 samples/s from **the same** workload, summing `rate(prometheus_tsdb_head_samples_appended_total[5m])` yields **20,000 samples/s of combined process work**, not 20,000 **unique application samples/s**. Use that sum when sizing **collector CPU, storage, and network**, never to claim "service traffic doubled."

## 24. Alerting: Independent Signal Set

A proper HA setup alerts on **losing one replica** before losing the pair, and triggers an external alert when **both** become unreachable.

### 24.1. Losing One or Both Replicas

On the external monitor configured with exactly two static targets A and B:

```yaml
groups:
  - name: monitoring-ha
    interval: 30s
    rules:
      - alert: PrometheusHAReplicaDegraded
        expr: |
          (
            sum(up{job="prometheus-ha"} == bool 1)
            or vector(0)
          ) == 1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Only one Prometheus replica is being scraped by external monitor"

      - alert: PrometheusHABothUnavailable
        expr: |
          (
            sum(up{job="prometheus-ha"} == bool 1)
            or vector(0)
          ) == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "External monitor cannot successfully scrape either replica"
```

**Limitation:** if both A and B vanish from discovery while the external monitor stays healthy, `or vector(0)` holds the count at 0 to fire the alert; yet if the external monitor itself goes down, **its rules stop evaluating**. Add an external heartbeat or watchdog channel when strict guarantees are required.

### 24.2. Missing-Data Alerts Do Not Mean Zero Errors Elsewhere

```promql
# Example checking absence of a canary series.
absent(
  lab_events_total{service="demo"}
)
```

This result only states **no matching series exists at query time in that datasource**. It does not prove whether the break lies in scraping, relabeling, TSDB, the query layer, or the remote receiver. The runbook must isolate the stage.

### 24.3. Missing Coverage Alerts in a Sharded Cluster

If one shard loses both replicas, global queries may still return data from the remaining shards. **Never** rely on total `Running` Pods or aggregate series counts to assume all shards have coverage. Monitor **expected shard IDs/target partitions** and verify at least one healthy replica per shard.

## 25. RPO/RTO Differ Across Backups, Remote Storage, and Query Dedup

| Mechanism | What It Protects | Key Limitations |
|---|---|---|
| Identically scraping replicas | Collection and alerting continuity when one process fails | Does not replicate missing data back into the failed replica |
| Durable local PVC | Preserves local WAL/blocks across valid Pod restarts/reschedules | Volume or zone loss can still destroy local data |
| TSDB snapshots/backups | Restores data up to a snapshot checkpoint | RPO equals time since last backup; restore takes RTO |
| Remote write | Ships new samples to an external backend | Queue lag, WAL retention, and receiver HA policy need design |
| Thanos sidecar + object store | Persists historical blocks and serves historical queries | Does not guarantee newly appended samples upload immediately |
| Thanos Querier dedup | Provides a unified query view over HA replicas | Does not repair local TSDB or invent samples if both fail |
| Truly replicated distributed backend | Depending on backend config, improves durability | Must evaluate quorum, consistency, and retention per product |

### 25.1. Example: Snapshots Every 6 Hours

Suppose the last snapshot ran at 12:00 and TSDB A suffers permanent disk loss at 15:00. Without another copy or storage tier, restoring from the snapshot loses **roughly 3 hours of samples written by A after the snapshot** (actual RPO in this example); worst-case scheduled RPO approaches 6 hours. This assumes an intact, readable backup and excludes duplicate data held on B.

If B still retains that history, **global queries can keep displaying it**, yet A's backup is **never automatically updated from B**. You may need to bring A back as a fresh replica collecting from the present rather than importing raw blocks from live B.

### 25.2. Restoring TSDB Is Not Attaching a Shared Volume

When a volume fails:

1. Confirm the surviving replica or remote backend retains data to preserve monitoring continuity.
2. Check whether a valid backup/snapshot exists and verify process recovery policies.
3. Provision the new process with its **own separate volume** and restore using tools matching the Prometheus version.
4. Verify TSDB startup, WAL replay, block metadata, and absence of corruption alerts.
5. Run test queries on the restored instance and compare against the global query view.
6. Maintain data security, retention, and compliance controls.

Never copy live `chunks_head/` or `wal/` directories between two running TSDBs, and never disable locking so two processes write to one directory.

## 26. Calculation Practice — One Replica Fails vs. Both Fail

**Given:**

```text
A job has 40,000 steady series.
Scrape interval for both A and B: 15 seconds.
Each replica owns a separate local TSDB and scrapes completely.
Outage 1: A is down for 10 minutes; B stays healthy.
Outage 2: Both A and B are down for 10 minutes.
```

### 26.1. Roughly How Many Samples/s Does Each Replica Write?

```text
40,000 / 15 ≈ 2,666.7 samples/s per replica.
Combined ingest work across A+B ≈ 5,333.3 samples/s.
Unique logical workload samples ≈ 2,666.7/s.
```

This assumes **one sample per series per successful scrape**, excluding self-metrics, recording rules, native histograms, scrape failures, and churn.

### 26.2. Outage 1: A Down for 10 Minutes

```text
Samples A fails to scrape: ~2,666.7 × 600 = 1,600,000.
Samples B still scrapes: ~1,600,000.
Global query with dedup and healthy B: can preserve continuous coverage.
Local TSDB A after restart: still missing ~1.6 million sample events.
```

**Never assume deduplication automatically copies B's 1.6 million samples back to A.**

### 26.3. Outage 2: Both A and B Down for 10 Minutes

```text
Uncollected logical samples: roughly 1,600,000.
Query layer cannot reconstruct these samples.
An independent third scraper would be a separate source,
not a default property of A/B HA.
```

Logical sample events differ from **combined scrape work across both collectors**: during Outage 2, total A+B ingestion work would have been ~3.2 million sample events, whereas target logical coverage lost ~1.6 million sample events.

### 26.4. RPO Check Questions

1. **Does A automatically recover the missing 10 minutes via B's WAL?** No.
2. **Can global queries stay gap-free in Outage 1?** Yes, if B is queried properly and holds complete data.
3. **Can Outage 2 avoid a gap automatically?** No, unless a third scraper or another ingestion mechanism exists.
4. **Does HA cut each Prometheus's CPU usage in half?** No; A and B still scrape the full duplicate target set.
5. **Do snapshots from A and B share identical block ULIDs?** Do not assume so; each TSDB builds and compacts blocks independently.

## 27. Exercise A — Identifying Real HA Across Four Designs

Compare four options:

**Option A:** Two Pods sharing one PVC and the same `--storage.tsdb.path`.

**Option B:** Two Prometheus Servers scraping the same targets, each Pod with its own PVC on separate nodes, an Alertmanager cluster, and Thanos Querier with HA dedup.

**Option C:** One Prometheus Server with two Kubernetes Services pointing at that single Pod.

**Option D:** Three Prometheus shards with one replica per shard (three Pods total); global queries via Thanos Query.

| Question | A | B | C | D |
|---|---|---|---|---|
| Two valid independent local TSDB writers? | **No** (unsafe shared path) | Yes | No | Yes, but targets split |
| One scraper fails; full scope still collected? | Unreliable | **Possible** | No | **No**, if the failed shard has only 1 replica |
| Reduces ingest load per process? | No | No: still scrapes duplicates | No | Possible: splits targets |
| Unified querying? | Unspecified | Yes, with dedup | No | Yes, but no per-shard redundancy |
| Local TSDB replicated automatically? | No | **No** | No | No |

**Answer:** B represents the standard **collection HA + unified query** design under the stated conditions. Even then, verify real failure domains (are both nodes in the same AZ?), storage durability, receiver/query HA, and matching configs/labels.

### 27.1. Choosing an Architecture for 200,000 Series/Cluster

If each Prometheus can safely handle all 200,000 series, **2 replicas scraping the full scope** deliver HA. If each process is budgeted around ~80,000 series, adding replicas **does not** shrink per-process cardinality; you must use **shards**, add replicas per shard, and merge via a query layer.

Never look at "3 shards × 2 replicas = 6 Pods" and assume cost/CPU automatically halves. Total scrape work remains roughly **2× per logical target**, plus query/dedup overhead.

## 28. Exercise B — Verifying Query Dedup Using Two Replica Labels

Simulated data present at Querier:

```text
http_requests_total{cluster="eu1",service="payments",prometheus_replica="a"} 10000
http_requests_total{cluster="eu1",service="payments",prometheus_replica="b"} 10004
http_requests_total{cluster="us1",service="payments",prometheus_replica="a"} 8000
```

**Step 1:** Verify the query layer has `--query.replica-label=prometheus_replica` and all three sources expose correct external labels.

**Step 2:** When querying **without dedup**, confirm all three source series remain distinct by `cluster` and `prometheus_replica`.

**Step 3:** When querying **with dedup**, expect two logical groups (`eu1/payments` and `us1/payments`), not a single merged EU+US group.

**Step 4:** To compute combined traffic across both clusters, query rate and `sum` **after deduplication**:

```promql
sum by (service) (
  rate(http_requests_total{service="payments"}[5m])
)
```

**Warning:** sample Counter numbers like 10,000 / 10,004 / 8,000 are single snapshots; you cannot derive req/s rates from one sample. Real tests require multiple samples with real data-source timestamps.

### 28.1. Checking Broken Label Contracts

If one replica carries `cluster="eu1"` and its peer carries `cluster="europe-1"`, Querier treats them as **two independent sources** because they differ by more than `prometheus_replica`. Conversely, putting `prometheus_replica="a"` on two **different clusters** should not merge them as long as `cluster` differs; omitting cluster labels altogether risks incorrect merges.

**Pass criterion:** prove query dedup merges within an HA group without merging across distinct clusters or shards.

## 29. Exercise C — Alerting HA Is Not Exactly-Once

Assume:

```text
Prometheus A/B:
  Identical HighErrorRate alert rule
  Identical scrape targets / rule expressions
  External labels cluster=eu1, prometheus_replica=a/b
Alertmanager peers: am1, am2, am3
```

### Part A: Identity

**Without `alert_relabel_configs`:** alerts from A and B differ on `prometheus_replica`, producing two alert identities. **With `labeldrop prometheus_replica` on the alert path:** both alerts share the same identity (if all other labels match), enabling Alertmanager deduplication.

### Part B: Losing A

B continues evaluating `HighErrorRate` and sending to peers. **Do not claim B inherits A's `for` state**, since rule state is tracked per process.

### Part C: Losing `am1`

`am2` and `am3` continue receiving and sending notifications as long as the network/gossip cluster functions. No Alertmanager "leader" election is needed.

### Part D: Partitioning `am1` From `am2`/`am3`

By fail-open design, **duplicate notifications** may fire from both sides of the partition; evaluate this as **favoring zero missed alerts over exactly-once delivery**. If downstream workflows cannot tolerate duplicates, the alert receiver should implement deduplication/idempotency.

### Results Table

| Fault | Required Evidence | Appropriate Pass Criterion |
|---|---|---|
| A down | Rule firing on B, notification via AM cluster | No lost alert coverage from losing A alone |
| `am1` down | Alerts reach `am2`/`am3` | Routing continues working |
| Partition between peers | Notification logs and peer health | Duplicates tolerated; do not demand exactly-once |
| Mismatched label edits | Two alert instances instead of one | Fix alert relabeling |
| Both B and A down | External monitor fires alert | Do not expect local rules to fire themselves |

## 30. Exercise D — Distinguishing Process Loss From Storage Loss

TSDB A has 15-day retention and takes a snapshot once per day. B has its own separate TSDB with 15-day retention. What happens in each event?

| Incident | Answer |
|---|---|
| A process restarts, PVC A intact | Local WAL replays and blocks remain; local data can recover |
| Pod A deleted, PVC reattached to right Pod | Can preserve local TSDB depending on storage orchestration |
| PVC A permanently lost | A's data is lost without backups or remote copies |
| PVC A lost, B healthy | Queries can read B, though A does not auto-restore blocks from B |
| Both PVC A and B lost | Must rely on backups or remote storage if available |
| Restore A from yesterday's snapshot | A misses data recorded after the snapshot; does not replay from B |
| Shared PVC written concurrently by A/B | Unsupported for replication/HA and risks data corruption |

**Conclusion:** "2 replicas" **does not replace** backup/restore; "having backups" **does not replace** continuous collection HA. You need both whenever requirements demand both high availability and historical durability.

## 31. Exercise E — Prometheus Operator `shards × replicas` Matrix

Calculate Pod counts and see what survives when one Pod fails:

| `shards` | `replicas` | Total Pods | When One Pod Fails |
|---:|---:|---:|---|
| 1 | 1 | 1 | Entire scrape job can lose coverage |
| 1 | 2 | 2 | Surviving replica keeps scraping the same scope |
| 2 | 1 | 2 | Targets assigned to the failed shard lose coverage |
| 2 | 2 | 4 | The surviving replica of that shard continues |
| 4 | 2 | 8 | Up to one failed replica per shard retains coverage while peers stay healthy |

**Note:** This table assumes proper target sharding, identical scope across replicas within each shard, and no shared failing component. If network access to an exporter is blocked for both replicas of a shard, `replicas: 2` still fails to collect from it.

### 31.1. Safely Changing `shards`

1. Record baseline target counts per shard and total logical targets.
2. Check Operator version, sharding strategy, and custom selectors/`__tmp_hash`.
3. Verify replica count per shard and PV/storage identities.
4. In staging, scale shards up to distribute load and check coverage for unintended gaps or duplicates.
5. Ensure the query layer reaches every shard and deduplicates replicas **only within each shard**.
6. Never scale shards down in production without a plan to preserve historical query access for retired shards.

## 32. Runbook A — One Prometheus Replica Down

**Symptom:** A is unreachable while B remains `Running`/`Ready`.

1. **Confirm the failure:** check external monitor/blackbox probes for A, process/PVC/CPU/OOM logs, and recent deployments.
2. **Verify B:** query B directly, check `up` for application targets, and verify sample freshness.
3. **Verify global queries:** confirm queries still resolve B without getting stuck on A via LB or hitting prolonged StoreAPI timeouts.
4. **Verify HA deduplication:** confirm no duplicate series or doubled traffic figures appear.
5. **Verify Alertmanager:** confirm B keeps evaluating rules, peers receive alerts, and no unexpected silences exist.
6. **Prevent correlated failures:** pause rollouts that might affect B, and verify B's node/zone health.
7. **Restore A:** launch with matching image/config and A's dedicated TSDB path, never B's PVC.
8. **Verify post-recovery:** A resumes scraping, A's local gap is documented, and the global view stays complete.
9. **Postmortem:** review detection delay, query availability, data coverage, notification gaps, and storage root cause.

**Do not:** attach B's PV to A while B runs; `rsync` WAL/Head from B to A; or turn off HA deduplication just to "check whether A has data."

## 33. Runbook B — Global Queries Return Missing or Duplicated Data

### 33.1. Missing Data

1. Verify whether the metric still exists on A or B by querying them directly.
2. Inspect sidecar/StoreAPI health per source, Querier's endpoint list, and network timeouts.
3. Inspect actual `cluster` and `prometheus_replica` external labels.
4. Compare deduplication on vs. off to pinpoint which series group is being merged or dropped.
5. Check query time range, lookback, staleness, and target health.
6. If missing on both A and B, report an **actual data gap** instead of masking it with meaningless zero-fill.

### 33.2. Double-Counted Data

1. Run raw queries with dedup off to see whether both replicas reflect the same logical workload.
2. Check whether Querier's `--query.replica-label` matches the actual replica label name.
3. Verify both sources share `cluster`/`service` and differ properly on the replica label.
4. Ensure you did not accidentally merge **two distinct shards** (they are not HA replicas of one scope).
5. If a remote receiver handles ingest-time HA dedup, inspect its config, tracker state, and out-of-order rejections.
6. After fixing, validate rates, histograms, and SLO numerator/denominator ratios against baseline.

**Do not "fix" with bare `sum without(prometheus_replica)`:** dropping the label inside an aggregation **does not deduplicate samples**—it usually sums both streams together.

## 34. Runbook C — Both Replicas Lost or Alertmanager Partitioned

### 34.1. Neither A Nor B Reachable

Look for **shared** root causes first:

- Do they share a node pool or availability zone?
- Was there a DNS, NetworkPolicy, ingress, or credential-rotation failure?
- Did a rollout push a broken image or config to both replicas?
- Did shared storage/PV capacity fill up?
- Did the entire exporter/target network fail?

Restore at least one **collection** path safely first, then the query layer and alerting. From an SLO perspective, document the data gap rather than assuming samples exist before checking sources, remote storage, or backups.

### 34.2. Alertmanager Split-Brain

Inspect peer membership, health, and logs, remembering that **fail-open can produce duplicate notifications**. Do not try to force Alertmanager into a "single leader" design it does not use. Prioritize restoring network connectivity and ensuring at least one peer can dispatch alerts, while notifying downstream receivers to expect potential duplicates.

### 34.3. Alerting From Outside

A completely down monitoring system cannot fire internal alerts, so an **external monitor/heartbeat** is mandatory for critical observability infrastructure. Ensure its outbound notification path does not depend on the two failed replicas.

## 35. Common Misconceptions and Operational Impact

| Misconception | Reality |
|---|---|
| "Two Pods with identical scrape config form a database cluster." | Two independent collectors with separate local TSDBs |
| "A Kubernetes Service merges A and B metrics automatically." | Services route requests; they do not deduplicate TSDB |
| "Setting `replicas=2` cuts each scraper's load in half." | Each replica scrapes the full target scope |
| "Thanos Querier repairs the replica TSDB that lost data." | Query-time merge/dedup only; does not backfill local storage |
| "Putting two writers on one shared PVC gives storage HA." | Same path does not support concurrent TSDB writers |
| "HA guarantees strictly once-only alerts." | Alertmanager fails open and can duplicate during partitions |
| "Prometheus automatically elects a Raft leader on failover." | Active-active scraping; no consensus TSDB replication |
| "Adding shards adds redundancy." | Shards split targets; HA requires replicas per shard |
| "Enabling remote write means the receiver is automatically durable." | Depends on receiver, queues, replication, and actual retention |
| "HTTP 200 on `/-/ready` means failover is complete." | Must still check query data, freshness, and alerts |
| "When A restarts, it fills its gap from B's WAL." | A replays only A's own WAL and blocks |
| "`up == 0` catches every target that disappears." | Targets can vanish from discovery; use an expected inventory |
| "Global `sum(rate(...))` over A+B equals true traffic." | Can double traffic unless HA deduplication runs first |
| "HA Alertmanager stores historical time series." | It tracks silences and notification logs |
| "If an entire zone goes down, the query layer invents data." | No samples exist when all collectors fail together |
| "TSDB backups provide continuous storage replication." | Backups carry RPO and restores take RTO |
| "Identical `external_labels` on A and B help deduplication." | **Replica label** must differ while matching source labels match |
| "`shards: 3, replicas: 2` creates 3 Pods." | Creates 6 Pods in the standard Operator model |
| "Using `max` replaces dedup across every metric type." | Can break counters, histograms, and coverage |
| "Alert `for` pending state syncs between Prometheus A and B." | Rule state is local to each process |

## 36. Practical Failover Acceptance Sheet

An HA change is technically accepted only with **evidence across both state transitions**: A healthy → A down → A recovered. Recorded results must reflect actual measurements, never "assumed PASS."

| Evidence | Before Fault | A Down | A Recovered | Pass Condition |
|---|---|---|---|---|
| A readiness | Healthy | Unreachable | Healthy | Fault scoped properly and recoverable |
| B readiness | Healthy | Healthy | Healthy | B does not fail alongside A |
| Exporter health via B | `up=1` | `up=1` | `up=1` | B scrapes continuously |
| Query B sample timestamp | Fresh | Fresh | Fresh | No source samples dropped |
| Global query HTTP | 2xx | 2xx from B | 2xx | Query layer selects healthy source |
| Global query sample coverage | Complete | Complete per SLO | Complete | A's gap bridged via B in query layer |
| Global logical series count | 1 | 1 | 1 | No doubling when A returns |
| A local series gap | None | Unqueryable | Historical gap present | Local HA limits recorded accurately |
| Alert B firing/notifications | Working | Working | Working | No lost alert coverage |
| Alertmanager peers | Healthy | Healthy | Healthy | At least one notification route remains active |
| External monitor | Healthy | Alerts A down | Resolved | Outage detected outside A/B |
| PVC A/B | Separate | B intact | A mounted cleanly | No shared TSDB mount |
| RTO/RPO | Baseline | Measured via timestamps | Summarized | Within approved targets |

### 36.1. Defining Failover Gap in Reports

**Never** equate "minutes A was down" directly to system-wide data loss. Report two distinct numbers:

- **Local gap A:** actual time span during which A lacks samples.
- **Global logical gap:** time span during which aggregated queries lack any samples from either A or B for the same logical workload.

For instance, A down for 8 minutes while B stays healthy yields **local gap A ≈ 8 minutes**, while global logical gap can be **near 0 minutes for losing A alone** (subject to jitter/timeouts). If both A and B fail, global gaps cannot be avoided automatically.

### 36.2. Citing Verification Sources

Every "PASS" claim should specify the **evidence source identity**: external monitor, endpoint A, endpoint B, Thanos Querier, and Alertmanager logs. Never rely on a single Grafana screenshot to claim every layer succeeded.

## 37. Pre- and Post-Drill Production Checklist

| Item | Pass Criterion |
|---|---|
| Fault scope | Single clear fault scenario and assigned owner |
| Change control | Formal approval/change window if outside lab |
| Binary/version | A and B versions pinned and verified |
| Scrape scope | Both replicas in a shard scrape identical targets |
| Target identities | `job`/`instance` labels have no unintended collisions |
| Storage separation | A and B have independent TSDB paths, PVCs, and locks |
| Failure domains | Separated across nodes/AZs where required |
| External labels | Shared logical `cluster`, distinct `prometheus_replica` |
| Alert relabeling | Replica label dropped only on alert path when needed for dedup |
| Alertmanager | Prometheus sends to all peers; gossip health monitored |
| Query layer | Querier reaches both A/B and understands replica labels |
| Dedup proof | Raw = 2 sources; logical view = 1 series per HA group |
| Shard proof | Distinct shards are never merged as replicas |
| Source health | Exporter/canary runs independently from A |
| External monitor | Detects both A and B down even when local rule engines stop |
| Baseline | Saved `up`, Counter timestamps, `query_range`, and alert logs |
| Query freshness | Actual sample age measured; empty/stale states handled |
| Query continuity | Queried during outage and after A recovery |
| Data gaps | Both local gap A and global logical gap recorded |
| Alert delivery | B firing, AM receiving and dispatching, duplicate policy clear |
| Remote write | If enabled, backlog, HA tracker, and receiver retention verified |
| Object store | If using Thanos, block uploads and historical queries tested |
| Snapshots | Backup/restore policy maintained independently from scrape HA |
| RPO/RTO | Targets set for query, completeness, and notifications |
| Rollback | Prior commands/manifests ready; B left untouched when A fails |
| Post-test | Both A and B scraping; query dedup verified accurate |
| Evidence | Timestamps, raw values, and measurement error margin archived |
| No destructive shortcuts | Never copied live WAL/TSDB or shared writable volumes |
| Sign-off | Monitoring and storage owners acknowledge remaining limits |

## 38. Self-Check Questions

1. **Are two Prometheus replicas a distributed TSDB?** No.
2. **When A goes down while B scrapes, does A automatically pull missed data from B?** No.
3. **Does B need primary election before scraping when A fails?** No, B has been scraping all along.
4. **Does A's WAL automatically store samples B scraped?** No.
5. **Can two writers safely share one `--storage.tsdb.path`?** No.
6. **Does a Kubernetes Service load-balancing A and B merge gaps?** No, it only routes requests.
7. **Do sticky sessions guarantee global data completeness?** No.
8. **Where does Thanos Querier deduplication operate?** At the query layer across multiple sources.
9. **Does enabling deduplication repair local TSDB A?** No.
10. **What happens if `--query.replica-label` is omitted?** Both HA series appear side by side, causing double counting.
11. **Should `cluster` be configured as the replica label?** No, if `cluster` identifies independent sources to preserve.
12. **Can an incrementing Counter from both A and B be summed like two services?** No, when both represent the same logical workload.
13. **Does Operator `replicas: 2` reduce per-process cardinality?** No, when both replicas scrape identical scope.
14. **How many Prometheus Pods does `shards: 3, replicas: 2` usually create?** Six.
15. **What happens if a shard with only one replica is lost?** Coverage for that target partition is lost.
16. **Does scaling shards down migrate blocks to remaining shards automatically?** No; a migration/retention policy is required.
17. **Does an Alertmanager cluster replicate metrics TSDB?** No.
18. **Does Alertmanager HA guarantee exactly-once notifications under every partition?** No, it fails open.
19. **Why use `alert_relabel_configs` to drop the replica label?** So alerts from HA sources share one identity in Alertmanager.
20. **Should `cluster` be dropped in alert relabeling?** No, if distinct clusters must generate distinct alert identities.
21. **Do two Prometheuses share `for` pending state?** No.
22. **Can A alert on itself once A is dead?** No.
23. **Does `up==0` catch every target dropped from discovery?** Not always; use an expected inventory or absence checks.
24. **Does HTTP 200 on `/-/ready` prove metric freshness?** No.
25. **Does `query_range` with `step=15s` generate new 15s samples?** No.
26. **Why inspect `timestamp(...)` and `count_over_time(...)`?** To check actual sample age and count rather than being fooled by lookback or unbroken lines.
27. **If two replicas scrape the same 40,000 series every 15s, how much ingest work occurs per second?** Roughly 5,333/s total work, while the logical rate is ~2,667/s.
28. **When A is down for 10 minutes in that problem, how many sample events does local A miss?** Roughly 1.6 million.
29. **If B stays healthy throughout, can global queries keep full coverage?** Yes, if Querier, labels, and deduplication are configured properly.
30. **If both A and B are down for 10 minutes, can Querier reconstruct unscraped samples?** No.
31. **Do backup snapshots replace HA replicas?** No; they address different RPO and RTO goals.
32. **Does one healthy replica prove the entire HA monitoring stack is healthy?** No; querying, storage, alerting, and networking can still fail.
33. **Is keeping a PVC intact sufficient when a Pod moves nodes?** Verify the StorageClass, PV binding, and scheduling constraints.
34. **Do two `remote_write` streams A and B guarantee automatic HA dedup?** No; verify the receiver product and configuration.
35. **What evidence is required for final sign-off?** Scrape continuity, query/data completeness, verified dedup, alert routing, measured RTO/RPO, and storage/failure-domain separation.

## 39. Official References and Verification Sources

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB is non-clustered/non-replicated; Head/WAL/blocks, snapshots, retention, and remote storage interfaces.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `external_labels`, `alert_relabel_configs`, `alertmanagers`, scrape targets, and relabeling.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for` clauses, labels, and rule evaluation.
- [Prometheus — Alertmanager High Availability](https://prometheus.io/docs/alerting/latest/high_availability/): gossip, fail-open, at-least-once notifications, and sending alerts to all Alertmanager peers.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): routing, silencing, grouping, deduplication, and cluster role.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query`, `query_range`, `status/config`, `buildinfo`, and TSDB snapshot API.
- [Prometheus — PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `count_over_time`, `timestamp`, and `absent`.
- [Prometheus — PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector selectors, timestamps, lookback, and stale samples.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL queues, backpressure, and limits when pushing to a receiver.
- [Thanos — Querier](https://thanos.io/tip/components/query.md/): query federation, global view, HA replica labels, deduplication, and LB limitations.
- [Thanos — Sidecar](https://thanos.io/tip/components/sidecar.md/): StoreAPI querying for local Prometheus, block uploads, and external labels.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `spec.replicas` × `spec.shards`, and historical re-sharding limitations.
- [Prometheus Operator — Sharding](https://prometheus-operator.dev/docs/platform/sharding/): target distribution, topology, and shard retention by operator version/feature gate.
- [Prometheus Operator — High availability](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/platform/high-availability.md): HA replicas, failure domains, query behavior, and differences from sharding.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): node affinity/anti-affinity and topology-aware scheduling.

**Remember:** two identically scraping Prometheus replicas provide **parallel active-active collection redundancy**, not **a replicated distributed TSDB**. Each process maintains **its own Head, WAL, and blocks**; a replica recovering from an outage never pulls missed history from its healthy peer. A **query layer with HA deduplication** can merge data and bridge gaps in the global view without modifying local TSDBs, while **Alertmanager gossip HA** handles notifications fail-open rather than replicating metrics. Separate **replicas (HA)** from **shards (load splitting)**, back them with appropriate failure-domain placement, backups, or remote storage, and grant sign-off only after measuring **collection continuity, query/data completeness, alert delivery, RPO/RTO, double counting, and recovery**.
