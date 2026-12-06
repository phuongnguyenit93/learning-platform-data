# Node NotReady, Lost Heartbeat, or System Resource Exhaustion

## Objectives

In the **Infrastructure Troubleshooting** chapter, Node failures are a major source of disruption to Kubernetes orchestration. When a Node reports `NotReady`, Pods get stuck in `Pending`, or workloads are evicted, operators must determine whether the fault lies in **kubelet/heartbeat**, **container runtime/CNI**, **Node resources**, or **connectivity between the Node and the control plane**.

After this lesson, you will be able to:

- Distinguish `Ready=True`, `Ready=False`, and `Ready=Unknown`, and separate them from `SchedulingDisabled`.
- Inspect Node conditions, Node Leases, Events, and taints associated with NotReady or resource pressure.
- Cross-check `Capacity`, `Allocatable`, `Allocated resources`, metrics, and Pods running on a Node.
- Isolate kubelet failing to send heartbeats, unready container runtime/CNI, or Node memory, disk, or PID exhaustion.
- Assess impact on Pods/Deployments/Services, choose safe recovery actions, and verify workload desired state.

This lesson aligns with the Kubernetes module scope: deploying, monitoring, and troubleshooting Pods/Deployments, networking, scheduling, and storage around the controller model that maintains **desired state**.

## 1. A Node Has More Than a Binary "Healthy" or "Broken" Signal

A worker Node runs Pods via kubelet, the container runtime, and networking/storage components. The API server receives Node status, while the Node controller monitors heartbeats to detect unresponsive Nodes.

```mermaid
flowchart LR
    subgraph N["Worker Node"]
        K["kubelet"] --> R["container runtime"]
        R --> P["Pods"]
        C["CNI / Storage / OS"] --> K
    end
    K -->|"Node status and Lease heartbeat"| A["API server"]
    A --> NC["Node controller"]
    NC -->|"Node conditions / taints<br/>on lost contact"| A
    A --> S["Scheduler and workload controllers"]
```

Key signal types:

| Signal | Where Stored / How Inspected | Question Answered |
| --- | --- | --- |
| Node condition `Ready` | `Node.status.conditions[]` | Do kubelet and core components report the Node as ready? |
| Node Lease | `Lease` object in namespace `kube-node-lease` | Has the Node renewed its heartbeat recently? |
| `MemoryPressure`, `DiskPressure`, `PIDPressure` | `Node.status.conditions[]` | Has kubelet detected corresponding resource pressure? |
| `Capacity` / `Allocatable` | `Node.status` | How much resource can the scheduler allocate on the Node? |
| `Allocated resources` | `kubectl describe node` | What are total requests/limits of Pods assigned to the Node? |
| CPU/RAM metrics | `kubectl top node` if Metrics API works | What is the recently measured resource usage? |
| Events | `kubectl describe node`, `kubectl get events` | What has Kubernetes recorded around the failure time? |
| Taints and `spec.unschedulable` | `Node.spec` | Is scheduling new Pods restricted? |

**Never draw conclusions from a single signal.** For example, `kubectl top node` failing to return data may mean Metrics Server has an issue; it does not prove the Node lost its heartbeat. Conversely, a Node can be `Ready=True` yet lack sufficient CPU **requests** for the scheduler to place another Pod.

## 2. Distinguish Node NotReady, Unknown, and SchedulingDisabled

### 2.1. Node condition `Ready`

`kubectl get nodes` typically displays a STATUS column such as `Ready` or `NotReady`. To see the exact state, inspect the `Ready` condition:

| `Ready` condition | Common Interpretation | Investigation Direction |
| --- | --- | --- |
| `True` | Node is reported ready per kubelet/control plane checks | If Pods remain unscheduled, check requests, taints, affinity, quotas |
| `False` | Node reported not ready or was marked not ready due to an observed error | `reason`/`message`, kubelet, container runtime, CNI |
| `Unknown` | Control plane has not received reliable updates from the Node within the monitoring window | Lease, network connectivity, kubelet, host/VM, API connectivity |

