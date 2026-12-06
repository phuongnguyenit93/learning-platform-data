# Evaluating Scaling, Updating, and Recovering Data Clusters

A data cluster typically consists of multiple processes with distinct identities, durable storage, and coordination relationships such as leader/follower, primary/replica, or quorum members. When scaling, updating versions, or recovering after an incident, operators must preserve data consistency and availability throughout the change.

Kubernetes provides foundational mechanisms such as StatefulSet, PersistentVolumeClaim (PVC), Service, readiness probes, and rollout workflows. These mechanisms help maintain Pod identity, attach durable data, and control workload lifecycles. However, they do not inherently understand database replication protocols, rebalance shards, or determine when it is safe to remove a member from a data cluster. Scaling and recovery still require coordination between Kubernetes and the management mechanisms of the data system itself.

## Why Do Data Clusters Require Specialized Operations?

For stateless applications, you can create new Pods from the same image and add them to a Service. For databases or distributed storage systems, each replica may hold a portion of data, have a member ID, shard position, replication log, or leader role. Replacing a Pod does not automatically equate to safely replacing a data member.

A seemingly simple change can introduce serious risks:

- Adding a replica without joining it to membership or performing initial data synchronization.
- Deleting a Pod while it still holds the leader role or serves active writes.
- Updating too many members too fast, causing the cluster to lose quorum.
- Starting a new Pod with stale data and causing replication divergence.
- Deleting a PVC during scale-down and losing the ability to recover that ordinal's data.
- Restoring all replicas from snapshots taken at different points in time, creating an inconsistent state.

Therefore, separate three decision layers: Kubernetes manages Pods and volumes; the data management system manages membership, replication, and consistency; operational procedures dictate change order, checkpoints, and rollback conditions.

## StatefulSet Maintains Identity and Storage per Member

StatefulSet suits workloads needing stable Pod identity, ordinal ordering, and dedicated PVCs per replica. With a StatefulSet named `database` having three replicas, Pods are typically named `database-0`, `database-1`, and `database-2`. When a Pod is recreated, StatefulSet reuses that ordinal identity and its corresponding PVC, provided the storage resource is retained.

A StatefulSet usually pairs with a headless Service to provide stable DNS for each Pod. For instance, Pod `database-0` can be discovered via a name like `database-0.database.production.svc.cluster.local`, if the Service and cluster domain are configured accordingly.

With a standard headless Service, unready endpoints may not be published in DNS yet. If members need to discover one another during bootstrapping before readiness passes, you can use a dedicated headless Service for peer discovery with `publishNotReadyAddresses: true`. Separate the peer-discovery Service from the Service receiving client queries so clients do not accidentally send traffic to unready Pods.

```mermaid
flowchart TD
    A[StatefulSet database replicas=3] --> B[database-0]
    A --> C[database-1]
    A --> D[database-2]
    B --> E[PVC data-database-0]
    C --> F[PVC data-database-1]
    D --> G[PVC data-database-2]
    H[Headless Service database] --> B
    H --> C
    H --> D
```

Condensed configuration example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database
  namespace: production
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: database
  ports:
    - name: client
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: production
spec:
  serviceName: database
  replicas: 3
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: database
          image: registry.example.com/data/database:1.4.0
          ports:
            - name: client
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-block
        resources:
          requests:
            storage: 100Gi
