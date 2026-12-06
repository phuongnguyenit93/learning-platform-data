# File Permissions, Full Filesystems, and Storage Latency

## 1. Why Are Storage Errors Hard to Pinpoint in Kubernetes?

An application may report `Permission denied`, `No space left on device`, or take several seconds to write a single file. In Kubernetes, these symptoms can originate from many layers: container user/group, image filesystem, container writable layer, `emptyDir`, PersistentVolume (PV), PersistentVolumeClaim (PVC), CSI driver, node filesystem, storage device, or network storage service.

For example, the `orders` Deployment was recently updated to run as a non-root UID. The Pod stays `Running`, yet the application cannot write to `/var/lib/orders`. Another Pod can write, yet gets evicted repeatedly because node `ephemeral-storage` runs out. A third Pod has a `Bound` PVC with plenty of free capacity, yet write latency spikes and causes HTTP requests to time out. Three incidents require three distinct investigative paths.

In the **Infrastructure Troubleshooting** chapter, the goal is to identify **which layer is failing** before modifying the Pod, Deployment, or volume. This ties directly to how Kubernetes reconciles workloads toward *desired state*: the controller can recreate a Pod matching its spec, yet if access permissions, capacity, or storage performance remain broken, the new Pod will hit the exact same failure.

After this lesson, you will be able to:

- Distinguish **file permissions**, **capacity/inode/quota exhaustion**, and **I/O latency** from error codes, logs, Events, and metrics.
- Identify whether a process writes to the **container writable layer**, `emptyDir`, or a **PVC**, rather than guessing from path names.
- Inspect `securityContext`, UID/GID, mount modes, PV/PVC, filesystems, and node pressure using safe commands.
- Read the exact limits and nuances of `requests/limits`, `fsGroup`, StorageClass, and CSI.
- Propose controlled changes, verify after fixing, and avoid actions that could destroy data.

## 2. Storage Layers Model to Remember

```mermaid
flowchart TD
  APP["Application in container<br/>open/read/write/fsync"] --> PATH["Accessed path"]
  PATH --> ROOT["Container writable layer<br/>ephemeral storage"]
  PATH --> EMPTY["emptyDir<br/>ephemeral storage"]
  PATH --> PVC["PVC mount"]
  ROOT --> NODE["Node filesystem / container runtime"]
  EMPTY --> NODE
  PVC --> CSI["CSI driver / PV"]
  CSI --> BACK["Block / file / network storage"]
  NODE --> DISK["Node disk / filesystem"]
  BACK --> DISK
```

This is a conceptual model. A PVC may use local disks, block devices, NFS, or remote storage services; a PV does not necessarily reside on the same physical disk as the node. Default `emptyDir` typically consumes node-local storage; `emptyDir.medium: Memory` uses tmpfs and counts against container/Pod memory limits rather than behaving like a PVC.

| Layer | Lifecycle and Characteristics | Common Failures |
| --- | --- | --- |
| Container writable layer | Data written to the container layer is typically lost when the container is recreated | Read-only root filesystem, node disk full, `ephemeral-storage` limit exceeded |
| `emptyDir` | Exists for the **Pod** lifecycle; lost when the Pod is deleted from the node | Node out of space, inode exhaustion, `sizeLimit`, mount/permissions |
| PV/PVC | Data lifecycle governed by PV/PVC, StorageClass, and reclaim policy | Directory permissions, volume full, CSI mount/attach, slow I/O |
| Node filesystem | Holds runtime state, logs, images, and potentially ephemeral data | `DiskPressure`, high image/log consumption, eviction |
| Network/storage backend | Storage external to the process/container | Network latency, IOPS/throughput limits, backend quotas, CSI errors |

**Never infer solely from the path.** For instance, `/var/lib/orders` might sit on the image filesystem if a mount was forgotten, on `emptyDir` in staging, and on a PVC in production. Always inspect `volumeMounts`, `volumes`, and the actual mounted filesystem.

### 2.1. Translating application signals into hypotheses

| Common Message or Error Code | First Suspect Category | Checks to Distinguish |
| --- | --- | --- |
| `Permission denied`, `EACCES`, `EPERM` | File permissions, UID/GID, policy, mount | `id`, `stat`, `securityContext`, `readOnly`, ACL/SELinux |
| `Read-only file system`, `EROFS` | Read-only mount or filesystem | `readOnlyRootFilesystem`, `volumeMounts.readOnly`, mount options, I/O errors |
| `No space left on device`, `ENOSPC` | Block or inode exhaustion, volume limit | `df -h`, `df -i`, quotas, `emptyDir`, and node pressure |
| `Disk quota exceeded`, `EDQUOT` | User/project/filesystem quota | Filesystem quotas, backend limits, or provisioning caps |
| `Input/output error`, `EIO` | Filesystem/device/backend I/O failure | Events, CSI logs, storage health, node errors |
| `Timeout`, `context deadline exceeded` | Slow I/O, network, or dependency | Per-operation latency metrics, storage/network, CPU, retries |

