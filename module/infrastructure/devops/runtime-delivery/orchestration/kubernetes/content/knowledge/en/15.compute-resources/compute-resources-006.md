# Ephemeral Storage Resources and the Impact of Logs or Local Files

## 1. Why Can a Pod Be Evicted Even When CPU and RAM Are Normal?

An HTTP Deployment shows low CPU utilization, stable memory, and zero liveness probe failures. Yet during peak traffic, several Pods terminate with `Evicted`, and the node reports `DiskPressure`. Closer inspection reveals the app writes verbose logs to stdout and stores temporary files in `/tmp`. That data is not on a PVC—it is consuming **the node's local ephemeral storage**.

In Kubernetes, the **`ephemeral-storage`** resource lets you declare demand and limits for node-local temporary storage tracked by kubelet. It spans layers such as container writable layers, container logs, and disk-backed `emptyDir` volumes. Misunderstanding this mechanism causes operational issues:

- The scheduler packs too many Pods onto a node because workloads declare no temporary disk demand.
- A Pod writes large files into its writable layer or `emptyDir`, exhausting node space.
- Stdout/stderr logs consume excessive disk due to high write rates or inadequate rotation/collection settings.
- Pods are evicted, controllers spin up replacement Pods, and temporary data inside the old Pods vanishes.
- A node enters `DiskPressure` even though **no single Pod exceeded its own limit**, due to image caches, system logs, or combined consumption across workloads.

This lesson belongs to the **Compute Resources** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It supports deploying, updating, monitoring, and troubleshooting Pods, Deployments, Services, scheduling, and storage using desired state, bounded resources, and safe operations.

### Objectives

After this lesson, you will be able to:

1. Distinguish local ephemeral storage from RAM, image layers, PVCs, memory-backed `emptyDir`, and other volume types.
2. Properly declare `resources.requests.ephemeral-storage` and `resources.limits.ephemeral-storage`; understand `Mi`/`Gi` units and how the scheduler/kubelet use them.
3. Analyze the impact of files in the writable layer, `emptyDir` files, and stdout/stderr logs on disk consumption.
4. Explain eviction from exceeding Pod local limits vs. eviction from node `DiskPressure`, without confusing either with `OOMKilled`.
5. Use `kubectl` and appropriate metrics sources to diagnose issues, recognizing the limitations of `kubectl top`.
6. Practice writing a small, bounded dataset, inspecting the Pod, and verifying that temporary data disappears when the Pod is recreated.
7. Recommend request/limit policies, monitoring, log rotation, durable storage, and incident runbooks.

> **Lab safety:** Never intentionally fill a node's disk, never create infinite write loops, and never modify `/var/lib/kubelet` or `/var/log` on the node. This lab writes only about 8 MiB of test data inside a dedicated namespace and never intentionally triggers eviction.

## 2. What Does Local Ephemeral Storage Include?

**Ephemeral** means temporary data tied to an execution lifecycle; it does not imply all such data lives in the same filesystem or is bounded by one mechanism.

Key components Kubernetes accounts for under **Pod local ephemeral storage**:

| Location | Example | Lifecycle behavior |
| --- | --- | --- |
| **Container writable layer** | Files created at `/tmp/report.tmp` or `/var/cache/app` without another volume mounted | Tied to the **container instance**; may be lost when the container is recreated |
| **Container logs** | Data written to stdout/stderr, saved by the container runtime/kubelet as log files on the node | Resides on node storage; governed by kubelet/runtime rotation and retention |
| **Disk-backed `emptyDir`** | `/scratch`, intermediate batch files, short-lived cache shared across containers | Tied to the **Pod**; usually survives container restarts but is lost when the Pod is deleted/evicted |
| **Other node system storage** | Image cache, node logs, container runtime data | Can create filesystem pressure; not all of it is billed to **individual Pod limits** |

### 2.1. Data Write Path Diagram

```mermaid
flowchart TB
    App["Process inside container"] -->|"Writes /tmp with no volume mount"| RW["Container writable layer"]
    App -->|"Writes stdout/stderr"| CRI["Container runtime log files"]
    App -->|"Writes mounted /scratch"| ED["Disk-backed emptyDir"]
    App -->|"Writes mounted tmpfs /memory"| MEM["emptyDir medium: Memory"]
    App -->|"Writes mounted PVC /data"| PVC["PersistentVolume / storage backend"]
    RW --> DISK["Node local disk and kubelet accounting"]
    CRI --> DISK
    ED --> DISK
    MEM --> RAM["Container/Pod memory accounting"]
    PVC --> STORAGE["PV/CSI and backend rules"]
```

**Key point:** You cannot tell whether a path counts toward `ephemeral-storage` purely from names like `/tmp`, `/var/log`, or `/data`. You must know whether that path sits on the **container writable layer** or a **mounted volume**, and what type of volume it is.

### 2.2. Storage Types Not to Conflate

- **`emptyDir.medium: Memory`** uses tmpfs, which normally counts toward **memory usage** and can cause RAM limit/OOM issues. It is **not** a loophole to dodge both disk and RAM quotas.
- **PVCs/PVs** are managed by storage backends with their own lifecycle and quotas; PVC capacity is not treated as the Pod's `requests.ephemeral-storage`.
- **Image layers** pulled and cached by the node consume runtime filesystem space, yet shared image layer size is not directly billed as writable-layer usage inside a Pod's limit.
- **`hostPath`** or external volumes can consume node disk without full local ephemeral storage accounting/limits like `emptyDir`. Avoid using `hostPath` to bypass limits.
- **Generic ephemeral volumes** are provisioned via PVC/CSI mechanics and differ from local `ephemeral-storage` for writable layers/logs/`emptyDir`. Having "ephemeral" in the name **does not make it the `resources.ephemeral-storage` resource**.