```

The Service example enables `publishNotReadyAddresses` to illustrate peer discovery during bootstrap; in production, consider using a separate Service for that purpose. Replace the image, port, data path, and bootstrap workflow according to the actual database. The headless Service provides network discovery; it does not configure replication or elect a leader.

Each PVC created by `volumeClaimTemplates` is bound to its corresponding ordinal. When `database-1` is recreated, it reuses claim `data-database-1` rather than receiving an arbitrary empty volume. This preserves data across Pod lifecycles, though it also means old data will reappear when the Pod starts. The application must be able to inspect and reintegrate that data into the cluster.

## Pod Creation Order and Impact on Bootstrapping

StatefulSet uses `podManagementPolicy: OrderedReady` by default. When scaling up, the controller creates Pods in ordinal order and waits for the previous Pod to become Ready before creating the next. When scaling down, higher-ordinal Pods are usually deleted first.

The `Parallel` policy allows creating or deleting Pods more independently without waiting for Ready order like `OrderedReady`. This policy can be useful when the application has parallel bootstrapping, though you must ensure the database tolerates multiple members starting simultaneously.

Do not choose `Parallel` merely to scale faster. If members must bootstrap sequentially, require a leader first, or must synchronize metadata before subsequent members join, concurrent creation can cause the application to misconfigure itself or start unstably.

Readiness probes must also be designed around workload semantics. A database process may be running yet still synchronizing, not yet joined to the cluster, or ineligible to serve queries. Readiness should reflect serving capability under application policy; checking only that a TCP port is open may be insufficient.

## Evaluating Data Cluster Scaling

Increasing `spec.replicas` on a StatefulSet only creates additional Pods and corresponding PVCs. It does not automatically add members to a replication group, distribute shards, increase the replication factor, or rebalance data. Those steps depend on a database operator, database administration tools, or dedicated procedures of the data management system.

Before scaling up, answer:

1. Is the new member a read replica, write replica, voter, data node, or coordinator?
2. Does the database support adding members online? Does it require bootstrapping from a snapshot or streaming replication?
3. Where is initial data transferred from, how long will it take, and how does the added load affect serving nodes?
4. Does the new member need to join quorum or update membership?
5. Are there sufficient CPU, memory, IOPS, network, PVC capacity, and attachment limits to operate?
6. Should the Service route traffic to the new Pod immediately upon Ready, or are separate verification and role-transition steps needed?

### Example Safe Scale-Up Workflow

Suppose a database cluster has three members and wants to add a fourth member as a read replica. A general procedure may include:

1. Inspect cluster health, replication lag, storage capacity, and the latest backup.
2. Confirm the database supports adding a read replica online and identify the bootstrap source.
3. Increase replica count or instruct the operator to provision a new member via the database API.
4. Wait for the PVC to be provisioned, the Pod scheduled, and the volume mounted.
5. Monitor data copying, log synchronization, and membership state.
6. Add the replica to the read Service or database load balancer only after it reaches synchronized and ready status.
7. Re-measure load, replication lag, and query distribution to confirm scaling delivered the intended benefit.

In some databases, a new replica must be registered in membership before initializing data; in others, bootstrapping happens in the reverse order. The exact sequence must follow the database's documentation and administration tools rather than applying a generic Kubernetes command sequence to every product.

### Scale Down Requires Decommissioning Data Members

Decreasing the replica count causes StatefulSet to delete the highest-ordinal Pod first. Kubernetes does not ask the database whether that member has been removed from membership, shards have been migrated, or data has enough remaining copies.

Before scaling down, you should:

- Identify which ordinal will be removed and its current role.
- Use database tools to transfer leadership if needed, drain queries, or decommission the member.
- Wait for shards/partitions to migrate and replication to finish.
- Verify remaining quorum, replication factor, and data copy count meet policy.
- Only then decrease replicas or instruct the operator to remove the member per supported workflows.

If a Pod is deleted before decommissioning, the database may continuously search for the missing member, keep stale metadata, or lose fault tolerance. In some systems, restarting that ordinal causes the old member to rejoin; in others, the member ID must be purged or data reinitialized. Never delete a PVC merely because the Pod was scaled down.

## PVC Retention and Data Protection During Scaling

StatefulSet manages Pod lifecycles; PVCs have their own lifecycles. Under common default behavior, PVCs created from `volumeClaimTemplates` are retained when the StatefulSet scales down or is deleted. Kubernetes supports `persistentVolumeClaimRetentionPolicy` to control behavior when a StatefulSet is deleted or scaled down on supported versions.

Example declaring PVC retention in both cases:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

`Retain` prevents automatic data deletion when an ordinal stops running. If set to `Delete`, the corresponding PVC can be deleted per that policy; whether the PV and backend are deleted then depends on `persistentVolumeReclaimPolicy` on the PV/StorageClass. Verify the running Kubernetes version and CSI/storage provider behavior before enabling deletion policies.

Retaining PVCs does not mean data is backed up. Volumes can suffer physical failure, accidental deletion, ransomware encryption, or logically corrupted data. Independent backups and tested recovery procedures are still necessary.

## Updating Versions for StatefulSets

StatefulSet supports two main update strategies:

| Strategy | Behavior | When appropriate |
|---|---|---|
| `RollingUpdate` | Controller replaces Pods with the new revision, usually in descending ordinal order, waiting for Ready before continuing. | Workloads compatible with rolling restarts where members can be safely updated one by one. |
| `OnDelete` | Controller updates the Pod template without automatically replacing existing Pods; Pods are recreated after manual deletion or another workflow. | When exact timing and restart order of each member must be controlled explicitly. |

Example rolling update configuration with a partition:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
  minReadySeconds: 15
```

