# CSI Drivers and Using Cloud Disks or NAS in Alibaba Cloud ACK

## 1. Context: Where Does Data Go When a Pod Is Recreated?

A team operates the Orders app on **Alibaba Cloud Container Service for Kubernetes (ACK)**. One Pod writes invoice files to `/data`. When the node is upgraded, the Pod is deleted and recreated on another node; all files written to the container's ephemeral filesystem are gone. In another service, two API replicas need to read and update a shared reports directory simultaneously, yet each Pod has an isolated filesystem and cannot see the other's data.

These are two distinct storage problems:

- **Durable data for a single workload/stateful replica:** prefer **Alibaba Cloud disk (ESSD/cloud disk)** via CSI, typically with `ReadWriteOnce`, attached to a compatible node in the same Availability Zone (AZ).
- **Shared file directory across multiple Pods:** consider **File Storage NAS** via CSI, with `ReadWriteMany`, NFS protocol, and a mount target inside the appropriate VPC network.

In the **ACK Container Platform** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson bridges Kubernetes concepts with Alibaba Cloud components including ECS, VPC/vSwitch, cloud disks, NAS, OSS, RAM, encryption, monitoring, backups, and cost governance. The focus is on **deploying and operating PersistentVolumes through Container Storage Interface (CSI)**, rather than merely running a node mount command.

### Learning Objectives

After this lesson, learners can:

1. Explain the relationship `StorageClass → PersistentVolumeClaim (PVC) → PersistentVolume (PV) → CSI driver → storage service`.
2. Distinguish `csi-plugin` and `csi-provisioner` on ACK, and inspect/upgrade them in proper dependency order.
3. Choose between cloud disk and NAS based on data model, `ReadWriteOnce/ReadWriteMany`, durability, AZs, and I/O profile.
4. Create StorageClasses/PVCs and mount cloud disks into Pods; understand `WaitForFirstConsumer`, node affinity, and AZ constraints.
5. Connect existing NAS via mount targets using static PVs or dynamic NAS StorageClasses with `subpath/sharepath`.
6. Manage access permissions, encryption, reclaim policies, volume expansion, snapshots/backups, and restores.
7. Diagnose Pod `Pending`, PVC `Pending`, `FailedAttachVolume`, `FailedMount`, NFS errors, and filesystem permissions.
8. Practice verifying data persistence across Pod replacement and file sharing between two Pods.

## 2. What Does CSI Solve in Kubernetes?

A container's writable layer is not built for durable critical state. A Pod can be deleted, rescheduled, replaced by a new Deployment revision, or moved to another node. Kubernetes provides **Volumes**, **PVs**, **PVCs**, and **StorageClasses** to decouple data lifecycle from container lifecycle.

```mermaid
flowchart TD
    APP["Pod / Deployment / StatefulSet"] --> PVC["PersistentVolumeClaim<br/>need: size, access mode, class"]
    PVC --> SC["StorageClass<br/>driver, parameters, reclaim, binding"]
    SC --> CSI["CSI provisioner/controller"]
    CSI --> PV["PersistentVolume<br/>volumeHandle + topology"]
    PV --> BACKEND["Alibaba Cloud disk or NAS"]
    CSI --> NODE["csi-plugin on node"]
    NODE --> APP
```

**How to read this:** developers declare a PVC without necessarily provisioning a disk manually. When the PVC references a dynamically provisioned StorageClass, the CSI controller creates the underlying storage resource and matching PV. When a Pod is scheduled onto a node, the CSI node plugin executes attach/stage/publish/mount steps. PV/PVC lifecycles are independent; deleting a Pod **does not delete** the underlying data.

| Component | Role | Inspect via |
| --- | --- | --- |
| `StorageClass` | Volume provisioning template: CSI provisioner, disk type, reclaim policy, binding mode | `kubectl get sc` |
| `PersistentVolumeClaim` (PVC) | Request for size, access mode, and class in a namespace | `kubectl get pvc -A` |
| `PersistentVolume` (PV) | Provisioned or pre-registered storage resource; holds CSI `volumeHandle` | `kubectl get pv` |
| `Pod.spec.volumes` | References the PVC | `kubectl describe pod` |
| `volumeMounts` | Mount path visible inside container | `kubectl exec ... -- df -h` |
| CSI controller/provisioner | Creates, deletes, resizes, snapshots volumes per driver capabilities | ACK Add-ons, events/logs |
| CSI node plugin | Attaches/mounts/unmounts volumes on nodes | ACK Add-ons, DaemonSet, and events/logs |
| Real storage backend | ECS cloud disk or NAS file system/mount target | ECS/NAS Console |

### 2.1. Static Provisioning vs. Dynamic Provisioning

**Static provisioning:** an administrator pre-creates the cloud disk/NAS and defines a PV pointing to it; developers create PVCs to bind. Fits pre-existing data, strict storage ID control, or migrations.

**Dynamic provisioning:** developers create a PVC specifying `storageClassName`; the CSI provisioner creates the backend storage and PV automatically. Fits multi-replica StatefulSets, ephemeral environments, and automated infra.

Both modes can coexist in an ACK cluster. **Do not confuse** the Pod mount path (like `/data`) with the NAS mount target or cloud disk device; they operate at different layers.

### 2.2. A PV Is Not a Business Data Backup

A PV is a Kubernetes object describing storage. Deleting a PV/PVC may leave data intact, yet **can delete the backend storage too** if reclaim policy and driver dictate it. Conversely, setting `Retain` on a PV is **not a backup** if the cloud disk itself suffers logical corruption, overwrites, or manual deletion.

## 3. CSI Components on ACK: Inspect Before Creating Volumes

Per ACK documentation updated September 2026, managed ACK clusters install these CSI add-ons by default:

- **`csi-plugin`**: runs on worker nodes (typically as a DaemonSet) and handles node/filesystem operations such as mount/unmount and formatting when applicable.
- **`csi-provisioner`**: controller component handling dynamic provisioning, resizing, deletion, and snapshots; runs as a Deployment when in unmanaged mode.
- **`storage-operator`**: manages lifecycles of storage components, including dependency order during upgrades.

**Important:** Newer ACK clusters may use **managed `csi-provisioner` mode**, run by ACK itself, so seeing no provisioner Pod in `kube-system` is **insufficient evidence that the add-on is missing**. The authoritative check is ACK Console → **Clusters → select cluster → Components and Add-ons → Volumes** for status and version info.

Useful read-only commands on an authorized cluster:

```bash
kubectl get storageclass
kubectl get csidriver
kubectl get pv
kubectl get pvc -A
kubectl get daemonset -n kube-system
kubectl get events -A --sort-by=.lastTimestamp
```

