# Managing Images, Logs, Filesystems, and System-Reserved Resources

> **Chapter:** Node Operations
>
> **Scope:** Node-level resource management in Kubernetes: container images, application and system component logs, ephemeral storage filesystems, as well as CPU, memory, and disk reserved for kubelet, the container runtime, and the operating system. Connects Pods, Deployments, scheduling, Services, storage, RBAC, autoscaling, and desired-state operations.

## 1. What Does a Healthy Node Need?

Kubernetes strives to maintain **desired state**: for example, when a Deployment specifies 4 replicas, the controller creates or replaces Pods until the target is met. Yet successfully placing and running Pods depends on the **node**: the container runtime must be able to pull images, filesystems must have free space, kubelet must have compute headroom, logs must not fill disks, and applications must not starve system components.

Three symptoms that look similar yet must be distinguished:

- **ImagePullBackOff:** Pod has not started its container because kubelet/runtime cannot fetch the image, even though the node remains Ready.
- **DiskPressure / Evicted:** the node lacks storage space or inodes, so kubelet evicts Pods or new Pods cannot write/initialize.
- **Pod Running yet service failing:** the container runs yet cannot write logs, cannot create temp files, or kubelet/runtime/OS is starved; the cause may lie in the application or the node.

An effective node operations plan must answer: **which images sit where, what data is growing, who handles reclamation, what resources are reserved for the system, and are users impacted?**

### Responsibility Diagram

~~~mermaid
flowchart TD
    A["API Server / desired state"] --> B["Scheduler: checks requests and node conditions"]
    B --> C["Kubelet on node"]
    C --> D["Container Runtime via CRI"]
    D --> E["Image store / snapshots / writable layers"]
    C --> F["Pod: containers + stdout/stderr logs + emptyDir"]
    C --> G["Image GC / container GC / eviction"]
    H["OS, journald, CNI, CSI"] --> I["Node CPU, memory, disk, inodes"]
    E --> I
    F --> I
    G --> I
    J["Monitoring / logs"] -. "Observes" .-> C
    J -. "Observes" .-> I
~~~

**Note:** image storage paths, snapshots, and disk partitioning depend on the container runtime, Kubernetes distribution, CNI/CSI, and node configuration. Never assume every node runs Docker or shares the same directory layout.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the **pull, cache, usage, and garbage collection** lifecycle of images on each node.
2. Distinguish **container logs**, **kubelet/runtime logs**, log rotation, and centralized log collection.
3. Identify **nodefs, imagefs, containerfs**, Pod ephemeral data, and root causes of **DiskPressure**.
4. Read **Node Capacity / Allocatable**, understand **kubeReserved, systemReserved, eviction thresholds**, and their scheduling impact.
5. Diagnose **ImagePullBackOff, log bursts, full filesystems, inode exhaustion, and Pod Evicted** with evidence.
6. Verify changes through service SLIs, Node Conditions, Pod readiness, and controller states.

## 2. Container Images: From Registry to Node Cache

A Pod declares an image, such as **registry.example.org/shop/checkout-api:v1.4.0**. When the scheduler assigns the Pod to a node, kubelet instructs the container runtime via the **Container Runtime Interface (CRI)** to verify image availability and pull if needed. Images are cached locally on the **node executing the Pod**; an image cached on node A does not guarantee node B has the same image.

~~~mermaid
flowchart LR
    P["PodSpec: image + pull policy"] --> K["Kubelet"]
    K --> R["CRI runtime: containerd / CRI-O / other"]
    R --> Q{"Need to check / pull image?"}
    Q -->|Yes| REG["Registry + credentials + network + TLS"]
    REG --> CACHE["Local image content and snapshots"]
    Q -->|No| CACHE
    CACHE --> RUN["Create container on node"]
    CACHE -. "image GC when unused and criteria met" .-> GC["Kubelet / runtime garbage collection"]
~~~

### Three `imagePullPolicy` Values

| Policy | Primary behavior | When to pay attention |
| --- | --- | --- |
| **IfNotPresent** | Pulls if not present locally; otherwise can use local cache | An image tag may be overwritten in the registry while nodes keep running stale cached copies |
| **Always** | On every container start, kubelet requests image verification/pull; runtime can reuse existing layers if digest matches | Unavailable registry/DNS/credentials can block new container starts even with local cache |
| **Never** | Uses only locally present images; never attempts to pull | Suited for special air-gapped/preloaded setups; new Pods fail if a node lacks the image |

When omitted, Kubernetes chooses a **default at object creation time** based on tag/digest and configuration. **Updating the image later does not automatically update `imagePullPolicy`**; always inspect the live manifest and running PodSpec.

**Production recommendation:** use **immutable image digests** to pin exact deployed content. Tags are fine for release human-readability, yet mutable tags should not determine what actually runs. Example:

~~~yaml
containers:
  - name: checkout-api
    image: registry.example.org/shop/checkout-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    imagePullPolicy: IfNotPresent
~~~

The digest above is **purely illustrative**; replace it with an actual built, signed/verified, and published digest. Never copy a dummy digest into a real manifest.

### ImagePullBackOff Does Not Automatically Mean Disk Full

When a container fails to pull an image, the Pod may display **ErrImagePull** followed by **ImagePullBackOff** while kubelet increases the retry backoff interval. This is a **retry wait state**; read **Events** to determine the cause:

