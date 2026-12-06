# Memory-Backed EmptyDir and How It Counts Toward Resource Limits

> **Chapter: Ephemeral Volumes.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads on a cluster according to **desired state principles and safe operations**. This topic dives into `emptyDir` with `medium: Memory` (tmpfs): where temporary data lives, whom the memory is charged to, which limits actually constrain the data, and how to prevent OOMs or node resource exhaustion.

## Learning Objectives

After completing this lesson, you will be able to:

1. Describe the `emptyDir` lifecycle and the difference between a **memory-backed volume** and a **volume using node local storage**.
2. Explain the effects of `emptyDir.medium: Memory`, `emptyDir.sizeLimit`, and why tmpfs is neither a PVC nor pre-allocated RAM.
3. Distinguish **`requests.memory`**, **`limits.memory`**, **`sizeLimit`**, and **`requests/limits.ephemeral-storage`**.
4. Describe how tmpfs memory pages are charged to the **memory cgroup of the writing/allocating container**, as well as risks when two containers share one volume.
5. Distinguish **`ENOSPC`** from tmpfs capacity limits, **`OOMKilled`** from memory cgroups, and **Evicted** from node resource pressure.
6. Read a Pod manifest with two containers sharing a RAM-backed `emptyDir`, and measure capacity and memory usage without putting dangerous pressure on the cluster.
7. Design `sizeLimit` and memory requests/limits with headroom for the application, switching back to disk-backed `emptyDir` or a PVC when requirements do not fit.
8. Diagnose restarted Pods, files disappearing on Pod replacement, or ephemeral-storage dashboards not reflecting tmpfs data.

## 1. What Is EmptyDir and How Long Does Data Live?

`emptyDir` is an **ephemeral volume tied to the Pod lifecycle**. Kubernetes creates the storage space when the Pod is assigned to a node; containers in the same Pod can mount and share that volume at identical or different paths.

Core characteristics:

- When the Pod is created and assigned to a node, the volume starts **empty**.
- Containers in the **same Pod** can read/write the same files subject to OS permissions.
- If a **container** crashes and is restarted by the kubelet **within the same Pod on the same node**, `emptyDir` contents normally **remain**.
- If the **Pod is deleted, replaced, evicted, or recreated on another node**, data in the old volume **is not transferred** and is lost when the old volume is cleaned up.
- `emptyDir` is not for backups, durable databases, or state that must survive Pod replacement.

```mermaid
flowchart TD
    P["Pod UID 1 on Node A"] --> V["emptyDir: scratch<br/>starts empty"]
    V --> W["Writer container<br/>writes /scratch/result.bin"]
    V --> R["Reader container<br/>reads /scratch/result.bin"]
    W --> C["Writer restarts<br/>Pod UID is still 1"]
    C --> V
    P --> D["Pod deleted / replaced"]
    D --> X["Old volume cleaned up<br/>data does not follow new Pod"]
    D --> N["Pod UID 2<br/>new emptyDir starts empty"]
```

**Key distinction:** "Pod with the same name" does not mean "the same Pod." A Pod recreated with the same `metadata.name` but a **new UID** receives a new `emptyDir`. In a Deployment, Pods replaced during a rollout typically change both name and UID.

### 1.1 Three Real-World Usage Patterns

| Scenario | Why use `emptyDir`? | Risks |
|---|---|---|
| Data-processing container producing intermediate files | Two processing steps in the same Pod need to share output. | Output lost on Pod replacement; large data can exhaust resources. |
| Sidecar and application sharing local files | Avoids network/Services just to share files inside one Pod. | Requires matching file permissions; one container can fill the volume. |
| Rebuildable cache | Fast read/write without persistence requirements. | Cold starts after rollouts, higher backend load when cache is lost. |
| Databases, durable queues, or user data storage | **Usually unsuitable.** | Data loss, no long-term recovery mechanism. |

**Other ephemeral volumes are not synonymous with `emptyDir`:** generic ephemeral volumes can use PVCs created per Pod and StorageClass settings; CSI ephemeral volumes have driver-dependent semantics. This lesson focuses strictly on `emptyDir`, especially the memory-backed variant.

## 2. How Do `emptyDir: {}` and `emptyDir.medium: Memory` Differ?

A Pod can declare:

**Option A — Standard `emptyDir`, backed by node local storage:**

```yaml
volumes:
  - name: scratch-disk
    emptyDir:
      sizeLimit: 1Gi
```

**Option B — Memory-backed `emptyDir`:**

```yaml
volumes:
  - name: scratch-memory
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
```

With `medium: Memory`, Kubernetes backs the volume with **tmpfs** on supported systems (typically Linux). Data is held as filesystem memory pages and **counted toward memory usage** under kernel/cgroup mechanics, rather than accounted as disk-based local ephemeral storage.

| Aspect | `emptyDir: {}` / default medium | `emptyDir.medium: Memory` |
|---|---|---|
| Primary storage medium | Node local storage managed by kubelet. | tmpfs, data occupies memory. |
| Best suited for | Scratch files, temporary logs/artifacts, fairly large disposable data. | Small files, fast access, bounded-size caches. |
| Primary accounted resource | **Local ephemeral-storage** for disk emptyDir (plus other local storage sources per kubelet measurement). | Container/Pod **memory usage** per cgroup; not counted as disk emptyDir in `ephemeral-storage`. |
| Can be constrained by | `sizeLimit`, `ephemeral-storage` limit, disk space, and node disk pressure. | `sizeLimit`, memory cgroup limit, and node memory pressure. |
| When threshold is reached | Kubelet may evict Pod for exceeding local storage limit or node disk pressure; write errors depend on filesystem. | Writes may return `No space left on device` if tmpfs fills; OOM/OOMKill or node pressure if RAM runs out first. |
| Durable after Pod deletion? | No. | No. |
| Does `sizeLimit` pre-allocate capacity? | No. | No. |
| Impact on app memory | Page cache/I/O still affects node RAM, though accounting differs. | Tmpfs file data consumes the RAM budget directly. |

Some machines have **swap** enabled and node configurations allowing swap usage. Do not assert that tmpfs "never touches disk bytes": on Linux, tmpfs pages can be subject to swap behavior per kernel/Kubernetes policy. When handling sensitive data, check node swap, file permissions, and threat models; `medium: Memory` **is not a data encryption mechanism**.

