# Distinguishing Filesystem Volumes from Raw Block Volumes

## Lesson Objectives

A PersistentVolumeClaim (PVC) can expose storage capacity to a Pod in two very different forms: a **filesystem volume** or a **raw block volume**. With a filesystem volume, the container sees a **mounted directory** and can create files using standard read/write APIs. With a raw block volume, the container sees a **block device** at a device path, and the application itself must understand how to organize data across sectors/blocks; Kubernetes **does not create a filesystem and does not provide a data directory** from that device.

Both modes can share the same concepts of **PersistentVolume (PV), PersistentVolumeClaim (PVC), StorageClass, and CSI driver**, yet they differ in how they are declared, attached to containers, authorized, tested, backed up, restored, and what responsibilities the application carries. Confusing the two can stop Pods from starting, hide expected paths, or worse, **overwrite data structures on a real storage device**.

After this lesson, you will be able to:

1. Explain the roles of `spec.volumeMode: Filesystem` and `spec.volumeMode: Block` on PVs/PVCs.
2. Distinguish *a block device used underneath by the storage system* from a **raw block device exposed directly to a container**; a cloud block disk can still be formatted and mounted by kubelet as a filesystem volume.
3. Know when to use `volumeMounts.mountPath` versus `volumeDevices.devicePath`, and never mix up the two APIs.
4. Interpret `ReadWriteOnce`, `ReadWriteMany`, `ReadWriteOncePod`, `volumeMode`, and `StorageClass` properly: **access mode is not volume mode**.
5. Trace the flow PV/PVC/StorageClass → CSI provisioning → attach/stage/publish → mount filesystem or expose block device to the Pod.
6. Identify conditions causing a PVC to stay `Pending` or a Pod to fail mounting: missing raw block driver support, mode mismatch, capacity/access mode, binding/topology, attach limits, or permissions.
7. Analyze responsibilities for filesystem formatting, `fsType`, `fsGroup`, ownership, mount permissions, application layout, and raw block use cases.
8. Choose verifiable backup/restore, expansion, and data migration strategies without assuming block snapshots are automatically transaction-consistent.
9. Practice safely in a dedicated namespace: use a filesystem PVC to create a test file; for raw block, **inspect only read-only device metadata**, never running `mkfs`, `dd of=`, or partitioning commands without a specialized procedure.
10. Design operational runbooks following **desired state, least privilege, and data protection** principles.

**Module Context:** This lesson belongs to the **Persistent Storage** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**: from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Examples use YAML, `kubectl`, StatefulSets, and CSI at a practical level, without assuming the cluster has a raw-block-compatible StorageClass.

**Data Warning:** All IPs, storage class names, sizes, and devices in this lesson are illustrative. Apply manifests only on clusters/namespaces you are authorized to administer. **Never use a device containing real data to test raw block. Never run formatting or write commands on production hosts or Pods.**

## 1. Core mindset: two different interfaces on the same storage layer

### 1.1. What is a filesystem volume?

When a PVC has:

```yaml
spec:
  volumeMode: Filesystem
```

and the Pod declares:

```yaml
volumeMounts:
  - name: data
    mountPath: /var/lib/app/data
```

the application sees **a directory** `/var/lib/app/data`. It can perform:

```text
open("/var/lib/app/data/orders.db", O_CREAT | O_RDWR)
mkdir("/var/lib/app/data/archive")
rename("tmp", "current")
fsync(fd)
```

The operating system and filesystem manage filenames, directories, metadata, inodes, permissions, block allocation, caching, and consistency mechanisms per filesystem type. On Linux, common examples are ext4 or XFS when supported by the CSI driver and infrastructure.

**A filesystem volume does not mean the storage backend is a file share.** It can start as a **block disk** provisioned by cloud/CSI, have a filesystem created on it, and then be mounted. It can also be a network filesystem backend mounted directly. What matters is the **interface presented to the container**.

### 1.2. What is a raw block volume?

When a PVC has:

```yaml
spec:
  volumeMode: Block
```

and the Pod declares:

```yaml
volumeDevices:
  - name: data
    devicePath: /dev/app-data
```

the application sees **a block device** at `/dev/app-data`. This is **not a directory**, and Kubernetes does not automatically create data files on it.

The application can:

- Use block I/O interfaces suited to the device, which may require device access permissions per runtime/CSI.
- Manage its own page/block layout, metadata, write ordering, consistency, and recovery if designed to work directly with raw devices.
- Create/maintain its own filesystem or custom data structures **only when intentionally designed and under controlled procedures**.

Kubernetes **does not format or mount a filesystem onto a raw block volume on the application's behalf**. If you inspect `/dev/app-data`, it is a **device node**, not a list of files. If an application expects to save `/data/example.txt` via regular file APIs, a raw block volume will not satisfy that requirement on its own.

### 1.3. Diagram of the two paths

```mermaid
flowchart TB
    S["Storage backend<br/>cloud disk / SAN / CSI volume"] --> PV["PersistentVolume"]
    PV --> PVC["PVC with volumeMode"]
    PVC --> F{"volumeMode?"}
    F -->|"Filesystem"| M["Kubelet + CSI<br/>format if needed, stage/mount filesystem"]
    F -->|"Block"| B["CSI + kubelet/runtime<br/>expose raw block device"]
    M --> D["Inside container:<br/>directory /data"]
    B --> R["Inside container:<br/>device /dev/app-data"]
    D --> FA["App works with<br/>files/directories"]
    R --> RA["App works with<br/>block device"]
```

This diagram is a **logical model**. Details of `ControllerPublish`, `NodeStage`, `NodePublish`, attach/mount, or block mapping depend on the CSI driver, OS, runtime, backend type, and driver-advertised capabilities. Not every volume executes all RPCs or requires an attach step.

### 1.4. Short comparison table

| Aspect | Filesystem | Raw block |
|---|---|---|
| `volumeMode` | `Filesystem` | `Block` |
| Pod field | `volumeMounts` | `volumeDevices` |
| Path | `mountPath`, e.g., `/data` | `devicePath`, e.g., `/dev/app-data` |
| Container receives | Directory/filesystem | Block device |
| `ls /data` | Lists files/directories | Not applicable when `/dev/app-data` is a device |
| Who manages file layout? | Filesystem and application | Application/block stack you manage |
| Auto-creates filesystem? | Kubelet/CSI may format when a new volume needs one | Not performed by Kubernetes |
| Usability for typical apps | High: logs, uploads, DB data directories | Only when the app supports raw block directly |
| Dangerous mistakes | Formatting the wrong volume, mount path masking image files | Writing wrong sectors, overwriting metadata/data |
| Support requirement | Driver/backend supports filesystem access | Driver/backend **must** support raw block |

**Core summary:** `Filesystem` and `Block` describe **how the volume is presented inside the Pod**, not the physical drive type, speed, or HA mechanism of the storage backend.

## 2. Distinguishing backend "block storage" from Kubernetes raw block

### 2.1. Cloud disks are usually block storage, yet the PVC can still be Filesystem

Suppose a cloud provider creates a 10 GiB block disk; the CSI driver presents it as a filesystem inside the container:

```text
Cloud block disk
    |
CSI attach/stage
    |
ext4 filesystem on disk (created if needed and appropriate)
    |
Mounted to /var/lib/kubelet/... and container
    |
Application: /data/customer.db
```

In this case:

- **Backend:** block disk.
- **PVC volumeMode:** Filesystem.
- **Application interface:** directory/files.

Conversely, the exact same backend type can be presented as a raw device by the CSI driver if the plugin supports it:

```text
Cloud block disk
    |
CSI attach/stage/publish block
    |
Device /dev/app-data inside container
    |
Application handles raw sectors / block I/O
```

Therefore, **do not assume raw block just because the cloud console says "Block Volume."** Read `PVC.spec.volumeMode`, the PV, and the Pod template to see which interface the container consumes.

### 2.2. A filesystem volume is not `emptyDir`

A Pod can declare:

```yaml
volumes:
  - name: scratch
    emptyDir: {}
```

and mount `/tmp/scratch` as a filesystem, yet `emptyDir` is bound to the Pod's lifecycle — **not a persistent PV/PVC** whose data survives Pod replacement. This lesson focuses on **persistent volumes/PVCs**.

Do not infer "persistent data" merely from "there is a directory." Inspect the Pod's volume source, reclaim policy, backend, and PV/PVC lifecycle.

### 2.3. PersistentVolume and PersistentVolumeClaim have distinct roles

```text
StorageClass: how/which provisioner allocates dynamic volumes
       |
PVC: requests capacity, accessModes, volumeMode, StorageClass
       |
PV: represents the specific bound volume
       |
Pod: claims the PVC and uses volumeMounts or volumeDevices
```

A **PVC** is a storage request inside a namespace. A **PV** is a cluster-level resource representing a volume. A `Bound` PVC typically points to a PV via `spec.volumeName` or related fields; a Pod references the PVC via `volumes[].persistentVolumeClaim.claimName`.

A Pod will not automatically generate application filesystem contents just because the PVC is Bound. The volume interface must match, the container needs permissions, and the backend must attach/mount/publish cleanly.

### 2.4. Data format goals differ from availability goals

Choosing `volumeMode: Block` **does not replicate data automatically**, guarantee backups, or fix missing application-level locking. Choosing `Filesystem` also does not guarantee synchronization across multiple writers.

Durability and availability depend on:

- Storage backend/CSI policies (replication, availability zones, snapshots, encryption).
- Access modes and attach/publish semantics.
- The filesystem or data format used by the application.
- Failover and Node-loss handling procedures.
- Tested backups and restores.

Do not use `volumeMode` as the sole criterion for database high availability.

## 3. volumeMode on PV and PVC: contract constraints

### 3.1. Filesystem is the default when omitted

In Kubernetes PVs/PVCs, `volumeMode` can be:

```yaml
volumeMode: Filesystem
```

or:

```yaml
volumeMode: Block
```

If `volumeMode` is omitted, the default is typically **Filesystem**. However, for clarity in teaching and handoffs, write it explicitly, especially when operating both modes in the same environment.

### 3.2. PVC requesting Filesystem

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-files
  namespace: storage-lab
spec:
  storageClassName: YOUR_APPROVED_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
```

This is an illustrative manifest — **do not apply as-is**: `YOUR_APPROVED_STORAGE_CLASS` must be replaced with a real, **verified** StorageClass. A 1Gi request may be below a provider's minimum provisionable size or subject to specific quotas/limits.

### 3.3. PVC requesting Block

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-raw
  namespace: storage-lab
spec:
  storageClassName: YOUR_APPROVED_RAW_BLOCK_CSI_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Block
  resources:
    requests:
      storage: 1Gi
```

Key prerequisites:

- The StorageClass/provisioner and CSI driver **must support raw block volumes**.
- The Node/kernel/runtime must allow exposing block devices.
- The backend must support a compatible volume type, capacity, topology, and access mode.
- The namespace/cluster must have sufficient permissions and quota to create the PVC.

A StorageClass that supports filesystem volumes does not automatically guarantee it also supports block. **Do not use the default StorageClass assuming raw block will work.**

### 3.4. volumeMode constraint during PVC ↔ PV binding

A PVC requesting `Block` must bind to a compatible `Block` PV. A PVC requesting `Filesystem` needs a compatible `Filesystem` PV. A mode mismatch prevents a PVC from binding to a candidate PV in statically provisioned setups or causes dynamic provisioning/driver errors.

Example of a mismatched intent:

```yaml
# PVC
spec:
  volumeMode: Block
  storageClassName: manual

# Candidate PV
spec:
  volumeMode: Filesystem
  storageClassName: manual
```

These snippets are illustrative only, **not two complete manifests**. A Block PVC **cannot match** a Filesystem PV simply because capacity, access mode, and class match.

### 3.5. You cannot "switch modes" by editing one line on a PVC holding data

If you have a filesystem PVC containing a database and want to switch to raw block:

1. This is a **data interface change**, not just changing a mount setting.
2. The application must support block-level layouts/formats; schemas, synchronization, and recovery differ.
3. The storage backend/CSI must support provisioning and attaching in the new mode.
4. You typically need to **create a new PVC in the target mode, take backups, and perform a verified migration** using application tools.
5. Never patch `spec.volumeMode` on a Bound PVC expecting kubelet to convert a filesystem to raw block without data loss.

Many PVC/PV fields are restricted from modification after binding; **do not try to bypass validation by editing the storage backend or Kubernetes API objects directly**. Plan migration, downtime or application-level dual-writes, snapshots/backups, and a rollback point.

## 4. Pod YAML: how does volumeMounts differ from volumeDevices?

Two similarly named API fields serve two different interfaces. A simple rule of thumb:

> **Filesystem PVC → `volumeMounts.mountPath`. Raw block PVC → `volumeDevices.devicePath`.**

### 4.1. Pod consuming a filesystem PVC

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: fs-consumer
  namespace: storage-lab
spec:
  restartPolicy: Never
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Filesystem volume:"
          ls -ld /data
          exec sleep 3600
      volumeMounts:
        - name: persistent-data
          mountPath: /data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: app-files
```

The Pod waits for PVC `app-files` in the **same namespace** to become ready. Once mounted, `/data` is a filesystem directory provided by CSI/kubelet. The container uses standard file utilities such as `ls`, `mkdir`, `stat`, `cp`, and filesystem APIs.

### 4.2. Pod consuming a raw block PVC

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: block-consumer
  namespace: storage-lab
spec:
  restartPolicy: Never
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          if [ -b /dev/app-data ]; then
            echo "A block device is present"
          else
            echo "Expected block device is missing" >&2
            exit 1
          fi
          ls -l /dev/app-data
          exec sleep 3600
      volumeDevices:
        - name: persistent-data
          devicePath: /dev/app-data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: app-raw
```

**Meaning:**

- `volumes[].name=persistent-data` links the Pod volume name to PVC `app-raw`.
- `volumeDevices[].name=persistent-data` tells the container it needs the device for that volume.
- `devicePath=/dev/app-data` is the **block device path inside the container**, not a directory.
- `[ -b /dev/app-data ]` checks metadata to verify the path is a block device; it **writes no data**.
- `ls -l` only inspects the device type and mode/ownership, without formatting or destroying data.