When designing workloads, separate **caches/scratch files**, **logs**, **business data requiring durability**, and **sensitive data** before choosing where each lives.

## 3. `ephemeral-storage` Requests and Limits

Kubernetes supports container-level ephemeral storage declarations with syntax similar to CPU and RAM:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
    ephemeral-storage: "100Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
    ephemeral-storage: "500Mi"
```

**`requests.ephemeral-storage`** and **`limits.ephemeral-storage`** do not mean the same thing.

### 3.1. `requests` Help the Scheduler Budget Capacity

The scheduler uses Pod resource requests when evaluating node placement against node **allocatable** capacity and already-committed requests.

For example, if a node advertises **20 GiB allocatable ephemeral-storage** in Kubernetes and existing Pods already request 17 GiB, a new Pod requesting 4 GiB may fail to schedule there even if `df` currently shows plenty of free disk.

Keep clear:

- A request is **for placement math**, not a dedicated disk partition pre-carved by kubelet on the filesystem.
- A Pod may **actually use less or more than its request** while running.
- A Pod can sit `Pending` because total requests exceed allocatable while live disk usage is low.
- Omitting requests or setting them too low makes the scheduler **underestimate demand**; when workloads actively write logs/files, nodes face pressure.

For multi-container Pods, the scheduler's effective request accounts for app containers, init containers, and specific scheduling rules; **do not use simple addition** for every Pod containing init containers or native sidecars. In the single-container lab below, the Pod request equals that container's request.

### 3.2. `limits` Help Kubelet Detect Excessive Usage

The limit sets the local ephemeral storage consumption threshold monitored by kubelet for the container/Pod. Depending on configuration and tracking:

- Kubelet can detect when a single container's **writable layer plus logs** exceeds its declared `limits.ephemeral-storage`.
- Kubelet can evaluate **combined usage across containers and disk-backed `emptyDir` volumes** against the effective Pod-level limit aggregated from container limits.
- Kubelet can mark **the Pod for eviction** upon detecting a breach. This behaves differently from CPU throttling or cgroup memory limits.

**Do not treat an ephemeral-storage limit as a synchronous "hard filesystem quota" blocking write byte N immediately.** Kubelet measures periodically or via supported accounting mechanisms. An application can briefly overshoot the limit before kubelet acts, or the filesystem/node can fill up before metrics refresh.

### 3.3. When Containers Omit Requests/Limits

If an app declares no ephemeral storage:

- The scheduler lacks visibility into how much temporary disk the workload requires.
- A container can keep writing until constrained by another filesystem/quota or node pressure.
- The Pod can still face **node-pressure eviction** even without `limits.ephemeral-storage`.
- Namespaces with `ResourceQuota`/`LimitRange` may reject admission or supply default values per policy.

**Best practice:** Pick requests from typical measured usage or a suitable percentile plus headroom for logs/batches, and set limits at an acceptable cap for runaway writes. Do not set `limit=request` just to look tidy if the app has legitimate write bursts.

### 3.4. Units Must Be Written Accurately

Kubernetes quantities support decimal and binary units:

| Value | Interpretation | Note |
| --- | --- | --- |
| `100Mi` | 100 mebibytes = 100 × 2²⁰ bytes | Appropriate for MiB sizing |
| `1Gi` | 1 gibibyte = 2³⁰ bytes | Differs from `1G` |
| `1G` | 1 gigabyte = 10⁹ bytes | Decimal unit |
| `500M` | 500 × 10⁶ bytes | Roughly 476.8 MiB |
| `400m` | **0.4 bytes** per milli-quantity rules | **Very dangerous mistake** if intending 400 MiB |

**Never use `m` to denote "mega."** In resource quantities, `m` means **milli**; deliberately use `Mi`/`Gi` or `M`/`G`. The syntax parses cleanly yet represents a minuscule fraction of a byte, producing baffling admission or eviction behavior.

### 3.5. Capacity Calculation Example

A Deployment runs 4 replicas. Each Pod has one app container requesting 200Mi and limiting 600Mi of local ephemeral-storage, with no init containers or sidecars.

```text
Total expected request = 4 × 200Mi = 800Mi
Nominal sum of limits  = 4 × 600Mi = 2400Mi
```

This is **expected temporary space for the four Pods**, excluding image layers, OS, system logs, and cluster-shared resources. When HPA scales from 4 to 8 replicas, total requests scale too; size node pool disk capacity alongside CPU and RAM.

## 4. Impact of Logs and Local File Writes

### 4.1. Stdout/Stderr Are Not "Disk-Free" Streams

When an application runs:

```sh
echo "request completed"
echo "request failed" >&2
```

The container runtime typically saves container stdout/stderr as log files on the node per runtime protocol; kubelet reads them to serve `kubectl logs`. Hence **stdout/stderr logs consume local disk**, rather than living only in RAM or vanishing once printed.

For example, a Pod averaging 1 MiB/minute of logs:

```text
1 MiB/min × 60 min = 60 MiB/hour
60 MiB/hour × 24 hours = 1440 MiB/day (≈ 1.41 GiB/day)
```

Without node log limits, multiple chatty Pods can fill disk quickly. On real Kubernetes clusters, kubelet/container runtime typically enforce **log rotation** and retention limits per configuration. The calculation above represents **generated log volume**, not a claim that all 1.41 GiB stay on disk simultaneously.

### 4.2. Writing to the Container Writable Layer Also Consumes Space

Consider:

```sh
echo "temporary result" > /tmp/result.txt
```

If `/tmp` is not backed by another volume mount, the file sits in the container's writable layer. When the container instance is recreated after a crash/restart, do not expect that file to survive. With unbounded caches, files accumulate and inflate local ephemeral-storage usage.

Directories commonly receiving temporary writes:

- Runtime/app `/tmp` and `/var/tmp`.
- `/var/cache/app`, decompression dirs, build/temp artifacts.
- Working directories holding intermediate output files.
- Log files **opened and written directly by the app to the filesystem** instead of stdout/stderr.

**`kubectl logs` reads only runtime-managed stdout/stderr logs.** If an app writes `/var/log/app.log` in the writable layer, `kubectl logs` will not automatically display it. Configure file log collection or route logs to stdout per your supported observability strategy.

### 4.3. Log Rotation Does Not Replace Log Collection

Kubelet settings like `containerLogMaxSize` and `containerLogMaxFiles` control container log caps and rotation depending on the environment. They bound local bytes retained on the node, yet:

- `kubectl logs` is not an infinite log archive and generally accesses only currently retained runtime/kubelet logs.
- Rotated/deleted old logs are gone when you need them to investigate.
- Deleting or evicting a Pod can cut off local log access.
- A container logging rapidly can still cause disk I/O pressure even with rotation enabled.
- Business retention/auditing requirements demand shipping logs to a centralized system with dedicated storage and security policies.

**Recommendation:** Use structured logging, cap message lengths and log levels per environment, avoid dumping huge/sensitive payloads, and run collectors with buffering, rate limiting, and drop monitoring. Never use unbounded debug logs as business data storage.

### 4.4. Deleted Files Still Held Open

On certain filesystems and kubelet measurement modes, an application may unlink a filename while keeping an **open file descriptor**, so the OS does not yet reclaim the blocks. Directory-scanning accounting may miss unlinked-but-open space differently from filesystem block usage.

If a node runs out of disk without obvious huge files, investigate:

- Deleted log or temp files still held open by a running process.
- Runtime/container layers, image caches, or snapshots.
- Files residing on a different filesystem than what your monitoring tool checks.
- Inode exhaustion, not just free byte counts.

Never manually delete files inside internal container runtime directories on the node as a routine fix; doing so can corrupt runtime/logging state.

## 5. `emptyDir`: Tied to Pod Lifetime, Not Container Lifetime

An `emptyDir` is created when a Pod is assigned to a node and initialized, and exists for that Pod's lifetime. Containers in the **same Pod** can mount the shared volume to exchange temporary data.

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: "512Mi"
containers:
  - name: worker
    image: busybox:1.36
    volumeMounts:
      - name: scratch
        mountPath: /scratch
```