With a three-replica StatefulSet (ordinals 0 to 2), `partition: 2` allows updating only Pod `database-2`. Lower ordinals remain on the previous revision until the partition is lowered. This lets you test a new version on one member before rolling out more broadly.

A canary workflow can lower the partition from 2 to 1, monitor `database-2` and `database-1`, and then lower to 0 to update all members. However, this sequence is safe only if the database allows updating members in that order while preserving quorum, serviceability, and protocol compatibility.

### Why Update One Member at a Time?

Suppose a consensus cluster has three voters and requires a majority of two members to maintain quorum. If two voters stop simultaneously during an update, the cluster can lose quorum and reject writes. With leader/follower replication, updating the leader can trigger failover; updating a follower can reduce available copies.

A safe update procedure usually follows these steps:

1. Check the current version, compatibility matrix, and database upgrade guide.
2. Take an appropriate backup or snapshot; confirm restore capability.
3. Verify quorum, leader, replication lag, and health of every member.
4. Test the update in staging or on a single canary replica.
5. Update members one by one in the database-recommended order; wait for the member to return, synchronize, and become Ready before proceeding.
6. Verify read/write queries, replication, and membership after each step.
7. Conclude only when all members run the target version and the cluster is healthy.

Do not rely solely on Pod `Ready` status to conclude a database update succeeded. A Pod may be HTTP/TCP Ready yet still behind on replication or absent from quorum. Combine readiness with cluster state reported by the database.

### Partition, OnDelete, and Rollback

`partition` limits which ordinals are updated in `RollingUpdate`. It helps with canaries, but does not create automatic rollbacks for data or schemas. If the new version performed an incompatible migration, reverting the image to the old version may leave the database unable to read the newer data.

With `OnDelete`, operators control each Pod deletion explicitly. After editing the template, delete a specific Pod so StatefulSet recreates it under the new revision. This fits cases where an operator or runbook must execute leader switchover/decommissioning before restarting. Track each Pod's revision so no member is overlooked.

StatefulSet does not automatically roll back failed rollouts to a previously working version. If a new Pod fails to reach Ready, the rolling update can stall in an error state. Fix the template or perform a controlled rollback while assessing whether the database has already altered data formats or schemas.

## Database Operators and Limits of Generic Kubernetes Controllers

StatefulSet understands only Pods, PVCs, ordinals, and Kubernetes state. A database operator adds domain knowledge about membership, replication, failover, backups, and upgrades for a specific product.

A good operator typically provides a declarative API for data cluster state and performs domain tasks such as:

- Initializing new members and joining them to the replication group.
- Switching leadership or draining nodes before replacement.
- Performing sequential upgrades across supported versions.
- Detecting replication lag or quorum loss.
- Taking backups, restoring, and rejoining clusters.
- Updating Services/Endpoints or readiness status based on real membership.

An operator does not eliminate operator responsibility. Verify the operator version, supported APIs, upgrade limits, credential storage, backup workflows, and recovery preconditions. Avoid manually editing Pods/PVCs managed by an operator unless such edits are supported in its documentation.

## Recovering Data Clusters: Distinguishing Restart, Replica Rebuild, and Restore

Not every incident requires restoring a backup. Before acting, determine which data is affected and choose the right recovery action.

| Scenario | Typical Action | What to Verify |
|---|---|---|
| One Pod fails while PVC is intact | Recreate Pod with the same ordinal and PVC. | Data on the volume is consistent and the member can rejoin. |
| One node fails while volume can reattach | Reschedule Pod to another node and reattach/remount volume. | Old node is fenced or no longer writing; topology and CSI allow attachment. |
| One replica has corrupted data | Rebuild replica from the leader or a healthy copy per database mechanism. | Valid data source remains and replication group is healthy enough. |
| Lost quorum or multiple members damaged | Follow database cluster recovery runbook. | Identify the member with newest data, avoid split-brain, preserve necessary copies. |
| Accidental deletion or logical corruption | Restore backup and/or point-in-time recovery. | RPO/RTO, backup chain, transaction logs, and consistency. |
| Entire storage zone/cluster lost | Rebuild infrastructure, volumes, and database per DR plan. | Independent backups, credentials, DNS, networking, and service restoration order. |

