# Testing Persistent Storage When Workloads Move Across Nodes

A Pod can be deleted, recreated, or moved to another node during rollouts, drains, autoscaling, or node failure handling. When a workload uses a PersistentVolumeClaim (PVC), data must remain intact after the Pod is rescheduled and the volume is mounted on the new node. A Pod returning to `Running` does not prove data durability: the wrong volume could be mounted, data may not have been flushed, database recovery may be incomplete, or partial transactions may be lost.

Testing must verify both the Kubernetes lifecycle and application-level correctness: the PVC still points to the right PersistentVolume (PV), CSI detach/attach and mount operations succeed, the new Pod runs on a compatible node, pre-incident data remains readable, and the application resumes writing without data corruption or unintended concurrent writers. This lesson covers how to build controlled tests for stateful workloads, focusing on Kubernetes, PVCs, StatefulSets, and CSI.

## Distinguishing Pod Lifecycle from Data Lifecycle

A Pod is a replaceable object. When a Pod is deleted or a node is lost, a controller can create a new Pod matching the desired state. A container's writable filesystem layer is ephemeral; data written there is not guaranteed to survive Pod replacement.

A PVC represents a workload's storage request. A PVC binds to a PV; the PV represents a volume provisioned by a storage backend or declared by an administrator. The CSI driver coordinates provisioning, attaching, detaching, mounting, and any storage operations supported by the backend.

| Component | Lifecycle | What to Verify on Node Change |
|---|---|---|
| Pod | Replaceable by Deployment/StatefulSet/Job controller. | New Pod is created, scheduled, and Ready. |
| Container writable layer | Tied to a container instance. | Never rely on this layer for data surviving Pod replacement. |
| PVC | Often outlives individual Pods; StatefulSets may create per-ordinal PVCs. | PVC remains `Bound` and new Pod references the right claim. |
| PV | Represents the volume and has its own lifecycle/reclaim policy. | PV still points to the exact backend volume and matching topology. |
| CSI controller/node plugin | Executes operations against the storage backend and node. | Attach/detach/mount/unmount finish cleanly with no stuck operations. |
| Application data | Follows filesystem/database/object-store semantics. | Records, files, transactions, and checksums meet defined consistency criteria. |

Restarting a Pod on the same node does not test detaching and re-attaching on another node. Conversely, a Pod running on a new node does not prove data was neither lost nor corrupted. Both check groups must run separately and be linked in the same test plan.

## Kubernetes Storage Model to Understand Before Testing

### PV, PVC, and StorageClass

- **PersistentVolume (PV):** Cluster resource representing a specific volume.
- **PersistentVolumeClaim (PVC):** Namespace/workload storage request specifying size, access mode, and optionally StorageClass.
- **StorageClass:** Describes the provisioner and volume provisioning policy, such as disk type, topology, reclaim policy, and volume binding mode.
- **CSI driver:** Integrates Kubernetes with a storage backend via standard operations like provision, attach, mount, expand, and snapshot when supported by the driver.

With dynamic provisioning, a PVC can trigger the CSI provisioner to create a new volume. Once bound, the claim's `spec.volumeName` points to the PV. Tests must record PVC name, PV name, volume handle/backend identifier, and zone/region where obtainable via permitted tools.

### Access Modes Do Not Equal Application-Level Locking

| Access Mode | General Meaning | Testing Notes |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by a single node at a time. | Does not mean only one Pod can read/write; multiple Pods on the same node can share the volume if the driver and filesystem permit. |
| `ReadOnlyMany` (ROX) | Volume can be mounted read-only by multiple nodes. | Backend/driver must support these semantics. |
| `ReadWriteMany` (RWX) | Volume can be mounted read-write by multiple nodes. | Must test locking, cache consistency, and concurrent-write semantics of the filesystem/backend. |
| `ReadWriteOncePod` (RWOP) | Volume can be mounted read-write by only one Pod in the cluster. | Requires appropriate CSI support; verify Kubernetes/driver versions and attach behavior. |

RWO is often misunderstood as "a single Pod." RWO restricts by node; RWOP expresses single-Pod enforcement when the CSI driver supports it. Access modes are bind/mount constraints enforced jointly by Kubernetes and the driver, not replacements for application locking or transactions.

