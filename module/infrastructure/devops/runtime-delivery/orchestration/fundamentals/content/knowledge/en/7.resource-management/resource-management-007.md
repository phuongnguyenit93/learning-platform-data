# Understanding How Memory and Disk Pressure Keep or Evict Workloads from a Node

A Kubernetes node can keep running kubelet and the container runtime yet lack enough memory or disk space to sustain all of its workloads. When resources drop too low, kubelet monitors pressure signals and may proactively terminate Pods to protect the node. Pods terminated by this mechanism undergo **node-pressure eviction**.

To understand why a workload stays on a node or gets pushed off it, distinguish node-wide resource pressure from a single container's resource limit. A container exceeding its memory limit can be OOM-killed by the kernel; a node running low on memory can prompt kubelet to evict a Pod; a node running low on disk space or inodes can prompt kubelet to evict Pods consuming heavy ephemeral storage. These are distinct mechanisms with different indicators and remedies.

## 1. What Is Node Resource Pressure?

A node runs the operating system, kubelet, the container runtime, system processes, and Pods. All of them share CPU, memory, filesystems, and other finite resources. When a resource approaches a level that cannot be safely sustained, the node enters a pressure state.

Common node conditions:

| Node Condition | Meaning | Example Causes |
| --- | --- | --- |
| `MemoryPressure` | Node lacks available memory | Workloads growing working set, memory leaks, poorly set requests/limits |
| `DiskPressure` | Node lacks filesystem space or inodes per kubelet-monitored signals | Rapid log growth, images and writable layers consuming space, `emptyDir` writing large data |
| `PIDPressure` | Node approaches its process-count limit | Applications spawning too many processes or threads |

This lesson focuses on `MemoryPressure` and `DiskPressure`, as they most directly determine whether Pods and temporary data remain on a node.

### 1.1. Node Pressure Differs from a Container Hitting Its Limit

Resource limits apply to a container or container group through kernel/runtime controls. Node pressure reflects the overall resource state of the entire node. For example:

- A container with a 512 MiB memory limit can be OOM-killed when it exceeds that cap, even while the node still has plenty of memory.
- A node can run out of memory due to multiple Pods growing usage together, system processes, or kernel caches. Kubelet may evict a Pod to relieve node-wide pressure.
- A container can fill its allowed ephemeral storage, or the entire node filesystem can run out of space or inodes. These two scenarios must be inspected at different scopes.

Accordingly, `OOMKilled`, `Evicted`, `MemoryPressure`, and `DiskPressure` are not interchangeable terms.

## 2. Kubelet Monitors Pressure Signals

Kubelet on each node observes resource signals and compares them against configured eviction thresholds. When a signal crosses a threshold, the eviction manager can trigger resource reclamation by terminating Pods.

### 2.1. Memory Signals

A common signal is `memory.available`, reflecting available memory as calculated by kubelet on the node. It is not simply total RAM minus memory usage reported by an arbitrary command; the calculation accounts for memory regions and operating system information used by kubelet.

When available memory drops below the threshold, kubelet may set the `MemoryPressure` condition and start eviction. The goal is to free memory before the node becomes inoperable or the kernel must OOM-kill critical system processes.

### 2.2. Filesystem and Inode Signals

Kubelet can monitor signals such as:

| Signal | Monitored Scope |
| --- | --- |
| `nodefs.available` | Free space on the node's primary filesystem |
| `nodefs.inodesFree` | Free inodes on the primary filesystem |
| `imagefs.available` | Free space on the filesystem storing images/container data if the node uses a separate image filesystem |
| `imagefs.inodesFree` | Free inodes on the image filesystem |
| `containerfs.available` | Free space on the container filesystem if configuration/runtime supports separating it |
| `containerfs.inodesFree` | Free inodes on the container filesystem if supported |

Exact signal names and availability depend on filesystem layout, container runtime, and Kubernetes version. Not every cluster separates `imagefs` or `containerfs`. Verify the node's actual disk layout before interpreting metrics.

Capacity and inodes are two separate limits. A node can still have many gigabytes free yet run out of inodes because millions of tiny files were created. In that case, creating new files fails even though `df -h` shows plenty of space; also inspect `df -i`.

### 2.3. Hard and Soft Eviction Thresholds

Kubelet supports configuring eviction thresholds per signal:

- **Hard eviction threshold:** once a signal crosses the threshold, kubelet can begin eviction immediately with no grace period wait.
- **Soft eviction threshold:** once a signal drops below the threshold, kubelet waits for a configured grace period before evicting if the condition persists.

