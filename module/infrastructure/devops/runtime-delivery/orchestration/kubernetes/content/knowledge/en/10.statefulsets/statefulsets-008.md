# Limitations of StatefulSet Regarding Data Replication, Consensus, and Application Recovery

You deploy a database using a StatefulSet with `replicas: 3`, observe all three Pods are `Running`, and all three PersistentVolumeClaims (PVCs) are `Bound`. Can you conclude that data is replicated three ways, that losing one node will automatically elect a new leader, and that accidentally deleted data can be recovered? **No.**

**StatefulSet orchestrates the identity and lifecycle of stateful Pods; it does not turn itself into a replication protocol, consensus algorithm, or backup system.** Three Kubernetes replicas may simply be **three independent processes with three separate volumes**, without a single byte of data replicated between them.

This lesson belongs to the **StatefulSet** chapter in the Kubernetes operations path covering Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. The goal is to define the boundary between **desired workload state**, which Kubernetes continuously reconciles, and **data correctness**, which the application, storage system, and operational procedures must guarantee.

After this lesson, you will be able to:

- State precisely the guarantees and limits of StatefulSet regarding **ordinals, DNS, PVCs, creation/deletion order, and rollouts**.
- Explain why `replicas: 3` does not mean three data copies or three healthy consensus members.
- Distinguish **replication, consistency, quorum, leader election, fencing, backup, restore, and disaster recovery**.
- Analyze risks when a node becomes unreachable, a Pod is force-deleted, a volume fails to attach, or data is deleted.
- Practice proving that **separate PVCs do not automatically synchronize content** and observe persistence across Pod replacement.
- Design acceptance and incident-response checklists for stateful workloads.

## 1. What Does StatefulSet Actually Manage?

StatefulSet is a Kubernetes workload controller for Pods requiring **stable identity** across recreations. Unlike Deployment, which typically generates random Pod names via ReplicaSet, StatefulSet assigns each Pod an **ordinal** and a name derived from the StatefulSet name:

~~~text
StatefulSet: data-demo
replicas: 3

Pod                 Ordinal
data-demo-0          0
data-demo-1          1
data-demo-2          2
~~~

When `data-demo-1` is deleted and the controller recreates the Pod, the new Pod still carries the name `data-demo-1` but receives a **new UID**, potentially a new IP, and can be scheduled onto a different node if storage constraints allow. A stable name is a tool for the application to recognize **roles/members**, not a guarantee that the old process stopped safely in every network failure scenario.

### 1.1. Capabilities Provided by Kubernetes

| Capability | StatefulSet support | Boundary of guarantee |
| --- | --- | --- |
| Pod identity | Stable ordinal-based names, e.g., `data-demo-0` | Does not guarantee fixed Pod IP, UID, or node |
| Network member discovery | Can use a headless Service and per-Pod DNS names | DNS does not discover leaders or check data sync |
| Dedicated per-replica storage | `volumeClaimTemplates` creates per-ordinal PVCs | Separate PVCs **are not** data replicas of each other |
| Replica lifecycle | Controller restores desired Pod count when possible | Does not understand transaction state or replication lag |
| Creation/deletion ordering | Default `OrderedReady`, optional `Parallel` for Pod management | Pod ordering is not a data-cluster bootstrap protocol |
| Pod template updates | `RollingUpdate` or `OnDelete` and appropriate partitions | Does not perform schema migrations, leader transfer, or data rollback |
| Volume identity retention | PVCs have consistent names and ordinal mappings | Data survival still depends on PVC/PV, storage driver, and retention policy |

Under normal conditions, the controller works to maintain one Pod per desired ordinal. However, when a node loses connectivity to the control plane, **the controller cannot independently prove that the process on that node has stopped**. This is crucial when assessing the risk of two processes simultaneously believing they are the leader.

### 1.2. What StatefulSet Does Not Solve

StatefulSet **does not**:

1. Replicate or synchronize contents across PVCs.
2. Write transaction logs, stream WAL/binlogs, or replay logs on followers.
3. Decide who is the data leader, cast quorum votes, or manage consensus membership.
4. Prevent split-brain during network partitions or node disconnects.
5. Verify cross-replica consistency, replication lag, or read-after-write guarantees.
6. Provide backups, application-consistent snapshots, point-in-time recovery, or restore testing.
7. Ensure application survival across loss of an entire node/zone/storage backend.
8. Know when a Pod's data may safely be wiped, reinitialized, or promoted to primary.

These capabilities come from **data software and application architecture**, storage systems, domain-aware operators, automation, and tested operational procedures.

## 2. Distinguish Pod Replicas from Data Replicas

The word "replica" easily causes confusion:

- **StatefulSet replica:** a Pod instance managed by the controller to match desired count.
- **Data replica:** a logical/physical copy of data, created and updated via a **specific replication mechanism**.

~~~mermaid
flowchart TB
    SS["StatefulSet replicas=3"] --> P0["Pod data-demo-0"]
    SS --> P1["Pod data-demo-1"]
    SS --> P2["Pod data-demo-2"]
    P0 --> V0["PVC data-data-demo-0"]
    P1 --> V1["PVC data-data-demo-1"]
    P2 --> V2["PVC data-data-demo-2"]
    V0 -. "No default replication" .-> V1
    V1 -. "No default replication" .-> V2
~~~

If an application writes `record-A` to `/data` inside Pod `data-demo-0`, Kubernetes only ensures the write reaches **the volume mounted by that Pod** if the filesystem and storage are working. It does not copy `record-A` to the volumes of `data-demo-1` or `data-demo-2`.

### 2.1. Two Diagrams That Look Similar but Mean Very Different Things

**Model A — Three independent Pods:**

~~~text
App Pod-0  → PVC-0: [A, B]
App Pod-1  → PVC-1: [C]
App Pod-2  → PVC-2: []

No replication protocol.
Each Pod holds separate data.
~~~

**Model B — Application performs its own replication:**

~~~text
Client write
    |
    v
