# ReclaimPolicy and Consequences of Deleting a PVC or PV

An operations team wants to clean up a test namespace. They delete PersistentVolumeClaim (PVC) `db-data` thinking "deleting a claim only disconnects the Pod." Minutes later, the associated PersistentVolume (PV) vanishes as well, and the cloud-provisioned disk is gone. On another cluster, an administrator deletes a PVC, yet the PV transitions to `Released` and the backend volume remains, continuing to incur charges. Both outcomes can match Kubernetes configuration: the key difference lies in **`persistentVolumeReclaimPolicy`** and how the provisioner/CSI driver handles resource lifecycles.

Key point to keep in mind from the start:

> **`Retain` and `Delete` are PV reclaim policies applied when a claim is released; they are not a "backup" button, nor an absolute promise about data fate across every way a PV, StorageClass, or cloud resource can be deleted.**

This lesson belongs to the **Persistent Storage** chapter in the Kubernetes module covering Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. The goal is to delete the right objects, predict controller/provisioner impacts, verify actual state, and protect data in deployment, update, monitoring, and troubleshooting workflows per desired-state principles.

After this lesson, you will be able to:

- Distinguish **PVC**, **PV**, **StorageClass**, **storage backend**, **CSI driver/provisioner**, and binding relationships.
- Explain `Retain`, `Delete`, and the legacy status of `Recycle`; know where each configuration field resides.
- Trace the flows **delete PVC → PV Released or Delete processing → backend data** and **delete PV directly**.
- Inspect `claimRef`, `phase`, `finalizers`, `deletionTimestamp`, and Events to assess whether resources are being retained or deleted.
- Understand why a **PVC actively used by a Pod** or a **Bound PV** can stay stuck in `Terminating` due to protection mechanisms.
- Distinguish PV `persistentVolumeReclaimPolicy` from **StatefulSet PVC retention policies** and generic ephemeral volume lifecycles.
- Perform read-only inspections and (on an authorized lab cluster) demonstrate `Retain` placing a PV in `Released` after PVC deletion without **deleting test data under the reclaim policy**.
- Design backup, change control, and troubleshooting checklists to prevent accidentally deleting real disks or leaving costly orphaned volumes.

## 1. Core problem: three resources, three distinct lifecycles

In Kubernetes, **Pods do not directly own storage**. A typical persistent storage model includes:

~~~mermaid
flowchart TD
    APP["Pod/StatefulSet<br/>uses volumeMount"] --> PVC["Namespaced PVC<br/>requests capacity/access mode"]
    PVC -->|"Binding"| PV["Cluster-scoped PV<br/>describes specific volume"]
    SC["StorageClass<br/>provisioner, parameters,<br/>default reclaimPolicy for new PVs"] -.->|"Dynamic provisioning"| PV
    PV --> CSI["CSI driver / provisioner<br/>or other storage mechanism"]
    CSI --> DISK["Backend asset<br/>cloud disk, SAN, NAS, etc."]
~~~

| Component | Namespaced? | Function | Is it physical data? |
| --- | --- | --- | --- |
| **Pod** | Yes | Runs processes; mounts PVC at a usage path | No |
| **PersistentVolumeClaim (PVC)** | Yes | Requests storage size, access mode, StorageClass, and binding constraints | No |
| **PersistentVolume (PV)** | **No**, cluster-scoped | Represents a volume with capacity, access mode, `claimRef`, source, and reclaim policy | Not the raw data bytes |
| **StorageClass** | **No**, cluster-scoped | Configures provisioning, binding mode, and reclaim policy for dynamically provisioned PVs | No |
| **CSI provisioner/driver** | Infrastructure component | Provisions, attaches/mounts, detaches, and deletes backends per capabilities/permissions | Not directly the data |
| **Storage backend** | Outside Kubernetes API or infra-managed | Holds actual bytes, snapshots, encryption, and billing | **Yes** |

**Deleting a Kubernetes object and deleting backend data are not always the same action.** A PV object can be `Released` while the backend volume persists. Conversely, when the controller/driver executes `Delete`, the Kubernetes object disappearing may accompany a request to delete the backend volume.

### 1.1. PVC and PV connect via binding

A PVC might look like:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: staging
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: approved-storage
~~~

Once bound:

~~~text
PVC staging/app-data
  status.phase: Bound
  spec.volumeName: pvc-1234-abcd
             |
             v
PV pvc-1234-abcd
  status.phase: Bound
  spec.claimRef:
    namespace: staging
    name: app-data
    uid: <PVC UID>
  spec.persistentVolumeReclaimPolicy: Delete or Retain
             |
             v
Backend volume ID / volumeHandle / device path
~~~

This is illustrative data. **`spec.claimRef.uid` distinguishes the current PVC from a newly created PVC with the same name.** Never treat matching PVC/PV names alone as proof the right data is attached.

### 1.2. Access modes do not decide reclaim behavior

`ReadWriteOnce`, `ReadWriteMany`, `ReadOnlyMany`, and `ReadWriteOncePod` express volume usage/mounting requests per plugin and support scope. They do **not** determine whether data is kept or deleted when the claim disappears.

For example, two `ReadWriteOnce` PVs can have:

~~~text
PV-A: ReadWriteOnce + Retain → keeps asset after claim is released
PV-B: ReadWriteOnce + Delete → requests asset deletion after claim is released
~~~

Never assume "`ReadWriteOnce` means data is safe because only one node can write." Access modes do not automatically provide replication, backups, snapshots, fencing, or transaction correctness.

## 2. Where does ReclaimPolicy live?

The authoritative field on an **existing PV** is:

~~~yaml
spec:
  persistentVolumeReclaimPolicy: Retain
~~~

or:

~~~yaml
spec:
  persistentVolumeReclaimPolicy: Delete
~~~

It is the **`PersistentVolume.spec.persistentVolumeReclaimPolicy`** field, not a direct field inside `PersistentVolumeClaim.spec`.

### 2.1. StorageClass sets the value for dynamically provisioned PVs

Illustrative StorageClass:

~~~yaml
# ILLUSTRATION ONLY, DO NOT apply on a shared cluster
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: team-storage-retain
provisioner: csi.example.invalid
reclaimPolicy: Retain
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
~~~

`csi.example.invalid` is a **dummy driver** that cannot actually run. For PVCs to provision dynamically, the cluster needs a StorageClass with a real provisioner, compatible CSI driver, quota/capacity, and proper permissions.

On a StorageClass:

- `reclaimPolicy` supplies the value used for **new PVs provisioned via that class**.
- `volumeBindingMode` governs binding/provisioning timing (`Immediate` or `WaitForFirstConsumer`); it is not reclaim.
- `allowVolumeExpansion` governs volume expansion eligibility, not data deletion.
- `parameters`, topology, and the driver govern backend attributes.

### 2.2. Do not confuse the StorageClass with an existing PV

| Situation | Which ReclaimPolicy applies? |
| --- | --- |
| PVC uses StorageClass to provision a **new PV** | `StorageClass.reclaimPolicy` establishes the policy on the provisioned PV |
| PV already created and Bound | **Current `PV.spec.persistentVolumeReclaimPolicy`** |
| Choosing a different StorageClass for a **new PVC** | Affects only new provisioning via that class |
| Deleting the StorageClass after PVs exist | **Does not delete data on existing PVs** and does not alter their policies |
| Editing `reclaimPolicy` on a StorageClass | Does not retroactively update existing PVs; class edits face API constraints and governance rules |
| Editing `persistentVolumeReclaimPolicy` on a **specific PV** | Directly modifies that PV's reclaim choice; verify permissions and timing |

**Never treat `kubectl get storageclass` as final proof of a specific PV's policy.** Inspect the actual PV before deleting a PVC.

### 2.3. Default and legacy values

| Value | Meaning | Notes |
| --- | --- | --- |
| **`Retain`** | Keeps PV/backend asset after claim release; requires manual reclamation | Ideal when preventing auto-deletion, yet requires cleanup/cost governance |
| **`Delete`** | Controller/provisioner/driver attempts to delete PV and backend asset when claim is released | Common for dynamic provisioning; carries **data loss risk** |
| `Recycle` | Older mechanism scrubbing volumes for reuse | **Legacy/deprecated; do not use** on modern Kubernetes clusters |

When `reclaimPolicy` is omitted from a StorageClass, the standard default for dynamic provisioning is **`Delete`**. For manually created PVs omitting `persistentVolumeReclaimPolicy`, the API default is typically **`Retain`**. However, never rely on memorized defaults before deleting data: **read the actual value stored by the API server**.

## 3. Retain: releasing the claim without deleting backend data

A PV with:

~~~yaml
spec:
  persistentVolumeReclaimPolicy: Retain
~~~

When a Bound PVC is deleted **and passes active-use protection checks**, Kubernetes normally transitions the PV from `Bound` to `Released`. **The backend volume is not automatically deleted under `Retain`**, because data may still be needed for recovery or handoff.

~~~mermaid
flowchart TD
    A["PVC Bound to Retain PV"] --> B["Operator requests PVC deletion"]
    B --> C{"PVC still used by a Pod?"}
    C -->|Yes| WAIT["PVC may stay Terminating<br/>waiting for Pod to stop using it"]
    C -->|No or now safe| D["PVC object is deleted"]
    WAIT --> D
    D --> E["PV transitions to Released"]
    E --> F["PV and backend asset are preserved"]
    F --> G["Manual workflow needed:<br/>inspect, back up, reclaim, or reuse"]
~~~

### 3.1. `Released` does not make the volume automatically Available for new claims

Once the old PVC is deleted, a `Retain` PV typically retains `spec.claimRef` pointing to the **old PVC**. This reservation prevents an unrelated claim from accidentally claiming leftover data.

~~~yaml
# Illustrative PV state after claim release; DO NOT apply
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-orders-archive
spec:
  persistentVolumeReclaimPolicy: Retain
  claimRef:
    namespace: staging
    name: orders-data
    uid: old-claim-uid
status:
  phase: Released
~~~

Abbreviated for illustration, not a valid manifest to create a new PV. **Creating a new PVC with the same name `orders-data` does not restore the binding**, because the new PVC receives a new UID while the old PV still holds the prior `claimRef`.