### 2.1 `medium: Memory` Does Not Mean a Pre-Reserved Pool of RAM

`sizeLimit: 64Mi` **does not mean** the scheduler sets aside 64Mi of RAM for the Pod or the kubelet allocates 64Mi immediately upon mount. It is a **volume capacity limit**, while actual resource consumption grows as the application reads/writes data and the kernel allocates pages.

Conversely, setting `requests.memory: 64Mi` **does not** give the volume 64Mi of free data or automatically allocate a 64Mi tmpfs for the app. Memory requests participate in scheduling and version-dependent resource controls; the memory limit is a critical enforcement boundary.

## 3. Three Easily Confused Concepts: `sizeLimit`, `memory`, and `ephemeral-storage`

Placed side by side:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-budget-concept
  namespace: volume-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 64Mi
          ephemeral-storage: 100Mi
        limits:
          memory: 192Mi
          ephemeral-storage: 400Mi
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 96Mi
```

In this example there are **three independent threshold types**:

1. **`emptyDir.sizeLimit: 96Mi`** — limits the size of files written to **only that tmpfs volume**; this field itself does not set container memory requests or limits.
2. **`resources.requests.memory: 64Mi`, `limits.memory: 192Mi`** — request used by the scheduler for placement and limit on container memory usage; covers process memory plus **tmpfs pages charged to the container**.
3. **`requests/limits.ephemeral-storage`** — budget for **local ephemeral storage** per kubelet storage accounting such as writable container layers, logs, and disk-backed `emptyDir`; do not use this field to constrain RAM consumed by `medium: Memory`.

**Common mistake:** an operator sets `limits.ephemeral-storage: 400Mi`, writes 300Mi to `emptyDir.medium: Memory`, and expects the disk scratch limit to govern that data. For tmpfs, the direct guardrails are **`sizeLimit` and memory accounting**, not disk storage limits.

### 3.1 Questions and Exact Limit Mechanisms

| Question | Governing mechanism | What not to infer |
|---|---|---|
| How much RAM does the scheduler use to place the Pod? | `requests.memory` and effective Pod request rules. | That the kubelet locks down a fixed chunk of physical RAM at schedule time. |
| Can the process and tmpfs files push the container past allowed RAM? | `limits.memory` and cgroups. | That `sizeLimit` prevents every OOM scenario. |
| How much data can fit inside a tmpfs `emptyDir`? | `emptyDir.sizeLimit`, along with actual node/memory limits. | That the full volume capacity can always be written even if the node lacks RAM. |
| How much local storage does a disk-backed `emptyDir` use? | Kubelet measures local ephemeral storage per node config/capabilities. | That a memory limit alone manages disk space. |
| Does a memory-backed `emptyDir` count toward `ephemeral-storage` limits? | **Not under standard local ephemeral storage accounting**; it is charged to memory. | That a "low ephemeral-storage" dashboard means tmpfs RAM is low. |
| If `sizeLimit` is omitted, is tmpfs unlimited? | No; still bounded by usable node/cgroup capacity and tmpfs defaults. | That no cap is needed just because memory requests exist. |

### 3.2 Default Behavior When `sizeLimit` Is Omitted

Under common Kubernetes behavior, a memory-backed `emptyDir` without `sizeLimit` may receive a mount limit based on **node allocatable memory**. If the container also **lacks a memory limit**, tmpfs can consume most of the node's memory before hitting another hard boundary.

This is **very risky** on nodes running multiple Pods. Do not rely on default mount caps to protect a node from an app writing an unbounded cache. Design all of the following together:

- `sizeLimit` small enough to fit reasonable needs;
- `requests.memory` reflecting application usage **plus expected tmpfs usage**;
- `limits.memory` with headroom for the process and tmpfs pages;
- Metrics/alerts for memory pressure, OOMs, container restarts, and volume usage.

If `LimitRange` or `ResourceQuota` exists in the namespace, they can apply default limits or reject Pods under admission rules; always check effective enforcement before treating a lab manifest as production-ready.

## 4. Which Container Is Charged for tmpfs Memory?

This is the single most important technical takeaway of this lesson.

With `emptyDir.medium: Memory`, when a container **creates/writes and allocates tmpfs pages**, those memory pages are **charged to the container's memory cgroup per kernel mechanics**. Kubernetes summarizes this simply as **volume memory counts against the memory usage of the container that wrote the data**. Putting files under a mount point does not exempt them from memory limits.

Consider a Pod with two containers sharing the same volume:

- Container `writer` has memory limit **128Mi**.
- Container `reader` has memory limit **64Mi**.
- `writer` writes a **40Mi** file to `/scratch`.
- `reader` only reads that file.

In the typical model, the 40Mi of tmpfs pages are charged primarily toward the **container that wrote/allocated them**, i.e., `writer`, **not automatically split 20Mi per container**. `reader` still incurs its own memory cost for its process/buffers. If `writer` already uses 95Mi for other memory, the 40Mi tmpfs file can push it over 128Mi and trigger an OOM **even though the volume `sizeLimit` is 64Mi and `reader` still has plenty of RAM**.

```mermaid
flowchart TD
    subgraph POD["Pod sharing a Memory emptyDir"]
        W["Container writer<br/>limit 128Mi"]
        R["Container reader<br/>limit 64Mi"]
        TMP["tmpfs /scratch<br/>sizeLimit 64Mi"]
        W -->|"Writes/allocates 40Mi pages"| TMP
        TMP -->|"Reads file"| R
    end
    TMP -.-> ACCOUNT["Tmpfs pages are charged<br/>to allocating/writing memory cgroup"]
    ACCOUNT --> W
    W --> OVER["If process memory + tmpfs<br/>exceeds limit: OOM risk"]