**This is a read-only example.** It does not prove the application has permission to open the device for writing, nor does it prove performance. If the CSI driver does not support block or Pod Security/Node runtime blocks exposing devices, the Pod can stay Pending/ContainerCreating with corresponding Events.

### 4.3. Do not swap the two fields

**Invalid for a Block PVC:**

```yaml
volumeMounts:
  - name: raw-data
    mountPath: /data
```

**Invalid for a Filesystem PVC:**

```yaml
volumeDevices:
  - name: files
    devicePath: /dev/data0
```

Kubelet/API validation and plugins cannot realize them as intended. Depending on version and validation stage, errors can appear during admission, scheduling, or mount/setup.

A volume is referenced through `volumeMounts` or `volumeDevices` matching its mode; **never mix both approaches on the same volume expecting automatic conversion**.

### 4.4. Mount paths mask existing image files

For filesystems:

```yaml
volumeMounts:
  - name: data
    mountPath: /opt/app/data
```

If the image already contains files in `/opt/app/data`, those contents are **hidden by the mounted filesystem** while the container runs. Kubernetes does not delete the image's files, but the application **cannot see the image contents at that path**.

Do not mount a PVC over `/etc`, `/bin`, or startup directories holding critical files without understanding the impact. For raw devices, `devicePath` must likewise avoid colliding with critical system device paths.

### 4.5. Multiple containers in one Pod

Two containers in the same Pod can mount the same filesystem PVC (subject to capabilities and access modes) at their respective paths, since they run on the same Node. Still, that **does not give the application automatic file locking or transaction coordination**.

With raw block, having multiple processes or containers open one block device for writing is especially risky. Only do so if the application/block stack explicitly supports **multi-writer/locking/clustered coordination** and the backend/driver permits it. A concurrent write bug can corrupt data even while both the Pod and PV show Running/Bound.

### 4.6. readOnly and write permissions

Do not assume any mount is read-only or read-write just from the PVC name. Actual permissions depend on:

- Read-only fields where supported by the API for filesystem/volume sources.
- Storage backend and CSI access capabilities.
- Filesystem mount options.
- Unix owner/mode/ACL/SELinux and security contexts.
- Runtime device permissions/cgroups for raw devices.
- Driver/platform-specific authorization mechanisms.

**`Block` mode does not automatically grant root privileges or write access to every device on the Node.** It only presents the permitted volume to the container per driver/runtime; actual permissions must still be verified.

## 5. CSI, StorageClass, and raw block support

### 5.1. Why is StorageClass important?

A `StorageClass` describes how a provisioner creates volumes for a storage profile (driver, parameters, default reclaim policy, binding mode, expansion support where declared). Conceptual example:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-csi
provisioner: csi.example.invalid
reclaimPolicy: Delete
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

**Do not apply this manifest:** `csi.example.invalid` is a dummy name with no real CSI driver. Use it only to recognize the fields:

- `provisioner`: who fulfills the volume provisioning request.
- `reclaimPolicy`: how the PV/backend is handled after the PVC is released in the applicable provisioning path.
- `volumeBindingMode`: when binding/provisioning occurs and whether Pod scheduling/topology is evaluated.
- `allowVolumeExpansion`: StorageClass permits PVC expansion requests when supported by driver/backend.

**There is no universal `"supportsRawBlock: true"` flag on StorageClass** in the standard API. Block capability depends on the CSI driver/backend and deployment configuration, typically documented by the vendor/version and confirmed via cluster testing.

### 5.2. CSI volume capabilities: mount and block

Conceptually in CSI, a volume can be published with either **mount** or **block** capabilities, combined with the access modes advertised/supported by the driver. Kubernetes uses this information alongside attach/stage/publish steps to set up the Pod interface.

```text
PVC volumeMode=Filesystem
  -> requests volume with mount-filesystem interface
  -> corresponding CSI node operations
  -> Pod volumeMounts

PVC volumeMode=Block
  -> requests raw block capability
  -> corresponding CSI node operations
  -> Pod volumeDevices
```

If the driver does not support the requested mode, failures may surface during **provisioning, attach, or node publish** depending on the provider. A `Pending` PVC is not the only symptom; a PVC can become `Bound` yet the Pod still fails if the Node plugin or runtime fails.

### 5.3. Static PV or dynamic provisioning?

**Dynamic:** the PVC requests storage; the external CSI provisioner creates the backend volume and PV (per StorageClass and binding mode) when conditions are met.

**Static:** an administrator creates a PV representing an existing backend volume, and a compatible PVC binds to that PV.

In either case, attributes like **volumeMode, capacity, accessModes, storageClass, selector/volumeName, and topology** must be compatible under binding rules.

Creating a static raw block PV is a **high-risk operation** if pointed at the wrong device/volumeHandle; valid PV metadata does not guarantee the target holds data you are permitted to write. This lesson does not ask you to create a static PV pointing to a real disk.

### 5.4. Static PV example — for reading comprehension only

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: example-static-raw-pv
spec:
  capacity:
    storage: 10Gi
  volumeMode: Block
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: manual-raw
  csi:
    driver: csi.example.invalid
    volumeHandle: DO_NOT_APPLY_EXAMPLE_HANDLE
```

**Do not apply:** this is a PV skeleton with a dummy driver/handle. Real disk targets and credentials are intentionally omitted to avoid accidental operations. Creating a real static PV requires consulting the CSI provider and verifying volume handles, topology, reclaim policies, and permissions.

### 5.5. volumeBindingMode: Immediate or WaitForFirstConsumer

| Binding mode | Concept | Key takeaway |
|---|---|---|
| `Immediate` | Binds/provisions as soon as the PVC is created (when possible) | Can provision the volume before knowing which Node/zone the Pod will actually run in |
| `WaitForFirstConsumer` | Delays binding/provisioning until a consumer Pod exists, evaluating scheduling/topology | A `Pending` PVC **is not necessarily an error** when no consumer exists yet |

For zone-specific volumes, the Kubernetes scheduler coordinates with volume binding to avoid provisioning a volume where the Pod cannot run. This matters equally for both Filesystem and Block; **`volumeMode` does not replace topology constraints**.

Do not use `spec.nodeName` to force a Pod onto a Node just to "help the PVC bind" when the StorageClass uses `WaitForFirstConsumer`; bypassing the scheduler can keep the PVC stuck Pending. When Node placement constraints are needed, prefer valid node affinity/selectors and account for PV topology.

### 5.6. Access modes are a separate axis

Common values:

| Access mode | Meaning at PV/PVC level | Notes |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by **one Node** at a time per backend capability | Does not mean a single Pod; multiple Pods on the **same Node** can still access it |
| `ReadOnlyMany` (ROX) | Can be mounted read-only from multiple Nodes if backend supports | Does not replace Unix/app permissions |
| `ReadWriteMany` (RWX) | Can be mounted read-write from multiple Nodes if backend supports | Does not prove concurrent writes are application-safe |
| `ReadWriteOncePod` (RWOP) | A single Pod can use the PVC per supported semantics | Requires compatible driver/CSI/version; do not assume for all backends |

**There is no inherent mapping** such as "RWO = filesystem" or "RWX = raw block." Access mode describes the **access pattern**, while `volumeMode` describes the **presented interface**. Actual supported combinations depend on the driver and backend.

Modes belong to scheduling/attach/mount semantics and do not replace auth/permissions, transactions, locks, fencing, split-brain prevention, or data protection when two applications write concurrently.

### 5.7. Driver capabilities and cluster permissions

Before requesting raw block, ask the platform team:

1. Which CSI driver manages this StorageClass?
2. Do the driver and its current version support raw `Block` through Kubernetes/CSI?
3. Is the backing store a local disk, cloud volume, SAN, or replicated device?
4. Which OSes and Node architectures are supported?
5. What are the valid access modes? Is RWOP supported?
6. Does the volume support snapshots, clones, and expansion?
7. Are there zone/Node topology constraints or attach limits?
8. Are device permissions, non-root containers, and Pod Security satisfied?
9. What are the encryption, backup/recovery, and reclaim policies?
10. Is there a test cluster to verify `volumeDevices` before moving to production?

Do not request `cluster-admin` just to check capabilities; when sensitive infrastructure details are restricted, application teams should obtain answers from the platform team via documentation or runbooks.

## 6. Filesystem setup: formatting, mounting, fsType, and existing data

### 6.1. When is a filesystem created?

With a block-backed volume and a `Filesystem` PVC, depending on the plugin/kubelet:

- If the volume is new/empty and needs a filesystem, the volume management layer can **format it on first use** with a supported `fsType`.
- The filesystem is then mounted at the Node/kubelet path and published into the container.
- Across subsequent Pod recreations and remounts, the system normally **does not reformat an existing filesystem containing data**.

**Never rely on this general behavior to attach an unfamiliar disk in production:** if the driver misidentifies it, points to the wrong device, or hits a configuration incompatibility, data loss remains possible. Use only backends/PVCs you own, verify provider docs, and maintain backups.

### 6.2. What is fsType, and how does it differ from volumeMode?

`volumeMode: Filesystem` specifies **the interface must be mounted as a filesystem**. `fsType` specifies the **filesystem type** such as ext4 or XFS when the backend/driver lets you choose.

With CSI, filesystem type can be configured via CSI volume attributes, StorageClass parameters, or supported driver-specific fields. **There is no standard `PVC.spec.fsType` field you can arbitrarily change for every CSI driver.**

A raw block PVC does not ask Kubernetes to create ext4/XFS on the device. If your application needs ext4 for standard files, pick a Filesystem PVC rather than manually formatting a raw block inside a container, unless a separately reviewed architectural requirement dictates otherwise.

### 6.3. Mount options do not equal block mode

A filesystem can support mount options such as `noatime` or `ro` per backend/configuration. Those options differ from `volumeMode`. A filesystem mounted `readOnly` is still a **filesystem volume**, not a raw device.

StorageClass/PV `mountOptions` are not supported uniformly across all plugins; invalid mount options can cause Pod mounts to fail. Configure them via vendor guidance and tested change workflows.

### 6.4. Filesystem permissions and fsGroup

A non-root app writing to a filesystem PVC can encounter:

```text
Permission denied: /data/app.db
```

Factors to inspect:

- Container `runAsUser`/`runAsGroup`.
- Existing owner/mode/ACL/SELinux on the filesystem and files.
- `fsGroup` and `fsGroupChangePolicy` where supported by CSI/runtime.
- Read-only mounts or Pod security context.
- How the storage driver supports delegated `fsGroup`/ownership.

PodSpec snippet:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
```

This snippet **does not guarantee** every driver automatically updates permissions on every file; behavior depends on capabilities, policies, and the driver. On large volumes, recursive ownership changes can slow down mounts and startup. Never run `chmod -R 777 /data` as a "quick fix" in production.

### 6.5. Raw block permissions differ from filesystem permissions

A raw block path is a **device node**, not a filesystem root directory. Device access permissions depend on the runtime, CSI driver, Node setup, and Unix device ownership/cgroups.

**Do not assume `fsGroup` always solves raw block write permissions** just because it helps with some filesystem volumes. In some environments, non-root containers cannot open devices if policies/cgroups disallow it; you need a vendor-supported driver/runtime configuration. Never enable `privileged: true` to bypass restrictions without security approval.

### 6.6. What if the application runs as root?

Running as root may bypass certain Unix permission checks, yet **it is not a good default**. Raw block devices are especially dangerous because an application can overwrite critical sectors directly. Pod Security standards, seccomp, AppArmor/SELinux, and capability restrictions must still be respected.

The lab practice only **reads device metadata**; it does not require privileged configuration or `hostPath` to access host drives.

## 7. Scheduling, attach, and Pod lifecycle

### 7.1. PVC Bound does not mean the Pod can use the volume

A typical state progression:

```text
PVC is created
  ↓
Provisioner or PV binder handles the request
  ↓
PVC Bound to a matching PV
  ↓
Scheduler picks a Node satisfying Pod + storage topology
  ↓
Attach volume to Node if required by backend
  ↓
CSI NodeStage/NodePublish, mount or expose block
  ↓
Container starts with directory/device
```

Depending on `volumeBindingMode`, binding/provisioning can be delayed until a consumer exists; the actual sequence is not always strictly linear. Key takeaways:

- `PVC Bound` reflects **API/storage binding only**, not that the mount/device works inside the container.
- `Pod Pending` can indicate scheduling constraints or an unbound PVC.
- Prolonged `Pod ContainerCreating` can indicate attach/stage/publish/mount errors.
- `Pod Running` with app I/O errors still requires checking filesystems, permissions, app logic, and the backend.

### 7.2. PV node affinity and availability zones

A disk provisioned in availability zone A cannot necessarily attach to a Node in zone B. With static local PVs, PV `nodeAffinity` is an especially strict constraint.

```text
Pod wants Node B
  AND
PV is usable only on Node/zone A
  =>
Scheduler finds no valid placement
```

Note that **neither Filesystem nor Block `volumeMode` removes locality constraints**. Raw block does not mean "accessible directly from every Node."

### 7.3. Multi-Attach errors and ReadWriteOnce

When an RWO PVC is attached to Node A, a new Pod scheduled on Node B can report:

```text
Multi-Attach error for volume ...
```

This alone does not prove the PV is broken; the backend may allow only one Node to attach read-write at a time. This commonly happens during Deployment rollouts, rescheduling, or Node failures:

- The old Pod has not released the volume yet.
- Detachment from the old Node is incomplete.
- The new Pod was scheduled onto another Node.
- The storage controller/CSI is waiting for a valid attach transition.

**Never force-detach from the cloud console or delete Pods with `--force --grace-period=0` just to clear the error.** If the old Node is still writing, data corruption or split-brain can occur. Follow fencing runbooks, verify workloads, and coordinate attach state with the storage team.

### 7.4. RWO does not mean a single Pod

RWO permits read-write access from **one Node**, and multiple Pods on the same Node can use the PVC when backend/driver conditions allow. This differs from `ReadWriteOncePod`, which targets **a single Pod** on supported CSI environments.