Error codes are suggestive, not final diagnoses. For example, a library might wrap an OS error in a custom exception or return a timeout after multiple retries.

## 3. Initial Triage Workflow: Inspect the Right Place Before Editing

Assume examples use namespace `shop-prod`, Deployment `orders`, container `app`, PVC `orders-data`, and data path `/var/lib/orders`. Replace with actual cluster names.

**Step 1: Confirm cluster, workload, and Pod lifecycle.**

```bash
kubectl config current-context
kubectl -n shop-prod get deployment orders -o wide
kubectl -n shop-prod get pods -l app=orders -o wide
kubectl -n shop-prod get pvc
kubectl -n shop-prod get events --sort-by=.metadata.creationTimestamp
```

Record namespace, Pod name, UID, node, image, version, and error start time. Pods replaced after a rollout or autoscaling get new UIDs; a currently healthy Pod does not prove an older Pod never failed.

**Step 2: Inspect Pod description, logs, and live manifest.**

```bash
kubectl -n shop-prod describe deployment orders
kubectl -n shop-prod describe pod <pod-name>
kubectl -n shop-prod logs <pod-name> -c app --timestamps --tail=200
kubectl -n shop-prod get pod <pod-name> -o yaml
```

If the container restarted, inspect `kubectl logs <pod-name> -c app --previous --timestamps`. Previous logs exist only if the runtime still retains the prior container instance; missing logs do not mean no incident occurred.

**Step 3: Identify which exact path is failing.** In the Pod spec, match `containers[].volumeMounts[].mountPath` against `spec.volumes[]`. If the volume uses `subPath`, identify the exact subdirectory. Check `readOnlyRootFilesystem`, `readOnly` on the volume mount, `runAsUser`, `runAsGroup`, and `fsGroup`. Only once you know the storage type should you pick measurement commands or edits.

**Step 4: Capture state at the failure point.** If the image includes OS utilities and read access is appropriate:

```bash
kubectl -n shop-prod exec <pod-name> -c app -- id
kubectl -n shop-prod exec <pod-name> -c app -- df -h /var/lib/orders
kubectl -n shop-prod exec <pod-name> -c app -- df -i /var/lib/orders
kubectl -n shop-prod exec <pod-name> -c app -- stat /var/lib/orders
```

These commands are **read-only**, though they may fail on minimal/distroless images or crashing containers. In those cases rely on Pod spec, logs, metrics, or approved debug tools; never modify a production image just to add `df`/`stat`.

**Step 5: Cross-check node and PVC state.**

```bash
kubectl -n shop-prod get pvc orders-data -o wide
kubectl -n shop-prod describe pvc orders-data
kubectl get nodes -o wide
kubectl describe node <node-name>
```

Signs may include `FailedMount`, `FailedAttachVolume`, `DiskPressure`, `Evicted`, or `Pending` PVC. Never assume a `Bound` PVC means the application has write permissions, free space, or good latency.

## 4. Branch A: Troubleshooting File Permission Errors

### 4.1. Understanding UID, GID, and directory permissions

On Unix/Linux filesystems, processes run with a **UID** and **GIDs**. Read/write/execute access depends on owner, group, mode bits, ACLs, and additional security policies.

Example:

```text
Application: uid=10001(app), gid=10001(app), supplementary group=2000
Directory:   /var/lib/orders  owner=0(root), group=2000, mode=2770
```

The application can write if the filesystem and policies allow group `2000`'s `rwx` bits on the directory. The `setgid` bit (`2` at the start of `2770`) helps new files/subdirectories inherit the parent directory's group on supporting filesystems. Creating a file inside a directory typically requires both **write and execute/search** permission on the directory, not just read permission.

Check:

```bash
kubectl -n shop-prod exec <pod-name> -c app -- id
kubectl -n shop-prod exec <pod-name> -c app -- stat -c '%n %u:%g %a' /var/lib/orders
kubectl -n shop-prod exec <pod-name> -c app -- ls -ld /var/lib/orders
```

`stat -c` syntax depends on the utility version inside the image; not every container ships GNU coreutils. When unavailable, inspect metadata with equivalent tools or an approved debug environment.

Do not check only the leaf directory: parent directories also need traversal (execute) permission. A target directory with valid mode bits can still throw `EACCES` if `/var/lib` or an intermediate `subPath` directory lacks traversal rights.