### 3.2. Retain does not mean data is backed up

Keeping the backend asset after PVC deletion **is not the same as**:

- Maintaining versioned backups independent of the source volume.
- Having transaction/database-consistent snapshots.
- Guaranteeing data survives node, zone, or cloud account loss.
- Ensuring encryption keys/credentials remain available to read the data.
- Proving data wasn't deleted directly by an administrator in the cloud console.

A retained volume can still corrupt, expire, be overwritten, or lose its encryption key. **`Retain` prevents automated deletion during one specific reclaim step; it is not a disaster recovery strategy.**

### 3.3. What decisions does manual reclamation require?

Before reusing a `Released` PV:

1. Confirm the PV genuinely belongs to your team; verify backend volume ID, prior PVC, and data classification.
2. Confirm old writers stopped and the volume cleanly detached/unmounted; avoid dual writers.
3. Take verified snapshots/backups if data might still be needed.
4. Decide whether to **reuse existing data**, **back up then wipe**, or **destroy the asset**.
5. If reusing, prepare new PVC/PV binding per the storage team's runbook; check access modes, topology, FS type, driver, permissions, and UIDs.
6. If destroying, delete the backend per official retention/secure-deletion policies and update asset inventory/cost tracking.

**Never clear `spec.claimRef` from someone else's Bound or Released PV just to make a Pending PVC bind quickly.** Doing so can attach a new Pod to sensitive data or a volume still written to by an old app.

### 3.4. Operational consequences of Retain

| Benefit | Accompanying cost/risk |
| --- | --- |
| Prevents auto-deletion if a PVC is deleted by mistake | Orphaned volumes can continue **incurring charges** |
| Provides an opportunity to inspect and recover data | Manual rebinding; easy to mismatch `claimRef`/`volumeHandle` |
| Supports controlled data preservation before migration | Must stop writers, manage fencing, and honor topology |
| Enables controlled destruction workflows | Requires owner, retention SLAs, and secure deletion |
| Helps incident forensics | Retained data may hold secrets/PII requiring access controls |

**`Retain` reduces automated deletion risk while increasing operator responsibility.**

## 4. Delete: reclaiming resources can delete real data

A PV with:

~~~yaml
spec:
  persistentVolumeReclaimPolicy: Delete
~~~

When the PVC is deleted and the binding is released, the controller/provisioner normally **reclaims the PV by deleting the underlying storage resource**, within the configured driver/provisioner's capabilities. For many cloud disk CSI drivers, this invokes `DeleteVolume`, deleting the disk holding actual data bytes.

~~~mermaid
flowchart TD
    A["PVC Bound to Delete PV"] --> B["Request PVC deletion"]
    B --> C["PVC protection waits for Pods to stop<br/>if still in active use"]
    C --> D["PVC deleted / binding released"]
    D --> E["PV reclaim controller / external-provisioner"]
    E --> F["Request backend asset deletion<br/>via driver"]
    F --> G{"Driver deletion succeeded?"}
    G -->|Yes| H["PV object cleaned up<br/>backend volume gone"]
    G -->|No| I["PV/operation may stay pending/fail<br/>read Events/logs, do not force"]
~~~

This represents the **typical target flow**, not a guarantee of identical event sequencing across all Kubernetes/CSI versions. Controllers retry and finalizers can hold API objects until cleanup finishes.

### 4.1. Does Delete always erase every byte and every copy?

**Never assume so from the policy alone.** Distinguish:

- **Primary backend volume:** likely deleted if the provisioner/driver executes `Delete` cleanly.
- **Storage snapshots:** may persist independently per snapshot/controller/cloud policies.
- **Application backups:** may exist in separate systems.
- **Replicas/archives:** depend on backend and separate retention rules.
- **Physical secure erase:** not semantics guaranteed solely by `persistentVolumeReclaimPolicy: Delete`.

For security/compliance, "did the backend delete the asset?" and "was data securely erased across all copies?" are **two separate verifications**.

### 4.2. Delete does not mean instantaneous deletion

Even when everything works properly, deletion can be delayed by:

- A Pod still mounting the PVC with open files.
- A `VolumeAttachment` not yet detached.
- The CSI controller not having invoked or finished `DeleteVolume`.
- Cloud API rate limits, quotas, disk states, or network errors.
- Backend snapshot or retention policies.
- Finalizers and asynchronous reconciliation loops.

Deletion timing **has no fixed SLA from `ReclaimPolicy` itself**. Never run tight retry deletion loops or strip finalizers to "speed it up" without understanding the consequences.

### 4.3. Never use Delete for data lacking a recovery path

For databases, WALs, transaction stores, user documents, and regulated data, identify a **verified backup/restore source** before using classes/PVs with `Delete`. This is particularly dangerous when namespaces are cleaned up by automation or GitOps pruning that includes PVCs in its deletion scope.

## 5. Recycle: historical value, not for new deployments

`Recycle` previously described scrubbing a volume via a cleanup step and returning the PV to available status. **This mechanism is deprecated/no longer recommended** in modern Kubernetes and has very limited support across volume types and versions.

Do not create new StorageClasses or PVs with `Recycle` to "compromise between Retain and Delete." Instead:

- Choose `Retain` and implement controlled reclaim/reuse runbooks.
- Choose `Delete` if the backend and data lifecycle allow automated deletion.
- For wipe-and-reuse requirements, use organization-approved storage/provisioner tools enforcing secure deletion and access controls.

**Never expect `Recycle` to securely wipe sensitive data.**

## 6. PV and PVC lifecycles: reading phases accurately

### 6.1. PV phases

| PV `status.phase` | Typical meaning | Can you infer data is lost? |
| --- | --- | --- |
| `Available` | Unbound PV, ready for a matching claim | **No** |
| `Bound` | PV is bound to a PVC | **No** |
| `Released` | Previous claim was deleted, PV has not completed reclamation/reuse | **No**; with Retain, data usually remains |
| `Failed` | Reclaim, provisioning, or volume operation errored | **No**; requires backend evidence |

`PVC.status.phase` is normally `Pending`, `Bound`, or `Lost` depending on state. **`PVC Terminating` in `kubectl`'s STATUS column reflects `deletionTimestamp`/finalizers**, not a phase guaranteeing data has been deleted.

### 6.2. How phases can transition

~~~mermaid
flowchart LR
    AV["PV Available"] -->|"PVC binding"| BO["PV Bound"]
    BO -->|"PVC deleted"| RE["PV Released"]
    RE -->|"Retain"| MAN["Keep PV + backend;<br/>manual reclaim"]
    RE -->|"Delete"| DEL["Provisioner deletes backend<br/>and PV per mechanism"]
    RE -.->|"Reclaim error"| FAIL["PV Failed / Events"]
    MAN -->|"Safely handled by operator"| NEW["Available / new PV<br/>per storage workflow"]
~~~

Diagram summarizes main flows; **not every PV visibly transitions through every single phase in order**. States update asynchronously; a `Delete` PV may clean up too fast for you to observe `Released`.

### 6.3. claimRef and data ownership

When a PV is Bound, `spec.claimRef` typically holds:

~~~yaml
claimRef:
  apiVersion: v1
  kind: PersistentVolumeClaim
  namespace: team-a
  name: app-data
  uid: "old-uid-example"
~~~

Do not read only `name`. If a new PVC has the same name yet a new UID, it is **not** the old claim. In a `Retain` scenario, `claimRef` still pointing to the old UID indicates the volume has not been released back for the binder to pick a new claim.

**Never treat editing `claimRef` as a routine fix for Pending PVCs.** First verify what data sits on the volume and whether the old writer was stopped/fenced.

## 7. Deleting a PVC vs. deleting a PV directly

This is the core point of the lesson title. There are two different objects:

~~~text
kubectl delete pvc <claim> -n <namespace>
kubectl delete pv  <volume>
~~~

The two commands target **different API objects**, traverse different protection/finalizer/controller paths, and are not interchangeable.

### 7.1. Deleting a PVC: requesting claim release

For a PVC Bound to a PV:

1. The API server accepts PVC deletion if the principal is authorized.
2. A PVC actively used by a Pod can stay `Terminating` via `kubernetes.io/pvc-protection`.
3. Once safe to delete the claim, the PVC object disappears from the API.
4. The PV loses its binding to the existing claim and is processed per **`PV.spec.persistentVolumeReclaimPolicy`**.
5. With `Retain`, PV/asset usually remains `Released`; with `Delete`, the controller/driver attempts backend reclamation.

**Never say "deleting a PVC only deletes metadata."** With `Delete`, deleting the claim triggers deletion of the real volume.

### 7.2. Deleting a PV: requesting deletion of the volume representation object

Running `kubectl delete pv PV_NAME` requests deletion of the **cluster-scoped PV**, not merely detaching a Pod mount. Outcomes depend on:

- Is the PV currently `Bound` or `Released`/`Available`?
- Does the PV still have a `claimRef` to a live PVC?
- What is `persistentVolumeReclaimPolicy`?
- Was the PV provisioned by CSI/external-provisioner or another driver?
- Which protection/finalizers exist for your Kubernetes/CSI version?
- Is the backend asset still attached/in use, and can `DeleteVolume` succeed?

**Specifically:** `Retain` during PVC reclamation **must not be misread as "deleting any PV object guarantees data stays safe forever."** On a `Retain` PV, deleting the PV object can cause Kubernetes to **lose its tracking record/`claimRef`** while the backend asset remains, creating an **orphaned volume**. On a `Delete` PV with CSI finalizers, deleting the PV can cause the provisioner to execute backend deletion — verify your exact implementation and version.

### 7.3. While a PV is Bound, Kubernetes can delay deletion

A PV carries protection finalizers like `kubernetes.io/pv-protection` while bound to a claim. The API server records `metadata.deletionTimestamp` yet **keeps the PV object** until the binding resolves.

Similarly, an in-use PVC keeps `kubernetes.io/pvc-protection`. This prevents some accidental deletions, yet **is not a backup** and **does not authorize you to bypass finalizers**.

### 7.4. What do CSI finalizers mean?

On compatible Kubernetes/CSI versions, CSI-provisioned PVs may include finalizers such as:

~~~yaml
metadata:
  finalizers:
    - kubernetes.io/pv-protection
    - external-provisioner.volume.kubernetes.io/finalizer