Do not use RWO as an "application lock." If strictly one writer is needed, evaluate:

1. Workload controller design and replica count.
2. RWOP if appropriately supported.
3. Proper fencing, leases, and leader election.
4. Application-level database locks and transactions.
5. Access controls and recovery backups.

### 7.5. Deployment and StatefulSet

Deployments fit many stateless workloads. If a Deployment uses **a single shared RWO PVC** with multiple replicas, rollouts or multi-Node scheduling can trigger attach conflicts or concurrent writes. Topology exceptions exist, yet RWO should never be treated as an automatic multi-writer database setup.

StatefulSets provide `volumeClaimTemplates` so each ordinal gets a dedicated PVC:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: sample-db
  namespace: storage-lab
spec:
  serviceName: sample-db-headless
  replicas: 2
  selector:
    matchLabels:
      app: sample-db
  template:
    metadata:
      labels:
        app: sample-db
    spec:
      containers:
        - name: database
          image: example.invalid/db:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/example
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        storageClassName: YOUR_APPROVED_STORAGE_CLASS
        accessModes:
          - ReadWriteOnce
        volumeMode: Filesystem
        resources:
          requests:
            storage: 10Gi
```

**Do not apply this illustrative manifest**: image, StorageClass, and headless Service are omitted. The key point is that each Pod ordinal gets its own PVC named `data-sample-db-0` and `data-sample-db-1` by naming convention.

For raw block, a specialized StatefulSet can use `volumeDevices` with a `volumeMode: Block` PVC template if supported by the app and driver; **do not switch a filesystem database to raw block** merely because StatefulSet supports PVC templates.

### 7.6. Scaling down or deleting a StatefulSet does not equal deleting PVCs

Depending on the StatefulSet's PVC retention policy, PVCs can be kept or deleted across scale-down/deletion events. The StorageClass/PV also has its own `reclaimPolicy` once a PVC is deleted.

**Do not assume deleting a controller definitely deletes data, nor that data definitely stays untouched.** Check:

- StatefulSet `persistentVolumeClaimRetentionPolicy` if configured/supported.
- Remaining PVCs after scale-down/deletion.
- `PersistentVolume.reclaimPolicy` and driver cleanup semantics.
- Snapshots/backups and actual backend volume lifecycle.

When practicing, never delete real StatefulSets or PVCs to test retention. Labs must use only test data and strictly respect ownership boundaries.

## 8. Choosing filesystem or raw block based on application needs

### 8.1. Do not assume raw block is always faster

A common myth is that "skipping the filesystem always increases IOPS." In reality:

- Filesystems provide page caching, metadata management, journaling, read-ahead, and extensive I/O optimizations.
- Raw block removes **one abstraction layer**, forcing the application to properly handle buffering/caching, alignment, concurrency, flushes/barriers, and durability itself.
- Throughput, latency, and IOPS depend on the backend, CSI, kernel, filesystem, block size, queue depth, page cache, and workload pattern.
- Running raw benchmarks without ensuring the target volume is authorized for destructive writes can destroy data; benchmarking with writes against production devices is unacceptable.

If an application works with normal files (images, logs, standard SQLite/PostgreSQL/MySQL setups), a **Filesystem PVC is usually the right choice**. Choose raw block only when the application is **explicitly designed and tested** to use block devices directly.

### 8.2. When a filesystem fits

Common scenarios:

- Web applications storing user uploads in directories.
- Databases using a data directory per vendor documentation.
- Jobs generating output files, checkpoints, or artifacts that must outlive Pods.
- Apps needing directories, file paths, Unix permissions, file locking, or file-based backup tools.
- Workloads deployed straightforwardly via `volumeMounts` and appropriate `fsGroup`.

Do not turn a filesystem PVC into a **centralized log store** when the platform provides a proper logging pipeline; persistent storage should be driven by data requirements, retention, and operational needs.

### 8.3. When raw block has a valid rationale

Raw block can fit specialized software:

- A storage engine with its **own block allocator and on-disk format**, officially supported.
- An application/VM subsystem that architecturally requires direct block devices.
- A specialized database/storage system actively managing block layout and recovery.
- A workload avoiding filesystem overhead for technical reasons **proven via benchmarks on a dedicated test volume**.

**Do not assume every database supports raw devices.** Many popular databases require filesystem paths or block devices formatted/mounted by another layer; if the vendor only supports a data directory, a raw block PVC is the wrong interface.

### 8.4. Decision matrix

| Question | Filesystem usually fits | Raw block may fit |
|---|---|---|
| Does the app use file paths/directories? | **Yes** | Not directly |
| Does the app understand block offsets, alignment, barriers? | No low-level management needed | **Must know** or use a compatible block engine |
| Need to copy/restore individual files with standard tools? | Usually convenient | Requires tools aware of the data format |
| Need file ACLs/`fsGroup` permissions? | Common driver mechanisms exist | Device/runtime permissions differ |
| Must CSI support block? | Not required for filesystem | **Mandatory** |
| Is data protected if Pod is lost? | Depends on PVC/backend | Also depends on PVC/backend |
| Need high IOPS/low latency? | Needs benchmarking and tuning | Also needs benchmarking; not automatically better |
| Does app handle writer coordination? | Needed for multi-writer | Especially critical for block multi-writer |
| Risk of accidental format/write commands? | High if targeting the wrong volume | **Very high** because sectors are written directly |

### 8.5. Latency and consistency requirements

Any decision to adopt raw block must be **quantified**: workload read/write sizes, random/sequential patterns, `fsync` frequency, tail latency, I/O depth, CPU overhead, and transaction semantics. Without measurements and a support matrix, raw block may simply add risk.

For example, an application requiring durability once it returns HTTP 200 must issue flush/sync calls via the appropriate API and handle backend errors regardless of Filesystem or Block. **Never assume every write is durable merely because the volume is a PVC.**

## 9. Measuring capacity and performance: use the right tools

### 9.1. Filesystem: df, du, and caveats

Inside a filesystem PVC container:

```bash
df -h /data
du -sh /data
ls -la /data
```

These read-only commands report:

- `df`: mounted filesystem capacity and used space per the filesystem.
- `du`: total size of traversable files/directories under the path.
- `ls`: files and permissions.

`df` and `du` can disagree due to filesystem metadata, open-but-deleted files, sparse files, snapshots, or backend mechanisms. Do not assume every file inside a PVC accounts identically to a local drive.

### 9.2. Raw block: no filesystem to measure with du

On a raw block path `/dev/app-data`:

- `ls -l /dev/app-data` inspects the device node and permissions.
- `test -b /dev/app-data` verifies the device type.
- If the image includes suitable tools and permissions: `blockdev --getsize64 /dev/app-data` or `lsblk` can read size metadata. **Not every image includes these tools.**
- Capacity metadata on the PVC/PV is another source of information, cross-checked against CSI/backend.

**Never use `du -sh /dev/app-data` to infer how much data the application is storing.** A block device has no concept of "which file occupies how much space" without a filesystem or application metadata layout.

### 9.3. Raw device benchmarks can destroy data

The following commands are **DANGEROUS — DO NOT RUN**:

```bash
# FORBIDDEN as a test: overwrites the beginning of the block device.
dd if=/dev/zero of=/dev/app-data bs=1M count=4

# FORBIDDEN on any volume containing data:
mkfs.ext4 /dev/app-data
```

Both commands can destroy volume metadata and data; they are shown **strictly as warning examples**. Do not run them in the lab unless you have a dedicated procedure creating a disposable volume authorized for destruction and understand all impacts.

Proper benchmarking requires a **new, empty test volume not attached to any active app**, device-aware tools, and a cleanup plan. This lesson only inspects metadata and performs no write benchmarks.

### 9.4. Storage metrics and filesystem stats

Some CSI drivers support `NodeGetVolumeStats` and Kubernetes metrics such as:

```text
kubelet_volume_stats_capacity_bytes
kubelet_volume_stats_available_bytes
kubelet_volume_stats_used_bytes
```

However, support, accuracy, and semantics **depend on the volume/driver and `volumeMode`**. For raw block, filesystem used/available bytes do not carry the same meaning because there is no filesystem metadata; a driver may report device capacity without knowing how many logical blocks the application has consumed.

Do not claim "no metrics = PVC is using zero space." Track backend-specific disk/IOPS/latency and application telemetry as needed.

### 9.5. Alerting design

| Filesystem | Raw block |
|---|---|
| Filesystem free space, inode usage, read-only remounts | Device capacity, I/O latency/errors, app-specific free-block accounting |
| `df`, filesystem metrics, app files | Block device metadata, CSI/backend stats, app format metadata |
| File permission/ownership problems | Device permission/runtime/driver problems |
| Inode exhaustion, filesystem corruption | App block layout corruption, bad sectors/backend I/O, partition metadata if any |

**Both** require monitoring PVC binding, CSI health, backend quotas/costs, node attach limits, backups, and restore drills.

## 10. Expanding capacity: filesystem growth vs. raw capacity

### 10.1. PVC expansion does not switch volumeMode

A StorageClass with `allowVolumeExpansion: true` can allow users to increase PVC size per driver/backend capability:

```yaml
spec:
  resources:
    requests:
      storage: 20Gi
```

This is a **PVC snippet** illustrating the field, not an approved patch. The new requested size must comply with quotas, backend limits, and StorageClass policies. Kubernetes normally supports **expanding** volumes when eligible, and **does not support arbitrary shrinking** of PVCs/backends merely by lowering the number.

**Changing capacity does not convert Filesystem to Block**, does not change access modes, and does not repair application data.

### 10.2. Filesystem expansion has two layers

Growing a filesystem PVC on a block backend may require:

1. **Controller/backend expansion:** increasing the device/volume capacity.
2. **Node/filesystem expansion:** making the filesystem recognize the new space, depending on filesystem, driver, and mount state.

On supporting drivers/filesystems, expansion can happen while the volume is in use. In other cases, a remount, Pod restart, or extra step is required. **Never restart a production database Pod without consulting a filesystem expansion runbook.**

Check `kubectl describe pvc`, PVC conditions/events, and actual filesystem size (`df -h /data`) after completion. An increased PVC spec alone does not guarantee the filesystem or app sees the new capacity immediately.

### 10.3. Raw block expansion carries distinct responsibilities

For raw block:

- The backend can increase the device's byte/block count.
- The container/device layer must observe the new size per implementation.
- The application or storage engine must **recognize and utilize** the additional capacity if its on-disk format requires it.
- If the raw device holds an application-created partition table or filesystem, you must manage resizing **at the application/OS layer**; Kubernetes does not manage that layout for you.

Never run `growpart`, `parted`, `resize2fs`, or block-writing tools without verifying the real device and vendor procedures. Such operations can cause corruption if applied to the wrong device or while an application is actively writing.

### 10.4. States when expansion fails

Symptoms may include:

- PVC request increased while capacity/status remains unchanged.
- PVC/Events report quota errors or lack of backend support.
- Pod fails to mount after backend resize.
- Filesystem has not picked up the extra space.
- Raw application still reports no free blocks even though the block device grew.

Diagnostic order:

1. Verify the right PVC/StorageClass/PV for the volume.
2. Inspect Events, conditions, and CSI controller/node logs within permissions.
3. Compare backend capacity with PVC status.
4. For Filesystem: inspect the mounted filesystem and `df` output.
5. For Block: inspect read-only device capacity and application metadata.
6. Perform manual resize/repair steps only when vendor-approved, with backups and rollback ready.

## 11. Snapshots, backups, and recovery: data must be consistent

### 11.1. VolumeSnapshot alone is not a complete backup

In clusters with the **CSI snapshot controller and driver snapshot support**, a `VolumeSnapshot` resource can request a backend snapshot using a matching `VolumeSnapshotClass`. However:

- Not all CSI drivers/StorageClasses support snapshots.
- A snapshot is usually a **point-in-time image of the volume/block**, which does not mean the application flushed all buffers or transactions.
- Snapshots may depend on the same backend and **do not replace copies stored in another failure domain**.
- Lifecycle, retention, encryption, cost, and restore behavior depend on the provider.

**For both Filesystem and raw Block, snapshots do not automatically guarantee application-consistent backups.** Databases require checkpoints, quiescing, WAL/redo log handling, transaction consistency, and restore drills per application documentation.

### 11.2. Distinguishing crash-consistent and application-consistent

| Type | Meaning | Risk if misunderstood |
|---|---|---|
| Crash-consistent | Image equivalent to disk state at an abrupt crash per backend mechanism | May miss buffered writes; requires journal/WAL recovery |
| Filesystem-consistent | Filesystem metadata/state handled via supported freeze/flush tools | Still does not guarantee multi-volume transaction logic |
| Application-consistent | Application is quiesced/checkpointed/backed up consistently | Requires app coordination during snapshot/backup |

For databases keeping data files and WAL on **multiple PVCs**, snapshotting each volume at slightly different times can yield **mutually inconsistent** snapshots. You need application-aware backups or group-consistent snapshots where supported, paired with recovery tests.

### 11.3. Filesystems have file-based backup options

Filesystem PVCs can work well with:

- Application backups (database dumps/logical backups).
- Coordinated physical backups with WAL archiving.
- File-level backups with permissions, exclusions, and incremental policies.
- CSI/provider volume snapshots where supported.

**Copying a directory while an app actively writes to it** with a simple copy command does not ensure a consistent backup. For databases in particular, use vendor tools and workflows.

### 11.4. Raw block usually requires block-aware/application-aware backups

A raw device has no regular directory tree where `tar /dev/app-data` serves as a file backup. Backups may require:

- Backend/CSI snapshots paired with application workflows.
- Authorized block-level replication/copying with proper quiescing.
- Native backup/restore tools built into the storage engine using the raw device.
- Encryption, checksums, integrity verification, and restore validation.

Reading an entire device can be huge and may expose **sensitive data or previously used sectors**. Never dump block devices into logs, tickets, or uncontrolled temporary files. This lesson provides no commands to read whole devices or write sectors.

### 11.5. PV reclaimPolicy: Retain and Delete

| Reclaim policy | When PVC is deleted | Consequences to verify |
|---|---|---|
| `Delete` | Provisioner/controller may delete the PV and underlying storage asset per driver workflow | **Data can be permanently deleted** or governed by provider retention |
| `Retain` | PV/backend asset is kept for manual handling per workflow | PV may enter `Released`, not automatically safe to bind a new claim |

This policy can be set on the PV or inherited from the StorageClass during provisioning. **Never confuse deleting a Pod with deleting a PVC**, and **never assume deleting a PVC is harmless just because you deleted the app beforehand**.

### 11.6. When restoring from a snapshot into a new PVC

A safe procedure should verify:

1. CSI snapshot driver/version and restore permissions.
2. Compatible StorageClass, `volumeMode`, `accessModes`, and capacity.
3. Application quiesce/backup consistency.
4. PVC/PV/Node topology and encryption keys.
5. Filesystem integrity or block layout required by the app.
6. Testing the app reading the restored data and replaying recovery/WAL.
7. Never mounting the same data read-write into two engines simultaneously without fencing/coordination.

**Do not convert a Filesystem snapshot into raw Block merely by changing `volumeMode`.** Depending on the driver, snapshot/restore modes are constrained; changing formats requires explicit migration logic.

### 11.7. A real recovery plan

A resilient system must answer:

- **RPO:** how much data loss is acceptable at most?
- **RTO:** how long at most can service restoration take?
- Where and in which failure domain are backups/snapshots stored?
- Who is authorized to restore and delete resources?
- Are backup integrity/checksums and restore drills verified periodically?
- Will Secrets/encryption keys still be available after an outage?
- Does every volume have an assigned cleanup and cost owner?

Choosing raw or filesystem **does not replace** answering these questions.

## 12. Security and data integrity

### 12.1. Risk profile when exposing devices

Raw block gives an application access below the filesystem layer. If an application or tool writes to the wrong offset, it can corrupt the entire data structure; if a reused volume is not wiped properly, old data may be exposed depending on the backend.

Points to evaluate:

- Is the PVC truly new/empty and dedicated to this workload?
- Does the backend support secure erase/sanitization upon reallocation?
- How are encryption at rest, in transit, and key management handled?
- Are root/privileged/capability rights and device access restricted?
- Are Node/CSI credentials isolated from applications?
- Which Pods/ServiceAccounts are allowed to create or mount PVCs?
- Are data access, attachments, and object changes audited?

### 12.2. Do not use hostPath to simulate a raw PVC

Dangerous example:

```yaml
# DO NOT use in lab: exposes a host device directly into a Pod.
volumes:
  - name: host-disk
    hostPath:
      path: /dev/sdb
