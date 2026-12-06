# Distinguishing Workload Deletion from Data Deletion and Retention Policies

In the `DEVOPS_ORCHESTRATION_FUNDAMENTALS` module, operators need to understand that workload lifecycle and storage data lifecycle are related yet distinct concerns. Deleting a Deployment generally terminates the Pods it manages; that operation does not by default delete an independent PersistentVolumeClaim (PVC) used by those Pods. Conversely, deleting a PVC can release the PersistentVolume (PV) and even instruct the external storage system to delete the underlying volume, depending on `reclaimPolicy`.

To avoid unintended data loss, trace the full chain from containers and Pods to PVCs, PVs, StorageClasses, CSI provisioners, and storage devices. Also distinguish between StatefulSet PVC retention policies, PV reclaim policies, snapshot retention policies, and backups. Each policy governs a different object and lifecycle stage.

## 1. Workloads and Data Have Different Lifecycles

A workload describes how an application runs: image, replica count, configuration, resources, and Pod template. Data can reside in multiple places with different retention lifetimes:

- **Container writable layer:** data written to a container's own filesystem. It is tied to the container lifecycle and is not the place for business data that must persist long term.
- **`emptyDir`:** a temporary volume created when a Pod is assigned to a node. Containers in the Pod can mount this volume together; data persists across container restarts while the Pod remains, but is lost when the Pod is deleted from the node.
- **`hostPath`:** a path on the node's filesystem. Data is tied to a specific node and does not automatically move with the Pod if the Pod is scheduled onto another node.
- **PVC/PV:** how Kubernetes requests and represents persistent storage. A PVC has a lifecycle independent of Pods and can continue existing after the workload is deleted.
- **Snapshots/backups:** point-in-time copies or recovery copies managed under separate policies; they do not automatically exist simply because a PV still exists.

For example, an `orders-api` Deployment has three Pods mounting the `orders-data` PVC. When the Deployment is deleted, the Pods terminate and the volume is unmounted/detached from nodes via CSI workflows. The PVC remains unless another mechanism deletes it. If an operator later deletes the PVC, the PV and underlying storage device may be retained or deleted according to the reclaim policy.

```mermaid
flowchart TD
    W[Deployment or StatefulSet] --> P[Pod]
    P --> C[Container]
    C --> L[Container writable layer]
    P --> E[emptyDir / ephemeral volume]
    P --> Q[PersistentVolumeClaim]
    Q --> V[PersistentVolume]
    V --> B[Storage backend]
    V --> R{reclaimPolicy}
    R -->|Retain| K[Keep PV/backend for manual handling]
    R -->|Delete| D[Delete PV and backend per provisioner]
```

The diagram shows that deleting the workload at the top does not automatically traverse the entire chain down to the backend. The decision to delete persistent data typically occurs when the PVC is deleted and the PV enters its reclaim phase.

## 2. Containers, Pods, and Ephemeral Volumes

A container's writable filesystem belongs to that container instance. If the container is replaced, data living only in the writable layer should not be treated as persistent. When temporary files need to be shared between containers in the same Pod, `emptyDir` can be used:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-job
spec:
  containers:
    - name: generator
      image: ghcr.io/example/report-generator:1.0.0
      volumeMounts:
        - name: scratch
          mountPath: /work
    - name: uploader
      image: ghcr.io/example/uploader:1.0.0
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir: {}
```

Both containers see the same contents at `/work`. If the `generator` container restarts while the Pod still exists, `emptyDir` persists. When the Pod is deleted and recreated, the new Pod receives a fresh `emptyDir`; the old data is not restored. If the Pod is lost along with its node, temporary data can also be lost.

`hostPath` depends even more heavily on the node. A Pod recreated on another node may see a different directory or no directory at all. Do not use `emptyDir` or `hostPath` as the sole storage location for databases, orders, or data needing recovery after a node failure.

## 3. PVCs and PVs Separate Requests from Storage Resources

A PersistentVolumeClaim is a storage request consumed by a namespace. A PersistentVolume is a cluster-managed storage resource that can represent a volume pre-created by an administrator or dynamically provisioned by a provisioner.

- **PVC:** describes capacity, access modes, StorageClass, and sometimes other attributes required by the workload.
- **PV:** describes the actual storage resource to which a PVC is bound, including capacity, access modes, driver/volume source, and reclaim policy.
- **StorageClass:** describes dynamic provisioning, provisioner, backend parameters, default reclaim policy for PVs provisioned via the class, and binding mode.
- **CSI driver:** connects Kubernetes to the storage system, performing operations such as provision, attach, mount, unmount, detach, and snapshot when supported by the driver.

PVCs and PVs have a binding relationship. Once a PVC is bound to a PV, a Pod references the PVC to mount the volume. The Pod does not need to know backend details such as SAN, cloud disk, NAS, or distributed storage system.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: shop
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: durable-retain
  resources:
    requests:
      storage: 20Gi
```

