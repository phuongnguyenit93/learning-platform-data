# Stateful Workloads, Persistent Volumes, and Spreading Pods Across Failure Domains

A stateless web application can recreate a Pod on any Kubernetes node without bringing old data along. RabbitMQ is different: the broker maintains **node identity**, cluster metadata, queue/stream state, durable message data, and Raft members that must reuse valid persisted data after restarts. If Kubernetes replaces a RabbitMQ Pod with a new Pod holding an **empty volume**, that is not a "normal reschedule" for a RabbitMQ node holding data. And if all three cluster Pods sit in the **same Availability Zone (AZ)**, losing that AZ halts quorum queues even though the diagram shows three RabbitMQ nodes.

This lesson belongs to the **Deployment** chapter of the RabbitMQ module and focuses on choosing **StatefulSet / RabbitMQ Cluster Operator**, **PersistentVolumeClaim (PVC) / PersistentVolume (PV) / StorageClass**, **pod anti-affinity / topology spread constraints**, and operational workflows to distribute RabbitMQ Pods across failure domains (nodes, racks, AZs). These decisions must align with exchanges, queues, bindings, routing, Java/Spring AMQP clients, publisher confirms, consumer ACKs, retry/DLQ, quorum queues, load limits, security, and cluster availability.

> **Principle:** Kubernetes can preserve Pod identity and reattach volumes; RabbitMQ can replicate queue data via quorum queues/streams; the scheduler can spread Pods across AZs. **None of those three capabilities alone guarantees zero data loss and continuous availability.** You must combine **the right queue type**, **Raft majority**, **topology-matched PVs**, **safe maintenance schedules**, and **tested recovery**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why RabbitMQ requires a **stateful workload** rather than a plain three-replica `Deployment`.
2. Distinguish **Pod restart**, **Pod recreation**, **Kubernetes node failure**, **storage failure**, **AZ outage**, and **cluster-wide disaster**.
3. Describe the roles of **StatefulSet**, stable Pod identity, headless Services, Pod ordinals, and dedicated PVCs per RabbitMQ node.
4. Design StorageClasses/PVCs with `ReadWriteOnce`, `WaitForFirstConsumer`, volume topology, capacity/IOPS/latency, and restore mechanisms.
5. Write a three-node `RabbitmqCluster` manifest using the RabbitMQ Cluster Operator with resource requests/limits, persistence, pod anti-affinity, and topology spread.
6. Calculate quorum queue **majority**, spread Pods and queue members across three AZs, and analyze losing one AZ.
7. Separate **Pod placement** from **quorum queue replica placement**: three Pods spread across three AZs do not guarantee every quorum queue has members in all three AZs.
8. Configure PodDisruptionBudgets and quorum-aware maintenance, recognizing PDB limits during unexpected failures.
9. Avoid ordered Pod startup/readiness deadlocks on Khepri/Raft clusters; understand `podManagementPolicy: Parallel`.
10. Run controlled verification/chaos drills and distinguish `Pending` PVCs, `Multi-Attach`, full disks, OOMs, and lost quorum.

## 2. Stateless Deployments vs. Stateful RabbitMQ

| Criterion | Stateless HTTP Service | RabbitMQ Broker Node |
|---|---|---|
| Pod identity | Usually freely interchangeable | Node name/hostname and identity tied to cluster membership |
| Storage | Can use `emptyDir`/no volume | Needs **persistent data volume** for messages/queues/metadata |
| Booting with empty data | Usually normal | Treated as a **new node**, failing to adopt old queue state |
| Scaling replicas | Generally independent up/down | Must account for cluster membership, queue replicas, quorum |
| Rolling restarts | Multiple Pods can stop/start freely | Every node stop must check **quorum-critical** status |
| Pod placement | Load spreading | Load spreading **plus** separating failure domains/Raft members |
| Losing one node | Requests retry to another Pod | Clients reconnect; queue availability depends on replication/majority |
| Durable state | Lives in external databases | Lives in queue/stream data on RabbitMQ nodes' disks |

**StatefulSet replicas are not message replicas.** Three RabbitMQ Pods do not replicate messages for a **classic queue**. Replicated queue data requires **quorum queues** or **streams/partitioned streams** configured with the right member count.

### How Kubernetes and RabbitMQ Fit Together

```mermaid
flowchart TB
  CL["RabbitmqCluster CR\nreplicas: 3"] --> OP["RabbitMQ Cluster Operator"]
  OP --> SS["StatefulSet\nstable Pod identities"]
  SS --> P0["rabbitmq-server-0\nNode / AZ-a"]
  SS --> P1["rabbitmq-server-1\nNode / AZ-b"]
  SS --> P2["rabbitmq-server-2\nNode / AZ-c"]
  P0 --> V0["PVC-0 → PV in AZ-a"]
  P1 --> V1["PVC-1 → PV in AZ-b"]
  P2 --> V2["PVC-2 → PV in AZ-c"]
  P0 <-->|"Cluster membership, metadata"| P1
  P1 <-->|"Inter-node communication"| P2
  P2 <-->|"Inter-node communication"| P0
  Q["Quorum queue orders.q\n1 leader + 2 followers"] --> P0
  Q --> P1
  Q --> P2
```

This diagram shows the ideal layout for **one three-member queue**, not a guarantee that the operator places every queue across all three AZs. That must be **verified directly**.

## 3. Failure Domains: Pod, Host, Disk, AZ, Region

A **failure domain** is the blast radius of components that can fail together from a single shared fault. Putting three Pods on three hosts sharing one rack, power feed, or AZ still leaves a shared single point of failure.

| Failure Domain | Examples | Mitigation |
|---|---|---|
| **Container/Pod** | Process crash, `OOMKilled`, liveness restart | StatefulSet, sensible health checks, memory sizing |
| **Host/Kubernetes node** | Kernel panic, VM loss, kubelet down | Hostname pod anti-affinity, reattachable volumes |
| **PV/disk** | Disk fault, full disk, CSI attach/mount error | Durable storage, disk metrics, backups, replica data |
| **Rack/host group** | Shared switch/power loss | Spread across rack/failure-domain labels |
| **Availability Zone** | Loss of AZ, worker nodes, and zonal block disks | Spread Pods **and quorum members** across ≥3 AZs |
| **Region** | Entire cloud region outage | Multi-region DR with separate clusters/Federation/Shovel/outbox/replay |
| **Control plane/CSI** | Scheduler or controller unavailable | Running Pods continue, yet rescheduling/attaching stalls |

**Splitting Pods across three AZs does not create "regional storage."** With most CSI block volumes, each PV is **zonal**: it only attaches to nodes in that PV's AZ. When AZ-a goes down, Pod ordinal 0 **cannot** reattach PV-a inside AZ-b. The system survives thanks to the **two surviving RabbitMQ replicas in AZ-b/c**, not because kube-scheduler can drag disks across zones.

### Why Two AZs Cannot Survive Losing Any Single AZ

If a three-node cluster places **2 Pods in AZ-a and 1 Pod in AZ-b**:

```text
AZ-a: rabbit-0, rabbit-1 (2 votes)
AZ-b: rabbit-2           (1 vote)

Lose AZ-b -> 2/3 left: majority survives.
Lose AZ-a -> 1/3 left: majority lost.
```

Two AZs create asymmetric quorum risk. Surviving the loss of **any single AZ** requires **three AZs**, placing queue members across all three while keeping inter-AZ latency acceptable for RabbitMQ clustering.

## 4. Quorum Majority Depends on Queue Members, Not Kubernetes Replicas

Quorum queues (and Raft-based RabbitMQ features) require majority:

