# Prometheus Deployment Models and Persistent Data in Kubernetes

## 1. Why Is Deploying Prometheus on Kubernetes More Than Just Creating a Pod?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series metrics via scraping and service discovery, processes relabeling, runs PromQL, evaluates recording/alerting rules, stores data in TSDB, and integrates with Grafana. When bringing Prometheus into Kubernetes, two critical requirements must be solved simultaneously:

1. **Process lifecycle control:** Pods can be rescheduled, rolling-updated, evicted, OOMKilled, or lose a node; Prometheus still needs a stable identity, valid configuration, target discovery permissions, and the ability to restart cleanly.
2. **Data lifecycle control:** TSDB requires a stable filesystem to write the WAL, `chunks_head`, blocks, and compaction; data must survive Pod recreation according to clear retention and disaster recovery policies.

A manifest declaring `replicas: 2` **does not automatically turn Prometheus into a database with synchronous replication**. Two replicas by default store **two independent TSDBs**, may scrape the same targets, and require separate query deduplication and alert deduplication designs.

### Scenario

You have 200,000 active series, scraped every 15 seconds, and want to retain 30 days on a Kubernetes cluster. The operations team wants to upgrade the Prometheus image without losing history, survive a Pod restart, and remain queryable when a node fails. Questions that cannot be ignored:

- Should you use **Deployment**, **StatefulSet**, **Prometheus Operator**, or **Agent mode**?
- Does the data live on `emptyDir`, PVC, local PV, or a remote backend?
- Does each replica have its own volume, or are they accidentally writing to the same TSDB directory?
- Is a 150 GiB PVC actually enough for WAL + head + blocks + compaction?
- When a node dies, can the volume attach to another node/zone?
- Does deleting a Helm release/StatefulSet delete the underlying PVC/PV?
- Are backups consistent and have they been **restore-tested**?

### Lesson Objectives

After this lesson, learners can design an appropriate storage path, write sample StatefulSet/Prometheus CR manifests, calculate capacity with headroom, verify PVC/PV and topology, configure safe probes/rollouts, distinguish HA from backup, monitor storage, troubleshoot `Pending`/`CrashLoopBackOff`/disk full, and perform verified recovery drills.

## 2. Overall Architecture: Where Do Metrics Go and Who Is Responsible?

```mermaid
flowchart LR
    E["Applications / Exporters"] -->|"/metrics scrape"| P["Prometheus Pod<br/>server mode"]
    SD["Kubernetes API<br/>Pods / Services / Endpoints"] -->|"Service discovery"| P
    P -->|"Write WAL + blocks"| V["Per-Pod PVC"]
    V --> PV["PV / CSI / Disk"]
    P -->|"PromQL API"| G["Grafana"]
    P -->|"Alerting rules"| AM["Alertmanager"]
    P -->|"Remote Write (optional)"| R["Long-term backend"]
    R --> RG["Global query/ruler"]
```

**Distinguish the two flows:** Exporter → Prometheus is **scrape/pull**; Prometheus → remote backend is typically **remote write/push**. The PVC is the TSDB store **of the Prometheus process on the node/pod**, not a place where all exporters write together.

### Responsibility Layers

| Component | Function | What It Does Not Guarantee |
| --- | --- | --- |
| Prometheus server | Scrape, TSDB, query, rules | Does not automatically replicate TSDB across replicas |
| StatefulSet | Stable identity and volume attached to each Pod ordinal | Does not guarantee persistent storage if using `emptyDir` |
| PVC | Requests capacity/access mode/class | Does not automatically back up data |
| PV/CSI | Provisions volume and attach lifecycle | Does not prevent total data loss on disk/zone failure |
| Prometheus Operator | Reconciles CRs into workloads/configs | Does not automatically create a PVC if storage is not declared |
| Thanos/Mimir/Cortex/remote backend | Centralized storage/query depending on architecture | Requires separate HA/retention/dedup configuration |
| Alertmanager | Routes/dedups/groups notifications | Does not replace HA of Prometheus TSDB |

## 3. Choosing a Deployment Model Based on Needs

| Model | Strengths | Limitations | When Is It Appropriate? |
| --- | --- | --- | --- |
| **Deployment + `emptyDir`** | Fast, convenient to test | Replaced Pod may lose local TSDB | Labs or data that does not need to be retained |
| **Single-replica Deployment + PVC** | Simple, can persist across restarts | Rollout/attach easily stalls; identity not optimal for multiple replicas | Small intentional PoC |
| **StatefulSet + `volumeClaimTemplates`** | Stable Pod identity, dedicated PVC per ordinal | Must manually manage config, rules, jobs, backups, and upgrades | Experienced manual deployments |
| **Prometheus Operator + `Prometheus` CR** | Manages StatefulSet, monitors, rules, reconciliation | Must understand CRDs/versions and defaults | Most long-lived Kubernetes environments |
| **Helm kube-prometheus-stack** | Full stack of Operator/Prometheus/Alertmanager/Grafana per chart | Values differ from Prometheus YAML, chart upgrades are complex | Standardized deployments via GitOps/Helm |
| **Prometheus Agent + WAL + Remote Write** | Lighter scrape/forward, no local queryable TSDB | No local PromQL/recording/alerting rules | Edge clusters collecting, central processing |

**Selection guidance:** If you need local queries/alerts and meaningful retention, choose **Prometheus server mode with PVC**; when using Operator, declare `spec.storage.volumeClaimTemplate`. If you only scrape-and-forward, consider Agent with a **dedicated WAL**, but do not call it a local database with 30-day retention.

## 4. Deployment, StatefulSet, and TSDB Identity

**Deployment** is designed for workloads with interchangeable Pod identities. If a Prometheus replica in a Deployment uses `emptyDir`, when the Pod is deleted or moved, the data in that volume disappears. If multiple replicas share one `ReadWriteOnce` PVC, it still does not guarantee each replica has an independent TSDB.

**StatefulSet** provides Pod identity by ordinal:

```text
prometheus-0 --> PVC metrics-prometheus-0 --> PV/disk A
prometheus-1 --> PVC metrics-prometheus-1 --> PV/disk B
```

When `prometheus-0` is rescheduled, Kubernetes attempts to reattach **the exact PVC of ordinal 0**; it does not take data from ordinal 1's PVC.

### Why Not Let Two Processes Write to the Same TSDB?

TSDB is designed with a **single writer**, WAL, and file locking. Two Prometheus processes writing to the same `--storage.tsdb.path` can cause lock errors, inconsistent file writes, or data corruption. Do not bypass locking with `--storage.tsdb.no-lockfile` to "fix" shared mount errors.

### Headless Service

A self-managed StatefulSet typically needs a **headless Service** for stable network identity and a matching `serviceName`. This is part of Kubernetes identity, distinct from a Service used as a load-balancing frontend for the Prometheus HTTP API.

## 5. What Are PVC, PV, StorageClass, and CSI?

```mermaid
flowchart TD
    S["StatefulSet volumeClaimTemplate<br/>or Operator storage spec"] --> C["PersistentVolumeClaim (PVC)<br/>namespace scoped"]
    C --> SC["StorageClass<br/>provisioner + reclaim + binding"]
    SC --> CSI["CSI driver / PV controller"]
    CSI --> P["PersistentVolume (PV)<br/>cluster scoped"]
    P --> B["Cloud block disk / local volume"]
    C --> M["Mount at /prometheus"]
    M --> TSDB["WAL + chunks_head + blocks"]
```

- **PVC:** storage request, e.g., 150Gi, access mode `ReadWriteOnce`, storage class `fast-block`.
- **PV:** volume resource bound to a PVC; has capacity, node affinity, and reclaim policy.
- **StorageClass:** provisioner/volumeBindingMode/allowVolumeExpansion policy; any class name in examples must exist in the actual cluster.
- **CSI driver:** storage plugin implementing attach/mount/resize/snapshot according to storage provider capabilities.

**A `Bound` PVC does not prove the actual volume has sufficient IOPS or already has backups.** It only indicates the claim is bound to a suitable PV.

## 6. Choosing a Volume: Block SSD, Local Disk, Network, or `emptyDir`?

| Type | Durability Across Pod Recreate | Latency/I/O | Risks |
| --- | --- | --- | --- |
| `emptyDir` (node disk) | **Not** preserved when Pod is deleted | Can be fast | Pod reschedule loses data |
| PVC on cloud SSD block | Usually **yes**, within provider/AZ scope | Usually good | Attach delays, zone-bound, quotas |
| Local PersistentVolume SSD | **Yes if node remains and volume is kept** | Usually very good | Node loss => possible data loss |
| Network RWX filesystem | Can exist independently of node | Depends on network/semantics | TSDB may not be supported |
| Remote long-term backend | Backend manages redundancy itself | Different query/ingest path | Cost/network outages, does not replace local WAL |

