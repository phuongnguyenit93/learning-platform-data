# Handling DaemonSets, Static Pods, and Ephemeral Data During Node Maintenance

> **Chapter:** Node Operations
>
> **Context:** Kubernetes operates on desired state: controllers and kubelet attempt to maintain workloads, but each Pod type has a different lifecycle model. When taking a node out of service for maintenance, you must understand which Pods can be relocated, which remain bound to the node, and which data will disappear when Pods are replaced.

## 1. Practical Challenges When Maintaining a Node

Suppose node `worker-03` hosts:

- Three `checkout-api` application Pods belonging to a Deployment, one of which has an `emptyDir` volume containing temporary processing files.
- One `log-agent` Pod belonging to a DaemonSet, collecting local node logs.
- One `storage-plugin` Pod belonging to a DaemonSet, providing node-level CSI components.
- Possibly **static Pods** created directly by kubelet on the node from local manifests, such as control-plane components on a kubeadm-managed node.

The operator needs to upgrade the OS and plans to run:

~~~bash
kubectl drain worker-03 --ignore-daemonsets
~~~

The command may fail to complete because of application Pods with `emptyDir`, controller-less Pods, or a PodDisruptionBudget (PDB) disallowing eviction. Even when drain completes, DaemonSet Pods and static Pods can still be present. When the node actually shuts down, those Pods stop too; the "drained" message **does not mean every process on the node was moved elsewhere**.

Three independent questions must be answered:

1. **Who manages the Pod?** Deployment/StatefulSet/Job, DaemonSet, kubelet as a static Pod, or a manually created Pod?
2. **Where can the Pod be terminated and recreated?** Controllers, the scheduler, the Eviction API, PDBs, node constraints, and volumes govern this.
3. **What data survives after a Pod is replaced or a node undergoes maintenance?** `emptyDir`, container writable layers, `hostPath`, local PersistentVolumes, and network storage each have different lifecycles.

**Lesson objective:** plan and execute safe node maintenance, understand why `kubectl drain` treats DaemonSets/static Pods differently from regular workloads, quantify ephemeral data risks, and verify system recovery after maintenance.

## 2. Four Pod Categories to Distinguish

| Pod Type | Who creates and maintains it? | Binding to node | When `kubectl drain` runs |
|---|---|---|---|
| Deployment/ReplicaSet Pod | API controller, scheduler, and kubelet | Usually recreatable on another node if eligible | Normally requested for eviction; may be blocked by PDB or other conditions |
| StatefulSet/Job Pod | Respective controller, scheduler, and kubelet | May be constrained by volumes, hostname, affinity | Normally requested for eviction, though replacement Pods may fail to schedule/mount |
| **DaemonSet Pod** | DaemonSet controller creates Pods for eligible nodes | Designed to run one instance per matching node | `drain` refuses by default without `--ignore-daemonsets`; when ignored, Pods stay on the node |
| **Static Pod** | Node kubelet reads static manifests | Directly bound to the node and local config | `drain` cannot delete static Pods via API; mirror Pods are not API-controllable objects |
| Manually created Pod without controller | User/API client | May have node constraints; not auto-recreated | `drain` may refuse unless `--force` is used; deleted Pods do not self-recreate |

"Having a controller" is an important distinction, yet insufficient on its own to guarantee safety. A Deployment with a strict `nodeSelector`, a StatefulSet using a local PV, or a Job depending on data that exists only on the old node may fail to recover after eviction.

### 2.1. Drain Processing Flow

~~~mermaid
flowchart TD
    A["Prepare node maintenance"] --> B["Cordon: mark node<br/>unschedulable"]
    B --> C["List Pods on node"]
    C --> D{"Classify Pods"}
    D --> E["Pods managed by<br/>standard controllers"]
    D --> F["DaemonSet Pod"]
    D --> G["Static / mirror Pod"]
    D --> H["Pod without controller"]
    E --> I{"Eviction / PDB /<br/>ephemeral data allowed?"}
    I -- "Yes" --> J["Evict Pod; controller<br/>creates/replaces as needed"]
    I -- "No" --> K["Drain waits or stops;<br/>resolve blocker"]
    F --> L["Skipped only when<br/>--ignore-daemonsets is set"]
    G --> M["Cannot be deleted via API;<br/>handle per kubelet/node"]
    H --> N["Needs manual handling;<br/>--force may permit deletion"]
    J --> O["Verify replacement Pod<br/>Ready, data, and SLIs"]
    L --> P["Node may still hold<br/>DaemonSet/static Pods"]
    M --> P
    N --> O
    O --> Q["Perform actual maintenance and<br/>verify afterward"]
    P --> Q
~~~

This is a conceptual view, not a substitute for exact `kubectl` behavior per version. When diagnosing a specific incident, prioritize reading the exact output from the drain command, Pod statuses, and cluster Events.

## 3. Inventorying Pods on the Node Before Any Action

Start with read-only commands. Replace all `<TEN_NODE>`, `<NAMESPACE>`, and `<TEN_POD>` placeholders with real values before running.

~~~bash
kubectl get nodes -o wide
kubectl describe node <TEN_NODE>
kubectl get pods -A --field-selector spec.nodeName=<TEN_NODE> -o wide
kubectl get pdb -A
~~~