| Cause category | Signals in Events / runtime | What to check |
| --- | --- | --- |
| **Wrong name/tag/digest** | manifest unknown, not found | Repository name, tag, digest, and release availability |
| **Unauthenticated / unauthorized** | unauthorized, forbidden, denied | imagePullSecrets, ServiceAccount, registry tokens, image permissions |
| **Registry/DNS/network** | timeout, no such host, refused | DNS, egress/routes, NetworkPolicy, proxy, registry health |
| **TLS/trust** | x509 or certificate error | CA, trust store, hostname, node clock; never disable TLS validation |
| **Registry rate limit / overload** | rate limit, 429, 5xx from registry | Pull concurrency, registry mirror/cache, quotas, and backoff |
| **Insufficient disk/inodes** | no space left on device during unpack | nodefs/imagefs/containerfs, inodes, runtime snapshots, image GC |
| **Incompatible architecture** | no matching manifest / unsupported platform | Multi-platform image, node CPU architecture, OS |

Kubernetes diagnostic commands:

~~~bash
kubectl -n shop get pods -o wide
kubectl -n shop describe pod CHECKOUT_POD
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get pod CHECKOUT_POD -o jsonpath='{.spec.containers[*].image}'
kubectl -n shop get pod CHECKOUT_POD -o jsonpath='{.spec.imagePullSecrets[*].name}'
~~~

Replace **CHECKOUT_POD** with the actual Pod name. If the Pod relies on a ServiceAccount for `imagePullSecrets` or platform-level authentication, inspect that configuration too; empty output in the PodSpec alone does not prove no credentials exist.

### Image Security and Reproducibility

- Scope registry permissions by **least privilege**; never leak tokens into shared commands/logs.
- Use image digests or immutable release pipelines, scan for vulnerabilities, and verify image provenance per organizational policy.
- Update images through manifests/Helm/GitOps rather than mutating image contents directly in node runtimes.
- Consider registry mirrors or pull-through caches when many nodes pull simultaneously during large rollouts/scale-ups.
- Confirm images are available on **every node intended to run Pods** when planning deployments into restricted network zones.

## 3. Image Cache and Garbage Collection (GC)

Images consume disk via **layers/content**, and multiple images can share layers. Displayed sizes of individual images **cannot simply be summed** to determine how many bytes will be freed, due to shared data, snapshots, and runtime metadata.

Kubelet coordinates with the container runtime to clean up unused images based on disk utilization and node image GC policies. Common thresholds in **KubeletConfiguration** include:

- **imageGCHighThresholdPercent:** when image filesystem utilization exceeds this high watermark, kubelet can trigger image GC.
- **imageGCLowThresholdPercent:** target utilization after GC, provided enough unused images exist to remove.
- Additional criteria such as minimum image age or usage thresholds vary by kubelet version and configuration; check actual config.

Example interpretation: if **high=85%** and **low=80%**, when GC triggers, kubelet attempts to prune enough unused images to bring usage down toward 80%. This is **not a guarantee**: images actively referenced by containers cannot be arbitrarily deleted, images may be re-pulled continuously, or non-image data may keep the filesystem full.

### What to Check on containerd/CRI-O Nodes

Where node access is permitted:

~~~bash
# Read-only; requires CRI tooling and appropriate host privileges
crictl info
crictl images
crictl ps -a
crictl stats
~~~

**crictl** may require configuring the node's runtime endpoint, such as the containerd or CRI-O socket; **never assume Docker CLI is present**. In many managed Kubernetes environments, host access is disallowed; rely on platform logs/metrics and provider workflows.

**Never manually run bulk image/snapshot deletions or delete runtime directories directly** to cure DiskPressure. Removing content referenced by the runtime can break live containers, fail Pod restarts, or eliminate fast rollback capability. If GC fails to run, investigate kubelet/runtime first; manual reclamation requires an approved runbook and recovery plan.

### Cases Caching Cannot Solve

1. New images are pulled across every node during a large rollout, causing simultaneous network and disk spikes.
2. Mutable tags combined with **IfNotPresent** leave **the same tag running different content across nodes**.
3. Registry outage hits while new Pods need an uncached image; HPA adds replicas that stay Pending/ContainerCreating due to pull failures.
4. Image GC removes older versions, forcing rollbacks to old digests to re-download; factor this into RTO.
5. Large images cannot be pruned because Pods still reference them; reduce image footprint, change disk layout, or expand capacity appropriately.

## 4. Node Logs: Multiple Sources, Multiple Retention Policies

In Kubernetes operations, distinguish **application logs** from **system component logs**.

| Log source | Examples | Where to look first | Key considerations |
| --- | --- | --- | --- |
| **Container stdout/stderr** | HTTP errors, `checkout-api` stack traces | `kubectl logs`, centralized collector | Stored locally on the node temporarily; may rotate or disappear |
| **Kubelet** | Pod lifecycle, image pulls, evictions, probe failures | journald or host service logs | Not application logs |
| **Container runtime** | Image pull/unpack, sandbox/container creation, snapshot errors | containerd/CRI-O service logs | Explains runtime or image-store failures |
| **Kernel/OS** | OOM killer, filesystem I/O errors, disk and driver events | kernel journal, OS logs | May only be visible from node or host telemetry |
| **CNI/CSI agents** | Network drops, volume mount/attach failures | DaemonSet logs or cloud components | Plugin-specific; do not default to uniform labels |
| **Control plane** | Scheduler, controller-manager, API server | control-plane management platform | Typically not stored on worker nodes |
| **Audit** | API access, administrative operations | cluster audit pipeline | Distinct from `kubectl logs` and not always enabled by default |

### Where Do Container Logs Go?

On most CRI-based Linux clusters, kubelet instructs the runtime to write logs in CRI format under node pod log directories, typically under **/var/log/pods** with symlinks under **/var/log/containers** for log collectors. Exact paths, filesystems, and retention mechanisms **depend on runtime/kubelet/OS**.

