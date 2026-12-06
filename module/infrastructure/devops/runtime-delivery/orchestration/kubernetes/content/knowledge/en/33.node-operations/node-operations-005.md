# Node-Pressure Eviction, Resource Thresholds, and Pod Eviction Order

## Objectives

In the **Node Operations** chapter, Kubernetes must preserve minimum resources for the operating system, kubelet, container runtime, and critical Pods. When available memory, disk space, inodes, or PIDs drop too low, kubelet can **reclaim resources** and **terminate selected Pods** to keep the Node operational. This mechanism is called **node-pressure eviction**.

After this lesson, you will be able to:

- Distinguish node-pressure eviction from `OOMKilled`, scheduling failures, and voluntary eviction during `kubectl drain`.
- Read `memory.available`, `nodefs.available`, `imagefs.available`, `pid.available` signals and corresponding Node conditions.
- Explain **soft** and **hard** thresholds, grace periods, pre-eviction cleanup actions, and Node condition update delays.
- Understand **how kubelet ranks Pods for eviction**, including the roles of requests, Priority, and QoS, without relying on a rigid QoS-only ordering myth.
- Isolate `Evicted` Pods using Events, Node conditions, `describe`, requests/limits, local ephemeral storage, and kubelet logs.
- Propose workload configuration and Node operation improvements aligned with desired-state principles, minimizing disruption and protecting data.

This fits into the broader Kubernetes picture: scheduling, storage, autoscaling, monitoring, and safe cluster workload troubleshooting.

## 1. Why Does Kubernetes Need Node-Pressure Eviction?

The scheduler decides whether to place a new Pod on a Node based on `requests`, `allocatable`, and scheduling constraints. Once Pods run, **actual consumption** can change: applications use more memory than requested, images and logs fill disks, or processes exhaust PIDs. The OS and container runtime also consume resources outside Pod requests.

```mermaid
flowchart TD
    A["Node: memory / filesystem / PID"] --> B["kubelet monitors availability signals"]
    B --> C{"Eviction threshold crossed?"}
    C -- "No" --> D["Continue monitoring"]
    C -- "Yes" --> E["Attempt Node-level resource reclamation<br/>by signal and filesystem"]
    E --> F{"Pressure resolved?"}
    F -- "Yes" --> D
    F -- "No" --> G["Select Pods by ranking rules"]
    G --> H["Terminate Pod, update status"]
    H --> I["Controller may create replacement Pod<br/>if conditions allow"]
```

Node-pressure eviction protects the Node from resource exhaustion. It **does not guarantee zero disruption**: a single-replica application or a cluster lacking replacement capacity can lose availability. Kubelet may even have to evict high-priority Pods when resources are critically scarce and no other option remains.

### Four Concepts to Distinguish

| Concept | Mechanism | Key takeaway |
| --- | --- | --- |
| **Request-based scheduling** | Scheduler matches requests against Node allocatable resources | Can stay `Pending` with `Insufficient memory` even when live CPU/RAM usage is low; not eviction |
| **Node-pressure eviction** | Kubelet detects Node resource threshold crossed, tries reclaiming, then terminates Pods if needed | Pod typically gets `status.reason=Evicted` and phase `Failed`; controller may spawn a new Pod |
| **Container OOMKilled** | Cgroup/container exceeds memory limit, or kernel OOM killer intervenes | Container can show `lastState.terminated.reason=OOMKilled` and restart in the **same Pod**, per restart policy |
| **Voluntary eviction via Eviction API** | Typically triggered by `kubectl drain`, evaluates PodDisruptionBudget (PDB) | Distinct from node-pressure eviction; PDBs do not protect against Node collapse |

A container can be `OOMKilled` even when the Node does not report `MemoryPressure=True` because it hit its **own memory limit**. Conversely, kubelet can evict a Pod due to Node memory shortage even if the container has not exceeded its own limit.

## 2. Eviction Signals and Node Conditions

Kubelet monitors **eviction signals** representing remaining available resources. Exact signal names can vary with Kubernetes version support, runtime, and filesystem layout.