Common parameters include `evictionHard`, `evictionSoft`, `evictionSoftGracePeriod`, and `evictionMinimumReclaim`. `evictionMinimumReclaim` sets the minimum amount of resources kubelet attempts to reclaim after crossing a threshold, preventing it from freeing only a tiny amount and immediately re-entering pressure.

Thresholds must be tuned to node capacity, OS, workloads, and log/cache growth rates. Setting thresholds too close to exhaustion can leave the node insufficient time to react; setting them too high can evict Pods prematurely and reduce resource efficiency.

## 3. How Does Node-Pressure Eviction Work?

When kubelet detects a signal crossing an eviction threshold, it identifies Pods that can be terminated to free resources. Pod selection relies on multiple criteria, typically considering:

1. Whether the Pod is consuming more resources than its corresponding requests.
2. Pod priority.
3. Resource usage relative to requests.

Under memory pressure, Pods consuming memory well above their requests tend to be chosen before Pods staying within their requests. Priority also influences selection order. Under ephemeral-storage pressure, local ephemeral-storage usage and matching requests are key inputs.

QoS class helps indicate resource assurance levels and which Pods are more exposed, but you should not rely solely on the QoS label to predict exact eviction order. Kubelet evaluates usage, requests, priority, and live conditions.

### 3.1. What Happens to an Evicted Pod?

When kubelet evicts a Pod due to node pressure, the Pod is terminated and typically receives status `Failed`, reason `Evicted`, and a message explaining the resource pressure. Kubelet attempts to stop the workload following Pod termination procedures, bounded by timing and node health.

If the Pod belongs to a Deployment, ReplicaSet, StatefulSet, or another controller, the controller can create a replacement Pod. The new Pod is scheduled based on the cluster's current state. If nodes remain under pressure or no suitable node exists, the replacement Pod may stay `Pending`.

Eviction does not move the existing Pod intact to another node. Normally the old Pod terminates; the controller creates a new Pod with a new UID; and the scheduler selects a node for the new Pod.

### 3.2. PDBs Do Not Prevent Node-Pressure Eviction

A PodDisruptionBudget (PDB) limits certain voluntary disruptions, such as API-driven evictions during node drains. Node-pressure eviction is an involuntary disruption initiated by kubelet to protect the node. A PDB does not guarantee keeping a Pod alive against node-pressure eviction.

Therefore, PDBs cannot substitute for proper requests/limits, node capacity reserves, spreading replicas across failure domains, or fault-tolerant application design.

## 4. MemoryPressure and Workload Impact

### 4.1. Memory Requests, Limits, and Usage

A memory request is the memory a Pod asks for so the scheduler can evaluate node placement. A memory limit sets a usage cap on the container via cgroups. Memory usage is the actual memory the workload is currently consuming.

| Attribute | Role | What Cannot Be Inferred |
| --- | --- | --- |
| `requests.memory` | Used by the scheduler for resource accounting and by kubelet to compare usage against request during eviction | Not a ceiling that processes cannot exceed |
| `limits.memory` | Caps container memory via cgroups | Not a guarantee that the node always has enough RAM for every container |
| Memory usage | Shows how much the workload is consuming at measurement time | A single sample cannot reliably predict load peaks or memory leaks |

If memory usage rises past the limit, the container can be OOM-killed. If multiple Pods consume memory until the node lacks `memory.available`, kubelet may evict Pods via node pressure. Determine which scenario occurred before modifying limits.

### 4.2. OOMKilled vs. Evicted

| Indicator | Mechanism | Scope of Impact |
| --- | --- | --- |
| Container `reason: OOMKilled`, often exit code 137 | Kernel OOM killer terminates process/container, usually for exceeding the cgroup memory limit or OOM pressure | Affected container stops; kubelet may restart it per `restartPolicy` |
| Pod `reason: Evicted`, message mentions memory pressure | Kubelet proactively evicts the Pod because the node lacks memory | Pod terminates; controller may create a replacement Pod on another node |
| Node condition `MemoryPressure=True` | Kubelet reports the node is under memory pressure | Scheduler and control components may restrict new Pods from being placed on the node |

Not every `OOMKilled` proves the node has `MemoryPressure`; a container can hit its limit while the node still has free RAM. Conversely, a Pod can be evicted due to `MemoryPressure` even if its containers have not hit their individual memory limits.

### 4.3. QoS Class and Eviction Susceptibility

Kubernetes assigns Pods to three QoS classes based on CPU and memory requests/limits:

- **Guaranteed:** every container in the Pod declares both CPU and memory requests and limits, with request equal to limit for each resource.
- **Burstable:** the Pod has at least one request or limit, but does not satisfy all Guaranteed criteria.
- **BestEffort:** no container in the Pod declares any CPU or memory request/limit.

