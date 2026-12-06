# EmptyDir for Ephemeral Shared Data and the Impact of Pod Deletion

## Learning Objectives

In Kubernetes, an application may need space to extract files, generate intermediate data, hold a cache, or pass output from an **init container** to the application container. If these files only matter during the **lifecycle of a single Pod**, an `emptyDir` volume is a common choice: Kubernetes creates an initially empty directory on the node for the Pod, then lets containers in the **same Pod** mount it and read/write files there.

There is a critical boundary to remember: **`emptyDir` is not persistent storage**. When a container fails and restarts **inside the same Pod**, data is usually not lost; when a Pod is deleted, evicted, or replaced, the storage area tied to that Pod **is not preserved**. Neither a Deployment with multiple replicas nor a StatefulSet with stable Pod names turns `emptyDir` into a PVC.

This lesson belongs to the **Ephemeral Volumes** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. It connects Pod lifecycles, Deployments, StatefulSets, the scheduler, volumes, monitoring, local ephemeral storage, RBAC, and operations around **desired state, safe updates, and resilience**.

After completing this lesson, you will be able to:

1. Explain when `emptyDir` is created, who owns the data, and when the data is lost.
2. Distinguish **container restart**, **Pod deletion**, **Pod replacement**, **node eviction**, and **node failure** for `emptyDir` data.
3. Share files between init containers, app containers, and sidecars via `spec.volumes` and `volumeMounts`.
4. Compare default `emptyDir` with `medium: Memory` (tmpfs), `sizeLimit`, `ephemeral-storage` requests/limits, and memory accounting.
5. Determine when data requires a PVC, object storage, ConfigMap, Secret, projected volume, or other ephemeral volume types.
6. Diagnose `FailedMount`, `Evicted`, `DiskPressure`, `OOMKilled`, `ENOSPC`, file permission errors, and data lost after a rollout.
7. Practice safely in a dedicated namespace: write a shared file, verify a container restart does not delete the file, then **delete and recreate the lab Pod** to observe the temporary file disappear.

## 1. What Is `emptyDir`?

`emptyDir` is a **kubelet-managed ephemeral volume** declared directly in `Pod.spec.volumes`. You do not need to create a PersistentVolume (PV) or PersistentVolumeClaim (PVC) separately.

A minimal example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-example
  namespace: ephemeral-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /scratch/state.txt; sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir: {}
~~~

When the Pod is assigned to a node, the kubelet prepares the `scratch` volume **initially empty** and mounts it into the container at `/scratch`. The path inside the container is a **mount path**, not an arbitrary user-chosen path on the node.

`emptyDir: {}` means using the default options for this volume; it does not mean "no volume." You can declare `medium` or `sizeLimit` when needed.

### 1.1. Three Milestones to Separate

| Milestone | Volume state | Meaning |
|---|---|---|
| **Pod not yet scheduled** | No active `emptyDir` directory on a node for that Pod yet | The YAML/API object existing does not mean data has been created on disk. |
| **Pod assigned to node and running** | Kubelet creates, mounts, and manages data for the **specific Pod** | Containers mounting the same volume read/write the same data. |
| **Pod removed from node** | `emptyDir` data is deleted as part of the Pod lifecycle | There is no reattach operation to a new Pod like with a PVC. |

Identity here is the **specific Pod instance**, not merely the `metadata.name` string. A new Pod can reuse the **same name**, yet have a different UID and a new, initially empty `emptyDir`.

### 1.2. File-Sharing Diagram Inside a Pod

~~~mermaid
flowchart TB
    Pod["Pod UID: abc...<br/>scheduled on Node A"]
    Init["Init container<br/>/prepare-data"]
    App["App container<br/>/app/data"]
    Side["Sidecar<br/>/shared"]
    Vol[("emptyDir: scratch<br/>belongs to Pod lifecycle on Node A")]
    Pod --> Init
    Pod --> App
    Pod --> Side
    Init -->|"writes file"| Vol
    Vol -->|"reads / writes"| App
    Vol -->|"reads / writes"| Side
~~~

A single `emptyDir` can be mounted at **different paths** in containers of the same Pod, yet all those paths point to the **same set of files**. There is no "one copy per container" mechanism when you mount the same volume name.

### 1.3. Appropriate Use Cases

- **Scratch space:** temporary files for image processing, sorting data, format conversion, or generating intermediate artifacts.
- **Init-to-app handoff:** init container downloads/generates configuration files or public content; the app container reads them after init completes.
- **Sharing between app and sidecar:** app produces temporary files, sidecar reads them for analysis or serving content.
- **Rebuildable cache:** download/extraction caches, temporary metadata, acceleration data with cache-miss handling.
- **Temporary checkpoints across container restarts** while the same Pod remains alive, provided the system tolerates losing the checkpoint if the Pod is replaced.

**Not suitable** for database data directories, uncommitted queues, user uploads that must be retained long-term, critical transaction logs, or the sole copy of user data.

## 2. Real-World Lifecycle: When Does Data Remain, and When Is It Lost?

### 2.1. Container Restart in the **Same Pod**: Data Remains

Suppose two containers share the `scratch` volume. The app container fails and is restarted by the kubelet. If the **Pod has not been removed from the node** and the volume remains mounted, files already written to `emptyDir` **continue to exist** for the container after restart.

~~~mermaid
sequenceDiagram
    participant Pod as Pod UID=AAA on Node A
    participant K as Kubelet
    participant App as App container
    participant V as emptyDir scratch
    K->>V: Create empty volume
    K->>App: Start container
    App->>V: Write /scratch/checkpoint.txt
    App--xK: Crash / abnormal exit
    Note over Pod,V: Pod still exists on Node A
    K->>App: Restart container in same Pod
    App->>V: Read checkpoint.txt
    V-->>App: File still exists
~~~

This is why `emptyDir` is useful for temporary shared data that needs to survive **container restarts**. Even so:

- The kubelet does not guarantee checkpoint data was **flushed/synced** by the application in time before the crash.
- A partially written file may be inconsistent; the application must use atomic writes, checksums, or an appropriate checkpoint protocol.
- `emptyDir` does not provide transactions, rollback, replication, or cross-Pod consistency.
- Standard init containers **do not re-run just because an app container restarts**; data created during init remains in the volume.

### 2.2. Pod Deleted and Deployment Creates a New Pod: Data Is Lost

Suppose a Deployment manages a Pod with an `emptyDir` volume. You delete the Pod to troubleshoot an error:

~~~bash
# Conceptual example, only try on a lab Pod you own.
kubectl -n ephemeral-lab delete pod TEN_POD_LAB
~~~

The Deployment controller may create a **replacement Pod** to meet the desired replica count, but the new Pod has a **new UID** and a **new, initially empty** `emptyDir`. Kubernetes does not copy files from the old Pod to the new Pod just because the Deployment selector matches.

~~~mermaid
flowchart LR
    D["Deployment<br/>replicas=1"]
    P1["Old Pod UID=AAA<br/>Node A"]
    V1[("Old emptyDir<br/>cache.txt")]
    X["Old Pod deleted"]
    P2["New Pod UID=BBB<br/>Node B or Node A"]
    V2[("New emptyDir<br/>initially empty")]
    D --> P1 --> V1
    P1 --> X
    D --> P2 --> V2
    X -.->|"data not transferred"| V2
~~~

**Key point:** even if the new Pod happens to be scheduled **back onto Node A**, it still has no right to "reclaim" the old Pod's `emptyDir`. Do not rely on Pod name, labels, owner ReplicaSet, or `nodeName` to assume data continuity.

### 2.3. Rollouts, Evictions, Drains, and Node Failures