~~~

Or in other setups/provisioners, `kubernetes.io/pv-controller`. The exact list **depends on PV source, controller, and version**; not every PV has those exact two entries.

Reclaim-related finalizers ensure backend cleanup runs cleanly before the PV API object vanishes under `Delete`, including certain out-of-order PVC/PV deletion sequences on supported versions. **Never automatically strip finalizers with a patch to clear `Terminating`**, as doing so can:

- Drop tracking state needed by the provisioner to clean up the backend.
- Leave orphaned disks incurring ongoing charges.
- Leave residual data exposed outside control.
- Mask CSI detach/`DeleteVolume` failures requiring attention.

If a finalizer hangs, inspect the reason and the controller owning that finalizer first; only storage operations following a runbook should decide on manual intervention.

### 7.5. Deleting PVC-then-PV vs. PV-then-PVC

| Sequence/action | With `Retain` | With `Delete` | Warning |
| --- | --- | --- | --- |
| Delete **PVC** after Pods stop using it | PV usually `Released`, backend kept | Provisioner tries to delete backend and PV | Read **policy on the actual PV** |
| Request **PVC delete while Pod uses it** | PVC can stay `Terminating` until active use stops | Same protection before Delete reclaim | Never force-strip finalizers |
| Request **PV delete while PVC is Bound** | Protected/delayed; risks losing backend tracking if deleted | Protected/delayed; driver/finalizers handle cleanup when eligible | Not a normal way to "clean up a claim" |
| Delete **Released PV with Retain** | PV API object disappears; backend likely stays as an unmanaged external asset | Does not apply if policy is currently Retain | Record backend handle beforehand |
| Delete **Delete PV** directly | Not applicable if PV is currently Delete | Can trigger backend cleanup depending on CSI/provisioner; newer finalizers coordinate order | Never assume "metadata only" |
| Delete **namespace** containing PVCs | Namespaced PVCs enter deletion lifecycle; PV stays cluster-scoped | Can trigger reclaim deleting real volumes | Major risk during teardown or GitOps pruning |

**There is no universal safe rule like "always delete the PV first to save data" or "deleting a PVC never touches disks."** Decisions must rest on policy, lifecycle, ownership, and backend evidence.

## 8. Changing ReclaimPolicy before deletion: verify the specific PV

A StorageClass may define `reclaimPolicy: Delete` for dynamically provisioned volumes. When an application owner realizes data must be preserved, they may need to change **`spec.persistentVolumeReclaimPolicy` on the provisioned PV** before deleting the PVC.

### 8.1. Read the binding chain before any write operation

~~~bash
kubectl config current-context
kubectl -n YOUR_NAMESPACE get pvc YOUR_PVC -o wide
kubectl -n YOUR_NAMESPACE get pvc YOUR_PVC -o yaml
kubectl -n YOUR_NAMESPACE get pvc YOUR_PVC \
  -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl get pv YOUR_PV -o yaml
kubectl get storageclass YOUR_STORAGE_CLASS -o yaml
~~~

**Replace placeholders with actual names from prior outputs.** Note `PVC.spec.volumeName` can be empty while the PVC is unbound, especially with `volumeBindingMode: WaitForFirstConsumer`. In that case, never guess a PV name; check binding/scheduling first.

When inspecting the PV, verify at least:

- PV `metadata.name` and `metadata.uid`.
- Does `spec.claimRef.namespace/name/uid` point to the exact target claim?
- Is `spec.persistentVolumeReclaimPolicy` set to `Retain` or `Delete`?
- `spec.csi.driver`/`volumeHandle` or relevant volume source, without **printing unnecessary sensitive details**.
- `status.phase`, `metadata.deletionTimestamp`, and `metadata.finalizers`.
- The person/application owning the claim, backend infrastructure, and data.

### 8.2. Any patch operation must follow change review

When **and only when** the specific PV is confirmed under your authority, the data owner approves, and keeping the backend is the goal:

~~~bash
# WRITE ACTION SAMPLE — DO NOT RUN IN PRODUCTION WITHOUT APPROVAL
# Bash-style quoting; YOUR_PV is the verified PV, NOT the PVC name
kubectl patch pv YOUR_PV \
  -p '{"spec":{"persistentVolumeReclaimPolicy":"Retain"}}'
~~~

Or in a controlled admin runbook, apply through the matching GitOps/manifest workflow. **`patch persistentvolumes` is a sensitive cluster-scoped permission**, normally reserved for platform/storage teams.

After patching, **read the PV back from the API server**:

~~~bash
kubectl get pv YOUR_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv YOUR_PV -o yaml
~~~

Only after verifying **that exact PV** now reports `Retain` may you consider deleting the claim per an approved runbook. If PV deletion/reclaim is already underway, **patching the field may not cancel an already-dispatched backend delete**; stop and work with the storage team.

### 8.3. A changed StorageClass does not change old PVs

Example:

~~~text
Day 1:
  StorageClass fast: reclaimPolicy Delete
  PVC data-a → PV pvc-a: Delete

Day 5:
  Organization switches to another StorageClass with reclaimPolicy Retain
  PVC data-a still → PV pvc-a: Delete

Day 6:
  Delete PVC data-a
  PV pvc-a is still processed under its own policy
~~~

StorageClass is a **provisioning template**, not a controller syncing `reclaimPolicy` down to existing PVs. In many cases, StorageClass fields are immutable and require creating a new class instead of editing the old one. Never recommend `kubectl edit storageclass` as a retroactive fix.

### 8.4. Switching Retain back to Delete is not harmless cleanup

A `Released` PV holding old data, if patched to `Delete`, can enter backend deletion via the controller/provisioner. Before changing it:

1. Confirm data is authorized for destruction with no active retention or legal hold.
2. Confirm no writer/reader still needs the data.
3. Confirm required backups/snapshots are independent and restorable.
4. Verify the driver, backend asset ID, and reclaim behavior.
5. Have a change ticket, approver, and cloud asset reconciliation plan.

Never patch unknown `Released` PVs to `Delete` just to shorten the `Released` list.

## 9. StatefulSet PVC retention policy vs. PV ReclaimPolicy

StatefulSets give Pods stable ordinal names like `db-0` and typically use `volumeClaimTemplates` so each Pod gets its own PVC. Distinguish **two separate policies**:

1. **StatefulSet PVC retention policy**: does the controller automatically delete PVCs created from `volumeClaimTemplates` when the StatefulSet is deleted or scaled down?
2. **PV reclaim policy**: once a **PVC is actually deleted**, is the PV/backend kept or deleted per `Retain`/`Delete`?

### 9.1. StatefulSet PVC retention policy controls who deletes the claim

Example:

~~~yaml
# StatefulSet.spec SNIPPET, NOT a complete manifest
persistentVolumeClaimRetentionPolicy:
  whenDeleted: Retain
  whenScaled: Retain
~~~

The `Retain`/`Delete` values here are **not** `PersistentVolume.spec.persistentVolumeReclaimPolicy`:

- `whenDeleted` governs PVC behavior when the **StatefulSet is deleted** on supported mechanisms.
- `whenScaled` governs PVCs of removed replicas during **scale-down** on supported mechanisms.
- Normally PVCs default to being kept if retention policy is omitted, though always check the **actual StatefulSet spec and controller/version**.
- This policy governs PVCs generated from `volumeClaimTemplates`, not arbitrary PVCs mounted by Pods.

If a StatefulSet configures `whenDeleted: Delete`, PVCs managed by that controller can be deleted when the StatefulSet is deleted. **Only then** does PV reclaim policy decide the fate of the underlying storage.

### 9.2. Matrix of the two independent policies

| StatefulSet PVC retention on delete/scale | PV ReclaimPolicy | Typical outcome |
| --- | --- | --- |
| **Retain** | **Delete** | PVCs survive the StatefulSet event; reclaim does **not** trigger just from deleting the StatefulSet. If a PVC is deleted later, its PV may delete the backend |
| **Retain** | **Retain** | PVCs survive; if a claim is deleted later, the PV/backend are kept for manual reclamation |
| **Delete** | **Retain** | Controller can delete PVCs per policy; PVs turn `Released` and backends are kept |
| **Delete** | **Delete** | Controller can delete PVCs, and the provisioner can then delete backend volumes too |

**The biggest data-loss risk is confusing "StatefulSet deletes a Pod" with "StatefulSet controller deletes PVCs too" without checking the PV policy.**

### 9.3. StatefulSet example with volumeClaimTemplates

~~~yaml
# ILLUSTRATIVE MANIFEST, DO NOT apply
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
spec:
  serviceName: ledger-peers
  replicas: 2
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: app
          image: example.invalid/company/ledger:v1
          volumeMounts:
            - name: ledger-data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: ledger-data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: REPLACE_WITH_APPROVED_CLASS
        resources:
          requests:
            storage: 10Gi
~~~

`example.invalid` and the placeholder StorageClass are unusable directly. Even when a StatefulSet sets `whenDeleted: Retain`, an **explicit individual PVC delete command** still triggers PV reclamation. Never treat StatefulSet retention policy as insurance against administrators or automation directly deleting claims.

### 9.4. Deleting a StatefulSet or namespace requires a separate data plan

Before deleting a StatefulSet or namespace:

- List PVCs created per ordinal and their bound PVs.
- Inspect the StatefulSet's `persistentVolumeClaimRetentionPolicy`.
- Inspect **`persistentVolumeReclaimPolicy` on every PV**.
- Check Pod/volume attachments and database shutdown steps.
- Verify backups/restores, replication/quorum, and encryption keys.
- Check deletion propagation/cascading, owner references, GitOps/Helm hooks, and automations.

Never run `kubectl delete namespace` as a "test cleanup" if the namespace contains real-data PVCs.

## 10. Helm, GitOps, operators, and controllers that delete PVCs indirectly

Operators rarely type `kubectl delete pvc` directly. PVCs can disappear because:

- A PVC manifest is removed from a GitOps repository and the tool **prunes** it per policy.
- A Helm upgrade/uninstall or hook/operator cleans up resources per ownership rules.
- A namespace or operator-managed application is deleted.
- StatefulSet PVC deletion is configured for scale-down/deletion.
- A generic ephemeral volume creates a PVC with an `ownerReference` to the Pod, so GC deletes the PVC when the Pod is deleted.
- A cleanup script sweeps "unused" claims without consulting data owners.