### 4.2. Role of `securityContext` and `fsGroup`

Kubernetes can declare process identity and supplementary groups on the Pod:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 2000
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: app
          image: registry.example.test/orders:1.4.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/orders
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: orders-data
```

Field meanings:

- `runAsUser`, `runAsGroup` define the UID/GID running the process, unless overridden by a container-level `securityContext`.
- `runAsNonRoot` requires the workload not to run as root; inconsistencies with the image user can prevent the container from starting.
- `fsGroup` adds a filesystem group to the container and can instruct Kubernetes/CSI to adjust ownership/permissions on supported volumes so that group can access them.
- `fsGroupChangePolicy: OnRootMismatch` can avoid recursive ownership/permission changes on supported volumes by checking root directory permissions first. Actual behavior depends on volume type and CSI driver; some drivers handle `fsGroup` themselves.

**This example is not a universal fix for every PVC.** NFS with `root_squash`, filesystems with specialized ACLs, read-only volumes, drivers that do not support ownership changes, or CSI implementation specifics can prevent `fsGroup` from resolving the error. If a volume is shared across multiple apps/Pods using different UIDs/GIDs, changing ownership can break access for other components.

### 4.3. Distinguish "missing permission" from "read-only mount"

Inspect configuration:

```bash
kubectl -n shop-prod get pod <pod-name> -o yaml
kubectl -n shop-prod describe pod <pod-name>
kubectl -n shop-prod get pvc orders-data -o yaml
```

Look for these signals:

| Signal | Interpretation |
| --- | --- |
| `volumeMounts[].readOnly: true` | Container mounts the volume in read-only mode |
| `securityContext.readOnlyRootFilesystem: true` | Container root filesystem is read-only; separate writable volume mounts may still be writable if properly configured |
| Volume source is ConfigMap/Secret/projected | Normally mounted read-only; not for writing application data |
| PVC `ReadOnlyMany` or PV with read-only constraint | Check whether the volume supports writes at all |
| `ReadWriteOnce` | Allows read-write mounting by one node; does not ensure right UID/permissions and allows multiple Pods on the same node |
| `ReadWriteOncePod` | Restricts read-write access to a single Pod on supported volumes/CSI |

Note that `ReadWriteMany` also does not automatically guarantee every Pod can write: access mode governs how the volume may be attached/mounted, while filesystem permissions, server exports, ACLs, and policies must still align.

Some `EROFS` errors occur because the filesystem remounted read-only after an I/O error or backend policy trigger. If the spec allows writing while runtime reports read-only, inspect the node, CSI driver, and storage backend rather than blindly altering UID/GID.

### 4.4. Controlled remediation approach

1. Confirm which volume the failing path actually resides on and which UID/GID the process runs with.
2. Compare permissions of the target directory, parent directories, ACLs/SELinux/AppArmor, and mount flags.
3. Prefer fixing **Pod securityContext or provisioning directory permissions cleanly from the start**, matching backend policies.
4. Verify permissions across multiple replicas, Pod restarts, rescheduling, and rolling updates.
5. After changes, confirm the application can safely write test data without altering existing business data.

**Never run `chmod -R 777` or `chown -R` on a production volume as a first reflex.** Those commands can expose sensitive data, modify millions of inodes, stall Pod startup, violate policies, or break permissions for other workloads. Using a root init container to run `chown` also does not always solve NFS `root_squash`/CSI behavior and must be tested in staging first.

## 5. Branch B: Full Filesystem, Inode Exhaustion, and Quotas

### 5.1. Three distinct causes that can all surface as `ENOSPC`

An application writing a file can receive `No space left on device` when:

- **No free blocks remain:** the filesystem holding the data is full.
- **No free inodes remain:** the filesystem cannot allocate new files/directories even with many GB free.
- **A separate limit/quota is reached:** project/user quota, `emptyDir.sizeLimit`, backend cap, or ephemeral-storage limit, even when physical capacity is not exhausted.

Check the exact path directly:

```bash
kubectl -n shop-prod exec <pod-name> -c app -- df -h /var/lib/orders
kubectl -n shop-prod exec <pod-name> -c app -- df -i /var/lib/orders
```

Inspect `Filesystem`, `Size`, `Used`, `Avail`, `Use%`, and `IUse%`. **`df -h` only describes the filesystem backing that path**—it does not identify which PVC or namespace is consuming space. Cross-check `volumeMounts` and PV/PVC definitions; `df -i` catches inode exhaustion.

If receiving `Disk quota exceeded`, `df` may still report free space because quotas apply per user, group, project, or storage backend. Check the corresponding quota via platform-authorized tools.

### 5.2. Full PVC vs. full node ephemeral-storage

**Case 1 — Full PVC:** `/var/lib/orders` is a dedicated PVC. The application logs `ENOSPC` at this path, and `df -h /var/lib/orders` shows near 100%. The PVC can still show `Bound` because it is provisioned; `Bound` status does not track remaining free space.

**Case 2 — Full node ephemeral storage:** the application writes to `/tmp`, container writable layer, container logs, or a default `emptyDir`, causing node `DiskPressure` and Pod eviction—while the `/var/lib/orders` PVC still has plenty of room. Expanding the PVC will not fix a node filesystem issue.

**Case 3 — Pod hits `ephemeral-storage` limit:** Kubernetes can detect ephemeral storage usage exceeding a container/Pod limit or node disk pressure and evict the Pod. Inspect Events and `resources.requests/limits.ephemeral-storage` rather than interpreting every eviction as "PVC full".

Example resource settings for a container using ephemeral storage:

```yaml
resources:
  requests:
    cpu: 200m
    memory: 256Mi
    ephemeral-storage: 1Gi
  limits:
    cpu: 500m
    memory: 512Mi
    ephemeral-storage: 2Gi
