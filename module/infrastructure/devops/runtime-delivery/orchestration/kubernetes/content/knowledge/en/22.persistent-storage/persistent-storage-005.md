# Binding Process and Default StorageClass Selection

## 1. Why does a PVC stay Pending or automatically create a disk even without specifying a StorageClass?

A team deploys PostgreSQL on Kubernetes. They create a `PersistentVolumeClaim` (PVC) requesting 10Gi and omit `storageClassName`. In the development cluster, the PVC immediately transitions to `Bound` and a new volume is created. On another cluster, the PVC remains `Pending` because there is no default StorageClass. In a third environment, the PVC is `Bound` yet the Pod fails to schedule because the volume sits in an incompatible availability zone.

All three behaviors can **be completely consistent with cluster configuration**. Distinguish:

- **PVC**: a storage request that a workload wants to consume.
- **PV**: a specific storage resource bound to a claim.
- **StorageClass**: describes how volumes are provisioned/managed, including provisioner and binding timing.
- **Binding**: the step matching a PVC with **a suitable PV**, not a guarantee that the application has mounted it and written data successfully.
- **Default StorageClass**: the cluster-designated choice for PVCs that do not explicitly request a class, which may trigger **dynamic provisioning**.

This lesson belongs to the **Persistent Storage** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Learners apply desired-state thinking, controller observation, scheduling, Services, and operational permissions when deploying Kubernetes workloads, avoiding data loss or unintended cloud resource provisioning.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the one-to-one relationship between a PV and PVC during binding, distinguishing binding from attach/mount.
2. Trace the paths of **static provisioning** and **dynamic provisioning**.
3. Correctly read `StorageClass.provisioner`, `volumeBindingMode`, `reclaimPolicy`, `allowVolumeExpansion`, and related parameters.
4. Distinguish the three PVC declaration patterns: **omitting `storageClassName`**, setting `storageClassName: ""`, or specifying an **explicit StorageClass name**.
5. Explain the annotation marking a default StorageClass, multiple default classes, and retroactive default assignment for previously created PVCs.
6. Compare `Immediate` and `WaitForFirstConsumer`, especially when PVs/CSI are constrained by node/zone and the scheduler must pick Pod placement.
7. Verify `Pending/Bound`, `Available/Released` states, Events, and common class-selection/binding errors.
8. Practice reading cluster configuration, creating a PVC **intentionally without provisioning storage**, and optionally creating a PVC provisioned via the default class **when authorized**.
9. Safely clean up test resources according to reclaim policy without deleting PV/PVCs containing business data.

> **Safety:** Do not create or delete cluster-level StorageClasses or PVs in labs. Do not edit default annotations on shared StorageClasses, never delete production PVCs, and never provision cloud disks without authorization. Illustrative PV/StorageClass manifests are for reading only, unless explicitly marked for the lab namespace.

## 2. Four entities and two different lifecycles

### 2.1. PersistentVolume (PV)

`PersistentVolume` is a **cluster-scoped** resource describing a volume with capacity, access modes, volume mode, StorageClass, and backend details. A PV can be pre-created by an administrator, or created by a dynamic provisioner after a PVC requests it.

A PV also has a phase and reclaim policy. It does not belong to an application namespace, though once bound it holds `spec.claimRef` pointing to the specific PVC.

### 2.2. PersistentVolumeClaim (PVC)

`PersistentVolumeClaim` is a **namespaced** resource. Workloads in the same namespace reference a PVC by name in `spec.volumes[].persistentVolumeClaim.claimName`.

A PVC typically declares:

- `resources.requests.storage`: required capacity.
- `accessModes`: access mode per storage backend semantics, e.g., `ReadWriteOnce`.
- `volumeMode`: `Filesystem` or `Block`.
- `storageClassName`: desired class, or `""` to indicate no class.
- `selector` or `volumeName` when pre-selecting a static volume.
- Other requirements where supported by driver/API, such as volume attributes or a valid data source.

A PVC becomes `Bound` to **one** PV. The binder does not split one PV into multiple capacity slices to bind multiple PVCs independently. Certain access modes let multiple Pods **share one PVC** per backend/driver, yet that does not mean one PV binds multiple PVCs simultaneously.

### 2.3. StorageClass

`StorageClass` is a **cluster-scoped** resource describing a storage tier and provisioning workflow. Depending on the class, primary fields include:

| Field | Meaning | Notes |
| --- | --- | --- |
| `metadata.name` | Class name used by PVCs | Must match `PVC.spec.storageClassName` when specified |
| `provisioner` | Driver/provisioner creating dynamic PVs | Driver may be missing or unhealthy even when the class exists |
| `parameters` | Backend properties understood by the provisioner | Typically vendor-specific; should not hold plaintext secrets unless designed for it |
| `reclaimPolicy` | Policy for dynamically provisioned PVs after claim release | If omitted, default StorageClasses normally use `Delete` |
| `volumeBindingMode` | `Immediate` or `WaitForFirstConsumer` | Defaults to `Immediate` if omitted |
| `allowVolumeExpansion` | Whether claim size expansion requests are allowed | Works only if driver/backend support it |
| `mountOptions` | Mount options for created volumes | Misconfiguration can cause mount failures |
| `allowedTopologies` | Topology restrictions when supported by driver/provisioner | Can leave PVCs unprovisioned if no matching nodes exist |

**A StorageClass is not a volume.** It describes how one or more volumes are provisioned upon request. A class existing does not guarantee the provisioner is running or that the backend has remaining quota/capacity.

### 2.4. Pod consuming a PVC

A Pod references a PVC and mounts it into a container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: db-consumer
  namespace: app
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: db-data
```

This manifest illustrates **relationships only**; it will not run if namespace `app` or PVC `db-data` does not exist. The Pod does not reference the StorageClass directly; it references the PVC, while the PVC determines the class/PV.

### 2.5. Relationship diagram

```mermaid
flowchart TB
    POD["Pod / Deployment / StatefulSet"] -->|"claimName"| PVC["PVC: namespace app"]
    PVC -->|"Bound: spec.volumeName"| PV["PV: cluster-scoped"]
    PVC -. "if dynamic provisioning needed" .-> SC["StorageClass: cluster-scoped"]
    SC -. "provisioner / CSI" .-> PV
    PV --> DISK["Backend disk / file share / storage system"]
    CTRL["PV controller / external provisioner"] -. "reconcile PVC/PV" .-> PVC
    SCHED["Scheduler / VolumeBinding"] -. "select node & volume" .-> POD
    SCHED -. "topology" .-> PVC