### Topology and Volume Binding

Some volumes can attach to multiple nodes within the same zone but cannot move across zones. A Local PersistentVolume is tied to a specific node. Cloud block disks typically attach to one node at a time and are constrained to an availability zone.

StorageClass `volumeBindingMode: WaitForFirstConsumer` delays provisioning/binding until a consumer Pod exists, letting the scheduler factor in topology and scheduling constraints. With `Immediate`, a volume may be provisioned before knowing which node/zone the Pod will run on, which can leave the Pod unschedulable if topology is incompatible.

When a workload changes nodes, check whether the new node shares a topology supported by the volume. If a volume is zone-bound and the Pod is forced into another zone, the Pod may stay `Pending` with topology/attach errors. This is not necessarily data loss; it is a volume locality constraint that must be accounted for in HA design.

### Reclaim Policy and Claim Lifecycle

A PV's reclaim policy is typically `Retain` or `Delete`:

- `Retain`: When the PVC is deleted, the PV and backend data are preserved for manual handling per procedure.
- `Delete`: When the PVC is deleted, the provisioner may delete the PV and corresponding backend volume.

Reclaim policy governs behavior after a claim is deleted, not after a Pod is deleted. In node-migration tests, do not delete the PVC to "check if data survives." Keep the claim intact and observe the replacement Pod reusing the volume.

A StatefulSet creates PVCs from `volumeClaimTemplates` by ordinal, such as `data/database-0`. By default, PVCs are retained when a StatefulSet scales down or is deleted; if `persistentVolumeClaimRetentionPolicy` is configured with `Delete` behavior, PVCs may be deleted per lifecycle policy. Always inspect the actual configuration before testing and never assume data is preserved if the policy was changed.

## Defining What Counts as a Successful Test

Before building tests, write measurable pass/fail criteria. A typical criteria set includes:

1. **Identity:** The new Pod uses the exact PVC/PV and backend volume identifier recorded before the fault.
2. **Placement:** The new Pod schedules onto the expected node or another node with valid topology.
3. **Attach/mount:** CSI completes detach from the old node and attach/mount on the new node within target time.
4. **Durability:** Every record confirmed committed before the fault remains readable after workload recovery.
5. **Integrity:** Checksums, sequence numbers, database consistency checks, or business invariants are unviolated.
6. **Availability:** The workload recovers within the defined RTO; downtime is measured from fault injection until ready.
7. **No split-brain:** No two simultaneous writers exist on the same volume when the backend supports only single-node attachment.
8. **Recovery:** The application resumes new writes and new data survives a subsequent restart/relocation.
9. **Observability:** Failures can be isolated across scheduler, CSI controller, node plugin, storage backend, or application recovery.

RPO/RTO must match workload requirements. For a file service, RPO might be zero loss of files acknowledged as durably written; for a database, transaction commit and consistency levels must be defined. Never use Pod `Ready` status as a proxy for RPO.

## Preparing a Safe Test Environment

Testing node failures and storage detaches can disrupt workloads or cause data loss if a backend or driver has bugs. Use a test/staging cluster and dedicated data volumes. Never run fault injection on production simply by copying commands from this guide.

Before starting:

- Choose a StorageClass and CSI driver actually used in production or configured identically.
- Use dedicated PVCs, synthetic data, and a test namespace.
- Verify the node pool has at least two eligible nodes if testing node relocation.
- Record current node, zone, PV, PVC, volume handle, and Pod.
- Check PV reclaim policy and StatefulSet PVC retention policy.
- Take a backup/snapshot using storage/database tools and verify restore capability if the test risks corrupting data.
- Identify who is authorized to stop the test and define abort conditions.
- Monitor CSI controller, CSI node plugin, kubelet, scheduler, and storage provider events.
- Ensure no other workload accesses the test volume.

### Recording Initial State

```bash
# Inspect nodes and zones
kubectl get nodes -L topology.kubernetes.io/zone

# Inspect StorageClasses
kubectl get storageclass
kubectl describe storageclass <storage-class>

# Inspect PVCs and PVs in the test namespace
kubectl get pvc,pv -n storage-test

# Inspect Pod, node placement, and volume claims
kubectl get pods -n storage-test -o wide
kubectl describe pod <pod-name> -n storage-test

# Record the PV bound to the claim
kubectl get pvc <claim-name> -n storage-test -o yaml
kubectl get pv <pv-name> -o yaml
```

