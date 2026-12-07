# Resource Limits, Readiness, Storage, and Replica Placement

## Objectives and Context

In the **Kubernetes** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, running Prometheus on Kubernetes is not just writing a `StatefulSet` with a container image. Prometheus maintains the **TSDB Head, WAL, block compaction, query engine, recording/alerting rules**, and optionally `remote_write`; all of them share the Pod's CPU, memory, storage, and network. A small mistake in `resources.limits`, `startupProbe`, `volumeClaimTemplate`, or `affinity` can bring down the monitoring system right when the cluster suffers an incident.

**Core question:** How should requests/limits, health probes, PVCs, and scheduling be configured so that Prometheus **survives restarts, node drains, and the loss of a failure domain**, while avoiding becoming an unreliable source of observability due to delayed scrapes, slow WAL replay, OOM, lost local history, or two HA replicas co-located on the same node?

After this lesson, you will be able to:

1. Distinguish CPU/memory `requests` from `limits` and explain `Pending`, CPU throttling, OOMKilled, and eviction.
2. Estimate baseline sizing using series cardinality, sample rate, retention, active queries, rules, and remote-write queues.
3. Distinguish `/-/healthy`, `/-/ready`, and startup probes when Prometheus replays the WAL.
4. Understand that a Ready Pod does not imply scraping, alerting, remote_write, and storage are all healthy.
5. Decide between `emptyDir` and `PersistentVolumeClaim`, use a **dedicated** PVC per replica, and distinguish PV/PVC/StorageClass.
6. Handle volume write permissions, `ReadWriteOnce` vs. `ReadWriteOncePod`, zone/node affinity, and `WaitForFirstConsumer`.
7. Design placement for two Prometheus replicas using pod anti-affinity and topology spread, and recognize cases where hard constraints leave a Pod Pending.
8. Understand the relationship between `replicas` vs. `shards`, HA labels, Alertmanager, and query federation.
9. Choose an appropriate `PodDisruptionBudget` and recognize that it does not prevent all node failures or rolling updates.
10. Write a Prometheus Operator `Prometheus` CR using `resources`, `storage.volumeClaimTemplate`, `affinity`, and `topologySpreadConstraints`.
11. Inspect the probes on Operator-generated Pods without confusing Pod API fields with CRD fields.
12. Write dashboards and PromQL queries to monitor OOM, throttling, disk pressure, readiness, WAL replay, and replica placement.
13. Operate a runbook when a Pod is Pending, in CrashLoopBackOff, failing volume mounts, placing two replicas in the same zone, or undergoing a node drain.
14. Execute read-only labs and safe staging tests with an acceptance checklist and rollback plan.

**Scope:** This lesson targets Prometheus **Server mode** deployed via **Prometheus Operator** or a native `StatefulSet` on Kubernetes; examples also briefly distinguish Agent mode because Agent keeps a WAL but **has no local PromQL, rules, or TSDB blocks**. Default field names and probes may vary by Operator, chart, or Kubernetes release. All RAM, CPU, disk, and probe timing values are **illustrative calculation examples**, not benchmarked sizing from a real cluster. Do not run write, delete, cordon, drain, or patch commands on production for practice.

## 1. Dependency Map of a Prometheus Pod

### 1.1. Component Diagram

```mermaid
flowchart LR
    APP["K8s applications / exporters"] --> SD["Kubernetes SD + ServiceMonitor/PodMonitor"]
    SD --> S["Prometheus Pod: scrape & relabel"]
    S --> TS["Head + WAL"]
    TS --> BLOCK["TSDB blocks / compaction"]
    TS --> Q["PromQL queries + recording/alerting rules"]
    TS --> RW["Remote write queues"]
    RW --> BACK["Long-term backend"]
    Q --> AM["Alertmanager"]
    K["Kube scheduler"] --> POD["Pod requests, limits, affinity, spread"]
    POD --> S
    PV["PVC / CSI / storage topology"] --> TS
    HP["startup, liveness, readiness"] --> POD
```

- CPU throttling can cause scrape timeouts, slow rule evaluation, and compaction backlogs.
- Insufficient memory can cause the Pod to be `OOMKilled`, requiring WAL replay after restart; restart loops further reduce collection uptime.
- Running out of storage space can cause WAL/Head/compaction write errors, loss of local data integrity, or failure of Prometheus to start.
- A PVC that exists but cannot attach or mount due to zone or `ReadWriteOnce` constraints still leaves the Pod in `Pending`/`ContainerCreating`.
- Readiness failure can stop a Service from routing queries, but **does not automatically guarantee** that scraping or remote write stops or continues in a specific way.
- Two replicas on the same node or zone can fail together when that failure domain goes down, even with `replicas: 2`.

### 1.2. Four Decision Layers That Must Work Together

| Layer | Resource/Configuration | Symptom if Misconfigured | Verification |
| --- | --- | --- | --- |
| Compute | CPU/memory requests/limits | Pending, throttling, OOMKilled | `kubectl describe pod`, cAdvisor metrics |
| Lifecycle | startup/readiness/liveness | CrashLoop during WAL replay, query service receives no traffic | Pod events/probes and `/-/ready` |
| Storage | PVC/PV/StorageClass/retention | Data lost on recreate, mount failure, disk full | PVC/PV status, kubelet volume metrics |
| Placement/HA | Replica count, affinity/spread, PDB, node/zone | Two Pods on same node, unschedulable, drain loses all replicas | Pod wide output, node labels, topology/PDB |

**A sound policy must satisfy all four layers.** Two replicas with anti-affinity whose PVCs are bound in an unavailable zone still cannot both be Ready simultaneously.

### 1.3. Prometheus Replicas Do Not Automatically Shard Load

Two HA Prometheus replicas normally **scrape the same targets and evaluate the same rules** so that if one replica fails, the other continues. They do **not** by default split CPU, memory, or TSDB load in half. In Prometheus Operator:
- `spec.replicas: 2`: HA replicas within the same shard.
- `spec.shards: 2`: splits targets across two shards; each shard can have replicas.
- `replicas × shards` determines the total number of Pods and PVCs.

For example, `replicas=2, shards=3` can create **six Prometheus Pods**, where each replica/shard needs its own capacity and an appropriate federated query setup. Do not budget based only on `replicas` while forgetting `shards`.

## 2. CPU/Memory Requests and Limits: Exact Meaning

### 2.1. Requests Are Scheduler Inputs

`resources.requests.cpu` and `resources.requests.memory` are used by the scheduler to decide which Node a Pod can be placed on, alongside the requests of other Pods and node allocatable resources.

```yaml
resources:
  requests:
    cpu: "1000m"
    memory: "4Gi"
  limits:
    cpu: "3000m"
    memory: "8Gi"
```

Example interpretation:
- `1000m` = 1 vCPU **request**.
- `3000m` = 3 vCPU **limit**.
- `4Gi` memory request used for scheduling/eviction/QoS considerations.
- `8Gi` memory limit is the cap above which OOM may occur (depending on enforcement/runtime).

**Do not assume request = guaranteed fixed CPU performance** during Node contention or when workloads/limits trigger throttling. The Kubernetes scheduler places Pods by **requests**, while the runtime handles actual resource contention.

### 2.2. CPU Limit Differs from Memory Limit

| Property | CPU | Memory |
| --- | --- | --- |
| Request | Relative reservation for scheduling | Relative reservation for scheduling |
| Limit | Can trigger **CFS throttling**; exceeding does not directly cause OOM | Exceeding limit can trigger an **OOM kill** |
| Under overload | Slow scrapes/queries/rules, queues/backlogs | Process restart, WAL replay, lost in-flight queries |
| How to measure | `container_cpu_cfs_throttled_periods_total`/`container_cpu_usage_seconds_total` | `container_memory_working_set_bytes`, restart/OOM reason |
| Remediation | Identify bottleneck, scale/shard/adjust limit policy | Reduce cardinality/queries or allocate actual memory |

A container that never hits OOM can **still be far too slow** due to CPU throttling. Conversely, a high memory limit does not automatically reduce TSDB memory consumption if series cardinality grows.

### 2.3. Should You Set a CPU Limit?

There is no single universal answer:
- Some organizations set an **adequately sized CPU request** without a **hard CPU limit** on Prometheus to avoid throttling query or compaction spikes (where cluster policy permits).
- Some multi-tenant clusters enforce limits to protect other workloads.
- Whatever you choose, measure `CPU throttling`, tail latency, missed rule iterations, scrape timeouts, and node capacity.
- Do not remove limits arbitrarily in clusters with `LimitRange`, `ResourceQuota`, or security policies.

If `requests.cpu=500m` while peak workload needs 2 vCPU, a `500m` limit can cause severe throttling. Conversely, setting a very high limit on an undersized Node does not guarantee real vCPU availability either.

### 2.4. Low Memory Request Can Trigger Eviction Even with a High Limit

Suppose the Prometheus container has:
- Request `2Gi`.
- Limit `10Gi`.
- Current RSS/working set `7Gi`.
- The Node begins experiencing memory pressure.

The Pod may become a candidate for **eviction** depending on QoS/usage above request and Pod Priority when the Node runs low on memory, even though it has not reached its `10Gi` limit. `OOMKilled` typically reflects kernel/cgroup memory limits or memory exhaustion, whereas `Evicted` relates to node eviction pressure; always read `kubectl describe pod` and events before concluding.

### 2.5. Sidecars Also Consume Resources

Prometheus Operator may run alongside in the same Pod:
- The `prometheus` container.
- The `config-reloader` sidecar.
- `thanos-sidecar` if configured.
- Proxies/service mesh or init containers depending on the environment.

`spec.resources` on the Prometheus CR **primarily applies to the Prometheus container**, not necessarily to every sidecar. When calculating Node allocatable capacity and total Pod resource requests/limits, sum all containers and sidecars in the **rendered Pod spec**. Do not assume `resources.memory: 8Gi` means the entire Pod uses only 8Gi when sidecars are present.

## 3. Sizing from Actual Workload

### 3.1. Start from Samples/Second and Active Series

Suppose there are 200,000 active series, each scraped every 15 seconds:

\[
R_{\text{ingest}} = \frac{200\,000}{15}
\approx 13\,333\ \mathrm{samples/second}.
\]

Over an ideal day:

\[
N_{24h} = 13\,333 \times 86\,400 \approx 1{,}152\,000\,000\ \mathrm{samples}.
\]

These numbers are only **estimates for float samples** assuming stable series and scrape intervals. Real workloads have series churn, skipped scrapes, native histograms, exemplars, and metadata; measure from metrics such as `prometheus_tsdb_head_series`, `prometheus_tsdb_head_samples_appended_total`, and `scrape_samples_post_metric_relabeling` to confirm.

### 3.2. Impact of HA Replicas