Never run `kubectl delete daemonset csi-plugin` to "reset" storage in Production. Taking down mount plugins impacts multiple running workloads simultaneously.

### 3.1. CSI Upgrade Order

Per add-on management docs: **`storage-operator → csi-provisioner → csi-plugin`**. Before upgrading, verify Kubernetes version, plugin/provisioner changelogs, whether FlexVolume migration is complete, compatibility with existing PVs, and maintenance windows.

ACK also notes `csi-plugin` must read **ECS instance metadata** to determine Region/AZ/node. Locking down the metadata service overly aggressively without using supported hardened modes can break CSI even when app Pods have normal networking. Never fix it by opening broad RAM permissions; check docs for your exact add-on version.

### 3.2. FlexVolume and Legacy Documentation

Alibaba Cloud previously used **FlexVolume**. Examples containing `alicloud/disk`, `alicloud/nas`, or `flexVolume:` apply to legacy clusters; on modern ACK, prefer **CSI**:

```text
Cloud disk CSI: diskplugin.csi.alibabacloud.com
NAS CSI:        nasplugin.csi.alibabacloud.com
OSS CSI:        ossplugin.csi.alibabacloud.com (outside lesson scope)
```

Migrating from FlexVolume to CSI must follow official migration procedures and release compatibility; **never switch by editing `provisioner` on an existing StorageClass** holding Production data.

## 4. Cloud Disk vs. NAS: Decision Criteria

| Criterion | Cloud disk (ESSD/ESSD AutoPL...) | File Storage NAS |
| --- | --- | --- |
| Access model | Block device, filesystem on disk | File share via NFS |
| Primary use cases | Stateful replicas needing steady I/O: DBs, middleware, queue partitions | Multiple Pods sharing directories: file uploads, shared assets, datasets |
| CSI provisioner | `diskplugin.csi.alibabacloud.com` | `nasplugin.csi.alibabacloud.com` |
| Common access mode | `ReadWriteOnce` (RWO) | `ReadWriteMany` (RWX) |
| AZ scope | Typically attaches only to nodes in the same AZ as the disk | NAS shared across nodes/AZs within supported Region/VPC |
| Data per replica | Usually each replica has its own disk/PVC | One PVC can be shared across multiple Pods |
| Storage performance | Depends on ESSD tier, PL/IOPS/throughput, and ECS instance | Depends on NAS tier, network, metadata, and client concurrency |
| Provisioning | Static or dynamic | Static; dynamic `subpath/sharepath/filesystem` per CSI version |
| Data protection | Cloud disk snapshots, app/DB backups | NAS recycle bin/backups, snapshots per service tier |
| Backend connectivity | Disk attached directly to ECS node | NAS mount target, VPC, NFS permission group, routes |
| Reclaim | Deleting PVC can delete cloud disk if `Delete` | Depends on StorageClass, `archiveOnDelete`, and NAS mode |

**OSS is not a direct substitute for either type.** For apps accessing objects via API, OSS suits images, videos, documents, and long-term archiving; mounting OSS via CSI/FUSE has non-POSIX filesystem semantics and distinct trade-offs. Neither `emptyDir` nor `hostPath` replaces cloud disks/NAS across Pod/node replacements.

### 4.1. Two Illustrative Scenarios

**Internal Orders database:** one PostgreSQL Pod needs an isolated volume with measurable IOPS and latency, and two Pods must never mount the same data directory simultaneously. Choose `ReadWriteOnce` cloud disk if the engine/architecture fits; Production still needs replication/backups. Typically enterprises choose RDS rather than self-hosting PostgreSQL on ACK.

**Orders API invoice uploads:** two or more Pods on different nodes must read and write `/srv/invoices` concurrently. Choose General-purpose NAS NFS + `ReadWriteMany`, while designing unique filenames, permissions, and concurrent-write controls. If files are immutable PDFs/images, consider calling the OSS SDK instead.

## 5. Understanding RWO, RWX, and AZ Scope

Kubernetes defines access modes as follows:

| Mode | Abbreviation | Core meaning | Example |
| --- | --- | --- | --- |
| `ReadWriteOnce` | RWO | Volume can be mounted read-write by **one node** at a time | Cloud disk |
| `ReadOnlyMany` | ROX | Can be mounted read-only by many nodes | Suitable read-only datasets |
| `ReadWriteMany` | RWX | Can be mounted read-write by many nodes | NAS NFS |
| `ReadWriteOncePod` | RWOP | Only one Pod uses the volume if driver/cluster supports it | Workloads needing single-Pod writer |

**RWO is a node-level limit, not strictly single-Pod exclusivity.** Multiple Pods on the same node can sometimes mount the same RWO volume simultaneously; never rely on RWO as a business lock. If a single writer is mandatory, use StatefulSet/leader election/DB locking, or RWOP when truly supported by the CSI driver.

### 5.1. Which AZ Does a Cloud Disk Belong To?

Most Alibaba Cloud disks are **zonal** resources; a disk in AZ A cannot attach to an ECS node in AZ B. 2026 ACK docs note **ESSD zone-redundant cloud disks** as an exception where Region, disk type, and cluster features support it. Do not assume this exception applies to every ESSD.

```text
AZ A:
  Pod orders-db-0 -> PVC -> PV -> Cloud disk in AZ A

AZ B:
  Pod orders-db-1 -> PVC -> PV -> Separate cloud disk in AZ B

Pod orders-db-0 rescheduled to AZ B
  -> standard AZ A cloud disk CANNOT attach
  -> requires AZ A node or disk-compatible DR/migration strategy
```

Running two StatefulSet replicas across two AZs **does not replicate data between the two disks**. Consistency/replication is handled by the database, application, or backup service.

### 5.2. NAS Shared Across Different AZs

General-purpose NAS can serve clients across multiple AZs within the same Region and valid network. It does not automatically coordinate safe concurrency when two apps edit the same file; choose NFSv3/v4.0 carefully and implement locking, atomic renames, retries, and tests in the app. For Extreme NAS, co-locate compute in the same AZ as NAS per performance guidelines.

**Conclusion:** Cloud disks behave as **per-AZ isolated volumes**, while NAS behaves as a **networked file share**; pick based on semantics and failure domains, not GiB price alone.

## 6. Preparing Before Deploying StorageClasses

### 6.1. VPC, vSwitches, AZs, and Capacity

Suppose an ACK managed Pro cluster in a two-AZ Region:

```text
VPC orders-prod:      10.42.0.0/16
Node vSwitch AZ A:    10.42.0.0/24
Node vSwitch AZ B:    10.42.1.0/24
Pod/ENI IP pool:      per active CNI (Terway/Flannel)
NAS mount target:     NFS endpoint inside the same VPC
Disk resource:        cloud disk created in node's AZ
Cloud credentials:    RAM role configured per ACK CSI
```