~~~mermaid
flowchart LR
    APP["App writes stdout / stderr"] --> R["CRI runtime writes log on node"]
    R --> FILE["Container log file managed by kubelet"]
    FILE --> KLOG["kubectl logs via kubelet"]
    FILE --> AG["Agent: Fluent Bit / Vector / OpenTelemetry Collector"]
    AG --> STORE["Log backend: retention + search + alerts"]
    OS["Kubelet / runtime / kernel logs"] --> HOST["journal / host logs"]
    HOST --> AG
~~~

**`kubectl logs` is not a long-term archive.** Logs can rotate away, Pods can be deleted, nodes can be replaced, or collectors can fail. Historical incident investigation requires centralized logging with appropriate retention, access control, and data protection.

### Commands for Reading Application Logs

~~~bash
kubectl -n shop logs deployment/checkout-api \
  --all-containers=true --since=15m --timestamps=true

kubectl -n shop logs CHECKOUT_POD \
  -c checkout-api --previous --tail=200 --timestamps=true
~~~

- For multi-replica Deployments, Pod selection behavior can depend on `kubectl` version and selectors; for precise evidence, **specify exact Pod and container names**.
- **--previous** fetches logs from the previous container instance **within that same Pod** if the runtime still retains them. Do not expect full restart history; rotated files or deleted Pods lose logs.
- Standard **`kubectl logs`** serves only the container's current active log file via kubelet; do not treat it as an API to query all rotated files.
- **--follow** helps while reproducing bugs, yet must be exited once evidence is captured to avoid unbounded streaming.

### Kubelet and Runtime Logs on systemd Linux

~~~bash
# On the node, with read-only or authorized operational privileges
journalctl -u kubelet --since "30 minutes ago" --no-pager
journalctl -u containerd --since "30 minutes ago" --no-pager
journalctl -k --since "30 minutes ago" --no-pager
~~~

The runtime service name may be **containerd**, **crio**, or another unit; some managed nodes use custom logging pipelines. **Never attempt journal access if RBAC/host policies disallow it**. Always record timestamps and node names, because a Pod rescheduled to another node leaves logs across multiple hosts.

## 5. Log Rotation, Retention, and Disk Pressure

If an application writes **10 MB/minute**, it generates roughly **600 MB/hour**—before counting other containers. On densely packed nodes, sudden log bursts can fill **nodefs** before CPU/memory metrics show anything unusual.

Kubelet typically supports settings such as:

- **containerLogMaxSize:** target maximum size of a single container log file before rotation.
- **containerLogMaxFiles:** number of log files retained per container per kubelet configuration.

For example, **containerLogMaxSize=10Mi** and **containerLogMaxFiles=5** expresses a per-file size and file-count policy; do not treat the product `50Mi` as a **strict absolute cap on every byte of logs at every instant**, since rotation/sync timing, runtime overhead, concurrent containers, and system logs also consume disk.

**Local rotation vs. centralized retention:**

| Mechanism | Purpose | Cannot substitute for |
| --- | --- | --- |
| **Kubelet log rotation** | Caps local container log storage on node | Long-term search or guaranteeing shipping before rotation |
| **Host journald rotation** | Caps OS and system service journals | Centralized container log storage |
| **Log collector** | Tails, parses, labels, and ships logs | Safety during backend outages without buffering/monitoring |
| **Backend retention** | Stores logs over time with access control | Node disk headroom or collector health |

**Reducing logs at the source** is usually far more effective than endlessly expanding disks. Avoid logging every request across multiple debug lines in production unless needed; never write access tokens, PII, secrets, or sensitive payloads into logs. When enabling temporary debug logging, set an expiration time and turn-off criteria.

### When Logs Grow Too Fast

1. Correlate log rate by **namespace/service/container** against rollout timestamps or log-level changes.
2. Check available bytes/inodes on `nodefs`; determine whether container logs or OS journals consume disk.
3. Check whether the log collector has a backlog, is dropping records, or has backend connectivity errors.
4. Throttle log generation at the source or tune retention/rotation per runbook; never directly delete runtime-managed log files.
5. Verify 5xx/latency, Pod Evictions, and DiskPressure recover; monitor log rate afterward.

A deleted file whose **file descriptor remains open by a process** still consumes disk until closed; in that state **`du`** no longer sees the file in the directory tree while **`df`** still reports the space as used. Inspect using authorized OS tools rather than repeatedly deleting files to "try freeing space."

## 6. Distinguishing `nodefs`, `imagefs`, and `containerfs`

Kubelet monitors and manages multiple local storage categories. The names **nodefs**, **imagefs**, and **containerfs** represent filesystems/storage pools recognized by kubelet; **they are not guaranteed to reside on separate physical disks**.

| Pool | Typically holds | Operational risks |
| --- | --- | --- |
| **nodefs** | Space kubelet uses for Pod logs, local Pod volumes, and part of runtime/OS data depending on layout | Log/emptyDir spikes, journal growth, host root filesystem full |
| **imagefs** | Image content and possibly part of writable layers depending on layout | Pull/unpack failures, image GC, ImagePullBackOff |
| **containerfs** | Optional separate filesystem for writable layers and container data on supported runtimes | Writable layers fill up even while image store has free space |

**containerfs** availability depends on the runtime, Kubernetes version, and deployment layout; not every cluster exposes it separately. When a node shares **one root filesystem**, logs, images, writable layers, and OS data compete for the same space. When multiple disks exist, identify **which mountpoint is actually full** rather than looking only at root disk usage.

