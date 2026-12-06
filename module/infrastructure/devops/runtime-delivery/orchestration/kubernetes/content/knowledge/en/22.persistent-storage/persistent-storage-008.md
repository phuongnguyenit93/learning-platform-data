# Expanding PVCs with Required Driver and Filesystem Support

## 1. Why isn't expanding PVC capacity as simple as changing one number?

An order-processing application writes data to `/var/lib/app` backed by a 10 GiB PersistentVolumeClaim (PVC). After a few months, only a few hundred MiB remain free on the filesystem. An operator decides to expand it to 20 GiB and updates:

```yaml
resources:
  requests:
    storage: 20Gi
```

Kubernetes accepts the change, yet the application may still report `No space left on device`, the PVC may keep waiting to expand, or the storage backend may reject the operation. That is because **PVC expansion is a coordinated sequence across the Kubernetes API, StorageClass, volume provisioner/CSI driver, node, and filesystem**, not merely a metadata edit.

To expand safely, you must answer all of these together:

1. **Does the StorageClass allow expansion?** `allowVolumeExpansion` must be enabled and the volume type must be eligible.
2. **Can the driver/backend execute expansion?** The CSI driver/provisioner and underlying storage service must support growing the volume, have sufficient capacity/quota, and meet topology requirements.
3. **Can the filesystem expand?** For `Filesystem`-mode PVCs, after backend capacity increases, kubelet/driver and the OS must make the filesystem inside the Pod recognize the new size.
4. **Can the application use the new capacity?** Verify from inside the actual container using `df`, PVC status, and safe read/write checks.
5. **How would you undo it?** Kubernetes does not support shrinking PVCs in the normal way; prepare backups, verify costs, and plan a volume replacement strategy if expanded mistakenly.

This lesson belongs to the **Persistent Storage** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It connects Pod/Deployment/StatefulSet orchestration with PVs, PVCs, CSI, scheduling, `ResourceQuota`, RBAC, observability, and troubleshooting under **desired state** and **safe operations** principles.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **PVC requested size**, **PVC status capacity**, **PV capacity**, **block device size**, and **actual filesystem capacity inside a Pod**.
- Verify `StorageClass.allowVolumeExpansion`, CSI controller/node expansion, filesystem mode, and PVC state before acting.
- Understand when **online filesystem expansion** is supported versus when unmounting/remounting or Pod recreation may be required per driver docs.
- Write manifests and commands that **only increase** a Bound PVC without inadvertently modifying StorageClasses, PVs, or data.
- Diagnose admission errors, quotas, backend capacity limits, CSI resizer errors, `FileSystemResizePending`, and discrepancies between `df` and PVC status.
- Practice expanding a PVC **1Gi → 2Gi** in a lab namespace with a verified supporting StorageClass, then clean up resources per reclaim policy.

## 2. PV/PVC architecture and the two expansion phases

A PVC is a workload's storage request. The PV describes the allocated/bound storage resource for that claim; the StorageClass specifies the provisioner and provisioning policies. When expanding a PVC, there are two logical phases that **do not necessarily complete at the same instant**:

**Phase A — volume/backing storage expansion:** Kubernetes and the CSI controller/provisioner work with the storage backend to increase the provisioned volume's size.

**Phase B — filesystem expansion inside the volume:** if the PVC uses `volumeMode: Filesystem`, the node/kubelet/CSI node plugin and filesystem must recognize the new size so applications can use the added space.

```mermaid
flowchart TD
    A["Bound PVC: request 10Gi"] --> B["Operator increases spec.requests.storage to 20Gi"]
    B --> C{"StorageClass allows expansion and quota/API valid?"}
    C -->|No| X["Change rejected or cannot proceed"]
    C -->|Yes| D["CSI external-resizer / volume controller"]
    D --> E{"Driver and storage backend grew volume?"}
    E -->|No| F["PVC resize pending/failed; inspect Events and CSI logs"]
    E -->|Yes| G{"volumeMode?"}
    G -->|Block| H["Raw block device has new size; app/partitions handle per design"]
    G -->|Filesystem| I["Kubelet/CSI node expansion + filesystem resize"]
    I --> J{"Filesystem resize complete?"}
    J -->|Not yet| K["Waiting on node resize/remount or filesystem error"]
    J -->|Yes| L["Pod sees new capacity via df -h"]
```

This diagram illustrates the **common CSI flow** without claiming every driver implements every detail identically. Some volume types, file shares, or backends do not require a block-style filesystem resize step; actual steps and intermediate states depend on Kubernetes, the CSI driver, and the volume type.

### 2.1. Distinguishing four frequently confused numbers

| Observation point | Example pre-expansion | What does it actually report? |
| --- | --- | --- |
| `PVC.spec.resources.requests.storage` | `10Gi` | **Desired size requested** via API |
| `PVC.status.capacity.storage` | `10Gi` | **Capacity reported by PVC** after storage controller/node processing |
| `PV.spec.capacity.storage` | `10Gi` | Capacity recorded by Kubernetes for the bound PV |
| `df -h /data` inside Pod | Filesystem around `10G` | **Usable filesystem capacity** at the mount path; displayed size/overhead can differ |

After updating `spec.requests.storage` to `20Gi`, **never conclude expansion is finished** solely because the API saved `20Gi`. Depending on stage, PVC/PV status and `df` output may not have converged yet. Sizes may also be rounded or affected by filesystem overhead and backend unit conversion.

### 2.2. More on `Gi`, `G`, and filesystem overhead

`1Gi` is a **gibibyte** (2³⁰ bytes); `1G` in decimal notation is a gigabyte (10⁹ bytes). `kubectl`, CSI backends, cloud consoles, and `df` may display units differently. Filesystems also reserve space for metadata, journals, or reserved blocks, so `df` may report slightly less than the exact requested GiB even after a successful resize.

What matters is confirming that **usable capacity increased and writes succeed as needed**, not that every column displays the exact same string `20Gi`.