This is a Pod spec snippet. Without `medium` specified, `emptyDir` uses node-local storage per kubelet/runtime configuration.

### 5.1. Lifecycle Comparison Across Events

| Event | Container writable layer | Disk-backed `emptyDir` | PVC |
| --- | --- | --- | --- |
| Container restart **within the same Pod** | May lose contents from prior instance | **Typically preserved** because Pod was not replaced | Remains mountable; depends on backend |
| Pod deleted and a new Pod created | Old writable layer lost | **Old Pod's volume lost** | Depends on declaration/retention/attachability |
| Node lost or Pod evicted | Not guaranteed to survive | Not durable for recovery | Depending on backend/CSI, may persist and reattach |
| Deployment scaled up with more replicas | Each new Pod gets its own writable layer | Each Pod gets its own `emptyDir` | Requires appropriate volume/claim design |

A common misconception is "the container restarted and files in `emptyDir` survived, so `emptyDir` is persistent storage." False: persistence follows the **Pod object/lifecycle**, not survival across Pod replacement or node failure.

### 5.2. `sizeLimit` and `ephemeral-storage.limit` Do Not Replace Each Other

- `emptyDir.sizeLimit` sets the desired cap for **one specific `emptyDir` volume**.
- `resources.limits.ephemeral-storage` applies to total local ephemeral storage consumed by the container/Pod per kubelet accounting, covering writable layers, logs, and eligible disk-backed `emptyDir` volumes.
- With multiple `emptyDir` volumes and heavy logs, capping individual volumes does not guarantee total Pod usage stays in bounds.
- Enforcement on disk-backed `emptyDir` is also not always an instant write-blocking quota; kubelet may **evict the Pod after observing the threshold breach**.

**Example:** An app has `emptyDir.sizeLimit=300Mi`, writes 250Mi to `/scratch`, 200Mi to its writable layer, and generates 150Mi of logs. Total Pod-related usage reaches roughly **600Mi**. A 500Mi container/Pod limit can trigger eviction when kubelet detects the overage, even though `/scratch` never exceeded 300Mi.

### 5.3. `medium: Memory` Shifts Pressure From Disk to RAM

```yaml
volumes:
  - name: fast-tmp
    emptyDir:
      medium: Memory
      sizeLimit: "128Mi"
```

This volume uses tmpfs: fast for small scratch files, yet it counts against container/Pod **memory usage**. Exceeding memory budgets can trigger OOM/kills or out-of-memory failures—it does not solve storage issues by "turning disk into free RAM."

**Do not choose tmpfs merely to dodge `DiskPressure`** if the program writes large files or nodes lack RAM. If data must outlive Pod replacement, use PVCs, object storage, or databases instead of disk- or memory-backed `emptyDir`.

### 5.4. PVCs and Data That Must Persist

For committed batch outputs, user uploads, or recoverable state, design storage whose lifecycle is independent of the Pod. A PVC can be an option, while checking:

- Access modes and whether multiple Pods must access it concurrently.
- StorageClass, topology, availability zones, and CSI driver capabilities.
- Retention/reclaim policies, snapshots, backups, and disaster recovery.
- Write permissions, ownership, and filesystem consistency semantics.
- Impact if a node/zone fails or the controller replaces the Pod.