### 10.1. Matrix of "who deletes which object?"

| Initial action | Objects that can be deleted | When does PV ReclaimPolicy start to matter? |
| --- | --- | --- |
| Deployment rolling restart | Old Pod → New Pod | Does **not** trigger PVC reclaim while PVC stays intact |
| Deleting a Pod mounting a normal PVC | Pod | PVC usually stays; only matters if another controller/owner deletes the PVC |
| Deleting the PVC directly | PVC | When the claim is deleted/released and the PV is reclaimed |
| Deleting a namespace | Namespaced resources including PVCs | When PVCs in the namespace are deleted per lifecycle |
| StatefulSet scale-down with `whenScaled: Delete` | Pod and associated PVC per mechanism | When the PVC is actually deleted |
| StatefulSet delete with `whenDeleted: Delete` | Associated PVCs per mechanism | When the PVCs are deleted |
| Generic ephemeral Pod deleted | Generated PVC belonging to Pod via `ownerReference` | When the PVC is garbage-collected/deleted |
| Deleting the PV directly | PV object, subject to protection/finalizers | Different workflow from "PVC released"; may delete backend per driver/finalizers |
| Deleting a StorageClass | StorageClass | Does not delete existing PVCs/PVs on its own |

Helm has chart/workload-specific mechanisms for PVCs; **never assume "Helm uninstall always keeps PVCs" or "always deletes PVCs."** Read the actual manifests, hooks, annotations, ownership, and deployment policies.

### 10.2. Is the PVC managed by GitOps?

A PVC may be created by an operator rather than committed directly as a manifest. If you delete a PVC manually while a controller still holds desired state to recreate it, a **new PVC with the same name and a new UID** can appear.

This does not automatically rebind the old `Retain` PV. If the old PV is `Released` with the old `claimRef` UID, the new claim may wait for another PV or trigger fresh dynamic provisioning — leaving **old data stranded** while the app starts on an empty volume.

**Never treat "new PVC Bound and Pod Running" as proof old data was recovered.** Verify `volumeHandle`, filesystem contents/checksums, and application consistency per procedure.

### 10.3. Generic ephemeral volumes delete claims alongside Pods

Illustrative Pod spec snippet:

~~~yaml
# spec.volumes SNIPPET, DO NOT apply
volumes:
  - name: temp-claim
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes: ["ReadWriteOnce"]
          storageClassName: REPLACE_WITH_APPROVED_CLASS
          resources:
            requests:
              storage: 1Gi
~~~

This is a **generic ephemeral volume**, where Kubernetes creates a PVC with an `ownerReference` pointing to the Pod. When the Pod is deleted, the generated PVC is garbage-collected, after which the **PV reclaim policy still determines backend consequences**.

Thus, `ephemeral` in a Pod spec **does not guarantee the backend is wiped cleanly**. With `Retain`, orphaned volumes can remain; with `Delete`, the backend can be deleted. Never use generic ephemeral volumes for data that must outlive the Pod.

## 11. VolumeSnapshot, backups, and ReclaimPolicy are three distinct mechanisms

Snapshots can be managed via CSI snapshot APIs if CRDs, the snapshot controller, and a supporting driver are installed. Example:

~~~text
PVC app-data → PV → backend disk
       |
       | Snapshot operation (when supported)
       v
VolumeSnapshot → VolumeSnapshotContent → backend snapshot
~~~

**PV `ReclaimPolicy`** does not control the lifecycle of a `VolumeSnapshotContent`. Snapshot APIs have separate policies, such as `deletionPolicy` on `VolumeSnapshotClass`/`VolumeSnapshotContent` governing the backend snapshot.

### 11.1. PV reclaim is not Snapshot deletionPolicy

| Policy | Applied to | Governs |
| --- | --- | --- |
| `PV.spec.persistentVolumeReclaimPolicy` | PersistentVolume | How the PV/backend is reclaimed when a claim is released |
| `StorageClass.reclaimPolicy` | StorageClass | Default reclaim value for PVs provisioned from the class |
| `StatefulSet.spec.persistentVolumeClaimRetentionPolicy` | StatefulSet | Whether template PVCs are kept or deleted on StatefulSet scale/delete |
| `VolumeSnapshotClass.deletionPolicy` | VolumeSnapshotClass | How the backend snapshot is handled when snapshot contents are deleted |
| External backup policy | Backup system | Retention, encryption, offsite storage, integrity, and restore of backups |

Do not let identical keywords `Retain`/`Delete` trick you into thinking they are **the same policy**.

### 11.2. Snapshots are not automatically database-consistent

A volume snapshot captures block/device state at a moment in time, yet an actively writing database may require **quiescing**, checkpoints, backup plugins, transactional snapshots, or application-level coordination. Snapshots may also reside in the same account/region and share failure modes with the source disk.

To qualify as a reliable backup, you need:

- Data owner confirmation that the dataset is covered.
- A consistency model fitting the application.
- Retention and independent storage locations where needed.
- Restore permissions and available encryption keys.
- **Actual restore tests** verified against RPO/RTO targets.

**Never delete a `Delete`-policy PVC merely because you see a `VolumeSnapshot` object without verifying the backend snapshot and restore workflow.**

### 11.3. Does deleting a PV automatically delete snapshots?

There is no single answer from PV `ReclaimPolicy` alone. Snapshot lifecycles may be independent or tied to backend/cloud retention policies. Inspect `VolumeSnapshotContent`, `deletionPolicy`, CSI driver docs, and existing backend snapshots. Even after the primary disk is deleted, snapshots can continue **incurring charges** and holding sensitive data.

## 12. Data safety and cost: two sides of the storage lifecycle

### 12.1. Data-loss risk of Delete

A seemingly harmless deletion of a staging namespace can wipe out:

~~~text
namespace staging
  └── PVC data-postgres (Bound)
        └── PV pv-abc (Delete)
              └── cloud disk X
~~~

Without backups or with untested backups, this cleanup can cause **unrecoverable data loss**.

### 12.2. Cost risk of Retain

Conversely:

~~~text
PVC data-postgres is deleted
  → PV pv-abc Released, Retain
  → cloud disk X remains
  → no Pod mounts the disk
  → backend billing continues
~~~

A PV sitting `Released` for months could be **legally required retention data**, an **unofficial backup**, or an **orphaned asset**. Never decide to delete solely based on PV age.

### 12.3. Questions to answer before reclaiming

| Question | Why does it matter? |
| --- | --- |
| Who owns the PVC/PV/data? | Authority to approve deletion or retention |
| Does it hold PII, secrets, keys, or audit logs? | Retention, encryption, and secure deletion rules |
| Is there a verified restorable backup? | Losing the disk can mean permanent data loss |
| Is this production, staging with real data, or fake lab data? | Risk differs; staging is not automatically disposable |
| Which backend asset does PV source/`volumeHandle` target? | Prevent deleting the wrong disk |
| What ReclaimPolicy do the StorageClass/PV have? | Predict reclamation workflow |
| Which Pods/StatefulSets/controllers still use the PVC? | Avoid cutting off live apps or deleting while mounted |
| How does the CSI driver handle Delete/Retain? | Finalizers, detach, and cleanup vary |
| Do independent snapshots exist? | Rollback/restore capability |
| After Retain, who cleans up the asset and when? | Avoid orphaned storage and lingering billing |

### 12.4. Security and operational permissions

PVs are cluster-scoped resources. Principals permitted to edit/delete PVs can affect volumes across many namespaces, not just one app team. PVCs are namespaced, yet deleting a PVC can trigger **backend asset deletion** executed by the provisioner with elevated infrastructure privileges.

Therefore:

- Scope RBAC `delete/patch persistentvolumeclaims` strictly to those who need it.
- Keep `patch/delete persistentvolumes` within storage/platform teams under audit/change control.
- Use admission policies or review gates to protect critical workloads/data.
- Do not confuse Kubernetes RoleBindings with cloud console disk-deletion permissions: they are separate privilege domains.
- Control public/default StorageClasses by workload tier and data classification.
- Maintain PV/`volumeHandle`/owner inventories and alert on long-lived `Released` PVs.

**Deleting a namespaced PVC can still trigger destructive cluster/cloud operations**, so never treat namespace-level permissions as proof that deletion is harmless.

## 13. Choosing Retain or Delete based on recovery needs

No single policy fits every volume. Decisions must reflect **data classification**, **workload lifespan**, **backups**, **cost**, and **cleanup ownership**.

| Workload/scenario | Common choice | Mandatory conditions |
| --- | --- | --- |
| Production database data | Prefer `Retain` with strict governance | Backups/restores, replication, encryption, reclaim runbooks |
| Audit or legally retained data | Usually retention policy + independent backup | Data classification, legal policy, secure disposal |
| Disposable CI/test environment PVCs | Can use `Delete` | No real data; quota/cost and cleanup owner assigned |
| Regenerable cache | Can use `Delete` or ephemeral storage | Cache miss causes no business data loss |
| Cross-cluster data migration | Usually temporary `Retain` per plan | Stop writers, snapshot, safe import/rebind |
| Compute Job PVCs with outputs to keep | Consider external store or controlled `Retain` | Outputs committed/backed up before deletion |
| Generic ephemeral volumes | Fits temporary Pod-scoped data | Backend reclaim policy must match cost/security |
| Forensic incident volume | Switch to `Retain` **before deleting** | Incident/forensics approval and sensitive data handling |

### 13.1. Minimum decision workflow

~~~mermaid
flowchart TD
    A["Planning to delete PVC/PV"] --> B{"Owner + backend asset verified?"}
    B -->|No| STOP["STOP: inventory, ask data owner"]
    B -->|Yes| C{"Is total data loss acceptable?"}
    C -->|No| D["Check Retain, backups, and restore"]
    C -->|Yes| E["Check Delete and cleanup policy"]
    D --> F{"Writers stopped and backup verified?"}
    F -->|No| STOP
    F -->|Yes| G["Execute controlled reclaim runbook"]
    E --> H{"Resource strictly lab/disposable?"}
    H -->|Unclear| STOP
    H -->|Yes| G
    G --> I["Observe PVC/PV/CSI/backend post-action"]
