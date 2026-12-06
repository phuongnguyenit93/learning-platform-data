# Evaluating Performance, Capacity, Backups, and Data Recoverability

A workload can run smoothly in terms of CPU and memory and still become slow or stop functioning because storage fails to meet its requirements. A database may require low write latency and high IOPS; a large-file processing service needs high throughput; a log-storing application can grow capacity rapidly; and critical systems must be able to recover data after accidental deletion, hardware faults, or an entire infrastructure zone outage.

Therefore, evaluating storage requires looking at four aspects together: **performance**, **capacity**, **backups**, and **recoverability**. In Kubernetes, PVCs and StorageClasses allow workloads to request volumes, CSI connects the cluster to storage systems, and snapshots and backup tools support data protection. However, creating a PVC or snapshot does not prove that the application achieves adequate performance or that data can be recovered within the committed timeframe.

In the **DevOps Orchestration Fundamentals** module, learners need to understand how workloads are orchestrated alongside cluster storage. This lesson explains how to evaluate storage against application needs, verify capacity and performance, design consistent backups, set RPO/RTO targets, and practice restores to verify data usability.

## Learning Objectives

After this lesson, learners can:

- Distinguish latency, IOPS, throughput, and capacity when evaluating storage systems.
- Interpret storage metrics by workload type and identify bottleneck indicators.
- Explain the roles of PV, PVC, StorageClass, CSI, and volume snapshots in Kubernetes.
- Plan capacity based on current data, growth rates, and headroom.
- Distinguish snapshots, replication, and backups; choose appropriate data protection strategies.
- Establish RPO/RTO objectives and verifiable restore procedures.

## 1. Four Aspects to Evaluate

### Latency: Time to Complete an I/O Operation

**Latency** is the time from when an application sends a read/write request until the operation completes or is acknowledged according to system semantics. Latency is typically measured in milliseconds (ms) or microseconds (µs). For transactional databases, low and stable write latency can be more important than maximum throughput.

Do not look only at average latency. A low average can hide prolonged slowdowns affecting users. Observe percentiles such as p50, p95, and p99:

- p50 represents median latency.
- p95 indicates 95% of operations finish at or below this level.
- p99 helps surface high-latency tails experienced by a small subset of requests.

If p50 is steady while p99 spikes sharply, the system may be experiencing bursts, queueing, I/O contention, or background activities such as snapshots, rebuilds, and garbage collection.

### IOPS: Input/Output Operations Per Second

**IOPS** (Input/Output Operations Per Second) indicates how many I/O operations complete per second. IOPS is helpful when workloads generate many small operations, such as databases with heavy random queries or metadata systems.

IOPS must always be evaluated alongside I/O size, read/write ratio, and latency. A volume achieving high IOPS with small blocks may not transfer large amounts of data. Conversely, a workload doing large sequential reads can reach high throughput with lower IOPS.

### Throughput: Data Transferred Per Second

**Throughput** is the amount of data read or written per unit of time, typically measured in MiB/s or GiB/s. It matters for video processing, backups, analytics, streaming, and copying large files.

A high-throughput system may still be unsuitable for a latency-sensitive database. Conversely, a volume provisioned with good throughput may be bottlenecked by the network, CPU, filesystem, queue depth, or node limits.

### Capacity: Storage Space

**Capacity** is the amount of data that can be stored. When planning, distinguish between provisioned capacity, actual used capacity, and remaining free space. A PVC requesting a given size does not mean all backend storage has already been written; provisioning can be thin provisioning or thick provisioning depending on the system.

Beyond application data, account for growth from logs, indexes, temporary files, journals, WAL/binlogs, snapshots, data replicas, and metadata. A database whose core dataset grows slowly can still fill a volume if WAL or logs are retained too long.

## 2. Interpreting Performance by Workload Type

No single metric represents storage quality. Profile the workload before choosing a volume type or tier.

| Workload Type | I/O Characteristics | Metrics Typically Prioritized |
|---|---|---|
| Transactional database | Many small operations, random reads/writes, commits requiring acknowledgment | p95/p99 latency, IOPS, fsync/write latency |
| Data warehouse or analytics | Sequential reads/writes, large files, data scans | Throughput, job completion time |
| Logging system | Continuous writes, capacity grows with traffic | Write throughput, latency, capacity, and retention |
| Object/file repository | Many files, varying sizes, network access | Throughput, request latency, concurrency, and capacity |
| Cache or scratch data | Temporary data, regenerable | IOPS/throughput, regeneration time, and cost |