Restarting a Pod merely restarts the process; it does not repair corrupted data. Rebuilding a replica recreates a copy from a healthy data source. Restoring brings data back from a backup or snapshot to a chosen point in time. These three actions have distinct objectives and risks.

## RPO, RTO, and Choosing a Recovery Source

Two objectives must be defined before designing backup/restore:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as time from the recovery point to the incident.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service to required operational levels.

For example, an RPO of 5 minutes means the organization accepts losing at most roughly 5 minutes of data by the agreed measurement method. An RTO of 30 minutes means service must be restored within 30 minutes. These are design and testing targets, not automatic guarantees provided by Kubernetes.

Common backup types:

- **Logical backup:** exports data at the database/schema/table level; flexible for partial restores, though potentially slow for large datasets.
- **Physical backup:** copies database data files or physical backup formats; often suited for large volumes and requires version compatibility.
- **Volume snapshot:** captures block/file volume state via CSI or storage provider; fast, though application consistency and snapshot timing must be evaluated.
- **Continuous archive/PITR:** stores WAL, binlog, or transaction logs to restore to a specific timestamp after a full/base backup.

Volume snapshots may only be crash-consistent if the database is actively writing. To achieve application consistency, quiesce/freeze mechanisms or native database backup integration are required. If a database spans multiple volumes for data, logs, and metadata, ensure snapshot groups or backup workflows preserve point-in-time alignment across them.

Replication does not replace backups. Logic bugs, dropped tables, ransomware encryption, or corruption can replicate to every replica. Backups must be stored separately with retention, access controls, and restore testing.

## Controlled Backup and Restore Workflow

A production data recovery workflow should have clear steps:

1. Determine incident scope: single Pod, volume, node, zone, or entire cluster.
2. Stop or restrict writes if necessary to prevent data from changing during recovery.
3. Identify the authoritative data source and desired recovery point.
4. Verify required backups, snapshots, and transaction logs; check checksums or metadata.
5. Restore into a separate PVC/volume or isolated environment before replacing production data.
6. Run database checks: consistency checks, schemas, record counts, replication, and application checks.
7. If rebuilding the cluster, restore the seed/primary member per the runbook, then add replicas from the verified source.
8. Shift traffic back to the new cluster after readiness criteria and data verification pass.
9. Monitor replication lag, application errors, and post-restore performance; record actual timings to evaluate RPO/RTO.

Do not boot all replicas from the same snapshot expecting them to discover one another automatically if the database requires distinct member IDs, epochs, or bootstrap steps. Use the data management system's proper mechanism to initialize a new cluster or rejoin an existing one.

## Restoring Volumes and Handling PVCs

When restoring in Kubernetes, a common pattern is creating a new PVC from a VolumeSnapshot or creating a PVC and loading data from a backup. Restoring into a new PVC preserves the old volume for investigation and fallback if needed.

Example PVC created from a VolumeSnapshot:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-restore
  namespace: recovery