~~~

**Changing the policy does not replace verifying data requirements.** When data must be kept yet no restore path exists, switching to `Retain` before deleting the PVC prevents auto-deletion, though the storage team and proper backups are still required.

### 13.2. Distinguish "releasing a Kubernetes claim" from "destroying the backend"

If the goal is to **stop an application using storage**:

- Scale down/stop writers per runbook.
- Verify detachment/unmounting.
- Keep the PVC if data is still needed or planned for restoration.
- Never delete a PVC just to stop a Pod.

If the goal is to **erase expired data past retention**:

- Obtain data owner approval.
- Confirm the exact PVC/PV/backend ID.
- Choose `Delete` or supported backend deletion.
- Reconcile snapshots, backups, encryption keys, billing, and asset inventories.

Different goals require **different steps**. Never merge scaling down replicas, deleting Pods, deleting PVCs, and deleting PVs into a single blanket cleanup command.

## 14. Practice A — Inspecting reclaim behavior without deleting anything

This section is **read-only against the Kubernetes API**, ideal when getting familiar with storage. It requires no PVC/PV delete rights, creates no StorageClass, and touches no backend storage.

### 14.1. Prerequisites

- Connected to an **authorized** cluster/namespace.
- At least one existing Bound PVC whose metadata the data owner permits you to inspect.
- Read access to PVCs/PVs/StorageClasses as applicable. Some environments restrict PV read access because PVs are cluster-scoped.
- Do not paste unapproved secrets from PV CSI sources or annotations into reports.

~~~bash
kubectl config current-context
kubectl -n YOUR_NAMESPACE get pvc
kubectl -n YOUR_NAMESPACE describe pvc YOUR_PVC
~~~

Record the PVC name, namespace, `STATUS`, `VOLUME`, and `STORAGECLASS` from actual output. If the claim is `Pending` and `VOLUME` is blank, **there is no specific PV yet to inspect for reclaim policy**.

### 14.2. Trace the PVC to its actual PV

~~~bash
kubectl -n YOUR_NAMESPACE get pvc YOUR_PVC \
  -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl get pv YOUR_PV
kubectl describe pv YOUR_PV
~~~

`YOUR_PV` is the real name from `PVC.spec.volumeName`. In `describe pv`, observe `Reclaim Policy` and `Claim`, and **cross-check the PV spec directly** for structured evidence.

~~~bash
kubectl get pv YOUR_PV \
  -o jsonpath='{.status.phase}{"\n"}'
kubectl get pv YOUR_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv YOUR_PV \
  -o jsonpath='{.spec.claimRef.namespace}{"/"}{.spec.claimRef.name}{"\n"}'
kubectl get pv YOUR_PV \
  -o jsonpath='{.spec.claimRef.uid}{"\n"}'
kubectl get pv YOUR_PV \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
~~~

`status.phase=Bound` with `claimRef` matching namespace/name/UID proves current binding; **it does not prove backups are safe**.

### 14.3. Inspect the StorageClass to compare against the PV

~~~bash
kubectl -n YOUR_NAMESPACE get pvc YOUR_PVC \
  -o jsonpath='{.spec.storageClassName}{"\n"}'
kubectl get storageclass YOUR_CLASS -o yaml
~~~

Compare:

| Detail | PVC | PV | StorageClass |
| --- | --- | --- | --- |
| Name/namespace | `metadata.name/namespace` | Cluster-scoped `metadata.name` | Cluster-scoped `metadata.name` |
| Binding link | `spec.volumeName` | `spec.claimRef` | Provisioner config |
| Reclaim | No `PVC.spec.reclaimPolicy` field | **`spec.persistentVolumeReclaimPolicy`** | `reclaimPolicy` template for newly provisioned PVs |
| Storage size | `spec.resources.requests.storage` | `spec.capacity.storage` | Not the size of every PV |
| Driver | `storageClassName` indirectly | `spec.csi.driver` or other source | `provisioner` |

If the PV policy differs from the current StorageClass, **do not assume the cluster is broken**: the PV may have been created manually, the class may have changed historically, or an admin may have patched that PV's policy. The PV itself is the authoritative source for predicting reclaim behavior on a Bound claim.

### 14.4. Evaluate the scenario in a table without deleting data

Fill in the table from your authorized environment:

| Question | Observed value |
| --- | --- |
| Namespace/PVC | … |
| PVC UID | … |
| PV name/UID | … |
| PV phase | … |
| PV ReclaimPolicy | … |
| StorageClass ReclaimPolicy | … |
| Does `claimRef` match the current PVC? | … |
| Are protection/CSI finalizers present? | … |
| Is a Pod currently using the claim? | … |
| **Hypothetically**, if the PVC were deleted, would the backend be kept or possibly deleted? | … |
| What extra evidence is required before actually deleting? | … |

**PASS Practice A:** you can explain the hypothetical impact of deleting the PVC **without running any delete command**. If you lack RBAC to read PVs/StorageClasses, record `BLOCKED: insufficient read permission` and ask the storage team for the minimal metadata.

## 15. Practice B — Retain in an isolated lab namespace

This section is **optional and includes an actual PVC deletion**. Perform it only on a test cluster with **strictly disposable dummy data** and a **StorageClass approved by infrastructure with `reclaimPolicy: Retain`**. The lab can create a **real backend volume incurring storage costs**, so a designated owner must be ready to **clean up the backend afterward**.

**If no approved `Retain` StorageClass is available, skip this section.** Practice A and the scenario matrix are sufficient to learn the semantics; never create a cluster-scoped StorageClass yourself, and never use a default `Delete` StorageClass and delete the PVC just to "see what happens."

### 15.1. Preflight: right cluster, class, and cleanup owner

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclasses
kubectl get namespace pv-reclaim-lab
~~~

Confirm with the storage team:

1. This cluster holds **no production data** impacted by the lab.
2. The chosen StorageClass has **`reclaimPolicy: Retain`** and a valid provisioner.
3. Quota/cost for a small volume (e.g., 1Gi) is approved.
4. Someone explicitly takes responsibility for handling the `Released` PV and backend volume post-lab.
5. There is a way to identify the backend asset ID without exposing secrets.
6. The lab node can provision a `ReadWriteOnce` PVC.

Inspect the exact class:

~~~bash
kubectl get storageclass YOUR_RETAIN_CLASS -o yaml
kubectl get storageclass YOUR_RETAIN_CLASS \
  -o jsonpath='{.reclaimPolicy}{"\n"}'
kubectl get storageclass YOUR_RETAIN_CLASS \
  -o jsonpath='{.volumeBindingMode}{"\n"}'
~~~

**You must confirm `Retain` on the StorageClass; after the PVC becomes Bound, confirm it again on the actual PV.** If the class does not clearly declare the field, proceed only once actual values and policies are verified.

If namespace `pv-reclaim-lab` already exists and is not yours, **do not use or delete it**. Create a dedicated lab namespace only if approved:

~~~bash
kubectl create namespace pv-reclaim-lab
kubectl auth can-i create persistentvolumeclaims -n pv-reclaim-lab
kubectl auth can-i delete persistentvolumeclaims -n pv-reclaim-lab
kubectl auth can-i create pods -n pv-reclaim-lab
kubectl auth can-i delete pods -n pv-reclaim-lab
kubectl auth can-i get persistentvolumes
~~~

If you lack permissions, **never grant yourself a `ClusterRoleBinding`**; ask an administrator for an appropriate environment and procedure.

### 15.2. Create a clearly named PVC without reusing existing claims

Save `retain-pvc.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: retain-demo-claim
  namespace: pv-reclaim-lab
  labels:
    lab: pv-reclaim
    data-class: disposable-demo
spec:
  storageClassName: REPLACE_WITH_APPROVED_RETAIN_CLASS
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

**Before applying**, replace `REPLACE_WITH_APPROVED_RETAIN_CLASS` with the verified real class. Do not create the PVC if the StorageClass enforces a minimum size exceeding your lab budget or has incompatible topology/driver constraints.

~~~bash
kubectl -n pv-reclaim-lab apply -f retain-pvc.yaml
kubectl -n pv-reclaim-lab get pvc retain-demo-claim -o wide
kubectl -n pv-reclaim-lab describe pvc retain-demo-claim
~~~

If the class uses `volumeBindingMode: WaitForFirstConsumer`, the PVC **may stay Pending** until a consumer Pod is scheduled to an eligible node. This is not an automatic storage failure; continue creating the **lab Pod** in the next step. Never use `spec.nodeName` to force the Pod onto a node, as that can bypass scheduler/volume binding.

### 15.3. Create a Pod writing a tiny verification file

Save `retain-writer.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: retain-writer
  namespace: pv-reclaim-lab
  labels:
    lab: pv-reclaim
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'reclaim-lab=%s\n' "$HOSTNAME" > /data/retain-proof.txt
          cat /data/retain-proof.txt
          sleep 3600
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: retain-demo-claim
~~~

The manifest uses BusyBox for **dummy data**, non-root UID, `fsGroup` for volume write permissions, and a read-only root filesystem. Some CSI drivers do not support these mount permissions or Pod Security Admission restricts certain settings. If an error occurs, **inspect Events and record BLOCKED** — never turn the Pod privileged or root casually.

~~~bash
kubectl -n pv-reclaim-lab apply -f retain-writer.yaml
kubectl -n pv-reclaim-lab wait --for=condition=Ready pod/retain-writer --timeout=180s
kubectl -n pv-reclaim-lab logs retain-writer
kubectl -n pv-reclaim-lab exec retain-writer -- cat /data/retain-proof.txt
kubectl -n pv-reclaim-lab get pvc retain-demo-claim
~~~

Expected:

- PVC transitions to `Bound` once provisioning/scheduling resolves.
- Pod runs and outputs `reclaim-lab=...`.
- Reports contain only dummy data; never paste `volumeHandle`, secrets, or private endpoints into public chats.

### 15.4. Verify **the actual provisioned PV** has Retain before deleting anything

~~~bash
kubectl -n pv-reclaim-lab get pvc retain-demo-claim \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n pv-reclaim-lab get pvc retain-demo-claim \
  -o jsonpath='{.spec.volumeName}{"\n"}'