Identify typical I/O size, read/write ratio, concurrency, queue depth, peak load windows, and application sensitivity to latency. Benchmarks should closely simulate real access patterns; a large sequential test does not represent a transactional database.

### Reading Latency Alongside Queue Depth

When many requests wait on storage simultaneously, queue depth rises and drives latency up. If increasing concurrency pushes throughput to a ceiling and p99 latency climbs rapidly, the backend may be nearing its limit. Adding more Pods accessing the same volume or backend can worsen contention instead of improving performance.

### Distinguishing Volume Performance from Application Performance

Latency observed by an application can include time spent in the client, filesystem, kernel, network, storage controller, and backend. Therefore, correlate metrics across layers: application, node, CSI driver, and storage system. Looking only at volume metrics can miss CPU throttling, lock contention, network congestion, or how the application issues I/O.

## 3. Storage in Kubernetes: PV, PVC, StorageClass, and CSI

Kubernetes separates a workload's storage request from how the backend is provisioned.

- **PersistentVolume (PV):** represents a storage resource usable by Pods.
- **PersistentVolumeClaim (PVC):** an application's request for capacity, access modes, and storage properties.
- **StorageClass:** describes a storage tier and provisioner used to dynamically create volumes.
- **Container Storage Interface (CSI):** the interface enabling Kubernetes to coordinate with storage drivers for creating, attaching, mounting, resizing, and snapshotting volumes as supported by the driver.

Example PVC requesting 100 GiB from StorageClass `fast-ssd`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-data
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 100Gi
```

If the StorageClass supports dynamic provisioning and the CSI provisioner is running, Kubernetes can ask the backend to create a matching volume and bind the PV to the PVC. Pods reference the PVC instead of needing to know underlying storage device details.

Example Pod using the claim:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: database-check
spec:
  containers:
    - name: tools
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: database-data
          mountPath: /var/lib/database
  volumes:
    - name: database-data
      persistentVolumeClaim:
        claimName: database-data
```

The Pod above merely illustrates how to mount a claim; in real environments, do not arbitrarily attach a volume holding database data to an inspection Pod while the primary database is running. Concurrent access must follow backend and application semantics.

### Access Modes Are Not Data Locking Mechanisms

Access modes such as `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`, and `ReadWriteOncePod` describe how a volume can be mounted within backend and driver capabilities. They do not replace application-level locking or consistency guarantees when multiple processes write to the same data.

For example, `ReadWriteOnce` generally allows a volume to be mounted read-write by one node at a time; multiple Pods on the same node may still share access depending on backend and configuration. `ReadWriteMany` is suitable only when the driver/backend supports multi-node read-write access. Consult the CSI driver and storage platform documentation.

### VolumeMode: Filesystem and Block

A PVC can use `Filesystem` or `Block` depending on application and driver requirements. Filesystem is normally mounted to a path inside the container. Raw block is exposed to the container as a block device for the application to manage formatting and I/O itself. Selecting the wrong mode can prevent the application from reading the volume or require manual formatting steps.

### Binding and Topology

For storage tied to a zone or node, volume location affects where a Pod can run. A StorageClass with `volumeBindingMode: WaitForFirstConsumer` can delay volume provisioning/binding until the scheduler knows the Pod's placement, ensuring the volume is created in the right topology. When using zonal volumes, ensure Pods can be scheduled in the zone containing the volume.

## 4. Selecting a StorageClass and Verifying Provisioned Performance

StorageClass names like `fast-ssd` or `standard` are merely cluster-defined labels; they do not by themselves guarantee specific IOPS or latency. Actual parameters depend on the provisioner, backend, and cloud or storage appliance configuration.

When selecting a StorageClass, verify:

- Media type or tier: SSD, HDD, network block, file, or object.
- Maximum IOPS and throughput, and whether limits are per-volume or shared across the backend.
- Expected latency and behavior under burst workloads.
- Burst credit mechanisms, throttling, or volume-size-based performance scaling.
- Resize, snapshot, clone, and replication capabilities.
- Topology, zones, per-node attach limits, and volume count limits.
- Encryption, key management, reclaim policy, and recoverability.

Some backends scale performance with volume size; others require choosing a separate tier or provisioned IOPS. Test using expected capacity and concurrency, as benchmark results on small volumes can differ from production volumes.

Do not simply pick the most expensive volume. Classify workloads by requirements, choose the appropriate tier, and measure p95/p99 latency, throughput, and IOPS under realistic load. For critical applications, establish alert thresholds and validation checks after changing a StorageClass or tier.

## 5. Planning Capacity and Growth

Provisioned capacity must be based on current data, growth rate, retention, and headroom.

A simple estimation formula:

\[
\text{Capacity}_{planned} \approx
\text{Data}_{current} \times (1 + g)^t
\times (1 + o) \times (1 + h)
\]

Where `g` is the growth rate per period, `t` is the number of forecast periods, `o` is the overhead ratio, and `h` is the headroom ratio. This formula suits relatively steady growth; for seasonal data or fluctuating workloads, use daily/weekly historical data and peak load scenarios.

### Capacity Calculation Example

A database currently uses 600 GiB of data. Growth is projected at 5% per month over 6 months. Estimated data size:

\[
600 \times 1.05^6 \approx 804 \text{ GiB}
\]

Adding 15% for indexes, WAL, and overhead, plus 20% headroom to avoid running volumes chronically near full, the preliminary budget is:

\[
804 \times 1.15 \times 1.20 \approx 1{,}109 \text{ GiB}
\]

You can provision near 1.1 TiB or larger according to backend allocation increments. This is an estimate; inspect WAL retention, snapshot growth, backup staging, and maximum volume size limits.

### Monitoring Volume Fill Rate

Do not alert only when a filesystem is near 100%. Track:

- Used and available space per volume/filesystem.
- Daily or weekly capacity growth rate.
- Remaining inodes if the filesystem uses finite inodes.
- Growth of logs, WAL/binlogs, indexes, and temporary files.
- Space consumed by snapshots, backups, and data copies on the backend.
- Estimated time to full based on recent growth rate.

A volume with 20% free space growing 10% per day may need attention sooner than a volume with 5% free space that is barely growing. Forecasting time to full helps plan resizes or cleanup before applications are impacted.

### Expanding a PVC

If the StorageClass and CSI driver support expansion, you can increase a PVC's `spec.resources.requests.storage`. Example:

```bash
kubectl patch pvc database-data -p '{"spec":{"resources":{"requests":{"storage":"150Gi"}}}}'
kubectl get pvc database-data
kubectl describe pvc database-data
```

After the backend expands, the filesystem may resize online or upon remount depending on the filesystem, driver, and Kubernetes version. Growing a PVC generally does not mean a volume can be shrunk. Before resizing, verify StorageClass/CSI support and ensure a valid backup exists.

## 6. How Do Snapshots, Replication, and Backups Differ?

These three mechanisms are frequently mentioned together, yet serve different goals.

| Mechanism | Primary Goal | Limitations to Understand |
|---|---|---|
| Snapshot | Captures volume state at a point in time or per backend semantics | May depend on the same backend/failure domain; does not automatically guarantee application consistency |
| Replication | Maintains data copies on another node, zone, or system to improve availability | Logic errors or accidental deletions can propagate to replicas; does not replace backup history |
| Backup | Stores data copies usable for recovery after incidents or operational errors | Requires verifying integrity, retention, access permissions, and restore capability |

Snapshots are very useful for fast recovery points or as sources for cloning/testing. However, snapshots stored in the same storage account, cluster, or failure domain can be lost alongside the primary system. Backups need copies in an isolated location matching your risk model—such as a different account/project, different region, or independent backup system.

Replication can enable failover if a node or zone fails, but if an application writes corrupt data or ransomware encrypts files, those changes may be replicated too. Backups retain historical recovery points under retention policies so you can roll back to before the fault occurred.

## 7. Creating Snapshots in Kubernetes

Kubernetes supports volume snapshots through the CSI snapshot mechanism when the cluster has the snapshot controller installed and the CSI driver supports the feature. `VolumeSnapshotClass` describes how snapshots are created for a backend type.

Example `VolumeSnapshot` declaration:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: database-data-before-upgrade
spec:
  volumeSnapshotClassName: csi-snapshot-class
  source:
    persistentVolumeClaimName: database-data
```

Inspect status:

```bash
kubectl get volumesnapshot
kubectl describe volumesnapshot database-data-before-upgrade
```

Snapshots succeed only when CRDs, snapshot controller, CSI snapshotter, and backend support them. Check `readyToUse`, restore size, creation time, and errors in Events. The mere existence of the API object does not mean the snapshot has completed or is restorable.

A new PVC can be created from a snapshot using `dataSource` if supported by the CSI driver and backend:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-data-restore-test
spec:
  storageClassName: fast-ssd
  dataSource:
    name: database-data-before-upgrade
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Gi
```

The restored PVC must have capacity and a StorageClass compatible with the snapshot. When restoring into another namespace or cluster, confirm snapshot access permissions and how the backend shares snapshots across those scopes.

## 8. Data Consistency During Backups

A block-level snapshot captures volume state at a point in time, while an application may be actively writing data or updating multiple related files. Distinguish between:

- **Crash-consistent:** a state similar to sudden power loss; the filesystem or database may require journal recovery on startup.
- **Application-consistent:** the application has been brought to a backup-safe state—such as flushing buffers, completing transactions, locking/quiescing writes, or using a dedicated backup tool.

For databases, prefer native backup mechanisms or integrations that understand transaction logs/WAL. Full backups combined with incremental backups and log shipping may be necessary for point-in-time recovery. Volume snapshots can be part of the workflow, but must follow the database and backend's consistency guidelines.

If an application writes data across multiple PVCs, snapshotting each volume independently can produce mismatched points in time. A transaction might be written to volume A but not yet to volume B. When consistency groups or multi-volume simultaneous snapshots are needed, use features actually supported by the backend/CSI or coordinate application quiescing before snapshotting.

Backups must also record metadata needed for recovery: Kubernetes manifests, StorageClass configurations, PVC/PV details, required Secrets or keys, application versions, and dependency startup order. Good data without encryption keys or connection configs may be unusable.

## 9. RPO and RTO: Setting Measurable Recovery Targets

**Recovery Point Objective (RPO)** is the maximum amount of data loss an organization can accept, usually expressed in time. A 15-minute RPO means that in the considered incident scenario, the organization accepts recovering to a data point no older than roughly 15 minutes before the incident.

**Recovery Time Objective (RTO)** is the target time to restore a service to an acceptable operating level after an incident. RTO may include time for detection, recovery decision, resource provisioning, data restoration, integrity verification, and returning traffic.

Example:

| Objective | Example Target | Design Consequence |
|---|---:|---|
| RPO | 15 minutes | Backups/logs must have frequency and latency sufficient to stay within this data loss limit |
| RTO | 2 hours | Volume provisioning, restore, verification, and traffic cutover must finish within 2 hours |

Daily backups may fail to meet a 15-minute RPO without transaction logs or appropriate incremental backup mechanisms. Even a snapshot created instantly does not guarantee a 2-hour RTO if backend restoration takes many hours or the application requires complex manual verification.

RPO/RTO should be set per service and data criticality. Not every PVC in a cluster needs the same policy. Regenerable caches accept different RPO/RTO targets than transactional databases or document repositories.

## 10. Designing Backup and Retention Policies

A backup policy should clearly specify:

- Scope: which PVCs, databases, objects, Kubernetes configurations, Secrets, and dependencies require protection.
- Frequency: how often full backups, incremental backups, snapshots, and log backups run.
- Retention: how many daily/weekly/monthly copies to keep and mandatory retention periods.
- Location: where copies are stored and whether they are separated from the primary cluster/account/region.
- Security: encryption in transit and at rest, key management, access controls, and auditing.
- Immutability: whether mechanisms prevent deleting/modifying backups during the protection window.
- Verification: checking checksums, catalogs, job statuses, and periodic test restores.
- Ownership: who receives alerts, handles failed backups, and approves recoveries.

The 3-2-1 rule is commonly used as a guideline: maintain multiple copies, store them on different media types or independent systems, and keep at least one copy at an offsite location. This can be extended with offline or immutable copies to reduce the risk of deletion alongside primary data. Crucially, copies must be independent with respect to the risks the organization aims to withstand.

Do not treat a successful backup Job run as sufficient proof. Verify that data was created, fully transferred, stored in the right location, decryptable, and restorable. Monitor backup age, duration, size, error rate, and days since the last restore test.

## 11. Practicing Recovery and Validating Data

A restore workflow typically involves these steps:

1. Identify the incident and select a recovery point meeting RPO.
2. Select the appropriate backup/snapshot and verify status, checksums, keys, and metadata.
3. Prepare the target namespace, StorageClass, PVC, or backend with sufficient capacity and performance.
4. Restore data to an isolated volume or database; avoid overwriting production data before confirming scope.
5. Start applications in proper dependency order and perform native recovery if required by the database.
6. Verify schema, record counts, checksums, transaction logs, and business constraints.
7. Measure completion time against RTO and record data loss relative to the incident time to evaluate RPO.
8. Switch traffic or replace primary data only after an operational decision and integrity confirmation.

Restore drills should be conducted periodically in an isolated environment. Tests should measure real duration, confirm data readability, and validate application functionality. If you only check that a snapshot shows Ready without ever restoring it, your organization still does not know whether recovery meets RTO.

### Example: Inspecting a PVC After Restore

After creating a PVC from a snapshot, mount it into an isolated inspection Pod and read data in an application-appropriate way. For databases, use native verification tools and an isolated copy; never start two database instances writing concurrently to the same volume.

