# Persistent Volumes for Local Storage Components When Used

When running Jaeger v2 on Kubernetes with a local file-based storage backend, data must reside on a volume whose lifecycle outlives the Pod. If the data directory lies only on the container filesystem or an ephemeral volume such as `emptyDir`, data can be lost when the Pod is replaced. PersistentVolume (PV) and PersistentVolumeClaim (PVC) let you attach storage independent of the container lifecycle, allowing a new Pod to resume using prior data as supported by the backend.

It is vital to distinguish **in-memory storage** from **on-disk storage**. Mounting a PVC into a container does not convert memory storage into persistent storage. A PVC only preserves files that the backend actually writes to the mounted path. If Jaeger is using the memory backend, traces are still lost upon process restart even if the Pod has a PVC. Before creating volumes, confirm that your Jaeger v2 image and configuration include a suitable file-backed backend, verify the exact data directory path, and check the deployment limitations of that backend.

## 1. What Problem Do PV and PVC Solve?

Pods are ephemeral units. Kubernetes deletes and recreates Pods during rollouts, reschedules, or node failures. The writable layer of a container filesystem is not durable storage. When a container is replaced, data written to that layer is not guaranteed to survive.

A PV represents a storage resource in the cluster. A PVC is a workload's storage request; Kubernetes binds a PVC to a PV matching its capacity, access mode, and StorageClass. The Pod mounts the PVC as a directory inside the container.

~~~text
Jaeger v2 Pod
  |
  +-- container filesystem (ephemeral)
  |
  +-- mount: /var/lib/jaeger
          |
          v
       PVC jaeger-data
          |
          v
       PV / CSI volume
          |
          v
    Persistent disk / storage system
~~~

When a Pod is replaced, the PVC can reattach to the new Pod. Data survives only if the backing PV still exists, the volume was not deleted, backend files were written inside the mount path, and attach/mount operations succeed.

PVs/PVCs do not replicate data automatically, replace backups, or turn a local backend into a distributed system. They give storage a lifecycle longer than a Pod; fault tolerance still depends on volume type and topology.

## 2. Identifying Which Storage Type Jaeger Uses

Before configuring Kubernetes, determine the exact storage backend of Jaeger v2:

- **Memory backend:** data lives in process RAM. Restarting the process loses data. A PVC will not preserve traces.
- **File-backed local backend:** the backend writes data to files/directories on the filesystem. A PVC can retain files across Pod replacements if mounted at the exact path and the backend supports reopening existing data.
- **Remote/distributed backend:** data is written to an independent storage service such as Cassandra or Elasticsearch/OpenSearch depending on version and distribution. PVCs attached to Jaeger Pods are generally not where primary trace data lives.

Some Jaeger distributions or versions provide an embedded local backend such as Badger, whereas custom images may omit that component. Do not infer a component exists simply because its name appeared in older documentation. Check the component list, configuration schema, and documentation for the exact Jaeger v2 release being deployed.

Before creating a PVC, answer these questions:

1. What is the exact storage extension/backend?
2. Does the backend write data to files on disk or keep it only in RAM?
3. Where is the data directory configured?
4. Does the backend support restarting and reopening the same data directory?
5. Is access to the directory restricted to a single process or node?
6. How are backup/restore and schema upgrades handled?

Until these points are verified, do not mount an arbitrary directory and assume the setup is durable.

## 3. Mount Paths Must Match Backend Configuration

A PVC only helps if the storage backend writes to a directory inside the mount. For instance, if the Pod mounts a volume at `/var/lib/jaeger` while the backend still writes to `/tmp/jaeger` or a container default directory, data continues landing on the ephemeral filesystem.

Illustrative example:

~~~text
PVC mount path:         /var/lib/jaeger
Backend data directory: /var/lib/jaeger/data
Backend log directory:  /var/log/jaeger
~~~