If **2 replicas scrape the same 200,000 series**:
- Each Prometheus instance normally still processes about **13,333 samples/s**.
- Total ingestion across both servers is about **26,666 samples/s**.
- Disk, CPU, and memory for **each replica** must cover the full workload; never halve them because "we have two replicas."
- If both `remote_write` to the same backend, you must account for **HA deduplication**, replica labels, and ingestion/network costs.

If instead you use **2 shards × 2 replicas** with even target distribution, each Pod may ingest roughly half the sample rate (model-wise), but the total number of Pods and PVCs increases; rules and global queries require federation or a central backend to see the complete dataset.

### 3.3. Estimating Disk Blocks Without Forgetting WAL/Head

Prometheus documentation suggests compressed blocks average roughly **1–2 bytes/sample** for float samples. Picking an assumption of `1.5 bytes/sample` for 15 days:

\[
D_{\rm blocks} = 13\,333\times86\,400\times15\times1.5
\approx 25.92\ \mathrm{GB}.
\]

This is an **estimate of block bytes**, excluding:
- `wal/` and checkpoints (peaking over the Head/compaction cycle).
- `chunks_head/` and memory-mapped head chunks.
- Index overhead and variance in compression/cardinality.
- Temporary scratch space during compaction and filesystem reserve.
- Snapshots, temporary WAL replay space, and CSI filesystem overhead.
- Native histogram sample sizes, exemplars, and retention size policies.

Therefore, do not provision a PVC of exactly 26 GB and call it "15 days safe." Measure the real footprint in staging or load tests and leave headroom according to your risk policy.

### 3.4. An Evidence-Based Sizing Table

| Measured Variable | Illustrative Value | Impact |
| --- | --- | --- |
| Active series | 200,000 | Head memory, index, query selectors |
| Sample rate | 13,333/s | WAL writes, block size, ingest CPU |
| Scrape interval | 15s | Network/CPU ingest, scrape latency |
| Query concurrency | 20 | Peak query CPU/RAM |
| Recording rule groups | 120 | Rule evaluation CPU/scheduling |
| Remote write destinations | 2 | Queue shards/RAM/network |
| Local retention | 15d | Disk block capacity |
| WAL replay on restart | Not yet benchmarked | Startup probe budget |
| Replicas | 2 | Each replica requires the full budget |
| Zones | 2–3 | Failure domains / PV zone constraints |

Do not finalize requests/limits from a single linear formula; series churn, expensive regex PromQL queries, native histograms, and high-cardinality metrics can change costs dramatically.

### 3.5. Measuring Technique Before Changing Resource Limits

Establish a baseline covering:
- CPU usage/request/limit and throttling ratio over 5m/30m.
- Memory working set, RSS, OOM/restart counts.
- `prometheus_tsdb_head_series`, append rate, compaction duration/failures.
- `prometheus_engine_query_duration_seconds` and rule evaluation failures/missed intervals.
- Disk used/free, volume I/O latency, and WAL replay duration.
- `scrape_duration_seconds`, `scrape_timeout_seconds`, and failed scrapes.
- Remote write pending/lag/failed/retried counts.
- Target/series counts by job and during high-traffic or deploy periods.

Change **only one parameter group** per canary iteration and compare under the same workload; do not increase CPU, RAM, PVC size, and shard count simultaneously and lose track of the true root cause.

## 4. CPU Throttling: Prometheus Can Be Ready While Scrape/Rule Quality Degrades

### 4.1. Why Prometheus Is Sensitive to CPU

A Pod can be Ready and return `/-/healthy=200` while still experiencing:
- Rising query p95/p99 latency because CPU is constrained.
- Prolonged rule evaluations and missed rule iterations.
- Long scrape durations, timeouts, and false `up=0` targets caused by collector overload.
- Slow WAL/head compaction and growing remote-write queues.
- Delayed config reloads and service discovery scheduling.

**Do not** treat "Pod Ready 2/2" as a complete observability SLO.

### 4.2. Measuring CPU Throttling in PromQL

If kubelet/cAdvisor metric sources provide these metrics:

```promql
rate(
  container_cpu_cfs_throttled_periods_total{
    namespace="monitoring",
    container="prometheus"
  }[5m]
)
/
clamp_min(
  rate(
    container_cpu_cfs_periods_total{
      namespace="monitoring",
      container="prometheus"
    }[5m]
  ),
  1e-9
)
```

This is the **ratio of CFS periods experiencing throttling**, not "% CPU time lost" or the probability of being throttled. Filter by `pod`/`instance` when multiple replicas exist. Some metrics may not be exported the same way on cgroup v2 or managed Kubernetes; verify your provider.

CPU consumption:

```promql
rate(
  container_cpu_usage_seconds_total{
    namespace="monitoring",
    container="prometheus"
  }[5m]
)
```

The unit is approximately **CPU cores**; `1.5` means average usage of ~1.5 vCPU over the window, not 150% of an unknown limit.

### 4.3. Combining with Prometheus Self-Metrics

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])

increase(prometheus_rule_evaluation_failures_total[15m])

rate(prometheus_tsdb_head_samples_appended_total[5m])

prometheus_tsdb_head_series
```

Check exact metric and label names on the `/metrics` endpoint of your running version; `samples_appended_total` may carry a `type` label. Missed iterations rising alongside CPU throttling is **correlative evidence**, not proof that CPU limit is the root cause if disk I/O or remote storage is also bottlenecked.

### 4.4. Responsible Tuning Procedure

1. Verify actual CPU usage/throttling and Pod resource limits, not just Helm values.
2. Inspect query hotspots, dashboard fanout, slow rules, and series churn.
3. Optimize queries, rules, or scrape cardinality by design.
4. If the legitimate workload needs more CPU, raise the request; raise or remove the CPU limit **only when cluster policy allows**.
5. Check Node allocatable capacity, PriorityClass, and ResourceQuota; evaluate reschedulability.
6. Observe for 30–60 minutes in staging/canary, covering query latency, scrapes, compaction, remote write, and memory.
7. Roll back if adverse effects appear or Nodes run short on resources.

Adding CPU alone will not fix a failing WAL mount or a full PVC filesystem.

## 5. Memory: Cardinality, Queries, and the OOM/WAL Replay Loop

### 5.1. What Does Prometheus Use RAM For?

Memory cannot be estimated solely from Pod count:
- Each active series requires metadata/labels and state in the TSDB Head.
- Chunks and WAL/head write buffers.
- The query engine creates vectors and intermediate aggregations.
- Recording and alerting rules can evaluate large expressions.
- Remote write per-destination queues, shard buffers, and series caches.
- Go heap/GC, memory-mapped files, and filesystem page cache.
- Native histogram samples have a different memory footprint than float samples.

Increasing `replicas: 2` does not halve RAM for the same workload. Each HA replica still maintains its own Head, WAL, and query state.

### 5.2. Reading `OOMKilled`

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring describe pod prometheus-platform-0
kubectl -n monitoring get pod prometheus-platform-0 \
  -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
```

Pod names above are illustrative; Operator-managed Pods often have different names. If `lastState.terminated.reason=OOMKilled`, check which container was OOMKilled, requests/limits, working set, series/query growth, and Node pressure. Do not blame the Prometheus container if `config-reloader` or another sidecar was the container killed.

### 5.3. Restarts Create Immediate Load Spikes

A dangerous feedback loop:

```mermaid
flowchart TD
  A["Memory limit too low or query/cardinality spike"] --> B["OOMKilled"]
  B --> C["Pod/container restart"]
  C --> D["TSDB WAL replay and Head rebuild"]
  D --> E["High CPU/I/O and startup RAM"]
  E --> F{"Another OOM or liveness kill?"}
  F -->|Yes| B
  F -->|No| G["Readiness passes, scrapes/queries resume"]
```

If the liveness probe is too aggressive, Prometheus can be restarted **before WAL replay finishes**, creating a `CrashLoopBackOff` even while the PVC remains intact. Do not "fix" this by deleting the WAL: the WAL contains data and metadata required for recovery. See the probe and recovery sections.

### 5.4. Reference Metrics

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}

increase(kube_pod_container_status_restarts_total{
  namespace="monitoring",
  container="prometheus"
}[15m])
```

Label sets and metric availability vary across Prometheus, cAdvisor, and kube-state-metrics versions. A rapid climb in `series_created_total` can point to churn or new instrumentation. Working set memory is not identical to Go heap or RSS; check `process_resident_memory_bytes` and `go_memstats_heap_inuse_bytes` as well if exposed by your version.

### 5.5. Memory Sizing Rules

1. Measure actual peak **per replica** during peak hours, query bursts, rollouts, and WAL replay.
2. Reserve headroom for series growth, churn, native histograms, and expensive queries.
3. Set the memory request close to steady-state demand according to scheduling policy; avoid setting it far below normal usage.
4. Set a limit only after understanding peak usage; avoid a limit tight against working set that triggers repeated OOMs.
5. Reduce cardinality at the application or via relabeling if dynamic labels like `user_id`/`request_id` are exploding.
6. Set query limits and concurrency aligned with SLOs per version rather than endlessly throwing RAM at the problem.
7. Whenever changing memory limits, re-check the impact on Node scheduling and all sidecars.

**The goal is not "zero OOM because limit = 100Gi,"** but an evidence-backed, stable budget that does not starve other tenants.

## 6. Liveness, Readiness, and Startup Probes: Three Different Questions

### 6.1. Exact Meaning of Each Probe

| Probe | Question Asked | Kubelet Behavior on Failure | Common Prometheus Endpoint |
| --- | --- | --- | --- |
| `startupProbe` | Has the process finished starting? | Kills/restarts after threshold; delays liveness/readiness while waiting | `/-/ready` |
| `livenessProbe` | Does the process need a restart because it is stuck? | Kills/restarts after consecutive failures | `/-/healthy` |
| `readinessProbe` | Is the container ready to serve traffic via a Service? | Marks Pod NotReady, removes endpoint from Service; **does not restart** | `/-/ready` |

According to the Prometheus Management API:
- `GET /-/healthy` always returns 200 when the server is able to handle that endpoint; it is a basic health check and **does not validate TSDB, network, scrapes, or rules**.
- `GET /-/ready` returns 200 when Prometheus is ready to serve query traffic.

**Do not** treat `/-/healthy=200` as proof that all metrics are being scraped, retained, and remote-written successfully. Readiness is a lifecycle endpoint, not an end-to-end data pipeline check.

### 6.2. Why Is a Startup Probe Needed for WAL Replay?

After a restart, Prometheus opens the TSDB and may replay the WAL and checkpoints to rebuild the Head before answering queries. If the WAL is large or volume I/O is slow, startup can take several minutes.

Without a startup probe and with a low liveness `failureThreshold`, kubelet may kill the container after a few dozen seconds, repeatedly interrupting WAL replay. A startup probe using `httpGet: /-/ready` with a sufficiently wide window **delays liveness and readiness checks** during startup.

### 6.3. Example Pod Spec: Illustrative Probes

The fragment below is a **Kubernetes Container spec**, not `Prometheus.spec` in Prometheus Operator directly:

```yaml
containers:
  - name: prometheus
    image: quay.io/prometheus/prometheus:v3.0.0
    ports:
      - name: web
        containerPort: 9090
    startupProbe:
      httpGet:
        path: /-/ready
        port: web
      periodSeconds: 10
      timeoutSeconds: 5
      failureThreshold: 120
    readinessProbe:
      httpGet:
        path: /-/ready
        port: web
      periodSeconds: 10
      timeoutSeconds: 5
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /-/healthy
        port: web
      periodSeconds: 15
      timeoutSeconds: 5
      failureThreshold: 3