These are read-only state commands. Before sharing outputs, scrub sensitive data such as credentials, private volume endpoints, or unnecessary metadata.

## Creating a Stateful Test Workload

For applications needing stable identity and volumes, a StatefulSet is well suited for testing. The example below creates Pod `storage-check-0` with a dedicated PVC from `volumeClaimTemplates` and writes a heartbeat line to the volume.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: storage-check
  namespace: storage-test
spec:
  clusterIP: None
  selector:
    app: storage-check
  ports:
    - name: unused
      port: 80
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: storage-check
  namespace: storage-test
spec:
  serviceName: storage-check
  replicas: 1
  selector:
    matchLabels:
      app: storage-check
  template:
    metadata:
      labels:
        app: storage-check
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: writer
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              i=0
              while true; do
                i=$((i + 1))
                printf '%s,%s\n' "$i" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> /data/records.csv
                sync
                sleep 5
              done
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: <storage-class>
        resources:
          requests:
            storage: 2Gi
```

`<storage-class>` is a placeholder to replace with the test StorageClass. The image is illustrative; real pipelines should use an approved image pinned by digest. `sync` requests filesystem flushing but does not replace database durability guarantees or verify `fsync` per application semantics. A heartbeat file verifies basic read/write survival, not transaction consistency.

After creating the StatefulSet, verify the Pod and PVC were created:

```bash
kubectl get statefulset,pods,pvc -n storage-test -o wide
kubectl get pod storage-check-0 -n storage-test -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl exec -n storage-test storage-check-0 -- tail -n 10 /data/records.csv
```

Record the initial node and last sequence number. When testing an actual database, use an appropriate workload generator to commit uniquely identified transactions, record commits, and run consistency checks after recovery.

## Relocation and Recovery Scenarios to Test

No single scenario covers every failure mode. Start with graceful drain before testing abrupt node failure, topology constraints, and CSI faults in an isolated environment.

| Scenario | Fault Injected | Outcomes to Observe |
|---|---|---|
| Controlled Pod deletion | Pod deleted while node stays healthy. | Controller creates new Pod; volume remounts; data intact. |
| Node cordon and drain | Node stops accepting new Pods; workloads evicted per procedure. | Pod schedules onto an eligible node; detach/attach finishes. |
| Abrupt node shutdown | VM/node stops without graceful termination. | Node failure detected, safe fencing/attach, workload recovers within RTO. |
| Node replacement in same zone | Old node replaced by another node in matching topology. | Volume attaches to new node with data preserved. |
| Cross-zone scheduling | Pod may schedule in another zone. | If volume supports cross-zone, attach succeeds; otherwise Pod stays `Pending` with clear topology reason. |
| CSI controller/node plugin restart | Storage components restarted during test. | In-flight operations retry/reconcile; no bad mounts/attaches or data loss. |
| Slow or failed attach/detach | Simulate slow backend responses or failed operations. | Events/conditions surface errors; no unauthorized dual writers; self-recovers when backend returns. |
| Node loses control plane connectivity | Kubelet/API connectivity interrupted. | No split-brain; unreachable node handled per timeout and fencing policy. |
| Snapshot and restore | Create snapshot then restore into a new PVC. | Data at restore point is readable and passes consistency checks. |

Progress from low-risk to higher-impact scenarios. Never force-detach volumes or delete Node objects to simulate power-off unless you fully understand provider semantics; improper actions can convince the backend a volume is free while the old node is still writing.

## Scenario 1: Pod Replaced on the Same Node

The goal is verifying data does not depend on the container instance. Record sequence numbers and checksums, delete the StatefulSet-managed Pod in the test namespace, and observe the new Pod.

```bash
# Record current Pod/node and data
kubectl get pod storage-check-0 -n storage-test -o wide
kubectl exec -n storage-test storage-check-0 -- tail -n 5 /data/records.csv

# Delete test Pod; StatefulSet recreates the same ordinal
kubectl delete pod storage-check-0 -n storage-test

