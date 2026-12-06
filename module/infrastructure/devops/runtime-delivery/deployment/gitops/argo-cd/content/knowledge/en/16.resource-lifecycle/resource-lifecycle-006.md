# Managing Resources Finalizer and Cascading Deletion

## Objective and Context

In GitOps, deleting an Application is a decision about the application's lifecycle. Sometimes you want to clean up all workloads; other times you only want Argo CD to stop managing them and keep resources for handover. These two goals lead to different deletion approaches.

This lesson belongs to the resource lifecycle section of DEVOPS_ARGO_CD. It focuses on Application finalizers, cascading deletion, retained resources, and investigating an Application stuck pending deletion. You will practice on ConfigMaps in a dedicated lab namespace, then connect this to ApplicationSet, App of Apps, and stateful resources.

After this lesson, you should be able to explain:

- Who performs cleanup when an Application has a resources finalizer.
- How foreground, background, and non-cascading differ.
- Why `Terminating` does not equate to a broken controller.
- When to restore the controller/access permissions versus when to consider manual finalizer removal.
- Why deleting an Application, pruning during sync, and deleting a Namespace are operations with different scopes.

## 1. A Finalizer Is a Deletion Completion Condition

A finalizer lives in `metadata.finalizers`. It is a lock allowing a controller to recognize cleanup responsibility, not code executed directly by the API server.