**Prometheus officially warns that local TSDB does not support NFS (including AWS EFS) or filesystems that do not guarantee required POSIX semantics.** Even if Kubernetes has a ReadWriteMany PVC pointing to NFS/EFS, do not treat it as a safe option for `--storage.tsdb.path`. Prefer block SSD or an appropriate local filesystem, and measure actual fsync latency/IOPS. See [Prometheus Storage](https://prometheus.io/docs/prometheus/latest/storage/).

## 7. Access Modes: `ReadWriteOnce` Does Not Mean "A Single Pod"

| Access Mode | Primary Meaning | Pitfalls |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | One **node** can mount read-write | Multiple Pods on the same node can access the volume concurrently |
| `ReadWriteOncePod` (RWOP) | Only **one Pod** can mount read-write with CSI support | Depends on driver and Kubernetes version |
| `ReadOnlyMany` (ROX) | Multiple nodes read-only | Unsuitable for TSDB writer |
| `ReadWriteMany` (RWX) | Multiple nodes read-write | Does not allow multiple Prometheus instances to write to a shared TSDB |

**RWOP** is a stricter choice for **one writer per TSDB**, if the CSI driver supports it. However, RWOP **does not replicate storage either**. A Pod that loses its node may have to wait for CSI detach/reattach before remounting.

### Do Not Use a Shared PVC for HA

```yaml
# Anti-pattern illustration only:
replicas: 2
volumes:
  - name: tsdb
    persistentVolumeClaim:
      claimName: one-shared-prometheus-pvc
```

Do not deploy the pattern above. For HA, you need **two separate PVCs** or a controlled replication/query layer design.

## 8. Storage Lifecycle Model Across Pod, PVC, and PV

```text
Pod restart within same Pod                -> volume retains data
Pod recreated by StatefulSet controller    -> ordinal PVC is usually remounted
StatefulSet scale down / delete            -> PVC is usually retained by default,
                                              but depends on retention policy
PVC deleted                                -> PV handled according to reclaim policy
PV reclaimPolicy=Delete                    -> backing disk may be deleted
PV reclaimPolicy=Retain                    -> PV/disk retained, requires admin action
Permanent Node/AZ loss                     -> PV may become inaccessible/unrecoverable
```

**Two completely different retention policies:**

1. `StatefulSet.spec.persistentVolumeClaimRetentionPolicy.whenDeleted/whenScaled`: whether the StatefulSet controller **deletes the PVC** when the workload is deleted/scaled down.
2. `PV.spec.persistentVolumeReclaimPolicy` or default from StorageClass: what happens to the **PV/backing disk** when the claim is released.

The default behavior is usually to **retain PVCs when deleting/scaling down a StatefulSet**, though Kubernetes now provides a `Delete` option. Meanwhile, a StorageClass may default to `reclaimPolicy: Delete`. **You must check both**; do not assume "deleting a Pod does not lose data ⇒ deleting a PVC is also safe."

## 9. `volumeBindingMode` and Disk Topology by Availability Zone

A block disk in zone A cannot always attach to a Pod in zone B. If the StorageClass uses `Immediate`, the PVC may be provisioned before the scheduler picks a node, creating a zone conflict. `WaitForFirstConsumer` delays binding/provisioning until the Pod placement is known.

```yaml
# Illustrative StorageClass; do not apply unless the cluster has the matching CSI driver.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-block
provisioner: csi.storage.example.invalid
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain
allowVolumeExpansion: true
parameters:
  tier: ssd
```

The provisioner/parameter names are **placeholders** and must be replaced with the actual CSI driver. Do not apply this manifest to a real cluster just because the YAML is valid. Kubernetes documents [StorageClass binding modes](https://kubernetes.io/docs/concepts/storage/storage-classes/).

### Scheduler Impact

1. Pod `prometheus-0` needs PVC `metrics-prometheus-0`.
2. Scheduler selects a node satisfying CPU/memory, node affinity, taints/tolerations, zone, and volume constraints.
3. CSI provisions/binds a disk compatible with the Pod's topology.
4. Kubelet attaches/mounts the disk, and the Pod can start TSDB.

If the zone A node goes down, the Pod may remain **Pending in zone B** because the volume cannot attach cross-zone. This is a storage topology limitation, **not a Prometheus bug**.

## 10. What Does the TSDB Inside a PVC Contain?

```text
/prometheus/                       # --storage.tsdb.path
├── wal/                            # WAL segments and checkpoints
├── chunks_head/                    # memory-mapped head chunks
├── 01XXXXXXXXXXXX.../              # TSDB block (ULID)
│   ├── chunks/
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01YYYYYYYYYYYY.../
└── lock
```

- **Head:** currently ingested data, partly in RAM and mmapped chunks.
- **WAL:** protects uncompacted data; on crash Prometheus can replay it.
- **TSDB blocks:** compacted data containing chunks/index/metadata.
- **Compaction:** writes a new block and deletes old source blocks after completion, causing **temporary disk amplification**.
- **Tombstones:** marks data for deletion; does not mean bytes are freed immediately.

According to Prometheus documentation, the WAL is stored in 128 MB segments, with a minimum of around three segments, and the head typically spans roughly 2 hours before compaction. These are **architectural reference values**, not a reason to provision a PVC of only a few hundred MB for production.

## 11. TSDB Does Not Self-Replicate in HA

```mermaid
flowchart LR
    A["Targets /metrics"] --> P0["Prometheus replica 0"]
    A --> P1["Prometheus replica 1"]
    P0 --> V0["PVC-0 / TSDB-0"]
    P1 --> V1["PVC-1 / TSDB-1"]
    P0 --> Q["Global query / Thanos / backend"]
    P1 --> Q
    Q --> G["Grafana"]
```

Two replicas can scrape the same targets to prevent data loss when one Prometheus goes down. However:

- TSDB-0 and TSDB-1 are different and do not replicate WAL/blocks to each other.
- The same target may yield samples at slightly different scrape timestamps.
- Querying both without deduplication can **double-count**.
- Sending both via remote write requires the backend to understand replica identity/deduplication.
- When node 0 dies, replica 1 still has **its own** data, which does not prove PVC-0 can be recovered.

**HA ≠ backup ≠ data durability.** To achieve true durability, you must design storage, backups/remote retention, and test failover.

## 12. Common Deployment Patterns: From Lab to Production

**A. Lab:** single Prometheus in a Pod/Deployment + `emptyDir`, short retention, no production paging.

**B. Single-replica production:** Prometheus Operator CR or StatefulSet + block SSD PVC, disk headroom, backup/remote storage, and a restart runbook. Has an **outage window** if the node/PVC cannot attach.

**C. Two-replica HA production:** Operator/StatefulSet with 2 Pods, dedicated PVC per Pod, anti-affinity, dual scraping; appropriate query dedup/ruler/Alertmanager and protection when one replica is down.

**D. Edge Agent:** scrapes and Remote Writes via a temporary WAL, without a 30-day queryable local TSDB at the edge. Central receiver handles retention/alerts.

**E. Long-term global:** query/store backend such as Thanos/Mimir/Cortex according to deployed capabilities, or a managed remote write backend. Only add sidecar/remote write after defining data lifecycle and deduplication.

No single manifest simultaneously achieves **cost savings, zero-downtime, 30-day local retention, and cross-region disaster recovery**. Choose trade-offs based on RPO/RTO/SLO.

## 13. Self-Managed StatefulSet: Illustrative Example with Dedicated PVC

The example below includes a **ConfigMap, headless Service, HTTP read Service, and single-replica StatefulSet**, intended for an existing `monitoring` namespace. StorageClass `fast-block` and image tag `YOUR_PINNED_VERSION` are **placeholders** that must be replaced for your cluster. The example does not include RBAC discovery, TLS/Ingress, backups, or production alerts.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-server-config
  namespace: monitoring
data:
  prometheus.yml: |
    global:
      scrape_interval: 15s
      evaluation_interval: 30s
      external_labels:
        cluster: lab-k8s
    scrape_configs:
      - job_name: prometheus-self
        static_configs:
          - targets: ["127.0.0.1:9090"]
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus-headless
  namespace: monitoring
spec:
  clusterIP: None
  selector:
    app: prometheus-server
  ports:
    - name: http
      port: 9090
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus-query
  namespace: monitoring
spec:
  type: ClusterIP
  selector:
    app: prometheus-server
  ports:
    - name: http
      port: 9090
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: prometheus-server
  namespace: monitoring
spec:
  serviceName: prometheus-headless
  replicas: 1
  selector:
    matchLabels:
      app: prometheus-server
  template:
    metadata:
      labels:
        app: prometheus-server
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: prometheus
          image: prom/prometheus:YOUR_PINNED_VERSION
          args:
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.tsdb.path=/prometheus
            - --web.listen-address=0.0.0.0:9090
          ports:
            - name: http
              containerPort: 9090
          resources:
            requests:
              cpu: "500m"
              memory: 2Gi
            limits:
              memory: 4Gi
          startupProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /-/healthy
              port: http
            periodSeconds: 20
            failureThreshold: 6
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: metrics
              mountPath: /prometheus
      volumes:
        - name: config
          configMap:
            name: prometheus-server-config
  volumeClaimTemplates:
    - metadata:
        name: metrics
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-block
        resources:
          requests:
            storage: 150Gi
```

**This is a learning example, not a complete production manifest.** It requires an existing namespace and StorageClass, a tested image version, ServiceAccount/RBAC for SD when adding jobs, network policies, resources sized by cardinality, pod security context/volume permissions matching the driver, downtime protection, and a backup plan. `memory: 4Gi` may be **insufficient** for 200,000 active series and heavy queries; benchmark it.

### Why Is the Claim Named `metrics`?

StatefulSet creates a PVC following a pattern like:

```text
metrics-prometheus-server-0
```

and mounts it at `/prometheus` for Pod `prometheus-server-0`. Pod ordinal 1 (if scaled) gets a **different** claim. You do not need—and should not—attach both Pods to `metrics-prometheus-server-0`.

## 14. Reading the Manifest Correctly: What Does Each Part Control?

| Field | Operational Meaning |
| --- | --- |
| `spec.serviceName` | Links the StatefulSet with the headless Service identity |
| `selector.matchLabels` | Must match the Pod template labels |
| `replicas: 1` | Single Pod; no HA |
| `volumeClaimTemplates` | Creates a dedicated PVC for each Pod ordinal |
| `storageClassName` | Selects the CSI/provisioner policy |
| `resources.requests` | Scheduler reserves resources to place the Pod |
| `resources.limits.memory` | Container may OOM if it exceeds the limit |
| `terminationGracePeriodSeconds` | Time allowed for clean process shutdown |
| `startupProbe` | Allows TSDB WAL replay before liveness begins |
| `readinessProbe` | Routes traffic only when Prometheus is ready |
| `livenessProbe` | Detects an unhealthy process; not a watchdog for a remote receiver |
| `--storage.tsdb.path` | Must match the volume mount path |

**Note:** Kubernetes Services target Pods via label selectors and do not deduplicate queries across multiple replicas. If you increase `replicas` to 2, the `prometheus-query` Service may load-balance requests to **one of two independent TSDBs**, causing differing results between calls when data is out of sync. Consistent global querying requires a query aggregation/deduplication layer or an intentional access path.

## 15. Operator: Configuring a Prometheus CR Instead of Editing the StatefulSet

When **Prometheus Operator** is installed and CRDs exist:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: metrics-platform
  namespace: monitoring
spec:
  replicas: 2
  serviceAccountName: prometheus-platform
  scrapeInterval: 15s
  evaluationInterval: 30s
  retention: 30d
  retentionSize: 90GB
  externalLabels:
    cluster: production-hcm
  storage:
    volumeClaimTemplate:
      spec:
        storageClassName: fast-block
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 150Gi
  resources:
    requests:
      cpu: "1"
      memory: 4Gi
    limits:
      memory: 8Gi
```

**This only illustrates fields supported by Operator in common versions**; check the schema via `kubectl explain prometheus.spec.storage` and the [Prometheus Operator API reference](https://prometheus-operator.dev/docs/api-reference/api/). A specific CR may require labels/selectors to select `ServiceMonitor`/`PodMonitor`/`PrometheusRule`. Do not arbitrarily set empty/null selectors, as resource selection semantics can vary by CRD/version.

### Why Does `replicas: 2` Need 2 PVCs?

Operator creates a StatefulSet with two Pods and **two separate PVCs**, each replica having its own `storage.tsdb.path`. If each PVC is 150Gi, requested storage alone is **300Gi** (excluding snapshots, backend copies, and overhead).

### Default When `storage` Is Omitted

Operator documentation notes that **if persistent storage is not configured**, Pods may default to `emptyDir`. When a Pod is recreated during a rolling update or eviction, local data risks being lost. **Installing Operator/Helm successfully does not automatically guarantee TSDB persistence.** See [Prometheus Operator — Storage](https://prometheus-operator.dev/docs/platform/storage/).

## 16. Helm kube-prometheus-stack: Two Different Configuration Layers

In **kube-prometheus-stack**, the values section for the Prometheus Operator CR typically looks like:

```yaml
# values.yaml for the kube-prometheus-stack chart (illustrative).
prometheus:
  prometheusSpec:
    replicas: 2
    retention: 30d
    retentionSize: 90GB
    storageSpec:
      volumeClaimTemplate:
        spec:
          storageClassName: fast-block
          accessModes: ["ReadWriteOnce"]
          resources:
            requests:
              storage: 150Gi
```

Comparison:

```text
Helm values:
  prometheus.prometheusSpec.storageSpec.volumeClaimTemplate

Prometheus Operator CR:
  spec.storage.volumeClaimTemplate

Kubernetes StatefulSet:
  spec.volumeClaimTemplates
```

**These three paths are not interchangeable.** Different charts, releases, or Operator versions may use different values. Always inspect `helm show values <chart-version>` and `helm template` on **the exact pinned chart version** before upgrading. Do not edit an Operator-managed StatefulSet with `kubectl edit` as a long-term source of truth; the reconciler can overwrite it.

### Warning When Uninstalling a Helm Release

Deleting a Helm release may delete the CR/StatefulSet depending on release ownership, while **PVCs may be retained or deleted** depending on policies, version, or custom hooks. Do not assume `helm uninstall` is safe for data. Check PVC retention policy, PV reclaim policy, and backups **before** running any deletion operation.

## 17. Who Do Kubernetes ServiceMonitor and PodMonitor Select to Scrape?

Prometheus Operator provides CRDs such as `ServiceMonitor`, `PodMonitor`, and `ScrapeConfig` to dynamically generate scrape jobs without manually writing all `kubernetes_sd_configs` in a ConfigMap. Simple example:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: demo-api
  namespace: monitoring
  labels:
    monitoring: platform
spec:
  namespaceSelector:
    matchNames: ["apps"]
  selector:
    matchLabels:
      app: demo-api
  endpoints:
    - port: metrics
      path: /metrics
      interval: 15s
```

In the `apps` namespace, there must exist a **Service** with label `app: demo-api` and **port name `metrics`**. The Prometheus CR must also have a matching `serviceMonitorSelector`/namespace selector. If the CR does not select this ServiceMonitor, applying the ServiceMonitor **will not automatically make Prometheus scrape it**.

### Why Does a ServiceMonitor Differ from a Metrics Service?

`ServiceMonitor` selects a Kubernetes **Service** to generate target discovery/scrape jobs. It does not replace the Service exposing the application. `PodMonitor` selects Pods according to its corresponding schema. A wrong selector or disallowed namespace can leave `Targets` empty even though the application and exporter are running.

## 18. RBAC, ServiceAccount, and Networking for Kubernetes SD

Prometheus uses Kubernetes SD to find Pods, Services, Endpoints/EndpointSlices, and Nodes depending on jobs; it needs RBAC to **list/watch/get the used resources**, not `cluster-admin`.

```yaml
# Example Role scoped to the apps namespace for Pod discovery.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-discover-pods
  namespace: apps
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

This is **only a Role**; there must be a RoleBinding to Prometheus's ServiceAccount, and jobs scraping Services/EndpointSlices/Nodes need their corresponding permissions. Operator/charts may create Roles/ClusterRoles; review actual permissions rather than copying this Role as sufficient for all targets.

### Two Separate Network Paths

- **Prometheus → Kubernetes API server** for discovery.
- **Prometheus → exporter metrics port** for scraping.

An additional path is needed if using remote write/Thanos: **Prometheus → remote receiver/object storage**. A NetworkPolicy or egress firewall can allow SD to succeed while scrapes fail, or allow scrapes to succeed while remote write builds a backlog.

## 19. Resource Requests/Limits Must Match the TSDB Workload

Do not size Prometheus solely by node count. Cost depends on:

- **Active series cardinality** and label churn.
- **Samples/s** (number of series ÷ scrape interval + recording rules).
- Number of targets and response sizes.
- Number of concurrent PromQL queries and range query lengths.
- Recording/alerting rules, native histograms, exemplars, and index/chunk pressure.
- WAL replay, compaction, remote write caches/batches.

### Pod-Level SLO Matrix

| Resource | Sized By | If Insufficient |
| --- | --- | --- |
| CPU requests | Scrape/query/evaluation baseline + bursts | Schedulable, but slow rules/scrapes |
| Memory requests | TSDB head/index + query concurrency | Node memory pressure, eviction |
| Memory limits | Head/query peak and OOM budget | `OOMKilled`, prolonged WAL replay |
| PVC size | Blocks + WAL/head + compaction + growth | Disk full, write failures |
| IOPS/throughput | WAL fsync, head mmaps, block compaction, queries | High IO wait, missed scrapes/rules |

**A memory limit that is too low can destroy availability even when the PVC has plenty of free space.** An OOM does not necessarily lose samples already written to the WAL, but restarting/replaying causes an outage and can loop indefinitely if memory remains insufficient.

## 20. Probes: Avoiding Restart Loops During WAL Replay

When Prometheus restarts, it may need to replay the WAL and load the TSDB head/index before it is ready to serve queries. With a large PVC or slow disk, this can take a long time.

- **Startup probe:** grants a dedicated budget for startup/replay.
- **Readiness probe** `/-/ready`: routes traffic only when ready.
- **Liveness probe** `/-/healthy`: checks process health without killing too early.
- **terminationGracePeriodSeconds:** allows the process to shut down cleanly before the Pod is terminated.

```yaml
startupProbe:
  httpGet:
    path: /-/ready
    port: http
  periodSeconds: 10
  failureThreshold: 60
readinessProbe:
  httpGet:
    path: /-/ready
    port: http
  periodSeconds: 10
livenessProbe:
  httpGet:
    path: /-/healthy
    port: http
  periodSeconds: 20
terminationGracePeriodSeconds: 120
```

**These parameters are illustrative** and must be benchmarked against real recovery times. Do not treat `/-/ready=200` as proof that all scrape targets are UP or that the remote backend has received data. If a startup probe kills the Pod every few minutes before replay finishes, a `CrashLoopBackOff` loop can prolong the outage on its own.

## 21. How Does a StatefulSet Rollout Affect Data?

```text
Change image/tag/config
 -> Controller recreates Pod per update strategy
 -> CSI detaches/attaches/mounts existing PVC
 -> Prometheus replays WAL + opens blocks
 -> Readiness -> resumes serving queries/scrapes
```

**StatefulSet preserves the PVC**, but **does not guarantee zero downtime** for a single replica. If a Pod takes several minutes to attach and replay, local queries will be interrupted during that window.

### When Running Two Replicas

You should evaluate:

1. Placing replicas on different nodes/zones when storage topology allows.
2. Monitoring each Pod's availability before updating the next Pod.
3. Separating an internal/management Service and using an HA-aware query layer to avoid incorrect fanout.
4. Configuring Alertmanager/Prometheus alerting rules with proper dedup logic/`external_labels`.
5. Checking PVC attachment constraints in the zone before draining a node.

**PDB/anti-affinity help reduce risk from intentional evictions**, but they do not prevent node crashes, storage outages, or control plane failures.

## 22. PodDisruptionBudget and Anti-Affinity Do Not Replace Backups

Example in a two-replica HA architecture:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: prometheus-ha-pdb
  namespace: monitoring
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: prometheus-server
```

This PDB is only meaningful when its selector actually matches the Prometheus Pods and the workload has enough replicas. It governs **voluntary disruptions** through the eviction API, not node failures. When using Operator/Helm, labels/selectors must match the actual resources; do not copy `app: prometheus-server` assuming it matches CR-generated Pods.

### Anti-Affinity

```yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          topologyKey: kubernetes.io/hostname
          labelSelector:
            matchLabels:
              app: prometheus-server
```

`preferred` is only a **preference**, not a separation guarantee. With `requiredDuringSchedulingIgnoredDuringExecution`, Pods can stay Pending if the cluster is small or PV zones cannot satisfy it. Balance scheduling availability against failure-domain separation requirements.

## 23. Managing Config/Rules via Source-of-Truth, Not Editing Data Files

In Kubernetes:

- `prometheus.yml`, recording rules, and alerting rules usually come from ConfigMap/Secret/Operator reconciliation.
- `/prometheus` is the **TSDB data path** on the PVC.
- `/etc/prometheus/...` is where configuration is mounted, **never mixed with WAL/blocks**.

Changing a ConfigMap on the API does not mean Prometheus immediately reloads the config. Reloading must happen via controller/config reloader or a supported mechanism. For servers with HTTP lifecycle enabled, `POST /-/reload` only works when the appropriate flag is set; **do not expose public admin endpoints just for reload convenience**.

### Validation

```bash
promtool check config ./prometheus.yml
promtool check rules ./api.rules.yml
```

These commands validate syntax and many schema/PromQL errors, **but do not verify** that a ServiceMonitor is selected, that Prometheus has permission to scrape, or that TSDB has enough disk space. A config change still requires staging/readback/runtime verification.

## 24. SecurityContext and Volume Write Permissions

The Prometheus container may run under a non-root UID/GID; many PVCs create root-owned directories. Common symptoms:

```text
open /prometheus/lock: permission denied
mkdir /prometheus/wal: permission denied
```

In Prometheus Operator, you can configure:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    fsGroup: 65534
```

**UID 65534 is an example matching some Prometheus images**, not a contract for every image/version. `fsGroup` only takes effect if the CSI driver/volume supports ownership changes; some storage drivers do not change ownership as expected.

Do not work around this with `chmod -R 777` or by running the container as root permanently. Choose filesystem permissions, CSI `fsGroupPolicy`, and security context based on the actual image/driver while maintaining least privilege.

## 25. Networking and Protecting the Prometheus HTTP API

The Prometheus web/API can expose label values, target topology, query endpoints, and—if enabled—admin APIs. In multi-team environments:

1. Use ClusterIP/Ingress with TLS/auth when external access is needed.
2. Restrict network policies: Grafana → query service; Prometheus → K8s API/targets; remote write → receiver.
3. Do not directly expose `/-/reload`, `/-/quit`, or TSDB admin APIs to the public Internet.
4. Mount secrets at separate paths and avoid printing tokens in ConfigMaps/logs.
5. If multi-tenant, use a backend/query authorization solution that enforces separation; a `tenant` label alone is not an ACL.
6. Consider resource limits/query limits to prevent a single dashboard query from OOMing the entire server.

**Storing data on a PVC does not mean the data is encrypted.** Encryption at rest is a property of the storage provider/CSI or an appropriate encryption layer and must be verified against policy.

## 26. Capacity Model: samples/s × retention × bytes/sample

According to Prometheus Storage documentation, compressed block data for many workloads is roughly **1–2 bytes/sample** (a general estimate, not a guarantee). Initial formula:

\[
S_{\mathrm{blocks,bytes}}\approx
\mathrm{retentionSeconds}\times
\mathrm{ingestedSamplesPerSecond}\times
\mathrm{bytesPerSample}.
\]

If there are `N` active series, each generating one sample every `T` seconds:

\[
R_{\mathrm{samples/s}}\approx\frac{N}{T}.
\]

**Do not treat all series/targets as uniform:** an exporter may have multi-bucket histograms, target scrapes fail, metric relabeling drops samples, recording rules generate additional data, and series churn occurs.

### Example: 200,000 Series / 15s / 30 Days

```text
N_active                  = 200,000 series
scrape interval           = 15s
retention                 = 30d = 2,592,000s
estimated compressed block = 1.5 B/sample (assumed)

R = 200,000 / 15 = 13,333.33 samples/s
samples 30d = 13,333.33 × 2,592,000
            = 34,560,000,000 samples
blocks = 34,560,000,000 × 1.5
       = 51,840,000,000 bytes
       ≈ 48.28 GiB
```

**48.28 GiB is only the estimated compressed blocks, not the required PVC size.** You must add index, WAL, `chunks_head`, snapshots, temporary compaction, cardinality growth, and filesystem overhead based on real measurements.

## 27. Provisioning for WAL, Head, and Compaction Differs from Block Estimates

Prometheus ingests samples into the head, writes to the WAL for recovery, and compacts into TSDB blocks. During compaction, **source blocks and resulting blocks can coexist** until completion and cleanup.

### Evidence-Based Budgeting

| Component | Why Reserve Capacity | How to Measure |
| --- | --- | --- |
| TSDB blocks | Retention and active ingest | `prometheus_tsdb_storage_blocks_bytes` |
| WAL/checkpoints | Crash recovery and peak ingestion | `prometheus_tsdb_wal_storage_size_bytes` |
| Head mmap chunks | Head holding current samples | `prometheus_tsdb_head_chunks_storage_size_bytes` |
| Compaction temporary | Source + target blocks coexist briefly | Disk trend/compaction metrics |
| Growth/cardinality | New deployments add series, histograms | `prometheus_tsdb_head_series` and sample rate |
| Local backups/snapshots | Snapshots reside in data dir if not offloaded | Directory size, offsite copy |
| OS/fs/CSI overhead | Filesystem metadata, reserved blocks | Kubelet filesystem stats |

**Avoid partial double-counting:** self-metrics may reflect components that belong to the same aggregate disk usage. When totaling sizing, use measured filesystem usage and sample rate trends to validate the budget table.

### The 2-Hour Warning

WAL and head disk usage fluctuate on cycles of **roughly 2 hours**, while longer-term compaction creates separate temporary spikes. Do not size a PVC from a single off-peak disk snapshot or a single `df -h` check.

## 28. Sizing a 150 GiB PVC: Is It Enough for the Illustrative Scenario?

Continuing the example from section 26, with assumptions **for calculation**, not production measurements:

| Item | Assumed Capacity |
| --- | ---: |
| 30-day compressed blocks at current load | 48.28 GiB |
| 50% active series/sample rate growth | +24.14 GiB |
| Projected blocks after growth | **72.42 GiB** |
| WAL + head peak allowance | 18 GiB |
| Extra compaction + fs/metadata allowance | 25 GiB |
| **Scenario total** | **115.42 GiB** |
| Provisioned PVC | **150 GiB** |
| **Remaining headroom** | **34.58 GiB (~23%)** |

Total `72.42+18+25=115.42 GiB`. The scenario **appears to have headroom**, but if histogram sample bytes increase, cardinality/label churn jumps multiple times, or local snapshots are taken, actual usage can exceed it.

### Why Set Size Retention Lower Than the PVC?

Operator CR example:

```yaml
spec:
  retention: 30d
  retentionSize: 90GB
  storage:
    volumeClaimTemplate:
      spec:
        storageClassName: fast-block
        resources:
          requests:
            storage: 150Gi
```

`90GB` in Prometheus syntax uses powers-of-2 units per the documentation, close to **90 GiB**; in this example it is below 80–85% of total PVC capacity and leaves extra buffer. **Do not treat 90GB as a "universal right value" for every server**; measure actual retention, free volume space, and peaks.

## 29. Time/Size Retention Is a Block Deletion Policy, Not a Hard Disk Quota

Prometheus supports two retention policies:

- **Time retention**: keeps data up to a configured duration, e.g., `30d`.
- **Size retention**: purges oldest blocks when exceeding a threshold, e.g., `90GB`.

If both are active, **whichever condition is hit first triggers block cleanup**.

### In Current Prometheus Server Versions

In `prometheus.yml`, recent docs describe runtime-reloadable configuration:

```yaml
storage:
  tsdb:
    retention:
      time: 30d
      size: 90GB
```

In deployments using **Prometheus Operator**, the equivalent CR fields are `spec.retention`/`spec.retentionSize` as in section 15; Operator generates the appropriate config/flags for the version. Older Prometheus versions also had `--storage.tsdb.retention.time`/`--storage.tsdb.retention.size` flags; per current CLI docs, these flags **are marked deprecated**. Check your version and `promtool check config`.

### Why Doesn't Size Retention Protect the Entire Disk?

According to Prometheus, WAL and `chunks_head` **count toward total storage size**, yet **only persisted blocks are deleted** to honor size retention. If WAL/head grow too large, Prometheus cannot shrink them by deleting all blocks. Temporary compaction can also cause disk usage to exceed `retention.size` briefly.

Prometheus recommends capping `retention.size` at around **80–85%** of provisioned disk space to leave buffer for compaction and head/WAL. **80–85% is a guideline, not a hard safety guarantee.**

## 30. "30-Day" Capacity Can Be Shortened Even with Correct Time Retention

Suppose the configuration is:

```text
retention.time = 30d
retention.size = 90GB
```

When data blocks grow rapidly and hit the size limit after 22 days, Prometheus can **purge older blocks before 30 days**. Therefore:

- Do not treat `retention.time=30d` as a guarantee of 30 days of data if `retention.size` is reached first.
- Do not raise `retention.size` right up to the PVC size to force 30 days at all costs, as that risks disk full.
- If the business requires 30 days on a growing workload, **increase PVC capacity/reduce cardinality** or offload history to a remote backend.

### A Design Question

**Do you want to prioritize keeping a full 30d or capping PVC cost at 150Gi?** You need an explicit policy: prioritize history retention, prioritize availability, or accept shorter retention under growth. You cannot guarantee all of them simultaneously on a fixed disk with unbounded ingestion.

## 31. Cardinality Burns Storage Budgets the Fastest

A time series is identified by `__name__` and its label set. In Kubernetes:

```text
http_requests_total{
  namespace="apps",
  service="checkout",
  pod="checkout-7c9b8d7c5-abcde",
  route="/orders/123456",  # RISKY LABEL
  method="GET",
  code="200"
}
```

A `route` label with raw dynamic IDs causes series count to grow with requests, whereas a route template `/orders/{id}` bounds values. Uncontrolled Pod UID/hash, container ID, client IP, request ID, or tenant IDs can create churn.

### Multi-Layer Impact

High cardinality does not only enlarge TSDB blocks:

- Increases head/index RAM and WAL append rate.
- Increases scrape/relabel CPU and recording rule evaluations.
- Increases IOPS for compaction and queries.
- Increases series pushed over remote write and backend ingest costs.
- Increases WAL replay duration after restart.
- Can cause Prometheus to OOM before the PVC fills up.

**The most effective fix usually lies in instrumentation and labels**, not merely increasing PVC size.

## 32. Checking Cardinality and Sample Rates with PromQL

```promql
# Active series in the head.
prometheus_tsdb_head_series

# Rate of appended samples.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Series created in 15 minutes (churn indicator).
increase(prometheus_tsdb_head_series_created_total[15m])

# Series removed from the head in 15 minutes.
increase(prometheus_tsdb_head_series_removed_total[15m])

# Samples/target after metric relabeling.
scrape_samples_post_metric_relabeling
```

**Self-metric names/labels can vary by version and mode**; check `/metrics` before putting them into Grafana/Alertmanager. When running multiple replicas, inspect each `instance/pod` before aggregating.

### Do Not Sum All `head_series` and Call It Global Unique Cardinality

Two HA replicas scraping the same targets maintain the same logical series in **two separate TSDBs**. `sum(prometheus_tsdb_head_series)` counts the footprint of **two copies**, not the number of distinct logical series across the fleet after deduplication.

## 33. Persistent Volume Monitoring: kubelet and kube-state-metrics

Useful metrics if deployed:

```promql
# PVC filesystem capacity reported by kubelet (per claim).
kubelet_volume_stats_capacity_bytes{namespace="monitoring"}

# Available space.
kubelet_volume_stats_available_bytes{namespace="monitoring"}

# Used space.
kubelet_volume_stats_used_bytes{namespace="monitoring"}

# Is the PVC Bound? From kube-state-metrics if scraped.
kube_persistentvolumeclaim_status_phase{
  namespace="monitoring",
  phase="Bound"
}
```

### PVC Usage Percentage

```promql
100 *
kubelet_volume_stats_used_bytes{namespace="monitoring"}
/
kubelet_volume_stats_capacity_bytes{namespace="monitoring"}
```

### Comparing with TSDB Self-Metrics

```promql
prometheus_tsdb_storage_blocks_bytes
prometheus_tsdb_wal_storage_size_bytes
prometheus_tsdb_head_chunks_storage_size_bytes
```

PVC filesystem usage also includes overhead/local snapshots/other files, so it **does not necessarily equal the sum** of TSDB self-metrics. Some CSI drivers do not expose full kubelet volume stats; in that case you need storage provider metrics or node exporter/volume exporter.

## 34. Designing Capacity Alerts, Not Just a 95% Threshold

If you wait until a PVC hits 95% to alert, compaction may need extra space and hit `no space left on device` before an operator can act.

### Sample Alert Based on Remaining Space

```yaml
groups:
  - name: prometheus-storage-health
    interval: 1m
    rules:
      - alert: PrometheusPVCAlmostFull
        expr: |
          100 *
          (
            1 -
            kubelet_volume_stats_available_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~"metrics-.*"
            }
            /
            kubelet_volume_stats_capacity_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~"metrics-.*"
            }
          ) > 80
        for: 15m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Prometheus PVC is over 80% used"
          description: "Check growth trend, WAL/head/compaction, and capacity."
```

**80% and 15m are illustrative suggestions** and must be tuned to growth rate, compaction peaks, data volume, and volume expansion time. `PVCAlmostFull` will not alert if the metric **disappears completely**; monitor missing volume metrics and Prometheus process availability independently.

### Disk Growth Rate and Time-to-Full

```promql
# Average bytes gained per hour over the last 6 hours; can be negative during cleanup.
deriv(kubelet_volume_stats_used_bytes{namespace="monitoring"}[6h]) * 3600
```

Time-to-full estimates are only reliable when growth is relatively steady. Compaction and retention cause usage to fluctuate; do not project linearly from a single sample.

## 35. Snapshots Have Three Very Different Meanings

| Type | What Does It Protect? | Key Considerations |
| --- | --- | --- |
| **Prometheus TSDB admin snapshot** | Snapshots TSDB data via Prometheus mechanism | Requires admin API and copying off safely; local snapshots still sit on the PVC |
| **CSI VolumeSnapshot** | Snapshots block volume via storage provider | May only be crash-consistent; CSI support and snapshot topology vary |
| **Object storage long-term blocks** | Stores independent block copies, e.g., sidecar/object store architecture | Requires separate uploader/shipper, retention, dedup, and restoration design |

**Do not call a PVC a backup.** It lets a new Pod remount data, but if the backing disk is deleted or corrupted, the PVC loses data too. Backups require independent copies, restore verification, and protection from the same failure domain.

## 36. Prometheus TSDB Snapshot API and Admin Endpoint Risks

Per the Prometheus HTTP API, creating a snapshot is:

```bash
# COMMAND ILLUSTRATION FOR AUTHORIZED LAB USE ONLY:
# Requires Prometheus started with --web.enable-admin-api.
curl -XPOST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
```

The response returns a directory name `snapshots/<timestamp>-<id>` inside `storage.tsdb.path`. The API accepts `skip_head`; by default it can include head data in the snapshot, while skipping head omits the most recent data.

**Four critical limitations:**

1. **Local snapshots still reside on the same PVC**, so they do not protect against PVC/disk deletion. You must copy off-volume via an authorized backup mechanism.
2. Snapshots consume **extra space on the PVC** during creation/storage. Do not take snapshots near disk full.
3. If using `skip_head=true`, you intentionally accept omitting head data from the snapshot.
4. `--web.enable-admin-api` is disabled by default; do not expose the admin endpoint publicly. Execute over an authenticated internal channel with a policy to remove local snapshots after offloading.

**Do not run `curl -XPOST` on a production Prometheus just because a tutorial shows it**, as snapshotting adds I/O and disk overhead and can increase risk when storage is already under pressure.

## 37. CSI VolumeSnapshot and Restoring to a New PVC

CSI snapshots require the cluster to have **snapshot CRDs, snapshot controller, VolumeSnapshotClass**, and a supporting CSI driver.

```yaml
# Lab example only: will not work without a backing driver.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: prometheus-pvc-snapshot
  namespace: monitoring
spec:
  volumeSnapshotClassName: fast-block-snapshot
  source:
    persistentVolumeClaimName: metrics-prometheus-server-0
```

Kubernetes can restore into a new PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prometheus-restore-lab
  namespace: monitoring
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: fast-block
  dataSource:
    name: prometheus-pvc-snapshot
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  resources:
    requests:
      storage: 150Gi
```

**This is not a complete restore procedure.** A snapshot in `readyToUse` state does not prove TSDB can be restored. You must mount the new PVC into **a separate Prometheus test Pod**, verify block metadata/PromQL/time ranges, and inspect WAL replay and labels.

### Crash Consistency vs. Application Consistency

A CSI snapshot of an actively written volume may only be **crash-consistent**. With TSDB, WAL replay can recover, though zero sample loss is not guaranteed if the driver/provider does not ensure atomicity, snapshot crash semantics, or if the volume spans multiple devices. To reduce risk, use the Prometheus TSDB snapshot API or a tested quiesce/backup procedure.

## 38. A Backup Cannot Just Be `tar`ing a Live Data Directory

A command like:

```bash
# ANTI-PATTERN ILLUSTRATION — DO NOT run on a live production PVC.
tar -czf prometheus-data.tgz /prometheus
```

can copy files mid-compaction or mid-checkpoint, producing an inconsistent backup. In particular, WAL/head hold the most recent data before it becomes stable blocks.

### Preferred Strategy

1. **Snapshot-aware backup:** create a TSDB snapshot/CSI snapshot under a clear policy.
2. **Offsite copy:** transfer the backup to storage in another cluster/failure domain.
3. **Encryption + access control:** backups may contain sensitive labels/metrics.
4. **Retention:** retain backup versions according to RPO/RTO and cost; do not let local snapshots accumulate indefinitely.
5. **Restore drill:** periodically provision a test PVC from snapshot, mount it, and query successfully.
6. **Version documentation:** Prometheus/Operator/Kubernetes/CSI versions must be compatible during restore.

Prometheus Storage docs also note that when backing up without snapshots and omitting the WAL/head directories, the blocks copy can be more consistent, but you must **accept losing the most recent window** protected by WAL/head. Never delete WAL on the live production source.

## 39. Differences Between RPO, RTO, and Retention

| Concept | Question | Example |
| --- | --- | --- |
| **Retention** | How long is data kept? | 30 days local TSDB |
| **RPO** | Maximum acceptable recent data loss at incident time? | 5 minutes |
| **RTO** | Maximum time to restore query/scrape service? | 30 minutes |
| **Availability** | Does the service stay up when a replica/node fails? | 99.9% |
| **Durability** | Does data survive disk/zone/cluster failure? | Offsite backups exist |

A 150Gi PVC surviving Pod restarts does not mean **RPO 0** when the backing disk fails. Two HA Prometheus replicas can reduce query RTO but do not replace backups. Remote long-term storage can aid durability, but requires evaluating WAL sender/receiver, replication, quotas, and data visibility.

## 40. Node Failure Scenario and Volume Zone Affinity

```text
Node A (zone 1) runs prometheus-0 + PVC-0 (zone 1 block disk)
Node B (zone 2) runs prometheus-1 + PVC-1 (zone 2 block disk)

Node A loses power:
  - prometheus-1 can still query data it scraped
  - prometheus-0 may stay Pending if PVC-0 has not detached/attached
  - Pod may not run in zone 2 if the zone 1 disk is zone-constrained
```

**Do not manually strip `nodeAffinity` from a PV to force a disk into an unsupported zone.** Handle node recovery, CSI detach/reattach, snapshot restore to a disk in the new zone, or query via the surviving replica.

### Force-Delete Risks

Force-deleting a Pod can leave the actual process still running on the old node; if storage is simultaneously mounted by two writers, TSDB risks corruption. Before force-detach/force-delete, verify node fencing and CSI semantics per SRE/storage runbooks.

## 41. Expanding a PVC Is Not the Same as Increasing `retention`

If a PVC is filling up:

1. Check `StorageClass.allowVolumeExpansion: true`.
2. Verify the CSI driver supports online/offline filesystem resize and backend quotas.
3. Determine whether Operator/Helm/controller **blocks directly modifying `volumeClaimTemplates`**.
4. Plan updating the PVC storage request while keeping source-of-truth consistent.
5. Verify `FileSystemResizePending` if present and check actual size inside the container.
6. Monitor free disk space and compaction after resize, not just `PVC.status.capacity`.

Operator documentation notes that changing `spec.storage.volumeClaimTemplate` does not always automatically expand existing PVCs. It may require **a workflow to pause reconciliation, patch PVCs, and recreate the StatefulSet with orphan policy**; this is a sensitive operation dependent on version and ownership.

**This lesson does not provide destructive/automatic StatefulSet recreate commands.** Follow your Operator/CSI version runbook only after backups, canarying, and rollback planning. See [Operator Storage: Resizing volumes](https://prometheus-operator.dev/docs/platform/storage/).

## 42. Verifying Storage with Read-Only `kubectl` Commands

**The following commands are strictly for inspecting a lab cluster or cluster you are authorized to access**:

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pvc -o wide
kubectl get storageclass

kubectl -n monitoring describe pod prometheus-server-0
kubectl -n monitoring describe pvc metrics-prometheus-server-0
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

### Important Columns

| Where to Look | Field | Assessment |
| --- | --- | --- |
| Pod | `STATUS`, `NODE`, `RESTARTS` | Running and stable? |
| StatefulSet | `READY` | Desired replicas ready? |
| PVC | `STATUS=Bound`, `CAPACITY`, `STORAGECLASS` | Is the claim bound? |
| PV | `NODE AFFINITY`/`RECLAIM POLICY` | Which zone does the volume belong to, what happens if PVC is deleted? |
| Events | `FailedScheduling`, `FailedAttachVolume` | Scheduling issue or CSI attach failure? |
| StorageClass | `ALLOWVOLUMEEXPANSION`, `VOLUMEBINDINGMODE` | Can it resize/provision in the right zone? |

**Do not guess the PV name from the PVC slug.** Kubernetes binds a PVC to a PV via `spec.volumeName`; to find the actual PV:

```bash
kubectl -n monitoring get pvc metrics-prometheus-server-0 \
  -o jsonpath='{.spec.volumeName}{"\n"}'
```

On some Windows/PowerShell setups shell quoting differs from Bash; examples assume **Bash** when run in a Bash-capable terminal. You can use `kubectl get ... -o yaml` to inspect instead, and avoid running delete commands.

## 43. Inspecting TSDB Directly via API — Read-Only

From a Prometheus server with authorized internal HTTP access:

```bash
# Check ready/healthy; does not confirm data completeness.
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/-/healthy'

# View TSDB status / series cardinality if supported by API.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'

# View block metadata if supported by version (experimental).
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
```

API details may vary across Prometheus versions; the blocks endpoint is marked **experimental** in the docs. Be cautious with `/status/tsdb` when series counts are very large.

### Do Not Call Admin APIs Just to "Check"

`POST /api/v1/admin/tsdb/delete_series`, `clean_tombstones`, or `snapshot` mutate state; they require a different policy from **GET status APIs**. Do not enable `--web.enable-admin-api` publicly for dashboards, and do not run delete_series to free disk without understanding compaction.

## 44. Lab A — Choosing a Model for Three Different Requirements

**Problem 1:** 30-minute PoC on a local cluster, no history needed after Pod deletion.

**Answer:** A Prometheus server using `emptyDir` is sufficient for learning scrape/PromQL; do not claim durability.

**Problem 2:** A production cluster needing 7 days of local metrics for debugging and alerting when central connectivity is lost.

**Answer:** Prometheus server mode + appropriate block/local SSD PVC, Operator/StatefulSet, 7-day retention + size budget; HA if availability is required; backup/remote storage per RPO.

**Problem 3:** 100 edge clusters that only scrape and forward to a central backend; no local queries/alerts.

**Answer:** Prometheus Agent mode/Remote Write is a good fit. It uses an **Agent WAL** without queryable local TSDB blocks, so the central backend handles retention and alerting.

### Follow-Up Question

If the edge must still page during a 2-hour WAN outage, **is Agent alone sufficient?**

**No.** You need a local evaluator (Prometheus server or an independent alerting design), because Agent does not evaluate local alerting rules.

## 45. Lab B — Reading and Validating a StatefulSet Manifest

**Environment:** use the YAML from section 13 in the learner's own lab directory; this lesson does not create extra workspace files.

### Steps

1. Confirm that namespace `monitoring` and StorageClass `fast-block` are **lab placeholders**, not for production.
2. Update image `YOUR_PINNED_VERSION` to a tested Prometheus version.
3. Run render/schema validation in an authorized Kubernetes environment:

```bash
kubectl apply --dry-run=client -f prometheus-sts-lab.yaml
kubectl -n monitoring get storageclass fast-block
```

`kubectl apply --dry-run=client` does not create Kubernetes resources; it also **cannot validate all admission/CSI topology rules**. On an appropriate cluster you may use `--dry-run=server` if permitted, understanding the request is sent to the API server and evaluated by admission policies.

### YAML Reading Prompts

- How many `replicas` are configured?
- Which Headless Service does `serviceName` point to?
- What is `volumeClaimTemplates.metadata.name`?
- At what path does the Pod mount the volume?
- Does `--storage.tsdb.path` match the mount path?
- Which probe allows WAL replay?
- Are `securityContext` or auth/TLS configured yet?

**Answer:** One replica; headless `prometheus-headless`; PVC template `metrics`; mount and flag both `/prometheus`; `startupProbe` handles startup. The YAML still lacks security/quotas/backups for production.

## 46. Lab C — Calculating PVC Capacity from Sample Rate

**Assume** a Prometheus instance has:

```text
150,000 active series
scrape 30s
retention 20d
compressed block density 2 B/sample
```

Calculate:

\[
R=150000/30=5000\ \mathrm{samples/s}.
\]

\[
N=5000\times20\times86400
=8\,640\,000\,000\ \mathrm{samples}.
\]

\[
S_{\mathrm{blocks}}=8.64\,\mathrm{billion}\times2
=17\,280\,000\,000\mathrm{B}
\approx16.09\ \mathrm{GiB}.
\]

### Question

Can you choose a 20Gi PVC because the block estimate is only 16.09 GiB?

**You should not.** You still have WAL/head, index, temporary compaction, snapshots, churn/growth, and filesystem overhead. Measure actual usage and choose a larger buffer; 20Gi is very risky even if blocks alone appear to fit.

## 47. Lab D — Calculating Total HA PVC Capacity

A Prometheus CR specifies:

```yaml
spec:
  replicas: 3
  storage:
    volumeClaimTemplate:
      spec:
        resources:
          requests:
            storage: 200Gi
```

### Answer

Kubernetes can provision **3 PVCs × 200Gi = 600Gi requested logical capacity** for 3 replicas. It is **not** a single shared 600Gi PVC, and it **does not** guarantee 3× durability for a single TSDB. Backups/remote retention/deduplication are still needed separately.

### Storage Cost

Actual cost also depends on storage class, snapshots, IOPS, throughput, provisioned vs. consumed billing, multi-zone replication, and remote backend. **Do not infer actual cost from requested GiB PVC without checking provider billing.**

## 48. Lab E — Simulating a Pod Restart and Verifying Data Persistence

**Only in an authorized lab namespace/cluster**; do not restart production Prometheus to prove theory.

### Before Testing

1. Record the Pod, PVC, PV names, and mount path.
2. Generate a time series from a lab exporter and verify range queries return data.
3. Record `prometheus_tsdb_head_series` and the start/end timestamps of the data.
4. Ensure the PVC is `Bound` and the cluster can reattach the volume.

### Fault Simulation

Use a lab-team-approved Pod restart procedure (e.g., rolling out the test workload). **Do not include PVC/PV deletion commands in the lab.**

### After Recovery

1. The new Pod keeps the same ordinal and original PVC.
2. Prometheus replays the WAL and transitions to `Ready`.
3. Queries for older samples within retention still return data (not only newly scraped samples).
4. Post-restart metrics appear; there may be a scrape gap during Pod downtime.
5. No duplicate TSDB processes/locks or abnormal storage events occur.

**Important:** If the Pod used `emptyDir`, historical data can be lost after Pod recreation even though the config file remains in the ConfigMap.

## 49. Lab F — Verified VolumeSnapshot Restore Drill

**Prerequisites:** CSI driver with snapshot support, lab namespace, SnapshotClass, sufficient quota for a new PVC, and an approved backup policy.

### Logical Action Flow

```mermaid
flowchart TD
    A["Lab Prometheus PVC is Bound"] --> B["CSI VolumeSnapshot / TSDB snapshot"]
    B --> C["Snapshot status readyToUse"]
    C --> D["New PVC from snapshot"]
    D --> E["Dedicated test Prometheus Pod<br/>reads the new PVC"]
    E --> F["Check block list / PromQL history"]
    F --> G{"Is data accurate and complete?"}
    G -->|Yes| H["Record RPO/RTO results and offsite copy"]
    G -->|No| I["Keep original, investigate restore"]
```

### RPO Verification

If a snapshot is taken at 10:00 and the source Pod keeps scraping until 10:05, a volume restored at 11:00 **will not contain data created after the snapshot**. Do not confuse **restore time** with **snapshot capture time**.

### Post-Restore Checks

- Volume mounts cleanly, file permissions are valid, and no two processes act as concurrent writers.
- Blocks/WAL/head (if included in the restore) are accepted and replayed by Prometheus.
- Querying a metric written before the snapshot returns samples at the expected timestamps.
- Retention/config versions on restore do not immediately delete needed blocks.
- The restore test runs **isolated**, without matching external labels/remote write destinations that would cause duplicate ingestion.

**Never overwrite a production PVC with a snapshot to test.** Every restore drill must use a new PVC and a dedicated test instance.

## 50. Runbook A — PVC Pending, Prometheus Pod Not Running

**Symptom:** StatefulSet exists, Pod Pending, PVC Pending or has no PV.

### Read-Only Checks

```bash
kubectl -n monitoring get pvc
kubectl -n monitoring describe pvc metrics-prometheus-server-0
kubectl -n monitoring describe pod prometheus-server-0
kubectl get storageclass fast-block -o yaml
kubectl -n monitoring get events --sort-by=.lastTimestamp
```

### Causes and Remediation

| Sign | Common Cause | Resolution |
| --- | --- | --- |
| `storageclass not found` | Wrong StorageClass name | Use an actual approved class |
| `provisioner not found` | Missing CSI driver/controller | Fix CSI deployment |
| `WaitForFirstConsumer` + Pod Pending | Scheduler has not selected a node | Check resources/affinity/taints/topology |
| `exceeded quota` | Requested GiB exceeds ResourceQuota | Request quota or size appropriately |
| `no available topology` | No node/zone matches disk | Adjust placement/storage topology |
| `FailedAttachVolume` | Disk not yet detached from old node | Follow CSI/volume attachment runbook |

**Do not force PV binding by editing `nodeAffinity` or randomly deleting PVCs.** First verify claim/PV ownership and reclaim policy.

## 51. Runbook B — Prometheus CrashLoopBackOff Due to Permissions/WAL Replay

**Symptom:** Pod restarts repeatedly; logs show `permission denied`, `opening storage failed`, or prolonged WAL replay.

### Sequence

1. Check `kubectl logs --previous`, container termination reason, and Pod events.
2. Compare `--storage.tsdb.path` against `volumeMounts.mountPath`.
3. Check PVC mount permissions, `runAsUser`/`fsGroup`, and CSI `fsGroupPolicy`.
4. Check if the volume is read-only or out of space.
5. If the startup probe kills the Pod too early, adjust the startup budget based on **measured WAL replay time**.
6. If the WAL has real corruption, **back up the existing data first** before attempting recovery that may lose samples.
7. Verify Prometheus reaches Ready and historical data queries succeed after recovery.

### What Not to Do

Do not delete `wal/` or `chunks_head/` on a production volume as a first fix. That can lose the most recent data without fixing the underlying CSI, permission, or disk-full cause.

## 52. Runbook C — Disk Nearly Full, Compaction Failing

**Symptom:** PVC >85%, `no space left on device`, compaction error metrics rising, TSDB block size not shrinking.

### Prioritized Handling

1. Check actual PVC filesystem and usage, not just `retention.size`.
2. Inspect WAL/head and TSDB blocks breakdown; are there un-offloaded local snapshots?
3. Evaluate whether growth rate/cardinality and retention policy are still viable.
4. Verify `--storage.tsdb.path` is mounted on the PVC (avoid writing to the container layer).
5. If needed, plan a **safe PVC resize** or add storage capacity via the CSI/Operator workflow.
6. Reduce high-cardinality metrics via instrumentation/metric relabeling after reviewing SLO impact.
7. Do not raise retention size if the disk is full, and do not manually delete block files while Prometheus is running.
8. Monitor compaction recovery and normal TSDB query serving afterward.

### Why Not Just Lower `retention.time`?

Retention cleanup runs in background cycles; WAL/head and in-progress compaction still require space. Shortening retention time may not free disk **immediately** and may violate required history policies.

## 53. Runbook D — Node Dies, PVC Stuck Attaching or Pod Pending

**Scenario:** `prometheus-0` on node A is lost; new Pod is Pending with `Multi-Attach error`.

### Investigation Steps

1. Check whether node A still has a running process or has been fenced.
2. Inspect `VolumeAttachment`/CSI controller logs and PVC/PV events.
3. Verify the disk can detach from the old node and attach to a new node in **a compatible zone**.
4. Once attached, check WAL replay duration and data continuity.
5. If an entire zone is lost, perform a **fresh restore in another zone** per provider/DR policy; do not attempt to mount a disk that does not support cross-zone attach.
6. If an HA replica survives, route query/read traffic through that replica with proper dedup/selection.
7. Record actual RTO/RPO and lessons learned.

**Do not force-delete a Pod/VolumeAttachment before confirming single-writer/fencing**, as this can create two writers on the same block device.

## 54. Runbook E — Operator/Helm Changes Not Taking Effect as Intended

**Symptom:** Edited `StatefulSet.volumeClaimTemplates` but Operator overwrites it; rollout deletes Pod, PVC did not grow; Prometheus CR does not select monitors.

### Checks

- Is the source of truth the `Prometheus` CR or Helm chart values?
- In the CRD, is the storage field `spec.storage.volumeClaimTemplate`?
- In Helm values, might the field be `prometheus.prometheusSpec.storageSpec`?
- Are you using a different chart/Operator version than the example guide?
- Is the PVC currently Bound, and what is its actual capacity? Does the node see the new size?
- If changing an immutable storageSpec, did the Operator log warnings in logs/events?
- Do `ServiceMonitor` selectors match both labels and namespaces?

### Principle

**Do not edit the generated StatefulSet as a permanent fix.** Restore the source of truth and use an owner-approved resize/migration procedure. Backups and rollback must be planned before any PVC, retention, or storage class change.

## 55. Runbook F — Two HA Replicas Reporting Duplicate Data/Alerts

**Symptom:** Grafana query results fluctuate randomly between replicas, alerts fire twice, or the remote backend sees two copies.

### Checks

1. Are queries going through a load-balanced Kubernetes Service or an HA-aware query backend?
2. Do the two Prometheus instances have distinct `cluster` and `replica` external labels?
3. Are backend/ruler/Alertmanager deduplicating on the right labels?
4. Do the replicas have identical `scrape_configs` and synchronized NTP clocks?
5. Is remote write pushing two streams with different labels into the same tenant?
6. Do recording rule outputs share identical names and semantics?
7. Is one replica missing series due to differing RBAC/selectors?
8. Is separate storage guaranteed for each replica?

**Do not blindly drop the replica label**; that can cause series collisions/out-of-order samples. When querying through a Service that randomly picks a backend, minor differences in last scrape data are expected behavior, not always a Kubernetes Service bug.

## 56. Changing StorageClass Is Usually a Migration

A Bound PVC cannot simply have its StorageClass renamed: it requires a verified backup/restore or migration while avoiding two Prometheus writers sharing a TSDB.

### Safe Migration Plan

```mermaid
flowchart TD
    A["Audit PVC/PV, RPO/RTO"] --> B["Consistent backup/snapshot"]
    B --> C["Restore to new PVC on target StorageClass"]
    C --> D["Start Prometheus test Pod"]
    D --> E["Verify historical queries + permissions + IOPS"]
    E --> F{"Restore successful?"}
    F -->|No| G["Keep original PVC and investigate"]
    F -->|Yes| H["Authorized cutover, avoid two writers"]
    H --> I["Monitor scrapes, TSDB, queries, and alerts"]
```

You must verify whether CSI snapshots can restore across StorageClasses/zones, whether series/label identities change, and how to handle new samples arriving between snapshot and cutover. If zero-gap is required, use an HA/remote store architecture or a specialized replay plan; **cloning a PVC alone does not provide zero-gap**.

## 57. Upgrading Prometheus, Operator, and Data Compatibility

Upgrades can change TSDB/WAL formats, PromQL/rules, native histograms, CRD schemas, Helm values, probes, and memory usage. An older Prometheus version **cannot necessarily read files written by a newer version**.

### Procedure

1. Pin image tag/digest and Operator/Helm versions.
2. Read release notes and compatibility between current and target versions.
3. Snapshot and **test restore** before major upgrades.
4. Canary in staging or on an isolated replica.
5. Run `promtool check config`/`check rules` and inspect CRD schemas.
6. After rollout, measure WAL replay, startup duration, query correctness, head series, and PVC usage.
7. Prepare a rollback/restore plan that accounts for data format compatibility, not just reverting the image tag.

**Image rollback differs from data rollback.** If the on-disk format changed, restoring from a compatible backup may be the right path.

## 58. Combining Local TSDB with a Long-Term Backend

| Model | Local | Outbound Data Channel | Suitable For |
| --- | --- | --- | --- |
| Server + remote_write | PVC TSDB, queries, and alerts | Near-real-time samples via queue/WAL | Local operations + long-term retention |
| Server + Thanos sidecar | PVC TSDB | Uploads TSDB blocks to object storage | Block-based global query/long-term |
| Agent mode | Temporary WAL, no queryable TSDB | Remote Write | Edge scrape-forward |

### Server + Remote Write Flow

```text
Exporters -> Prometheus server -> local PVC (7d)
                                 -> remote_write -> central backend (180d)
```

**Remote Write does not guarantee zero data loss:** the receiver may throttle/429, backlogs can exceed WAL retention, and backend query visibility differs from ACK. Monitor remote queue/retries/drops.

### Thanos Sidecar Flow

```text
Prometheus TSDB blocks -> sidecar/shipper -> object storage
Thanos Query + Store Gateway -> Grafana
```

This is only an architectural diagram; operations require block shipping, object credentials, dedup, compactor, retention, querier, and separate backups. **Do not equate Thanos blocks with Remote Write samples.**

### Agent Mode

Agent does not keep a 30-day queryable local TSDB and does not evaluate local recording/alerting rules. If a cluster must still page when the WAN drops, a standalone Agent is not sufficient.

## 59. Backup Frequency Must Be Based on RPO and Restore Capability

Suppose:

```text
Target RPO: 1 hour
Target RTO: 30 minutes
Local retention: 7 days
Storage resides within a single Kubernetes cluster
```

Taking snapshots **every 24 hours** cannot guarantee a 1-hour RPO if the PVC is lost. Even with hourly snapshots, you must account for snapshot duration, offsite copy completion, TSDB consistency, restore overhead, and unbacked recent data.

| Policy Item | Acceptance Question |
| --- | --- |
| Cadence | How often does a snapshot complete? |
| RPO | How much data after the latest snapshot can be lost? |
| RTO | Have you tested provision/mount/replay/query within the deadline? |
| Failure domain | Are backups isolated from disk/zone/cluster/account failures? |
| Data security | Do backups have encryption, ACLs, retention/audit? |
| Testing | Who runs restore drills? How often? Which historical range is queried? |
| Cleanup | Are local snapshots offloaded/deleted per policy? |

**`VolumeSnapshot.status.readyToUse=true` does not equal a passing disaster recovery test.** If snapshots stay in the same storage account and the account fails, data may be lost.

## 60. Monitoring Durability from Node to Dashboard Viewer

| Layer | Signal | Impact When Broken |
| --- | --- | --- |
| Scheduler | Pod Pending, FailedScheduling | Prometheus does not start |
| CSI/PVC | Attach/mount/resize errors | Cannot write WAL |
| Process | Restarts, OOMKilled, Ready state | Temporary scrape/query outage |
| Head/WAL | Series, append rate, WAL size/replay | Data loss / slow startup |
| Compaction | Errors, block size, disk growth | Disk full or shortened history |
| Scrape/SD | `up`, target count, relabel | Missing data/labels |
| Recording/alerting | Rule failures, missed evaluations | Dashboards/alerts wrong or silent |
| Remote storage | Pending/lag/retries/drops | Data exists locally, remote lags |
| Query/Grafana | Last-sample age, range gaps | Incomplete results for users |
| Backup | Snapshot age, offsite copy, restore drill | Unprotected against disk loss |

**Pods Ready + PVC Bound alone do not prove a durable system.** You must measure data continuity, RPO/RTO, recovery after node loss, and metric/alert correctness.

## 61. Self-Assessment Exercises (with Answers)

### Exercise 1 — Does a StatefulSet Persist Automatically?

**Answer:** No. If the volume is `emptyDir`, Pod replacement can lose data. You need `volumeClaimTemplates` or a PVC mounted at `--storage.tsdb.path`.

### Exercise 2 — Operator Without `storage` Declared

**Answer:** Per Prometheus Operator docs, it may default to `emptyDir`. Declare `spec.storage.volumeClaimTemplate` if persistent PVCs are required.

### Exercise 3 — Deployment replicas=2 Sharing One RWO PVC?

**Answer:** Unsafe for TSDB. RWO usually restricts by **node**, not strictly to a single Pod. Two Prometheus writers must never write to the same data dir.

### Exercise 4 — RWO vs. RWOP

**Answer:** RWO restricts read-write attachment to a node; RWOP restricts more strictly to a **Pod** when supported by CSI. Neither access mode provides replication or backups.

### Exercise 5 — Do Two HA Replicas Share One TSDB?

**Answer:** No. They are two independent TSDBs whose samples and timestamps can differ. Aggregated data requires HA-aware querying/deduplication.

### Exercise 6 — Replica A's PVC Is Lost While Replica B Survives

**Answer:** Replica B retains the data it collected, which does not automatically restore PVC A. Use backups/remote storage if missing intervals must be recovered.

### Exercise 7 — `WaitForFirstConsumer`

**Answer:** Delays PV provisioning/binding until Pod placement is known, ensuring disk topology aligns with the node/zone.

### Exercise 8 — Does a `Bound` PVC Prove Sufficient IOPS?

**Answer:** No. It only proves the PVC is bound to a PV. You must measure latency/IOPS and their effect on TSDB compaction/WAL.

### Exercise 9 — Using NFS/EFS for Local TSDB?

**Answer:** Prometheus docs do not support NFS (including EFS) for local TSDB. Use a supported filesystem, preferring SSD block/local storage per operational design.

### Exercise 10 — 200,000 Series, 15s, 30d, 1.5 B/sample

**Answer:** Approximately **48.28 GiB** of compressed blocks, excluding WAL/head/index/compaction.

### Exercise 11 — 50% Ingestion Growth

**Answer:** Estimated blocks become **72.42 GiB** assuming unchanged retention and density.

### Exercise 12 — PVC Forecast Calculation

**Prompt:** 72.42Gi blocks, 18Gi WAL/head, 25Gi compaction/overhead on a 150Gi PVC.

**Answer:** Uses **115.42Gi**, leaving about **34.58Gi** (~23%) in the simulated scenario.

### Exercise 13 — 30d Retention, Size Limit Hit First?

**Answer:** Data may be deleted earlier than 30 days. Whichever of time or size retention is hit first governs block cleanup.

### Exercise 14 — Is `retention.size` a Hard Disk Limit?

**Answer:** No. WAL/head and compaction peaks can push disk usage past the threshold. Headroom is required.

### Exercise 15 — The 80–85% Guideline

**Answer:** This is a Prometheus guideline for `retention.size` relative to disk capacity, not an absolute guarantee, and it does not account for local backups/snapshots.

### Exercise 16 — Does Lowering Retention Free Space Immediately?

**Answer:** Do not assume immediate cleanup. Blocks are cleaned on background/reload/compaction cycles; WAL/head and snapshots also remain.

### Exercise 17 — Three Replicas, Each with a 200Gi PVC

**Answer:** Three separate PVCs totaling **600Gi** requested capacity, not one shared 600Gi PVC.

### Exercise 18 — Why Is `startupProbe` Needed?

**Answer:** It gives WAL replay and TSDB initialization time to finish before liveness activates. Timeout/budget should match measured recovery times.

### Exercise 19 — Does Readiness 200 Prove Remote Write Is Succeeding?

**Answer:** No. Remote write has its own queue/retry/receiver path; monitor sent timestamp, pending, failed/dropped metrics, and remote queries.

### Exercise 20 — Do PVCs Remain When a StatefulSet Is Deleted?

**Answer:** By default PVCs are usually kept, but `persistentVolumeClaimRetentionPolicy` can configure deletion on delete/scale down. Check PV reclaim policy too.

### Exercise 21 — PV Reclaim Policy `Delete`

**Answer:** When a PVC is deleted and the volume is reclaimed, the backing disk may be deleted. Never delete a PVC without backups and verifying provider policy.

### Exercise 22 — Does CSI Snapshot `readyToUse` Equal a Successful Restore?

**Answer:** No. You must create a new PVC from the snapshot, mount it in a test Prometheus, and verify queries/TSDB/labels and RPO.

### Exercise 23 — `tar`ing a Live TSDB Directory?

**Answer:** Risks an inconsistent backup due to WAL/head/compaction. Use snapshot-aware backups and test restores.

### Exercise 24 — 1h RPO, 24h Snapshot Cadence?

**Answer:** Cannot meet a 1-hour RPO if the disk is lost before the next snapshot; change cadence or add data replication/streaming.

### Exercise 25 — Zone A Block Disk, Zone B Pod

**Answer:** Can stay Pending due to topology. Schedule in the matching zone, use a surviving replica, or restore to storage supporting the target zone.

### Exercise 26 — Operator Overwrites Manual StatefulSet Edits

**Answer:** Operator manages the generated StatefulSet. Update Prometheus CR/Helm values in the source of truth.

### Exercise 27 — Using Helm `storageSpec` Directly in a Prometheus CR?

**Answer:** No. Helm values use `prometheus.prometheusSpec.storageSpec` in some chart versions; Operator CR uses `spec.storage`; StatefulSet uses `volumeClaimTemplates`.

### Exercise 28 — OOM When PVC Is Only 50% Used

**Answer:** Head/index/query/cardinality/remote write memory can exceed RAM limits independently of disk. Investigate RSS, series, queries, and memory limits.

### Exercise 29 — Added ServiceMonitor but Targets Still Empty

**Answer:** Check CR selectors, namespaces, Service labels/port name, and RBAC/network. A ServiceMonitor does not guarantee targets are scraped.

### Exercise 30 — Changing the StorageClass of a Bound PVC

**Answer:** Do not simply edit the class name. Use snapshot/migration to a new PVC, test queries/IOPS, and cut over while avoiding two TSDB writers.

## 62. Acceptance Checklist for Deployment Models and Persistent Data

### Architectural Decisions

1. Determined Prometheus **server mode** vs. **Agent mode** based on local query/alerting needs?
2. Chosen Deployment/StatefulSet/Operator/Helm appropriate for the operations team?
3. Documented retention, RPO, RTO, availability, and durability using distinct definitions?
4. Understood that Agent has no local queryable TSDB blocks or recording rules?
5. Avoided `emptyDir` for Prometheus instances requiring data across Pod recreation?
6. Dedicated TSDB/PVC per replica, with no two processes writing to the same directory?
7. If running HA, planned query/alert deduplication and external labels/replica strategy?
8. Accounted for PVC/remote backend cost multipliers when increasing replicas?
9. Planned separate long-term storage if local PVC capacity is insufficient?
10. Avoided relying on Kubernetes Service load balancing to deduplicate HA TSDBs?

### Kubernetes Storage and Scheduling

11. PVC template has valid `storageClassName`, capacity, and access mode?
12. StorageClass and CSI provisioner exist and are supported by the backend?
13. Verified that `ReadWriteOnce` does not mean single Pod?
14. Considered `ReadWriteOncePod` if supported by CSI/cluster?
15. Avoided NFS/EFS for local Prometheus TSDB?
16. StorageClass binding mode fits node/zone topology, especially `WaitForFirstConsumer`?
17. Verified PVC/PV `Bound`, node affinity, and volume attachment?
18. Understood the two layers: PVC retention policy vs. PV reclaim policy?
19. Never delete PVC/StatefulSet/Helm release before checking policies and backups?
20. Have a backup or DR plan for permanent node/zone loss?
21. Storage data path mount matches `--storage.tsdb.path`?
22. Filesystem/CSI supports container UID/fsGroup permissions?
23. Not using `--storage.tsdb.no-lockfile` to allow multiple writers?
24. Budgeted CSI detach/attach time and volume zone locality during reschedules?
25. Understood StorageClass migration differs from PVC resize?

### Sizing, Retention, and Performance

26. Measured/estimated samples/s from scrape interval, active series, and recording rules?
27. Evaluated bytes/sample on the **real workload** rather than treating 1–2 B as invariant?
28. Included WAL, head, index, compaction, and growth in sizing?
29. Included disk headroom for WAL/compaction peaks rather than sizing PVC tightly to block estimates?
30. Are `retention.time` and `retention.size` aligned with history goals and PVC size?
31. Understood size retention is not a hard disk ceiling?
32. Reserved space for local snapshots and an offload/cleanup policy?
33. Monitoring `prometheus_tsdb_head_series` and churn/cardinality?
34. Addressed raw URL/IDs and high-cardinality labels before merely expanding PVCs?
35. Sized CPU/memory requests/limits for scrape, TSDB, and query workloads?
36. Verified StorageClass provides sufficient IOPS/throughput for WAL/compaction?

### Lifecycle, Security, and Recovery

37. Does `startupProbe` grant enough time for WAL replay to avoid restart loops?
38. Readiness/liveness probes do not conflate process health with data completeness?
39. Have graceful termination and a rollout/failover plan?
40. Verified Pod topology/anti-affinity/PDB against actual selectors and CSI zones?
41. Kubernetes SD RBAC follows least privilege, sufficient to list/watch required resources?
42. ServiceMonitor/PodMonitor selectors and metrics port names actually match?
43. Config/reload managed from source-of-truth rather than editing generated StatefulSets?
44. Web/API/admin endpoints protected, with tokens excluded from Git/logs?
45. Backups are snapshot-aware rather than blindly `tar`ing live TSDB?
46. Backups have offsite copies, encryption, retention, and ownership?
47. Performed **restore drills** into a new PVC without overwriting production PVCs?
48. Verified TSDB blocks, WAL replay, query history, and time ranges on restore?
49. Verified CSI snapshot support, `readyToUse`, and topology on restore?
50. Measured RPO/RTO from drills rather than relying on documentation alone?
51. PVC resize verifies `allowVolumeExpansion` and the proper Operator workflow?
52. Upgrade/rollback checks TSDB/WAL and CRD version compatibility?
53. Runbooks exist for PVC Pending, disk full, CrashLoop, node loss, and Operator reconcile?
54. Monitoring PVC free space, sample append rate, WAL/head, and compaction errors?
55. Monitoring query freshness, data gaps, alerts, and remote write failures?
56. Independent monitoring exists to detect when Prometheus/receiver fails?
57. Tested a Pod restart and a node failure **in staging** with real volumes?
58. Tested capacity expansion / retention trimming when data growth exceeds forecasts?
59. Documented RPO/RTO with the long-term backend if offloading data externally?
60. Accepted only when **Pods run, PVCs persist, data queries succeed, and backups restore**.

## 63. Summary: Kubernetes Manages Pods, While Durability Must Be Designed

A properly operated Prometheus setup on Kubernetes must simultaneously answer three questions:

1. **Availability:** When a Pod/node fails, how quickly does the workload reschedule/restart, and which queries/alerts remain operational?
2. **Durability:** On which PV/PVC do the TSDB WAL/head/blocks reside, does data survive Pod recreation and disk/zone failures, and are there backups outside the failure domain?
3. **Accuracy and Completeness:** Do scrapes, recording/alerting rules, PromQL, Grafana, and remote backends still see accurate series/timestamps while meeting committed retention/RPO/RTO?

**StatefulSet** provides stable identity and PVCs, **Prometheus Operator** reduces reconciliation management overhead, **StorageClass/CSI** supplies appropriate volumes, **retention** bounds history, **snapshots/backups** protect against volume loss, and **HA query/backends** sustain service when a replica fails. No single component replaces the others.

For workloads requiring 30-day retention, start from samples/s, estimate compressed blocks, and **reserve sufficient headroom for WAL/head/compaction and growth**; never treat size retention as a hard cap guaranteeing the disk will never fill. In HA setups, give each replica a **dedicated PVC**, explicit deduplication, and independent backups. For major changes—upgrades, resizes, StorageClass migrations—always **validate configs, stage/canary, run backup/restore drills, and roll back via source-of-truth**.

### Official Documentation and Verification References

- [Prometheus — Storage: TSDB, WAL, retention, compaction, sizing, backup, and NFS warning](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Configuration reference: storage.tsdb.retention and runtime parameters](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Command-line flags: storage.tsdb.path and retention](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — HTTP API: TSDB status, blocks, and admin snapshots](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Management API: healthy and ready](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus — Agent mode and local TSDB/query limits](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Remote Write tuning and WAL backpressure](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus Operator — Storage and PVC provisioning/resizing](https://prometheus-operator.dev/docs/platform/storage/)
- [Prometheus Operator — API reference: Prometheus spec.storage and selectors](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Getting started / CRD concepts](https://prometheus-operator.dev/docs/getting-started/introduction/)
- [Kubernetes — StatefulSets, Pod identity, volumeClaimTemplates, and PVC retention policies](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Persistent Volumes/PVC and volume binding/resize](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — StorageClasses and WaitForFirstConsumer](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — CSI VolumeSnapshots and controller/driver notes](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Configure liveness, readiness, and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Configure a PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Access modes of Persistent Volumes, including ReadWriteOncePod](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#access-modes)