**A PVC does not automatically guarantee backups** and does not fit every file-sharing pattern. Never dump short-lived debug logs onto a PVC just to prevent deletion when centralized log aggregation is the proper solution.

## 6. Exceeding Pod Limits Differs From Node `DiskPressure`

Kubernetes distinguishes **at least two operational causes** around local ephemeral storage:

### 6.1. Eviction Because One Pod Exceeded Its Allowed Usage

Suppose a Pod has an enforced limit of `ephemeral-storage: 100Mi`. If its writable layer, logs, and disk-backed `emptyDir` exceed the limit tracked by kubelet, kubelet can mark the Pod for eviction.

You may observe:

```text
Pod phase: Failed
Reason: Evicted
Message: Pod ephemeral local storage usage exceeds the total limit ...
```

Exact message wording depends on Kubernetes version and conditions; do not treat this string as fixed verbatim text.

**Key takeaway:** A Pod can be evicted for exceeding its limit **even when the node has no `DiskPressure`**. The cause is not CPU/memory and cannot be cured by increasing liveness timeouts.

### 6.2. Eviction Because the Node Has `DiskPressure`

Kubelet monitors filesystem signals such as available space and free inodes on node/runtime filesystems—such as `nodefs`, `imagefs`, or `containerfs` depending on version and filesystem layout.

When a signal crosses an eviction threshold, kubelet may:

1. Attempt to reclaim reclaimable space, such as unused images or eligible dead containers.
2. If still needed, select Pods for eviction to free storage.
3. Record Node conditions/Events and Pod status; the scheduler can avoid placing new Pods onto pressured/tainted nodes per cluster mechanics.

A Pod can be evicted even when **it has not exceeded its own limit**, if the node is pressured by combined usage across Pods, image caches, node logs, or other system files.

### 6.3. Comparing the Two Failure Modes

| Dimension | Pod ephemeral-storage limit exceeded | Node `DiskPressure` |
| --- | --- | --- |
| Scope | One Pod/container/`emptyDir` exceeds tracked threshold | Whole node filesystem runs low on bytes or inodes |
| Which Pod is affected | The Pod exceeding its limit can be evicted | Kubelet picks Pods via eviction ranking and pressure metrics |
| Node condition | May remain `DiskPressure=False` | May show `DiskPressure=True` |
| Role of requests | Not the sole criterion for limit breach | Factors into eviction ranking in certain cases alongside Priority and usage |
| Remediation | Trim logs/temp files, size limits accurately, move data to proper storage | Address root filesystem consumer: images/logs/temp across workloads |
| Adding CPU limit | Does not address directly | Does not address directly |
| Adding nodes | Gives scheduler alternate placement capacity | Relieves pressure if Pods spread, though does not fix leaks |

**Do not confuse with QoS Class.** Kubernetes QoS `Guaranteed`/`Burstable`/`BestEffort` is determined primarily by CPU/memory requests/limits. You cannot make a Pod "disk Guaranteed" simply by setting `ephemeral-storage limit=request`.

### 6.4. Node Pressure and Accounting Limitations

Kubelet supports local ephemeral storage tracking via mechanisms such as directory scanning or project quotas on supported filesystems. Accounting depends on the actual filesystem layout and kubelet/runtime configuration. Not every custom mount layout is tracked or quota-enforced identically.

This creates two risks:

- A node runs out of physical disk while Pod-level ephemeral usage metrics still look modest.
- Unlinked-but-open files or runtime data elsewhere may not match what a user expects from `du`.

Whenever metrics appear misaligned with `DiskPressure`, investigate **node filesystems, container runtime storage, image caches, and data paths** using the platform team's runbook rather than trusting Pod request/limit numbers alone.

## 7. Lab Manifest: Write a Bounded Amount of Temporary Data

This lab creates a Pod named `ephemeral-demo` in namespace `ephemeral-lab`. The BusyBox container writes an 8 MiB file in `emptyDir`, a tiny file in the writable layer, and a few log lines, then sleeps. There is no continuous write loop.

**Prerequisites:** A suitable test cluster, permissions to create Namespaces/Pods, and ability to pull `busybox:1.36`. Commands assume context `kind-lab-k8s`: substitute your **authorized lab cluster context**, and never run on production.

### 7.1. Verify Context and Permissions Before Creating

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i create namespaces
kubectl --context=kind-lab-k8s auth can-i create pods --namespace=default
```

`auth can-i ... --namespace=default` checks Pod creation permissions only in `default`; it **does not prove** you have rights in `ephemeral-lab`. After creating the lab namespace, check permissions inside that namespace itself. If denied, ask the platform team for scoped access rather than using `cluster-admin` for experiments.

```bash
kubectl --context=kind-lab-k8s create namespace ephemeral-lab
kubectl --context=kind-lab-k8s -n ephemeral-lab auth can-i create pods
```

If `ephemeral-lab` already exists, stop before creating and check ownership/resources; do not overwrite other people's workloads.

### 7.2. Save Manifest `ephemeral-demo.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ephemeral-demo
  namespace: ephemeral-lab
  labels:
    app.kubernetes.io/name: ephemeral-demo
spec:
  restartPolicy: Always
  terminationGracePeriodSeconds: 10
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "32Mi"
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          echo "start bounded ephemeral storage lab"
          echo "written in container layer" > /tmp/layer-note.txt
          dd if=/dev/zero of=/scratch/payload.bin bs=1024 count=8192 2>/dev/null
          echo "finished writing 8Mi to emptyDir"
          n=1
          while [ "$n" -le 5 ]; do
            echo "bounded log line $n"
            n=$((n + 1))
          done
          while true; do sleep 30; done
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
          ephemeral-storage: "64Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
          ephemeral-storage: "128Mi"