```

This is not a safe substitute for `volumeMode: Block`. Direct access to a host device can corrupt the Node's filesystems/volumes or other workloads and bypasses storage lifecycle/CSI controls. **Never create a privileged Pod with `hostPath /dev`** to "test Block" when CSI lacks support.

### 12.3. Restricting Kubernetes and runtime permissions

RBAC and admission policies should restrict:

- Creating PVCs targeting sensitive or expensive StorageClasses.
- Creating PVs or modifying static PV/CSI `volumeHandle` values.
- Creating privileged Pods, `hostPath`, or `hostNetwork`.
- Modifying StorageClasses, CSI driver settings, and admission policies.
- Deleting PVCs/PVs, snapshots, and decryption keys.

PodSecurity/admission/CSI permissions may block raw block Pods; **do not disable them just to get a lab "Running."** If a legitimate workload needs raw devices, follow a justified, tightly scoped exception process.

### 12.4. A shared volume does not automatically provide isolation

Two applications permitted to mount the same volume can read/write the same data per access mode and backend. Filesystem permissions reduce risk depending on ownership/ACL/UID; raw block normally has no *per-file* access control inside the device.

If multiple tenants need isolated data, prefer separate PVCs/backends, separate encryption keys, namespaces/RBAC, and platform isolation checks. **Do not treat a PVC within a namespace as an automatic ACL between containers.**

### 12.5. Do not print sensitive data into logs while debugging

On filesystems, avoid printing database contents, tokens, or user uploads into `kubectl logs`. On raw block, **never hex-dump sectors** into terminals or tickets: even the first few kilobytes can contain superblocks, metadata, or sensitive payloads.

The lab check uses only `test -b` and `ls -l`, **never reading payload bytes**. If forensic data collection is mandatory during an incident, use authorized tooling, permissions, encryption, and retention controls.

## 13. Conditional lab: filesystem PVC and raw block PVC

The lab is split into **two independent tracks** so learners are not forced to have a raw-block-capable CSI driver:

- **Track A — Filesystem:** create a PVC on a filesystem-capable StorageClass, mount it in a Pod, write **one small marker file on a brand-new lab volume**, then delete and recreate **only the Pod** to verify the data remains on the PVC.
- **Track B — Raw Block:** perform only if the platform team confirmed the CSI driver and StorageClass support `volumeMode: Block`. The Pod receives a device node; you **inspect only device type and metadata** — never formatting, writing, or reading data sectors.

**Do not run Track B on default kind if its StorageClass does not support raw block.** A `Block` PVC failing to bind or mount in a cluster without raw driver support is a valid diagnostic finding, not a reason to attach `hostPath /dev`.

### 13.1. Objectives and ownership scope

Planned resource names:

```text
Dedicated kind cluster for Track A: volume-mode-lab
kind context:                       kind-volume-mode-lab
Namespace:                          volume-mode-lab

Filesystem PVC:                     fs-demo
Filesystem Pod:                     fs-inspect
Filesystem mountPath:               /data

Raw block PVC (optional):           raw-demo
Raw block Pod (optional):           raw-inspect
Raw devicePath:                     /dev/lab-block
```

Rules:

1. Use only **your own cluster/namespace**, never production.
2. Create only **new, empty PVCs with dedicated names**; never point to PVs holding existing application data.
3. Verify StorageClass, quotas, reclaim policy, and cost before provisioning.
4. Track A writes a small marker; Track B must **never write to the raw block**.
5. If the StorageClass uses `WaitForFirstConsumer`, **PVC Pending before a consumer Pod exists can be normal**.
6. During cleanup, deleting a PVC can **permanently delete** the backend volume per reclaim policy; clean up only disposable lab resources.

### 13.2. Prepare the Track A environment

Requires `kubectl`, `kind`, a kind-supported container engine, and ability to pull `busybox:1.36`.

```bash
kubectl version --client
kind version
kind get clusters
```

If cluster `volume-mode-lab` **does not exist yet** and you are authorized to create it:

```bash
kind create cluster --name volume-mode-lab

kubectl config get-contexts
kubectl --context kind-volume-mode-lab cluster-info
kubectl --context kind-volume-mode-lab get nodes -o wide
```

If a cluster with the same name already exists and you are **unsure of ownership**, pick another name and update the context across all commands. Never run `kind delete cluster` to reclaim a name.

**Next prerequisite:** the cluster needs a StorageClass/provisioner for filesystem PVCs. Some kind versions include a default StorageClass, yet **never rely on that before checking**.

### 13.3. Inventory StorageClasses and CSI before choosing

```bash
kubectl --context kind-volume-mode-lab get storageclasses -o wide

kubectl --context kind-volume-mode-lab get csidrivers

kubectl --context kind-volume-mode-lab get nodes -o wide
```

Identify:

- StorageClass names, provisioners, and whether one is marked default.
- `volumeBindingMode` (`Immediate` or `WaitForFirstConsumer`).
- `reclaimPolicy` for dynamic storage.
- `allowVolumeExpansion` if exploring later.
- Whether the StorageClass is local-path/host-local or a network/cloud CSI backend; this determines what happens if a Node is lost.

**If no suitable StorageClass exists**, stop Track A here or switch to a prepared lab cluster. Never install a provisioner into a shared cluster yourself.

**Do not treat the existence of a `CSIDriver` object as proof that the driver supports raw Block.** Verify capabilities/documentation and test appropriately; a StorageClass does not necessarily support both modes.

### 13.4. Create the namespace

```bash
kubectl --context kind-volume-mode-lab get namespace volume-mode-lab
```

Only when it returns `NotFound` as expected on your own cluster:

```bash
kubectl --context kind-volume-mode-lab create namespace volume-mode-lab
```

If the namespace already holds someone else's resources, choose another name and update **all** `metadata.namespace` fields and commands; never delete a shared namespace.

### 13.5. Filesystem PVC manifest

Save locally as `fs-pvc.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: fs-demo
  namespace: volume-mode-lab
  labels:
    app.kubernetes.io/part-of: volume-mode-lab
spec:
  storageClassName: YOUR_APPROVED_FILESYSTEM_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 1Gi
```

**Replace `YOUR_APPROVED_FILESYSTEM_CLASS`** with a verified name from `kubectl get storageclass`. Do not apply the placeholder. If the backend requires a minimum size larger than 1Gi, **adjust only within lab quota/budget limits** after checking.

If you want to use an existing default StorageClass, you could omit `storageClassName`; however, to make the lab reproducible, **specify the exact name and record it**. Never assume a Filesystem class also supports raw block.

### 13.6. Filesystem Pod manifest

Save `fs-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: fs-inspect
  namespace: volume-mode-lab
  labels:
    app: fs-inspect
    app.kubernetes.io/part-of: volume-mode-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Filesystem directory:"
          ls -ld /data
          if [ ! -e /data/lab-marker.txt ]; then
            printf 'This is a disposable filesystem PVC lab marker.\n' > /data/lab-marker.txt
          fi
          echo "Marker:"
          cat /data/lab-marker.txt
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: fs-demo
```

The Pod runs BusyBox to write exactly **one marker** to the newly created PVC. This is not a benchmark, does not format devices, and does not touch old data. **Use only a new, disposable claim**; if a PVC already holds someone else's data or collides in name, stop immediately.

The image's default user may allow writing in the lab, whereas production requires non-root users and proper permissions per §6. If you encounter `Permission denied`, **never enable `privileged` or `chmod 777`**; inspect Events/ownership and consult the platform team.

### 13.7. Dry-run, diff, and apply Filesystem

Verify:

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply --dry-run=server -f fs-pvc.yaml -o name

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply --dry-run=server -f fs-pod.yaml -o name

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  diff -f fs-pvc.yaml

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  diff -f fs-pod.yaml
```

`kubectl diff` may return exit code 1 when differences exist. Dry-run **does not provision volumes, attach/mount, or prove data persistence**.

Only after verifying the right context and namespace:

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply -f fs-pvc.yaml

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  get pvc fs-demo -o wide

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply -f fs-pod.yaml

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  wait --for=condition=Ready pod/fs-inspect --timeout=180s

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  get pvc,pod -o wide
```

If the StorageClass uses `WaitForFirstConsumer`, the PVC staying `Pending` before applying the Pod is normal; the scheduler will evaluate the consumer Pod to pick topology/provisioning. On timeout, inspect `describe pvc/pod` instead of creating more new PVCs.

### 13.8. Inspect the filesystem inside the Pod

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  logs pod/fs-inspect

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  exec fs-inspect -- ls -la /data

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  exec fs-inspect -- cat /data/lab-marker.txt

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  exec fs-inspect -- df -h /data
```

Verify:

- `/data` is a filesystem directory.
- `/data/lab-marker.txt` contains the lab string created earlier.
- `df -h /data` reports filesystem info if the tool is available and the backend reports it.
- No indication the Pod mounted an unintended non-lab PVC.

Cross-check:

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  get pvc fs-demo \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.volumeMode}{"\t"}{.status.phase}{"\t"}{.spec.volumeName}{"\n"}'

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  describe pvc fs-demo
```

`PVC Bound` indicates Kubernetes bound the claim to a PV; the file check inside the Pod proves the application can use the filesystem path in the **tested flow**.

### 13.9. Test persistence across Pod lifecycle without deleting the PVC

**Only with the lab namespace marker data**:

```bash
# Delete only the test Pod, keeping PVC fs-demo.
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  delete -f fs-pod.yaml --wait=true

# Recreate the Pod with the same claim.
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  apply -f fs-pod.yaml

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  wait --for=condition=Ready pod/fs-inspect --timeout=180s

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  exec fs-inspect -- cat /data/lab-marker.txt
```

If the marker file persists, you have proven **for this lab volume and backend** that filesystem PVC data survives Pod replacement. It **does not prove the whole system survives disk/Node/zone loss or has backups**.

**Important:** Never delete the PVC to "test persistence" — with `reclaimPolicy: Delete`, that can delete the underlying storage. Do not test by deleting the Node or deleting the kind cluster before checking results.

### 13.10. Track B: verify a dedicated raw block environment

Perform only if you have a **lab cluster prepared with raw Block CSI**, access permissions, and confirmation of:

1. The specific StorageClass/provisioner supports `volumeMode: Block`.
2. Newly created resources are disposable and never point to devices with real data.
3. `ReadWriteOnce` and the requested size are supported by the driver.
4. Pod Security/Node runtime permits `volumeDevices` within the lab scope.
5. Approved quota/budget and cleanup mechanisms exist.
6. Backend support contact is available if attach/provisioning fails.

**Do not run Track B on default kind if the StorageClass lacks raw block support.** Never use `hostPath` or manual privileged Pods as a workaround.

### 13.11. Raw block PVC manifest — only when verified

On the **dedicated raw-CSI-verified context**, first verify whether the lab namespace exists and belongs to you:

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> get namespace volume-mode-lab

# Run only if the Namespace does not exist and you are authorized to create it:
kubectl --context <RAW_CSI_LAB_CONTEXT> create namespace volume-mode-lab
```

If the namespace already exists with someone else's resources, **choose a new namespace and update all manifests/commands**; never delete and recreate it. Then save `raw-pvc.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: raw-demo
  namespace: volume-mode-lab
  labels:
    app.kubernetes.io/part-of: volume-mode-lab
spec:
  storageClassName: YOUR_APPROVED_RAW_BLOCK_CSI_CLASS
  accessModes:
    - ReadWriteOnce
  volumeMode: Block
  resources:
    requests:
      storage: 1Gi