| Eviction signal | Interpretation | Typically associated Node condition |
| --- | --- | --- |
| `memory.available` | Node memory kubelet calculates as available from its stats source | `MemoryPressure` |
| `nodefs.available` | Free space on the primary filesystem kubelet identifies as `nodefs` | `DiskPressure` |
| `nodefs.inodesFree` | Free inodes on `nodefs` | `DiskPressure` |
| `imagefs.available` | Free space on the image filesystem, when the Node has a separate `imagefs` | `DiskPressure` |
| `imagefs.inodesFree` | Free inodes on `imagefs` (if supported) | `DiskPressure` |
| `pid.available` | Remaining available PIDs per kubelet stats | `PIDPressure` |
| `containerfs.*` signals on supported setups | Tracks the filesystem holding writable layers when runtime and cluster version support separating it | `DiskPressure` |

**High CPU has no standard `CPUPressure` Node condition and no equivalent `cpu.available` eviction signal.** High CPU consumption can cause slowness, throttling, or sluggish kubelet responses; insufficient allocatable CPU requests blocks scheduling, yet CPU signals alone do not trigger node-pressure eviction.

### Why Doesn't `memory.available` Match the "Free" Column?

Kubelet estimates actually allocatable/reclaimable memory from runtime and kernel stats, typically using cgroup and working-set data rather than just OS `MemFree`. Consequently, values shown by `free -m`, dashboards, and `kubectl top node` may differ.

- Metrics Server supplies data for `kubectl top` when available, may lag due to sampling intervals, and cannot replace kubelet's internal eviction signals.
- Kernel page cache may be reclaimable, so not every used byte represents non-reclaimable pressure.
- Memory consumed by system processes, kubelet, runtime, and Pods all affect the Node, whereas `requests` are solely declared reservations for scheduler placement.

When investigating evictions, cross-check multiple sources; never draw conclusions from a single % CPU/RAM gauge on a dashboard.

### DiskPressure Can Be Caused by Bytes **or Inodes**

A Node may still have gigabytes of free space yet run out of inodes due to millions of tiny files. Likewise, `nodefs` can fill from logs/`emptyDir`, or `imagefs` can fill from images and writable layers, depending on filesystem layout.

Disk/ephemeral storage consumers include container logs, writable layers, `emptyDir`, and local data managed by kubelet/runtime. A Pod exceeding its **own `ephemeral-storage` limit** can also be evicted even when the whole Node has not crossed DiskPressure; distinguish the two cases via `reason/message`.

## 3. How Do Soft and Hard Thresholds Work?

Eviction thresholds compare the available signal against a cutoff. When the signal drops **below** the threshold, kubelet initiates resource reclamation steps.

### 3.1. Hard Eviction Threshold

A **hard threshold** triggers immediate action as soon as the condition is met, without waiting for a soft grace period. Kubelet attempts Node-level reclamation first, then selects Pods for eviction if pressure persists. Hard eviction typically does not wait for normal application graceful termination, because the goal is preventing the Node from becoming unusable.

Illustrative threshold example:

```yaml
evictionHard:
  memory.available: "500Mi"
  nodefs.available: "10%"
  nodefs.inodesFree: "5%"
  imagefs.available: "15%"
```

In this example, `memory.available` below 500 MiB is a hard pressure condition; `nodefs.available` below 10% of the kubelet-monitored filesystem is also hard pressure.

This is an **illustrative kubelet configuration snippet**, not a Pod/Deployment manifest to apply with `kubectl apply`. Actual thresholds vary across clusters. Changing kubelet configuration is a Node administration task that alters eviction behavior across the entire Node.

### 3.2. Soft Eviction Threshold

A **soft threshold** must remain violated continuously for a grace period before qualifying for eviction. If resources recover before the grace period elapses, kubelet can avoid terminating Pods. Illustrative configuration:

```yaml
evictionSoft:
  memory.available: "1Gi"
  nodefs.available: "15%"
evictionSoftGracePeriod:
  memory.available: "1m30s"
  nodefs.available: "2m"
evictionMaxPodGracePeriod: 30
```

Meaning:

- If available memory stays below 1 GiB **continuously for at least 1 minute 30 seconds**, the soft threshold qualifies for action.
- If `nodefs.available` stays below 15% continuously for 2 minutes, the disk soft threshold qualifies.
- `evictionMaxPodGracePeriod` caps the Pod termination grace period when kubelet evicts Pods due to **soft eviction**, not the wait time before the soft threshold triggers.

When both hard and soft thresholds are configured, the hard threshold can still trigger before the soft grace period finishes.

**Configuration note:** Some kubelet versions/setups merge default hard thresholds in specific ways. Copying an incomplete `evictionHard` block can unintentionally affect other default thresholds. Modify only after reviewing version docs, live kubelet config, and platform Node management mechanisms.

### 3.3. Minimum Reclaim and Pressure State

Kubelet can use `evictionMinimumReclaim` to reclaim **more than just enough to cross back over the threshold**, reducing repeated eviction loops when usage oscillates around the cutoff. Illustrative example:

```yaml
evictionMinimumReclaim:
  memory.available: "200Mi"
  nodefs.available: "1Gi"
```

Similarly, condition-flapping prevention such as `evictionPressureTransitionPeriod` can keep a Node condition in pressure state for a window before transitioning back to normal. Thus **pressure conditions may not clear immediately** after instantaneous usage improves.

Do not copy minute values from examples as universal cluster parameters. Suitable values depend on RAM, disk layout, Pod density, log growth rates, applications, and Node governance policies.

## 4. What Does Kubelet Do Before Evicting Pods?

Kubelet may attempt **node-level resource reclaim** before terminating Pods, depending on the signal and filesystem layout:

1. Detect a signal crossing its threshold and check the grace period if it is a soft threshold.
2. Attempt appropriate reclamation, such as unused containers/images; effectiveness depends on garbage collection settings and filesystem layout.
3. Re-measure pressure.
4. If still past threshold, evaluate running Pods to pick eviction candidates.
5. Terminate selected Pods, record status/Events, and continue checking whether the Node has recovered.

```mermaid
flowchart TB
    S["Eviction signal crosses threshold"] --> H{"Hard threshold?"}
    H -- "No" --> G{"Soft grace elapsed?"}
    G -- "Not yet" --> W["Continue observing"]
    G -- "Yes" --> R["Attempt node-level reclaim"]
    H -- "Yes" --> R
    R --> E{"Resources sufficient?"}
    E -- "Yes" --> O["Continue normal operation"]
    E -- "No" --> P["Rank candidate Pods"]
    P --> K["Evict Pods in appropriate order"]
    K --> V["Update Pod/Events;<br/>controller handles replicas"]
```

For disk issues, reclamation behavior can differ significantly between a Node sharing one filesystem and one with separate `imagefs` or `containerfs`. Never assume image garbage collection will solve every DiskPressure incident: a filesystem filled by `emptyDir` or application logs requires addressing the actual growth source.

Some situations cannot be resolved immediately by eviction: critical or static Pods that must remain, runtime unable to clean up data, filesystem I/O errors, stuck Pods, or consumption far beyond reclaimable capacity. In such cases the Node may remain in Pressure/NotReady.

## 5. How Does Kubelet Decide Which Pod to Evict First?

This is the most commonly misunderstood point. **QoS affects eviction likelihood, yet there is no absolute "BestEffort first, Burstable second, Guaranteed last" rule independent of other factors.**

When ranking candidate Pods for node pressure, kubelet primarily considers:

1. **Is the Pod using more than its request for the pressured resource?** Pods exceeding their requests are generally ranked ahead of those within their requests.
2. **Pod Priority**: within the evaluated tier, lower-Priority Pods are generally evicted first.
3. **Usage relative to requests**: helps differentiate candidates when earlier factors tie; exact rules depend on the signal (memory, filesystem, PID) and usage measurement capabilities.

Kubelet does not simply sort by a single QoS label. For disk pressure, it also accounts for filesystem layout and local ephemeral storage consumers. For PID pressure, requests do not carry the same semantics as memory. Exact ordering should therefore be verified against your actual version and configuration.

### 5.1. What Does QoS Mean Here?

