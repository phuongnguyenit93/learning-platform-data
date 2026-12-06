# Evaluating Namespaces, PVCs, and Persistent Data Before Lifecycle Changes

## Objective and Scenario

A Git change modifying just a few lines can affect data actively used by an application. Changing a namespace, renaming a Helm release, deleting an Application, or recreating a StatefulSet can all alter the relationship between workloads and storage. `Synced` status only reports configuration reconciliation within Argo CD's scope; it does not prove old data remains readable or backups are restorable.

This lesson belongs to the resource lifecycle section of DEVOPS_ARGO_CD. The goal is to produce a pre-change assessment: which Namespace is affected, which PVCs are in use, which PVs and backend volumes those PVCs bind to, which deletion policies are in effect, and how data will be recovered if results deviate from plan.

The recurring scenario is an `orders` application storing data on PVC `orders-data` in namespace `commerce`. Operations wants to upgrade the chart, switch namespaces, or retire the Application. Before syncing, the critical question is not merely "is the manifest valid," but "after the operation, which data will the app use and can existing data be recovered?"

## 1. Separating Configuration, Objects, and Actual Data

At least four layers must be inspected separately:

| Layer | Examples | Source of Evidence |
| --- | --- | --- |
| Desired state | Application, Helm values, Kustomize overlay, PVC manifest | Git and rendered manifests at a specific revision |
| Kubernetes objects | Namespace, StatefulSet, PVC, PV | Live API, UID, owner references, finalizers |
| Storage backend | CSI volume, share, disk, or relevant bucket | CSI driver and storage system |
| Application data | Transactions, uploaded files, schema, business metadata | Application checks, backups, and restore tests |

Git usually stores storage requests and mount configurations, not volume contents. Recreating a PVC from Git may provision an empty volume. Recreating a Deployment successfully might simply start the app on a fresh volume, looking healthy because the app initializes seed data on startup.

Therefore, the following pieces of evidence answer different questions:

~~~text
Manifest matches before      → declared configuration matches before
PVC has same name            → same name coordinates in namespace
PVC has same UID             → same PVC instance lifetime
PV and volume handle match   → still linked to the identified storage
Data verified                → required contents remain usable
Test restore succeeded       → recovery path verified within test scope
~~~

Do not use one line above to infer all the remaining lines.

### 1.1. Impact Chain to Sketch Before Editing

~~~mermaid
flowchart TD
    G[Git and manifest sources] --> A[Application / ApplicationSet]
    A --> N[Namespace and workloads]
    N --> C[PVCs in namespace]
    C --> V[Cluster-scoped PV]
    V --> B[Volume on storage backend]
    W[StatefulSet / operator / garbage collector] --> C
    D[Prune / cascade / Namespace deletion] --> N
    D --> C
    B --> R[Backups, snapshots, and restore path]
~~~

The diagram is a checklist of relationships to investigate, not an assertion that every arrow exists in every system. For example, a StatefulSet's PVC may be generated from `volumeClaimTemplates` rather than directly managed by the Application via a standalone PVC manifest.

## 2. Evaluating the Namespace First