```

**This is not a recommendation to pin `v3.0.0` in production.** The image is an example only; use an approved Prometheus version, image digest, and chart/Operator version. Probe timings are illustrative; `120 × 10s` gives roughly a 20-minute startup retry budget excluding exact request timeout delays.

If a reverse proxy or `--web.route-prefix` is used, probe paths may differ; verify the container's actual endpoints before applying.

### 6.4. Let Operator Manage Probes—Do Not Misplace Schema Fields

Prometheus Operator normally generates startup, liveness, and readiness probes on the StatefulSet. The API reference provides `spec.maximumStartupDurationSeconds` to extend the startup probe window for WAL replay (documented default is around **900 seconds**, and custom values must exceed **60 seconds**).

Example **Prometheus CR** fragment:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  replicas: 2
  maximumStartupDurationSeconds: 1200
```

`maximumStartupDurationSeconds` sets the startup timeout ceiling; **it does not guarantee replay finishes within 1200s** if I/O is too slow or the WAL is damaged. Do not copy raw `readinessProbe:` or `startupProbe:` fields directly into `Prometheus.spec` if your CRD version does not support them; inspect the **rendered** StatefulSet/Pod and Operator patch behavior.

### 6.5. Read-Only Lifecycle Inspection

```bash
kubectl -n monitoring get pod -o wide
kubectl -n monitoring describe pod prometheus-platform-0
kubectl -n monitoring get pod prometheus-platform-0 -o yaml

kubectl -n monitoring logs prometheus-platform-0 \
  -c prometheus --tail=100
```

To inspect logs from a previous crash, use `--previous` when a previous container instance exists:

```bash
kubectl -n monitoring logs prometheus-platform-0 \
  -c prometheus --previous --tail=100
```

Do not assume a failing `/-/ready` check means the process is dead: it may still be replaying the WAL before serving queries. If liveness fails repeatedly, verify whether a startup probe exists and whether its window is shorter than WAL replay.

### 6.6. Readiness Failure Affects Traffic Routing, Not Automatically Scraping

The readiness probe controls **Pod readiness in Kubernetes** and Service EndpointSlices. It **does not directly instruct Prometheus to stop scraping**. A NotReady Prometheus Pod may be starting up/not yet queryable, or experiencing another issue; whether scraping and remote-write continue depends on actual process state.

Observe in parallel:
- `/-/ready` status.
- `up` self-scrape from an independent monitoring instance.
- Target scrape status and rules on that replica once queryable.
- Whether the peer replica continues serving queries and alerts.
- Disk, CPU, memory, and WAL replay progress.

### 6.7. Startup vs. Liveness with Large Datasets

If actual WAL replay p99 is 7 minutes:
- A 60-second startup window will trigger a restart loop.
- A 10–15 minute startup window can suffice under verified conditions.
- Raising it to 1 hour to mask disk corruption or OOM is also wrong.

Distinguish **normal long replay** from **stuck replay** using log progress, I/O, filesystem errors, memory, and metrics. Set thresholds from measured P95/P99 with headroom rather than copy-pasting defaults.

## 7. Storage: `emptyDir`, PVC, WAL, and TSDB

### 7.1. `emptyDir` Lives Only as Long as the Pod

If Prometheus Operator is deployed without `storage` configured, Operator documentation notes it defaults to **`emptyDir`**. `emptyDir` persists while the Pod remains on that node, but is deleted when the Pod is deleted or recreated.

That means:
- A container restart inside the same Pod may still see `emptyDir` if the Pod itself has not been destroyed.
- When the Pod is rescheduled to another node or deleted and recreated, `emptyDir` data is lost.
- A remote-write backend may retain samples already sent successfully, but **does not automatically guarantee** local data gaps are backfilled.
- Two HA replicas reduce the risk of losing the whole view if one Pod loses local history, but do not turn `emptyDir` into durable storage.

**Do not** use `emptyDir` for a Prometheus server that requires local historical queries, retention, or RPO across Pod recreation unless policy explicitly accepts that data loss.

### 7.2. One Dedicated PVC per Replica Is the Standard Pattern

```mermaid
flowchart LR
  P1["Prometheus replica 0"] --> PVC1["PVC replica-0"] --> PV1["PV volume A / zone A"]
  P2["Prometheus replica 1"] --> PVC2["PVC replica-1"] --> PV2["PV volume B / zone B"]
  P1 --> Q["Query + rules + scrape"]
  P2 --> Q
```

Prometheus Operator generates a StatefulSet and can provision **one PVC per Pod** via `storage.volumeClaimTemplate`. Two separate PVCs are required so two TSDB processes never write to the same data directory. Sharing one volume across two Pods just because they run the same application can cause WAL lock conflicts, corruption, and ownership violations.

### 7.3. Prometheus Operator PVC Template

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  replicas: 2
  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 100Gi
```

This is a **Prometheus CR fragment** matching the reference schema; `fast-ssd` is an illustrative StorageClass and `100Gi` is an example size. Do not apply verbatim if the StorageClass does not exist, lacks capacity, or has incompatible topology. Check your Kubernetes/CSI version and PV reclaim policy.

### 7.4. `ReadWriteOnce` Is Not a Single-Pod Lock

In Kubernetes:
- `ReadWriteOnce` (RWO): the volume can be mounted read-write by **a single node**, and **multiple Pods on that same node** can still sometimes mount the same volume.
- `ReadWriteOncePod` (RWOP): where CSI and Kubernetes support it, restricts the volume to **a single Pod**, providing stronger single-writer enforcement.
- `ReadWriteMany` (RWX): allows multiple nodes to mount read-write, which **does not mean two Prometheus TSDB processes may share the same path**.

If strict single-Pod write access is needed and your CSI driver supports RWOP, evaluate RWOP against your storage policy. Do not arbitrarily change `accessModes` on an active production PVC; follow a migration, copy, and rollback procedure with confirmed volume support.

### 7.5. Reschedulable PVC Persistence Does Not Guarantee Attachability

A PVC bound to a cloud block PV may:
- Be pinned to a **zone**: the Pod must be scheduled on a node in that same zone to attach the volume.
- Hit a **Multi-Attach error** while the volume remains attached to an old node.
- Wait on CSI attach/detach during a node outage.
- Suffer severe I/O latency even when mounted cleanly.
- Lack sufficient IOPS or throughput for WAL replay and compaction.

When a Pod is stuck in `Pending` or `ContainerCreating`, inspect **PVC/PV status, nodeAffinity, CSI driver logs/events, and topology** before tweaking CPU or memory.

### 7.6. PVC Durability Is Not Backup

A PVC reattaching after a Pod restart **is not equivalent to a backup**. A cloud block PV can still fail or be deleted according to its reclaim policy, and Prometheus TSDB can still hit corruption or snapshot inconsistency.

When RPO/RTO requires protection:
- Run HA Prometheus replicas across independent failure domains.
- Configure remote_write or a long-term backend according to your architecture.
- Use supported TSDB snapshot/restore procedures where appropriate.
- Maintain backup, retention, encryption key, and security policies, and test restores.
- Do not copy live WAL/blocks ad hoc expecting a consistent backup.

## 8. Volume Write Permissions and Mount Failures

### 8.1. The Prometheus Container Is Non-Root

The Prometheus Operator storage guide notes that the default image typically runs with UID/GID `65534` (nobody), and not every PV automatically grants write permission to that user. With NFS, CephFS, or certain CSI drivers, the PV root directory may be owned by root with restrictive permissions, causing `permission denied` errors when opening the data directory.

### 8.2. `securityContext` Is Part of Storage Design

Example:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    fsGroup: 65534
  storage:
    volumeClaimTemplate:
      spec:
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 100Gi
```

**These UID/GID values follow the default image documented by the Operator**, and are not mandatory for every custom image. Verify CSI `fsGroupPolicy`, ownership change behavior, and cluster security policies (`PodSecurityAdmission`).

### 8.3. Limitations of `fsGroup`

`fsGroup` instructs kubelet/CSI to update group ownership or apply a supplementary group to a volume when supported. However, with NFS `root_squash` or CSI drivers configured not to modify ownership, `fsGroup` is not a silver bullet. If a volume mounts successfully yet the process reports `permission denied`:
1. Inspect `kubectl describe pod` and events.
2. Verify the actual UID/GID of the container image.
3. Check filesystem permissions and CSI mount semantics in an authorized environment.
4. Configure ownership at the storage backend or provisioner when needed.
5. Do not resort to `chmod -R 777` or running Prometheus as root blindly.

### 8.4. Mount Failure vs. TSDB Corruption

| Symptom | Likely Cause | Investigation |
| --- | --- | --- |
| PVC Pending | StorageClass, provisioner, quota, or topology | `kubectl get pvc`, `describe pvc` |
| Pod Pending, PVC Bound | Node CPU/memory/scheduler/affinity | `describe pod` / Node allocatable |
| ContainerCreating + FailedAttachVolume | CSI attach, AZ mismatch, Multi-Attach | Pod events, PV node affinity, CSI |
| Container starts then CrashLoop, permission denied | UID/GID/fsGroup/file perms | Container logs, securityContext |
| CrashLoop, TSDB WAL replay error | WAL/checkpoint/corruption/disk I/O | Logs/TSDB metrics, backup/DR |
| Pod Ready but queries slow | CPU throttling, I/O, cardinality | Query metrics, disk latency, CPU |

**Do not delete a PVC just because a Pod is Pending:** doing so can destroy local TSDB history, create an empty new claim, and make recovery harder.

## 9. PVC Capacity, Retention, and TSDB Performance

### 9.1. Time Retention vs. Size Retention

Prometheus Server supports TSDB retention policies by:
- **Time retention**: keeps local blocks for the configured duration.
- **Size retention**: drops oldest data beyond the total TSDB size threshold (per actual version semantics).