| Scenario | Is the Pod/volume still the same entity? | Outcome to expect |
|---|---|---|
| Process in container crashes, container restarts in same Pod | **Yes**, if the Pod is not removed from the node | `emptyDir` usually keeps files; the app must validate data. |
| Container is OOMKilled, kubelet restarts container in that Pod | **Yes**, if it does not lead to Pod deletion/eviction | Files in disk-backed `emptyDir` may remain; memory-backed still faces memory pressure and limits. |
| Pod deleted via `kubectl delete pod` | **No**, old Pod entity is gone | Volume is cleaned up when Pod is removed from node; new Pod does not receive old contents. |
| Deployment rolling update replaces Pod | **New Pod has new UID** | Temporary data does not follow rollout; every replica has its own volume. |
| Pod is `Evicted` due to `DiskPressure`/`MemoryPressure` | Old Pod removed from node | Volume contents are not durable data and are not migrated. |
| Node drain removes Pod and controller creates another Pod | New Pod on another node or old node | New `emptyDir` does not contain data from the drained Pod. |
| Node permanently lost or filesystem corrupted | No reliable volume environment remains | No recovery guarantee for `emptyDir`; assume data may be lost. |
| Node reboot/kubelet restart, Pod may recover on same node | Depends on Pod state, node, medium, and recovery mechanics | **Do not design relying on files surviving reboot**; especially `medium: Memory` is not durable. |
| StatefulSet recreates Pod with same name `db-0` | New Pod, new UID | New `emptyDir` is still empty; StatefulSet name stability **does not make ephemeral volumes persistent**. |
| A sidecar container restarts | Pod retains same UID | Other containers can continue using shared files while volume exists. |

**Do not confuse "survives container restart" with "survives Pod restart."** Kubernetes has no "restart whole Pod" operation in the sense of reusing all temporary volumes of the old Pod; many tools that "restart a Pod" actually **delete the Pod so the controller creates a new Pod**.

### 2.4. Deleting Files vs. Deleting the Pod

The application or another container in the same Pod **can delete or overwrite files** in `emptyDir` at any time if filesystem permissions allow. `emptyDir` does not prevent accidental deletion, store versions, or distinguish "writer's files" from "reader's files."

If multiple containers write to the same file, use an appropriate synchronization protocol:

- Write to a temporary file and atomically rename on the same filesystem when publishing a complete artifact.
- Prevent readers from reading partially written files.
- Set file/directory permissions and `readOnly: true` for read-only consumers.
- Design cache/checkpoint cleanup by TTL or capacity rather than assuming the directory clears on container restart.

## 3. Using `emptyDir` to Share Files Between Containers

### 3.1. The Volume Belongs to the Pod, the Mount Belongs to the Container

A proper sharing configuration has two parts:

1. `spec.volumes[].name` declares **one** `emptyDir` volume in the Pod.
2. Each container's `volumeMounts[].name` references that exact volume name and specifies the path inside the container.

~~~yaml
spec:
  volumes:
    - name: shared-work
      emptyDir: {}
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /out/seed.txt"]
      volumeMounts:
        - name: shared-work
          mountPath: /out
  containers:
    - name: reader
      image: busybox:1.36
      command: ["sh", "-c", "cat /app/data/seed.txt; sleep 3600"]
      volumeMounts:
        - name: shared-work
          mountPath: /app/data
          readOnly: true
~~~

The init container writes `/out/seed.txt`, and the `reader` container reads the same file at `/app/data/seed.txt`. **Matching volume names** create the data link; matching `mountPath` values are not required.

`readOnly: true` on `reader`'s mount only restricts writes **through that mount**; a writer or another container permitted to write to the volume can still update or delete files. Do not infer that the volume has become immutable.

### 3.2. Init Container Populates Content and Application Serves It

A classic use case: an init container generates static files before the app starts:

~~~mermaid
flowchart LR
    Init["init: generate-content<br/>runs to completion"]
    V[("emptyDir content")]
    App["app: webserver<br/>reads content only"]
    Init -->|"writes index.html"| V -->|"mounts readOnly"| App
~~~

**Good:** data can be safely regenerated and each Pod replica gets its own content.

**Bad:** using an init container to download an unrecoverable artifact and thinking `emptyDir` preserves the original when the Pod is replaced. When a workload scales to multiple replicas, each Pod has its **own** `emptyDir`, not a Deployment-wide shared volume.

### 3.3. Sidecar Reading Shared Files

For example, the app writes transformation step results, and a sidecar detects completed files and uploads them to object storage. The design should include:

- Distinct temporary and completed filenames to avoid reading incomplete data.
- An **acknowledgement/idempotency** mechanism to avoid duplicate uploads after restarts.
- Monitoring for queue depth and remaining `emptyDir` capacity.
- Pod termination handling: if an un-uploaded file is deleted with the Pod, data is lost.
- Not attempting to hold files "at all costs" on the node; data requiring long-term retention must be moved to a durable system before the Pod is removed.

This is a **scratch/buffer** pattern, not a durable message queue. If data loss is unacceptable, use a queue/PVC/object store with appropriate durability guarantees.

### 3.4. Permissions, User ID, and Group ID

Even on the same volume, containers can run with different UIDs/GIDs. If an init container creates a `0600` file owned by UID A, a container running as UID B may hit `Permission denied`.

One approach:

~~~yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  volumes:
    - name: shared-work
      emptyDir:
        sizeLimit: 128Mi
~~~

Pod-level `runAsUser`/`runAsGroup` standardizes identity for containers that do not override it; `fsGroup` can help adjust volume group access per Kubernetes/volume mechanics. Always verify actual permissions on your image, runtime, and filesystem.

If two containers require different trust levels, do not rely on "they are in the same Pod so it must be safe": containers in the same Pod can see jointly mounted data. Only mount necessary files/containers, set `readOnly` for consumers, and avoid placing unnecessary secrets into the volume.

### 3.5. Volumes Do Not Cross Services or Other Pods

Pods `worker-a` and `worker-b` can both declare:

~~~yaml
volumes:
  - name: cache
    emptyDir: {}
~~~

Yet they own **two distinct `emptyDir` volumes**. You cannot create a Service selector so multiple Pods share a local folder; a Service handles **network connectivity**, not file sharing. If multiple Pods need shared read/write access:

- Use persistent storage with appropriate access modes and semantics, such as a PVC supporting RWX when required.
- Or use object storage, a database, or a queue suited to the application.
- Do not default to `hostPath` as a sharing workaround; `hostPath` introduces security risks and node dependency.

## 4. Choosing Storage Medium: Node Filesystem vs. `medium: Memory`

### 4.1. Default `emptyDir: {}` Uses Node Backing Storage

When `medium` is omitted, Kubernetes uses the backing storage configured on the node for `emptyDir`. Typically this is a filesystem tied to kubelet/node local ephemeral storage; underlying hardware may be disk, SSD, or another storage infrastructure depending on the environment.

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 256Mi
~~~

**Do not** assume SSD speeds or durability from the `emptyDir` field. If the node filesystem fills up, writes to the volume can fail even before the declared `sizeLimit` is reached; the system also holds logs, image layers, and other Pods.

### 4.2. `medium: Memory` Is tmpfs

~~~yaml
volumes:
  - name: scratch-memory
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

On Linux nodes and Kubernetes-supported setups, `medium: Memory` mounts **tmpfs** (a RAM-backed filesystem). It is useful for small intermediate data needing fast access, with trade-offs:

- **RAM is a finite resource**, and files in tmpfs continue occupying memory until properly deleted/reclaimed or the volume is unmounted.
- Tmpfs data is charged to the **memory usage/cgroup** of the writing container, rather than counted as disk-like local `ephemeral-storage`.
- A container can be OOMKilled due to tmpfs writes combined with heap, stack, and working set.
- `sizeLimit` caps tmpfs capacity, yet **does not replace container memory requests/limits** and does not make data persistent.
- Memory-backed volumes do not protect against data loss on Pod deletion/node loss; a node reboot can wipe the data.

For example, a container has a `128Mi` memory limit and application memory requires `100Mi`; writing another `50Mi` file into a memory-backed `emptyDir` can trigger memory pressure/OOM before hitting `sizeLimit: 64Mi`. Numbers are illustrative, as overhead and memory accounting also apply.

### 4.3. Comparison Table of the Two Media

