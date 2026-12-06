# CSI Ephemeral Volumes and Generic Ephemeral Volumes

## 1. Problem: A Pod Needs Temporary Data, Yet Not All Temporary Data Is Alike

An API running in a Deployment needs a temporary directory to build reports, extract archives, store caches, or write intermediate output before uploading to object storage. Another team deploys an image-processing job needing temporary storage with quotas enforced by a StorageClass, while a specialized agent wants to mount data provisioned directly by a **CSI driver** for the lifetime of the Pod. If you default to using a long-lived PersistentVolumeClaim (PVC) for everything, the system can leave behind hard-to-clean resources, expose data unnecessarily, or accumulate costs. If you rely solely on `emptyDir`, capacity and StorageClass configuration options may fall short of requirements.

Kubernetes supports several kinds of **ephemeral volumes**. Two types whose names are easily confused yet work very differently are:

- **CSI ephemeral volume (inline CSI volume):** declared via `volumes[].csi` directly in the Pod. The kubelet/container runtime invokes a **CSI driver that supports Ephemeral mode** to set up the volume directly for the Pod. **There is no automatic PVC** for this inline variant; backing storage allocation and cleanup depend on the driver.
- **Generic ephemeral volume:** declared via `volumes[].ephemeral.volumeClaimTemplate` in the Pod. Kubernetes **automatically creates a dedicated PVC for that Pod and volume**, then uses standard **PersistentVolume/StorageClass mechanics** to provision/bind/mount it. The PVC is tied to the Pod's lifecycle and is normally deleted by the garbage collector when the Pod is deleted.

What they share is that **the volume serves the lifecycle of a specific Pod**; where they differ is **who provisions the volume, whether a PVC exists, how the driver/storage is chosen, and how resources are cleaned up**.

This lesson belongs to the **Ephemeral Volumes** chapter in the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pods, Deployments, StatefulSets, StorageClasses, PVs/PVCs, scheduling, security, RBAC, observability, and troubleshooting according to **desired state** and safe operations principles.

### Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish `emptyDir`, **inline CSI ephemeral**, and **generic ephemeral** from standard PVCs.
2. Read `volumes[].csi` manifests and know why you cannot invent an arbitrary driver name and expect the Pod to run.
3. Read `volumes[].ephemeral.volumeClaimTemplate`, predict the generated PVC name, and understand its `ownerReference` relationship to the Pod.
4. Explain how StorageClasses, dynamic provisioning, `volumeBindingMode`, the scheduler, ResourceQuotas, and PV reclaim policies affect generic ephemeral volumes.
5. Analyze data lifecycles across container restarts, Pod deletion, `Terminating` PVCs, or PVs with `Retain` reclaim policy.
6. Practice generic ephemeral volumes on a **lab cluster with a verified safe StorageClass**, observing auto-created PVCs/PVs and cleanup; know when **not** to run inline CSI experiments.
7. Diagnose `Pending`/`ContainerCreating` Pods, volume mount failures, Pending PVCs, and leftover storage without modifying cluster-wide CNI/CSI controllers.

## 2. Defining "Ephemeral" Properly: Data Lifetime Tied to the Pod

"Ephemeral" in Kubernetes **does not simply mean data lives in RAM or on a node's local disk**. It describes **lifecycle intent**: storage is created/provisioned for a Pod's needs and is not a durable storage mechanism designed for replacement Pods to reuse.

### 2.1. Container Restart vs. Pod Replacement

A Pod can retain its UID/volumes while one of its containers restarts per `restartPolicy`. In that case, ephemeral volume data usually survives, because the volume is tied to the **Pod**, not to a single container execution.

Conversely:

- A Deployment rollout can **delete the old Pod and create a new Pod** with a different name/UID/IP. The old Pod's ephemeral volume is not a mechanism to share data with the new Pod.
- A Job can create a new Pod on retry; you must not assume scratch files from the previous Pod appear in the next run.
- A StatefulSet can recreate a Pod with the same **ordinal name**, yet that **does not turn a generic ephemeral volume into a durable PVC like StatefulSet `volumeClaimTemplates`**.

**Design rule:** data that must outlive Pod deletion/replacement must be placed in durable storage such as an independently managed PVC, object storage, or a database. Use ephemeral volumes for **rebuildable scratch/cache/workspaces**.

### 2.2. Quick Comparison of Four Options

| Option | Pod config | Automatic PVC? | Storage source | Expected lifecycle |
| --- | --- | --- | --- | --- |
| **`emptyDir`** | `volumes[].emptyDir` | No | Node local ephemeral storage, or memory if `medium: Memory` | Per Pod; data lost when Pod is removed from node |
| **Inline CSI ephemeral** | `volumes[].csi` | **No** | CSI driver supporting `Ephemeral`, potentially using its own backend | Per Pod; driver is responsible for provisioning and cleanup |
| **Generic ephemeral** | `volumes[].ephemeral.volumeClaimTemplate` | **Yes**, dedicated PVC created by controller | Standard PV/StorageClass/provisioner | PVC per Pod; PV/backing storage handled per reclaim policy |
| **Standard PVC** | `volumes[].persistentVolumeClaim.claimName` | No; PVC managed separately | PV bound to the PVC | PVC has an independent lifecycle from the Pod, per administrator policy |

A crucial point: **generic ephemeral volumes can use physically durable storage** (such as a CSI-provisioned disk/network volume), yet the Pod-bound PVC is still subject to deletion when the Pod is deleted. "Durable storage medium" does not equal "durable across application lifecycle."

### 2.3. What About Other Ephemeral Volumes?

ConfigMap, Secret, projected, and downwardAPI volumes are also attached to Pods, yet their purpose is **delivering configuration, credentials, or metadata** rather than serving as an arbitrary writable scratch disk. `emptyDir.medium: Memory` uses tmpfs, where written data can count toward memory usage/limits under kernel mechanics rather than acting as an unlimited disk. This lesson focuses on CSI/generic mechanisms, while noting when you **should not** use them in place of a simpler solution.

## 3. CSI Ephemeral Volumes: Driver Invoked Directly by the Pod

### 3.1. Visualizing the Control Path

A Pod declares volume source `csi` with a `driver` field. The kubelet looks up the corresponding CSI driver installed on the node, then uses appropriate **CSI node operations** to prepare/mount volume contents into the Pod. Unlike generic ephemeral, this flow **does not create a PVC or dynamically provision a PV**.

```mermaid
flowchart TD
    A["Pod.spec.volumes[].csi"] --> B["Scheduler assigns Pod to node"]
    B --> C["Kubelet/CSI node plugin"]
    C --> D{"Driver installed and supports Ephemeral?"}
    D -->|No| E["Mount/setup failure; Pod cannot use volume"]
    D -->|Yes| F["CSI NodePublishVolume / set up backing storage"]
    F --> G["Mount into container"]
    G --> H["Pod terminates/deleted"]
    H --> I["CSI NodeUnpublishVolume and driver cleanup"]
```