~~~

Record the real PV name in your notes as **`YOUR_LAB_PV`** — never use an example like `pv-abc`. Then:

~~~bash
kubectl get pv YOUR_LAB_PV \
  -o jsonpath='{.status.phase}{"\n"}'
kubectl get pv YOUR_LAB_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv YOUR_LAB_PV \
  -o jsonpath='{.spec.claimRef.namespace}{"/"}{.spec.claimRef.name}{"\n"}'
kubectl get pv YOUR_LAB_PV \
  -o jsonpath='{.spec.claimRef.uid}{"\n"}'
kubectl get pv YOUR_LAB_PV \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
~~~

**Mandatory gate before deleting the PVC:**

| Check | Required value |
| --- | --- |
| PVC namespace/name | `pv-reclaim-lab/retain-demo-claim` |
| PVC status | `Bound` |
| PV `status.phase` | `Bound` |
| PV `claimRef.namespace/name/uid` | Exact match to lab PVC |
| PV `persistentVolumeReclaimPolicy` | **`Retain`** |
| Data owner/backend asset | Approved to retain and clean up afterward |
| Data inside volume | **Dummy marker only** |

If **any check fails — especially if the PV says `Delete`**, stop the lab here. **Do not delete the PVC.** Never patch the cluster-scoped PV yourself to proceed without separate approval; the patch example in `8.2` is not an automatic part of this lab.

### 15.5. Stop the writer Pod, keep the PVC, and observe

~~~bash
kubectl -n pv-reclaim-lab delete pod retain-writer --wait=true
kubectl -n pv-reclaim-lab get pvc retain-demo-claim -o wide
kubectl get pv YOUR_LAB_PV
~~~

**Expected:** The Pod is deleted, while the PVC remains and stays `Bound` to the PV. **Deleting a Pod does not normally delete a PVC.** If the PVC vanishes right after deleting the Pod, stop and inspect controllers/owner references; the lab no longer matches your standalone PVC assumptions.

Depending on CSI/backend, unmounting/detaching may be asynchronous. If a `VolumeAttachment` or detach operation remains pending, coordinate with the storage team before taking further action.

### 15.6. Delete only the lab PVC and observe Retain

**This deletes the data claim and affects the backend lifecycle.** Run only after verifying preflight, ownership, and PV `Retain`, stopping the writer Pod, and getting cleanup-owner sign-off.

~~~bash
# ONLY FOR THIS NEWLY CREATED LAB CLAIM — NEVER SUBSTITUTE A PRODUCTION CLAIM
kubectl -n pv-reclaim-lab delete pvc retain-demo-claim --wait=true
kubectl -n pv-reclaim-lab get pvc retain-demo-claim
kubectl get pv YOUR_LAB_PV
kubectl get pv YOUR_LAB_PV -o yaml
~~~

`get pvc` should return `NotFound` — the expected outcome **after deleting the claim**. The PV should normally persist and transition to `Released`, showing:

~~~text
PVC pv-reclaim-lab/retain-demo-claim: NotFound
PV YOUR_LAB_PV:
  status.phase: Released
  persistentVolumeReclaimPolicy: Retain
  claimRef: still identifies old claim
Backend: not auto-deleted under Retain
~~~

**Do not claim bytes are intact solely because the PV still exists.** The lab proves **Kubernetes keeps the PV and does not auto-reclaim/delete the backend under Retain**; verifying actual disk contents after claim deletion requires storage-approved backend access or rebinding procedures. Never arbitrarily attach the old volume to another Pod just to prove the file is there.

If the PV stays `Bound` briefly, wait for controller sync and inspect Events. If the PV vanishes or shows an unexpected policy, record **FAILED/BLOCKED** and report to the storage team; **do not create new PVCs or run extra delete commands**.

### 15.7. Clean up the lab **without leaving orphaned volumes**

After `Retain`, **the PV is cluster-scoped and the backend asset may keep accruing billing**, even after the PVC and namespace are deleted. Therefore, never treat `kubectl delete namespace pv-reclaim-lab` as "everything is cleaned up."

Closing steps must include:

1. Record the PV name/UID, StorageClass, PV policy, `Released` state, and backend asset identifier via a secure internal channel.
2. Hand off the asset to the **designated storage owner** with a change ticket.
3. The storage owner confirms writers stopped, volume detached, retention is unneeded, and data belongs strictly to the lab.
4. The storage owner cleans up the **PV object and backend volume** per official CSI/cloud procedures, checking deletions, finalizers, and live backend state.
5. Confirm the asset is no longer incurring unexpected billing, or has an explicit retention/deletion schedule if temporarily kept.
6. Only then close the lab report; the namespace can be cleaned up if no one else's resources remain.

**Never casually delete PVs or strip finalizers in this lab.** With a `Retain` PV, merely deleting the PV object drops Kubernetes tracking without cleaning up the storage asset; authorized personnel must handle it per runbook.

## 16. Practice C — Logical Delete drill without deleting a real disk

To understand `Delete`, you do not need to destroy a real backend volume. Use a paper scenario or **read-only** cluster metadata.

### 16.1. Hypothetical scenario

~~~text
PVC: qa/temp-builds
  Bound → PV pvc-temp-123

PV pvc-temp-123:
  persistentVolumeReclaimPolicy: Delete
  source: CSI volumeHandle=disk-temp-123
  finalizers: pv-protection, external-provisioner...

A user wants to delete namespace qa.
~~~

Answer step by step:

1. Which Pods still mount the PVC?
2. Could the PVC enter `Terminating`?
3. Once the PVC is deleted, what policy governs PV reclamation?
4. Could a CSI `DeleteVolume` call occur, and with what consequence?
5. Are backend snapshots/backups automatically affected by that same PV policy?
6. If the provisioner fails, what should you inspect instead of removing finalizers?
7. If the namespace disappears yet the PV stays `Terminating`, who must take over?

**Sample answer:** Stop writers safely, wait for PVC protection, `Delete` PV policy triggers backend deletion workflow; snapshots/backups have separate policies; inspect CSI Events/logs and backend API status; storage owner handles finalizers and cleanup; namespace deletion does not conclude cluster/cloud resource cleanup.

### 16.2. Comparing outcomes on the same hypothetical PVC

| Step | Retain PV | Delete PV |
| --- | --- | --- |
| Delete mounting Pod | PVC remains; detaches per backend | PVC remains; detaches per backend |
| Delete PVC | Claim disappears | Claim disappears |
| PV reclaim | Usually `Released`, keeps asset | Controller/provisioner tries to delete asset |
| Manual work needed | Decide reuse vs. delete, prevent orphans | Monitor async deletion, handle CSI errors |
| Is data automatically recoverable? | **No** | **No** |
| Backend billing after normal cleanup | May continue until manual reclaim | Usually stops once real asset is deleted |
| Need backups for important data? | **Yes** | **Yes** |

**PASS Practice C:** explain which objects disappear, when the backend faces deletion risk, and which evidence is required before and after — **without deleting any `Delete`-policy PVC or PV**.

## 17. Should you rebind a Retain PV after losing a PVC?

Reusing a `Released` PV to recover data is a storage migration/recovery procedure, not routine cleanup.

### 17.1. Why recreating a PVC with the same name isn't enough

The PV still holds `claimRef` pointing to the old PVC's UID. A new PVC with the same name receives a new UID from the API; the binder does not treat it as the same claim. In dynamic provisioning setups, the new PVC may get provisioned a **brand-new volume**, causing the app to boot with an empty directory.

### 17.2. Runbook guidance to prepare

The storage team must:

- Confirm the PV/backend asset is intact and access controls match.
- Stop/detach all old writers, verify fencing, and prevent multi-attach.
- Hold snapshots/backups when data is important.
- Choose between **recreating a PV pointing to the backend volume** or **clearing `claimRef` under a controlled workflow**.
- When creating the new PVC, configure pre-binding/selector/access modes/storageClass/`volumeName` to target the **exact PV**; never let the binder randomly pick another data volume.
- Verify topology, CSI `volumeHandle`, filesystem format, mount options, encryption keys, and permissions.
- Mount read-only if recovery/forensics requires; verify checksums/data consistency before allowing writers back.
- Confirm the new PVC is Bound to the **exact backend asset** and application restoration is verified.

Never teach `kubectl patch pv ... claimRef: null` as a casual beginner trick, because it can cause wrong claim bindings or expose another team's data. In production, the runbook must be reviewed and approved by both storage and data owners.

### 17.3. Rebinding does not mean application data is consistent

For databases, a surviving volume may be in a crash-consistent state unready for a blind writer start. Follow database recovery procedures, replication/quorum/fencing, and transaction integrity checks. **`PV Bound` does not verify internal data correctness.**

## 18. Diagnosing PVCs/PVs stuck in Terminating, Released, or Lost

Never start with `kubectl patch ... finalizers: []`. When storage hangs, Kubernetes state and backend state can diverge; determine **which side is waiting on which**.

~~~mermaid
flowchart TD
    A["PVC/PV delete incomplete"] --> B{"Deleting PVC or PV?"}
    B -->|PVC| C{"PVC still used by active Pod?"}
    C -->|Yes| D["pvc-protection: stop Pod/writer<br/>per runbook"]
    C -->|No| E["Check deletionTimestamp,<br/>finalizers, controller/events"]
    B -->|PV| F{"PV still Bound?"}
    F -->|Yes| G["pv-protection: check claimRef,<br/>PVC/Pod, and lifecycle"]
    F -->|No| H{"Policy Delete or Retain?"}
    H -->|Retain| I["Check manual reclaim,<br/>asset ownership, and orphan risk"]
    H -->|Delete| J["CSI/external-provisioner<br/>DeleteVolume, detach, logs"]
    E --> K["Cross-check backend asset + driver"]
    G --> K
    I --> K
    J --> K
~~~

### 18.1. Read-only commands for debugging

~~~bash
kubectl config current-context
kubectl -n YOUR_NAMESPACE get pvc YOUR_PVC -o yaml
kubectl -n YOUR_NAMESPACE describe pvc YOUR_PVC
kubectl get pv YOUR_PV -o yaml
kubectl describe pv YOUR_PV
kubectl -n YOUR_NAMESPACE get pods -o wide
kubectl -n YOUR_NAMESPACE get events --sort-by=.lastTimestamp
~~~