```

**Manifest breakdown:**

- `dd` writes exactly **8192 blocks × 1024 bytes = 8,388,608 bytes = 8 MiB** to `/scratch/payload.bin`, well below `emptyDir.sizeLimit: 32Mi`.
- `/scratch` sits on the Pod's disk-backed `emptyDir`.
- `/tmp/layer-note.txt` lives in the writable layer **provided** the image/runtime does not mount another volume at `/tmp`.
- `echo` lines to stdout are recorded in the runtime's container logs.
- Resource request 64Mi and limit 128Mi demonstrate scheduling/eviction semantics, **not a guarantee reserving a dedicated 128Mi disk partition for the container**.
- The `while true; sleep 30` loop merely keeps the Pod running for observation **without writing more files or logs**.
- Because no controller owns this Pod, deleting it will **not automatically recreate it**. To test a fresh Pod lifecycle, re-apply the manifest manually.

To practice on tightly constrained clusters, you can lower the file to 1 MiB using `count=1024` before running. Never increase it to GiB sizes or write from `/dev/zero` unboundedly to provoke eviction.

### 7.3. Validate Then Apply

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f ephemeral-demo.yaml
kubectl --context=kind-lab-k8s apply -f ephemeral-demo.yaml
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  wait --for=condition=Ready pod/ephemeral-demo --timeout=180s
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o wide
```

`--dry-run=server` checks API/admission, **without running the container or writing the 8 MiB file**. If admission rejects `requests`/`limits` due to `ResourceQuota`/`LimitRange`, inspect the message and coordinate with the cluster owner; do not strip limits to bypass policy.

If the container fails to start, inspect `kubectl describe pod` to separate `ErrImagePull`, scheduler `Pending`, and mount errors. Never conclude a disk error before any container runs.

## 8. Observing Files, Logs, and Resource Metadata

### 8.1. Inspect Actual Data Inside the Pod

Once the Pod is Ready:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- ls -lh /scratch/payload.bin
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- ls -lh /tmp/layer-note.txt
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- du -sh /scratch
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  logs pod/ephemeral-demo -c writer --tail=20
```

Expect an 8 MiB payload file, a small file in the writable layer, and five `bounded log line` entries. `du` shows usage visible **inside the mounted filesystem**, not the full accounting kubelet uses across every Pod component.

If an application logs to `/tmp/app.log` instead of stdout, `kubectl logs` will not automatically show that file. You can inspect it via `kubectl exec` when authorized, though production should run a proper logging pipeline and restrict access to sensitive data.

### 8.2. Inspect Declared Resources and Pod Status

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o yaml
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  describe pod ephemeral-demo
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Look for:

- `spec.containers[].resources.requests.ephemeral-storage`.
- `spec.containers[].resources.limits.ephemeral-storage`.
- `spec.volumes[].emptyDir.sizeLimit` and `medium`.
- `status.phase`, `status.reason`, `status.message`.
- Pod Events related to `FailedScheduling`, `Evicted`, volume mounts, or image pulls.

For a single-container Pod, the container's `resources` block tells the main story. For Deployments or StatefulSets, inspect **`spec.template.spec.containers[]`** on the controller and live Pods after rollout rather than hand-patching managed Pods expecting changes to persist.

### 8.3. Inspect the Hosting Node and Capacity Status

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o wide
kubectl --context=kind-lab-k8s get nodes
```

Take the **actual node name** from the `NODE` column, then run:

```bash
kubectl --context=kind-lab-k8s describe node NODE_NAME
```

Replace `NODE_NAME` with the returned node name. In `describe node`, inspect `Capacity`, `Allocatable` for `ephemeral-storage`, `Allocated resources`, Node conditions such as `DiskPressure`, and Events.

**Do not confuse:** `Allocatable` and summed requests reflect scheduling capacity; they are not a complete measure of actual live disk usage. To view real usage, use filesystem/kubelet/runtime metrics or platform-approved monitoring.

### 8.4. Why `kubectl top` Is Not Enough

`kubectl top pod` and `kubectl top node` normally display **CPU and memory** from the Metrics API; **they are not the standard commands for viewing per-Pod local ephemeral-storage usage**.

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab top pod ephemeral-demo
```

If Metrics Server is absent, the command reports missing metrics. Even when it succeeds, low CPU/memory **does not prove** the Pod is not flooding disk with logs or temp files.

Potential observability sources when deployed by your organization:

- Kubelet Summary API or appropriate cAdvisor/kubelet metrics for writable layers/logs/volumes.
- Node exporter/agents measuring filesystem available bytes, inode pressure, and disk growth trends.
- Logging collector metrics for log throughput, drops, and backlogs.
- Kubernetes Events, Pod reasons, and Node conditions.
- Centralized dashboards indexed by node, namespace, Pod UID, container, and application.

Metric availability and exact semantics vary by Kubernetes/runtime/version. Some node APIs require elevated privileges: **do not escalate RBAC just to read `/stats/summary` for a basic lab**.

## 9. Verifying That Temporary Data Is Lost When a Pod Is Recreated

This experiment does not trigger eviction; you simply delete **your own lab Pod** and re-apply the same manifest.

### 9.1. Create Two Markers Existing Only in the Current Lifecycle

On the running `ephemeral-demo` Pod:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- \
  sh -c 'echo pod-instance-A > /scratch/manual-marker'
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- \
  sh -c 'echo container-instance-A > /tmp/manual-marker'
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- cat /scratch/manual-marker
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- cat /tmp/manual-marker
```