# Watch the new Pod
kubectl get pods -n storage-test -w
```

Once the new Pod is Ready:

```bash
kubectl get pod storage-check-0 -n storage-test -o wide
kubectl exec -n storage-test storage-check-0 -- tail -n 10 /data/records.csv
kubectl get pvc -n storage-test
```

Expected results: ordinal PVC name stays intact, PV and volume handle are unchanged, previous lines remain readable, and new sequence numbers continue incrementing. This scenario does not verify attaching to a different node if the Pod reschedules onto the same node.

## Scenario 2: Cordon and Drain to Move Workload Across Nodes

This tests graceful node maintenance. First identify the node running the Pod and another node capable of mounting the volume per topology. Then cordon and drain the source node in the test cluster.

```bash
# Record the node currently running the workload
kubectl get pod storage-check-0 -n storage-test -o wide

# Prevent scheduler from placing new Pods on the old node
kubectl cordon <source-node>

# Evict regular workloads from the old node
kubectl drain <source-node> --ignore-daemonsets
```

`kubectl drain` can be blocked by PodDisruptionBudgets, unmanaged Pods, local data, or other constraints. Do not add `--disable-eviction` or force flags just to make the test pass; inspect blockers and handle them per plan. `--ignore-daemonsets` skips DaemonSet-managed Pods rather than deleting them.

Watch Pod recreation and volume attachment:

```bash
kubectl get pods -n storage-test -o wide -w
kubectl get pvc -n storage-test
kubectl get pv <pv-name>
kubectl get volumeattachments.storage.k8s.io
```

`VolumeAttachment` is used by drivers that attach/detach volumes via `external-attacher`; not all volume types or drivers create this object. Where present, check node, volume handle, attached state, and events.

Once the new Pod is Ready, verify:

- The Pod runs on a different node than the source node.
- The PVC remains `Bound` to the original PV.
- The volume detached from the old node and attached to the new node per backend capability.
- Data confirmed written before drain remains readable.
- Sequences/checksums have no unexpected gaps or corrupted records beyond defined criteria.
- The application continues writing without filesystem or database recovery errors.

After testing completes, if the node remains in use, you can `uncordon` per test plan:

```bash
kubectl uncordon <source-node>
```

Never uncordon a genuinely unhealthy node just to wrap up a test. If the node is being replaced or removed from the pool, follow infrastructure decommissioning procedures.

## Scenario 3: Abrupt Node Failure

Drain simulates controlled maintenance, not power loss or kernel crashes. To test node failure, use a test environment and fault injection/provider controls that stop a VM or isolate a node in a controlled manner. Record fault timestamp, node status, detection time, and Pod recovery time.

Observation steps:

1. Record the last sequence confirmed durable by the application.
2. Stop the source node via the approved test harness/provider procedure.
3. Watch Node conditions, Pod status, and StatefulSet events.
4. Track node-unreachable wait duration, eviction, and new Pod creation.
5. Watch CSI detach/attach, volume operations, and any Multi-Attach errors.
6. Once the new Pod is Ready, inspect records, checksums, transaction logs, and application recovery.
7. Record actual RPO/RTO and compare against targets.

**Fencing warning:** If the old node merely lost control plane communication while still running and able to reach storage, attaching the same volume read-write on a new node can create two concurrent writers. For single-writer block storage, verify the old node is fenced/powered off or that the backend guarantees safe detach before letting the new node write. Never force-detach a volume simply to reduce recovery time without proving the old node can no longer write.

A good result is not merely a running new Pod. You must prove the volume was not improperly attached concurrently, database/filesystem recovery succeeded, and committed transactions were not lost beyond RPO.

## Scenario 4: Zone-Constrained Volume Topology

A volume may only attach within the zone where it was created. If the source node is in `zone-a`, the new Pod must schedule onto a node compatible with the PV. The scheduler and CSI topology must coordinate so they do not pick a node unable to use the volume.

Inspect node zones and PV topology:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pv <pv-name> -o yaml
kubectl describe pod storage-check-0 -n storage-test
```

If the PV specifies `nodeAffinity`, read its label/topology requirements. If the StorageClass uses `WaitForFirstConsumer`, confirm the volume was provisioned in a zone matching the Pod. If a workload must fail over to another zone, the backend must support replication/failover or you need a restore process into a new volume in the target zone.

