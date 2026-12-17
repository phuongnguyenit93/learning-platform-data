# Storage Limits, Temporary Data, and Disk Exhaustion Risks

A web container running **non-root**, with a vulnerability-scanned image, no Docker socket mounted, and accepting requests only over HTTPS can still disrupt an entire node if disk usage is unbounded. An upload API can write temporary files endlessly; a repeating error can generate gigabytes of logs; an archive-processing job can spawn millions of tiny files and **exhaust inodes**; a Pod can fill a persistent volume (PVC) even while `ephemeral-storage` metrics look low. On multi-workload nodes, the consequences can be **DiskPressure, Pod evictions, container creation failures, inability to pull new images, inability to write logs, and cascading availability loss**.

The lesson **"Storage Limits, Temporary Data, and Disk Exhaustion Risks"** belongs to the **Secure Storage** chapter of module **DEVSECOPS_CONTAINER_SECURITY**. Per the module's goals, learners examine container security across build/images/SBOMs/registries down to Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. Here we focus on three questions: **which storage type is data being written to, which limits actually take effect on that type, and what does the system do when space or inodes run out?**

> **Operational principle:** Never treat `readOnlyRootFilesystem`, `emptyDir.sizeLimit`, Docker `--storage-opt size`, Kubernetes `limits.ephemeral-storage`, and PVC capacity as interchangeable. They have **different scopes, support conditions, and threshold behaviors**. A limit is only meaningful once **effective storage layout, real measurement, over-limit behavior, and recovery plans** are verified.

All images `registry.example.test`, digests `sha256:<...>`, namespaces `storage-lab`, logs, and numbers in this lesson are **illustrative examples**. Labs should run only in authorized sandbox VMs/clusters or namespaces using quotas and dummy data. Never try "writing until disk fills", creating millions of files, running large `fallocate`/`dd`, or deleting caches/kubelet directories on shared hosts/clusters to prove a risk. Data-creating commands in this lesson, where present, use small bounded sizes and touch only the exact lab directory.

## Learning Objectives

After this lesson, learners can:

1. Trace data paths accurately across container root filesystems, image layers, writable layers, and log files to `emptyDir`, tmpfs, bind mounts/`hostPath`, and PVCs.
2. Distinguish **capacity bytes**, **inodes**, **I/O bandwidth/IOPS**, **filesystem quotas**, and **kubelet eviction thresholds**, never lumping them all into "disk limit".
3. Explain Linux overlay/overlayfs mechanics and why deleting a file after writing does not necessarily reclaim expected space immediately, especially with open file descriptors.
4. Configure and evaluate `limits.ephemeral-storage`, `requests.ephemeral-storage`, `emptyDir.sizeLimit`, and container logs in Kubernetes, subject to kubelet measurement support.
5. Choose appropriately between disk-backed `emptyDir` and `emptyDir.medium: Memory`; understand tmpfs impact on **memory cgroups/OOM**.
6. Use Docker read-only root filesystems, tmpfs mounts, volumes, and log rotation; recognize that `--storage-opt size` depends on storage driver/backing filesystem.
7. Manage PVC capacity, StorageClass/CSI, filesystem inodes, snapshots, retention, and storage quotas independently of Pod `ephemeral-storage`.
8. Diagnose `DiskPressure`/`Evicted`/`ENOSPC`, distinguishing `nodefs`, `imagefs`, `containerfs`, full PVCs, inode exhaustion, and storage backend I/O bottlenecks.
9. Implement input bounds, log rotation, cleanup, retry budgets, monitoring, and response procedures reducing DoS risk while preserving forensic evidence.
10. Complete safe observation labs, audit Docker/Kubernetes configs, calculate capacity, and write operational runbooks.

## 1. Disk Exhaustion Threats in Container Models

### 1.1. Disk Exhaustion Is Both a Security and an Availability Risk

An actor does not need root privileges to consume disk space. If an application exposes a write path unchecked by quotas or input limits, an actor can abuse legitimate features: sending many uploads, triggering error loops to flood logs, feeding archives to unzip, inflating retries, or leaving uncleaned temp data. Even without an attacker, **bugs or misconfigurations have identical consequences**.

| Write Target | Source of Growth | Observable Consequences |
| --- | --- | --- |
| Container writable layer | App caches, file uploads, generated reports | Writable layer bloats, node storage pressure |
| Container stdout/stderr logs | Error loops, debug logging, retries | Runtime logs grow, `kubelet`/`nodefs` fills |
| Disk-backed `emptyDir` | Temp files, build artifacts, decompression | High Pod ephemeral usage, Pod eviction or node shortage |
| `emptyDir` tmpfs | Temporary buffers in RAM | Memory usage climbs, container can be `OOMKilled` |
| PVC | Databases, uploads, object files, message queues | Volume full, app `ENOSPC`, integrity impact |
| `hostPath`/bind mount | App writes to host path | Host filesystem fills, host compromise/cross-tenant risks |
| Image store/cache | Pulling many versions, dangling layers, build cache | Cannot pull/build images, `DiskPressure` |
| Filesystem metadata/inodes | Flood of small files | `ENOSPC` despite plenty of free bytes |
| Network/remote storage backend | I/O floods, excessive snapshots | Throttling, latency, quota full, backend errors |

Not all of these are solved by a single Kubernetes field. You must identify the **filesystem, mount, and accountable owner**.

### 1.2. Cascading Impact on a Shared Node

~~~mermaid
flowchart TD
  A["Unbounded upload / log storm / temp files"]
  B["Writable layer, logs or emptyDir grows"]
  C["Node filesystem bytes/inodes drop"]
  D{"Node pressure / Pod ephemeral limit?"}
  E["Pod Evicted or file writes return ENOSPC"]
  F["Image pulls / kubelet / other workloads affected"]
  G["SLO, availability and incident response"]
  A --> B --> C --> D
  D --> E
  D --> F
  E --> G
  F --> G
~~~

This diagram shows one possible sequence. The exact order among **container write errors, kubelet eviction, storage backend quotas, and node garbage collection** depends on storage layout, runtime, filesystem, threshold policies, and growth rate. Never guarantee "at exactly 1Gi, writes will fail instantaneously" for Kubernetes local ephemeral accounting.

### 1.3. Threat Modeling: Who Controls Data and Who Is Impacted?

| Input Source | Actor Privilege | Write Path Open to Abuse | Defenses |
| --- | --- | --- | --- |
| Public HTTP upload | Anonymous or authenticated user | Request bodies, thumbnails, temp uploads, logs | Max body/decompressed size, rate limits, per-user quotas |
| Webhooks or queue messages | External producer/partner | Retries, dead-letter payloads, local spools | Message bounds, dedupe, TTL, bounded retries |
| CI job from PR | Untrusted source/scripts | Build workspace, image layers/caches, package artifacts | Isolated runners, storage quotas, no host sockets |
| Internal tenant | Account creating Pods/Jobs | Many emptyDirs, image pulls, logs | Namespace `ResourceQuota`, RBAC, node isolation |
| Buggy cron/batch | Trusted automation | Temp directories, exports, backups | Lifecycles, completion cleanup, disk budgets |
| Compromised container | Process/container privileges | PVCs, writable mounts, shared volumes | Least privilege, storage ACLs, isolation, monitoring |

Resource limits **reduce blast radius** but do not replace authentication, authorization, input validation, or patching file-handling bugs. A Pod with a 1Gi quota can still lose availability if one valid request consumes all 1Gi needed for normal work.

### 1.4. Separating Two Goals

**Preventing overconsumption:** limit uploads, temp file sizes, log rotation, requests/limits, filesystem quotas, and retention.

**Recovering when space still runs out:** detect early via metrics, keep capacity headroom, throttle write rates, preserve evidence, migrate workloads/quotas safely, and design graceful degradation on `ENOSPC`.

A system with limits yet no recovery plan can still suffer container-level DoS; a system with autoscaling yet unbounded logs/temps can amplify node storage exhaustion.

## 2. Where Does Data Live? Storage Map of a Container

### 2.1. Image Components and Writable Layer

An OCI image consists of immutable layers and metadata. When running a container with an overlay-style storage driver, the runtime provides a **writable upper layer** so processes can write to the container root filesystem unless the rootfs is mounted read-only.

~~~text
              What the container sees as / (merged filesystem)
                        |
            +-----------+-----------+
            |                       |
     Writable upper layer      Read-only image layers
       (runtime-managed)         (pulled to node)
            |                       |
            +-----------+-----------+
                        |
                Host backing storage

     /tmp may be:
       - directory in writable layer
       - disk-backed emptyDir / bind mount
       - separately mounted tmpfs
~~~

A path **looking like** `/tmp` inside a container does not identify the storage type. Inspect mounts via Pod specs/`docker inspect`/`mountinfo` and the real filesystem. With overlayfs, modifying a file from a lower layer triggers **copy-up** into the upper layer, increasing usage; deleting a lower-layer file creates a whiteout/metadata entry without deleting bytes already pulled into the image layer.

### 2.2. The Writable Layer Is Not Durable Storage

The container writable layer is meant for transient changes over a container's lifetime. When the container is removed/recreated, data in this layer can be lost; persistence requires an appropriate volume. Never keep databases, auditable artifacts, or durable uploads in the writable layer simply because the process can create files there.

A **read-only root filesystem** reduces unauthorized modifications to the image filesystem and clarifies which directories may be written, yet does not automatically put size caps on writable volumes. A Pod with `readOnlyRootFilesystem: true` can still write into writable `emptyDir`/PVC/`hostPath` mounts.

### 2.3. Container Logs Do Not Necessarily Reside in the Writable Layer

When an app writes to stdout/stderr, Docker/Kubernetes/container runtimes capture and save logs into host-managed directories. They are normally **not files inside the app container's rootfs**, yet still consume local node storage. Hence enabling read-only rootfs does not stop a log storm.

Kubelet/log collectors can also create metadata, buffered records, or log files outside a Pod's own directory. When resolving disk pressure, separate:

- App file writes inside the container rootfs.
- Container stdout/stderr logs managed by runtime/kubelet.
- Agent/collector spools, buffers, or remote sinks.
- Host journald/system logs.

### 2.4. Volumes Shift Limit Responsibilities

| Type | Typical Storage Location | Lifecycle | Limit Mechanisms to Check |
| --- | --- | --- | --- |
| Container writable layer | Node container/runtime storage | Tied to container lifetime | Kubelet ephemeral accounting, runtime driver quota if supported |
| Disk-backed `emptyDir` | Node local ephemeral filesystem | Tied to **Pod lifetime** | `sizeLimit` and Pod ephemeral limits, per kubelet support |
| `emptyDir.medium: Memory` | Tmpfs/RAM | Pod lifetime | Memory cgroup and volume `sizeLimit` |
| Docker tmpfs mount | Host RAM/tmpfs | Container/mount lifetime | Tmpfs size + memory accounting, runtime-specific |
| Docker named volume | Host/Docker volume driver or remote | Can outlive container deletion | Filesystem/driver/backend quotas, separate lifecycle |
| Docker bind mount | Host path | Host-managed | Host filesystem quotas/permissions; not capped by writable-layer limits |
| Kubernetes PVC | CSI/PV backend | Follows PV/PVC/reclaim policy | PVC capacity, filesystem/backend quotas, CSI capability |
| Kubernetes `hostPath` | Node path | Follows host path | Host quotas/access controls; weaker security |
| Projected Secret/ConfigMap | Kubelet-managed projections, often tmpfs/special mounts | Tied to Pod and source controller | Size/API limits, permissions/rotations; never use for temp data |

**Pod eviction does not mean "all data was wiped clean"**: Pod-bound `emptyDir` may be cleared on Pod removal, yet PVCs remain per policy; `hostPath`/named volumes retain data; logs may already have shipped externally. Cleanup must match exact sources and lifecycles.

### 2.5. Do Not Confuse Node Image Storage with Registry Storage

Registries store images/manifests/layers remotely; nodes pull them into local image stores. A registry having proper quotas/retention does not stop a node from filling up by pulling many images or keeping old layers. Conversely, kubelet image garbage collection on a node does not delete images from the registry.

Docker build caches on builders are also separate from container runtime writable layers; CI jobs can accumulate large caches requiring independent quotas/GC. In DevSecOps, caches also carry supply-chain and secret risks if intermediate layers leak broadly.

## 3. "Disk Full" Spans Bytes, Inodes, and I/O Performance

### 3.1. Capacity in Bytes

A filesystem has total capacity, used bytes, and available capacity. **Available** space for processes is often less than total free space due to reserved blocks, quotas, snapshots, or filesystem metadata. `df -h` reports the state of the mounted filesystem it checks, yet may not reflect quotas on a remote PVC or a cgroup/tenant if quotas are enforced at another layer.

### 3.2. Inodes: Out of File Slots Despite Free Bytes

An application creating vast numbers of tiny files can exhaust inodes (or equivalent metadata quotas), triggering `ENOSPC` even when disk bytes remain free. Monitor both:

~~~sh
# READ-ONLY, on an authorized lab machine/container.
df -h /tmp
df -i /tmp
~~~

`df -h` shows byte capacity; `df -i` shows inode usage where the filesystem exposes meaningful inode semantics. Never predict inode pressure on a mounted PVC from `df -i /` when mounts differ.

### 3.3. Disk Size Does Not Equal Throughput or IOPS

A 10Gi volume can fill in minutes, yet even holding just 200Mi of data, a continuous read/write workload can saturate the backend:

- **Capacity:** stored and available bytes.
- **Bandwidth:** bytes read/written per second (MiB/s).
- **IOPS:** read/write operations per second.
- **Latency/queue depth:** operation completion time and pending I/O depth.

`limits.ephemeral-storage: 1Gi` in Kubernetes does not automatically enforce a hard IOPS/throughput cap on the filesystem. Storage QoS/cgroup I/O, CSI/backend throttling, and node-pool isolation are distinct mechanisms depending on the platform.

### 3.4. Filesystem Quotas and Kubelet Eviction Are Different Mechanisms

A **filesystem quota** (such as project quotas when supported and configured to enforce) can reject writes at the limit inside the filesystem. **Kubernetes local ephemeral-storage limits** are typically polled by kubelet, which **evicts the Pod** if usage exceeds the limit; never assume writes fail instantaneously at the exact 1Gi byte.

Some kubelet tracking modes can use project quotas to **measure usage** more accurately, yet enabling quota-based monitoring alone **does not automatically enforce direct filesystem hard write caps**.

### 3.5. "Deleted File" May Not Immediately Free Space

When a process still holds an open file descriptor to an unlinked file, storage blocks can stay occupied until that file descriptor closes (depending on filesystem/semantics). Periodic directory scans may stop seeing the deleted file, so kubelet local ephemeral accounting via directory scanning can **miss deleted-but-open files**; quota-based monitoring improves accounting in supporting setups.

Safe investigation:

1. Cross-check `df`, `du`, inode metrics, and live file listings.
2. If policy permits, identify open-deleted files via host/process telemetry.
3. Never delete or truncate arbitrary file descriptors in production based on internet hacks.
4. Coordinate with the application owner to close/restart the process **in a controlled way** after preserving evidence and assessing impact.
5. Re-check filesystem usage and verify no unbounded write source remains.

### 3.6. Quotas Do Not Eliminate Capacity Planning

Suppose 20 Pods are each allowed up to 2Gi of ephemeral disk: the **theoretical max** is 40Gi. If a node only has 25Gi allocatable/usable for workloads after reservations, you cannot assume all Pods physically get 2Gi. Requests, node placement, active image caches, logs, DaemonSets, and host reservations must all be accounted for.