Upon receiving a delete request for an object with finalizers, Kubernetes sets `metadata.deletionTimestamp` and retains the object until all finalizers are handled. The responsible controller finishes its work and removes its lock. Once a deletion request has started, you cannot add new finalizers or clear the deletion timestamp to "undelete" that object. [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Example Application metadata snippet:

~~~yaml
metadata:
  name: lifecycle-demo
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
~~~

The finalizer on the Application instructs Argo CD to handle the lifecycle of resources managed by the Application before completing cascade deletion. It does not mean Kubernetes natively understands the relationship between an Application in the `argocd` namespace and every workload on the target cluster.

### 1.1. Sequence to Observe

~~~mermaid
sequenceDiagram
    participant U as Operator
    participant K as Kubernetes API
    participant A as Argo CD controller
    participant D as Target cluster API
    U->>K: DELETE Application with finalizer
    K-->>U: Delete request accepted
    K->>K: Set deletionTimestamp, retain Application
    A->>K: Observe deleting Application
    A->>D: Delete eligible resources
    D-->>A: Resource and cleanup status
    A->>K: Remove resources finalizer once work completes
    K->>K: Complete deletion when no finalizers remain
~~~

The diagram illustrates roles, not a guarantee that every API call runs exactly once or within a fixed interval. If another finalizer remains on the Application, Argo CD removing its resources finalizer is not enough for the object to vanish.

### 1.2. A Finalizer Is Not a Permanent Retention Mechanism

An object with a finalizer may have already received a delete command and started cleanup. Finalizers delay the completion point; they do not guarantee all workloads continue running as before.

Do not equate:

~~~text
Application still present in API
        with
No resources have been deleted yet
~~~

An Application in `Terminating` state might have already deleted its Service and Deployment while waiting for a custom resource to finish cleanup. Removing the Application's finalizer at that moment will not automatically restore already-lost resources.

## 2. Two Layers of Cascading Deletion

Distinguish cleanup orchestrated by Argo CD from garbage collection orchestrated by Kubernetes.

| Layer | Primary Basis | Example |
| --- | --- | --- |
| Argo CD | Application tracking and resources finalizer | Deleting Application triggers deletion requests for managed Deployments on target cluster |
| Kubernetes garbage collector | `metadata.ownerReferences` and propagation policy | Deleting Deployment triggers cleanup of dependent ReplicaSets and Pods |

The Application may live on a management cluster while workloads live on another cluster. Even within a single cluster, cross-namespace owner references are restricted. Therefore, not every Deployment distributed by Argo CD can be treated as a direct Kubernetes dependent of the Application.

Kubernetes uses owner references to handle owner/dependent relationships. Foreground retains the owner while cleaning up dependents capable of blocking deletion; background lets dependent cleanup proceed after the owner is removed. Finalizers and garbage collector visibility still have an impact. [Kubernetes Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

### 2.1. Argo CD Foreground

Common finalizer:

~~~yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
~~~

When cascading, Argo CD issues resource delete requests with foreground propagation per the corresponding configuration. For a Deployment, you must also consider ReplicaSets, Pods, and finalizers along the dependency chain.

This is suitable when you want to track cleanup before the Application's lifecycle ends. However, foreground does not turn the workflow into an atomic transaction: some resources can still be deleted before others encounter errors.

### 2.2. Argo CD Background

Finalizer variant:

~~~yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io/background
~~~

This variant requests background propagation when Argo CD deletes resources. Dependent cleanup may continue after the corresponding owner is gone. Do not use the moment the Application vanishes as proof that every Pod, volume, or external infrastructure component has been cleaned up.

Background also does not bypass finalizers on resources. In the referenced controller code, Argo CD selects the propagation policy and still watches resources in the cleanup scope; a resource pending deletion can keep the process from finishing. Therefore, do not promise "choosing background always makes the Application disappear immediately." When concluding for a specific release, check the code/tag and live state. [finalizeApplicationDeletion source](https://github.com/argoproj/argo-cd/blob/master/controller/appcontroller.go).

Pick only one suitable resources finalizer style on an Application. Do not place both foreground and background keys expecting them to form two ordered cleanup steps.

### 2.3. Non-Cascading: Delete Application, Keep Resources

Non-cascading deletion is used when you intentionally retain distributed resources. Argo CD removes the corresponding resources finalizer before deleting the Application.

Official documentation clearly separates cascade and non-cascade; the CLI offers `--cascade=false` to keep resources and `--propagation-policy foreground|background` for cascade. [Argo CD App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Keeping resources means they remain on the target cluster, while the deleted Application stops reconciling them. Kubernetes controllers such as the Deployment controller continue functioning. Another Argo CD instance, another Application, or another pipeline can still affect them if configured and authorized to do so.

Non-cascade does not automatically create a new GitOps owner. Tracking annotations may remain on resources. Before handover, establish an inventory, a desired-state source, and an accountable recipient; do not assume resources are "completely freed" just because the Application is gone.

## 3. Deletion Method Must Express Exact Intent

Examples use Argo CD CLI context `lab-cd` and an Application in namespace `argocd`. These are illustrative names to replace with your actual environment.

### 3.1. Delete Application Along with Cleanup-Eligible Resources

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=true --propagation-policy foreground
~~~

If background was chosen in the plan:

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=true --propagation-policy background
~~~

These two commands are alternatives, not both to be run for comparison on the same deletion. Current CLI defaults cascade to true; writing it explicitly helps readers see the intent. `--wait` waits for the Application to be deleted, while `--yes` skips CLI confirmation prompts. Check `argocd app delete --help` for your running version. [argocd app delete reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

A successful response to the delete request does not guarantee cleanup is finished. Afterward, inspect the Application and resources on the target cluster.

### 3.2. Delete Application and Keep Resources

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=false
~~~

Do not combine `--cascade=false` with `--propagation-policy`. Do not run a non-cascade command as an attempt to "cancel" an already-started cascade: resources that already received delete requests may continue being deleted.

The Argo CD API adjusts resources finalizers before issuing Application deletion. Other finalizers managed by other controllers are separate responsibilities; non-cascade does not mean stripping every finalizer from every system. [Application deletion API source](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go).

### 3.3. Deleting via kubectl Differs from Deleting via Argo CD API

~~~powershell
kubectl --context lab-k8s -n argocd delete application lifecycle-demo
~~~

This command sends the delete directly to Kubernetes. It does not select and adjust resources finalizers for you like the Argo CD CLI does.

| Application Metadata Before kubectl delete | Expected Behavior |
| --- | --- |
| Has resources finalizer | Argo CD may proceed with cascading cleanup |
| Lacks resources finalizer | No cleanup requested via resources finalizer; distributed resources usually stay unless deleted by another mechanism |
| Has other finalizers | Object may still wait on controllers owning those finalizers |
| Already has deletionTimestamp | Deletion already began; cannot add new finalizers to alter the original plan |

Before using `kubectl`, inspect live finalizers. To add a resources finalizer, do so in the declarative source before starting deletion and confirm the live object received it.

A merge patch replacing the entire `metadata.finalizers` list overwrites the whole array. For example, "patching finalizers to null" can strip locks belonging to other controllers. That is not a default troubleshooting step.

### 3.4. Kubernetes --cascade=orphan Does Not Disable Argo CD Finalizers

`kubectl delete ... --cascade=orphan` controls garbage collection based on owner references. It does not automatically remove `resources-finalizer.argocd.argoproj.io`.

If the Application still carries a resources finalizer, Argo CD can still execute its cleanup. Therefore, do not use the following command as a substitute for Argo CD non-cascade:

~~~text
kubectl delete application ... --cascade=orphan
~~~

To keep resources, design removal of the resources finalizer at the right control layer and verify the result, rather than inferring from the `orphan` flag name.

## 4. Separating Application Deletion, Pruning, and Data Preservation

| Goal | Relevant Mechanism | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| Delete resource removed from Git during sync | Prune and prune sync options | Retention policy upon Application deletion |
| Delete Application along with resources | Resources finalizer and cascade | Cleanup of all off-Kubernetes infrastructure or historical resources |
| Delete Application but keep workloads | Non-cascade | Handing over ownership to another controller |
| Keep one resource during Application deletion | `Delete=false` on resource | Protection against direct deletion or deletion via Namespace/owner |
| Keep object from being pruned | `Prune=false` | Keeping it upon Application deletion |
| Wait for confirmation before resource cleanup | `Delete=confirm` | Data backup or restricted API permissions |

Example ConfigMap to retain on Application deletion:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-config
  namespace: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
data:
  retention: keep-after-application-delete
~~~

`Delete=false` and `Prune=false` serve two different moments. If policy requires both, declare both together in the annotation and test behavior accordingly. For `Delete=confirm`, Argo CD has a deletion confirmation workflow; missing approval may be why cleanup is waiting, rather than a connection error. [Delete and prune Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Options must exist on the live resource when the controller evaluates deletion. Adding `Delete=false` in Git without syncing successfully first and then deleting the Application does not prove the retention policy took effect.

### 4.1. Namespaces and Owners Can Create Other Deletion Paths

Suppose a PVC has `Delete=false`, yet the Namespace containing the PVC is also deleted. The Argo CD annotation does not stop the namespace controller from processing resources inside the Namespace.

Similarly, if a custom controller or Kubernetes garbage collector deletes a resource via an owner relationship, `Delete=false` is not a cluster-wide enforcement rule. Identify every relevant deletion path, not just direct Argo CD operations.

In shared namespaces, assign a clear owner for the Namespace. Do not put a shared Namespace inside an Application and treat annotations on individual child resources as comprehensive preservation.

### 4.2. Data Has Its Own Lifecycle

For PVCs/PVs, database operators, LoadBalancer Services, or custom resources provisioning off-cluster infrastructure, check:

- Which controller handles finalizers and cleanup.
- Whether data or external assets get deleted alongside the resource.
- Reclaim/retention policies of the involved systems.
- How well backup/restore has been verified.
- Who takes over intentionally retained resources.

Do not conclude "Application deleted successfully so data is cleanly wiped," nor conclude "PVC remains so data is definitely safe." Those claims require evidence from the specific storage layer and controller.

Argo CD's cleanup code also applies filters for certain resource types/cases and AppProject permissions. Thus "cascade" should not be interpreted as a command wiping everything that ever appeared in the repository. Actual inventories still need verification afterward.

## 5. When an Application Is Generated by Another Resource

### 5.1. ApplicationSet → Application → Resource Chain

ApplicationSet typically creates Applications with an owner reference pointing back to the ApplicationSet. If Applications carry a resources finalizer, deleting the ApplicationSet can cause Kubernetes garbage collector to delete the Applications, and Argo CD then deletes deployed resources.

Relevant setting on ApplicationSet:

~~~yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
~~~

This belongs under `ApplicationSet.spec.syncPolicy`, not `ApplicationSet.spec.template.spec.syncPolicy`. It controls retaining resources when Applications are deleted by omitting the resources finalizer via the ApplicationSet mechanism. For existing Applications, check live finalizers and version behavior before deleting; do not assume editing a field changed all existing CRs. [ApplicationSet Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Orphaning at the ApplicationSet layer can preserve Applications while leaving resources finalizers intact on them. Deleting those Applications later can still cascade down to workloads. Separate each relationship when planning:

~~~text
ApplicationSet deleted
    └─ Are Applications deleted via ownerReference?
        └─ If yes, what do each Application's resources finalizers require?
            └─ What finalizers/owners/retention exist on target resources?
~~~

Policies restricting ApplicationSet from updating or deleting Applications should not be treated as a substitute for all garbage collection rules when the ApplicationSet itself is deleted.

### 5.2. App of Apps and Recreated Applications

A parent Application may manage child Application manifests. Removing a child from Git and pruning on the parent deletes the child Application. If the child has a resources finalizer, its deletion cascades down to workloads.

If you manually delete only the live child Application while the parent's source or an ApplicationSet still generates it, the child may be recreated. Update the authoritative source in Git or the generator before decommissioning.

Disabling auto-sync on a child Application does not disable its resources finalizer. Disabling auto-sync also does not prevent an external owner from deleting the Application CR. These are distinct behaviors: updating desired state, managing child CRs, and completing deletion.

## 6. Lab on a Dedicated Namespace

### 6.1. Preparation

Lab assumptions:

- Kubernetes context `lab-k8s` points to a test cluster.
- Argo CD CLI context `lab-cd` is logged in.
- Argo CD runs in namespace `argocd`.
- Lab AppProject `default` permits this repository and destination; otherwise, use an appropriately authorized lab AppProject.
- Standalone Application, not recreated by an ApplicationSet or parent Application.
- No hooks, auto-sync, or recreate sync options on the lab Application.
- Usable Git repository; URL and commit SHA will be replaced with real values.

Run the deletion commands below only inside a dedicated lab namespace containing no real data. Command snippets are exercise material; they are not commands to run on user-facing systems.

Create `lab-namespace.yaml`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lifecycle-lab
~~~

~~~powershell
kubectl --context lab-k8s apply -f lab-namespace.yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to create lab namespace' }
~~~

This Namespace is managed by the lab setup, outside the workload Git path, to prevent Namespace deletion from interfering with ConfigMap retention tests.

### 6.2. Create Two ConfigMaps in Git

`lifecycle-demo/ordinary.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ordinary-config
  namespace: lifecycle-lab
data:
  purpose: delete-with-application
~~~

`lifecycle-demo/retained.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-config
  namespace: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
data:
  purpose: retain-after-application-delete
~~~

Commit, push, and record the full SHA.

Create the Application, substituting repository URL and SHA:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: lifecycle-demo
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: default
  source:
    repoURL: https://github.com/YOUR_ORG/argocd-learning.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: lifecycle-demo
  destination:
    server: https://kubernetes.default.svc
    namespace: lifecycle-lab
~~~

Save the Application in an administrative file `lifecycle-application.yaml` outside the workload path. Apply and sync:

~~~powershell
kubectl --context lab-k8s apply -f lifecycle-application.yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to create lab Application' }

argocd app sync lifecycle-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Lab sync failed' }
~~~

Inspect the Application's finalizer and the `Delete=false` annotation on `retained-config`. Do not use local file contents as evidence in place of live metadata.

### 6.3. Capture Baseline Using UIDs

~~~powershell
$rawMaps = kubectl --context lab-k8s -n lifecycle-lab get configmaps ordinary-config retained-config -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read baseline ConfigMaps' }

$baselineMaps = $rawMaps | ConvertFrom-Json
$baseline = @(
    $baselineMaps.items | ForEach-Object {
        [PSCustomObject]@{
            Name = $_.metadata.name
            UID = $_.metadata.uid
            Finalizers = @($_.metadata.finalizers) -join ','
            DeleteOptions = $_.metadata.annotations.'argocd.argoproj.io/sync-options'
        }
    }
)
$baseline | Format-Table -AutoSize
if ($baseline.Count -ne 2) { throw 'Lab does not yet have both ConfigMaps' }

$ordinaryUid = ($baseline | Where-Object { $_.Name -eq 'ordinary-config' }).UID
$retainedUid = ($baseline | Where-Object { $_.Name -eq 'retained-config' }).UID
~~~

UID proves an object is still the same original instance, not just a newly recreated resource with the same name.

### 6.4. Scenario A: Keep Both Resources via Non-Cascade

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=false
if ($LASTEXITCODE -ne 0) { throw 'Non-cascade request failed' }
~~~

Once the Application is deleted, verify using `--ignore-not-found`:

~~~powershell
$appRemaining = kubectl --context lab-k8s -n argocd get application lifecycle-demo --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Failed to check Application' }
if ($appRemaining) { throw 'Application still exists; check deletionTimestamp and finalizer' }

$rawKept = kubectl --context lab-k8s -n lifecycle-lab get configmaps ordinary-config retained-config -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read resources after non-cascade' }

$kept = $rawKept | ConvertFrom-Json
if (($kept.items | Where-Object { $_.metadata.name -eq 'ordinary-config' }).metadata.uid -ne $ordinaryUid) {
    throw 'ordinary-config no longer has the original UID'
}
if (($kept.items | Where-Object { $_.metadata.name -eq 'retained-config' }).metadata.uid -ne $retainedUid) {
    throw 'retained-config no longer has the original UID'
}
~~~

Expect the Application to be gone and both ConfigMaps to retain their original UIDs. `ordinary-config` stays because of non-cascade, even though it lacks `Delete=false`. The survival of `retained-config` in this scenario does not separately prove `Delete=false` works; Scenario B is needed for that.

If the Application does not vanish immediately, read its status rather than assuming the first command completed the whole lifecycle. Do not send another cascade command just to "push it through."

### 6.5. Scenario B: Cascade and Retain One Resource with Delete=false

Recreate the Application from the same file, sync the same revision, and re-check metadata. This is a new Application CR, while the ConfigMaps are adopted from the existing live state in the lab. No other Application manages these objects.

~~~powershell
kubectl --context lab-k8s apply -f lifecycle-application.yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to recreate lab Application' }

argocd app sync lifecycle-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Failed to re-sync lab' }
~~~

Verify `retained-config` still carries `Delete=false`, then request foreground cascade:

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=true --propagation-policy foreground
if ($LASTEXITCODE -ne 0) { throw 'Cascade request failed' }
~~~

Observe until the Application is deleted. If it remains, inspect `deletionTimestamp`, finalizer, and error conditions; do not ignore a pending state.

Verify results:

~~~powershell
$ordinaryRemaining = kubectl --context lab-k8s -n lifecycle-lab get configmap ordinary-config --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Failed to check ordinary-config' }
if ($ordinaryRemaining) { throw 'ordinary-config still exists; cleanup has not finished as expected' }

$rawRetained = kubectl --context lab-k8s -n lifecycle-lab get configmap retained-config -o json
if ($LASTEXITCODE -ne 0) { throw 'retained-config is gone or unreadable' }

$retained = $rawRetained | ConvertFrom-Json
if ($retained.metadata.uid -ne $retainedUid) { throw 'retained-config UID changed' }
if ($retained.metadata.deletionTimestamp) { throw 'retained-config also received delete' }
~~~

Expectations:

| Object | After Foreground Cascade |
| --- | --- |
| Application `lifecycle-demo` | Deleted after cleanup completes |
| ConfigMap `ordinary-config` | Deleted |
| ConfigMap `retained-config` | Remains, same baseline UID, no deletionTimestamp |
| Namespace `lifecycle-lab` | Remains because not owned by Application |

This test avoids PVCs so storage protection and reclaim policies do not complicate observing basic finalizers.

### 6.6. Scenario C: Create an Intentional Blocking Finalizer

This part uses only the lab ConfigMap and a known dummy lock. Do not use this procedure to strip finalizers from real operators or storage.

Edit `ordinary.yaml` in Git:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ordinary-config
  namespace: lifecycle-lab
  finalizers:
    - learning.example.com/hold
data:
  purpose: observe-pending-deletion
~~~

The dummy lock has no cleanup controller. It intentionally holds the ConfigMap in pending deletion so you can observe the mechanism.

Commit/push, update the SHA in the lab Application file, recreate the Application, and sync. Confirm the `learning.example.com/hold` finalizer exists on the live ConfigMap before deleting the Application.

Request foreground cascade as in Scenario B, omitting `--wait` here so you can observe:

~~~powershell
argocd app delete lifecycle-demo --argocd-context lab-cd --app-namespace argocd --cascade=true --propagation-policy foreground
if ($LASTEXITCODE -ne 0) { throw 'Failed to submit lab delete request' }

kubectl --context lab-k8s -n argocd get application lifecycle-demo -o yaml
kubectl --context lab-k8s -n lifecycle-lab get configmap ordinary-config -o yaml
~~~

Once the controller processes the request, expect:

- The Application has `metadata.deletionTimestamp` and still retains its resources finalizer.
- `ordinary-config` has `metadata.deletionTimestamp` and still retains `learning.example.com/hold`.
- `retained-config` stays preserved under `Delete=false`.
- No controller automatically removes the dummy lock; waiting longer will not resolve the cause.

This illustrates an Application waiting on a resource cleanup condition, not because Argo CD needs a restart.

### 6.7. Release Only the Dummy Lock in the Lab

Because this lock was placed by the exercise itself with no external cleanup behind it, you can intentionally remove just that lock to finish the lab.

Re-read the object and construct a conditional JSON Patch:

~~~powershell
$rawBlocked = kubectl --context lab-k8s -n lifecycle-lab get configmap ordinary-config -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read waiting ConfigMap' }

$blocked = $rawBlocked | ConvertFrom-Json
if (-not $blocked.metadata.deletionTimestamp) { throw 'ConfigMap is not in pending deletion state yet' }

$finalizers = @($blocked.metadata.finalizers)
$holdIndex = [Array]::IndexOf($finalizers, 'learning.example.com/hold')
if ($holdIndex -lt 0) { throw 'Expected lab hold lock not found' }

$patch = @(
    @{ op = 'test'; path = '/metadata/uid'; value = $blocked.metadata.uid }
    @{ op = 'test'; path = '/metadata/resourceVersion'; value = $blocked.metadata.resourceVersion }
    @{ op = 'test'; path = "/metadata/finalizers/$holdIndex"; value = 'learning.example.com/hold' }
    @{ op = 'remove'; path = "/metadata/finalizers/$holdIndex" }
)

$patchJson = ConvertTo-Json -InputObject $patch -Depth 6
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location) 'release-lab-hold.json'),
    $patchJson,
    (New-Object System.Text.UTF8Encoding($false))
)

kubectl --context lab-k8s -n lifecycle-lab patch configmap ordinary-config --type json --patch-file release-lab-hold.json
if ($LASTEXITCODE -ne 0) {
    throw 'Patch not applied; re-read object and check changes before retrying'
}
~~~

The patch targets only the dummy lock and checks UID/resourceVersion to avoid modifying a different object or version from what was just read. Concurrent changes can cause the patch to fail; that is a signal to re-inspect, not a reason to swap to `finalizers: null`.

Once the dummy lock is removed, the ConfigMap with a deletion timestamp is deleted; the Application can proceed to finish cleanup. Verify both with `get --ignore-not-found`, and confirm `retained-config` still keeps its UID.

At the end of the lab, remove the dummy lock from Git and handle the intentionally retained resource per plan. Only delete the Namespace after inventorying every object inside it; deleting the Namespace earlier defeats the retention test.

## 7. Investigating an Application Stuck in Terminating

### 7.1. Capture State Before Making Changes

Example reading the Application:

~~~powershell
$rawApp = kubectl --context lab-k8s -n argocd get application lifecycle-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application' }

$app = $rawApp | ConvertFrom-Json
[PSCustomObject]@{
    Name = $app.metadata.name
    UID = $app.metadata.uid
    DeletionTimestamp = $app.metadata.deletionTimestamp
    Finalizers = @($app.metadata.finalizers) -join ','
    Project = $app.spec.project
    DestinationServer = $app.spec.destination.server
    DestinationNamespace = $app.spec.destination.namespace
}
$app.status.conditions | Format-Table type, message -Wrap
~~~

Inspect remaining resources on the target cluster and record:

- Coordinates, UID, deletion timestamp, finalizers.
- Owner references and dependent resources.
- Relevant tracking/Application/installation metadata.
- Retention or confirmation annotations.
- API errors and logs from the responsible controller.

`kubectl get all` is not a complete inventory: it omits many ConfigMaps, Secrets, PVCs, and custom resources. Use the inventory captured prior to the operation along with the set of resources managed by the Application, then query any missing types.

### 7.2. Layered Diagnosis

| Observation | Possibilities to Check | Way Forward |
| --- | --- | --- |
| Application has deletionTimestamp but controller does not process it | Controller not running, not watching right namespace, overloaded, or erroring | Restore controller/watch scope and inspect logs |
| Target cluster connection failure | Endpoint, network, TLS, credentials | Fix access path and verify with deployment identity |
| Forbidden on list/delete | Kubernetes RBAC, credentials, impersonation if used | Restore exact needed permissions per scope |
| Resource has deletionTimestamp and its own finalizer | Operator/storage/cloud controller still cleaning up | Restore controller owning the finalizer; check off-cluster cleanup state |
| Resource requires Delete=confirm | Deletion approval workflow incomplete | Review scope and approve per version workflow |
| Resource intentionally has Delete=false | Intentional retention | Assign new owner; do not treat as garbage to delete |
| Another finalizer remains on Application | Another cleanup unfinished | Identify its controller and separate responsibility |
| New Application reappears | AppSet, parent Application, or pipeline recreating it | Fix authoritative source before deleting again |

Do not delete the cluster registration just to unstick deletion. Losing cluster info is not proof cleanup completed; some versions/code paths may skip cleanup when the destination is unreachable/missing, leaving resources behind. Read release details and live state before deciding.

Do not grant broad `cluster-admin` permissions as a first reflex. Identify whether the error is list, watch, delete, or patch on which resource type, in which cluster/namespace.

### 7.3. Manual Finalizer Removal Means Taking Over Cleanup Responsibility

Before removing a lock in a real incident, reach clear conclusions on:

1. Which controller owns the lock and what work it waits on.
2. Whether that work is complete, can be completed manually, or is accepted to be left behind.
3. Which resources or infrastructure will remain once the Application disappears.
4. Who will track and clean up leftovers.
5. Whether other GitOps agents/pipelines will recreate objects.

Prefer fixing the controller, credentials, or blocking condition so the controller finishes on its own. If metadata must be edited, target the exact object/UID and exact lock, preserving other finalizers.

In particular, removing the Application's resources finalizer is not the same as removing a target resource's finalizer. The two actions have different impacts. On a resource that already received a delete command, removing its lock may allow the object and off-cluster assets to be deleted immediately afterward.

Flags like `--force` or `--grace-period=0` are not general solutions for cleanup obligations represented by finalizers. Do not make an Application disappearing from the UI the sole criterion for "incident resolved."

## 8. Planning Verifiable Decommissioning

Before an intentional deletion, write down the desired outcome:

~~~text
Application to delete:
  name, namespace, UID, Argo CD instance

Application generator:
  standalone manifest / App of Apps / ApplicationSet / pipeline

Resources to delete:
  list of coordinates and scope

Resources to retain:
  reason, annotation/policy, receiving owner

Deletion method:
  cascade foreground / cascade background / non-cascade

Completion criteria:
  Application, resources, dependents, and external infrastructure

Leftovers:
  who handles them and how they are tracked
~~~

A generally suitable sequence:

1. Eliminate the risk of the Application being recreated by an authoritative source.
2. Capture inventory and inspect live retention/deletion policies.
3. Verify controllers and credentials needed for cleanup are operational.
4. Issue the single chosen deletion option.
5. Observe the Application and target resources, including finalizers.
6. Resolve blockers with the owning controller's team.
7. Reconcile deleted resources, retained resources, and off-cluster infrastructure.
8. Only remove unused credentials/controllers after cleanup has been verified.

Do not tear down the Argo CD controller first and then expect Application resources finalizers to be processed. When decommissioning the GitOps platform itself, keep the cleanup-executing component running until its work concludes.

A cascade operation has no automatic rollback. If workloads were deleted, recovery must rely on desired-state sources, data, and recovery runbooks; clearing a deletion timestamp is invalid.

## 9. Self-Check Questions

**An Application has a resources finalizer, but auto-sync is off. Will deleting the Application cascade?**

It can. Auto-sync governs automatic synchronization of desired state; resources finalizer governs cleanup upon Application deletion. The two mechanisms have independent purposes.

**Is `kubectl delete Application --cascade=orphan` enough to keep workloads?**

You cannot conclude that. That flag controls Kubernetes garbage collection, while the Argo CD finalizer can still trigger resource cleanup.

**Does choosing background skip finalizers on PVCs or custom resources?**

No. Background does not disable cleanup responsibilities of other controllers. You must verify actual resources and dependents, even after the Application is gone.

**If a PVC has `Prune=false`, will deleting the Application keep the PVC?**

Not necessarily. You need an Application deletion policy such as `Delete=false` or non-cascade, while also checking Namespace, owner, storage policy, and other deletion paths.

**Can an Application in `Terminating` state be returned to active status by clearing `deletionTimestamp`?**

No. Delete requests are not canceled by editing the timestamp. Cleanup must finish or be intentionally handled; recreation starts a new object lifecycle.

**Does a ConfigMap surviving non-cascade prove `Delete=false` works?**

No. Non-cascade keeps resources via the Application deletion choice. To verify per-resource retention, run a cascade test on a defined set of resources.

**Does orphan-deleting an ApplicationSet and then deleting individual Applications always keep workloads?**

No. Preserved Applications can still carry resources finalizers. Inspect and manage policies at the Application layer before deleting them.

## 10. Completion Criteria

You complete this lesson when you can:

- Read an Application's resources finalizer, deletionTimestamp, and owning source.
- Choose cascade or non-cascade according to the desired outcome.
- Distinguish resource propagation policies from removing cleanup finalizers.
- Prove in the lab via UIDs that non-cascade retains both ConfigMaps.
- Prove in the lab that cascade deletes the ordinary ConfigMap and keeps the `Delete=false` ConfigMap.
- Observe the waiting chain caused by the lab dummy lock and release only that lock.
- Formulate a blocker investigation path without wiping all finalizers.
- Inventory intentionally retained resources and assign the receiving owner.

GitOps lifecycle management requires clarity both when creating and when retiring an application. The resources finalizer links Application lifecycle to resource cleanup; the deletion method and post-deletion evidence determine whether termination matched intent.