spec:
  storageClassName: fast-block
  dataSource:
    name: database-snapshot
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Gi
```

This example requires the VolumeSnapshot to already exist in namespace `recovery`, CSI snapshot support to be installed, and the StorageClass to support restoration. PVC capacity must match the snapshot and backend. A volume snapshot is not necessarily an application-consistent backup; verify how the snapshot was taken and whether the database can recover cleanly from that state.

If restoring from native backups, create an empty PVC, mount it to a dedicated recovery Pod, download backups and transaction logs from the backup repository, and run the database restore tool. Attach the restored volume to the StatefulSet only after verifying data ownership, member ID configuration, and data paths.

## Quorum, Fencing, and Split-Brain Risk

For clusters using consensus or quorum, understand the voting member count and minimum majority required to keep operating. For example, a three-voter cluster typically requires two voters to retain quorum. Losing one member can keep running; losing two members can break quorum.

Not all database systems use the same quorum model. Some use primary/standby, some use asynchronous replication, and some shard independently. Apply the exact quorum and failover definitions of the specific product.

When an old node loses connectivity while still able to access storage or clients, starting a new member on another node risks concurrent writers. **Fencing** prevents the old node from continuing to access write resources before transferring ownership to the new node. Fencing can use power fencing, storage reservations, leases, or platform-specific mechanisms. Never assume deleting a Pod object guarantees the old process has stopped.

Before force-detaching a volume or promoting a replica, confirm the old writer has been stopped/fenced and the database has safeguards against split-brain. Protecting data integrity matters more than recovering a Pod quickly.

## Monitoring Health and Recoverability

Do not monitor only CPU, memory, and Pod status. Data clusters need specialized metrics:

| Signal | Meaning | When Action Is Needed |
|---|---|---|
| Quorum/member health | Healthy member count and write capability. | Healthy voter count approaches quorum threshold. |
| Replication lag | Delay between source and replica. | Lag exceeds RPO threshold or replica cannot keep up. |
| Leader changes/failover | Frequency of leader switches or re-elections. | Frequent changes disrupting queries. |
| PVC/PV capacity | Remaining space and data growth rate. | Near full or insufficient for restore/rebuild. |
| IOPS/latency/throughput | Backend I/O responsiveness. | Latency spikes or throttling impact commits. |
| Backup age/status | Age and outcome of latest backup. | Failed, overdue, or missing logs for PITR. |
| Restore drill duration | Actual recovery duration. | Exceeds RTO or restored data fails checks. |
| Volume attach/mount events | Storage errors during rescheduling. | Multi-Attach, FailedMount, or prolonged attach. |

Backups are trustworthy only when restores are tested. Conduct regular restore drills in an isolated environment, verify restored data, and record step durations. Also verify credentials, CAs, images, network configurations, and DNS, because missing dependencies can prevent a database from starting even when the volume is restored.

## Commands for Inspecting StatefulSets and Storage

These commands help inspect Kubernetes state before and after scaling, updates, or recovery:

```bash
# View StatefulSet and rollout status
kubectl get statefulset database -n production
kubectl rollout status statefulset/database -n production

# View Pods by ordinal and running node
kubectl get pods -n production -l app=database -o wide

# View revisions and StatefulSet configuration
kubectl describe statefulset database -n production

# View PVCs by ordinal and volume status
kubectl get pvc -n production
kubectl get pv

# View events related to scheduling, attach, and mount
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# View claim/volume status and error conditions
kubectl describe pvc data-database-0 -n production
kubectl describe pod database-0 -n production
```

Scale a StatefulSet with:

```bash
kubectl scale statefulset/database \
  --namespace production \
  --replicas=4
```

This command changes the desired Pod count. Before running it in production, complete verification steps and the database's data-member addition workflow. Similarly, reduce replicas only after the member has been safely decommissioned.

Track which Pod is running which revision:

```bash
kubectl get pods -n production \
  -l app=database \
  -L controller-revision-hash
```

For application errors, inspect logs and metrics from the database or operator. `kubectl logs` helps view container process output, while replication/quorum state usually needs to be queried using the database's own administration tools.

## Pre-Change Checklist for Data Clusters

Before every scale, update, or restore operation, verify these conditions:

- The latest backup succeeded and restore capability has been verified.
- Current quorum and membership are healthy; no member is disconnected for unexplained reasons.
- Replication lag is within acceptable thresholds.
- Sufficient capacity, IOPS, network bandwidth, and attachment limits exist for the planned change.
- StorageClass, CSI driver, topology, and PVC retention are appropriate.
- The new version is compatible with the current version and data format.
- An update sequence, leader switchover, drain, or decommission path supported by the database is defined.
- Readiness accurately reflects serving capability and cluster participation state.
- Stop conditions, rollback criteria, and responsible owners are defined if quorum or consistency degrades.
- After the change, queries, data, replication, and recoverability have been verified.

## Summary Notes

StatefulSet maintains ordinal identity and dedicated PVCs per Pod, but does not automatically manage database membership, replication, or shards. Scaling up requires bootstrapping and adding members per data protocol; scaling down requires decommissioning before deleting Pods. RollingUpdate, partition, and OnDelete help control Pod replacement order, though safety still depends on quorum, version compatibility, and data state.

Recovery requires distinguishing Pod restarts, replica rebuilds, and backup restores. Identify the authoritative data source, protect against old writers with fencing when needed, meet RPO/RTO, and practice restore drills regularly. Kubernetes provides workload and storage orchestration mechanisms; the database or operator provides the domain steps to keep the data cluster consistent.