**Pre-flight checks:** sufficient IPs/ENIs for nodes/Pods; Region/AZ supports target cloud disk type; disk/node quotas; CSI RAM role; NAS file system/mount target **Available** with permission group allowing NFS clients; cluster/CSI add-on versions compatible.

### 6.2. Built-in StorageClasses

ACK often provisions default StorageClasses, for example:

- `alicloud-disk-topology-alltype` – auto-selects compatible disk types, uses `WaitForFirstConsumer`, recommended by Alibaba Cloud for multi-AZ.
- `alicloud-disk-essd` – ESSD, defaulting to PL1 per current docs.
- `alicloud-disk-ssd` or `alicloud-disk-efficiency` – where Region/type and instances support them.

Run `kubectl get sc` and `kubectl describe sc <sc-name>` on the **real cluster** rather than assuming identical names everywhere. Never edit ACK-managed default StorageClasses just to change `Delete` to `Retain`; create a **new named** StorageClass with your application's policy.

### 6.3. Permissions and Operational Separation

The CSI controller/node add-on needs cloud disk/NAS RAM rights. Kubernetes developers need RBAC permission to create PVCs in their namespace, **not necessarily ECS API permission to create/delete cloud disks directly**. RAM governs cloud services while Kubernetes RBAC governs cluster objects. If using KMS/encrypted disks, ensure required key permissions are included.

## 7. Cloud Disk Practice: StorageClass with WaitForFirstConsumer

The example below illustrates an **ESSD** with `ext4` filesystem and backend-preserving reclaim policy. Run only in an **authorized lab cluster** after checking AZ disk quotas/types.

```yaml
# disk-sc.yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: orders-essd-retain
provisioner: diskplugin.csi.alibabacloud.com
parameters:
  type: cloud_essd
  fstype: ext4
  performanceLevel: PL1
reclaimPolicy: Retain
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

**Explanation:**

- `provisioner`: ACK Disk CSI driver provisions PVs/cloud disks.
- `type: cloud_essd`: selects ESSD; availability depends on AZ/instance family.
- `performanceLevel: PL1`: performance tier example; verify minimum size and performance thresholds for ESSD.
- `reclaimPolicy: Retain`: preserves the disk after PVC deletion for operator handling.
- `allowVolumeExpansion: true`: permits PVC expansion if cluster/CSI/disk satisfy requirements.
- `WaitForFirstConsumer`: defers disk creation until the scheduler picks the node/AZ for the consuming Pod.

**Why not `Immediate`?** With `Immediate`, a disk may provision in AZ A before any Pod is scheduled. If eligible nodes only exist in AZ B, the `Bound` PVC leaves the Pod `Pending` due to volume node affinity. `WaitForFirstConsumer` coordinates CSI with the scheduler to avoid this mismatch.

### 7.1. PVC Requesting a Cloud Disk

```yaml
# disk-pvc.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-disk-pvc
  namespace: orders-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: orders-essd-retain
  resources:
    requests:
      storage: 20Gi
```

ACK docs note ESSD PL1 defaults to a **20 GiB minimum** in example classes. Verify limits per disk type/PL and actual billing; do not specify `1Gi` expecting every disk type to support 1Gi provisioning.

Create the namespace and resources:

```bash
kubectl create namespace orders-lab
kubectl apply -f disk-sc.yaml
kubectl apply -f disk-pvc.yaml
kubectl get pvc -n orders-lab
kubectl get sc orders-essd-retain
```

**Expected behavior:** with `WaitForFirstConsumer`, the PVC remains `Pending` until the first Pod referencing it is scheduled onto a node. **Do not rush to edit the StorageClass or delete the PVC** simply seeing `Pending` immediately after apply; read events.

### 7.2. Pod Reading/Writing Data on Disk

```yaml
# disk-pod.yaml - test Pod example, NOT a Production database
apiVersion: v1
kind: Pod
metadata:
  name: orders-disk-check
  namespace: orders-lab
spec:
  restartPolicy: Always
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            date >> /data/heartbeat.txt
            sleep 15
          done
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-disk-pvc
```

Deployment commands:

```bash
kubectl apply -f disk-pod.yaml
kubectl get pods -n orders-lab -o wide
kubectl get pvc -n orders-lab
kubectl get pv
kubectl describe pvc orders-disk-pvc -n orders-lab
kubectl exec -n orders-lab orders-disk-check -- cat /data/heartbeat.txt
```

Once the Pod is `Running`, the disk is attached/mounted on the node in the chosen AZ. To verify durability in **lab**, delete only the Pod and recreate it from the same manifest and PVC; data on the volume persists as long as disk/claim remain untouched. If the scheduler tries picking a node in a different AZ than the existing disk, the Pod waits for a matching-AZ node; that is a topology constraint, not data migrating automatically across zones.

**Caution:** this test Pod writes continuously. Real applications using cloud disks need graceful shutdown and flushing; never delete nodes/volumes holding Production databases as a test.

## 8. StatefulSet: Each Replica Usually Gets Its Own PVC and Cloud Disk

For databases, queues, or stateful workloads, **StatefulSet `volumeClaimTemplates`** creates a separate PVC per replica. Example:

```yaml
# StatefulSet excerpt, not a complete manifest
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: orders-stateful
  namespace: orders-lab
spec:
  serviceName: orders-stateful-headless
  replicas: 2
  selector:
    matchLabels:
      app: orders-stateful
  template:
    metadata:
      labels:
        app: orders-stateful
    spec:
      containers:
        - name: app
          image: registry.example.invalid/orders/stateful:v1
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: [ReadWriteOnce]
        storageClassName: orders-essd-retain
        resources:
          requests:
            storage: 20Gi