| QoS | Typical condition | Practical effect |
| --- | --- | --- |
| `BestEffort` | No CPU/memory requests or limits declared on containers | CPU/memory requests effectively 0; real usage almost always exceeds requests, putting it early in eviction candidates |
| `Burstable` | Has CPU/memory requests/limits but does not meet Guaranteed criteria | Pods exceeding requests can rank ahead of Pods within requests, depending on Priority and pressured resource |
| `Guaranteed` | Every container has matching, equal CPU and memory requests and limits | Typically lower risk of memory-pressure eviction, yet **not immune** to pressure or Node failure |

A `Guaranteed` Pod can still be evicted when the Node has no safer choice or when non-request resources (like disk/PIDs) run out. `priorityClassName` and Pod Priority also play a role; high Priority **is not absolute immunity**.

Inspect a Pod's QoS and Priority:

```bash
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.status.qosClass}{" QoS; priority="}{.spec.priority}{"\n"}'

kubectl get pod <pod-name> -n <namespace> -o yaml
```

### 5.2. Memory Ranking Example: Look at All Three Factors

Suppose a Node is low on memory, with hypothetical data:

| Pod | Memory request | Current usage | Exceeds request? | Priority |
| --- | ---: | ---: | --- | ---: |
| `batch-a` | 200 MiB | 700 MiB | Yes, +500 MiB | 0 |
| `api-b` | 500 MiB | 650 MiB | Yes, +150 MiB | 1000 |
| `critical-c` | 1 GiB | 850 MiB | No | 500 |
| `worker-d` | 300 MiB | 250 MiB | No | 0 |

Under memory pressure with no other signals interfering:

- `batch-a` and `api-b` exceed their memory requests, so they are evaluated in the group liable to be evicted before Pods within requests.
- Within the over-request group, `batch-a`'s lower Priority typically causes it to be chosen before `api-b`, regardless of the difference in overshoot amounts.
- `critical-c` is within its request; even though its Priority 500 is lower than `api-b`'s Priority 1000, you cannot compare the two Priorities alone and conclude `critical-c` will be evicted first.
- If evicting over-request Pods still leaves the Node critical, kubelet can proceed to evict within-request Pods; **no Pod is untouchable**.

This model helps reason about **ranking criteria**, not a bit-for-bit promise across every kubelet version. Exact behavior also depends on live memory usage at eviction time, Node system overhead, the breached signal, and measurement mechanics.

### 5.3. Requests Are Not a Hard Ceiling on Usage

`requests.memory` is a reservation used by the scheduler for capacity tracking and by related ranking algorithms; it does not cap process memory at the request value. `limits.memory` enforces a runtime/cgroup limit on the container, triggering `OOMKilled` if exceeded.

Example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-example
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "100m"
          memory: "256Mi"
        limits:
          cpu: "500m"
          memory: "768Mi"
```

This Pod can use more than 256 MiB up to 768 MiB when the Node has free resources. When the Node runs low on memory, usage exceeding the request influences eviction ranking. When the container exceeds its 768 MiB memory limit, `OOMKilled` can occur even without Node MemoryPressure.

**Note:** For multi-container Pods, Kubernetes computes Pod requests/limits and QoS according to Pod rules, including init containers and sidecar features; never read just one container's values to deduce whole-Pod QoS.

## 6. How Does Node-Pressure Eviction Affect Controllers and Services?

A Pod evicted due to Node pressure normally transitions to phase `Failed` with `status.reason=Evicted` and a message citing the scarce resource. That Pod does not "restart" like a crashed container inside an existing Pod. A controller such as Deployment/ReplicaSet can create a **new Pod** to maintain the desired replica count.

```mermaid
flowchart LR
    N["Node under pressure"] --> E["Kubelet evicts Pod A"]
    E --> S["Pod A: Failed / Evicted"]
    S --> D["ReplicaSet/Deployment<br/>detects missing replica"]
    D --> P["Creates Pod B"]
    P --> Q{"Scheduler finds Node<br/>meeting resources and policy?"}
    Q -- "Yes" --> R["Pod B starts, Ready"]
    Q -- "No" --> W["Pod B Pending;<br/>resolve capacity/constraints"]