`kubectl get pods -A --field-selector spec.nodeName=...` identifies Pods currently recorded on the node in the API, including application Pods, DaemonSets, and mirror Pods if kubelet created mirror entries. Never conclude a node has no running processes simply because an API query returns empty: kubelet issues, network partitions, or API server unavailability can delay observation data.

To inspect which controller manages a Pod:

~~~bash
kubectl -n <NAMESPACE> get pod <TEN_POD> -o yaml
kubectl -n <NAMESPACE> describe pod <TEN_POD>
~~~

Check:

- `metadata.ownerReferences`: `kind: DaemonSet`, `ReplicaSet`, `StatefulSet`, or `Job`.
- `spec.nodeName`: node currently assigned to execute the Pod.
- `spec.volumes` and `containers[].volumeMounts`: ephemeral data, local storage, and mounts that will be affected.
- `status.conditions`, especially `Ready`, and container termination states.
- `metadata.annotations`: mirror Pod indicators such as `kubernetes.io/config.mirror` or `kubernetes.io/config.source: file` if created by kubelet.

**Note on ownerReferences:** A Deployment Pod usually has a ReplicaSet as its direct owner, which in turn is owned by a Deployment; not seeing `kind: Deployment` in a Pod's `ownerReferences` is normal.

Additional identification commands:

~~~bash
kubectl get daemonsets -A -o wide
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get pod <TEN_POD> -o yaml
~~~

A static Pod typically has a mirror Pod named with the node name suffix and lacks a Deployment/DaemonSet `ownerReference`. **Not every Pod missing an `ownerReference` is a static Pod**; check annotations and kubelet configuration sources if you have node administrative access.

## 4. DaemonSets: Why Doesn't Drain Relocate Them?

### 4.1. DaemonSets Are Built to Be Node-Bound

A DaemonSet ensures one Pod runs on every matching node or subset of nodes, governed by selectors, affinity, and taints/tolerations. Common cases:

- CNI agents providing Pod networking on each node.
- CSI node plugins handling volume mount/unmount.
- `kube-proxy` or equivalent dataplane components.
- Log/metrics/trace collectors running close to node resources.
- Node security, hardware device, or monitoring agents.

When maintaining `worker-03`, the goal is typically to **stop serving application workloads on that node** and later return the node to the cluster. There is no "replacement DaemonSet Pod on another node" for `worker-03`: other nodes already have their own DaemonSet Pods.

The DaemonSet controller adds special tolerations to handle node conditions, allowing matching Pods to run even on nodes marked unschedulable. Hence `kubectl cordon` does not remove DaemonSet Pods.

### 4.2. What Exactly Does `--ignore-daemonsets` Mean?

When drain encounters DaemonSet Pods, it typically needs:

~~~bash
kubectl drain <TEN_NODE> --ignore-daemonsets
~~~

The `--ignore-daemonsets` flag **allows drain to ignore DaemonSet Pods** during processing; it **does not delete** and **does not relocate** DaemonSet Pods. DaemonSet Pods can remain Running on the cordoned node until maintenance stops the node or kubelet.

Do not confuse:

| Action | DaemonSet Pod on the node |
|---|---|
| `kubectl cordon` | Normally continues running |
| `kubectl drain` without `--ignore-daemonsets` | Can halt with an error asking to ignore DaemonSets |
| `kubectl drain --ignore-daemonsets` | DaemonSet Pods are skipped, not deleted by drain |
| Node maintenance/reboot | DaemonSet Pods stop when runtime/node stops; when the node returns, kubelet/controller converge per config |
| Manually deleting a DaemonSet Pod | DaemonSet controller can recreate the Pod on eligible nodes; risks breaking agents mid-maintenance |

**Why not delete DaemonSet Pods to "clean the node"?** CNI, CSI, and logging agents may be needed for the rest of the drain: stopping network/storage plugins before workload eviction can break connectivity and volume detachment. Evaluate real dependencies and follow vendor/add-on runbooks.

### 4.3. Reading DaemonSet Status

~~~bash
kubectl get daemonsets -A -o wide
kubectl -n kube-system describe daemonset <TEN_DAEMONSET>
kubectl -n kube-system get pods -o wide
~~~

Key DaemonSet fields:

- `DESIRED`: number of nodes determined to need the DaemonSet Pod.
- `CURRENT`: number of nodes that have a Pod managed by the DaemonSet.
- `READY`: number of nodes with a Ready DaemonSet Pod.
- `AVAILABLE`: number of DaemonSet Pods counted available by the controller.
- `UP-TO-DATE`: number of Pods running the current Pod template.

DaemonSet Pod counts can fluctuate during node additions/removals, label/taint changes, or DaemonSet rollouts. Never use "DaemonSet Ready on remaining nodes" to prove the agent on the maintained node finished flushing local data: check flushing and acceptable log/metric loss separately.

### 4.4. Special Attention for Agents with Buffered Data

A log collector may buffer on `emptyDir` or `hostPath`. When a node reboots:

- Buffers in `emptyDir` of a recreated Pod can be lost.
- Buffers on `hostPath` may survive a reboot on the same machine, yet do not move to another node and can be lost on reimaging/disk replacement.
- If the output backend is temporarily unreachable, evaluate flush and retry capabilities before shutting down the node.
- An agent may lose power abruptly during an unplanned outage even if maintenance was originally scheduled cleanly.

Understand `at-most-once`, `at-least-once`, and deduplication tolerance in your actual log/telemetry pipeline. A successful drain does not guarantee all logs reached the backend.

## 5. Static Pods and Mirror Pods: Managed Directly by Kubelet

### 5.1. How Do Static Pods Differ from Regular Pods?

A **static Pod** is managed by kubelet on a node from a local manifest or static configuration, **not created by standard Deployment/DaemonSet controllers**. Kubelet attempts to run the Pod per the manifest whenever possible, even if the API server is down, because the source of truth resides on kubelet.

In some kubeadm clusters, control-plane components like `kube-apiserver`, `kube-controller-manager`, `kube-scheduler`, and sometimes `etcd` run as static Pods. However, managed/cloud clusters may manage the control plane differently; never infer architecture solely from node names.

Kubelet typically creates a **mirror Pod** in the Kubernetes API so static Pod status can be viewed via `kubectl get pods`. The mirror Pod reflects the static Pod, but modifying or deleting the mirror Pod through the API **is not** a way to alter the manifest running on the node. Kubelet can recreate the mirror Pod.

### 5.2. Why Doesn't Drain Delete Static Pods?

`kubectl drain` works via the Kubernetes API and Eviction API for Pods manageable through that mechanism. Static Pods belong to kubelet and local manifests; mirror Pods are not workloads directly controllable via API server deletion/eviction.

Consequently:

- `kubectl drain` **does not delete mirror Pods** and does not stop static Pods via the Eviction API.
- `--ignore-daemonsets` only skips DaemonSets; it does not turn static Pods into regular Pods.
- `--force` in `kubectl drain` does not make mirror Pods deletable through the API.
- When the node actually stops/reboots, static Pods on that node stop; once kubelet returns and manifests still exist, kubelet resumes running them.

This has major consequences on control-plane nodes: maintaining one node may temporarily drop an API server instance; maintaining multiple nodes simultaneously can break `etcd` quorum or control-plane availability.

### 5.3. Locating Static Pod Configuration Sources

On a node with administrative access, check kubelet configuration, specifically `staticPodPath`. In many kubeadm setups, the path is `/etc/kubernetes/manifests`, though **never assume every cluster uses this path**.

Example inspection commands when logged into an authorized node:

~~~bash
sudo grep -n 'staticPodPath' /var/lib/kubelet/config.yaml
sudo ls -la /etc/kubernetes/manifests
~~~

The second command is meaningful only if manifests actually reside there. Node access must follow organizational access policies. Do not edit or move files in the static Pod directory just to inspect: kubelet immediately picks up changes and recreates critical components.

**Static Pod limitations:** Because kubelet manages them outside standard controllers, static Pods cannot reference other API objects the way regular Pods do, such as `ServiceAccount`, `ConfigMap`, or `Secret`. For control-plane components, credentials/certificates are normally supplied via node configuration or files per the distribution's setup. Do not mechanically apply Deployment manifests as static Pods.

### 5.4. Maintaining Control-Plane Nodes Requires Different Steps from Worker Nodes

For nodes hosting control-plane static Pods, verify beforehand:

1. How many control-plane replicas exist and which nodes host them?
2. If running etcd, does the cluster have quorum and are remaining members healthy?
3. Can the load balancer/API endpoint route cleanly when one API server instance stops?
4. Are there valid backups/snapshots and recovery plans for etcd/critical storage?
5. Does the provider or distribution mandate a specific node upgrade, certificate rotation, or control-plane failover sequence?

Never treat `kubectl drain` as a complete procedure for a control-plane node. It handles relocating evictable Pods, **not quorum safety, backups, or static Pod lifecycles**.

## 6. Ephemeral Data: Understand Lifecycles Before Evicting

### 6.1. What Is `emptyDir`?

An `emptyDir` volume is created when a Pod is assigned to a node, providing a directory dedicated to that Pod. It can hold temporary files, caches, scratch exchange space between containers, or intermediate data.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: temp-worker
  namespace: batch
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir: {}
~~~

Key properties:

- **Container restarts within the same Pod** normally preserve `emptyDir`; data persists for the Pod's lifecycle on the node.
- **Pod deleted/evicted and a new Pod created**: the new Pod gets a fresh `emptyDir`, without data from the previous Pod.
- **Node data loss or node replacement/reimaging**: `emptyDir` cannot be relied upon for recovery.
- `emptyDir` is not a backup, does not replicate across nodes, and has no data migration mechanism during drain.
- `medium: Memory` can be used for a tmpfs-backed area; data is lost when the Pod terminates and consumes actual memory.

Do not take the word "empty" to mean the directory stays empty while the Pod runs. It can hold gigabytes of data needed by an active request/job; kubelet has no way of knowing whether the application can regenerate that data.

### 6.2. Disk-Backed vs. Memory-Backed `emptyDir`