The PVC above requests 20 GiB and uses StorageClass `durable-retain`. By itself, it does not dictate whether data will be deleted or kept when the claim is deleted; the reclaim policy on the provisioned PV is the decisive factor at that stage.

## 4. Does Deleting a Deployment Delete the PVC?

In normal cases, a PVC is created independently and referenced by Pods via `persistentVolumeClaim`. A Deployment manages a ReplicaSet and its Pods; it does not by default own that PVC. Therefore, deleting a Deployment usually deletes the workload's Pods while leaving the PVC behind.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/orders-api:1.0.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/orders
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: orders-data
```

When running `kubectl delete deployment orders-api -n shop`, the Deployment and its managed Pods are deleted according to the propagation policy. The `orders-data` PVC still exists because it is merely referenced by the Pods, not a default child resource of the Deployment. If you recreate the Deployment using the same claim, the new Pods can remount that PVC provided the volume and nodes meet requirements.

Exceptions arise when other tools or controllers establish ownership relationships. Helm charts, operators, or deployment scripts may proactively delete PVCs when uninstalling a release; finalizers or owner references can also alter behavior. Always verify actual manifests and resource management workflows before assuming a claim will be retained.

## 5. StatefulSet and PVCs Created from volumeClaimTemplates

StatefulSets typically use `volumeClaimTemplates` to provision a dedicated PVC for each Pod ordinal. For example, three replicas can create claims such as `data-db-0`, `data-db-1`, and `data-db-2`. Each Pod has its own identity and volume.

By default, PVCs created from `volumeClaimTemplates` are retained when a StatefulSet scales down or is deleted. Kubernetes allows configuring `persistentVolumeClaimRetentionPolicy` to choose behavior when the StatefulSet is deleted (`whenDeleted`) or scaled down (`whenScaled`), with values `Retain` or `Delete` on versions supporting this field.

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: shop
spec:
  serviceName: database-peers
  replicas: 3
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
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
          image: ghcr.io/example/database:16
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: durable-retain
        resources:
          requests:
            storage: 50Gi
```

In the example, each Pod gets its own claim and a policy retaining PVCs when the StatefulSet is deleted or scaled down. Changing either field to `Delete` causes the corresponding PVCs to be deleted upon that lifecycle event; afterward, the PV's reclaim policy governs what happens to the PV/backend. These two policy layers must be read together.

Before using `persistentVolumeClaimRetentionPolicy`, confirm that your cluster's Kubernetes version and API schema support the field. If unsupported, the manifest may be rejected or the setting may not behave as expected.

## 6. `reclaimPolicy`: What Happens After a PVC Is Deleted?

When a PVC is deleted and is no longer protected due to active Pod usage, the PV bound to that claim enters the released phase. `persistentVolumeReclaimPolicy` on the PV determines how the storage resource is handled:

| Reclaim Policy | General Behavior | When Suitable |
|---|---|---|
| `Retain` | Keeps the PV and backend data for manual administrator handling; the PV usually transitions to `Released` state | Critical data requiring inspection or controlled reuse |
| `Delete` | Deletes the PV and instructs the provisioner/CSI driver to delete the external storage resource if supported | Volumes that can be destroyed alongside their claims under a defined lifecycle |
| `Recycle` | Legacy simple reuse mechanism; deprecated and no longer recommended | Avoid in new designs |

For dynamically provisioned PVs, the reclaim policy is usually copied from the StorageClass at PV creation time. If a StorageClass omits `reclaimPolicy`, the StorageClass default is `Delete`. Manually created PVs can have a different policy; inspect the PV directly rather than inferring only from the PVC.

Example StorageClass requesting volume retention when PVCs are deleted:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: durable-retain
provisioner: csi.example.com
reclaimPolicy: Retain
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

`csi.example.com` is an illustrative name; replace it with your cluster's actual provisioner. `WaitForFirstConsumer` delays binding/provisioning until a Pod consumes the claim, helping select a volume matching the Pod's topology. This field does not govern keeping or deleting data; `reclaimPolicy` handles that part.

## 7. Distinguishing Retain and Delete at the Backend Layer

With `Retain`, when a claim is deleted, Kubernetes does not automatically delete backend data. The PV typically stays in `Released` state and retains information about the previous claim. An administrator must inspect the data, decide whether to recover or reuse it, and perform appropriate cleanup and reprovisioning procedures. Do not simply create a new PVC and expect it to automatically bind to the old PV while the claim reference and PV state remain unresolved.