```

**`requests.ephemeral-storage`** helps the scheduler account for local ephemeral demand; **`limits.ephemeral-storage`** caps usage tracked by kubelet. They **do not expand PVC capacity** and cannot let applications keep writing once the node itself runs out of disk. Accounting/enforcement also depends on node filesystem and runtime configuration.

### 5.3. `emptyDir` and tmpfs

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 1Gi
```

`emptyDir` suits scratch data, rebuildable caches, or intermediate files that do not need to survive Pod deletion. `sizeLimit` specifies desired capacity limits and enforcement depends on filesystem/cluster setup; do not treat it as a guaranteed 1 GiB reservation for every Pod. Data in `emptyDir` is lost when the Pod is deleted; container crashes/restarts **inside the same Pod** do not necessarily wipe that data.

When configured as:

```yaml
emptyDir:
  medium: Memory
  sizeLimit: 512Mi
```

The volume uses tmpfs and consumes **RAM**, so evaluate container/Pod memory limits and OOM risk instead of looking at node disk `df -h`. An oversized tmpfs cache can trigger `OOMKilled` rather than `DiskPressure`.

### 5.4. Collecting evidence from node and PVC

```bash
kubectl describe node <node-name>
kubectl -n shop-prod describe pod <pod-name>
kubectl -n shop-prod describe pvc orders-data
kubectl -n shop-prod get pvc orders-data -o yaml
kubectl get storageclass
```

In `kubectl describe node`, inspect `Conditions`—especially `DiskPressure`—`Allocatable`/`Capacity` for ephemeral-storage, and Events. `DiskPressure=True` describes pressure on filesystems monitored by kubelet; it can originate from images, container logs, writable layers, or `emptyDir`, and does not prove a PVC is full.

On a PVC, `spec.resources.requests.storage` is requested size and `status.capacity.storage` is reported provisioned capacity, neither of which shows used file bytes. Actual usage comes from the filesystem, supported CSI/kubelet volume metrics, or the backend.

If Prometheus scrapes kubelet volume stats, available metrics **may** include:

```promql
kubelet_volume_stats_used_bytes{
  namespace="shop-prod",
  persistentvolumeclaim="orders-data"
}
```

```promql
100 *
kubelet_volume_stats_used_bytes{
  namespace="shop-prod",
  persistentvolumeclaim="orders-data"
}
/
kubelet_volume_stats_capacity_bytes{
  namespace="shop-prod",
  persistentvolumeclaim="orders-data"
}
```

The second query illustrates usage percentage when both metric series carry matching labels. Exact metric names/labels and availability depend on driver, kubelet version, Prometheus config, and how many nodes mount the volume; not every CSI driver exposes complete stats. Where multiple time series exist for the same PVC, adjust label joins or select the right series before aggregating. Inode stats, if exposed, should also be monitored.

### 5.5. Solutions by root cause