The diagram shows general logic; how a driver allocates data, mounts, calls backend APIs, enforces permissions, or handles node failures depends on the implementation. **Do not assume every CSI ephemeral driver creates local-only volumes, uses no network, or permanently wipes every byte of data.**

### 3.2. Inline CSI Ephemeral Manifest: For Syntax Comprehension Only

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: inline-csi-example
  namespace: training
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: inline-data
          mountPath: /mnt/inline
  volumes:
    - name: inline-data
      csi:
        driver: demo.ephemeral.csi.example.invalid
        readOnly: false
        volumeAttributes:
          profile: scratch
```

**DO NOT apply this manifest as-is.** `demo.ephemeral.csi.example.invalid` is completely **fictitious** and does not represent a real available driver. `volumeAttributes` are key/value pairs understood only by a **specific** driver; `profile: scratch` is not part of a universal mandatory schema across CSI drivers. The Pod above is a minimal syntax example without `securityContext`, requests/limits, or environment policies.

Fields to read:

| Field | Meaning | What to check |
| --- | --- | --- |
| `volumes[].name` | Volume name in the Pod | Must match `volumeMounts[].name` |
| `volumes[].csi.driver` | Name of the CSI driver receiving the request | Real driver installed and supporting inline CSI ephemeral |
| `volumes[].csi.readOnly` | Intent to mount read-only or writable | Must match driver capabilities/semantics |
| `volumes[].csi.volumeAttributes` | Driver-specific attributes | Names/values/security scope per driver docs |
| `volumes[].csi.nodePublishSecretRef` | Secret reference for CSI node calls if required by driver | Secret and usage permissions must exist; never embed credentials in attributes |
| `volumeMounts[].mountPath` | Where data appears inside the container | Write permissions, ownership, `readOnly`, and path must be valid |

Do not treat `csi.readOnly: false` as a guarantee that data **is always writable**. The driver, filesystem permissions, Pod `securityContext`, and backend can still restrict operations.

### 3.3. Prerequisite: `CSIDriver.spec.volumeLifecycleModes`

A CSI driver typically has a `CSIDriver` CRD/API object matching the driver name, where `spec.volumeLifecycleModes` describes which modes it supports:

- **`Persistent`:** standard PV/PVC-based volumes.
- **`Ephemeral`:** inline CSI volumes attached directly to a Pod.
- A driver can support **both**, depending on implementation.

Example **`CSIDriver.spec` excerpt**:

```yaml
spec:
  volumeLifecycleModes:
    - Persistent
    - Ephemeral
```

If a driver does not advertise `Ephemeral`, **do not use it for inline CSI ephemeral volumes**. When `volumeLifecycleModes` is omitted, the API default for `CSIDriver` is **`Persistent`**, not "automatically supports both."

Read-only verification commands:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get csidrivers -o wide
kubectl --context LAB_CONTEXT get csidriver LAB_CSI_DRIVER -o yaml
kubectl --context LAB_CONTEXT describe csidriver LAB_CSI_DRIVER
```

`LAB_CONTEXT` and `LAB_CSI_DRIVER` are placeholders to replace. **A `CSIDriver` object listing `Ephemeral` is not enough by itself** to guarantee every node has the plugin installed, the driver supports your `volumeAttributes`, or the backend is configured. To inspect CSI node plugins, use platform-team tools and privileges rather than installing/editing CSI controllers on a production cluster.

### 3.4. How Does CSI Ephemeral Allocate Capacity?

Inline CSI ephemeral volumes **lack `resources.requests.storage` from a standard PVC template**. Capacity, quotas, storage pools, and access permissions are typically determined by the CSI driver, backend, and driver configuration. Some drivers supply small secret-like or materialized configuration data; others provide temporary scratch via their own mechanisms.

Consequences:

1. The scheduler **cannot infer a 10 GiB demand** from `volumeAttributes.profile=scratch` the way it does with standard PVCs.
2. If the node/driver/backend cannot supply capacity, the Pod can be scheduled onto a node and then **get stuck during setup/mount**.
3. Do not assume inline CSI ephemeral data counts toward `requests.ephemeral-storage` like `emptyDir`; understand the specific implementation.
4. Quotas or billing on the CSI backend can still accrue even though the resource does not appear as a PVC.

**Only choose inline CSI when the driver is supported by your organization and has clear conventions** for capacity, cleanup, privilege, and operability. For apps wanting to pick a StorageClass and request capacity via standard Kubernetes APIs, generic ephemeral is usually easier to manage.

## 4. Generic Ephemeral Volumes: Automatically Created PVCs per Pod

### 4.1. How It Works

The Pod declares `volumes[].ephemeral.volumeClaimTemplate`. The ephemeral volume controller creates a **PVC in the same namespace as the Pod** using that template. The PVC carries an **ownerReference** pointing to the Pod so that when the Pod is deleted, Kubernetes garbage collection deletes the corresponding PVC.

The PVC then follows the standard storage workflow: selecting a StorageClass, waiting for a provisioner to create a PV when needed, binding PVC↔PV, and having the kubelet mount the volume into the container.

```mermaid
flowchart TD
    A["Pod.spec.volumes[].ephemeral.volumeClaimTemplate"] --> B["Ephemeral volume controller"]
    B --> C["PVC created in same namespace, ownerReference=Pod"]
    C --> D["StorageClass/provisioner, PV binding"]
    D --> E["Scheduler/kubelet mounts volume"]
    E --> F["Container writes scratch"]
    F --> G["Pod deleted"]
    G --> H["Garbage collector deletes PVC via ownerReference"]
    H --> I{"PV reclaimPolicy?"}
    I -->|Delete| J["Provisioner deletes PV/backing storage per actual mechanism and state"]
    I -->|Retain| K["PV/backing storage may remain; requires manual handling"]
```

**Do not turn the diagram into a promise of instant data deletion.** Kubernetes controllers, garbage collection, PVC/PV protection finalizers, and external provisioners operate asynchronously. A `Terminating` object can linger while cleanup runs; cloud disks or `Retain` PVs can still exist after the Pod/PVC disappear.

### 4.2. Structurally Complete Generic Ephemeral Manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
  namespace: batch
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      ephemeral:
        volumeClaimTemplate:
          metadata:
            labels:
              component: report-scratch
          spec:
            accessModes:
              - ReadWriteOnce
            volumeMode: Filesystem
            storageClassName: REPLACE_WITH_STORAGECLASS
            resources:
              requests:
                storage: 1Gi