```

**Replace the placeholder with a real, approved class name.** Do not copy `YOUR_APPROVED_FILESYSTEM_CLASS` from Track A without proof that it supports raw Block.

### 13.12. Pod inspecting raw block metadata without writing

Save `raw-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: raw-inspect
  namespace: volume-mode-lab
  labels:
    app: raw-inspect
    app.kubernetes.io/part-of: volume-mode-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          if [ ! -b /dev/lab-block ]; then
            echo "Block device not found" >&2
            exit 1
          fi
          echo "Block device metadata:"
          ls -l /dev/lab-block
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeDevices:
        - name: raw
          devicePath: /dev/lab-block
  volumes:
    - name: raw
      persistentVolumeClaim:
        claimName: raw-demo
```

**There is no `volumeMounts` on `raw-inspect`**: the block PVC is exposed via `volumeDevices`. The shell command only runs `test -b` and `ls -l`, **never reading block contents, never writing a single byte, never partitioning, and never running `mkfs`**.

If the Pod runs under an account without permission to open the device, `ls -l`/`test -b` may still display metadata; that result **does not guarantee a real application can read/write the raw device**. Never enable `privileged` or bypass device cgroups without vendor guidance.

### 13.13. Apply raw block in the approved context

**Replace `<RAW_CSI_LAB_CONTEXT>` with the context verified by the platform team.** Never run placeholder strings verbatim.

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  apply --dry-run=server -f raw-pvc.yaml -o name

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  diff -f raw-pvc.yaml

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  apply -f raw-pvc.yaml

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  get pvc raw-demo -o wide

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  apply --dry-run=server -f raw-pod.yaml -o name

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  apply -f raw-pod.yaml

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  wait --for=condition=Ready pod/raw-inspect --timeout=180s
```

If the StorageClass uses `WaitForFirstConsumer`, the PVC may bind only after the consumer Pod is scheduled. If the driver lacks block capability, Events may report provision/publish errors and the Pod will not become Ready. **Never force a raw test to succeed by formatting an underlying device or pointing to a production PV containing data.**

### 13.14. Observe raw block without touching payload

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  logs pod/raw-inspect

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  exec raw-inspect -- ls -l /dev/lab-block

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  exec raw-inspect -- sh -c 'test -b /dev/lab-block && echo BLOCK_DEVICE_PRESENT'

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  get pvc raw-demo \
  -o jsonpath='{.spec.volumeMode}{"\t"}{.status.phase}{"\t"}{.spec.volumeName}{"\n"}'
```

Expected results:

- `PVC.spec.volumeMode=Block`.
- Pod sees `/dev/lab-block`.
- `test -b` succeeds when the runtime exposes the raw block.
- There is no `/data` directory representing this volume's contents, because the Pod **does not mount a filesystem**.

These checks **do not measure IOPS, read stored bytes, verify write access, or test application integrity**. That is intentional for safety.

### 13.15. Commands NEVER to run in the raw lab

```bash
# WARNING EXAMPLES ONLY, DO NOT RUN
mkfs.ext4 /dev/lab-block
dd if=/dev/zero of=/dev/lab-block bs=1M count=1
wipefs -a /dev/lab-block
parted /dev/lab-block mklabel gpt
```

These commands directly alter device contents or metadata. Even if a claim is disposable today, learners might accidentally copy them onto a real context/device later. This lesson teaches **distinguishing interfaces**, not wiping or formatting raw block devices.

### 13.16. Read Events when raw PVC or Pod is not ready

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  describe pvc raw-demo

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  describe pod raw-inspect

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Look for signals:

- StorageClass missing or provisioner not running.
- Backend lacks raw Block capability.
- Access mode/capacity/quota incompatibility.
- Scheduler waiting on storage topology or consumer.
- CSI node publish/mapping failure.
- Runtime device restrictions, permissions, or mount path conflicts.

If CSI controller/node agent logs are needed, request them from the platform team; never read tokens/secrets or exec into privileged driver Pods just to test.

### 13.17. Resource cleanup: difference between deleting a Pod and deleting a PVC

**Before cleanup:** verify owner, context, Namespace, backend assets, and reclaim policy. Delete PVCs only if they **were created for this lab and contain no data to keep**.

Filesystem track:

```bash
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  get pvc fs-demo -o wide

kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  delete -f fs-pod.yaml

# ONLY for a new/disposable claim with confirmed reclaim policy and ownership:
kubectl --context kind-volume-mode-lab -n volume-mode-lab \
  delete -f fs-pvc.yaml
```

Raw track, on the approved context:

```bash
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  get pvc raw-demo -o wide

kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  delete -f raw-pod.yaml

# ONLY for a new, disposable raw volume whose owner authorizes deletion:
kubectl --context <RAW_CSI_LAB_CONTEXT> -n volume-mode-lab \
  delete -f raw-pvc.yaml
```

If a step was skipped or a file does not exist, **skip that cleanup step** rather than resorting to `kubectl delete pvc --all`. With a `Retain` PV, backend assets may remain for handling; with `Delete`, the underlying disk can be deleted. Never force-remove finalizers to free resources without understanding the consequences.

Only if the kind namespace/cluster **belongs strictly to you and holds no important resources**:

```bash
kubectl --context kind-volume-mode-lab \
  delete namespace volume-mode-lab

# DESTROYS THE ENTIRE KIND CLUSTER: only if certain it was created solely for this lab.
kind delete cluster --name volume-mode-lab
```

If Track B ran on a shared staging cluster, **never delete someone else's cluster/namespace**; delete only the Pods/PVCs you own per runbook and retention policy.

### 13.18. Lab report table

| Observation | Filesystem Track | Raw Block Track |
|---|---|---|
| StorageClass/provisioner | Record verified class | Record CSI class verified for Block support |
| PVC volumeMode | `Filesystem` | `Block` |
| PVC phase/PV | `Bound` and real PV name | `Bound` and real PV name if supported |
| Pod field | `volumeMounts` | `volumeDevices` |
| Container path | `/data` | `/dev/lab-block` |
| Interface type | Directory, can create files | Block device node |
| Data written in lab | One small marker on disposable claim | **Zero bytes written** |
| Verification after Pod replacement | Marker persists while PVC is kept | No raw write/format/persistence test run |
| Provider/CSI capability | CSI/filesystem setup works | Only when raw Block driver is actually supported |
| Conclusion | Filesystem PVC survives Pod lifecycle in tested case | Container receives raw device, not formatted by user |

If the raw track could not run due to missing driver support, record **NOT SUPPORTED / NOT EXECUTED** — never simulate it with `emptyDir` or `hostPath` and never claim raw block was tested.

## 14. Layered troubleshooting: PVC, scheduler, CSI, and application

Do not assume a failing Pod is caused by `volumeMode`, and do not assume a `Bound` PVC means data is ready. Effective storage troubleshooting starts with the right object and **reads Events before making changes**.

### 14.1. Decision tree

```mermaid
flowchart TD
    A["Pod cannot use persistent volume"] --> B["Verify context, namespace,<br/>PVC name, and volumeMode"]
    B --> C{"PVC Bound?"}
    C -->|"No"| D["StorageClass/provisioner,<br/>WaitForFirstConsumer, quota,<br/>mode/capacity/accessModes"]
    C -->|"Yes"| E{"Pod scheduled?"}
    E -->|"No"| F["Node/PV topology, resources,<br/>volume attach constraints"]
    E -->|"Yes"| G{"Pod stuck in ContainerCreating<br/>or mount/publish failure?"}
    G -->|"Yes"| H["CSI node plugin, attach,<br/>volumeMounts vs volumeDevices,<br/>fsType, permissions"]
    G -->|"No"| I{"Path inside container correct?"}
    I -->|"No"| J["PodSpec path, PVC name,<br/>directory vs block device"]
    I -->|"Yes"| K["Filesystem/app format, UID/GID,<br/>capacity, read-only, I/O errors"]
```

This tree is only an investigative heuristic. For instance, a `WaitForFirstConsumer` StorageClass can keep a PVC Pending before a Pod exists; conversely, a CSI node plugin can fail even after the PVC is Bound and a Node is scheduled cleanly.

### 14.2. Basic read commands

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pvc <CLAIM_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp
```

Placeholders **must not be run verbatim**. Inspect only objects in approved namespaces. For production workloads, never modify PVCs/PVs while gathering evidence.

### 14.3. Inspect PVC volumeMode and PV binding

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc <CLAIM_NAME> \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.volumeMode}{"\t"}{.status.phase}{"\t"}{.spec.volumeName}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc <CLAIM_NAME> -o yaml
```

If the PVC is Bound and you have permission to view PVs:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get pv <BOUND_PV_NAME> -o yaml
```

Cross-check:

- `PVC.spec.volumeMode` vs. `PV.spec.volumeMode`.
- StorageClass, capacity, accessModes, `claimRef`.
- PV source (CSI driver) and topology/`nodeAffinity`.
- Reclaim policy **before any deletion**.
- PVC conditions, phase, events, and storage expansion state.

Never post `volumeHandle`, internal topology, or storage provider identifiers publicly if that information is restricted.

### 14.4. PVC Pending due to missing StorageClass/provisioner

Symptoms:

```text
PVC phase: Pending
Events: storageclass not found / waiting for provisioner /
        failed to provision volume / quota exceeded
```

Check `storageClassName`, running provisioners/controllers, permissions, and quotas. Never patch a PVC to another class used in production without verifying backend type, encryption, reclaim policy, and cost.

### 14.5. PVC Pending due to WaitForFirstConsumer

Symptoms:

```text
waiting for first consumer to be created before binding
```

This can be a **normal message** with a `WaitForFirstConsumer` StorageClass. Create a valid consumer Pod so the scheduler can evaluate topology. If a Pod already exists yet stays Pending, check:

- Pod node affinity/selector/taints/tolerations.
- PV `nodeAffinity`/zone and eligible Nodes.
- CPU/memory requests and volume attach limits.
- Namespace quotas and Pod admission.
- CSI provisioner waiting for scheduling annotations/selected node.

Do not force `spec.nodeName` to bypass the scheduler assuming it resolves every waiting claim.

### 14.6. Filesystem PVC trying to bind a Block PV or vice versa

A `Block` PVC cannot match a `Filesystem` PV due to mode mismatch, even if the PV has ample capacity. Diagnose:

- Check PV/PVC modes in YAML.
- If static PV: verify the PV was created with the right mode for the backend.
- If dynamic: confirm the CSI driver supports the PVC's request.

**Never alter `volumeMode` on an active volume holding data** just to pass binding. To change interfaces, plan a new PVC and migration.

### 14.7. Pod Pending due to PV topology or attach limits

The scheduler can block a Pod if eligible Nodes cannot access the PV or are out of attach slots. This is a placement/storage capability issue, not necessarily a corrupt filesystem.

Inspect:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get nodes -o wide
```

If permitted, compare PV `nodeAffinity` and driver topology against Node labels/zones. Never remove taints, relax hard affinity, or force Node placement without verifying volume attachability.

### 14.8. Pod ContainerCreating and attach/stage/publish errors

Events such as `FailedAttachVolume`, `FailedMount`, or CSI errors can indicate:

- Driver/controller unavailable.
- Backend volume attach/detach incomplete.
- Node driver lacks raw block capability.
- Unrecognized filesystem or invalid `fsType`/mount options.
- Device path conflict or runtime blocks exposing the device.
- Backend I/O, quota, encryption key, or permission errors.

Never try `mount -o force`, `fsck -y`, or formatting an active device without a storage team runbook. On volumes with data, repair tools can **modify metadata** and worsen damage.

### 14.9. Container lacks `/data` directory

If the Pod uses:

```yaml
volumeDevices:
  - name: data
    devicePath: /dev/app-data