Do not expect a single-zone block PV to migrate across zones automatically just because a Pod has tolerations or node affinity. Cross-zone DR strategies typically rely on replicated storage, database replication, or snapshot/restore; each carries distinct RPO/RTO characteristics and requires dedicated testing.

## Scenario 5: Inspecting CSI Attach/Detach and Mount Errors

When a Pod moves across nodes, the operation chain may involve controller publish/attach, node stage, node publish/mount, and the reverse sequence on detach. Operation names depend on the CSI driver and backend. If an old operation hangs, the new Pod may remain in `ContainerCreating` or `Pending` even after scheduling.

Inspect objects and events:

```bash
kubectl describe pod storage-check-0 -n storage-test
kubectl describe pvc data-storage-check-0 -n storage-test
kubectl describe pv <pv-name>
kubectl get volumeattachments.storage.k8s.io
kubectl get events -n storage-test --sort-by=.metadata.creationTimestamp
```

Check CSI controller and node plugin logs in the driver's deployment namespace; Pod names and namespaces vary across vendors. Never assume every cluster uses `kube-system` or identical label selectors.

Common messages:

| Symptom | Likely Areas to Inspect |
|---|---|
| `Multi-Attach error` | RWO volume still attached to another node, detach incomplete, or backend state not yet updated. |
| `FailedMount` | Node plugin, filesystem, permissions, CSI secrets/credentials, or backend volume error. |
| `FailedAttachVolume` | Controller attach, quotas/limits, topology, or backend API failure. |
| Pod scheduled but stuck in `ContainerCreating` | Attach/mount, image pull, CNI, or runtime; check events to isolate cause. |
| PVC `Pending` | StorageClass, provisioner, topology, quota, or capacity. |
| PVC `Bound` yet Pod `Pending` | Node affinity/topology, taints, resources, or volume attachment constraints. |

Never manually delete `VolumeAttachment` objects to force attach/detach unless following vendor/driver documentation. That object tracks controller-managed operations; manual deletion can desynchronize Kubernetes state from the backend and raise split-brain risk.

## Application-Layer Data Verification

A file still existing does not guarantee data consistency. Choose verification checks tailored to the application.

### For File/Object Workloads

- Write records with monotonically increasing sequence IDs and checksums.
- After each write, flush per application semantics and confirm completion.
- After relocation, read back all records or a planned sample and verify checksums.
- Check for truncated files, duplicate records, or unintended file overwrites.
- If concurrent writers exist, verify locking and filesystem semantics.

### For Databases

- Use uniquely identified transactions and record committed transactions on the client.
- Inspect WAL/binlog/recovery logs using database tools.
- Run database-provided consistency or integrity checks.
- Verify sequence numbers, row counts, foreign keys, and business invariants.
- Check replica lag and replication health if replicas exist.
- Reconcile committed transactions against records present after recovery.

Never use `tail` on a file as proof of database durability. Databases often need crash recovery and transaction log replay before safely serving traffic. Volume snapshots are also not automatically application-consistent if multiple files or volumes are updated concurrently.

## Testing StatefulSets and PVC Retention

A StatefulSet pairs Pod ordinals with PVCs created from `volumeClaimTemplates`. For instance, `storage-check-0` uses claim `data-storage-check-0`. When recreated at the same ordinal, the Pod reuses that claim.

Inspect state:

```bash
kubectl get statefulset storage-check -n storage-test -o yaml
kubectl get pvc -n storage-test
kubectl get pv
```

Verify `persistentVolumeClaimRetentionPolicy` if configured. With `whenDeleted: Delete` or `whenScaled: Delete`, PVCs may be removed on those actions. If the test objective is solely Pod node relocation, keep safe retention settings on the PVC and StatefulSet; do not delete the StatefulSet or PVC unintentionally.

If using a Deployment instead of a StatefulSet, ensure the controller and rollout strategy do not create two Pods sharing an RWO volume across two nodes. `RollingUpdate` with `maxSurge` can spin up a new Pod before the old one stops, triggering Multi-Attach or mount failures. For single-writer workloads, pick an appropriate strategy and application locking, such as `Recreate` when downtime is acceptable or a suitable stateful controller.