A Namespace scopes PVCs, Pods, Secrets, and many custom resources. PVs and StorageClasses are cluster-scoped resources. Therefore, deleting a namespace does not directly delete a PV as a namespaced object, yet PVCs inside the namespace can be deleted, triggering PV/backend handling policies. [Kubernetes Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### 2.1. Who Manages the Namespace?

Determine:

- Which Git source contains a `kind: Namespace` manifest?
- Which Application receives tracking for the Namespace?
- Does a platform Application or another tool also manage the Namespace's metadata?
- Does the Namespace hold resources of a single app or multiple teams?
- Do operator-created resources sit outside the direct manifest list?
- Does any environment-cleanup automation, preview environment, or tenant controller delete Namespaces?

`Application.spec.destination.namespace` is destination info. `CreateNamespace=true` helps create the target namespace if missing. Do not infer from those two settings that the Namespace is managed like an explicit Namespace manifest declared in Git.

Namespace tracking behavior and `managedNamespaceMetadata` must be checked against version, manifests, and live metadata. If an explicit Namespace manifest exists, include it in prune/cascade evaluation. Avoid manually adding tracking metadata to a shared namespace to force ownership. [Argo CD Create Namespace and Namespace Metadata](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

### 2.2. Deleting a Namespace Has Broad Scope

Deleting a Namespace triggers cleanup of resources inside it, even resources absent from the Application under review. The operation is asynchronous; the namespace may stay `Terminating` while controllers process contents. [Administering and deleting Namespaces](https://kubernetes.io/docs/tasks/administer-cluster/namespaces/#deleting-a-namespace).

Example:

~~~text
commerce
├── Deployment orders
├── PVC orders-data
├── Database connection Secret
├── Operator-managed custom resources
└── PVC reporting-cache from another Application
~~~

If Application `orders` also manages Namespace `commerce` and a change deletes the Namespace, blast radius can exceed `orders`' own resources. `Delete=false` on a PVC is an instruction to Argo CD in a specific cleanup context, not a mechanism stopping the namespace controller from deleting the PVC.

For shared namespaces, assign one clear lifecycle owner. Multiple Applications deploying into one namespace does not require each Application to manage that Namespace manifest.

### 2.3. Changing Namespace Is Not Moving Data

Changing `destination.namespace` or workload namespaces creates a different set of resource coordinates. PVC `commerce/orders-data` and PVC `commerce-v2/orders-data` are two distinct claims.

Such a change must be evaluated as a migration:

1. Provision the target location and suitable runtime conditions.
2. Transfer or restore data using storage/application mechanisms.
3. Verify data at the target location.
4. Shift traffic and write permissions according to plan.
5. Handle old resources only after evidence and a suitable rollback path exist.

Do not treat the application in the new namespace reaching `Healthy` as proof data was migrated.

## 3. Tracing PVC → PV → Backend

A PVC is a storage request and binding within a namespace. A PV represents cluster-level storage. Once bound, inspect both live PVC and live PV, not just the StorageClass or YAML file.

Minimum inventory:

| Information | Why Needed |
| --- | --- |
| Cluster, namespace, PVC name, and UID | Distinguish environments and claim lifetimes |
| `spec.volumeName`, PV name, and UID | Follow the real link from claim to volume |
| `PV.spec.claimRef`, including UID | Verify the bound claim matches the exact object |
| StorageClass, CSI driver, volume handle | Locate the storage backend and provisioning mechanism |
| Capacity, access modes, volume mode | Know usage requirements and mount constraints |
| Live reclaim policy of the PV | Anticipate handling when the claim is deleted |
| Finalizers, deletion timestamp, owner references | Detect active deletion or other GC paths |
| Mounting workloads and claim-generating controller | Understand who uses it and who can delete it |
| Latest backup/snapshot/restore | Assess recoverability |

Sensitive data such as application Secrets need not be dumped just to inventory storage links. Recording volume handles in internal records is appropriate as infrastructure identity metadata, not content for public reports.

### 3.1. Reclaim Policy Lives on the Actual PV

| PV Reclaim Policy | What to Expect When the PVC Is Deleted |
| --- | --- |
| `Delete` | With supporting plugins/drivers, the PV and corresponding storage asset may be deleted |
| `Retain` | Volume is kept for manual handling; does not automatically become a ready new PVC for the app |

Deleting a PVC with a `Retain` PV can leave the PV in `Released` state. Data remaining on the backend does not mean a new claim with the same name automatically rebinds to it cleanly. The old claim's UID remains relevant when planning reuse.

Storage protection can delay PVC/PV deletion while in use. This is lifecycle coordination, not a backup or an indefinite data retention guarantee. [Persistent Volumes: lifecycle, protection, and reclaiming](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

### 3.2. StorageClass Does Not Replace Checking Existing PVs

Dynamically provisioned PVs inherit reclaim policy from the StorageClass at creation; if a StorageClass omits policy, API default is typically `Delete`. Changing a class's policy does not prove existing PVs changed with it.

StorageClass also governs binding mode, topology, and expansion capability. `WaitForFirstConsumer` can keep a PVC waiting until a consuming Pod exists; expansion requires support and is not a volume-shrinking mechanism. [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/).

If preservation requires switching an existing PV to `Retain`, handle it as a controlled storage change: identify exact PV/claim/backend, update the authoritative source, and re-read live policy before any delete-triggering action. Do not wait until after PVC deletion to check what policy was set. [Change the Reclaim Policy of a PersistentVolume](https://kubernetes.io/docs/tasks/administer-cluster/change-pv-reclaim-policy/).

`Retain` still requires an owner to handle the retained volume, access rights, encryption, and eventual cleanup. It does not prevent a mounted application from corrupting or deleting contents inside the filesystem.

### 3.3. Access Mode Does Not Prove Data Safety

`ReadWriteOnce` relates to per-node read/write mounting; do not interpret it as "only one Pod can write." Multiple Pods on the same node can access it concurrently in applicable setups.

During database migrations, rely on the system's own writer coordination mechanisms, not solely on access mode. Successful mounting also does not prove schema and data compatibility with a new application version.

## 4. Inspecting PVC Origins and Deletion Paths

A PVC may originate from:

- A PVC manifest directly managed by Argo CD.
- `volumeClaimTemplates` of a StatefulSet.
- An operator creating PVCs from a custom resource.
- A backup/restore tool or pre-provisioned by an administrator.
- Another system that the current workload merely references.

This determines where policies must be edited. An annotation placed in a standalone PVC file absent from rendered manifests will not automatically apply to PVCs generated by a StatefulSet or operator.

### 4.1. StatefulSet Retention Differs from PV Reclaim Policy

A StatefulSet can declare:

~~~yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
~~~

`whenDeleted` governs template-created claims when the StatefulSet is deleted; `whenScaled` applies when scaling down replicas. Default is `Retain`. This mechanism stabilized in Kubernetes 1.32, though older environments require checking version and support.

If policy is `Delete`, the controller may set owner references so PVCs are garbage-collected under that lifecycle. Once a PVC is deleted, the PV's reclaim policy governs the next storage step. The two policies sit at different layers. [StatefulSet PVC retention](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/#persistentvolumeclaim-retention).

Example chain to evaluate:

~~~text
Scale StatefulSet from 3 down to 1
    → Is StatefulSet whenScaled set to Delete?
        → Will the removed replica's PVC be GC'd?
            → Is the corresponding PV Delete or Retain?
                → What will remain of data/backend?
~~~

Do not infer from "StatefulSets normally keep PVCs" that every StatefulSet/operator in the environment retains claims across all operations.

### 4.2. Argo CD Policies Only Block Their Own Paths

Example directly managed PVC:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
~~~

`Prune=false` governs extraneous resource cleanup during sync; `Delete=false` governs cleanup on Application deletion. Neither option changes the PV's reclaim policy.

`Prune=confirm` or `Delete=confirm` can add confirmation gates per operation, but they do not create backups. A successful sync is needed so live metadata holds the intended policy prior to lifecycle changes. [Argo CD Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

These mechanisms do not guard against every deletion source:

| Impact Path | What Else to Inspect |
| --- | --- |
| Namespace deleted | Namespace controller and every resource inside |
| StatefulSet scaled/deleted | PVC retention and owner references |
| Operator deletes claim | Operator policies and custom resources |
| User deletes PVC/PV directly | RBAC, admission, and storage procedures |
| Backend deleted outside Kubernetes | Permissions and retention at storage provider |
| Application writes bad data | Backups, consistency, and application-level recovery |

### 4.3. Force and Renaming Can Change Storage Identity

Before using `Force`/`Replace` to bypass an immutable field error, check which resources will be recreated. Deleting and recreating a PVC can provision a brand-new volume. Renaming a claim or altering how a chart generates names can render as "create new resource, old resource becomes extraneous."

Do not use a successful sync after recreate as proof data migration finished. For storage-related immutable fields, prepare a verified migration or restore plan.

## 5. Backups, Snapshots, and Rollbacks Answer Different Questions

### 5.1. Levels of Evidence

| Evidence | What Can Be Concluded | Limitations |
| --- | --- | --- |
| PVC Bound | Claim has a storage binding | Does not prove contents are valid |
| Pod reads a test file | Mount and that data path work | Does not prove whole database consistency |
| Snapshot readyToUse | Storage snapshot ready per driver mechanism | Does not prove app can restore |
| Backup job succeeded | Tool completed backup step per config | Must verify location, permissions, retention, and test restore |
| Restore to isolated target, business checks pass | Verified recovery within tested scope | Must record version, data, timestamp, and test conditions |

VolumeSnapshot is an API requiring CRD/controller and CSI driver support. Snapshots have separate relationships with VolumeSnapshotContent and backend storage snapshots; snapshot deletion policies must also be inspected. [Kubernetes Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/).

VolumeSnapshotClass determines the driver and deletion policy for dynamically created snapshots. A snapshot stored in the same namespace or same backend is not automatically an independent copy resilient to every failure mode. [Volume Snapshot Classes](https://kubernetes.io/docs/concepts/storage/volume-snapshot-classes/).

### 5.2. Data Consistency

For databases, multiple files and volumes may need a shared consistent point. Storage snapshots taken while an app still writes may require database coordination, flush/quiesce, transaction logs, or application-level backups.

Do not apply a blanket rule "snapshot ready means database data is definitely sound" across all drivers and databases. Procedures must follow the specific data system's documentation.

Before changes, document:

- Point in time to which data can be recovered.
- Acceptable data loss window if restore is required.
- Expected time to restore and validate.
- How copies survive loss of source namespace/cluster/backend.
- Secrets, encryption keys, and access rights required for restore.
- Application/schema versions compatible with the backup.

Acceptable data loss window is commonly called RPO; target recovery time is commonly called RTO. Values must align with real tests and capabilities, not just numbers on a form.

### 5.3. Git Rollback Does Not Rewind Data

A schema-upgrade hook may run before or during deployment. Reverting the commit can roll the Deployment back to an old image, yet migrated schema or data retains its new state.

Decide separately:

~~~text
Which configuration to restore?
From which point to restore data?
Can the old version read current data/schema?
Must writers stop before restoring?
How to prevent two places receiving writes simultaneously?
~~~

`Synced` and `Healthy` do not replace these answers. If only forward progress is possible after a migration, state that explicitly in the change plan rather than calling every revert a safe rollback.

## 6. Pre-Change Assessment Workflow

### 6.1. Step 1: Describe the Concrete Operation

Do not write vaguely "upgrade app." Record a verifiable trigger:

~~~text
Application: orders-prod
Source: orders chart from version X to version Y
Pinned revision: ...
Current namespace: commerce
Post-change namespace: commerce
Expected StatefulSet/PVC names: ...
Will prune/cascade/recreate be used: ...
Hooks or data migrations: ...
~~~

If the change alters namespace or claim name, flag it as a storage-link change. If deleting an ApplicationSet, inspect child Applications and their resources too.

### 6.2. Step 2: Render and Compile the Change Set

Compare at the specific revision:

- Which Namespaces are created, updated, or removed from desired state.
- Which PVCs change names, disappear, or change parameters.
- Which StatefulSets change names, claim templates, or retention policies.
- Whether the chart switches from `existingClaim` to creating a new claim.
- Which volume `claimName` workloads switch to.
- Whether data-related Secrets, ServiceAccounts, endpoints, and hooks change.

Do not search only for `kind: PersistentVolumeClaim`: claims generated by StatefulSets/operators may not appear as standalone PVC manifests.

Argo CD diffs help inspect config; live inventories and controller docs clarify data impact. A diff showing zero PVC changes can still contain StatefulSet retention or hook changes affecting data.

### 6.3. Step 3: Link Each Resource to Backend and Backup

For each dataset to preserve, fill a row:

| Dataset | Workload/PVC Generator | PVC UID → PV → Backend | Possible Deletion Paths | Recovery Method |
| --- | --- | --- | --- | --- |
| Orders DB | Identified StatefulSet or operator | Captured live values | Scale, delete, Namespace, cascade | Backup ID, data point, and restore result |
| Uploads | Directly managed PVC | Captured live values | Prune/rename claim | Verified snapshot/backup |
| Audit | Off-cluster data service | Endpoint and owner | Hook/API or credential change | Data service's runbook |

Do not put "Retain so safe" in the recovery column. Retain is only part of lifecycle policy, not restore evidence.

### 6.4. Step 4: Define Stop and Completion Criteria

Example pre-sync stop criteria:

- Shared Namespace owner is unknown.
- A critical PVC cannot be traced to PV/backend.
- Render unexpectedly renames a claim.
- Latest backup is unreadable or lacks matching restore evidence.
- Live policies differ from policies assumed in the plan.
- No writer coordination plan exists during data transfer.
- Migration hook impact is undetermined.

Example completion criteria:

- Application reads the identified dataset.
- PVC/PV/backend match the retention or migration plan.
- Business and consistency checks pass.
- Retained old volumes/snapshots/resources have assigned owners.
- No unexpected resources remain pending deletion.
- Post-change recovery plan is updated.

These criteria serve technical evaluation. Whether separate organizational approval gates are required depends on environment processes, not Argo CD status.

## 7. Reading Inventory with PowerShell

The commands below are guidelines; substitute context/namespace per environment. They read only metadata and necessary links.

### 7.1. Namespace and Resource Scope

~~~powershell
$targetContext = 'lab-k8s'
$targetNamespace = 'persistent-data-lab'

kubectl --context $targetContext get namespace $targetNamespace -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to read target namespace' }

$resourceKinds = kubectl --context $targetContext api-resources --verbs=list --namespaced=true -o name
if ($LASTEXITCODE -ne 0) { throw 'API discovery incomplete' }

$inventoryFailures = @()
foreach ($resourceKind in $resourceKinds) {
    kubectl --context $targetContext -n $targetNamespace get $resourceKind -o name
    if ($LASTEXITCODE -ne 0) { $inventoryFailures += $resourceKind }
}
if ($inventoryFailures.Count -gt 0) {
    $inventoryFailures
    throw 'Incomplete inventory; verify APIs or list permissions that failed'
}
~~~

`get all` does not list every resource. Even the discovery loop above covers only APIs observable/listable at that moment; discovery, RBAC, or APIService errors must be addressed rather than treating an empty list as proof a namespace is empty.

Inspect `deletionTimestamp`, conditions, and `spec.finalizers` on the Namespace if it is Terminating. Do not remove Namespace finalizers as a first step to clear an poorly understood inventory.

### 7.2. Tracing a PVC to Its PV

~~~powershell
$pvcName = 'demo-data'
$rawClaim = kubectl --context $targetContext -n $targetNamespace get pvc $pvcName -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read PVC' }

$claim = $rawClaim | ConvertFrom-Json
$pvName = $claim.spec.volumeName
if (-not $pvName) { throw 'PVC has no volumeName yet; check Pending/binding first' }

$rawVolume = kubectl --context $targetContext get pv $pvName -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read bound PV' }

$volume = $rawVolume | ConvertFrom-Json
[PSCustomObject]@{
    Namespace = $claim.metadata.namespace
    PVC = $claim.metadata.name
    PVC_UID = $claim.metadata.uid
    PVC_Phase = $claim.status.phase
    PVC_DeletionTimestamp = $claim.metadata.deletionTimestamp
    PV = $volume.metadata.name
    PV_UID = $volume.metadata.uid
    ClaimRefUID = $volume.spec.claimRef.uid
    ReclaimPolicy = $volume.spec.persistentVolumeReclaimPolicy
    StorageClass = $claim.spec.storageClassName
    CSIDriver = $volume.spec.csi.driver
    VolumeHandle = $volume.spec.csi.volumeHandle
    PVC_Finalizers = @($claim.metadata.finalizers) -join ','
    PV_Finalizers = @($volume.metadata.finalizers) -join ','
}

if ($volume.spec.claimRef.uid -ne $claim.metadata.uid) {
    throw 'ClaimRef UID does not match PVC; investigate before changes'
}
~~~

Non-CSI PVs may lack `spec.csi`; follow the actual volume type rather than concluding a missing handle means no storage.

Inspect the named StorageClass if the PVC specifies one, plus controllers/workloads referencing the claim. For PVCs without a StorageClass, do not pick a default class and assume it originated the current PV.

### 7.3. Finding Pods Referencing the Claim

~~~powershell
$rawPods = kubectl --context $targetContext -n $targetNamespace get pods -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Pods' }

$podList = $rawPods | ConvertFrom-Json
$podList.items | Where-Object {
    @($_.spec.volumes | Where-Object {
        $_.persistentVolumeClaim.claimName -eq $pvcName
    }).Count -gt 0
} | ForEach-Object {
    [PSCustomObject]@{
        Pod = $_.metadata.name
        UID = $_.metadata.uid
        Node = $_.spec.nodeName
        DeletionTimestamp = $_.metadata.deletionTimestamp
        OwnerKinds = @($_.metadata.ownerReferences.kind) -join ','
        OwnerNames = @($_.metadata.ownerReferences.name) -join ','
    }
}
~~~

Zero Pods currently referencing a claim does not mean data lost value. It could belong to a scaled-down replica, a paused environment, or a dataset awaiting handover.

## 8. Lab: Proving Data Survives Pod Replacement

### 8.1. Scope and Prerequisites

The lab uses a new namespace, a new PVC, and test data. Do not delete the Namespace, PVC, or original PV to prove persistence.

Assumptions:

- Kubernetes context is `lab-k8s`.
- Argo CD context is `lab-cd`, control plane in `argocd`.
- A lab StorageClass identified by the administrator with provisioning capability.
- Lab AppProject permits the needed repository, namespace, and resource types.
- Standalone Application with no hooks, auto-sync, or Force/Replace.
- Permissions to read PV/StorageClass and exec into the lab Pod for verification.

Pick a real StorageClass after reading policy, provisioner, and binding mode. Do not invent an arbitrary StorageClass just to "make PVC Bound," because real backends depend on cluster drivers.

Create the Namespace outside the Application's workload path:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: persistent-data-lab
~~~

Apply using the lab context. Keep this namespace out of manifests that could be accidentally pruned during the exercise.

### 8.2. PVC and Deployment in Git

`persistent-demo/pvc.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-data
  namespace: persistent-data-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
spec:
  storageClassName: REPLACE_WITH_LAB_STORAGE_CLASS
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

`persistent-demo/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: persist-demo
  namespace: persistent-data-lab
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: persist-demo
  template:
    metadata:
      labels:
        app: persist-demo
    spec:
      containers:
        - name: writer
          image: busybox:1.37.0
          command:
            - sh
            - -c
            - |
              set -eu
              if [ ! -f /data/marker.txt ]; then
                date -u > /data/marker.txt
                sync
              fi
              while true; do sleep 3600; done
          readinessProbe:
            exec:
              command: ["sh", "-c", "test -s /data/marker.txt"]
            initialDelaySeconds: 1
            periodSeconds: 2
          volumeMounts:
            - name: data
              mountPath: /data
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: demo-data
~~~

Image and size are chosen for the lab example. If your environment uses an internal registry or approved image, substitute one containing `sh`, `date`, `sync`, and `sha256sum`.

The Deployment writes the marker only if absent. It does not overwrite the marker when the Pod restarts. A static marker rewritten on every startup would create a false positive that old data survived.

Do not put the PVC in a wave requiring `Bound` before creating the Deployment when using `WaitForFirstConsumer`. A consumer may need to exist for provisioning/binding to proceed. Keep both resources in the default wave in the lab and observe storage mechanics.

Commit/push, record full SHA, and create an Application pointing to `persistent-demo` with destination `persistent-data-lab`. Example:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: persistent-demo
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/YOUR_ORG/argocd-learning.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: persistent-demo
  destination:
    server: https://kubernetes.default.svc
    namespace: persistent-data-lab
~~~

Use `default` only if the lab AppProject permits it; substitute the authorized project for your environment.

### 8.3. Sync and Capture Initial Evidence

~~~powershell
argocd app sync persistent-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Lab sync failed' }

kubectl --context lab-k8s -n persistent-data-lab rollout status deployment/persist-demo --timeout=120s
if ($LASTEXITCODE -ne 0) { throw 'Deployment not ready; inspect Pod/PVC events' }
~~~

Use section 7 inventory commands to capture PVC UID, PV UID, claimRef UID, reclaim policy, and backend. Read the Pod:

~~~powershell
$rawBeforePods = kubectl --context lab-k8s -n persistent-data-lab get pods -l app=persist-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read lab Pod' }

$beforePods = $rawBeforePods | ConvertFrom-Json
$activeBefore = @($beforePods.items | Where-Object { -not $_.metadata.deletionTimestamp })
if ($activeBefore.Count -ne 1) { throw 'Lab requires exactly one active Pod' }

$podNameBefore = $activeBefore[0].metadata.name
$podUidBefore = $activeBefore[0].metadata.uid

$hashBefore = kubectl --context lab-k8s -n persistent-data-lab exec $podNameBefore -- sha256sum /data/marker.txt
if ($LASTEXITCODE -ne 0) { throw 'Failed to read marker hash' }

$hashBefore
kubectl --context lab-k8s -n persistent-data-lab exec $podNameBefore -- cat /data/marker.txt
if ($LASTEXITCODE -ne 0) { throw 'Failed to read marker' }
~~~

Keep the hash and inventory in your session/lab log. Hashing the marker proves integrity for the test file, not a full filesystem verification.

### 8.4. Replace Only the Pod

~~~powershell
kubectl --context lab-k8s -n persistent-data-lab delete pod $podNameBefore --wait=true --timeout=90s
if ($LASTEXITCODE -ne 0) { throw 'Old Pod did not finish deleting; check before proceeding' }

kubectl --context lab-k8s -n persistent-data-lab rollout status deployment/persist-demo --timeout=120s
if ($LASTEXITCODE -ne 0) { throw 'Deployment failed to recover' }
~~~

This is a lab Pod disruption. The Kubernetes controller creates a replacement Pod; no Git revision change or self-heal is needed to recreate a Deployment-managed Pod.

Read again:

~~~powershell
$rawAfterPods = kubectl --context lab-k8s -n persistent-data-lab get pods -l app=persist-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read replacement Pod' }

$afterPods = $rawAfterPods | ConvertFrom-Json
$activeAfter = @($afterPods.items | Where-Object { -not $_.metadata.deletionTimestamp })
if ($activeAfter.Count -ne 1) { throw 'Replacement Pod not yet singular' }

$podNameAfter = $activeAfter[0].metadata.name
if ($activeAfter[0].metadata.uid -eq $podUidBefore) { throw 'Pod replacement not yet proven' }

kubectl --context lab-k8s -n persistent-data-lab wait --for=condition=Ready pod/$podNameAfter --timeout=120s
if ($LASTEXITCODE -ne 0) { throw 'New Pod not Ready' }

$hashAfter = kubectl --context lab-k8s -n persistent-data-lab exec $podNameAfter -- sha256sum /data/marker.txt
if ($LASTEXITCODE -ne 0) { throw 'Failed to read marker from new Pod' }

if (($hashAfter -join '').Trim() -ne ($hashBefore -join '').Trim()) {
    throw 'Marker hash changed; investigate mount path and contents'
}
~~~

Re-read PVC/PV using section 7 and compare against baseline. Expected results:

- Pod UID changed.
- PVC UID and bound PV remain identical to before.
- Marker has the same hash and content.
- No unintended deletion timestamp appeared on PVC/PV.

This confirms test data survives Pod replacement in this lab setup. It does not prove recoverability from backend loss, namespace loss, or data corruption.

## 9. Testing Isolated Restore If the Environment Has CSI Snapshots

This section applies only if the cluster already has snapshot APIs/controllers and a supporting driver. If absent, note "snapshot restore not verified"; do not substitute deleting the original PVC to gamble on recovery.

The lab dataset is currently a write-once marker file. That is simpler than a database with active transactions. Do not treat the marker snapshot workflow as general proof of database consistency.

### 9.1. Create a Snapshot of the Lab Volume

Check VolumeSnapshotClasses and select one with the matching driver and known deletion policy. Example:

~~~yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: demo-data-checkpoint
  namespace: persistent-data-lab
spec:
  volumeSnapshotClassName: REPLACE_WITH_LAB_SNAPSHOT_CLASS
  source:
    persistentVolumeClaimName: demo-data
~~~

Apply the manifest using the lab context. Read the snapshot:

~~~powershell
kubectl --context lab-k8s -n persistent-data-lab get volumesnapshot demo-data-checkpoint -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to read VolumeSnapshot' }
~~~

Wait and confirm `status.readyToUse`, bound content, and zero errors. Then inspect VolumeSnapshotContent and its deletion policy. Do not treat a newly created snapshot object that is not yet ready as an available restore point.

### 9.2. Restore to a New PVC

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-data-restore-check
  namespace: persistent-data-lab
spec:
  storageClassName: REPLACE_WITH_COMPATIBLE_LAB_STORAGE_CLASS
  dataSource:
    name: demo-data-checkpoint
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

Size must meet snapshot/driver restore requirements, no smaller than the source request. The class must be compatible in driver, mode, and topology; do not choose a class solely by similar name.

Mount the new PVC with an inspection Pod that does not write an initialization marker:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restore-check
  namespace: persistent-data-lab
spec:
  restartPolicy: Never
  containers:
    - name: reader
      image: busybox:1.37.0
      command:
        - sh
        - -c
        - |
          set -eu
          test -s /restore/marker.txt
          cat /restore/marker.txt
          sha256sum /restore/marker.txt
      volumeMounts:
        - name: restored
          mountPath: /restore
          readOnly: true
  volumes:
    - name: restored
      persistentVolumeClaim:
        claimName: demo-data-restore-check
~~~

Apply both the PVC and Pod. With wait-for-consumer binding modes, this Pod acts as the consumer enabling binding to progress. Check Pod status and logs; hash must match the source file. Do not modify source data during verification.

Restore evidence to record:

| Data Item | Value to Record |
| --- | --- |
| Snapshot | Name/UID, timestamp, content, driver |
| Source | Original PVC/PV/backend |
| Target | New PVC/PV/backend |
| Content | Marker and compared hash |
| Duration | Time until data became readable |
| Limitations | Single test file only, not a database |
| Cleanup | Which snapshots/PVCs/volumes are kept or deleted post-lab |

Clean up test resources according to the inspected policies. Do not automatically delete the original namespace as a final step without deciding what happens to remaining data and snapshots.

## 10. Evaluating Common Changes

| Change | What Must Be Assessed First |
| --- | --- |
| Helm chart upgrade | Do rendered manifests rename PVCs/StatefulSets, change existingClaim, hooks, or retention? |
| Changing releaseName or fullnameOverride | Will resources be treated as new; will old claims become extraneous? |
| Changing destination namespace | Data transfer plan, Secrets/identities, writers, and cutover |
| Scaling StatefulSet down | `whenScaled`, owner references, and PV reclaim policy |
| Deleting StatefulSet | `whenDeleted` and claims generated by templates/operators |
| Cascade-deleting Application | Directly managed resources, Delete options, Namespace, and other teams' resources |
| Non-cascade-deleting Application | Who takes over workload/storage, leftover tracking, and retention costs/assets |
| Force/Replace to fix immutable field | Which objects get recreated and which volumes get re-provisioned |
| Reverting revision after migration | Schema/data compatibility and separate recovery capability |
| Changing StorageClass/capacity | Driver support, immutable fields, migration, expansion, and topology |
| Changing target cluster | Storage availability in new cluster, backup/restore, and decryption keys |
| Cleaning preview namespace | Any retained data, same-namespace snapshots, or external resources needing cleanup? |

A small name change can affect storage far more than a major image change. Use rendered resource coordinates and live links for assessment rather than counting changed YAML lines.

## 11. Signs Warranting Further Investigation

**New PVC Bound, yet app "lost data."**

Compare namespace, PVC UID, `volumeName`, PV UID, and backend against baseline. The app may be using a new volume or a different mount path. Do not re-run data initialization jobs before understanding the cause.

**PVC/PV stuck in Terminating.**

Inspect finalizers, workloads using it, owner references, and storage controller logs. The wait state may be coordinating unmount/cleanup. Removing finalizers does not restore data and may skip required work.

**`Retain` PV remains, yet new claim does not bind.**

Retain is not an auto-recovery mechanism. Inspect `claimRef` UID, class, capacity, mode, topology, and storage admin reuse runbooks. Do not randomly clear `claimRef` just to turn UI green.

**PVC Pending on a `WaitForFirstConsumer` class.**

Check whether a matching consumer exists and whether the scheduler can select a node. If wave ordering waits for PVC Bound before creating the consumer, fix deployment ordering instead of changing reclaim policy.

**Snapshot ready, yet restore Pod cannot read data.**

Inspect driver/class/topology, volume mode, size, access permissions, and mount errors. For application data, verify consistency and software version reading the data.

**Application deleted, yet volume still exists.**

Cross-check non-cascade intent, `Delete=false`, `Retain`, operator policies, and snapshots. This may be planned retention or leftovers needing handling; assign a clear owner in either case.

## 12. Self-Check and Completion Criteria

**Is protecting a PVC with `Delete=false` enough to delete the Namespace containing it?**

No. That annotation does not block every deletion path, especially namespace cleanup. Evaluate the Namespace and PV reclaim policy alongside Argo CD policies.

**Does `Retain` reclaim policy replace backups?**

No. It can keep the volume after claim deletion, yet it creates no copy of data and does not protect against bad writes or backend failures.

**Does the marker surviving Pod replacement prove backups can restore?**

No. That proves persistence across a Pod lifecycle. Restoring into a new volume and verifying data is a separate test.

**Does changing namespace while keeping the same PVC name reuse existing data?**

You cannot assume so. PVCs are namespaced; a same-named claim in a new namespace is a different object and may provision a new volume.

**Does deleting a StatefulSet always keep all PVCs?**

Do not rely on that assumption. Check retention policies, owner references, operator handling, and the actual Kubernetes version.

**Does a Git revert after a schema-upgrade hook restore old data?**

Not automatically. Configuration, schema, and data content have distinct lifecycles; separate compatibility or recovery plans are required.

You complete this lesson when you can assemble a change record with sufficient evidence:

- Namespace owner and resource scope are clear.
- Each critical dataset is traced from workload to PVC/PV/backend.
- Deletion paths, reclaim policies, and live retention policies are verified.
- Rendered manifests are compared at a specific revision, including name changes and claim generators.
- Backup/restore has recorded results, timestamps, and limitations.
- Writer/cutover/recovery plans fit real data needs.
- Someone is assigned to take over retained volumes, snapshots, and resources.
- The lab distinguishes persistence across Pod replacement from restore into a new volume.

Data-aware lifecycle evaluation begins by tracing real storage links and ends by verifying usable data. Git holds desired configuration; keeping and recovering data requires evidence across Kubernetes, storage backends, and applications.