```

Generated PVCs are named `data-orders-stateful-0`, `data-orders-stateful-1`; each claim binds its own PV/disk. Using `.invalid` image prevents mistaking this for a runnable deployment; running for real requires a matching headless Service, valid image/entrypoint, and app/data replication setup.

**Two separate disks do not sync automatically.** For PostgreSQL replicas, configure streaming replication or DB-supported mechanisms. If a Pod moves to an incompatible AZ, its PVC stays bound to the disk's AZ; plan scheduling rules, per-AZ capacity, and data failover.

## 9. Cloud Disks and AZ Handling Across Pod or Node Replacement

### 9.1. What Happens When a Node Fails?

**Same AZ:** if node A fails, the cloud disk can generally detach from the failed node and attach to node B in the **same AZ** per supported workflows. This takes time for fencing, detach/attach, mount, and filesystem checks.

**Different AZ:** if the disk is standard zonal in AZ A and the scheduler tries placing the Pod in AZ B, attachment fails. Adding nodes in AZ B **does not turn** an AZ A disk into multi-AZ storage. Surviving a whole-AZ outage requires cross-AZ data replication, backups/restores, or zone-redundant disks **if product and workload truly support them**.

### 9.2. Choosing `volumeBindingMode` Correctly

| Scenario | `Immediate` | `WaitForFirstConsumer` |
| --- | --- | --- |
| Single-AZ cluster, co-located nodes | May work | Also works |
| Multi-AZ cluster | Risks provisioning disk in a different AZ than Pod | **Recommended** to align with Pod topology |
| PVC without consuming Pod yet | May create PV immediately | `Pending` is normal |
| Pod has AZ nodeAffinity/selector | Must match already-created disk AZ | Provisioner picks AZ per scheduling |
| PVC/PV already bound to old disk | Does not move disk | Does not alter topology once disk exists |

With multiple AZs, configure topology-aware StorageClasses and check node labels via `kubectl get nodes -L topology.kubernetes.io/zone`. **Never set `spec.nodeName` directly to force a Pod onto a node with a `WaitForFirstConsumer` PVC**: doing so bypasses parts of the scheduler and can leave the PVC stuck Pending. Prefer `nodeSelector`, `nodeAffinity`, or topology spread constraints.

### 9.3. Limits and Quotas

Attachable disk count also depends on ECS instance type, node limits, disk family, ECS quotas, and CSI limits. During StatefulSet scaling, attach failures can stem from exhausting per-node disk slots even when the AZ has plenty of storage. Track volumes/node, capacity, IOPS, startup times, and headroom.

## 10. Online Cloud Disk Expansion and Snapshots

### 10.1. Online Expansion

Per ACK docs updated 16/07/2026, cloud disk CSI supports **online expansion** by increasing the storage request in the PVC when:

- Kubernetes cluster meets the supported version (docs cite 1.16+).
- StorageClass sets `allowVolumeExpansion: true`.
- Underlying disk category supports online resize; basic disks are unsupported.
- Consuming Pod is `Running` and driver/filesystem support resizing.
- Operator created a **snapshot/backup prior to resizing**.

Lab example expanding PVC from 20Gi to 40Gi:

```bash
# Run only after confirming snapshots/backups and resize support.
kubectl patch pvc orders-disk-pvc -n orders-lab \
  --type merge -p '{"spec":{"resources":{"requests":{"storage":"40Gi"}}}}'
kubectl get pvc orders-disk-pvc -n orders-lab
kubectl describe pvc orders-disk-pvc -n orders-lab
kubectl exec -n orders-lab orders-disk-check -- df -h /data
```

**Expansion does not mean shrinking.** Kubernetes PVCs have no standard shrink workflow; reducing disk size/cost typically requires controlled data copy to a smaller new volume and workload swap. If an existing StorageClass lacks `allowVolumeExpansion`, do not edit ACK-managed StorageClasses directly; create a new class and plan migration.

### 10.2. Disk Volume Snapshots

ACK supports Kubernetes `VolumeSnapshot`, `VolumeSnapshotClass`, and `VolumeSnapshotContent` via CSI when features and CRDs are installed. Snapshots rely on ECS snapshots and **incur snapshot storage fees**. A new PVC can use `dataSource` to restore from a snapshot under supported conditions.

```text
App PVC -> PV -> Cloud disk
                   |
              VolumeSnapshot
                   |
           ECS disk snapshot
                   |
         New PVC via dataSource
                   |
           Restore-test Pod
```

You do not need to delete the existing PVC to test a snapshot restore. Create a **new PVC and new Pod in lab**, verify checksums/data, and only then plan application cutover. For actively writing databases, disk-level snapshots may require **application quiescing/DB backups** for consistency; never assume raw snapshots are transaction-consistent.

**Note:** `VolumeSnapshotClass` objects managed by ACK Backup Center should not be edited/deleted arbitrarily; inspect installed snapshot CRDs/controllers and CSI versions before applying manifests.

## 11. NAS: File System and Mount Target Must Exist First

Unlike standard cloud disks provisioned per PVC, the typical NAS workflow is:

1. Create a **General-purpose NAS file system** via NAS Console/API.
2. Select the **NFS** protocol at creation for ACK NAS CSI compatibility.
3. Create or use a **mount target** in the **same VPC** as the ACK cluster per instructions.
4. Attach a **permission group** to the mount target permitting client/node source access.
5. Choose a NAS directory like `/orders` or `/k8s` (pre-created or auto-created by CSI per mode).
6. Register NAS in ACK via a static PV or dynamic StorageClass.

```text
ACK Cluster / VPC orders-prod
    |
    +-- Node AZ A -> Pod A ----+
    |                         |
    +-- Node AZ B -> Pod B ----+--> NAS CSI --> NFS mount target --> NAS file system
                              |
                         shared directory
```

**Critical VPC rule:** ACK NAS CSI docs require the mount target to reside in the **same VPC** as the cluster for standard deployments. Cross-VPC/on-prem or CEN designs need dedicated validation; never treat a NAS mount target as a public endpoint open to the Internet.

### 11.1. General-Purpose vs. Extreme NAS

| NAS type | Protocol/properties | Selection hint |
| --- | --- | --- |
| General-purpose NAS | NFSv3/NFSv4.0 for NFS file systems, supports cross-zone mounting per guides | Shared web files, RWX volumes, multi-node datasets |
| Extreme NAS | NFSv3, optimized for provisioned high-performance workloads | Low-latency apps; co-locate compute in same AZ to cut latency |
| SMB NAS | File share for Windows/SMB | Do not reuse these **NFS NAS CSI** examples to mount SMB |

For ACK managed CSI in this lesson, use **NFS**; never swap `nasplugin.csi.alibabacloud.com` onto SMB without verifying feature support.

### 11.2. NFS Access Controls

NAS mount targets and permission groups restrict **source IPs/CIDRs**, RO/RW access, and squash behavior. Still, a successful mount does not guarantee Pod processes can write files: **POSIX UID/GID/mode/ACL**, root squash, and container `securityContext` also govern writes.

Never whitelist all VPC IP ranges with unrestricted `no_root_squash` just to bypass `Permission denied`; identify exact node/CSI source IPs and application UIDs.

## 12. Static NAS: Shared PV and PVC from an Existing File System

**Static NAS PVs** suit pre-existing NAS directories where the Platform team wants explicit control over which backend mounts. The manifest below uses an **illustrative mount target address**; replace it with the real address from the NAS Console before applying.

### 12.1. Static `ReadWriteMany` PV

```yaml
# nas-static-pv.yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: orders-nas-pv
spec:
  capacity:
    storage: 5Gi
  accessModes:
    - ReadWriteMany
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  csi:
    driver: nasplugin.csi.alibabacloud.com
    volumeHandle: orders-nas-pv
    volumeAttributes:
      server: "REPLACE_WITH_REAL_NAS_MOUNT_TARGET"
      path: "/orders"
  mountOptions:
    - "nolock,tcp,noresvport"
    - "vers=3"