```

Eviction does not guarantee successful replacement:

- The scheduler may find no Node with enough `allocatable`, because other Nodes are also under pressure or tainted.
- Pods with node/zone/affinity constraints or zonal PVCs cannot be placed arbitrarily.
- Newly started Pods may need to pull images, mount volumes, and pass readiness; meanwhile, serving backends drop.
- HPA may scale replicas based on metrics, yet cannot instantly fix Node-group resource exhaustion. Cluster autoscalers (if present) also take time to provision Nodes.

`MemoryPressure`, `DiskPressure`, or `PIDPressure` can add `NoSchedule` taints to prevent placing unsuitable new Pods, depending on Kubernetes mechanisms. **Scheduling taints are distinct from eviction**: rejecting new Pods does not mean running Pods were evicted.

### Does PodDisruptionBudget Prevent Node-Pressure Eviction?

**No.** PDBs apply primarily to **voluntary disruptions** through the Eviction API, such as during `kubectl drain`. Node-pressure eviction is an emergency protection response for exhausted Nodes; kubelet can evict Pods regardless of PDB `minAvailable` or `maxUnavailable`.

PDBs remain valuable for planned maintenance, whereas availability against node pressure requires extra replicas, Node spread, well-tuned requests/limits, headroom capacity, monitoring, and suitable storage.

## 7. Distinguishing Causes by Symptom

| Observation | Check first | Conclusion to avoid |
| --- | --- | --- |
| Pod `Failed`, `Reason: Evicted`, message mentions memory shortage | Node `MemoryPressure`, Pod requests/usage, Events, kubelet logs | Do not automatically blame a memory leak in the evicted Pod itself |
| Container `Last State: OOMKilled`, `Restart Count` increasing | Memory limit, application, container logs, cgroups | Do not assume this is node-pressure eviction |
| Pod `Pending`, `FailedScheduling: Insufficient memory` | Node allocatable, requests, taints, affinity | Do not assume the Pod was evicted |
| Node `DiskPressure=True` | `nodefs/imagefs`, inodes, logs, images, `emptyDir` | Do not look only at `/` capacity and conclude disk is fine |
| Pod reports exceeding its own `ephemeral-storage` limit | `resources.limits.ephemeral-storage`, logs, writable layer, `emptyDir` | Do not assume whole-Node DiskPressure |
| `kubectl top node` returns no data | Metrics API, permissions, Metrics Server | Do not conclude the Node lost heartbeat |
| `Evicted` Pods still appear in `kubectl get pods` | Phase/Reason and owner controller | Do not assume the Pod is still running or consuming resources as before |

Kubelet can also hit **system OOM**: the kernel OOM killer terminates processes when pressure spikes too fast or before the eviction manager can react. This differs from kubelet's controlled Pod-ranking eviction. Inspect kernel/kubelet logs where access permits to tell them apart.

## 8. Practical Diagnostic Workflow

Suppose Deployment `billing-worker` lost replicas in namespace `payments` and old Pods show `Reason: Evicted`. Names are illustrative; substitute your cluster's names.

### Step 1 — Confirm Cluster, Namespace, Pods, and Timing

```bash
kubectl config current-context
kubectl get nodes -o wide

kubectl get deployment billing-worker -n payments
kubectl get pods -n payments -o wide
kubectl get events -n payments --sort-by=.metadata.creationTimestamp
```

Read Events and timestamps to identify the affected Node. Events may be aggregated or expired by retention; empty output does not prove no eviction occurred.

### Step 2 — Inspect the Evicted Pod and Owning Controller

```bash
kubectl describe pod <evicted-pod> -n payments

kubectl get pod <evicted-pod> -n payments \
  -o jsonpath='{.status.phase}{" / "}{.status.reason}{" / "}{.status.message}{"\n"}'

kubectl get pod <evicted-pod> -n payments \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl get pod <evicted-pod> -n payments \
  -o jsonpath='{range .metadata.ownerReferences[*]}{.kind}{"/"}{.name}{"\n"}{end}'