## 3. Prerequisites: volume type, Bound PVC, and StorageClass

### 3.1. Not every volume expands the same way

Kubernetes supports PVC expansion only for specific volume types and provisioners. For **CSI**, real support depends on the driver, version, controller sidecars, node plugins, and backend. A PVC may be Bound to a PV that **does not support** expansion even if its StorageClass name sounds similar to another volume type.

Before taking action, inspect the PVC and PV:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
```

`LAB_CONTEXT`, `LAB_NAMESPACE`, and `LAB_PVC` are placeholders. If the PVC is `Pending`, resolve provisioning/binding before treating it as a normal Bound PVC eligible for resizing. Capture `PVC.spec.volumeName` and inspect the **exact bound PV**:

```bash
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
```

Inspect `PV.spec.csi.driver` (if CSI), `PV.spec.capacity.storage`, `spec.storageClassName`, `spec.volumeMode`, `spec.persistentVolumeReclaimPolicy`, `spec.nodeAffinity`, and related fields.

### 3.2. StorageClass must permit expansion

StorageClass snippet example:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: lab-expandable
provisioner: csi.example.invalid
allowVolumeExpansion: true
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
```

**This is for reading only; do not apply verbatim** because `csi.example.invalid` is a dummy provisioner. On a real cluster, the StorageClass must be backed by a real provisioner.

| StorageClass field | Meaning for expansion |
| --- | --- |
| `provisioner` | Identifies the volume driver/provisioner; **must actually support resizing** |
| `allowVolumeExpansion: true` | Permits PVCs to request larger capacity via the expansion workflow |
| `reclaimPolicy: Delete/Retain` | Governs cleanup after PVC deletion; does not determine whether the driver can resize |
| `volumeBindingMode` | Matters during **binding/provisioning**, especially topology; does not replace expansion support |
| `parameters` | Driver-specific settings for disk type, filesystem, encryption, pools, or constraints |

Check with:

```bash
kubectl --context LAB_CONTEXT get storageclasses -o wide
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
```

If `allowVolumeExpansion` is `false` or omitted on the StorageClass, resize requests are normally rejected at API/admission. **Do not flip the flag on a shared StorageClass yourself** just to resize one PVC without verifying driver/backend support and obtaining platform/storage approval. The flag **permits submitting requests**; it does not make an unsupported driver capable of resizing.

### 3.3. Four minimum conditions to satisfy

Before increasing `requests.storage`, confirm:

1. The PVC is genuinely **`Bound` to the expected PV**.
2. The PVC's StorageClass has **`allowVolumeExpansion: true`**.
3. The driver/provisioner/backend **supports expanding this volume** and has sufficient capacity, quotas, and permissions.
4. If the PVC uses a filesystem, the **filesystem and node resize workflow are supported by the driver/OS** while the Pod uses it.

If any of these four conditions is unclear, pause production changes to verify. Expansion is generally one-way and can increase infrastructure costs.

## 4. CSI drivers: controller expansion vs. node expansion

### 4.1. Two kinds of capabilities

CSI provides mechanisms for plugins to advertise volume expansion capabilities. For volumes requiring both steps, the controller/backend and node filesystem must coordinate:

- **Controller-side expansion** is typically triggered by the CSI external-resizer calling `ControllerExpandVolume` (when advertised and used by the driver). The driver works with the storage backend to increase volume size.
- **Node-side expansion** uses `NodeExpandVolume` when needed to grow the filesystem or update node-level volume state, depending on capabilities and volume type. Kubelet coordinates so the node sees the new size.

```mermaid
sequenceDiagram
    participant U as Operator/GitOps
    participant API as Kubernetes API
    participant R as CSI external-resizer
    participant D as CSI driver/backend
    participant N as Kubelet + CSI node
    participant P as Pod filesystem
    U->>API: Increase PVC requests.storage
    API-->>R: PVC has request larger than current capacity
    R->>D: ControllerExpandVolume if applicable
    D-->>R: Backend volume expanded
    R-->>API: Update status per controller mechanism
    API-->>N: Node needs to complete expansion
    N->>D: NodeExpandVolume if needed/supported
    N->>P: Filesystem sees new capacity
    N-->>API: Complete node resize/status
```

In some CSI implementations, controller-side or node-side resizing works differently or may not follow this exact sequence. **Driver documentation and cluster verification** are authoritative, never just the StorageClass name.

### 4.2. Having a CSI driver does not guarantee resize support

A CSI driver may support creating/mounting volumes yet:

- Not advertise expansion capability.
- Support expansion only for certain disk types, filesystems, or storage pools.
- Require a newer driver/node plugin version.
- Disallow expanding volumes that are currently in-use/attached in the requested workflow.
- Be rejected due to cloud quotas, backend quotas, IOPS/capacity limits, topology, or controller permissions.
- Encounter external-resizer or CSI node plugin errors on specific nodes.

`CSIDriver` and `CSINode` are useful resources to inspect registered drivers, yet **not every CSI expansion capability is shown in a single easy-to-read `CSIDriver.spec` field**. Check vendor documentation and real cluster status; do not assume "having `CSIDriver` means resizing works."

```bash
kubectl --context LAB_CONTEXT get csidrivers
kubectl --context LAB_CONTEXT get csinodes
kubectl --context LAB_CONTEXT get csidriver LAB_DRIVER -o yaml
```

`LAB_DRIVER` must be a real driver name. Viewing CSI controller/node plugin logs usually requires cluster-level privileges and may reveal infrastructure metadata; access them only per platform runbooks, never granting cluster-wide admin just to diagnose one PVC.

### 4.3. Volume expansion vs. filesystem growth

A backend may report the block device grew, while the filesystem itself has not yet expanded. That is why:

- The PVC request updates before capacity/status converges.
- The PV may record the new capacity while the Pod still sees the old filesystem size.
- Conditions/Events may report **node filesystem resize pending**.
- `df -h /mount` is the final verification from the application's perspective.