Likewise, PVC limits do not replace `nodefs` capacity. A Pod with a large PVC may use little local node disk yet saturate backend I/O throughput or snapshot quotas.

## 4. Local Ephemeral Storage Mechanics in Kubernetes

### 4.1. Container Requests/Limits for `ephemeral-storage`

Kubernetes supports the `ephemeral-storage` resource to express local ephemeral storage usage per kubelet capabilities and node layout:

~~~yaml
resources:
  requests:
    ephemeral-storage: 256Mi
  limits:
    ephemeral-storage: 1Gi
~~~

**Requests** guide the scheduler when placing Pods against node local ephemeral allocatable accounting. **Limits** give kubelet thresholds to evaluate usage and evict Pods/containers per local storage resource management design. They do not carve out a dedicated hard block-device partition for the Pod and do not cap PVC/backend disks.

### 4.2. What Is Normally Counted?

In a kubelet setup supporting local ephemeral storage tracking:

- Container **writable layers**.
- Container **stdout/stderr logs** managed by runtime/kubelet.
- Disk-backed `emptyDir` volumes.

However, exact accounting depends on **node filesystem layout, runtime storage driver, kubelet mode (directory scanning vs. quota-based monitoring), mount topology**, and version. For instance, if runtime logs/layers sit on a separate filesystem not tracked by kubelet, measurements and enforcement may not behave as expected. Verify via actual metrics and node-pool tests rather than trusting YAML fields alone.

### 4.3. Pod-Level Calculations to Remember

Kubelet may evaluate:

- Writable layer + log usage against per-container `ephemeral-storage` limits if declared.
- Total Pod local ephemeral storage usage—including disk-backed emptyDirs and containers—against the **sum of container ephemeral limits** per Kubernetes semantics.
- Individual `emptyDir.sizeLimit` caps for volumes.
- Node disk pressure/eviction thresholds independently of those Pod limits.

This means a disk-backed `emptyDir` can push the **Pod** over its aggregate budget even while individual container logs/writable layers look small. A node can also hit `DiskPressure` and evict the Pod **before** the Pod hits its own ephemeral limit.

### 4.4. Kubelet Eviction Differs from Filesystem Write Quotas

If kubelet detects a Pod exceeding its local ephemeral storage limit, it can **evict the Pod** to protect the node. If a node runs low on disk or inodes, kubelet can run image/container garbage collection and evict workloads per policy. **There is no guarantee `ENOSPC` occurs before Pod eviction**, or vice versa; write velocity and polling intervals determine which triggers first.

### 4.5. `Mi`, `Gi` Units and Common Quantity Typos

Kubernetes resource quantities distinguish binary and decimal units:

- `256Mi` = 256 × 2²⁰ = 268,435,456 bytes.
- `1Gi` = 1,073,741,824 bytes.
- `100M` = 100,000,000 bytes.
- **Lowercase `m` means milli-unit**, not megabytes; writing `400m` under `ephemeral-storage` parses as 0.4 bytes under quantity semantics and rounds in accounting—a catastrophic mistake.

In YAML reviews, always require explicit `Mi`/`Gi` for storage and catch accidental copy-pastes of CPU quantities like `500m`.

### 4.6. `ephemeral-storage` Does Not Cover All "Container Disk"

The following **must not** be assumed automatically covered by kubelet local ephemeral limits:

- PVCs and backend network filesystems.
- `hostPath` or direct host-mounted storage depending on configuration.
- Remote object storage/S3 API writes.
- Docker builder caches outside Pod runtime storage accounting.
- Host journald, kubelet logs, or monitoring-agent spools outside Pods.
- Filesystems or volumes with independent quota mechanisms.

Thus if a container writes to `/var/data` backed by a PVC, raising `limits.ephemeral-storage` has no effect on a full-PVC error.

## 5. Disk-Backed `emptyDir`: Temporary Data Tied to Pod Lifecycle

### 5.1. When Should `emptyDir` Be Used?

`emptyDir` suits data that **can be lost when a Pod is deleted or rescheduled**:

- Temporary upload chunks.
- Rebuildable caches.
- Intermediate reports/exports.
- Inter-container scratch space within the same Pod.
- Bounded buffers with explicit cleanup.
- Temporary handoff between an init container and an app container.

The volume is initialized when the Pod is scheduled onto a node, and data inside `emptyDir` normally **survives container restarts within the same Pod**, yet is discarded once the Pod ceases to exist/is removed from the node. It is not persistent storage or a backup.

### 5.2. Disk-Backed `emptyDir` Example

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: temp-writer-lab
  namespace: storage-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/lab/approved-writer@sha256:<DIGEST>
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
          ephemeral-storage: 128Mi
        limits:
          cpu: 250m
          memory: 256Mi
          ephemeral-storage: 512Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work/tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 128Mi
~~~

This manifest is **illustrative only**; the image does not exist. Here writable rootfs is blocked, while the process can write to `/work/tmp` if filesystem ownership and modes allow. `fsGroup` can help grant volume access depending on volume type/runtime, yet actual effect depends on drivers, Pod security context, and image filesystems; verify the real non-root process can write.

### 5.3. Two Limits Exist, and They Are Not Identical

- `emptyDir.sizeLimit: 128Mi` applies to the **scratch volume** per management/measurement mechanics.
- `limits.ephemeral-storage: 512Mi` is the **container/Pod local ephemeral storage** budget covering logs, writable layers, and disk-backed `emptyDir` per accounting rules.

Never just raise scratch `sizeLimit` assuming the Pod automatically gained safe capacity. Account for total volume usage, logs, image stores, and node storage pressure. `sizeLimit` is not necessarily a write-time hard filesystem quota.

### 5.4. `/tmp` Is Not Always an `emptyDir`

In many images, `/tmp` sits inside the container writable layer if no separate mount exists. Enabling `readOnlyRootFilesystem: true` can break apps attempting to create files in `/tmp`. Standard practice is mounting a disk-backed or memory-backed `emptyDir` onto that exact path with proper ownership, capacity, and cleanup.

Volume mount example:

~~~yaml
volumeMounts:
  - name: scratch
    mountPath: /tmp
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 256Mi
~~~

If an application needs multiple writable directories such as `/var/cache/app`, `/run/app`, or `/var/log/app`, map each path to a managed mount. Never remove `readOnlyRootFilesystem` just because you have not inventoried write paths.

### 5.5. Multiple Containers Writing to One Volume

When an app and a sidecar mount the same `emptyDir`:

- Both consume the volume's capacity.
- UID/GID, modes, and `fsGroup` decide who can read/delete which files.
- A compromised sidecar can fill the directory and break the app.
- Sidecar cleanup logic could delete files the app is actively using.
- Pod-level ephemeral limits and volume sizes do not replace per-directory ownership/separation.

One mitigation is creating **per-producer subdirectories** with strict permissions, separating volumes across distinct trust boundaries, and using bounded queues/storage designs. Never treat a single Pod as a security boundary between containers.

### 5.6. Proper Cleanup Requirements

Temporary data must have a defined lifecycle:

1. Create inside a directory private to the workload/tenant.
2. Bound file count, total bytes, and TTL.
3. Generate filenames safely via unique-creation APIs, never from unchecked input paths.
4. Use atomic/write-then-rename when integrity is needed.
5. Close file descriptors promptly after processing.
6. Delete on success, failure, timeout, or graceful Pod shutdown per policy.
7. For crashes, run periodic garbage collection **scoped strictly to app-owned data**.
8. Emit metrics for bytes/files/cleanup failures; never log raw file contents or secrets.

Never assume cleanup hooks always run; processes can OOM, receive `SIGKILL`, or lose their node. Design to tolerate abrupt Pod termination.

## 6. Tmpfs and `emptyDir.medium: Memory`: Avoid Shifting Risk from Disk to RAM

### 6.1. Tmpfs Is an In-Memory Filesystem

Kubernetes:

~~~yaml
volumes:
  - name: fast-temp
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

`medium: Memory` uses tmpfs. Tmpfs data normally counts against the writing container/process's memory cgroup per Linux/runtime semantics; it does not eliminate exhaustion risks and can cause containers to be **`OOMKilled`** even when node `DiskPressure` stays flat.

### 6.2. Example Memory Budget Must Include Tmpfs Data

Suppose an API has:

| Component | Peak |
| --- | ---: |
| Application heap/native | 160Mi |
| Thread stacks & runtime overhead | 28Mi |
| Tmpfs working files | 80Mi |
| Other files/caches charged to cgroup | 20Mi |
| **Illustrative total peak** | **288Mi** |

With a `256Mi` memory limit, the workload risks OOM even though the app heap metric shows only 160Mi. Setting `sizeLimit: 128Mi` on tmpfs with a 256Mi memory limit does not guarantee all 128Mi is usable while the app also needs memory.

### 6.3. Kubelet Storage Accounting Differs from Memory Accounting

**Disk-backed `emptyDir`** affects local ephemeral usage; **memory-backed `emptyDir`** affects memory limits/metrics. When switching a workload from disk to tmpfs to relieve `DiskPressure`, run memory/load tests and update resource requests/limits. Never just flip `medium` and assume risk vanished.

### 6.4. Tmpfs and Secrets

Tmpfs can reduce writing plaintext credentials onto backing disks under certain threat models, yet **does not automatically secure data**: authorized processes/sidecars can still read it; swap may write it depending on host config; logs/core dumps/other backups can capture secrets. For Kubernetes Secrets, use Secret volumes/workload identities, RBAC/mount permissions, and rotation policies; never dump env secrets to `/tmp` thinking that solves security.

### 6.5. Docker Tmpfs Mount

~~~sh
# TEMPLATE: run only in Docker lab with a valid image.
docker run --rm \
  --read-only \
  --memory=256m \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  registry.example.test/lab/approved-app@sha256:<DIGEST>
~~~

Here `64m` bounds the tmpfs mount's capacity per runtime support, while `--memory=256m` bounds the container's memory budget. `noexec` can be added if the app never executes files from `/tmp`, subject to compatibility testing; `nosuid`/`nodev` reduce specific attack surfaces without replacing permission checks or app input validation.

## 7. Docker Writable Layer, Filesystem Quotas, and Volumes

### 7.1. Why Do Many People Wrongly Assume `--memory` Suffices?

Docker `--memory` caps the memory cgroup; it sets no quota on a writable disk layer sitting on the node disk. A container capped at 256Mi RAM can still write an ever-growing file on a writable mount if the host sets no separate storage quota and space remains.

### 7.2. Read-Only Root Filesystem Is a Useful Baseline

Illustrative Docker command:

~~~sh
# LAB ONLY; placeholder image digest does not exist.
docker run --rm \
  --name storage-reader-lab \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --memory=256m \
  --pids-limit=128 \
  --cpus=0.5 \
  registry.example.test/lab/approved-app@sha256:<DIGEST>
~~~

`--read-only` makes the root filesystem read-only while `/tmp` gets a separately bounded writable mount. This reduces ad-hoc file writes across unexpected rootfs paths and eliminates one persistence layer inside rootfs, yet does not block writes to writable volumes, network storage, or stdout/stderr logs.

### 7.3. `--storage-opt size` Is Not Universal

On **some** storage drivers and backing filesystems, Docker supports capping writable-layer size with `--storage-opt size=...`, for example:

~~~sh
# REFERENCE SYNTAX ONLY; DO NOT RUN WITHOUT CHECKING DRIVER/FS.
docker run --rm \
  --storage-opt size=1G \
  registry.example.test/lab/approved-app@sha256:<DIGEST>
~~~

Support depends on the Docker storage driver (such as `overlay2` backed by properly configured XFS project quotas in certain setups), filesystem, daemon, rootless mode, and OS. Where unsupported, the command may fail or the limit fail to take effect. **Never rely on this as a generic cap for Docker volumes, host bind mounts, or Kubernetes ephemeral storage.**

### 7.4. Docker Named Volumes Have Independent Lifecycles

~~~sh
# TEMPLATE: Docker lab only; never touch production volumes.
docker volume create storage-training-data
~~~

Docker named volumes normally outlive container removal (absent explicit cleanup). Data inside does not vanish with `--rm` or read-only rootfs. Volume capacity normally follows the host filesystem/volume-driver/backend quota rather than container writable-layer caps.

**Never run** `docker volume prune` or `docker system prune -a --volumes` on a shared host to free space following a tutorial; it can wipe data/images/caches belonging to other workloads and cause outages.

### 7.5. Bind Mounts and Host Path Risks

~~~text
Host:      /srv/team-a/uploads
Container: /data/uploads
Mode:      read-write
~~~

A non-root container process can still write into a host path per UID/GID mapping, DAC/ACL, LSM, and filesystem permissions. If the host path sits on the same partition as kubelet/runtime logs or system state, heavy writes can impact the entire host. Beyond quotas, **`hostPath`/bind mounts** raise risks of reading/modifying host or cross-workload files. Consider:

- Using managed named/PVC volumes instead of `hostPath` where appropriate.
- Mounting read-only if only reads are needed.
- Enforcing quotas on the exact filesystem/project/tenant.
- Never mounting `/var/run/docker.sock`, container runtime sockets, or host `/` into untrusted apps.
- Monitoring filesystems/inodes and verifying effective UID/GID/SELinux/AppArmor labels.

### 7.6. Inspecting Docker Storage

~~~sh
# Read-only commands on an authorized Docker lab/host.
docker info --format '{{.Driver}}'
docker system df
docker ps --size

# Inspect only lab containers; never print full Config.Env which can hold secrets.
docker inspect --format \
  'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} Driver={{.GraphDriver.Name}}' \
  storage-reader-lab
~~~

`docker system df` estimates image/container/volume/build-cache usage known to the Docker daemon—it is not a complete inventory of host logs, all filesystems, or remote volumes. `docker ps --size` estimates writable-layer usage without counting volumes/logs. Combine host filesystem and app metrics rather than trusting one number.

### 7.7. `docker logs` Does Not Prove Logs Consume No Disk

Docker logs can use various logging drivers: `json-file`, `local`, `journald`, remote logging... Rotation, retention, and node disk impact vary by driver/config. An app continuously writing to stdout can fill Docker logging storage if rotation is missing.

**Never fix this by** directly editing/truncating Docker's internal log files while the daemon manages them; that can corrupt logging state or destroy evidence. Configure log rotation at the Docker daemon/container logging driver level, then measure actual usage and test behavior.

## 8. Docker Compose: Temp Budgets, Logs, and Data Separation

### 8.1. Compose Service with Read-Only Rootfs and tmpfs

~~~yaml
# DOCKER SANDBOX TEMPLATE, contains no real credentials.
services:
  api:
    image: registry.example.test/lab/api@sha256:<APPROVED_DIGEST>
    user: "10001:10001"
    read_only: true
    mem_limit: 256m
    tmpfs:
      - /tmp:size=64m,mode=1777,nosuid,nodev
    pids_limit: 128
    cpus: 0.5
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - internal
networks:
  internal:
    internal: true
~~~

This config demonstrates:

- Read-only rootfs and bounded scratch space per tmpfs/memory semantics.
- Runtime CPU/memory/PID caps, **not substituting for disk filesystem quotas**.
- Docker `json-file` logging configured with `max-size`/`max-file` rotation for this container if supported and enforced by the engine—never assuming total log disk usage is strictly `30Mi` due to metadata/rotation behavior and multiple instances.
- No host `ports` published. This reduces exposure surface without replacing authentication or egress policy.

### 8.2. Persistent `volumes` Need Quotas Outside Compose

A Compose service using a named volume:

~~~yaml
services:
  database:
    image: registry.example.test/lab/db@sha256:<APPROVED_DIGEST>
    volumes:
      - dbdata:/var/lib/db