```

Notes:

- `volumeHandle` must be a unique PV identifier following driver rules; this static example matches `metadata.name`.
- `server` must be the **actual mount target DNS name**, with no leftover placeholders.
- `path: /orders` is the NAS directory (General-purpose NAS); on Extreme NAS, root is `/share` and paths must start with `/share`.
- `storage: 5Gi` on a **static NAS PV** primarily serves PVC matching; it is **not a hard quota** capping NAS writes at 5Gi.
- `Retain` preserves the backend when the PVC is deleted, yet operators must still control who can mount/rebind the volume and handle cleanup.

### 12.2. PVC Binding Exactly to the Static PV

```yaml
# nas-static-pvc.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-nas-pvc
  namespace: orders-lab
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: ""
  volumeName: orders-nas-pv
  resources:
    requests:
      storage: 5Gi
```

`storageClassName: ""` intentionally prevents using the cluster's default StorageClass. `volumeName` pins the exact PV to bind; mismatched access modes, classes, or sizes leave the PVC Pending.

```bash
kubectl apply -f nas-static-pv.yaml
kubectl apply -f nas-static-pvc.yaml
kubectl get pv orders-nas-pv
kubectl get pvc orders-nas-pvc -n orders-lab
```

Once `Bound`, Pods can mount the PVC; nodes still need network reachability to the NAS mount target, NFS client support, and matching permission group/UIDs.

## 13. NAS with Multiple Pods: One PVC Mounted Concurrently

Example Deployment with two Pods mounting `orders-nas-pvc`. Each Pod writes to a **separate file** to avoid concurrent-write races on the same filename:

```yaml
# nas-shared-deploy.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-nas-check
  namespace: orders-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-nas-check
  template:
    metadata:
      labels:
        app: orders-nas-check
    spec:
      containers:
        - name: writer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "$(date) from $(hostname)" >> /shared/$(hostname).txt
                sleep 15
              done
          volumeMounts:
            - name: shared
              mountPath: /shared
      volumes:
        - name: shared
          persistentVolumeClaim:
            claimName: orders-nas-pvc
```

```bash
kubectl apply -f nas-shared-deploy.yaml
kubectl get pods -n orders-lab -l app=orders-nas-check -o wide
kubectl get pvc orders-nas-pvc -n orders-lab
kubectl exec -n orders-lab deployment/orders-nas-check -- ls -l /shared
```

Even when the two Pods run on different nodes, the NAS directory exposes the exact same dataset. Filenames containing hostnames/Pod names let the demo show both writers. In Production, if two Pods modify **the same file** simultaneously, the application must implement proper locking, transactions, or atomic renames. **RWX governs mountability, not application-level write safety.**

### 13.1. Why Don't Two PVCs Automatically Share Data?

One NAS file system can back many PVs/PVCs. With **`subpath`** provisioning, each PVC maps to its own dedicated subdirectory and cannot see another PVC's files. With **`sharepath`**, PVs created from that StorageClass point to the same NAS path, letting multiple PVCs view the same dataset. Choose the right mode to prevent accidental cross-namespace data leakage.

## 14. Dynamic NAS: `subpath`, `sharepath`, and `filesystem`

Alibaba Cloud NAS CSI supports these dynamic provisioning modes:

| `volumeAs` | How PV maps to NAS | When to use | Risk |
|---|---|---|---|
| `subpath` | CSI creates a unique subdirectory per PV/PVC inside an existing NAS file system | Many apps need directory isolation on one shared NAS | Not an absolute security boundary by itself; pair with UID/GID/ACL |
| `sharepath` | All PVs point to the same StorageClass directory | Multiple PVCs need access to one shared dataset | Easy to leak data across namespaces unintentionally |
| `filesystem` | Provisions a dedicated NAS file system/mount target per PVC per driver support | Requires file-system-level isolation | Usually higher cost and quota consumption; not recommended by default |

Per NAS docs updated October 2026, `subpath` requires **CSI plugin version 1.31.4 or later**. Verify your add-on version before use rather than copying newer YAML onto older CSI clusters.

### 14.1. Dynamic StorageClass Example Using `subpath`

```yaml
# nas-dynamic-sc.yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: orders-nas-subpath-retain
provisioner: nasplugin.csi.alibabacloud.com
parameters:
  volumeAs: subpath
  server: "REPLACE_WITH_REAL_NAS_MOUNT_TARGET:/k8s"
  archiveOnDelete: "true"
reclaimPolicy: Retain
mountOptions:
  - "nolock,tcp,noresvport"
  - "vers=3"
```

The `:/k8s` suffix is the target NAS prefix, not the mount path inside Pods. On General-purpose NAS, root is `:/`; if `/k8s` does not exist yet, follow driver behavior (CSI auto-creates paths in supported modes). On Extreme NAS, paths must begin with `/share`.

**`archiveOnDelete` only matters when `reclaimPolicy` is `Delete`.** With `archiveOnDelete: "true"`, NAS docs state the subdirectory is renamed to `archived-{pvName}.{timestamp}` instead of hard deletion when releasing the PV; with `"false"`, the subdirectory can be permanently deleted. **`Retain` in this example preserves the PV/data**, so never rely on `archiveOnDelete` as a backup.

### 14.2. PVC Using Dynamic NAS StorageClass

```yaml
# nas-dynamic-pvc.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports-nas-pvc
  namespace: orders-lab
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: orders-nas-subpath-retain
  resources:
    requests:
      storage: 5Gi
```

```bash
kubectl apply -f nas-dynamic-sc.yaml
kubectl apply -f nas-dynamic-pvc.yaml
kubectl get pvc reports-nas-pvc -n orders-lab
kubectl get pv
```

With NAS, `5Gi` in a PVC/StorageClass is not always an enforced filesystem quota. **Directory quota for dynamic NAS** is a separate feature supported conditionally on **General-purpose NAS** and qualifying CSI versions; configure required parameters such as `allowVolumeExpansion` and test enforcement rather than assuming a `5Gi` PVC stops writes at byte 5Gi.

### 14.3. `sharepath` and Isolation

If two namespaces intentionally share a dataset, `volumeAs: sharepath` pointing to the same `server:/path` works. However, for customer records, never share one `sharepath` across teams purely for convenience: data can be cross-read or overwritten unless permission groups and POSIX/ACLs isolate it. `subpath` is usually a safer starting point per app.

## 15. Reclaim Policy: A Small Operation Can Delete Real Data

```text
Pod deleted
   └── PVC/PV remain intact (normally)