```

**Do not equate file size 1:1 with cgroup bytes:** memory accounting includes page cache, metadata, filesystem/kernel overhead, and page sharing. Numbers from `du -sh`, `df -h`, `kubectl top`, and `memory.current` can differ because they measure **different quantities**. Across cgroup v1/v2, kernels, charge ownership, and reclaim/swap behavior, exact attribution of shared pages can be complex. Use the "writer may bear the memory cost" model for budgeting, rather than assuming every byte always shows up identically in a single dashboard column.

### 4.1 One Volume, Multiple Containers: Risk of Uneven Allocation

| Case | Common impact |
|---|---|
| One writer writes heavily, reader reads lightly | Writer can hit its memory limit first even while reader is far from its limit. |
| Sidecar writes large logs/buffers into tmpfs | Sidecar can OOM even while the main container uses little RAM. |
| App and sidecar both write to the volume | Memory cost is charged per allocated/written pages, not split evenly by "container count." |
| Writer crashes and restarts inside the same Pod | `emptyDir` files remain; **do not** assume all memory cost of those files vanishes when the process restarts. |
| Reader opens a large file | Reading files can still incur separate reader memory costs such as buffers/application heap. |
| Pod is replaced | Old files and volume are lost; new Pod receives an empty `emptyDir` even if workload/Deployment name is unchanged. |

**Therefore, the volume cap limits shared data capacity, not a guarantee of "each container gets its own quota."** If an application needs cost isolation between containers, consider separate volumes, app-level write caps, or architectural changes.

### 4.2 Does Memory Request Account for tmpfs?

The scheduler looks at the **declared memory requests** of the container/Pod; it cannot predict how much data the app will write into tmpfs in the future. If `writer` has ~40Mi base memory and typically creates 50Mi of cache files, setting `requests.memory: 32Mi` can lead to **undersized scheduling**, even though the YAML is accepted.

A pragmatic budgeting rule of thumb:

```text
Expected memory request
≈ normal process usage
 + typical steady-state tmpfs data
 + reasonable headroom for fluctuations.

Memory limit to evaluate
≥ expected peak process usage
 + actual peak tmpfs data
 + appropriate overhead,
while staying within node capacity and quotas.
```

This is an **estimation model**, not a guaranteed formula. Some pages may be shared, reclaimed, or carry different overhead; HPA, VPA, limits/requests, and Java/Go/Node.js runtimes each have distinct memory behaviors. Measure with realistic load tests simulating production traffic and failure modes.

### 4.3 Pod-Level Memory Resources (When Cluster Supports Them)

Newer Kubernetes versions may support **Pod-level resources** (e.g., `Pod.spec.resources.requests/limits.memory`) and, depending on version/feature gates, in-place resource resizing. However:

- Do not assume every cluster already supports `Pod.spec.resources`; verify Kubernetes version, feature gates, node, and OS.
- When a Pod-level memory budget exists, combined container and tmpfs memory usage is constrained at the layers supported by the runtime.
- A Pod-level limit **does not replace** `emptyDir.sizeLimit`; you must still manage tmpfs file sizes and individual container behavior.
- In-place resizing of Pod/Container resources does not make an application shrink its cache, nor does it restore lost `emptyDir` data when a Pod is replaced.

Unless Pod-level resources are specifically needed, the primary examples in this lesson stick to standard **container-level resources** to avoid relying on newer feature gates.

## 5. Distinguishing `sizeLimit` from OOM and ENOSPC

### 5.1 Case A — Volume Fills Up Before RAM Hits the Limit

Suppose:

- `emptyDir.sizeLimit = 16Mi`;
- container memory limit = `256Mi`;
- process currently uses ~30Mi and attempts to write a 20Mi file.

Tmpfs can run out of space at the 16Mi cap before hitting the memory limit. The write operation can fail with **`No space left on device` (ENOSPC)**, even though the node still has RAM and the container has not OOMed.

At that moment:

- The Pod **does not necessarily restart**; the process may handle the write error.
- Do not claim every `sizeLimit` breach causes `OOMKilled`.
- Raising the memory limit alone **does not increase the volume's `sizeLimit`**.

### 5.2 Case B — Container OOMs Before the Volume Fills Up

Suppose:

- `emptyDir.sizeLimit = 512Mi`;
- container memory limit = `128Mi`;
- app/heap currently uses 100Mi and `writer` attempts to write another 80Mi.

Even though tmpfs has remaining capacity, the **cgroup memory limit can be hit first**. The kernel may OOM-kill the container or relevant process depending on memory conditions and kernel/kubelet behavior. The Pod may show `OOMKilled` with an incremented `restartCount`.

**Do not treat `sizeLimit: 512Mi` as a guarantee that 512Mi of files can be written.** For memory-backed volumes, process memory and file data must be budgeted together.

### 5.3 Case C — Low Memory Request, No Memory Limit

A Pod has no memory limit and no `LimitRange` applies a limit; `sizeLimit` is huge or absent. The scheduler may place the Pod based on a small request, yet at runtime the app writes heavily into tmpfs, pushing the node into **MemoryPressure**. The kubelet may evict Pods per resource policy; in severe cases, kernel/node-level OOMs can occur.

A container lacking a memory limit **does not** receive unlimited RAM from the node. This poses a risk to all other workloads on the node.

### 5.4 Case D — Disk-Backed `emptyDir` Exceeds Local Storage Limit

When using `emptyDir: {}` on node local storage, `ephemeral-storage` measurement is the relevant signal: the kubelet can track writable layers, logs, and disk `emptyDir` per current mechanisms. Exceeding limits or running out of node disk can cause **eviction due to local ephemeral storage / DiskPressure**.

Do not apply that conclusion verbatim to `emptyDir.medium: Memory`. Both can impact the node, yet **accounting mechanisms and diagnostics differ**.

### 5.5 Symptom Differentiation Table

| Symptom | Likely cause | What to verify |
|---|---|---|
| File write fails with `No space left on device` | Tmpfs reached `sizeLimit` or filesystem capacity boundary. | `df -h /scratch`, `du -sh /scratch`, Pod volume spec. |
| Container terminated reason `OOMKilled` | Exceeded memory cgroup (process + tmpfs and related pages). | `describe pod`, `containerStatuses[].lastState`, memory metrics, `sizeLimit`. |
| Pod status `Evicted`, node `MemoryPressure` | Node low on memory; kubelet selected Pod for eviction. | Node conditions, Pod events, usage/requests, source of memory pressure. |
| Pod `Evicted` due to `ephemeral-storage` | Exceeded local ephemeral storage or disk pressure. | Disk `emptyDir`, logs, writable layer, `ephemeral-storage`; do not look only at tmpfs memory. |
| Storage dashboard low, container memory rising | Tmpfs is accounted as memory, not local ephemeral storage. | `medium: Memory`, cgroup metrics, `du`/`df`. |
| Container restarts yet files remain | `emptyDir` survived because Pod was not replaced. | Pod UID, restart count, volume mount. |
| Files disappear after rollout | New Pod got a new `emptyDir`. | Pod UID before/after, Deployment revision/ReplicaSet. |
| Reader cannot read file | File ownership/mode, `mountPath`, or SELinux/permissions. | `securityContext`, `fsGroup`, `ls -l`, application error. |

## 6. Lab: Two-Container Pod Sharing a Memory-Backed `emptyDir`

> **Safety:** run only in an authorized lab namespace. The exercise uses a dummy **8Mi** file in a volume capped at **32Mi**, writer memory limit **128Mi**, and reader memory limit **64Mi**. Do not run unbounded write loops or try to force OOM on a shared node. Do not use sensitive data in lab files.

### 6.1 Preparation and Context Check

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace volume-lab
kubectl get limitrange,resourcequota -n volume-lab
```