```

This is a **structural example**. Adjust namespace, class, security/resource settings, and verify storage before applying; `REPLACE_WITH_STORAGECLASS` is not a real StorageClass. Compared to inline CSI, note the `ephemeral.volumeClaimTemplate` source and standard PVC attributes: `accessModes`, `volumeMode`, `resources.requests.storage`, and `storageClassName`.

### 4.3. Generated PVC Name: `<pod-name>-<volume-name>`

When Pod `report-worker` has a volume named `scratch`, the generic ephemeral PVC is expected to be created with the name:

```text
report-worker-scratch
```

The PVC lives in the **same namespace** as the Pod and is managed by Kubernetes via the Pod `ownerReference`. This predictable name is **helpful when debugging**:

```bash
kubectl --context LAB_CONTEXT -n batch get pvc report-worker-scratch
kubectl --context LAB_CONTEXT -n batch get pvc report-worker-scratch -o yaml
```

If a PVC with the same name **already exists yet does not belong to the current Pod**, the controller must not mistakenly adopt someone else's volume as this Pod's scratch. PVC creation/collision errors can occur, blocking the Pod from using the volume as expected. **Do not edit `ownerReference` or delete a "colliding" PVC before verifying its owner and data.** Two lifecycles sharing the same Pod name have different Pod UIDs; a new Pod appearing with an old name does not own the previous Pod's PVC.

### 4.4. `volumeClaimTemplate` vs. StatefulSet `volumeClaimTemplates`

The names look similar, yet their location and lifecycle differ:

| Feature | Generic ephemeral `volumeClaimTemplate` | StatefulSet `volumeClaimTemplates` |
| --- | --- | --- |
| Where is it located? | `Pod.spec.volumes[].ephemeral` | `StatefulSet.spec.volumeClaimTemplates[]` |
| Why is the PVC created? | For **a specific Pod** and volume inside that Pod | For a StatefulSet **ordinal replica** |
| Typical PVC name | `podName-volumeName` | `templateName-statefulSetName-ordinal` |
| When Pod is deleted | Generic ephemeral PVC **follows Pod lifecycle** via `ownerReference` | StatefulSet PVC is normally **retained** so the new ordinal Pod can reuse it, subject to retention policy |
| Purpose | Temporary Pod scratch/workspace | Durable data with stable identity for stateful workloads |

If a database needs data to survive Pod replacement, **do not pick generic ephemeral just because it creates a PVC**. Design a durable PVC or StatefulSet with appropriate retention policies and backups.

## 5. Comparing Inline CSI Ephemeral and Generic Ephemeral

| Criterion | Inline CSI ephemeral (`csi`) | Generic ephemeral (`ephemeral.volumeClaimTemplate`) |
| --- | --- | --- |
| API declaration | `volumes[].csi` | `volumes[].ephemeral.volumeClaimTemplate` |
| Requires CSI driver? | **Yes**, must support `Ephemeral` | **Does not require inline Ephemeral driver support**; needs backend able to provision/bind matching PVCs, typically StorageClass/CSI provisioner |
| Auto-created PVC? | **No** | **Yes** |
| Standard PV? | Not via standard PVC/PV flow for inline volume | Typically **has a PV** after provisioning/binding |
| Pick StorageClass directly? | Not via a PVC template | **Yes**, via `storageClassName` |
| Standard storage request? | No PVC-style `resources.requests.storage` | **Yes** |
| Provisioning timing | During node setup/mount by driver | Create PVC, provision/bind PV, then mount |
| Primary observability | `CSIDriver`, CSI node plugin, Pod Events, mount errors | Pod, PVC, StorageClass, PV, provisioner Events, and Pod mount |
| Quota/capacity | Per driver/backend and custom policies | PVC/storage `ResourceQuota`; dynamic provisioner, capacity/topology |
| Expected cleanup | Driver handles unpublish/cleanup per Pod | PVC via Pod `ownerReference`; PV via reclaim policy |
| When Pod is replaced | No guarantee backing data is kept for new Pod | New Pod typically gets a new PVC; do not rely on matching names to assume data remains |
| Common pitfalls | Driver lacks `Ephemeral` support or missing on node; mount failures | Pending PVC, wrong StorageClass, exhausted quota, topology conflicts, `Retain` PV |
| Best suited for | Drivers offering specialized ephemeral services | Scratch requiring explicit capacity, StorageClass, and PVC management |

### 5.1. Can Both Share Data Across Containers in the Same Pod?

Yes. **Volumes are defined at the Pod level**; multiple containers in the same Pod can mount a volume if the driver and mount semantics allow it. This differs from sharing across **two Pods**: generic ephemeral creates a PVC per Pod and is not designed as a cross-Pod shared PVC; inline CSI also does not support cross-Pod sharing by default.

Example of two containers in the same Pod:

```yaml
containers:
  - name: producer
    image: example.invalid/producer:v1
    volumeMounts:
      - name: scratch
        mountPath: /work
  - name: consumer
    image: example.invalid/consumer:v1
    volumeMounts:
      - name: scratch
        mountPath: /work
volumes:
  - name: scratch
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes: ["ReadWriteOnce"]
          storageClassName: REPLACE_WITH_STORAGECLASS
          resources:
            requests:
              storage: 1Gi
```

This is an **illustrative Pod spec snippet**, not a standalone manifest. `ReadWriteOnce` is a **node-level access mode** on PV/PVC, not "only one container may write" inside the same Pod. When multiple Pods must write concurrently, design storage suited to the access mode, concurrency, and data consistency; generic ephemeral is not a shared durable storage solution.

### 5.2. Do Not Equate Ephemeral with Local Storage

Generic ephemeral can request a StorageClass backed by a **network-attached volume**, and inline CSI can fetch data from a network service. Meanwhile, `emptyDir` normally sits on the node or in memory (`tmpfs`). Claiming "ephemeral volumes are always faster than PVCs because they sit on local disk" is false.

Conversely, dynamically provisioned volumes can **incur charges, IOPS limits, and attach delays** just like regular PVCs, even if the app uses them for only a few minutes.

## 6. Scheduling, Binding Mode, Quotas, and Resource Limits

### 6.1. Generic Ephemeral Participates in Scheduling via the PVC

With generic ephemeral, the controller-generated PVC behaves like any other PVC: `accessModes`, StorageClass, requested capacity, and PV/driver topology constraints. The scheduler may need to wait for storage binding or coordinate provisioning based on the selected node.

`StorageClass.volumeBindingMode` is critical:

- **`Immediate`:** the PVC is bound/provisioned right upon creation per the StorageClass, which can lock in topology before the scheduler selects a node.
- **`WaitForFirstConsumer`:** delays binding/provisioning until a consumer Pod exists with scheduling placement info; valuable for topology-aware storage such as availability zones or local nodes.

Illustrative output example:

```text
NAME           PROVISIONER                   RECLAIMPOLICY   VOLUMEBINDINGMODE
lab-scratch    csi.example.invalid           Delete          WaitForFirstConsumer
```

**This is not a real StorageClass.** With `WaitForFirstConsumer`, seeing a PVC in `Pending` **briefly** before the Pod is scheduled can be normal. However, a Pod remaining Pending alongside Events like `failed to provision volume`, `Insufficient capacity`, or topology conflicts requires investigation.

### 6.2. `ReadWriteOnce` Does Not Enforce Application-Level Concurrency Control

`ReadWriteOnce` (RWO) typically allows a volume to be mounted read-write by Pods on a **single node** per access mode semantics, and for co-located Pods on the same node it also depends on the driver. It does not handle file locks, race conditions, or data consistency on its own.

With generic ephemeral, each Pod gets its own PVC, so contention across Pods is generally avoided. If an application needs "at most one Pod in the entire cluster mounted read-write" using supported storage APIs, evaluate `ReadWriteOncePod` and a compatible CSI driver in a **persistent PVC** design—do not use generic ephemeral as a leader-election mechanism.

### 6.3. `ResourceQuota` and StorageClass Policies

A namespace can constrain:

- Number of PVCs allowed (`persistentvolumeclaims`).
- Total requested storage (`requests.storage`).
- Per-StorageClass requests and cluster provisioning policies.

Because generic ephemeral **creates real PVCs**, these quotas can leave a Pod Pending even when CPU, memory, and nodes are plentiful. Inspect:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe resourcequota LAB_QUOTA
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pvc
```