\[
\operatorname{majority}(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Queue Member Count | Majority | Failed Members Tolerated While Keeping Majority |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

A **five-node cluster** can host a quorum queue with **only three members**. Losing the two nodes holding members of that queue strips its majority even though three other nodes remain up. Always verify **member placement/leaders** per queue:

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p / orders.created.q
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Never shrink a quorum queue's member count solely to cut disk/network cost when SLOs demand HA.** Each quorum queue member maintains its own data and Raft logs; not every queue automatically gets three replicas just because `RabbitmqCluster.spec.replicas: 3`.

### When a Leader Node Fails

If a queue has three members across three AZs and the leader's AZ fails, the remaining two followers elect a new leader after a brief pause in publishes/deliveries. Publishers awaiting confirms at disconnect receive an **UNKNOWN** outcome; unacked consumers may receive redeliveries. Java/Spring AMQP apps need **connection recovery**, publisher confirms/returns, durable outboxes, and consumer idempotency—never treat Kubernetes "restarted the Pod" as proof of exactly-once processing.

## 5. Why `StatefulSet` Fits RabbitMQ

A Kubernetes `StatefulSet` provides:

- **Stable ordinal identity:** e.g., `rmq-server-0`, `rmq-server-1`, `rmq-server-2`.
- **Stable network identity:** headless Service supplying stable Pod/peer-discovery DNS.
- **Stable storage association:** one PVC per ordinal, reattached when the Pod recreates if the volume remains intact.
- **Managed lifecycle ordering**, though RabbitMQ/Khepri requires attention to startup ordering below.

If Pod `server-1` is deleted and recreated, it keeps name `server-1` and reattaches ordinal 1's PVC. That is **Kubernetes orchestration**, not automatic RabbitMQ data healing if the PV was lost/formatted or quorum was broken.

### Why Never Use `Deployment` + Shared RWX Volume for Three Brokers?

```text
Avoid:
  Deployment replicas=3
  /var/lib/rabbitmq = one shared NFS/RWX directory across all Pods

Right approach:
  StatefulSet / Cluster Operator replicas=3
  server-0 -> PVC-0 -> node 0 data
  server-1 -> PVC-1 -> node 1 data
  server-2 -> PVC-2 -> node 2 data
```

**Never mount the same RabbitMQ data directory into multiple broker processes.** Each node must own an **independent data path**; sharing a filesystem tree corrupts data integrity. Even on RWX-capable storage, never share one message-store directory between nodes.

## 6. RabbitMQ Cluster Operator: Preferred on Kubernetes

The **RabbitMQ Cluster Kubernetes Operator** reconciles the `RabbitmqCluster` CR to create/update StatefulSets, Services, Secrets/Configs, peer discovery, lifecycle hooks, and guardrails. Adjust operator-managed resources **through the custom resource**, avoiding direct `kubectl edit statefulset` calls that reconciliation will overwrite.

| Area | Operator Handles / Assists | Still Owned by Operators |
|---|---|---|
| Stable identity/StatefulSet | Generates StatefulSet, headless Service | Verifying DNS, versions, node startup |
| Persistence | `spec.persistence.storageClassName/storage` | StorageClass, IOPS, disk quotas, snapshots |
| Replicas | `spec.replicas` | Choosing 3/5 nodes and quorum topology |
| Resource limits | `spec.resources.requests/limits` | Workload sizing, memory high-watermark |
| Pod placement | `spec.affinity`, advanced `spec.override` | Designing AZ constraints, label selectors |
| PreStop/rolling lifecycle | Version-dependent quorum-aware protections | Pre-maintenance status checks, avoiding force-deletes |
| Monitoring | Typically enables RabbitMQ Prometheus plugin | Per-Pod scraping, alerts, runbooks |
| Certificates/auth | TLS/Secret options | PKI rotation, least privilege, NetworkPolicies |

**Critical version note:** RabbitMQ 4.3+ uses **Khepri/Raft** for metadata, replacing Mnesia partition strategies like `pause_minority`/`autoheal`. Older operator pages still show `cluster_partition_handling=pause_minority`; **do not copy that setting into 4.3+**. Always verify **RabbitMQ broker version + Operator version + Kubernetes version/CRD** compatibility before deploying.

## 7. Reference Manifest: Three-Pod, Three-AZ `RabbitmqCluster`

Assumptions **before applying**:

- Kubernetes cluster has the **RabbitMQ Cluster Operator** and matching `rabbitmq.com/v1beta1` CRD installed.
- Namespace `messaging` exists.
- **Three AZs** have worker nodes with enough CPU/RAM and accurate `topology.kubernetes.io/zone` node labels.
- StorageClass `rabbitmq-zonal-ssd` uses durable CSI block storage supporting `WaitForFirstConsumer` (see section 8).
- Resource limits fit real load sizing; 4 GiB RAM here is a **demo capacity**, not a universal recommendation.
- Separate production policies cover TLS, image pinning, secret management, NetworkPolicies, backups, and monitoring.

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
spec:
  replicas: 3

  persistence:
    storageClassName: rabbitmq-zonal-ssd
    storage: 100Gi

  resources:
    requests:
      cpu: "2000m"
      memory: 4Gi
    limits:
      cpu: "4000m"
      memory: 4Gi

  # Never schedule two RabbitMQ Pods on the same Kubernetes host.
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app.kubernetes.io/name: orders-rmq
          topologyKey: kubernetes.io/hostname

  # Advanced override: verify CRD + actual Pod labels.
  # Across three eligible AZs, Pod spread skew stays at most 1.
  override:
    statefulSet:
      spec:
        template:
          spec:
            topologySpreadConstraints:
              - maxSkew: 1
                minDomains: 3
                topologyKey: topology.kubernetes.io/zone
                whenUnsatisfiable: DoNotSchedule
                labelSelector:
                  matchLabels:
                    app.kubernetes.io/name: orders-rmq
```

**This is an architectural sample for review, not a file to apply blindly.** `spec.override.statefulSet` is an advanced operator feature; mis-structuring it or overwriting operator-managed fields can break the cluster. Check your installed CRD/operator, actual Pod labels, and rendered StatefulSet. Never hardcode `nodeName` on Pods, as that defeats scheduler and volume-binding checks.

### Why Use Both Host Anti-Affinity and Zone Topology Spread?

| Rule | Goal | When Capacity Is Missing |
|---|---|---|
| Required pod anti-affinity on `kubernetes.io/hostname` | Never place two RabbitMQ Pods on one host | Pod stays `Pending` |
| Topology spread on `topology.kubernetes.io/zone`, `maxSkew: 1` | Distribute evenly across AZs | Scheduler keeps Pod `Pending` with `DoNotSchedule` |
| `minDomains: 3` | Require **three eligible domains** to maintain intended spread | If only two AZs are eligible, new Pod stays `Pending` |
| Resource requests | Ensure Kubernetes picks nodes with enough reserved capacity | Pod stays `Pending` if cluster lacks CPU/RAM |
| CSI PV topology | Bind data volumes inside matching AZs | Pod/PVC stays `Pending` or attach fails on zone mismatch |

**Important trade-off:** Hard constraints intentionally **hold Pods in `Pending`** rather than cramming all replicas into one AZ and faking HA. During an AZ outage while running, keeping 2/3 members alive and **refusing to spin up the third node where no matching PV belongs** can be safer. Decide explicitly when safety wins versus when to run lost-member recovery.

### How to Verify Selectors Match

```bash
kubectl -n messaging get pods --show-labels
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulsets -o wide

# Inspect topology constraints and podManagementPolicy
# on the live operator-managed StatefulSet:
kubectl -n messaging get statefulset orders-rmq-server -o yaml
```

StatefulSet names commonly follow `orders-rmq-server`, yet **check the live resource** rather than assuming every operator version names it identically. Label selector `app.kubernetes.io/name: orders-rmq` must **match the RabbitMQ Pod labels**: if wrong, anti-affinity/spread silently do nothing.

## 8. StorageClass: Matching PV Provisioning to Pod Topology

Kubernetes separates three objects:

- **StorageClass:** provisioner/policy, performance tier, encryption, topology binding, reclaim policy.
- **PVC:** storage claim with requested size and access mode (normally one per StatefulSet ordinal).
- **PV:** real volume provisioned by CSI and bound to the PVC with node/zone affinity.

```mermaid
flowchart LR
    POD["StatefulSet Pod server-1\nscheduled in AZ-b"] --> CLAIM["PVC data-server-1\nrequest 100Gi"]
    SC["StorageClass zonal SSD\nWaitForFirstConsumer"] --> CLAIM
    CLAIM --> PV["Bound PV\nzone AZ-b"]
    PV --> CSI["Cloud CSI / disk in AZ-b"]
```

### What Does `WaitForFirstConsumer` Do?

With `volumeBindingMode: Immediate`, the provisioner may create a zonal disk **before the scheduler picks** which AZ the Pod will run in; the PVC/PV ends up pinned to AZ-a while anti-affinity/spread demands AZ-b → **Pod cannot schedule**.

With `WaitForFirstConsumer`, Kubernetes delays volume binding/provisioning until the first Pod using that PVC is scheduled under all constraints. CSI then provisions the volume in the **exact AZ where the Pod runs**. This prevents **initial Pod vs. PV topology conflicts**, though volumes remain AZ-bound afterward.

Example **specifically for AWS EBS CSI**, valid only where that CSI driver and cloud IAM policies exist:

```yaml
# AWS EBS infrastructure demo, not portable across clouds.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: rabbitmq-zonal-ssd
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
reclaimPolicy: Retain
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

On GKE/Azure/on-prem, substitute your matching provisioner and parameters; **never copy `ebs.csi.aws.com` onto non-AWS clusters**. `reclaimPolicy: Retain` keeps PVs from auto-deleting when claims are deleted, yet creates **manual cleanup work and ongoing cloud bills**; choose Retain/Delete per organizational data policy. It governs **PV retention after claim release**, not backups.

### CLI Inspection

```bash
kubectl get storageclass
kubectl get storageclass rabbitmq-zonal-ssd -o yaml
kubectl -n messaging get pvc -o wide
kubectl get pv -o wide
kubectl -n messaging describe pvc <pvc-name>
kubectl get pv <pv-name> -o yaml
```

When a PVC is `Pending`, inspect **Events** and `StorageClass.volumeBindingMode` before intervening. Under `WaitForFirstConsumer`, a PVC staying `Pending` while the Pod awaits scheduling **is normal**, not necessarily a CSI failure. If the Pod cannot schedule due to missing AZs/CPU/anti-affinity, the PVC waits too.

## 9. Access Modes: RWO, RWOP, RWX, and `Multi-Attach` Limits

| Access Mode | Kubernetes Meaning | Suitable for RabbitMQ Data Path? |
|---|---|---|
| `ReadWriteOnce (RWO)` | Volume can be mounted read-write by **one node at a time** | Common for a single broker data disk/PVC |
| `ReadWriteOncePod (RWOP)` | With CSI support, only **one Pod** can mount the volume | Stricter ownership; verify driver support |
| `ReadWriteMany (RWX)` | Multiple nodes can mount read-write | **Never** share one data directory across multiple RabbitMQ nodes |
| `ReadOnlyMany (ROX)` | Multiple nodes mount read-only | Unsuitable for writable broker data paths |

**RWO does not mean "single Pod"**: by definition, multiple Pods scheduled on the **same node** can mount the same RWO volume. Every RabbitMQ node still needs its own PVC/data directory. RWOP is stricter when Kubernetes/CSI supports it.

### `Multi-Attach` and Volume Fencing

Scenario:

1. Pod `server-0` runs on host A with a cloud disk attached to A.
2. Host A loses contact with the control plane while the RabbitMQ process **may still be running**.
3. The scheduler tries starting replacement Pod `server-0` on host B, yet the disk remains attached to A.
4. CSI returns **`Multi-Attach`** or waits for detach/fencing.

This is a **safety mechanism** preventing split-brain dual writes to one volume, not a cue to force-detach recklessly. If host A is not fenced yet, forcing reattach to B risks **two writers corrupting data**. Verify the old host stopped writing and follow CSI/cloud fencing and platform runbooks.

### Local PVs vs. Zonal Cloud Block PVs

- **Zonal cloud block PVs:** can usually reattach across **hosts in the same AZ** after safe detach/fencing, never freely across AZs.
- **Local PVs:** physically tied to one host; if that host dies, the Pod cannot mount that PV elsewhere.
- **Network/RWX filesystems:** have distinct availability models, yet fsync/latency/locking must be tested thoroughly; never substitute a shared RWX folder for quorum queues.
- **ephemeral/`emptyDir`:** fine for disposable CI/demos, **never** default for persistent production RabbitMQ.

## 10. Capacity, IOPS, and Disk Latency Matter More Than Just "100Gi"

A `100Gi` PVC specifies capacity only; it guarantees zero throughput, IOPS, or p99 fsync latency. Quorum queues/streams rely heavily on write-ahead logs and replication, making them sensitive to disk/network tail latency. A broker can have **plenty of free disk** yet hit high p99 publisher confirm latency due to storage bottlenecks.

| Storage Metric | Operational Question | Consequence |
|---|---|---|
| PVC/PV capacity & free space | Room for backlog, WAL, logs, snapshots? | Disk alarm, publishers blocked |
| Disk IOPS & write throughput | Enough for persistent publishes + quorum writes? | Confirm latency/throughput |
| Fsync/p99 write latency | Do durable commits stall at peak? | Tail latency and Raft catch-up |
| Disk utilization % / iowait | Is storage saturated? | Slow node despite idle CPU |
| Queue bytes/Ready/Unacked, retention | How long do messages sit? | Data growth, memory/disk pressure |
| Online volume expansion | Can capacity grow safely online? | Must plan before nearing full |
| Encryption/backups/snapshots | Is data protected and restorable? | Data protection, DR compliance |

### Rough Capacity Estimate

For a queue holding \(M\) messages of average body \(B\) bytes, overhead/index factor \(K\), and \(R\) replicas, **cluster-wide raw storage across member data copies** is roughly:

\[
D_\text{cluster,raw} \approx M \times B \times K \times R
\]

For example, a 10 million message backlog × 2 KiB × factor 1.5 × 3 replicas ≈ **85.8 GiB total raw/overhead data**. That is **not the exact PVC size to request**: also add WAL/segment management, Erlang DB, files, snapshots, retention/DLX, fragmentation, free-space watermark, and burst headroom. Size each PVC from the **actual queue replica members hosted on that node**, never blindly dividing cluster totals by three when data or leaders skew.

**Never treat `reclaimPolicy: Retain` as "data cannot be lost."** It preserves the disk after claim release; it creates no point-in-time backups and does not stop corruption, app-deleted queues, AZ disasters, or cloud-account errors.

## 11. PVC Lifecycle: Deleting a Pod Does Not Delete Data

For StatefulSets:

1. Kubernetes provisions **one PVC per ordinal** via volume claim templates or operator resources.
2. Restarted/recreated Pods normally **reuse their old PVC**, rebinding to the existing PV if healthy.
3. On **StatefulSet scale-down or deletion**, PVCs normally persist by default to avoid accidental data loss; `persistentVolumeClaimRetentionPolicy` can alter this if configured.
4. Deleting a **PVC** marks the PV `Released` and may delete the underlying disk if `reclaimPolicy` is `Delete`.
5. Creating a blank PVC/PV with the same name **does not restore old RabbitMQ data**.

| Operation | What Usually Happens | Risks to Check |
|---|---|---|
| Restart container in same Pod | Node keeps using mounted filesystem | Crash recovery, WAL replay |
| Delete Pod via API, StatefulSet recreates | Same ordinal and PVC usually reused | Quorum, detach/attach, identity |
| Kubernetes worker dies | Scheduler may place Pod on eligible host | PV topology / Multi-Attach / node fencing |
| Scale StatefulSet/`RabbitmqCluster` | Alters cluster membership & PVC lifecycle | Queue quorum, unsupported downscales |
| Delete StatefulSet | PVCs **may remain** | Never assume PVCs auto-delete or stay safe forever |
| Delete PVC | PV follows reclaim policy | **Irrecoverable data loss possible** |
| Change StorageClass on bound PVC | Cannot mutate directly in place | Requires migration/volume clone/restore |
| Restore from backup/snapshot | Recreates data at one point in time | Consistency, quorum membership, RPO/RTO |

**The RabbitMQ Cluster Operator imposes version-specific scale-down limits.** Current operator docs warn against arbitrarily shrinking `spec.replicas` (some versions support scaling to zero and back). Never run `kubectl scale statefulset --replicas=1` to save costs on a three-node production cluster: the operator reconciles it back while breaking queue majority/metadata.

### A PVC Can Become "Orphaned" After a Disaster

When a Pod/Node is lost while its PV remains intact, the volume retains RabbitMQ node-identity state. Never attach an old PV to a Pod with a **different Erlang node name** or copy data across Pods. That touches **cluster member identity and Raft logs**, requiring your RabbitMQ version's restore/member-replacement runbook.

### Never Set `emptyDir` for Persistent Workloads

The RabbitMQ Operator supports ephemeral storage via `spec.persistence.storage: 0` for CI/demos where data is disposable. In production needing persistent queues, **never set `0` "to schedule Pods faster."** Recreating the Pod creates a blank `emptyDir`, erasing durability guarantees even though Service/Pod names stay unchanged.

## 12. Pod Placement Is Not Queue Replica Placement

There are **two independent placement layers**:

- **Kubernetes Pod placement:** which AZ/host runs each RabbitMQ broker process.
- **RabbitMQ queue member placement:** which broker nodes hold replicas of a specific quorum queue/stream.

```mermaid
flowchart LR
  subgraph A["AZ-a"]
    P0["server-0"]
  end
  subgraph B["AZ-b"]
    P1["server-1"]
  end
  subgraph C["AZ-c"]
    P2["server-2"]
  end
  Q1["quorum queue A\n3 members"] --> P0
  Q1 --> P1
  Q1 --> P2
  Q2["quorum queue B\n1 member only"] --> P0
  Q3["quorum queue C\n3 members in 6-node cluster"] -.-> P0
  Q3 -.-> P1
  Q3 -.-> P2
```

Queue B having only one member illustrates a risky config proving **Pod spread does not change queue group size**. Queue C reminds us that in clusters larger than three nodes, a group size of 3 can land on varying nodes; cluster-level Pod spread alone does not prove **each queue** spans all three AZs. On a three-node cluster with a properly declared **three-member** quorum queue, one member lands on each node; if the three Pods sit in three AZs, that queue can tolerate losing one AZ.

### Inspecting Queue Membership

```bash
# Run inside a healthy RabbitMQ Pod in the right namespace.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status

kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status -p / orders.created.q

kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Map RabbitMQ node names to Kubernetes Pod → host → AZ:

```bash
kubectl -n messaging get pods -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n messaging get pvc -o wide
```

**Never assert quorum spread from a Kubernetes screenshot alone.** Inspect queue member lists and leader locations directly. RabbitMQ **4.4+** adds **AZ-aware member placement** using node tags and `member-placement-tag` policies; when used, tag RabbitMQ nodes accurately and verify version behavior and live placement. Older versions **are unaware of Kubernetes AZ labels** when choosing quorum queue members.

### Clusters Larger Than Three Nodes

Take a 6-Pod cluster: 2 Pods/AZ, with a 3-member quorum queue. RabbitMQ could place all 3 members across only **two AZs**, so losing the AZ hosting two members breaks majority. Surviving any single-AZ failure requires placing each member in a distinct AZ or equivalent topology—**not just "having 6 nodes across 3 AZs."**

## 13. PodDisruptionBudget: Limiting Voluntary Disruptions

**PodDisruptionBudget (PDB)** caps how many Pods can be stopped simultaneously by **voluntary evictions** such as node drains. For three RabbitMQ Pods, `maxUnavailable: 1`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-rmq-pdb
  namespace: messaging
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-rmq
```

This PDB applies only if the Pod label selector matches. Verify:

```bash
kubectl -n messaging get pdb
kubectl -n messaging describe pdb orders-rmq-pdb
kubectl -n messaging get pods --show-labels
```

| Scenario | What PDB Does | What PDB Cannot Do |
|---|---|---|
| Admin drains a Kubernetes node | Can delay evictions exceeding one Pod | Cannot ensure queue majority if member placement was wrong |
| Eviction-API rolling maintenance | Preserves unavailable budget | Cannot prevent publisher confirm latency changes |
| Host crashes unexpectedly | Cannot block the crash | **Does not protect against involuntary failures** |
| Admin force-deletes a Pod | May not block direct/force delete | Does not replace `preStop`/quorum checks |
| One Pod is already unavailable | Blocks additional voluntary evictions | Cannot heal broken PVCs/zones/queues |

**Never confuse PDB with a RabbitMQ quorum gate.** PDB counts healthy/ready Pods matching a selector; quorum is **per-queue member and Raft metadata** majority. If a queue only has two members and one died, `maxUnavailable=1` cannot "save" that queue.

### Quorum-Critical `preStop`

The RabbitMQ Cluster Operator provides `preStop`/quorum checks to help prevent stopping a Pod if a queue/stream would lose majority. Supporting Operator versions also expose `status.quorumStatus`:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml

kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Common statuses:

- `ok`: no node detected as quorum-critical in the current snapshot.
- `quorum-critical: <pod-name>`: named Pod **must not be stopped**.
- `ok (N unavailable)`: some nodes were unreachable; investigate before maintenance.
- `unavailable`: quorum state unknown/all nodes unreachable.

**These values are not a blank check to restart Pods freely.** `quorumStatus` is a snapshot; stop one Pod at a time, wait for nodes/replicas to catch up, and recheck between steps. Never slash `terminationGracePeriodSeconds` arbitrarily because `preStop` needs time to wait for safe conditions; the operator sets a long default to protect quorum-critical queues.

## 14. RabbitMQ 4.3+ and Kubernetes Pod Startup Deadlocks

RabbitMQ **4.3+** uses **Khepri**, a Raft-based metadata store. When an **entire cluster** stops or restarts, the metadata Raft group needs a **majority of nodes online** to elect a leader and finish booting.

In Kubernetes, StatefulSets default to `podManagementPolicy: OrderedReady`: the controller creates Pod 0, **waits for Pod 0 `Ready`**, then creates Pod 1 and Pod 2. If Pod 0's readiness probe **waits on metadata Raft majority** (needing Pods 1 and 2), a deadlock occurs:

```mermaid
sequenceDiagram
    participant S as StatefulSet OrderedReady
    participant A as RabbitMQ Pod 0
    participant K as Khepri Raft
    participant BC as Pod 1 + Pod 2
    S->>A: Start Pod 0
    A->>K: Await majority
    K-->>A: Need more members
    S->>A: Wait for Ready=true
    Note over BC: Not created due to OrderedReady gate
    Note over S,BC: Startup deadlock
```

RabbitMQ docs **recommend `Parallel` pod management policy** on Kubernetes so StatefulSet **does not wait for earlier ordinals to become `Ready`** before creating peer Pods. Crucially, `Parallel` **does not remove the quorum requirement**; it simply lets RabbitMQ Pods start independently so Khepri can reach majority.

### Inspecting Policy on the Rendered StatefulSet

```bash
kubectl -n messaging get statefulset orders-rmq-server \
  -o jsonpath='{.spec.podManagementPolicy}{"\n"}'
```

If it reads `OrderedReady` in a Khepri deployment, **never hand-edit the Operator-managed StatefulSet**. Check your Operator version, generated manifests, and supported overrides, then apply via the `RabbitmqCluster` CR per runbook. Note `podManagementPolicy` on a StatefulSet can be immutable/require recreating the StatefulSet controller object on some Kubernetes versions; **never delete the StatefulSet/PVCs** to change policies without an ownership and data-safety plan.

### Startup, Readiness, and Liveness Have Three Different Goals

| Probe | Question | What Misconfiguration Causes |
|---|---|---|
| **Startup** | Has RabbitMQ had enough time to start/recover WAL? | Restart loops during slow queue catch-up |
| **Readiness** | Should this node accept client traffic right now? | Blocking `Ready` while waiting on peers/metadata |
| **Liveness** | Is the process broken enough to need restarting? | Temporary quorum loss triggers a restart storm, breaking more majority |

Never make liveness verify **every queue has a leader and zero disk alarms**: a brief peer/AZ loss causes probes to fail and restarts surviving nodes, widening the outage. Use a generous startup probe, client-oriented readiness, and separate quorum health metrics/alerts for operational decisions.

## 15. Safe Rolling Updates and Node Drains

Basic maintenance workflow:

1. Confirm cluster has the expected running node count and zero severe resource alarms.
2. Check queue/stream quorum status and metadata health; confirm no **quorum-critical node** is slated to stop.
3. Check PDB; ensure at most **one Pod** is disrupted at a time.
4. Confirm PVC/PV zone/CSI attachability for that Pod ordinal.
5. Perform upgrades/rolling restarts **via the Operator** (or approved lifecycle workflow).
6. Wait for Pod recovery, RabbitMQ cluster rejoin, quorum member catch-up, and publisher confirm/consumer ACK recovery.
7. Proceed to the next Pod only after confirming queue availability/majority for critical queues.
8. Keep a version/schema/feature-flag-compatible rollback plan; never assume "reverting the image tag" always works.

### Never Force-Restart All Three Pods Simultaneously

Kubernetes rolling upgrades operate on the **StatefulSet**, while RabbitMQ data safety operates on **queue/stream Raft groups**. Leader switches create brief pauses; publishers need confirms/outbox, consumers need ACK after DB commit, and clients need endpoint reconnection.

**Never run `kubectl delete pods --all --force --grace-period=0` as a "fast reboot."** Force deletion bypasses guardrails and graceful shutdown; with attached PersistentVolumes, unfenced old processes risk split access and corruption. Reserve force deletion for approved emergency procedures after assessing data loss and confirming the old process stopped.

### Pod Drain and PDB

Read-only inspection first:

```bash
kubectl -n messaging get pods -o wide
kubectl -n messaging describe pdb orders-rmq-pdb
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get pvc -o wide
```

Before running `kubectl drain <kubernetes-node>`, know **which RabbitMQ Pods sit on that host**. If faulty affinity placed 2/3 RabbitMQ nodes on one host, draining it would destroy majority, and the PDB blocks eviction—that is a **protective signal**, not a Kubernetes bug to bypass.

## 16. Application Availability: Live RabbitMQ Pods Are Not Enough

RabbitMQ clients connect via DNS/Services/LBs. Moving a RabbitMQ Pod from Node A to Node B can change its IP even when Pod name and PVC stay the same; **existing TCP connections break**. Java/Spring AMQP producers and consumers must detect failures and reconnect to surviving nodes.

```mermaid
flowchart LR
    PUB["Order Service\nSpring RabbitTemplate"] --> SVC["RabbitMQ AMQP Service\nReady endpoints"]
    CON["Email Service\nSpring @RabbitListener"] --> SVC
    SVC --> P0["orders-rmq-server-0\nAZ-a"]
    SVC --> P1["orders-rmq-server-1\nAZ-b"]
    SVC --> P2["orders-rmq-server-2\nAZ-c"]
    P0 -.-> Q["orders.created.q\nRaft leader/members"]
    P1 -.-> Q
    P2 -.-> Q
```

A Kubernetes **Service** distributes connections across ready endpoints. It **does not** replicate messages, keep queue leaders online, or replay unconfirmed publishes.

| Component | When AZ-a Is Lost | What Must Happen |
|---|---|---|
| AMQP connection to Pod 0 | Socket breaks | Reconnect via ready Pod 1/2 |
| Unconfirmed publisher message | Outcome **`UNKNOWN`** | Retry via outbox/`eventId`, dedup downstream |
| 3-member quorum queue across 3 AZs | 2/3 left can elect new leader | Watch election/ACK/confirm latency |
| Unacked consumer delivery | May redeliver | Idempotent handler, ACK after business commit |
| Retry/DLQ queues | Depend on **their own** queue types/members | Protect more than just the main queue |
| Non-replicated classic queue | Data trapped on lost node | Unavailable until node/data returns |
| Prometheus targets | One target down | Alert per node and quorum; never scrape one VIP |

### Spring Boot / Java Connection Recovery

With Java Client, supply a list of **addresses belonging to the same RabbitMQ cluster** or a health-checked RabbitMQ Service endpoint. Never mix endpoints from two independent clusters in one connection list as though they shared queues.

```yaml
# Spring Boot 3.5, illustrating internal AMQP Services.
spring:
  rabbitmq:
    host: orders-rmq.messaging.svc.cluster.local
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

This example uses **plaintext AMQP** on an internal lab network. Production requires AMQPS/certificate verification, Kubernetes Secrets/secret stores, and proper Service DNS; never commit credentials. `publisher-returns=true` + `mandatory=true` catch unroutable publishes, **not** proof of consumer processing.

**Note:** Java Client automatic recovery does not replay every "in-flight" publish lost on disconnect. Without confirms, applications must keep a durable outbox and retry idempotently instead of expecting StatefulSet Pod restarts to save them.

## 17. Kubernetes Resource Requests/Limits and RabbitMQ Memory Alarms

From the section 7 operator manifest:

```yaml
resources:
  requests:
    cpu: "2000m"
    memory: 4Gi
  limits:
    cpu: "4000m"
    memory: 4Gi
```

**Memory requests/limits** must match workload, node capacity, Erlang VM/RabbitMQ buffers, and burst OOM margins. RabbitMQ uses a **memory high-watermark** to block publishing connections on pressure; Kubernetes enforces **cgroup/container OOM kills** when memory exceeds the limit. They relate yet **are not identical**.

### Why Too-Small RAM Causes Outages

1. Pod has a 512 MiB limit, while real workload needs 1.5 GiB.
2. Erlang VM/connection buffers/queue processes spike at peak.
3. Broker raises a memory alarm; publishers get blocked.
4. Process crosses the cgroup memory limit; kubelet/kernel `OOMKill`s it.
5. Pod restarts, producers reconnect, queue leaders fail over.
6. If multiple nodes starve or restart together, queue majority can be lost.

Never "fix" this by **setting a tiny memory watermark** or **infinite limits** without monitoring. Measure resident memory, memory breakdown, GC, connection/channel counts, queue bytes, Pod OOM events, and memory headroom.

### CPU Requests/Limits

CPU requests drive scheduling; CPU limits can cause **throttling** under peak load. A single hot quorum queue leader can saturate one queue's execution path even while overall node CPU looks idle, so CPU/RabbitMQ tuning must pair with **queue counts/leader placement** and workload profiling. Never bump CPU limits alone when the bottleneck is disk fsync or downstream DBs.

## 18. Backup/Restore: PV Persistence and Queue Replication Are Not Enough

Separate three layers of protection:

| Mechanism | Protects Against | Does Not Protect Against |
|---|---|---|
| **PersistentVolume** | Normal Pod/container restarts | Corruption/accidental deletes/PV loss/AZ disasters |
| **3-member quorum queue** | Losing one replica/node while majority holds | Losing whole cluster, valid message deletion, losing ≥2 members |
| **Backup/DR** | Recovery from an independent point-in-time copy if tested | Zero RPO=0 if backups are async without replay |

### Definitions Backup vs. Message Backup

RabbitMQ **definitions** cover vhosts, users/permissions, exchanges, queues, bindings, policies, and runtime parameters. JSON export/import rebuilds topology, yet **definitions hold zero message bodies or consumer ACK state**.

```bash
# Export definitions to a temporary file inside a running Pod.
# May contain password hashes: treat as a secret.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl export_definitions /tmp/rabbitmq-definitions.json
```

**Warning:** that command writes **only inside the Pod**, not to durable off-cluster backup storage. Definitions exports can hold password hashes and sensitive configuration; ship the file to encrypted, access-controlled backup storage per policy and delete temporary copies cleanly. Never commit raw exports to Git or print them in logs.

### Snapshotting/Copying the Message Store

RabbitMQ documentation **advises against copying a live message store under active writes** via commands like `cp -r /var/lib/rabbitmq`. Snapshots of three PVCs taken at **different timestamps** capture skewed Raft logs/metadata, failing to guarantee consistent cluster restoration. A full data backup workflow must:

1. Define **RPO/RTO**, queue types, and message retention.
2. Select a backup mechanism matching your RabbitMQ version/topology and supported by vendor/operator.
3. Coordinate pausing/quiescing writes and establish a **consistency point** for disk-level backups.
4. Preserve **node identities** and member data directories on restore.
5. Restore into an **isolated environment** and verify boot, queue data, confirms, and consumer replay.
6. Replay post-backup events from an application outbox/event store if needed.

**Never attach an old snapshot of member A to a live cluster A without an approved recovery procedure**: stale log/data state may clash with the active majority. Never assume independent Kubernetes VolumeSnapshots of individual PVCs form a cluster-consistent RabbitMQ backup by default.

### Multi-Region DR

A RabbitMQ cluster spans **three AZs within one LAN-like region** for intra-region availability. Surviving a **full region outage** normally means running **two independent RabbitMQ clusters** in two regions linked via **Federation/Shovel/application relays** per explicit semantics. Cross-cluster replication is asynchronous unless engineered otherwise; measure **RPO, RTO, duplicates/replay** instead of promising "zero data loss because we have 6 Pods."

## 19. Losing a PV/PVC: Reschedule vs. Replica Replacement

If one RabbitMQ PV is lost in a three-node cluster while two quorum members still run:

- First protect the **surviving majority**: never restart the two healthy Pods "to clean things up."
- Check RabbitMQ node identity/PV health/CSI errors: it may just be an attach timeout rather than lost data.
- If the PV is truly unrecoverable, run **member replacement**: remove the lost node per RabbitMQ/Operator runbook, add a fresh member, and resync quorum queues/streams from the surviving majority.
- **A new node with an empty volume does not automatically receive old data.** It must join the cluster, receive definitions, and have queue/stream membership added/caught up per version mechanisms (including Continuous Membership Reconciliation/CMR where applicable).
- If a queue had only **one replica** on the lost PV, no peer exists to resync; restore from backup or handle accepted data loss per incident runbook.

### Why Never Delete a PVC Just "to Get the Pod Running"?

```text
Symptom: Pod server-2 Pending due to PVC attach error.

Wrong:
  kubectl delete pvc data-orders-rmq-server-2
  # Risks wiping PV/backend disk per reclaimPolicy;
  # creates a blank volume, breaking node data identity/queue membership.

Right approach:
  1. Describe Pod/PVC/PV/StorageClass
  2. Check CSI attach/detach, zone mismatch, node fencing
  3. Check RabbitMQ quorumStatus/member placement
  4. Classify attach delay vs. disk failure vs. member replacement
  5. Execute recovery runbook with rollback and audit
```

### When Quorum Is Already Lost

If two of three members in a quorum queue become unavailable, the queue loses majority. Never "force quorum" or wipe data directories hastily to restore availability at all costs; aggressive recovery can **discard uncommitted/unreplicated data**, corrupt order processing, or cause post-replay duplicates. Analyze every member/backup first and follow disaster recovery with explicit data-loss sign-off.

## 20. Observability Across Both Kubernetes and RabbitMQ

| Source | Metrics / Clues | What It Reveals |
|---|---|---|
| Kubernetes Pod | Ready, restarts, `OOMKilled`, `Pending`, node placement | Pod lifecycle/resource pressure |
| Kubernetes Node | Ready, CPU/memory/disk pressure, zone labels | Host/AZ scheduling issues |
| PVC/PV/CSI | Bound/Pending, events, mount/attach latency, volume errors | Storage ownership/topology faults |
| StatefulSet | Ready replicas, pod management policy, update strategy | Rolling startup/ordered gates |
| `RabbitmqCluster` CR | Conditions, `quorumStatus` (if operator supports) | Cluster reconciliation/quorum-critical risks |
| RabbitMQ node | Resource alarms, memory/disk, connections/channels | Blocked publishers, resource exhaustion |
| Quorum queue/stream | Leader, member count, majority, replication lag | Whether a specific queue is available |
| AMQP publisher | Confirms/NACKs/returns, reconnects, outbox age | Unknown vs. accepted publish outcomes |
| AMQP consumer | Unacked, redeliveries, ACKs, DLQ, business duration | Business progress and duplicate retries |

### Useful Read-Only Commands

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulset,pods,pvc,pdb -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get sc
kubectl get pv

# Inspect broker from a healthy running Pod:
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status -p / orders.created.q
```

In Kubernetes, if `orders-rmq-server-0` is down, exec into **another healthy RabbitMQ Pod** to check cluster status—never `kubectl exec` into a `Pending` Pod and blame the RabbitMQ CLI.

### Never Use a Single Service VIP as the Sole Prometheus Target

RabbitMQ's Prometheus plugin exposes `/metrics` per node. Pointing Prometheus at a randomly load-balanced Service hits shifting nodes on each scrape, scrambling node-local metrics. Scrape **each RabbitMQ Pod** via target discovery/ServiceMonitor labeled by cluster/node/AZ, and pair with Kubernetes/CSI exporters for PV and zone health.

### Recommended Alerts

- RabbitMQ Pods in the same cluster bunch into one AZ or topology skew widens.
- PVC unbound, volume attach errors, or free disk near `disk_free_limit`.
- Node OOM/restart loops, memory alarms, or blocked publishing connections.
- Quorum queue lost majority/leader, or `quorumStatus` flags a critical node.
- An AZ fails and the **remaining majority** shows strain.
- Missing Prometheus targets/telemetry gaps (never treat missing metrics as 0).
- Client reconnect storms, publisher confirm timeouts, rising unacked/redelivery/DLQ.
- Oldest backlog age exceeds SLO after failover or node recovery.

## 21. Security for Stateful RabbitMQ on Kubernetes

Stateful deployments go beyond schedulers and PVCs. A recreated Pod with the right disk attached still **cannot join the cluster** without matching Secrets, certificates, Erlang cookie, and peer discovery permissions.

| Area | Secure Design | Failure Symptoms |
|---|---|---|
| Erlang cookie | Shared secret **across nodes in one cluster**, strict RBAC | Nodes fail auth/rejoin |
| RabbitMQ identity | Stable hostname/DNS per Operator and PVC ordinal | Node name shifts, misses old data |
| Kubernetes RBAC | ServiceAccount with proper discovery/operator rights | 403 from Kubernetes API |
| AMQP user/vhost | Scoped `configure/write/read` permissions | 403 `ACCESS_REFUSED` |
| TLS | AMQPS, cert hostname/CA validation, rotation | TLS handshake failure |
| NetworkPolicy | Permits AMQP, DNS, inter-node, Prometheus/Operator | Pods `Running` yet cluster partitioned |
| Secret/PV | Encrypted at rest, restricted reads, rotation, backups | Leaked cookies/private keys/message data |
| Security Context | UID/GID authorized to read/write PVC | Permission denied on data directory |

RabbitMQ commonly uses 5672 (AMQP), 5671 (AMQPS), 15672 (Management), 15692 (Prometheus), and Erlang distribution/peer-discovery ports like 4369/25672 depending on config. **Never expose inter-node/management/metrics ports publicly.** Never apply a deny-all NetworkPolicy forgetting DNS/peer discovery—Pods look `Running` while RabbitMQ loses majority.

## 22. Preflight Checklist and Post-Deployment Verification

### 22.1. Before Applying

```bash
# Non-mutating checks.
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get crd rabbitmqclusters.rabbitmq.com
kubectl get storageclass rabbitmq-zonal-ssd -o yaml
kubectl get namespace messaging
kubectl -n messaging get resourcequota,limitrange
```

Verify:

1. **Three real AZs have workers**, accurate zone labels, and capacity for resource requests.
2. Correct CSI StorageClass with `WaitForFirstConsumer` and sound encryption/performance/reclaimPolicy.
3. RabbitMQ Operator/CRD/broker versions support all manifest fields.
4. Pod labels match affinity, topology spread, and PDB selectors.
5. TLS/Secrets/ServiceAccount/NetworkPolicy/monitoring/backups ready.
6. Pod restarts/zone outages preserve **queue member majority**.

### 22.2. Server-Side Dry-Run

After saving manifests in your **deployment environment**:

```bash
kubectl apply --dry-run=server -f rabbitmqcluster.yaml
kubectl apply --dry-run=server -f rabbitmq-pdb.yaml

# Apply only after peer review and approval:
# kubectl apply -f rabbitmqcluster.yaml
# kubectl apply -f rabbitmq-pdb.yaml
```

Dry-run validates schemas/admission only; **it does not prove** PVs can attach, three AZs have capacity, queues have majority, or the broker runs.

### 22.3. Live Readback After Reconciliation

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulset,pods,pvc,pdb -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n messaging get pods --show-labels -o wide
kubectl -n messaging get statefulset orders-rmq-server -o yaml

# Only once Pods run and RabbitMQ is responsive:
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
```

Provision exchanges/queues/bindings separately via Messaging Topology Operator/definitions/provisioning; `RabbitmqCluster` does not auto-create business queues. Run `quorum_status` only after the queue exists.

### 22.4. Acceptance Evidence Table

| Evidence | Expected |
|---|---|
| StatefulSet replicas Ready | 3/3 with no restart loops |
| Pod placement | One RabbitMQ Pod per AZ, distinct Kubernetes hosts |
| PVC/PV | Three `Bound` claims, volumes in matching zones/node affinity |
| RabbitMQ `cluster_status` | All three running members, healthy metadata |
| Queue `quorum_status` | Critical queue has 3 members across three AZs |
| PDB | Matching selector, proper disruption budget |
| Pod management | `Parallel` where needed to avoid Khepri bootstrap deadlock |
| Metrics/alarms | Zero memory/disk alarms; every Pod scraped |
| Publish/consume | Confirms, returns, consumer ACKs, and idempotency meet SLO |
| Recovery | Backup/restore tested with measured RPO/RTO |

## 23. Safe Hands-On Practice: Pod/PV/Zone Placement and Failover

**Use only Kubernetes test clusters and dummy data.** Never simulate AZ outages or break PVs in production.

### Lab A — Stable Pod Identity and PVCs

1. Deploy 3 RabbitMQ Pods with dedicated PVCs and verify Ready.
2. Record mapping ordinal → PVC UID → PV UID → host → AZ, e.g.:

   ```text
   server-0 -> data-server-0 -> pv-a -> worker-a -> AZ-a
   server-1 -> data-server-1 -> pv-b -> worker-b -> AZ-b
   server-2 -> data-server-2 -> pv-c -> worker-c -> AZ-c
   ```

3. On a disposable cluster, only when no member is quorum-critical, recreate **one** Pod via Operator-safe steps without force-delete.
4. Confirm the replacement Pod preserves ordinal/PVC/PV, rejoins the cluster, and catches up queue members.
5. Check publisher confirms and consumer redelivery; verify `eventId`-based deduplication.

### Lab B — Topology Spread Blocks Bad Placement

1. In a lab with only two eligible AZs, set `minDomains:3`, `maxSkew:1`, `DoNotSchedule`.
2. Inspect `kubectl describe pod` to observe `Pending` due to topology/resources, and `describe pvc` under `WaitForFirstConsumer`.
3. Add capacity in the third zone and watch the PVC provision in that exact AZ.
4. Never strip hard production constraints just to turn Pods `Ready` at the cost of HA.

### Lab C — Single-Pod Failure Drill

1. Create a three-member quorum queue spread across three nodes/AZs with **synthetic** payloads.
2. Check `quorum_status`, PDB, and operator `quorumStatus`, confirming all three members healthy.
3. Run a **controlled** eviction/restart per platform test runbook without force-delete.
4. Measure leader election pause, publish confirms/unknowns, redeliveries, and queue backlog.
5. Wait for Pod/volume reattach, node rejoin, and replica catch-up before starting any next test.

### Lab D — Single-AZ Outage Simulation

1. On a dedicated DR lab only, simulate AZ-a becoming unavailable.
2. Verify AZ-b/c retain **2/3 queue members and metadata majority**.
3. Check Service endpoints, app reconnects, and producer outbox/consumer idempotency.
4. Confirm the Pod with a zonal PV in AZ-a **does not necessarily reschedule** into AZ-b.
5. Restore AZ-a; measure catch-up, RPO/RTO, oldest event age, and business correctness.

If queue members were placed **2 in AZ-a, 1 in AZ-b**, the queue **loses majority** when AZ-a goes down even if a Kubernetes Pod sits in AZ-c. Always inspect **replica placement**, not just Pod count.

### Lab E — Storage Attach Faults

Use only controlled fault injection on a test cluster. Observe `Multi-Attach`, PVC events, and CSI logs. Never force-detach a real volume while the old process could still write; verify fencing first and let CSI resolve per runbook.

## 24. Troubleshooting: Typical Deployment/State/Storage Failures

| Symptom | Check First | Verification Source | Resolution |
|---|---|---|---|
| Pod `Pending` | Lack of CPU/RAM, anti-affinity, too few AZs | Pod Events, node zone labels | Add capacity in required domain |
| PVC `Pending` | Wrong StorageClass/CSI error/`WaitForFirstConsumer` | `describe pvc`, SC | Fix topology/provisioner; never rush delete |
| `Multi-Attach` | Disk still attached to old host | CSI Events, node state | Fence/detach per runbook |
| `CrashLoopBackOff` | OOM, data dir permissions, cookie/identity | Pod describe, logs | Diagnose while preserving data |
| 3 Pods `Running`, only 2 RabbitMQ nodes | DNS, discovery, cookie, inter-node port | `cluster_status`, logs | Fix cluster networking/auth |
| Startup stuck at Pod 0 | `OrderedReady` waiting on Khepri-dependent Readiness | StatefulSet policy, probes | Switch to `Parallel` via Operator |
| PDB blocks drain | Another Pod unavailable/critical | PDB, `quorumStatus` | Restore quorum first |
| `preStop` waits indefinitely | Member is quorum-critical | Operator logs, `quorum_status` | Avoid force-delete |
| Pod cannot mount PV after AZ change | Fixed PV `nodeAffinity`/binding | PV/Pod Events | Match AZ or follow recovery runbook |
| Publish timeout with Ready Service | Queue lacks majority, disk/memory alarms | `quorum_status`, broker metrics | Fix resources/majority + app outbox |
| Messages vanished after recreate | `emptyDir`, swapped PV, TTL, overflow, purge | PVC/PV history, policies | Restore/replay, confirm cause |
| AZ outage drops whole cluster | Pods/members share failure domain | Pod zones + queue membership | Fix placement + DR |

```bash
kubectl -n messaging describe pod orders-rmq-server-1
kubectl -n messaging get pvc -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n messaging describe pdb orders-rmq-pdb
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
```

**Never equate `Pod Running` with queue health.** `Pod Running` means the container process is alive; `PVC Bound` means storage attached; RabbitMQ `cluster_status` confirms cluster membership; and `quorum_status` confirms majority for each specific queue.

## 25. Case Studies: Same Three RabbitMQ Pods, Different Outcomes

### Case A — Three Pods on One Host

A team creates `RabbitmqCluster.spec.replicas: 3` **without pod anti-affinity**, so Kubernetes schedules all three Pods onto `worker-01`. Each Pod gets its own PVC and the quorum queue gets three members across the three RabbitMQ nodes.

```text
worker-01, AZ-a
  rabbitmq-server-0 -> PVC-0
  rabbitmq-server-1 -> PVC-1
  rabbitmq-server-2 -> PVC-2

worker-02, AZ-b: empty
worker-03, AZ-c: empty
```

**Incident:** `worker-01` loses power. All **three RabbitMQ members** die together—zero majority remains. Having "3 replicas" in Kubernetes delivered zero HA. **Fix:** enforce hostname anti-affinity and AZ spread, verify placement after every rollout, and verify queue replicas afterward.

### Case B — Three Pods, Three AZs; Single-Replica Queue

Pods span three AZs, yet the app uses a **non-replicated classic queue** whose message store sits on the AZ-a node.

**Incident:** AZ-a goes down; Pods in AZ-b/c stay `Running` and cluster metadata stays healthy, yet that classic queue **has zero data copies in AZ-b/c to elect a replacement leader**. **Fix:** pick quorum queues/streams per durability/HA needs, ensure adequate member counts, and implement publisher confirms/recovery. Never infer data HA from cluster metadata replication.

### Case C — Three Pods, Three AZs; Three-Member Quorum Queue

Pods sit in AZ-a/b/c, and queue `orders.created.q` places its three members across all three nodes:

```text
AZ-a: RabbitMQ A — quorum leader
AZ-b: RabbitMQ B — follower
AZ-c: RabbitMQ C — follower
```

When AZ-a goes down, B/C form a **2/3 majority** and elect a new leader. However:

- Clients connected to A must reconnect to B/C.
- Unconfirmed publishes get **`UNKNOWN`** outcomes (even if stored) and need idempotent retries.
- Unacked consumer work may redeliver and needs inbox/deduplication.
- Zonal PVC-A cannot reattach into AZ-b/c; the system runs on **surviving members**.
- If an operator simultaneously drains B right now, the queue loses majority; PDB/quorum checks must block voluntary disruption.

**Lesson:** surviving an AZ outage does not mean **zero interruption, zero retries, or zero duplicates**. HA means **recovering and continuing with majority**, not end-to-end exactly-once.

### Case D — Three Pods in One AZ with "Regional" PersistentVolumes

Suppose the storage backend replicates block data across AZs, yet all three RabbitMQ Pods run inside one AZ. Even with multi-AZ storage replication, losing that AZ kills all three broker processes simultaneously; **no live Raft members remain online** to serve messages. Durable storage helps eventual recovery, **never replacing live broker replica distribution**. Availability requires **both compute placement and data replica/member placement**.

### Case E — Pod `Pending` While Operator Has Not Created the PV Yet

With StorageClass `WaitForFirstConsumer`, a PVC waits while the scheduler cannot find an eligible host/AZ matching strict spread/resource requests. If the PV hasn't provisioned immediately, that **may be working as designed**; never delete the claim or switch StorageClass to `Immediate` just to force `Bound` faster. Inspect `describe pod`, `describe pvc`, and zone/resource constraints first; the goal is **safe placement**, not maximizing `Bound` PVCs at any cost.

## 26. Short Production Runbook: When Pod/PV/AZ Has Issues

### Triage Before Acting

```mermaid
flowchart TD
    S["A RabbitMQ Pod is NotReady"] --> A{"Is Kubernetes Pod Pending?"}
    A -->|Yes| P["Read Pod Events, resources, affinity, zone"]
    P --> V{"PVC Pending or Multi-Attach?"}
    V -->|Yes| CSI["Inspect CSI/PV nodeAffinity, old host fencing\nNEVER arbitrarily delete PVC"]
    V -->|No| SCHED["Fix placement/capacity/DNS policy"]
    A -->|No| B["Container Running/CrashLoop?"]
    B --> C["Check OOM, data dir permissions,\nsecrets, peer discovery, RabbitMQ logs"]
    C --> Q{"Does quorum majority remain?"}
    CSI --> Q
    SCHED --> Q
    Q -->|Yes| SAFE["Protect surviving nodes, handle one at a time\nwait for member catch-up"]
    Q -->|Lost| DR["Switch to DR/data recovery runbook,\nnever force-reset/force-delete"]
    SAFE --> VERIFY["Verify confirms, ACKs, backlog, eventId"]
    DR --> VERIFY
```

### Step 1 — Capture Context

Record **UTC timestamp, Kubernetes context/namespace, Pod ordinal, node/zone, PV name/StorageClass, RabbitMQ broker/operator versions, queue types, member counts, and app release**. Preserve logs/events and health snapshots before running mutating commands.

### Step 2 — Scope Quorum Loss

From surviving RabbitMQ nodes, inspect `cluster_status`, `quorum_status` for critical queues, and `quorumStatus` if supported. If a queue or Khepri metadata lacks majority, prioritize **protecting surviving nodes** (if any), pause other maintenance, and escalate to RabbitMQ/platform owners.

### Step 3 — Pick the Remediation Branch

| Branch | Action |
|---|---|
| Pod `Pending` due to affinity/zone | Add eligible capacity or review constraints against HA design |
| PVC waiting on `WaitForFirstConsumer` | Fix scheduler blocker first; never bypass topology binding |
| `Multi-Attach`, old node may still write | Fence old node then CSI detach/reattach per runbook |
| Broker crash from OOM/permissions | Fix memory/`securityContext` and cap load; never delete data |
| One RabbitMQ member permanently lost | Controlled Cluster Operator/RabbitMQ member replacement |
| Queue lost majority | Recover valid members or DR restore/replay within accepted RPO |
| AZ outage yet majority intact | Keep 2/3 up, monitor services/outbox/catch-up; do not drain further |
| Region outage | Fail over to **separate cluster** via routing/replication/reconciliation runbook |

### Step 4 — Verify Business Correctness

- Node/zone/PVC placement stable and accurate.
- Cluster membership/quorum queue leaders/replicas healthy.
- Zero memory/disk alarms; publisher confirms/returns healthy.
- Queue Ready/Unacked and oldest message age back within SLO.
- Consumer business commits/ACKs and duplicate suppression working.
- Pending outbox, DLQ, and retry backlogs handled per policy.
- Actual RPO/RTO and impact window documented.

### Step 5 — Postmortem

Pinpoint whether failure stemmed from **storage, scheduler, node capacity, AZ design, RabbitMQ replica placement, operator lifecycle, app reconnect, or downstream processing**. Fix in IaC and test periodically. Never blame "Kubernetes lost messages" without reconciling confirms/ACKs/outbox and queue topology.

## 27. Dangerous Anti-Patterns

| Anti-Pattern | Why Wrong | Replacement |
|---|---|---|
| `Deployment` 3 replicas + `emptyDir` for production broker | Pod data lost on recreate, unstable identity | StatefulSet/Cluster Operator with dedicated PVCs |
| Three RabbitMQ Pods sharing one RWX data directory | Races/corruption/identity collisions | Dedicated data dir/PVC per node |
| Three Pods on one host | Single host outage wipes majority | Required host anti-affinity |
| Three Pods across two AZs (2+1) claiming full AZ resilience | Losing the 2-Pod AZ breaks majority | Three AZs and verify queue members |
| Pods across three AZs yet queue has one member | Queue data un-replicated | Quorum queue/stream with proper member count |
| Assuming 3-member queues auto-pick every AZ in all versions | Placement may ignore AZs | Inspect member placement; use version-supported AZ policy |
| `Immediate` storage on zonal disks ignoring scheduler topology | PVC can bind in the wrong AZ | `WaitForFirstConsumer` where CSI supports |
| PVC `Pending` → delete and recreate immediately | Can delete PV/data | Describe Pod/PVC/CSI first |
| `Multi-Attach` → force-detach immediately | Old writer may still be running | Fencing and CSI runbook |
| Thinking RWO prevents two Pods from ever sharing a mount | RWO is **per node**, not per Pod | Dedicated PVC / RWOP if driver supports |
| Treating `reclaimPolicy: Retain` as a backup | Disk preserves errors/corruption too | Tested backup/restore |
| Snapshotting PVCs randomly while active writes occur | Raft members can skew across timestamps | Coordinated RabbitMQ backup/DR |
| Treating `export_definitions` as a message backup | Definitions store topology only | Message backups/replays/outbox |
| Relying on PDB `maxUnavailable=1` against AZ outages | PDB covers voluntary disruptions only | AZ-aware member placement |
| Force-deleting a quorum-critical Pod | Bypasses `preStop`, risks losing majority/data | Wait for quorum/replica catch-up |
| `OrderedReady` + readiness awaiting Khepri majority | Full-cluster startup deadlock | `Parallel` via Operator-supported approach |
| Failing liveness when one quorum queue lacks leader | Restarts healthy nodes, widening outage | Lightweight probe + separate quorum alerts |
| Hand-editing Operator-generated StatefulSet | Reconciliation overwrites drift | Edit `RabbitmqCluster` CR |
| Scaling 3→1 to save money when idle | Breaks majority, hits Operator limits | Version-compatible capacity/scale policies |
| Assuming three healthy Pods guarantee publisher confirms | Queues may lack leader/majority | Quorum/confirm/return metrics |
| Lost PV → attach blank disk as old node | Loses data/node identity | Member replacement/restore per runbook |
| Stretching one cluster across WAN for DR | Consensus/latency/partition risks | Separate clusters with Federation/Shovel/outbox |
| Disabling TLS verification to make Pods Ready | Breaks peer auth, invites MITM | Fix CA/SAN/certs |

## 28. Self-Check Questions

1. Why shouldn't RabbitMQ use `Deployment` + `emptyDir` for workloads persisting durable messages?
2. What forms of identity does a `StatefulSet` guarantee for Pods?
3. Should clustered RabbitMQ nodes share one PVC or use dedicated PVCs?
4. Do Kubernetes Pod replicas equal queue data replicas?
5. How many active members does a three-member quorum queue need?
6. Why can't three Pods placed 2+1 across two AZs survive losing any single AZ?
7. Why do three Pods across three AZs not automatically guarantee every quorum queue is AZ-aware?
8. What scheduling/provisioning deadlock does StorageClass `WaitForFirstConsumer` prevent?
9. Can a zonal PVC/PV in AZ-a automatically remount onto a Pod in AZ-b?
10. Is `ReadWriteOnce` scoped per Pod or per node? How does `ReadWriteOncePod` differ?
11. On a `Multi-Attach` error, what must be verified before detaching the disk?
12. Why must three brokers never share one RWX data directory?
13. Does `reclaimPolicy: Retain` replace backups?
14. When a PVC is `Pending`, what should you inspect before deleting anything?
15. Does `Pod Running` prove a RabbitMQ node joined the cluster?
16. Which commands inspect RabbitMQ cluster membership and quorum queue members?
17. Which disruptions does PDB `maxUnavailable: 1` protect against?
18. Does a PDB block an AZ outage or `kubectl delete pod --force`?
19. Why can a node be marked quorum-critical even when the other two Pods are `Ready`?
20. Why can `OrderedReady` deadlock a full Khepri cluster restart?
21. Does `Parallel` pod management drop the Raft majority requirement?
22. Why is a liveness probe requiring all queues to have quorum dangerous?
23. What separates RabbitMQ's memory high watermark from a Kubernetes OOM kill?
24. Does a RabbitMQ definitions export contain message data?
25. Why is copying/snapshotting live data directories while the broker writes prone to inconsistency?
26. If one RabbitMQ PV fails while two quorum members remain healthy, what should you do first?
27. What happens to AMQP connections when the Pod holding their TCP sockets restarts?
28. When a publisher misses its confirm during node failover, is the outcome ACK, NACK, or `UNKNOWN`?
29. Why do consumers need idempotency after a node/zone failure?
30. Why can't three nodes in one cluster solve DR if the entire region goes down?
31. Why can `TopologySpreadConstraints` `minDomains:3` keep a Pod `Pending` when one AZ is missing?
32. During a rolling upgrade, why must you wait for replica catch-up before stopping the next Pod?
33. What is the difference between a `Bound` PVC and a healthy quorum queue?
34. Why scrape RabbitMQ Prometheus metrics per Pod rather than through one Service VIP?
35. What evidence beyond "3/3 Pods Ready" proves a stateful deployment succeeded?

**Answer hints:** (1) data/identity lost on recreate; (2) stable ordinal/DNS/storage binding; (3) dedicated PVC/data dir each; (4) no; (5) 2/3; (6) losing the 2-member AZ loses majority; (7) queue placement is a separate layer; (8) provisioning a disk in an AZ incompatible with Pod placement; (9) generally no for zonal block disks; (10) RWO per node, RWOP per Pod with CSI support; (11) old-host fencing and CSI state; (12) corruption/locking/identity collisions; (13) no; (14) Pod Events, StorageClass, CSI/PV/zone; (15) no; (16) `rabbitmq-diagnostics cluster_status`, `rabbitmq-queues quorum_status`; (17) voluntary evictions; (18) no; (19) stopping that node breaks a queue's majority; (20) Pod 0 awaits majority while controller waits for Pod 0 Ready before creating peers; (21) no; (22) restart storm destroys remaining majority; (23) broker backpressure vs. cgroup hard kill; (24) no; (25) replicas/logs captured at skewed timestamps; (26) protect majority and follow member replacement/restore runbook; (27) sockets break, clients must reconnect; (28) `UNKNOWN`; (29) redeliveries/duplicates; (30) shared regional failure domain; (31) insufficient eligible zones for hard spread; (32) avoid losing quorum during maintenance; (33) storage attachment vs. Raft leader/member state; (34) avoids hiding node-local metrics; (35) Pod-to-AZ/PVC/PV mapping, queue members/majority, SLO/confirm/ACK metrics, restore drill.

## 29. Key Takeaways

- RabbitMQ is a **stateful workload**: broker nodes hold identity and data. Prefer **RabbitMQ Cluster Operator → StatefulSet → dedicated PVC per Pod** instead of a `Deployment` sharing one data directory.
- **Three RabbitMQ Pods do not equal three message replicas.** Quorum queues/streams have group leaders/followers; majority depends on **queue members**.
- Surviving an **AZ outage** requires spreading **both Pods and quorum members** across three AZs with stable intra-region networking; pod anti-affinity and topology spread guide Kubernetes scheduling without automatically governing queue member layout.
- `WaitForFirstConsumer` aligns **PV provisioning with Pod scheduling topology**; zonal PVs cannot freely cross AZs, and `Multi-Attach` requires fencing.
- `ReadWriteOnce` limits mounts to one node at a time; never share one PVC/data dir across brokers. `PVC Bound` is not a data backup.
- PDBs limit **voluntary disruptions**, while RabbitMQ quorum-critical/`preStop` checks protect replicated features during maintenance; never force-delete or force-reset without verifying data safety.
- For RabbitMQ **4.3+ Khepri**, prevent startup deadlocks caused by `OrderedReady` plus majority-dependent readiness; verify `Parallel` on Operator-managed StatefulSets.
- PersistentVolumes and queue replication **do not replace backup/DR**. Definitions hold no messages; message-store snapshots need consistency plans and restore tests.
- Java/Spring AMQP must implement publisher confirms, mandatory returns, durable outboxes, consumer ACKs after commit, and idempotency to survive reconnects and redeliveries.
- Only declare HA complete when backed by **Pod-to-AZ, PVC/PV, queue member majority, client recovery, monitoring, and disaster drill evidence**—never just "3/3 Pods Running."

## References

- [RabbitMQ — Using the Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): `RabbitmqCluster`, persistence, resources, affinity, TLS, PDB, overrides.
- [RabbitMQ — Cluster Operator Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status): `quorumStatus`, safe maintenance, and quorum-critical nodes.
- [RabbitMQ — Troubleshooting the Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator): Pending Pods/PVCs, node replacement, preStop, and force-delete warnings.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): metadata, quorum, `Parallel` pod management, node restarts.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): majority, leader/member placement, and AZ-aware placement in supporting releases.
- [RabbitMQ — Cluster Partitions](https://www.rabbitmq.com/docs/partitions): Khepri since 4.3 and Raft majority/leader elections.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): node count, compute, memory, storage/network sizing.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs. messages and backup data consistency.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher confirms, consumer ACK/recovery, replicated queues.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node/queue state and metrics.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): Pod identity, volume claim templates, pod management policy, and retention.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): `WaitForFirstConsumer`, provisioners, reclaim policies.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC lifecycle, node affinity, binding/retention.
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): `maxSkew`, `minDomains`, zone scheduling.
- [Kubernetes — Pod Affinity and Anti-Affinity](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): hostname/zone affinity and placement controls.
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary vs. involuntary disruptions and PDB.
- [Kubernetes — Storage Volumes / Access Modes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#access-modes): RWO, RWOP, and attach semantics.
- [RabbitMQ — Spring/Java Client Reliability](https://www.rabbitmq.com/client-libraries/java-api-guide): recovery, confirms, and client endpoint handling.