```

Deployment Pods typically have a ReplicaSet as direct owner, which is owned by the Deployment. Resource fixes belong in **controller templates and source configs**, not on terminal evicted Pods.

To list multiple Pod reasons read-only:

```bash
kubectl get pods -n payments \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.phase}{"\t"}{.status.reason}{"\n"}{end}'
```

Do not assume every API server supports `--field-selector status.reason=Evicted`; if automated filtering is needed, filter the JSON output with an appropriate tool.

### Step 3 — Read Node Conditions, Events, and Taints

```bash
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'

kubectl get node <node-name> \
  -o jsonpath='{range .spec.taints[*]}{.key}{":"}{.effect}{"\t"}{.value}{"\n"}{end}'
```

Check `MemoryPressure`, `DiskPressure`, `PIDPressure`, transition times, Allocatable, and the **Allocated resources** section of `describe node`.

A Node may revert to `MemoryPressure=False` after evicting Pods and reclaiming enough resources. To find the root cause of the earlier incident, correlate Pod messages, Events, historical metrics, and kubelet logs. Never dismiss an eviction simply because the condition is currently `False`.

### Step 4 — Compare Requests with Consumption

```bash
kubectl get pod <replacement-pod> -n payments -o yaml
kubectl describe node <node-name>

# Data available only when Metrics API is working
kubectl top node <node-name>
kubectl top pods -A --containers
```

If the old Pod is already terminal, live metrics may no longer exist. Historical dashboards are far better for seeing state just before eviction. For memory, never substitute `kubectl top` for kubelet's internal eviction signal.

Inspect Pod local ephemeral storage resources:

```bash
kubectl get pod <replacement-pod> -n payments \
  -o jsonpath='{range .spec.containers[*]}{.name}{" requests="}{.resources.requests.ephemeral-storage}{" limits="}{.resources.limits.ephemeral-storage}{"\n"}{end}'
```

Cross-check `emptyDir`, logs, writable layers, PVCs, and runtime filesystem layout if DiskPressure is involved.

### Step 5 — Check Kubelet/Runtime Logs If Node Access Is Permitted

Commands below apply only to systemd-based Linux Nodes when you have authorized Node access:

```bash
sudo journalctl -u kubelet --since "60 minutes ago" --no-pager
sudo systemctl status kubelet --no-pager

# Read-only filesystem and inode checks
df -h
df -i
```

Search for messages regarding eviction thresholds, `eviction manager`, memory/disk pressure, image garbage collection, volume/log growth, or runtime failures. In managed Kubernetes, kubelet/node logs may be shipped to a dedicated monitoring platform; never assume SSH or `journalctl` is always available.

If inspecting disk-consuming directories, use authorized tools following infrastructure policy. Never delete files directly inside `/var/lib/kubelet`, container runtime directories, volumes, or open log files without understanding the consequences.

### Step 6 — Assess Impact and Recovery

```bash
kubectl get deployment billing-worker -n payments
kubectl describe deployment billing-worker -n payments
kubectl get pods -n payments -o wide

kubectl rollout status deployment/billing-worker \
  -n payments --timeout=90s