Both `Ready=False` and `Ready=Unknown` may appear simply as `NotReady` in summary views, yet **their isolation paths differ**. `Unknown` typically suggests lost contact/heartbeat; `False` usually carries a specific message about runtime, networking, or system health on the Node.

Read all conditions:

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

You can also view `lastHeartbeatTime` and `lastTransitionTime`:

```bash
kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.lastHeartbeatTime}{"\t"}{.lastTransitionTime}{"\n"}{end}'
```

`lastTransitionTime` is the last time **the condition value changed state**; it can be old even while the Node is continuously monitored and healthy. `lastHeartbeatTime` in Node status is also not the sole heartbeat clock, as Leases may be renewed more frequently. Do not conclude lost contact merely because one timestamp in Node status has not changed.

### 2.2. SchedulingDisabled differs from NotReady

A Node can display `Ready,SchedulingDisabled` when an operator has cordoned it:

```bash
kubectl get node <node-name> \
  -o jsonpath='{.spec.unschedulable}{"\n"}'
```

`spec.unschedulable=true` prevents the default scheduler from placing new Pods onto the Node. It **does not mean** kubelet is broken or the Node is `Ready=False`. A Node cordoned for maintenance can continue serving existing running Pods.

Likewise, a `Ready=True` Node may reject new Pods if it carries a `NoSchedule` taint that the Pod does not tolerate, or lacks sufficient allocatable resources.

## 3. Heartbeats: Node Status and Lease

Kubernetes uses heartbeats to track Node liveness. Kubelet updates **Node status** and renews **Leases**. A Node's Lease object typically shares the Node's name inside namespace `kube-node-lease`.

```bash
# Inspect a Node's Lease if read permissions allow
kubectl get lease <node-name> -n kube-node-lease -o yaml

# View only the renewal timestamp
kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'

# Cross-check with Node status
kubectl get node <node-name> -o wide
kubectl describe node <node-name>
```

Permission `get leases.coordination.k8s.io` in namespace `kube-node-lease` may not be granted to standard operator accounts. If you receive `Forbidden`, request appropriate read access or use organization-approved Node observability sources; never escalate privileges on your own.

### Interpreting combinations

| Node Ready | Lease `renewTime` | Hypothesis to Verify |
| --- | --- | --- |
| `Unknown` | Not updated for a long time | Kubelet/VM/Node stopped, Node lost network path to API server, or auth/connection error |
| `False` | Renewed recently | Kubelet can still communicate yet detected an error in runtime, CNI, or a required component |
| `True` | Renewed recently | Heartbeat appears normal; if Pods are Pending, inspect scheduling and resources |
| Any | Cannot view Lease | Could be RBAC, API/namespace/object access, or telemetry limits; insufficient evidence to prove lost heartbeat |

"Recently" must be evaluated against cluster configuration and current time. Never apply one fixed threshold across all clusters. Verify clock synchronization and time zones when comparing `renewTime`, Event timestamps, and logs.

### Why does a Node lose its heartbeat?

- Kubelet stopped, hung, or cannot reach the API server.
- VM/physical host shut down, lost power, hypervisor fault, or Node removed from the host pool.
- Network partition, DNS failure, or broken path to the API server.
- Kubelet certificates, auth credentials, or configuration issues.
- Severe CPU saturation, memory/disk exhaustion, or I/O stall preventing kubelet from functioning normally.
- Cloud/managed Kubernetes platform incident reclaiming, replacing, or isolating the Node.

Never make **restarting kubelet** your automatic first move; look at the evidence first to separate a local kubelet bug from a broader infrastructure fault.

## 4. Resource Pressure: Exhaustion Differs from Lost Heartbeat

Node conditions typically include:

| Condition | `True` Usually Indicates | Cross-Check With |
| --- | --- | --- |
| `MemoryPressure` | Kubelet detected memory pressure crossing eviction thresholds | Actual memory usage, eviction events, OOMs, requests/limits, system load |
| `DiskPressure` | Space or inode pressure on filesystems monitored by kubelet | Disk space/inodes, images/volumes/logs, image garbage collection, eviction |
| `PIDPressure` | Node is near or past PID count thresholds | Process count, containers, process-spawning loops |
| `Ready` | Overall Node readiness, **not** a simple sum of the three pressure conditions | Kubelet/runtime/CNI, heartbeats, Events |