### What Counts as Pod Ephemeral Data?

Kubernetes provides the **ephemeral-storage** resource for local ephemeral storage. Components typically counted toward a Pod's local ephemeral storage usage include:

- Data written to the **container writable layer**.
- Contents of disk-backed **emptyDir** volumes.
- **Container logs** managed by runtime/kubelet per supported mechanisms.

Other node storage consumers, such as the image cache, OS journals, or `hostPath`, **should not be assumed to count against an individual Pod's `ephemeral-storage` limit**. Exact measurement/enforcement also depends on filesystem layout, kubelet, directory-scan vs. project-quota modes, and platform version.

### Local Ephemeral Storage Limits Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: worker
          image: registry.example.org/shop/report-worker:v3
          resources:
            requests:
              cpu: "200m"
              memory: "256Mi"
              ephemeral-storage: "1Gi"
            limits:
              memory: "512Mi"
              ephemeral-storage: "2Gi"
          volumeMounts:
            - name: scratch
              mountPath: /work
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "1Gi"
~~~

**Distinguish three settings:**

1. **`ephemeral-storage` request: `1Gi`** is used by the scheduler for placement decisions—not a dedicated disk partition or an OS-level hard write quota.
2. **`ephemeral-storage` limit: `2Gi`** is the threshold kubelet uses to evaluate Pod/container local ephemeral consumption and potentially **evict the Pod** if exceeded via supported accounting; it does not guarantee every write is blocked by the kernel at exactly 2Gi.
3. **`emptyDir.sizeLimit: 1Gi`** bounds data inside `emptyDir` via supported mechanisms; it does not replace the Pod-wide `ephemeral-storage` limit, since logs and writable layers also consume storage.

With **`emptyDir` `medium: Memory`**, data resides in **tmpfs** and counts against the writing container's **memory**, not disk-based local ephemeral storage. Using tmpfs does not grant free memory; applications can still hit memory pressure or `OOMKilled`.

### Local Ephemeral Storage vs. PersistentVolume

A **PersistentVolume (PV/PVC)** has its own lifecycle, topology, quota, and storage backend. Never store business data requiring durability inside **emptyDir** or a container writable layer: ephemeral data can vanish when Pods are deleted or recreated on another node.

A CSI-mounted volume's filesystem can fill up even when **nodefs has plenty of space**, and vice versa. When a Pod errors with **no space left on device**, identify the **target path and mountpoint** instead of reflexively raising `ephemeral-storage` requests.

## 7. DiskPressure, Inode Exhaustion, and Eviction

Kubelet monitors remaining **space** and **inodes**, alongside other pressure signals like **MemoryPressure** or **PIDPressure**. When an eviction threshold is breached, the node can be flagged with **DiskPressure** and kubelet runs garbage collection or evicts Pods per its ranking rules.

~~~mermaid
flowchart TD
    A["Images / logs / emptyDir / writable layers / OS data grow"] --> B{"Filesystem or inodes hit threshold?"}
    B -->|No| C["Node operates normally; continue monitoring"]
    B -->|Yes| D["Kubelet detects DiskPressure"]
    D --> E["Attempt GC reclamation of eligible data"]
    E --> F{"Sufficient space freed?"}
    F -->|Yes| G["Monitor post-GC"]
    F -->|No| H["Kubelet may evict Pods"]
    H --> I["Controller spawns replacement Pod if still desired"]
    I --> J{"Eligible node has enough capacity?"}
    J -->|Yes| K["New Pod scheduled and started"]
    J -->|No| L["Pending / potential loss of serving backends"]
~~~

Key points:

- **DiskPressure** can involve **bytes available** or **inodes free**; **`df -h`** is helpful yet insufficient—also run **`df -i`**.
- Kubelet uses **`evictionHard`**, **`evictionSoft`**, and Node Condition transition periods; defaults, grace periods, and enforcement vary by configuration/version.
- **Evicted** means the Pod was reclaimed. If managed by a Deployment, the controller can create a new Pod, yet the scheduler may hit **node taints, lack of capacity, topology constraints**, or image pull errors.
- Pods with an **`ephemeral-storage` limit** lower than legitimate usage can be evicted even when the node is not under DiskPressure.
- Kubelet tries image/container GC where appropriate, yet actively used data or continuous writers can prevent reclamation from catching up.

### Checking DiskPressure at the Kubernetes Layer

~~~bash
kubectl get nodes
kubectl describe node NODE_NAME
kubectl get pods -A -o wide --field-selector spec.nodeName=NODE_NAME
kubectl get events -A --sort-by=.lastTimestamp
kubectl top node NODE_NAME
~~~

**`kubectl top`** normally reports CPU/memory, **not full disk/inode usage**. `describe node` displays Conditions, Capacity/Allocatable, and recorded Events; determining **which filesystem is full** requires host metrics, runtime metrics, or authorized node inspection.

### Checking Filesystems on a Linux Host

~~~bash
# On the node with authorized operational privileges
df -hT
df -i
lsblk -f
findmnt
du -x -h -d 1 /var/log
du -x -h -d 1 /var/lib
~~~

**`df`** measures filesystem-level usage; **`du`** sums visible files in a directory tree and can diverge from `df` due to open-deleted files, snapshot/layer metadata, reserved blocks, or mountpoints. **`-x`** prevents `du` from crossing into other filesystems, though you still need host layout knowledge to inspect the right paths. Never assume **`/var/lib`** holds every image or volume; runtime and mount paths vary across clusters.