If the namespace does not exist yet and you are **permitted to create it on the lab cluster**:

```bash
# WRITE COMMAND: use only on an authorized lab cluster.
kubectl create namespace volume-lab
```

If policy requires a different admission setup or registry, use an organization-approved image. Do not weaken Pod Security or arbitrarily use `privileged`/root to run the lab.

### 6.2 Complete Manifest

Save the file `memory-emptydir-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-emptydir-demo
  namespace: volume-lab
  labels:
    app: memory-emptydir-demo
spec:
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 32Mi
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Starting bounded memory-backed emptyDir write"
          dd if=/dev/zero of=/scratch/lab.bin bs=1M count=8
          echo ready > /scratch/ready.txt
          echo "Lab file ready"
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          memory: 128Mi
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: observer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while [ ! -f /observe/ready.txt ]; do
            sleep 1
          done
          echo "Shared tmpfs volume is readable"
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: scratch
          mountPath: /observe
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Manifest explanation:**

- One `scratch` volume with `medium: Memory`, `sizeLimit: 32Mi`.
- Both containers use the **same volume**, mounted under two different paths: `/scratch` (`writer`) and `/observe` (`observer`).
- `observer` mounts `readOnly: true` to reduce the risk of accidental writes; this **does not** make the data persistent.
- `writer` writes a dummy **8Mi** file, which is safer than attempting to fill the memory limit.
- Memory limits of **128Mi** (`writer`) and **64Mi** (`observer`) are per-container boundaries; **the 32Mi `sizeLimit` is not automatically added to requests**.
- `securityContext.runAsNonRoot`, `fsGroup`, and restricted permissions illustrate least-privilege mounting inside a Pod. Some runtimes/security policies may handle file permissions differently; inspect if `Permission denied` occurs.
- `readOnlyRootFilesystem: true` only locks writes to the container's root filesystem; the writable `/scratch` volume mount remains writable per configuration.
- `exec sleep 3600` keeps the containers alive for observation; **this is not a production application process**.

**Do not try setting `limits.memory: 16Mi` just to "be allowed to write 32Mi."** Tmpfs data counts against `writer`'s memory and can OOM the container.

### 6.3 Validate YAML Before Writing and Deploying

```bash
kubectl apply --dry-run=server -f memory-emptydir-demo.yaml
kubectl diff -f memory-emptydir-demo.yaml

# WRITE COMMAND, after confirming lab context/namespace:
kubectl apply -f memory-emptydir-demo.yaml

# Observe status:
kubectl get pod memory-emptydir-demo -n volume-lab -o wide
kubectl describe pod memory-emptydir-demo -n volume-lab
kubectl logs pod/memory-emptydir-demo -n volume-lab -c writer
kubectl logs pod/memory-emptydir-demo -n volume-lab -c observer
```

Expected: Pod Running, logs only report that the file is ready, **with no sensitive data**. `kubectl diff` may return exit code 1 when changes are expected; server dry-run **does not prove** the node has enough free RAM at runtime.

If the Pod stays Pending, inspect `describe pod`: image pull, admission, `LimitRange`, `ResourceQuota`, or scheduling could be the cause. If writing fails with `Permission denied`, check mount/group/file mode before elevating privileges.

### 6.4 Inspect tmpfs Capacity and Written Data

From `writer`:

```bash
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- df -h /scratch
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- du -sh /scratch
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- ls -lh /scratch
```

From `observer`:

```bash
kubectl exec -n volume-lab memory-emptydir-demo -c observer -- df -h /observe
kubectl exec -n volume-lab memory-emptydir-demo -c observer -- ls -lh /observe
```

How to interpret the output:

- `df -h` shows total/used/available space of the **tmpfs mount** at the filesystem level, not total current container RAM usage.
- `du -sh` estimates file sizes under the path; it can differ from `df` due to metadata, block allocation, or unlinked-but-open files.
- Both containers see the **same volume contents**, which does not mean memory cost is split in half.
- `sizeLimit: 32Mi` typically shows up in mount limits; if it differs, check your cluster's Kubernetes/kubelet/runtime version and Pod policies.

### 6.5 Check Memory Usage and Memory Limit

If metrics-server is installed and you have permissions:

```bash
kubectl top pod memory-emptydir-demo -n volume-lab --containers
kubectl get pod memory-emptydir-demo -n volume-lab -o yaml
```

`kubectl top` reflects RAM usage metrics from the installed metrics source; it **is not an exact tmpfs byte meter** and does not necessarily expose full cgroup ownership. For deeper insight, you can inspect cgroup metrics **read-only** inside the lab container.

Example inspecting cgroup v2/v1 depending on node:

```bash
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- sh -c '
  if [ -f /sys/fs/cgroup/memory.current ]; then
    echo "cgroup v2 memory.current:"
    cat /sys/fs/cgroup/memory.current
    echo "cgroup v2 memory.max:"
    cat /sys/fs/cgroup/memory.max
  elif [ -f /sys/fs/cgroup/memory/memory.usage_in_bytes ]; then
    echo "cgroup v1 memory.usage_in_bytes:"
    cat /sys/fs/cgroup/memory/memory.usage_in_bytes
    echo "cgroup v1 memory.limit_in_bytes:"
    cat /sys/fs/cgroup/memory/memory.limit_in_bytes
  else
    echo "No known cgroup memory interface visible"
  fi