**Never run `resize2fs`, `xfs_growfs`, `parted`, or block-device editing tools directly inside a production Pod** just because `df` hasn't changed yet. For CSI-managed volumes, Kubernetes and the driver manage this via supported workflows; manual intervention can corrupt the filesystem or conflict with controllers.

## 5. Filesystem requirements: ext4, XFS, ext3, and Raw Block

### 5.1. Filesystem-mode PVCs

When `PVC.spec.volumeMode` is `Filesystem` (typically the default), the volume is mounted as a filesystem for the application to access via paths like `/data`. Kubernetes supports filesystem resizing for common Linux filesystems such as **ext3, ext4, and XFS**, though success still depends on:

- Whether the CSI driver supports expansion for that specific volume.
- Whether the node kernel and filesystem utilities support growing it.
- Whether the driver implements node expansion completely.
- Whether the filesystem is currently mounted at the required point/stage for the workflow.
- Whether the volume/partition layout is properly managed by the driver.

**Do not interpret "XFS/ext4 supported" as "every disk with XFS/ext4 resizes online on every CSI driver."** Many constraints lie beneath the filesystem layer.

### 5.2. Online expansion vs. offline/remount

**Online expansion** means a Pod actively using the volume can keep running while the workflow expands both the volume and filesystem **while mounted**. This is usually preferred to avoid workload disruption, but requires compatible drivers, filesystems, and Kubernetes/CSI versions.

If the workflow lacks online filesystem resize support, some drivers require **unmounting/remounting the volume**, restarting/recreating the Pod, or performing maintenance steps per driver documentation. When node filesystem resize stays pending:

1. Read Events and conditions first.
2. Verify whether the driver supports online node resizing.
3. Confirm the application has backups/snapshots and necessary replicas/quorum/PDBs.
4. If Pod recreation is required, perform it cleanly via the workload controller and runbook (Deployment/StatefulSet); never delete the PVC.
5. Once the Pod remounts, inspect `df -h` at the mount path.

**Restarting a container inside the same Pod may not trigger a full unmount/remount cycle.** If the runbook requires Pod recreation, distinguish that clearly from a container restart; never force-restart stateful apps without a safe plan.

### 5.3. Checking the filesystem from inside the Pod

When the container image includes the required tools:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  exec pod/LAB_POD -c LAB_CONTAINER -- df -h /data
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  exec pod/LAB_POD -c LAB_CONTAINER -- mount
```

`df` reports usable filesystem space. `mount` shows filesystem type and mounted devices, though BusyBox and distroless images may omit or limit tools. Never install packages or grant `privileged` to production containers just to run `df`; use approved debugging workflows instead.

Do not confuse `df`'s `Used` column with the **block device size** or PVC request. Filesystem metadata, reserved space, app quotas, and mount layers cause numbers to differ.

### 5.4. Raw Block differs from Filesystem

A PVC with:

```yaml
spec:
  volumeMode: Block
```

is exposed to the application as a **raw block device** via `volumeDevices` rather than a normal mounted filesystem. If the driver supports block expansion, Kubernetes can increase the device capacity, yet **there is no Kubernetes-managed filesystem at `/data` to grow automatically as in `Filesystem` mode**.

Illustrative Pod spec snippet:

```yaml
containers:
  - name: database
    image: example.invalid/database:demo
    volumeDevices:
      - name: raw-data
        devicePath: /dev/data
volumes:
  - name: raw-data
    persistentVolumeClaim:
      claimName: raw-pvc
```

This example is for reading only, **do not apply directly**. The application or the layer managing raw devices/partitions/filesystems must recognize capacity changes and run its own steps if applicable. Never run `df -h /dev/data` expecting to verify filesystem expansion.

## 6. Standard workflow: expanding a Bound PVC strictly upward

### 6.1. Mandatory preflight before editing

For real workloads, record:

- Cluster context, namespace, PVC name/UID, Pods using the PVC, workload controller, and environment.
- PVC is `Bound`, with `spec.volumeName` pointing to the expected PV.
- Linked StorageClass has `allowVolumeExpansion: true`.
- Driver and backend support the new size, volume mode/filesystem, and online expansion or required maintenance steps.
- Confirmed growth need, **min/max sizes, quotas, billing limits**, and zero policy conflicts.
- Reliable backup/snapshot and tested restore plan for critical data.
- Planned verification criteria from the app side: `df`, read/write checks, metrics, and latency.

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
```

Never expand a volume based solely on `df` inside a container without checking **which PVC** it mounts. In Pods with multiple volumes, `/data` might be an `emptyDir`, `subPath`, `hostPath`, or another mount. Cross-check `Pod.spec.volumes[]` and `volumeMounts[]`.

### 6.2. Updating requested size on the PVC

Example Bound PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: app
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: approved-expandable
  resources:
    requests:
      storage: 10Gi
```

To expand to 20 GiB, change **only the desired request**:

```yaml
spec:
  resources:
    requests:
      storage: 20Gi
```

This is a **configuration diff**, not a second resource. In GitOps/Helm environments, update the manifest or PVC source of truth per workflow; avoid patching live clusters directly where reconciliation can revert it or cause drift.

In an **authorized lab**, you can patch just the request field:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  patch pvc LAB_PVC --type=merge \
  -p '{"spec":{"resources":{"requests":{"storage":"20Gi"}}}}'
```

This command contains placeholders — **do not run verbatim**. Never patch `PV.spec.capacity.storage` manually to "sync" it: editing PV capacity directly can trick the controller into thinking the volume already reached the target size and **prevent the automated resize workflow from running**.

### 6.3. PVCs do not support shrinking the way they support expanding

Normally `PVC` `requests.storage` can **only increase**, never decrease below the provisioned capacity. Certain Kubernetes/driver recovery mechanisms may allow adjusting a **request after a failed expansion** within narrow bounds; that is **not a capability to shrink a filesystem/PV that already grew successfully**.