In Prometheus 3.x, TSDB storage retention can be declared in the **Prometheus configuration** using its schema, for example:

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 80GB
```

This belongs in **`prometheus.yml`**, **not** inside Operator `Prometheus.spec.storage.volumeClaimTemplate`. With Operator or Helm, check how your CRD/chart version maps retention into Prometheus config; do not paste `storage.tsdb.retention` into the PVC template block.

### 9.2. Size Retention Does Not Guarantee the PVC Will Never Fill

Per Prometheus documentation:
- Size-based retention deletes the **oldest persisted blocks**; it does not arbitrarily drop samples from the Head to shrink the WAL immediately.
- `wal/`, `chunks_head/`, and checkpoints still consume disk space and can spike.
- Retention is not a hard disk quota that guarantees filesystem usage stays below 100% under any spike.
- Background compaction needs I/O and temporary workspace to write new blocks before deleting old ones.

Therefore, **setting retention size equal to 100% of PVC capacity is risky**. Leave headroom based on series count, Head/WAL peaks, and real storage behavior. A starting guideline keeps retention-size well below PVC size, but the exact ratio should be measured rather than copied as a universal SLA percentage.

### 9.3. Monitoring PVC Utilization

If CSI/kubelet exposes these metrics:

```promql
kubelet_volume_stats_used_bytes{
  namespace="monitoring"
}

kubelet_volume_stats_capacity_bytes{
  namespace="monitoring"
}

kubelet_volume_stats_available_bytes{
  namespace="monitoring"
}
```

For PVCs reporting complete stats:

```promql
100 *
(
  1 -
  kubelet_volume_stats_available_bytes{
    namespace="monitoring"
  }
  /
  kubelet_volume_stats_capacity_bytes{
    namespace="monitoring"
  }
)
```

The unit is **% of filesystem volume capacity**. If CSI does not expose these metrics or the selector returns empty, do not fill `0` and conclude disks are healthy; use CSI/cloud metrics and appropriate filesystem monitoring.

**Note:** `used_bytes`, `available_bytes`, and `capacity_bytes` follow volume filesystem and quota semantics. Avoid reading claim `requests.storage` as actual capacity without checking PV and filesystem status.

### 9.4. Monitoring `kubelet_volume_stats_*` Alone Is Insufficient

Consider a system where:
- The PVC still has 25% free space.
- WAL fsync latency is very high.
- Head compaction/truncation is slow.
- Query p99 rises on block reads.
- Pod restarts take 15 minutes to replay the WAL.

This is an **I/O performance** incident, not simply a capacity shortage. You need:
- CSI IOPS, throughput, and latency metrics.
- Node disk latency / `iostat` in authorized environments.
- `prometheus_tsdb_compactions_failed_total`, WAL replay duration, and head append latency metrics.
- Kubelet events for mount/unmount/CSI errors.
- Query/rule error metrics and load tests.

### 9.5. Caution When Expanding PVCs

Some StorageClasses support `allowVolumeExpansion: true` and CSI online/offline resizing, but editing `Prometheus.spec.storage.volumeClaimTemplate` **does not necessarily resize already-created PVCs automatically**. Operator documentation outlines specific procedures depending on version and controller; doing it improperly can trigger StatefulSet reconciliation errors or Pod disruption.

A safe procedure:
1. Inspect `kubectl get storageclass`, `allowVolumeExpansion`, and CSI driver support.
2. Confirm the exact PVCs belonging to each replica/shard.
3. Snapshot/backup and evaluate rollback.
4. Test resizing in staging following your Operator and CSI version documentation.
5. Roll out one replica at a time with change approval.
6. Verify the **actual filesystem size inside the container**, not just `PVC.spec.requests.storage`.
7. After resizing, monitor WAL, compaction, queries, and disk alerts.

**Never run `kubectl delete pvc` to force "provisioning a larger PVC"**: depending on the reclaim policy, that can wipe all local history.

### 9.6. Do Not Treat Local TSDB PVCs as Your Only Backup

Two PVCs in two zones still do not protect against:
- A shared storage backend failure.
- Accidental deletion of the namespace or PVCs.
- A bad relabeling change that drops metrics on both replicas.
- Identical software bugs causing TSDB corruption.
- Ransomware or compromised credentials.

HA Pod placement and PVC persistence are core parts of **availability**, whereas backups, remote-write, retention, and restore drills address durability and recovery under RPO/RTO.

## 10. Storage Topology: Pods Want Zone Separation While PVs Are Zone-Locked

### 10.1. Cloud Block Volumes Are Often Zonal

Many CSI cloud block volumes have availability-zone topology constraints. If `PVC replica-0` is bound in `zone-a`:
- Pod replica-0 must normally be scheduled on a node in `zone-a` to attach the volume.
- The Pod cannot freely move to `zone-b` merely because `zone-a` has no available nodes.
- The scheduler must satisfy **Pod affinity/spread + PV node affinity + Node capacity** simultaneously.

Consequently, a `topologySpreadConstraints` rule saying "spread across 3 zones" can leave Pods **Pending** if all PVCs were already provisioned in one zone or another zone lacks suitable nodes.

### 10.2. `WaitForFirstConsumer` Is a Key Choice

A StorageClass configured with:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-zonal-ssd
provisioner: csi.example.org
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

This is a **StorageClass field sketch**, not a production-ready manifest: `csi.example.org` is a placeholder; the real driver must exist and support the volume type and topology. Real parameters, zone topology, and `allowedTopologies` depend on the provider.

`WaitForFirstConsumer` delays binding and provisioning until the scheduler evaluates Pod node/zone constraints when choosing placement. This avoids one class of deadlock where a PV is pre-provisioned in a zone where the Pod cannot run, though it **does not turn a single-zone volume into a multi-zone volume** and does not guarantee automatic recovery if an entire zone goes down.

### 10.3. A Pending Scenario Caused by PVC and Spread Conflict

Suppose:
- The cluster has zones A and B.
- `prometheus-0`'s PVC is in zone A.
- `prometheus-1`'s PVC is also already bound in zone A.
- Hard anti-affinity requires the two replicas to be in **different zones**.

The scheduler cannot place replica-1 in zone B because its PVC is locked to zone A, nor in zone A because of the hard rule. The Pod stays Pending with events citing `volume node affinity conflict` or `pod anti-affinity rules`.

**Do not immediately delete PVC-1** just to clear the error; you will lose replica-1's data. Instead, use a plan covering backup/restore, PV topology awareness, CSI-supported volume migration if any, and hard vs. soft placement aligned with RPO.

### 10.4. Read-Only Checks

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl get pv
kubectl get storageclass
kubectl -n monitoring describe pod <prometheus-pod>
kubectl -n monitoring describe pvc <pvc-name>
kubectl get nodes -L topology.kubernetes.io/zone
```

In Markdown examples, placeholders `<prometheus-pod>` and `<pvc-name>` are **markers to replace with real names**—do not paste angle brackets into a shell (where they act as redirection operators). Verify the actual StorageClass, PV names, and observed events.

### 10.5. Topology-Aware HA Is More Than Node Separation

A deployment must clarify its failure domains:
- **Node:** two replicas on two distinct nodes reduces common-node failures.
- **Zone:** where storage and Kubernetes support it, separate across two zones.
- **Region:** a multi-zone Kubernetes cluster still shares one control plane; multi-region resilience generally requires multiple clusters or remote backends, not just `topologySpreadConstraints`.
- **Storage backend:** PVs across two zones can still share a storage backend or control-plane failure.
- **Network/API:** shared DNS, Ingress, or receiver failures can affect both replicas.
- **Query/alert path:** ensure Grafana, query frontend, and Alertmanager have HA and proper replica labels.

Do not treat `replicas: 2` + two PVCs as an architecture free of single points of failure.

## 11. Spreading Replicas Across Distinct Nodes and Zones

### 11.1. Pod Anti-Affinity: Soft Preference vs. Hard Requirement

Kubernetes offers:
- `preferredDuringSchedulingIgnoredDuringExecution`: **prefers** not co-locating on the same node/zone if possible; the scheduler may still co-locate when tight on space.
- `requiredDuringSchedulingIgnoredDuringExecution`: **refuses to schedule** a Pod onto a violating node/zone, even leaving the Pod Pending.
- `topologyKey: kubernetes.io/hostname`: node boundary.
- `topologyKey: topology.kubernetes.io/zone`: availability zone boundary.

Do not set hard anti-affinity on zone if the cluster effectively has only **one** eligible zone and the service must stay up; the second replica may remain Pending indefinitely.

### 11.2. Example Hard **Node** Separation

Fragment of Operator `Prometheus.spec`:

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            operator.prometheus.io/name: platform
        topologyKey: kubernetes.io/hostname
```

Meaning: do not schedule two Pods carrying `operator.prometheus.io/name=platform` onto the same node. **However, `labelSelector` must match the actual Pod labels generated by your Operator/chart.** If resource names or Operator conventions differ, inspect `kubectl get pod --show-labels` and adjust the selector. A selector that matches zero Pods looks configured on paper while **failing to prevent co-location**.

This is a fragment; it works only inside `spec.affinity` and must conform to your CRD version.

### 11.3. Topology Spread Preferring Zone Separation

Example under `Prometheus.spec.topologySpreadConstraints`:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        operator.prometheus.io/name: platform
```

`ScheduleAnyway` tells the scheduler to **prefer** minimizing skew, **without guaranteeing** two replicas always land in different zones. Setting `whenUnsatisfiable: DoNotSchedule` can leave a Pod Pending if `maxSkew` cannot be met; you need sufficient eligible zones, node capacity, PV topology, and a matching `labelSelector`.

### 11.4. Combining Two Constraints for Node Separation and Zone Preference

A reference policy:
- Hard pod anti-affinity on `kubernetes.io/hostname` to prevent node co-location.
- Soft topology spread on `topology.kubernetes.io/zone` to prefer different zones.
- A PV StorageClass supporting `WaitForFirstConsumer` so CSI provisions the volume in the zone chosen for Pod placement.
- A PDB to protect one replica during controlled drains.
- Continuous monitoring of actual placement, because soft spread **is not guaranteed to succeed**.

For sites where zonal HA is **mandatory** and infrastructure supports it, hard zone separation can be used, accepting the availability trade-off when nodes are exhausted or PVs are pinned to the wrong zone.

### 11.5. `topologySpreadConstraints` Does Not Move Running Pods

These are **scheduling constraints** evaluated when a Pod is created/scheduled. If two replicas are already on the same node or zone, changing preferences will not automatically "teleport" existing Pods to a new zone. Triggering rescheduling or a rollout carries availability and WAL replay risk and requires testing under a runbook while protecting PVCs.

### 11.6. NodeSelector, Taints, and Tolerations Can Make Hard Rules Unsatisfiable

If a Prometheus CR has:
- `nodeSelector` selecting only two nodes in zone A;
- Hard zone anti-affinity requiring two zones;
- Un-tolerated taints on zone B;
- PVCs already bound in zone A;

then having the second replica stay Pending is the **correct enforcement of your constraints**, not a scheduler bug. Use `kubectl describe pod` events to find the conflicting constraints rather than stripping security settings or taints arbitrarily.

### 11.7. Separating Replicas Can Increase Network Cost

Pods in different zones can increase:
- Cross-zone scrape traffic when targets/SD endpoints reside in another zone.
- Cross-zone remote-write egress.
- Latency for query federation, Thanos sidecar, or remote endpoints.
- CSI replication or cross-zone storage charges.

