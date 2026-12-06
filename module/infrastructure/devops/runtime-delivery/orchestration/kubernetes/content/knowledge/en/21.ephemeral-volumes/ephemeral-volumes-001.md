# Data Lifecycle in Container Writable Layers and Pod Volumes

A Java application running in a Kubernetes Pod writes temporary files to `/tmp/report.json`, writes logs to `/app/logs/service.log`, and writes a cache to `/cache/index.db`. When the process fails, the kubelet restarts the container. The application sees a fresh filesystem: `/tmp/report.json` may have disappeared. However, if `/cache` is an `emptyDir` volume mounted into the Pod, the cache contents can survive **a container restart within the same Pod**. When the Pod is deleted and the controller creates a **replacement Pod**, `emptyDir` starts from scratch again.

These three scenarios are easy to confuse because they all happen "inside the Pod," yet they belong to **different lifecycles**:

- **Container writable layer:** the writable filesystem layer of **a single container instance**, sitting on top of immutable image layers under the common copy-on-write model. You should not expect this data to survive container recreation.
- **`emptyDir` volume:** an ephemeral storage area created **for a specific Pod**. Containers in the Pod can mount the same volume to share files. It typically survives container crashes/restarts **while the Pod remains the same Pod**, but the data is gone when the Pod is deleted or evicted.
- **Persistent storage across replacement Pods:** requires designing a PVC/PV, external database, object storage, or an equivalent durable mechanism; an ephemeral volume does not provide this property on its own.

This lesson belongs to the **Ephemeral Volumes** chapter of the Kubernetes orchestration module: spanning Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. The focus is on understanding the **boundaries of a container instance, a Pod, and a storage backend** to deploy, update, monitor, troubleshoot workloads according to desired state, and operate safely.

After completing this lesson, you will be able to:

- Distinguish **read-only image layers**, the **container writable layer**, and volumes mounted into a container.
- Accurately explain what data remains or is lost after a **process crash, container restart, Pod deletion/replacement, eviction, and node failure**.
- Use `emptyDir` as a workspace/cache/buffer or for file handoff between init containers, app containers, and sidecars.
- Compare `emptyDir: {}` backed by node local storage with `emptyDir.medium: Memory` backed by tmpfs.
- Understand the `ephemeral-storage` resource, `emptyDir.sizeLimit`, container memory limits, `DiskPressure`, eviction, and OOM.
- Distinguish Pod ephemeral volumes from ConfigMap/Secret/projected, CSI ephemeral, generic ephemeral volumes, and persistent PVCs.
- Run a safe lab proving that **a file in the container writable layer is lost after a restart while a file in `emptyDir` remains**, then proving that `emptyDir` is fresh when the Pod is deleted and recreated.
- Determine the appropriate storage location for logs, caches, intermediate files, sessions, databases, and critical application data.

## 1. Three Data Layers Seen from a Container

When running a container, paths inside the container are typically provided by the **image filesystem** and **volume mounts**. The exact same absolute path can carry different storage semantics depending on whether a volume is mounted there.

~~~mermaid
flowchart TD
    I["Container image:<br/>read-only image layers"] --> W["Container root filesystem:<br/>instance-specific writable layer"]
    W --> F1["/tmp/report.json<br/>no volume mount"]
    W --> M["Mount point /work"]
    M --> V["Pod emptyDir<br/>shared workspace/cache"]
    P["Pod UID, node, and volume spec"] --> V
    C2["Second container in the same Pod"] -->|"mounts same volume"| V
    X["PVC / external store"] -.->|"when durability is needed"| M
~~~

In the diagram:

- `/tmp/report.json` resides in the **container writable layer** if no volume mount covers that path.
- `/work/output.json` resides in the **volume** if the Pod declares `volumeMount.mountPath: /work`.
- Another container mounting the **same volume name** can read/write shared data (depending on filesystem permissions and the `readOnly` option).
- A PVC is an example of another volume source; not every mounted volume is an `emptyDir`.

**A mount obscures image contents at the same path.** If the image already contains `/app/data/default.json` and you mount an `emptyDir` at `/app/data`, the image content at that location is not automatically copied to `emptyDir` and may no longer be visible at the mount point. The application needs an appropriate data-seeding flow, such as an init container copying from an unobscured path into the volume.

### 1.1. The Decisive Question: Which Storage Source Does That Path Actually Belong To?

For example, the app writes:

~~~java
// Illustrative application code, not run directly in the lab
Files.writeString(Path.of("/work/result.txt"), "job complete");
~~~

If the Pod does not mount a volume at `/work`, the file is created in the container's root filesystem if write permissions allow. If the Pod mounts an `emptyDir` at `/work`, the file belongs to the **Pod's volume**. If the Pod mounts a PVC there, storage lifecycle depends on the PVC/PV and backend. **Looking solely at the file-write statement is not enough to conclude whether data will survive a restart.**

### 1.2. Persistence Scope Table

| Storage location | Who uses the data? | When the container is recreated in the same Pod | When the Pod is deleted/replaced | Suitable for data that must be kept long-term? |
| --- | --- | --- | --- | --- |
| Container writable layer, no mount | Corresponding container instance | **Not guaranteed**, changes are usually lost | Lost with the old instance | **No** |
| `emptyDir` on node | Containers in the same Pod with a mount | **Usually preserved** while still the same Pod | **Cleaned up**, new Pod gets a new volume | **No** |
| `emptyDir.medium: Memory` | Containers in the same Pod with a mount | Preserved in the same Pod while memory/node remain healthy | **Cleaned up**; definitely cannot be expected across reboot/node failure | **No** |
| ConfigMap/Secret/projected mount | Containers with a mount, usually read-only | API source remains; mount is recreated/updated per volume type mechanics | Pod mount is cleaned up, but ConfigMap/Secret may still exist | **Not for writable app data** |
| Generic ephemeral volume | Pod using a PVC created from a template | Can survive container restarts in the same Pod | PVC is designed to be deleted with owner Pod; backend depends on reclaim policy | **Not for an independently long-lived PVC** |
| Standard PVC/PV | Pods permitted to attach the volume, per access modes | Usually can be reattached | PVC can persist across Pod replacements under separate management | **Potentially**, if backend and backups meet requirements |
| External database/object storage | Multiple instances per system design | Not tightly coupled to container | Not tightly coupled to Pod | **Potentially**, per durability/replication/backup |

"Usually preserved" in the table describes **normal lifecycle semantics**, not a promise that data will survive node failure, disk loss, deletion operations, or disasters. Even a PVC requires data protection and backups at the backend layer.

## 2. Container Writable Layer: How Does an Instance Write over an Image?

A container image is distributed as filesystem layers that are normally **read-only**. The container runtime creates a dedicated writable layer so processes can create, modify, or delete files **outside of volume mounts**. On Linux, many environments use OverlayFS or a similar snapshotter mechanism; specific implementations can vary by runtime, OS, and node.

~~~text
Image layers (read-only)
  /usr/bin/java
  /app/app.jar
  /etc/app/default.properties
           +
Container writable layer (instance-specific)
  /tmp/report.json
  /app/logs/local.log
  /etc/app/runtime.properties (if modifiable by the app)
           =
Root filesystem seen by the process
~~~

If the image contains `/etc/app/default.properties` and the application modifies that file at runtime, the filesystem can use **copy-on-write** to store the modified copy in the instance's writable layer. **The base image is not modified**, and other Pods or containers created from the same image do not automatically see this instance's changes.

### 2.1. The Writable Layer Belongs to the Container, Not a Pod-Wide Shared Directory

A Pod has an `app` container and a `sidecar` container. Each container instance has its own root filesystem and writable layer:

~~~text
Pod payment-worker
  container app:
    /tmp/app-only.txt        ← app's writable layer
  container sidecar:
    /tmp/app-only.txt        ← does not automatically see app's file

  emptyDir shared-data:
    app mount:     /work
    sidecar mount: /shared
    → /work/result.json and /shared/result.json point to the same data
~~~

Containers in a Pod **can share a network namespace**, but **they do not thereby share a writable root filesystem**. File sharing requires declaring a volume mount or using another exchange mechanism.

### 2.2. What Is Lost When a Container Is Recreated?

When a container's main process stops and `restartPolicy` allows it, the kubelet can start a **new container instance** inside the **same Pod object**. Previous changes in the old instance's writable layer **are not preserved as state for the new instance**.

For example:

~~~text
Container run #1:
  creates /tmp/runtime-token.txt
  creates /work/job-state.txt  (/work mounts emptyDir)
  process exits 42

Kubelet restarts container in the same Pod:
  /tmp/runtime-token.txt  → no longer present from the old instance
  /work/job-state.txt     → still present in the Pod's emptyDir
~~~

This behavior is why applications must not put **recoverable state** in `/tmp` on the root filesystem and expect a kubelet restart to preserve the file.

### 2.3. `restartPolicy` Controls Whether to Restart, Not Durability

| `restartPolicy` | When the process exits | Key takeaway about the writable layer |
| --- | --- | --- |
| `Always` | Kubelet can restart the container while the Pod is still managed | The new container does not inherit the previous instance's writable layer |
| `OnFailure` | Container can be restarted when it exits with failure | Does not make files inside the container durable |
| `Never` | Container is not automatically restarted in that Pod | Files remain tied to the instance/lifecycle, not durable storage |

Controllers such as Deployment, Job, or StatefulSet can **create replacement Pods** according to their own rules; that is a different event from a container restart and has a much larger impact on `emptyDir`.

### 2.4. `readOnlyRootFilesystem` Blocks Writes to the Root Layer, Not Writable Volumes

Kubernetes can configure:

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
~~~

This option makes the container's root filesystem **read-only**, while writable volume mounts can still serve as designated workspaces:

~~~yaml
volumeMounts:
  - name: workspace
    mountPath: /work
volumes:
  - name: workspace
    emptyDir: {}
~~~

This is a useful security pattern: **prevent the application from writing arbitrarily to the image root**, and only grant the mounts needed for caches/temp files. However, the application might need `/tmp`, `/var/run`, or custom paths; if they are not mounted appropriately, it may fail with `Read-only file system`. You must verify actual requirements and permissions.

## 3. `emptyDir`: A Volume Created for the Pod and Initially Empty

`emptyDir` is an **ephemeral** volume created by Kubernetes when a Pod is assigned to and prepared on a node. It starts empty for a new Pod unless a container (commonly an init container) writes data into it.

Manifest structure:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: cache-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir: {}
~~~

Here:

- `spec.volumes[]` declares the **Pod's volume source**.
- `volumeMounts[].name` connects the container to the volume with the same name.
- `mountPath: /work` is the path visible inside the container.
- `emptyDir: {}` uses an appropriate node storage medium according to kubelet configuration; it **is not a PVC, is not automatically backed up, and has no RPO/RTO**.

### 3.1. Multiple Containers in the Same Pod Can Share the Same Volume

~~~yaml
spec:
  volumes:
    - name: shared
      emptyDir: {}
  containers:
    - name: producer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo ready > /shared/status.txt; sleep 3600"]
      volumeMounts:
        - name: shared
          mountPath: /shared
    - name: consumer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: shared
          mountPath: /data
          readOnly: true
~~~

The consumer can read `/data/status.txt` after the producer creates the file (if file permissions allow). A **read-only** mount allows the consumer to read but not modify the volume through that mount. A shared volume **does not automatically provide file locking, transactions, write ordering, or race protection**. If multiple containers write to the same file, the application needs synchronization, atomic rename, or a proper data protocol.

### 3.2. Init Container as a Data-Initialization Step

A common pattern:

~~~mermaid
flowchart LR
    INIT["Init container: seed/configure"] -->|"writes /seed"| V["Pod emptyDir"]
    V -->|"mounts same volume"| APP["App container: uses data"]
    APP -->|"writes output"| V
    V -->|"mounts readOnly"| SIDE["Sidecar: reads output"]
~~~

The init container exits before regular app containers start, but **the volume still belongs to the Pod**, not to the init container's individual lifespan. Therefore, the app can read data written by the init container. When the Pod is replaced, the new Pod's init container runs again and prepares a **new volume**.

### 3.3. The Same Volume Name in Two Pods Does Not Mean It Is Shared

Two Pods both declare:

~~~yaml
volumes:
  - name: scratch
    emptyDir: {}
~~~

**It is not the same volume.** `emptyDir` is a **per-Pod** storage area, even when two Pods run on the same node, in the same namespace, and use the same volume name. The name only links `volumeMounts` to `volumes` **within the same Pod spec**.

If two replicas of a Deployment need to share durable data, an appropriate storage system or application protocol is required. `emptyDir` does not replicate and does not provide a cross-Pod shared filesystem.

## 4. Exactly When Does Data Remain, and When Is It Lost?

The deciding factors are whether you **still have the same Pod instance/UID**, whether it is still the same container instance, and whether the node/storage remains healthy.

### 4.1. Lifecycle Scenario Table

| Event | Container writable layer | Current Pod's `emptyDir` | What to check |
| --- | --- | --- | --- |
| Process writes file and keeps running | File remains in instance | File remains in Pod | Whether path has a mount; write permissions |
| Container process crashes, kubelet restarts in **same Pod** | **Do not expect file retention** | **Retains contents** per normal Pod volume semantics | Pod UID unchanged, `restartCount` increases |
| Liveness probe triggers container restart | New container, old writable layer does not carry over as new state | Same emptyDir while Pod is unchanged | Logs `--previous`, probe events |
| App container restarts, sidecar keeps running | Old app layer lost; sidecar's own layer unaffected | Shared volume remains | Mount permissions and file synchronization |
| Init container finishes writing | Init layer not shared with app | Files in emptyDir readable by app | Must write to the right mount |
| Deployment RollingUpdate creates new Pod | New container instance | **New emptyDir** for new Pod | New Pod name/UID, Service endpoints change |
| Pod deleted and recreated with **same name** | New writable layer | **New emptyDir**, old Pod's data cleaned up | Different `metadata.uid` |
| Pod evicted due to node pressure | Not guaranteed to be retained | **Cleaned up when Pod is evicted/deleted** | `reason=Evicted`, Events, node pressure |
| Pod scaled to 0 then scaled back up | New container instances | New volumes | Controller replicas, Pod UIDs |
| Node reboots and kubelet returns | Container may be recreated | **Not guaranteed to survive as durable data**; disk and memory differ | Node health, volume medium, Pod lifecycle |
| Complete node/disk loss | No | No | Recovery from external source |

**Do not write "restart Pod" as if it were an atomic operation.** Kubernetes has **restarting a container inside an existing Pod** and **replacing a Pod with a new Pod**. A Pod does not "migrate an intact emptyDir" to another node when the scheduler places it elsewhere; the controller typically creates a replacement Pod and the old Pod's storage is not carried over.

### 4.2. Pod UID Matters More Than Looking at the Pod Name

~~~text
Pod name: worker-0
Pod UID:  1111-...
emptyDir: storage area tied to old Pod UID

Delete Pod → create new Pod also named worker-0
Pod UID:  2222-...
emptyDir: a brand-new storage area
~~~

This is especially important with StatefulSets. A Pod can have a stable name/ordinal identity like `db-0`, but when the Pod object is recreated, `emptyDir` **does not retain data like a StatefulSet PVC does**.

### 4.3. Is a Node Reboot an Exception That Preserves Data?

An `emptyDir` backed by node local disk may still have files on storage after certain kinds of node/kubelet restarts and Pod recovery on the **same node**, but **this should never be treated as a guarantee** for data that must be kept. It depends on whether the Pod is recovered or replaced, whether the node filesystem retains data, and whether the kubelet cleans up the volume.

With `emptyDir.medium: Memory`, data lives in tmpfs/memory and **should never be expected to survive a node reboot**. To ensure durability across node failure or Pod replacement, use persistent storage and appropriate backups.

### 4.4. Eviction Differs from a Normal Container Restart

When a node runs low on memory/disk or experiences pressure conditions, the kubelet may **evict Pods**. Controllers such as Deployment will create a new Pod; the evicted Pod's `emptyDir` is not transferred to the replacement Pod.

Do not confuse them:

~~~text
Container restart: Pod UID stays the same → emptyDir is normally preserved
Pod eviction: Pod lifecycle ends → emptyDir is cleaned up → new Pod gets new volume
~~~

This is why `emptyDir` is suitable for **rebuildable** caches, not as the sole place holding transactions or unexported Job outputs.

## 5. Choosing the Right Storage Location by Data Characteristics

| Data | Recommended storage | Why |
| --- | --- | --- |
| Scratch files for a recomputable computation step | `emptyDir` or a very small writable layer if no sharing is needed | Can be regenerated after Pod replacement |
| Temporary files transferred from init container to app container | `emptyDir` | Containers share the mount |
| Sidecar reading output being written by app | `emptyDir` + synchronization/permissions | Shared volume in the same Pod |
| Cache used purely for acceleration, where cache misses are acceptable | `emptyDir` with quota/capacity plan | Losing cache does not lose business data |
| Temporary upload during HTTP processing | Bounded `emptyDir`, TTL, and cleanup | Data can be lost on Pod replacement; design resume if needed |
| Container runtime logs | stdout/stderr + log collection system | Do not rely on root-layer or emptyDir files as long-term log storage |
| Log files temporarily accessed by a sidecar | `emptyDir`, while shipping logs to centralized system | Do not treat emptyDir as durable log storage |
| Critical login sessions | External session store or designed stateless solution | Session persists across Pod replacement as required |
| Database data/WAL | Persistent PVC/backend storage + replication/backup | `emptyDir` does not guarantee durability |
| Job outputs needed after Job completion/Pod deletion | Object storage, PVC, or external API | Job Pods and emptyDir can be cleaned up |
| Training data or large files reused across Pods | PVC/object storage/distributed cache | `emptyDir` is not replicated across Pods |
| Secrets and configuration | Protected Secret/ConfigMap/projected/secret store | Do not write durable credentials arbitrarily into the writable layer |

### 5.1. Logs Are a Common Source of Confusion

The container runtime and kubelet normally collect **stdout/stderr**, while applications can also write log files themselves. A file `/app/logs/audit.log` in the writable layer **is not durable audit storage**, and `emptyDir` does not solve the problem when the Pod is deleted either.

If logs have retention obligations, you need a log collection/processing pipeline, retention, access control, and delivery verification. `kubectl logs --previous` can help read logs from the previous container in the same Pod while logs are still retained, but it **is not a backup API** and does not guarantee logs exist indefinitely.

### 5.2. Caches Need a Cold-Start Strategy

A cache in `emptyDir` can still survive an app container crash/restart, helping reduce warm-up time. However, during a Deployment rollout or Pod eviction, the cache is lost. Therefore, you need to:

- Bound total capacity.
- Enforce TTL or eviction policies for old files.
- Verify cache checksums/versions.
- Be able to rebuild from the authoritative source.
- Never keep uncommitted results solely in the cache.
- Measure cold-start latency, especially when the autoscaler creates many Pods simultaneously.

**"Cache can be lost" is a design principle**, not merely a technical possibility.

## 6. Disk-Backed vs. Memory-Backed `emptyDir`: Same Pod Lifecycle, Different Resources

A Pod can use the default `emptyDir` or specify `medium: Memory`:

~~~yaml
volumes:
  - name: disk-scratch
    emptyDir:
      sizeLimit: 256Mi
  - name: ram-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 32Mi
~~~

### 6.1. Default `emptyDir`: Node Local Storage

`emptyDir: {}` uses node storage according to kubelet/container runtime configuration, typically local disk/SSD. It works well for relatively large temporary files, but:

- It does not automatically replicate across nodes.
- It can contribute to **DiskPressure**, leading to eviction.
- Speed and durability depend on node storage and filesystem.
- `sizeLimit` is not a disk reservation and does not guarantee that free space is available.
- How the kubelet measures/enforces usage depends on storage accounting configuration and filesystem layout.

### 6.2. `emptyDir.medium: Memory` Is tmpfs

`medium: Memory` creates a **tmpfs** volume (on Linux) backed by memory; data can be fast for small files, but it consumes memory. When a container writes files to tmpfs, that space is charged toward the corresponding container's **memory usage** under node/cgroup accounting. This can lead to OOM or memory eviction even when "application heap" RAM looks low.

~~~text
JVM Container:
  heap:           400Mi
  native memory:  120Mi
  tmpfs writes:   200Mi
  other usage:     50Mi
             ----------------
  memory pressure ≈ 770Mi (illustrative)

memory limit: 700Mi → risk of OOM
~~~

**This calculation is illustrative only**, not the exact way kubelet cgroups account for every component. In Java, remember to account for heap, metaspace, direct buffers, thread stacks, code cache, and tmpfs when setting memory limits.

### 6.3. Quick Comparison

| Criterion | `emptyDir: {}` | `emptyDir.medium: Memory` |
| --- | --- | --- |
| Typical medium | Local disk/storage provided by node | tmpfs/memory |
| Lifecycle | Same as Pod, cleaned up when Pod terminates | Same as Pod, cleaned up when Pod terminates |
| Shared across containers in same Pod | Yes | Yes |
| Primary resource consumed | Local ephemeral-storage / disk pressure | Memory / cgroup pressure |
| Node reboot | Data retention not guaranteed | Data retention should not be expected |
| Can `sizeLimit` be used? | Yes, subject to limits and enforcement | Yes, but must still account for memory limit |
| Suitable for long-term database? | No | No |
| Suitable for small, disposable cache? | Yes | Yes, when memory budget allows |

**Do not use tmpfs to "bypass disk quotas" without evaluating RAM.** Using a memory-backed emptyDir does not make a workload "resource-free"; it shifts the type of pressure, which can lead to OOM/eviction.

## 7. Local Ephemeral Storage Resource Limits

Kubernetes has an `ephemeral-storage` resource used in container requests/limits. Local ephemeral-storage usage can include **container writable layers, local container logs, and disk-backed emptyDir**, depending on the node's accounting mechanism and filesystem layout.

Example Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-budget-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
          ephemeral-storage: 64Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 128Mi
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 64Mi
~~~

This is an **example manifest**, not a stress test. Its purposes:

- `requests.ephemeral-storage` helps the scheduler account for required node storage when appropriate support is available.
- `limits.ephemeral-storage` represents the container's local ephemeral storage limit, which can trigger eviction when monitored usage exceeds it.
- `emptyDir.sizeLimit` caps the **volume's** data size per the kubelet's enforcement mechanism.
- An `emptyDir` limit **does not include** writable layers or logs outside the volume.

### 7.1. `requests` vs. `limits` and `sizeLimit`

| Field | Target | Role |
| --- | --- | --- |
| `resources.requests.ephemeral-storage` | Container; summed per Pod scheduler rules | Schedule onto a node with sufficient ephemeral capacity for requests |
| `resources.limits.ephemeral-storage` | Container; subject to corresponding container/Pod total usage checks | Constrain local ephemeral storage usage |
| `emptyDir.sizeLimit` | A single emptyDir volume | Desired size cap for that specific volume |
| `resources.limits.memory` | Container | Memory cap; tmpfs emptyDir can be charged to memory |
| Node `allocatable.ephemeral-storage` | Node | Available resource for scheduling when properly reported/measured |

**`sizeLimit` does not pre-allocate 64Mi of disk.** If the node is already full, the Pod can hit write errors or eviction before reaching the configured limit.

### 7.2. Total Usage Exceeding Limits Can Cause Eviction

The kubelet monitors local ephemeral-storage usage and can evict a Pod if:

- Usage on a container's writable layer/logs exceeds its corresponding limit.
- Total Pod ephemeral usage (including disk-backed emptyDir per accounting) exceeds the relevant aggregate limit.
- The node experiences storage pressure even if an individual Pod has not exceeded its limit.

**Eviction is a Pod-level event**, unlike a container restarting due to a process crash. After eviction, the old Pod's `emptyDir` data does not move to the replacement Pod.

### 7.3. Accounting Has Practical Limitations

Measurement and enforcement fidelity depend on filesystem configuration, split image/container filesystems, quota tracking, and kubelet version. Deleted files still held open by a process, mounted filesystems, or unmeasured storage can cause dashboards to differ from actual disk writes.

**Do not treat `limits.ephemeral-storage` as an "exact hard disk quota" across all filesystem types.** Combine node filesystem/Pod usage monitoring, log rotation, cleanup, and valid load tests.

### 7.4. Case Study: A Java App Writing Too Many Temp Files

A Java application can generate many files in:

~~~text
java.io.tmpdir  → typically /tmp
multipart upload buffer
report export   → /app/export
batch intermediate files
application file logs
embedded cache / local index
~~~

To orchestrate safely:

1. Identify the paths and how they map to the writable layer or a volume.
2. Move appropriate temp/cache directories to an `emptyDir` with `sizeLimit`.
3. Align `ephemeral-storage` requests/limits with actual workload needs and node capacity.
4. If using a memory-backed volume, include it in the memory budget (not just the Java heap).
5. Configure cleanup and file age limits.
6. Export results that must be kept to a PVC/object storage before marking a Job as succeeded.

Do not solve disk pressure solely by raising limits indefinitely; doing so shifts the risk to the entire node.

## 8. Mounts, Access Permissions, and Data Consistency Between Containers

A volume shared within a Pod **does not automatically disable filesystem permissions**. Integration between an app and a sidecar often hits `Permission denied` due to differing UID/GID, `securityContext`, or `readOnly` mount settings.

### 8.1. `fsGroup` Assists with Group Access Permissions

Example:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  volumes:
    - name: shared
      emptyDir: {}
~~~

`fsGroup` can help the kubelet adjust group ownership/permissions on supported volumes so non-root containers can share them. However, it does not replace Unix file permissions or SELinux, and not all CSI drivers handle it identically. Processes still need to create files with modes and ownership readable by consumers.

### 8.2. `readOnly` Mount vs. `readOnlyRootFilesystem`

~~~yaml
containers:
  - name: reader
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    securityContext:
      readOnlyRootFilesystem: true
    volumeMounts:
      - name: shared
        mountPath: /shared
        readOnly: true
~~~

- `readOnlyRootFilesystem: true` prevents the process from modifying the **container's root filesystem**.
- `volumeMounts[].readOnly: true` prevents the process from writing through **that specific mount**.
- Another container can still mount the **same volume** with write access, if the design allows it.
- If the app needs temp files, create a **separate, narrow** writable mount instead of loosening the entire root filesystem for a single path.

### 8.3. Do Not Use a Volume as a Reliable Queue Between Microservices

Two containers in the same Pod can use `emptyDir` for file exchange using an explicit protocol, for example:

~~~text
writer:
  writes file /shared/task-123.tmp
  flushes/closes and atomically renames to /shared/task-123.ready

reader:
  processes only .ready files
  writes processing marker or confirms completion
~~~

This is only a **technical example**, not a true transactional queue. When the Pod is deleted, both containers lose the workspace; there is no cross-Pod replication, deduplication, quorum, or durability. For critical transactions, choose an appropriate message broker or durable store.

## 9. Volume Types That Share Pod Lifecycle but Differ from Writable `emptyDir`

In the **Ephemeral Volumes** chapter, distinguish the **lifetime of the mount** from the **lifetime of the data source**. A volume mounted into a Pod may be ephemeral from the Pod's perspective, while the underlying data is managed by an API/CSI/PVC under a different lifecycle.

### 9.1. ConfigMap, Secret, DownwardAPI, and Projected Volumes

Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-projection-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: app-config
          mountPath: /etc/app-config
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: sample-app-config
~~~

Here the ConfigMap `sample-app-config` **must exist in the same namespace**, and the volume is used for configuration, **not as a writable scratch area**. ConfigMap/Secret/projected/DownwardAPI volumes have their own update semantics and constraints:

- The ConfigMap/Secret source is an **API object** that can continue to exist even after the Pod is deleted.
- The mount is created by the kubelet for the Pod; in typical usage, configuration data is presented **read-only**.
- Changes to a ConfigMap/Secret can be reflected in the volume **asynchronously**, depending on kubelet sync mechanics and timing.
- If `subPath` is used to mount a single file from a ConfigMap/Secret, source updates **do not propagate into the container the way a normal volume mount does**.
- Secrets contain sensitive data requiring RBAC, encryption at rest, and rotation; do not print Secret contents to prove a volume still holds data.
- A projected volume can combine multiple sources such as Secret, ConfigMap, DownwardAPI, and ServiceAccount token projection, under specific conditions and policies.

**Do not put writable application data into a ConfigMap/Secret volume and expect it to persist new files.** If the app wants to read config and modify a temporary copy, an init container can copy a template into `emptyDir` and write to `emptyDir`.

### 9.2. CSI Ephemeral Volumes

Some CSI drivers support **inline CSI ephemeral volumes**. The Pod declares the driver and volume attributes in the CSI API, and the kubelet works with the driver to provision a volume tied to the Pod lifecycle.