| Source of Exhaustion | Reasonable Action | What Not to Do |
| --- | --- | --- |
| Application data on PVC | Retention policies, **authorized** cleanup, archiving, partitioning, consider PVC expansion | Arbitrarily delete business files, delete PVC/PV to free space |
| Container logs or writable layer | Reduce noisy logging, check rotation/retention, move persistent data to proper volumes | Manually delete kubelet/containerd runtime files without a runbook |
| `emptyDir` cache | Cap cache size, evict via app policy, design for rebuild, set `sizeLimit` | Use `emptyDir` for data that must persist long-term |
| Node `DiskPressure` | Identify top consumers, image GC/log rotation, rebalance Pods/nodes per admin process | Randomly delete node files or drain nodes holding critical state |
| Inode exhaustion | Investigate high small-file counts, retention/compaction, quotas | Expand GB blindly without confirming inode scaling |
| Backend/project quota | Contact storage admins, verify quota, request controlled increase if eligible | Assume free disk space means no quota exists |

**PVC expansion** applies only if the StorageClass allows expansion and the driver/backend supports it. Once the root cause is verified, `spec.resources.requests.storage` can be increased per runbook; verify resize conditions, filesystem expansion behavior, and follow-up alerts. PVCs generally cannot be shrunk back down, and expansion will not fix inode limits, cross-layer quotas, permissions, or latency. Always evaluate backups/snapshots, cost, and workload impact beforehand.

## 6. Branch C: High Storage Latency While Volume Remains `Bound`

### 6.1. Distinguish capacity, throughput, IOPS, and latency

A 100 GiB volume with 70 GiB free can still be painfully slow. Key metrics:

| Metric | Meaning | Example Use Case |
| --- | --- | --- |
| **Capacity** | Amount of data that can be stored | How much space remains on the 100 GiB PVC? |
| **IOPS** | Read/write operations per second | Many small files / random writes |
| **Throughput** | Bytes transferred per second | Large file reads/writes, backups |
| **Latency** | Time to complete an I/O operation | Rising p50/p95/p99 slows requests |
| **Queue depth** | Number of queued/in-flight operations | Queue grows when load exceeds capacity |
| **Errors/retries** | Failed or retried operations | Timeouts, `EIO`, backend failovers |

These metrics are related yet non-interchangeable. A backend can show low throughput because the application sends small sequential writes; a backend can also hit an IOPS cap, driving latency up even when application CPU is low.

### 6.2. The I/O path and where slowdowns occur

```mermaid
flowchart LR
    A["Application / runtime"] --> B["Filesystem inside Pod"]
    B --> C["Node mount / VFS"]
    C --> D["CSI / block or file client"]
    D --> E["Network / storage transport"]
    E --> F["Storage backend"]
    F --> G["Disk / SSD / storage cluster"]
```

For local PVs, the network step may be absent. With NFS/file storage, locking, metadata ops, directory traversal, or many small files can dominate latency. For databases running on PVCs, query duration also depends on locks, transactions, caches, `fsync`, indexes, and CPU; slow requests are not always physical storage faults.

### 6.3. Evidence to collect first

1. **From application:** read/write/`fsync` duration, database query times, timeouts, retries; separate p95/p99 from averages.
2. **From Pod:** node, PVC, mount path, replica count, version, error start time, and CPU/memory usage.
3. **From Kubernetes:** `FailedMount`, `FailedAttachVolume`, volume health Events, node conditions, StorageClass/CSI changes, or rescheduling history.
4. **From node:** disk latency, queue depth, I/O errors, and CPU/memory pressure; for network storage, check packet loss/retransmissions, DNS, and network interfaces.
5. **From storage backend:** latency/IOPS/throughput, throttling, quotas, replication/rebuild/failover, and CSI health if monitoring access is available.

Initial read-only commands:

```bash
kubectl -n shop-prod get pod <pod-name> -o wide
kubectl -n shop-prod describe pod <pod-name>
kubectl -n shop-prod describe pvc orders-data
kubectl -n shop-prod get events --sort-by=.metadata.creationTimestamp
kubectl describe node <node-name>
```

`kubectl top pod` mainly reports CPU and memory via the Resource Metrics API; **it does not directly report disk latency**. Similarly, `Bound` PVC and `Running/Ready` Pod do not guarantee I/O meets SLOs.

### 6.4. Reading block device stats correctly

If operations run `node-exporter` and Prometheus, Linux block-device metrics can help compute **average read duration per operation**:

```promql
rate(node_disk_read_time_seconds_total{
  instance="worker-1:9100",
  device="nvme0n1"
}[5m])
/
rate(node_disk_reads_completed_total{
  instance="worker-1:9100",
  device="nvme0n1"
}[5m])
```

The result is average **seconds per read** over a 5-minute window, assuming the denominator is greater than 0 and metrics/labels align. Multiply by `1000` for milliseconds. When a device has zero I/O in the window, division may be undefined; dashboards must handle this gracefully.