**There is no standard Node condition named `CPUPressure`.** CPU shortage can cause scheduling rejections due to insufficient **allocatable requests**, or slow down applications and kubelet due to saturation. Neither automatically sets `Ready=False`.

### 4.1. Distinguish Capacity, Allocatable, and actual usage

- `Capacity`: total resource capacity reported by the Node.
- `Allocatable`: resources available to the scheduler for Pods after subtracting system reservations and eviction thresholds.
- `Allocated resources`: sum of requests/limits of Pods already assigned to the Node; this sums **configured requests/limits**, not instantaneous utilization metrics.
- `kubectl top node`: CPU/RAM consumption reported by the Metrics API when Metrics Server is running; does not directly show remaining unrequested capacity.

```bash
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{.status.capacity.cpu}{" capacity CPU; "}{.status.allocatable.cpu}{" allocatable CPU\n"}{.status.capacity.memory}{" capacity memory; "}{.status.allocatable.memory}{" allocatable memory\n"}'

# Works only if the Metrics API is configured
kubectl top node <node-name>
kubectl top pods -A --containers
```

Illustrative example:

- Node has 4 vCPU Capacity and 3.5 vCPU Allocatable.
- Total CPU requests of scheduled Pods equal 3.4 vCPU.
- Dashboards show actual CPU usage is only 1.1 vCPU.

A new Pod requesting 500m CPU can still fail with `FailedScheduling: Insufficient cpu` because the scheduler filters based on **requests/allocatable**, not instantaneous low CPU utilization.

Similarly, Pods can consume more RAM than requested; as memory pressure rises, kubelet may evict Pods according to eviction thresholds, QoS class, and priority.

### 4.2. DiskPressure is not just the "/" filesystem

A Node may use separate filesystems for the OS, container runtime/images, logs, and kubelet directories. `DiskPressure` can stem from pressure on the filesystem holding images, container data, ephemeral storage, or inode exhaustion depending on Node layout and runtime config.

With authorized Linux/systemd access on the Node, checks may include:

```bash
df -h
df -i
sudo du -sh /var/lib/kubelet
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager
```

Container runtime and kubelet paths vary by distribution; running `du` over large directories can generate heavy I/O. Never delete files actively managed by the container runtime/kubelet or wipe volume data before verifying consequences. Follow your platform's image/log cleanup and capacity expansion procedures.

### 4.3. Pressure can trigger taints and eviction

Kubernetes can apply condition-based taints to Nodes, such as:

- `node.kubernetes.io/not-ready`
- `node.kubernetes.io/unreachable`
- `node.kubernetes.io/memory-pressure`
- `node.kubernetes.io/disk-pressure`
- `node.kubernetes.io/pid-pressure`

Taints can affect new Pods via `NoSchedule` or existing Pods via `NoExecute` depending on effect and actual tolerations. When a Node loses contact, Pods may be evicted per cluster toleration/eviction timings; this does not guarantee processes on the Node actually stopped, especially during a network partition. Exercise caution with stateful/volume-backed workloads.

```bash
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{range .spec.taints[*]}{.key}{":"}{.effect}{" "}{.value}{"\n"}{end}'
```

Never remove pressure taints to mask an active problem; doing so can schedule additional Pods onto an already strained Node.

## 5. Step-by-Step Workflow to Isolate Node NotReady

### Step 1 — Confirm cluster and blast radius

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A -o wide
```

Ask immediately: is only one Node failing, or are multiple Nodes `NotReady` together? Do affected Nodes share a zone, node group, instance type, or recent deployment window? If the API server/`cluster-info` is also unreachable, prioritize investigating the control plane/cluster access path rather than blaming a single kubelet.

### Step 2 — Read Node status, Events, and taints

```bash
kubectl describe node <node-name>
kubectl get node <node-name> -o yaml

# Node-related Events; may require cluster-wide Event read permissions
kubectl get events -A \
  --field-selector involvedObject.kind=Node,involvedObject.name=<node-name> \
  --sort-by=.metadata.creationTimestamp