'
```

Not every runtime/container exposes this exact layout. If unreadable, **do not elevate the Pod to `privileged` just to read cgroups**. Ask the platform team to inspect kubelet/cAdvisor, node, or approved observability tools.

On cgroup v2, you can inspect some memory components via `memory.stat`, though interpreting `shmem`, `file`, `anon`, and cache requires understanding kernel accounting. **Total memory usage does not equal total tmpfs file size**, and a single measurement is insufficient for production sizing.

### 6.6 Safe Additional Write Without Testing OOM

If the Pod remains healthy, `writer` can write one more small **4Mi** file inside the 32Mi volume (total lab files ~12Mi, excluding metadata):

```bash
# WRITE COMMAND into lab volume; do not run in an infinite loop.
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- \
  dd if=/dev/zero of=/scratch/second.bin bs=1M count=4

kubectl exec -n volume-lab memory-emptydir-demo -c writer -- df -h /scratch
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- du -sh /scratch
kubectl top pod memory-emptydir-demo -n volume-lab --containers
```

Compare before/after: tmpfs usage grows with the new file and container memory may change. However, metrics have **collection lag**, and process/runtime memory also fluctuates. Do not demand the numbers match 4Mi down to the exact byte.

If you observe `OOMKilled`, rising restarts, memory pressure, or unusual timeouts, **stop the test**, inspect events, and review resource limits/node conditions. Do not keep writing files to "prove OOM."

## 7. Lifecycle Practice: Container Restart vs. Pod Replacement

In the lab, after writing `lab.bin`, you need to know **what causes data loss**.

| Action | Same Pod UID afterward? | Does `emptyDir` still hold old data? |
|---|---|---|
| Container `writer` restarts in same Pod | Yes. | Usually **yes**, unless the app deletes/overwrites it. |
| Container `observer` restarts in same Pod | Yes. | Usually **yes**. |
| `kubectl delete pod` then create new Pod with same name | No (new UID). | **No**, new volume starts empty. |
| Deployment rollout creates replacement Pod | New Pod has different UID. | **No**, each Pod receives its own `emptyDir`. |
| Pod evicted or node lost and controller creates replacement | Different new Pod. | **Cannot rely on old volume**; temporary data does not migrate. |
| Restarting a process inside the container while container stays running | Pod UID unchanged. | Remains, if app does not clean up files. |

### 7.1 Exercise Verifying Pod Recreation

The manifest in Section 6 always writes `lab.bin` when `writer` starts, so if you delete and recreate the Pod, you **will still see `lab.bin` in the new volume**. Do not use that file's presence as proof the old volume was retained.

To prove it properly, create a **custom marker that the startup script does not create**:

```bash
# Small WRITE COMMAND in lab namespace:
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- \
  sh -c 'echo old-pod-marker > /scratch/manual-marker'

# Read Pod UID and marker to record beforehand:
kubectl get pod memory-emptydir-demo -n volume-lab \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl exec -n volume-lab memory-emptydir-demo -c observer -- \
  ls -l /observe/manual-marker
```

If permitted to test recreating the lab Pod:

```bash
# WRITE COMMAND: delete only your lab Pod.
kubectl delete pod memory-emptydir-demo -n volume-lab
kubectl apply -f memory-emptydir-demo.yaml

kubectl get pod memory-emptydir-demo -n volume-lab -o wide
kubectl get pod memory-emptydir-demo -n volume-lab \
  -o jsonpath='{.metadata.uid}{"\n"}'

# Verify the marker was not recreated in the new volume:
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- \
  sh -c 'if [ ! -e /scratch/manual-marker ]; then echo "New Pod has no old marker"; else echo "Unexpected marker exists"; fi'