```

**Do not conflate three distinct state columns:** `PVC Bound` is control-plane binding; `PodScheduled=True` is node assignment; `Mounted` and app `Ready` still depend on kubelet/CSI, filesystems, and the application.

## 3. How does PV ↔ PVC binding work?

### 3.1. Key matching criteria

When matching a PVC to an existing PV, the system evaluates compatibility between request and resource. Commonly involved attributes:

| PVC condition | PV condition | Example |
| --- | --- | --- |
| Requested capacity | PV capacity must be **large enough** | A 5Gi PVC can bind a 10Gi PV, not a 2Gi PV |
| `accessModes` | PV supports the requested modes | An RWO PVC needs a PV supporting RWO |
| `volumeMode` | Must match between `Filesystem` and `Block` | A Block PVC will not bind a Filesystem-only PV |
| `storageClassName` | Classes must match | A `fast-ssd` PVC will not bind a `slow-hdd` PV |
| `selector.matchLabels/matchExpressions` | PV labels must match | Selects only PVs from a pre-prepared volume group |
| Binding/claimRef | PV is not reserved for another PVC | A Bound PV is unavailable for new claims |
| Topology | Affects whether Pods can use the PV | PV `nodeAffinity` can block scheduling if nodes are incompatible |

**`nodeAffinity`** is especially important: a PVC may bind to a PV, yet the Pod cannot run on any node able to access that PV. This easily occurs when a volume is bound/provisioned under `Immediate` before the scheduler evaluates Pod constraints.

### 3.2. What does PVC Bound mean?

When binding succeeds:

- `PVC.status.phase` is typically `Bound`.
- `PVC.spec.volumeName` points to the bound PV name.
- `PV.status.phase` is `Bound`.
- `PV.spec.claimRef` references the PVC (namespace/name and required identifying details).

Never treat `Bound` as proof that:

- A filesystem has been created and mounted.
- A Pod has been scheduled.
- Data is backed up or replicated across zones.
- The volume can attach to multiple nodes.
- Backend capacity and durability meet RPO/RTO.

### 3.3. PV and PVC phases

| Resource | Phase | Interpretation |
| --- | --- | --- |
| PV | `Available` | Volume is available and not bound to any claim |
| PV | `Bound` | PV is bound to a PVC |
| PV | `Released` | Claim was deleted, but PV is not yet ready for reuse |
| PV | `Failed` | Automated volume reclamation/operation failed |
| PVC | `Pending` | Not yet bound to a PV; may be waiting for a provisioner or consumer Pod |
| PVC | `Bound` | Bound to a PV |
| PVC | `Lost` | PVC was bound, but its corresponding PV can no longer be found in certain error conditions |

**PVC Pending does not equal failure.** With `WaitForFirstConsumer`, a newly created PVC without a consumer Pod stays Pending by design. Conversely, a PVC staying Pending long-term under `Immediate` with `ProvisioningFailed` Events calls for investigating drivers or quotas.

### 3.4. Binding is an asynchronous process

Kubernetes operates by reconciling desired state:

```mermaid
flowchart TD
    A["PVC accepted by API server"] --> B{"Matching static PV available?"}
    B -->|"Yes and eligible to bind"| C["Binder pairs PVC <-> PV"]
    B -->|"No"| D{"Does PVC use a StorageClass with dynamic provisioner?"}
    D -->|"No"| E["PVC Pending, waiting for matching PV"]
    D -->|"Yes"| F{"Binding mode?"}
    F -->|"Immediate"| G["Provision early when PVC appears"]
    F -->|"WaitForFirstConsumer"| H["Wait for consumer Pod to be evaluated by scheduler"]
    G --> I["Provisioner creates PV and backend"]
    H --> I
    I --> C
    C --> J["PVC/PV Bound"]
    J --> K["Pod scheduled / CSI attach-mount / app Ready"]
```

Diagram simplified: with `WaitForFirstConsumer` and **existing PVs**, the scheduler can also coordinate selecting a topology-compatible PV rather than necessarily creating a new PV. Additionally, a class can be static using `kubernetes.io/no-provisioner`, creating no dynamic PVs.

## 4. Static provisioning: pairing a PVC with a pre-prepared PV

### 4.1. Static binding flow

An administrator creates a PV ahead of time (representing an NFS share, local volume, or other backend). A user creates a PVC requesting matching storage. The binder selects an `Available` PV meeting the matching rules.

```text
Admin creates PV (Available)
    |
    +--> PVC appears with compatible size/mode/class/selector
                |
                +--> PV controller binds
                         |
                         +--> PV Bound <-> PVC Bound
                         |
                         +--> Pod mounts via PVC (when ready)
```

Example **local PV for reading only — DO NOT APPLY**, as it requires preparing a node path, exact topology, and cluster-scoped permissions:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: manual-local-pv-demo
  labels:
    storage-lab: manual
spec:
  capacity:
    storage: 5Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  local:
    path: /mnt/manual-volume-demo
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - example-worker
```

**No real volume exists** merely by copying YAML. With a `local` PV, the path must exist on the node with the matching hostname and have proper file permissions; the scheduler must also be able to select that node. In production, local PVs do not provide cross-node replication or failover.

### 4.2. PVC requesting a classless PV

Example **conceptual PVC** selecting an empty-class static PV:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: manual-claim
  namespace: app
spec:
  storageClassName: ""
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 3Gi
  selector:
    matchLabels:
      storage-lab: manual
```

If `manual-local-pv-demo` is `Available`, classless, and satisfies other conditions, the PVC can bind to the 5Gi PV even though it only requested 3Gi. The PVC is not sliced exactly to 3Gi: **the entire PV is dedicated to that PVC**.

### 4.3. Pre-binding with `volumeName` and `claimRef`

Sometimes you must target an exact PV/PVC pair:

```yaml
# Snippet inside PVC.spec
spec:
  volumeName: manual-local-pv-demo
  storageClassName: ""
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 3Gi
```

On the PV side, an admin can **pre-reserve** a PV for a specific PVC:

```yaml
# Snippet inside PV.spec
spec:
  claimRef:
    namespace: app
    name: manual-claim
```

Pre-binding is useful when reattaching a PV holding existing data or when multiple PVs share identical capacity/class. However:

- You must verify the owner, namespace, claim details, and real PV state.
- Explicit binding can bypass certain automatic matching rules like node affinity; **storageClass, access modes, and requested storage size** checks still apply.
- Pre-binding does not create a storage backend, fix data paths, or **guarantee the Pod can schedule**.
- Never manually patch `claimRef` on a Bound/Released PV holding production data; follow recovery/ownership procedures.

### 4.4. Selectors can prevent dynamic provisioning

A PVC with a non-empty `selector` is normally used to target specific static PVs. Under standard Kubernetes mechanics, a PVC with a non-empty selector **is not dynamically provisioned** like a selector-less PVC. If no matching PV exists, it may stay Pending even when the cluster has a default StorageClass.

This is a frequent explanation for "there is a default StorageClass, so why isn't my PVC creating a disk?" Inspect both `spec.selector` and Events, not just the class field.

## 5. Dynamic provisioning: StorageClass and external provisioner

### 5.1. Path when the volume does not exist yet

With dynamic provisioning, users do not manually create a PV for every PVC. The PVC references a StorageClass with a compatible provisioner:

```mermaid
sequenceDiagram
    participant U as User / Controller
    participant API as API Server
    participant PVCTRL as PV Binder
    participant PROV as External Provisioner / CSI
    participant STORE as Storage Backend
    U->>API: Create PVC (storageClassName)
    API-->>PVCTRL: Unbound PVC
    PVCTRL-->>PROV: PVC needs provisioning per StorageClass
    PROV->>STORE: CreateVolume with params, capacity, topology
    STORE-->>PROV: Volume created
    PROV->>API: Create PV and link claim
    PVCTRL->>API: Bind PV <-> PVC
    API-->>U: PVC.status.phase = Bound
```

The diagram shows logical flow only. Real clusters involve multiple controllers/sidecars and CSI versions; with `WaitForFirstConsumer`, the scheduler must select a node/topology before volume creation, so the exact sequence differs.

### 5.2. StorageClass example (read-only, do not apply)

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-csi-standard
provisioner: csi.example.invalid
parameters:
  type: standard
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

`csi.example.invalid` is a **dummy** driver name; the manifest will not work without a real provisioner. Valid keys in `parameters` depend on the actual driver.

When a PVC specifies this class (assuming a real driver):

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: app
spec:
  storageClassName: example-csi-standard
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 10Gi
```