| Declaration | Storage location | Risk during maintenance |
|---|---|---|
| `emptyDir: {}` | Node ephemeral storage per kubelet/runtime config | Data lost when Pod is deleted/replaced; consumes node disk space |
| `emptyDir: {medium: Memory}` | RAM-backed tmpfs | Lost when Pod terminates; can contribute to memory pressure/OOM |
| `emptyDir` with `sizeLimit` | Configured size limit; enforcement depends on storage type and resources | Limit does not make data durable or replace backups |
| Container writable layer | Write layer of a **container instance** | Can be lost on container restart/recreate even while the Pod survives |
| `hostPath` | Host node directory/file | May survive on the same node after Pod deletion, yet does not migrate; security and node-coupling risks |
| Local PersistentVolume | Local data with PV/PVC and node affinity | Pod may fail to schedule on another node; does not auto-replicate/migrate |
| Network/CSI PersistentVolume | Durable backend per StorageClass/driver | Can attach on another node if access mode, topology, and driver allow; requires checking detach/attach and recovery |
| Projected ConfigMap/Secret volume | Content populated from API objects by kubelet | Recreated from source objects; not for storing application data |

`hostPath` and local PVs **are not `emptyDir`**. The `--delete-emptydir-data` flag does not handle backing up `hostPath` data or the node-affinity constraints of local PVs.

### 6.3. How to Check Whether a Pod Uses `emptyDir`

Before maintenance, inspect the manifests of Pods on the node:

~~~bash
kubectl -n <NAMESPACE> get pod <TEN_POD> -o yaml
kubectl -n <NAMESPACE> describe pod <TEN_POD>
~~~

Under `spec.volumes`, look for:

~~~yaml
volumes:
  - name: cache
    emptyDir:
      sizeLimit: 2Gi
  - name: scratch-in-memory
    emptyDir:
      medium: Memory
      sizeLimit: 128Mi
~~~

Then match against `containers[].volumeMounts` to see which paths the application writes to; one Pod may use multiple volumes for distinct purposes.

If important files reside in `/tmp` or another application-chosen path, determine whether it maps to the container writable layer, an `emptyDir`, or another volume. Looking only at the `/tmp` directory name is insufficient to know how data is stored.

### 6.4. Classifying Data Before Accepting Loss

| Data type | Examples | Safe to delete on drain? | Appropriate measure |
|---|---|---|---|
| Regenerable cache | Download cache, build cache | Yes, if warm-up latency impact is acceptable | Measure cold-start, capacity, and post-restart latency |
| Temporary in-flight request files | Partial uploads, transcoding temp files | Only if retries/checkpoints exist or request loss is acceptable | Graceful shutdown, completion/in-flight retries |
| Long-running job checkpoints | Computation progress, internal offsets | No, unless persisted durably | Sync to PVC/object storage/DB prior to eviction |
| Local-only user sessions | Session files, state tokens | Usually unsafe to lose | Store sessions externally or design statelessly |
| Unsent log/metric buffers | Node agent queues | Depends on acceptable data loss target | Flush, durable buffering, and exporter checks |
| Database / local PV data | Database files, WAL | Never treat as disposable temporary data | Quorum, replicas, snapshots, fencing, and dedicated migration |

Classify according to **RPO** (acceptable data loss) and **RTO** (acceptable recovery time). Without regeneration, checkpointing, or backups, accepting `emptyDir` deletion can mean losing business data.

## 7. `kubectl drain` Flags That Commonly Cause Misunderstandings

~~~bash
kubectl drain <TEN_NODE> --ignore-daemonsets --timeout=15m
~~~

This command marks the node unschedulable and attempts to evict eligible Pods via the Eviction API. However, outcomes depend on Pod types, PDBs, storage, and ephemeral data. Evaluate these flags carefully:

| Flag | Actual effect | Risks/limitations |
|---|---|---|
| `--ignore-daemonsets` | Skips DaemonSet Pods during drain | DaemonSets continue running on the node and are not relocated |
| `--delete-emptydir-data` | Allows deleting/evicting Pods using `emptyDir` even though volume contents will be lost | Does not back up data; does not solve hostPath/local PV issues |
| `--force` | Allows drain to proceed when certain controller-less Pods exist | Manual Pods may be deleted without recreation; does not bypass PDBs |
| `--disable-eviction` | Uses DELETE instead of the Eviction API | Can bypass PDB protections; risks dropping healthy replicas |
| `--grace-period=<seconds>` | Adjusts Pod deletion grace period, depending on invocation | May shorten time to finish requests or flush data |
| `--timeout=<duration>` | Caps how long the command waits for drain completion | Timing out does not roll back already-evicted Pods |
| `--ignore-daemonsets` + `--delete-emptydir-data` | Skips DaemonSets and accepts losing `emptyDir` on evicted Pods | **Does not delete DaemonSet/static Pods**, nor preserve any ephemeral data |

**Do not blindly stack every flag onto a drain command.** If drain stops because of `emptyDir`, that is a signal to verify whether data loss is safe—not an error to "fix" with a flag before inspecting the workload.

### 7.1. Failed Drains Can Leave Partial Intermediate State

When `kubectl drain` returns an error or hits `--timeout`:

- The node may already be cordoned and remain `SchedulingDisabled`.
- Some Pods may have been successfully evicted while others stay on the node.
- Controllers may be creating replacement Pods on other nodes.
- PDBs, quotas, or scheduling constraints may be blocking the rest.
- DaemonSets and mirror/static Pods remain as designed.

Therefore **never assume drain is an atomic transaction with rollback**. Inspect current state, decide whether to continue or abort maintenance, and if aborting, `uncordon` only after confirming the node is ready and Pods/SLIs have recovered.

### 7.2. A PDB Is Not a Data Backup

A PDB protects healthy Pod counts against intentional evictions through the Eviction API. It does not know whether `emptyDir` contents are valuable, does not ensure replacement Pods can schedule, and cannot save data if a node fails.

If only one replica is running with PDB `minAvailable: 1`, drain may be blocked. If no PDB exists or a PDB permits eviction, ephemeral data can still be lost. Always check both **availability** and **data durability**.

## 8. Safe Node Maintenance Runbook

### Phase 1 — Confirm Scope and Baseline Conditions

Before changing anything:

1. Confirm whether the node is a worker or control plane; check for static Pods or etcd members.
2. Record all Pods on the node, controller kinds, replica counts, namespaces, and roles.
3. Identify system DaemonSets that must remain running until workload relocation finishes.
4. List Pods using `emptyDir`, `hostPath`, or local PVs; verify data-loss tolerance and checkpoints with owners.
5. Check PDBs, Ready Pod counts, topology spread, quotas, taints, affinity, and capacity on other nodes.
6. Check observability systems: HTTP/gRPC SLIs, logs, metrics, queue lag, and storage monitoring.
7. Identify who is authorized to approve data-loss risks and abort criteria.

A read-only command set:

~~~bash
kubectl get node <TEN_NODE> -o wide
kubectl describe node <TEN_NODE>
kubectl get pods -A --field-selector spec.nodeName=<TEN_NODE> -o wide
kubectl get pdb -A
kubectl get daemonsets -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

If it is a control-plane node, add quorum/control-plane availability checks per your distribution docs; **do not** apply a worker-node runbook verbatim to a single-instance control plane.

### Phase 2 — Prepare Data and Applications

For each Pod with `emptyDir`:

- Determine which files are purely caches versus checkpoints, temporary uploads, sessions, or unsynced results.
- For data that must be kept, finish jobs, drain requests, flush buffers, or back up to durable storage prior to Pod eviction.
- Verify backups/copies are restorable; never treat an untested copy as a fallback.
- For shutdown-sensitive applications, inspect `terminationGracePeriodSeconds`, `SIGTERM` handling, preStop hooks, and readiness.
- Budget for cold start/cache warm-up time on other nodes.
- For local PVs or stateful storage, follow storage migration/fencing procedures rather than relying on `--delete-emptydir-data`.

For DaemonSets, inspect collector buffers, CNI/CSI dependencies, and post-reboot startup; for monitoring agents, note the expected telemetry blind spot.

### Phase 3 — Controlled Cordon Then Drain

`kubectl drain` automatically marks the node unschedulable, though separating `cordon` first helps clearly observe maintenance state:

~~~bash
kubectl cordon <TEN_NODE>
kubectl get node <TEN_NODE>
kubectl drain <TEN_NODE> --ignore-daemonsets --timeout=15m
~~~

The final command **may intentionally stop** if Pods have `emptyDir`. In that case, identify the affected Pods and data types before deciding to add `--delete-emptydir-data`.

Only after confirming all `emptyDir` data on Pods to be evicted can be safely lost:

~~~bash
kubectl drain <TEN_NODE> --ignore-daemonsets --delete-emptydir-data --timeout=15m
~~~

Also inspect controller-less Pods. **Do not** add `--force` before determining who will recreate the Pod and whether it holds critical data or traffic.

### Phase 4 — Observe During Workload Relocation

~~~bash
kubectl get pods -A --field-selector spec.nodeName=<TEN_NODE> -o wide
kubectl get nodes -o wide
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

Concurrently monitor replacement Pods on other nodes:

- Did the scheduler place them on suitable nodes with sufficient resources?
- Does readiness meet serving criteria?
- Did PVCs attach to the new node without violating access modes or topology?
- Does the Service have healthy endpoints, and are request error rates and latency within thresholds?
- Have apps finished in-flight requests and written checkpoints?

When drain finishes, DaemonSet/static Pods may still remain. **Never claim a node is empty** purely from `node drained`; inspect remaining Pods and confirm they match expectations.

### Phase 5 — Actual Maintenance

Depending on the platform, maintenance may involve OS/kernel updates, disk replacement, node replacement, or rebooting. This requires a dedicated cloud/on-prem runbook, machine access, and cluster HA awareness.

If the node hosts control-plane static Pods, follow control-plane sequencing and safeguard quorum; if it hosts local PVs, decide whether the node will return or data must be migrated. Never treat a temporarily unreachable node as safe for mounting the same stateful volume elsewhere.

### Phase 6 — Return the Node to Service

After the node boots and passes health checks:

~~~bash
kubectl get node <TEN_NODE> -o wide
kubectl describe node <TEN_NODE>
kubectl get pods -A --field-selector spec.nodeName=<TEN_NODE> -o wide
kubectl get daemonsets -A -o wide
~~~