volumes:
  dbdata: {}
~~~

This volume has no automatic `max-size` and is not capped by the container's `mem_limit`. Identify the volume driver/backend and enforce corresponding filesystem/storage quotas. For real databases, also establish backups, encryption at rest, authentication, permissions, retention, and recovery tests.

### 8.3. Never Treat Compose Config as Enforcement

~~~sh
# Read-only validation in lab workspace.
docker compose config

# If lab containers are running and authorized for inspection.
docker compose ps
docker stats --no-stream
~~~

`docker compose config` validates merged configuration, **not effective quotas**. Different Compose implementations, deployment modes, or storage drivers behave differently; inspect runtime/storage layouts. `config` may expand secrets or env values—never post raw output in public tickets.

### 8.4. Builds in Compose Can Also Fill Builder Storage

Compose `build` generates BuildKit caches, intermediate images, and downloaded dependencies. These reside in builder/daemon storage with a lifecycle distinct from runtime temporary data. A CI runner frequently building PRs requires:

1. Builder workspace/storage quotas.
2. Cache TTL/retention and isolation between untrusted PRs and protected releases.
3. No build secrets leaked into layers/caches/logs.
4. Disk/inode monitoring on builders.
5. Targeted, audited GC; never run global prune on shared runners without verifying ownership.

## 9. Kubernetes Deployment: Scoping Local Storage Properly

### 9.1. Illustrative Manifest with Two Distinct Temporary Areas

~~~yaml
# TEMPLATE FOR SANDBOX NAMESPACE; replace image, resources, paths, and probes.
# Do not apply verbatim to production clusters.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
  namespace: storage-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/lab/report-api@sha256:<APPROVED_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
              ephemeral-storage: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
              ephemeral-storage: 1Gi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: disk-scratch
              mountPath: /work/tmp
            - name: memory-scratch
              mountPath: /run/app
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
      volumes:
        - name: disk-scratch
          emptyDir:
            sizeLimit: 256Mi
        - name: memory-scratch
          emptyDir:
            medium: Memory
            sizeLimit: 64Mi
~~~

**Do not run without a real app image.** Image, `/ready` endpoint, and filesystem ownership must match. `runAsNonRoot`/`fsGroup` do not guarantee every mount is writable across all drivers; verify startup. This template omits network policies, resource quotas, TLS, app auth, secrets, HPA, and node placement.

### 9.2. Reading the Budget Correctly

One replica declares:

| Component | Value | Role |
| --- | --- | --- |
| CPU request/limit | 100m/500m | Scheduling and CPU bandwidth |
| Memory request/limit | 256Mi/512Mi | Scheduling and hard memory ceiling |
| Ephemeral request/limit | 256Mi/1Gi | Local disk scheduling and Pod/container ephemeral budget per kubelet support |
| Disk-backed `emptyDir` | 256Mi | Dedicated scratch volume using local disk |
| Memory-backed `emptyDir` | 64Mi | Tmpfs scratch charged to memory budget |
| Container writable rootfs | Read-only | Reduces unexpected writes into root filesystem |
| Stdout/stderr logs | Collected by runtime/kubelet | Still consumes node storage; needs rotation |

Two replicas **do not share the same `emptyDir`**; each Pod gets its own volumes per lifecycle. Kubelet may use total container limits as the Pod local ephemeral budget, yet never automatically caps a PVC at 1Gi. Account for logs and scratch growing concurrently.

### 9.3. Avoid Routinely Setting `emptyDir sizeLimit` Equal to the Total Ephemeral Limit

If `limits.ephemeral-storage: 1Gi` and `emptyDir.sizeLimit: 1Gi`, the Pod still needs room for logs/writable layers, so it can be evicted earlier if `emptyDir` nears 1Gi. Example budget breakdown:

~~~text
Local ephemeral budget (hypothetical): 1 GiB per container
  Disk emptyDir planned peak:       256 MiB
  Container log planned budget:     128 MiB
  Writable-layer planned budget:    128 MiB
  Burst / accounting headroom:      ~512 MiB

These are planning allocations, not separate automatically enforced quotas.
~~~

Set `sizeLimit` explicitly on `emptyDir`. Log rotation and app cleanup bound the remaining sources. These numbers teach budgeting, not a mandatory baseline for all apps.

### 9.4. Init Containers and Sidecars Also Consume Space

An init container unpacking models or fetching dependencies into `emptyDir` can consume most of the volume before the main app even starts. Log-reading sidecars can create local buffers writing to volumes or stdout. Before setting budgets:

1. Inspect all regular containers, init containers, and sidecars.
2. Identify which containers mount shared volumes.
3. Measure peak temporary usage **during startup**, not only steady state.
4. Account for backend image pulls/unpacking needing separate node storage.
5. Record which paths must survive container restarts vs. disappear on Pod deletion.
6. Verify effective Pod resource accounting on your active Kubernetes version.

### 9.5. Per-Container Limits Differ from Stopping a Tenant Spawning Many Pods

500Mi per Pod looks small, yet 100 Pods can consume nearly 50Gi locally before counting image caches/logs. Apply namespace `ResourceQuota`, RBAC, Pod/Job count limits, node placement, and tenant-level capacity planning.

## 10. `ResourceQuota`, `LimitRange`, and Tenant Policies

### 10.1. `ResourceQuota` for Ephemeral Storage

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-lab-budget
  namespace: storage-lab
spec:
  hard:
    pods: "20"
    requests.cpu: "4"
    requests.memory: 8Gi
    requests.ephemeral-storage: 6Gi
    limits.ephemeral-storage: 12Gi
    persistentvolumeclaims: "6"
    requests.storage: 30Gi
~~~

Explanation:

- `requests.ephemeral-storage` and `limits.ephemeral-storage` enforce aggregate namespace workload quantities per API/admission rules.
- `requests.storage` governs **PVC requested storage**, a separate resource from Pod `ephemeral-storage`.
- `persistentvolumeclaims` caps the number of PVC objects, not backend storage capacity.
- `pods` caps counted Pod objects per API semantics; does not cap temp file counts.
- Quotas do not guarantee nodes always have enough physical free space if requests/placement drift or images/logs fall outside quotas.

Never copy the same quota numbers across all namespaces blindly. CI builds, upload APIs, and databases have vastly different profiles.

### 10.2. `LimitRange` to Enforce Defaults and Prevent Oversized Configs

~~~yaml
# TEMPLATE REQUIRING VERIFICATION AGAINST REAL CLUSTER API/ADMISSION AND POLICIES.
apiVersion: v1
kind: LimitRange
metadata:
  name: container-ephemeral-budget
  namespace: storage-lab
spec:
  limits:
    - type: Container
      min:
        ephemeral-storage: 32Mi
      max:
        ephemeral-storage: 4Gi
      defaultRequest:
        ephemeral-storage: 128Mi
      default:
        ephemeral-storage: 1Gi
~~~

Kubernetes supports `LimitRange` for several resource types, including local ephemeral storage depending on API/kubelet/config. Combined with `ResourceQuota`, inspect **effective defaulted values after admission**, not just Git YAML. If a namespace quota requires requests/limits omitted by an app, admission may default or reject per version/policy.

### 10.3. Why Quotas Do Not Replace Filesystem Enforcement

Suppose a namespace allows 10 Pods totaling 10Gi `limits.ephemeral-storage`. `ResourceQuota` blocks an 11th Pod if over quota, yet **does not govern how each Pod writes files**, does not block `hostPath`/PVC traffic the same way, and does not ensure node storage actually has 10Gi free.

Administrators must combine:

- Scheduler resource requests and node allocatable capacity.
- Kubelet local ephemeral storage tracking/eviction.
- Storage/backend quotas for PVCs and host-mounted filesystems.
- Namespace count/limits and RBAC admission.
- Disk/inode, image cache, and log growth monitoring.

### 10.4. Read-Only Inspection of `ResourceQuota`/`LimitRange`

~~~sh
# Only in namespaces with granted read permissions.
kubectl -n storage-lab get resourcequota
kubectl -n storage-lab describe resourcequota storage-lab-budget
kubectl -n storage-lab get limitrange
kubectl -n storage-lab describe limitrange container-ephemeral-budget
~~~

`used` and `hard` values reflect API-tracked quantities/objects, **not physical byte usage of every file** on nodes. Combine with real usage metrics.

### 10.5. Impact When Quotas Are Set Too Low

Overly tight quotas can block rollouts, HPA scale-outs, or recovery Jobs. A tiny `LimitRange` default ephemeral limit can cause apps to be evicted without any code or payload changes. Before altering quotas:

1. Forecast demand across peaks/replicas.
2. Check canary and failover capacity.
3. Inspect actual defaulted Pod specs.
4. Prepare rollback/exception paths beforehand.
5. Monitor denied admissions and `Pending`/failed Pod creation.

Overly strict policies lacking headroom can self-inflict an availability outage indistinguishable from DoS.

## 11. Persistent Volumes: Capacity/Quotas Differ from Local Ephemeral Storage

### 11.1. PVCs Request Persistent Storage

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: lab-storage
  resources:
    requests:
      storage: 5Gi
~~~

PVC `requests.storage: 5Gi` requests volume capacity via StorageClass/CSI/static PV binding. **Do not confuse** this with a Pod ephemeral budget, nor assume the backend rejects writes at the exact 5Gi byte. Filesystem quotas, block provisioning, filesystem overhead/reserved space, and backend semantics decide effective usable capacity. `ReadWriteOnce` does not mean only one Pod cluster-wide can read/write in every setup; access modes follow node/driver semantics and must match workload design.

### 11.2. Mounting the Volume into the App

~~~yaml
volumes:
  - name: persistent-data
    persistentVolumeClaim:
      claimName: reports-data
containers:
  - name: app
    image: registry.example.test/lab/app@sha256:<DIGEST>
    volumeMounts:
      - name: persistent-data
        mountPath: /data/reports
~~~

This is a Pod spec fragment, not a standalone applyable manifest. When the app writes `/data/reports`, bytes go to the PVC backend rather than the container writable layer at that mount. The app's `limits.ephemeral-storage` does not cap PVC capacity.

### 11.3. Full PVCs Trigger `ENOSPC` Along a Separate Path

If a PVC's backend/filesystem runs out of space:

- File writes/migrations fail.
- Database or application transactions fail or leave partial writes.
- Availability and integrity suffer.
- The Pod may **not** be `Evicted` by local ephemeral limits.
- Node kubelet `DiskPressure` will not necessarily rise for remote/network PVCs.

To diagnose, check mount path, volume ID, CSI driver, capacity, filesystem free bytes/inodes, and backend quotas—not just `df -h /` inside the container.

### 11.4. Expanding PVCs and Operational Impact

PVC volume expansion depends on `StorageClass.allowVolumeExpansion`, CSI/backend support, and filesystem resize behavior. Never patch `spec.resources.requests.storage` in production solely from a tutorial; verify backups/snapshots, approvals, cost, storage quotas, and filesystem resize behavior per runtime/version. Expanding capacity **does not cure retention leaks/unbounded writes**; with unbounded growth, a bigger volume only delays the next outage.

### 11.5. Reclaim Policy and PVC Deletion

When deleting PVCs/Pods, storage fate depends on PV reclaim policy (`Retain`/`Delete`), CSI, and lifecycle controllers. Persistent data **is not automatically securely erased** just because the Pod vanished. Conversely, deleting a PVC backed by a `Delete` PV can trigger backend volume deletion—a data-loss hazard.

Never run:

~~~text
kubectl delete pvc --all
kubectl delete pv --all
rm -rf /data/reports
~~~

in production from an unverified "free space" runbook. Verify owners, backups, legal holds, encryption key lifecycles, and retained data first.

### 11.6. Snapshots, Backups, and Retention

Snapshots/backups consume backend storage independently:

- Snapshots do not necessarily consume full volume size; billed/measured by changed blocks/provider semantics.
- Snapshot retention can keep data "deleted" from the live app filesystem.
- Backup copies can live in object storage in another region/account.
- Encryption/key lifecycles affect restorability and secure deletion.
- A volume within Kubernetes namespace quota can still balloon costs/storage in snapshot buckets/backends.

Retention design must sum **active PVCs + snapshots + backups + replicas**, not merely `df` inside Pods.

### 11.7. CSI Drivers and Filesystem Metrics

Some CSI drivers expose `kubelet_volume_stats_capacity_bytes`/`available_bytes`/`used_bytes` or equivalent volume stats via kubelet. Others lack metrics depending on driver/capabilities/storage type. Missing metrics do not mean a PVC consumes zero space; maintain separate backend/CSI monitoring.

### 11.8. StorageClass and QoS

A 5Gi capacity tells nothing about whether 5Gi provides sufficient **IOPS/throughput** for the app. Cloud block storage, shared filesystems, and local PVs have distinct performance profiles and may need provisioned throughput tiers. A Pod writing high-frequency logs onto a PVC can simultaneously fill capacity and cause I/O contention for sibling Pods on the backend. Evaluate capacity and I/O independently.

## 12. Node Disk Pressure: `nodefs`, `imagefs`, `containerfs`, and Kubelet Eviction

### 12.1. A Node Can Have Multiple Filesystems

A Kubernetes node may use:

- **`nodefs`:** filesystem holding kubelet data, logs, and certain local ephemeral paths per layout.
- **`imagefs`:** dedicated filesystem for container images/read-only layers, when supported/split by the runtime.
- **`containerfs`:** separate filesystem for writable container layers in certain architectures/kubelet/runtime versions.

Not every cluster separates all three filesystems. Kubelet signals and behaviors around `nodefs.available`, `imagefs.available`, `containerfs.available`, free inodes, and garbage collection vary by version and feature support. Before writing a runbook, **verify the actual filesystem layout** rather than assuming paths from another node.

### 12.2. "Node Has Free Disk, Why Still `DiskPressure`?"

Suppose a host has two partitions:

~~~text
/               100Gi, 60Gi free
/var/lib/...      20Gi, 0.5Gi free (runtime/container image storage)
~~~

The second filesystem nearly filling breaks image pulls or writable layer creation even though `df -h /` looks spacious. Conversely, `nodefs` holding logs/emptyDirs can fill while `imagefs` stays healthy. Dashboard "disk" panels must label exact devices/mounts.

### 12.3. How Does Kubelet Handle Storage Pressure?

Per cluster configuration and support, kubelet can:

1. Monitor free bytes/inodes signals on tracked filesystems.
2. Set Node condition `DiskPressure` when thresholds are crossed.
3. Garbage-collect dead containers/unused images per policy.
4. Evict Pods to reclaim storage when needed, ranked by priority, requests, actual usage, and pressure type.
5. Emit `Evicted` events/node conditions so controllers reschedule workloads.

**Never assume you always know which Pod evicts first** from QoS class alone. Storage-pressure eviction ranking requires checking Kubernetes version/eviction policy, Pod Priority, usage vs. requests, and real signals; it differs from memory OOM kills.

### 12.4. Node Image Garbage Collection Is Not an Infinite Fix

Kubelet can garbage-collect unused images at thresholds. However:

- Images referenced by running Pods cannot be arbitrarily deleted.
- Headroom is needed to pull/unpack new images before rollouts complete.
- Pull storms can trigger pressure faster than GC runs.
- Log/temp/PVC writes can grow faster than GC reclaims.
- Nodes with tiny headroom can still suffer outages while kubelet attempts to reclaim.

Capacity/retention policies and monitoring are needed, not merely tweaking one threshold.

### 12.5. Before Tuning Kubelet Eviction Thresholds