Leader Pod-0 → log/stream replication → Follower Pod-1
       \                            → Follower Pod-2
        \→ writes local data to PVC-0

Each follower writes received copies to its own PVC.
Write acknowledgment rules depend on the application protocol.
~~~

StatefulSet can provide identity and volumes for **both models**, yet **only Model B has replication**, provided by the application software. Even in Model B, three separate PVCs backed by the same storage backend or same zone can still create a **single point of failure**.

### 2.2. Synchronous and Asynchronous Replication

| Mode | Typical write acknowledgment behavior | Risks or trade-offs |
| --- | --- | --- |
| Asynchronous | Primary may acknowledge before followers receive/durably persist | If primary is lost before data reaches followers, acknowledged writes may be lost |
| Synchronous | Acknowledgment waits for a set of replicas/commit conditions per protocol | Increases latency; can reduce availability when quorum/target replicas are unreachable |
| Semi-synchronous or engine-specific policy | Waits for an intermediate level of acknowledgment | Must read exact engine semantics rather than guessing from the label |

There is no single best replication mode for every application. For example, bank balances and caches require different consistency guarantees. StatefulSet imposes no choice here and has **no generic YAML field** that turns separate PVCs into properly replicated data.

## 3. Stable Identity, Headless Services, and Discovery Are Not Consensus

For Pods to find each other, StatefulSet is typically paired with a **headless Service** having `clusterIP: None` and a selector matching Pod labels. Per-Pod DNS names take the form:

~~~text
data-demo-0.data-demo-headless.stateful-lab.svc.cluster.local
data-demo-1.data-demo-headless.stateful-lab.svc.cluster.local
data-demo-2.data-demo-headless.stateful-lab.svc.cluster.local
~~~

Here `cluster.local` is a common domain, **not mandatory**; clusters may use a different DNS domain. DNS and EndpointSlices also depend on readiness and options for publishing unready Pod addresses.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: data-demo-headless
spec:
  clusterIP: None
  selector:
    app: data-demo
  ports:
    - name: app
      port: 8080
      targetPort: 8080
~~~

A headless Service helps resolve Pod addresses by identity. It **does not**:

- Open port 8080 inside containers if no process is listening.
- Elect a leader/primary.
- Verify that a follower has received enough WAL/logs to be promoted.
- Authenticate peers or encrypt exchanged data.
- Handle network partitions or substitute for quorum.

**Stable addresses do not mean stable roles.** In many systems, leadership can move from ordinal 0 to ordinal 2. Applications need dedicated role-discovery mechanisms (via cluster protocol, operator, or managed endpoints) and clients must connect to the right endpoint for read vs. write semantics.

### 3.1. Readiness for Stateful Workloads Must Tell the Truth

A running container listening on a TCP port is not necessarily ready to serve:

- A follower restoring a snapshot and catching up on logs may not yet be eligible to serve reads.
- A newly initialized node may lack consistent data even while the process is `Running`.
- A primary that lost quorum may need to reject writes even though TCP stays open.

Readiness probes must reflect **a replica's role-appropriate serving capability**, not merely `pgrep` or an open TCP port. Liveness probes should detect conditions truly requiring a restart, **never killing a container simply because the cluster temporarily lost quorum or a backend is recovering**.

Note that some systems require member discovery **before all Pods are Ready** in order to bootstrap; depending on design, `publishNotReadyAddresses: true` on the headless Service may be required. This option publishes unready endpoints for discovery; it **does not automatically make data or the app safe**. Business-serving clients must still verify health and appropriate roles.

## 4. Dedicated PVCs Preserve Data Across Pod Lifecycles, Not as Backups

With `volumeClaimTemplates`, Kubernetes creates one PVC per ordinal, typically named:

~~~text
volumeClaimTemplates.metadata.name: data
StatefulSet.metadata.name: data-demo

data-data-demo-0
data-data-demo-1
data-data-demo-2
~~~

When Pod `data-demo-1` is recreated, it can remount PVC `data-data-demo-1` and read previously written data if the volume still exists and the storage backend can attach/mount properly.

**This is per-member persistence, not cross-member replication.** StatefulSet also does not schedule periodic snapshots, verify checksums, store copies outside the failure domain, or prove data is restorable if a volume is deleted or corrupted.

### 4.1. What Happens on Pod Deletion, Scale-Down, or StatefulSet Deletion?

| Operation | Typical behavior | What must be verified |
| --- | --- | --- |
| Deleting a StatefulSet-managed Pod | Controller creates a replacement Pod with the same ordinal name when eligible | Old PVC remains and can mount; old process stopped safely |
| Scaling down from 3 to 2 | Higher-ordinal Pod, e.g., `data-demo-2`, is deleted per Pod management policy | **Default PVCs are normally kept**, not automatically wiped |
| Scaling up from 2 to 3 | Pod `data-demo-2` is recreated | Can reuse the old PVC, bringing old data back |
| Deleting StatefulSet | Controller stops managing Pods; owned Pods are deleted per propagation policy | PVCs are normally kept by default; do not infer deletion from Pods vanishing |
| Deleting PVC | May delete the PV/backend volume depending on reclaim policy and driver | Protect data; verify `Delete`/`Retain` and backups first |

Some Kubernetes versions support `persistentVolumeClaimRetentionPolicy` with `whenDeleted` and `whenScaled` options set to `Retain` or `Delete`. **Never assume every cluster keeps PVCs in all configurations.** Check the StatefulSet's actual policy and PVC/PV status before scaling or deleting.

To inspect:

~~~bash
kubectl -n YOUR_NAMESPACE get statefulset YOUR_STS -o yaml
kubectl -n YOUR_NAMESPACE get pvc
kubectl get pv
kubectl get storageclass
~~~

In the commands above, `YOUR_STS` is a placeholder for your StatefulSet name. The relevant field is `spec.persistentVolumeClaimRetentionPolicy` if present; if absent, verify default behavior and the running cluster version.

### 4.2. Access Modes and Pod Mobility