```

Record `Ready`, `reason`, `message`, `lastTransitionTime`, pressure conditions, taints, kubelet version, Node addresses, and Events near the failure timestamp. Events can be aggregated or expire, so lack of Events does not mean lack of errors.

### Step 3 — Compare Lease with Node condition

```bash
kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'
```

If the Lease stopped renewing and `Ready=Unknown`, prioritize the **connectivity/kubelet/VM** branch. If the Lease still updates while `Ready=False`, read `reason` right away and check runtime/CNI services on the Node. Base conclusions on live timestamps and multiple signals, accounting for controller convergence delay.

### Step 4 — Identify Pods scheduled on the Node

```bash
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide
```

See which workloads are impacted, whether Pods belong to a Deployment/StatefulSet/DaemonSet/Job, and whether Pods remain `Ready`. When a Node goes `NotReady`, Services may lose usable endpoints once Pods lose readiness; controllers may spin up replacement Pods if capacity and scheduling constraints allow.

If a StatefulSet Pod uses persistent volumes or requires single-writer semantics, never force-delete the Pod and start a duplicate on another Node before confirming the old host has stopped and the volume is safely detached/reattached.

### Step 5 — If Node is accessible, inspect kubelet and runtime

Perform this step only with Node administration rights; managed clusters may disallow SSH or provide alternative log pipelines.

```bash
# Linux with systemd: inspect services without restarting automatically
sudo systemctl status kubelet --no-pager
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager

# If runtime is containerd
sudo systemctl status containerd --no-pager

# If CRI tooling is installed and configured
sudo crictl info
```

Log/status patterns to look for:

| Signal in Logs/Status | Inspection Direction |
| --- | --- |
| `container runtime is down`, CRI unresponsive | Container runtime service, CRI socket, disk/I/O errors |
| `NetworkPluginNotReady` | CNI daemon/plugin, network config, IPAM, connectivity |
| TLS/certificate/auth errors | Kubelet certificates, system clock, API server connectivity, bootstrap/rotation |
| `eviction manager`, `image garbage collection` errors | Disk/memory thresholds, filesystems, image cache |
| `failed to update node status` or Lease errors | API server connectivity, DNS/TLS, credentials, network policies/firewalls |
| Sluggish host, OOM/system services killed | Memory, PIDs, CPU throttling, or I/O pressure |

Not every cluster uses `containerd` or `systemd`; on CRI-O, cloud platforms, or other OSes, use the matching tools. Reading logs may require extra time and permissions.

### Step 6 — Cross-check resources and scheduling

```bash
kubectl describe node <node-name>
kubectl get pods -A --field-selector spec.nodeName=<node-name>

# When Metrics Server is available:
kubectl top node <node-name>
```

Distinguish:

1. **Node NotReady because base components failed:** kubelet/runtime/CNI/VM/network.
2. **Node still Ready yet Pods Pending due to insufficient allocatable:** inspect `FailedScheduling` Events and requests/taints/affinity.
3. **Node under pressure/eviction:** inspect conditions, Pod Events, OOM/eviction signals, and disk/memory/PID usage.
4. **Workloads running yet application errors:** move to logs/health checks/Service/EndpointSlice; do not blame the Node by default.

### Step 7 — Choose safe mitigation

Depending on severity and permissions, actions may include resolving network/VM faults, recovering kubelet/runtime, clearing DiskPressure, or scaling Node group capacity. For a reachable Node needing maintenance, **cordon** it to block new Pods; if workloads must move, consider **drain** after evaluating `PodDisruptionBudget`, local data, and availability.

```bash
# Example state-mutating operational commands
kubectl cordon <node-name>

# Use only after evaluating PDBs, DaemonSets, and emptyDir data
kubectl drain <node-name> \
  --ignore-daemonsets --delete-emptydir-data --timeout=10m