```

you should **not expect** this volume to appear as a `/data` directory. Verify whether the app expects a file directory or a raw device and ensure PodSpec matches the PVC.

Conversely, if the Pod uses `volumeMounts: mountPath: /data` for a filesystem, verify `/data` is a real mount point and the PVC is Bound/Pod started; never bake an empty `/data` directory into the image and mistake it for a mounted persistent volume.

### 14.10. Permission denied when writing to filesystem

Example:

```text
open /data/state.db: permission denied
```

Investigation steps:

1. Is the Pod using the right PVC and `mountPath`?
2. Is the filesystem mounted read-only?
3. What are the container's `runAsUser`/`runAsGroup`?
4. What are the owner/mode/ACL/SELinux settings on `mountPath`?
5. Does the driver support `fsGroup`/ownership adjustments?
6. Did files already exist owned by an older Pod revision?

Never run `chmod -R 777` or `chown -R` on a production data directory without backups and duration estimates; changing ownership across millions of files can stall Pod startup and break intended permissions.

### 14.11. Raw block path present, yet app logs EACCES

`test -b /dev/app-data` proves only that a block device node exists, not that the app user can open it. Check:

- `ls -l /dev/app-data` and process UID/GID.
- Platform Pod Security/SELinux/AppArmor/seccomp rules.
- Device cgroup/runtime permissions and CSI node operations.
- Permissions granted by the CSI/node plugin.
- Whether the app requires root, direct I/O, or specific alignment.

Never enable `privileged: true` just to bypass `EACCES`. If a production app needs raw devices, security/platform must provide a supported, controlled configuration.

### 14.12. Filesystem full even though PVC capacity looks larger

Possibilities:

- Backend volume expanded, but the filesystem has not expanded yet.
- Data directory is mounted from a different PVC or wrong `mountPath`.
- Inode exhaustion or file count limit reached.
- App writes to the container's writable layer instead of the PVC.
- PV capacity/accounting differs from usable filesystem bytes.
- Application, namespace, or backend quota reached.

Inspect `df -h`, `df -i` if available, PV/PVC status, application logs, and backend stats. Never create a second PVC and switch the app over without a migration plan.

### 14.13. Raw block expanded, yet app sees no free space

Increasing backend device capacity does not make an application-specific allocator expand its block map automatically. Investigate:

- Has the real device size changed (read-only metadata check)?
- Did driver `NodeExpand`/capability complete?
- Does the app have a safe command/API to extend its data region?
- Is there a partition table or custom format needing an update?

**Never run `parted`, `fdisk`, `mkfs`, or write sectors manually** to expose space to the app. That is the responsibility of the application/storage engine and data management runbooks.

### 14.14. Multi-Attach and volume still used on old Node

Especially with RWO PVCs, a new Pod can wait to attach while the volume has not detached from the old Node. Check:

- Pod/StatefulSet owner and old revision.
- Node Ready state, scheduling/eviction.
- CSI `ControllerPublish`/`Unpublish` events (within permissions).
- Storage backend attach state and fencing requirements.

Never force-delete Pods or force-detach disks when **two writers** could result. Coordinate with the platform/storage team, especially for databases.

### 14.15. Data "disappeared" after replacing a Pod

Investigate before concluding the PV was deleted:

1. Did the app write to an `emptyDir` or the container writable layer instead of the PVC?
2. Did the PVC name/namespace change across Deployment releases?
3. Did a StatefulSet ordinal get a different PVC?
4. Did `mountPath` hide image contents, or is the app reading the wrong directory?
5. Did reclaim policy/retention delete the PVC and provision a fresh one?
6. Was the storage backend a local volume tied to a lost Node?
7. Is the filesystem read-only/corrupted, or did app recovery fail?

**Never create a new filesystem on the device to "recover data"** — that can destroy recovery chances from the old volume. Stop writes, preserve evidence, and escalate the incident to the owner/storage team.

### 14.16. Quick triage table

| Symptom | Priority layer to inspect | What NOT to do |
|---|---|---|
| PVC Pending, missing StorageClass | StorageClass/provisioner/quotas | Arbitrarily pick a production class |
| PVC Pending with no consumer Pod | `WaitForFirstConsumer` | Assume driver is dead right away |
| Block PVC won't bind Filesystem PV | `volumeMode` mismatch | Patch mode on a volume holding data |
| Pod Pending with Bound PV | Scheduler/topology/attach limits | Force `nodeName` or drop constraints blindly |
| Pod ContainerCreating, FailedMount | CSI node plugin/backend/mode | Run `mkfs` or `fsck -y` on a real volume |
| Block Pod doesn't see `/data` | Confused `volumeDevices` vs `volumeMounts` | Format raw device to make `/data` appear |
| Filesystem Pod cannot write | UID/GID/fsGroup/read-only/ACL | `chmod 777` across all data |
| Device node exists, app cannot open | Runtime device permissions | Enable `privileged` without review |
| RWO Multi-Attach | Old Node hasn't detached/fenced | Force-detach without verifying old writer |
| PVC expanded, `df` unchanged | Filesystem expansion incomplete | Run ad-hoc resize commands |
| Raw device larger, app still full | App block allocator/format | Manually edit partitions |
| Data lost after PVC delete | `reclaimPolicy`/retention | Expect data back by blindly creating a same-named claim |
| Snapshot exists, app restore fails | App consistency/keys/multi-volume | Assume snapshot = transactional backup |
| No `fs used` metrics on raw | No filesystem accounting | Conclude raw volume is unused |

## 15. Runbook for choosing, deploying, and changing volumeMode safely

### 15.1. Phase 0 — Verify business objectives

Before choosing Filesystem or Block:

1. **Does the app need a file path or a raw device?** Read vendor documentation rather than guessing performance.
2. **Data lifecycle:** temporary data, checkpoints, user files, database, or custom block layout?
3. **RPO/RTO and HA:** need snapshots, backups, replicated volumes, multi-zone, or cross-cluster restores?
4. **Storage protocol/backend:** local disk, cloud disk, SAN, network file share, which CSI driver?
5. **Mode compatibility:** are Filesystem/Block supported by both the driver and Node runtime?
6. **Access requirements:** single writer, single Node, or multi-Node; are RWOP/RWX actually supported?
7. **Security:** UID/GID, device permissions, encryption, Pod Security, RBAC, and secret handling.
8. **Topology:** Node/zone placement, attach limits, `volumeBindingMode`.
9. **Performance:** IOPS, throughput, tail latency, filesystem overhead measured via valid benchmarks on test volumes.
10. **Cost/lifecycle:** StorageClass, quotas, `reclaimPolicy`, snapshot fees, cleanup owner.

If the app just uses normal files and lacks a proven raw block rationale, **prefer Filesystem** to reduce complexity and risk.

### 15.2. Phase 1 — Inspect cluster and permissions before changes

Reference **read-only** commands:

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> get storageclasses -o wide

kubectl --context <APPROVED_CONTEXT> get csidrivers

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide
```

If the PV belongs to a running workload, inspect the PV/`claimRef` and StorageClass within your granted permissions; do not dump volume data. Viewing CSI node logs or backend cloud accounts requires platform team credentials and procedures.

### 15.3. Phase 2 — Design the storage contract

Review template:

| Field | Decision required | Filesystem example | Raw block example |
|---|---|---|---|
| `volumeMode` | Interface needed by Pod | Filesystem | Block |
| `storageClassName` | Approved provisioner/backend | Mount-capable class | Raw-Block-capable CSI class |
| `accessModes` | Node/Pod count and writer model | RWO/RWOP/RWX per backend | Modes truly supported by driver |
| `resources.requests.storage` | Capacity/cost | 20Gi | 20Gi |
| `volumeMounts` | App directory | `/var/lib/app` | Not used for raw |
| `volumeDevices` | Raw device path | Not used for FS | `/dev/app-data` |
| Permissions | UID/GID/fsGroup/filesystem | Directory owner/ACL | Device node/runtime permissions |
| Backup | App/file-level + CSI snapshot | Tested file/app restore | App-aware/block snapshot |
| Expansion | Backend + filesystem grow | Per driver/filesystem | Backend + app block format grow |

Never let one person create a `Filesystem` PVC while someone else guesses a raw `devicePath` in the container template; **PVC and Pod templates must be reviewed together**.

### 15.4. Phase 3 — Dry-run, diff, and immutable fields

Example for team-approved manifests:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-pvc.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-pod-template.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-pvc.yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-pod-template.yaml
```

These commands **do not actually provision, attach/mount, or format**; they validate API/admission and diffs. `kubectl diff` can return exit code 1 when changes exist.

Certain PVC fields (especially mode/class/volumeName once bound) are **restricted from modification**. Never design plans around patching a live PVC containing data to a new mode.

### 15.5. Phase 4 — Deploy a new workload

For a new application:

1. Create a new PVC on an approved StorageClass.
2. Wait for binding under expected rules; `WaitForFirstConsumer` requires a consumer Pod.
3. Ensure the Pod uses the matching `volumeMounts` or `volumeDevices`.
4. Verify Events/CSI mount or device publish; do not read/write payloads beyond test scope.
5. For Filesystem: test a small marker on a disposable volume, then load application data via migration/restore.
6. For Block: check the device node path and permissions using vendor tools; **never format/write raw devices manually**.
7. Monitor latency, I/O errors, capacity, attach stability, and app readiness.
8. Open traffic/scaling only after positive/negative checks pass and rollback is ready.

### 15.6. Phase 5 — Migrate Filesystem → Block (never patch in-place)

This is a major design change. Outline:

```mermaid
flowchart TB
    A["App currently uses<br/>filesystem PVC"] --> B["Confirm app officially<br/>supports raw block"]
    B --> C["Create new raw Block PVC<br/>on approved CSI"]
    C --> D["Take app-consistent backup<br/>and verify restore"]
    D --> E["Stop/quiesce writes<br/>per cutover plan"]
    E --> F["Convert data using<br/>application migration tool"]
    F --> G["Start app using<br/>volumeDevices"]
    G --> H["Verify data integrity,<br/>readiness, load, and error rate"]
    H --> I["Keep old PVC during<br/>controlled rollback window"]
```

Requirements:

- The application has a **native raw block format** or vendor-supported migration workflow.
- Source data, backups, and checksum/consistency checks exist.
- When switching writers, never let two instances write **uncoordinated** to two copies and cause split-brain.
- Plan appropriate downtime or dual-write per design; never casually "copy a live disk."
- Retain ability to roll back to a consistent data snapshot; prevent schema mismatches between old/new app versions.
- Keep the old volume under a retention policy and clean up only after an observation window, avoiding premature deletion.

**Never use `mkfs` or `dd of=` to "convert" filesystem data to raw block.** Those commands do not transform application schemas; writing to the wrong target can destroy the original.

### 15.7. Phase 6 — Migrate Block → Filesystem

Switching back likewise requires:

1. Understanding the current raw device format; never assume it mounts as ext4/XFS.
2. Exporting data via **application/storage-engine tools**.
3. Creating a new Filesystem PVC on an approved class.
4. Restoring files/data directory with proper ownership/permissions.
5. Running migrations/recovery and business tests.
6. Maintaining consistent backups and rollback.

**Never switch to `volumeMounts` on the same raw PVC expecting Kubernetes to decode the data layout.** Even if the raw device holds an app-created filesystem, conversion still requires checking driver support, partition layout, and migration procedures — never ad-hoc mount/format.

### 15.8. Phase 7 — Rollback

When a storage rollout fails:

- Never delete the old PVC or backup snapshots while investigating.
- If the new app already wrote data, assess **backward compatibility** of the data format.
- Preserve metadata linking claim → PV → backend `volumeHandle` and Node/zone owner.
- Confirm the old PVC can safely reattach once the new writer has stopped.
- Execute restore/recovery per vendor procedures.
- Record an audit log, check RPO/RTO, and update the runbook.

**Rolling back a Pod template does not roll back data written by the new version.** This is a critical difference between stateless rollouts and storage workloads.

### 15.9. Phase 8 — Cleanup and cost

Before deleting:

1. Do any Pods or Jobs still reference the PVC?
2. What are the PV `reclaimPolicy` and StatefulSet PVC retention settings?
3. Are there VolumeSnapshots, backups, and encryption keys that must be retained?
4. Do any DNS/Service/replica records still depend on the data volume?
5. Has the rollback window passed and has the owner approved deletion?
6. Does the cost owner need `Retain` PVs/backend assets deleted?

**Never bulk-clean by wildcard/all** such as `kubectl delete pvc --all` in namespaces holding real data. For `Retain`, follow safe release/reclaim workflows; never rebind a `Released` PV to another app without verifying or sanitizing data.

### 15.10. Go/No-go checklist

| Check | Go when | No-go when |
|---|---|---|
| Application interface | App supports filesystem paths or raw devices by design | App only handles files, yet PVC is Block |
| CSI driver | Driver confirmed for mode, access, and topology | Picking Block only because cloud calls the disk "block" |
| PVC/PV | Class, mode, capacity, access valid | Mode mismatch or unverified static handle |
| Permissions | UID/GID/device permissions tested | Requires unapproved `privileged` |
| Data | App-consistent backup and restore drill pass | Attempting convert/format without backups |
| Writers | Single writer or valid coordination/fencing | Two uncoordinated writers |
| Scheduling | Node/zone/attach limits satisfied | PV locked in another zone |
| Test plan | Read/write path verified on test volume; no destructive raw commands | Write-benchmarking production volumes |
| Expansion | Driver and app both understand grow path | Increasing PVC request and assuming app already resized |
| Rollback | Old volume kept, app/data version compatibility checked | Relying solely on `rollout undo` |
| Reclaim/cost | Owner and delete/retain policy clear | Unknown whether deleting PVC deletes disk |

### 15.11. Post-change observation

Monitor during the deployment window:

- PVC phase, capacity, conditions, and Events.
- PV/CSI attach/stage/publish failures.
- Pod scheduler placement, Node/zone, startup times, and restarts.
- Filesystem free space/inodes or raw device/app allocator free space.
- Backend IOPS, throughput, latency (especially p95/p99), errors, and throttling.
- Application: transaction latency, error rates, corruption/recovery reports.
- Snapshot/backup jobs, restore tests, and RPO/RTO.
- Resource quotas, storage billing, and orphaned volumes.

Do not establish universal IOPS thresholds across all VolumeModes; baselines must come from your **actual workload and backend**. This lesson does not execute cluster benchmarks.

## 16. Practical scenarios to analyze

### 16.1. Scenario A — Cloud disk named "Block Disk," yet container has `/data`

An engineer looks at the cloud console and sees the backend volume is a block disk. They conclude:

> This workload is using raw block.

However, the actual manifests show:

```yaml
# PVC
spec:
  volumeMode: Filesystem

# Pod
volumeMounts:
  - name: data
    mountPath: /data
```

**Conclusion:** the backend is block storage, but the **container interface is a filesystem**. Kubelet/CSI can mount a filesystem on top of a block disk. Do not switch to `volumeDevices` because of the provider's product name.

### 16.2. Scenario B — Switching a database to Block just to be "faster"

A standard PostgreSQL app stores data in `/var/lib/postgresql/data`. The team changes the PVC to `Block` and updates:

```yaml
volumeDevices:
  - name: data
    devicePath: /dev/pgdata
```

The database fails to start because it expects a **data directory**. Nothing automatically turns `devicePath` into a file path.

**Resolution:** return to a filesystem PVC and vendor-supported data path, or only design a raw setup when using a product that officially supports raw block devices directly along with a migration plan. **Never run `mkfs` on a PVC holding data just to "make a directory appear."**

### 16.3. Scenario C — Raw PVC Pending even though filesystem StorageClass works

A team successfully creates filesystem PVCs on class `fast-disk`. They use the same class with `volumeMode: Block`, but the PVC stays Pending.

**Possible explanation:** the class/CSI driver supports filesystem mounts but lacks raw block capability as requested. Check Events and the CSI support matrix; never infer backwards "filesystem OK ⇒ raw block OK."

If the vendor does not support raw, choose another driver/backend **in an approved environment**, or use Filesystem if the app does not require raw.

### 16.4. Scenario D — Block PVC Bound, yet Pod uses volumeMounts

```yaml
# PVC
spec:
  volumeMode: Block

# Container
volumeMounts:
  - name: data
    mountPath: /var/lib/data