Neither marker is **recreated by the entrypoint**. Record the Pod UID:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o jsonpath='{.metadata.uid}{"\n"}'
```

### 9.2. Delete the Test Pod and Recreate It

Only after verifying context and exact Pod name:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab delete pod ephemeral-demo
kubectl --context=kind-lab-k8s apply -f ephemeral-demo.yaml
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  wait --for=condition=Ready pod/ephemeral-demo --timeout=180s
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o jsonpath='{.metadata.uid}{"\n"}'
```

Expected outcome: the new Pod has a **different UID**. Because `emptyDir` belonged solely to the old Pod and the old container writable layer was discarded, **both markers** must be gone.

Verify file absence without accidentally creating them:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- \
  sh -c 'test ! -e /scratch/manual-marker && test ! -e /tmp/manual-marker'
```

Exit code `0` confirms both markers are absent, matching the lab design. If it fails, inspect `ls` and volume mounts to find out why; never rely on the Pod name because **the name was reused while the UID changed**.

`/scratch/payload.bin` **will reappear** because the new container's entrypoint deliberately runs `dd` to write fresh data. That does not mean the old volume persisted. The manual markers are the valid persistence check.

### 9.3. Data Across Container Restarts vs. Pod Replacement

If kubelet restarts **only the container** inside the same Pod (e.g., due to a process crash with `restartPolicy: Always`), `emptyDir` normally survives while the old container writable layer is not guaranteed to remain. However, this lab explicitly verifies **Pod replacement** rather than creating a crash loop to simulate container restarts.

In production, pick storage from data durability requirements:

- Reconstructible temporary files: writable layer or disk-backed `emptyDir` with an appropriate budget.
- Scratch data shared across containers in one Pod: `emptyDir`.
- Data required to survive Pod replacement: PVC/object storage/data service.
- Logs needed for long-term investigation: centralized logging pipeline with retention and access policies.

## 10. Enforcing Bounds With ResourceQuota and LimitRange

In multi-team clusters, you do not configure just one Pod. A namespace can use **ResourceQuota** to cap aggregate requests/limits and **LimitRange** to enforce defaults or valid min/max bounds per container.

The manifests below are **policy illustrations**; do not apply them directly to a shared namespace, as they can block other Pods.

### 10.1. ResourceQuota for Total Ephemeral Storage Budget

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: scratch-budget
  namespace: ephemeral-lab
spec:
  hard:
    requests.ephemeral-storage: "2Gi"
    limits.ephemeral-storage: "4Gi"
```

This configuration requires total ephemeral storage requests and limits of quota-tracked resources in the namespace to stay within budget. When a namespace enforces this quota and a new Pod omits required requests/limits, admission can reject Pod creation unless appropriate defaults exist.

`ResourceQuota` is an **allocation policy enforced at the Kubernetes API**, not a live disk-byte monitor replacing kubelet and node monitoring.

### 10.2. LimitRange to Supply Defaults

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: ephemeral-defaults
  namespace: ephemeral-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        ephemeral-storage: "64Mi"
      default:
        ephemeral-storage: "256Mi"
      min:
        ephemeral-storage: "16Mi"
      max:
        ephemeral-storage: "1Gi"
```

Fields:

- `defaultRequest`: default container request when omitted.
- `default`: default container limit.
- `min`/`max`: permitted bounds for the resource/object type.
- Kubelet still monitors and enforces actual consumption; LimitRange is not an automatic file/log deleter.

**Operational rule:** Before rolling out ResourceQuota/LimitRange to production, test admission in a test namespace and verify compatibility with init containers, batch jobs, sidecars, and bursty workloads. Do not set `max` so low that legitimate apps get evicted on every job run.

### 10.3. Inspecting Active Policies

If policies are actually installed in your environment:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab get resourcequotas
kubectl --context=kind-lab-k8s -n ephemeral-lab get limitranges
kubectl --context=kind-lab-k8s -n ephemeral-lab describe resourcequota scratch-budget
kubectl --context=kind-lab-k8s -n ephemeral-lab describe limitrange ephemeral-defaults
```

The last two `describe` commands **only return data if those objects exist**; the core lab does not require creating policies, so `NotFound` here is not a lab error. In real projects, manage these policies alongside manifests with the platform team and your chosen GitOps tooling.

## 11. Troubleshooting Temporary-Disk Incidents

### 11.1. From Evicted Pod to Root Cause

When a ReplicaSet spins up a new Pod to replace an old one, do not inspect only the new `Running` Pod. Locate the old Pod (different `UID`), Events/logs, and Node conditions from the incident window.

Recommended sequence:

1. **Confirm cluster/namespace/Pod UID** and owning controller: ReplicaSet, Job, StatefulSet, or standalone Pod.
2. **Inspect `status.reason`/`message`** on the `Failed/Evicted` Pod if the old object still exists.
3. **Read Events** for both Pod and hosting node; separate Pod limit breaches from node `DiskPressure`.
4. **Check requests/limits** on the Pod template/live Pod; inspect `emptyDir.sizeLimit` and `medium`.
5. **Measure sources of disk growth:** stdout logs, writable-layer files, `emptyDir`, image caches, system logs, inodes.
6. **Check trends:** log/temp generation rate, runtime duration, scale-ups/rollouts, and impact on co-located Pods.
7. **Fix in manifest source or application code**, deploy with verification, and monitor the new state.
8. **Protect critical data:** if data must survive eviction, redesign storage/commit workflows rather than merely raising limits.