# After Node is healthy and verified, re-enable scheduling
kubectl uncordon <node-name>
```

**Do not mechanically run `drain` on an unreachable Node.** Eviction may block or time out; running Pods on the host may not actually terminate; PodDisruptionBudgets and volumes can make workload migration unsafe. `--delete-emptydir-data` permits losing `emptyDir` contents, so use it only once consequences are assessed. Never default to `--force` or flags that bypass safety guards.

If the Node belongs to a managed Node group/Auto Scaling Group, replace it through the provider's workflow and infrastructure-as-code pipeline; avoid manual host edits that autoscalers/controllers will revert.

### Step 8 — Verify real recovery

After fixing the root cause:

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>

kubectl get pods -A --field-selector spec.nodeName=<node-name> -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Verify `Ready=True`, fresh Lease renewals, resolved pressure conditions/taints, target Pods reaching `Ready`, and workload controllers holding desired replicas. If the incident impacted users, also verify Service/EndpointSlice/Ingress and application error/latency metrics. `Ready=True` on the Node **is not enough** to confirm full service recovery.

## 6. Analyzing Three Typical Scenarios

### Scenario A — Node `Ready=Unknown`, Lease stops updating

Suppose `worker-b` was healthy before 10:05. At 10:10, `kubectl get nodes` reports `NotReady`. `Ready=Unknown` with a reason stating kubelet stopped posting status, and Lease `renewTime` stops advancing.

Workflow:

1. Check whether other Nodes and the API server are healthy.
2. Inspect Node controller Events, Node Lease, Node addresses, and host/VM status via authorized tools.
3. Verify the Node → API server network path, kubelet, and base services if the host is still reachable.
4. Assess critical Pods running on the Node; for stateful workloads, ensure storage safety before migrating.
5. After fixing, wait for convergence and verify Lease, `Ready`, and workloads.

`NotReady` alone never proves "hardware/VM is dead". The cause may be network routing or authentication while the VM continues running.

### Scenario B — Fresh Lease yet Node `Ready=False`

Node `worker-c` still renews its Lease, yet `Ready=False` with `reason/message` stating the container runtime is not ready. Here, the control plane still receives heartbeats; the priority branch is **runtime and kubelet**.

Inspect kubelet/runtime logs, CRI socket, filesystem capacity, and related system Pods. After fixing the runtime, verify the Node returns to `Ready=True` and Pods can be created/run normally. Restarting the runtime without checking running Pods can cause additional disruption.

### Scenario C — Node `Ready=True` yet Pods fail to schedule

Node `worker-d` is `Ready=True` with no `DiskPressure`/`MemoryPressure`, yet Pod Events report `0/3 nodes are available: Insufficient cpu`.

There is no evidence of a lost heartbeat. Inspect `Allocatable`, `Allocated resources`, Pod requests, and node affinity/taint configs. If the scheduler has no remaining request capacity, viable paths include tuning requests based on real usage, scaling Node capacity, or rebalancing workloads. Never edit kubelet or strip taints arbitrarily.

## 7. Safe Hands-On Exercise: Snapshotting Node State and Building a Diagnostic Table

This lab **never intentionally breaks a Node, exhausts RAM/disk, or mutates Node state**. Run it on a learning cluster or environment where reading Node details is permitted. In production, strictly follow RBAC scope and observation policies.

### 7.1. Read-only state collection

Pick a Node from `kubectl get nodes` and substitute `<node-name>`:

```bash
kubectl config current-context
kubectl get nodes -o wide

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{"; "}{.reason}{"; "}{.lastTransitionTime}{"\n"}{end}'

kubectl get node <node-name> \
  -o jsonpath='{.spec.unschedulable}{"\n"}'

kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'

kubectl describe node <node-name>
```

If you lack `get lease` permission, record "unauthorized" and proceed with conditions/Events. Never fill gaps with guesses.

### 7.2. Inspect Pods on the Node and Events

```bash
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

kubectl get events -A \
  --field-selector involvedObject.kind=Node,involvedObject.name=<node-name> \
  --sort-by=.metadata.creationTimestamp