Here, trace data is written under `/var/lib/jaeger/data` and lands on the PVC; logs go to `/var/log/jaeger` with a different lifecycle. Actual paths and config field names depend on the backend. Mount only the data directories that need persistence; do not assume every file in the container needs a persistent volume.

If the backend uses multiple directories such as data, WAL, journal, or metadata, identify which directories must stay together. Splitting them across separate volumes when the backend expects atomicity can cause inconsistent state if snapshots or restores are not synchronized.

## 4. Choosing a Volume Type for the Workload

Kubernetes provisions storage via CSI provisioners, static volumes, or local persistent volumes. Choose based on durability, latency, Pod portability, and cost.

| Storage Type | Characteristics | When to Consider |
|---|---|---|
| CSI block volume | Block volume attached to a node and mounted with a filesystem | Workloads needing dedicated disks and re-attachment across nodes |
| CSI file/NFS volume | Network-shared filesystem | Only when the backend explicitly supports network filesystem semantics and concurrent access |
| Local PV | Local disk on a specific node with node affinity | Low-latency I/O needs where node pinning is acceptable |
| `emptyDir` | Tied to Pod lifecycle | Caches or scratch files; never for trace storage that must persist |
| `hostPath` | Mounts a path from the host node | Testing or special administrative cases; hard to manage and isolate |

CSI block volumes are usually easier to manage when Pods must reschedule onto other nodes and volumes need to detach/attach. Local PVs deliver strong I/O performance but pin the Pod to the node holding the disk; if the node fails, data remains inaccessible until the node or disk is repaired.

Do not pick NFS or a shared filesystem merely because multiple Pods can mount it simultaneously. An embedded database may rely on file locks, `mmap`, or local filesystem semantics; sharing a directory across multiple processes can corrupt data. Verify backend requirements before using `ReadWriteMany`.

## 5. Access Modes and the Single-Writer Model

Common access modes:

- `ReadWriteOnce` (RWO): volume can be mounted read-write by a single node at a time. Multiple Pods on the same node may still access it depending on the driver; RWO does not always imply single-Pod exclusivity.
- `ReadWriteOncePod` (RWOP): restricts mounting to a single Pod at a time if supported by the CSI driver and cluster.
- `ReadOnlyMany` (ROX): multiple nodes can mount read-only.
- `ReadWriteMany` (RWX): multiple nodes can mount read-write if supported by the storage driver.

With a file-backed local database, the safe model is normally one Jaeger instance owning one dedicated data directory. Never allow multiple replicas to write to the same database directory unless the backend is explicitly designed and supported for multi-writer access.

If multiple replicas are required for availability or throughput, use a distributed storage backend supported by Jaeger. Never scale a StatefulSet from one to multiple replicas sharing a single PVC in an attempt to achieve high availability.

## 6. StorageClass and Dynamic Provisioning

A StorageClass describes how Kubernetes provisions volumes via a provisioner. With dynamic provisioning, a PVC requests storage and the provisioner creates a matching PV.

Example PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: jaeger-local-data
  namespace: observability
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 50Gi
~~~

The StorageClass name `fast-ssd` is illustrative; replace it with an actual class from your cluster. If the storage backend requires volumes in the same zone as the node running the Pod, the StorageClass and scheduler must coordinate topology. With delayed binding, `volumeBindingMode: WaitForFirstConsumer` lets Kubernetes wait until the Pod is scheduled before provisioning the volume in the matching topology.

Verify:

~~~bash
kubectl get storageclass
kubectl get pvc -n observability
kubectl describe pvc jaeger-local-data -n observability
kubectl get pv
~~~

A PVC stuck in `Pending` may indicate a non-existent StorageClass, exhausted quota, provisioner failure, topology with no eligible nodes, or an unsupported access mode. Check Events in `describe` before altering manifests.

## 7. StatefulSet Fits Local Persistent Data