```

Expected: **UID changes**, and the marker present only in the old Pod is gone; `lab.bin` appears because the startup script just wrote a **new** file, not because the volume was persistent.

**Do not perform this test on production workloads** with hard-to-rebuild data/caches or high-availability requirements.

### 7.2 Init Containers and tmpfs Data

A common pattern: an **init container** downloads/generates a file for the app container to use afterward. Because `emptyDir` exists throughout the Pod, the app can read files from the init container even after the init container has completed.

Keep in mind:

- Tmpfs files remain volume data; memory is **not** automatically freed just because the init process exited.
- How pages are charged to cgroups and volume reuse depend on the kernel/runtime; monitor **total Pod memory, container cgroups, and node** in your real environment.
- **Effective Pod requests/limits** rules for init containers differ from regular containers; they are not computed by simple summation.
- Data written by init into a memory-backed `emptyDir` can put the app under RAM pressure immediately upon startup.

**Do not** use an init container to generate huge files on tmpfs and assume the app container gets its full memory limit without bearing the cost of shared data.

## 8. Sizing Guidelines and Risk Control

### 8.1 Determine Which Data Truly Needs to Reside in RAM

Before choosing `medium: Memory`, ask:

1. How long does the data live, and what are its typical and maximum sizes?
2. Can the cache be rebuilt when the Pod is replaced? If not, use more durable storage.
3. Can the writer be capped at the application layer (quota, TTL, `max-cache-size`, `max-items`)?
4. Can peak traffic cause tmpfs to spike suddenly?
5. Does the node have enough RAM when multiple Pods write data simultaneously?
6. Is the performance requirement truly high enough to trade RAM instead of disk-backed `emptyDir`?
7. What OS (Linux/Windows), cgroup v1/v2, and swap policy do the applications run under?
8. Do sidecars/init containers also write to the same shared volume?
9. During an OOM, can the Pod recover without losing critical data?
10. Are metrics/alerts in place to detect nearly full volumes and memory limits?

### 8.2 Quantitative Budgeting Example

Suppose an application consumes:

| Component | Expected memory |
|---|---:|
| Process RSS/heap under normal load | 90Mi |
| Buffers/stacks/OS overhead in cgroup | 20Mi |
| Steady-state tmpfs data | 40Mi |
| Load/GC/cache/metadata fluctuations | 30Mi |
| **Total reference sizing** | **180Mi** |

An experimental design approach (**not mandatory values**):

- `requests.memory` roughly equals normal usage plus steady-state tmpfs, e.g., **160Mi**, based on measured data.
- `limits.memory` includes headroom, e.g., **256Mi** if node and quota permit.
- `sizeLimit` is scoped to actual file needs, e.g., **64Mi**, rather than setting 256Mi just because the memory limit is 256Mi.
- Monitor peak heap/working set/tmpfs and tune via realistic load tests.

**Do not sum `requests.memory` and `sizeLimit` as two separate scheduler reservations.** Requests are the scheduling budget; `sizeLimit` is the filesystem size cap. However, when **estimating a reasonable request**, include expected tmpfs data in overall memory demand.

### 8.3 Why a Small `sizeLimit` Is Sometimes Better Than a Large Memory Limit

If an application accidentally writes endlessly into a cache:

- With a small `sizeLimit`, the filesystem returns write errors when nearly full; the app has a chance to handle the error and evict old cache entries logically.
- If `sizeLimit` is huge while the memory limit is small, the container can be OOMKilled before the app gets a chance to handle a write error.
- Conversely, an overly small `sizeLimit` causes functional errors if the app legitimately needs larger files.
- Thus you need **both a file limit and a RAM budget**, paired with application error handling and alerts.

Do not treat `sizeLimit` as a substitute for error-handling design: the app must purge old files, cap file counts, handle write failures, and avoid corrupting active data.

### 8.4 Multi-Container/Sidecar: Who Can Exhaust Memory?

In a Pod with an app, sidecar proxy, and log agent:

- Avoid mounting a shared writable tmpfs directory into multiple containers without a reason.
- Use `readOnly: true` for read-only consumers.
- Each writer needs application-level data caps, not just reliance on a shared volume `sizeLimit`.
- The RAM limit of **the container creating data** must include headroom for tmpfs.
- Restrict directories holding sensitive data; file permissions/SELinux, `securityContext`, and mount paths must be verified.
- Use per-container **and** per-Pod/node metrics to spot a single writer pressuring the entire Pod.

### 8.5 Sensitive Data and Swap

Tmpfs is not a secret-management control. Data on the volume remains readable by processes in the Pod with file access; a compromised container can exfiltrate data over the network. Depending on node configuration, swap can alter the storage risk profile of sensitive data.

For credentials, consider Kubernetes Secrets/projected volumes, the Secrets Store CSI Driver, workload identity, or mechanisms approved by security teams. Regardless of mechanism, applications using secrets must still protect permissions, logs, memory dumps, core dumps, and network egress.

## 9. Production Measurement and Observability

### 9.1 Watch Three Layers in Parallel

When a workload uses tmpfs, observe:

| Layer | Signal | Meaning |
|---|---|---|
| tmpfs filesystem | `df` capacity/used/free, `du`, and file count | Detect volume nearing full, ENOSPC errors. |
| Container/Pod memory | RSS/working set/usage, `OOMKilled`, `restartCount`, cgroup usage | Detect memory cost of data and processes. |
| Node | Node `MemoryPressure`, allocatable vs. actual, evictions, kubelet events | Detect oversubscription or node-wide pressure. |

Do not look solely at `ephemeral-storage` charts because memory-backed `emptyDir` **is not accounted like disk-backed `emptyDir`**. Tmpfs data can grow while the local `ephemeral-storage` chart still looks normal.

### 9.2 Metrics and Alerts to Configure

Suggested metric/alert directions (exact names depend on your Prometheus, kubelet, cAdvisor, and CNI stack):

- Tmpfs usage ratio relative to `sizeLimit` or mount size, where reliable metrics exist.
- Memory usage/container working set relative to memory limit, with **trends**, not just a single point.
- Frequency of `OOMKilled`, container restarts, and crash loops.
- Kubelet eviction events and Node `MemoryPressure`.
- Cache rebuild time after Pod rollouts, latency, or error rates when tmpfs is wiped.
- Frequency of `ENOSPC` errors and application response.
- Number of Pods using memory-backed volumes on the same node; risk of aggregate demand/RAM spikes.

**Caution:** `kubectl top pod` and some dashboards reflect working set rather than complete page accounting; cgroup v1/v2 and runtimes may represent tmpfs differently. Verify your metrics pipeline before treating an alert threshold as a resource guarantee.

### 9.3 Exercise: Reading Pod Status

The following commands only read the API and require no node edits:

```bash
kubectl get pod memory-emptydir-demo -n volume-lab -o wide
kubectl describe pod memory-emptydir-demo -n volume-lab
kubectl get pod memory-emptydir-demo -n volume-lab -o yaml

kubectl get pod memory-emptydir-demo -n volume-lab \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl get pod memory-emptydir-demo -n volume-lab \
  -o jsonpath='{.status.containerStatuses[*].lastState}{"\n"}'