~~~yaml
# Illustrative volumes snippet; example driver DOES NOT EXIST
volumes:
  - name: scratch-csi
    csi:
      driver: ephemeral.example.invalid
      volumeAttributes:
        mode: scratch
~~~

This feature only works when an **appropriate CSI driver is installed and advertises support**. The API accepting the CSI specification does not mean `ephemeral.example.invalid` exists. The driver determines the actual medium, mount permissions, limits, and cleanup; **do not assume "ephemeral" means data has been securely erased from every backend**.

### 9.3. Generic Ephemeral Volumes

A generic ephemeral volume declares a **PVC template directly inside the Pod**; Kubernetes creates a PVC with an owner reference to the Pod so it can use dynamic provisioning/binding just like a regular PVC:

~~~yaml
# Illustrative volumes snippet, requires an appropriate StorageClass
volumes:
  - name: temporary-claim
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes: ["ReadWriteOnce"]
          storageClassName: REPLACE_WITH_EPHEMERAL_STORAGE_CLASS
          resources:
            requests:
              storage: 1Gi
~~~

Characteristics:

- **Pod lifecycle:** the PVC created by a generic ephemeral volume is linked to the Pod and is designed to be deleted when the Pod is deleted.
- **Within the same Pod:** the PVC/volume can survive container restarts like other Pod volumes, provided the volume/backend conditions remain healthy.
- **When the Pod is deleted:** the PVC with an owner reference to the Pod can be garbage-collected; the backing PV is handled per its **reclaim policy** and CSI provisioner. A PV or backend data may still remain if `Retain` is set or cleanup fails.
- **Storage/capacity:** generic ephemeral volumes can use storage provisioning/topology like a PVC and depend on the corresponding StorageClass/CSI/controller.

**Do not treat a generic ephemeral PVC as an independent PVC that outlives Pod deletion.** Conversely, **do not treat PVC deletion as proof that physical data was securely wiped**; check backend retention/reclaim and security policies.

### 9.4. Comparison of Ephemeral Groups

| Type | Data source | When created / tied to whom | Key characteristics to remember |
| --- | --- | --- | --- |
| `emptyDir` | Node local disk or tmpfs | When Pod is prepared on node | Shared between containers, lost when Pod terminates |
| ConfigMap/Secret/projected | API object/token/metadata | Mounted per Pod; source has its own lifecycle | Primarily read-only, not writable app data |
| CSI ephemeral | Provided by CSI driver | Pod/driver lifecycle | Depends on driver support and cleanup |
| Generic ephemeral | PVC created from Pod template | PVC owned by Pod | Deleted with Pod via GC; PV/backend reclaim is separate |
| Standard PVC | Independent PVC/PV/backend | Created and managed outside Pod template | Can be reused across Pod replacements per policy |

### 9.5. `hostPath` Is Not a Smooth Substitute for `emptyDir`

`hostPath` mounts a path on the **host node**, which can retain data beyond the Pod lifecycle and grant access to sensitive parts of the node filesystem. It **is not safe durable storage for production applications just because data may remain after Pod deletion**:

- A Pod scheduled onto a different node will not see the same host path.
- Host paths can contain system files or secrets, creating privilege escalation risks.
- If the node is replaced or the disk fails, data is still lost.
- Backups, fencing, and replication remain unaddressed.

Do not use `hostPath: /var/lib/kubelet`, the Docker socket, or sensitive node filesystems to "keep files across restarts" in labs. Use `emptyDir` for temporary data and a PVC/appropriate backend for data that must be retained.

## 10. When Must You Switch to a PVC or External Storage?

Do not choose a volume based on the impression that "any mounted filesystem surely keeps data." Start from **recovery objectives**:

| Question | If the answer is "yes" |
| --- | --- |
| Must data survive Deployment Pod replacement? | `emptyDir` **is not enough**; consider PVC/external store |
| Must data survive a node dying? | Needs a durable backend with appropriate storage/replication mechanisms |
| Do two replicas need to use the same data? | Needs suitable shared storage or API/database; `emptyDir` is not shared cross-Pod |
| Must you recover from accidental deletion or app corruption? | Needs backups/snapshots and verified restores |
| Does the data contain PII or credentials? | Needs encryption, access control, and retention/secure deletion |
| Is a defined RPO/RTO required? | Design durability/backup/DR, do not rely on local temp |
| Can it be rebuilt in seconds or minutes? | `emptyDir` may fit cache/scratch if budget permits |

### 10.1. A PVC Does Not Automatically Mean "Backed Up"

A PVC can survive Pod replacement, but **the storage backend can still fail**, and data can be accidentally deleted or corrupted. `ReadWriteOnce`/`ReadWriteMany` are mounting access modes; they do not automatically replicate data or guarantee quorum.

Stateful applications require:

- An appropriate StorageClass/CSI and topology constraints.
- PVC/PV retention, reclaim policies, and expansion/cleanup procedures.
- Application-layer replication/consensus/fencing where needed.
- Backups, VolumeSnapshots where supported, and **restore testing**.
- Monitoring of capacity, IOPS, latency, and CSI errors.

### 10.2. Jobs with Intermediate Files: When Are They Deleted?

If a Job uses `emptyDir`:

~~~text
1. Job downloads input from object storage
2. Writes intermediate data to /work (emptyDir)
3. Processes and exports final output to external durable store
4. Confirms upload/commit succeeded
5. Job reports Complete and Pod may be cleaned up
~~~

If a Job only creates `/work/result.csv` and exits, once the Pod is deleted the output **has no reliable place to persist** for downstream use. You may see the file while the Pod is alive, but that is not a result-storage contract.

### 10.3. StatefulSets with Stable Ordinals Still Need PVCs

A StatefulSet Pod `database-0` can be recreated with the same name, but a **new Pod UID** produces a new `emptyDir`. StatefulSet storage normally uses `volumeClaimTemplates` to create PVCs with their own lifecycle and retention policies, alongside application replication/backup to handle failures.

**Do not use `emptyDir` to store real database data just because the Pod name `database-0` stays the same.**

## 11. Practice 1: Container Restarts While `emptyDir` Retains Data

The lab uses **one Pod with three containers**:

1. `seed` is an init container that creates `/shared/seed.txt` in `emptyDir`.
2. `worker` is an app container. On its **first run**, it creates `/tmp/layer-marker.txt` in the writable layer **and** `/shared/run-once.txt` in `emptyDir`, then **intentionally exits with 42**.
3. The kubelet restarts `worker` (due to `restartPolicy: Always`). On the **next run**, `worker` verifies `/tmp/layer-marker.txt` is gone while `/shared/run-once.txt` remains, then keeps the container running.
4. `observer` is another container in the same Pod that mounts `emptyDir` **read-only** to read files created by init/worker; it cannot see `worker`'s private writable layer.

This is a **dedicated test Pod and does not restart any other Pods**. Do not run `kubectl delete pod` to "simulate a container crash" in this step, because deleting the Pod destroys the very volume you want to verify.

### 11.1. Safe Preflight

Requirements:

- A **test** Kubernetes cluster; context confirmed by you.
- Permission to create a namespace or a dedicated lab namespace, create/read/delete Pods, and read logs/exec.
- At least one node able to run a small Pod; image `busybox:1.36` or compatible mirror with shell, `sleep`, `cat`.
- No admission policy blocking BusyBox/non-root settings; if blocked, substitute an approved lab image.
- No PVC, StorageClass, node admin privileges, hostPath, hostNetwork, or Secret required.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace ephemeral-lab
~~~

If `ephemeral-lab` already exists and is not owned by you, **do not use** that namespace. Choose another name and update **both the manifest and commands** consistently.

If the cluster/namespace is approved:

~~~bash
kubectl create namespace ephemeral-lab
kubectl auth can-i create pods -n ephemeral-lab
kubectl auth can-i get pods -n ephemeral-lab
kubectl auth can-i delete pods -n ephemeral-lab
kubectl auth can-i get pods/log -n ephemeral-lab
kubectl auth can-i create pods/exec -n ephemeral-lab
~~~

If permissions are missing, record `BLOCKED: insufficient namespace/Pod RBAC` instead of granting yourself a ClusterRoleBinding. Check platform-managed image/security policies if the Pod is rejected by admission.

### 11.2. Manifest with Init Container, Worker, and Observer