If you typo 200 GiB instead of 20 GiB, do not expect patching back to 20 GiB to safely shrink the volume. Inspect the request/backend state and version/driver-supported recovery workflows; once oversized capacity is provisioned, the standard path is **creating a new properly sized PVC, copying/restoring data, verifying, and cutting the app over**. Check costs and data risks before deleting the old PVC.

### 6.4. Monitor every layer after patching

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -w
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o yaml
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
```

Press `Ctrl+C` to stop watching. On newer Kubernetes versions, expansion progress may appear in `status.conditions`, `status.allocatedResources`, or `status.allocatedResourceStatuses`; not every cluster exposes every field.

The final verification remains the **filesystem inside the application**, along with real read/write operations and metrics. A `Bound` PVC or larger PV capacity alone does not prove the filesystem at the mount path grew.

## 7. PVC status: `FileSystemResizePending` and other signals

### 7.1. What do conditions and Events tell you?

While filesystem expansion is still pending completion, clusters/drivers may show a condition such as `FileSystemResizePending` indicating it is waiting for a mount or node-side filesystem resize. Newer Kubernetes versions expose finer-grained progress fields in status.

| Observation | Likely interpretation | Next step |
| --- | --- | --- |
| Patch request rejected immediately | StorageClass disallows, PVC ineligible, quota, or admission error | Read API error, StorageClass, and policy; don't touch PV |
| PVC spec shows new request, status capacity still old | Expansion in progress or incomplete at controller/node | Check `describe pvc`, Events, provisioner/resizer |
| `ExternalExpanding`/`Resizing` in Events | Controller/external-resizer actively processing volume | Monitor convergence; check driver/backend if stalled |
| `FileSystemResizePending` | Backend volume likely grew, awaiting filesystem/node step | Check mounting Pod, kubelet/CSI node, online resize support |
| PVC status capacity grew yet `df` stays old | Wrong mount, node resize pending, FS cache/units, or driver quirk | Cross-check mount path, Events, and driver docs |
| `ControllerResizeInProgress`/`NodeResizePending` (if present) | Stage progress indicators on certain API/versions | Read conditions/allocated statuses and `observedGeneration` |
| `ControllerResizeFailed`/`NodeResizeFailed` (if present) | Respective stage encountered an error | Read reason/message, storage backend, and node plugin |
| PVC Bound, filesystem larger, Pod writes fine | Expansion likely complete from app viewpoint | Verify size, metrics, data, and update source of truth |

Exact reason/event/status names vary across Kubernetes versions and CSI implementations. **Never rely on a single message string alone**; correlate requests, capacities, PV, Pod, and filesystem state.

### 7.2. Separating volume growth from waiting on the filesystem

Two distinct questions:

1. **Has the backend disk/network volume grown yet?** Usually investigated on the CSI controller/external-resizer, PV, and backend metadata.
2. **Have the node and filesystem adopted the new capacity yet?** Usually investigated on kubelet/CSI node plugin, mounts, and `df` inside the Pod.

`FileSystemResizePending` signals that investigation belongs at the **node/mount/filesystem layer**; do not keep running `kubectl patch pvc` with the same or even larger sizes hoping to "nudge" it along.

### 7.3. When must Pods be recreated?

With drivers supporting **in-use expansion**, resizing normally completes while the Pod keeps running. If the storage workflow requires a remount or Pod recreation, follow driver documentation and application constraints.

- For Deployments, evaluate replicas, Service readiness, `PodDisruptionBudget`, strategy, and storage attachments before cycling Pods.
- For StatefulSets, protect each ordinal's data, verify replication/quorum/fencing, and inspect corresponding PVCs beforehand.
- For single-instance databases, ensure consistent backups and a maintenance window if resizing requires unmounting.
- **Never delete a PVC to "recreate it faster"**: deleting it can trigger PV reclamation and destroy data.

When errors require node-level action, escalate to authorized storage/Kubernetes administrators with a runbook rather than injecting privileged debug Pods onto production nodes.

## 8. Costs, quotas, snapshots, and stateful application challenges

### 8.1. New requests can hit quotas even when the backend has free space

Namespace `ResourceQuota` can restrict total `requests.storage` or PVC count per StorageClass. Increasing from 10Gi → 20Gi consumes extra quota under namespace policies and can be rejected before the driver is even invoked.

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe resourcequota LAB_QUOTA
```

If no `ResourceQuota` exists, `get resourcequotas` returns `No resources found`. Never create or delete quotas just to get a PVC resized; evaluate allocated storage limits and costs properly.

### 8.2. StorageClasses can provision billed cloud disks

On cloud backends, growing capacity typically affects:

- Billing increases immediately with provisioned size, even if actual stored data remains small.
- Performance tiers, IOPS, or throughput may change per provider policies.
- Backends may impose resize frequency cooldowns, step increments, or async stabilization windows.
- Snapshots/backups may grow in size/cost alongside volume changes.
- Network storage/file shares often follow different billing models than block volumes; never assume one universal pricing model.

**Never count on deleting a Pod to undo PVC/PV charges.** PVCs outlive Pods; deleting a PVC risks deleting data under its reclaim policy.

### 8.3. Backups and CSI VolumeSnapshots

Before resizing important data, keep a **verified restorable copy**, not merely an assumption that backups "are enabled." If the cluster runs the snapshot controller, `VolumeSnapshot` CRDs, and a snapshot-capable CSI driver, you can create a **`VolumeSnapshot`** per organizational policy. However:

- Not every StorageClass/CSI driver supports snapshots.
- Block/storage-level snapshots do not automatically guarantee **application consistency** for actively writing databases.
- Many workloads need flush/quiesce or app-aware backup hooks to ensure clean restores.
- Retained snapshots incur costs and require lifecycle management and restore verification.

The lab below uses dummy data and does not require creating a `VolumeSnapshot`. In production, handle backups/snapshots/restores before the change, not after an incident occurs.

### 8.4. StatefulSet and `volumeClaimTemplates`

StatefulSets normally use `volumeClaimTemplates` to provision a PVC per ordinal. When expanding capacity across replicas:

1. Identify each actual PVC and its bound PV; never rely solely on template names.
2. Check StorageClass/driver/quotas and load on each volume.
3. Plan ordered expansion with monitoring for quorum and recovery if one replica fails.
4. Track resizing on **each individual PVC** and the filesystem inside each Pod.
5. Ensure declarative workflows do not revert values or try to mutate immutable StatefulSet fields.

**Do not assume editing `StatefulSet.spec.volumeClaimTemplates[].resources.requests.storage` is accepted by the API and automatically resizes existing PVCs.** Many StatefulSet spec fields are restricted from updates, and editing the template may be rejected. Follow your controller/GitOps runbook (typically resizing existing PVCs individually while managing long-term template/manifest consistency via supported methods).

### 8.5. Scenarios needing architectural fixes rather than just larger PVCs

If an application writes unbounded data, expanding a PVC once **only postpones running out of space**, leaving retention, compaction, or growth caps unaddressed. Before expanding, check:

- Are old logs, caches, or temporary files accumulating unnecessarily?
- Should retention policies, compression, archiving, or object storage offloading be enabled?
- Is the filesystem out of **inodes** rather than block bytes? (`df -i` helps when available.)
- Is the workload writing into the PVC or into the container's writable layer/`emptyDir`?
- Should alerts track growth velocity, free space, and time-to-full rather than a static 80% threshold?

## 9. Lab: expanding a PVC from 1Gi to 2Gi in a test cluster

### 9.1. Safety conditions and boundaries

**This lab can create a real PV/backing disk and grow its provisioned size.** Run only on **kind/minikube or an authorized lab cluster** using a StorageClass confirmed to satisfy:

1. `allowVolumeExpansion: true`.
2. Provisioner/CSI driver **actually supports expansion** for filesystem volumes on lab nodes.
3. Storage backend supports provisioning 1Gi and expanding to 2Gi within acceptable quotas/costs.
4. `reclaimPolicy` and cleanup are clear; prefer a scratch class with `Delete` in lab environments.
5. You can create Namespaces, PVCs, and Pods within your permissions without modifying CSI controllers or nodes.

**If no eligible StorageClass exists, stop at the YAML/runbook reading sections.** Never create a StorageClass with a fake provisioner, and never alter a cluster-wide default StorageClass just to run a lab. In clouds, even when manifests specify 1Gi/2Gi, backends may enforce larger minimum allocation/billing sizes.

Commands use `LAB_CONTEXT` and `LAB_STORAGECLASS` placeholders; substitute real verified values.

### 9.2. Preflight: right cluster, unused namespace, approved StorageClass

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get storageclasses -o wide
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT get namespace pvc-resize-lab
```

`NotFound` for the namespace is expected if not created yet. If `pvc-resize-lab` already holds someone else's resources, **do not apply over it**; pick another namespace name and update it consistently across manifests and commands. Record the StorageClass `provisioner`, `allowVolumeExpansion`, `reclaimPolicy`, `volumeBindingMode`, and any cost-bearing parameters.

You do not need to read data in other namespaces for this lab; stay strictly within authorized infrastructure inspection bounds.

### 9.3. Complete manifest: Namespace, PVC, and Pod mounting filesystem

Save as `pvc-resize-demo.yaml`, replacing `REPLACE_WITH_LAB_STORAGECLASS` with the verified class **before applying**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pvc-resize-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: scratch-rwo
  namespace: pvc-resize-lab
  labels:
    app: pvc-resize-demo
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: REPLACE_WITH_LAB_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: pvc-grow-lab
  namespace: pvc-resize-lab
  labels:
    app: pvc-resize-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'pvc-resize-lab marker\n' > /data/marker.txt
          echo 'writer-ready'
          exec sleep 36000
      volumeMounts:
        - name: data
          mountPath: /data
      readinessProbe:
        exec:
          command: ["/bin/sh", "-c", "test -s /data/marker.txt"]
        periodSeconds: 3
        timeoutSeconds: 2
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: scratch-rwo
```

**Explanation:**

- PVC `scratch-rwo` initially requests **1Gi**, `volumeMode: Filesystem`, and `ReadWriteOnce`. It is a normal PVC with a lifecycle **independent of the Pod**, not a generic ephemeral volume.
- Pod `pvc-grow-lab` mounts the PVC at `/data` and writes `marker.txt` to verify data before/after resizing remains readable.
- `readOnlyRootFilesystem: true` locks down the container's root filesystem; the PVC at `/data` remains writable if permissions/driver support it.
- `fsGroup: 2000` requests group ownership on the volume filesystem; **not all CSI drivers support it**. On mount/permission errors, inspect driver docs rather than enabling `privileged`.
- The Pod runs non-root UID, `RuntimeDefault` seccomp, drops `ALL` capabilities, mounts no ServiceAccount token, and sets tight requests/limits.
- No `hostPath`, `hostNetwork`, Service/Ingress, or Secret is configured; the lab exposes nothing outside the cluster.

If the StorageClass only provisions raw block/incompatible volumes or is blocked by StorageClass policies, provisioning may fail. **Verify beforehand** rather than modifying production backends.

### 9.4. Create resources, wait for PVC Bound and Pod Ready

```bash
kubectl --context LAB_CONTEXT apply -f pvc-resize-demo.yaml
kubectl --context LAB_CONTEXT -n pvc-resize-lab get pvc scratch-rwo -o wide
kubectl --context LAB_CONTEXT -n pvc-resize-lab get pod pvc-grow-lab -o wide
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  wait --for=condition=Ready pod/pvc-grow-lab --timeout=180s
```

If the StorageClass uses `WaitForFirstConsumer`, the PVC can remain `Pending` until the Pod is assigned a node by the scheduler; do not treat that as an error. On timeout, inspect:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab describe pvc scratch-rwo
kubectl --context LAB_CONTEXT -n pvc-resize-lab describe pod pvc-grow-lab
kubectl --context LAB_CONTEXT -n pvc-resize-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Proceed to expansion only once the PVC is Bound and the Pod cleanly mounted the volume.** If the backend cannot provision 1Gi, solve provisioning rather than immediately bumping the request to 2Gi.