Under memory pressure, BestEffort Pods are usually affected first because they have no requests serving as a baseline assurance. Burstable Pods using memory above their requests can also be prioritized for eviction. Guaranteed Pods tend to be better protected when operating within configured bounds, though they are not invulnerable; nodes can still face severe pressure or system-level OOM conditions.

Illustrative requests and limits configuration:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
```

A Pod with the configuration above typically falls into the Burstable QoS class. The 256 MiB memory request acts as the scheduling baseline and usage comparison point; the 512 MiB limit caps the container. If the application normally uses 400 MiB, the request may understate steady demand and leave the Pod flagged as exceeding its request when the node undergoes pressure.

### 4.4. CPU Throttling Differs from Memory Pressure

CPU limits are typically enforced via quota/throttling. When a container wants more CPU than its quota within a configured interval, its execution time is restricted; the container is not OOM-killed merely for hitting a CPU limit.

High CPU usage can slow down applications, raise latency, and indirectly prolong request handling. However, CPU pressure is not the same mechanism as memory eviction. Inspect CPU throttling metrics and latency rather than assuming a CPU limit caused a Pod to be `Evicted` for memory.

## 5. DiskPressure and Local Ephemeral Storage

### 5.1. What Data Consumes Ephemeral Storage?

Local ephemeral storage is temporary storage tied to the node and workload lifecycle. Common consumers include:

- Container writable filesystem layers (writable layer).
- Container logs written to stdout/stderr and stored on the node.
- Data inside `emptyDir` volumes backed by the node's filesystem.
- Temporary files, caches, or intermediate files created by applications on the local filesystem.

These consumers can grow rapidly even when the primary database lives on a PersistentVolume or external service. When the node filesystem approaches full capacity, kubelet may evict Pods to reclaim space.

An `emptyDir` can use memory (`medium: Memory`), in which case data is backed by tmpfs and consumes memory rather than local disk. A default filesystem-backed `emptyDir` consumes the node's local ephemeral storage. Distinguish these two configurations when investigating pressure.

### 5.2. Ephemeral Storage Requests and Limits

Containers can declare `ephemeral-storage` in requests and limits. Requests help the scheduler account for local ephemeral storage during placement. Limits set a local ephemeral-storage cap that kubelet monitors and enforces according to filesystem configuration/capabilities.

Example:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
    ephemeral-storage: "1Gi"
  limits:
    cpu: "1"
    memory: "512Mi"
    ephemeral-storage: "4Gi"
```

This example covers a single container. If a Pod has multiple containers and `emptyDir` volumes, calculate total local storage demand across the whole Pod. A Pod without an ephemeral-storage request can still write temporary data, but the scheduler lacks that request figure to account for it fully.

When a container or Pod exceeds its ephemeral-storage limit, kubelet can evict the Pod. Even when no individual Pod exceeds its limit, a node can still hit `DiskPressure` due to aggregate growth across logs, images, writable layers, `emptyDir`, and system data.

### 5.3. Filesystem Space and Inodes

`DiskPressure` can arise from:

- Low `nodefs.available`: the primary node filesystem is nearly full.
- Low `imagefs.available`: the filesystem holding images/container data is nearly full.
- Low `containerfs.available`: a separate container filesystem is nearly full if configured.
- Low `*.inodesFree`: inodes exhausted even though remaining byte capacity may still look sizable.

Identifying which filesystem is full points you to the right data source. For example, pruning unused images can free space on the image filesystem; trimming logs or temporary files can relieve the node filesystem. Do not manually delete container runtime data directories without understanding runtime state and supported cleanup procedures.

### 5.4. PersistentVolumes Do Not Always Prevent DiskPressure

PersistentVolumes separate durable data from container writable layers, but do not automatically protect nodes from all forms of `DiskPressure`. Pods can still write logs, caches, or temporary files on the node. Some local storage backends also directly rely on the node's filesystem.

When an application needs durable data, use appropriate volumes or storage services while simultaneously bounding and monitoring logs, `emptyDir`, writable layers, and node filesystems. Backups must also be designed separately because a persistent volume does not automatically mean backups exist.

## 6. Node Conditions, Taints, and Accepting New Pods

When kubelet detects node pressure, the corresponding node condition flips to `True`. Kubernetes can also add taints so the scheduler avoids placing new Pods onto pressured nodes:

| Condition | Common Taint | Effect |
| --- | --- | --- |
| `MemoryPressure` | `node.kubernetes.io/memory-pressure` | `NoSchedule` |
| `DiskPressure` | `node.kubernetes.io/disk-pressure` | `NoSchedule` |
| `PIDPressure` | `node.kubernetes.io/pid-pressure` | `NoSchedule` |