PVC deleted
   ├── reclaimPolicy = Delete
   │     └── CSI cleans up PV and backend per driver/type
   │           cloud disk: may delete the disk
   │           NAS subpath: may archive/delete directory per config
   │
   └── reclaimPolicy = Retain
         └── PV becomes Released, backend storage preserved
               operator must manage rebinding and data cleanup
```

| Policy | Cloud disk CSI | NAS CSI | Risk |
| --- | --- | --- | --- |
| `Delete` | Deletes PV and backing cloud disk per driver rules | Depending on `volumeAs` and `archiveOnDelete`, cleans subdirectory or whole filesystem in matching mode | Permanent data loss without backups |
| `Retain` | Preserves cloud disk for operator action | Preserves NAS backend/data and PV requiring admin action | Lingering storage charges; needs cleanup workflow |

**Important operational reality:** after deleting a PVC with `Retain`, the PV typically enters `Released` state holding the old PVC's `claimRef`. Recreating a PVC with the same name **will not automatically rebind** that PV; operators must execute a reviewed reclaim/rebind procedure matching data and governance rules. Never delete `claimRef` or PVs manually in Production without understanding the mechanics and verifying the exact disk/file system.

### 15.1. Safe Lab Cleanup Rules

1. Back up outputs worth keeping and check all Pods still referencing the PVC.
2. Delete test **Pods/Deployments** first and wait for volumes to unmount.
3. Inspect `kubectl get pvc,pv`, `reclaimPolicy`, and backend IDs in ECS/NAS Console.
4. Delete PVCs only after confirming impact; with `Delete`, backends may be destroyed.
5. With `Retain`, schedule releasing orphaned cloud disks/files and snapshots once unneeded.
6. Never delete a NAS mount target while Pods still mount it, as doing so hangs node I/O.

**Production:** backups/restores and data owner approval must precede any reclaim policy change or cleanup.

## 16. Securing the Data Path: RAM, Security Groups, NAS Permissions, and POSIX

### 16.1. Two Independent Permission Tiers

**Alibaba Cloud RAM:** the CSI controller/node add-ons need scoped ECS/NAS/KMS API rights to provision/attach/detach volumes. Developers get Kubernetes RBAC to create PVCs, not blanket RAM access to manage every cloud disk in the account.

**Storage-level permissions:** NAS permission groups restrict source IPs/CIDRs and read/write, while POSIX UID/GID/mode, ACLs, or root squash control which processes can read/write files. Mounted cloud disks follow filesystem/OS permissions and `securityContext`; encrypted disks also depend on KMS settings.

| Control | Cloud disk | NAS |
| --- | --- | --- |
| IAM/RAM | Rights to create/attach/resize/snapshot disks | Rights to create NAS/mount targets and edit policies |
| Kubernetes RBAC | Who creates PVCs/Pods and mounts volumes | Who creates PVCs/PVs and mounts shared datasets |
| VPC/SG/network | Node must attach disks in supported AZ | Routes/DNS/TCP 2049, NFS permission group |
| File permissions | UID/GID, filesystem, mount path | UID/GID/ACL/root squash on NAS |
| Encryption at rest | Cloud disk encryption/KMS per type | NAS encryption/KMS per file system type |
| Encryption in transit | Infrastructure disk attach; app TLS independent | Plain NFS lacks TLS by default; evaluate NAS access points/TLS if required |
| Audit | ECS API/CSI events and snapshot changes | NAS config changes, filesystem access per logging solution |

### 16.2. `fsGroup` and Pod Startup Latency

When containers run as non-root UIDs, teams often add:

```yaml
# Pod securityContext excerpt; use only after checking ownership.
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
```

However, NAS CSI docs warn that `fsGroup` can cause kubelet to recursively `chown`/`chmod` after mounting. On NAS directories holding millions of files, Pod startup can slow dramatically. Prefer pre-normalizing NAS directory ownership via a dedicated process, and inspect `fsGroupChangePolicy` and driver support.

**Never fix `Permission denied` by running `chmod -R 777` across the share.** Inspect runtime user, root squash, permission groups, paths, mount options, and actual NAS traits.

### 16.3. Privacy and Multi-Tenancy

One `ReadWriteMany` PVC can be mounted by many Pods; it is an intentional data-sharing mechanism, not a tenant-isolation boundary. For customer data owned by different teams, separate NAS directories/file systems, quotas, UIDs/ACLs, namespaces/RBAC, and runtime permissions. Where stronger separation is mandatory, give each workload its own cloud disk or NAS filesystem per organizational policy.

## 17. Performance, Scaling, and HA: What CSI Does Not Do for Your App

### 17.1. Cloud Disk

- Measure IOPS, throughput, p95/p99 latency, and capacity against disk type/PL, disk size, and ECS instance limits.
- Use `ReadWriteOnce` for isolated disks; do not turn a disk into a shared filesystem simply by putting `ReadWriteMany` in a PVC.
- `WaitForFirstConsumer` aligns AZ at volume creation, **not turning a zonal disk into a cross-AZ volume**.
- On node replacement, detach/attach takes time; for DBs, verify crash recovery and transaction consistency.
- For HPA/scaling replicas, use StatefulSets and data replication instead of letting multiple processes write to one disk.

### 17.2. NAS

- Measure throughput, IOPS, metadata latency, small-file counts, client concurrency, and network bandwidth.
- Two Pods mounting RWX NAS can still hit file locks, race conditions, or stale client caches under NFS coherence semantics.
- NFSv3 is commonly recommended in NAS docs for performance, while NFSv4.0 has different locking semantics; pick by workload and NAS type.
- Cross-AZ NAS adds latency; Extreme NAS especially favors co-location in the same AZ as compute.
- Never deploy a shared NFS mount target without monitoring availability, DNS, permission groups, timeouts, and backups.

### 17.3. HA Differs from Backups

| Incident | Cloud disk/PVC | NAS/PVC | Supplementary plan |
| --- | --- | --- | --- |
| Pod deleted | Data persists if PVC/backend kept | Data persists on NAS | Test Pod recreation |
| Node fails in same AZ | Detach/attach disk to healthy node | New node remounts NAS | Readiness, restarts, and timeouts |
| Entire AZ fails | Zonal disk normally cannot attach in other AZs | NAS may remain usable from other AZs per type/Region/network | Replicas/DR and spare capacity |
| User deletes files | Files lost | Files lost for all Pods | Snapshots, NAS recycle bin/backups |
| Accidental deletion of `Delete` PVC | Disk may be deleted | Directory/backend may be deleted | `Retain`/approval/backup before cleanup |
| Bad DB schema or app write | Snapshots may not be transaction-consistent | File share does not fix correctness | App/DB backups and restore drills |

Storage service durability **does not guarantee** application RTO/RPO. Each team must rehearse Pod/node failures, snapshot/backup restores, and business data validation.

## 18. Diagnostics: Pod Pending, PVC Pending, Mount Errors, and Permissions

### 18.1. Ordered Diagnostic Chain

```text
Pod Pending / ContainerCreating?
  |
  +-- Has PVC? Right namespace and storageClassName?
  |
  +-- PVC Pending because WaitForFirstConsumer awaits Pod scheduling?
  |
  +-- CSI driver/provisioner healthy? What do Events say?
  |
  +-- Cloud disk right AZ, type, quota, and attach slots?
  |         or
  +-- NAS mount target DNS/VPC/permission group/port valid?
  |
  +-- PV/PVC Bound? VolumeAttachment/Node mount succeeded?
  |
  +-- Pod Running yet app cannot read/write?
            -> UID/GID, ACL, root squash, fsGroup, filesystem