### 9.5. Record baseline capacity before resizing

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  get pvc scratch-rwo -o yaml
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- df -h /data
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- cat /data/marker.txt
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- sh -c 'echo before-resize >> /data/marker.txt'
```

Observe a `Bound` PVC with ~1Gi capacity and the mounted filesystem visible at `/data`. Capture the PV name from `PVC.spec.volumeName`:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  get pvc scratch-rwo -o jsonpath='{.spec.volumeName}{"\n"}'
```

Substitute `LAB_PV` with the real PV name and inspect:

```bash
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
```

Inspect `reclaimPolicy`, capacity, class, and CSI driver. **Do not edit the PV** in this lab; expansion is initiated on the PVC.

### 9.6. Request expansion from 1Gi to 2Gi

Strictly on the **lab PVC**:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  patch pvc scratch-rwo --type=merge \
  -p '{"spec":{"resources":{"requests":{"storage":"2Gi"}}}}'
```

This increases the requested size. It **does not require replacing the Pod, deleting the PVC, or replacing the PV**. In production, update the GitOps/Helm/manifest source of truth rather than patching live only. You can keep an updated local manifest with `storage: 2Gi` to mirror desired state, targeting only the lab PVC.

If the API rejects the command, **never edit StorageClasses or CSI controllers to force it**; inspect the returned error, `allowVolumeExpansion`, and quotas per runbook.

### 9.7. Observe request, PVC capacity, and filesystem inside the Pod

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  get pvc scratch-rwo -o jsonpath='{.spec.resources.requests.storage}{" -> "}{.status.capacity.storage}{"\n"}'
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  describe pvc scratch-rwo
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  get pvc scratch-rwo -o yaml
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- df -h /data
```

Expected results **once all layers converge**:

```text
PVC.spec.requests.storage:   2Gi
PVC.status.capacity.storage: 2Gi
Filesystem /data:            larger than before (roughly 2 GiB minus overhead)
```

These values are illustrative examples, not fixed command output. While resizing is underway, the request may show `2Gi` while capacity or `df` still reflects the old size. Wait and monitor Events/conditions; if it stays stuck, switch to the Section 10 runbook. Never keep bumping `storage` to 3Gi/4Gi trying to "push" past an error.

Verify the file after expansion:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- cat /data/marker.txt
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- sh -c 'echo after-resize >> /data/marker.txt'
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  exec pod/pvc-grow-lab -c writer -- cat /data/marker.txt
```

If the driver/filesystem supports online resizing, the Pod stays running throughout. If status reports node resize pending and the driver requires a remount, **stop at observation**, consult driver docs, and follow a safe lab-approved Pod recreation plan; never force-delete the PVC.

### 9.8. Cleanup: delete Pod and PVC, inspect backing volume

**This is not a "shrink back to 1Gi" exercise.** After expansion, the PVC remains at 2Gi. For lab cleanup, delete only resources you created that hold no valuable data:

```bash
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  delete pod pvc-grow-lab --wait=true
kubectl --context LAB_CONTEXT -n pvc-resize-lab \
  delete pvc scratch-rwo --wait=true
kubectl --context LAB_CONTEXT get pv
```

Monitor PV/backing disk behavior per `persistentVolumeReclaimPolicy`:

- `Delete`: the controller/provisioner normally deletes the PV and backend storage after PVC deletion, though delays or errors can occur.
- `Retain`: the PV and backing volume **may remain** and must be handled by a storage admin per policy.

Never strip finalizers, manually delete PVs, or delete cloud disks without confirming exact resource ownership. If the namespace was created solely by you and holds no other resources:

```bash
kubectl --context LAB_CONTEXT get namespace pvc-resize-lab
kubectl --context LAB_CONTEXT -n pvc-resize-lab get pods,pvc
kubectl --context LAB_CONTEXT delete namespace pvc-resize-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/pvc-resize-lab --timeout=180s
```

If the namespace is shared, **never delete the namespace**; clean up only the lab PVC/Pod and confirm with the owner. The namespace disappearing **does not guarantee** `Retain` PVs or snapshots/cloud disks were cleaned up; check backend state within your permissions.

## 10. Runbook when PVC resize fails or fails to show new space

### 10.1. Low-impact evidence-gathering commands

Substitute placeholders for an authorized cluster and workload:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc LAB_PVC -o yaml
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE exec pod/LAB_POD \
  -c LAB_CONTAINER -- df -h /data
```

Never print app data or Secrets to public logs. PVC/PV YAML may expose backend names, zones, `volumeHandle`, or internal topology; follow organizational sharing rules.

### 10.2. Symptom classification table

| Symptom | Possible causes | Safe troubleshooting path |
| --- | --- | --- |
| API rejects increased request | `allowVolumeExpansion` disabled, PVC type ineligible, or admission/quota | Inspect error, StorageClass/quota; contact platform team |
| PVC not Bound | Provisioning/binding incomplete; StorageClass/topology/capacity error | Solve binding first; never patch PV capacity manually |
| `ExternalExpanding`/`Resizing` persists | External-resizer or CSI backend incomplete | Events, CSI controller logs, backend health/quotas |
| CSI returns `Unimplemented` / unsupported | Driver lacks the needed resize capability | Verify driver/version and alternative migration; SC flag alone isn't enough |
| Backend reports insufficient capacity/limits | Storage pool, cloud quota, or size limit exceeded | Pick valid size or provision new volume per process |
| PVC `FileSystemResizePending` | Node filesystem not yet expanded or awaiting mount | Inspect Pod/node/plugin status; check online vs. remount workflow |
| PVC request grew, Pod `df` unchanged | Node resize pending, wrong mount path, or FS/tool differences | Cross-check PVC ↔ Pod `volumeMounts`, Events, kubelet/CSI node |
| PVC status/PV capacity large yet Pod hits `ENOSPC` | Filesystem unexpanded, inodes full, quota, or wrong mount | `df -h`, `df -i` if available; analyze FS/quotas/driver |
| Pod `ContainerCreating` with mount failure | Node plugin/permissions/device attach/backend error | `describe pod`, CSI node plugin, driver docs |
| PVC resize Pending after over-requesting | Backend rejected size and system keeps retrying | Check supported recovery mechanisms; don't patch smaller blindly |
| Only one StatefulSet replica misses new size | Separate volume/zone/Pod mount/node | Inspect that ordinal's PVC/Pod, node resize status, quorum |
| App still errors despite larger `df` | App quota, inodes, retention, permissions, or bug | Check app logs/metrics rather than blindly growing PVC further |
| Unexpected storage bill spike | Backend bills by provisioned size/tier | Audit requested vs. provisioned, billing, and admin policies |