`LAB_NAMESPACE` and `LAB_QUOTA` are placeholders. If the namespace has no quotas, `get resourcequotas` may return "No resources found"; you do not need to create quotas just for the lab.

**Security/cost:** do not pick an expensive cloud StorageClass just because it is the default. Temporary volumes can spin up billed disks or network volumes. Organizations should provide a dedicated scratch StorageClass aligned with fault tolerance, reclaim policy, encryption, quotas, and budget.

### 6.4. Generic Ephemeral Does Not Equal Container `ephemeral-storage` Limits

These fields:

```yaml
resources:
  requests:
    ephemeral-storage: 100Mi
  limits:
    ephemeral-storage: 500Mi
```

refer to **local ephemeral storage accounting** for the container/Pod under kubelet mechanics (logs, writable layers, certain volumes like `emptyDir`), **not capacity quotas for all CSI/PVC volumes**. Capacity for a **generic ephemeral PVC** is requested via `volumeClaimTemplate.spec.resources.requests.storage` and enforced by the storage driver/PV/filesystem.

For **inline CSI ephemeral**, the driver may enforce its own limits; do not rely on `resources.limits.ephemeral-storage` to assume the driver caps writes on that volume.

### 6.5. Verify Topology and Placement Before Scaling Replicas

Suppose a Deployment has 20 replicas and each Pod requests a 10 GiB generic ephemeral volume. That configuration can create around **20 separate PVCs**, requesting **200 GiB** total while consuming volume attach limits, quotas, and StorageClass capacity. If `WaitForFirstConsumer` PVCs require specific zones, Pods can also stay Pending if available nodes and storage zones do not intersect.

HPA only scales replica counts; **it does not ensure the storage provisioner has enough capacity**. Before scaling, monitor new PVC counts, provisioning latency, PV lifecycles, and cost.

## 7. Deletion Lifecycle, Reclaim Policy, Finalizers, and Data Safety

### 7.1. When a Container Restarts in the Same Pod

The generic ephemeral PVC stays attached to the Pod; data usually survives when a container restarts and the Pod has not been deleted. Inline CSI also generally keeps the volume during the Pod's lifetime, though the driver may implement its own refresh, recreation, or mount semantics. Never promise data survives every node or storage failure.

### 7.2. When the Pod Is Deleted

**Inline CSI ephemeral:** the kubelet/CSI node plugin must stop using and unpublish the volume per the driver flow. If the node becomes unreachable or the driver errors, cleanup can be delayed. Whether backing data is actually wiped or leaves snapshots/logs/caches depends on the driver/backend.

**Generic ephemeral:** deleting the Pod triggers PVC deletion via `ownerReference` and garbage collection under normal operation. Deleting the PVC then drives PV handling:

- With `persistentVolumeReclaimPolicy: Delete`, the PV and backing storage are **expected** to be deleted by the provisioner per lifecycle.
- With `Retain`, the PV/backing storage can remain and require separate administrative handling.
- If the CSI/provisioner errors or PVC/PV protection finalizers are blocking, objects can stay `Terminating` for a long time; **never force-remove finalizers** before verifying data and cloud resources.

### 7.3. When a Pod Is Recreated with the Same Name

This is a common point of confusion. A generic ephemeral PVC is named using **Pod name and volume name**, yet its `ownerReference` points to the specific **Pod UID**. A new Pod created with the same name does not automatically own the old Pod's PVC. If the previous PVC has not yet been garbage-collected, a **name collision** can occur; Kubernetes must not use a PVC owned by another owner as scratch for the new Pod.

Therefore, with StatefulSets or controllers that reuse Pod names, **do not use predictable PVC names to assume data remains usable**. If data must outlive Pod replacement, use durable PVCs or StatefulSet `volumeClaimTemplates` with an appropriate retention policy.

### 7.4. Deleting a Pod/PVC Does Not Equal Securely Wiping Secret Data

Deleting a PV in the Kubernetes API does not prove the storage backend has **cryptographically erased** every block or snapshot. For sensitive data, require:

- Platform-level storage encryption and key lifecycle management.
- Avoiding storing credentials/passwords/tokens in scratch unless necessary.
- Backend data-deletion policies covering snapshots, backups, and logs.
- Restricting RBAC on PVCs/PVs/StorageClasses/CSI secrets, plus filesystem permission policies.
- Auditing delete/retain events and confirming external resources are cleaned up.

**Do not use ephemeral volumes as a regulatory data-erasure control without documented proof of backend storage erasure.**

## 8. Security: Mount Permissions, CSI Secrets, Pod Security, and Access Modes

### 8.1. Running Non-Root and Volume Write Permissions

A volume mounted into a container might be owned by root or have default permissions incompatible with the process UID. Pod `securityContext.fsGroup` is commonly used to instruct Kubernetes/the CSI driver to configure group permissions on the volume, though support depends on filesystem type, CSI driver, and `CSIDriver.spec.fsGroupPolicy`.

Example Pod spec excerpt:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 2000
  fsGroup: 2000
  seccompProfile:
    type: RuntimeDefault