If the driver is unhealthy, lacks cloud permissions, hits quota limits, or cannot satisfy topology/capacity, the PVC can stay Pending and emit Events such as `ExternalProvisioning` or `ProvisioningFailed`.

### 5.3. StorageClass does not guarantee a performance standard

Names like `fast`, `gold`, or `ssd` are merely organizational conventions. They **do not automatically guarantee** IOPS, throughput, latency, durability, replication, snapshots, encryption, or backups.

When choosing a class for a database, verify:

- Storage backend and zone/region availability.
- Support for access modes, volume mode, expansion, and snapshots.
- IOPS, throughput, and cost model.
- Reclaim policy, encryption, and data retention.
- CSI driver compatibility, provisioner identity, and limits.
- Failover and attach/detach capabilities.
- Namespace, cloud account, and storage pool quotas.

## 6. Default StorageClass selection

### 6.1. Marking the default class with an annotation

A StorageClass can be marked as default:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: standard-lab
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: csi.example.invalid
volumeBindingMode: Immediate
```

This is a **structural example for reading**; do not create the class. Marking a class as default tells Kubernetes which class to assign to PVCs **that omit a class**; it never alters PVCs that already specified another class.

**Important:** The default class is identified via its **annotation**, not because its name is `standard`, `default`, or because it appears first in `kubectl get sc`.

### 6.2. Three PVC declarations and their distinct outcomes

| PVC.spec | Meaning | Typical behavior |
| --- | --- | --- |
| No `storageClassName` | "Class omitted; default may be used" | Admission/controller can assign the default StorageClass |
| `storageClassName: ""` | **Explicitly requests no StorageClass** | Not assigned default; looks for matching classless PV |
| `storageClassName: fast-ssd` | **Selects a specific class** | Only binds/provisions via that class; never falls back to default |
| `storageClassName: null` | Unset state in supported API/defaulting cases | Not equivalent to empty string; inspect the object post-admission |

Example 1 — Omitted:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: implicit-default
  namespace: app
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 2Gi
```

If the cluster has an eligible default StorageClass, the PVC is normally assigned that class and can proceed to dynamic provisioning or wait for a consumer depending on binding mode.

Example 2 — Explicitly **classless**:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: no-class
  namespace: app
spec:
  storageClassName: ""
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 2Gi
```

This PVC will not receive the default class automatically. It needs a classless PV satisfying all matching criteria to bind; otherwise it stays Pending. **This differs from omitting the field.**

Example 3 — Explicit class:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: explicit-class
  namespace: app
spec:
  storageClassName: fast-ssd
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 2Gi
```

If class `fast-ssd` does not exist or lacks a healthy provisioner, the PVC can stay Pending; Kubernetes does not automatically fall back to a different default just because the selected class fails.

### 6.3. Implications for GitOps, Helm, and shared manifests

A Helm chart whose PVC omits `storageClassName` can:

- Use different storage backends across clusters with different defaults.
- Provision expensive cloud disks in production while remaining Pending on another kind/minikube setup.
- Change behavior for **new** PVCs whenever the platform switches the default.
- Make zone, encryption, reclaim policy, and performance unpredictable.

For workloads with clear data requirements, **specify an approved StorageClass** in environment config, or establish the default class as part of an explicit operational contract.

Do not use `storageClassName: ""` globally to "prevent spending money" if an application truly needs a persistent volume: it demands a matching classless static PV and can leave Pods Pending indefinitely.

## 7. When a default StorageClass is created or changed

### 7.1. No default existed when the PVC was created

A PVC that **omitted** `storageClassName` when the cluster had no default may stay Pending awaiting a matching volume. Kubernetes includes **retroactive default StorageClass assignment** for eligible classless PVCs once a default class appears later.

Key points to remember:

1. A PVC with `storageClassName: ""` will **not** be switched to the default via that mechanism.
2. A PVC without the `storageClassName` field may be updated to use the newly established default.
3. A **Bound** PVC or one with an explicit class should never be treated as automatically migrated to another backend.
4. Exact behavior and timing depend on cluster version and controller health; always inspect the live object and Events.

**Risk:** A PVC sitting Pending for days without a class can suddenly begin **dynamic provisioning** once the platform enables a default class, creating new volumes and charges. Operations teams should inventory PVCs omitting a class before changing defaults.

### 7.2. If multiple StorageClasses are marked default

Kubernetes allows **multiple classes to carry the default annotation**. For a new PVC omitting `storageClassName`, the defaulting mechanism selects the **most recently created default StorageClass** under current Kubernetes behavior.

Do not treat this as a desired long-term configuration. Multiple defaults create risks:

- Deployers cannot predict which class a new PVC will receive.
- Clusters may have different StorageClass creation histories.
- Changing lifecycles or default annotations can cause provisioning drift.
- Encryption, data retention, cost, and topology policies can easily be misselected.

Unlike some other APIs, **having multiple default StorageClasses does not automatically cause PVC creation to be rejected immediately**. Inspect annotations and `metadata.creationTimestamp` rather than trusting a single `(default)` label in a table.

### 7.3. Switching the default class does not migrate old data

If today's default class is `standard-hdd` and tomorrow it changes to `premium-ssd`:

- **New PVCs omitting a class** can use the new class.
- Existing Bound PVCs with `spec.storageClassName: standard-hdd` do not automatically move data to SSD.
- Changing the default StorageClass does not copy disks, resize filesystems, or move availability zones.
- Migration requires snapshots/restores, cloning/replication, or application-level data transfer per backend capabilities, plus a rollback plan.

**Never change the cluster-wide default class just to fix a single PVC** without auditing every workload that creates new claims (StatefulSets, Helm releases, CronJobs, or operators).

### 7.4. Verify defaults via the API, not just summary tables

```bash
kubectl get storageclasses
kubectl get storageclasses -o yaml
kubectl describe storageclass APPROVED_CLASS
```

Replace `APPROVED_CLASS` with a returned name. Look for:

- `metadata.annotations.storageclass.kubernetes.io/is-default-class`.
- `metadata.creationTimestamp` if multiple defaults exist.
- `provisioner`, `volumeBindingMode`, `reclaimPolicy`.
- `allowedTopologies`, `parameters`, `allowVolumeExpansion`.
- Platform policies/permissions designating production classes.

`kubectl get sc` typically prints a `(default)` tag for convenience, yet **the full API YAML** is the authoritative source to verify.

## 8. Two binding modes: Immediate and WaitForFirstConsumer

### 8.1. Immediate: provision/bind volume before knowing where the Pod will run

With `volumeBindingMode: Immediate`, binding/provisioning begins when the PVC is created, **without waiting for a consumer Pod**.

```mermaid
sequenceDiagram
    participant PVC as PVC
    participant PROV as Provisioner / Binder
    participant PV as PV + Backend
    participant POD as Consumer Pod
    participant SCH as Scheduler
    PVC->>PROV: PVC created with Immediate
    PROV->>PV: Find/bind PV or create volume
    PV-->>PVC: Bound
    POD->>SCH: Request scheduling and mount PVC
    SCH->>PV: Check topology/volume node affinity
    PV-->>SCH: Compatible or conflict
```

Advantage: you can see the PVC Bound before any Pod exists. However, for zone/node-constrained storage, a volume may be provisioned or bound somewhere incompatible with the Pod's `nodeSelector`, node affinity, requests, or topology.

Example: the volume ends up in `zone-a` while the Pod has required node affinity for `zone-b`. The PVC is Bound, yet the Pod stays Pending and Events may report `volume node affinity conflict`.