```

Check which Node hosts the replacement Pod, whether it is `Ready=True`, whether evictions have stopped, and whether the Deployment reached full `availableReplicas`. If the app serves requests, check Service/EndpointSlices and user-facing error rates or latency. Node `Pressure=False` does not automatically mean the workload is fully healthy again.

## 9. Decision Examples: MemoryPressure or DiskPressure?

### Scenario A — MemoryPressure with Multiple Pods Exceeding Memory Requests

A Node has 8 GiB RAM, part of it reserved for the system. Three Pods run there: a batch Pod requests 128 MiB memory but uses nearly 2 GiB, an API Pod requests 1 GiB but uses 1.2 GiB, and another critical Pod uses less than its request. The Node turns `MemoryPressure=True`, and kubelet marks the batch Pod `Evicted`.

Analysis path:

1. Check the `Evicted` message and correlation with Node `MemoryPressure` at that timestamp.
2. Check Pod Priority and usage/request; the batch Pod heavily exceeding its request is likely ranked early, though never rely solely on overshoot magnitude.
3. Find why RAM grew: batch concurrency, caches, data cardinality, memory leaks, or under-configured requests.
4. Set requests matching normal operation, reasonable memory limits, and reserve headroom; consider isolating batch jobs from latency-sensitive workloads.
5. Verify replacement Pods do not suffer repeat evictions.

**Do not assume "increasing memory limits" solves NodePressure.** If the Node lacks physical RAM, raising limits lets Pods consume even more memory and worsens pressure.

### Scenario B — DiskPressure from Unbounded Application Logging

A Node has an app generating tens of GB of logs; `nodefs.available` drops rapidly and `DiskPressure=True` triggers. Kubelet cleans up reclaimable items, yet space remains short and Pods get evicted.

Analysis path:

1. Identify exactly which filesystem is under pressure: `nodefs`, `imagefs`, or `containerfs` if present.
2. Check both bytes and inodes; identify whether logs, images, or `emptyDir` are growing abnormally.
3. Check kubelet/runtime log rotation, ephemeral storage limits, and application logging policies.
4. Fix the growth source, Node disk sizing, and pre-threshold alerting.
5. Never arbitrarily delete logs/volumes of running workloads; deleting open files may not free space immediately and destroys evidence.

### Scenario C — Container `OOMKilled` Without NodePressure

An API Pod requests 512 MiB with a 768 MiB limit; its container exceeds the limit, gets `OOMKilled`, and restarts. The Node remains `MemoryPressure=False`, with zero `Evicted` Pods.

Prioritize checking the app's memory profile, limit, traffic, and container logs rather than tuning kubelet eviction thresholds. Both mechanisms involve memory, but the control points and fixes differ.

## 10. Safe Lab Exercise: Simulated Investigation Without Triggering Pressure

This lab uses **read-only** commands only, suitable for learning clusters or environments granting view access. Do not stress memory/disk, stop kubelet, alter thresholds, or break Nodes.

### 10.1. Collect Node and Pod Information

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node <node-name>

kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{"; "}{.reason}{"\n"}{end}'
```

If metrics access is granted:

```bash
kubectl top node <node-name>
kubectl top pods -A --containers
```

Note: metrics do not cover every Node resource consumer and are not identical to kubelet's internal eviction signals.

### 10.2. Observe Terminal Pods and Events

```bash
kubectl get pods -A \
  -o jsonpath='{range .items[*]}{.metadata.namespace}{"/"}{.metadata.name}{"\t"}{.status.phase}{"\t"}{.status.reason}{"\n"}{end}'

kubectl get events -A --sort-by=.metadata.creationTimestamp
```

If no `Evicted` Pod exists, use the hypothetical exercise below. Events expire after retention limits and are not a long-term audit archive.

### 10.3. Eviction Order Reasoning Exercise

Suppose a Node just hit the **memory hard threshold** and attempted reclamation without recovering enough. Four Pods are running:

| Pod | Priority | Memory request | Memory usage | Exceeds request? |
| --- | ---: | ---: | ---: | --- |
| `batch-low` | 0 | 100 MiB | 800 MiB | Yes |
| `api-medium` | 500 | 500 MiB | 650 MiB | Yes |
| `report-low` | 0 | 400 MiB | 350 MiB | No |
| `critical-high` | 100000 | 1 GiB | 900 MiB | No |

Answer:

1. Which Pods belong to the group whose usage **exceeds** memory request?
2. Within that group, which has the lower Priority?
3. Why isn't `report-low` chosen purely because its Priority is 0 just like `batch-low`?
4. Must kubelet always terminate every Pod in the table?
5. If `critical-high` is below its request yet the Node stays critical after evicting other Pods, can you guarantee it will never be evicted?

**Reference check:** `batch-low` and `api-medium` exceed requests; between those two, `batch-low` has the lower Priority. `report-low` is within its request so it is not grouped with over-request Pods based solely on Priority. Kubelet stops evicting once sufficient pressure is relieved; high-Priority or within-request Pods are not guaranteed immunity if Node health worsens further. This exercises selection principles rather than simulating exact lines of a specific kubelet release.

### 10.4. Build an Evidence Table from a Real System