Safe read-only commands in the lab namespace:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pods -o wide
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  describe pod ephemeral-demo
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get events --sort-by=.metadata.creationTimestamp
```

If the Pod was already deleted, `describe pod` returns `NotFound`; you need metrics/logs/events retained outside the Pod's lifecycle for postmortem analysis. Never recreate a Pod and treat its fresh state as proof of what caused the earlier incident.

### 11.2. Common Symptom Table

| Symptom | Likely causes to inspect | Remediation |
| --- | --- | --- |
| Pod `Evicted` mentioning local ephemeral storage limit exceeded | Writable layer/logs/`emptyDir` exceeded Pod/container cap | Find growth source; prune caches in app or move data to right storage; tune limit from measurements |
| Node `DiskPressure=True` | `nodefs`/`imagefs`/`containerfs` low on bytes or inodes | Inspect node metrics/events, image caches, Pod logs, runtime, and aggregate pressure |
| Pod `Pending` with `Insufficient ephemeral-storage` | Declared requests exceed eligible node allocatable | Evaluate requests, node pool capacity, taints/affinity, and scheduling |
| `kubectl top` CPU/RAM normal yet Pod still evicted | Disk pressure or ephemeral limit, not CPU/RAM | Inspect `describe pod/node`, Events, and disk usage metrics |
| Logs surge after enabling debug mode | Stdout/stderr generating heavy bytes on node | Lower log level, sample, truncate payloads, check collector and rotation |
| Large temp files appear in `/tmp` | App writing into writable layer without cleanup | Bound caches, switch to `emptyDir` with sizeLimit or external storage |
| `emptyDir` loses data when controller creates a new Pod | Volume lived only for the old Pod's lifecycle | Use PVC/object storage if data must survive Pod replacement |
| Files in `emptyDir` survive container restart | Same Pod UID; volume preserved | Expected behavior; do not confuse with PVC durability |
| `emptyDir.medium: Memory` spikes RAM and causes OOM | tmpfs counts against memory budget | Shrink files, reduce concurrency, or use disk-backed volume |
| Filesystem shrinks yet no huge files visible | Unlinked files still open, image cache, inodes, or accounting gap | Investigate node/runtime with platform team; do not hand-delete runtime files |
| Pod evicted even below its own limit | Node-wide `DiskPressure` from combined usage | Analyze node-wide filesystem, requests, Priority, and neighbor workloads |
| New Pods hit `ImagePullBackOff` when node is nearly full | Runtime lacks space or separate registry error | Read Events to separate imagefs/disk shortage from auth/network failures |
| `kubectl logs --previous` returns no data | Old logs rotated/deleted or old Pod instance gone | Use centralized logging with proper retention |
| Batch reports Complete yet output missing after eviction | Output written only to local scratch, never committed externally | Add idempotent commit step to durable storage |

### 11.3. `Evicted` Differs From `OOMKilled` and `CrashLoopBackOff`

| Status | Handling layer | Characteristics |
| --- | --- | --- |
| `OOMKilled` | Container instance terminated due to memory exhaustion | May increment `restartCount` within the **same Pod**, depending on restartPolicy |
| `Evicted` | Pod terminated by kubelet per eviction policy | Old Pod is never revived with the same UID; controller may create a new Pod |
| `CrashLoopBackOff` | Container waiting for retry with backoff | Symptom of repeated container crashes, not a Pod phase and not disk-specific |
| `DiskPressure` | Node condition signaling filesystem pressure | Can trigger Pod evictions; not an individual container state |

Raising memory limits does not directly resolve `DiskPressure`; raising ephemeral-storage limits does not directly fix `OOMKilled`. Read `reason`, Events, container `lastState`, and node conditions accurately before picking a remediation.

## 12. Process to Reduce Risk for Production Applications

### 12.1. Budget Based on Measured Data

A capacity plan should separately bound:

- **Max temp file size** per processing run/batch.
- **On-node log volume** given log verbosity, generation rate, and rotation policy.
- **Cache retention** and cleanup strategy above watermarks.
- **Concurrent Pod count** and effects of HPA/scale-up/rolling updates.
- **Node filesystem capacity** plus reserves for OS, image caches, kube-system, and container runtime.
- **RPO/RTO** for critical data: if data cannot be lost, never store it exclusively in local ephemeral storage.

For example, an app averaging 40Mi scratch, peaking at 110Mi, plus 20Mi logs/overhead might test roughly 80Mi request and 160Mi limit after verifying headroom, load distribution, and cluster behavior. **This is purely an arithmetic example**, not a default recommendation for every service; tune from real usage/eviction histograms.

### 12.2. Put Bounds in the Pod Template

In a Deployment, place ephemeral storage resources under:

```text
Deployment.spec.template.spec.containers[].resources.requests.ephemeral-storage
Deployment.spec.template.spec.containers[].resources.limits.ephemeral-storage
```

Updating the Pod template lets the Deployment controller create new Pods via rollout strategy. Verify `kubectl rollout status`, `readyReplicas`, Events, Node conditions, and Service health. Never manually patch Pods owned by a ReplicaSet expecting settings to survive replacement.

In Jobs/CronJobs, remember `parallelism` and `concurrencyPolicy` govern how many Pods write files/logs simultaneously. Size storage peaks for real worker concurrency and ensure outputs commit before TTL cleanup removes the Pod.

### 12.3. Control Logs Across Their Lifecycle

- Use appropriate log levels and avoid logging huge payloads or secrets.
- Coordinate node rotation/retention with the platform team; never assume infinite on-node log retention.
- Ship logs to centralized storage with backpressure, quotas, masking, and retention policies.
- Alert on log **growth rate** and filesystem usage rather than waiting until free space hits zero.
- When Pods are evicted, ensure logs/metrics retain Pod UID, node, container, and timestamp for tracing.

### 12.4. Fix Root Causes Instead of Just Raising Limits

Raising an ephemeral-storage limit can **delay eviction**, yet also lets one Pod consume more disk before intervention, shifting risk to other workloads on the node. If an app leaks temp files or logs unboundedly, fix:

1. Temp file TTLs and cleanup routines.
2. Data streaming instead of buffering whole files in scratch.
3. Per-shard/worker sizes, parallelism, and checkpointing.
4. Log collection, log rotation, and sampling.
5. Volume types matched to data durability needs.
6. Requests/limits and node capacity based on measurements.

### 12.5. RBAC and Operational Permissions

Investigators typically need `get/list/watch pods` and scoped access to Events/Nodes as approved. Example:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab auth can-i get pods
kubectl --context=kind-lab-k8s -n ephemeral-lab auth can-i list events
kubectl --context=kind-lab-k8s auth can-i get nodes
```