kubectl get events -n volume-lab --sort-by=.metadata.creationTimestamp
```

If a container restarted, read the reason from `lastState.terminated.reason`, exit code, message, and events; do not assume OOM merely because a process was killed. If a Pod was Evicted, the Pod object may no longer be Running and old volume data is inaccessible; rely on node events and retained metrics.

## 10. Runbook When a Pod Fails with Memory-Backed `emptyDir`

### 10.1 Pod Is `OOMKilled`

1. Confirm the right context, Pod UID, namespace, and which container terminated.
2. Read `describe pod`, `lastState.terminated.reason`, `restartCount`, and node conditions.
3. Inspect `volumes[].emptyDir.medium/sizeLimit`, and `resources.requests/limits.memory` for **each container**.
4. Identify which writer container created data; check `du`/`df` if still accessible.
5. Compare process/heap memory against tmpfs usage, cgroup metrics, and real traffic.
6. If the app has its own cache limits, reduce byte/file limits, enforce TTLs, and clean up unused files.
7. Re-evaluate memory requests/limits and `sizeLimit` **together**, rather than reflexively raising limits.
8. If RAM is insufficient for the data, move scratch to disk-backed `emptyDir` or appropriate storage; test in staging first.
9. If in production, consider what data is lost on Pod replacement and prepare a rollback plan.

### 10.2 File Write Fails with `ENOSPC` While Pod Remains `Running`

1. Read the process error: `No space left on device` does not necessarily mean the node disk is full.
2. Run `df -h` at the exact mount path to inspect tmpfs size/used.
3. Compare with `emptyDir.sizeLimit` and identify old/temporary files consuming space.
4. Check whether the app handles write failures or purges stale cache entries.
5. Do not increase `sizeLimit` beyond available memory limits/node budgets just to silence the error.
6. If large file capacity and stability are priorities, consider a disk-backed volume or different storage.

### 10.3 Pod Is `Evicted` Due to `MemoryPressure`

1. Verify the actual event reason and node condition; do not confuse with `DiskPressure`.
2. Inventory Pods on the node, their requests/limits, and memory-backed volumes.
3. Determine whether a writer container has requests set too low relative to actual usage.
4. Check node pressure history, scheduling/overcommit, autoscaler behavior, and QoS.
5. Lower workload cache/limits or add capacity per policy.
6. Do not treat `emptyDir` as durable storage after eviction; recover data from the primary source if applicable.

### 10.4 Error and Investigation Matrix

| Symptom | Suspect layer | First thing to do |
|---|---|---|
| `OOMKilled` after cache grows | Container memory cgroup | Compare memory limit, tmpfs usage, process memory, and writer container. |
| Temporary files lost after rollout | Pod lifecycle | Check new Pod UID and whether startup script recreates files. |
| `No space left on device` on `/scratch` | tmpfs mount size | `df -h /scratch` and `sizeLimit`; do not assume node disk is full. |
| Only `observer` fails reading file | File ownership/`readOnly` mount/UID/GID | Check `ls -l`, `fsGroup`, mount paths, and modes. |
| Pod memory grows while disk storage is flat | `medium: Memory` | Inspect memory usage and tmpfs mounts instead of only `ephemeral-storage`. |
| `writer` container restarts repeatedly | Memory or startup logic | `lastState`, `kubectl logs --previous`, volume size, and application errors. |
| Node `MemoryPressure` despite low requests | Underestimated memory requests / oversubscription | Compare requests vs. actual usage, tmpfs caches, and other workloads. |
| New Pod `Pending` due to insufficient memory | Large scheduling request / `LimitRange` | Inspect `FailedScheduling`, quotas/requests, and node allocatable. |
| `kubectl top` does not jump by exact 8Mi | Metric delay / working set / cgroup accounting | Wait for metrics cycle, compare cgroup stats and `df`/`du`, do not expect exact match. |
| `writer` runs fine but `observer` hits `Permission denied` | `securityContext`/`fsGroup`/mount | Check `runAsUser`/group, file mode, and `readOnly` mount. |
| `DiskPressure` despite memory-backed volume | Other disk sources on the node | Inspect logs, writable layers, and disk-backed `emptyDir` of other Pods; do not blame tmpfs. |
| Sensitive data on a node with swap enabled | Swap/kernel/node security | Check swap policy and threat model; do not treat tmpfs as encryption. |

## 11. Comparing Storage Choices and Resource Impact

| Need | Option to evaluate | Why |
|---|---|---|
| Small, fast-access, rebuildable scratch files | `emptyDir.medium: Memory` with `sizeLimit`. | Low latency, yet consumes RAM budget; must avoid OOM. |
| Large scratch files or heavy streaming data | Disk-backed `emptyDir`, `sizeLimit`, and `ephemeral-storage` controls. | Less direct RAM consumption, subject to node disk pressure/I/O. |
| Data that must survive Pod rollouts/restarts | PVC/PV or object storage. | `emptyDir` is tied to Pod and provides no persistence guarantee. |
| File sharing across multiple Pods on different nodes | NFS/CSI/RWX PVC or object storage per workload. | `emptyDir` stays inside one Pod, not a cluster-wide shared filesystem. |
| Short-lived secrets for a Pod | Secret/projected/Secrets Store CSI with proper access control. | Tmpfs scratch provides no secret governance, rotation, or identity. |
| Cache for multiple replicas | External/distributed cache or per-Pod cache as needed. | Pod A's `emptyDir` is not shared or synced with Pod B. |
| App needs file size limits without OOM risk | Bounded disk-backed `emptyDir`, or object storage. | Tmpfs still consumes RAM regardless of `sizeLimit`. |

### 11.1 Memory EmptyDir Is Not a "Cheaper RAM Disk Than PVC" in All Cases

Using RAM for files offers certain performance gains while reducing memory available for heaps, page caches, and other Pods. On a node running 20 Pods each permitted to write up to 512Mi of tmpfs, that huge theoretical sum **is not reserved by the scheduler** merely because 20 `sizeLimit` fields exist.

Therefore, compute **aggregate memory requests and peak usage on the node**, rather than only checking if each Pod stays below its limit. If workloads can exceed requests, overcommit must be evaluated against node SLOs and QoS.

### 11.2 When Can Changes Be Made Without Losing Data?

Editing `PodSpec.volumes[].emptyDir.medium` on a **running Pod** is not a standard live operation; many PodSpec fields are immutable or restricted. Changing a Deployment's Pod template to switch between disk-backed and memory-backed `emptyDir` normally creates **new Pods**, meaning old `emptyDir` data is lost.

Even if your version supports in-place CPU/memory resizing on containers/Pods, that **does not** let you swap the filesystem type of a mounted volume or turn an `emptyDir` into a PVC while keeping data.

Before rolling out a volume-type change, verify data can be regenerated, run a canary, and prepare a fallback plan.

## 12. Exercises and Self-Check Questions

### 12.1 Prediction Exercises

**Exercise 1 — Which guardrail trips?** A Pod has `emptyDir.medium: Memory`, `sizeLimit: 32Mi`, and writer `limits.memory: 512Mi`. If the app tries to write an 80Mi file, which error is likely to happen first?

**Hint:** it will likely hit the tmpfs limit and get `ENOSPC` near 32Mi. Actual behavior depends on node memory, the app, and filesystem overhead; do not assume a 512Mi memory limit allows writing 80Mi.

**Exercise 2 — Memory limit lower than `sizeLimit`.** A writer has a 96Mi RAM limit, the process uses 70Mi, and volume `sizeLimit` is 256Mi. Writer writes another 50Mi. Will the file write definitely succeed?

**Hint:** no. Process memory plus tmpfs can push the cgroup into the memory limit before the volume fills, causing OOM or other kernel/app errors.

**Exercise 3 — Two containers sharing.** Writer creates a 40Mi tmpfs file; reader only reads. Each container has its own limit. Can you simply add 20Mi to each container for sizing?

**Hint:** no. Pages are charged per allocation/write, generally primarily to the writer; add separate read/process overhead. Check metrics for both.

**Exercise 4 — Local ephemeral storage.** A Pod using `medium: Memory` writes 60Mi into tmpfs with `limits.ephemeral-storage: 1Gi`. Why might storage usage stay nearly unchanged in the dashboard?

**Hint:** tmpfs is accounted as memory, not disk-backed `emptyDir` local ephemeral storage.

**Exercise 5 — Replaced Pod.** A Deployment creates a new Pod after a rollout. Its startup script recreates `cache.bin` with the same filename. Does that prove the old cache survived?

**Hint:** no; the new Pod has a new `emptyDir`, and the file was recreated. Compare UIDs and a marker not written by the startup script.

### 12.2 Real-World Scenarios

**Scenario A — Sidecar OOMs while main app still has RAM.** A log-collecting sidecar writes into a shared Memory `emptyDir`; the main app only reads. Sidecar memory limit is 64Mi; app limit is 512Mi. After a traffic spike, the sidecar is `OOMKilled`.

Analyze why the app's large RAM limit **does not automatically "lend RAM" to the sidecar** across container limits; propose reducing buffer size, raising the sidecar memory budget reasonably, or moving log scratch to an appropriate solution.

**Scenario B — Namespace with `ResourceQuota`.** A Pod is created, yet admission applies a default memory limit smaller than tmpfs demand. Inspect `LimitRange`/`ResourceQuota`, effective Pod resources after admission, and how to update the manifest in Git. Do not delete the quota to bypass limits.

**Scenario C — Sensitive temp files on a node using swap.** Security requires "no sensitive data written to disk." Is setting `emptyDir.medium: Memory` enough?

Analyze swap, core dumps, logs, Pod/node access, and secret-management mechanisms. Do not claim `medium: Memory` guarantees encryption or non-persistence across every layer.

**Scenario D — Switching from tmpfs to disk-backed `emptyDir`.** The application needs larger files and node RAM is too tight. Changing `medium` in the Deployment template replaces Pods during rollout. Identify which data is lost, how it is reloaded, `ephemeral-storage` quotas, readiness, and a safe rollout plan.

**Scenario E — Data survives container restart yet disappears after eviction.** Explain the difference in Pod lifecycle, volume cleanup, and how to observe it via UID/Events.

### 12.3 Review Questions

1. When is `emptyDir` created, and which object's lifecycle is it tied to?
2. Does a container restart inside the same Pod destroy `emptyDir`?
3. Does deleting a Pod and recreating it with the same name preserve the old `emptyDir`?
4. Which filesystem type does `medium: Memory` use on Linux?
5. Does `emptyDir.sizeLimit` pre-reserve RAM for the Pod?
6. Is a memory-backed `emptyDir` accounted like a disk-backed `emptyDir` under `ephemeral-storage`?
7. Why can tmpfs data cause a container to be `OOMKilled`?
8. When two containers mount the same tmpfs `emptyDir`, is the memory cost necessarily split evenly?
9. How does `requests.memory` differ from `limits.memory`?
10. Can a volume with `sizeLimit: 2Gi` and a writer memory limit of `128Mi` be filled to 2Gi?
11. Does `No space left on device` on tmpfs necessarily mean the node disk is full?
12. Why can `df`, `du`, and `kubectl top` show different numbers?
13. Why cannot `kubectl top` be the sole proof of charged tmpfs pages?
14. Can a Pod without a memory limit push a node into `MemoryPressure`?
15. Is a tmpfs volume durable across a Deployment rollout?
16. Why must an application cache support rebuilding after Pod replacement?
17. When is a disk-backed `emptyDir` the better choice?
18. When is a PVC required instead of `emptyDir`?
19. Can memory-backed `emptyDir` data be affected by swap?
20. Why is running a `privileged` Pod to debug memory a risky choice?
21. Why should you not test OOM on a production cluster?
22. If an init container writes large data into tmpfs, how can subsequent app containers be affected?
23. How does a writer with only a 16Mi memory request that regularly uses 200Mi of tmpfs affect scheduling?
24. Can `emptyDir.medium` normally be updated in place without replacing the Pod?
25. Which signals should you inspect to distinguish `ENOSPC`, `OOMKilled`, and `Evicted`?

**Short answer hints:** (1) When the Pod is assigned to a node, tied to the Pod lifecycle. (2) Normally no. (3) No. (4) tmpfs. (5) No, it caps mount size. (6) No; it counts toward memory. (7) Tmpfs data pages are charged to cgroup memory. (8) No; it depends on allocation/writing and memory accounting. (9) Requests are for scheduling; limits are runtime constraints. (10) Not by default; it typically hits OOM/resource limits first. (11) No, tmpfs itself may be full. (12) They measure mount bytes, file data, and working set differently. (13) Metric delay and different accounting. (14) Yes. (15) No. (16) The new volume starts empty. (17) When large scratch should not consume RAM. (18) When durability across Pod replacements is needed. (19) Possibly, depending on node policy. (20) Expands attack surface and data exposure risk. (21) Causes disruption and node pressure. (22) Data still occupies the volume and can impact the memory budget. (23) Nodes become overloaded because requests are lower than peak usage. (24) Not via standard Pod updates. (25) Write errors/`df`, container `lastState`/cgroup, Pod eviction events/node conditions.

## Official References

- [Kubernetes: Volumes — emptyDir](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir) — lifecycle, `medium: Memory`, `sizeLimit`, and cross-container sharing characteristics.
- [Kubernetes: Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — memory requests/limits, Pod/container accounting, and memory-backed `emptyDir`.
- [Kubernetes: Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — disk-backed `emptyDir`, writable layers, and logs vs. tmpfs.
- [Kubernetes: Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — `MemoryPressure`/`DiskPressure` and eviction.
- [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — container restarts, Pod replacement, and UID significance.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — when storage must survive Pod replacement.
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) and [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — namespace memory/storage constraints.
- [Kubernetes: Swap Memory Management](https://kubernetes.io/docs/concepts/cluster-administration/swap-memory-management/) — node swap considerations and effects on memory-backed volume data.

## Conclusion

**`emptyDir.medium: Memory` creates a temporary tmpfs volume, not free RAM or a durable PVC.** File data written by a container can be **charged to the memory cgroup of the allocating/writing container**, so **`sizeLimit`, memory requests/limits, and process consumption must be designed together**. `sizeLimit` protects volume capacity and can yield **ENOSPC**; `limits.memory` protects the RAM budget and can yield **OOMKilled**; node memory exhaustion can cause **Evicted/MemoryPressure**. Tmpfs data **is not accounted like disk-backed local `ephemeral-storage`**, and it is lost when the Pod is replaced even though container restarts within the same Pod normally preserve files. Use bounded lab files, measure `df`/`du` alongside memory/cgroup/Pod events, leave headroom, and choose disk-backed `emptyDir` or a PVC when appropriate. This is how you maintain desired state, performance, and safe Kubernetes operations.