### 10.3. Layered investigation workflow

**Step 1 — Admission:** Is the PVC in the right namespace? Bound? What is the actual request? What are StorageClass `allowVolumeExpansion` and quotas?

**Step 2 — Controller:** What do PVC/PV Events report? Is external-resizer processing it? Did the storage backend grow the volume? Does the driver implement the capability?

**Step 3 — Node:** Which node mounts the PVC, and do the CSI node plugin and filesystem support online expansion? Is `FileSystemResizePending` or a node resize error present?

**Step 4 — Pod:** Does `/data` map to the right PVC? Do `df` and file read/write checks reflect the extra capacity? Is the Pod Ready without I/O errors?

**Step 5 — Application:** Are disk used/free metrics, `ENOSPC` errors, latency, database health/quorum, and error rates healthy?

**Step 6 — Cleanup/cost:** Are requests and sources of truth synced? Were any unintended snapshots/PVs/backing disks created? Do alerts or capacity plans need updates?

### 10.4. Actions to avoid

- **Never edit `PV.spec.capacity.storage` manually** to make numbers match the PVC: it can block or mislead automated expansion.
- **Never delete a PVC holding data** just because a controller reports Pending or `FileSystemResizePending`.
- **Never force-remove PVC/PV finalizers** without verifying data, mounts, and backend state.
- **Never shrink `requests.storage`** after a volume grew successfully expecting a rollback.
- **Never manually run `fsck`/`resize2fs`/`xfs_growfs`/`parted`** on a live production volume mounted by an application.
- **Never enable `privileged`/`hostPath` or modify cluster-wide CSI controllers** to work around an unisolated issue.
- **Never skip backups/snapshots and PDB/quorum checks** before recreating stateful Pods.
- **Never alter shared StorageClasses** to enable expansion without checking drivers, SLAs, and blast radius.

## 11. Real-world scenarios and decision making

### A. Bound PVC 10Gi, class allows expansion, ext4, CSI supports online expansion

**Recommended path:** verify backups/risk, update the PVC's requested size to 20Gi in the declarative source, monitor Events and status, verify `df -h` and read/write inside the Pod. If online resize completes, no Pod recreation is needed solely for capacity.

**Mistake:** manually editing PV capacity or assuming a brand-new PVC must be created even though the driver supports standard online expansion.

### B. PVC requests 20Gi, yet `FileSystemResizePending`

**Recommended path:** check whether controller resize finished, inspect kubelet/CSI node plugin, filesystem, and remount requirements. Do not keep bumping the size further. If the driver requires Pod recreation, schedule safe maintenance without deleting the PVC.

**Mistake:** concluding Service/DNS broke while the app still hits `ENOSPC`; the real issue is the node filesystem size hasn't updated.

### C. StorageClass `allowVolumeExpansion: false`

**Recommended path:** do not patch the PVC repeatedly. Check whether the driver/backend actually supports expansion. If unsupported, you may need a **new larger PVC + data copy/restore + workload cutover** per migration plan. Enabling the flag on a StorageClass must be performed by authorized admins after review.

**Mistake:** modifying a shared StorageClass casually and assuming every existing volume in that class supports resizing.

### D. PVC grown from 100Gi to 1Ti, yet backend reports quota exceeded

**Recommended path:** review actual capacity needs and storage limits. Coordinate with platform/cloud quotas and follow supported recovery steps for a failed resize; never expect shrinking the request back to work like a normal shrink operation.

**Mistake:** deleting and recreating a data-bearing PVC, destroying the PV via `reclaimPolicy: Delete`.

### E. Three-replica StatefulSet, each replica with its own PVC

**Recommended path:** inventory by ordinal and PVC/PV/zone. Plan sequential resizing across claims while monitoring quorum, readiness, and each Pod's filesystem. Distinguish existing PVCs from `volumeClaimTemplates` which cannot be trivially updated in-place; keep GitOps templates/manifests aligned via supported procedures.

**Mistake:** editing the size in one StatefulSet manifest and assuming all three live PVCs automatically grew.

### F. Raw Block PVC used by a database

**Recommended path:** verify driver block expansion support and ensure the app recognizes the new device size and manages its layout/partitions appropriately. Never look for `df -h /data` when no filesystem is mounted there.

**Mistake:** following ext4/XFS filesystem growth instructions on a raw block device assuming Kubernetes handles the app's internal layout.

### G. `df` still reports full after resize succeeds

**Recommended path:** verify the exact mount path, inodes, app quotas, hard-coded size limits, and data/log retention; confirm the Pod uses the resized PVC rather than an `emptyDir` or different volume.

**Mistake:** expanding the PVC a second time when space is already available and the failure stems from inode exhaustion or an internal app cap.

## 12. Self-check questions