| Criterion | `emptyDir: {}` / default | `emptyDir.medium: Memory` |
|---|---|---|
| Storage location | Node backing filesystem, typically disk/SSD | tmpfs/RAM-backed |
| Data across container restart in same Pod | Usually preserved | Usually preserved while Pod/volume exist |
| Data across Pod replacement | **No** | **No** |
| Primary accounting | Local `ephemeral-storage` when measurable by kubelet on supported layouts | **Memory**, not counted as disk `ephemeral-storage` |
| Specific limits | `emptyDir.sizeLimit`, combined with node filesystem and eviction policy | `emptyDir.sizeLimit` and memory cgroup/limits |
| Risk when over capacity | ENOSPC, disk pressure, Pod eviction | tmpfs ENOSPC, memory pressure, OOM |
| Suitable for | Temporary files, caches larger than RAM, extraction, build artifacts | Small scratch, very fast data, well-bounded size |
| Replaces PVC? | **No** | **No** |

**Warning:** performance and quota behavior vary by node OS, filesystem, CNI/runtime, and kubelet resource measurement. Do not treat a kind/minikube lab result as a production SLA.

### 4.4. Rules to Avoid Misusing `sizeLimit`

`sizeLimit` describes the **desired maximum size for a single volume** under `emptyDir` mechanics; do not confuse it with:

- `resources.requests.ephemeral-storage`: local ephemeral storage usage for the **scheduler** to plan capacity.
- `resources.limits.ephemeral-storage`: local ephemeral storage usage limit evaluated across writable layers, logs, and disk-backed `emptyDir` per kubelet mechanics.
- `resources.limits.memory`: container memory limit, which also relates to files in tmpfs.
- PVC `resources.requests.storage`: persistent volume claim capacity, **which does not exist** on `emptyDir`.

For disk-backed `emptyDir`, `sizeLimit` is not an isolated filesystem partition guaranteeing immunity from other workloads. Monitoring and eviction enforcement also depend on node layout and whether the kubelet can measure local ephemeral storage.

## 5. Requests, Limits, Quotas, and Node-Pressure Eviction

### 5.1. Local Ephemeral Storage Includes More Than `emptyDir`

On a node, Kubernetes manages multiple forms of non-durable data:

1. Disk-backed `emptyDir` volumes.
2. Container **writable layers** (e.g., files written directly outside volumes).
3. Container logs stored on the node by the kubelet/runtime.
4. Container images and related infrastructure data, which may reside on separate filesystems depending on node layout.

The scheduler and kubelet play different roles:

- The scheduler primarily uses **`requests.ephemeral-storage`** alongside CPU/memory and other constraints to place Pods on nodes.
- The kubelet can measure container/Pod local ephemeral storage on **supported filesystem layouts** and enforce limits/eviction signals.
- A node can hit **`DiskPressure`** even if no single Pod exceeded its own limit, because free space is also consumed by the OS, image cache, logs, and other workloads.
- If a node uses a layout where the kubelet **cannot properly measure local ephemeral storage**, limits may not be enforced as expected.

### 5.2. Example Pod with Disk `emptyDir` and Resource Budget

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-budget-demo
  namespace: ephemeral-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo ready; sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /work
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
          ephemeral-storage: 100Mi
        limits:
          cpu: 250m
          memory: 128Mi
          ephemeral-storage: 300Mi
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 200Mi
~~~

**Meaning:** an ephemeral volume has `sizeLimit: 200Mi`, while the scheduler sees `100Mi` as the container's local ephemeral storage demand and the kubelet has a `300Mi` limit for this resource. Total Pod usage is evaluated per requests/limits semantics across running containers/Pods; it is not a clause "guaranteeing 200Mi of dedicated disk."

Possible scenarios:

- The app writes 100Mi to `/work`, while logs and writable layer add 220Mi: total disk-related usage can exceed the local ephemeral storage limit even though the volume itself has not reached 200Mi.
- The node is nearly full due to images/logs from other workloads: `/work` can report `No space left on device` before consuming all of `sizeLimit`.
- Kubelet detects the Pod exceeded its limit and marks it for eviction: the Pod is removed, and the temporary volume loses its data.
- Kubelet cannot accurately account for filesystems under a special layout: enforcement may differ from expectations; consult documentation and real node metrics.

### 5.3. Do Not Confuse Disk-Backed `emptyDir` with tmpfs When Budgeting

| Condition | Budgeting consequence |
|---|---|
| `emptyDir: {}` on node filesystem | Needs appropriate `ephemeral-storage` requests/limits, `sizeLimit`, and node disk monitoring. |
| `emptyDir.medium: Memory` | Tmpfs files count toward **memory usage**, needing memory requests/limits; do not simply increase `ephemeral-storage` hoping to constrain RAM. |
| Pod has multiple containers writing to the volume | Total volume usage grows even when files are created by another container; resource accounting tracks at Pod/container scope. |
| Pod evicted due to local disk | `emptyDir` is lost with the Pod; even `restartPolicy: Always` cannot preserve the old volume once the Pod is removed. |
| Pod OOMed due to tmpfs | Process/container can be killed; if the Pod remains, the mount may remain, yet the system is under memory pressure and partially written files are not guaranteed consistent. |

**Do not leave memory-backed `emptyDir` unbounded** for caches that grow with request volume. Without memory limits and `sizeLimit`, files in tmpfs can consume large amounts of node RAM and cause OOM/DoS for other workloads.

### 5.4. `ResourceQuota` and `LimitRange`

A namespace can have a `ResourceQuota` for local ephemeral storage. Quota policies for `ephemeral-storage` may require containers to declare appropriate resource limits; do not assume quotas work effectively if workloads omit required limits.

Read-only commands:

~~~bash
kubectl -n ephemeral-lab get resourcequota
kubectl -n ephemeral-lab get limitrange
kubectl -n ephemeral-lab describe resourcequota
kubectl -n ephemeral-lab describe limitrange
~~~

`LimitRange` can set default/min/max requests/limits as configured, though not every cluster has the same policies or admission rules for `emptyDir.sizeLimit`. Some organizations use ValidatingAdmissionPolicy/Gatekeeper/Kyverno to mandate volume limits; this is a **configured governance component/mechanism**, not default behavior in every namespace.

**Do not delete quotas or LimitRanges just to make a lab run.** If a namespace restricts Pods lacking storage requests/limits, add compliant values in your manifest or use an authorized test namespace.

### 5.5. Node Pressure Types to Distinguish

| Symptom | Context | Proper interpretation |
|---|---|---|
| Node condition `DiskPressure=True` | Node filesystem lacks space per eviction thresholds | Could be images/logs/writable layers/emptyDir; not solely the Pod currently being debugged. |
| Pod reason `Evicted` mentioning ephemeral-storage | Kubelet removed Pod due to pressure or limit exceedance | A new Pod will get a new `emptyDir`; old data is not preserved. |
| Container `OOMKilled` | Memory usage/limit or kernel OOM killer | With tmpfs, files contribute to memory; not a regular disk storage error. |
| Container log `No space left on device` | Filesystem/volume has no space left for writes | Could be tmpfs `sizeLimit` or disk/node filesystem; check mount type. |
| Pod `Pending`, `FailedScheduling` due to `Insufficient ephemeral-storage` | Scheduler sees requests exceed node capacity | Does not mean `emptyDir` was created and filled; Pod has not been placed yet. |
| `CrashLoopBackOff` after app fails to write file | App repeatedly exits due to permissions/ENOSPC | Check `lastState`, logs, and Pod Events; do not assume the volume disappeared. |

### 5.6. QoS Class Does Not Guarantee Volume Durability

A `Guaranteed` Pod by CPU/memory requests/limits can still be **evicted due to DiskPressure**, deleted during a rollout, or lost with a node. QoS/PriorityClass/PDB can influence certain operational decisions, yet **they do not change the lifecycle of `emptyDir`**.

For example, a Guaranteed Pod holding database data on `emptyDir` does not gain **durability** simply because CPU/memory requests equal limits or it has high priority.