StatefulSets provide stable Pod identities and support `volumeClaimTemplates` to create a dedicated PVC per ordinal. This pattern fits when each replica requires its own data directory and volume lifecycle tied to each instance.

Example single-replica StatefulSet skeleton:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: jaeger-local
  namespace: observability
spec:
  serviceName: jaeger-local
  replicas: 1
  selector:
    matchLabels:
      app: jaeger-local
  template:
    metadata:
      labels:
        app: jaeger-local
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          volumeMounts:
            - name: data
              mountPath: /var/lib/jaeger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 50Gi
~~~

This is a Kubernetes skeleton illustrating volume lifecycle, not a complete production Jaeger manifest. Pin the image tag to a tested release; never use floating tags in production. Add Jaeger v2 configuration matching the actual storage extension and ensure the backend's data directory sits under `/var/lib/jaeger`. Service names, ports, probes, security contexts, and container settings must match the real deployment.

With `replicas: 1`, the StatefulSet creates one PVC for ordinal 0. Increasing replicas causes Kubernetes to create a separate PVC per ordinal, giving each Pod an independent data directory. This does not form a shared-data Jaeger cluster. Each replica has isolated storage and the Query service does not automatically federate data across separate local databases.

## 8. When to Use a Direct PVC vs. volumeClaimTemplates?

| Mounting Approach | Characteristics | Best Suited For |
|---|---|---|
| Standalone PVC referenced by `claimName` | Claim lifecycle managed independently of workload | Single instance or pre-provisioned volume |
| StatefulSet `volumeClaimTemplates` | Automatically creates a dedicated claim per ordinal | Stateful workloads needing per-replica data directories |
| Static PV | Admin pre-selects disks and binds topology | Local PVs or manually provisioned environments |

For a single local Jaeger instance, a standalone PVC may be simpler when only one Pod runs. A StatefulSet with `volumeClaimTemplates` is convenient when stable identity and per-ordinal volumes are desired. Pick one clear pattern and document how PVCs are retained during workload deletion or upgrades.

## 9. Local PersistentVolume and Node Affinity

A Local PV points to a disk or partition on a specific node. Because data cannot move automatically to another node, the PV requires `nodeAffinity` so the scheduler places the Pod only onto the node hosting that volume.

Example static local PV:

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: jaeger-local-pv
spec:
  capacity:
    storage: 100Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-storage
  local:
    path: /mnt/disks/jaeger
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - worker-observability-01
~~~

This example requires `/mnt/disks/jaeger` to exist and be prepared on node `worker-observability-01`. Administrators must format the filesystem, mount the disk, and verify permissions before creating the PV. Do not leave an empty host directory and assume data is protected.

Local PVs require a StorageClass with delayed binding so the scheduler factors in node affinity:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: local-storage
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
~~~

If the node hosting a local PV fails, the Pod cannot automatically move to another node and keep using the same disk. Node/disk recovery or backup restoration onto a new volume is required. Local PVs provide no automatic replication.

## 10. Filesystem Permissions

A PVC can mount successfully yet Jaeger still fails to write if the process UID/GID lacks permissions on the directory. This commonly occurs when images run as non-root or volumes are provisioned with different ownership.

Verify:

- The UID/GID used by the Jaeger process.
- Directory owner and mode on the volume.
- Whether the storage driver supports `fsGroup`.
- Whether SELinux/AppArmor or node policies block access.
- Whether a read-only mount was accidentally enabled.
- Whether the backend needs permission to create files, directories, locks, or call `fsync`.

Conceptual security context example:

~~~yaml
spec:
  securityContext:
    fsGroup: 10001
    fsGroupChangePolicy: OnRootMismatch
~~~

The value `10001` is illustrative. Choose `fsGroup` per the image's UID/GID and storage driver guidance. Never copy this number into production without checking the process identity. Some CSI drivers handle ownership differently or do not support `fsGroup`.