A node can have multiple block devices, partitions, device-mapper layers, or virtual storage abstractions. Metrics for `nvme0n1` may not reflect a PVC backed by NFS or a remote storage backend. Select the right device/mount, and inspect write latency, queue depth, I/O errors, and storage-provider metrics as well. Never treat `node_disk_io_time_seconds_total` as an absolute utilization percentage across parallel devices.

If `iostat` is installed on the node and operational access allows, you can observe *passively*:

```bash
iostat -xz 1 5
```

`await`, `r_await`, and `w_await` reflect block-layer I/O latency as accounted by the OS; they do not necessarily equal user-perceived latency. For remote NFS/CSI, inspect appropriate client/server metrics. Run this command on the node **only within authorized admin privileges**—do not launch privileged debug containers in production just to run `iostat`.

### 6.5. Avoid adding load with benchmarks during an incident

Tools like `fio`, `dd`, or writing large test files increase volume load, consume space, risk existing data, and worsen active incidents. Run benchmarks only on dedicated test volumes in lab/staging environments with explicit bounds on size, workload, and stop criteria. Passive metrics, Events, logs, and backend status are far better first steps in production.

## 7. Distinguishing All Three Branches on One Example

Suppose the `orders` API hits file write errors after a rolling update.

| Evidence | Case A: Permissions | Case B: Full | Case C: Slow |
| --- | --- | --- | --- |
| Logs | `EACCES: /var/lib/orders` | `ENOSPC: /var/lib/orders` | `write timeout` or prolonged `fsync` |
| `df -h` / `df -i` on exact mount | Space free | Blocks/inodes/quota at limit | Likely ample space free |
| `id` + `stat` | UID/GID lacks permission | Permissions likely valid | Permissions usually valid |
| PVC | Possibly `Bound` | Possibly `Bound` | Possibly `Bound` |
| Kubernetes Events | Possibly none | Possibly `DiskPressure`/`Evicted` if ephemeral | Possibly no Events |
| Action | Inspect Pod `securityContext`/mount/backend ACL | Identify exact exhausted space/quota layer, retention/expansion | Measure latency/IOPS/network/backend over time |

Thus, `Running`, `Ready`, and `Bound` are object-lifecycle signals—**they do not directly prove** the application can read and write successfully.

## 8. Case Study 1: Rollout Changing UID Prevents Container from Writing to PVC

**Context:** version `orders:1.4.0` was hardened to run with `runAsUser: 10001`. The volume's `/var/lib/orders` directory is owned by UID 0, GID 0, mode `0755`. Pods reach `Running`, yet the API errors when creating files.

**Illustrative evidence bundle:**

```text
Application log:
  open /var/lib/orders/queue/0001.dat: permission denied

Pod:
  runAsUser=10001, runAsGroup=10001
Volume:
  PVC orders-data mounted at /var/lib/orders
Filesystem:
  /var/lib/orders  uid=0 gid=0 mode=755
PVC:
  Bound
```

**Interpretation:** mode `0755` allows group/others to read and traverse, not write into the directory. Without ACLs or additional permissions, a non-owner process fails to create files.

**Investigation workflow:**

1. Confirm the `EACCES` error and path in logs; verify you are looking at the new revision's container.
2. Check actual UID/GID via `id`, and owner/mode/ACLs on parent and target directories.
3. Inspect `volumeMounts` to confirm it is the PVC, not a read-only filesystem.
4. Diff manifest and image between previous and current revisions to identify `securityContext` changes.
5. In staging with sample data, test configuring UID/GID/`fsGroup` or pre-provisioning directory permissions per backend policy.
6. After a safe rollout, confirm test writes succeed, `EACCES` stops, Pods are Ready/Available, and historical data remains readable.

**Do not infer missing permission solely because UID differs from owner:** POSIX group bits, ACLs, supplementary groups, system policies, and volume drivers can grant or deny access differently; confirm effective permissions directly.

## 9. Case Study 2: Application Reports `ENOSPC` Yet PVC Has 70% Free

**Context:** a service writes primary files to `/data` (PVC) while creating temporary files in `/tmp`. The PVC has 70% free space, yet the node begins reporting `DiskPressure` and some Pods are `Evicted`.

**Illustrative evidence:**

```text
Application log: write /tmp/report-part-2398: no space left on device
df -h /data: available ~70%
df -h /tmp: available 0
Node condition: DiskPressure=True
Pod Event: Evicted / node low on ephemeral-storage
```

**Interpretation:** the failure occurs at `/tmp`, not `/data`. `/tmp` likely sits on the container writable layer or an `emptyDir` backed by node-local storage; expanding the PVC will not resolve it.

**Remediation:**