## 6. Security and Safe Management of Shared Files

### 6.1. `emptyDir` Is Not a Secret

`emptyDir` is merely a file storage area; Kubernetes attaches no "sensitive data" semantics and does not turn those files into Secrets. If you write tokens or passwords into a disk-backed `emptyDir`:

- Data can appear on the node filesystem and in platform backup/forensics/node diagnostics tools depending on the platform.
- Any container with the volume mount and matching filesystem permissions can read it.
- Privileged node/kubelet access can widen visibility into the data.
- Pod/volume deletion **is not a guarantee of cryptographic secure erase**, so do not rely on it for secret revocation.

When secrets are required, prefer Kubernetes Secrets, projected volumes, or an organization-approved secret manager/workload identity mechanism. If an application must create sensitive intermediate files, minimize data, restrict permissions and retention, and evaluate `medium: Memory` alongside node/memory security requirements. **Tmpfs is also not encrypted by default nor immune to reads via high-privilege attack paths.**

### 6.2. Per-Container Mount Control

~~~yaml
volumeMounts:
  - name: shared-output
    mountPath: /srv/output
    readOnly: true
~~~

For containers that only need to read output, set `readOnly: true` to reduce the risk of accidental modification or deletion through that mount. However, a writer allowed to write to the **same volume** can still modify data. Add further controls:

- Run containers under unprivileged UID/GID when supported by the image.
- Apply appropriate `fsGroup`/file modes and verify on a real cluster.
- Enable `readOnlyRootFilesystem` if compatible with the app, provisioning separate `emptyDir` mounts only for paths requiring writes.
- Avoid mounting the same `emptyDir` into every container solely for convenience.
- Do not attach `hostPath`, privileged containers, or the node filesystem to "fix permissions" before understanding the root cause.

### 6.3. A Shared Filesystem Does Not Replace Synchronization Mechanisms

Two containers reading/writing files concurrently still face risks:

- Reader reads an **unfinished file** and gets partial contents.
- Two writers overwrite each other or delete a file currently being processed.
- After a crash, a file exists yet is **corrupted** or contains partial data.
- A container holds an open old file descriptor while the writer replaces the file via rename.
- Cache is lost on Pod replacement while the application treats it as source-of-truth data.

For intermediate file pipelines, design:

~~~text
writer writes /shared/task-42.tmp
writer fsyncs or verifies per application requirements
writer renames -> /shared/task-42.ready
reader only picks up .ready files
reader processes idempotently then confirms upload/commit to durable storage
cleanup removes processed temporary artifacts
~~~

This is an **application-level protocol example**, not a transactional capability provided by `emptyDir` itself. Where consistency is critical, verify filesystem semantics and real process failures.

### 6.4. Separating Logging and Caching Responsibilities

Avoid writing application logs continuously to `emptyDir` without rotation/cleanup, as logs can fill up the volume/node. For most containerized applications, write logs to stdout/stderr for collection per operational procedures while configuring runtime limits and retention.

Caches in `emptyDir` should:

- Have capacity caps and eviction policies at the **application layer**.
- Be rebuildable on cache misses after Pod replacement.
- Never contain unique, unrecoverable data.
- Not break readiness/startup when the cache is cold.
- Emit metrics for capacity, growth rate, and write errors.

### 6.5. Relationship to Pod Termination and Graceful Shutdown

When a Pod is requested to terminate, the kubelet performs shutdown according to configuration and node availability. Applications can use a `preStop` hook or handle SIGTERM to finish work.

**Do not rely solely on hooks when data must be preserved**:

- A dead or isolated node may prevent the Pod from running hooks.
- A Pod can be forcibly killed once the termination grace period expires.
- Un-uploaded/uncommitted data can still be lost when `emptyDir` is cleaned up.
- To guarantee "no lost work," only acknowledge a request as successful **after** state has been durably saved in an appropriate system.

Graceful shutdown reduces risk; it does not turn `emptyDir` into a persistent volume.

## 7. Choosing a Volume Type by Data Lifecycle

### 7.1. Quick Comparison of Options

| Type | Data persists for | When to choose | Warning |
|---|---|---|---|
| **`emptyDir`** | Lifecycle of **one Pod on a node** | Scratch, rebuildable cache, handoff between containers | Deleting/replacing Pod loses temporary data. |
| **`emptyDir.medium: Memory`** | Pod lifecycle, backed by tmpfs | Small temporary files needing speed, with RAM budget | Counts toward memory; can cause OOM, not durable. |
| **PVC/PV** | PersistentVolume lifecycle and reclaim policy, not tied to Pod UID | Data directories, user files, recoverable checkpoints | Depends on StorageClass/CSI, access modes, topology, reclaim policy, and backups. |
| **ConfigMap volume** | Configuration contents from ConfigMap API | Non-sensitive config, read-only configuration files | Do not let apps write into ConfigMap mounts; do not store passwords. |
| **Secret/projected volume** | Contents from Kubernetes API/token projection | Credentials, service account tokens, CA bundles | Requires RBAC, encryption, refresh, and mount access control; not a writable workspace. |
| **Generic ephemeral volume** (`ephemeral.volumeClaimTemplate`) | Auto-created PVC per Pod, lifecycle tied to Pod | Scratch requiring CSI/PVC semantics like size, topology | May use durable storage backend yet PVC is still deleted with Pod; do not use for persistent database storage. |
| **CSI ephemeral volume** (if supported by CSI driver) | Per Pod and driver | Short-lived data provided by CSI with driver-specific features | Not supported by default on every cluster; check driver security/lifecycle. |
| **`hostPath`** | A specific path on the node, outside the Pod | Only for approved node-level platform tasks | Node-dependent, privilege risks, non-portable data; does not replace PVC. |

### 7.2. When Do You Need a PVC Instead of `emptyDir`?

Choose a PVC or durable data storage system when:

- Uploaded files must survive rollouts.
- A database or queue must recover across Pod restarts/replacements/node failures.
- Batch job checkpoints must resume after Pod eviction or the Job controller creating a new Pod.
- Multiple replicas/Pods need shared read/write access under supported access semantics.
- There are RPO/RTO, backup, restore, or data audit requirements.

**A PVC does not automatically guarantee backup/replication:** a persistent volume can still lose data on PV deletion, storage failure, or wrong reclaim policy. For stateful workloads, clarify StorageClass, topology, access mode, snapshots/backups, and recovery plans.

### 7.3. Choosing from a "Can It Be Regenerated?" Perspective

A simple decision tree:

~~~mermaid
flowchart TD
    A["Application needs to write files"]
    B{"Is losing files on Pod replacement<br/>acceptable?"}
    C["PVC / object store / database<br/>per required durability"]
    D{"Do multiple Pods need to share<br/>the same data?"}
    E["Shared storage/service<br/>with proper access semantics"]
    F{"Small data, needs tmpfs,<br/>and memory budget sufficient?"}
    G["emptyDir medium: Memory<br/>sizeLimit + memory limits"]
    H["Default emptyDir<br/>sizeLimit + ephemeral-storage budget"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"Yes"| E
    D -->|"No"| F
    F -->|"Yes"| G
    F -->|"No"| H
~~~

Do not choose a volume based on names like `data`, `cache`, or `workspace`. The decisive question is: **If the Pod were replaced right now, could the data in this volume be lost while the application still remains business-correct?**

### 7.4. `subPath` Does Not Make `emptyDir` Persistent

Kubernetes allows mounting a subdirectory of a volume using `subPath`. Example:

~~~yaml
volumeMounts:
  - name: workspace
    mountPath: /app/cache
    subPath: cache
~~~

This merely selects a **subdirectory within the same volume**; it does not alter lifecycle. When the Pod is deleted, an `emptyDir` `subPath` is not preserved for a new Pod either. When using `subPath`, verify directory/ownership setup and understand update-behavior differences for other volume types such as ConfigMap/Secret.

Do not assume two Pods both using `subPath: cache` point to the same node directory.

### 7.5. With StatefulSets, Maintain Proper Storage Boundaries

StatefulSet provides stable identity and normally uses `volumeClaimTemplates` for data that must survive Pod recreation. If you declare `emptyDir` instead of a PVC for the data directory:

~~~text
StatefulSet db
  Pod db-0 UID=AAA -> emptyDir A (deleted when Pod is gone)
  Pod db-0 UID=BBB -> emptyDir B (new, empty)
~~~

Having the same name `db-0` **does not** change the outcome. Separate temporary cache (`emptyDir`) from real database data (`PVC` or appropriate storage); also design replication/backup, readiness, quorum, and failover.

### 7.6. With Jobs/CronJobs, Temporary Checkpoints Do Not Survive a New Retry Pod

The Job controller can create a **different Pod** when the old Pod fails, is evicted by a node, or retry policy triggers. `emptyDir` files in the old Pod are not transferred to the retry Pod. If checkpoints must resume long computations across node loss, store checkpoints on an approved PVC/object storage or other durable storage system.

`emptyDir` remains useful for temporary steps **within a single Pod execution**, such as downloading source files, transforming, compressing, then uploading completed results and confirming success. Design idempotency so retries do not corrupt data.

## 8. Safe Practice: Sharing Files, Restarting a Container, Deleting and Recreating the Pod

### 8.1. Scope and Precautions Before Operating

**Objective:** observe the difference between a **container restart inside the same Pod** and **Pod deletion/recreation** using unimportant dummy files.

The experiment includes:

1. Init container creates `seed.txt` in `emptyDir`.
2. Container `writer` writes a `marker.txt` file into the same volume.
3. Container `reader` mounts that volume at a **different, read-only path** and sees the file.
4. Only on **a lab Pod you own**, intentionally terminate PID 1 of `writer` so the kubelet restarts the container, then verify `marker.txt` **still exists**.
5. Delete **that exact lab Pod**, recreate it from the same YAML, observe a new UID and that `marker.txt` **is gone**; `seed.txt` reappears because the init container ran for the new Pod.

**Prerequisites:** a test cluster (kind/minikube or authorized lab namespace), valid kubeconfig, and permission to create namespaces/Pods. This exercise needs no PVC, no `hostPath`, no elevated privileges, and **uses no real data**.

**Warning:** killing containers or deleting Pods in this lesson applies strictly to lab resources. **Never run similar commands against production, stateful, or someone else's Pods**. If your organization forbids intentionally restarting containers, skip the restart step; you can still complete the read-only parts and theoretical explanations.

### Step 1 — Verify Context, Permissions, and Namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Only if the context is a lab cluster and you are authorized:

~~~bash
kubectl create namespace ephemeral-lab
kubectl auth can-i create pods -n ephemeral-lab
kubectl -n ephemeral-lab get resourcequota,limitrange
~~~

If you are not permitted to create namespaces, use your assigned lab namespace and **update the namespace name in all manifests/commands**; do not use system or production namespaces. Check quotas/LimitRanges before applying because they may mandate specific requests/limits.

### Step 2 — Write a Pod Manifest Sharing `emptyDir`

Save as `scratch-demo.yaml` on your lab workstation:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-demo
  namespace: ephemeral-lab
  labels:
    app: emptydir-lab
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: prepare
      image: busybox:1.36
      command:
        - sh
        - -c
        - "printf 'seed-from-init\\n' > /shared/seed.txt"
      volumeMounts:
        - name: shared-data
          mountPath: /shared
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 10Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 100Mi
  containers:
    - name: writer
      image: busybox:1.36
      command:
        - sh
        - -c
        - "echo 'writer started'; sleep 3600"
      volumeMounts:
        - name: shared-data
          mountPath: /work
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
          ephemeral-storage: 20Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 100Mi
    - name: reader
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          test -s /input/seed.txt
          echo "init file visible in reader"
          sleep 3600
      volumeMounts:
        - name: shared-data
          mountPath: /input
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
          ephemeral-storage: 10Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 100Mi
  volumes:
    - name: shared-data
      emptyDir:
        sizeLimit: 128Mi
~~~

Configuration explanation:

- `shared-data` is **one** Pod `emptyDir` volume, not three volumes.
- Init container `prepare` writes to `/shared`; `writer` sees the same file under `/work`; `reader` sees it under `/input`.
- `reader` has `readOnly: true`; only `writer` and `prepare` need write access.
- `runAsUser: 10001`/`fsGroup: 10001` demonstrates sharing with an unprivileged user; depending on policies/runtime, verify actual permissions.
- `seccompProfile` and dropping capabilities reduce privileges; they **do not** make files confidential.
- `sizeLimit: 128Mi` caps the temporary volume per `emptyDir` mechanics; `ephemeral-storage` requests/limits control a different node resource from memory.
- `restartPolicy: Always` allows the kubelet to restart `writer` when its process exits; this is a **standalone lab Pod**, not automatically replaced by a Deployment until we delete it.
- The two `sleep 3600` commands just keep containers alive for observation; after an hour, the containers may exit and restart per policy.

**Do not run if the test cluster lacks sufficient quota/resources.** If the image registry is unreachable or Pod Security Admission rejects it, keep the guardrails intact; use an authorized lab environment instead of removing security policies on a shared cluster.

### Step 3 — Server-Side Dry-Run and Create the Pod

~~~bash
kubectl apply --dry-run=server -f scratch-demo.yaml
kubectl apply -f scratch-demo.yaml
kubectl -n ephemeral-lab get pod scratch-demo -o wide
kubectl -n ephemeral-lab wait --for=condition=Ready \
  pod/scratch-demo --timeout=120s
kubectl -n ephemeral-lab describe pod scratch-demo
~~~

`dry-run=server` only checks schema/admission; it **does not create volume files** on a node. If the Pod stays Pending/ContainerCreating, inspect Events, quotas, scheduling, image pulls, and mount permissions before trying `exec`.

Confirm the init container completed, `writer`/`reader` are Running, and the volume type is `EmptyDir`.

### Step 4 — Verify the Init File and Write a Dummy Marker

~~~bash
# File created by init container, readable by reader
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  cat /input/seed.txt

# Write dummy content to the volume from writer
kubectl -n ephemeral-lab exec scratch-demo -c writer -- \
  sh -c 'printf "demo-marker\\n" > /work/marker.txt'

# Reader sees the file at a DIFFERENT path, same volume
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  cat /input/marker.txt
~~~

Expected output from the two `cat` commands:

~~~text
seed-from-init
demo-marker
~~~

If `Permission denied`, check `securityContext`, volume ownership/file mode, and admission; do not make the entire Pod privileged. If `No such file or directory`, check volume name/mountPath, init container status, and whether the Pod is Ready.

Record the Pod UID before the restart step:

~~~bash
kubectl -n ephemeral-lab get pod scratch-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

### Step 5 — Only on the Lab Pod: Intentionally Restart **One Container**

This step is **optional** and must be executed only after confirming the right lab context/Pod. Terminate PID 1 inside `writer` so the kubelet restarts the container under `restartPolicy: Always`:

~~~bash
# LAB ONLY: May return an error/connection closed because the process was just killed.
kubectl -n ephemeral-lab exec scratch-demo -c writer -- \
  sh -c 'kill -KILL 1'
~~~

The command may cause `kubectl exec` to report an error because the container received a termination signal; **that is expected behavior for this test**. Do not repeat the command multiple times causing prolonged `CrashLoopBackOff`.

Observe once `writer` comes back up:

~~~bash
kubectl -n ephemeral-lab get pod scratch-demo -o wide
kubectl -n ephemeral-lab describe pod scratch-demo
kubectl -n ephemeral-lab get pod scratch-demo \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}={.restartCount}{"\n"}{end}'
~~~

In `describe` and `containerStatuses`, `writer` typically shows an incremented `restartCount`; `lastState` may record termination by signal. Once the container is Running, read the marker again from `reader`:

~~~bash
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  cat /input/marker.txt

kubectl -n ephemeral-lab get pod scratch-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