```

The Pod has no valid filesystem mount. **This is a PodSpec/PVC mode mismatch**, not something to "fix" by modifying the raw device directly.

If the app needs files, use a Filesystem PVC. If the app truly needs raw block, use `volumeDevices.devicePath` with proper app support. For existing data, migrate it.

### 16.5. Scenario E — Filesystem PVC Bound, yet Pod uses volumeDevices

```yaml
# PVC
spec:
  volumeMode: Filesystem

# Container
volumeDevices:
  - name: data
    devicePath: /dev/data
```

The Pod cannot treat a filesystem PVC as a raw device just by switching container fields. **Both sides of the contract must share the same mode.**

### 16.6. Scenario F — PVC Pending is not necessarily an error

StorageClass uses:

```yaml
volumeBindingMode: WaitForFirstConsumer
```

Newly created PVC:

```text
NAME       STATUS
fs-demo    Pending
```

No Pod uses the PVC yet. **This can be expected behavior.** Once a consumer Pod appears, the scheduler evaluates node/zone and the provisioner handles binding. If it remains Pending afterward, check topology, resources, taints, and CSI Events.

### 16.7. Scenario G — RWO PVC causes Multi-Attach on a 3-replica Deployment

A Deployment has `replicas: 3`, and all three Pods use the **same RWO PVC**. Pods get scheduled across different Nodes; one or more Pods cannot attach the volume.

**Lesson:** RWO is a single-Node writer model, not a way to give three Pods across three Nodes a shared writable volume. Evaluate:

- StatefulSet with dedicated PVCs per ordinal.
- A true RWX backend supporting shared access if the app requires file sharing.
- Single writer/leader with app-level replication.
- RWOP if protecting a single writer Pod with CSI support.

**Never force-attach or trick the scheduler into running two uncoordinated writers.**

### 16.8. Scenario H — Marker still exists after deleting the Pod

A lab filesystem Pod writes `/data/lab-marker.txt` to a PVC, is deleted, and is recreated with the same claim. The marker remains.

**Valid conclusion:** the backend/PVC preserved data across Pod replacement under the tested conditions. **You cannot conclude**:

- The volume is backed up.
- Data will survive deleting the PVC.
- The volume survives losing an entire Node/zone.
- The StorageClass guarantees zero RPO.
- Data will survive deleting the kind cluster.

### 16.9. Scenario I — Deleting a PVC makes the backend disk vanish

The StorageClass has `reclaimPolicy: Delete`, and the controller released/deleted the PV and backend when the PVC was deleted.

This may be designed behavior, yet for critical data it is a **lifecycle governance incident**. Rely on backups/restores, audit who deleted it, and add RBAC/admission guardrails. Never assume creating a new PVC with the same name brings old data back.

### 16.10. Scenario J — Retain PV and someone wants to rebind it

A PV previously bound to an old PVC is now `Released` after claim deletion, while `reclaimPolicy: Retain` preserved the backend asset.

**Do not immediately attach that PV to another app**: old data may contain PII/credentials, the filesystem may still be used elsewhere, or `claimRef` metadata needs proper handling. Obtain owner confirmation, run data recovery/sanitization, follow release/rebind procedures, and audit appropriately.

### 16.11. Scenario K — Filesystem has capacity, yet app hits Permission denied

The volume mounts at `/data`, PVC is Bound, and Pod is Running. The app runs as UID 10001, whereas the filesystem root is owned by UID 0 with mode 0700.

**Not a `volumeMode` bug.** Check ownership, `runAsUser`, `fsGroup`, CSI support, and read-only flags. Fix via driver-supported mechanisms, avoiding `chmod -R 777` in production.

### 16.12. Scenario L — Raw device exists, yet non-root app fails to open it

`test -b /dev/app-data` succeeds, yet app logs:

```text
open /dev/app-data: permission denied
```

**Root cause:** `volumeDevices` exposed the device, but runtime/device permissions do not let the app open it. Check CNI? **Not the first priority**; inspect the CSI node plugin, Pod Security, UID/GID/device access, and runtime. Never casually turn on `privileged`.

### 16.13. Scenario M — PVC expanded from 10Gi to 20Gi, yet df still shows 10Gi

The PVC may have expanded at the backend while the filesystem has not grown yet, or expansion is still in progress. Check PVC conditions/events, driver support, and `df -h`. Never run manual resize commands on an unverified device.

**For Block:** backend expansion may succeed while the application's block allocator still requires vendor-specific reinitialization/extension of metadata; never use `df` to measure it.

### 16.14. Scenario N — Database snapshot taken, yet restore fails

A database keeps WAL on PVC A and data files on PVC B. Two snapshots are taken at different times and combined for restore.

**Risk:** transactions/checkpoints across the two PVCs are out of sync. Use app-aware backups, synchronized snapshot timing, WAL recovery, and restore drills. **Neither Filesystem nor Block automatically makes snapshots application-consistent.**

### 16.15. Scenario O — App claims raw device is 30% faster

A vendor benchmark shows raw block increases throughput by 30% in a specific test. That does not justify applying it to every workload:

- Was the test random or sequential?
- Do block size, queue depth, fsync policy, and page cache match production?
- Are CSI/node CPU, network latency, encryption, and replication identical?
- Did the benchmark write only to a **disposable** volume, never real data?
- Is durability/recovery code proven across failure scenarios?

**Performance is only one criterion** — never trade away data integrity and operability if an app does not officially support raw block.

### 16.16. Scenario P — local-path StorageClass on kind

A lab Filesystem PVC works with the `local-path` provisioner, yet switching to `Block` fails provisioning.

This reflects **differing class/driver capabilities**. Never use `hostPath: /dev/sda` to fake block. Without CSI raw support, the honest outcome is **raw track not executed**.

### 16.17. Scenario Q — Node loses connectivity while attached

A database Pod is rescheduled while the old volume still shows attached to a Node not confirmed to have stopped writing. A force-detach could leave both the old and new writers accessing the backing storage during infrastructure faults.

**Prioritize data safety:** verify fencing, Node/PV/CSI states, owner accountability, and supported failover mechanisms. Never force-delete or force-detach without a runbook. Balance recovery speed against corruption risk.

### 16.18. Scenario R — Filesystem PVC present, yet app writes to container layer

A Deployment mounts a PVC at `/data`, yet the app is configured to save to `/var/lib/app`. When the Pod is replaced, data in the container writable layer is lost.

**The PVC did not lose data**: the app wrote to the wrong path. Check process config, env vars, actual file paths, `mountPath`, symlinks, and volumes. Fix config/manifests in source control, and migrate data if still recoverable from an old Pod within permissions.

### 16.19. Scenario S — Two Pods on the same Node share RWO and corrupt data

RWO allows multiple Pods on the **same Node** to access the same volume, yet the application was not designed for multi-writer access. Two processes overwrite the same files or block layout.

**The fault is missing coordination**, not Kubernetes "violating RWO." Use single-Pod RWOP where supported, leader election/fencing, app locks, or proper stateful architecture. Using `volumeMode: Block` worsens risk if two writers write sectors directly.

### 16.20. Scenario T — Misconfigured static PV pointing to old data

An admin creates a static PV with the wrong CSI `volumeHandle`, pointing to a disk holding another service's data. The new Pod attaches it cleanly and starts writing/formatting.

**Severity is critical.** Treat `volumeHandle` as a sensitive resource identifier, verify ownership, encryption, and lifecycle, and forbid non-disposable disks in labs. If mis-mounting is suspected, **halt writers**, do not format or clean up, preserve evidence, and escalate a storage incident immediately.

## 17. Self-check questions and exercises

### 17.1. Conceptual questions

1. Does `volumeMode: Filesystem` describe the backend drive type or the **Pod interface**?
2. When using Filesystem, which field gives the container its path?
3. When using Block, which field gives the container its device?
4. Is a cloud disk labeled "block storage" by the provider necessarily a raw Block PVC?
5. If `volumeMode` is omitted, what is the typical default?
6. Why can't a `Block` PVC bind a `Filesystem` PV even if class and capacity match?
7. Does `ReadWriteOnce` mean only a single Pod can access it?
8. How does `ReadWriteOncePod` differ from RWO?
9. What problem does `WaitForFirstConsumer` solve?
10. Why isn't `PVC Bound` enough to prove `/data` is mounted?
11. Why can't `df -h` meaningfully measure "files used" on a raw block device?
12. What can happen when deleting a PVC if the PV's `reclaimPolicy` is `Delete`?
13. Why might a raw block snapshot not be an application-consistent backup?
14. Who is responsible for Unix filesystem permissions versus device node permissions?
15. Why isn't running `mkfs` at Pod startup a recommended pattern for raw block PVCs?
16. Does choosing raw block automatically grant higher IOPS, RWX, or multi-zone availability?
17. When a filesystem Pod is replaced, under what conditions does data on the PVC persist?
18. Why might a newly expanded 20Gi PVC not immediately give a raw block app 20Gi of usable space?
19. Does migrating from Filesystem to Block require data migration?
20. Why shouldn't you run `kubectl delete pvc --all` to clean up a lab?

### 17.2. Exercise: identifying interfaces from YAML

Given two container snippets:

```yaml
# A
volumeMounts:
  - name: data
    mountPath: /var/lib/data

# B
volumeDevices:
  - name: data
    devicePath: /dev/lab-data
```

Answer:

- Which PVC `volumeMode` does A need?
- Which PVC `volumeMode` does B need?
- Which path is a **directory**, and which is a **device node**?
- For A, what can `ls /var/lib/data` do?
- For B, what does `ls -l /dev/lab-data` tell you, and what does it **not** tell you?
- Why shouldn't you run `mkdir /dev/lab-data` or `mkfs` to "fix" B?

**Guiding answer:** A=Filesystem; B=Block. `test -b` verifies device type only, not inner data or write permission.

### 17.3. Exercise: choosing volumeMode for applications

Select a well-founded mode for each case:

| Workload | Data needed | Likely suitable mode |
|---|---|---|
| API storing uploaded images | Files and directories | ? |
| PostgreSQL in standard data-directory setup | Data directory | ? |
| Block storage engine with custom on-disk allocator | Raw byte offsets | ? |
| Batch job exporting CSVs for downstream steps | CSV files | ? |
| VM subsystem app accessing a dedicated block device | Device node | ? |
| App that cannot read raw sectors, only opens file paths | Regular files | ? |

Explain why **"needing high IOPS" alone is not sufficient reason to pick Block**.

### 17.4. Exercise: PV/PVC matching

Suppose there are three PVs:

```text
PV-A  volumeMode=Filesystem  size=10Gi  access=RWO  class=fast
PV-B  volumeMode=Block       size=10Gi  access=RWO  class=fast
PV-C  volumeMode=Block       size=20Gi  access=RWO  class=archive
```

The PVC requests:

```yaml
spec:
  storageClassName: fast
  accessModes: [ReadWriteOnce]
  volumeMode: Block
  resources:
    requests:
      storage: 5Gi
```

Which PV is a **candidate** based on mode/class/capacity/accessModes (ignoring `claimRef`/topology/selector)? Why is PV-A excluded despite matching class and size? Why is PV-C excluded if class must match?

**Guiding answer:** PV-B is the candidate under the stated fields; real binding also checks additional conditions.

### 17.5. Exercise: fixing a broken manifest

A Pod intends to use a Filesystem PVC named `app-files` but declares:

```yaml
volumes:
  - name: app-data
    persistentVolumeClaim:
      claimName: app-files
containers:
  - name: api
    image: busybox:1.36
    volumeDevices:
      - name: app-data
        devicePath: /dev/data
```

Fix the container field so the app can read/write files in `/data` properly. Explain why changing the StorageClass is unnecessary if the class already serves filesystems normally.

### 17.6. Exercise: raw block in PodSpec

PVC `app-raw` has `volumeMode: Block` on a supporting CSI. Write a **Pod snippet** using:

```yaml
volumeDevices:
  - name: raw
    devicePath: /dev/app-raw