To find which Pods reference a PVC:

~~~bash
kubectl -n YOUR_NAMESPACE get pods -o yaml
~~~

Look for `spec.volumes[].persistentVolumeClaim.claimName` matching the PVC name. For StatefulSets/Deployments, inspect controller PVC templates and scaling/termination states. Dumping full Pod YAML returns extensive output; avoid leaking ServiceAccount tokens or environment secrets into unauthorized reports.

### 18.2. Inspect deletionTimestamp, finalizers, and claimRef

~~~bash
kubectl -n YOUR_NAMESPACE get pvc YOUR_PVC \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
kubectl -n YOUR_NAMESPACE get pvc YOUR_PVC \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
kubectl get pv YOUR_PV \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
kubectl get pv YOUR_PV \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
kubectl get pv YOUR_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv YOUR_PV \
  -o jsonpath='{.status.phase}{"\n"}'
~~~

If `deletionTimestamp` is absent, the object has **not yet been requested for deletion**; do not confuse a Pending-binding PVC with a Terminating-deletion PVC.

If the PV holds a CSI finalizer, inspect provisioner logs/events via storage team permissions; do not treat the finalizer itself as an "error."

### 18.3. VolumeAttachment and detach

For CSI volumes requiring node attachment, `VolumeAttachment` reflects attachment state. The storage team can inspect:

~~~bash
kubectl get volumeattachments.storage.k8s.io
~~~

This resource is cluster-scoped and can reveal topology/volume identifiers, so restrict access and handle internally. Never delete a `VolumeAttachment` to "rescue a PVC" while the workload still uses the volume; doing so risks I/O errors, data loss, or multi-attach.

### 18.4. Symptom matrix

| Symptom | Common causes | Safe investigation steps |
| --- | --- | --- |
| PVC `Terminating`, Pod running and mounting | `pvc-protection` waiting for active use to end | Locate Pods referencing the PVC; shut down per runbook |
| PVC stuck due to custom operator finalizer | Controller hasn't finished teardown | Identify owner/finalizer; check controller logs |
| PV `Terminating`, claim still Bound | `pv-protection` and claim link unreleased | Inspect `claimRef`, PVC/Pod status |
| PV `Terminating`, CSI finalizer present | Backend `DeleteVolume`/detach incomplete | Events, CSI controller logs, backend API status |
| PVC deleted, PV `Released` with Retain | Manual reclamation not yet done | Owner, backups, asset billing, `claimRef` |
| New same-named PVC stays Pending | Old `Retain` PV keeps old `claimRef` UID or SC/topology differs | Compare new PVC UID, PV `claimRef`, provisioner Events |
| New PVC Bound yet data "empty" | Provisioned a **new volume** instead of adopting old asset | Check `spec.volumeName`/backend handle; avoid overwrites |
| PV `Failed` during Delete reclaim | Driver/provisioner failed to clean up asset | CSI logs, retries/errors, backend quotas/permissions |
| `VolumeAttachment` lingers after Pod delete | Asynchronous detach or unresponsive node | Node state, CSI attach/detach, platform runbook |
| `kubectl get pv` empty yet cloud disk still exists | Orphaned asset or Retain/manual PV deletion | Cloud asset inventory, PV records, backend IDs |
| `kubectl get pv` empty and data gone too | `Delete` policy/backend cleanup ran | Audit trail, CSI `DeleteVolume`, backup/restore |
| `Retain` PV kept long-term, still billing | Never reclaimed manually | Asset owner, retention/secure disposal |
| Deleted StatefulSet yet PVCs remain | PVC retention policy kept PVCs | Read StatefulSet `persistentVolumeClaimRetentionPolicy` |
| Deleted StatefulSet and PVCs disappeared too | PVC deletion policy or automation/`ownerRef` | Audit/GitOps/operator events, PV reclaim |
| PVC `Pending` with `WaitForFirstConsumer` | No eligible Pod scheduled yet | PVC Events, Pod scheduling, storage topology |
| PVC `Lost` or PV backend unavailable | Binding/storage backend changed or failed | CSI/PV/PVC status and backup path |
| `Delete` PV didn't delete disk after PVC delete | Provisioner/driver error or unexpected policy behavior | Controller Events/logs, backend state; never strip finalizers blindly |

### 18.5. Why forcing finalizer removal is dangerous

Finalizers are mechanisms **keeping an object alive until a controller finishes its responsibility**. If you strip them manually:

- The controller loses the state object it tracks to complete cleanup.
- Backend assets can be leaked and continue incurring charges.
- PVC/PV binding records vanish while volumes remain attached.
- Data owners lose tracking metadata needed for recovery or forensics.

In production, manually removing finalizers is an **approved rescue procedure**, never a routine troubleshooting trick. Identify the controller owning the finalizer, backend state, and rollback consequences before acting.

## 19. Common misconceptions

**"A PVC is a disk."** No. A PVC is a **claim**, a PV represents a volume, and the backend asset holds the bytes.

**"ReclaimPolicy lives in the PVC spec."** No. For existing PVs, read `PV.spec.persistentVolumeReclaimPolicy`; StorageClass serves as a template for dynamically provisioned PVs.

**"If a StorageClass uses Retain, every PV in the cluster is Retain."** No. PVs come from different classes/sources and carry individual policies; inspect the PV itself.

**"Changing StorageClass ReclaimPolicy updates all old PVs."** No; existing PVs are not retroactively updated from the class.

**"Deleting a PVC only deletes metadata and never touches data."** False. With `Delete`, the backend volume can be deleted.

**"Retain guarantees data is always recoverable."** False. It does not replace backups, replication, restore tests, encryption keys, and backend management.

**"Delete means instant deletion."** False. Protection, detach, CSI controllers, cloud APIs, and finalizers make deletion asynchronous.

**"Delete guarantees all snapshots and backups are securely wiped."** False. Snapshots and backups have separate lifecycles.

**"A Released PV means anyone can claim it again."** False. `claimRef` to the old claim normally stays and requires controlled reclamation.

**"Recreating a PVC with the same name automatically finds the old Retain PV."** False. The new PVC gets a new UID and may trigger provisioning a new volume.

**"PV gone from API means the backend disk is definitely gone."** False. Orphaned assets can remain.

**"Deleting a Retain PV from Kubernetes completes cleanup."** False. The backend asset can persist and keep billing.

**"If a PV is Bound, deleting the PV first is a safe way to release the claim."** No. `pv-protection`, finalizers, and differing storage/data risks apply.

**"PVC Terminating is a kubelet bug."** Not necessarily. PVC protection may be waiting for a Pod to stop using it.

**"Deleting finalizers always solves storage issues."** False. It can leak backends, drop data tracking, or corrupt attachments.

**"Set `Recycle` so volumes get wiped clean and reused."** Unsuitable for modern clusters; `Recycle` is legacy/deprecated.

**"StatefulSet retention policy is the same as PV ReclaimPolicy."** False. One governs **whether the controller deletes claims**; the other governs **PV/backend reclamation once the claim is gone**.

**"Deleting a StatefulSet always deletes its PVCs."** Not by default in many cases; inspect policies and controllers.

**"If StatefulSet keeps PVCs, PV policy Delete no longer applies."** When those PVCs are later deleted, `Delete` PVs can still delete backends.

**"Deleting a namespace cleans up only Pods and Services."** False. Namespaced PVCs are deleted too, triggering PV reclamation.

**"Helm/GitOps always preserves data."** No universal guarantee; pruning, ownership, hooks, and controllers can delete claims.

**"Having a VolumeSnapshot is enough to safely delete a volume."** Not enough; verify the backend snapshot, consistency, and restores.

**"ReadWriteOnce PVCs guarantee two writers can never exist."** Access mode is an implementation-dependent mount constraint, not a substitute for fencing, quorum, and app safety.

**"Retain incurs no cost."** False. Backend assets and snapshots can still incur billing.

**"New Pod Running proves old data survived."** False. The Pod may have attached to a fresh empty volume.

**"Generic ephemeral volumes guarantee the PV vanishes when the Pod is deleted."** Do not assume so from the word ephemeral; the generated PVC is deleted, while PV/backend fate depends on reclaim policy.

**"Having permission to delete PVCs in a namespace means deletion is always safe."** False. PVC deletion can trigger deleting cloud disks.

## 20. Self-assessment exercises

1. How do PVC, PV, and storage backend differ? Which object is namespaced?
2. Why is `persistentVolumeReclaimPolicy` on the PV more authoritative than checking only `StorageClass.reclaimPolicy` before deleting a PVC?
3. PVC `app-data` is Bound to PV `pv-a` (`Retain`). Once Pods stop using it and the PVC is deleted, what happens to PV/backend?
4. Why isn't a `Released` PV with an old `claimRef` UID automatically selected by the binder for a new same-named PVC?
5. A PVC is Bound to a `Delete` PV; what backend disk actions can PVC deletion trigger?
6. Does `Delete` automatically erase `VolumeSnapshotContent` and all backups?
7. If a Pod still uses a PVC, what state can `kubectl delete pvc` enter? Which finalizer is involved?
8. Why might a Bound PV not disappear immediately when a user deletes the PV?
9. What role do CSI finalizers like `external-provisioner.volume.kubernetes.io/finalizer` play?
10. Why shouldn't you patch away all finalizers on a `Terminating` PV just to make the object vanish?
11. What happens if you delete a `Released` `Retain` PV while the backend asset remains?
12. Should `Recycle` be used as a reclaim policy on new CSI systems? Why or why not?
13. With `volumeBindingMode: WaitForFirstConsumer`, why can a newly created PVC lack `spec.volumeName`?
14. A new StorageClass uses `Retain`, yet an older PV is `Delete`. Deleting the old PVC follows which policy?
15. To switch a specific PV from `Delete` to `Retain` before cleanup, what must be verified and who should approve?
16. Why might switching PV policy to `Retain` **after** backend `DeleteVolume` starts fail to save data?
17. A StatefulSet uses `whenDeleted: Retain` while its PV is `Delete`. Deleting the StatefulSet leaves PVCs intact by default? What happens if someone deletes a PVC afterward?
18. A StatefulSet uses `whenScaled: Delete` while its PV is `Retain`. What happens to the PVC and PV on scale-down?
19. A generic ephemeral volume creates a PVC from a template. Why does PV reclaim policy still matter when the Pod is deleted?
20. A GitOps tool prunes a PVC removed from the repo. What determines the backend disk's fate?
21. Why can a long-lived `Released` PV be both a "data recovery path" and an "orphaned cost"?
22. Is a snapshot taken before deletion enough to prove a database restores consistently?
23. If a PV is gone from `kubectl get pv` yet the disk still appears in the cloud console, what likely happened?
24. A new PVC provisions and the Pod starts cleanly, yet old data is missing. Name the common binding cause.
25. To test `Retain` in a lab cluster, why must you verify the policy on the **actual PV** after the claim binds?
26. Why shouldn't you let a `default StorageClass Delete` provision a claim and delete the PVC in a lab just to watch?
27. Before deleting a namespace holding multiple PVCs, what inventory must you gather first?
28. A `Delete` PV hangs in `Terminating` because CSI `DeleteVolume` failed. What evidence should you collect?
29. Distinguish `StatefulSet.persistentVolumeClaimRetentionPolicy` from `PV.persistentVolumeReclaimPolicy` using an example.
30. If data has retention and encryption requirements, is setting `Retain` alone enough for compliance? List the missing controls.