**Expected:** the marker still contains `demo-marker` and the Pod UID **is unchanged**. Container `writer` restarted, **not a newly created Pod**. If the restart is still in backoff, wait for Running status in the lab cluster before verifying results; do not treat a premature failed `exec` as proof `emptyDir` lost the file.

### Step 6 — Delete the **Lab Pod**, Recreate from the Same Manifest

**Before deleting:** verify context and ownership of Pod `scratch-demo`, confirming it is a **standalone** Pod you created in the lab namespace containing only dummy values.

~~~bash
kubectl config current-context
kubectl -n ephemeral-lab get pod scratch-demo -o wide
~~~

Only once confirmed:

~~~bash
kubectl -n ephemeral-lab delete pod scratch-demo --wait=true
kubectl apply -f scratch-demo.yaml
kubectl -n ephemeral-lab wait --for=condition=Ready \
  pod/scratch-demo --timeout=120s
~~~

Verify:

~~~bash
# The new Pod has a different UID, even though metadata.name is identical
kubectl -n ephemeral-lab get pod scratch-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'

# The old Pod's marker file is GONE in the new emptyDir
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  sh -c 'test ! -e /input/marker.txt && echo "PASS: old marker absent"'

# The seed file reappears because the init container ran in the new Pod
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  cat /input/seed.txt
~~~

Expected:

~~~text
PASS: old marker absent
seed-from-init
~~~

**Mandatory observation:** compare the UID before and after. Seeing `seed.txt` in the new Pod **does not** mean the old file was kept; the init container regenerated the same content. The marker you created **outside the manifest/init** is the proof that the old volume was not reused.

### Step 7 — Observe Capacity and Filesystem Type

Inside container `writer`:

~~~bash
kubectl -n ephemeral-lab exec scratch-demo -c writer -- \
  df -h /work

kubectl -n ephemeral-lab exec scratch-demo -c writer -- \
  du -sh /work
~~~

These commands show available/used filesystem space as reported by tools inside the image. They **do not replace full kubelet metrics** for `ephemeral-storage`, logs, image layers, or overall node pressure. Do not create huge files to intentionally trigger disk pressure on a shared cluster.