With `Delete`, after the PVC is deleted, the controller/provisioner deletes the PV and instructs the CSI driver to delete the underlying volume if supported by the backend. Once successful, data on the volume may no longer be recoverable by creating a new PVC. Final outcomes depend on the driver and storage system; inspect events and backend status if deletion fails.

Reclaim policy does not replace backups. `Retain` preserves a volume after its claim is gone, but does not protect against hardware failure, user error, ransomware, or manual backend deletion. `Delete` may be desirable for ephemeral data, but backups are mandatory if data must be recoverable.

## 8. Deleting a Namespace and Cascading Effects

PVCs are namespaced resources. When deleting a namespace, PVCs inside that namespace are also deleted as part of namespaced resource deletion. PVs are cluster-scoped resources, so they are not deleted merely because a namespace disappears; however, when the PVCs are deleted, the PV reclaim policy can trigger PV/backend deletion.

Consequently, deleting a namespace can result in storage data loss if PVCs in that namespace are bound to PVs with a `Delete` reclaim policy. With `Retain`, backend data may remain, requiring an administrator to handle the released PVs. Deleting a production namespace should be treated as a data-impacting operation and verified beforehand.

Protection finalizers on PVCs/PVs can keep objects in `Terminating` state until Kubernetes or CSI completes detaching volumes and cleaning up resources. Do not manually remove finalizers just to make an object disappear from the API; doing so can skip detach or cleanup steps the driver needs to perform.

## 9. Deleting a PVC While a Pod Is Still Using It

Kubernetes includes PVC protection and PV protection mechanisms. A PVC actively used by a Pod typically carries the `kubernetes.io/pvc-protection` finalizer, preventing claim deletion from completing until no Pod uses it. A bound PV may also be protected by `kubernetes.io/pv-protection`.

This means a PVC deletion request can be accepted while the object remains in `Terminating` state as long as a Pod still references it. Once the workload stops and the Pod is deleted, protection can conclude; the PV reclaim policy is then processed. This is why you should check `kubectl describe pvc`, `kubectl describe pv`, and Events instead of assuming a delete command completes immediately.

## 10. Snapshots Are Not Backups

A snapshot is a point-in-time capture of a volume's data, usually created via CSI snapshot support and the `VolumeSnapshot`, `VolumeSnapshotContent`, and `VolumeSnapshotClass` APIs. Snapshots are useful for creating recovery points or cloning volumes, but they are not automatically an independent backup.

- Snapshots may depend on the same storage system or the same failure domain as the source volume.
- A point-in-time snapshot may only be crash-consistent, without guaranteeing the application flushed transactions or coordinated write quiescing.
- A snapshot of a single volume does not guarantee consistency across multiple related volumes.
- Backups require storing copies in an independent location, verifying integrity, and running restore drills.

For databases, coordinate snapshots with database backup mechanisms, checkpoints, quiescing, or appropriate hooks to achieve application consistency. For multi-volume workloads, determine how to snapshot synchronously or accept a window of data inconsistency.

`VolumeSnapshotClass` has its own `deletionPolicy`, usually `Delete` or `Retain`, which determines whether `VolumeSnapshotContent` and the backend snapshot are retained when `VolumeSnapshot` is deleted. Snapshot policy is separate from PV reclaim policy; do not assume snapshots will be retained simply because the PV uses `Retain`.

Illustrative example of a snapshot class:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotClass
metadata:
  name: snapshot-retain
driver: csi.example.com
deletionPolicy: Retain
```

The driver and snapshot APIs must be installed and supported on the cluster. `Retain` here applies to snapshot content/backend per CSI snapshot rules and does not change the reclaim policy of the source PV.

## 11. Safe Deletion Order for Stateful Workloads

When removing an application while preserving its data, follow this order:

1. Identify which PVCs the workload references; list both manually created PVCs and PVCs from `volumeClaimTemplates`.
2. Check whether data requires a backup or snapshot before stopping the application.
3. Pause writes or place the application in maintenance/drain mode if data consistency is needed.
4. Wait for transactions to complete, flush data, and stop the workload via graceful shutdown.
5. Delete the Deployment/StatefulSet or scale the workload down to 0 as planned.
6. Confirm Pods have terminated and volumes have detached from nodes.
7. Retain the PVCs if the workload will be reused or restored later.
8. Delete PVCs only after confirming data is disposable or a verified backup/restore plan exists.
9. Check the PV's reclaim policy before deleting a claim; confirm whether the backend will be retained or deleted.
10. Verify the state of PVs, snapshots, backups, and storage resources afterward.

If the goal is merely deploying a new version, you do not need to delete PVCs. If the goal is completely tearing down an environment and deleting data, confirm the `Delete` policy or execute a controlled backend deletion workflow. These two objectives should remain separate operational procedures.

## 12. Example Pre-Deletion Workload Checks

The following read-only commands help identify related claims and PVs:

```bash
# View workloads and Pods
kubectl get deployment,statefulset,pods -n shop