- `ReadWriteOnce` (RWO) generally means a volume is mounted read-write by **one node at a time** and does not itself enforce "only one application process."
- `ReadWriteOncePod` (RWOP) can restrict read-write mounts to **one Pod** where supported by CSI and version, yet does not replace application-level fencing or leader election.
- `ReadWriteMany` (RWX) allows read-write mounting from multiple nodes where supported by storage, **without resolving write contention or transaction consistency**.
- Local PVs with `nodeAffinity` pin Pods using that volume to a specific node. If that node dies, the scheduler cannot automatically move that data to another node.
- StorageClasses with zone or topology constraints can leave replacement Pods `Pending` or `ContainerCreating` with `FailedAttachVolume`/`FailedMount` even while StatefulSet tries to restore the replica.

**A PV outliving a Pod does not mean the PV is immune to disk failure, accidental deletion, or zone-wide outages.** True durability depends on the backend, storage replication/snapshots, data policies, and tested recovery procedures.

## 5. Where Do Consensus, Quorum, and Leader Election Live?

**Consensus** is how members agree on a sequence of states or decisions despite failures or communication disruptions within the protocol's assumptions. Protocols such as Raft define leaders, terms, logs, majority quorums, and elections. Kubernetes StatefulSet **does not implement Raft on behalf of applications**.

For a system using a simple `majority` of `N` **voting members**, the quorum threshold is typically:

\[
Q = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

| Voting members N | Quorum Q | Member failures tolerated in simple majority model |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

For example, a three-member system needs **two votes** to commit or elect a leader in a standard majority model. If one node is lost, the remaining two members **can** continue operating provided they can communicate with each other and hold valid protocol state.

However, this table only applies when:

1. The software genuinely has **three voting members** and membership is properly configured.
2. Those members run an **appropriate consensus protocol**.
3. Each member holds valid data, log history, and identity keys.
4. Network, storage, and failure domains satisfy the system's assumptions.

`replicas: 3` on a StatefulSet **does not mean N=3 voting members**. A PostgreSQL primary–standby system may use streaming replication without automatically becoming a three-vote Raft cluster; another database cluster might have voting/non-voting members or a dedicated witness. Always consult the specific engine and operator documentation.

### 5.1. Leader Election Is Not Just Picking the Lowest Ordinal Pod

Never hard-code "Pod-0 is always primary," because:

- The primary can fail or lose quorum.
- Failover can promote a different follower.
- A follower must catch up/replay logs before becoming eligible to lead.
- The current role must be published by a **trusted source of truth**, not inferred from Pod names.

If clients write to ordinal 0 assuming it is leader after the cluster promoted ordinal 2, writes may be rejected, misrouted, or risk hitting a node that no longer holds leadership. Kubernetes gives Pods DNS addresses; it **does not enforce logical Pod roles**.

### 5.2. Quorum Rules Do Not Guarantee Data Can Never Be Lost

Quorum achieves consistency goals within a sound protocol, yet systems still face:

- Whether writes are acknowledged before being durably flushed to disk.
- Correlated failures: all three PVCs on one storage backend, or all three Pods on one node/zone.
- Operational mistakes: an operator deleting the wrong PVC or misconfiguring credentials cluster-wide.
- Application bugs, bad schema migrations, or corrupt writes **faithfully replicated** across all replicas.
- Corrupted log/metadata copies or unrestorable snapshots.

Thus **replication and consensus do not replace backups**, and backups do not replace high availability.

## 6. Split-Brain, Fencing, and Limits When Nodes Lose Connectivity

**Split-brain** occurs when two sides both believe they hold authority to perform an exclusive role (e.g., two primaries both accepting writes), causing data divergence or corruption.

### 6.1. API Server Disconnect Scenario

~~~mermaid
flowchart LR
    CP["Kubernetes control plane"] -. "Connection lost" .- OLD["Node A: old primary process"]
    CP --> NEW["Node B: new same-ordinal Pod<br/>if created"]
    OLD --> S1["Backend/storage may still be reachable"]
    NEW --> S2["App may attempt to claim primary role"]
    S1 -. "Dual-writer risk" .- S2
~~~

A node may lose communication with the API server while the database process on that node **is still running** or still has network paths to some clients or storage. On the control plane, the Pod object might be marked unreachable, deleted, or replaced following recovery/operational actions.

**Never equate "the Pod object vanished from the API" with "the old process definitely terminated."** This is why force-deleting stateful Pods on unreachable nodes is especially dangerous.

### 6.2. What Is Fencing?

**Fencing** is a mechanism that prevents an old member from continuing actions that could corrupt data once it has lost its role or lease. Depending on the system, fencing may rely on:

- **Quorum/term/epoch** checks in the protocol, rejecting writes from stale terms.
- **Controlled leases** validated at write time.
- **Storage fencing** or revoking volume access permissions.
- **STONITH/power fencing** or verified infrastructure node isolation.
- Operator/cluster manager mechanisms designed specifically for that data product.

Fencing must act at a layer capable of blocking **invalid writes**, not merely changing Pod labels or DNS. Changing a Service selector or deleting an endpoint may stop new Service traffic, yet **does not stop an old process holding existing direct connections or storage access**.

### 6.3. When Must Automation Be Halted?

If any of these signs appear:

- Two Pods/processes are suspected of acting as primary.
- The old node is not confirmed stopped while the cluster is about to promote a new primary.
- A PVC hits multi-attach or remains attached to an unreachable node.
- It is unclear which copy holds the latest committed transactions.
- Consensus software reports quorum loss or divergent membership.

Immediately **halt casual force-deletes, scaling/rollouts, or manual promotions**, gather logs, quorum/term/storage evidence, and follow the data software's incident recovery procedure. Preserve evidence and potentially recoverable data copies before overwriting anything.

## 7. Pod Ordering and `RollingUpdate` Are Not Data Ordering

StatefulSet defaults to `podManagementPolicy: OrderedReady`. Normally, when creating from `0` to `N-1`, the controller waits for the preceding Pod to reach an appropriate state before continuing; on scale-down, it removes higher ordinals first. This is a **Pod management** rule.

~~~text
Initial creation (OrderedReady):
data-demo-0 → wait Ready → data-demo-1 → wait Ready → data-demo-2

Scale down from 3 to 1:
data-demo-2 → data-demo-1
~~~

This does not guarantee:

- Pod-0 is ready to serve as data primary.
- Pod-1 has replayed all transactions from Pod-0.
- Removing Pod-2 will preserve quorum.
- A new version's schema is compatible with the old version.

### 7.1. `OrderedReady` and `Parallel`

| Policy | Pod orchestration | What does not change |
| --- | --- | --- |
| `OrderedReady` (typical default) | Creates/deletes Pods sequentially by ordinal waiting on corresponding conditions | Does not verify replication logs/quorum; can deadlock bootstrap if readiness requires all peers |
| `Parallel` | Allows more parallel Pod creation/deletion during scaling operations | Does not elect leaders or make concurrent startup safe for the application |

`Parallel` mainly affects **Pod creation/deletion during replica scaling**, without turning `RollingUpdate` into automatic data synchronization. Test how your application bootstraps: some quorum clusters need peers created almost simultaneously, while others require controlled initial seeding.

### 7.2. `RollingUpdate`, `partition`, and the Primary Role

StatefulSet supports `RollingUpdate` and `OnDelete` strategies. Under standard `RollingUpdate`, the controller updates Pods from highest ordinal to lowest; `rollingUpdate.partition` can update a planned subset of ordinals.

Configuration snippet example:

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
~~~

In a three-Pod StatefulSet with ordinals 0, 1, 2, setting `partition: 2` typically targets Pods with ordinals **2 and above** for the new Pod template, leaving lower ordinals on the prior version. This is a **controlled canary/rolling update** tool, not a mechanism guaranteeing data migrations or quorum preservation.

If the new version produces unready Pods, the StatefulSet update can stall. In certain historical controller scenarios, reverting the template to a working version still requires deleting the broken Pod per procedure so the controller recovers; never force-delete or delete PVCs without knowing the exact version/controller behavior and data state.

Before rolling out a database update, determine:

1. Does the cluster manager support rolling restarts/upgrades?
2. Is **leadership transfer** or connection draining required before terminating the primary?
3. Is quorum guaranteed to remain intact throughout the update?
4. Are old and new versions protocol- and schema/format-compatible?
5. Are there backups/restore points and a rollback plan for **both application and data**?

**`kubectl rollout status statefulset/...` succeeding only reflects controller-observed rollout status, not engine consistency/lag checks.**

## 8. Hands-On Lab: Proving Separate PVCs Do Not Auto-Replicate Data

This lab runs three simple BusyBox containers, **not a real database**. Each Pod mounts `/data` from its own PVC. We write a file on Pod-0, inspect Pod-1, and observe the file **does not appear automatically**. Then we delete Pod-0 to observe data persisting on ordinal 0's PVC.

### 8.1. Prerequisites and Safety

Run only in an authorized test cluster having:

- `kubectl` and permissions to create namespaces, StatefulSets, Services, PVCs, and Pods.
- Ability to pull `busybox:1.36` or an approved image mirror.
- A working **default StorageClass** with a dynamic provisioner, or a suitable StorageClass configured explicitly. This example requests **three 1Gi PVCs**; verify quota/cost first.
- Nodes with sufficient resources and capability to mount volumes matching access mode/topology.

If no suitable StorageClass/PV exists, record `BLOCKED: persistent storage`; **never install drivers or modify production storage** just to run an exercise. If you only want to observe ordinals without persistence, see the `emptyDir` substitute below.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclass
kubectl get namespace stateful-lab
~~~

The final command returns `NotFound` if the namespace does not exist yet. Once certain the name `stateful-lab` is not used by anyone else:

~~~bash
kubectl create namespace stateful-lab
kubectl auth can-i create statefulsets -n stateful-lab
kubectl auth can-i create persistentvolumeclaims -n stateful-lab
kubectl auth can-i create pods/exec -n stateful-lab
~~~

If lacking permissions, use an assigned lab namespace or stop at reading the manifests; do not escalate RBAC yourself.

### 8.2. Manifest: Headless Service and StatefulSet

Create file `stateful-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: data-demo-headless
spec:
  clusterIP: None
  selector:
    app: data-demo
  ports:
    - name: peer
      port: 8080
      targetPort: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: data-demo
spec:
  serviceName: data-demo-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: data-demo
  template:
    metadata:
      labels:
        app: data-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: tools
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 360000"]
          volumeMounts:
            - name: data
              mountPath: /data
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -d /data"]
            periodSeconds: 5
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              memory: 64Mi
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
~~~

**Explanation:**

- `serviceName` binds the StatefulSet to the headless Service for Pod name discovery.
- `replicas: 3` requests three Pods with ordinals 0, 1, 2.
- `volumeClaimTemplates.metadata.name: data` creates PVCs `data-data-demo-0`, `data-data-demo-1`, and `data-data-demo-2`.
- Each container mounts **its own ordinal's PVC** at `/data`.
- Readiness `test -d /data` verifies only **that the mounted directory is visible**, **not** database health, data consistency, or replication capability.
- Port 8080 in the headless Service is only an illustrative port declaration; **BusyBox does not run a server listening on that port**. The lab verifies identity, PVCs, and DNS, not calling an API on port 8080.
- If there is no default StorageClass yet a valid storage class exists, add `storageClassName: YOUR_STORAGE_CLASS` under `volumeClaimTemplates.spec` before applying, using an actual value from `kubectl get storageclass`.

### 8.3. Initialize and Observe

~~~bash
kubectl -n stateful-lab apply -f stateful-demo.yaml
kubectl -n stateful-lab get statefulset,pods,pvc -o wide
kubectl -n stateful-lab rollout status statefulset/data-demo --timeout=300s
kubectl -n stateful-lab get pods -o wide
kubectl -n stateful-lab get pvc
~~~

**Lab initialization PASS:** three Pods `data-demo-0`, `data-demo-1`, `data-demo-2` reach Ready, and three distinct PVCs reach `Bound`. If PVCs remain `Pending` due to `WaitForFirstConsumer`, wait for the scheduler/provisioner to process once Pods exist; if prolonged, inspect Events, StorageClass, node topology, and CSI driver.

~~~bash
kubectl -n stateful-lab describe statefulset data-demo
kubectl -n stateful-lab describe pod data-demo-0
kubectl -n stateful-lab describe pvc data-data-demo-0
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
~~~

If Pods are not Ready due to quotas, image pull, CNI, or PVCs, you cannot draw conclusions about data behavior yet; resolve lab infrastructure issues first.

### 8.4. Check Hostnames and Per-Ordinal DNS

~~~bash
kubectl -n stateful-lab exec data-demo-0 -- hostname
kubectl -n stateful-lab exec data-demo-1 -- hostname
kubectl -n stateful-lab exec data-demo-2 -- hostname
kubectl -n stateful-lab exec data-demo-1 -- nslookup data-demo-0.data-demo-headless.stateful-lab.svc
~~~

`hostname` output typically reflects ordinal Pod names. When cluster DNS is working and endpoints are published, Pod names resolve. **Name resolution does not prove the app inside the Pod knows leader/follower roles**, and IPs can change after Pod recreation. On clusters with custom domains, use the actual DNS search suffix from `/etc/resolv.conf` if needed.

### 8.5. Prove There Is No Default Data Replication

Write a marker into Pod-0's PVC:

~~~bash
kubectl -n stateful-lab exec data-demo-0 -- sh -c 'printf "only-on-ordinal-zero\n" > /data/marker.txt; sync; cat /data/marker.txt'
~~~

Then inspect Pod-1 and Pod-2:

~~~bash
kubectl -n stateful-lab exec data-demo-1 -- sh -c 'test ! -e /data/marker.txt && echo "marker absent on pod-1"'
kubectl -n stateful-lab exec data-demo-2 -- sh -c 'test ! -e /data/marker.txt && echo "marker absent on pod-2"'
~~~

**Limitation demonstration PASS:** Pod-1 and Pod-2 lack Pod-0's marker. Three separate PVCs **do not automatically synchronize files**. If a file with the same name had been left behind in an old PVC by someone else, results could look unexpected; always run the lab with fresh PVCs in a namespace you control.

### 8.6. Delete Pod While Retaining the Ordinal's PVC

First record the UID:

~~~bash
kubectl -n stateful-lab get pod data-demo-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n stateful-lab get pvc data-data-demo-0
~~~

In the lab namespace, delete **only Pod-0**, not the PVC:

~~~bash
kubectl -n stateful-lab delete pod data-demo-0 --wait=true
kubectl -n stateful-lab rollout status statefulset/data-demo --timeout=300s
kubectl -n stateful-lab wait --for=condition=Ready pod/data-demo-0 --timeout=180s
kubectl -n stateful-lab get pod data-demo-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n stateful-lab exec data-demo-0 -- cat /data/marker.txt
~~~

StatefulSet recreates the Pod with the same ordinal 0. `rollout status` waits for the controller to restore desired state before running `wait` on the new Pod; if `wait` hits `NotFound` immediately after deletion before the controller creates the replacement, watch with `get pods -w` and re-run once the new Pod appears. Once the new Pod mounts the old PVC, the marker remains even though **the Pod UID changed**. If mounting takes long, inspect Pod/PVC/Events rather than force-deleting to speed up attach.

**Right conclusion:** a shared PVC preserves data across Pod replacement in this case. **Wrong conclusion:** because the marker survived, you have backups or node/zone fault tolerance.

### 8.7. Scale Down Then Scale Up: Watch PVC Retention

Only after checking the PVC retention policy, you can test:

~~~bash
kubectl -n stateful-lab get statefulset data-demo -o yaml
kubectl -n stateful-lab scale statefulset/data-demo --replicas=2
kubectl -n stateful-lab get pods,pvc
~~~

Under the **default Retain policy**, ordinal 2's Pod is deleted while PVC `data-data-demo-2` typically **remains**. If the cluster/StatefulSet configured `whenScaled: Delete`, the PVC may be automatically cleaned up—**never run scale tests on data you must keep**.

If the PVC still exists and was not deleted:

~~~bash
kubectl -n stateful-lab scale statefulset/data-demo --replicas=3
kubectl -n stateful-lab rollout status statefulset/data-demo --timeout=300s
kubectl -n stateful-lab get pods,pvc
~~~

Ordinal 2's Pod can reuse the old PVC. If an operator mistakenly thinks scaling down always wipes data, they can accidentally boot an application with stale member data. In consensus/replicated systems, reusing old data must follow the **software's membership/rejoin workflow**, not just bumping `replicas`.

### 8.8. If the Cluster Lacks Compatible Storage

You can swap `volumeClaimTemplates` for an `emptyDir` in `spec.template.spec.volumes` strictly to study **Pod identity**:

~~~yaml
# Example replacement snippet inside spec.template.spec:
volumes:
  - name: data
    emptyDir: {}
~~~

Keep `volumeMounts[].name: data`, but **omit `volumeClaimTemplates` entirely**. Then each Pod gets an isolated temporary directory, file writes still show lack of replication, yet when a Pod is deleted, data in `emptyDir` is **lost**, so this variant cannot prove persistence across Pod replacement. This is a **manifest-editing snippet**, not a complete standalone StatefulSet YAML.

## 9. Backup, Restore, and Disaster Recovery: Three Problems Distinct from HA

A StatefulSet with healthy Pods and PVCs cannot answer these questions:

- If a user **accidentally drops a table** and the drop replicates across the entire cluster, where does the old data come from?
- If all nodes/PVs sit in one failed zone, where do replicas run?
- If a new version executes an **incompatible schema migration**, can rolling back the image read the current data?
- If PVCs are deleted or the backend fails, is there an independent, encrypted, restorable backup?
- When recovering the system, **how much data loss** will clients see and how long must they wait?

To answer, distinguish:

| Concept | Goal | Example | Does not replace |
| --- | --- | --- | --- |
| **High availability (HA)** | Keep service running when some components fail | Replicas, failover, and quorum at app layer | Backups when data is deleted or logically corrupted |
| **Replication** | Maintain multiple copies of state/data | WAL streaming, log replication | Independent backups, point-in-time restore |
| **Backup** | Store recoverable copies at a point or timeline | Full backup + incremental/WAL archive | Instant failover; does not keep an online replica ready |
| **Restore** | Recover data from backups/snapshots via procedure | Restore to clean environment and replay logs | Does not ensure app config is valid post-restore |
| **Disaster recovery (DR)** | Restore service after large-scale outage | Runbooks rebuilding cluster, storage, DNS, secrets | Cannot be verified solely from `kubectl get pods` |

### 9.1. RPO and RTO

- **RPO (Recovery Point Objective):** acceptable data loss measured by recoverable time point. For instance, an RPO of 5 minutes means recovery procedures must be designed to lose at most about 5 minutes of data under target conditions—it is not an automatic guarantee.
- **RTO (Recovery Time Objective):** target maximum duration to restore service after an outage.

A three-replica system can have a great RPO for single-node failure yet a **terrible RPO for an accidental delete replicated immediately** if it lacks point-in-time backups. Conversely, having daily backups without HA can incur long service restoration times.

### 9.2. `VolumeSnapshot` Is One Piece, Not a Complete Backup Strategy

Kubernetes offers a `VolumeSnapshot` API when appropriate CRDs/controllers/CSI drivers are installed, yet:

- Not every StorageClass/CSI driver supports snapshots.
- Snapshots may only guarantee **crash consistency** per storage mechanics; apps with multiple volumes or active transactions may need quiescing/flushing, checkpointing, and coordination for **application-consistent backups**.
- Snapshots residing on the same backend/failure domain can fail together with the backend.
- Restoring from a snapshot may require creating new PVCs, permissions/secrets, and separate procedures.
- A snapshot does not prove a restore works until you actually **test restoring** and verify consistency.

A mature backup strategy therefore needs backup history, retention/immutability, off-domain storage, encryption key management, failure monitoring, and **periodic restore drills**.

### 9.3. Recovery Must Account for Both Identity and Data

Suppose PVC `data-data-demo-1` is restored from a different point in time than `data-data-demo-0`. StatefulSet will still spin up three Pods with matching ordinal names, yet their datasets may **not belong to the same logical snapshot**. Starting all three as a quorum cluster without following the engine's recovery procedure can cause inconsistency or member rejection.

Recovering stateful workloads typically requires deciding:

1. Which member/backup is the **authoritative data source**?
2. Should the entire cluster stop, writers pause, or automation reconciliation be suspended before restoring?
3. Are member metadata, cluster identity keys, transaction logs, and term/epoch properly restored?
4. Should old PVCs be preserved as forensic evidence rather than overwritten?
5. Are integrity, replication lag, leader election, and read/write correctness tested post-restore?

These workflows are **engine- and operator-specific**; there is no universal `kubectl rollout undo` for every database.

## 10. Designing HA/DR for StatefulSet: Layers That Must Connect

~~~mermaid
flowchart TD
    K["Kubernetes StatefulSet<br/>identity, Pod lifecycle, PVC mapping"] --> A["Application/DB engine<br/>replication, recovery, transactions"]
    K --> N["DNS/Service and network<br/>peer/client routing"]
    K --> ST["CSI/PV/storage<br/>durability, topology"]
    A --> Q["Quorum + leader/failover + fencing"]
    A --> B["Backup/PITR + restore tests"]
    N --> SEC["NetworkPolicy/TLS/auth"]
    ST --> B
    Q --> OBS["Metrics/alerts/runbook"]
    B --> OBS
~~~

Each layer must have a **clear contract of responsibility**:

| Layer | Typical owner | Real-world verification |
| --- | --- | --- |
| Pod identity, restarts, rollouts | StatefulSet controller, scheduler, kubelet | Ordinals/UIDs/ownerReferences, readiness, Events |
| Persistent storage | CSI driver, PV/PVC, backend | Successful mounts, data persists across Pod replacement, cross-node mobility |
| Replication and leader election | Database engine or dedicated cluster manager/operator | Roles, lag, commit index/LSN, quorum, membership |
| Fencing | Protocol/cluster manager/storage/infra | Old node cannot keep writing after losing authority |
| Client routing | Service, proxy, operator, or role-aware endpoint | Writes hit valid primary; reads match consistency semantics |
| Backup/restore | Engine tools, CSI snapshots with procedures, backup platform | Completed backups, checksums, restore drills, measured RPO/RTO |
| Zone/node fault tolerance | Scheduler/topology, node count, distributed backend | Pods/volumes not co-located in one failure domain; tested failover |
| Security | RBAC, TLS, Secrets, NetworkPolicy, admission | No spoofed peers; least privilege, token/secret rotation |

### 10.1. Pod Distribution Is Not Data Distribution

If all three Pods run on the **same node**, one node failure stops all three processes. If all three PVCs provision on **the same single-zone storage backend**, one storage outage cuts off access to all data copies even if Pods span multiple nodes.

You can use `topologySpreadConstraints` or `podAntiAffinity` to encourage or enforce spreading Pods across nodes/zones, keeping in mind:

- Enough nodes/zones, accurate topology labels, and matching scheduler constraints are required.
- Hard constraints can leave Pods `Pending` when failure domains lack capacity.
- Backend storage topology and replication must be designed to match.
- Three Pods in three zones still **do not create three data copies** if the application does not replicate.

### 10.2. What Can an Operator Help With?

A database-specific operator can manage bootstrapping, replication config, TLS, leader switchover, backups, restores, or upgrades. Still, actual capabilities **depend on implementation and configuration**; do not assume every operator handles all DR scenarios.

When evaluating an operator, check:

- Does it understand the engine's membership, quorum, replication lag, and fencing?
- Are failure scenario runbooks and upgrade/rollback paths verified?
- Are backups isolated from the failure domain, do they support PITR, and have restores been tested?
- How does it behave when the API server disconnects, a node is unreachable, or PVC attachment fails?
- Do operator readiness criteria match data-serving readiness?

The Kubernetes API and operator CRDs may report `Healthy`, yet you still must monitor from the **client perspective**: test reads/writes, latency, consistency, and access permissions.

## 11. Incident Response Matrix

| Scenario | What StatefulSet usually does | What StatefulSet does not know/do | Investigation priority |
| --- | --- | --- | --- |
| Process inside Pod crashes | Kubelet restarts container per restart policy | Whether data committed cleanly | `lastState`, app logs, WAL/checkpoint recovery |
| Pod intentionally deleted | Recreates Pod with same ordinal, mounts old PVC | Whether in-flight traffic/transactions completed | Graceful shutdown, PVC, role, replication state |
| Node dies abruptly | Controller detects unhealthy node; Pod recovery depends on constraints | Whether old process actually stopped or new primary is safe | Fencing, quorum, backend attach, Node Conditions |
| Network partition | Pods may keep running on both sides | Which side is allowed to write? | Protocol/term/quorum and client routing |
| New Pod `Pending` | Waits on scheduler and volume attach conditions | How to elect leader or where latest data lives | Events, taints, PV node affinity, topology |
| PVC `Bound` yet mount fails | Pod cannot serve normally | How to repair corrupted data | CSI attach/mount, `VolumeAttachment`, backend logs |
| Scale down from 3 to 2 | Deletes highest ordinal per policy | Did quorum break? Was member safely removed? | Membership change protocol, PVC retention |
| Scale back up to 3 | Creates ordinal, reuses PVC if present | Is data in old PVC valid to rejoin? | Log/term/cluster ID, catch-up/rebootstrap |
| Rolling out new image | Creates/replaces Pods per `updateStrategy` | Are schema/protocol versions compatible? | Upgrade matrix, leadership transfer, lag, backups |
| Table/data accidentally dropped | Controller keeps Pods Running | Restoring state prior to deletion | Backups/PITR and restore workflow |
| Entire zone or storage backend lost | May wait indefinitely on irreplaceable resources | Recreating data out of thin air | DR plan, off-zone backups, RPO/RTO |
| User force-deletes Pod | API object may vanish immediately | Whether old process lost write authority | Halt actions, assess split-brain, fencing |

### 11.1. Follow the Diagnostic Path

When a StatefulSet is not Ready:

~~~bash
kubectl -n YOUR_NAMESPACE get statefulset YOUR_STS -o wide
kubectl -n YOUR_NAMESPACE describe statefulset YOUR_STS
kubectl -n YOUR_NAMESPACE get pods -o wide
kubectl -n YOUR_NAMESPACE get pvc
kubectl -n YOUR_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Walk through these questions:

1. **Has the Pod been created and scheduled?** `Pending`/`FailedScheduling` usually points to resources/nodes/topology.
2. **Has storage mounted?** `ContainerCreating`, `FailedMount`, `Multi-Attach`, or `Pending` PVC points to storage/CSI.
3. **Did the container start?** `ImagePullBackOff`, `CrashLoopBackOff`, or `OOMKilled` requires logs and Events.
4. **Does the app meet Ready conditions?** Check application health by role, lag, and quorum—not just Pod phase.
5. **Is data safe?** Inspect replication protocol, leader/term, follower lag, commit evidence, backups, and recovery points.

Relying solely on Kubernetes `get pods` to answer question 5 easily leads to wrong conclusions.

### 11.2. Metrics Worth Monitoring

| Group | Example metrics / sources | Why it matters |
| --- | --- | --- |
| Kubernetes | Desired/Ready replicas, Pod restarts, terminations, PVC `Bound`, Pending Events | Pinpoints orchestration and lifecycle faults |
| Storage | IOPS/latency, saturation, volume capacity, filesystem usage, attach failures | Surfaces bottlenecks or data-loss risks |
| Replication | Follower lag, WAL/LSN, log index/commit index, synced replica count | Evaluates whether data reaches replicas |
| Consensus | Leader, term, quorum membership, election count, failed proposals | Detects loss of majority, re-elections, or split-brain risk |
| Application | Transaction failures, read/write latency, retries, integrity checks | Confirms the service actually functions |
| Backup/DR | Last successful backup, restore test results, archive lag, measured RPO/RTO | Proves recoverability instead of just "a backup job exists" |

Exact metric names vary by engine and exporter; StatefulSet does not auto-generate a universal consensus metric suite across all products.

## 12. Scenario Exercises

1. **Three Pods, three PVCs:** a three-replica StatefulSet uses `volumeClaimTemplates`; Pod-0 writes `a.txt`. Why won't Pod-1 necessarily have the file? What layer must be added to replicate it?
2. **Node failure:** primary Pod on node A loses API server connectivity; an operator wants to force-delete the Pod to spin up a new primary on node B. List at least three risks and the evidence required before acting.
3. **Quorum:** with 5 voting members under simple majority, what is the quorum? If three members are lost, why can't the remaining two normally commit safely?
4. **Two replicas:** why does a two-voting-member majority cluster typically fail to tolerate losing even one member, despite showing `replicas: 2`?
5. **Retained PVCs:** scaling StatefulSet from 3 down to 2, then back to 3. Why can ordinal 2's data reappear? Which field should you inspect before scaling?
6. **Readiness:** a new PostgreSQL follower Pod opens port 5432 while replaying logs. Is TCP-port readiness sufficient for read traffic demanding fresh data? Why?
7. **Kube DNS:** `data-demo-0.data-demo-headless...` resolves cleanly. Can you conclude Pod-0 is still the leader? What mechanism must answer that question?
8. **Accidental table drop:** all replicas synced a `DROP TABLE` transaction. Why doesn't adding another replica restore the old data? What backup/recovery capability is needed?
9. **Same zone:** three Pods sit on three nodes yet their PVCs share storage infrastructure in one zone. What failure modes remain shared risks?
10. **`RollingUpdate`:** the second Pod receives a new image and fails to become Ready. Why is manually deleting that Pod's PVC not a sensible first step?
11. **Snapshots:** why is a successful `VolumeSnapshot` insufficient to prove consistent multi-volume database restoration?
12. **Operator:** an operator reports all three Pods Healthy while replication lag is spiking and backups have failed for three days. Should you report HA/DR compliance? Which evidence is missing?

### Suggested Answers

- **Question 1:** Separate PVCs do not sync automatically; an application replication protocol/engine, member config, and data verification are needed.
- **Question 2:** Old node may still be writing, dual primaries/split-brain, multi-attach, or divergent data; requires fencing, role/quorum/term checks, and verified node/storage status.
- **Question 3:** Quorum is 3; 2 remaining is below majority 3 and lacks votes under the protocol.
- **Question 4:** Quorum of 2 is 2; losing 1 leaves 1, short of a majority.
- **Question 5:** PVCs default to `Retain`, so scaling up reattaches the ordinal's PVC; inspect `persistentVolumeClaimRetentionPolicy` and actual PVCs/PVs.
- **Question 6:** Insufficient; an open TCP port does not prove follower catch-up/consistency or query-serving eligibility.
- **Question 7:** No; DNS only identifies/locates addresses. The engine/cluster manager must identify the leader via a trusted protocol.
- **Question 8:** Replication faithfully reproduces logical mistakes; you need backups and point-in-time recovery prior to the drop transaction.
- **Question 9:** Zone/backend outage, shared misconfiguration, storage permissions/provisioning, and corruption; true failure-domain separation is needed.
- **Question 10:** Can destroy data needed to rejoin and ruin forensic/restore paths; check logs, probes, versions, and schemas first.
- **Question 11:** Apps have in-flight transactions and multiple volumes are not snapshotted atomically together; quiescing/checkpointing and app-consistent processes are needed.
- **Question 12:** Not yet; lag/consistency metrics, quorum/fencing evidence, recent restore-tested backups, and measured RPO/RTO are missing.

## 13. Pre-Deployment Checklist for Critical StatefulSet Data

| Question | Minimum evidence |
| --- | --- |
| Does StatefulSet assign identity properly? | Ordinals, headless Service, Pod DNS, selector, and ownerReferences |
| Are PVC mappings and retention policies right? | `volumeClaimTemplates`, `persistentVolumeClaimRetentionPolicy`, PVC/PV, StorageClass |
| Is replication actually running? | Cross-member write/read test, lag/log/LSN or relevant metrics |
| Is there valid leader election/consensus? | Membership/quorum, term/leader, health endpoints, and runbooks |
| Is fencing active when nodes go unreachable? | Tested node partition scenario; old writer cannot keep writing |
| Is the cluster spread across failure domains? | Pod/node/zone topology and actual storage backend |
| Do scale operations manage membership? | Join/remove/rejoin workflow, stale PVC handling, quorum confirmation |
| Are upgrades data-safe? | Version/schema compatibility, backups, leadership switchover, canarying |
| Do independent backups work? | Last backup, retention, immutable/offsite storage, encryption/keys |
| Have restores been drilled? | Clean-environment restore, integrity checks, read/write tests, measured RPO/RTO |
| Is observability present outside Kubernetes? | Engine metrics, replication lag, consensus, business errors |
| Are permissions and networks locked down? | Least-privilege RBAC, peer/client TLS, NetworkPolicy, Secret management |

**Operating principle:** every decision to promote, scale, delete a PVC, or force-delete a stateful Pod must evaluate **data protocols, quorum, fencing, and recoverability**, never just Ready Pod counts or `kubectl` command exit codes.

## 14. Lab Cleanup Without Losing Unintended Data

Once certain only disposable lesson data exists and you own namespace `stateful-lab`, inspect first:

~~~bash
kubectl -n stateful-lab get statefulset,service,pods,pvc
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
kubectl -n stateful-lab get statefulset data-demo -o yaml
~~~

**Never use `kubectl get all` as the sole inventory before cleanup** because it omits several resource types, notably PVCs in many contexts. Once confirmed the test data can be destroyed, delete the workload resources:

~~~bash
kubectl -n stateful-lab delete statefulset data-demo --ignore-not-found
kubectl -n stateful-lab delete service data-demo-headless --ignore-not-found
kubectl -n stateful-lab get pvc
~~~

PVCs may remain due to the Retain policy; that is normal. **Delete PVCs only after explicitly confirming no data needs to be kept**, since PVs/storage backends may be wiped under a `Delete` reclaim policy:

~~~bash
# RUN ONLY AFTER CONFIRMING ALL PVCS HOLD DISPOSABLE TEST DATA
kubectl -n stateful-lab delete pvc data-data-demo-0 data-data-demo-1 data-data-demo-2 --ignore-not-found
kubectl -n stateful-lab get pvc
kubectl delete namespace stateful-lab
~~~

If a `Delete` `persistentVolumeClaimRetentionPolicy` was used, PVCs may already have been deleted by the controller on scale/StatefulSet deletion. If storage uses `Retain`, PVs/backends may remain and require administrative cleanup. Never force-delete PVs, finalizers, or real volumes without verifying ownership and impact.

## Key Takeaways

**StatefulSet manages Pods with stable identity, ordered lifecycles, and per-ordinal PVC mappings; it does not automatically replicate data, elect leaders, enforce quorum, prevent split-brain, or back up and restore applications.** `replicas: 3` only tells the controller you want three Pods—not that three members are synchronized or that the system survives losing a node. Single-PVC persistence differs from cross-PVC replication; replication differs from backups; and an existing backup differs from a verified restore procedure. When deploying critical stateful workloads, design **engine replication/consensus, fencing, storage/failure domains, role-accurate readiness, backup/restore, monitoring, and incident runbooks** together. Only after testing these layers under controlled failure scenarios can you genuinely assess data reliability and real recoverability.