- Identify the actual volume backing `/tmp`; check whether temp files are cleaned up on completion or process termination.
- Inspect ephemeral-storage usage, logs, image/layer consumption, and node pressure via metrics and Events.
- Implement safe retention/cleanup, bound temp file sizes, configure appropriate requests/limits, and adjust replicas considering capacity.
- If temp data requires larger or more durable capacity, evaluate an appropriate volume and operational plan; never switch from `emptyDir` to PVC blindly without understanding data consistency semantics.

If `df -h` shows free space while the application reports `ENOSPC`, check `df -i` and quotas next; do not accept a block-exhaustion hypothesis if evidence contradicts it.

## 10. Case Study 3: PVC Looks Healthy Yet Requests Slow Down After Traffic Peak

**Context:** `orders` uses a PVC over network storage. After HPA scales replicas from 3 to 8, write p95 latency jumps from 80 ms to 1.5 s; Pods stay Ready and the PVC stays Bound.

**Hypotheses to distinguish:**

1. All replicas share a backend/volume with capped IOPS or throughput; contention rises.
2. Network storage calls experience high latency/retransmissions.
3. The application holds file/transaction locks longer under higher concurrency.
4. The CSI or backend is undergoing rebuild/failover during that window.
5. CPU throttling or the application's own request queue adds delay before touching storage.

**Gather evidence:**

- Compare `orders` request rate, errors, and p95/p99 before vs. after HPA scale-out.
- Inspect spans/logs of slow file/database operations; check whether time is spent in `fsync`, locks, network calls, or the overall handler.
- Cross-check replica count, Pod placement, nodes, mounts, StorageClass, CSI/backend health, and per-volume metrics.
- Inspect latency/IOPS/throughput and queue depth over identical timestamps, distinguishing single-Pod issues from all-replica degradation.

If backend throughput/IOPS is confirmed as the bottleneck, adjust storage tier/size, access patterns, batching, concurrency, or data sharding per design. **Scaling out more replicas** does not automatically help; against a saturated shared backend, it can make latency worse.

## 11. Designing Alerts and Dashboards for the Storage Layer

A useful dashboard connects **user impact** with **Kubernetes state** and **storage resources**:

| Layer | Suggested Signals | Question |
| --- | --- | --- |
| Application | Error rates by `EACCES/ENOSPC/EIO`, p95/p99 read/write, queue size | Which operation is failing or slowing down? |
| Workload/Kubernetes | Pod restarts, Evictions, Deployment Available/Desired, `FailedMount` Events | Is Kubernetes maintaining desired state? |
| PVC/volume | Used/capacity, available space, inode usage where exposed by driver | Which threshold is capacity approaching? |
| Node ephemeral | `DiskPressure`, ephemeral-storage, image/log usage, inode/FS metrics | Is the node at risk of eviction? |
| Backend I/O | Read/write latency, IOPS, throughput, queues/retries/errors | Is the backend saturated, throttled, or failing? |

For example, an alert like `PVC usage > 85%` should account for growth rate and time-to-full rather than relying solely on a static threshold. Consider pairing with inode and quota alerts. Latency thresholds should match workload profiles and SLOs; volumes handling sequential/small-file workloads behave differently from large-stream volumes.

Volume metrics may be absent if a driver does not expose them. Substitute appropriate backend/agent metrics rather than building dashboards that display `0% used` from missing data and treat it as healthy.

Questions to ask when reading dashboards:

- Low Pod CPU **does not prove** storage is fast; processes may be blocked waiting on I/O.
- A `Bound` PVC **does not prove** the mounted filesystem is writable or healthy.
- Node `DiskPressure=False` **does not prove** an individual PVC isn't full.
- Free space in `df -h` **does not prove** inodes, quotas, IOPS, or write permissions are available.
- A latency spike on a single request **is insufficient** to blame storage; collect multiple samples across matching timestamps.

## 12. Safety When Troubleshooting Production Storage

Storage changes can be harder to reverse than Deployment changes. Before making edits, clearly separate **read-only evidence gathering** from **state-mutating actions**.

### 12.1. What to do first

- Confirm cluster/context, namespace, Pod UID, image version, node, PVC/PV, StorageClass, and mount path.
- Capture timestamped logs, Events, live manifests, node state, and storage metrics at the time of failure.
- Classify by error code/behavior: permissions, read-only, block/inode/quota exhaustion, or latency.
- Check whether data must be preserved and whether valid snapshots/backups exist for the workload.
- Reproduce with dummy data in lab/staging whenever possible.

### 12.2. Operations requiring extreme caution