Verify CNI/CSI/log/metrics DaemonSets on the node are Ready, networking/volumes work, and required static Pods are serving again. Only when the node is truly eligible to accept workloads:

~~~bash
kubectl uncordon <TEN_NODE>
kubectl get nodes -o wide
~~~

Continue monitoring SLIs, latency, error rates, Ready replicas, application data, and disk/memory consumption afterward. If a node is replaced rather than returning, follow decommissioning procedures to clean up Pods, PVs, the Node object, and local data appropriately.

## 9. Diagnosing Common Drain Scenarios

| Symptom | Possible cause | Evidence-based remediation |
|---|---|---|
| Drain reports it cannot delete DaemonSet Pods | Missing `--ignore-daemonsets` | Confirm DaemonSets are expected node agents, then ignore them; do not manually delete agents |
| Drain refuses due to local storage | Pod uses `emptyDir` and data loss is not yet accepted | Inspect volume contents; checkpoint/flush; use `--delete-emptydir-data` only when safe |
| Drain refuses due to unmanaged Pod | Manually created Pod or unrecognized controller | Verify owner and recreation plan; avoid `--force` without a plan |
| Drain waits on PDB | Not enough healthy Pods to allow further eviction | Fix unhealthy Pods/capacity; inspect `disruptionsAllowed`; do not casually remove PDBs |
| Drain succeeds yet Pods remain on node | DaemonSet or static/mirror Pods skipped by design | Verify Pod types; prepare node shutdown per dedicated runbook |
| New Pod Pending after drain | Taint, affinity, quota, insufficient resources, or volume node affinity | Read `kubectl describe pod` and FailedScheduling Events |
| Application lost files after Pod replacement | Data stored in `emptyDir` or container writable layer | Restore from durable source, add checkpointing, or design statelessly |
| Pod with local PVC won't run elsewhere | Local PV bound to the old node | Follow storage migration/restore plan; do not "fix" with emptyDir flags |
| Control-plane static Pod lost after editing manifest | Kubelet read altered or deleted static config | Restore manifest per control-plane procedure, check quorum |
| Node Ready yet app lost connectivity | CNI/CSI DaemonSet not Ready or backend unstable | Inspect node agents, Events, EndpointSlices, network/storage |
| Drain timed out and node remains SchedulingDisabled | Drain cordoned and completed only partially | Assess state, continue or safely abort maintenance; uncordon when appropriate |
| Logs have gaps after reboot | Log agent had unflushed buffers or used ephemeral storage | Review durability policies, buffering, and telemetry backend |

### 9.1. Distinguishing Node Issues from Replacement Pod Startup Failures

If a new Pod reports `CreateContainerConfigError`, `ImagePullBackOff`, `FailedMount`, `CrashLoopBackOff`, or `FailedScheduling`, resolve the specific cause of that state; do not continue draining other nodes while the workload has not yet recovered. A PDB only protects against certain evictions—it does not fix Deployment configs, registries, networks, or storage.

### 9.2. Is a DaemonSet Pod Using `emptyDir` Deleted by `--delete-emptydir-data`?

**No, if the DaemonSet Pod is skipped by `drain --ignore-daemonsets`.** The `--delete-emptydir-data` flag only permits deleting/evicting Pods selected for eviction that use `emptyDir`; it does not change the fact that DaemonSet Pods are ignored.

However, when the node **actually reboots or gets replaced**, DaemonSet Pods and their ephemeral buffers can still be disrupted or lost. Perform two independent assessments: what the drain command does, and what node maintenance does.

## 10. Multi-Workload Node Analysis Example

Suppose node `worker-03` has the following inventory:

| Pod | Managing source | Volume | Drain impact |
|---|---|---|---|
| `orders/checkout-api-xxx` | ReplicaSet via Deployment | `emptyDir` holding regenerable cache | Can evict if cache loss is acceptable; new Pod needs warm-up |
| `jobs/video-encoder-yyy` | Job | `emptyDir` holding 80%-complete transcode file | Unsafe to evict until checkpointed or rerun is accepted |
| `kube-system/cni-agent-zzz` | DaemonSet | `hostPath` and local runtime dirs | Ignored by drain; stops only when node stops |
| `observability/log-agent-aaa` | DaemonSet | `emptyDir` log buffer | Ignored by drain; flush/ensure RPO before reboot |
| `databases/orders-db-0` | StatefulSet | Node-bound Local PV | Pod may not recover on another node; requires storage plan |
| `kube-system/kube-apiserver-node` | Static Pod (if control plane node) | Local manifests and certs | Cannot be evicted via API; needs separate control-plane maintenance |

All involve "local data," yet the decisions differ. Caches can be lost if cold starts are tolerable; uncheckpointed transcodes must be handled; log buffers need exporter verification; local PVs need storage migration. **A single `--delete-emptydir-data` choice cannot substitute for all of these evaluations.**

### 10.1. Recommended Sequence in the Example