Never grant `cluster-admin` merely to inspect why a Pod was `Evicted`. Reading logs or running `exec` also requires separate permissions and can expose config or internal data; apply least privilege.

## 13. Cleaning Up the Lab Safely

Before cleanup, inspect the namespace and confirm it holds only lab resources:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n ephemeral-lab get pods
kubectl --context=kind-lab-k8s get namespace ephemeral-lab
```

Only if you created `ephemeral-lab` for this lesson, it contains no other resources, and no data needs to be kept:

```bash
kubectl --context=kind-lab-k8s delete namespace ephemeral-lab
```

**Deleting a namespace removes every namespaced resource inside it.** If the namespace is shared, do not delete it; verify and delete only the demo Pod per workflow. Never manually delete container runtime directories on the node to "clean up" further.

The `ephemeral-demo.yaml` file saved **on your local machine** is unaffected by deleting the namespace. It contains no credentials and can stay in your study folder for reuse.

## 14. Self-Assessment Exercises

### Exercise 1 — Calculate Requests by Replica Count

A Deployment has 6 Pods, each requesting `ephemeral-storage: 150Mi` with a `400Mi` limit. Compute total requests and nominal total limits. If HPA scales to 10 Pods, which numbers change? What still cannot be known from those two numbers alone?

### Exercise 2 — Stdout/Stderr Logs Also Fill Nodes

A worker logs 2 MiB/minute, with 12 Pods running concurrently for 3 hours. Compute **total generated log volume**; explain why logs currently sitting on the node may be smaller due to rotation/collectors. Why does raising `memory.limit` not solve this issue?

### Exercise 3 — File Loss After Restart vs. Replacement

A Pod has `/scratch` as a disk-backed `emptyDir`, `/tmp` with no volume mount, and `/data` as a PVC. Predict what happens to files in all three paths when (a) the container restarts within the same Pod, and (b) the ReplicaSet replaces the Pod with a new Pod. State conditions where the PVC still exists yet the new Pod cannot mount it yet.

### Exercise 4 — Eviction Without Exceeding Limits

Three Pods are all below `limits.ephemeral-storage`, yet the node shows `DiskPressure=True` and one Pod is evicted. List other disk consumers that can cause pressure; which Pod Events/Node conditions and metrics should you inspect?

### Exercise 5 — `emptyDir.medium: Memory`

An application moves 400Mi of temporary files from a disk-backed `emptyDir` to `medium: Memory` to avoid local storage eviction. Why can this decision trigger `OOMKilled`? Propose an alternative based on RAM capacity, file size, and persistence requirements.

### Exercise 6 — Confusing Units

Compare `500Mi`, `500M`, and `500m` in `limits.ephemeral-storage`. Why does a manifest with `500m` not express "500 megabytes"? How do you prevent this error in CI/reviews?

### Exercise 7 — Batch and Log Design

A CronJob runs 8 parallel workers. Each worker downloads 200Mi input to `/tmp`, writes 300Mi output before uploading, and emits 50Mi of logs. What requests/limits, `emptyDir.sizeLimit`, cleanup/commit workflow, and concurrency limits would you recommend so outputs are not lost on Pod eviction?

### Exercise 8 — Choosing Storage Paths

An application generates a 2 GiB processing output that must survive Pod replacement, an 80Mi regenerable cache, and debug logs valuable for 14-day investigations. Choose separate storage for each of the three data classes and explain why one shared `emptyDir` fails.

### Exercise 9 — Incident Runbook

Draft an 8-step runbook for a node reporting `DiskPressure`: how to identify Pod/Node UIDs, read Events, inspect requests/limits, distinguish logs/`emptyDir`/runtime image caches, protect data, throttle write rates, roll out manifest fixes, and verify non-recurrence.

## 15. Key Takeaways

- **Local ephemeral storage** for a Pod covers the writable layer, container logs, and disk-backed `emptyDir`; do not confuse it with PVCs or tmpfs.
- **Requests govern scheduling**, and **limits help kubelet act on overages**, though limits are not instant byte-exact filesystem quotas.
- **Stdout/stderr logs still consume node disk.** Rotation bounds local space, while centralized logging handles retention and long-term debugging.
- **`emptyDir` follows Pod lifetime**, generally surviving container restarts while vanishing on Pod replacement/eviction. `medium: Memory` consumes RAM.
- **Exceeding a Pod's own limit and node `DiskPressure` are distinct mechanisms that can occur independently.** Inspect Events/status/Node conditions to diagnose root causes.
- **`kubectl top` normally covers only CPU/RAM**, not filesystem/ephemeral storage metrics.
- **Set budgets from actual workload measurements:** scratch space, logs, bursts, concurrent Pods, image/node overhead, and cleanup routines.
- **Commit irreplaceable data to durable storage** before the Pod ends; never just raise limits to mask every issue.
- **Safe operations:** labs write small bounded files, never intentionally fill nodes, never manually alter runtime directories, and always verify context before deleting resources.

### References

- [Kubernetes — Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Volumes: emptyDir](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir)
- [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/)
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [kubectl top](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_top/)