1. **To request PVC expansion, which field must be edited?** `PVC.spec.resources.requests.storage`, increasing only via supported workflows.
2. **Does `StorageClass.allowVolumeExpansion: true` guarantee resizing will succeed?** No; the driver/backend and filesystem must also support it.
3. **How does PVC `status.capacity.storage` differ from `spec.requests.storage`?** One reports actual observed capacity; the other states the desired requested size.
4. **Why verify `df -h` inside the container after the PVC reports the new capacity?** Because the filesystem at the mount path may not be expanded by the node yet, or the Pod may be checking a different mount.
5. **What is the CSI external-resizer's job?** Orchestrating controller-side volume expansion per CSI capabilities and backend.
6. **Which step does `NodeExpandVolume` normally handle?** Completing node-side volume/filesystem expansion when required by the driver and volume type.
7. **Do ext4/XFS guarantee online resize on every CSI PV?** No; driver, node, OS/backend, and workflow still govern support.
8. **Does a `volumeMode: Block` PVC use `volumeMounts`/`df` like a filesystem?** No; it normally uses `volumeDevices` and has no Kubernetes-resized filesystem at a mount path.
9. **`FileSystemResizePending` points you to inspect which layer?** Node/filesystem resize step, mount state, and CSI node plugin.
10. **A PVC is Bound, yet its StorageClass disallows expansion; should you edit PV capacity?** No. Investigate driver, policy, and migration plans.
11. **Can you shrink a PVC from 20Gi back to 10Gi by editing the request after a completed resize?** Not via normal shrinking semantics.
12. **Why have backups before expanding a database PVC?** To retain a recovery path if the backend, filesystem, or application hits a failure.
13. **Can increasing a request be blocked even when the storage backend has free space?** Yes; `ResourceQuota`, admission, driver limits, or permissions can block it.
14. **Does StorageClass `WaitForFirstConsumer` control online filesystem resizing?** No; it governs binding/provisioning timing and topology.
15. **Does `ReadWriteOnce` mean an in-use PVC cannot be expanded while mounted by a Pod?** No; expandability depends on the driver/FS, whereas RWO is an access mode.
16. **When a Pod is deleted, is a persistent PVC automatically deleted?** Not by default. PVCs have lifecycles independent of Pods unless governed by specific owner/controller policies.
17. **Do StatefulSet PVCs resize automatically when editing `volumeClaimTemplates`?** Never assume so; templates have update restrictions and live PVCs must be checked separately.
18. **How does `reclaimPolicy: Retain` affect cleanup?** PV/backing data can be preserved after PVC deletion and require controlled handling.
19. **If the CSI backend expanded the volume yet kubelet hasn't resized the filesystem, should you bump the request again?** No; troubleshoot node resizing and mounting.
20. **If a container image lacks `df`, should you enable `privileged`?** No; use approved, safe observation/debugging mechanisms.
21. **Why can expanding a PVC increase cloud bills even if stored data doesn't grow?** Providers often bill based on provisioned capacity.
22. **When must you consider a new PVC and migration instead of direct expansion?** When the driver/StorageClass lacks support, shrinking is needed, or switching storage/backend tiers.

## 13. Operational checklist and summary

### 13.1. Pre-expansion checklist

| Check | PASS criterion |
| --- | --- |
| Context/namespace/owner | Confirmed exact cluster, application, PVC, and owner |
| PVC/PV | PVC `Bound` to right PV, `spec.volumeName` verified |
| StorageClass | `allowVolumeExpansion: true` and valid provisioner |
| CSI driver | Supports expansion for this volume/backend and target nodes |
| Filesystem/volumeMode | Filesystem supports online or remount plan ready; raw block handled separately |
| Requested capacity | Sized per need; no unit typos or extreme jumps |
| Quota/capacity/cost | Sufficient namespace quota, backend pool, cloud quota, and budget |
| Data | Verified backup/snapshot/restore for critical workloads |
| Availability | Non-disruptive path or maintenance window, PDB/quorum/replicas ready |
| Desired-state source | Manifest/Helm/GitOps will reflect the new request |
| Rollback | Aware PVCs cannot shrink; migration plan ready if needed |

### 13.2. Post-expansion checklist

| Check | Verification criterion |
| --- | --- |
| PVC request | `spec.resources.requests.storage` matches target size |
| Controller expansion | Events/status free of unresolved backend errors |
| PVC/PV capacity | Resources reflect the new capacity per supported state |
| Node filesystem | No unresolved `FileSystemResizePending` or node resize failures |
| Pod mount | `df -h` at the right mount path shows increased capacity |
| Read/write | Existing data readable; safe test writes succeed without harming real data |
| Application | Error rates, `ENOSPC`, readiness, latency, and disk metrics stable |
| Cost/monitoring | Billing/capacity alerts adjusted for newly provisioned capacity |
| Operational record | Logged timestamp, PVC/PV/driver, change ID, and open items |

### Key Takeaways

- **PVC expansion spans multiple layers:** API/PVC request → CSI volume/controller → node filesystem → application. An updated size field **does not prove** capacity is usable yet.
- **`allowVolumeExpansion: true` is necessary at the StorageClass, yet insufficient alone**; the driver/backend and filesystem must also support that volume type.
- **A `Bound` PVC and raising `spec.resources.requests.storage`** is the starting point. **Never manually edit PV capacity** to bypass the workflow.
- **ext3/ext4/XFS filesystems support resizing**, though online/offline behavior depends on driver/node/OS; `FileSystemResizePending` calls for investigating node/mount steps.
- **Raw Block has no Kubernetes-resized filesystem**; applications must manage the block device layout themselves.
- **PVCs normally do not shrink downward**; larger sizes increase costs and require backup/migration planning.
- **Confirm success from inside the Pod and app**, alongside PVC/PV/Events and health metrics.
- **Labs must use only approved StorageClasses**; never edit shared CSI/StorageClasses, delete data-bearing PVCs, or force-strip finalizers.

Proper PVC expansion **aligns desired state with the storage infrastructure's real capabilities**. By verifying StorageClass, CSI driver, filesystem, quotas, and data lifecycle beforehand, increasing capacity becomes an observable, controlled change rather than a risky patch to Kubernetes workloads.