If inodes are exhausted while plenty of bytes remain free, search for sources generating **massive counts of small files** such as caches, temp files, or fragmented logs. Never run wildcard delete commands on production hosts without identifying owners, mountpoints, and whether data is referenced by the runtime.

### Node-Pressure Eviction vs. OOMKilled

| Criterion | Pod Evicted due to node pressure | Container OOMKilled |
| --- | --- | --- |
| **Who acts?** | Kubelet selects Pods to reclaim due to pressure | Kernel OOM killer terminates a process when cgroup/node memory cannot be allocated |
| **Affected unit** | Pod marked Failed/Evicted | Container may restart inside the same Pod per `restartPolicy` |
| **Evidence** | Pod reason/message, kubelet events, Node Conditions, disk/memory metrics | Container `lastState.terminated.reason`, restart count, kernel/runtime logs |
| **Remediation** | Address pressured node resource, reservations, cleanup policies, capacity, scheduling | Analyze memory footprint, cgroup limits, leaks, node memory pressure |

Both can occur together, yet should never be conflated. For example, a full `nodefs` causing DiskPressure is no basis to claim an app was OOMKilled.

## 8. System-Reserved Resources: Capacity and Allocatable

**Node Capacity** is the total resources reported by the node. **Node Allocatable** is the share kubelet advertises as available for Pods under reservation/eviction policies. The scheduler compares Pod requests against remaining capacity; it does not physically pin a dedicated CPU core per Pod solely because a Pod declares a request.

Components to distinguish:

| Component | Primarily reserved for | Impact |
| --- | --- | --- |
| **systemReserved** | OS daemons like journald, sshd, time sync, and non-Kubernetes system components | Reduces capacity advertised for Pods, lowering system starvation risk |
| **kubeReserved** | kubelet, container runtime, and certain node-level Kubernetes daemons per deployment model | Reserves capacity so the node can keep managing workloads |
| **evictionHard / eviction thresholds** | Safety margin before the node becomes unusable | Controls pressure and eviction; part of thresholds may be deducted from Allocatable per resource |
| **Pod requests** | Portion reserved for workloads, including regular Pods and DaemonSets with requests | Scheduler deducts requests when evaluating Pod placement |
| **Pod limits** | Runtime enforcement ceilings or kubelet measurement/eviction thresholds | Not used directly in scheduler resource sum calculations |

### Simple Calculation Example

Suppose a node reports:

- **8 CPU**, **32Gi memory** as Capacity.
- **kubeReserved = 0.5 CPU, 1Gi memory**.
- **systemReserved = 0.5 CPU, 1Gi memory**.
- Eviction safety headroom deducts roughly another **1Gi memory** advertised for Pods.

Then we can estimate:

~~~text
CPU Allocatable ≈ 8 - 0.5 - 0.5 = 7 CPU
Memory Allocatable ≈ 32Gi - 1Gi - 1Gi - 1Gi = 29Gi
~~~

This is an **illustrative example**, not mandatory values on every node: exact resources deducted in Allocatable, units, overhead, and eviction reservations must be checked from live kubelet configuration. Never infer **actual free bytes/CPU** from Allocatable: the scheduler uses **registered requests**, while real usage can be higher or lower.

### Why Reserve Capacity for Node Daemons?

When a node runs many containers:

- **Kubelet** needs CPU/memory to manage Pod lifecycles, probes, volume mounts, image GC, and eviction.
- **Container runtime** needs CPU, memory, and I/O to pull/unpack images and maintain container/snapshot metadata.
- **CNI/CSI, logging/monitoring agents** need resources and often run as DaemonSets; DaemonSet Pods with requests must be budgeted in scheduler accounting.
- **Operating system** requires page cache, kernel memory, journald, and host services.
- **Traffic rollovers, image pull bursts, restart storms, log spikes** can create simultaneous load spikes across multiple nodes.

If every resource is promised to application Pods with zero headroom, the node can turn sluggish or NotReady right when incident recovery needs it most.

### KubeletConfiguration Example for Discussion

~~~yaml
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
kubeReserved:
  cpu: "300m"
  memory: "512Mi"
  ephemeral-storage: "1Gi"
systemReserved:
  cpu: "300m"
  memory: "512Mi"
  ephemeral-storage: "1Gi"
imageGCHighThresholdPercent: 85
imageGCLowThresholdPercent: 80
containerLogMaxSize: "10Mi"
containerLogMaxFiles: 5
evictionHard:
  memory.available: "500Mi"
  nodefs.available: "10%"
  imagefs.available: "15%"
~~~

**For reading comprehension only:** applying kubelet config is a system change that can require kubelet restarts or provider node-group management workflows. An `evictionHard` snippet listing only a few signals may alter **remaining default eviction signals** depending on merge/config mode; do not copy this as a complete production kubelet config. Always verify Kubernetes version, runtime, all eviction signals (including inode/containerfs if supported), node provisioning mechanisms, and platform guidance.

Declaring **kubeReserved/systemReserved** does not automatically make the kernel enforce CPU/memory quotas on every daemon. **`enforceNodeAllocatable`**, cgroup setup for system/kubelet slices, and OS support govern enforcement. What matters is accurate **Node Allocatable** reporting and effective pressure control in practice.

### Data from NodeStatus

~~~bash
kubectl get node NODE_NAME -o jsonpath='{.status.capacity}'
kubectl get node NODE_NAME -o jsonpath='{.status.allocatable}'
kubectl describe node NODE_NAME
kubectl get node NODE_NAME -o jsonpath='{.status.conditions}'
~~~

Read **Allocated resources** in **`describe node`** to compare total **Pod requests** against Allocatable (per kubelet/scheduler data). Percentages in that table are **not % CPU/memory usage**. If a node has DaemonSets with tiny requests whose processes consume far more resources in reality, inspect metrics to detect divergence from reservations.