```

Read-only diagnostic commands:

```bash
kubectl get pods -A -o wide
kubectl get pvc -A
kubectl get pv
kubectl get sc
kubectl describe pod orders-disk-check -n orders-lab
kubectl describe pvc orders-disk-pvc -n orders-lab
kubectl get events -n orders-lab --sort-by=.lastTimestamp
kubectl get volumeattachments.storage.k8s.io
kubectl get nodes -L topology.kubernetes.io/zone
```

**Console checks:** ACK Add-ons/Volumes, ECS Disks (disk AZ, state/attach count), and NAS File Systems/Mount Targets/Permission Groups. When `csi-provisioner` runs in managed mode, never treat the absence of a provisioner Pod in `kube-system` as a failure.

### 18.2. Common Errors

| Symptom/event | Likely cause | Action |
| --- | --- | --- |
| PVC `Pending` right after creation with `WaitForFirstConsumer` | No consumer Pod scheduled onto a node yet | Create valid Pod; inspect scheduling events |
| `pod has unbound immediate PersistentVolumeClaims` | Immediate PVC cannot bind due to class/driver/quota | Run `kubectl describe pvc`, inspect StorageClass and CSI |
| `FailedAttachVolume` / volume node affinity conflict | Zonal disk in wrong AZ or incompatible node | Check PV topology, node AZ, scheduling, disk type |
| `InvalidDataDiskCategory.NotSupported` | AZ/instance does not support cloud disk category | Update disk category/SC/placement per Region support |
| Cloud disk attach slot limit hit | Node reached maximum attached volumes | Check instance family, spread workloads/node pools |
| `MountVolume.SetUp failed` with NAS | Mount target DNS, SG, NFS port, permission group | Test network, CIFS/NFS type, and endpoint |
| `access denied by server while mounting` | Permission group blocks client or wrong export path | Verify client CIDR, NAS server, and `:/` vs. `:/share` |
| NAS PVC `Bound` yet Pod hits `Permission denied` | POSIX user/group/ACL or root squash | Check `id`, `stat`, and actual permissions inside container |
| Slow Pod startup after mounting NAS | `fsGroup` recursively changing ownership on many files | Inspect `fsGroup` policy/ownership and CSI logs |
| `Released` PV will not rebind | Unhandled `claimRef` and reclaim lifecycle | Follow reviewed reclaim/rebind runbook; avoid data loss |
| Deleting PVC wiped the disk | StorageClass reclaim set to `Delete` | Recover from snapshot/backup; fix policy going forward |
| NAS I/O hangs after deleting mount target | Target deleted while clients still mounted | Restore network/target per runbook; avoid reckless force unmounts |
| CSI plugin fails after node hardening | Blocked metadata access/role or CSI version | Check compatibility and RAM; never blindly grant root |
| CSI upgrade fails | Plugin/provisioner skew or pending FlexVolume migration | Check `storage-operator → provisioner → plugin` |

**Especially:** a `Bound` PVC is not enough to prove data works; verify the Pod mounts successfully and passes real read/write checks. Likewise, a `Running` Pod does not prove snapshots/backups restore cleanly.

## 19. Cost and Lifecycle Governance

| Cost item | Cloud disk | NAS | Operational notes |
| --- | --- | --- | --- |
| Storage | Provisioned capacity/disk type and performance level | Used or provisioned capacity per NAS tier | Logical PVC size differs from backend billing |
| Snapshots/backups | ECS snapshots, scheduled backups, and storage | NAS snapshots/recycle bin/Cloud Backup per service | Never equate retention with HA |
| Compute | ECS nodes, attachments, and app workloads | ECS nodes consuming NAS (NAS itself does not run Pods) | ECS bills even when Pods are idle |
| Network | Inter-AZ/Region and infra charges per price list | NFS traffic, cross-zone/VPC per path | Check Region/routes and real price sheets |
| Add-ons/logs | CSI/observability/backup controller | CSI/observability/CNFS if used | Auxiliary fees can be significant |
| Reclaim `Retain` | Preserved disks continue accruing charges | Preserved NAS data continues accruing charges | Audit orphaned PVCs/PVs/backends |

**FinOps scenario:** a 10-replica StatefulSet each requesting a 100Gi ESSD provisions roughly 10 separate disks, not one shared 100Gi disk. Conversely, a 1TiB NAS file system backing 10 `subpath` PVCs may share one backend; each PVC's `spec.resources.requests.storage` **does not automatically enforce** quotas or mean billing equals 10 × requested GiB.

Policies should mandate owners/tags on PVCs/PVs, backups before `Delete`, `Retain` for critical data, cleanup workflows for unused disks/NAS, and quota/cost alerts. Before migrating clusters or deleting namespaces, inspect reclaim policies **prior** to deletion.

## 20. Lab Exercise: Durable Cloud Disk and NAS Shared Between Two Pods

### 20.1. Lab Environment

Prepare an ACK managed cluster with CSI add-ons, at least one ECS worker node, and nodes in two supported AZs if testing AZ topology. Provision a **General-purpose NAS NFS** file system in the same VPC with an active mount target and permission group allowing node access. Confirm lab account ESSD quotas and budget.

**Never use Production namespaces, disks, or NAS.** Replace IDs, `REPLACE_WITH_REAL_NAS_MOUNT_TARGET`, and example CIDRs with authorized lab resources; without quota/budget, submit the design and expected outputs without claiming live verification.

### 20.2. Task A – Cloud Disk

1. Run `kubectl get sc` and check ACK Add-ons to confirm drivers, CSI versions, and default StorageClasses.
2. Create `orders-essd-retain` StorageClass with `WaitForFirstConsumer`, then create PVC `orders-disk-pvc`.
3. Observe PVC `Pending` **before** any Pod exists; explain why this state is valid.
4. Create `orders-disk-check`, confirm PVC/PV `Bound`, and verify the disk was created in the node's AZ.
5. Write data, delete **only the Pod** (keep PVC), recreate it, and confirm data survives.
6. If permitted, test online expansion from 20Gi to 40Gi after taking a snapshot; verify capacity and filesystem size.
7. Explain whether/how the zonal disk could attach in AZ B if all nodes in AZ A fail.

### 20.3. Task B – NAS

1. Identify NAS type, mount target DNS, Region/VPC, permission group, and NFS version.
2. Create static RWX PV `orders-nas-pv` pointing to the mount target, then create PVC `orders-nas-pvc`.
3. Run a 2-replica Deployment sharing the PVC and prove both Pods see each other's files.
4. Create a dynamic `subpath` StorageClass if CSI version supports it; create `reports-nas-pvc` and observe the created subdirectory/PV.
5. Explain why two dynamic `subpath` PVCs isolate datasets by default while `sharepath` shares datasets.
6. Safely simulate a `Permission denied` scenario in lab via unprivileged UID or controlled permission group, then restore policy.
7. Assess startup impact when directories contain many files and `fsGroup` is set; if unmeasured, state explicitly as a hypothesis.

### 20.4. Acceptance Test Matrix

| Code | Action | Passing criteria and evidence |
| --- | --- | --- |
| T01 | CSI Add-ons | `csi-plugin`, `csi-provisioner` in supported state; managed mode not mistaken as missing |
| T02 | Cloud disk PVC before Pod | `Pending` explained by `WaitForFirstConsumer` |
| T03 | Cloud disk Pod Running | PV Bound, disk in node's AZ, `/data` mounted cleanly |
| T04 | Replace Pod, keep PVC | `heartbeat.txt` persists |
| T05 | Resize PVC conditionally | Capacity increases, data intact, snapshot taken first |
| T06 | Static NAS PVC | PV/PVC Bound, mount target and permissions valid |
| T07 | Two NAS Pods | File written by Pod A visible in Pod B and vice versa |
| T08 | Dynamic NAS subpath | Each PVC gets an isolated subdirectory/volume |
| T09 | NAS permission denied | Diagnosed via UID/GID/SG/NAS permission group |
| T10 | Reclaim policy | Understands Delete/Retain, avoids wiping critical backends |
| T11 | AZ failover in design | Zonal disk stays single-AZ; NAS multi-AZ conditional |
| T12 | Cost review | Accounts for disks, NAS, snapshots, and lingering resources post-cleanup |

**Deliverables:** CSI/PVC/PV diagram, YAML files, node AZ/disk ID, NAS target, `kubectl get` and event outputs, verification files, permission table, snapshot/restore log, and cleanup runbook. Never delete Production VolumeAttachments/PVs or take down an AZ to complete the lab.

## 21. Production Checklist

- [ ] Classified workloads needing dedicated cloud disks vs. shared NAS, evaluating OSS/RDS where appropriate.
- [ ] CSI `storage-operator/csi-provisioner/csi-plugin` at supported versions, no FlexVolume blockers.
- [ ] Namespace/RBAC and RAM roles for CSI/developers scoped to least privilege.
- [ ] Team-managed StorageClasses created separately without altering ACK defaults.
- [ ] Cloud disks use `WaitForFirstConsumer` in multi-AZ clusters with node affinity/DR plans.
- [ ] `ReadWriteOnce` cloud disks not misused as multi-node shared filesystems.
- [ ] NAS uses NFS mount targets in the right VPC with source-restricted permission groups.
- [ ] NAS `ReadWriteMany`, UID/GID/ACLs, root squash, and file locking tested with real apps.
- [ ] Verified dynamic NAS `subpath/sharepath` per CSI version and data boundaries.
- [ ] `Retain/Delete` reclaim policies approved with reclaim/rebind and cleanup runbooks.
- [ ] Scheduled snapshots/backups in place and **restore tested**, not merely enabled.
- [ ] PVC expansion verified per driver/StorageClass without assuming shrink support.
- [ ] Alerts configured for Pod/PVC Pending, FailedMount/FailedAttach, capacity, IOPS/latency, and cost.
- [ ] Multi-AZ HA designed for apps and data with clear cloud disk/NAS failure domains.
- [ ] Safeguards against deleting NAS mount targets or actively mounted disks during live traffic.

## 22. Official Alibaba Cloud Reference Sources

Prioritize checking these docs against your active ACK version in production:

- [ACK – Storage basics](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/storage-basics) — PV/PVC/StorageClass, access modes, static/dynamic provisioning, and binding.
- [ACK – Manage csi-plugin and csi-provisioner](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/install-and-upgrade-the-csi-plug-in) — managed/unmanaged modes, add-ons, and upgrade order (09/2026).
- [ACK – Use dynamic cloud disk volumes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-dynamically-provisioned-disk-volumes) — `WaitForFirstConsumer`, ESSD, PVCs, and scheduling topology.
- [ACK – Disk volume overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/disk-volume-overview-2/) — AZ limits, disk types, attach mechanics, and security.
- [ACK – Expand a cloud disk online](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/expand-a-disk-volume-without-service-interruptions) — online resize prerequisites and pre-change snapshots.
- [ACK – Create disk volume snapshots](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-volume-snapshots-created-from-disks) — VolumeSnapshot, dataSource, and snapshot fees.
- [NAS – Mount a static NFS volume in ACK](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-statically-provisioned-nas-volume-by-using-nfs) — static PVs and CSI `volumeAttributes`.
- [NAS – Mount dynamic NFS volumes in ACK](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-dynamically-provisioned-nas-volume-by-using-nfs) — subpath/sharepath/filesystem, CSI versions, and `archiveOnDelete` (10/2026).
- [ACK – NAS volume overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/nas-volume-overview-1/) — file system types, CNFS, and NFS configuration.
- [ACK – Expand NAS volume directory quota](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/expand-a-nas-volume) — directory quotas for General-purpose NAS.
- [ACK – CSI storage FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-csi) — PVC Pending, PV Released, attach/mount troubleshooting.
- [ACK – Backup Center overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/backup-center-overview/) — cluster application and disk volume backup/restore.

**Implementation note:** CIDRs, storage sizes, filenames, images, and mount targets in this lesson are hypothetical for study. CSI features, disk types, zone-redundant disks, NAS quotas, pricing, and APIs can vary by Region, version, and ACK/ACS mode. Before Production rollout, verify add-ons/versions, test on an authorized cluster, and verify data end-to-end; **a `Bound` PVC does not replace read/write, snapshot/restore, and application recovery tests**.