### 8.2. WaitForFirstConsumer (WFFC): coordinating scheduler and storage

With `volumeBindingMode: WaitForFirstConsumer`, binding/provisioning waits until a Pod using the claim appears and the scheduler can evaluate the full picture:

- Pod resource requests and available node capacity.
- Pod `nodeSelector`, node affinity, taints/tolerations.
- PV `nodeAffinity` for static PVs.
- CSI topology constraints and `StorageClass.allowedTopologies` if defined.
- Any other PVCs required by the Pod.

```mermaid
sequenceDiagram
    participant POD as Consumer Pod
    participant SCH as Scheduler / VolumeBinding
    participant PVC as PVC (WFFC)
    participant CSI as Provisioner / PV binding
    participant NODE as Selected Node
    POD->>SCH: Pod needs unbound PVC
    SCH->>SCH: Filter nodes by requests and affinity
    SCH->>PVC: Coordinate topology/node selection
    PVC->>CSI: Provision/bind matching topology
    CSI-->>PVC: PV/PVC Bound if successful
    SCH->>NODE: Bind Pod to selected node
    NODE->>NODE: Kubelet + CSI attach/mount
```

This is a logical model; reservation/binding/provisioning happen asynchronously. WFFC **does not** guarantee a volume can be created if the CSI driver, quotas, topology, or node capacity fall short.

### 8.3. A Pending PVC before a consumer exists can be normal

A WFFC claim created **with no consumer Pod** may remain `Pending` with an Event mentioning `WaitForFirstConsumer`. This is not an error to "fix" by switching to `Immediate`.

Verify:

1. Does the StorageClass actually set `volumeBindingMode: WaitForFirstConsumer`?
2. Does a consumer Pod exist referencing the exact PVC in the same namespace?
3. Are all nodes filtered out for the Pod due to requests, affinity, taints, or topology?
4. Is the provisioner/CSI healthy, authorized to create volumes, and within quota?
5. Do Pod/PVC Events report waiting for a consumer or a provisioning failure?

### 8.4. Avoid `spec.nodeName` when using WFFC

Setting `Pod.spec.nodeName` directly causes the Pod to **bypass the normal scheduler**. With WFFC, this can leave the PVC Pending because coordinated volume binding/provisioning never executes as intended.

**Never use `nodeName` as a "quick fix" for a Pending Pod with a WFFC PVC.** If you need to pin a Pod to a specific node, use `nodeSelector` or node affinity so the scheduler remains involved.

### 8.5. Brief comparison

| Criterion | Immediate | WaitForFirstConsumer |
| --- | --- | --- |
| Binding/provisioning timing | When PVC is created | When a consumer Pod is evaluated by scheduler |
| Can PVC become Bound without a Pod? | Yes | Usually waits, depending on pre-existing volumes/state |
| Does scheduler know Pod constraints before picking volume? | Not necessarily | Coordinates before picking node/volume |
| Suitability for zonal/local storage | Risks topology mismatch | Generally better suited when driver supports it |
| When PVC is Pending with no Pod | May indicate provisioning/matching problem | Can be the intended normal state |
| Using Pod `spec.nodeName` | Risks mismatched placement | Especially likely to stall/block WFFC |
| Guarantees Pod mounts cleanly | No | No |

## 9. Topology, access modes, and attach limits

### 9.1. PV nodeAffinity and availability zones

A PV constrained to a node or zone:

```yaml
# Illustrative PV.spec snippet
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

A PVC can bind to that PV, yet a Pod requiring `zone-b` cannot schedule onto a node that satisfies both the Pod and volume access. Never manually edit PV `nodeAffinity` to another zone if physical data has not moved.

### 9.2. Binding differs from attach and mount

Distinguish three steps:

1. **Binding:** PVC ↔ PV inside the Kubernetes API.
2. **Attach (if backend requires):** CSI/controller attaches the volume to the node, subject to storage/provider limits and access semantics.
3. **Mount:** Kubelet/CSI on the node prepares the filesystem or block device for the container.

A Bound PVC with a Pod stuck in `ContainerCreating` may reflect `FailedAttachVolume`/`FailedMount`, CSI node plugins, filesystems, or credentials. Read **Pod Events** instead of modifying the default StorageClass.

### 9.3. Access modes are not absolute concurrency promises

| Mode | General meaning | Caution |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Mounted read-write by **one node** at a time per backend | Multiple Pods on the same node can share one PVC under compatible conditions |
| `ReadOnlyMany` (ROX) | Multiple nodes can mount read-only if driver supports | Does not imply the volume is replicated or backed up |
| `ReadWriteMany` (RWX) | Multiple nodes can mount read-write if storage supports | Not every CSI driver supports it; app must handle concurrency |
| `ReadWriteOncePod` (RWOP) | Restricts read-write usage to **one Pod** where supported by driver/API | Requires compatible CSI and component versions |

Do not select RWX just to scale database replicas: access modes never replace application-level consistency, locks, and replication.

### 9.4. A Pod with multiple PVCs is even harder to schedule

A Pod with two PVCs Bound to two PVs locked in two different zones may find **no node** able to access both. WFFC helps coordinate unbound PVCs at creation time, but cannot move data for PVCs that are already Bound.

Similarly, a node with plenty of CPU/RAM that hits its CSI/cloud **volume attach limit** cannot run additional Pods. Troubleshooting must consider Node Allocatable limits, `VolumeAttachment`/CSI state, and topology together.

## 10. Reclaim policy and data lifecycle: avoiding accidental deletion

### 10.1. `Delete` vs. `Retain`

`persistentVolumeReclaimPolicy` on the PV governs how the PV/backend volume is handled when the claim is released:

| Policy | Meaning | Risk |
| --- | --- | --- |
| `Delete` | When the claim/PV is reclaimed per lifecycle, the provisioner may delete the backend volume | **Data can be permanently lost**, exact behavior depends on driver |
| `Retain` | Keeps the PV/backend after the PVC is gone; manual intervention required for reuse | Leaves lingering data/costs; risks unsafe reuse if `claimRef` is cleared improperly |
| `Recycle` | Legacy mechanism removed from most modern workflows | Do not design new workflows around it |

StorageClass `reclaimPolicy` governs **dynamically provisioned** PVs (commonly defaulting to `Delete` if omitted). **The rule applied on claim deletion is the policy on the actual PV**, never guessed solely from the StorageClass name.

### 10.2. Deleting a PVC differs from stopping a Pod

- Deleting a Pod using a PVC stops the consumer while the PVC/PV remain, and an app can remount subject to access/topology rules.
- Deleting a PVC can trigger volume reclamation per PV policy; with `Delete`, the backend disk may be deleted.
- PVCs/PVs can hold **protection finalizers** delaying deletion while resources are still in use.
- When a `Retain` PV enters `Released`, old data may still exist. Never clear `claimRef` and bind it to another tenant without sanitization/ownership procedures.

**Never treat `kubectl delete pvc` as harmless metadata cleanup.** For production, confirm backups, snapshots, RPO/RTO, reclaim policy, application owner, and approval tickets first.

### 10.3. Resizing is not binding

If `allowVolumeExpansion: true` and the driver supports it, you can increase PVC storage requests. That belongs to **volume/filesystem expansion**, distinct from PV selection or default class selection. Never use resizing to fix a wrong `storageClassName`, missing matching PVs, or a missing CSI provisioner.

### 10.4. Quotas and costs

A PVC can be rejected at admission by a `ResourceQuota`/`LimitRange`, or provisioning can fail due to:

- Exhausted cloud disk quotas or storage pool capacity.
- Missing IAM/service account permissions for CSI.
- Missing IP/network reachability to the storage backend.
- No eligible topology available.
- Provider minimum/maximum volume size limits.
- Namespace storage size or PVC count quotas.

Distinguish **API admission rejecting PVC creation** from **a PVC created and sitting Pending in provisioning**. The two scenarios require different investigative paths.

## 11. Reading status, Events, and binding traces

### 11.1. Commands to start with

```bash
kubectl config current-context
kubectl get storageclasses
kubectl get storageclasses -o yaml
kubectl -n APP_NAMESPACE get pvc -o wide
kubectl -n APP_NAMESPACE describe pvc PVC_NAME
kubectl -n APP_NAMESPACE get pvc PVC_NAME -o yaml
kubectl -n APP_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Replace `APP_NAMESPACE` and `PVC_NAME` with verified values. Inspect:

- `PVC.spec.storageClassName`: actual value post-admission/defaulting.
- `PVC.spec.volumeName` and `status.phase`.
- `PVC.spec.selector`, `volumeMode`, `accessModes`, storage requests.
- Events: `WaitForFirstConsumer`, `ExternalProvisioning`, `Provisioning`, `ProvisioningFailed`, or messages indicating no matching PV.
- `StorageClass.provisioner`, `volumeBindingMode`, default annotation.
- If a consumer Pod exists: `FailedScheduling`, `FailedMount`, `FailedAttachVolume`.

**Do not include raw cloud identifiers, Secret contents, or credentials in public reports** when sharing full YAML output.

### 11.2. Identify the bound PV (if any)

```bash
kubectl -n APP_NAMESPACE get pvc PVC_NAME \
  -o jsonpath='{.status.phase}{"\n"}{.spec.storageClassName}{"\n"}{.spec.volumeName}{"\n"}'
kubectl get pv PV_NAME -o yaml
kubectl describe pv PV_NAME
```

If not yet Bound, `spec.volumeName` is typically empty and there is no `PV_NAME` to inspect. Never substitute an arbitrary PV name from the cluster and assume it belongs to the PVC under investigation.

Because PVs are cluster-scoped, reading them may require dedicated RBAC. If unauthorized, ask the platform team for the relevant topology/reclaim fields rather than escalating privileges yourself.

### 11.3. Inspect the Pod when the PVC is Bound yet the app remains Pending

```bash
kubectl -n APP_NAMESPACE get pods -o wide
kubectl -n APP_NAMESPACE describe pod POD_NAME
kubectl -n APP_NAMESPACE get pod POD_NAME -o yaml
```

Classify:

| Pod | PVC | Possibility |
| --- | --- | --- |
| `spec.nodeName` empty, `PodScheduled=False` | Pending WFFC | Scheduler may find no eligible node, or provisioning is pending |
| `spec.nodeName` empty | Bound to zonal PV | Pod affinity/taint/topology has no compatible node |
| Has `spec.nodeName`, `ContainerCreating` | Bound | CSI attach/mount, volume setup, or image pull |
| Pod Running but not Ready | Bound | Probe/app logic, not necessarily binding |
| Pod Running/Ready | Bound | App flow verified, though backup/durability is separate |

Do not assume PV binding is broken solely because a Pod is Pending. Inspect **both PVC status and Pod Events**.

### 11.4. Minimum evidence bundle for an incident ticket

```text
Cluster context / namespace:
PVC name, UID, generation, creation time:
PVC storageClassName (absent, "", or explicit):
PVC storage requests/accessModes/volumeMode/selector:
PVC phase, volumeName:
StorageClass default annotation/provisioner/volumeBindingMode/reclaimPolicy:
PV phase, claimRef, nodeAffinity (if any):
Consumer Pod, nodeName, selector/affinity, Events:
PVC/PV/CSI Events and timestamps:
Backend quota/capacity (if provided by platform):
Data ownership / backup / cleanup approval:
```

This evidence separates **missing class**, **no matching PV**, **provisioner failure**, **topology mismatch**, and **mount failure**.

## 12. Lab A: inspecting StorageClasses and defaults without creating disks

### 12.1. Lab prerequisites

- Run only on an authorized **dev/lab** cluster; do not modify cluster-wide resources.
- Have `kubectl` and read access to StorageClasses/PVCs; PV/CSIDriver read access depends on permissions.
- Examples using context `kind-lab-k8s` are **placeholders**; replace with your real lab cluster context.
- No special CNI or new CSI driver is needed for this **read-only** portion.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get storageclasses
kubectl --context=kind-lab-k8s get storageclasses -o yaml
```

If the cluster has no StorageClasses, an empty list is an important finding: PVCs omitting `storageClassName` cannot dynamically provision volumes, though they may still bind matching static PVs.

### 12.2. Record the matrix of existing classes

| Actual class | Default? | Provisioner | Binding mode | Reclaim policy | Topology/notes |
| --- | --- | --- | --- | --- | --- |
| Name from API | `true/false` | From `provisioner` | `Immediate/WFFC` | `Delete/Retain` | Per platform |
| ... | ... | ... | ... | ... | ... |

Inspect the `storageclass.kubernetes.io/is-default-class` annotation on **each** class. If multiple defaults exist, note them and report to the administrator instead of changing annotations yourself.

Inspect further if granted permissions:

```bash
kubectl --context=kind-lab-k8s get csidrivers
kubectl --context=kind-lab-k8s get nodes \
  -L topology.kubernetes.io/zone
kubectl --context=kind-lab-k8s get pv -o wide
```

Lacking permission to inspect PVs/CSI does not mean you should request `cluster-admin`. The lab can stop at StorageClass configuration and PVC status in your owned namespace.

### 12.3. Classify three PVC manifests by reasoning, without applying

Assume the cluster has one default StorageClass `approved-standard`:

| PVC declaration | Likely assigned class | Dynamic provisioning? |
| --- | --- | --- |
| Omit `storageClassName` | Default `approved-standard` | Possible, depending on provisioner/binding mode |
| `storageClassName: ""` | No class | Not via default; requires classless PV |
| `storageClassName: premium` | `premium` | Only via `premium` if it exists and supports it |

If the default class uses `WaitForFirstConsumer`, a PVC without a consumer Pod can stay Pending even with a healthy driver.

**Lab A is complete** when you know the exact default class name, provisioner, binding mode, reclaim policy, and what happens to PVCs that omit the field, use an empty string, or name an explicit class on your cluster.

## 13. Lab B: PVC intentionally Pending **without provisioning a storage backend**

This lab verifies that `storageClassName: ""` **does not trigger the default**. It creates a PVC requesting 1Gi with a selector intentionally matching no PV, so CSI is not asked to create a disk.

### 13.1. Safety prerequisites

- Run only on a lab cluster where you have permission to create Namespaces/PVCs and inspect PV labels (or where the platform confirms the marker label does not exist).
- No PV carries the label `lesson.storage.example.invalid/claim=never-match-005`. If one does, change the key/value and re-verify before running.
- `ResourceQuota`/`LimitRange` may block a 1Gi PVC request; if so, skip rather than changing namespace quotas just to run the exercise.
- A Pending PVC still exists in the API and can count against **PVC count or storage request** quotas; clean it up afterward.

Check:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get pv \
  -l lesson.storage.example.invalid/claim=never-match-005
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

If you are not permitted to list PVs to confirm the selector is unused, **skip Lab B** or ask the platform team to verify; never create a claim that risks matching an unintended PV.

### 13.2. Create a dedicated namespace

```bash
kubectl --context=kind-lab-k8s create namespace storage-binding-lab
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  auth can-i create persistentvolumeclaims
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get persistentvolumeclaims
```

If the namespace already exists, verify ownership and resources; never use a shared namespace blindly.

### 13.3. Manifest using no class and no matching PV

Save `pvc-no-class-pending.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: intentionally-unbound
  namespace: storage-binding-lab
  labels:
    lesson: binding-005