Save the file `lifecycle-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: lifecycle-demo
  namespace: ephemeral-lab
  labels:
    app: ephemeral-volume-lab
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 15
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: seed
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'created-by-init-container\n' > /shared/seed.txt
          echo "SEED_DONE"
      volumeMounts:
        - name: scratch
          mountPath: /shared
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "WORKER_STARTED"
          if [ ! -f /shared/run-once.txt ]; then
            echo "FIRST_CONTAINER_INSTANCE"
            printf 'created-in-writable-layer\n' > /tmp/layer-marker.txt
            printf 'created-in-emptydir\n' > /shared/run-once.txt
            printf 'written-by-worker\n' > /shared/worker.txt
            echo "FIRST_LAYER_FILE_CREATED"
            echo "FIRST_SHARED_FILE_CREATED"
            sleep 3
            echo "EXITING_ONCE_WITH_CODE_42"
            exit 42
          fi
          echo "RESTARTED_CONTAINER_INSTANCE"
          if [ -f /shared/run-once.txt ]; then
            echo "EMPTYDIR_SURVIVED_RESTART=PASS"
          else
            echo "EMPTYDIR_SURVIVED_RESTART=FAIL"
          fi
          if [ ! -e /tmp/layer-marker.txt ]; then
            echo "WRITABLE_LAYER_RESET=PASS"
          else
            echo "WRITABLE_LAYER_RESET=UNEXPECTED"
          fi
          cat /shared/seed.txt
          cat /shared/worker.txt
          sleep 3600
      volumeMounts:
        - name: scratch
          mountPath: /shared
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: false
        capabilities:
          drop: ["ALL"]
    - name: observer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /shared
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
~~~

**Why is the manifest designed this way?**

- `restartPolicy: Always` allows the kubelet to restart `worker` after `exit 42`.
- `/shared/run-once.txt` sits in `emptyDir`, so `worker` **only exits intentionally on the first run**, avoiding an infinite crash loop. If the volume truly did not survive restart, it would exit repeatedly, and that failure itself would be evidence to investigate.
- `/tmp/layer-marker.txt` has no volume mount covering it, so it belongs to the `worker` instance's writable layer.
- `seed.txt` sits in `emptyDir` created by the init container; both `app` and `observer` access the same file source.
- `observer` uses `volumeMounts.readOnly: true` and does not write to the shared volume.
- `worker` has `readOnlyRootFilesystem: false` **solely to demonstrate the writable layer**. In production workloads, prefer a read-only root filesystem with explicit workspace mounts where appropriate.
- `fsGroup` enables UID 10001 to write to `emptyDir` via kubelet volume ownership handling.
- `emptyDir.sizeLimit: 16Mi` and `ephemeral-storage` resources bound the lab's footprint per cluster enforcement capabilities; the lab only writes a few lines and does not stress the disk.
- No ServiceAccount token, privileged container, `hostPath`, or Node object modification is needed.

### 11.3. Create the Pod and Observe the Restart Moment

~~~bash
kubectl apply -f lifecycle-demo.yaml
kubectl -n ephemeral-lab get pod lifecycle-demo -o wide
kubectl -n ephemeral-lab describe pod lifecycle-demo
~~~

Watch container statuses:

~~~bash
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.status.containerStatuses[?(@.name=="worker")].restartCount}{"\n"}'
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n ephemeral-lab get events --sort-by=.lastTimestamp
~~~

Kubernetes may temporarily put the container into `CrashLoopBackOff` before the next attempt after `exit 42`. This is **intentional restart backoff behavior in the lab**, not a sign to delete the Pod. After a successful restart, `worker` runs `sleep 3600` and the Pod can become Ready.

Wait for the Pod to reach Ready, but **do not rely solely on Ready** to confirm it has gone through exactly one restart:

~~~bash
kubectl -n ephemeral-lab wait --for=condition=Ready pod/lifecycle-demo --timeout=180s
kubectl -n ephemeral-lab get pod lifecycle-demo
kubectl -n ephemeral-lab logs lifecycle-demo -c worker
~~~

If current logs still show `FIRST_CONTAINER_INSTANCE`, check again once `restartCount` increases. `wait Ready` can return early during the brief window of the first run because there is no readiness probe gating on "verification completed."

### 11.4. Check Container Logs Before and After Restart

~~~bash
kubectl -n ephemeral-lab logs lifecycle-demo -c worker --previous
kubectl -n ephemeral-lab logs lifecycle-demo -c worker
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.status.containerStatuses[?(@.name=="worker")].restartCount}{"\n"}'
~~~

**First instance logs** are expected to contain:

~~~text
WORKER_STARTED
FIRST_CONTAINER_INSTANCE
FIRST_LAYER_FILE_CREATED
FIRST_SHARED_FILE_CREATED
EXITING_ONCE_WITH_CODE_42
~~~

**Post-restart instance logs** are expected to contain:

~~~text
WORKER_STARTED
RESTARTED_CONTAINER_INSTANCE
EMPTYDIR_SURVIVED_RESTART=PASS
WRITABLE_LAYER_RESET=PASS
created-by-init-container
written-by-worker
~~~

**Meaning:**

1. `worker` created `/tmp/layer-marker.txt` in the first instance's writable layer.
2. Kubelet restarted `worker` under the **same Pod UID**.
3. The new `worker` **does not see the old instance's layer file**.
4. The new `worker` still sees `/shared/run-once.txt` and `seed.txt` because the Pod's `emptyDir` volume was not replaced.

`kubectl logs --previous` may have no output if logs were rotated, the container ran multiple times, or the environment has a different log retention policy; it **is not a backup**. The primary evidence is the Pod/worker `restartCount` status and the `PASS` logs after restart.

### 11.5. Prove `observer` Sees the Volume but Not the Private Layer

~~~bash
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- cat /shared/seed.txt
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- cat /shared/worker.txt
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- \
  sh -c 'test ! -e /tmp/layer-marker.txt && echo OBSERVER_HAS_NO_WORKER_LAYER=PASS'
kubectl -n ephemeral-lab exec lifecycle-demo -c worker -- \
  sh -c 'test ! -e /tmp/layer-marker.txt && echo WORKER_NEW_LAYER_CLEAN=PASS'
~~~

`observer` does not mount `worker`'s root filesystem; `observer`'s `/tmp` is its own filesystem. **The `worker` restart event does not delete the shared `emptyDir`**, and `observer` can still read data in its mount.

If `Permission denied` occurs when reading the shared volume, check file mode, Pod `fsGroup`, UID/GID, and `readOnly` mount. If `kubectl exec` reports `container not found`, check container status/Pod lifecycle rather than modifying volume mounts in production.

### 11.6. Recording Standard Results

| Observation | Expected |
| --- | --- |
| Pod `metadata.uid` before/after worker restart | **Identical** |
| Worker `restartCount` | **At least 1** |
| `/tmp/layer-marker.txt` from first instance | **Absent** in new worker |
| `/shared/run-once.txt` | **Present** |
| `/shared/seed.txt` from init container | **Present** |
| Observer reading `/shared/worker.txt` | **Success** |
| Observer seeing worker's layer at `/tmp` | **No** |
| PVC/PV created by the lab | **None** |

**PASS:** all data and Pod scope criteria are met. If the Pod was evicted or replaced by an external controller/process outside the lab, the result is no longer a "container restart in the same Pod" test; inspect UID and Events to reclassify.

## 12. Practice 2: Delete Pod and Recreate with the Same Name — Fresh `emptyDir`

This section intentionally distinguishes **Pod deletion/recreation** from **container restart inside the old Pod**.

**Only execute this when the `ephemeral-lab/lifecycle-demo` Pod was created by you and has no data to preserve.** Lab data will be deleted; do not try a similar procedure on database Pods or production Jobs.

### 12.1. Create a Marker That Only Exists in the Old Pod

Once the second `worker` instance is running steadily:

~~~bash
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n ephemeral-lab exec lifecycle-demo -c worker -- \
  sh -c 'echo previous-pod-only > /shared/previous-pod-only.txt'
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- \
  cat /shared/previous-pod-only.txt
~~~

Record the **old UID** and confirm `observer` can also read the marker; `previous-pod-only.txt` resides in the old Pod's `emptyDir`.

### 12.2. Delete the Pod and Create a New Pod from the Same Manifest

~~~bash
kubectl -n ephemeral-lab delete pod lifecycle-demo --wait=true
kubectl apply -f lifecycle-demo.yaml
kubectl -n ephemeral-lab get pod lifecycle-demo -o wide
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

The new Pod may share the **same `metadata.name`** but must have a **different UID**. The new Pod's init container `seed` runs again and creates a new `seed.txt`, and `worker` goes through **one `exit 42`** again before restarting with a new marker in a new `emptyDir`.

Wait for `worker` to restart and verify:

~~~bash
kubectl -n ephemeral-lab wait --for=condition=Ready pod/lifecycle-demo --timeout=180s
kubectl -n ephemeral-lab logs lifecycle-demo -c worker
kubectl -n ephemeral-lab exec lifecycle-demo -c worker -- \
  sh -c 'test ! -e /shared/previous-pod-only.txt && echo NEW_POD_EMPTYDIR_IS_FRESH=PASS'
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- \
  cat /shared/seed.txt
~~~

If it is still on its first run, wait for `restartCount` to increase and `RESTARTED_CONTAINER_INSTANCE` to appear in logs. The old Pod's marker **is not copied** to the new Pod. When `test ! -e` succeeds, it proves the new `emptyDir` does not contain the file you created in the previous Pod.

### 12.3. Do Not Confuse the Two Outcomes

~~~text
Within one Pod UID:
  container #1 → exit → container #2
  /tmp (writable layer)  : reset
  /shared (emptyDir)     : retains data

Old Pod UID → delete → New Pod UID with same name:
  /tmp (writable layer)  : fresh
  /shared (emptyDir)     : also fresh
~~~

**Key PASS:** the Pod name is the same, but the UID is different and `/shared/previous-pod-only.txt` is gone. This is why caches/local queues based on `emptyDir` do not persist across Deployment rollouts, Pod evictions, or StatefulSet Pod replacements.

## 13. Optional Practice: Memory-Backed `emptyDir` with a Tiny File

This branch is for observing a tmpfs mount, **not for OOM stress testing or benchmarking**. Do not run large file writes, multi-GB `dd`, or set unbounded `sizeLimit` on a shared node.

Save the file `memory-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-demo
  namespace: ephemeral-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'hello-from-tmpfs\n' > /mem/note.txt
          cat /mem/note.txt
          sleep 900
      volumeMounts:
        - name: memory-work
          mountPath: /mem
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          memory: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: memory-work
      emptyDir:
        medium: Memory
        sizeLimit: 8Mi
~~~

~~~bash
kubectl apply -f memory-demo.yaml
kubectl -n ephemeral-lab wait --for=condition=Ready pod/memory-demo --timeout=120s
kubectl -n ephemeral-lab logs memory-demo
kubectl -n ephemeral-lab exec memory-demo -- cat /mem/note.txt
kubectl -n ephemeral-lab describe pod memory-demo
~~~