Changing `evictionHard`, `evictionSoft`, image GC thresholds, or log rotation is a **node-level change**. It requires SRE/platform review, knowing filesystem signals, reserved capacity, node versions, workload density, and availability impact. Too low triggers churny evictions; too loose lets nodes run out of space before recovery can act.

Never pass `--eviction-hard=...` in a lab lacking isolated nodes. Option names and values depend on kubelet version/config, so never copy generic "standards" without measuring.

### 12.6. `DiskPressure` Can Even Block Investigation

When `nodefs`/`imagefs` runs completely out of space:

- Cannot spawn new containers or debugging Pods.
- Cannot write kubelet/container logs.
- Runtime metadata/CRI operations fail.
- Local-path PVCs sharing the same disk fail too.
- Scheduler/eviction shifts workloads onto other nodes, risking cascading failures.

Ship logs/metrics externally with proper retention; a full node disk is precisely when local telemetry is easiest to lose.

## 13. Log Rotation and Controlling Log Storms

### 13.1. "Writing to stdout" Does Not Mean "Uses No Disk"

Containerized apps write logs to stdout/stderr instead of `/var/log/app.log`. While good practice for platform log collection, log output is still written by the runtime/kubelet onto the host filesystem, buffered, or shipped to collectors. If an app logs an error tens of thousands of times per minute, the node can run out of space **even with a read-only app rootfs**.

### 13.2. Docker Log Drivers and Rotation

Docker supports multiple logging drivers with distinct behaviors:

- `json-file`: writes records to files; requires explicit rotation config. In many Docker setups, `json-file` defaults lack rotation limits unless configured.
- `local`: Docker-managed storage/rotation format with version-dependent defaults, often recommended for local disk retention where compatible.
- `journald`: routes via host journald and follows journald's lifecycle.
- Remote drivers/plugins: buffering, retries, and drop/backpressure behavior can cause disk/memory pressure when the backend is down.

Docker CLI example for a lab container:

~~~sh
# TEMPLATE ONLY; do not run with placeholder image.
docker run --rm \
  --log-driver=json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  registry.example.test/lab/approved-api@sha256:<DIGEST>
~~~

Note: `max-size`/`max-file` are logging-driver-specific options; never assume they work on all drivers. Verify Docker version, valid options, and actual logging behavior. Total disk consumption also includes metadata/rotation overhead, multiple containers, daemon logs, and collector buffers.

### 13.3. Kubernetes Log Rotation

Kubelet manages container log rotation via settings such as `containerLogMaxSize` and `containerLogMaxFiles` depending on kubelet config/version. These are node-level policies, **not inside Pod `resources.limits.ephemeral-storage` as a "single log file cap"**.

Strategy:

1. Emit structured app logs without secrets/PII.
2. Reduce duplicate log frequency via sampling/deduplication.
3. Have kubelet/runtime rotate logs to bound local disk usage.
4. Have collectors forward logs to backends with rate/retention/quotas.
5. Alert on log write rates and errors, not only total used bytes.
6. When the backend is unreachable, use bounded buffers with explicit drop/backpressure policies.

**Key technical fact:** max log file count and max size per file do not automatically cap total workload storage across multiple containers, other logs, `emptyDir`, image stores, and buffered queues.

### 13.4. Logging Storms Often Stem from Liveness Probes and Retries

An app failing DB connections can log a stack trace on **every retry**, failing health probes trigger restart loops, Pods emit more logs, and downstream systems take more connection floods. Raising log quotas leaves the incident unbroken.

Root causes to fix include:

- Exponential backoff with jitter and retry budgets.
- Circuit breakers/bounded queues.
- Properly tuned health/startup probe states and timings.
- Log suppression/deduplication avoiding sensitive data.
- Concurrency caps on requests/jobs.
- Dependency capacity/recovery.

### 13.5. Why Never Directly Delete Active Runtime Log Files?

Deleting a file still held open by a process/runtime may not return blocks to the filesystem while the file descriptor remains open. Directly touching files managed by kubelet/container runtime can break log rotation, lose forensic evidence, or disrupt the daemon. Rely on policy-native rotation, fix log sources, and perform controlled restarts when needed.

### 13.6. Distinguish Audit Logs from Debug Logs

Never blindly disable all logging during `DiskPressure` without assessing security impact:

| Log Type | Value | Appropriate Volume Reduction |
| --- | --- | --- |
| Application debug | Development diagnostics | Disable in production or targeted sampling |
| Error logs | Root-cause detection | Deduplicate, rate-limit per error fingerprint |
| Access logs | Abuse detection/request tracing | Policy-driven structured sampling/retention |
| Security/audit events | Access and change investigation | Ship early to immutable/managed backend; retain per compliance |
| Metrics collector logs | Telemetry health | Appropriate log level, bounded local buffer |

Log reduction must preserve **traceability of malicious behavior and audit obligations**; never turn "fixing disk full" into erasing evidence.

## 14. Temporary Data: Access Permissions, Paths, and Lifecycles

### 14.1. Temporary Data Can Be Sensitive

`/tmp` or `emptyDir` may hold:

- Uploaded files not yet malware-scanned.
- Extracted archives and intermediate contents.
- PDFs/reports containing personal data.
- Tokens accidentally written by apps to files.
- Job states or private source artifacts.

Though temporary, it remains data requiring confidentiality/integrity/retention classification. If logs or core dumps capture paths/file contents, sensitive data can outlive the Pod.

### 14.2. Creating Temporary Files Safely

Never build predictable filenames by directly concatenating client-controlled input into paths:

~~~python
# ANTI-PATTERN: unchecked path can escape intended directory.
def unsafe_tmp_path(root, supplied_filename):
    return root + "/" + supplied_filename
~~~

A safer pattern in Python uses the standard library to create unique directories/files with restrictive modes, bounding size and ensuring cleanup:

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

# Example only; run in lab with /work/tmp as a granted writable mount.
root = Path("/work/tmp")
with TemporaryDirectory(prefix="upload-", dir=root) as temp_dir:
    target = Path(temp_dir) / "content.bin"
    # Input data has already been size-bounded by the application.
    data = b"lab-data"
    if len(data) > 1024 * 1024:
        raise ValueError("payload too large")
    with target.open("xb") as f:
        f.write(data)
    # Process data per policy; never execute uploaded contents.
# TemporaryDirectory auto-cleans upon normal exit from context.
~~~

Production also requires guardrails for **streaming uploads**: the snippet above holds `data` in memory already and cannot stop an attacker streaming endlessly before the check. Enforce bounds at gateways, middleware, and streaming read loops alongside concurrent upload limits; never trust client-supplied HTTP `Content-Length` alone.

### 14.3. Preventing Path Traversal and Symlink Races

Never take client paths and write directly into root/temporary volumes:

~~~text
Input path: ../../other-tenant/secret.json
Naive app: /work/tmp + input
=> Can escape intended scope if validation is missing.
~~~

When handling client filenames:

- Use server-generated opaque IDs instead of client filenames in storage paths.
- Canonicalize and check containment, guarding against TOCTOU/symlink attacks.
- Use OS APIs with appropriate flags (`O_NOFOLLOW`, constrained `openat2` where supported) when attackers can alter directories; never rely solely on string prefixes.
- Permission directories by UID/GID and tenant, avoiding unchecked shared world-writable paths.
- Never follow symlinks/hard links controlled by untrusted producers to write sensitive data.
- Block archive entries with absolute paths, `..`, symlinks, or device files per threat model.

"Disk full" and "overwriting wrong files" often go hand in hand in archive/upload handling; byte quotas do not replace filesystem traversal defenses.

### 14.4. Bound Uploads Before Writing

An API may need multiple layers:

1. Gateway/Ingress `max request body size`.
2. Authentication and per-user/per-tenant byte quotas.
3. Streaming reads counting **actual bytes**, not just client headers.
4. Concurrency limits and timeouts.
5. Content type/schema/signature validation and malware scanning where suitable.
6. Archive decompression ratio, max entries, max extracted bytes, and max recursion depth.
7. Per-operation disk budget + free-space safety checks.
8. Cleanup on success/failure/cancellation, including a background sweeper.

Pod disk quotas act as the last line of defense, yet the app should return **413/429/507 or proper error codes** cleanly instead of letting nodes evict Pods and disrupt all users.

### 14.5. Durability and Atomic Writes

For valuable data:

- Write temp files on the same filesystem if atomic rename per filesystem semantics is required.
- When durability is required, use proper flush/fsync and backend guarantees, not rename alone.
- Never assume atomic rename works across two mounts/filesystems.
- Check return values and handle `ENOSPC`/`EDQUOT`/`EIO`.
- Never delete the old file before verifying the new file is complete.
- For PVCs/databases, use transactional storage/backup designs.

Never confuse **temp disk** (disposable) with **critical data staging** (needs atomicity/durability). Putting critical staging on the wrong storage type loses data on Pod eviction.

### 14.6. Minimize Privileges to Limit Blast Radius

- Run processes non-root with consistent UID/GID.
- Read-only rootfs where supported by the app.
- Separate writable mounts at exact paths with strict sizes and permissions.
- Never mount host `/var/lib/kubelet`, Docker socket, or root filesystem.
- Separate tenants by namespace/storage owner.
- Avoid sharing one `emptyDir` between an app and an untrusted sidecar unless required.
- For PVCs, enforce proper access modes, filesystem ACLs/permissions, and backend encryption/quotas.

Storage permission controls and capacity controls reinforce each other: a process with overly broad write rights remains dangerous even under a 1Gi quota because it can **delete/corrupt critical data within that 1Gi**.

## 15. Observing Space Usage: Choosing the Right Metrics and Paths

### 15.1. Telemetry Layers

| Layer | What to Watch | What Is Not Automatically Proven |
| --- | --- | --- |
| Application | Temp bytes/files, uploads/s, cleanup failures, queued jobs | Node free bytes, image store usage |
| Container rootfs/logs | Writable-layer/log bytes, image sizes, log write rate | PVC capacity, all host logs |
| Pod ephemeral | Kubelet local ephemeral storage usage if supported | Coverage of `hostPath`/PVC/tmpfs memory |
| Node filesystems | `nodefs`/`imagefs`/`containerfs` free bytes/inodes, pressure | Remote/backend filesystems |
| PVC/CSI | Used/capacity/available, volume errors, backend limits | Container log/`emptyDir` usage |
| Storage backend | IOPS, bandwidth, latency, snapshots, quotas/cost | Which app code path caused growth |
| Security/audit | Actors, APIs/paths, image digests, deployment changes | Causes if logs were lost |

**A dashboard showing "Disk: 70%" is insufficient** without knowing which filesystem, bytes vs. inodes, owner, timestamps, growth rate, and workload correlation.

### 15.2. Safe Kubernetes Commands

~~~sh
# READ-ONLY in authorized namespaces/nodes.
kubectl -n storage-lab get pods -o wide
kubectl -n storage-lab describe pod <LAB_POD_NAME>
kubectl -n storage-lab get pvc
kubectl -n storage-lab describe pvc <LAB_PVC_NAME>
kubectl describe node <LAB_NODE_NAME>
~~~

In the output:

- `describe pod` shows eviction events, container termination reasons, and resource declarations.
- `describe node` shows Node conditions (`DiskPressure`), allocatable/capacity, and events.
- `describe pvc` shows storage request/status/capacity, binding, and CSI details.
- Pod YAML contains no real-time file usage metrics; external telemetry is needed.

Commands work only within granted RBAC without creating or modifying objects. Never paste raw application env/Secret values into public tickets.

### 15.3. Common Prometheus Metrics

Depending on kubelet/cAdvisor/node-exporter/CSI driver versions:

- `node_filesystem_avail_bytes`, `node_filesystem_size_bytes`: available/total capacity per mount/device.
- `node_filesystem_files_free`, `node_filesystem_files`: free/total inodes if exported.
- `container_fs_usage_bytes`: per-container filesystem usage where measured by cAdvisor, checking labels/scope carefully.
- `kubelet_volume_stats_used_bytes`/`capacity_bytes`/`available_bytes`: PVC/volume stats provided by CSI/kubelet.
- Kubelet eviction metrics and Kubernetes Pod events/Node conditions.
- Custom app metrics: `temp_files_bytes`, `temp_files_total`, `upload_bytes_total`, `cleanup_failures_total` (illustrative names, **not built-in standard metrics**).

Never write an alert assuming a cluster definitely exposes a given metric. Verify exporters, labels, filesystem mappings, scrape intervals, and coverage. Alert separately on missing data rather than treating missing series as zero usage.

### 15.4. Tracking Growth Rate

Suppose:

~~~text
09:00 /work/tmp = 100Mi
09:10 /work/tmp = 300Mi
09:20 /work/tmp = 500Mi
~~~

Average growth is ~20Mi/minute. With a 1Gi threshold and linear growth, time to full is ~26 minutes from 09:20 in a simplified model. Bursts, concurrent jobs, cleanup cycles, and filesystem overhead shift forecasts. Alert on **rate of change + headroom + SLO**, not just static 95% capacity.

### 15.5. Pressure Signals Differ from Individual Pod Usage

A Pod can have low local ephemeral usage while the node shows `DiskPressure=True` due to:

- Other images/unused layers.
- Host journald, kubelet logs, collector spools.
- Other Pods using disk-backed `emptyDir`/logs.
- Build caches or volumes sharing the same filesystem.
- Exhausted inodes.
- Partitioned storage layouts where one dedicated filesystem filled up.

Inspect the exact node filesystem reporting pressure and correlate with Pod/daemon usage. Never blindly evict small Pods when host image caches or another agent caused it.

### 15.6. Measuring Paths Conservatively

Inside an authorized lab container/VM:

~~~sh
# READ-ONLY; each path must be a known separate mount.
df -h /work/tmp
df -i /work/tmp
du -sh /work/tmp

# Inspect filesystem/mount type if tool is available.
mount | grep '/work/tmp'
~~~

`du` sums visible files in a directory tree whereas `df` reports filesystem block accounting; they need not match due to sibling files, reservations, sparse files, snapshots, and deleted-but-open files. On large filesystems, `du` causes heavy I/O; never run deep host-wide scans during peak hours.

### 15.7. SLOs for Disk Pressure

Meaningful targets include:

- Minimum headroom preserved for image pulls/rollouts even at peak.
- Log rotation/retry buffers stay within budget if the logging backend goes down for the expected outage window.
- Pod `Evicted` rate from local storage stays below organizational thresholds.
- Time from disk growth detection to owner triage.
- Zero orphaned temporary data beyond published TTLs.
- PVC capacity forecasting and tested restores/expansions for stateful services.
- Inode monitoring covering filesystems with many small files.

No single target fits every workload: batch jobs, APIs, databases, and untrusted CI have distinct risk/capacity profiles.

## 16. Capacity Design and Application Storage Budgeting

### 16.1. Budgeting Each Data Source

A report-generation API needs:

| Item | Illustrative Measured P95/Peak | Proposed Planning Budget |
| --- | ---: | ---: |
| In-flight temp files | 120Mi / 240Mi | 320Mi |
| Container logs | 30Mi / 60Mi | 128Mi |
| Writable layer/small cache | 20Mi / 50Mi | 128Mi |
| Other overhead/headroom | Incomplete | 448Mi |
| **Illustrative total Pod ephemeral budget** | — | **1024Mi = 1Gi** |

This is a **planning allocation**, not four separate quotas enforced by Kubernetes. If `emptyDir.sizeLimit` is 320Mi, runtime logs can still grow; hitting the 1Gi hard ceiling can evict the Pod per kubelet accounting. Measure startup, batch peaks, and sidecars/background jobs when sizing.

### 16.2. Scaling from One Pod to an Entire Deployment

Suppose `12` replicas, each with Pod local ephemeral limit `1Gi` and request `256Mi`:

\[
12 \times 256\text{ MiB} = 3072\text{ MiB} = 3\text{ GiB requests}
\]

\[
12 \times 1\text{ GiB} = 12\text{ GiB total limits}
\]

**Meaning:** the scheduler evaluates effective requests/constraints without pre-allocating 12Gi physically; if all Pods near their limits simultaneously, the node pool needs adequate headroom. HPA scaling from 12 to 30 Pods yields **30Gi theoretical total limits**, before counting logs, image pulls, old Pods during rolling updates, DaemonSets, and system services.

### 16.3. Rollouts Can Temporarily Double Storage Usage

Kubernetes Deployment rolling updates run old and new ReplicaSets concurrently per `maxSurge`/`maxUnavailable`, causing:

- Extra Pods simultaneously creating logs/emptyDirs.
- Nodes pulling new images and unpacking layers before old images are GC'd.
- Pre-warmed caches in new Pods consuming extra local disk.
- Applications temporarily caching multi-version uploads.
- Rollbacks needing old images/layers kept available and space for old Pods.

Capacity reviews must use **peak rollout/failover**, not steady-state replica counts alone. A node with 5Gi free may fail to pull a 3Gi image and start new batch Pods.

### 16.4. Estimating Node Capacity Beyond `df -h`

A node has a nominal 100Gi local disk, yet:

~~~text
Root/system reserved + filesystem overhead: 15Gi
Image store active/rollback releases:       25Gi
Kubelet/runtime logs & state baseline:       10Gi
DaemonSets/agents/host buffering:             5Gi
Headroom for pressure/rollouts:              15Gi
Remaining planning capacity:                 30Gi
~~~

These numbers are strictly hypothetical; reality depends on disk partitioning (`nodefs`/`imagefs`), filesystem size/inodes, registry image sizes, local CSI volumes, and cluster autoscaler behavior. Never treat this subtraction as an exact universal formula; it illustrates **accounting for known consumers** rather than trusting nominal total capacity.

### 16.5. Time to Disk Exhaustion

A volume currently has 2Gi remaining, temp data grows at an average 50Mi/minute with **no cleanup**:

\[
\text{Minutes to full} \approx \frac{2048\text{ MiB}}{50\text{ MiB/min}} = 40.96\text{ minutes}
\]

However, bursts, concurrent log growth, or non-zero node eviction thresholds mean alerts must fire **much earlier** than this value. An app might need to shed requests at 20% free space to preserve rollback/backup capability per business SLO.

### 16.6. Budgeting Inodes Separately

If each request creates 200 temporary files and one Pod handles 100 concurrent requests, peak usage is **20,000 files** from that workload alone, excluding logs/caches/metadata. On a filesystem with 100,000 free inodes at peak, modest concurrency shifts can trigger pressure. Never assume average file sizes imply ample inodes; measure file counts and inode availability on the real filesystem.

### 16.7. Trade-Offs Between Quotas and Availability

| Design | Strengths | Risks/Conditions |
| --- | --- | --- |
| Tight local ephemeral limits | Stops Pods from hogging node storage per kubelet support | Pods easily evicted on legitimate traffic spikes |
| Small disk `emptyDir` | Bounds a single scratch region | App errors/evicts on unbounded files/temps |
| Tmpfs instead of disk `emptyDir` | Reduces node disk writes; potentially faster I/O | Raises memory/OOM risk |
| PVC for important data | Lifecycle/backups/CSI | Backend quotas, data loss/cost, and I/O contention |
| Object storage for uploads | Reduces local persistence | Egress, identity, consistency, cost, and retry buffers |
| Read-only rootfs + named writable mounts | Shrinks write surface; clarifies paths | Compatibility/permissions; writable mounts can still fill |
| Log rotation/sampling | Mitigates log storms and preserves headroom | Misconfiguration can lose forensic evidence |

No single quota value fits all workloads. Security reviewers must weigh traffic profiles, attack prerequisites, data sensitivity, recovery time, and SLOs.

## 17. Ten Classic Scenarios Causing Disk Exhaustion or Data Loss

All scenarios are hypothetical for defensive analysis. Never attack endpoints or try crashing filesystems.

### 17.1. Scenario A — Unbounded Uploads

**Context:** An API accepts multipart uploads, streaming files into `/tmp/upload-*` in the writable layer before validation. No max body size, per-tenant quota, or post-timeout cleanup exists.

**Risk:** Any actor permitted to send requests can consume node disk until the Pod is evicted or the filesystem fills. Files can linger in temp paths if the app crashes.

**Fix:** Cap actual streamed bytes, concurrent uploads, timeouts/rate limits; move staging to a bounded `emptyDir`, clean up on abort, use unique temp files, and monitor. Pod quotas are the final backstop, not a substitute for input validation.

### 17.2. Scenario B — Zip Bomb / Decompression Amplification

**Context:** Small archives are extracted into `emptyDir`; the app checks neither entry count nor expanded size.

**Risk:** Massive bytes/files spawn rapidly, exhausting disk/inodes/CPU. Switching temp to tmpfs swaps `DiskPressure` for OOM.

**Fix:** Enforce max expanded bytes, max entry counts, recursion depth, path traversal/symlink checks, execution time, and concurrent extraction limits; never extract untrusted data with host privileges.

### 17.3. Scenario C — Log Storm and Unreachable Collector

**Context:** Workers retry DB failures in a tight loop, logging stack traces each time; a logging backend outage makes the collector spool to local disk.

**Risk:** Even with read-only rootfs, runtime logs and collector spools grow; multiple Pods fill `nodefs`. Telemetry can be lost when the node hits `DiskPressure`.

**Fix:** Bounded retries, log sampling, rotation on both runtime and collector, bounded remote buffering policies, growth-rate alerts, and preserving audit logs.

### 17.4. Scenario D — Job Creating Many Small Files

**Context:** A batch job writes every record as a tiny JSON file inside `/work/tmp`.

**Risk:** Inode exhaustion triggers `ENOSPC` long before byte capacity fills; image pulls and sibling jobs suffer.

**Fix:** Aggregate/batch files, enforce cleanup/retention, monitor inode usage, cap files per request/job, and avoid reckless sweeps on shared hosts.

### 17.5. Scenario E — Uncleaned Docker Volumes

**Context:** CI creates a named volume per PR. Containers exit with `--rm` after tests, yet named volumes remain behind.

**Risk:** Disk used by Docker volumes climbs with PR count; `docker system df` shows volume bloat despite low container counts.

**Fix:** Track ownership/labels and TTLs in CI, clean up only volumes created by that job, never run `docker volume prune` on shared daemons; isolate caches/runners.

### 17.6. Scenario F — Database PVC Full While Pod Ephemeral Looks Fine

**Context:** A database writes to a 20Gi PVC without retention or archiving. `limits.ephemeral-storage: 1Gi` is untouched.

**Risk:** The database returns `ENOSPC`, halting writes, failing transactions, and potentially needing restores. The Pod is not necessarily `Evicted` because the failure is in persistent storage.

**Fix:** PVC/backend capacity alerts, DB retention/compaction, backups/snapshots, CSI-governed expansion, and transaction integrity tests. Never raise Pod ephemeral limits as a mismatched fix.

### 17.7. Scenario G — `hostPath` in a Privileged Pod Filling the Node

**Context:** A job writes to a `hostPath` sharing a partition with kubelet/runtime logs. It has broad write access and no host filesystem quota.

**Risk:** `nodefs` fills, impacting many workloads. If the Pod is also privileged/holds host capabilities, security impact goes beyond resource exhaustion.

**Fix:** Remove unneeded `hostPath`, use managed `emptyDir`/PVCs, minimize Linux/RBAC privileges, isolate node pools, and enforce filesystem quotas/monitoring.

### 17.8. Scenario H — Deleted-but-Open Files Mask Real Usage

**Context:** An app deletes a huge log/temp file while keeping the file descriptor open. Directory `du` drops, yet `df` does not reclaim free bytes.

**Risk:** Operators assume cleanup succeeded while the filesystem keeps running out of space; kubelet directory-scanning metrics can undercount.

**Fix:** Identify open descriptors safely in authorized lab/host contexts, perform controlled service close/restarts, fix app flush/close bugs, and choose accurate per-filesystem monitoring.

### 17.9. Scenario I — Pulling Many Large Images During Rollout

**Context:** New Pods need multi-gigabyte images while node storage has only a few GiB free. Image GC lacks enough unused images to reclaim.

**Risk:** `ImagePullBackOff`/unpack errors, stalled rollouts, disk pressure, and loss of rollback room.

**Fix:** Shrink images/multi-stage builds, pin approved digests, manage image lifecycles, plan node capacity and rolling-update surges, and standardize registry caching; never manually delete running images.

### 17.10. Scenario J — Raising Quotas to Fix Full Disk Without Fixing Write Source

**Context:** Support keeps bumping PVC/`emptyDir` limits as a job saves unbounded history.

**Risk:** Issue recurs, costs climb, logs/backups bloat, and recovery slows down.

**Fix:** Separate retained vs. ephemeral data, enforce TTLs/compaction, per-tenant quotas, clear owners, tests, and growth-rate alerts; expansion is only a conditional mitigation.

### 17.11. Cause-and-Action Matrix

| Symptom | Suspected Scope | Immediate Action | Long-Term Fix |
| --- | --- | --- | --- |
| Pod `Evicted` on ephemeral limit | Container logs/writable/`emptyDir` | Curb write source, confirm events, adjust budget if justified | Bounded temp/logs, tests, quotas |
| `DiskPressure` on node | `nodefs`/`imagefs`/`containerfs` | Identify exact mount, coordinated GC/scaling | Node capacity, retention, scheduling |
| `ENOSPC` on `/data` PVC | CSI/backend filesystem | Reduce write rate, check backups/integrity | Retention/expansion/storage quotas |
| Inodes = 0 free | Specific filesystem | Stop creating new files and identify owner | Aggregation/TTL/file-count limits |
| `du` low, `df` high | Open-deleted files/metadata/other paths | Inspect descriptors safely | Fix lifecycle/monitoring |
| `ImagePullBackOff` + low node space | Image/runtime store | Pause rollout adding load, inspect GC/capacity | Image sizing, disk headroom |
| Log ingest backlog | Collector local buffer | Throttle/sample, preserve audits | Buffer TTL/quotas, backend HA |
| Heavy tmpfs writes, `OOMKilled` | Memory cgroup | Reduce temporary RAM usage | Memory sizing, disk vs. tmpfs design |

**Never conclude an attacker solely from `ENOSPC` or `DiskPressure`.** Correlate with deployments, request patterns, source actors, process trees, and runtime alerts.

## 18. Accurate Diagnosis: `ENOSPC`, `EDQUOT`, `Evicted`, and `OOMKilled`

### 18.1. Meaning of Error Messages

| Signal | Description | Does Not Automatically Prove |
| --- | --- | --- |
| `ENOSPC` / "No space left on device" | Cannot create/write because filesystem exhausted blocks/inodes or similar | Node root partition is full, since path may sit on PVC/tmpfs |
| `EDQUOT` / "Disk quota exceeded" | Filesystem/backend quota reached per semantics | Kubelet Pod ephemeral limit was hit |
| Pod `reason: Evicted` | Kubelet evicted Pod per policy/pressure/usage | Container was `OOMKilled` or app lost persistent data |
| Node `DiskPressure=True` | Node crossed threshold per kubelet signals | Every filesystem on the node is full |
| `OOMKilled` | Process/container killed by memory OOM per runtime | Local disk byte exhaustion |
| `ImagePullBackOff` | Kubelet backing off failed image pull | Definitely disk full; could be auth, DNS, TLS, registry, manifest |
| `read-only file system` | Write to read-only filesystem/mount | Out of disk; could be intentional security policy |
| `permission denied` | POSIX DAC/ACL/LSM/volume permissions block write | Quota is full |
| I/O timeout/`EIO` | Storage backend/device/FS operation failed | Cause is capacity; could be network/backend health |

### 18.2. Procedure to Pinpoint a Failing Path

When an app reports "cannot write `/work/tmp/file.bin`":

1. Record exact path, container, and timestamp.
2. Identify the mount at that path: writable layer, disk `emptyDir`, tmpfs, PVC, `hostPath`, or CSI ephemeral.
3. Check permissions/UID/GID and read-only flags first.
4. Inspect corresponding filesystem free bytes, inodes, quotas, and usage.
5. For Pods, read eviction events and node conditions.
6. For PVCs, check CSI/backend capacity/volume errors.
7. For rootfs logs, check runtime/container logging drivers and rotation.
8. Without evidence, mark `UNKNOWN`; never blindly alter limits on the wrong layer.

### 18.3. Why Can `df` and `du` Disagree?

- `df`: filesystem free/used blocks, including data outside the scanned directory.
- `du`: blocks of files/directory entries visible in a subtree.
- Snapshots/CoW filesystems, sparse files, metadata/reservations, and deleted-but-open files cause divergence.
- Overlay mount views cannot simply sum `du` without accounting for shared layers/copy-up.
- Remote filesystems/backends have their own quota/usage semantics.

Discrepancies alone do not prove malware; understand the mount topology.

### 18.4. Distinguishing Read-Only Rootfs Errors from Disk Full

If an app newly enabled `readOnlyRootFilesystem: true` and fails writing `/var/cache/app`, it may simply lack a writable mount. Proper fix:

1. Check if the file truly needs to be written.
2. If yes, choose a permitted temp path with appropriate size/permissions.
3. Mount `emptyDir`/tmpfs per risk/performance.
4. Update app config and test non-root.
5. Keep rootfs read-only; never open broad `hostPath`.

Do not raise `ephemeral-storage` when the real error is a read-only filesystem.

### 18.5. Quota Errors Differ from Inode Errors

`ENOSPC` can come from inodes; `EDQUOT` can come from user/group/project/backend quotas even when filesystem space remains. Remedies depend on scope and identity. An XFS/EXT4 filesystem can enforce user/group/project quotas whose ownership is opaque from Pod/PVC specs. Ask the storage owner for authorized metadata/metrics.

### 18.6. When a Node Has `DiskPressure` Yet a Pod Has Not Hit Its Limit

This is completely possible: `imagefs`/`nodefs` can run low due to **other Pods, host logs, or image caches** while the inspected Pod sits well within budget. Kubelet can evict Pods to protect the node per policy, not solely per-Pod limits. Inspect eviction signals/ranking, requests, and actual usage; never assume an evicted Pod "violated its limit".

## 19. Operational Runbook When Space Runs Out or Kubelet Reports `DiskPressure`

### 19.1. Runbook Objectives

Prioritize availability and data integrity, **never accidentally deleting volumes or forensic evidence**. A disk-full event can coincide with a DoS vulnerability, storage backend outage, CI supply-chain incident, or app bug. SRE, application owners, storage owners, and security teams should coordinate by severity.

### 19.2. Phase 1 — Confirm Source and Scope

1. Record cluster/node/namespace/Pod/container, image digest, time window.
2. Inspect Pod `reason: Evicted`, container termination reason, and node `DiskPressure`.
3. Identify the **actual filesystem or volume**: `nodefs`/`imagefs`/`containerfs`, disk `emptyDir`, tmpfs, PVC, `hostPath`, image store, or logging backend.
4. Distinguish `ENOSPC` (bytes/inodes), `EDQUOT` (quota), read-only filesystem, permission denied, and backend I/O errors.
5. Inspect capacity/inode metrics and **growth rate**, not just point-in-time percentages.
6. Find workloads/processes/log pipelines whose write rates spiked near the incident.
7. Check recent changes: image releases, log levels, upload sizes, scaling, retries, sidecars, storage classes, cloud quotas.
8. Explicitly list unknowns and investigating owners.