# Optional: if Metrics API is ready
kubectl top node <node-name>
```

Cross-check Node `Ready`, pressure conditions, taints, Lease, and Pod states on the Node. Then populate an observation table:

| Data | Sample Entry | How Used |
| --- | --- | --- |
| Cluster / Node | `training-cluster / worker-1` | Avoid wrong-infrastructure mix-ups |
| Node Ready | `True` | Assess readiness |
| Lease renewTime | Recent UTC timestamp near check time | Assess heartbeat |
| Memory/Disk/PIDPressure | `False / False / False` | Identify pressure |
| Allocatable / allocated requests | `3.5 CPU / 3.1 CPU` | Assess scheduling capacity |
| Taints / unschedulable | `none / false` | Check Pod placement restrictions |
| Notable Pods/Events | `0 Pending; no recent warning` | Cross-check workloads |

Values in this table are examples only, **not live output from any cluster**.

### 7.3. Classify three simulated data samples

| Sample | Observation | Priority Conclusion |
| --- | --- | --- |
| A | `Ready=Unknown`; Lease stopped renewing; Pods lost readiness | Investigate lost heartbeat/connectivity and VM/kubelet |
| B | `Ready=False`; fresh Lease; `reason` says runtime not ready | Investigate container runtime/CNI/kubelet |
| C | `Ready=True`; fresh Lease; Pod Event `Insufficient memory` | Investigate requests and allocatable/scheduling |

Write one primary hypothesis and one next piece of evidence to verify for each sample. This is an isolation-reasoning exercise; no destructive action on any Node is needed to practice.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`NotReady` definitely means the server is powered off" | Could be kubelet, network, auth, runtime, or VM; verify Lease and infrastructure evidence. |
| "`Ready=False` and `Ready=Unknown` are the same" | `False` usually reflects an observed error; `Unknown` indicates loss of reliable status from the Node. |
| "`SchedulingDisabled` means the Node is broken" | Usually `spec.unschedulable=true` after cordon; the Node can still be Ready. |
| "Old `lastHeartbeatTime` in Node status means lost heartbeat" | Leases may renew more frequently; read both and consider cluster settings. |
| "Low CPU usage means more Pods can always schedule" | The scheduler evaluates requests, allocatable capacity, and scheduling constraints. |
| "No `MemoryPressure=True` means OOM cannot happen" | Containers can still OOM from their own limits or local spikes. |
| "`kubectl top node` failing means the Node is NotReady" | Metrics API/Metrics Server could be down or permissions lacking. |
| "Removing a pressure taint fixes the error" | Taints reflect real conditions needing resolution; removing them manually makes things worse. |
| "Node returning to Ready means the application is healthy" | Must verify Pod Ready, replicas, endpoints, and live requests. |
| "Drain is always safe on a NotReady Node" | Drain safety depends on PDBs, Node connectivity, storage, and acceptable disruption. |

## 9. Operational Workflow Summary

| Question | Checkpoints |
| --- | --- |
| Is the cluster reachable? | `kubectl cluster-info`, `kubectl get nodes` |
| Is the Node Ready, False, or Unknown? | `kubectl describe node <node>`, `.status.conditions` |
| Is the heartbeat updating? | `kubectl get lease <node> -n kube-node-lease` |
| Are there resource pressures? | `MemoryPressure`, `DiskPressure`, `PIDPressure`, Events, metrics |
| Can the Node still accept new Pods? | `.spec.unschedulable`, taints, requests, allocatable |
| Which workloads are affected? | `kubectl get pods -A --field-selector spec.nodeName=<node>` |
| Is the fault in kubelet, runtime, or CNI? | Kubelet/runtime/CNI logs per access rights and platform |
| Did it recover after remediation? | Ready/Lease/Pod/replicas and live service access paths |

Sequence to remember: **confirm blast radius → read Node conditions → check Lease → check pressure/resources → inspect Pods/Events → investigate kubelet/runtime/network → remediate cleanly → verify workloads**. Following this evidence chain prevents treating a normal scheduling bottleneck as a lost-heartbeat Node outage.

### Official Kubernetes documentation

- [Nodes — Node status, conditions, and heartbeats](https://kubernetes.io/docs/concepts/architecture/nodes/)
- [Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)
- [Reserve compute resources for system daemons](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/)
- [Safely drain a node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/)
- [Debugging Kubernetes nodes with crictl](https://kubernetes.io/docs/tasks/debug/debug-cluster/crictl/)