## 9. System Observability: Which Metrics Are Useful?

A node dashboard should connect OS/runtime health to workload serving capability rather than showing only overall CPU/memory.

| Layer | Signals | Operational question |
| --- | --- | --- |
| **Service** | HTTP/gRPC error rate, latency, Ready Pods, synthetic probes | Are users impacted because of the node? |
| **Node conditions** | Ready, DiskPressure, MemoryPressure, PIDPressure | Can the node still accept workloads and operate steadily? |
| **Capacity / scheduling** | Capacity, Allocatable, total requests, Pending/FailedScheduling | Is there headroom for rollouts, HPA, and Pod replacements? |
| **Filesystem** | Bytes available/used, free inodes, I/O latency, mountpoints | Which filesystem is filling up, and is it inodes? |
| **Runtime/image** | Image pull failures/duration, image store usage, GC failures | Can new Pods start? |
| **Logs** | Bytes/sec per service, collector backlog/drops, host journal size | Are logs creating pressure or dropping records? |
| **Pod ephemeral** | Writable layer, disk-backed emptyDir, container logs, Evicted events | Which workloads exceed local storage design? |
| **Kubelet/runtime** | errors, health, restarts, eviction events | Are node management components themselves starved? |

### Illustrative PromQL

Assuming **Prometheus**, **node-exporter**, and **kube-state-metrics**. Metric names and labels vary by version or platform.

**Nodes currently under DiskPressure:**

~~~promql
kube_node_status_condition{
  condition="DiskPressure",status="true"
} == 1
~~~

**Nodes not Ready** (one useful measurement):

~~~promql
kube_node_status_condition{
  condition="Ready",status="true"
} == 0
~~~

**CPU Allocatable in cores:**

~~~promql
kube_node_status_allocatable{
  resource="cpu",unit="core"
}
~~~

**Memory Allocatable in bytes:**

~~~promql
kube_node_status_allocatable{
  resource="memory",unit="byte"
}
~~~

**Disk available on a specific mountpoint** (replace mountpoint with verified node layout):

~~~promql
node_filesystem_avail_bytes{
  mountpoint="/",fstype!~"tmpfs|overlay"
}
~~~

**Free inodes**, by mountpoint:

~~~promql
node_filesystem_files_free{
  mountpoint="/",fstype!~"tmpfs|overlay"
}
~~~

Using **`mountpoint="/"`** only checks the root filesystem if root is the relevant mountpoint; `imagefs` or Pod logs may reside on separate filesystems. Build dashboards by **node + device + mountpoint**, avoiding double-counting mounts and tracking both bytes and inodes. If exporter failures cause missing data, show **No data** with a separate monitoring alert rather than treating the node as healthy.

### Alerts Must Tie to Impact and Action

- **Page:** node loses Ready or prolonged DiskPressure drops Ready replicas/SLIs below threshold; widespread image pull failures prevent rollouts from recovering service.
- **Ticket / early investigation:** disk or inodes approaching threshold, image GC failing, rising log rate, collector buffer filling, Allocatable insufficient for N−1 capacity.
- **Event notification:** Pod Evicted due to `ephemeral-storage` limit or an isolated image pull failure, linked to owner and runbook.

Never page solely on a fixed "disk 80%" rule: urgency depends on total size, growth rate, inodes, GC effectiveness, and SLOs. A large filesystem at 80% with huge headroom differs drastically from a small one that will fill in minutes.

## 10. Symptom-Based Runbooks

### Case A — Pod Stuck in ImagePullBackOff

**Context:** A Deployment just rolled out; new Pods enter **ImagePullBackOff**, reducing available replicas.

1. Check **`describe Pod → Events`** to classify tag, registry auth, network, TLS, or disk errors.
2. Verify the Pod's **image and `imagePullPolicy`**, along with `imagePullSecrets`/ServiceAccount and the assigned node.
3. Compare whether the error affects **all nodes** or only new nodes/zones; inspect DNS/egress/proxies and registry reachability per policy.
4. If **`no space left on device`** appears, pivot to the DiskPressure workflow; inspect filesystems, inodes, and image GC on that node.
5. Fix by correcting references/credentials/networking or capacity via valid pipelines. If rolling back, verify the old digest is still pullable and dependencies remain compatible.
6. Monitor new Pods starting, readiness, available replicas, and service SLIs; do not declare recovery merely because image pull succeeds.

**First commands:**

~~~bash
kubectl -n shop describe deployment checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop describe pod CHECKOUT_POD
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl describe node NODE_NAME
~~~

### Case B — Node DiskPressure, Pods Evicted

**Context:** a node reports DiskPressure; multiple Pods are **Evicted**, while replacement replicas stay Pending or slow to become Ready.

1. From **`describe node`**, note Node Conditions, events, and when pressure began.
2. From **`describe Pod` on Evicted Pods**, read `reason/message` to identify which resource ran short; never assume the root filesystem ran out of bytes.
3. Check **`df -hT` and `df -i` on the exact node**, find the full mountpoint, and map whether it is `nodefs`, `imagefs`, or `containerfs` per actual layout.
4. Compare growth rates of logs, runtime image store, writable layers, `emptyDir`, host journals, and other writers.
5. Verify image/container GC and log rotation are working alongside workload `ephemeral-storage` limits; prioritize curbing log/temp growth or fixing runaway writers.
6. For persistent pressure, expand/reallocate disk or replace the node per platform workflow. **Never directly delete kubelet/runtime directories, volumes, or managed log files.**
7. Confirm Node Conditions recover, new Evictions stop, Pods schedule/Ready, and Service errors drop.