spec:
  storageClassName: ""
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  selector:
    matchLabels:
      lesson.storage.example.invalid/claim: never-match-005
```

Why is this manifest safer than omitting the field?

- `storageClassName: ""` **does not receive the default StorageClass**.
- `selector` accepts only PVs with a custom label verified not to exist.
- With no consumer Pod and no StorageClass, no provisioner is asked to create a disk for this claim.
- Expected state is PVC `Pending`; if quotas/admission disallow it, Kubernetes may reject creation immediately and no PVC will exist to inspect.

Apply only inside the lab namespace:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f pvc-no-class-pending.yaml
kubectl --context=kind-lab-k8s apply \
  -f pvc-no-class-pending.yaml
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc intentionally-unbound -o wide
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pvc intentionally-unbound
```

If API admission policy requires an explicit StorageClass or rejects empty class, record that outcome and **do not bypass the policy**.

### 13.4. Observe and draw accurate conclusions

Inspect the object:

```bash
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc intentionally-unbound \
  -o jsonpath='{.spec.storageClassName}{"\n"}{.status.phase}{"\n"}{.spec.volumeName}{"\n"}'

kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc intentionally-unbound -o yaml
```

Expected:

- `spec.storageClassName` is an empty string (JSONPath prints a blank line).
- `status.phase: Pending`.
- `spec.volumeName` is unset.
- Events may report no matching PV or no StorageClass; exact wording depends on the control plane.

**Do not conclude "the cluster doesn't support PVCs" from this example:** you **intentionally** created an unmatchable claim. The goal is to prove the default class is not assigned when `storageClassName: ""`. This is a **negative control**, not a provisioning success test.

### 13.5. Clean up the Pending PVC

Because this claim is unbound and provisioned no backend by design, clean up **only the lab object**:

```bash
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  delete pvc intentionally-unbound
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc
```

If you discover the PVC somehow Bound to a PV (due to a bad selector preflight or unexpected change), **halt this cleanup** and inspect PV/reclaim/ownership before deleting. Never assume data is disposable solely because the claim is named `intentionally-unbound`.

## 14. Lab C (optional): dynamic provisioning with the default StorageClass

**Perform only with explicit approval to provision a 1Gi persistent volume** on the lab cluster. This can create disks, cloud charges, quota consumption, and persistent data requiring post-test cleanup. If the cluster has no default class or multiple unapproved defaults, **skip Lab C**.

### 14.1. Inspect the default and reclaim policy

Before writing:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get storageclasses
kubectl --context=kind-lab-k8s get storageclasses -o yaml
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get resourcequotas,limitranges
```

Confirm **one** approved default class. Verify:

1. Provisioner and CSI driver are supported by the platform team.
2. `volumeBindingMode`: `Immediate` or `WaitForFirstConsumer`.
3. `reclaimPolicy` of newly created PVs and associated cost.
4. The class permits a 1Gi, RWO/Filesystem claim on the lab cluster.
5. Capacity and quotas are sufficient; no policy forbids creating new volumes.
6. Namespace `storage-binding-lab` remains dedicated to this lesson, not shared.

**This lab intentionally omits `storageClassName`** to observe default assignment. If your platform requires explicit classes on all PVCs, do not bypass that safety rule; substitute a reasoning exercise or a separately approved lab.

### 14.2. Create a PVC omitting StorageClass

Save `pvc-default-class.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: default-class-claim
  namespace: storage-binding-lab
  labels:
    lesson: binding-005
spec:
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
```

No `storageClassName` appears in the manifest. The cluster may populate the default class in the stored object.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f pvc-default-class.yaml
kubectl --context=kind-lab-k8s apply \
  -f pvc-default-class.yaml
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc default-class-claim -o yaml
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pvc default-class-claim
```

Note: server dry-run checks API/admission; it **does not prove** the provisioner created a volume. After real apply, observe `spec.storageClassName` populated with the default class name. If it remains absent, check admission/defaulting controllers and cluster setup before concluding.

### 14.3. Interpret results by binding mode

| Observation | If class is `Immediate` | If class is `WaitForFirstConsumer` |
| --- | --- | --- |
| PVC Pending right after creation | Likely provisioning/binding | Normal when no consumer Pod exists yet |
| Event `WaitForFirstConsumer` | Untypical for Immediate | Expected for WFFC |
| PVC Bound before Pod | Possible | Not required before consumer exists |
| `ProvisioningFailed` | Check CSI/quota/permissions | Check CSI/quota/topology and scheduler |
| Create consumer Pod | Checks attach/mount and node | Triggers scheduler node/topology selection and provisioning/binding |

Do not switch the default StorageClass's mode just to fix a Pending claim; inspect the consumer Pod and Events first.

### 14.4. Create a small consumer Pod to trigger WFFC

Save `pod-default-consumer.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: default-consumer
  namespace: storage-binding-lab
  labels:
    lesson: binding-005
spec:
  restartPolicy: Always
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "PVC consumer started"
          echo "lab-marker-005" > /data/marker.txt
          sleep 3600
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: default-class-claim
```

Do not set `spec.nodeName`: let the scheduler participate in WFFC. If the cluster has taints, affinities, or policies, adjust **the lab Pod** per approved policy rather than editing labels/taints on shared nodes.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f pod-default-consumer.yaml
kubectl --context=kind-lab-k8s apply \
  -f pod-default-consumer.yaml

kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc default-class-claim -o wide
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pod default-consumer -o wide
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pvc default-class-claim
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pod default-consumer
```

If CSI/backend/topology fit, the PVC should become Bound and the Pod should run. If still Pending, check `FailedScheduling`/provisioner Events; **never** switch classes or delete someone else's PV.

### 14.5. Verify mount and marker (once Pod is Ready)

```bash
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  wait --for=condition=Ready pod/default-consumer --timeout=180s

kubectl --context=kind-lab-k8s -n storage-binding-lab \
  exec pod/default-consumer -- cat /data/marker.txt

kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc default-class-claim \
  -o jsonpath='{.spec.storageClassName}{"\n"}{.status.phase}{"\n"}{.spec.volumeName}{"\n"}'
```

Expect `lab-marker-005` once the volume mounts and the startup command writes the file. This proves the test Pod can write/read on the current mount; it **does not prove** the volume has backups, survives zone loss, or is encrypted per business requirements.

There is no need to delete/recreate the Pod just to confirm binding; if you choose to test persistence across Pod recreation, only do so on a lab PVC whose owner/cost/cleanup are clear and whose data is strictly test-only.

### 14.6. Cleanup must account for reclaim policy

Before cleaning up the dynamic claim:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pod default-consumer
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc default-class-claim -o wide
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pvc default-class-claim
```

If the PVC is Bound, read `spec.volumeName` to find the PV and check `persistentVolumeReclaimPolicy` within your permissions. **If you cannot verify reclaim/cost/owner, stop at the read step and notify the platform team.**

Once authorized to delete **only the lab PVC** and backend:

```bash
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  delete pod default-consumer
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  delete pvc default-class-claim
```