```

Merely setting `fsGroup: 2000` does not mean **every** CSI driver will `chmod`/`chown` the volume. If the volume mounts read-only, lacks write access, or the driver rejects filesystem modes, inspect Events, driver docs, and volume mode before elevating privileges.

### 8.2. CSI Drivers Are High-Privilege Components

A CSI driver running on nodes/controllers interacts with kernel mounts, devices, and storage backends with broad privileges. Trusting a driver **is more than trusting YAML**:

- Use platform-approved drivers with supported versions/kernels.
- Control who can create Pods referencing drivers and passing sensitive `volumeAttributes`.
- Never place plaintext tokens/credentials inside `volumeAttributes` or easily readable annotations.
- If using `nodePublishSecretRef` or other Secrets, review permissions, auditing, and credential lifecycles; protect Kubernetes Secrets in API/etcd and do not treat base64 as encryption.
- Never install an unvetted CSI driver on a production cluster just to test a lesson.

### 8.3. Do Not Arbitrarily Use `hostPath` or `privileged` to Fix Mounts

When mounts fail, adding:

```yaml
securityContext:
  privileged: true
```

to the application **is not a default troubleshooting fix**. It raises container process privileges without fixing the driver/StorageClass/PVC problem. Likewise, swapping scratch to `hostPath` can expose node filesystems directly to the Pod, breaking isolation boundaries and risking data exposure. This lab uses `restricted` Pod Security, no `hostPath`/`hostNetwork`, and makes no CSI configuration changes.

### 8.4. Volume Mounts Do Not Grant Kubernetes API Permissions

A Pod using generic ephemeral or inline CSI **does not need `create PVC` RBAC in the application's ServiceAccount** for the controller to create the PVC. Kubernetes controllers and provisioners perform those API calls using their own privileges. Still, anyone permitted to **create Pods with volume templates** can trigger storage provisioning, affecting quotas/costs and sometimes accessing driver-supplied data; enforce admission, RBAC, `ResourceQuota`, and CSI driver policies at the namespace level.

Do not grant an application ServiceAccount cluster-wide `persistentvolumes`, `csidrivers`, or `secrets` permissions just because the Pod uses volumes.

## 9. Lab: Generic Ephemeral with a Test StorageClass

### 9.1. Mandatory Prerequisites

**This lab can create a real PersistentVolume and backing storage.** Run only on kind/minikube or an authorized lab cluster with a **dynamic provisioning StorageClass** whose **provisioner, `reclaimPolicy`, `volumeBindingMode`, storage location, and cost** you understand.

Do not run on production, do not blindly use the default StorageClass, and **do not run if only expensive cloud StorageClasses or `Retain` classes exist without a cleanup process**.

Lab steps:

1. Create namespace `ephemeral-scratch-lab`.
2. Create Pod `generic-scratch` with generic ephemeral volume `scratch` requesting **128 MiB**.
3. Observe PVC **`generic-scratch-scratch`** auto-created by the controller, its PV/StorageClass, and scratch data.
4. Delete the lab Pod, observe the PVC deleted by garbage collection, then check the PV/backing storage per reclaim policy.

**Inline CSI scenarios are described in Section 10 only, with no "universal driver for all clusters" manifest.** This avoids instructions referencing a fake or unapproved driver.

### 9.2. Preflight: Context, StorageClass, Quota, and Namespace

Replace `LAB_CONTEXT` with your real context and `LAB_STORAGECLASS` with a StorageClass **approved for lab use**:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get storageclasses -o wide
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT get namespace ephemeral-scratch-lab
```

Inspect the StorageClass before applying:

- What is the `provisioner`? Does it actually support dynamic PVC provisioning in the lab cluster?
- Is `reclaimPolicy` set to `Delete`? If `Retain`, have a plan to reclaim the PV/backing storage and **do not assume deleting the Pod is enough**.
- Is `volumeBindingMode` `Immediate` or `WaitForFirstConsumer`? Understand whether binding waits for node placement.
- Do `parameters`, topology, or encryption make the volume costly, expose data, or require a specific zone/node?
- Can any `ResourceQuota`/PVC quota or StorageClass policy block a `128Mi` request?

`NotFound` when checking the namespace is normal if it has not been created yet. If the namespace already belongs to someone else, **do not overwrite it**; pick a different lab name and update every YAML/command consistently. Never alter a shared StorageClass's `reclaimPolicy` just to run a lab.

### 9.3. Complete Generic Ephemeral Manifest

Save as `generic-ephemeral-demo.yaml`; **replace `REPLACE_WITH_LAB_STORAGECLASS` accurately** before applying:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ephemeral-scratch-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: generic-scratch
  namespace: ephemeral-scratch-lab
  labels:
    app: generic-ephemeral-demo
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 900
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'scratch-created-by=%s\n' "$POD_NAME" > /scratch/marker.txt
          echo "scratch-write-ok"
          ls -ln /scratch/marker.txt
          sleep 900
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      volumeMounts:
        - name: scratch
          mountPath: /scratch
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
    - name: scratch
      ephemeral:
        volumeClaimTemplate:
          metadata:
            labels:
              lab-purpose: generic-scratch
          spec:
            accessModes:
              - ReadWriteOnce
            volumeMode: Filesystem
            storageClassName: REPLACE_WITH_LAB_STORAGECLASS
            resources:
              requests:
                storage: 128Mi
```

**Detailed explanation:**

- `volumes[].ephemeral` is a **generic ephemeral volume**, not inline CSI.
- `volumeClaimTemplate` requests a PVC with `ReadWriteOnce`, filesystem mode, specific StorageClass, and 128 MiB. Drivers may round up allocation or enforce a minimum size; **128Mi does not guarantee billing only counts 128Mi**.
- The namespace uses `Pod Security Admission: restricted`. The container runs non-root, drops capabilities, disables privilege escalation, and mounts no API token.
- `fsGroup: 2000` helps test write permissions inside the filesystem volume if supported by the storage driver/kubelet; if unsupported, the Pod may hit `Permission denied`.
- `readOnlyRootFilesystem: true` only makes the container root filesystem read-only; **the separately mounted `/scratch` volume can still accept writes** if mode/permissions allow.
- `activeDeadlineSeconds: 900` prevents the Pod from running forever if cleanup is forgotten; after the deadline, the Pod enters Failed, **yet PVC cleanup only occurs when the Pod is deleted**, so cleanup is still required.
- Output is only the dummy string `scratch-created-by=...`, containing no tokens, passwords, or sensitive data.

Note: if the StorageClass does not support filesystem mounts or `fsGroup`/permissions, the lab may not run as written even though the YAML is valid. **Do not elevate to root/privileged or alter cluster-wide StorageClasses to force it to pass**; check driver behavior per your runbook.

### 9.4. Apply and Observe the Auto-Created PVC

```bash
kubectl --context LAB_CONTEXT apply -f generic-ephemeral-demo.yaml
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pod generic-scratch -o wide
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pvc
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pvc generic-scratch-scratch -o yaml
```

You did not create a PVC directly with `kind: PersistentVolumeClaim`; the Kubernetes controller created `generic-scratch-scratch` from Pod name + volume name. Inspect:

- `metadata.ownerReferences[]`: contains an owner with `kind: Pod`, `name: generic-scratch`, and the Pod's UID.
- `spec.storageClassName`: the lab class you selected.
- `spec.resources.requests.storage`: `128Mi`.
- `status.phase`: `Pending` or `Bound` depending on timing/provisioner.
- `spec.volumeName`: PV name once binding succeeds.

If the PVC waits on `WaitForFirstConsumer`, staying `Pending` briefly while scheduler/provisioner coordinate placement is expected. When errors occur, inspect Events in order rather than editing the PVC `ownerReference`.

### 9.5. Once Pod Is Ready/Running, Inspect Data and Mount

```bash
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  wait --for=jsonpath='{.status.phase}'=Running pod/generic-scratch --timeout=180s
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  logs pod/generic-scratch -c worker --tail=50
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  exec pod/generic-scratch -c worker -- cat /scratch/marker.txt
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  exec pod/generic-scratch -c worker -- df -h /scratch
```

**Expected result:** logs contain `scratch-write-ok`, and the file contains Pod name `generic-scratch`. The `df -h` output reflects the driver-provisioned filesystem; it is not proof that data persists forever.

If `wait` times out, Pod stays `Pending`, or `ContainerCreating` stalls, **do not conclude "generic volumes are unsupported."** Inspect PVC Events, StorageClass, quotas, provisioner, and node topology in Section 11. If the container Failed due to write errors, check permissions, `fsGroup`, and driver; do not force root privileges.

### 9.6. Inspect PV and StorageClass Without Deleting Storage

```bash
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get pvc generic-scratch-scratch -o wide
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  describe pvc generic-scratch-scratch
kubectl --context LAB_CONTEXT get pv
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Take the **actual PV name** from `PVC.spec.volumeName`, then inspect read-only:

```bash
kubectl --context LAB_CONTEXT get pv LAB_PV -o yaml
```

Verify PV `spec.persistentVolumeReclaimPolicy`, StorageClass, capacity, and node affinity/CSI details. If output includes internal server addresses or sensitive metadata, do not paste raw output into public tickets. **Do not run `kubectl delete pv`** during observation, as manually deleting a PV can break backing storage management or destroy data still needing retention.

### 9.7. Delete the Pod and Monitor PVC Cleanup

Only once certain the PVC was created by this lab and holds no real data:

```bash
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  delete pod generic-scratch --wait=true
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pvc
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  wait --for=delete pvc/generic-scratch-scratch --timeout=180s
```

**Expected:** the garbage collector deletes the Pod's PVC after the Pod is deleted. Latency can occur due to `ownerReference`, garbage collection, PVC protection, or the provisioner. `wait` may report `NotFound` if the PVC vanished before `wait` started; in that case run `get pvc` to confirm.

Next, verify the storage backend:

```bash
kubectl --context LAB_CONTEXT get pv
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get events \
  --sort-by=.metadata.creationTimestamp
```

If the PV uses `Delete` and the external provisioner is healthy, the PV/backing volume is **expected** to be deleted. If `Retain` or cleanup failed, the PV/backing storage may remain and require storage-admin cleanup per runbook. **Do not manually remove finalizers, force-delete PVs, or detach storage** just to make the lab "PASS" unless certain you own the resources.

### 9.8. Clean Up the Namespace

Only delete the namespace if `ephemeral-scratch-lab` was **created solely by you and contains no one else's resources**:

```bash
kubectl --context LAB_CONTEXT get namespace ephemeral-scratch-lab
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab get pods,pvc
kubectl --context LAB_CONTEXT delete namespace ephemeral-scratch-lab --wait=false
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/ephemeral-scratch-lab --timeout=180s
```

If the namespace is shared, **do not delete the entire namespace**; delete only the lab resources you own after verification. The lab never modifies Nodes, CSI controllers/drivers, shared StorageClasses, or cloud disks directly. Namespace disappearance **is not proof** that `Retain` PVs, snapshots, or cloud disks have been reclaimed; verify reclaim policy and backing resources within your permitted scope.

## 10. When and How to Test Inline CSI Ephemeral?

### 10.1. There Is No Universal Inline CSI Manifest

Unlike generic ephemeral with its standard PVC template, **inline CSI depends entirely on the driver**. You cannot provide one generic `kubectl apply` and expect it to work across all kind/minikube clusters: many environments **lack any driver supporting `Ephemeral`**, or drivers only provide specialized data/volume types.

Only test when the platform team confirms:

1. An approved `CSIDriver` exists with `volumeLifecycleModes` containing `Ephemeral`.
2. The CSI node plugin is present on **the nodes where the Pod can be scheduled**.
3. Driver documentation clearly defines `volumeAttributes`, `readOnly`, credentials/`nodePublishSecretRef`, size/capacity, and cleanup semantics.
4. Driver usage permissions, backend volume creation, cost, and security policies are approved.
5. You have a lab cluster, a workload with no real data, and a storage/backend cleanup plan.

### 10.2. Pseudocode Manifest Once a Real Driver Exists

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: inline-csi-lab
  namespace: YOUR_LAB_NAMESPACE
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: inline-data
          mountPath: /mnt/inline
          readOnly: true
  volumes:
    - name: inline-data
      csi:
        driver: YOUR_APPROVED_EPHEMERAL_CSI_DRIVER
        readOnly: true
        volumeAttributes:
          example-key: REPLACE_WITH_DRIVER_SPECIFIC_VALUE
```

**Do not apply as-is.** Namespace, driver, and attributes are placeholders. You must **read the driver's guide** and add `securityContext` and requests/limits per cluster policy before running; if the driver only supports RW or requires a Secret, the config will differ.

If a driver exposes a read-only volume containing configuration data, do not flip it to read-write or alter ownership to force writes. Inline CSI ephemeral is not inherently designed for write-heavy scratch.

### 10.3. Observing Once the Driver Is Verified

```bash
kubectl --context LAB_CONTEXT get csidrivers
kubectl --context LAB_CONTEXT get csidriver LAB_CSI_DRIVER -o yaml
kubectl --context LAB_CONTEXT -n YOUR_LAB_NAMESPACE \
  describe pod inline-csi-lab
kubectl --context LAB_CONTEXT -n YOUR_LAB_NAMESPACE \
  get pods -o wide
```

With inline CSI, **do not expect a PVC named `inline-csi-lab-inline-data` to appear**. If mounting fails, inspect Pod Events around `MountVolume.SetUp`/CSI node publish and driver logs per your permissions; do not manually create a substitute PVC before understanding driver lifecycle modes.

Only delete the Pod after confirming it contains no real data, then verify backend cleanup per driver documentation. **Pod deletion alone does not prove the driver wiped backend data.**

## 11. Runbook for Diagnosing Stuck Pods, PVCs, or CSI Volumes

### 11.1. Identify the Exact Volume Type Before Investigating Root Cause

Fetch the Pod YAML and inspect `volumes`:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get pod generic-scratch -o yaml
```