## Testing Snapshot and Restore

Relocation tests verify an existing volume can be reused. They do not prove backups can recover from volume deletion, corruption, or operator mistakes. Run dedicated snapshot/restore tests.

Example `VolumeSnapshot`:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: storage-check-before-fault
  namespace: storage-test
spec:
  volumeSnapshotClassName: <snapshot-class>
  source:
    persistentVolumeClaimName: data-storage-check-0
```

`<snapshot-class>` is a placeholder. The CSI snapshot controller, CRDs, and driver must support snapshots. For databases, quiesce writes or use the database/operator's consistent backup mechanism when application-consistent snapshots are required.

Once the snapshot is Ready, create a new PVC from the snapshot to test restore:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: storage-check-restore
  namespace: storage-test
spec:
  storageClassName: <storage-class>
  dataSource:
    name: storage-check-before-fault
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 2Gi
```

The restored PVC needs a compatible StorageClass, size, and access mode for the snapshot/backend. Read data from the new PVC inside a separate test Pod; never mount a production volume read-write into a second Pod simultaneously. Compare checksums and consistency against the defined restore point.

## Measuring Recovery Timing and Metrics to Collect

Measuring duration per phase pinpoints bottlenecks. Record these milestones:

| Milestone | Timestamp to Record |
|---|---|
| T0 | Fault injection or drain begins. |
| T1 | Node detected `NotReady`/unreachable or eviction begins. |
| T2 | Old Pod terminates or is confirmed no longer a writer. |
| T3 | New Pod is created and scheduled onto a node. |
| T4 | Volume detach/attach completes. |
| T5 | Filesystem mount and container start finish. |
| T6 | Application recovery/consistency check completes. |
| T7 | Readiness passes and workload receives traffic. |

Total RTO can be measured from T0 to T7 per organizational definition. For databases, also record the timestamp of the first successful transaction after recovery. Collect additionally:

- Time for scheduler to find an eligible node.
- CSI provision/attach/detach/mount durations.
- Time until the new node is Ready and CNI/CSI node plugins are healthy.
- Retry counts and volume operation errors.
- Capacity/IOPS/throughput/latency before and after relocation.
- Lost, duplicate, or replayed transaction counts.
- PVC/PV identity and zone before/after.
- Pod restart counts, readiness failures, and application recovery duration.

Compare measurements against the workload's RPO/RTO and SLOs. If storage attach takes 4 minutes while application recovery takes 20 minutes, optimizing CSI alone will not fix most of the recovery time.

## Pass/Fail Matrix by Storage Type

| Storage Type | Relocate Within Same Node Pool/Zone | Relocate to Node in Another Zone | Key Checks |
|---|---|---|---|
| Single-zone network block volume | Usually possible after detach/attach. | Usually cannot attach directly if backend is zone-bound. | Single attachment, fencing, detach timeout, data integrity. |
| Multi-node network file storage | Can remount on another node. | Depends on backend, networking, and zone replication. | RWX semantics, locking, throughput, stale handles, and reconnects. |
| Local PV | Node-bound via node affinity. | Does not migrate like network volumes. | Pod `Pending` on node loss; rebuild/replicate/restore plan. |
| Replicated/distributed storage | Depends on storage system topology and policy. | May be supported if replicas suffice and policy permits. | Quorum, replica health, rebuild time, consistency, and failure domains. |
| CSI snapshot restore | Creates a new volume from snapshot per driver capability. | May restore across zones if snapshot/backend supports it. | Snapshot consistency, restore duration, and restore-point data. |

Expected outcomes must match published backend and driver capabilities. Never enforce a blanket rule that "every PVC must move freely to any node/zone" across all storage classes.

## Diagnosing When a Workload Fails to Restart After Moving Nodes

Start with Pod and PVC status:

```bash
# Which node and phase is the Pod in?
kubectl get pods -n storage-test -o wide

# Scheduling, mount, or container startup reasons
kubectl describe pod storage-check-0 -n storage-test

# Is the claim still Bound?
kubectl get pvc -n storage-test -o wide
kubectl describe pvc data-storage-check-0 -n storage-test

# Which claim is the PV bound to, and does it have node affinity?
kubectl get pv <pv-name> -o yaml

# VolumeAttachments if the driver uses attach/detach
kubectl get volumeattachments.storage.k8s.io

# Recent events
kubectl get events -n storage-test --sort-by=.metadata.creationTimestamp
```