| Item to record | Observed value | Verification question |
| --- | --- | --- |
| Cluster, Node, UTC timestamp | Fill from context/Node/Events | Same timeframe and right cluster? |
| Node conditions | Memory/Disk/PIDPressure | Which condition changed state, and when? |
| Suspected eviction signal | memory/nodefs/imagefs/pid | Evidence from kubelet/metrics? |
| Pod/namespace | Evicted or impacted Pod | Which controller owns the Pod? |
| Requests/limits, Priority, QoS | Fill from Pod spec/status | Did usage exceed request? |
| Node Allocatable / Allocated resources | Fill from describe node | Overloaded by requests or actual usage? |
| Event/Pod reason/message | Sanitized excerpt | Eviction or OOMKilled? |
| Replacement Pod status | Pending/Ready and new Node | Desired availability restored? |

Never share Secrets/tokens, customer data, or raw logs containing sensitive details in incident reports.

## 11. Safe Prevention and Remediation Strategies

| Measure area | Evidence-based action | Trade-offs to watch |
| --- | --- | --- |
| **Requests/limits** | Set memory requests to realistic baselines and verified limits; add ephemeral-storage requests/limits where suitable | Requests too high cause Pending Pods; too low overcommit Nodes |
| **PriorityClass** | Reserve high Priority for genuinely critical workloads per policy | High Priority does not grant absolute eviction immunity; overuse breaks fairness |
| **Workload distribution** | Spread replicas across Nodes/zones with appropriate topology spread | Hard constraints can block scheduling when Nodes are scarce |
| **Spare capacity** | Maintain CPU/RAM/disk/PID headroom and Node scaling capability | Cost, and autoscaler provisioning time is non-zero |
| **Disk & logs** | Log rotation, log limits, disk/inode monitoring, `emptyDir` and image cache governance | Misconfiguration can lose logs/evidence or ephemeral data |
| **Application** | Fix memory leaks, bound concurrency/caches, implement clean shutdown/retry/readiness | Requires profiling and load testing under realistic traffic |
| **Kubelet thresholds** | Review soft/hard/grace/min reclaim against version docs and baselines | Poorly evaluated threshold edits can increase churn or destabilize Nodes |
| **Monitoring & alerting** | Alert before hitting Disk/Memory/PID thresholds; track Evicted Pods and Ready replicas | Avoid paging on single noisy metric samples |

Never treat NodePressure by **randomly deleting Pods, removing all taints, setting infinite limits, or disabling eviction**. Identify the scarce resource, protect capacity for system components, and maintain enough replicas for critical services.

When Node maintenance is required, use authorized `cordon`/`drain` workflows after verifying PDBs, local data, and storage. That is **voluntary maintenance**, not a substitute for node-pressure eviction.

## 12. Quick Reference

| Question | Priority source/command |
| --- | --- |
| What pressure is the Node under? | `kubectl describe node <node>`; `.status.conditions` |
| Was the Pod truly evicted? | `kubectl describe pod <pod> -n <ns>`; `.status.reason=Evicted` |
| Was a container OOMKilled? | `Last State`, `.status.containerStatuses[]`, and restart count |
| Did the Pod exceed its requests? | Pod resources + historical metrics, correlated with Node |
| Which filesystem lacks disk/inodes? | Kubelet logs, disk metrics, `df -h`/`df -i` with Node access |
| What soft/hard thresholds apply? | Kubelet config per permissions/platform—do not assume from examples |
| Which Pods are prioritized to stay? | Usage vs. requests, Priority, signal consumption; QoS is only one factor |
| Are replacement Pods ready? | Workload controller, Pod Ready, EndpointSlice, application metrics |
| Does eviction respect PDBs? | Node-pressure eviction is not protected by PDBs like voluntary eviction |

The core workflow is **detect signal → check thresholds → understand reclaim/evict behavior → read Pod reason → analyze requests, Priority, and actual usage → fix root cause → verify controller/app convergence**. This approach cleanly separates eviction from OOMKilled and scheduling errors, while avoiding interventions that add risk to Nodes and data.

### Official Kubernetes Documentation

- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/)
- [Pod Priority and Preemption](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/)
- [Pod Disruptions and PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Reserve Compute Resources for System Daemons](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/)
- [Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage)