### 19.3. Phase 2 — Preserve Evidence and Data Integrity

Before any cleanup:

- Record assets, Pod UIDs, image digests, volume IDs, relevant mounts, and filesystem conditions.
- Preserve logs, metrics, traces, security alerts, and cloud audit IDs under proper access controls.
- If an attack is suspected, retain request origins, auth audits, and process/file metadata per IR playbook.
- Verify whether PVCs contain critical data, database WALs, snapshots, or legal holds.
- Coordinate with storage owners on backups/restores before deleting, resizing, or restarting stateful workloads.
- Never copy raw Secret values, customer documents, or tokens into open tickets.

Never run `rm -rf`, `docker system prune -a --volumes`, or directly delete `/var/lib/kubelet`/runtime directories to "reclaim a few GB" before confirming ownership and consequences.

### 19.4. Phase 3 — Throttle Writes and Isolate Sources

| Cause | Candidate Mitigations | Avoid |
| --- | --- | --- |
| Upload/unzip amplification | Cap body sizes, rate-limit, pause ingestion, bound concurrency | Raising quotas indefinitely while accepting unbounded inputs |
| App log storm | Lower log levels/debug, sample, tune retries | Turning off security audit logging without a plan |
| Collector spool full | Bound queues, restore backend/log shipping | Deleting unpreserved evidence |
| Disk `emptyDir` growing | Stop temp-creating jobs, clean app-owned files | Deleting files belonging to other Jobs or PVCs |
| PVC full | Read-only/degraded mode, curb writes, consider approved expansion | Deleting data/DB WALs without backups |
| Node image store full | Pause pull-heavy rollouts, controlled image GC/capacity | Deleting active images or touching runtime state |
| Inodes exhausted | Halt small-file creation, identify app/volume owner | Creating test files until completely exhausted |
| Open-deleted files | Controlled process close/restart after capturing evidence | Running more `rm` and trusting `du` |
| CI node build cache | Pause untrusted jobs, scoped cache GC | Pruning entire shared builder |

Mitigations can **shift load elsewhere**: adding replicas increases image pulls/logs, moving uploads to PVCs can fill persistent volumes, or moving temp to tmpfs can trigger memory OOMs. Always evaluate two-way impacts.

### 19.5. Phase 4 — Restore Service

Depending on the case:

1. Select nodes/volumes with valid capacity and quotas.
2. Adjust limits/requests if data proves configs were undersized and backends have room.
3. Fix log rotation, job concurrency, and temporary lifecycles.
4. For PVCs, verify backups/snapshots and CSI expansion permissions before resizing.
5. Roll out tested images/configs; use canaries or partial traffic first.
6. Confirm `DiskPressure`, excessive local ephemeral usage, and abnormal OOMs have cleared.
7. Verify data integrity—no partial/corrupt files or unhandled DB transaction failures.
8. Confirm nodes have enough headroom for image pulls, scaling, and rollbacks.

Never equate a restarted Pod with full recovery if critical temporary data was lost or backend databases need repair.

### 19.6. Phase 5 — Root Remediation and Recurrence Prevention

- Place hard limits at the **right layers**: upload/body size, total temp bytes/files, logs, PVC/backends, storage quotas.
- Test disk-full/read-only/tmpfs-OOM behavior in labs alongside app error handling.
- Monitor actual free bytes, inodes, rates, and storage backend health.
- Isolate untrusted CI build caches from production nodes and mount paths.
- Enforce tenant/namespace quotas and Pod/Job count limits.
- Reserve capacity headroom for peak rollouts/rollbacks.
- Govern snapshot/backup retention and legal holds.
- Review UID/GID/LSM, read-only rootfs, Secret mounts, and avoid `hostPath`.
- Codify policies-as-code with owners to catch configuration drift.

### 19.7. When to Trigger a Security Incident?

Coordinate with SOC/IR when observing:

- Unapproved images/binaries/processes alongside log/temp growth.
- Intentional repetitive traffic matching reliable DoS patterns.
- Cryptomining or untrusted PR jobs generating out-of-scope artifacts.
- Path traversal, symlink abuse, or unauthorized `hostPath` usage.
- Secrets/exfiltrated data written into tmp/logs.
- Suspicious log deletion, collector disabling, or IAM/storage policy changes.

A single `No space left on device` line **cannot conclude an attacker**. Reports must state evidence, actors, and confidence levels.

### 19.8. Incident Closure Criteria

Close only with evidence that:

- Write source and affected filesystems/volumes are known.
- Service/SLO/functional checks and data integrity pass.
- Free bytes/inodes, image pulls, kubelet health, and Pod readiness are stable.
- Quotas/rotation/cleanup are active, owned, and monitored.
- Orphaned temporary artifacts follow retention/forensic policies.
- Security was not bypassed by loosening Docker sockets/`hostPath` or disabling admission.
- Postmortem RCA records root cause, corrective actions, deadlines, and regression tests.

## 20. Lab A — Docker: Read-Only Rootfs and Small Bounded tmpfs

### 20.1. Objective

Explore differences between **non-writable rootfs**, **writable tmpfs**, and **Docker logging/volume lifecycles** without filling filesystems. This lab creates only a **1 MiB** dummy file in temp space—never run stress tests or try exceeding limits.

Requires your own Docker sandbox, an **instructor-approved** tools image containing `/bin/sh`, `sleep`, `dd`, and `du`. Never use unverified `:latest` tags; pin a real digest. Without a Docker lab, answer questions from simulated outputs **without running commands**.

### 20.2. Launch the Lab Container

~~~sh
# Run only in Docker sandbox; replace digest with supplied artifact.
LAB_IMAGE="registry.example.test/lab/storage-tools@sha256:<APPROVED_DIGEST>"

docker run -d --rm \
  --name storage-temp-lab \
  --user 10001:10001 \
  --read-only \
  --memory=256m \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  --log-driver=json-file \
  --log-opt max-size=2m \
  --log-opt max-file=2 \
  "$LAB_IMAGE" sh -c 'sleep 600'
~~~

Command is illustrative; verify user ID, `sleep` path, image compatibility, and logging support. If an image fails non-root, fix the **lab image** or mount permissions rather than adding `--privileged`.

### 20.3. Inspect Configuration Before Writing Files

~~~sh
# READ-ONLY, storage-temp-lab container only.
docker inspect --format \
  'ReadOnlyRootfs={{.HostConfig.ReadonlyRootfs}} Memory={{.HostConfig.Memory}}' \
  storage-temp-lab

docker inspect --format '{{json .HostConfig.Tmpfs}}' storage-temp-lab
docker inspect --format '{{json .HostConfig.LogConfig}}' storage-temp-lab
docker stats --no-stream storage-temp-lab
~~~

`HostConfig.Tmpfs` shows tmpfs mounts; depending on Docker API/runtime, details may appear under `Mounts`/`HostConfig.Mounts`, so inspect accordingly. Never dump `Config.Env` as it may contain secrets.

### 20.4. Write Exactly 1 MiB of Dummy Data into `/tmp`

~~~sh
# LAB ONLY: count=1024, bs=1024, total 1 MiB.
docker exec storage-temp-lab sh -c \
  'dd if=/dev/zero of=/tmp/lesson-marker.bin bs=1024 count=1024 2>/dev/null'

# READ-ONLY observation.
docker exec storage-temp-lab sh -c 'du -h /tmp/lesson-marker.bin'
~~~

If the container lacks `dd`, do not install tools into production images; use simulated data. **Never raise `count`/`bs` to try filling tmpfs**. This file sits in tmpfs and counts against kernel/runtime memory accounting, not demonstrating Node disk-backed `emptyDir` limits.

### 20.5. Predict and Explain

| Question | Expected / What to Verify |
| --- | --- |
| Is rootfs writable? | `ReadOnlyRootfs=True`; writing to rootfs outside writable mounts is denied |
| Why is `/tmp` writable? | Because a writable tmpfs mount is attached |
| Where is the 1MiB file counted? | Tmpfs/memory accounting, not a PVC |
| Is the 16m limit a node-wide filesystem quota? | No, scoped to the tmpfs mount |
| Does Docker log driver enforce size rotation? | Inspect `LogConfig`; verify runtime version/options |
| Does `docker stats` memory increase? | Difference observable; timing/metric semantics vary |
| Does this prove the node disk can never fill? | **No**; image caches, logs, volumes, other workloads still exist |

### 20.6. Safe Cleanup

~~~sh
# Only the container just created by this lab, after saving evidence.
docker rm -f storage-temp-lab
~~~

`rm -f` destroys the running container; never apply to others' or production containers. If the lab already exited and `--rm` removed it, "no such container" is normal and not a critical error.

### 20.7. Troubleshooting Exercise

Suppose an app writes to `/var/cache/report` and fails with "read-only file system". What is the right response?

**Guidance:** determine whether the file genuinely needs to be written; if so, mount a budgeted/permissioned writable `emptyDir`/tmpfs and align app paths. Never raise RAM/disk limits while dropping `--read-only`. If the path is a read-only PVC or lacks permissions, fix that mount/permission rather than turning off container protections.

## 21. Lab B — Kubernetes: Reviewing `ephemeral-storage` and `emptyDir`

### 21.1. Practice Prerequisites

Learners have sandbox namespace `storage-lab` and read permissions on Kubernetes objects. Running `apply` or creating Pods requires instructor/platform approval; the exercise can be completed via review/dry-run without modifying the cluster.

### 21.2. Tasks

Based on the Deployment in Section 9, identify:

1. Which path uses disk-backed `emptyDir`?
2. Which path uses tmpfs and consumes memory?
3. Are stdout/stderr logs automatically capped by `emptyDir.sizeLimit`?
4. Does `limits.ephemeral-storage: 1Gi` cap a PVC?
5. Does `readOnlyRootFilesystem: true` block writes to both mounts?
6. When the Pod is deleted, what happens to `emptyDir`?
7. When only a container inside the Pod restarts, is `emptyDir` necessarily deleted?
8. If the API has multiple sidecars writing to the same volume, who accounts for the budget?
9. When using multi-platform Pods, should image digests and platforms be recorded in disk-pressure evidence?
10. How do you prove kubelet actually tracks local ephemeral usage?

### 21.3. Validate YAML Before Deployment

Assume learners save the lab template to `deployment-storage-lab.yaml` **inside their sandbox workspace**:

~~~sh
# Client-side syntax validation only; creates no workload.
kubectl apply --dry-run=client -f deployment-storage-lab.yaml
~~~

Client-side dry-run **does not validate** admission, scheduling, filesystem quotas, kubelet tracking, or runtime mount permissions. If the platform supports server-side dry-run and your account is permitted, run it separately per workflow—still not replacing runtime verification.

### 21.4. Read-Only After Instructor Deploys

~~~sh
# Does not alter Pods.
kubectl -n storage-lab get pods -l app=report-api -o wide
kubectl -n storage-lab get pods -l app=report-api \
  -o custom-columns='POD:.metadata.name,PHASE:.status.phase,NODE:.spec.nodeName'
kubectl -n storage-lab get deployments report-api -o yaml
kubectl -n storage-lab get events --sort-by=.metadata.creationTimestamp
~~~

Deployment YAML can contain env references and topology; never publish publicly. Inspect effective Pod specs/limits because `LimitRange`/admission can default/modify fields from the original file.

### 21.5. Lab Checklist

| Check | Evidence | PASS/FAIL/UNKNOWN |
| --- | --- | --- |
| App container rootfs read-only | Effective `securityContext` | ... |
| Separate disk scratch `/work/tmp` | Pod volumes/mounts | ... |
| Temp volume has `sizeLimit` | `emptyDir.sizeLimit` | ... |
| Memory scratch uses tmpfs | `emptyDir.medium: Memory` | ... |
| App memory budget includes tmpfs | Bounded metrics/load test | ... |
| Local ephemeral request/limit units accurate | `resources.*.ephemeral-storage` | ... |
| Kubelet provides storage metrics | Node/kubelet exporter/config evidence | ... |
| Namespace quotas aligned | `ResourceQuota`/`LimitRange` | ... |
| PVC/`hostPath` scope reviewed | Pod mounts and storage owner | ... |
| On quota breach: eviction or hard error? | `UNKNOWN` until tested | ... |

### 21.6. Exercise Limitations

Never generate huge files to force `Evicted`. On a shared training cluster, inspect **kubelet events from existing workloads** or use Lab D's simulation. Even if an instructor provides a dedicated quota-capped sandbox node, load tests require approval, time/size limits, and supervision; that is not required to complete this lab.

### 21.7. Guided Answer

Disk-backed `emptyDir` counts toward local ephemeral storage; tmpfs counts toward RAM; read-only rootfs does not block writes to mounted volumes. PVCs are not automatically governed by `limits.ephemeral-storage`. `emptyDir` survives container restarts inside the same Pod yet is lost when the Pod lifecycle ends. Kubelet support must be proven via effective metrics/events and node layout; YAML fields alone are not enforcement evidence.

## 22. Lab C — Calculating Disk Budgets and Planning Rollouts

### 22.1. Quantitative Problem

A report-processing service runs on a **2-node** pool. Using hypothetical figures:

- Each node exposes **25Gi** of usable/allocatable local storage for workloads after reserved/system baselines.
- Existing images/layers and host agents on each node consume **8Gi**.
- Each Pod uses disk-backed `emptyDir` peaking at **200Mi**.
- Each Pod uses container logs peaking at **80Mi**.
- Each Pod's writable layer peaks at **40Mi**.
- **16 Pods** run evenly across the two nodes at steady state.
- During rollouts, Pod count can temporarily surge to **20 Pods** (10 Pods/node in a simplified distribution).
- Container `limits.ephemeral-storage` is **1Gi**, request **512Mi**.

Assume one main container per Pod and no local PVCs on the same node; numbers are solely for calculation practice. Real clusters add DaemonSets, image cache pressure, init containers, Pod overhead, topology/taints, and differing storage layouts.

### 22.2. Compute Usage for One Pod

\[
200\text{ MiB} + 80\text{ MiB} + 40\text{ MiB} = 320\text{ MiB}
\]

Each Pod peaks illustratively at 320Mi local ephemeral usage. Against a 1Gi limit, simplified in-Pod headroom:

\[
1024 - 320 = 704\text{ MiB}
\]

This is headroom **relative to the declared limit**, not a physical guarantee, excludes metadata/measurement differences, and shrinks sharply when disk pressure or sidecars appear.

### 22.3. Compute Steady-State and Rollout Totals

Steady state (16 Pods):

\[
16 \times 320\text{ MiB} = 5120\text{ MiB} = 5\text{ GiB}
\]

At 8 Pods/node, per-Pod local ephemeral usage = 2.5Gi per node.

Rollout surge (20 Pods):

\[
20 \times 320\text{ MiB} = 6400\text{ MiB} = 6.25\text{ GiB}
\]

At 10 Pods/node, Pod ephemeral usage = 3.125Gi/node.

Adding 8Gi image/host baseline per node yields an estimated `8 + 3.125 = 11.125Gi` per node during rollout **assuming unchanged baseline**. In practice, new images need extra layer storage and Kubernetes does not guarantee a clean 10/10 split; therefore this result **is not yet enough to declare the rollout safe**.

### 22.4. Compute Total Requests and Limits

Across 20 Pods, total declared ephemeral **requests**:

\[
20 \times 512\text{ MiB} = 10240\text{ MiB} = 10\text{ GiB}
\]

Total declared **limits**:

\[
20 \times 1\text{ GiB} = 20\text{ GiB}
\]