Good HA design measures cost and latency against SLOs rather than blindly optimizing geography with hard rules.

## 12. PodDisruptionBudget (PDB): Protecting Against Controlled Drains

### 12.1. Which Scenarios Does a PDB Protect Against?

Kubernetes `PodDisruptionBudget` protects Pod availability during **voluntary disruptions** that use the **Eviction API**, such as `kubectl drain` in standard workflows.

A PDB **does not protect against**:
- Node power loss.
- Zone network partition.
- Kernel panic.
- Kubelet/OOM evictions under memory pressure (involuntary disruptions).
- Certain Pod or StatefulSet rolling update paths that do not go through the Eviction API per Kubernetes docs.

Do not treat a PDB as HA protection against all outages.

### 12.2. Example PDB for Two Replicas, One Shard

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: prometheus-platform
  namespace: monitoring
spec:
  minAvailable: 1
  selector:
    matchLabels:
      operator.prometheus.io/name: platform
```

The selector must match the **running Pod labels**. When both replicas are Ready, a compliant drain can evict one Pod (subject to budget and other rules), leaving one Pod serving. If one replica is already NotReady, `disruptionsAllowed` drops to 0 and the drain is blocked—an intentional trade-off to protect the service.

### 12.3. `minAvailable: 1` Is Insufficient for Sharded Deployments

With `shards=3` and `replicas=2`, a single shared PDB selector with `minAvailable: 1` only enforces **one Pod total out of all 6**, not one Pod **per shard**. You could lose all Pods of shard B while keeping multiple Pods of shard A.

With sharding, scope PDBs by **shard ownership** and actual shard labels, or use the mechanism provided by your Operator/chart; verify exact behavior. Budget sizing must match shard counts and failure domains.

### 12.4. Deliberately Choosing Between `minAvailable` and `maxUnavailable`

For two HA replicas:
- `minAvailable: 1` expresses that at least one replica must remain available.
- `maxUnavailable: 1` can yield similar behavior when exactly two healthy replicas exist.
- If one Pod is NotReady and one is Ready, draining the Ready Pod may be blocked by the PDB.

When using PDBs alongside Pods stuck never-healthy, understand `unhealthyPodEvictionPolicy` for your Kubernetes version (for instance `AlwaysAllow` is recommended in docs when draining nodes hosting unhealthy Pods). Never weaken a PDB just to delete all replicas at once.

### 12.5. Inspecting PDB Before Maintenance

```bash
kubectl -n monitoring get pdb
kubectl -n monitoring describe pdb prometheus-platform
kubectl -n monitoring get pod -o wide
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

Verify:
- `currentHealthy`, `desiredHealthy`, `disruptionsAllowed`.
- Does the Pod selector match both replicas?
- Is the remaining replica actually Ready with healthy queries and rules?
- Can PVCs/CSIs attach on the replacement node?
- Are WAL replay time and `terminationGracePeriod` compatible with the drain window?

**Do not run `kubectl drain` on production just to test a PDB.** Only drain during approved maintenance windows with a rollback plan.

## 13. Prometheus Operator: Sample Config Combining All Four Layers

### 13.1. An Illustrative Prometheus CR

This example combines:
- Two replicas, one shard.
- 1 vCPU request / 4Gi memory request; 3 vCPU and 8Gi limits.
- Dedicated 100Gi PVC per replica on an illustrative `example-zonal-ssd` StorageClass.
- Hard node anti-affinity, soft zone topology spread.
- A 20-minute startup budget to allow WAL replay.
- Illustrative UID/GID matching the default image; verify against your real image and CSI.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  replicas: 2
  shards: 1
  serviceAccountName: prometheus-platform

  serviceMonitorSelector:
    matchLabels:
      monitoring: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      prometheus-scrape: enabled

  scrapeInterval: 15s
  evaluationInterval: 30s
  maximumStartupDurationSeconds: 1200

  resources:
    requests:
      cpu: "1000m"
      memory: "4Gi"
    limits:
      cpu: "3000m"
      memory: "8Gi"

  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: example-zonal-ssd
        resources:
          requests:
            storage: 100Gi

  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    fsGroup: 65534

  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              operator.prometheus.io/name: platform
          topologyKey: kubernetes.io/hostname

  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          operator.prometheus.io/name: platform
```

**Do not use this YAML directly as a production-ready manifest.** It omits RBAC, ServiceMonitors, namespace labels, storage provisioning, alerts, networking, secrets, backups, and Pod lifecycle policies. Your Operator and image versions determine valid fields. In particular, `operator.prometheus.io/name` is an illustrative selector following Operator conventions; **verify actual Pod labels** before relying on anti-affinity, spread, or PDB. If the labels do not match, the policy will not separate replicas as expected.

### 13.2. Why Are CPU/Memory Requests and PVC Size Unrelated?

- `resources.requests.cpu`/`memory` govern **container compute scheduling**.
- `storage.volumeClaimTemplate.spec.resources.requests.storage` governs **PVC size**.
- Both use the name `resources.requests`, yet they control **different resource types and controllers**.
- `storageClassName` + provisioner govern PV creation, topology, and I/O budget.
- `maximumStartupDurationSeconds` governs startup/WAL replay time, not retention duration.

Never put `storage: 100Gi` under `resources.limits` or `cpu: 2` under the PVC spec.

### 13.3. Verify Effective State Instead of Reading Git Alone

A newly applied CR whose Pods still run the old template can be caused by:
- Operator reconciliation failure.
- CRD schema rejecting a field or version.
- Admission, ResourceQuota, or LimitRange rejection.
- StatefulSet update waiting on rollout.
- PVC template changes not resizing existing volumes automatically.
- Scheduler unable to place a Pod due to hard anti-affinity or PV node affinity.

Inspect:

```bash
kubectl -n monitoring get prometheus platform -o yaml
kubectl -n monitoring get statefulset -o wide
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl -n monitoring describe prometheus platform
```

These commands are **read-only**. On clusters without Prometheus Operator CRDs, `get prometheus` fails with "resource type not found"; that indicates you should verify the deployment method rather than installing CRDs ad hoc.

### 13.4. The Rendered Pod Spec Is the Final Source of Truth

```bash
kubectl -n monitoring get pod <pod-name> -o yaml
```

Replace `<pod-name>` with a real Pod name—do not copy the placeholder into a shell. Check:
- `spec.containers[].resources` for **each** container.
- `spec.containers[].startupProbe`, `readinessProbe`, `livenessProbe`.
- `spec.volumes`, `volumeMounts`, and data path.
- `spec.affinity`, `topologySpreadConstraints`, `nodeSelector`, `tolerations`.
- `status.containerStatuses` (Ready, RestartCount, LastTerminationState).
- `spec.nodeName` and the node's zone label.
- Whether the PVC is bound and attached in the right zone.

A Helm values file stating `podAntiAffinity: hard` proves nothing if the chart changed schema or the rendered spec dropped the rule.

### 13.5. Config Inside Prometheus Differs from the CR

Prometheus Operator renders a Prometheus configuration containing `global`, `scrape_configs`, `rule_files`, `alerting`, `remote_write`, and TSDB settings based on CR fields. Operators must distinguish:
1. The Kubernetes CR `kind: Prometheus`, which manages pods, resources, storage, and scheduling.
2. The Kubernetes `StatefulSet`/Pods created by the Operator.
3. Prometheus `prometheus.yml`, which is the **in-process** configuration for scraping, labels, rules, and runtime storage.
4. Helm/chart values, which span both the CR and supporting resources.

**Do not hand-edit rendered files inside a Pod** expecting Operator reconciliation to preserve them; update the proper GitOps/CR/Secret source.

## 14. Self-Managed StatefulSet: Knowing the Extra Responsibilities

### 14.1. Minimal Anatomy of a StatefulSet

Without an Operator, a `StatefulSet` provides stable identities and `volumeClaimTemplates`, while you remain responsible for scrape configs, rules, RBAC, ConfigMaps, StatefulSet rollouts, anti-affinity, PDB, and Services.

The snippet below is **only a `StatefulSet.spec` fragment** and cannot be applied standalone:

```yaml
serviceName: prometheus-headless
replicas: 2
selector:
  matchLabels:
    app: prometheus
template:
  metadata:
    labels:
      app: prometheus
  spec:
    terminationGracePeriodSeconds: 600
    affinity:
      podAntiAffinity:
        requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchLabels:
                app: prometheus
            topologyKey: kubernetes.io/hostname
    containers:
      - name: prometheus
        image: quay.io/prometheus/prometheus:v3.0.0
        args:
          - --config.file=/etc/prometheus/prometheus.yml
          - --storage.tsdb.path=/prometheus
        resources:
          requests:
            cpu: "1000m"
            memory: "4Gi"
          limits:
            memory: "8Gi"
        ports:
          - name: web
            containerPort: 9090
        startupProbe:
          httpGet:
            path: /-/ready
            port: web
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 120
        readinessProbe:
          httpGet:
            path: /-/ready
            port: web
          periodSeconds: 10
          timeoutSeconds: 5
        livenessProbe:
          httpGet:
            path: /-/healthy
            port: web
          periodSeconds: 15
          timeoutSeconds: 5
        volumeMounts:
          - name: prometheus-data
            mountPath: /prometheus
volumeClaimTemplates:
  - metadata:
      name: prometheus-data
    spec:
      accessModes:
        - ReadWriteOnce
      storageClassName: example-zonal-ssd
      resources:
        requests:
          storage: 100Gi