**Expected:** the Pod can write a tiny string into tmpfs and read it back. You cannot conclude from this that tmpfs gives "free RAM" or is safe for durable data. If the Pod is rejected/evicted/OOMed due to environment policies or limits, record the actual status and do not arbitrarily raise limits.

In this Pod, `readOnlyRootFilesystem: true` still works because the file is written to the **writable volume** `/mem`. This is a much easier filesystem permission pattern to adopt than allowing the app to modify the entire root layer.

### 13.1. Difference Between Disk and tmpfs `sizeLimit`

With `emptyDir.medium: Memory`, `sizeLimit: 8Mi` caps the volume size under tmpfs mechanics, **but memory written there can also be charged against container memory usage**. The app can hit OOM when the memory limit is exceeded **before reaching `sizeLimit`**, depending on the rest of its memory consumption.

With a disk-backed `emptyDir`, `sizeLimit` does not mean read/write speed or disk space is reserved; the node can still hit `DiskPressure` or eviction.

## 14. Troubleshooting: Determining Whether the Pod Was Replaced or Only a Container Restarted

When an application reports "a file disappeared," identify **which mount the file was on** and which event occurred.

~~~mermaid
flowchart TD
    A["App cannot find file"] --> PATH{"Does the path have a volume mount?"}
    PATH -->|No| L["Container writable layer"]
    PATH -->|Yes| V{"What is the volume source?"}
    L --> R{"Did the container restart?"}
    R -->|Yes| RR["Old writable layer is gone"]
    R -->|No| RP["Check app path, write permissions,<br/>readOnlyRootFilesystem, cleanup"]
    V -->|emptyDir| UID{"Did the Pod UID change?"}
    UID -->|Yes| NEW["New Pod → new emptyDir"]
    UID -->|No| SAME["Check mountPath/subPath,<br/>permissions, app cleanup, and node pressure"]
    V -->|PVC| PVC["Check PVC/PV/CSI,<br/>mount, and backend"]
    V -->|ConfigMap/Secret| CONF["Read-only/projected,<br/>API source, and update semantics"]
~~~

### 14.1. Safe Read-Only Commands

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

When authorized, inspect:

- `metadata.uid` — determines whether this is the **old or a new Pod object**.
- `spec.volumes[]` — volume type, `emptyDir.medium`, `sizeLimit`, PVC/CSI/ConfigMap.
- `spec.containers[].volumeMounts[]` and `spec.initContainers[].volumeMounts[]` — which container mounts which volume and at which path.
- `spec.containers[].securityContext.readOnlyRootFilesystem`, Pod `fsGroup`, UID/GID.
- `status.containerStatuses[].restartCount` and `lastState.terminated.reason/exitCode`.
- `status.reason=Evicted`, Pod Events related to `DiskPressure`, `MemoryPressure`, or mount errors.
- Current node, StorageClass/PVC if the Pod uses durable storage.

If a new Pod uses the same name with a different UID, files in the old Pod's `emptyDir` are not automatically transferred by Kubernetes.

### 14.2. Checking Container Status Before and After Restart

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.status.containerStatuses[*].name}{"\n"}'
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER --previous
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER
~~~

`logs --previous` is useful if the previous container instance still has logs and restarted once. Do not treat missing previous logs as definitive proof that no restart occurred, because log retention and container lifecycles vary.