1. Read PDB/replica states and verify capacity on other nodes; do not start with a shutdown.
2. Wait for or checkpoint the transcoding job; check whether retries are idempotent.
3. Confirm checkout cache loss causes only performance impact and is acceptable within SLO.
4. Ensure the log agent ships remaining buffered data per pipeline mechanics.
5. Separate the local PV problem from standard drain; recover/migrate via storage procedures.
6. If control-plane static Pods exist, verify quorum and HA; follow the control-plane runbook.
7. Drain evictable apps, check endpoints and SLIs, and only then reboot.
8. After reboot, verify CNI/CSI/metrics/log DaemonSets and static Pods before uncordoning.

## 11. Safe Lab Exercise: Observing `emptyDir` Lifecycle

**Goal:** prove that `emptyDir` persists across container restarts within a Pod's life, but is not carried over to a new Pod of the same Deployment. This lab does not drain nodes and does not modify system DaemonSets/static Pods.

**Prerequisites:** permissions to create a namespace/Deployment in a practice cluster; registry allowing `busybox:1.36` or an approved BusyBox equivalent.

### Step 1 — Create an Isolated Manifest

Save as `lab-emptydir.yaml` on your practice machine:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-node-maintenance
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: scratch-demo
  namespace: lab-node-maintenance
spec:
  replicas: 1
  selector:
    matchLabels:
      app: scratch-demo
  template:
    metadata:
      labels:
        app: scratch-demo
    spec:
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c", "while true; do sleep 60; done"]
          volumeMounts:
            - name: scratch
              mountPath: /scratch
      volumes:
        - name: scratch
          emptyDir: {}
~~~

Deploy and wait for the Pod to become ready:

~~~bash
kubectl apply -f lab-emptydir.yaml
kubectl -n lab-node-maintenance rollout status deployment/scratch-demo --timeout=120s
kubectl -n lab-node-maintenance get pods -l app=scratch-demo -o wide
~~~

### Step 2 — Write Data into `emptyDir`

Get the newly created Pod name and substitute `<POD_CU>`:

~~~bash
kubectl -n lab-node-maintenance exec <POD_CU> -- touch /scratch/temporary-marker
kubectl -n lab-node-maintenance exec <POD_CU> -- ls -l /scratch/temporary-marker
kubectl -n lab-node-maintenance get pod <POD_CU> -o jsonpath='{.metadata.uid}{"\n"}'
~~~

Record the Pod UID and confirm the marker file exists. This is harmless lab sample data.

### Step 3 — Replace the Pod, Not the Deployment

Delete only the Pod in the lab namespace:

~~~bash
kubectl -n lab-node-maintenance delete pod <POD_CU>
kubectl -n lab-node-maintenance get pods -l app=scratch-demo -w
~~~

Press Ctrl+C to exit watch mode. The Deployment will create a new Pod to maintain `replicas: 1`. Once the new Pod is Ready, get its name `<POD_MOI>`:

~~~bash
kubectl -n lab-node-maintenance get pods -l app=scratch-demo -o wide
kubectl -n lab-node-maintenance get pod <POD_MOI> -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n lab-node-maintenance exec <POD_MOI> -- ls -la /scratch
~~~

Expected result: the new Pod UID differs from the old UID; `/scratch/temporary-marker` is gone, because `emptyDir` was tied to the old Pod's lifecycle. If the new Pod is not Ready or fails image pull, inspect Events before concluding lab results.

**Key takeaway:** `kubectl delete pod` in this lab simulates replacement Pod creation; it is **not** a test of the Eviction API or PDBs. Conclusions apply strictly to `emptyDir` lifecycle when a Pod is replaced.

### Step 4 — Read-Only DaemonSet Observation

Do not delete system Pods; observe only:

~~~bash
kubectl get daemonsets -A -o wide
kubectl -n kube-system get pods -o wide
~~~

Select an existing DaemonSet your account is allowed to view:

~~~bash
kubectl -n <NAMESPACE> describe daemonset <TEN_DAEMONSET>
kubectl -n <NAMESPACE> get pod <TEN_POD_DAEMONSET> -o yaml
~~~

Identify `ownerReferences.kind: DaemonSet`, `spec.nodeName`, and the volumes used by the agent. Answer: why won't this Pod be relocated to another node when using `--ignore-daemonsets`?

### Step 5 — Observe Static Pods If Present in the Cluster

If the cluster has mirror Pods for static Pods and you have read permissions:

~~~bash
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get pod <TEN_POD_NGHI_LA_STATIC> -o yaml
~~~

Look for the `kubernetes.io/config.mirror` annotation or related metadata. Not seeing static Pods in a managed cluster **is not a lab error**; the platform may manage the control plane outside the cluster scope accessible to you. Never attempt to delete mirror Pods or edit static Pod manifests just to "generate proof."

### Step 6 — Clean Up the Lab Namespace

Only after confirming this namespace was created solely for this lab and holds no other resources to keep:

~~~bash
kubectl delete namespace lab-node-maintenance
~~~

### Completion Criteria

- Can distinguish old vs. new Pod UIDs and explain why `emptyDir` is empty in the new Pod.
- Can distinguish ReplicaSet-managed Pods from DaemonSet-managed Pods via `ownerReferences`.
- Can explain that `--ignore-daemonsets` only skips rather than relocates DaemonSet Pods.
- Understands why static Pod mirror Pods cannot be controlled via the API server.
- Can classify ephemeral data that may be lost vs. data requiring checkpointing before drain.