Avoid running containers as root solely to bypass permission errors when proper owner/group configuration works. If an init container is required to prepare permissions, use an approved image, command, and minimal privileges; avoid running recursive `chmod -R` across the entire volume on every startup if data is large, as this can delay Pod startup severely.

## 11. Capacity Planning and Disk Limits

Local storage needs sufficient capacity for traces across the retention window, metadata, internal indices, and headroom for compaction or backend operations. Initial estimate:

\[
\text{Data size} \approx
\text{spans/sec} \times
\text{bytes/span} \times
\text{retention (seconds)}
\]

Add backend overhead, WAL/journal, indices, temporary files, and operational headroom. This formula is only an estimate; measure disk growth using real payloads and the exact storage schema.

Illustrative example:

| Parameter | Assumed Value |
|---|---:|
| Ingestion rate | 300 spans/sec |
| Average on-disk size | 2 KB/span |
| Retention | 3 days |
| Estimated raw data | Roughly 155.5 GB |

That figure excludes indices, WAL, compaction, and headroom, meaning the `50Gi` PVC in earlier manifests is purely structural and unsuitable for this hypothetical workload. Base storage requests on real measurements.

A Kubernetes PVC request does not guarantee the backend will automatically prune old data. Jaeger storage backend retention settings and cleanup mechanisms must be verified separately. Monitor:

- Filesystem usage and available bytes.
- Hourly/daily growth rate.
- WAL/journal and temporary files.
- Retained trace/span or document count.
- Retention cleanup and deletion errors.
- Disk latency, IOPS, and write errors.

Alert before the disk reaches full thresholds. When the filesystem fills up, the backend may reject writes, fail to flush journals, or fail to restart.

## 12. Expansion and Changing PVC Capacity

If the StorageClass supports volume expansion, a PVC can be grown. Check `allowVolumeExpansion`:

~~~bash
kubectl get storageclass fast-ssd -o yaml
~~~

When supported, update `resources.requests.storage` on the PVC per your storage provider's procedure. Some filesystems expand online while others require a remount; behavior depends on the CSI driver and filesystem. Verify available space inside the Pod after expansion finishes.

Do not attempt to shrink a PVC by lowering the request in YAML and applying it; volume shrinking is generally unsupported in Kubernetes. If a smaller volume is needed, perform a backup/restore or migrate to a new volume per backend procedures.

## 13. Reclaim Policy and PVC Lifecycle

A PV's reclaim policy governs what happens when its PVC is deleted:

- `Retain`: preserves the PV and data for manual administrator handling.
- `Delete`: allows the provisioner to delete the underlying volume once the claim is released.

For trace data that must be kept, `Retain` reduces accidental deletion risk, though it requires a runbook for releasing and rebinding PVs. `Delete` is convenient for ephemeral environments or regenerable data, but risky if a claim is deleted by mistake.

Deleting a StatefulSet does not immediately guarantee PVCs created by `volumeClaimTemplates` will be deleted; behavior depends on StatefulSet retention policies and admin actions. Do not rely on assumptions here. Before rolling out or deleting workloads, inspect live PVCs/PVs and their reclaim policies.

Inspection commands:

~~~bash
kubectl get statefulset,pod,pvc,pv -n observability
kubectl describe pvc data-jaeger-local-0 -n observability
kubectl get pv jaeger-local-pv -o yaml
~~~

PVCs created by `volumeClaimTemplates` typically combine the template name and ordinal, though you should always check the actual names. Never delete a PVC merely to force a Pod recreation; that PVC may hold the sole copy of trace data.

## 14. Backups and Snapshots

PVCs preserve data across some Pod lifecycles, yet a PVC is not a backup. If files are deleted, the backend corrupts writes, the volume fails, or an operator deletes the claim by mistake, data may be unrecoverable.

A protection strategy should include:

- Volume snapshots aligned with CSI capabilities and consistency requirements.
- Application-aware backups if the backend requires flushing or checkpointing before snapshots.
- Storing backups in a separate failure domain from the source volume.
- Recording Jaeger, storage backend, and schema versions.
- Testing restores onto a brand-new volume.
- Verifying Jaeger can open the data directory and query traces after restoration.
- Periodically auditing backup age, success rates, and restore times.

Crash-consistent snapshots are not always application-consistent. If the backend actively writes a WAL or multiple coordinated files, a point-in-time snapshot may invoke database recovery logic. Follow the backend's backup guide and quiesce/flush prior to snapshotting if required.

Never mount the same data directory into a production Jaeger process and a test process simultaneously to test a backup. Restore onto an isolated volume away from live traffic and validate using a compatible version.

## 15. Pod Rescheduling and Node Failures

With CSI network/block volumes, a Pod can be scheduled onto another node and the volume detached/reattached if supported by the driver and topology. This transition takes time, during which Jaeger is unavailable.

With local PVs, Pods are pinned to the node hosting the disk. If that node is lost:

- The Pod may remain `Pending` or `Unknown`.
- The volume cannot attach to a different node.
- Data is accessible again only after the node/disk recovers or backups are restored.
- `PodDisruptionBudget` does not protect against unexpected node failures.

Do not configure anti-affinity or topology spread rules that prevent the Pod from running on the local PV's node. With local PVs, volume node affinity overrides Pod dispersion preferences.

## 16. One PVC per Replica

A StatefulSet with `volumeClaimTemplates` provisions a separate claim per Pod ordinal. This gives each process an independent data directory, which also means trace data is split across separate volumes.

Example:

~~~text
jaeger-local-0 -> PVC data-jaeger-local-0 -> disk A
jaeger-local-1 -> PVC data-jaeger-local-1 -> disk B
jaeger-local-2 -> PVC data-jaeger-local-2 -> disk C
~~~

These three Pods do not automatically share trace data. If the Query service reads only one Pod's storage, traces written to the other two Pods will not be found. Local storage does not automatically provide sharding, replication, or query federation.

For local embedded storage, starting with one replica is usually easier to manage. If HA or scale-out is required, use a supported distributed backend and design the Jaeger deployment accordingly, rather than multiplying Pods with isolated local databases.

## 17. Do Not Substitute emptyDir or hostPath for PVCs

`emptyDir` exists for the Pod's lifetime. Container restarts inside the same Pod retain `emptyDir`, but if the Pod is deleted and recreated, the data is lost. Thus `emptyDir` fits caches, scratch files, or regenerable data.

`hostPath` mounts a path from the node into the Pod. It couples the workload tightly to host filesystems and complicates quotas, permissions, backups, and scheduling. A Pod rescheduled onto a different node sees a different or empty directory. `hostPath` also widens container access to the node filesystem if misconfigured.

A Local PV is Kubernetes' structured representation of local disks with explicit capacity and node affinity compared to `hostPath`, though it still provides no data replication. Choose based on operational needs; never call `hostPath` persistent simply because files survive a container restart.

## 18. Configuring Retention and Cleanup

Persistent volumes hold files, while retention dictates how long traces remain stored. Without proper cleanup or retention policies in the backend, volumes grow until full.

Evaluate:

- Whether the backend supports TTL/retention.
- Whether cleanup runs in-process, during compaction, or as a separate job.
- Whether index/metadata entries are deleted synchronously with spans.
- Whether cleanup triggers I/O bursts or long locks.
- How the backend behaves under disk pressure.
- Whether ingestion limits or sampling are needed to control growth.

Never manually delete files inside the data directory while the backend is running. Manual deletion can corrupt metadata, WALs, or database structures. Use backend-supported APIs, commands, or retention mechanisms.