A `NoSchedule` taint prevents new Pods without a matching toleration from scheduling onto the node. It does not automatically evict all running Pods. Kubelet's eviction manager may still select running Pods to reclaim resources. Pods with a matching toleration can be considered by the scheduler, though a toleration does not guarantee the node has enough resources or that the workload will run safely on a pressured node.

For memory pressure, Kubernetes applies special handling to certain system Pods or specially configured Pods. Do not broadly add tolerations for pressure taints to force workloads onto resource-starved nodes; verify the justification and fault tolerance first.

## 7. What Determines Whether a Pod Is Kept or Evicted?

Kubelet evaluates resource usage, requests, and priority when selecting Pods. Several design practices reduce the chance of critical workloads being evicted:

1. Declare requests close to steady usage while accounting for reasonable load peaks.
2. Set limits based on how the application handles restriction; avoid setting memory limits below legitimate workload demand.
3. Use PriorityClass to distinguish workload criticality, while recognizing priority cannot create extra resources on a node.
4. Spread replicas across multiple nodes or zones using affinity/topology spread to avoid single-node dependency.
5. Maintain sufficient node headroom for system processes, kubelet, runtime, and load swings.
6. Bound logs, caches, `emptyDir`, and temporary data to avoid filling filesystems.
7. Use PDBs for voluntary disruptions and design applications to tolerate involuntary disruptions too.

Priority can influence eviction order, but is not an absolute guarantee. If a node faces severe resource exhaustion, even high-priority workloads can be affected or the node can become unstable.

## 8. Configuration Example and Analysis

Suppose a node has 8 GiB of allocatable memory and the four Pods below are consuming about 7.5 GiB in total, bringing available memory near the eviction threshold:

| Pod | Illustrative QoS | Memory Request | Memory Usage | Priority |
| --- | --- | ---: | ---: | ---: |
| `api-a` | Burstable | 1 GiB | 1.2 GiB | 100 |
| `worker-b` | Burstable | 1 GiB | 3 GiB | 50 |
| `batch-c` | BestEffort | None | 1.5 GiB | 0 |
| `system-d` | Guaranteed | 2 GiB | 1.8 GiB | 1000 |

If the node begins running low on memory, `batch-c` has no requests; `worker-b` is using significantly more than its request. These signals make them likely candidates for earlier consideration depending on eviction ranking and specific conditions. `system-d` has high priority and usage below its request, so it is generally better protected in this example. However, this is only an illustration of how to read the criteria; you cannot predict the exact evicted Pod from a table alone because selection also depends on signals, ranking, and overall node state.

If `worker-b` is evicted, the old Pod terminates with reason `Evicted`. If it belongs to a Deployment, the controller creates a replacement Pod. The new Pod must be scheduled onto a node with enough requests and free of blocking pressure taints. If all nodes lack memory, the new Pod may stay `Pending`.

## 9. Diagnosing MemoryPressure