## 12. What to Measure After Maintenance

The job is finished when workloads and services are genuinely stable, not merely when the CLI exits with `0`.

| Item | Signals to check | Why |
|---|---|---|
| Node | `Ready`, memory/disk/network conditions, reboot history | Is the node eligible to accept workloads? |
| DaemonSets | Desired/Ready/Available and Pods on the maintained node | Have CNI/CSI/telemetry agents recovered? |
| Static Pods | Mirror Pod status, kubelet, control-plane health/quorum | Are critical components on the node running again? |
| Deployment/StatefulSet | Ready replicas, rollout status, Pending, Events | Have replacement Pods converged to desired state? |
| Service networking | EndpointSlices, DNS, live connectivity | Can clients reach backends? |
| Storage | PVC/PV binding, mounts, data and volume-using apps | Was any data or data access lost? |
| Ephemeral data | Checkpoints, retries, exports to durable storage, log buffers | Was any data left behind/lost? |
| Users | Request success, latency, timeouts, critical transactions | Has availability returned to target thresholds? |

General read-only verification commands:

~~~bash
kubectl get nodes -o wide
kubectl get daemonsets -A -o wide
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

These commands only provide the Kubernetes view. Cross-check application metrics/logs/traces, health checks, and RPO/RTO. If a logging agent stopped during reboot, a gap in telemetry may reflect the collection outage itself rather than confirming zero events occurred.

## 13. Self-Check Scenarios

**Scenario A — DaemonSet remains after drain:** After `kubectl drain node-a --ignore-daemonsets` succeeds, the CNI Pod still appears on `node-a`.

**Explanation:** expected by design. Drain skips DaemonSet Pods; when the node stops, the CNI Pod on that node stops as well. After the node returns, verify the CNI agent is healthy before accepting workloads.

**Scenario B — Drain blocked by `emptyDir`:** A Job Pod still holds checkpoint files in `emptyDir`, and drain warns it refuses to delete local data.

**Explanation:** do not add `--delete-emptydir-data` until checkpoints are durably saved, the job completes, or the owner accepts rerunning/losing data within RPO.

**Scenario C — Static Pod remains after drain:** Mirror Pod `kube-apiserver-node-a` still shows even though the node is drained.

**Explanation:** static Pods are controlled by kubelet, and mirror Pods are not objects managed by the Eviction API. Follow the control-plane procedure; never delete the mirror Pod expecting to stop that component.

**Scenario D — New Pod using local PVC is Pending:** After drain, a StatefulSet creates a new Pod, but the scheduler reports a node affinity conflict with the local PV.

**Explanation:** the PV is bound to the old node; `--delete-emptydir-data` does not relocate local PVs. A storage/node plan or verified data restore is required.

**Scenario E — Log buffer lost after reboot:** A log-agent DaemonSet uses `emptyDir` as a buffer; drain skipped it, yet rebooting erased unshipped logs.

**Explanation:** skipping DaemonSets during drain does not protect ephemeral data. Flush buffers, use durable remote buffering, or accept bounded loss by design.

**Scenario F — Drain timed out:** The node is `SchedulingDisabled`, some Pods remain running, and some already have replacements on other nodes.

**Explanation:** drain proceeds incrementally and can finish partially. Inspect actual state; uncordon only if canceling maintenance and the node remains healthy.

**Scenario G — Container restarted yet marker survived:** A container inside the same Pod restarted and the file on `emptyDir` is still there.

**Explanation:** `emptyDir` follows the Pod lifecycle, not an individual container instance's lifecycle. Once the whole Pod is deleted and a new Pod appears, the old volume is not carried over.

## 14. Principles to Remember

1. **Inventory and classify before draining.** DaemonSets, static Pods, controller-managed workloads, and manually created Pods behave differently.
2. **`--ignore-daemonsets` does not delete DaemonSets.** CNI/CSI/logging agents still need proper management when a node reboots or leaves the cluster.
3. **Static Pods are controlled by kubelet.** Mirror Pods in the API only reflect state; control-plane maintenance requires dedicated procedures and quorum protection.
4. **`emptyDir` is tied to Pod lifecycle.** Evicting or replacing a Pod can lose data; a container restart within the same Pod is a different case.
5. **`--delete-emptydir-data` accepts data loss**—it is not a migration or backup tool. HostPath and local PVs carry their own constraints and runbooks.
6. **Drain can complete partially.** When blocked by PDBs, unmanaged Pods, local storage, or timeouts, inspect node state and already-changed Pods.
7. **Return nodes only after verification.** Check DaemonSets, static Pods, networking, storage, readiness, data, and SLIs before and after uncordoning.
8. **Fix issues at configuration sources and operate safely.** Never turn forced deletion, PDB bypassing, or ad-hoc control-plane manifest edits into unverified quick fixes.

A reliable workflow is **inventory Pods → identify controllers and data lifecycles → prepare checkpoints/backups and capacity → drain respecting each Pod type's semantics → maintain node → verify agents, static Pods, and applications → uncordon once safe**.