# View PVCs in the namespace
kubectl get pvc -n shop -o wide

# View StorageClasses and configured reclaim policies
kubectl get storageclass
kubectl get storageclass durable-retain -o yaml

# View PVs and claimRefs
kubectl get pv -o wide
kubectl describe pv <pv-name>

# View PVC, finalizers, and events
kubectl describe pvc orders-data -n shop

# View which Pods reference the claim
kubectl get pods -n shop -o yaml
```

To trace relationships faster, check `spec.volumes[].persistentVolumeClaim.claimName` on Pods and cross-reference with `spec.volumeName` on PVCs. The PV shows `persistentVolumeReclaimPolicy`, `claimRef`, and the CSI volume handle or volume source details depending on the driver.

Do not run PVC delete commands based solely on claim names or by assuming the current StorageClass's reclaim policy. A PV may have been created from an older StorageClass with a different reclaim policy; the bound PV itself reflects the actual policy applied to that volume.

## 13. Restoring and Reusing Retained Data

For a `Retain` PV, after the PVC is deleted, the PV usually stays in `Released` state and still references the old claim. To reuse it, an administrator must determine which workload owns the volume, inspect the data, decide whether to keep or clean it, and then execute a reclaim procedure suited to the backend type. Some cases require creating a new PV pointing to the existing volume; some drivers provide dedicated import or static provisioning workflows.

Do not clear `claimRef` or edit volume handles without confirming volume identity and data ownership. If two claims bind or two Pods write concurrently to a filesystem without multi-writer support, data corruption can occur. PVC access modes do not provide application locks or database synchronization mechanisms.

With backups/snapshots, recovery typically creates a new volume from a snapshot or restores a backup to a target backend, then creates a PV/PVC or uses a restore workflow supported by the CSI/backup tool. Verify capacity, topology, access modes, encryption keys, permissions, and application consistency before returning the workload to service.

## 14. Practical Scenario: Deleting an Application While Keeping the Database

A test environment has an `orders-api` Deployment and an `orders-db` StatefulSet. The API uses PVC `orders-cache-data` to store regenerable temporary files; the database has dedicated PVCs per Pod. The team wants to delete the API while preserving database data for later redeployment.

First, the team stops or deletes the API Deployment. The API Pods terminate, while PVC `orders-cache-data` remains if created independently and not managed by another controller. The team decides to delete the cache claim because its data is regenerable; beforehand, they verify the PV has reclaim policy `Delete` so they know the backend will be removed.

The database StatefulSet is scaled down to 0 or deleted as planned. With PVC retention policy `Retain`, PVCs from `volumeClaimTemplates` remain. The team confirms volumes have detached and keeps the PVCs/PVs. When redeploying the StatefulSet with the same identity and claims, the database can remount the existing data if the backend, claims, and configuration are compatible.

If the team deletes the `shop` namespace, PVCs in the namespace are also deleted. In that case, `Retain` PVs may transition to `Released`, whereas `Delete` PVs can trigger backend deletion. Therefore, if the goal is keeping the database for reuse, keep the PVCs or run an export/backup/restore workflow before deleting the namespace.

## 15. Key Takeaways

- Deleting a Deployment usually deletes Pods without automatically deleting independent PVCs referenced by those Pods.
- `emptyDir` is tied to the Pod; data survives container restarts but is lost when the Pod is deleted from the node.
- A PVC is a namespaced storage request; a PV represents a cluster-scoped storage resource; a StorageClass describes provisioning.
- StatefulSets can create dedicated PVCs via `volumeClaimTemplates`; retention policies govern whether claims are kept or deleted when the StatefulSet is deleted/scaled on supported versions.
- Deleting a PVC triggers the PV reclaim phase; `Retain` preserves resources for manual handling, while `Delete` instructs the provisioner to delete the PV/backend as supported by the driver.
- Deleting a namespace deletes namespaced PVCs; PV reclaim policies may cause backends to be deleted or retained.
- PVC/PV protection finalizers can hold objects in `Terminating` while Pods are still using them or the driver is cleaning up.
- Snapshots have their own retention policies and do not replace independent backups or restore testing.
- Before deleting a PVC, check the PV, reclaim policy, data contents, snapshots/backups, and recovery procedures.

By clearly separating workload deletion from claim deletion and volume reclamation, operators can tear down applications, change versions, or clean up environments while maintaining control over what data is preserved, what data is deleted, and how to recover when needed.