```bash
kubectl get pvc
kubectl describe pvc database-data-restore-test
kubectl get pods -o wide
kubectl get events --sort-by=.lastTimestamp
```

These commands verify basic Kubernetes states. Data integrity must be verified with application tools, checksums, or business reconciliation checks; `Bound` only shows the PVC is linked to a PV, not that the data inside is valid.

## 12. Observing and Diagnosing Storage

When an application is slow or Pods fail to start due to volumes, check from the claim down to the backend:

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| PVC `Pending` | No matching StorageClass, provisioner error, quota, or unsatisfied topology | PVC Events, StorageClass, CSI controller, and backend quotas |
| Pod `Pending` due to volume | Unbound PVC, volume topology, or attach limits | Pod Events, PV node affinity, zones, and CSI attach limits |
| `FailedMount` or `FailedAttachVolume` | Driver, permissions, device, or backend error | Kubelet Events, CSI node/controller logs, and volume status |
| Application slows under rising I/O | Latency, IOPS, throughput, or queueing hitting limits | p95/p99 latency, IOPS, throughput, queue depth, and backend metrics |
| Volume nearly full | Rapid growth of data, logs, WAL, or snapshots | Filesystem usage, inodes, growth rate, and retention |
| PVC resize not completing | Unsupported by StorageClass/CSI/backend or filesystem resize failed | PVC conditions, CSI events, filesystem, and driver documentation |
| Snapshot not `readyToUse` | Snapshot controller, CSI snapshotter, or backend error/incomplete | VolumeSnapshot Events, controller logs, and backend status |
| Restore succeeds but app cannot use data | Inconsistent backup, missing keys/configs, or incomplete recovery | Database logs, application checks, schema, and metadata |

Basic inspection commands:

```bash
kubectl get storageclass
kubectl get pv,pvc -A
kubectl describe pvc <claim-name>
kubectl describe pod <pod-name>
kubectl get volumesnapshot -A
kubectl get events -A --sort-by=.lastTimestamp
```

For deeper investigation, inspect metrics from the CSI driver and backend storage. Kubernetes Events show where provisioning, attaching, or mounting failed, but do not necessarily explain latency or physical device health. Cross-check with provider or storage system dashboards.

## 13. Common Misconceptions

**A Bound PVC means storage is fast enough.** `Bound` only indicates the claim is attached to a PV. Performance must be tested for latency, IOPS, throughput, and actual I/O patterns.

**PVC capacity equals remaining backend space.** A PVC reflects requested or allocated volume size. The backend may use thin provisioning, quotas, or shared pools; monitor space at both volume and pool levels.

**Snapshots are complete backups.** Snapshots may share the same failure domain, lack application consistency, or depend on original keys and backends. Independent backups and restore tests are required.

**Replication prevents accidental deletion.** Replication typically copies erroneous changes or encrypted data as well. Point-in-time backups and delete-protected retention are needed.

**ReadWriteMany guarantees safe multi-process writes.** Access mode describes volume mounting capability, not file locking, transactions, or application-level data synchronization.

**Expanding a PVC always finishes immediately.** Backends, CSI drivers, and filesystems may have separate resize steps or limits. Verify status until the filesystem inside the Pod actually reflects the new size.

**A successful backup means restore will work.** Only an actual recovery test proves that data, keys, metadata, tools, and procedures are sufficient to restore the service.

## 14. Principles for Operating Reliable Storage

- **Measure by workload:** use latency percentiles, IOPS, throughput, queue depth, and read/write ratios to select tiers.
- **Plan capacity:** factor in data, overhead, retention, growth rates, and headroom; alert before volumes fill up.
- **Inspect the full Kubernetes chain:** PVC, PV, StorageClass, CSI, topology, nodes, and backend.
- **Protect data according to risk:** combine snapshots, backups, replication, and independent copies aligned with targets.
- **Set clear RPO/RTO targets:** define acceptable data loss and recovery times per service.
- **Test restores:** measure timing, verify integrity, and validate application operation in isolated environments.
- **Protect backups:** use encryption, key management, least privilege, retention, and immutable/offsite copies where appropriate.
- **Monitor and drill:** track backup age, capacity, latency, CSI errors, and restore times; update runbooks after every drill.

Reliable storage must satisfy speed, capacity, and recoverability together. Kubernetes provides objects to request and attach volumes, while actual quality depends on the CSI driver, backend, how the application issues I/O, and data protection workflows. When you measure workloads accurately, forecast growth, establish RPO/RTO, and regularly rehearse restores, teams know data can be recovered under committed conditions.