| Action | Key Risks |
| --- | --- |
| `chmod -R` / `chown -R` | Data exposure, volume-wide ownership changes, heavy I/O, breaking other workloads |
| Deleting files/PVCs/PVs | Irrecoverable data loss; reclaim policy may delete backend storage |
| `kubectl delete pod` / node drain | Affects availability, Pod identity, and volume attach/detach cycles |
| Increasing PVC size | Depends on driver/StorageClass and cost; does not fix permissions or latency |
| Changing mount modes or `fsGroup` | Can break startup, alter permissions unexpectedly, or hit CSI quirks |
| Running `fio`/`dd` on live volumes | Spikes I/O, hits quotas/capacity, degrades user traffic |
| Deleting container/image data on a node | Can corrupt runtime, kubelet, or running workloads |

In particular, if the application runs a database or persistent queue, deleting, restarting, or copying filesystems while writes are active affects consistency and recovery protocols. Follow the application/storage operational runbook rather than applying generic filesystem fixes to stateful data.

## 13. Controlled Practice in a Lab Environment

**Purpose:** distinguish all three symptom categories without risking production workloads. The lab uses namespace `storage-lab`, test Pods, and dummy-data volumes. Commands below are observational guides; fault-injection actions must be restricted strictly to lab-dedicated resources.

### Exercise A: File permissions

1. Prepare a test directory inside a lab volume with a known owner/group/mode.
2. Run a test container under a UID lacking write permission and observe `EACCES`.
3. Read `id`, `stat`, `volumeMounts`, and `securityContext` to explain why it failed.
4. Adjust permissions on **only the test directory** or filesystem group on a supported volume.
5. Verify a sample write succeeds while other data and permissions remain unchanged.

### Exercise B: Filesystem limits

1. Create a dedicated `emptyDir` with an appropriate `sizeLimit` and a container writing clearly bounded dummy data.
2. Record mount location, `df -h`, `df -i`, error logs, Pod/Node Events, and behavior upon hitting the limit.
3. Verify you do not confuse it with capacity on a separate PVC.
4. Stop the test workload and clean up per Pod lifecycle/runbook; never operate on shared nodes without permission.

### Exercise C: I/O latency

1. Provision isolated test storage sharing no data with production.
2. Configure a small, strictly bounded I/O profile (size, duration, rate); observe read/write latency, IOPS, and throughput from client/backend.
3. Test different profiles (many small files, large files, with/without `fsync`) to observe workload dependence.
4. Stop the benchmark and verify test data is cleaned up properly.
5. Compare application-level latency with device-level metrics to avoid conflating the two measurements.

**Lab completion criteria:** identify the exact failing filesystem location, select the right diagnostic tools, explain before/after evidence, and demonstrate zero impact on resources outside test scope.

## 14. Quick Diagnostic Checklist

| Question | Signs or Verification |
| --- | --- |
| Are you in the right cluster/namespace/Pod? | Context, Pod UID, node, image version, timestamp |
| Which storage layer is the app writing to? | `volumeMounts`, `volumes`, path, filesystem/mount |
| Is the error `EACCES`, `EROFS`, `ENOSPC`, `EDQUOT`, or timeout? | App logs, container state, and Events |
| Do UID/GID/ACLs/mount mode align? | `id`, `stat`, `securityContext`, read-only mount, backend policy |
| Did you measure the exact failing filesystem? | `df -h`, `df -i` on the exact failing path |
| Does PVC have space while node hits `DiskPressure`? | Node Events, ephemeral-storage, logs, `emptyDir`, writable layer |
| Is PVC `Bound` yet I/O is slow? | Latency/IOPS/queue metrics, network, backend, app traces |
| Were there changes near failure time? | Rollout, image/`securityContext`, StorageClass/CSI, node, load |
| Could the remediation risk data loss? | Backups/snapshots, blast radius, deployment workflow |
| Did you verify recovery in both app and Kubernetes? | Successful requests, p95/error rate, Pod Ready, Events, and storage metrics |

## 15. Key Takeaways

A file write error in Kubernetes typically sits at the intersection of **process identity**, **filesystem/mount**, **node or PVC storage**, and **backend**. Permission errors require checking UID/GID, ACLs, `securityContext`, and mount modes; `ENOSPC` requires pinpointing the exact filesystem, block/inode/quota limit, or ephemeral-storage; and latency requires time-correlated I/O metrics plus evidence from both the application and backend. `Pod Running` and `PVC Bound` verify only part of the object lifecycle—they do not guarantee storage operations succeed.

Once root cause is confirmed, prefer minimal, verifiable changes that preserve data integrity and re-evaluate workload desired state after rollouts or autoscaling. Pinpointing the exact failing layer prevents pointless PVC expansions, overly permissive access modes, or scaling more replicas onto an already saturated backend.