**Correlate Pod state on the node:**

~~~bash
kubectl get pods -A -o wide --field-selector spec.nodeName=NODE_NAME
kubectl describe node NODE_NAME
kubectl get events -A --sort-by=.lastTimestamp
kubectl top node NODE_NAME
~~~

### Case C — Sudden Log Surge, API Logs Missing History

**Context:** a service throws spikes of exceptions, log collectors drop entries, and disk usage climbs rapidly.

1. Check whether application version, log level, traffic, and error rate changed concurrently.
2. Compare **live `kubectl logs`**, **`--previous`**, collector throughput, queue/backpressure, and backend ingestion.
3. Inspect node **`containerLogMaxSize`/`containerLogMaxFiles`** settings and centralized backend retention.
4. Check live host filesystems, journals, and open file descriptors; if logs rotate faster than collectors read, log loss occurs.
5. Reduce log noise in the application, tune collector capacity/rotation safely, and protect log content security.
6. After changes, verify log rate, collector drops, disk/inodes, and retrievability of logs for a sample request.

### Case D — Pod Pending Despite Low CPU Usage

**Context:** HPA requests more Pods, yet the scheduler returns **Insufficient cpu** or **Insufficient ephemeral-storage**.

1. Inspect **Allocated resources / Allocatable** on nodes; remember requests reserve schedulable capacity.
2. Inspect **Pod requests**, DaemonSet overhead, kube/system reservations, topology spread, taints/tolerations, and namespace quotas.
3. Distinguish **actual CPU/memory usage** from **requests**; low usage does not prove the scheduler has room.
4. Evaluate node pool capacity, autoscaler, node expansion, reasonable requests, and failure-domain limits.
5. Verify post-change: Pending Pods drop, rollout finishes, and neither DiskPressure/MemoryPressure nor SLI degradation occurs.

## 11. Practice Lab in an Isolated Namespace

**Environment:** a lab/staging cluster allowing namespace/Pod creation, with metrics server if using `kubectl top`. Never test filling filesystems or clearing caches on shared nodes. Choose an image from an allowed registry and a namespace containing no one else's resources.

### Lab A — Observe Image Pull and Cache

Create namespace:

~~~bash
kubectl create namespace nodeops-lab
kubectl get nodes -o wide
~~~