With `Delete`, the backend volume may be **unrecoverably deleted**; with `Retain`, the PV/backend may remain and require owner cleanup to stop billing. Never delete the PV directly or strip finalizers to force cleanup without understanding the CSI backend and having authorization.

## 15. Pending scenarios and diagnostic guide

### 15.1. Symptom-based diagnostic table

| Symptom | Sources to inspect | Resolution path |
| --- | --- | --- |
| PVC omits `storageClassName` and no default exists | `get sc -o yaml`, PVC spec/events | Pick an approved class for new PVCs or prepare a static PV |
| PVC sets `storageClassName: ""` | PVC spec, classless PVs | Needs a matching classless PV; default will not provision |
| PVC names non-existent class | PVC spec, StorageClass list | Fix manifest/source of truth; do not expect fallback |
| Default exists yet PVC stays Pending | PVC selector, mode, Events, quotas | Check non-empty selector, WFFC, driver/quotas |
| `WaitForFirstConsumer` with no Pod yet | StorageClass mode, PVC Events | May be normal; create a valid consumer if authorized |
| Pod specifies `nodeName` with WFFC | Pod spec, PVC Pending | Do not bypass scheduler; use selector/affinity |
| `ProvisioningFailed` | PVC Events, CSI controller/provisioner logs | Quotas, credentials, storage backend, size/topology |
| Prolonged `ExternalProvisioning` | CSI provisioner health, `class.provisioner` | Driver not ready or waiting for processing |
| PV `Available` yet PVC doesn't bind | Size, `accessModes`, `volumeMode`, class, selector, `claimRef` | Fix mismatch at the source; do not hijack in-use volumes |
| PVC Bound yet Pod Pending | PV `nodeAffinity`, Pod affinity, taints, node capacity | Find compatible node or perform approved volume migration |
| PVC Bound, Pod `ContainerCreating` | Pod Events, CSI attach/mount, volume permissions | Separate `FailedMount` vs. `FailedAttachVolume` |
| PVC `Lost` | PVC/PV UIDs, PV deletion/retention | Data incident; do not blindly delete the claim |
| PVC stuck deleting in `Terminating` | Pods still using claim, finalizers | Check PVC protection/consumers; never blindly strip finalizers |
| PV `Released` after PVC delete | PV reclaim policy `Retain` | Storage team handles data, `claimRef`, ownership, cleanup |
| `ResourceQuota` error on creation | API admission errors, namespace quota | Adjust requests/limits and permissions; don't alter quotas casually |
| Multiple default classes | Annotations + `creationTimestamp` | Check platform policy; specify explicit class in manifests |
| After changing default, old PVCs keep old class | Bound PVC / `spec.storageClassName` | Expected; data migration is a separate workflow |
| One PVC shared by multiple Pods hits Multi-Attach | Access mode, CSI/`VolumeAttachment` Events | Review RWO/RWOP/RWX, node placement, and stateful design |

### 15.2. Nine-step runbook

1. Record exact cluster context, namespace, PVC name/UID, and workload owner.
2. Read PVC `spec.storageClassName` — absent, `""`, or explicit class?
3. Inspect StorageClass list, default annotations, provisioner, and binding mode.
4. Read `PVC.status.phase`, `spec.volumeName`, and PVC Events chronologically.
5. If static, inspect PV `capacity`/`accessModes`/`volumeMode`/class/selector/`claimRef`.
6. If dynamic, check CSI driver/provisioner, quotas, `allowedTopologies`, and storage backend within permissions.
7. If WFFC, locate the consumer Pod and scheduling conditions; avoid `nodeName`.
8. If PVC is Bound while Pod fails, investigate attach/mount, PV node affinity, and Node/Pod placement.
9. Fix source of truth with rollback, observe Bound/Pod Ready, and **never** delete PVs/PVCs without verifying data.

### 15.3. Read-only commands using example names

```bash
kubectl config current-context
kubectl get sc -o yaml
kubectl -n storage-binding-lab get pvc -o wide
kubectl -n storage-binding-lab describe pvc default-class-claim
kubectl -n storage-binding-lab describe pod default-consumer
kubectl -n storage-binding-lab get events \
  --sort-by=.metadata.creationTimestamp
```

If you have not run Lab C, `default-class-claim`/`default-consumer` will return `NotFound`; substitute existing objects you are authorized to inspect. Never create a new volume in production just to re-run diagnostic commands.

## 16. Operational process for choosing a StorageClass safely

### 16.1. Start from the data contract

Before letting a PVC use the default or an explicit class, determine:

- Is the workload stateless, using disposable cache, or holding data that must be retained?
- Initial capacity, growth/resize, IOPS/throughput, and traffic patterns?
- Number of Pods/nodes mounting it, access mode, and volume mode?
- RPO/RTO, snapshots/backups, replication/multi-zone requirements?
- Topology of compute pools and CSI StorageClasses?
- Reclaim policy, deletion behavior via Helm/GitOps/StatefulSet, and data retention?
- Encryption, compliance, owner, and projected cost?
- Namespace/cloud quotas and node attach limits?
- Is WFFC needed to align with scheduling, or can volumes be provisioned immediately?
- Who is authorized to change the default StorageClass and when?

### 16.2. When to use default vs. explicit class

| Context | Recommendation |
| --- | --- |
| Temporary lab accepting cluster's standard backend | May omit class **after verifying default/reclaim/cost** |
| Production database with IOPS/encryption needs | Specify StorageClass explicitly via environment config |
| Classless static PV prepared by storage admin | Use `storageClassName: ""` and matching/pre-binding as appropriate |
| Zonal StorageClass with complex Pod affinity | Prioritize WFFC and CSI topology review |
| No default or multiple unapproved defaults | Do not rely on implicit class; coordinate with platform |
| Migrating data from class A to B | Use snapshot/replication/copy workflow, not just changing default |
| App needs RWX across multiple nodes | Verify backend/CSI truly supports RWX and concurrency |
| Want zero disk provisioning in an exercise | Use a classless lab PVC with non-matching selector and clean up |

### 16.3. GitOps and Helm

In templates, avoid accidentally turning "omit class" into "explicit empty" or vice versa:

```yaml
# A: Field omitted -> receives default if cluster has a default class
spec:
  accessModes: ["ReadWriteOnce"]

# B: Explicit empty field -> opts out of default
spec:
  storageClassName: ""
  accessModes: ["ReadWriteOnce"]

# C: Explicit class -> consistent selection across clusters if class exists
spec:
  storageClassName: approved-encrypted-ssd
  accessModes: ["ReadWriteOnce"]
```

These are three `spec` snippets for comparison, **not complete PVC manifests**. Template engines may render null/empty/omitted differently; always inspect the **rendered manifest** and the object post-admission.

Changing the class on a Bound PVC is generally not an in-place backend conversion; never plan a migration via `kubectl patch pvc ... storageClassName=...`. Design a separate data plan, new volume, and safe workload cutover.

### 16.4. Before changing the cluster-wide default

The platform team should:

1. Inventory all StorageClasses, default annotations, and PVCs omitting a class.
2. Check retroactive default behavior and Pending PVCs that might receive a class after the change.
3. Verify quotas, cost, encryption, topology, and reclaim policy of the new class.
4. Audit workloads that generate PVCs: StatefulSet `volumeClaimTemplates`, Helm, operators.
5. Test in staging and measure provisioning/attach latency.
6. Notify owners and prepare rollback/monitoring.
7. Apply the approved change and verify new PVCs provision on the intended class.
8. Never automatically alter classes or data of already-Bound PVCs.

## 17. Lab namespace cleanup and checking consequences