If you see:

```yaml
volumes:
  - name: scratch
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes: ["ReadWriteOnce"]
          resources:
            requests:
              storage: 128Mi
```

→ This is **generic ephemeral**; look for **PVC `generic-scratch-scratch`**.

If you see:

```yaml
volumes:
  - name: inline-data
    csi:
      driver: some.ephemeral.csi.driver.example
```

→ This is **inline CSI**; inspect `CSIDriver`/CSI node plugins; there is no auto-created PVC for inline mode.

Never mix up the two debugging paths: **changing StorageClass does not fix an inline CSI driver lacking `Ephemeral` support**, and **installing an inline Ephemeral driver does not fix a generic PVC exceeding quota or using a nonexistent StorageClass**.

### 11.2. Symptom Table

| Symptom | Possible cause | Investigation and remediation |
| --- | --- | --- |
| Pod `Pending`, generic PVC not created yet | Ephemeral volume controller hasn't created PVC yet, quota/permission/controller error, or name collision | Pod Events, PVC namespace, `ownerReference`, controller events per permissions |
| PVC `Pending` and `storageclass not found` | `storageClassName` does not exist or is invalid | `get storageclasses`; fix template in declarative source |
| PVC `Pending` with `WaitForFirstConsumer` | Waiting for scheduling/topology or provisioning in progress | Pod Events, node affinity, storage capacity, provisioner logs |
| PVC `Pending`, `exceeded quota` | Namespace PVC count or storage quota exhausted | `describe resourcequota`, check PVC count/requests, request quota via process |
| PVC `Bound` yet Pod `ContainerCreating` | Mount/attach permissions, CSI node plugin, filesystem/driver error | `describe pod`, `MountVolume` Events, `CSINode`/driver logs per permissions |
| Container reports `Permission denied` at `/scratch` | Incompatible UID/GID, `fsGroup`, or CSI ownership | `securityContext`, mount path, `CSIDriver.fsGroupPolicy`, driver docs |
| Pod runs on one node, fails on another | Missing CSI node plugin, topology/zone, attach limits | `get csinodes`, Pod node, StorageClass `allowedTopologies`, driver status |
| Inline CSI Pod stuck in setup | Driver lacks `Ephemeral` support, missing node plugin, wrong attributes/Secret | `get csidriver -o yaml`, Pod Events, driver-specific docs |
| Generic ephemeral has PVC/PV yet app sees no files | Wrong mount path or app wrote into container writable layer | `volumeMounts`, `volumes`, process paths; test with a simple file |
| PVC does not disappear after deleting Pod | GC/finalizer pending, PVC still in use, abnormal controller/ownerRef | `ownerReferences`, `deletionTimestamp`, PVC protection, Events |
| PV/backing disk remains after PVC deletion | `Retain`, provisioner failure, pending cloud deletion | PV reclaim policy, storage controller/backend; never force-remove finalizers |
| Deployment scale-up exhausts quota/cost | Each replica creates its own generic ephemeral PVC | Count Pods/PVCs, `requests.storage`, quotas, capacity, and node storage limits |
| New Pod reusing name hits volume conflict | Old PVC still exists with a different owner UID | Compare `ownerReferences`/UID; let GC complete per procedure |
| `kubectl top` shows CPU/RAM fine yet Pod is `Pending` | Storage binding/quota/mount is unrelated to CPU/RAM | PVC/StorageClass/CSI Events, scheduling constraints |

### 11.3. Minimum Read-Only Commands for Generic Ephemeral