Save as **image-demo.yml** on your practice machine:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-demo
  namespace: nodeops-lab
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args: ["echo 'image ready'; sleep 120"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
          ephemeral-storage: "16Mi"
        limits:
          memory: "64Mi"
          ephemeral-storage: "64Mi"
~~~

~~~bash
kubectl apply -f image-demo.yml
kubectl -n nodeops-lab get pod image-demo -o wide
kubectl -n nodeops-lab describe pod image-demo
kubectl -n nodeops-lab logs image-demo
~~~

In Events, observe whether kubelet pulled the image fresh or used a locally cached copy. The outcome depends on the scheduled node and existing cache. Do not infer every node caches the image simply because this Pod started.

**Optional ImagePullBackOff reproduction:** use an **intentionally nonexistent tag** in the lab namespace (for example, changing the test Pod's image to an invalid tag and recreating it) and read Events; no real registry credentials need to be touched. If image registries are blocked in your environment, record that as a lab constraint rather than assuming a bad tag.

### Lab B — Observe Ephemeral Storage and Logs on a Small Scale

Save as **disk-demo.yml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: disk-demo
  namespace: nodeops-lab
spec:
  restartPolicy: Never
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "starting bounded write"
          dd if=/dev/zero of=/scratch/sample.bin bs=1M count=8
          ls -lh /scratch
          echo "bounded write complete"
          sleep 120
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
          ephemeral-storage: "16Mi"
        limits:
          memory: "64Mi"
          ephemeral-storage: "64Mi"
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "32Mi"
~~~

The application writes only **8Mi**, well below the declared `emptyDir` and `ephemeral-storage` limits; the goal is observation without causing DiskPressure.

~~~bash
kubectl apply -f disk-demo.yml
kubectl -n nodeops-lab logs disk-demo
kubectl -n nodeops-lab describe pod disk-demo
kubectl -n nodeops-lab get pods -o wide
~~~

Record which node scheduled the Pod, bytes written, log output, and **`ephemeral-storage` request** in the PodSpec. If observability tools are available, compare writable layer/`emptyDir`/log usage against `nodefs` free before and after. Never increase `dd` to fill a node; eviction testing requires an isolated environment with explicit platform-team bounds and approval.

### Lab C — Analyze Capacity and Allocatable Without Changing Node Config

~~~bash
kubectl get nodes
kubectl describe node NODE_NAME
kubectl get node NODE_NAME -o jsonpath='{.status.capacity}'
kubectl get node NODE_NAME -o jsonpath='{.status.allocatable}'
kubectl get pods -A -o wide --field-selector spec.nodeName=NODE_NAME
~~~

Build a short summary table from the output:

| Resource | Capacity | Allocatable | Reason for difference |
| --- | --- | --- | --- |
| CPU | Actual value from NodeStatus | Actual value from NodeStatus | Portion reserved for system per policy |
| Memory | Actual value | Actual value | Reservations and eviction headroom |
| Ephemeral storage | Actual value | Actual value | Disk reservation and node resource reporting |
| Pods | Max Pods advertised by node | Allocatable Pods | Bound on Pod placement per node |

Discuss why a Pod requesting **1 CPU** may stay Pending even when **`kubectl top node`** shows low CPU usage: the scheduler relies on registered requests, topology configs, and Allocatable.

### Lab Cleanup

~~~bash
kubectl -n nodeops-lab delete pod image-demo disk-demo
kubectl delete namespace nodeops-lab
~~~

Delete the namespace only if you created it specifically for this lab and verified it contains no other resources to retain.

## 12. Comprehensive Scenario: Node Disk Full During a Rollout

The `checkout-api` team prepares to update from v1.3 to v1.4. During rollout, a new Pod enters **ImagePullBackOff**, while two old Pods keep running with rising latency. Kubelet on the target node reports **DiskPressure**.

**Collected evidence:**

1. **`describe Pod`** shows the runtime failed to unpack the new image due to **no space left on device**.
2. **`describe node`** shows DiskPressure Condition; on the host, **`df -hT`** reveals very little space left on the image/runtime mountpoint.
3. **`du`** and runtime inventory show a large image cache whose layers are mostly still referenced by active Pods; meanwhile, logs from a DaemonSet grew rapidly after a log-level change.
4. **`kubectl top`** still reports moderate CPU/memory; this does not contradict disk pressure.
5. The scheduler may still attempt placing Pods onto other nodes depending on constraints; if other nodes also lack images/disk, the rollout remains stuck.

**Sound remediation:**

- Preserve evidence; prioritize curbing abnormal log rates and restoring log rotation/collectors.
- Evaluate node filesystem capacity, GC, and node scaling/replacement; never blindly wipe the runtime content store.
- Confirm the v1.4 image digest, pullability, and surge capacity; consider slimming image size in the build pipeline.
- If SLIs degrade, follow rollback/mitigation procedures after verifying the prior image is pullable; never assume rollback succeeds instantaneously.
- Post-recovery, confirm new Pods are Ready, Deployment Available meets target, DiskPressure clears, and 5xx/latency return within SLO.

Root-cause conclusions should explicitly state **which filesystem filled**, what data filled it, why GC/rotation was insufficient, and how it became a rollout disruption—far more actionable than "the node ran out of resources."

## 13. Common Mistakes

| Mistake | Consequence | Correct practice |
| --- | --- | --- |
| Treating ImagePullBackOff as automatically a registry bug | Misses disk, credentials, TLS, or architecture | Read Pod Events and classify first |
| Using mutable tags with `IfNotPresent` without digest tracking | Nodes may run different contents under the same tag | Pin digests and manage immutable releases |
| Directly deleting runtime directories to free disk | Corrupts snapshots/containers, breaks recovery | Use GC and runtime/platform runbooks |
| Summing image sizes as independent storage | Miscalculates reclaimable disk | Account for shared layers, snapshots, and real usage |
| Checking only `df -h` and skipping inodes | Misses exhaustion caused by tiny files | Check both `df -i` and mountpoints |
| Treating `emptyDir` as durable storage | Data loss when Pods are replaced | Use PVs or appropriate durable storage |
| Assuming `emptyDir` with Memory ignores RAM limits | Pods can get `OOMKilled` | Count tmpfs toward memory footprint |
| Treating `kubectl logs` as long-term storage | Logs lost on rotation, Pod, or node removal | Use centralized log pipelines with retention |
| Ignoring log rate after enabling debug | `nodefs` fills, collectors drop data | Bound log level/duration, monitor ingestion |
| Using `kubectl top` to claim disk is healthy | `top` mainly tracks CPU/memory | Use `nodefs/imagefs/containerfs` and inode metrics |
| Confusing Capacity with Allocatable | Scheduler leaves Pods Pending despite low usage | Check reservations and registered requests |
| Setting reservations too low | Kubelet/runtime/OS starve during spikes | Reserve using system metrics and testing |
| Only adding disk for every Node DiskPressure | Leaves log floods, leaks, or broken GC unfixed | Find growth source; match cleanup/limits/capacity |
| Seeing an Evicted Pod and merely restarting it | Repeats under ongoing node pressure | Diagnose the node and Deployment/Service impact |
| Editing kubelet config directly on live nodes without process | Configuration drift or outages | Manage via node lifecycle/GitOps per platform |

## 14. Node Operations Completion Checklist

Before declaring nodes and workloads stable, verify:

- **Images:** correct tag/digest, registry/credentials/DNS/egress working, image GC healthy, image size/cache and rollback plan ready.
- **Logs:** stdout/stderr collected, kubelet/runtime/journal observable, rotation and retention clear, collector free of prolonged backlogs/drops.
- **Filesystems:** actual `nodefs/imagefs/containerfs` mountpoints known, both bytes and inodes measured, image cache separated from local ephemeral Pod data, PVs/CSI, and OS journals.
- **Reservations:** CPU/memory/ephemeral-storage Allocatable explained by policy; kubelet, runtime, OS, and DaemonSets have sensible headroom.
- **Scheduling:** requests, ResourceQuotas, topology, and Pod/Node counts support rollouts/HPA and single-node loss.
- **Incidents:** Node Ready/DiskPressure/MemoryPressure conditions stable, no ongoing abnormal Evicted/Pending Pods.
- **Service:** Deployment Available, EndpointSlices have healthy backends, error/latency SLIs and synthetic checks within targets.
- **Process:** changes committed in centrally managed manifests/configs, reviewed with rollback, incident timeline, and updated owners.

**Core principle:** managing images, logs, filesystems, and system resources is integral to **Kubernetes workload resilience**. A node is truly ready only when it can pull and run Pods, write and reclaim ephemeral data, sustain kubelet/runtime/OS health, and keep serving desired state even during load spikes or disruptions.