```

**Warning:** It omits the `prometheus.yml` mount, Service, RBAC, Pod security, and network security, so this **is not a complete production workload**. Image/version and paths must remain consistent. `volumeClaimTemplates` and `template.spec` belong directly under StatefulSet `spec`; they do **not** take this same form inside an Operator `Prometheus.spec` CR.

### 14.2. Why Use a StatefulSet Instead of a Regular Deployment?

For Prometheus Server with local data:
- StatefulSet assigns stable pod identities (e.g., `prometheus-0`/`prometheus-1`).
- `volumeClaimTemplates` creates a dedicated PVC per ordinal replica.
- When a Pod is recreated under the same ordinal, the controller reattaches its retained PVC.
- Per-replica TSDB instances do not share a single volume or path.

A Deployment **can** run Prometheus when local persistence is unnecessary or in specialized architectures, but a Deployment sharing one RWO PVC is not a safe HA TSDB architecture. Volume ownership and restart behavior must be explicit.

### 14.3. Shutdown Grace Period Does Not Guarantee Zero Loss

`terminationGracePeriodSeconds: 600` gives kubelet a grace window for clean shutdown per Pod lifecycle events. Prometheus needs time for shutdown, WAL flushing, and draining query traffic, yet:
- Force deletion or Node power loss bypasses graceful termination.
- Remote-write queues have their own flush deadlines.
- 600s does not guarantee the remote receiver can absorb the entire backlog.
- Setting an overly long grace period slows down drains and upgrades.

Measure actual shutdown/restart duration and align it with your maintenance SLA rather than copying 600s as a universal default.

### 14.4. Operator Can Generate Multiple Containers

If you configure `terminationGracePeriodSeconds` alongside a Thanos sidecar, check shutdown and readiness of the sidecar as well. A PDB with `minAvailable: 1` and rolling updates do not automatically guarantee Grafana endpoints route exclusively to a Ready Pod throughout rollout; run query/alert smoke tests.

## 15. Dashboards and PromQL Monitoring All Four Layers

### 15.1. Key Signal Groups

| Group | Reference Metrics | Goal |
| --- | --- | --- |
| CPU | `container_cpu_usage_seconds_total`, `container_cpu_cfs_throttled_periods_total` | Detect throttling |
| Memory | `container_memory_working_set_bytes`, `process_resident_memory_bytes` | Peak / approaching limit |
| Restarts/OOM | `kube_pod_container_status_restarts_total`, `kube_pod_container_status_last_terminated_reason` | Distinguish restarts and causes |
| K8s Ready | `kube_pod_status_ready`, `kube_pod_container_status_ready` | Replica availability |
| Scheduling | Pod phase, `kube_pod_status_unschedulable`, events | Pending due to placement/resources |
| Storage PVC | `kubelet_volume_stats_available_bytes`, `capacity_bytes`, `used_bytes` | Capacity |
| TSDB | `prometheus_tsdb_head_series`, `prometheus_tsdb_compactions_failed_total` | Cardinality/compaction |
| WAL replay | `prometheus_tsdb_data_replay_duration_seconds`, startup logs | Startup budget |
| Rules | `prometheus_rule_group_iterations_missed_total` | Evaluation performance |
| Scrape | `up`, `scrape_duration_seconds` | Collection quality |
| Remote write | `prometheus_remote_storage_samples_pending`, `samples_failed_total` | Delivery health |

Metrics from kubelet, cAdvisor, kube-state-metrics, and Prometheus may vary in names, labels, or availability depending on cluster, provider, and version. Before relying on an expression, check metric families and labels in the live query table. **Do not** assume missing series means `0` (healthy).

### 15.2. CPU Throttling Ratio (Specifically Ratio of CFS Periods)

```promql
sum by (namespace,pod,container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="monitoring",
    container="prometheus"
  }[5m])
)
/
clamp_min(
  sum by (namespace,pod,container) (
    rate(container_cpu_cfs_periods_total{
      namespace="monitoring",
      container="prometheus"
    }[5m])
  ),
  1e-9
)
```

A result of `0.4` means roughly 40% of observed scheduling **periods experienced throttling**, **not** that 40% of CPU cores were lost. Alert thresholds should be paired with query latency, rule missed iterations, and scrape metrics.

### 15.3. CPU Usage by Pod

```promql
sum by (namespace,pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="monitoring",
    container="prometheus"
  }[5m])
)
```

Unit is vCPU cores. With two replicas, keep `pod` in the grouping so a slow or contended Pod stands out rather than getting masked in an aggregate sum.

### 15.4. Memory Working Set

```promql
container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}
```

Display in MiB/GiB alongside the memory limit of the **exact container** (`kube_pod_container_resource_limits` if kube-state-metrics exports it). Note that label sets between these two metrics may differ; use controlled vector matching or display two separate panels instead of dividing carelessly.

### 15.5. OOM/Restarts

```promql
increase(
  kube_pod_container_status_restarts_total{
    namespace="monitoring",
    container="prometheus"
  }[15m]
)

kube_pod_container_status_last_terminated_reason{
  namespace="monitoring",
  container="prometheus",
  reason="OOMKilled"
}
```

`last_terminated_reason` is a gauge reflecting the **most recent termination** (when present), not a counter of OOM events; it can stay `1` long after the Pod recovers. To identify a new OOM, combine **restart increases**, events, and container `lastState`.

### 15.6. Replica Readiness

```promql
kube_pod_status_ready{
  namespace="monitoring",
  condition="true",
  pod=~"prometheus-platform.*"
}
```

This expression uses an illustrative Pod naming pattern; avoid overly broad regexes that mix multiple Prometheus installations. For a two-replica deployment, total Ready < 2 signals degradation, though you need expected inventory and protection against missing KSM metrics causing false conclusions.

### 15.7. Disk Space %

```promql
100 * (
  1 -
  kubelet_volume_stats_available_bytes{namespace="monitoring"}
  /
  kubelet_volume_stats_capacity_bytes{namespace="monitoring"}
)
```

Filter by `persistentvolumeclaim` so only Prometheus PVCs are included; keep per-PVC panels if multiple volume types exist. Always add a panel for raw available bytes to distinguish 90% used on a 10Gi volume from 90% used on a 1Ti volume.

### 15.8. TSDB Cardinality and Compaction Failures

```promql
prometheus_tsdb_head_series

increase(
  prometheus_tsdb_compactions_failed_total[1h]
)

prometheus_tsdb_data_replay_duration_seconds
```

`prometheus_tsdb_data_replay_duration_seconds` exposes replay duration according to your version; do not describe it as a histogram if the exporter exposes a Gauge. When Prometheus crashes mid-replay, self-metrics may **not be scraped at all**; inspect logs and Pod events.

### 15.9. Placement Cannot Be Verified by a Single Metric Sum

To see which nodes and zones both replicas actually run on, the direct and accurate method is:

```bash
kubectl -n monitoring get pods -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n monitoring get pods --show-labels
```

If building a placement dashboard from `kube_pod_info` + `kube_node_labels`, join properly on `node` and `cluster` to avoid many-to-many errors from duplicate instance/node names. Do not rely on `sum(kube_pod_status_ready)` alone to claim HA across two failure domains.

## 16. Alerting Rules for Resources, Readiness, and Storage

### 16.1. Place Alerts in the Right Failure Domain

A `PrometheusPodNotReady` alert **evaluated by the failing Prometheus itself** might never reach Alertmanager. Maintain:
- A peer Prometheus Server replica or an independent monitoring stack checking the Pods.
- Independent scraping of kube-state-metrics, kubelet, and cAdvisor.
- HA Alertmanager and notification paths independent of any single Pod.
- Alerts for **missing source metrics** (unreachable KSM/kubelet), never treating "No data" as healthy.

The rules below are **staging YAML examples**, not production-approved thresholds.

### 16.2. Illustrative Rule Group

```yaml
groups:
  - name: prometheus-kubernetes-resources
    interval: 30s
    rules:
      - alert: PrometheusPodNotReady
        expr: |
          kube_pod_status_ready{
            namespace="monitoring",
            pod=~"prometheus-platform.*",
            condition="true"
          } == 0
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus Pod is not Ready: {{ $labels.pod }}'
          description: >-
            Check startup/WAL replay, probes, OOM,
            disk pressure, and PVC attachment.

      - alert: PrometheusHighCPUThrottling
        expr: |
          (
            sum by (namespace,pod,container) (
              rate(container_cpu_cfs_throttled_periods_total{
                namespace="monitoring",
                container="prometheus"
              }[5m])
            )
            /
            clamp_min(
              sum by (namespace,pod,container) (
                rate(container_cpu_cfs_periods_total{
                  namespace="monitoring",
                  container="prometheus"
                }[5m])
              ),
              1e-9
            )
          ) > 0.4
        for: 15m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'High Prometheus CPU throttling: {{ $labels.pod }}'
          description: >-
            Over 40% of CFS periods experienced throttling.
            Compare query/rule/scrape latency and resource limits.

      - alert: PrometheusPVCFreeSpaceLow
        expr: |
          (
            kubelet_volume_stats_available_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~".*prometheus.*"
            }
            /
            kubelet_volume_stats_capacity_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~".*prometheus.*"
            }
          ) < 0.15
        for: 10m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: 'Prometheus PVC free space below 15%: {{ $labels.persistentvolumeclaim }}'
          description: >-
            Review retention, WAL/Head peaks, compaction,
            StorageClass, and safe resize plan.

      - alert: PrometheusTSDBCompactionFailed
        expr: |
          increase(prometheus_tsdb_compactions_failed_total[30m]) > 0
        for: 2m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: 'Prometheus TSDB compaction failed: {{ $labels.instance }}'
          description: >-
            Inspect PVC filesystem, latency, and logs.
            Do not delete WAL or blocks arbitrarily.

      - alert: PrometheusUnexpectedContainerRestarts
        expr: |
          increase(kube_pod_container_status_restarts_total{
            namespace="monitoring",
            container="prometheus"
          }[15m]) > 1
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus container restarted multiple times: {{ $labels.pod }}'
          description: >-
            Check lastState OOMKilled, startup/liveness probes,
            WAL replay, and Node/CSI events.
```

**Limitations of these rules:**
- Pod/PVC regexes are **illustrative**; verify actual names and labels.
- KSM/cAdvisor/kubelet series must be present. If a Pod vanishes completely, `ready == 0` may produce no output; pair with a separate expected-inventory alert.
- The 40% throttled-periods and 15% free-disk thresholds are not universal standards.
- `increase` on a Counter can extrapolate and return fractional values; do not treat it as an exact raw audit count.
- `for` checks persistence of the condition, not the root cause.
- Never assume `PodNotReady` means "scraping stopped" without checking the process and targets.
- Run these rules in a **reliable monitoring system** outside the same failure domain as the Prometheus being monitored.

### 16.3. Validating Rules Before Deployment

```bash
promtool check rules prometheus-kubernetes-alerts.yml
promtool test rules prometheus-kubernetes-test.yml
```

`test rules` requires matching test fixtures and is not auto-generated from alert YAML. Inside Kubernetes, verify that the `PrometheusRule` is selected by Prometheus's selector and loaded by the rule engine, since a valid YAML file alone does not ensure evaluation.

## 17. Symptom-Based Troubleshooting Runbook

### 17.1. General 14-Step Procedure

1. **Assess blast radius:** Is cluster alerting still running? Which replica is Grafana querying? Is there a remote-write/Thanos/Mimir fallback?
2. **Gather inventory:** Expected replicas/shards, Prometheus CR, StatefulSet/Pods/PVCs/PDBs/Nodes.
3. **Check Pod phase/Ready/restarts:** `Pending`, `ContainerCreating`, `Running NotReady`, `CrashLoopBackOff`, and `OOMKilled` are distinct branches.
4. **Read Events:** Scheduler, kubelet probes, CSI provisioner/attach, Eviction, ResourceQuota.
5. **Inspect actual resource requests/limits:** Check every container, not just CR/Helm values.
6. **Inspect WAL replay:** Check logs, startup budget, and whether liveness kills occur before readiness.
7. **Check disk:** PVC Bound/zone/node affinity, available bytes, WAL/Head/compaction pressure.
8. **Check volume permissions:** UID/GID/`fsGroup`/CSI policy; never use chmod 777.
9. **Verify placement:** Are both HA replicas on independent nodes and zones? Are hard rules making scheduling impossible?
10. **Check PDB:** `disruptionsAllowed` and selectors; never drain when no healthy replica remains.
11. **Verify data quality:** Scrape duration, `up`, missed rules, query latency, remote_write backlog.
12. **Apply the minimal fix:** Address the root cause (memory, CPU, PVC, CSI, selectors, topology) with canary and approval.
13. **Protect data:** Do not delete PVCs, WAL, or Head, and do not force-delete Pods without an RPO plan.
14. **Verify recovery:** Both replicas Ready, both scraping/evaluating rules cleanly, PVC history intact, query/alert routing healthy, and actual node/zone placement verified.

### 17.2. Case A — Pod Pending Due to CPU/Memory Request

**Signals:** Pod `Pending`, events showing `Insufficient cpu` or `Insufficient memory`. PVC may already be Bound.

**Action:** Compare `requests` against Node allocatable, quotas, autoscaler, taints/tolerations, and affinity. Lower requests **only if measured workload still fits**, or add capacity / scale the node pool; never set near-zero requests to trick the scheduler when Prometheus actually needs several GiB.

### 17.3. Case B — Pod Pending Due to Hard Anti-Affinity

**Signals:** Scheduler reports `didn't match pod anti-affinity rules`; two replicas require distinct nodes while the cluster has only one eligible node.