```bash
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  describe pod generic-scratch
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get pvc generic-scratch-scratch -o yaml
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  describe pvc generic-scratch-scratch
kubectl --context LAB_CONTEXT get storageclass LAB_STORAGECLASS -o yaml
kubectl --context LAB_CONTEXT -n ephemeral-scratch-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Read the PV using its actual name once the PVC is Bound. If the expected PVC does not exist, that absence itself is the clue to investigate—**do not immediately create a manual PVC with the same name** to force the Pod to run. For inline CSI, use `get csidriver`/`describe pod` and driver docs.

### 11.4. Lowest-Risk Troubleshooting Order

1. **Verify context, namespace, Pod UID, and volume type.** Never confuse a PVC from another similarly named Pod.
2. **Read Events/conditions before changing anything.** Separate Pending from scheduling/StorageClass/quota vs. node mount failures.
3. **Check source manifests:** `storageClassName`, `accessModes`, `volumeMode`, capacity, `mountPath`, Pod `securityContext`, CSI driver attributes.
4. **Inspect infrastructure within your permissions:** StorageClass/provisioner/CSI node plugin/topology and quotas; never modify CRDs or daemon controllers arbitrarily.
5. **Fix from desired state** (GitOps/Helm/manifests). Changing a Pod template/volume template typically requires a new Pod; never recklessly patch a Bound PVC to change volume types.
6. **Monitor impact:** PVC/PV counts, storage provisioning latency, volume attachment failures, Pod readiness, app error rates, and cost.
7. **Controlled cleanup:** check reclaim policies, `ownerReferences`, and backend resources. If finalizers remain, verify why before requesting intervention.

## 12. Common Misconceptions and Selection Scenarios

### 12.1. "Having 'ephemeral' in the name means the volume lives only in RAM"

False. Only `emptyDir.medium: Memory` uses tmpfs; generic ephemeral can provision cloud disks or network PVs, and inline CSI can fetch data from any backend the driver chooses.

### 12.2. "Both CSI ephemeral and generic ephemeral create a PVC"

False. Inline CSI `volumes[].csi` **does not create a PVC**; generic `volumes[].ephemeral.volumeClaimTemplate` **does create a PVC**.

### 12.3. "Every CSI driver can be used for inline ephemeral"

False. The driver must advertise `Ephemeral` lifecycle support and have its plugin running on the node. A default `CSIDriver` does not support Ephemeral just because it is a CSI driver.

### 12.4. "Generic ephemeral is just another flavor of `emptyDir`"

False. Generic ephemeral goes through PVC/PV/StorageClass and brings capacity, topology, provisioners, quotas, and reclaim policies. `emptyDir` is typically managed by the kubelet/node without creating a PVC.

### 12.5. "Because the PVC shares the Pod's name, a new Pod reuses the old data"

False. Generic ephemeral PVCs carry an **`ownerReference` pointing to the Pod UID**. A new Pod, even with the same name, does not adopt the old PVC from a different Pod UID.

### 12.6. "Once the Pod is deleted, the cloud disk is guaranteed deleted immediately"

False. Garbage collection, PVC/PV protection, `Retain`/`Delete` reclaim policies, and external provisioners can introduce delays or preserve backing resources. Track the entire lifecycle.

### 12.7. "Just raising `ephemeral-storage` limits gives generic ephemeral more space"

False. Generic ephemeral PVCs use `resources.requests.storage` in `volumeClaimTemplate` and provisioner/PV capacity limits. Container `ephemeral-storage` governs separate local ephemeral usage.

### 12.8. "Inline CSI is always faster than generic ephemeral"

Not guaranteed. Performance depends on driver, network, filesystem, backend, node topology, caching, and load. Benchmark on your target workload and storage system.

### 12.9. "To debug mounts, just enable `privileged` or mount `hostPath`"

Unsafe. That widens host access and obscures permission/CSI issues. Rely on Pod Events, PVC conditions, and driver docs; only adjust permissions per approved policy.

### 12.10. "A generic ephemeral PVC can be shared across all Deployment replicas"

Incorrect by design. Each Pod/volume gets its own PVC. If shared persistent data is needed, use a StorageClass/accessMode designed for multiple consumers and an independently managed PVC.

## 13. Self-Check Questions and Summary

1. **Where is inline CSI ephemeral declared?** `Pod.spec.volumes[].csi`.
2. **Where is generic ephemeral declared?** `Pod.spec.volumes[].ephemeral.volumeClaimTemplate`.
3. **Which one automatically creates a PVC?** Generic ephemeral; inline CSI does not.
4. **What is the generated PVC name for Pod `report-worker` with volume `scratch`?** `report-worker-scratch`.
5. **Which namespace does a generic ephemeral PVC belong to?** The same namespace as the Pod.
6. **Who owns a generic ephemeral PVC?** The specific Pod via `ownerReference` to the Pod UID; the PVC lifecycle follows the Pod.
7. **If `CSIDriver.spec.volumeLifecycleModes` is `[Persistent]`, can you use inline CSI?** No; `Ephemeral` support is required.
8. **Are inline CSI `volumeAttributes` universal across drivers?** No; keys/values are driver-specific.
9. **Does generic ephemeral need a real `storageClassName`?** It needs valid storage backend/PVC provisioning; it can use the default class if suitable, though labs should specify a verified class.
10. **Is a `Pending` PVC with `WaitForFirstConsumer` always an error?** No; it may simply be waiting for Pod scheduling/binding.
11. **What can `reclaimPolicy: Retain` leave behind after Pod/PVC deletion?** The PV and backing storage may remain and require manual handling.
12. **Does StorageClass `Delete` guarantee an instant cloud disk wipe?** No; controllers/provisioners operate asynchronously and can fail.
13. **Does a container restart inside the same Pod necessarily wipe generic ephemeral data?** Usually no; the Pod's PVC/volume still exists.
14. **When a Deployment replaces an old Pod with a new Pod, is generic ephemeral data reused?** No.
15. **Why must `emptyDir.medium: Memory` pay attention to memory limits?** Because tmpfs data can count toward Pod/container memory usage under kernel accounting.
16. **Does raising `limits.ephemeral-storage` directly grow a 128Mi generic ephemeral PVC to 1Gi?** No; those are different resource types.
17. **A non-root Pod cannot write to `/scratch`; what should you check?** UID/GID, `fsGroup`, CSI `fsGroupPolicy`, mount permissions, and StorageClass/driver.
18. **Why must you inspect the StorageClass before the lab?** Dynamic provisioning can create real disks incurring costs, quotas, topology constraints, and reclaim behavior.
19. **If an inline CSI Pod stalls mounting, which PVC should you look for?** There is no auto-created PVC for inline mode; inspect `CSIDriver`, node plugins, and Pod Events.
20. **To persist database data across Pod deletion, what should you use?** A durable PVC or StatefulSet with `volumeClaimTemplates` and retention/backup policies, not ephemeral scratch.
21. **Why should you never force-remove PVC/PV finalizers when cleanup stalls?** It can bypass cleanup of active storage and leave orphaned data or disks behind.
22. **A Deployment with 10 replicas each requesting 2Gi generic ephemeral requires planning for what?** Roughly 10 separate PVCs totaling 20Gi requested, plus provisioner/quota/attach/cost limits.

### Selection and Operations Checklist

| Question | Decision guidance |
| --- | --- |
| Must data survive Pod replacement? | Yes → **do not choose ephemeral**; use persistent storage with a clear lifecycle |
| Does scratch only need simple local disk/memory? | Consider `emptyDir` and matching limits |
| Is there a specialized CSI driver supporting inline Ephemeral? | Yes → evaluate inline CSI if driver-specific semantics are needed |
| Do you need standard storage requests and StorageClass/PVC semantics? | Consider generic ephemeral |
| Have cost/quotas/StorageClass been verified? | Mandatory before creating generic ephemeral volumes on clusters with cloud storage |
| Do scheduler and topology match? | Check `volumeBindingMode`, node/zone, capacity, and attach limits |
| Can the non-root process write? | Verify `fsGroup`/driver and permissions; never elevate privileges arbitrarily |
| Is the data sensitive? | Encryption, Secret hygiene, snapshot/backup/erasure policies |
| When the Pod is deleted, what happens to backing storage? | Check `ownerReference`, GC, PVC/PV protection, and `reclaimPolicy` |
| Do labs/rollouts verify cleanup? | Trace Pod→PVC→PV→backing resources; do not stop at namespace deletion |

### Key Takeaways

- **Inline CSI ephemeral:** `volumes[].csi`, CSI driver must support `Ephemeral`, **does not auto-create a PVC**, provisioning and cleanup are driver-driven.
- **Generic ephemeral:** `volumes[].ephemeral.volumeClaimTemplate`, Kubernetes creates **PVC `podName-volumeName`**, uses StorageClass/PV, and garbage-collects via Pod `ownerReference`.
- **Ephemeral describes lifecycle, not disk media.** Generic ephemeral can still create cloud disks; inline CSI can use network-backed data.
- **Generic ephemeral PVCs follow Pod UID**, so a new Pod does not automatically reuse old data even with the same name.
- **When a Pod is deleted, the PVC/PV/backing storage do not necessarily vanish simultaneously**; `Retain` and finalizers must be monitored.
- **Do not confuse `ephemeral-storage` with PVC capacity**; they are distinct quotas and accounting mechanisms.
- **Driver, StorageClass, quotas, topology, `securityContext`, and reclaim policies** are the evidence to examine before editing mount settings or Pending workloads.
- **Test inline CSI only with an approved real driver**; test generic ephemeral only on a lab StorageClass whose scope, cost, and cleanup you have verified.

When designing temporary storage for Kubernetes, start with the question: **"Who creates the storage, and what happens when the Pod disappears?"** With inline CSI ephemeral, the answer lies in the **CSI driver and mount flow**; with generic ephemeral, it lies in the **auto-created PVC, StorageClass, PV, and garbage collection**. Understanding both lifecycles helps prevent unintended data loss, limit orphaned storage costs, and operate workloads safely.