After Lab B, PVC `intentionally-unbound` must already be deleted. After Lab C, verify the Pod is deleted and PVC `default-class-claim` has been handled per its reclaim policy within your granted permissions.

Re-check:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pods,pvc
kubectl --context=kind-lab-k8s get namespace storage-binding-lab
```

**Delete the namespace only if** it was created specifically for this lesson, holds no one else's resources/data, and you have verified the PV/backend state from Lab C:

```bash
kubectl --context=kind-lab-k8s delete namespace storage-binding-lab
```

Deleting a namespace deletes **all namespaced resources** inside it, including uncleaned PVCs, which can trigger volume reclamation/deletion. If the namespace is shared, never delete the namespace; clean up only the lesson resources whose ownership you verified.

**Never delete StorageClasses, PVs, CSIDrivers, VolumeAttachments, or strip finalizers** just because a namespace stays Pending/Terminating; persistent data issues must be handled by the platform team per runbook.

## 18. Scenario exercises

### Exercise 1 — Absent vs. explicit empty

In the same cluster with default StorageClass `standard`, PVC A omits `storageClassName` while PVC B sets `storageClassName: ""`. Predict which class each claim receives, how the binder/provisioner handles each, and what could leave B Pending.

### Exercise 2 — Two default StorageClasses

A cluster has `standard-a` and `standard-b` both marked default; `standard-b` was created later. Which class does a new PVC omitting `storageClassName` receive under current Kubernetes behavior? Why shouldn't production rely on having multiple defaults?

### Exercise 3 — Default created after PVCs

At 09:00, the cluster has no default StorageClass. PVC X omits class and stays Pending; PVC Y sets `storageClassName: ""`. At 10:00, the platform team marks a class as default. Which PVC can be retroactively assigned? What else still depends on the driver and binding mode?

### Exercise 4 — PVC Bound, Pod won't schedule

A PV binds to a PVC, yet `PV.spec.nodeAffinity` allows only `zone-a`. The Pod has required node affinity for `zone-b`. Why doesn't `PVC.status.phase=Bound` guarantee the Pod runs? Propose a solution without losing data.

### Exercise 5 — Immediate and WFFC

For zonal storage, diagram the difference between provisioning a volume with `Immediate` vs. `WaitForFirstConsumer`. If a WFFC PVC stays Pending with no consumer Pod yet, is provisioning broken?

### Exercise 6 — Pre-binding and mismatch

An admin pre-binds a PVC requesting 10Gi to a PV of only 5Gi, or of another class. Does the control plane bypass all matching rules because of `spec.volumeName`? List which checks still apply and the risk of `nodeAffinity` mismatch.

### Exercise 7 — PVC with a selector

A PVC has `selector.matchLabels: {team: payments}`, yet no matching PV exists. The cluster has a healthy default CSI class. Why can the PVC stay Pending instead of dynamically provisioning?

### Exercise 8 — Access mode and multi-attach

Two replicas on two nodes mount one RWO PVC. One replica reports multi-attach. Does RWO mean one Pod or one node is allowed read-write access semantically? Compare RWOP/RWX where supported by storage drivers and propose a proper data design.

### Exercise 9 — Deleting PVCs containing data

A StatefulSet was deleted; its old PVCs remain Bound to PVs. You want to clean up quickly to cut costs. List everything you must check before deleting a PVC and explain `Delete`/`Retain`/finalizers regarding backend volumes.

### Exercise 10 — Migrating to another class

Operations wants to move a PostgreSQL PVC from `standard-hdd` to `premium-ssd`. They suggest changing the default annotation and patching `spec.storageClassName`. Why won't that migrate the volume? Outline the high-level snapshot/replication/migration/rollback steps.

### Exercise 11 — Diagnosing Pending

Given three cases:

- PVC has no class, no default exists, `Pending`.
- WFFC PVC has Event `WaitForFirstConsumer`, no Pod exists.
- Immediate PVC has Event `ProvisioningFailed` mentioning quota.

For each case, state the inspection commands/sources, root cause, and what to do (and not do) next.

### Exercise 12 — Designing a lab without creating cloud disks

You want to demonstrate that explicit empty avoids the default class. Write a PVC manifest with `storageClassName: ""` and a non-matching selector, preflight commands checking PV labels, expected phase, Events, and cleanup without touching cluster-scoped PVs.

### Exercise 13 — Criteria for confirming dynamic provisioning

A dynamic PVC reports `Bound`. What additional evidence is needed before declaring the application is successfully using persistent storage? Consider Pod `nodeName`, CSI attach/mount, marker file, readiness, PV reclaim policy, and backups.

### Exercise 14 — ADR on default StorageClass

Write a brief Architecture Decision Record covering: storage requirements, default/explicit/classless policy, binding mode, topology, CSI, access modes, reclaim, encryption, cost, quotas, recovery plan, monitoring, rollback, and retroactive impact when changing defaults.

## 19. Key takeaways and references

- **PVC is a request**, PV is a specific volume, and StorageClass describes how provisioning happens. Binding is PVC ↔ PV, **not** proof the Pod mounted or the app is Ready.
- **Static provisioning** pairs claims with pre-existing PVs; **dynamic provisioning** uses a StorageClass/provisioner to create PVs/backends on demand when conditions permit.
- **Omitting `storageClassName` differs from `storageClassName: ""`**. Omitting can inherit the default; explicit empty opts out of the default and seeks matching classless PVs.
- **Explicitly specifying a class** gives control over backend selection; a wrong/non-existent class does not silently fall back to another default.
- **Default class uses annotation `storageclass.kubernetes.io/is-default-class: "true"`**, not the class name.
- **Multiple defaults can exist**; the defaulting mechanism picks the most recently created default class, though platforms should resolve multiple defaults to avoid unpredictability.
- **Retroactive default assignment** can affect PVCs omitting class when a default appears later; it does not affect explicit `""` and never migrates already-Bound volumes.
- **Immediate** provisions/binds before knowing Pod placement; **WFFC** coordinates with the scheduler, helpful for zonal/local storage. A Pending PVC without a consumer under WFFC can be normal.
- **Never set `spec.nodeName`** on a WFFC Pod to force scheduling; use `nodeSelector`/`nodeAffinity` so the scheduler picks topology.
- **PV Bound does not guarantee attach/mount**, nor RPO/RTO/backups. Inspect Pod Events, CSI, and readiness.
- **ReclaimPolicy is critical:** deleting a PVC can delete the backend with `Delete`; `Retain` keeps data for manual handling.
- **Safe operations:** verify StorageClass/default/quotas/reclaim before provisioning, separate zero-disk labs from approved dynamic labs, monitor Events, and clean up only your own namespace.

### References

- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Dynamic Volume Provisioning](https://kubernetes.io/docs/concepts/storage/dynamic-provisioning/)
- [Kubernetes — Persistent Volumes: Binding](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#binding)
- [Kubernetes — Persistent Volumes: Pre-binding](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#reserving-a-persistentvolume)
- [Kubernetes — Retroactive Default StorageClass Assignment](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#retroactive-default-storageclass-assignment)
- [Kubernetes — StorageClass Volume Binding Mode](https://kubernetes.io/docs/concepts/storage/storage-classes/#volume-binding-mode)
- [Kubernetes — CSI Volumes](https://kubernetes.io/docs/concepts/storage/volumes/#csi)
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kubernetes — Configure a Pod to Use a PersistentVolume](https://kubernetes.io/docs/tasks/configure-pod-container/configure-persistent-volume-storage/)