### Answer hints

- **Q1:** Namespaced PVC is a request; cluster-scoped PV is its representation; backend disk/share stores bytes.
- **Q2:** Current binding reclamation uses the policy on the PV; StorageClass primarily sets defaults when provisioning new PVs.
- **Q3:** PVC vanishes, PV usually becomes `Released`, backend asset stays for manual reclamation.
- **Q4:** `claimRef` still holds the old UID; a new PVC is a new object with a new UID and is not treated as the old owner.
- **Q5:** Provisioner/CSI can detach and invoke `DeleteVolume`, then remove the PV object when cleanup finishes.
- **Q6:** No; snapshots and backups have independent retention/deletion policies.
- **Q7:** `Terminating` with `kubernetes.io/pvc-protection` while active use remains.
- **Q8:** `pv-protection` protects the PV while Bound; CSI finalizers may also be present.
- **Q9:** Ensures proper cleanup/backend deletion completes before removing the PV API object in supported scenarios.
- **Q10:** Risks losing cleanup state, leaking backends, or causing data/attachment inconsistencies.
- **Q11:** Loses PV/binding records inside Kubernetes while the backend persists and bills, requiring asset inventory tracking.
- **Q12:** No; `Recycle` is legacy/deprecated — use `Retain`/manual reclaim or `Delete` per supported driver.
- **Q13:** Scheduler/volume binding waits for the first Pod to select appropriate topology/nodes.
- **Q14:** The current policy on the **old PV**, not the new class.
- **Q15:** Owner, PVC–PV UID/`claimRef`, backend ID, app writers, backups, current policy, and change approval from storage/data owners.
- **Q16:** The controller/backend operation may already be dispatched and uninterruptible via spec patch.
- **Q17:** StatefulSet retention `Retain` keeps the PVC during the StatefulSet event; deleting the PVC separately afterward still allows the `Delete` PV to delete the backend.
- **Q18:** The scaled-down replica's PVC may be deleted per policy; the `Retain` PV enters `Released` and keeps the backend.
- **Q19:** The generated PVC has a Pod owner and gets garbage-collected, after which PV reclaim still applies `Retain` or `Delete`.
- **Q20:** The existing PV's `Retain`/`Delete` policy, reclaim controller/CSI/backend behavior; verify owners and backups.
- **Q21:** Unwiped data preserves recovery chances, yet the volume continues billing and carries security/retention obligations.
- **Q22:** No; requires database-specific consistency/quiescing and restore verification.
- **Q23:** PV object may have been deleted while a `Retain`/orphaned backend stayed behind or cleanup failed.
- **Q24:** New PVC got a new UID and provisioned a fresh disk, while the old `Retain` PV still held the old `claimRef` UID.
- **Q25:** Only the live PV governs reclamation; StorageClass templates and PV fields can diverge.
- **Q26:** Deleting a `Delete` claim can destroy real disks, unnecessary for learning the theory.
- **Q27:** PVCs/PVs/`claimRef`/reclaim policies, Pods/controllers/StatefulSet retention, backend IDs, owners, backups/snapshots, and automations.
- **Q28:** PV metadata/finalizers/Events, CSI provisioner logs, `VolumeAttachment`/detach state, backend API errors, and correlation IDs.
- **Q29:** `whenDeleted`/`whenScaled` control whether the controller deletes claims; PV reclaim governs keeping/deleting assets **after the claim is gone**.
- **Q30:** Not enough; also need backups/restores, encryption keys, access controls, asset inventories, retention policies, secure disposal, and audits.

## 21. Checklist before deleting a PVC, PV, or namespace with storage

| Check | Required evidence |
| --- | --- |
| Right cluster/context and namespace | `kubectl config current-context`, namespace owner |
| Target object verified | PVC namespace/name/UID; PV name/UID; no name confusion |
| Exact PV binding | `PVC.spec.volumeName` and `PV.spec.claimRef` match |
| PV reclaim policy read | Actual `PV.spec.persistentVolumeReclaimPolicy` |
| Class vs. PV separated | Never infer PV policy solely from StorageClass |
| Data owner identified | Person authorized to approve retention or deletion |
| Backend asset identified | CSI driver/`volumeHandle`/cloud disk via secure channel |
| Data classified | Production/staging with real data/lab, PII/secrets/legal hold |
| Independent backups verified | Snapshots/backups copied, restore tested as required |
| Old writers stopped | Pods/StatefulSets/Jobs, mounts/detach, and fencing verified |
| Protection/finalizers understood | `pvc-protection`, `pv-protection`, CSI provisioner finalizers |
| Namespace/controller retention clear | StatefulSet `whenDeleted`/`whenScaled`, Helm/GitOps prune/operators |
| CSI/cloud deletion behavior clear | Version, driver, async operations, and backend policies |
| Orphan disk risk managed | `Released` PVs, owner/ticket/TTL cleanup, billing alerts |
| No forced finalizer removal | Executed only via approved runbook if strictly needed |
| Rollback/restore plan ready | Known data source, recovery time, access permissions |
| No blind rebinding to old data | `claimRef`/PVC UID, writers, data ownership checked |
| Post-action observation | PVC/PV phase, Events, CSI logs, backend asset state |
| Secondary copies checked | Snapshots, backups, encryption keys, retention |
| Cleanup loop closed | No orphaned `Retain` volumes, no accidental disk deletions |

## 22. Lab cleanup and reporting without data loss

If you **only completed Practice A or C**, no resources were created and no cleanup is needed.

If you **completed Practice B**:

~~~bash
kubectl -n pv-reclaim-lab get pods,pvc
kubectl get pv YOUR_LAB_PV
kubectl get pv YOUR_LAB_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv YOUR_LAB_PV \
  -o jsonpath='{.status.phase}{"\n"}'
~~~

If the PV is `Released` with `Retain`, **do not immediately delete the PV**. Pass the details to the designated storage owner and complete backend cleanup before closing the task.

Once namespace `pv-reclaim-lab` **created exclusively by you** holds no other resources to preserve, delete the namespace **only after verifying scope**:

~~~bash
kubectl -n pv-reclaim-lab get pods,services,pvc,secrets,configmaps
kubectl -n pv-reclaim-lab get events --sort-by=.lastTimestamp
# Only if the namespace is entirely yours and authorized:
kubectl delete namespace pv-reclaim-lab
~~~

**Deleting the namespace does not delete cluster-scoped `Retain` PVs or guarantee cloud disks were cleaned up.** Verify with the asset owner, CSI/backend, and billing afterward. Never delete namespaces containing others' workloads; `kubectl get all` does not list every namespaced object.

### 22.1. Evidence-backed report template

~~~text
CONTEXT:             <authorized test cluster>
NAMESPACE:           pv-reclaim-lab
PVC_NAME/UID:        retain-demo-claim / <actual UID>
PV_NAME/UID:         <actual PV> / <actual UID>
STORAGECLASS:        <approved class>
PV_POLICY_BEFORE:    Retain
PV_PHASE_BEFORE:     Bound
WRITER_POD_STOPPED:  yes/no
PVC_DELETED:         yes/no
PV_PHASE_AFTER:      Released / other + reason
BACKEND_DELETE:      not requested by Retain / unknown / verified by owner
BACKEND_OWNER:       <operator/group>
CLEANUP_TICKET:      <internal ticket ID>
RESULT:              pass / blocked / failed + evidence
~~~

Bracketed entries are placeholders; **never fabricate results**. This material is a guide and **does not claim the commands were executed against a live cluster**.

## Key Takeaways

**`ReclaimPolicy` determines how Kubernetes reclaims a PV and backend when a PVC is deleted and the claim is released:** `Retain` normally leaves the PV in `Released` and **preserves the backend asset** for manual handling, whereas `Delete` can instruct the CSI/provisioner to delete both the backend volume and the PV. The **existing PV's policy** at `spec.persistentVolumeReclaimPolicy` is what you must check before acting; `StorageClass.reclaimPolicy` primarily sets the value on newly provisioned dynamic PVs and does not update retroactively. **Deleting a PVC differs from deleting a PV directly**: PVCs/PVs have protection finalizers, asynchronous CSI cleanup, and version/driver-specific backend behavior; never force-remove finalizers or `claimRef` as a cleanup shortcut. StatefulSet PVC retention policy controls **whether the controller deletes PVCs**, whereas PV reclaim policy decides what happens next **once a PVC is actually gone**. `Retain` does not replace backups and can leave billed volumes behind; `Delete` does not guarantee all snapshots/backups or secure erasure. Before deleting any PVC, PV, StatefulSet, or namespace, verify `claimRef`/UID, policy, writer state, data owner, backups/restores, CSI/backend, and cleanup plans. **Inspect actual state rather than guessing data fate from a `kubectl delete` command — that is the foundation of safe Kubernetes storage operations.**