Start by inspecting node conditions and resource levels:

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl top node <node-name>
kubectl top pods -A --sort-by=memory
```

Then inspect affected Pods:

```bash
kubectl get pods -A -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl logs <pod-name> -n <namespace> --previous
kubectl get events -A --sort-by=.lastTimestamp
```

Distinguish:

- `reason: OOMKilled`: check container memory limit, usage, logs, and metrics.
- `reason: Evicted` with a memory-pressure message: check node conditions, eviction events, requests, and priority.
- New Pod `Pending`: check `FailedScheduling` events, requests, and node allocatable across remaining nodes.
- `MemoryPressure=True` without Pod eviction yet: kubelet may be within a grace period or have not yet selected a candidate; check timestamps and eviction configuration.

`kubectl top` requires Metrics Server or a compatible metrics source. Metrics data can lag and does not replace kernel/cgroup details during deep OOM investigations.

## 10. Diagnosing DiskPressure

Check node conditions and events first:

```bash
kubectl describe node <node-name>
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe pod <pod-name> -n <namespace>
```

On the node, operators with OS access can use the following commands to identify filesystem and inode usage:

```bash
df -h
df -i
du -xhd1 /var 2>/dev/null
du -xhd1 /var/log 2>/dev/null
```

Exact paths for the container runtime and kubelet vary by distribution and configuration. Use `df -h` and `df -i` to identify mount points before tracking down large directories. Avoid directly deleting active runtime data.

Inspect common consumers:

- Container logs growing abnormally or lacking log rotation.
- `emptyDir` holding uncleaned temporary files.
- Writable layers expanding because applications write files inside the container filesystem.
- Old or unused images filling the image filesystem.
- Continuous creation of tiny files exhausting inodes.
- Pods missing ephemeral-storage requests/limits, leaving usage unbudgeted and uncapped.

Once the source is identified, reclaim space through supported runtime or logging mechanisms; fix the application to bound storage, clean temporary data, and configure retention. If a Pod was evicted, confirm the controller created a replacement Pod and the new node has adequate disk space before concluding the incident is resolved.

## 11. Measures to Reduce Eviction Risk

### 11.1. Budgeting Requests and Limits

Measure usage across multiple load cycles, including peak hours and periodic jobs. Set requests close enough to demand for sound scheduler placement; set limits to govern consumption and protect nodes. Do not copy a single set of request/limit values across workloads with different memory and I/O profiles.

### 11.2. Keeping System Headroom

Nodes need resources for the OS, kubelet, container runtime, daemons, and background tasks. Configuring `systemReserved` and `kubeReserved` reserves system resources according to cluster administration practices. Treating 100% of capacity as Pod resources can push nodes into pressure even when total requests appear to fit.

### 11.3. Managing Logs and Temporary Data

Configure log rotation/retention policies, bound `emptyDir` sizes where appropriate, and clean temporary files after tasks finish. Monitor both byte capacity and inodes. Avoid using container writable filesystems to store business data that needs long-term retention.

### 11.4. Workload Distribution and Reserves

Use topology spread or anti-affinity to avoid concentrating all replicas on one node or zone. Keep enough spare capacity on remaining nodes so workloads can reschedule after eviction or node failure. Adding replicas does not solve resource shortages if the cluster lacks capacity.

### 11.5. Setting Priority and PDBs for Their Intended Purpose

PriorityClass expresses the relative importance of Pods in certain scheduling and eviction decisions. Do not assign high priority to every workload, as that eliminates differentiation. PDBs protect Pod availability during certain voluntary disruptions; they do not block node-pressure eviction.

## 12. Hands-On Exercises

### Exercise 1: Distinguishing OOMKilled and Evicted

Review two lab incident descriptions: one container `OOMKilled` after exceeding its memory limit; one Pod evicted by kubelet due to node `MemoryPressure`. Record `reason`, `exitCode`, Pod phase, node conditions, and events in each case.

Answer: Which mechanism terminates a process? Which mechanism terminates the entire Pod? When does a controller create a replacement workload?

### Exercise 2: Observing DiskPressure and Ephemeral Storage

On a recoverable test node, create a workload writing temporary data into `emptyDir` with an appropriate limit. Monitor ephemeral-storage usage, events, and node conditions. Stop the exercise before exhausting the node's filesystem.

Answer: Which filesystem holds the data? What happens when the Pod is evicted? How do you cap or clean up temporary data?

### Exercise 3: Comparing Requests and Usage

Run Pods with varying requests in a lab namespace. Observe allocated requests on nodes and usage via metrics. Modify requests in the Pod template and watch where the scheduler places new Pods.

Answer: Why can a node with low usage still reject new Pods due to insufficient allocatable requests?

### Exercise 4: Reading Node Pressure Signals

Collect `kubectl describe node`, `kubectl describe pod`, events, and metrics. Identify which indicators belong to node conditions, which belong to container state, and which belong to Pod phase.

## 13. Operational Checklist

- [ ] Have I identified whether the pressure is in memory, filesystem capacity, or inodes?
- [ ] Does the node condition show `MemoryPressure` or `DiskPressure`?
- [ ] Was the Pod `OOMKilled` or evicted by kubelet with reason `Evicted`?
- [ ] Are the Pod's requests, limits, usage, and PriorityClass appropriate?
- [ ] Is QoS class properly determined from CPU/memory requests and limits?
- [ ] Is ephemeral storage for writable layers, logs, and `emptyDir` budgeted?
- [ ] Does the node use a separate image/container filesystem; which mount point is filling up?
- [ ] Are inodes exhausted even though byte space remains?
- [ ] Did the controller create a replacement Pod and do nodes have enough capacity to schedule it?
- [ ] Is a PDB mistakenly being relied upon to prevent node-pressure eviction?
- [ ] Have log rotation, cleanup, backups, and retention been verified?

Learners master this topic when they can distinguish memory-limit OOMs from node-pressure eviction, explain why kubelet retains or evicts Pods based on usage, requests, and priority, and trace `DiskPressure` back to logs, images, writable layers, `emptyDir`, or inodes. These skills help design requests/limits, distribute workloads, and keep clusters stable under resource constraints.