**Action:** Reconcile availability vs. schedulability requirements. Add an eligible node/zone or convert hard to soft with approval; if co-location on one node is accepted, do not claim node-failure HA compliance.

### 17.4. Case C — PVC Pending / FailedAttach / Multi-Attach

**Signals:** `volume node affinity conflict`, `FailedAttachVolume`, `Multi-Attach error`, PVC Pending, or node/zone mismatch.

**Action:** Inspect StorageClass, `WaitForFirstConsumer`, PV `nodeAffinity`, CSI topology, and attach state. Do not delete the PVC; if volume migration is needed, execute snapshot/restore, storage-specific failover, and a downtime plan.

### 17.5. Case D — Slow WAL Replay, CrashLoopBackOff

**Signals:** Logs show replay in progress, startup/liveness probe failures, container killed before becoming Ready.

**Action:** Compare observed replay time against the startup window; inspect disk I/O, WAL size, memory, and log errors. Adjust `maximumStartupDurationSeconds`/probes per your version only when replay is legitimate; if the WAL is corrupted or the filesystem is failing, perform TSDB recovery/restore rather than endlessly extending wait timeouts.

### 17.6. Case E — OOMKilled After Cardinality Growth

**Signals:** `lastState.terminated.reason=OOMKilled`, Head series rising, memory peak near limit.

**Action:** Locate dynamic labels such as `user_id`/`request_id`, heavy queries, remote_write queues, and resource budgets. Fix instrumentation/limits/queries first; scale RAM with canary validation and Node capacity. Never delete series data from the PVC to cure OOM.

### 17.7. Case F — High CPU Throttling While Readiness Stays 200

**Signals:** Throttled CFS periods > 40%, missed rule iterations, rising query p95, scrape timeouts.

**Action:** Review CPU limits/requests, query workload, node contention, compaction/I/O, and Head series. Where policy allows, increase CPU request/limit or reduce query load; readiness 200 does not prove SLO compliance.

### 17.8. Case G — PVC Has Free Space Yet I/O Is Too Slow

**Signals:** Volume 30% free, yet WAL replay takes 20 minutes and compactions/queries crawl.

**Action:** Check storage IOPS/throughput/latency, CSI throttling, noisy neighbors, and filesystem health. Increasing PVC **size** does not automatically increase IOPS across all StorageClasses; check provider behavior and consider volume tier/StorageClass, migration, and backups.

### 17.9. Case H — Drain Blocked by PDB

**Signals:** `kubectl drain` cannot evict the Prometheus Pod because `disruptionsAllowed=0`.

**Action:** Ensure the peer replica is Ready with healthy queries and rules; if it is NotReady, fix it first. In sharded deployments, ensure a healthy replica remains for **each shard**. Never force-delete production PDBs or Pods just to "unblock the drain" without approved RTO/RPO.

### 17.10. Case I — Two Replicas in the Same Zone Despite Spread

**Signals:** `topologySpreadConstraints.whenUnsatisfiable=ScheduleAnyway`, both Pods in zone A while zone B lacks compatible PVC topology, capacity, or tolerations.

**Action:** This is expected behavior of a **soft preference**. Inspect eligible domains and actual placement; if multi-zone HA is mandatory, design matching hard constraints alongside PV provisioning / `WaitForFirstConsumer`, then canary. Never report "zone HA PASS" simply because `topologySpreadConstraints` is present in YAML.

### 17.11. Prohibited / Unsafe Actions

- Running `kubectl delete pvc`/`kubectl delete pv` to resolve Pending or disk-full without backups and an RPO plan.
- Manually deleting `wal/` or `chunks_head/` to free space without a dedicated TSDB recovery runbook.
- Force-deleting both HA replicas simultaneously, bypassing PDB and termination grace.
- Enabling a writable shared RWX volume for two active TSDB writers.
- Running Prometheus as root or `chmod -R 777` to hack around storage permissions.
- Disabling all health probes to hide a CrashLoop instead of fixing WAL, I/O, or memory root causes.
- Setting memory requests near zero so the scheduler accepts the Pod only for it to OOM or get evicted immediately.
- Adding strict hard scheduling rules without checking node labels, PV topology, and quotas.
- Treating a Ready Pod as proof that all scrapes, rules, Alertmanager notifications, and remote_write work.
- Claiming "zero data loss" without verifying samples in local and remote backends.

## 18. Read-Only Lab and Staging Test Matrix

### 18.1. Prerequisites

This lab requires Kubernetes with Prometheus Operator/CRD **or** a self-managed StatefulSet, with `get/list/describe/logs` permissions. Write/config changes or test node drains must be executed **only in an approved staging environment**. Where permissions are insufficient, mark `NOT_RUN`.

### 18.2. Step 1 — Inventory

```bash
kubectl -n monitoring get prometheus
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
kubectl get storageclass
kubectl -n monitoring get pdb
```

Record expected `replicas`/`shards`, Pod/PVC counts, PVC `Bound` state, and node assignments. If `get prometheus` has no CRD, verify whether a native Helm StatefulSet or another deployment method is used.

### 18.3. Step 2 — Inspect a Pod's Resources, Probes, and Volumes

```bash
kubectl -n monitoring get pod <pod-name> -o yaml
kubectl -n monitoring describe pod <pod-name>
kubectl -n monitoring logs <pod-name> -c prometheus --tail=100
```

Replace `<pod-name>` with a real Pod name. Record CPU/memory requests and limits, startup/readiness/liveness fields, PVC mounts, last termination reason, and probe events.

### 18.4. Step 3 — Cross-Check PV Topology Against Pod Placement

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pv
kubectl -n monitoring get pvc -o wide
kubectl -n monitoring get pods -o wide
```

Check volume `nodeAffinity`/StorageClass zone and whether the HA pair lands on distinct nodes/zones. Do not mark PASS if zone labels are absent or `ScheduleAnyway` is merely a soft preference.

### 18.5. Step 4 — Self-Monitoring Queries

On a Prometheus query engine with available data, inspect:

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

increase(prometheus_tsdb_compactions_failed_total[1h])

increase(prometheus_rule_group_iterations_missed_total[1h])

kubelet_volume_stats_available_bytes{namespace="monitoring"}

kube_pod_status_ready{namespace="monitoring",condition="true"}

increase(kube_pod_container_status_restarts_total{namespace="monitoring"}[1h])
```

A broken Prometheus instance may be unable to query itself; use an independent monitoring instance. Record NaN/No data accurately rather than filling zero.

### 18.6. Step 5 — Inspect Startup and WAL Replay

If a Pod recently restarted in staging, inspect its logs and `prometheus_tsdb_data_replay_duration_seconds` if exposed. Calculate the startup window from **rendered** probes and compare against replay P95/P99. Do not restart production Pods just to measure WAL replay.

### 18.7. Step 6 — Check PDB Budget and Failure Domains

```bash
kubectl -n monitoring get pdb -o wide
kubectl -n monitoring describe pdb prometheus-platform
kubectl -n monitoring get pods --show-labels
```

Confirm `currentHealthy`/`desiredHealthy`/`disruptionsAllowed` and the label selector. When `shards > 1`, verify whether PDB protects each shard or only the aggregate Pod count.

### 18.8. Staging Test Matrix

| Test | Condition | Expected Result |
| --- | --- | --- |
| T1 | All Pods/volumes healthy | Two replicas Ready, separate nodes per policy, dedicated PVCs |
| T2 | One Prometheus replica restarts | Peer replica continues queries/rules; restarting replica replays WAL |
| T3 | One node drained via Eviction API | PDB preserves at least the policy-required available Pod count |
| T4 | Simulated single-zone outage | Affected Pods/PVs clearly identified; remaining availability known |
| T5 | PVC approaches capacity threshold | Disk alert fires before full; compaction still runs |
| T6 | CPU throttling induced | Metrics/alerts fire and correlate with query/rule/scrape latency |
| T7 | Controlled OOM test workload | Restart reason/logs/probes diagnose accurately; no data deleted |
| T8 | WAL replay exceeds assumed budget | Startup probe handles properly or misconfiguration alert triggers |
| T9 | Two PVs pinned to same zone + hard zone anti-affinity | Pod Pending with accurate events; PVC not deleted |
| T10 | Sidecar container hits resource limit | Sidecar vs. Prometheus container distinguished accurately |
| T11 | HA replicas scrape same targets | Per-replica ingestion not mistakenly halved as with sharding |
| T12 | Shards > 1 | PDB/placement protects each shard per policy |

Do not execute fault injections on production just to complete the lab. Record `NOT_RUN` and the reason whenever a test cannot be run.

### 18.9. Lab Report Template

```text
DATE_UTC:
CLUSTER_AND_K8S_VERSION:
PROMETHEUS_OPERATOR_VERSION / DEPLOYMENT_TYPE:
PROMETHEUS_IMAGE_VERSION:
EXPECTED_REPLICAS / SHARDS / POD_COUNT:
POD_NAMES / NODES / ZONES:
COMPUTE_REQUESTS_LIMITS_PER_CONTAINER:
POD_READY / RESTARTS / LAST_REASON:
STARTUP_READINESS_LIVENESS_PROBE_WINDOWS:
WAL_REPLAY_DURATION:
PVC_NAMES / PV_NAMES / STORAGE_CLASS:
PVC_CAPACITY / AVAILABLE:
VOLUME_TOPOLOGY / FS_GROUP:
ANTI_AFFINITY / TOPOLOGY_SPREAD:
PDB_CURRENT_HEALTHY / DISRUPTIONS_ALLOWED:
CPU_THROTTLING_RATIO:
HEAD_SERIES / APPEND_RATE:
COMPACTION_ERRORS / RULE_MISSED:
SCRAPE_HEALTH / REMOTE_WRITE_HEALTH:
FAILED_TESTS_OR_NOT_RUN:
ROLLBACK_AND_OWNER:
VERDICT: PASS | NEEDS_FIX | INSUFFICIENT_DATA
```