These are logical resource declarations, not actual occupied blocks. If node-pool headroom during peak uploads is thin, **total limits can be overly optimistic**. Measure usage spikes, log bursts, and image pulls too.

### 22.5. Factor In "4Gi New Image per Node"

Suppose the rollout downloads/unpacks **4Gi of extra image layers** per node (unshared with old images); temporarily each node carries:

~~~text
Existing image/host baseline:   8.000 GiB
Rollout image layer increase:   4.000 GiB
10 Pods × 320Mi:               3.125 GiB
Estimated usage:               15.125 GiB
Planning usable budget:        25.000 GiB
Estimated headroom:             9.875 GiB
~~~

In this hypothetical problem, headroom remains. Yet this **never replaces checking per-mount layouts**: `imagefs` might be smaller than `nodefs`; if `imagefs` is only 10Gi, adding 4Gi behaves completely differently. Maintain filesystem inventories and eviction thresholds.

### 22.6. Advanced Questions

1. If 20 Pods schedule 15/5 due to affinity, how much extra local data does the 15-Pod node carry?
2. If 3 Pods log at 10× peak, how does headroom change?
3. If `imagefs`/`nodefs` sit on separate partitions, is a combined 25Gi figure enough to declare safety?
4. Does `emptyDir.sizeLimit: 256Mi` safely cover a 200Mi peak plus bursts?
5. If `emptyDir.medium: Memory` replaces disk, how must memory requests/limits change?
6. Can HPA adding 10 more Pods exhaust the node pool before the scheduler notices real disk pressure?
7. If Pods write into a 20Gi PVC instead of `emptyDir`, which resource leaves the local ephemeral calculation?
8. If free inodes hit 5% while free bytes sit at 40%, how must alert policies adapt?
9. If a Pod is evicted and its controller spawns a replacement Pod, can a pressure loop form?
10. If rollbacks are required, must extra image layers stay budgeted in capacity plans?

### 22.7. Guided Answer

15 Pods on one node use `15 × 320Mi = 4800Mi ≈ 4.6875Gi` local ephemeral, well above 10 Pods/node (3.125Gi). Log bursts and image pulls raise usage further. The scheduler relies on requests/allocatable and does not immediately see every physical usage spike. Alert on both bytes **and inodes**, measure actual storage layers, account for rolling surges, and retain rollback headroom. Switching to PVC/tmpfs shifts capacity models to those exact layers.

## 23. Lab D — Tabletop: Distinguishing Four "Out-of-Space" Incidents

### 23.1. Simulated Data

**Case A:**

~~~text
10:02 Pod report-api-1: reason=Evicted.
10:03 Event: pod ephemeral local storage usage exceeds specified limit.
10:03 emptyDir disk scratch increased after processing oversized uploads.
10:05 Node condition DiskPressure=False.
~~~

**Case B:**

~~~text
11:10 Node node-02: DiskPressure=True.
11:10 imagefs available low; container image pulls fail.
11:12 App Pod ephemeral usage below its own limits.
11:15 Recent deploy pulled large image variants to node-02.
~~~

**Case C:**

~~~text
12:00 Database app write /data/records: ENOSPC.
12:01 /data is PVC mount backed by CSI shared filesystem.
12:01 Pod local ephemeral usage stable; node DiskPressure=False.
12:03 Backend volume reports 100% capacity.
~~~

**Case D:**

~~~text
13:10 App writes temporary file: No space left on device.
13:12 df -h /work/tmp shows plenty free bytes.
13:12 df -i /work/tmp shows 0 free inodes.
13:14 Job created millions of tiny temp files after configuration change.
~~~

All timestamps/outputs are **hypothetical**; never fill filesystems or generate millions of files in practice.

### 23.2. Task

For each case, fill in:

| Field | What to Answer |
| --- | --- |
| Symptom | What was actually observed, at which layer? |
| Root-cause hypothesis | Most likely cause, what evidence is needed to prove it? |
| Scope | Container/Pod/node/CSI volume/storage backend? |
| Risk to other workloads | Does it affect the node or multiple tenants? |
| First safe action | Throttle writes or pause rollout? |
| Evidence | Events, filesystem metrics, logs, image digests, quotas |
| Long-term fix | Bounded uploads/logs/retention/quotas/capacity |
| Verification | What evidence closes the incident? |

### 23.3. Suggested Answers

| Case | Primary Classification | Focus Actions |
| --- | --- | --- |
| A | Pod local ephemeral limit/`emptyDir` | Bound uploads, temp cleanup, size budgets, test app handling |
| B | Node `imagefs` pressure, Pod under own limit | Pause/pace rollouts, valid image GC, node capacity, review image size |
| C | PVC/backend volume full | Throttle/halt writes, verify backups, capacity/retention/CSI expansion |
| D | Inode exhaustion | Halt file creation, safe owner cleanup, file-count caps and inode monitoring |

**Never answer all four with "increase `limits.ephemeral-storage`"**—only Case A directly involves Pod local ephemeral budgets, and even Case A requires fixing the data producer.

### 23.4. Security-Angle Analysis

Suppose Case A occurred after anonymous users sent oversized uploads. It could be abuse, yet lacks sufficient proof alone:

1. Preserve request-rate/time/source-identity evidence per policy.
2. Inspect WAF/auth/rate limits and request body sizes.
3. Separate legitimate upload spikes from intentional patterns.
4. Check whether the app has decompression/path traversal bugs.
5. If compromise is suspected, engage IR and avoid wiping all temp/log data immediately.
6. After containment, fix root cause and monitor recurrence.

### 23.5. Lab D Rubric

| Criterion | Points |
| --- | ---: |
| Distinguishes Pod ephemeral, `imagefs`, PVC, and inodes | 4 |
| Does not over-conclude beyond single event | 2 |
| Safe mitigation preserving data/evidence | 2 |
| Clear fix, verification, and owner | 2 |
| **Total** | **10** |

## 24. Common Misconceptions in Container Storage Protection

| Misconception | Accurate Understanding |
| --- | --- |
| "Containers with a memory limit cannot fill the disk." | Memory cgroups do not automatically cap writable disk layers/PVCs/log files. |
| "Read-only image means the container cannot write any data." | Writable layers, volumes, tmpfs, and stdout logs still depend on mounts. |
| "`readOnlyRootFilesystem: true` blocks all writes to `emptyDir` or PVC." | It makes rootfs read-only, not blocking writable mounts. |
| "`EXPOSE` or image metadata determines the temp directory filesystem." | Runtime mount topology decides where paths write. |
| "`/tmp` is always in RAM." | Can be writable layer, disk `emptyDir`, or tmpfs; inspect mounts. |
| "`emptyDir` always keeps data when a Pod is recreated." | Data is tied to Pod lifetime, not a persistent volume. |
| "Container restarts wipe `emptyDir`." | Data normally survives within the same Pod; Pod deletion/eviction removes it. |
| "`emptyDir.sizeLimit` is a byte-exact hard filesystem quota." | Kubelet measurement/eviction semantics and FS support differ. |
| "`limits.ephemeral-storage: 1Gi` denies writes the instant it touches 1Gi." | Kubelet measures and evicts Pods; not a universal syscall-level cap. |
| "Ephemeral storage limits apply to every mounted filesystem." | PVCs, `hostPath`, and remote backends have separate policies/capacities. |
| "Disk-backed `emptyDir` and tmpfs charge the same resource account." | Disk-backed charges local ephemeral; tmpfs charges memory. |
| "Tmpfs has no quota risks because it's in RAM." | Subject to `sizeLimit`/memory cgroups and can OOM; data remains sensitive. |
| "Tmpfs `sizeLimit: 64Mi` guarantees 64Mi of free RAM." | App heap, native allocations, and other memory share the same budget. |
| "Docker `--storage-opt size=1G` works on every driver/host." | Depends on driver, backing FS, and quota support; never applies to all volumes. |
| "`--rm` deletes a container's named volumes too." | Named volumes have independent lifecycles unlike writable layers. |
| "`docker volume prune` is a harmless cleanup command." | Can delete workload data on shared daemons. |
| "Docker build cache counts toward Pod `ephemeral-storage`." | Builder/daemon storage can be independent of Pod runtime data. |
| "`docker system df` reflects every byte on the host." | Does not necessarily include all logs, host files, CSI/PVCs, or deleted-open files. |
| "Using stdout means the app writes nothing to host disks." | Runtime/kubelet usually store logs on host before/while shipping. |
| "`max-size=10m` always caps total logs at 10MB for the entire Deployment." | Per-driver/container setting; multiple files/instances and overhead add up. |
| "Log rotation fixes infinite retries." | It limits damage; the retry loop/storm root cause must still be fixed. |
| "Deleting an active log immediately frees blocks." | Open file descriptors hold blocks until closed. |
| "`df -h` showing free space means `ENOSPC` is impossible." | Inodes/quotas/reservations/PVC mounts can still trigger errors. |
| "`df` and `du` must match." | Shared layers, open-deleted files, metadata/snapshots, and scopes differ. |
| "`EDQUOT` is identical to kubelet Pod eviction." | `EDQUOT` is a filesystem/backend quota; eviction is kubelet behavior. |
| "Pod `Evicted` means the container hit memory OOM." | Eviction can stem from disk/inode pressure or local ephemeral limits. |
| "Node `DiskPressure=True` means every filesystem is full." | One critical filesystem (`nodefs`/`imagefs`/`containerfs`) crossed a threshold. |
| "A Pod below its ephemeral limit will never be evicted for disk." | Node pressure can evict before the Pod reaches its own limit. |
| "Node has 50Gi free on `/` so separate `imagefs` cannot fill." | `imagefs`/`containerfs` can sit on a separate partition. |
| "Image GC can delete even running images harmlessly." | Running workloads/layers and rollbacks require lifecycle management. |
| "Passing a vulnerability scanner means the app cannot cause disk DoS." | Logic bugs, unbounded uploads, and log storms are not CVE findings. |
| "A 20Gi PVC is automatically capped by Kubernetes `ephemeral-storage`." | PVC capacity/CSI filesystems/quotas are independent. |
| "PVC expansion automatically cures retention/leak bugs." | It only adds space; write sources and retention must still be fixed. |
| "Deleting a Pod securely wipes PVC data." | PVC/PV reclaim policies and backend lifecycles differ. |
| "Snapshots consume zero capacity once the app deletes files." | Backups/snapshots have separate retention/charges holding deleted blocks. |
| "Disk quotas and IOPS throttling are one mechanism." | Capacity, bandwidth, and IOPS are distinct metrics and controllers. |
| "Namespace `ResourceQuota` guarantees nodes cannot hit `DiskPressure`." | Quotas cap declared resources/objects, not node GC/capacity/storage monitoring. |
| "`LimitRange` immediately changes running Pods when edited." | Admission defaults apply to new/modified objects, not retroactively. |
| "Just raise ephemeral limits for all Pods to avoid `Evicted`." | Raises node pressure without fixing log/temp leaks and hurts sibling Pods. |
| "Setting the lowest possible quota is always safer." | Too low causes evictions, retry storms, and availability outages. |
| "No PV data loss is possible if the app uses atomic rename." | Flush/fsync, backend durability, errors, and backups still matter. |
| "Client-named tempfiles carry no path traversal risk." | Path traversal and symlink/hard-link races can overwrite/delete wrong files. |
| "Temporary files definitely self-clean on OOM/kill." | Cleanup hooks may not run; TTL/sweepers/Pod lifecycle design needed. |
| "Moving temp files to a PVC is always safer." | Can turn disposable data into persistent sensitive data and fill PVCs. |
| "`ENOSPC` is proof of an ongoing attack." | Could be a bug, storage quota, or legitimate load; investigate evidence. |
| "`rm -rf /var/lib/kubelet` is a fast fix for `DiskPressure`." | Destroys runtime/kubelet state and erases forensic evidence. |

## 25. Review Questions and Short Answers

**Q1. Why is disk exhaustion a security issue rather than merely operational?**  
Because it can be abused for DoS, impact sibling tenants/workloads, cause log loss, or take down critical services. Limits shrink blast radius without replacing bug fixes or authentication.

**Q2. How does a container writable layer differ from an image layer?**  
Image layers are relatively immutable pulled content; the writable upper layer stores container rootfs modifications when permitted. Writable-layer data is typically lost on container removal/recreate.

**Q3. Why does deleting a file belonging to an image layer not immediately free image storage?**  
Overlay copy-on-write creates whiteout/metadata markers without removing lower-layer contents stored in the node image store.

**Q4. Why does `readOnlyRootFilesystem` not stop logs from filling a node?**  
Stdout/stderr logs are typically saved on the host by the container runtime/kubelet outside the app's writable rootfs; they need separate log rotation/retention.

**Q5. Which sources does kubelet normally measure under local ephemeral storage?**  
Container writable layers, container logs, and disk-backed `emptyDir`, per supported storage layout/tracking mode.

**Q6. Why does `limits.ephemeral-storage: 1Gi` not mean a hard 1Gi write quota on every mount?**  
It is a resource tracked/evicted by kubelet per its semantics; PVCs, `hostPath`, and backend volumes use separate mechanisms, and enforcement depends on node layout.

**Q7. How do `ephemeral-storage` requests and limits differ?**  
Requests drive scheduling/quotas; limits give kubelet thresholds for usage/eviction. Neither reserves a dedicated physical partition for the Pod.

**Q8. What does `emptyDir.sizeLimit` apply to?**  
To one specific `emptyDir` volume. It does not cap logs across all containers or PVCs.

**Q9. Does `emptyDir` data survive a container restart?**  
Normally yes within the same Pod; once the Pod is deleted/evicted and the volume lifecycle ends, data is lost.

**Q10. Why can `emptyDir.medium: Memory` cause OOM?**  
It uses tmpfs and charges the memory cgroup, sharing the budget with heap/native allocations and other memory consumers.

**Q11. If an app uses 180Mi memory and 200Mi tmpfs, what is wrong with a 256Mi memory limit?**  
Total demand exceeds the assumed budget, risking OOM; adjust `sizeLimit`, memory limits/requests, and memory profiles.

**Q12. Is Docker `--storage-opt size` a quota for named volumes?**  
No. It is a storage-driver option with specific support scope, typically affecting writable layers; named volumes need separate backend/host quotas.

**Q13. Does Docker `--rm` delete a named volume when the container exits?**  
It does not delete independently created named volumes by default; volume lifecycles must be governed separately.

**Q14. Why should you avoid running Docker global prune on shared runners?**  
It can delete images/caches/volumes used by sibling workloads, causing data loss or outages; use ownership-scoped cleanup instead.

**Q15. What risk does log rotation mitigate?**  
Local log accumulation, though it does not fix the root cause of a retry loop or repeating bug; audit evidence must also be preserved.

**Q16. Why can `du -sh /work/tmp` report less than filesystem usage in `df`?**  
`du` inspects a directory tree while `df` counts broader filesystem blocks, including sibling files, metadata, or deleted-but-open data.

**Q17. What is inode exhaustion?**  
The filesystem runs out of metadata entries to create new files despite remaining data blocks; monitor `df -i`/inode metrics and cap file counts.

**Q18. How do `ENOSPC` and `EDQUOT` differ?**  
`ENOSPC` signals no space/filesystem condition, potentially including inodes; `EDQUOT` typically indicates user/group/project/backend quotas were reached. Verify scope.

**Q19. Does Node `DiskPressure=True` mean all filesystems are full?**  
No. One critical filesystem crossing its threshold triggers the condition; pinpoint the exact `nodefs`/`imagefs`/`containerfs`.

**Q20. Why can a Pod below its ephemeral limit still be evicted?**  
Node disk/inode pressure can require kubelet to reclaim resources early, following policy-based ranking.