Then inspect layer by layer:

1. **Scheduler:** Does the new node have sufficient CPU/memory, Pod slots, matching taint/toleration, affinity, and topology?
2. **PVC/PV:** Is the claim still `Bound`, is `volumeName` accurate, and does the PV's node affinity allow placement?
3. **CSI controller:** Did attach/detach finish, or does the provider report the volume still attached?
4. **CSI node plugin:** Does the new node have the plugin, driver, mount capabilities, and valid credentials?
5. **Backend:** Is the volume available/attached to the right node, within quotas/capacity, and free of provider errors?
6. **Filesystem:** Does the filesystem need recovery, specific mount options, or matching permissions?
7. **Application:** Did database recovery, file locks, permissions, connections, and readiness succeed?

If the Pod is `Pending` due to topology, revise the storage/scheduling plan per design. On `Multi-Attach`, verify the old node has genuinely stopped writing and backend detach completed before intervening. If the filesystem or database reports corruption, stop writers and follow recovery procedures—never keep writing just to "see if the error clears."

## Storage Relocation Testing Runbook

### Before the Test

1. Identify owner, workload class, RPO/RTO, and pass/fail criteria.
2. Select a representative cluster, namespace, StorageClass, and CSI driver.
3. Confirm source/destination nodes, zones, topology, and access modes.
4. Check reclaim policy, StatefulSet PVC retention, and backups/snapshots.
5. Record PVC, PV, volume handle, node, zone, baseline sequence/checksum, and start timestamp.
6. Ensure only synthetic test data resides on the volume.

### During the Test

1. Write data with sequence/transaction IDs and confirm commit/flush.
2. Inject a single fault matching the chosen scenario: Pod replacement, drain, node shutdown, or CSI restart.
3. Record Node conditions, Pod events, scheduler events, and CSI operations.
4. Verify safe volume detach with no old writer still active.
5. Wait for the new Pod to mount the volume and reach readiness.
6. Verify data, checksums, transaction consistency, and ability to keep writing.
7. Measure phase timings and actual RPO/RTO.

### After the Test

1. Restore nodes/pools and scheduling state per plan.
2. Verify PVCs/PVs and backend volumes sustained no unintended changes.
3. Check that the workload has no lingering error events, stuck mounts, or missing replicas.
4. Archive results, scrubbed logs, and checksum evidence.
5. Clean up test resources according to understood reclaim policies; verify production data is untouched.
6. File action items for any topology, timeout, capacity, fencing, backup, or application recovery defects.

## Common Mistakes

- Restarting a Pod on the same node and concluding storage relocation passed.
- Deleting the PVC during testing when the goal was only Pod replacement or node relocation.
- Mistaking RWO for single-Pod enforcement while overlooking RWOP and backend limits.
- Assuming every volume can move across zones or nodes freely.
- Treating PVC `Bound` as proof the volume attached and mounted cleanly.
- Treating Pod `Running` as proof no data was lost or the database is consistent.
- Using simple file appends to prove database transaction durability.
- Force-detaching a volume while the old node may still be writing, causing split-brain/corruption.
- Manually deleting `VolumeAttachment` objects to bypass Multi-Attach errors.
- Ignoring PVC retention policies or PV reclaim policies.
- Skipping snapshot/restore tests and assuming replication replaces backups.
- Measuring only Pod Ready time without separating scheduler, attach, mount, and application recovery times.

## Key Takeaways

Testing persistent storage across node changes must verify the exact PVC/PV, backend volume, topology, CSI detach/attach, mount, and application-layer data integrity. Same-node Pod replacement only exercises part of the path; node drain and node failure exercise migration paths, while graceful maintenance must remain distinct from abrupt failure.

RWO restricts by node and RWOP restricts by Pod when supported by the driver; volumes may be constrained by zone or node. Never force-detach before safely fencing the old node. Validate sequences/checksums or transaction consistency, measure RPO/RTO, and test snapshot/restore separately to prove recoverability. Every fault injection must run in a test environment with isolated data, understood reclaim policies, and explicit abort criteria.