```

and `volumes[].persistentVolumeClaim.claimName: app-raw`. Why must you specify an absolute `devicePath` rather than pointing to a host disk? Name two **read-only** metadata checks.

### 17.7. Exercise: WaitForFirstConsumer

A PVC shows:

```text
STATUS: Pending
StorageClass.volumeBindingMode: WaitForFirstConsumer
No Pod consuming the PVC yet
```

Is this necessarily an error? Once a Pod is created, what must the scheduler evaluate? Why can hardcoding `spec.nodeName` disrupt binding/scheduling?

### 17.8. Exercise: ReadWriteOnce and multiple writers

A Deployment with three replicas shares one RWO PVC. Two Pods land on the same Node, and one lands on a different Node:

1. Does RWO guarantee only one Pod can mount it?
2. Why might the Pod on the different Node hit Multi-Attach?
3. Why can the two Pods on the same Node still corrupt data if writing to the same file?
4. What scope does RWOP address when CSI supports it?
5. If three database replicas are needed, how do StatefulSet per-Pod PVCs and application replication fit?

### 17.9. Exercise: inspecting state via kubectl

Write a sequence of **read-only** commands to check:

- PVC mode, phase, `storageClassName`, `volumeName`.
- PV mode, capacity, `accessModes`, `reclaimPolicy`.
- Pod Node and Events.
- StorageClass provisioner and binding mode.

Explain why you **should not read data inside the device** to diagnose a mode mismatch.

### 17.10. Exercise: filesystem persistence

In Track A of the lab:

1. Verify the claim is **new/disposable**.
2. Write a small marker to `/data/lab-marker.txt`.
3. Delete **only the Pod**, keeping the PVC.
4. Recreate the Pod using the same claim.
5. Read the marker and record the result.

What does this test prove? What does it not prove about Node/zone loss, snapshots, RPO, and PVC deletion?

### 17.11. Exercise: read-only raw block

In Track B with a supporting driver:

1. Verify `PVC.spec.volumeMode=Block`.
2. Verify `volumeDevices.devicePath=/dev/lab-block`.
3. Run `test -b /dev/lab-block` and `ls -l /dev/lab-block`.
4. Record device node permissions.
5. Do not read payload, format, or run write benchmarks.

Why is `test -b` succeeding **insufficient** to prove an application can open the device under its running user's permissions?

### 17.12. Exercise: analyzing Permission denied

A filesystem PVC mounts cleanly, yet an app running as UID 10001 cannot write. List questions to check regarding read-only mounts, filesystem ownership, `fsGroup`, ACL/SELinux, and CSI support. Propose a safe investigation plan instead of running `chmod -R 777`.

For a raw device reporting `EACCES`, what other factors must be checked, and why isn't setting `fsGroup` a portable fix across all CSI drivers?

### 17.13. Exercise: resize

A filesystem PVC grows from 10Gi to 20Gi; `kubectl get pvc` shows the new request, yet `df -h /data` still shows 10Gi.

- How do controller/backend expansion and filesystem expansion differ?
- Which PVC conditions/Events should be inspected?
- When might a mount/restart be required per support matrix?
- Which operations must never be run on a live volume without a runbook?

Next, consider a raw block app still reporting out of capacity after backend resize; who is responsible for expanding the app's block layout?

### 17.14. Exercise: reclaim policy

Compare:

```text
PV A: reclaimPolicy=Delete
PV B: reclaimPolicy=Retain
```

If their respective PVCs are deleted, what is expected for each PV and backend asset? Can you conclude B's data is safe to hand straight to a new tenant? Why are sanitization, ownership verification, and a rollback window required?

### 17.15. Exercise: database snapshots

A database uses two PVCs:

```text
PVC-1: data files
PVC-2: WAL/transaction logs
```

Plan an application-consistent backup and restore test. Why might two `VolumeSnapshots` taken at slightly different times be insufficient even if both show `ReadyToUse`? Which layer determines transaction consistency?

### 17.16. Exercise: StatefulSet

A StatefulSet has `volumeClaimTemplates` named `data` and `replicas=3`:

- By what convention does each ordinal get its own PVC?
- When Pod `db-1` is replaced, how is the ordinal's PVC preserved?
- Does deleting a StatefulSet always delete its PVCs?
- Which retention and reclaim policy fields must be checked?
- Why don't RWX or raw block automatically provide leader election or quorum?

### 17.17. Exercise: selecting backends via CSI

A platform provides two StorageClasses:

```text
class=shared-nfs: RWX filesystem, no raw block support
class=fast-csi:  RWO filesystem and raw Block, zonal topology
```

You need:

1. An uploads directory read and written by multiple web Pods.
2. A specialized block engine with a single writer.
3. A database using a filesystem data directory within one zone.

Pick the suitable class/mode/access for each, list limitations, and note needed HA/backup mechanisms. Do not choose `fast-csi:Block` for uploads just because of the name "fast."

### 17.18. Exercise: Multi-Attach troubleshooting

A database Pod is rescheduled from Node A to B while the RWO volume remains attached to A:

1. Why might CSI refuse to attach to B?
2. Should you check whether a writer is still alive on Node A?
3. What role does fencing play in preventing split-brain?
4. Why aren't `kubectl delete pod --force` or force-detach the first step?
5. Once validly attached, how do you verify app recovery/consistency?

### 17.19. Exercise: security

A team plans to run a privileged Pod with `hostPath /dev/sdb` for a raw block lab. Evaluate:

- What could happen to the Node's disk?
- Which PV/PVC/CSI lifecycles are bypassed?
- Why is a raw CSI PVC the proper interface rather than `hostPath`?
- Which read-only check still demonstrates the container received a block device?
- Which RBAC and Pod Security controls should be enforced?

### 17.20. Exercise: migrating Filesystem → Block

Plan for an application **officially confirmed by its vendor to support raw block**, migrating from a 100Gi filesystem PVC holding production data to a new raw CSI volume:

- Create a new claim; never edit mode in-place.
- Verify RPO/RTO and backup/restore consistency.
- Design data conversion via application tools.
- Quiesce writes/fence and cut over.
- Verify checksums/application data integrity.
- Retain the old PVC during a rollback window.
- Clean up per reclaim policy and owner approval.

Which conditions would require halting the plan immediately?

### 17.21. Exercise: conceptual capacity math

A filesystem PVC requests 10Gi; inside the Pod:

```text
df -h /data => filesystem usable space is less than raw device capacity
du -sh /data => sum of file sizes is smaller than df's used amount
```

Explain potential reasons: filesystem metadata, reserved blocks, deleted-open files, sparse/compressed files, and backend accounting. **Never use this discrepancy as proof someone deleted data** without investigation.

### 17.22. Exercise: testing matrix for the two interfaces

Propose a **matrix of permitted and forbidden checks**:

| Check | New Filesystem lab PVC | New Raw Block lab PVC |
|---|---|---|
| `ls -la /data` | ? | ? |
| Create marker file inside mounted dir | ? | ? |
| `test -b /dev/lab-block` | ? | ? |
| `ls -l /dev/lab-block` | ? | ? |
| `df -h /data` | ? | ? |
| `mkfs /dev/lab-block` | ? | ? |
| `dd if=/dev/zero of=/dev/lab-block` | ? | ? |
| Delete Pod, keep PVC, verify marker | ? | ? |

**Hint:** the two commands involving formatting/writing the raw device are **DO NOT RUN** in this lesson, even for a lab-only device.

### 17.23. Exercise: production runbook

Write a checklist covering at least eight groups:

1. Context/namespace/ownership.
2. StorageClass and CSI support.
3. AccessModes/volumeMode/corresponding Pod API.
4. Scheduling/topology/attach limits.
5. Permissions/security.
6. Backup/RPO/RTO.
7. Testing/observability/rollback.
8. Reclaim policy/cost/cleanup.

Provide one specific **No-go** condition per group. Identify which steps require platform team involvement.

### 17.24. Exercise: critiquing a technical proposal

An internal document states:

> "Raw block always has lower latency than ext4, supports RWX by default, and needs no backups because PVCs are persistent. To convert from Filesystem to Block, just edit `volumeMode` and run `mkfs` if the Pod doesn't see data."

List all errors and rewrite them into accurate conditional statements. Prioritize **data safety** before discussing performance.

## 18. Misconceptions to avoid

**Wrong:** "If the backend is a block disk, the Kubernetes PVC must be raw Block."  
**Right:** A block disk backend can be formatted and mounted as **Filesystem**; inspect `volumeMode` and Pod fields.

**Wrong:** "`volumeMode` specifies how many Pods/Nodes can write concurrently."  
**Right:** `volumeMode` selects **Filesystem or Block interface**; `accessModes`/CSI/backend govern attach/mount scope, and apps must manage concurrency.

**Wrong:** "Omitting `volumeMode` means raw block."  
**Right:** The default is normally **Filesystem**.

**Wrong:** "A Block PVC can be mounted as a directory using `volumeMounts`."  
**Right:** Raw block uses `volumeDevices.devicePath`; Kubernetes does not create a filesystem on it.

**Wrong:** "A Filesystem PVC can expose a block device just by switching to `volumeDevices`."  
**Right:** PodSpec must match the PVC/PV mode and CSI capability.

**Wrong:** "Having a StorageClass means every `volumeMode` works."  
**Right:** Raw Block requires driver/backend support; there is no universal StorageClass flag enabling block support.

**Wrong:** "PVC Bound proves the Pod mounted the volume cleanly."  
**Right:** Binding, scheduling, attach, and node publish/mount are separate steps; check Pod Events and the actual path inside the container.

**Wrong:** "PVC Pending is always a provisioning error."  
**Right:** With `WaitForFirstConsumer`, a PVC can wait for a consumer Pod and valid topology.

**Wrong:** "RWO means strictly one Pod."  
**Right:** RWO applies to **one Node**; under compatible conditions, multiple Pods on the same Node can use it. RWOP targets single-Pod exclusivity where supported.

**Wrong:** "RWX automatically solves multi-app write synchronization."  
**Right:** Backend shared access does not replace transactions, locking, or fencing.

**Wrong:** "Filesystems require running as root to write."  
**Right:** You can configure appropriate UID/GID/`fsGroup`/ACLs alongside security contexts and CSI.

**Wrong:** "`fsGroup` always fixes raw block device permissions."  
**Right:** Device node/runtime permissions are separate, driver/runtime-dependent, and not portable like directory permissions.

**Wrong:** "Choosing Block and running `mkfs.ext4` is standard startup for a raw Pod."  
**Right:** If an app needs directories/files, choose Filesystem. Self-formatting raw devices risks destroying data and belongs only to specialized workflows outside this lab.

**Wrong:** "Raw block is always faster than filesystem."  
**Right:** Performance depends on workload, backend, app, CNI, CSI, and kernel; raw adds consistency, recovery, and security responsibilities.

**Wrong:** "`df -h /dev/app-data` measures how much capacity a raw block app has left."  
**Right:** Raw block has no filesystem free-space semantics; rely on device metadata and app-level block accounting.

**Wrong:** "Increasing a PVC from 10Gi to 20Gi immediately makes 20Gi visible to the app."  
**Right:** Backend, filesystem, or raw app block layouts may require separate expansion steps.

**Wrong:** "A CSI snapshot gives a database a complete backup."  
**Right:** Snapshots can be merely crash-consistent; you need app-aware backups, restore drills, and storage in an appropriate failure domain.

**Wrong:** "Deleting a Pod deletes PVC data."  
**Right:** Pods and PVCs have separate lifecycles; persistence depends on backing volumes, retention, and reclaim policies.

**Wrong:** "Deleting a PVC only cleans up the Kubernetes object and cannot delete data."  
**Right:** With `reclaimPolicy: Delete`, the underlying volume can be deleted by the controller/provider.

**Wrong:** "Keeping a `Retain` PV means it can immediately be given to another tenant."  
**Right:** Old data may still reside on the backend; require owner confirmation, sanitization, `claimRef` checks, and security review.

**Wrong:** "A replicated storage backend equals having backups."  
**Right:** Replication replicates bad writes and deletions; independent backups and restore tests remain vital.

**Wrong:** "Using `hostPath: /dev/sdb` is how you emulate a raw block PVC on kind."  
**Right:** That accesses a host device directly, risking Node damage and bypassing CSI/PV/PVC lifecycles and capabilities.

**Wrong:** "A raw PVC won't bind, so just create a static PV pointing to any existing disk."  
**Right:** A static PV with the wrong `volumeHandle` or pointing to another system's data can cause catastrophic data loss.

**Wrong:** "To switch Filesystem ↔ Block, just edit `volumeMode` on the PVC and Pod template."  
**Right:** That is a data interface change requiring a new compatible PVC and a verified migration; never patch in-place when data exists.

**Wrong:** "`kubectl apply --dry-run=server` succeeding proves CSI will attach and the Pod can write."  
**Right:** Dry-run validates API/admission only and never exercises the data path.

## 19. Quick-reference table

| If you need… | Right choice | Must verify |
|---|---|---|
| `/data` directory holding files | `volumeMode: Filesystem` + `volumeMounts` | StorageClass, permissions, filesystem, backups |
| `/dev/app-data` device | `volumeMode: Block` + `volumeDevices` | CSI raw support, runtime device permissions, app layout |
| Database using a data directory | Usually Filesystem PVC | Vendor support, backup consistency, fsync, security |
| Engine operating on raw sectors | Raw Block when officially supported | Device ownership, fencing, I/O alignment, recovery |
| Volume provisioned in the Pod's zone | `WaitForFirstConsumer` if suitable | Scheduler/topology/StorageClass |
| Restrict to one writer Pod | RWOP if CSI supports it + app model | Do not confuse with RWO |
| Multi-Node shared access | RWX on supporting backend if suitable | Data concurrency/app locking |
| Expand filesystem | PVC expansion + filesystem grow | StorageClass, CSI, Node/events, `df` |
| Expand raw capacity | PVC expansion + app-specific grow | Device size, block engine metadata |
| Database backup | App-aware backup + snapshot if supported | Restore drill, consistency, RPO/RTO |
| Delete lab claim | Only after checking reclaim/owner | Backend Delete/Retain, data loss |
| Safe raw inspection | `test -b`, `ls -l` | No format/write/payload read |
| PVC won't bind | `describe pvc`, StorageClass, events | Mode, class, quota, first consumer |
| Pod won't mount | `describe pod` and CSI events | Attach/topology, `volumeMounts` vs `volumeDevices` |

## 20. Summary

**Filesystem** and **raw block** are two **interfaces for consuming persistent volumes inside a Pod**. Filesystem uses `volumeMode: Filesystem` (typically the default), exposed into containers via **`volumeMounts.mountPath`** as directories and files. Raw block uses `volumeMode: Block`, exposed via **`volumeDevices.devicePath`** as a block device. Kubernetes does not automatically format a raw block device into a filesystem; applications using raw block must be designed and supported for that interface.

Both modes can sit on similar block backends, yet they are not arbitrarily interchangeable. **PVC and PV must match in mode**, the StorageClass/CSI must support the requested capability, and the PodSpec must use the right field. AccessModes such as RWO/RWX/RWOP, topology, attach limits, and `WaitForFirstConsumer` are separate constraint axes; choosing `Block` does not automatically grant higher performance, HA, replication, or multi-writer safety.

In operations, Filesystem requires attention to mounting, `fsType`, permissions, inodes/space, and filesystem expansion. Raw Block requires attention to device paths, runtime permissions, app-specific block layouts, capacity, and data integrity. **Snapshots are not automatically application-consistent backups**, and **deleting a PVC can delete data** per `reclaimPolicy`/backend behavior. When switching modes, provision a new PVC and execute a migration with backups, quiescing, data validation, and rollback; never patch a PVC holding data or run `mkfs` casually.

Safe hands-on practice means observing a filesystem PVC via a small marker on a new claim, inspecting raw Block **strictly via read-only metadata** on a CSI verified to support it, and checking Events/CSI/Pods accurately to separate binding, scheduling, attach, and application layers. With a **desired state, least privilege, and pre-change data verification** approach, Kubernetes persistent storage can be deployed and troubleshot without compromising data integrity.