**Q21. Why can `ImagePullBackOff` be caused by disk rather than registry auth?**  
The node image store may lack space to pull/unpack. Other causes include TLS, DNS, credentials, or manifests; inspect events.

**Q22. How does `requests.storage` in a PVC differ from `requests.ephemeral-storage`?**  
PVC requests ask for persistent capacity via PV/CSI; ephemeral requests schedule Pod local temporary disk.

**Q23. Why might a full PVC not trigger node `DiskPressure`?**  
Because the PVC can sit on a separate remote storage backend; Pod local storage/node filesystems are not necessarily full.

**Q24. Does a 5Gi PVC capacity automatically cap IOPS?**  
No; performance/quotas depend on StorageClass/backend, and capacity vs. I/O limits are separate problems.

**Q25. Why does expanding PVC size not fix a file retention bug?**  
If data grows endlessly, expanding only postpones the next full volume; cleanup/TTL/compaction is needed.

**Q26. What does PV `reclaimPolicy` govern?**  
The fate of the backing volume when a PVC/PV is deleted/released—retained or deleted per policy; backups/data integrity must be protected.

**Q27. Why can snapshots still consume storage after an app deletes files?**  
Snapshots/backups keep changed blocks/data per backend retention rather than following live filesystem deletes immediately.

**Q28. Does `ResourceQuota` stop a tenant from spawning infinite Pods?**  
It can cap Pod/resource counts within a namespace per policy, though permissions to create other namespaces and node capacity still matter.

**Q29. Why does a Pod with 256Mi request and 1Gi limit still require cluster disk headroom?**  
The scheduler uses requests while actual usage can approach limits; multiple Pods/rollouts/logs/image stores raise total demand.

**Q30. Why is sharing a temporary volume between an app and a sidecar risky?**  
Both containers can fill, delete, or read each other's files depending on permissions; separate quotas/ownership/trust zones.

**Q31. Why should you not trust `Content-Length` alone to bound uploads?**  
Clients can send streaming/chunked bodies or spoof headers; measure actual bytes in ingress/app alongside timeouts.

**Q32. What are two independent risks when extracting archives?**  
Decompression amplification exhausting disk/inodes, and path traversal/symlinks writing out of scope; enforce bounds and path checks.

**Q33. Why is Python `tempfile` alone insufficient against all races?**  
If the parent directory/path or client filename is untrusted, symlink/TOCTOU/permission flaws remain; use sandboxed paths and safe API flags.

**Q34. Is `read-only file system` the same as `ENOSPC`?**  
No. Read-only rootfs is a mount permission policy; raising disk limits will not fix an app writing to the wrong path.

**Q35. Should you wipe `/var/lib/kubelet` when a node fills up?**  
Never arbitrarily. It holds runtime-managed state/volumes/logs; improper cleanup causes outages or destroys evidence. Use SRE-controlled GC.

**Q36. If `df` does not grow after a log storm, can you conclude no logs were written?**  
No. Logs may ship/rotate, land on another filesystem, buffer in collectors, or metrics may be uncollected.

**Q37. How do you know whether a path belongs to a PVC or `emptyDir`?**  
Cross-check Pod spec `volumes`/`volumeMounts`, actual mount information, and CSI/backend inventories rather than guessing from a name like `/data`.

**Q38. When should object storage be preferred over local temp/PVCs?**  
When data requires durable storage, horizontal scale, or distributed access per business needs; still apply IAM, encryption, retention, cost, and streaming/cleanup.

**Q39. Why are tiny quotas not always safer?**  
Overly low quotas cause evictions, retries, lost temp work, and outages even on normal traffic; size against SLOs/peaks.

**Q40. What is the minimum evidence required to close a disk-pressure incident?**  
Known filesystem/owner/root cause, stable free bytes/inodes and growth, verified service/data integrity, active limits/cleanup/monitoring, and zero security bypasses.

## 26. Production Checklist: Storage Limits and Temporary Data

### 26.1. Data and Mount Path Inventory

- [ ] Every workload has an explicit owner, namespace, image digest, node pool, and data classification.
- [ ] All **write paths** are listed: `/tmp`, `/var/cache`, uploads, exports, logs, job outputs, database/WAL.
- [ ] Know whether each path sits on **writable layer, disk `emptyDir`, tmpfs, PVC, `hostPath`, Docker named volume, or remote storage**.
- [ ] Data lifecycles distinguished: container restart, Pod deletion, PVC reclaim, backup/snapshot retention.
- [ ] No persistent/irreplaceable data stored in writable layers or `emptyDir`.
- [ ] Sensitive data not written into unpermissioned temp directories/logs.
- [ ] UID/GID, `fsGroup`, ACLs, and LSM/mount permissions verified for non-root workloads.
- [ ] Application rootfs read-only where compatible; writable mounts only on required paths.
- [ ] No unapproved `hostPath`/Docker socket/host root mounts.
- [ ] Sidecar/agent access to shared temp volumes reviewed under the trust model.

### 26.2. Capacity, Limits, and Quotas

- [ ] `requests.ephemeral-storage`/`limits.ephemeral-storage` use proper `Mi`/`Gi` units, never mistaken `m`.
- [ ] Kubelet version, filesystem layout, and local ephemeral tracking support verified.
- [ ] Disk-backed `emptyDir` has `sizeLimit` sized to measured peaks and margin.
- [ ] Tmpfs has `sizeLimit` and a **memory budget** sufficient for heap/native allocations.
- [ ] Container logs/writable layers counted alongside `emptyDir` when sizing Pod ephemeral usage.
- [ ] Namespace `ResourceQuota` covers Pods, ephemeral requests/limits, and PVC requests/objects per policy.
- [ ] `LimitRange`/admission defaults checked on effective Pods so apps are not evicted by surprise defaults.
- [ ] CPU/memory/PID limits present and sized; never trade off runtime security to fix disk risks.
- [ ] Docker writable-layer size options used only where storage driver/backing FS confirm support.
- [ ] Docker named volumes/bind mounts carry separate backend/host quotas if required.
- [ ] PVC sizes, StorageClasses, CSI drivers, filesystem capacities, and expansion policies documented.
- [ ] PVC backend I/O bandwidth/IOPS and throughput limits reviewed for stateful workloads.
- [ ] Total Pod usage estimated across steady state, peak load, HPA scale-out, rolling updates, and failover.
- [ ] `nodefs`/`imagefs`/`containerfs` retain headroom for image pulls and rollbacks.
- [ ] `DiskPressure` eviction thresholds, image GC, and node/system reservations accounted for.
- [ ] Separate plans exist for byte exhaustion and inode exhaustion.

### 26.3. Temporary Data and Applications

- [ ] Uploads cap max body bytes, per-user/per-tenant total quotas, timeouts, and concurrency.
- [ ] Actual streamed bytes bounded; never trust client-declared `Content-Length` alone.
- [ ] Archive handling caps max extracted bytes, entry count, depth, ratio, path traversal, and symlinks.
- [ ] Temporary files created via safe APIs with opaque names and minimal permissions.
- [ ] Each job has a bounded scratch budget, bounded retries/backpressure, and cancellation.
- [ ] Temp cleanup runs on success/failure/cancel with a sweeper for orphaned files.
- [ ] App tested against `ENOSPC`/`EDQUOT`/read-only filesystems without corrupting data.
- [ ] Important data has proper atomicity/durability/backups, not relying solely on Pod lifecycle.
- [ ] Retention and TTLs documented for uploads, exports, caches, and job artifacts.
- [ ] `emptyDir`/PVCs shared with sidecars prevent untrusted processes from deleting other processes' data.
- [ ] Tokens/private keys/customer payloads kept out of temporary logs or crash dumps per policy.
- [ ] Storage classes/backends have encryption at rest and key/credential management matching data classification.

### 26.4. Log Lifecycle and Build Cache

- [ ] Container stdout/stderr configured with Docker/kubelet log rotation or driver retention.
- [ ] Log write rates, collector spool sizes, and remote log backend availability have dashboards.
- [ ] Log sampling/deduplication dampens error storms while retaining critical security/audit events.
- [ ] Never perform log cleanup/truncation without evidence preservation or owner approval.
- [ ] CI builder disks/caches and PR artifacts have TTLs/quotas/node isolation separate from production.
- [ ] Build caches retain no build secrets/sensitive intermediate artifacts beyond policy.
- [ ] Image GC/retention ensures running images and approved rollback digests remain pullable.
- [ ] Never automate `docker system prune -a --volumes` or deleting kubelet dirs as a generic step.
- [ ] Artifact/volume deletion follows ownership, dry-run, audit, and rollback/backup plans.

### 26.5. Monitoring, Alerting, and Response

- [ ] Node metrics track free bytes and free inodes per device/mount (`nodefs`/`imagefs`/`containerfs`).
- [ ] Local ephemeral usage/eviction events tracked with kubelet coverage gaps documented.
- [ ] PVC/CSI backend used/capacity/available metrics, quotas, and snapshot/backup growth tracked.
- [ ] Runbooks distinguish `ENOSPC`, `EDQUOT`, `EIO`, `read-only filesystem`, `OOMKilled`, and `Evicted`.
- [ ] App metrics track temp bytes/files, upload throughput, cleanup failures, and log rates.
- [ ] Alerts include **absolute headroom, growth rate, projected exhaustion**, and business impact.
- [ ] Procedures cover `DiskPressure`, throttling write sources, controlled GC, backup/restore, and rollbacks.
- [ ] Security teams can investigate upload abuse, file traversal, log tampering, and untrusted build workloads.
- [ ] Kubelet/runtime logs/audits preserved even when node storage fills.
- [ ] Review triggers include new releases, logging changes, concurrency growth, StorageClass changes, kubelet upgrades, and cgroup/filesystem layout changes.
- [ ] Zero unowned or expired quota/retention exceptions.

### 26.6. Sample Storage Review Record

~~~text
STORAGE SAFETY REVIEW
Assessment ID / UTC time:
Workload name / namespace / cluster / owner:
Image digest and application version:
Node pool / runtime / kubelet / filesystem layout:
Data classification and retention policy:

WRITE PATH INVENTORY
  Path:
  Producer/process identity:
  Mount type: writable layer / emptyDir-disk / tmpfs / PVC / hostPath
  UID/GID and filesystem permissions:
  Temporary or durable:
  Cleanup TTL/trigger:
  Sensitive data exposure:

LOCAL EPHEMERAL STORAGE
  Container requests.ephemeral-storage:
  Container limits.ephemeral-storage:
  emptyDir sizeLimit per volume:
  Logs/writeable layer expected peak:
  Kubelet tracking mode and evidence:
  Nodefs/imagefs/containerfs actual headroom:

MEMORY-BACKED TMPFS
  tmpfs sizeLimit:
  Memory request and limit:
  Application heap/native/stack peak:
  OOM / memory pressure evidence:

PERSISTENT STORAGE
  PVC name / StorageClass / CSI driver / Volume ID:
  Requested capacity / actual filesystem used/free:
  Inodes/free:
  Backend quota, throughput/IOPS:
  Expansion/backup/snapshot/reclaim policy:

SECURITY / APPLICATION CONTROLS
  Non-root / readonly rootfs / capabilities / LSM:
  Upload and decompression bounds:
  Temporary-file path traversal/symlink safety:
  Log rotation and audit retention:
  Quotas and tenant identity:
  Availability and data integrity tests:

VALIDATION
  Intended configuration IDs:
  Actual runtime mounts / quota evidence IDs:
  Test workload/date/scope:
  Disk free bytes and inodes before/after:
  Application outcome on ENOSPC/EDQUOT:
  Pod eviction / node pressure status:
  Unsupported metrics or unknowns:
  PASS / FAIL / UNKNOWN:

FOLLOW-UP
  Remediation / owner / approver:
  Deadline and exception expiry:
  Rollback/restore procedure:
  Re-review triggers:
~~~

**Never record raw credentials, secrets, or user data** inside the form. Reference access-controlled evidence instead. If filesystem mount/quota support is unverified, record `UNKNOWN` with an owner and due date rather than marking PASS from YAML field names.

### 26.7. Post-Quota-Change Verification Template

| Step | Check | Expected Result |
| --- | --- | --- |
| 1 | Applied YAML/Compose config | Correct requests/limits/paths and units |
| 2 | Runtime mount/driver/kubelet details | Actual quota/monitoring mechanism supported |
| 3 | Application startup/non-root | No permission or read-only path errors |
| 4 | Representative load, no risky stress | Temp/log usage within budget, no unexpected evictions |
| 5 | Bytes/inodes/IOPS metrics | Telemetry covering exact filesystems/backends |
| 6 | Cleanup success/failure paths | No orphan files beyond TTL |
| 7 | Small safe negative/error-path test | App handles file-too-large/read-only/quota errors cleanly |
| 8 | Rollout/canary | Sufficient node headroom for image pulls, no `DiskPressure` |
| 9 | Security review | No loosened `hostPath`/capabilities/Secret visibility |
| 10 | Evidence & owner | Clear PASS/FAIL/UNKNOWN, rollback/review triggers |

### 26.8. Setting Assessment Confidence

- **PASS:** verified exact storage scope, runtime/metrics effectiveness, capacity, and app behavior, with evidence tied to version/environment.
- **FAIL:** discovered unbounded writes, unenforced quotas, missing protections, or storage pressure violating SLOs/risk thresholds.
- **UNKNOWN:** missing metrics, insufficient measurement permissions, or unverified storage backend/driver behavior. Unknowns require owners/deadlines; never assume safe.

Never conclude an entire system "cannot run out of disk" just because a Pod specifies `limits.ephemeral-storage: 1Gi`. Safe controls must **cover every real write path** with fallback procedures when limits are insufficient.

## 27. Conclusion: Right-Layer Limits, Right-Lifecycle Temp Data

Containers span multiple storage types with **completely different semantics**. Image/writable layers serve the container filesystem; stdout/stderr creates runtime logs; disk-backed `emptyDir` follows Pod lifetime; `emptyDir.medium: Memory` shifts temporary usage into memory/OOM; PVCs use separate storage backends/capacities; `hostPath` touches the host directly. Each requires tailored limits, permissions, retention, and monitoring. Disk exhaustion failures are equally distinct: **bytes, inodes, quotas, I/O bottlenecks, node `DiskPressure`, and full PVCs** are separate signals demanding investigation at the exact mount/namespace/filesystem.

In Docker, prefer read-only rootfs where compatible, minimal writable mounts, size-bounded tmpfs, log rotation, and backend volume quotas. In Kubernetes, declare realistic `requests`/`limits.ephemeral-storage`, `emptyDir.sizeLimit`, and memory budgets for tmpfs; govern `ResourceQuota`/`LimitRange`, CSI/PVC, `nodefs`/`imagefs`/`containerfs`, kubelet eviction thresholds, garbage collection, and rollback headroom. **YAML alone is insufficient evidence**: verify effective runtime configuration, metrics, errors, and events on the exact node pools and storage backends.

From a security standpoint, capacity limits mitigate only part of DoS risk; **upload sizes, archive expansion, bounded concurrency, log rates, safe temp file creation, cleanup, filesystem permissions, and data integrity** still belong in application design. When `DiskPressure` strikes, coordinate app/SRE/storage/security teams to throttle writes, preserve evidence, restore data properly, and fix root causes rather than blindly wiping runtime filesystems.

The goal of secure storage in **DEVSECOPS_CONTAINER_SECURITY** is **ensuring no bug, job, or actor driving uncontrolled data growth can easily bring down a node/cluster**, while keeping durable data protected and ensuring temporary data disappears **at the right time, within the right scope, under verified policies**.