**PASS** is valid only when mandatory criteria are verified with real data in an authorized environment. Writing Markdown is not testing a live cluster.

## 19. Scenario Exercises with Answers

### Exercise 1 — Do Two Replicas Halve CPU Load?

A Prometheus instance tracks 200,000 series at ~13,333 samples/s. Increasing `replicas` from 1 to 2 without changing shards.

**Answer:** Load is not halved. Two HA replicas normally scrape the same targets; each replica still handles roughly 200,000 series and needs a full resource budget. To partition ingestion, use `shards` along with federated/unified query and rule architecture.

### Exercise 2 — CPU Request vs. Limit

A container requests `500m`, has limit `500m`, and needs 2 cores during compaction. Why is the Pod still Ready while queries slow down?

**Answer:** It is likely hitting CPU CFS throttling at 0.5 cores. Readiness does not measure query/scrape SLOs. Inspect throttled periods, query/rule durations, and Node capacity; tune based on policy and benchmarks.

### Exercise 3 — Low Memory Request

A Pod requests `2Gi`, limits `10Gi`, uses `7Gi`, and the Node is under memory pressure. Can it be Evicted before reaching the limit?

**Answer:** Yes. Kubelet eviction depends on Node pressure, requests, QoS, priority, and live usage. `Evicted` differs from `OOMKilled`; inspect Pod status and events.

### Exercise 4 — OOMKill and WAL Replay

Prometheus restarts, takes 8 minutes to replay the WAL, and liveness kills it after 1 minute. What should you check first?

**Answer:** Check the startup probe / `maximumStartupDurationSeconds`, WAL replay logs, disk I/O, and memory. Provide a startup window suited to valid replay duration; do not delete the WAL.

### Exercise 5 — Healthy=200

`/-/healthy` returns 200, yet remote_write failed samples rise and several targets time out. Is the system healthy end-to-end?

**Answer:** No. The health endpoint only confirms endpoint/process responsiveness per its semantics; it does not prove scraping, TSDB, rules, or remote delivery are working end-to-end.

### Exercise 6 — Readiness Failure

A Pod is NotReady yet the container never restarts. Is this a kubelet bug?

**Answer:** No. Readiness failure mainly removes the Pod from Service endpoints; it does not trigger restarts. Liveness, startup probes, and process exit codes control restarts as configured.

### Exercise 7 — `emptyDir` Losing History

Prometheus Operator runs without `storage.volumeClaimTemplate`. After a Pod is deleted and recreated, local TSDB history disappears.

**Answer:** The Operator defaults to `emptyDir`, whose lifetime matches the Pod. If local retention must survive Pod recreation, configure a dedicated PVC per replica plus backup/DR.

### Exercise 8 — Two Prometheus Instances Sharing an RWX PVC

A team configures two replicas to write to the same `/prometheus` directory on one RWX volume to save cost.

**Answer:** Invalid TSDB design; multiple writers on one path risk lock conflicts and corruption. Use a dedicated PVC per replica and do not treat RWX as shared TSDB replication.

### Exercise 9 — Does RWO Restrict to One Pod?

An RWO PVC is mounted by two Pods on the same Node. Does that violate its definition?

**Answer:** Not necessarily. RWO restricts read-write mounting to a single node, not strictly a single Pod. When single-Pod enforcement is needed and CSI supports it, evaluate `ReadWriteOncePod`.

### Exercise 10 — Both Volumes in Zone A

Hard anti-affinity requires two zones, yet both PVCs are bound in zone A. Replica-1 stays Pending.

**Answer:** The scheduler cannot satisfy both PV node affinity and Pod placement at once. Do not delete the PVC; review storage topology/`WaitForFirstConsumer`, migration/restore options, and hard-vs-soft policies.

### Exercise 11 — Does Soft Spread Guarantee Zone HA?

`whenUnsatisfiable: ScheduleAnyway`; both replicas land in the same zone despite two zones existing.

**Answer:** No, this is a **soft preference**. Check node eligibility, PV topology, and actual placement; if multi-zone HA is mandatory, enforce a hard constraint backed by matching capacity.

### Exercise 12 — Anti-Affinity Selector Mismatch

A CR uses `labelSelector.matchLabels` that differs from the actual Pod labels created by the Operator. Both replicas land on the same node.

**Answer:** The selector matches none of the Pods to spread apart. Check `kubectl get pod --show-labels` and the rendered Pod spec, fix the selector, then test scheduling and rollout.

### Exercise 13 — PDB and Node Power Loss

`minAvailable: 1`, yet the Node holding both replicas loses power. Does the PDB prevent the outage?

**Answer:** No. PDB governs voluntary evictions via the Eviction API and cannot stop sudden hardware failures. Replicas must be separated across nodes and failure domains.

### Exercise 14 — Sharding 3 × Replication 2

Prometheus Operator runs 3 shards with 2 replicas each. Is a shared PDB with `minAvailable: 1` enough to protect every shard's data?

**Answer:** No. One Pod of shard A could remain while shards B and C lose both replicas. Scope PDBs/policies per shard ownership or topology so each shard stays protected.

### Exercise 15 — PVC at 80% with `retention.size` Equal to 100% of PVC

Retention deletes only the oldest blocks by size, while WAL and Head grow sharply. Can the disk still fill up?

**Answer:** Yes. `retention.size` does not cap WAL/Head as a hard quota; reserve headroom for spikes and compaction, and monitor real free volume space.

### Exercise 16 — PVC Request Increased Yet Container Sees Small Filesystem

CR `volumeClaimTemplate` was raised from 100Gi to 200Gi, yet the Pod still reports 100Gi.

**Answer:** Changing the CR template does not automatically expand existing PVCs/filesystems. Check CSI/StorageClass expansion support, individual PVCs, and Operator version guidance; execute with canary and backup.

### Exercise 17 — `fsGroup` Fails to Fix Permission Denied

A PVC mounts cleanly yet Prometheus still cannot write.

**Answer:** `fsGroup` depends on CSI `fsGroupPolicy`, NFS behavior, and storage ownership; inspect container UID/GID and backend permissions rather than running as root or using chmod 777.

### Exercise 18 — Plenty of CPU/RAM Yet Startup Takes 20 Minutes

The Pod is replaying its WAL on a slow volume, and self-scrape metrics are not visible yet.

**Answer:** Inspect readiness/startup logs and storage I/O. Self-metrics are often unavailable mid-replay; do not fill 0 or blindly add CPU. Benchmark replay, improve storage performance, and tune the startup probe budget.

### Exercise 19 — PodDisruptionBudget Blocks a Drain

One replica is NotReady, PDB has `minAvailable: 1`, and only one Pod is Ready; draining the node hosting the Ready Pod fails.

**Answer:** This protection is working as intended. Restore the NotReady replica/PVC first or follow an approved maintenance plan; never force-delete both replicas.

### Exercise 20 — When Can You Sign Off on HA?

Two replicas are Ready on the same node, with separate PVCs and `up=1` on both. Can you sign off PASS for node-failure HA?

**Answer:** Not yet. You must verify actual placement on separate nodes/failure domains, test failover, PVC reattachment/replay, alert/query continuity, and PDB behavior; Ready/`up` alone is insufficient.

## 20. Acceptance Checklist for Prometheus on Kubernetes

- [ ] Distinguished `requests` from `limits`, and CPU throttling from OOM/eviction.
- [ ] Established a **per-replica** baseline for CPU, memory, series, ingest, queries, rules, and remote_write.
- [ ] Sized both HA replicas for the **full workload** without assuming load is halved.
- [ ] Accounted for all containers and sidecars in rendered Pod resource totals.
- [ ] Configured a startup probe covering real measured WAL replay time; liveness does not kill valid replays.
- [ ] Understood `/-/healthy` and `/-/ready` accurately; Ready does not equal end-to-end SLO.
- [ ] Provisioned a dedicated PVC per replica; no two TSDB writers share a data path.
- [ ] Avoided `emptyDir` wherever local history must survive Pod recreation.
- [ ] Included WAL/Head/compaction **and headroom** in disk sizing, not just 1–2 bytes/sample for blocks.
- [ ] Verified StorageClass, `WaitForFirstConsumer`, CSI attach, and PV node/zone affinity.
- [ ] Recognized that `ReadWriteOnce` is not equivalent to `ReadWriteOncePod`.
- [ ] Verified UID/GID/`fsGroup` and write permissions work on the real CSI/volume.
- [ ] Prepared version-matched PVC resize/backup/restore runbooks; never delete PVCs to clear Pending.
- [ ] Verified anti-affinity and `topologySpreadConstraints` selectors match **actual** Pod labels.
- [ ] Aligned hard node/zone rules with available Nodes, Zones, PV topology, and quotas.
- [ ] Verified actual Pod placement across failure domains per SLO instead of reading YAML alone.
- [ ] Configured PDB for Eviction API protection without mistaking it for node power-loss protection.
- [ ] Protected at least one replica **per shard** when sharding is enabled.
- [ ] Configured alerts for CPU throttling, restarts/OOM, low disk, compaction/rule failures, and NotReady.
- [ ] Ensured missing metrics or Pods are never treated as "0 = healthy."
- [ ] Verified both Operator CR and rendered StatefulSet/Pod specs, avoiding manual Pod edits overwritten by reconciliation.
- [ ] Completed staging canary/failover tests, rollback plan, independent notification path, and owner assignment.
- [ ] Never ran drain, force-delete, or WAL deletion on production just for testing.
- [ ] Recorded `PASS / NEEDS_FIX / INSUFFICIENT_DATA` with evidence and any `NOT_RUN` items.

## 21. Official References

- [Prometheus Operator — API](https://prometheus-operator.dev/docs/api-reference/api/): `resources`, `maximumStartupDurationSeconds`, `storage`, affinity/spread, and replicas.
- [Prometheus Operator — Storage](https://prometheus-operator.dev/docs/platform/storage/): `emptyDir`, PVC templates, permissions, and resizing.
- [Prometheus Operator — High Availability](https://prometheus-operator.dev/docs/platform/high-availability/): replicas, shards, and failure domains.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): Head, WAL, blocks, retention, and bytes/sample estimates.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy` and `/-/ready`.
- [Kubernetes — Resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, CPU throttling, memory, and eviction.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): startup, readiness, and liveness.
- [Kubernetes — PersistentVolumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV, RWO/RWOP, and access modes.
- [Kubernetes — Topology spread](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): `maxSkew`, hard/soft placement.
- [Kubernetes — Pod disruption](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): PDB scope and limits with voluntary evictions.
- [Kubernetes — Local volumes](https://kubernetes.io/docs/reference/storage/volume-types/): PV node affinity and `WaitForFirstConsumer`.