If you want to explore `medium: Memory` yourself, modify the manifest **on a new test Pod** (do not edit a running Pod's volume), use a small `sizeLimit` and matching memory requests/limits as in Section 4; do not run commands that fill tmpfs to OOM.

### Step 8 — Cleanup

~~~bash
kubectl config current-context
kubectl -n ephemeral-lab get pods
~~~

Only if namespace `ephemeral-lab` was created solely by you for this lesson and holds no other workloads/data:

~~~bash
kubectl delete namespace ephemeral-lab
~~~

Deleting the namespace deletes the resources inside it; the Pod's `emptyDir` area is also cleaned up when the Pod is removed from the node. This lab has no PVC, so there is no persistent data to retain. If using an assigned namespace **with shared resources**, delete **only your lab Pod** as authorized, not the whole namespace.

### 8.2. Lab Results Log Table

| Operation | Pod UID | `seed.txt` | `marker.txt` | Conclusion |
|---|---|---|---|---|
| After creating the initial Pod | UID A | Present (created by init) | Not yet present | Volume started empty, then init wrote the file. |
| After `writer` writes marker | UID A | Present | Present | Two containers share the volume. |
| After restarting **`writer` container** | UID A | Present | Present | Container restart does not destroy `emptyDir`. |
| After deleting/recreating the Pod | UID B | Present (recreated by init) | **Absent** | New Pod gets a new volume; old temporary data is lost. |

These are expected design results when the test Pod is successfully created and run; real cluster facts are verified by observation and UID, not inferred from Pod name.

## 9. Runbook for Diagnosing Common Errors

### 9.1. Flow to Determine Whether the Fault Is in Scheduling, Mounting, or the App

~~~mermaid
flowchart TD
    A["Pod / file has an issue"]
    B{"Has the Pod been assigned to a node?"}
    C["Check Pending / FailedScheduling<br/>requests, node, quota"]
    D{"Did the volume mount succeed?"}
    E["Check FailedMount Events<br/>kubelet, disk, permissions"]
    F{"Did the Pod UID change?"}
    G["Old emptyDir data was lost<br/>per designed lifecycle"]
    H{"Does the node have DiskPressure<br/>or memory pressure?"}
    I["Distinguish disk eviction,<br/>ENOSPC, and tmpfs OOM"]
    J["Check paths, file permissions,<br/>app cleanup, and partially written data"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"Yes"| G
    F -->|"No"| H
    H -->|"Yes"| I
    H -->|"No"| J
~~~

Move from **Pod object/status** to **node condition**, and only then to files/application. Do not immediately change `sizeLimit`, mount `hostPath`, or elevate container privileges before knowing whether the Pod was replaced or only a container restarted.

### 9.2. Safe Observation Commands

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp

# When authorized to inspect nodes:
kubectl get nodes
kubectl describe node TEN_NODE
~~~

Replace placeholders with real objects per your permissions. `-o yaml` can expose sensitive configuration in some applications, so do not paste raw output into public tickets/logs. Do not elevate RBAC to inspect nodes or run privileged debug Pods if the environment forbids it.

Key clues:

- `metadata.uid`: is it a new Pod or still the same Pod?
- `spec.nodeName`: is it scheduled yet, and on which node?
- `status.phase`, `status.reason`, `status.message`: `Pending`, `Failed`/`Evicted`, or another status?
- `status.containerStatuses[*].restartCount` and `lastState.terminated.reason`: did a container just restart or OOM?
- `spec.volumes[].emptyDir`: actual `medium` and `sizeLimit` after admission.
- `spec.containers[].volumeMounts`: right name, right path, `readOnly`, `subPath`?
- Node conditions: `DiskPressure`/`MemoryPressure`.
- Events: `FailedMount`, `FailedScheduling`, ephemeral-storage eviction, or kubelet errors.

### 9.3. Error and Remediation Table

| Symptom | Possible cause | Appropriate remediation step |
|---|---|---|
| Pod `Pending` and `Insufficient ephemeral-storage` | Requests exceed capacity calculated by scheduler | Inspect `requests.ephemeral-storage`, node allocatable/quotas, capacity; do not drop requests just to "get past the scheduler." |
| Pod stuck `ContainerCreating`, `FailedMount` | Kubelet/node volume setup failure, filesystem permissions, resource pressure | `describe pod`, Events, and node health; do not touch `/var/lib/kubelet` manually without authorization. |
| App writes fail with `No space left on device` | `emptyDir.sizeLimit`/tmpfs full, node disk full, or inode exhaustion | `df -h`, `du -sh`, possibly `df -i` if tools support it; check medium, cleanup, and capacity. |
| Pod reason `Evicted` | Kubelet handling pressure or exceeded local ephemeral-storage limit | Read message, node conditions, disk usage/logs; new Pod loses old `emptyDir`. |
| `OOMKilled` while writing to memory-backed `emptyDir` | tmpfs plus application memory exceeded budget | Check memory limits/usage, `sizeLimit`, cache data, and node RAM. |
| Files vanish after `kubectl rollout restart` | Controller created a new Pod with a new UID | Expected behavior; move durable data to PVC/object store or rebuild cache. |
| Files vanish after container restart while Pod UID unchanged | App script deleted folder, unflushed files, wrong mount path, init/cleanup logic | Compare file ownership, `mountPath`, logs, and app changes; do not assume Kubernetes deleted `emptyDir`. |
| File exists but reader cannot open it | UID/GID/mode, `readOnly`, folder missing execute/traverse permission | Check user ID, `fsGroup`, `ls -l`, `mountPath`, container policies. |
| Writer and reader see different data | Mounted two differently named volumes, different Pods, wrong `subPath`, or mount shadowed image files | Compare `spec.volumes`/`volumeMounts`, namespace, and Pod UID. |
| Pod crashes when mount overwrites app path | `mountPath` shadowed existing image contents | Change mount path appropriately or copy needed files via init; do not blindly overwrite code directories. |
| Rapidly growing container logs cause `DiskPressure` | Logs/writable layer share node ephemeral storage | Review log rotation/retention, stdout/stderr, and appropriate limits. |
| `kubectl top` does not show `emptyDir` usage | Metrics Server mainly focuses on CPU/memory | Use proper metrics/kubelet/observability, `df`/`du`/Events; do not assume storage is 0. |
| New Pod with same name lacks checkpoint | New UID and new `emptyDir` | Design durable checkpoints if work must resume across Pod replacement. |

### 9.4. Distinguishing `OOMKilled` from `Evicted`

These are two distinct event categories:

**Container `OOMKilled`**

~~~text
status.containerStatuses:
  lastState.terminated.reason: OOMKilled
  restartCount: incremented
Pod may remain Running as the container restarts
~~~

A memory-backed `emptyDir` can contribute to memory pressure. If the kubelet keeps the **same Pod** on the node, volume data may survive, though the process was just killed and files may be incomplete. If the node runs critically low on memory and the kubelet **evicts the Pod**, the data lifecycle is different.

**Node-pressure eviction**

~~~text
status.phase: Failed
status.reason: Evicted
message: ... DiskPressure / ephemeral storage / MemoryPressure ...
Pod is removed and the controller may create another Pod
~~~

In that case, the evicted Pod's `emptyDir` data is not preserved. Read **Events and the actual reason** to identify the cause rather than guessing just because the container stopped running.

### 9.5. Finding Files Consuming Space That the Application Forgot

In a lab/application Pod authorized for debugging, you can use:

~~~bash
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  df -h /DUONG_DAN_MOUNT

kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  du -sh /DUONG_DAN_MOUNT

kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  ls -la /DUONG_DAN_MOUNT
~~~

These commands **do not** catch every case, such as unlinked files still held open by a file descriptor, inode exhaustion, filesystems outside kubelet management, or container image/log usage. Node-level diagnostics require administrator-approved tools and permissions.

**Do not run mass-deletion commands** like `rm -rf /DUONG_DAN_MOUNT/*` on a live serving workload before verifying file ownership, state machine, and data loss risk.

### 9.6. Do Not Directly Edit Kubelet Directories on the Node

The kubelet manages mount and cleanup lifecycles. Manually deleting directories under the kubelet root on a running node can:

- Break mounts/volumes of other Pods.
- Leave inconsistent mounts/descriptors.
- Disrupt the runtime, image cache, logs, or network sandboxes.
- Make root-cause investigation harder.

If a node's disk fills up, follow the platform operator's node-maintenance runbook: inspect kubelet/container runtime, evaluate images/logs/Pod usage, clean up via supported mechanisms, and address capacity. Do not use "delete the Pod's `emptyDir` folder" as a casual fix.

## 10. Designing Applications So Losing `emptyDir` Does Not Become a Data Incident

### 10.1. Safe Pattern: Rebuildable Cache

~~~mermaid
flowchart LR
    R["Client request"]
    Cache[("emptyDir cache<br/>temporary copy only")]
    Origin[("Durable source<br/>database/object storage")]
    R -->|"cache lookup"| Cache
    Cache -->|"cache miss"| Origin
    Origin -->|"repopulate"| Cache
~~~

Design requirements:

1. Cache misses still produce correct responses, albeit with higher latency.
2. Cache data has a TTL and eviction procedure when full.
3. New Pods start with an empty cache without operator intervention.
4. Readiness/startup can wait for necessary warm-up, without requiring a 100% hot cache.
5. Cache exposes metrics for hit ratio, byte usage, cleanup errors, and disk/node pressure.

**Never use a cache as the sole source** just because "containers don't usually restart the Pod." When a node autoscaler scales down, Pods can be moved/replaced, wiping the cache.

### 10.2. Safe Pattern: Temporary Pipeline and Durable Outputs

~~~text
Input source (durable) -> emptyDir scratch -> transform -> durable result
                            |                    |
                            |                    +-> commit/ack once upload finishes
                            +-> can be lost if Pod is deleted
~~~

Decision points:

- If a Pod is evicted before writing the durable result, the job can **retry** from the durable input.
- If the output was committed yet the Pod was killed before reporting Job succeeded, a retry may re-run: require idempotency or an appropriate processing lock.
- If a checkpoint is worth more than restarting from scratch, save checkpoints periodically to a durable system, **not only in `emptyDir`**.
- Do not report HTTP success or ack a message before critical data is committed in a store with the required durability.

### 10.3. Safe Pattern: Sidecar Serving Files Generated by Init

The init container generates temporary assets from non-sensitive sources, the app reads read-only, and a sidecar can publish new versions via a safe file-publishing workflow. On Pod rollout:

- The init container runs again, creating a fresh copy of the content.
- The app container mounts the new `emptyDir`, needing no old Pod data.
- Ready only turns True once assets are sufficient to serve, avoiding 404s during init/warm-up.
- Each replica has its own copy; if version consistency is needed, use immutable image/artifact digests or versioned configuration/asset sources.

### 10.4. Anti-Pattern: Database Writing to `emptyDir`

~~~yaml
# ANTI-PATTERN — illustrates what NOT to do for a production database
spec:
  containers:
    - name: database
      image: postgres:16
      volumeMounts:
        - name: db-data
          mountPath: /var/lib/postgresql/data
  volumes:
    - name: db-data
      emptyDir: {}
~~~

Deleting or rescheduling a Pod means the database data **is not retained**. Adding `restartPolicy: Always`, `readinessProbe`, or a high PriorityClass **does not save the data** when the Pod is replaced.

For production databases, choose an appropriate storage/replication/backup architecture (typically PVCs and an operator/StatefulSet), along with PV retention/deletion policies, failover, quorum, and restore testing. Only run a database with `emptyDir` in tests that **accept complete data loss** and are explicitly marked disposable.

### 10.5. Anti-Pattern: Assuming All Pods in a Deployment Share Files

Suppose two replicas exist:

~~~text
Deployment report-worker replicas=2
  Pod A: /work/report.csv belongs to emptyDir A
  Pod B: /work/report.csv belongs to emptyDir B
~~~

A client load-balanced by a Service to Pod B **will not** see a file created by Pod A, even though the container path is `/work/report.csv` in both. The issue is not the Service selector or DNS: the data lives in **two separate temporary volumes**. Use shared storage/object storage or change inter-replica communication design if the business workflow requires it.

### 10.6. Anti-Pattern: Mounting `emptyDir` Over an Existing Directory in the Image

If an image contains code at `/app` and you mount an empty `emptyDir` at `/app`:

~~~yaml
volumeMounts:
  - name: scratch
    mountPath: /app
~~~

Existing contents in the image at `/app` can be **obscured by the filesystem mount** inside the container. The app may report "file not found" or fail to start. Avoid mounting over code/config paths; use a dedicated path like `/var/cache/app` or `/work`, or copy required seed files via an init container if truly justified.

### 10.7. Anti-Pattern: Treating `sizeLimit` as a Performance Guarantee

`emptyDir.sizeLimit: 1Gi` does not mean:

- The node has reserved 1Gi of free disk for the Pod.
- The volume meets an IOPS/throughput/latency SLA.
- The Pod is shielded from `DiskPressure` caused by other nodes/Pods.
- Files are guaranteed to persist after node drain or Pod deletion.

For applications requiring steady I/O, measure the node filesystem, storage backend, and behavior under contention. If durability or dedicated storage SLAs are needed, evaluate a suitable PVC/StorageClass.

## 11. Checklist for Real-World Adoption

### Before Choosing a Volume

- [ ] Can this data be **completely lost** when the Pod is deleted or recreated?
- [ ] If not, have you selected a durable PVC/object store/database/queue?
- [ ] Do multiple Pods need to share the data? `emptyDir` only shares **within the same Pod**.
- [ ] Is the init/app/sidecar lifecycle clear: who writes, who reads, who deletes files?
- [ ] Can the data be regenerated after a cache miss or Pod reschedule?
- [ ] Are there RPO/RTO, backup, replica consistency, or audit requirements demanding different storage?

### When Configuring

- [ ] `spec.volumes[].emptyDir` and `volumeMounts[].name` match, and `mountPath` does not obscure critical image contents.
- [ ] Chosen default node filesystem vs. `medium: Memory` based on capacity/latency/cost.
- [ ] Appropriate `sizeLimit` set; not treated as a hard node reservation.
- [ ] For disk-backed volumes, `ephemeral-storage` requests/limits declared when required by policy/platform.
- [ ] For tmpfs, volume capacity factored into the **memory budget** and OOM risk evaluated.
- [ ] CPU/memory `resources.requests/limits` set for init/app containers per requirements.
- [ ] UID/GID/`fsGroup` and `readOnly` mounts used to reduce access permission risks.
- [ ] No real Secrets/passwords placed in the volume without evaluating security and lifecycle.
- [ ] No `hostPath`/privileged used merely to make file sharing easier.

### When Operating

- [ ] Metrics/alerts in place for disk/node `DiskPressure`, memory pressure, Pod eviction/OOM, and ENOSPC errors.
- [ ] Bounded cache/temp file cleanup mechanisms exist so logs/unbounded artifacts do not fill the node.
- [ ] Runbook exists distinguishing **container restart** from **Pod replacement** via UID.
- [ ] Rollouts, scale-out, scale-down, drains, and node losses tested in an appropriate staging/test environment.
- [ ] `emptyDir` contents never used as the sole source of data for an acknowledged successful request.
- [ ] Best-effort cleanup/termination logic exists, without relying on SIGTERM/`preStop` as a durability guarantee.
- [ ] Defined how data is regenerated or fetched on Job retries or new StatefulSet Pods.
- [ ] During incident response, never manually delete data under the kubelet root on a node.

## 12. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| "`emptyDir` is deleted every time a container restarts." | The volume is tied to the **Pod**, not a single container startup; it usually persists across container restarts in the same Pod. |
| "A new Pod with the same name reuses the old `emptyDir`." | A new Pod UID gets a new, initially empty volume. |
| "Deployment rollouts preserve the old cache because the selector is the same." | Updating the Pod template creates new Pods; `emptyDir` is not migrated. |
| "StatefulSet has stable ordinals, so `emptyDir` is persistent." | Pod name identity differs from volume lifecycle; a PVC is required for durable data. |
| "Two Pods declaring `name: cache` see the same folder." | The name is scoped per Pod spec; each Pod has its own volume. |
| "Using a Service lets replicas share `emptyDir` files." | Services handle networking, not filesystem sharing. |
| "`medium: Memory` does not affect memory limits." | tmpfs counts toward memory usage and can cause OOM. |
| "`ephemeral-storage` limits protect tmpfs." | tmpfs counts toward memory, not like disk-backed local ephemeral storage. |
| "`sizeLimit` guarantees enough free disk and IOPS." | No hard reservation or performance SLA; the node filesystem can fill up sooner. |
| "Guaranteed Pods or high priority will not lose `emptyDir`." | QoS/priority does not alter the volume's lifecycle. |
| "`Evicted` Pods only restart the container, so files survive." | Eviction removes the Pod from the node; temporary volumes are not preserved. |
| "Just adding a `preStop` hook ensures files finish uploading." | Node failure or forced termination can skip or cut short graceful shutdown. |
| "Mounting `readOnly` for reader means writer cannot alter data." | `readOnly` applies only to the reader's mount; the writer can still update/delete. |
| "`hostPath` is a good way to make temporary data persistent." | `hostPath` is node-dependent and carries security risks; it is not portable durable storage. |
| "Deleting a Pod securely erases any secret written to the volume." | Lifecycle cleanup is not cryptographic secure erase or a guarantee against leftover copies. |
| "`kubectl top` shows no disk, so `emptyDir` uses no disk." | Metrics Server focuses on CPU/memory; proper local storage telemetry is required. |

## 13. Self-Check Questions

1. When in a Pod's lifecycle is `emptyDir` created? Is it created immediately when the API server saves the Pod manifest?
2. Why can a container that crashes and restarts inside the same Pod usually still read files in `emptyDir`?
3. After a Pod is deleted and a Deployment creates a new Pod with the same labels, where does the old `emptyDir` data go?
4. If a StatefulSet recreates `db-0` with the same name, why is the previous Pod's `emptyDir` not kept?
5. Contrast an `emptyDir` volume mounted at `/out` in an init container and `/app/data` in an app container. Do both paths point to the same data?
6. Why do two Pod replicas using the same `emptyDir.name` not share files?
7. When should you choose `medium: Memory` instead of `emptyDir: {}`? What memory risks arise?
8. A container has a 128Mi memory limit, its heap needs 100Mi, and it writes another 50Mi to tmpfs. What can happen despite `sizeLimit: 64Mi`?
9. How does `emptyDir.sizeLimit` differ from `resources.requests.ephemeral-storage` and `resources.limits.ephemeral-storage`?
10. Why can a node report `DiskPressure` when an `emptyDir` has not yet reached `sizeLimit`?
11. Why does a Pod being `Evicted` differ from a container being `OOMKilled` regarding preserving the volume in the same Pod?
12. If two containers mount the same volume but the reader gets `Permission denied`, how would you inspect UID/GID/`fsGroup` and mounts?
13. A writer is writing a file while a reader reads concurrently—what risk occurs? How can completed files be published more safely?
14. If an application uses `emptyDir` as a cache, what properties are needed so a new Pod starting with an empty cache still behaves business-correctly?
15. Why is using `emptyDir` for a database data directory an anti-pattern even with replicas and `restartPolicy: Always`?
16. Does `readOnly: true` on the reader's mount guarantee the writer cannot modify files in the same volume?
17. Why can mounting an empty `emptyDir` over a path containing code/config in the image prevent the application from starting?
18. A Pod gets a new UID yet `seed.txt` still appears because of the init container. Why must you use a separate marker to verify the lifecycle?
19. For a long-running Job, checkpoints must survive node eviction. Where should checkpoints be saved instead of only `emptyDir`?
20. Which procedure is safer when `df` shows a full disk: manually deleting kubelet folders on the node, or investigating node pressure and cleaning up via a runbook?

## 14. Official References to Cross-Check with Your Cluster Version

Official Kubernetes documentation explains volume lifecycles and resource management in greater detail:

1. [Kubernetes — Volumes: `emptyDir`](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir): creation/deletion timing, sharing across containers, `medium`, and `sizeLimit`.
2. [Kubernetes — Local ephemeral storage](https://kubernetes.io/docs/concepts/storage/ephemeral-storage/): scheduler, disk accounting, logs/writable layers, quotas, measurement, and eviction.
3. [Kubernetes — Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): memory-backed `emptyDir`, memory limits, requests/limits, and OOM.
4. [Kubernetes — Ephemeral Volumes](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/): `emptyDir`, CSI ephemeral, and generic ephemeral volumes.
5. [Kubernetes — Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/): kubelet eviction signals, Pod eviction, and node pressure.
6. [Kubernetes — Configure a Pod to use a volume for storage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-volume-storage/): configuration and volume mount examples.

Details regarding storage filesystem layout, container runtime, cgroups, swap, quotas, and `sizeLimit` enforcement can vary by **Kubernetes version, node OS, and cluster configuration**. Cross-check your running version's documentation and verify with real metrics/events; examples in this lesson are strictly for **authorized labs**, not an automated production cleanup runbook.

**Key takeaway:** `emptyDir` is an **ephemeral data space belonging to a single Pod on a single node**. It is suitable for sharing files between init/app/sidecar containers or serving as rebuildable scratch/cache; data typically survives **container restarts within the same Pod** but **does not follow a new Pod** after deletion, eviction, rescheduling, or rollout. Choose `sizeLimit`, requests/limits, and medium to match the actual resource; keep critical data in a **PVC/object storage/database** with appropriate durability. When debugging, always check **Pod UID, mount paths, node pressure, memory/disk accounting, and Events** before concluding a volume was lost.