## 19. Diagnosing PVC and Local Storage Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| PVC `Pending` | StorageClass, quota, or provisioner error | `describe` PVC and inspect Events |
| Pod `Pending` | Node affinity or volume topology mismatch | `describe` Pod and PV |
| `Multi-Attach error` | RWO volume still attached to old node | Check old Pod, CSI attach state, and detach |
| Permission denied | Wrong UID/GID or filesystem ownership | Check process user, mount options, and `fsGroup` |
| Jaeger starts but traces vanish on restart | Using memory backend or data path outside PVC | Check storage config and mount path |
| Disk full | Insufficient capacity or inactive retention | Check filesystem usage, growth rate, and cleanup |
| Pod cannot reschedule | Local PV bound to lost node | Check node affinity and disk recovery options |
| Data directory lock error | Two processes opening DB or unclean shutdown | Check replica count and process lifecycle |
| Backend fails to open data after upgrade | Incompatible schema/data format | Check upgrade guide and backups |
| Snapshot restored but traces unreadable | Inconsistent snapshot or missing files/schema | Test application-aware backup/restore |
| PVC accidentally deleted | Reclaim/retention policy or admin mistake | Check audit logs, PV reclaim policy, and backups |

When investigating, collect Pod events, PVC/PV statuses, CSI events, container logs, filesystem usage, and backend logs. Never delete claims or format disks as a troubleshooting attempt before confirming whether data must be preserved.

## 20. Deployment Workflow

1. Verify the Jaeger v2 image includes the chosen file-backed storage component.
2. Read component configuration to confirm the exact data directory.
3. Determine if the backend requires a single writer, local filesystem, or special lock semantics.
4. Choose a CSI volume or local PV based on topology and recovery needs.
5. Create StorageClass/PV/PVC with suitable capacity, access mode, and reclaim policy.
6. Use a StatefulSet if per-replica identity and claims are needed.
7. Mount the volume at the exact data directory; configure UID/GID and security context.
8. Point the Jaeger v2 storage extension to the mounted directory.
9. Send sample traces, and confirm traces are stored and queryable.
10. Perform a controlled Pod restart and re-query the same trace ID.
11. Test rescheduling, node/volume failures, and backup/restore in staging.
12. Monitor disk usage, write errors, retention cleanup, and volume health.

Only promote to production after restart tests prove data reopens cleanly from the volume. A Ready Pod and Bound PVC alone do not prove the backend is writing to the PVC.

## 21. Operational Checklist

Before using local persistent storage for Jaeger:

- Confirmed the backend is file-backed; memory backends are not persistent.
- Component exists in the exact Jaeger v2 image and config schema matches the release.
- Backend data directory sits under the PVC mount.
- Access mode aligns with the single-writer model.
- Multiple replicas do not concurrently write to one local database directory.
- StorageClass and topology allow Pods to schedule properly.
- Local PVs have node affinity and a node/disk recovery runbook if used.
- PVC request has sufficient capacity and headroom.
- UID/GID, `fsGroup`, and filesystem permissions verified.
- StatefulSet and PVC lifecycles clearly understood.
- Reclaim policy prevents accidental data deletion.
- Retention/cleanup configured in the backend.
- Backups/snapshots and restores tested.
- Shutdown timeout is long enough to flush data as supported by the backend.
- Dashboards track PVC usage, filesystem space, disk latency, and write errors.
- Verified old traces remain queryable after a Pod restart.

## 22. Conclusion

PersistentVolumes enable Jaeger's file-backed data to survive Pod lifecycles, but only when the backend actually writes to the mounted directory. Memory storage never becomes durable through a PVC. Local databases generally require a single writer and a dedicated data directory; scaling replicas with separate PVCs does not create a storage cluster.

For Jaeger v2 on Kubernetes, verify the storage component and data path for your exact release, pick CSI volumes or local PVs per topology, choose StatefulSets/PVCs appropriately, configure filesystem permissions and capacity, and test both restarts and backup/restore. PVs/PVCs are one piece of durability; retention, replication, backups, and recovery still require dedicated design.