For PowerShell, write each `kubectl ... -o jsonpath=...` command **on a single line**, since the `\` line continuation here follows Bash syntax.

### 14.3. Inspecting the Volume Mount Inside the Container

If permitted to exec into a debug/lab container:

~~~bash
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  sh -c 'pwd; ls -ld /work; ls -la /work'
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  sh -c 'id; df -h /work'
~~~

**Not every image has a shell or `ls`/`df`**, especially distroless images. Do not modify a production image just to run commands, and do not create a privileged debug Pod with `hostPath` unless authorized.

Check the Pod spec first: if there is no `volumeMount` at `/work`, files written there likely live in the root layer. `df` can show the filesystem type, but it does not replace analyzing the Pod volume spec.

### 14.4. Distinguishing Node Pressure Conditions from Workload Limits

~~~bash
kubectl get nodes -o wide
kubectl describe node TEN_NODE
kubectl -n TEN_NAMESPACE describe pod TEN_POD
~~~

Look for node `Conditions` such as `DiskPressure`, `MemoryPressure`, `Allocatable`, and `Allocated resources`. If metrics-server is available, you can use:

~~~bash
kubectl top pods -n TEN_NAMESPACE
kubectl top nodes
~~~

**`kubectl top pods` mainly reflects CPU/memory usage**, not a complete breakdown of local ephemeral-storage usage across container writable layers and disk-backed `emptyDir`. Use proper monitoring/kubelet/CNI/node filesystem metrics managed by the platform team when investigating disk pressure.

## 15. Symptom and Cause Matrix

| Symptom | Cause group | Action / verification |
| --- | --- | --- |
| `/tmp` file disappears after `CrashLoopBackOff` | File was only in the previous instance's writable layer | Check `restartCount` and mounts; if needed across restarts, use `emptyDir` |
| File in `emptyDir` lost during rollout | Old Pod deleted, new Pod has a new UID | Compare Pod UIDs; if data is important, move to PVC/external store |
| File created by init container missing in app | Init wrote to its own writable layer or a different mount | Compare `volumeMounts.name` and `mountPath` of both |
| Sidecar cannot read file written by app | Not mounting same volume, file permissions, or `readOnly` mount | Compare volume name, mode, UID/GID, `fsGroup` |
| `Permission denied` writing `/work` | Ownership/readOnly mount/Pod Security | Check UID/GID, `fsGroup`, mount flags, file modes |
| `Read-only file system` writing `/tmp` | `readOnlyRootFilesystem: true`, no writable temp mount | Use a narrow writable `emptyDir` at the required path |
| Original image file "disappears" after volume mount | Volume obscures image content at `mountPath` | Seed files from another path via init container |
| `No space left on device` | Local disk full, emptyDir size limit, or inode exhaustion | Check usage, node pressure, app cleanup, quotas |
| Pod `Evicted` due to `ephemeral-storage` | Writable layer/logs/disk emptyDir exceeded budget | Check Pod Events, requests/limits, and file cleanup |
| Pod `OOMKilled` when using tmpfs | Memory-backed emptyDir counts toward memory usage | Check memory limit, tmpfs size, app heap/native usage |
| File exists in Pod but new Pod does not see it | `emptyDir` is not shared across Pods | Use PVC/shared store or proper API design |
| PVC mount fails while `emptyDir` works | StorageClass/CSI/PV or different topology | Inspect PVC/PV/CSI, do not treat as `emptyDir` issue |
| ConfigMap mount rejects writes | Projected/configMap/Secret are read-only config sources | Copy config to `emptyDir` if app must edit a copy |
| ConfigMap changes but `subPath` file does not update | `subPath` does not receive updates like regular volume mounts | Change mount strategy or restart workload per procedure |
| App errors after node reboot | Pod/node filesystem/runtime or tmpfs lost data | Check UID, node restart, volume medium; do not rely on local temp |
| Container writes heavy logs filling the node | Local logs/writable layer consume ephemeral storage | Log rotation, stdout/stderr collection, proper storage budgets |
| Pod running but volume usage is abnormal | Misconfigured mount by another Pod, deleted-but-open files, or accounting differences | Inspect mounts, usage, and kubelet metrics as authorized |
| Batch output lost after Job Completed / Pod deleted | Output only resided in `emptyDir` | Upload/commit to durable store before Job completes |
| Generic ephemeral PVC leaves backend PV after Pod deletion | Reclaim policy `Retain` or incomplete cleanup | Check ownerRef/PVC/PV and safe backend retention |
| Same-named mounts in two Pods do not share files | `emptyDir` is created per Pod | Expected by design; do not use `emptyDir` as a shared datastore |

### 15.1. Distinguishing Disk Usage from Memory Usage

If a Pod using `emptyDir: {}` is `Evicted` due to storage pressure, inspect local ephemeral-storage. If a Pod using `emptyDir.medium: Memory` is `OOMKilled`, inspect memory usage/limits. **Do not raise `ephemeral-storage` limits to fix a tmpfs OOM**, and likewise do not just raise JVM heap when the node disk fills up with temp files.

### 15.2. Why Doesn't `sizeLimit` Help on Its Own If the App Never Cleans Up Files?

An application writing temporary files without bounds can quickly hit `sizeLimit` or cause pressure before limits take effect. Use:

- Bounded queues and backpressure.
- Deleting files after processing completes.
- Size caps per upload/report/batch.
- Keeping temp files in a dedicated subdirectory on the volume for easier management.
- Disk, inode, and memory usage monitoring.
- Canceling/rejecting tasks when capacity is insufficient rather than blindly writing more.

If data must be kept long-term or grows unpredictably, do not treat `emptyDir` as an auto-scaling storage solution.

## 16. Java Application: Planning Temp Directories and Logs

Java applications often write files beyond a single directory explicitly referenced by application code. For example, libraries may use `java.io.tmpdir` for uploads or extraction; logging frameworks may write to `logs/`; libraries may build indexes/caches in the process home directory.

### 16.1. Mounting `emptyDir` as an Explicit Temporary Workspace

Illustrative Pod spec snippet:

~~~yaml
spec:
  containers:
    - name: api
      image: example.invalid/company/api:v1
      env:
        - name: JAVA_TOOL_OPTIONS
          value: "-Djava.io.tmpdir=/work/tmp"
      volumeMounts:
        - name: temporary-work
          mountPath: /work
      securityContext:
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 100m
          memory: 256Mi
          ephemeral-storage: 128Mi
        limits:
          memory: 512Mi
          ephemeral-storage: 512Mi
  volumes:
    - name: temporary-work
      emptyDir:
        sizeLimit: 256Mi
~~~

**This is an illustrative configuration snippet, not a runnable manifest**, because `example.invalid` is a dummy image. Before using it, `/work/tmp` must be created with appropriate permissions by an entrypoint/init container or the app itself. Verify that all libraries actually honor `java.io.tmpdir`, check any other paths requiring write access, and check Pod Security policies.

### 16.2. Balancing Heap, Non-Heap, and tmpfs

Suppose Java sets `-Xmx400m` inside a container with a 512Mi limit while the application also uses:

~~~text
JVM heap       : 400Mi (Xmx, not necessarily all used)
Metaspace      :  50Mi
Thread stacks  :  40Mi
Direct buffers :  40Mi
tmpfs cache    :  64Mi
--------------------------------
Illustrative total: 594Mi > 512Mi memory limit
~~~

These numbers only illustrate the principle; in practice, measure resident memory and cgroup accounting. **A memory-backed `emptyDir` is not "outside" the container memory budget just because the path is mounted as a volume.** For Java workloads, setting `-Xmx` equal to `limits.memory` can leave too little room for native memory, page cache, and tmpfs.

### 16.3. Logging to stdout/stderr, Not Just Files Inside the Pod

An approach that is generally easier to operate:

~~~text
Application → stdout/stderr
  → container runtime/kubelet logging
  → log agent/collector
  → central logging + retention/ACL
~~~

This does not guarantee zero log loss if the agent/backend fails, but it **fits ephemeral Pods much better** than storing files only in the writable layer. For audit logs or regulated data, verify delivery, retention, access control, and backups as required.

### 16.4. Batch/Job Workloads Must "Commit" Before Exiting Successfully

If a Job needs to produce a report:

~~~text
Download input → process in /work (emptyDir)
→ write final output to object storage/PVC
→ verify checksum/commit
→ mark Job as succeeded
~~~

If the process exits 0 while results reside only in `emptyDir`, Kubernetes may mark the Job Complete, yet **it does not preserve the files** once the Pod is removed by TTL/cleanup.

## 17. Security Risks of Ephemeral Data

"Temporary" data can still hold sensitive information such as tokens, sessions, uploaded files, PII, transaction reports, or debug data. Ephemeral **does not mean harmless**.

### 17.1. Security Questions to Ask

- Does the data contain secrets/credentials/PII?
- Who has permissions for `kubectl exec`, debug ephemeral containers, or node filesystem access?
- Does the container run as root or non-root; is `hostPath` or `privileged` enabled?
- Is the volume mounted `readOnly` on consumers that only need read access?
- Do file modes/UID/GID allow unnecessary containers to read the data?
- When the Pod is cleaned up, does the backend scrub data to meet compliance requirements?
- Is data accidentally logged or sent to telemetry systems?
- Does the cache have age limits/cleanup and can it be rebuilt safely?

### 17.2. tmpfs Does Not Replace Secret Protection Policies

`emptyDir.medium: Memory` can avoid writing some temporary data to a disk-backed volume, but it does not guarantee cryptographic erasure, prevent memory dumps, or protect against users with corresponding Pod/node privileges.

Secrets should be managed via an appropriate Secret store/API, granted least privilege, and kept out of long-lived scratch unless necessary. If a workload must write temporary sensitive data, evaluate memory/disk, encryption, lifecycle, and actual access paths.

### 17.3. `readOnlyRootFilesystem` Is a Useful Defense-in-Depth Control

When an application does not need to modify the root filesystem, configuring a read-only root and mounting writable workspaces **precisely where needed** reduces the attack surface and exposes unexpected write paths. However:

- It does not turn a container into an absolute sandbox.
- It does not replace RBAC, Pod Security Admission, seccomp, capabilities, or NetworkPolicy.
- It does not prevent the app from writing sensitive data to a writable volume.
- Native/JVM libraries needing `/tmp`, `/var/run`, or runtime caches must be tested.

### 17.4. Do Not Confuse "Ephemeral Container" with "Ephemeral Volume"

An **ephemeral container** is a mechanism for attaching a debugging container to a Pod in certain situations, whereas an **ephemeral volume** is a type of storage whose lifecycle is tied to the Pod. Similar naming does not make them interchangeable.

An ephemeral debug container can help inspect a system when authorized, but it **does not turn `emptyDir` into persistent storage** or alter the Pod's lifecycle.

## 18. Common Misconceptions

**"Files inside the container will remain when kubelet restarts."** Not guaranteed; the writable layer belongs to the old container instance.

**"A Pod with an incremented `restartCount` loses its `emptyDir`."** No, if only the container restarted and the Pod itself remained the same Pod under its normal lifecycle.

**"A Pod recreated with the same name keeps the old volume."** False; check the UID—a new Pod's `emptyDir` starts fresh.

**"All containers in a Pod automatically share `/tmp`."** No. Writable root filesystems are separate unless they mount the same volume at that path.

**"The image filesystem is permanently modified when the app writes a file."** No; runtime changes belong to the writable layer and do not modify the base image layers.

**"`emptyDir` is a type of PVC."** No. It is a Pod-scoped ephemeral volume and does not create an independently living PVC.

**"`emptyDir` can be shared between two replicas just by using the same volume name."** No; each Pod gets its own `emptyDir`.

**"`emptyDir` survives container restarts, so it can be used as database storage."** No; Pod replacement, eviction, or node failure destroys the data.

**"A StatefulSet Pod has a stable name, so `emptyDir` stays persistent."** No; a new Pod UID gets a new `emptyDir`.

**"`emptyDir.medium: Memory` doesn't use disk, so it has no limit."** False; it uses memory/tmpfs and carries OOM risk.

**"`ephemeral-storage` limits control every file on every filesystem."** Not strictly; it depends on kubelet accounting/storage layout and volume type.

**"`sizeLimit` is capacity reserved on the node."** No; it defines a cap and does not pre-allocate free space.

**"`readOnlyRootFilesystem` blocks writable volumes too."** False; writable mounted volumes can still be written to per filesystem permissions.

**"Mounting `emptyDir` at `/app/data` automatically copies default files from the image."** No; the mount obscures image contents at that path.

**"An init container creating a file in `/tmp` lets the app container read it."** No, unless both containers mount the same volume at appropriate paths.

**"ConfigMap/Secret volumes are writable workspaces."** No; they serve projected config/secret sources and are typically read-only.

**"When a generic ephemeral PVC is deleted, all physical copies are guaranteed securely erased."** No; backend reclaim/retention and security policies determine that.

**"`hostPath` is a safe way to keep data across Pod replacement."** No; it is tied to a single node and poses high security risks.

**"`kubectl logs --previous` is a durable log archive."** No; logs can rotate or disappear with the container/node lifecycle.

**"When a Job Completes, files in `emptyDir` remain for later download."** Not guaranteed once the Pod is cleaned up.

**"The kubelet automatically copies `emptyDir` to another node if the Pod is rescheduled."** No; the new Pod gets a different `emptyDir`.

**"Temporary files need no security controls."** False; temporary files can contain PII/credentials and must have retention/ACLs.

## 19. Self-Assessment Exercises

1. A container writes `/tmp/order.tmp`, but the Pod has no volume mounted at `/tmp`. When the container process crashes and kubelet restarts the container in the same Pod, is the file guaranteed to be kept?
2. A Pod has two containers, `writer` and `reader`. `writer` writes `/tmp/result.txt`. Can `reader` automatically read `writer`'s `/tmp/result.txt`? How must the design be changed?
3. An init container writes `/shared/seed.json` on an `emptyDir`. The app container mounts the same volume at `/data`. What path must the app read?
4. A Deployment has 3 replicas, and each Pod declares `volumes: [{name: scratch, emptyDir: {}}]`. Do the three replicas share the same scratch directory?
5. Container A crashes/restarts in the same Pod while container B keeps running. Can files written to `emptyDir` still remain? Which conditions change the answer?
6. Pod `worker-0` is deleted and recreated with the same name but a new UID. Does `/cache/index.db` from the old `emptyDir` remain?
7. Why is `metadata.uid` more important evidence than `metadata.name` alone when investigating missing files?
8. If a Pod is `Evicted` due to `DiskPressure`, what happens to that Pod's `emptyDir`?
9. Can `emptyDir` be used to store Postgres data/WAL to survive node failure? Why or why not?
10. What is the difference between `emptyDir: {}` and `emptyDir.medium: Memory` in terms of resource pressure?
11. A JVM has a 512Mi memory limit and `-Xmx512m`, yet writes 100Mi into a memory-backed `emptyDir`. What risk can occur?
12. Does `emptyDir.sizeLimit: 256Mi` mean the node has definitely reserved 256Mi of disk for the Pod?
13. What does `limits.ephemeral-storage` do, and does it replace `emptyDir.sizeLimit`?
14. Why can a Pod be evicted for storage pressure even when its `emptyDir` is below `sizeLimit`?
15. A container has `readOnlyRootFilesystem: true` but still needs to write temporary files. What is a suitable approach?
16. An app uses `/app/data/default.json` from the image. If you mount `emptyDir` at `/app/data`, does the image file automatically appear inside the volume?
17. Why does an init container writing a file to its own writable layer not allow the app container to read it after init completes?
18. What problem can `fsGroup` help solve with a shared `emptyDir`? Does it replace all file permissions or SELinux?
19. Distinguish the lifecycle of a ConfigMap/Secret source from the lifecycle of a ConfigMap/Secret mount on a Pod.
20. A generic ephemeral volume is created from a `volumeClaimTemplate`. Should you rely on its PVC persisting after the Pod is deleted?
21. When a generic ephemeral volume's PVC is deleted, can you conclude backend data was securely wiped?
22. An inline CSI ephemeral volume fails to work. Why is looking only at the Pod YAML insufficient to find the root cause?
23. Why is `hostPath` not a default durable or secure storage solution?
24. A batch Job writes `/work/output.csv` on `emptyDir` and exits 0. To keep results after the Pod is cleaned up, what step must the Job add?
25. An app container restarts and log files were only in the writable layer. What can `kubectl logs --previous` help with, and what can it not help with?
26. When a Pod using a memory-backed `emptyDir` is `OOMKilled`, should you check memory or local ephemeral-storage first?
27. When a node reboots, can you claim a disk-backed `emptyDir` will recover intact? Why or why not?
28. Explain why both a StatefulSet Pod with a stable name and a Deployment Pod need external durable storage if data must survive Pod replacement.
29. In the lab, `worker` writes `/tmp/layer-marker.txt` and `/shared/run-once.txt`, then runs `exit 42`. After restart, how do the expected outcomes of the two files differ?
30. List five safety questions to answer before deciding to use `emptyDir` for temporary uploads or caches in a production application.

### Answer Key Hints

- **Q1:** No; the old container instance's writable layer is not guaranteed to survive a container restart and is typically recreated.
- **Q2:** No; both containers must mount the **same `emptyDir`** (or an appropriate shared source) with corresponding read/write permissions.
- **Q3:** `/data/seed.json`, because the `mountPath` in the app is different while pointing to the same volume.
- **Q4:** No; each Pod creates its own per-Pod `emptyDir`.
- **Q5:** Usually preserved while the Pod UID and volume remain intact; if the Pod is deleted/evicted, the node/storage fails, or the app deletes the file, it is not.
- **Q6:** No; the same Pod name does not retain the old Pod UID's `emptyDir`.
- **Q7:** The UID identifies the specific Pod object; the same name can belong to a new replacement Pod.
- **Q8:** The Pod is cleaned up under the eviction lifecycle, and `emptyDir` is not transferred to the new Pod.
- **Q9:** No; `emptyDir` is not durable across Pod/node failures and provides no backups or replication.
- **Q10:** Disk-backed `emptyDir` relates to local `ephemeral-storage`/DiskPressure; memory-backed `emptyDir` relates to memory/OOM.
- **Q11:** High risk of OOM because memory outside the Java heap and tmpfs also consume cgroup memory.
- **Q12:** No; `sizeLimit` is not a storage reservation.
- **Q13:** Limits local ephemeral usage for the container/Pod per kubelet mechanics; it does not replace an individual volume's limit.
- **Q14:** Writable layers/logs, Pod/container limits, or node disk pressure can still be exceeded.
- **Q15:** Mount a writable `emptyDir` at the exact path the app needs and check permissions/size limit.
- **Q16:** No; the mount obscures image contents at the mount path. Seed from a different path instead.
- **Q17:** Each container instance's root filesystem is not shared; it must write to a shared volume mount.
- **Q18:** Assists with group ownership/permissions on compatible volumes; it does not replace all Unix modes, SELinux, or CSI driver permissions.
- **Q19:** The source API object has its own managed lifecycle; the mount inside the Pod is cleaned up when the Pod terminates and is typically presented read-only.
- **Q20:** No; the PVC is created for the Pod lifecycle and is designed to be deleted with the Pod.
- **Q21:** No; check the reclaim policy and backend cleanup/retention.
- **Q22:** It depends on a real CSI driver existing, supporting ephemeral, node/controller installation, attributes, and logs/Events.
- **Q23:** Tightly coupled to a node, risks host access exposure, and has no cross-node failover or backups.
- **Q24:** Export/commit the results to a PVC/object storage/external durable store before finishing.
- **Q25:** Helps read part of the previous instance's logs while still retained; it is not a durable archive and does not recover lost files.
- **Q26:** Memory usage/limits along with JVM/native/tmpfs first; `ephemeral-storage` disk limits do not directly address tmpfs OOM.
- **Q27:** No; it depends on whether the Pod is recovered, whether the node/filesystem retains data, and the volume medium—it is not a durability guarantee.
- **Q28:** The controller replacing the Pod creates a new UID and a new `emptyDir` volume; name/ordinal stability does not change storage durability.
- **Q29:** The layer marker is lost in the new instance; the shared marker in `emptyDir` remains while in the same Pod.
- **Q30:** Can the data be lost; must it survive Pod/node failure; how much capacity is needed; what are the cleanup/TTL policies; does it contain PII/credentials; are permissions and backups appropriate.

## 20. Safe Ephemeral Storage Deployment Checklist

| Check item | Evidence or action |
| --- | --- |
| Clearly identify data allowed to be lost | RPO/cache/scratch nature, no sole source-of-truth business data |
| Distinguish container restart from Pod replacement | Pod UID, container `restartCount`, Events |
| Identify the source of every path | `volumeMounts`, `mountPath`, writable layer, PVC, or projected volume |
| Shared volume mount when containers exchange files | Same `volumes[].name`, right `mountPath` per container |
| Init container seeds into the right volume | Do not write to its own root layer expecting the app to read it |
| Cleanup and capacity limits exist | File TTL, bounded queue, `emptyDir.sizeLimit` |
| Local ephemeral storage resources specified | `requests/limits.ephemeral-storage` based on measured workload |
| Memory tmpfs has its own budget | `limits.memory` covers heap/native/tmpfs, monitor OOM |
| Plan exists for node DiskPressure/eviction | Rebuildable cache; task retry, already-committed data |
| Do not use `emptyDir` for data needing backups | PVC/external store, backups and restore testing |
| App does not need a fully writable root | Consider `readOnlyRootFilesystem: true` + narrow temp mounts |
| Volume permissions verified | UID/GID, `fsGroup`, modes, SELinux, `readOnly` mounts |
| No unintended shadowing of image files | Verify `mountPath`, seed from another path |
| Do not hardcode files in writable layer as durable data | Flow that exports results to a durable store |
| Controllers can create new Pods at any time | Deployment/StatefulSet/Job, autoscaling, eviction |
| Observability over volume and Pod state | `describe pod`, Events, node pressure, storage metrics |
| Ephemeral data security configured | PII/credentials, retention, ACLs, secure deletion as required |
| Container restart tested | Layer file lost, same-Pod volume preserved |
| Pod replacement tested | Different UID, fresh `emptyDir` |
| Do not confuse ephemeral volume types | `emptyDir`, projected, CSI inline, generic ephemeral PVC |
| Rollback plan for mount changes | Test in staging, limit to lab namespace, do not edit production nodes |

## 21. Lab Cleanup and Environment Restoration

Before deleting:

~~~bash
kubectl -n ephemeral-lab get pods -o wide
kubectl -n ephemeral-lab get pvc
kubectl -n ephemeral-lab get secrets,configmaps
kubectl -n ephemeral-lab get events --sort-by=.lastTimestamp
~~~

**The lab does not intentionally create PVCs**, so if the namespace contains a PVC not belonging to this lesson, verify ownership before cleaning up. If using a shared namespace provided by the infrastructure team, **delete only the Pods you created**:

~~~bash
kubectl -n ephemeral-lab delete pod lifecycle-demo memory-demo --ignore-not-found
~~~

If `ephemeral-lab` was **created by you solely for this lesson** and contains no other resources to keep, you may delete the namespace:

~~~bash
kubectl delete namespace ephemeral-lab
~~~

**Do not delete a shared namespace.** Deleting a namespace can delete other namespaced resources such as PVCs, Secrets, and CustomResources; `kubectl get all` does not list every object type. You do not need to modify `/var/lib/kubelet`, node mounts, the container runtime, StorageClasses, or the node filesystem to complete the lab. Do not use `hostPath` or `privileged` to hunt for "old `emptyDir` files" after Pod deletion—that is not a reliable data recovery method.

### 21.1. Lab Result Report Template

~~~text
CONTEXT:          authorized cluster/namespace
POD_NAME:         lifecycle-demo
POD_UID_BEFORE:   <actual UID before deletion>
WORKER_RESTARTS:  >= 1
LAYER_FILE_AFTER_CONTAINER_RESTART: absent
EMPTYDIR_FILE_AFTER_CONTAINER_RESTART: present
OBSERVER_READS_SHARED_DATA: yes
POD_UID_AFTER_RECREATE: <new actual UID, different from old UID>
PREVIOUS_POD_MARKER_AFTER_RECREATE: absent
TMPFS_OPTIONAL:   pass / not run / blocked
RESULT:           pass / blocked + reason
~~~

Do not fill in fabricated results or use illustrative UIDs/IPs in place of real cluster evidence. For STEP 4, this is a **practical guide** and does not claim the commands have already been executed on a cluster.

## Key Takeaways

**The container writable layer and Pod volumes have different lifecycles.** Files outside a volume mount are written to the writable layer of **a single container instance** and are not guaranteed to survive kubelet container recreation. `emptyDir` belongs to **a specific Pod**, can be shared across init/app/sidecar containers, and typically retains data across container restarts within the **same Pod UID**, but **is not durable across Pod deletion, replacement, eviction, or node failure**; a new Pod with the same name still receives a new volume. `emptyDir: {}` consumes local storage and risks `DiskPressure`/eviction, whereas `emptyDir.medium: Memory` consumes memory/tmpfs and risks OOM. `sizeLimit`, `ephemeral-storage` requests/limits, and mount permissions help bound impact but **do not create durability**. ConfigMap/Secret/projected, CSI ephemeral, generic ephemeral PVC, and standard PVCs each have distinct data sources and lifecycles. **Identify data requirements before choosing mount paths: use `emptyDir` for disposable caches and intermediate files; commit data that must be kept to a PVC/external store with appropriate backup/restore.** This is the foundation for running Pods safely, accurately distinguishing container restarts from Pod replacements, and preventing data loss when Kubernetes automatically recovers workloads.
