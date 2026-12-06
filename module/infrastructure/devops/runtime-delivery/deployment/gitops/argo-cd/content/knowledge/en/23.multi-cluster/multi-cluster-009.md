# Decommissioning a Cluster with Impact Assessment on Related Applications

Stopping management of a cluster with Argo CD changes the relationship among the GitOps system, Applications, and the target Kubernetes API. It does not necessarily delete the cluster, nor does it automatically specify whether workloads must be kept or deleted. Decide the desired outcome first, then choose the right sequence of changes.

In the **DEVOPS_ARGO_CD** module, Git stores desired state and Argo CD reconciles that state with the cluster. Consequently, removing a cluster registration can affect existing Applications, generators creating Applications, and Git sources managing the registration. A single command succeeding does not prove all dependencies have been handled.

This lesson builds an impact inventory method, three execution branches, and a lab test using dummy ConfigMaps. The names `management`, `workload-retire`, `team-a`, and URLs in this lesson are illustrative data to replace with your lab environment. Deletion commands must only be run after choosing the right branch and confirming the relevant objects belong to the test.

## 1. Choosing the right target outcome

At least four distinct requests are commonly grouped together as "remove cluster":

| Actual request | Desired outcome | Registration/credential handling |
|---|---|---|
| Pause reconciliation during maintenance | Keep Applications and workloads, able to resume later | Typically keep registration; no need to revoke credential yet |
| Hand over to another system | Workloads remain, ownership cleanly transferred | Remove old management after the new system takes the right scope |
| Clean up apps then stop managing | Planned workloads intentionally deleted/kept | Keep connectivity until required cleanup completes |
| Underlying cluster already or about to be destroyed | Data, dependencies, and management objects handled separately | Do not assume destroying infrastructure cleaned up Git sources and credentials |

If you only need a pause, deleting the Cluster Secret can trigger unwanted lifecycle changes. If you need to delete workloads, revoking permissions first can prevent finalizers from completing deletion. If you need to keep workloads, a cascading Application delete can work against your goal.

A plan should clearly state: cluster ID/name/server; managing Argo CD instance; namespaces/workloads in scope; whether to keep or delete data; receiving system if handing over; last milestone still needing old credentials; and completion verification criteria.

## 2. Understanding the impact chain from registration to workloads

```mermaid
flowchart TD
    S[Cluster Secret or registration metadata changes] --> G[Cluster generator changes parameter set]
    G --> A[ApplicationSet may add, keep, or delete Applications]
    A --> F{Does deleted Application have finalizer?}
    F -->|Yes and cascade path runs| W[Argo CD deletes managed resources]
    F -->|No or non-cascade chosen| K[Resources may remain but need a new owner]
    S --> C[Connection and cache to target API change]
    C --> H[Applications may lose diff, sync, and health capability]
```

For standalone Applications, removing a registration does not automatically delete Applications. Those objects can continue existing without a valid connection to reconcile. For an ApplicationSet using the Cluster generator, losing the Secret or no longer matching the selector can drop the Application from generator output; what happens next depends on the effective policy.

If a deleted Application carries `resources-finalizer.argocd.argoproj.io` or the `/background` variant, `application-controller` can perform cascading resource deletion. If the target API already lost connectivity or the credential was revoked, finalizer processing can get stuck.

Kubernetes on the target cluster still has its own controllers. Argo CD stopping reconciliation does not inherently stop Pods or turn off Deployment/StatefulSet self-healing. However, drift detection, Git synchronization, and lifecycle operations through Argo CD are no longer guaranteed as before.

Because different impact paths exist, never conclude "deleting a registration always keeps workloads" or "deleting a registration always deletes workloads". Evaluate based on how Applications are managed and the actual deletion configuration.

## 3. Full inventory of Applications by both name and server

An Application can reference `destination.server` or `destination.name`. Searching only for the cluster name string in one namespace can miss many objects.

Start with read permissions covering the management scope:

```bash
kubectl --context management auth can-i list applications.argoproj.io --all-namespaces
argocd cluster list
kubectl --context management get applications.argoproj.io --all-namespaces
```

If an account only sees a subset of Applications through Argo CD RBAC, an empty list does not prove zero dependencies. When Applications-in-any-namespace is enabled, check all namespaces allowed to hold Applications, not just `argocd`.

PowerShell example filtering by confirmed registration name and endpoint:

```powershell
$retiringName = 'workload-retire'
$retiringServer = 'https://api.retire.example.com:6443'
$applicationList = kubectl --context management get applications.argoproj.io `
  --all-namespaces -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read full Application list' }

$affectedApplications = @($applicationList.items | Where-Object {
  $_.spec.destination.server -eq $retiringServer -or
  $_.spec.destination.name -eq $retiringName
})

$affectedApplications | ForEach-Object {
  [pscustomobject]@{
    Namespace = $_.metadata.namespace
    Name = $_.metadata.name
    Project = $_.spec.project
    DestinationNamespace = $_.spec.destination.namespace
    Owners = (($_.metadata.ownerReferences | ForEach-Object {
      $_.kind + '/' + $_.name
    }) -join ',')
    Finalizers = ($_.metadata.finalizers -join ',')
    DeletingSince = $_.metadata.deletionTimestamp
    OperationPhase = $_.status.operationState.phase
  }
} | Format-Table -AutoSize
```

This is the starting point for live inventory. Expand the name/server list if the same infrastructure has multiple registrations, aliases, or project-scoped registrations. Also check desired sources: an ApplicationSet or pipeline that has not generated an Application today can still recreate one tomorrow.

Do not print Cluster Secret credentials into inventory reports. Secret name, namespace, classification labels, and owning source are normally sufficient for initial impact assessment.

## 4. Finding owning sources and sources that can recreate objects

For each Application, know what controls its existence:

| Owning source | What to check when decommissioning |
|---|---|
| ApplicationSet Cluster generator | Selector, Secret labels, Application retention/deletion policy |
| ApplicationSet List/Git generator | Element or config file still referencing the cluster |
| App of Apps | Child Application manifests and parent prune/finalizer flow |
| Standalone declarative Application in Git | Whether the file is still applied by any management flow |
| CLI or pipeline | Whether scheduled jobs, bootstraps, or scripts recreate it |
| Cluster Secret management system | Whether Git, secret controller, or infra tooling restores the registration |

`ownerReferences` pointing to an ApplicationSet is useful evidence, yet absence of an owner reference does not mean there is no managing source. App of Apps and GitOps tools can use tracking metadata or Git sources differently.

Inspect the relevant ApplicationSets and parent Applications by identified names. Also find the cluster registration source: if the Secret is owned by Git or a secret controller, live deletion may only be temporary before it is recreated.

External references outside Argo CD must also be inventoried: DNS, ingress/load balancers, database connections, message queues, cloud identities, backups, monitoring, and CI systems. They may not appear in an Application's resource tree yet still determine whether handover or cluster teardown is complete.

## 5. Checking effective policy and finalizers before changing the cluster set

There are three separate questions:

1. Can the ApplicationSet delete Applications when a generator element disappears?
2. Does a deleted Application request workload deletion via finalizers?
3. Do specific resources have their own retention/deletion policies?

`applicationsSync: create-update` can stop an ApplicationSet from deleting Applications during generator reconciliation, provided that policy is actually effective. It does not freeze Applications and does not protect against all deletion paths, such as deleting the owner ApplicationSet. Check controller policy/override flags for your version rather than reading only a field in Git. See [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

`preserveResourcesOnDeletion: true` controls whether ApplicationSet skips adding the resource deletion finalizer to Applications under that setting. When modifying an existing set, re-read **live** finalizers on every Application; do not assume a YAML change automatically cleared old finalizers or covered other deletion paths.

```bash
kubectl --context management -n argocd get application APP_NAME \
  -o jsonpath='{.metadata.finalizers}'
kubectl --context management -n argocd get application APP_NAME \
  -o jsonpath='{.metadata.ownerReferences}'
```

[Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/) describes the relationship among `ownerReference`, Application finalizers, and workloads. Do not assume orphan-deleting an ApplicationSet removes finalizers on child Applications; those are two different lifecycle levels.

Also check resources with Kubernetes `ownerReferences`, custom finalizers, hooks, operators, or external management mechanisms. Deleting a custom resource may require the operator to clean up cloud resources; deleting the operator too early can leave finalizers unprocessed.

## 6. Assessing data and resources to retain

For stateful workloads, "PVC kept" and "data recoverable" are two different criteria. Inventory PVCs/PVs, reclaim policies, snapshots, database replicas, encryption keys, and who holds recovery permissions. An untested snapshot is insufficient for a cluster migration plan.

| Resource group | Questions to answer |
|---|---|
| Deployment/StatefulSet | Keep serving, migrate, or stop? Who manages replicas after handover? |
| PVC/PV and storage assets | Does deleting the claim delete storage? Are backups and needed keys available? |
| Service/Ingress/load balancer | Which endpoints must move, who owns IPs/DNS and cloud resources? |
| Secrets and identities | Which credentials are handed over, which must be revoked? |
| CRs/operators | Does deleting a CR have side effects outside Kubernetes? |
| Namespace | Shared with other workloads? Which resources get pulled along if deleted? |

PV reclaim policies affect whether storage is retained or deleted when claims are released. Do not apply one blanket assumption across all StorageClasses. See [Persistent Volumes — Reclaiming](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#reclaiming).

In Argo CD, `Prune=false` governs pruning when a resource leaves desired state; `Delete=false` governs cleanup when an Application is deleted. The two options serve different contexts. Neither prevents an administrator from deleting a namespace directly or another operator from acting independently. When using resource retention policies, verify they already exist on live resources before taking action. See [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Maintain a list of retained exceptions with owners and handling deadlines. Resources left un-deleted without an owner remain unfinished work.

## 7. Branch A: pause reconciliation, keep registration

If the goal is merely maintenance or temporarily halting Argo CD reconciliation for a cluster, current documentation provides a Cluster Secret annotation mechanism:

```bash
kubectl --context management -n argocd annotate secret CLUSTER_SECRET \
  argocd.argoproj.io/skip-reconcile=true --overwrite
```

The cluster remains listed while the controller skips reconciling Applications targeting it. To resume:

```bash
kubectl --context management -n argocd annotate secret CLUSTER_SECRET \
  argocd.argoproj.io/skip-reconcile-
```

Verify this mechanism on your installed version before use. If the Secret has a declarative management source, update through that source or an approved exception flow so the annotation is not accidentally overwritten. See [Skipping cluster reconciliation](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/#skipping-cluster-reconciliation).

This is neither credential revocation nor an ApplicationSet selector change. The Cluster Secret still exists, so the Cluster generator may still see it. Do not treat the annotation as proof that a running operation was canceled or all API access paths were blocked; check active operations explicitly.

If cascading cleanup through Argo CD must finish, do not leave reconcile-skipping active and expect the controller to finish deleting workloads. Return the system to a state allowing controlled cleanup or pick another defined path.

## 8. Branch B: keep workloads and hand over ownership

When keeping workloads, the key requirement is preventing unintended resource deletion paths and preventing the old source from recreating the Application after removal. Turning off automated sync alone is insufficient for both.

Execution order should include:

1. Finalize the inventory and the receiving system/person taking over workload management.
2. Block new promotions or syncs from relevant pipelines; handle any running operations.
3. Adjust Application/ApplicationSet owning sources so deletion paths are controlled and objects are not unexpectedly recreated.
4. Inspect live finalizers, resource retention policies, and specially preserved resources.
5. Delete Applications non-cascadingly when that is the chosen path.
6. Verify workloads remain, data and endpoints still work, and the receiving system has assumed ownership.
7. Remove old registration and revoke old credentials once no longer needed for reconciliation/handover.

For a standalone Application whose recreation sources are controlled, the non-cascade delete command looks like:

```bash
argocd app delete APP_NAME --cascade=false
```

Per [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/), this deletes the Application without cascading resource deletion. Distinguish it from default deletion, which cascades. Also do not patch away the entire `finalizers` array as a blanket habit for all Applications; doing so can strip finalizers belonging to other components.

If the Application is managed by a parent source, do not delete the child and hope the parent ignores it. Adjust the parent source and retention/deletion mechanics first. With the Cluster generator, removing labels or deleting the registration alters the generator set; only do so after confirming the consequences of that change.

When the new system takes over managing the same resources, reconcile manifests, tracking/ownership metadata, and pruning before the first sync. Avoid two Argo CD instances simultaneously auto-syncing and pruning the same resource set without clear responsibility boundaries. Keeping workloads running does not mean drift remediation or incident handling has been successfully handed over.

## 9. Branch C: clean up workloads then remove connection

When deleting workloads in scope, keep the target API reachable and preserve needed permissions until cleanup finishes. If you revoke the token or delete the RoleBinding first, the controller may fail to delete resources and the Application can remain stuck in `Terminating`.

For a standalone Application whose deletion scope is confirmed:

```bash
argocd app resources APP_NAME
argocd app delete APP_NAME --cascade
```

Do not feed a loosely filtered name list into a bulk deletion loop. Before each group of operations, check shared resources, namespaces, data, and owning systems. An Application containing a Namespace or critical CR can have far greater impact than the line count in its manifest suggests.

With ApplicationSet, you can let generator and policy changes perform the intended deletion, or separate the objects via your defined workflow. Either way, verify live state and do not delete an ApplicationSet managing other clusters just to remove one cluster from the fleet.

For resources kept via retention policies, confirm they have a new owner or documented exception. An Application disappearing does not prove all cloud resources were cleaned up, nor does it prove retained data is safe.

If the underlying cluster infrastructure must be deleted, wait for cleanup dependent on in-cluster controllers to finish first. Destroying entire infrastructure while operators still need to process finalizers can leave orphaned load balancers, disks, or external resources uncleaned.

## 10. Removing registration and understanding actual CLI effects

Only remove the registration after handling Applications and references per your chosen branch. For a CLI-managed registration, the command is:

```bash
argocd cluster rm workload-retire
```

Do not add `--yes` to an operation whose impact requires careful reading. `workload-retire` here is the Argo CD registration name, which does not automatically guarantee a kubeconfig context of the same name points to the right cluster.

Target-side cleanup behavior depends on version. The referenced `stable` branch source code shows the CLI fetching cluster info, deleting the registration via the Argo CD API, and then resolving a kubeconfig by cluster name to invoke default RBAC cleanup. The default cleanup targets the ClusterRoleBinding, ClusterRole, and `argocd-manager` ServiceAccount in `kube-system`. It does not cover every custom RoleBinding, custom ServiceAccount, or IAM/cloud identity in use.

Check two things before running:

- Does the kubeconfig context used by the cleanup step point to the right target API, and does the caller hold appropriate cleanup permissions?
- Is that default RBAC shared by another Argo CD instance or integration?

If deleting the registration succeeds while the subsequent kubeconfig/RBAC step fails, the command can exit with an error in a **partial success** state. Do not blindly re-run or assume the registration is still intact. Inspect both sides: the Argo CD cluster list and RBAC/identities on the target cluster.

See [cluster rm](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_rm/), [cluster CLI code](https://github.com/argoproj/argo-cd/blob/stable/cmd/argocd/commands/cluster.go), and [RBAC cleanup helper](https://github.com/argoproj/argo-cd/blob/stable/util/clusterauth/clusterauth.go). In operations, check the exact tag matching your binary rather than assuming `stable` matches your installation.

For declaratively managed registrations, remove from the source owning the Cluster Secret and run your credential/RBAC revocation workflow separately. Deleting a live Secret while Git still declares it may only cause the registration to reappear on the next reconcile. Conversely, deleting the Secret can immediately trigger Cluster generator changes; impact assessment must finish beforehand.

The default local cluster `in-cluster` has separate mechanics; documentation describes using the `cluster.inClusterEnabled` setting to disable it rather than running `cluster rm` as on a remote cluster. Stopping management of the local cluster can also affect Argo CD itself or self-managed Argo CD flows, so assess it separately.

## 11. Post-removal checks by branch

Final evidence is not merely a cluster disappearing from a table. Verify all changed layers:

| Layer | Keep-workload branch | Delete-workload branch |
|---|---|---|
| Application | Removed/transferred as planned; not recreated | Deleted or retained exception documented |
| Generator/Git source | Does not keep generating old Applications unexpectedly | Does not recreate cleaned-up apps |
| Workload | Resources, endpoints, data intact with an owner | Cleaned up in scope; retained resources have an owner |
| Registration | Gone from old management system after handover | No unnecessary registrations remain |
| Credential/RBAC | Old permissions revoked per plan, new system still works | Unneeded credentials and permissions revoked |
| Observability | New system monitors health and drift | Alerts/backups/inventory updated for retirement |

Re-run Application inventory by name/server to catch stragglers. Inspect registration sources and relevant ApplicationSets after at least one full reconciliation cycle to confirm they do not restore old configs. Wait duration depends on polling/webhooks and installation settings; do not pick an arbitrary sleep and treat it as proof.

An `Unknown` status or connection error on a leftover Application must be investigated: it can signal an object not yet handed over or removed, not a desired completion state just because the registration was deleted.

On the keep-workload branch, record the new managing person/team and how future releases deploy. On the delete branch, inspect out-of-cluster resources, data, and related costs in inventory. Adjust monitoring for the retired target specifically rather than muting broad alerts covering active clusters.

## 12. Lab: preparing two standalone Applications to compare

The lab uses only ConfigMaps, with no PVCs, Namespaces, or cloud resources in either Application. Use a dedicated lab cluster registration if you plan to go all the way to deregistration; do not remove a registration shared with other lessons.

Prerequisites: workload namespace `offboard-lab` already exists on the target cluster, Argo CD can read/write ConfigMaps in this namespace, the lab repo is readable, and credentials are valid. Management cluster context is `management`; target access context is `workload-retire`.

```bash
kubectl --context workload-retire create namespace offboard-lab
```

If the namespace exists, verify it belongs to the lab environment and skip creating it. The repo has two paths:

```text
lab/
├── keep/
│   └── configmap.yaml
└── delete/
    └── configmap.yaml
```

`lab/keep/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: keep-probe
data:
  decision: retain-workload
```

`lab/delete/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: delete-probe
data:
  decision: remove-workload
```

Create an AppProject with the specific repo and destination, allowing only ConfigMaps:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: offboard-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/offboard-lab.git
  destinations:
    - server: https://api.retire.example.com:6443
      namespace: offboard-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace repo/server with real data. Both Applications are created directly by the operator from manifests, not owned by an ApplicationSet, App of Apps, or an auto-reapply loop. This setup ensures the test measures only Application deletion behavior; parent sources are not tested here.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: offboard-keep
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: offboard-lab
  source:
    repoURL: https://git.example.com/platform/offboard-lab.git
    targetRevision: '<ACTUAL_LAB_COMMIT_SHA>'
    path: lab/keep
  destination:
    name: workload-retire
    namespace: offboard-lab
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: offboard-delete
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: offboard-lab
  source:
    repoURL: https://git.example.com/platform/offboard-lab.git
    targetRevision: '<ACTUAL_LAB_COMMIT_SHA>'
    path: lab/delete
  destination:
    name: workload-retire
    namespace: offboard-lab
```

Replace the commit placeholder, create the project, then create both Applications on the management cluster. Do not enable automated sync and do not add any Namespace/PVC to the test repo. Inspect diff before syncing:

```bash
argocd app diff offboard-keep
argocd app sync offboard-keep
argocd app diff offboard-delete
argocd app sync offboard-delete
kubectl --context workload-retire -n offboard-lab get configmaps
```

Record the UID of both ConfigMaps before testing. UIDs distinguish "the old resource remained" from "the resource was deleted and recreated with the same name".

## 13. Lab: deleting the Application while keeping the ConfigMap

Confirm `offboard-keep` has no source recreating it and points to the right destination. Read live finalizers:

```bash
kubectl --context management -n argocd get application offboard-keep \
  -o jsonpath='{.metadata.finalizers}'
kubectl --context workload-retire -n offboard-lab get configmap keep-probe \
  -o jsonpath='{.metadata.uid}'
```

Delete using the non-cascade path:

```bash
argocd app delete offboard-keep --cascade=false
```

Then inspect both sides:

```bash
kubectl --context management -n argocd get application offboard-keep
kubectl --context workload-retire -n offboard-lab get configmap keep-probe \
  -o jsonpath='{.metadata.uid}'
```

Expect the Application to be gone while the ConfigMap remains with the exact recorded UID. A read failure caused by disconnection must not be interpreted as the resource being gone or still present; sufficient connectivity is needed to verify.

The ConfigMap is retained but no longer managed by an Application. Note that it belongs to the lab operator or receiving system. In real environments, this step must accompany checks on continued deployability, drift handling, and data safety; the ConfigMap only illustrates resource retention mechanics.

Do not re-apply the old Application manifest after testing if the goal is maintaining the unmanaged state. If a GitOps source continuously re-applies that manifest, the lab's precondition no longer holds and the Application can be recreated.

## 14. Lab: cascade delete and assessing related ApplicationSets

For `offboard-delete`, inspect the resource tree and confirm only `delete-probe` is within deletion scope. Keep target credentials/connectivity active:

```bash
argocd app resources offboard-delete
argocd app delete offboard-delete --cascade
```

Wait for deletion processing to finish and query again:

```bash
kubectl --context management -n argocd get application offboard-delete
kubectl --context workload-retire -n offboard-lab get configmap delete-probe
kubectl --context workload-retire -n offboard-lab get configmap keep-probe
```

Expect `offboard-delete` and `delete-probe` to be gone while `keep-probe` remains. Only proceed to remove the registration after inventory confirms no other Applications or sources still rely on it. Retained ConfigMaps need an owner and access path post-removal.

For an ApplicationSet using the Cluster generator, add a dedicated assessment before changing labels or deleting the Secret:

| Input change | Policy/finalizers to inspect | Outcome to predict beforehand |
|---|---|---|
| Secret gone or no longer matches selector | Policy allows delete, Application has finalizer | Application can be deleted and trigger resource cleanup |
| Element dropped yet effective policy is `create-update` | Old Application remains | Leftover Application may require manual handling |
| Application deleted without resource deletion finalizer | Retention policy and other mechanisms | Resources may remain and need an owner |
| Parent ApplicationSet deleted | `ownerReference`, parent/child finalizers, propagation | Do not infer outcome from `applicationsSync` alone |

This table does not replace live testing on your installed version, yet forces the operator to explain the impact chain beforehand. If rehearsing ApplicationSet, use an isolated set containing only lab resources and inspect live finalizers before dropping an element. Never extrapolate from two standalone Applications behaving properly to assume every ApplicationSet flow behaves identically.

Once the lab finishes, `keep-probe` can be cleaned up separately by the operator who took ownership if no longer needed. That is an explicit cleanup decision, not an implicit side effect of non-cascade deletion.

## 15. Troubleshooting, recovery, and completion criteria

| Symptom | Cause to investigate | Direction aligned with chosen goal |
|---|---|---|
| Application stuck `Terminating` | Target API, delete permissions, child resources/finalizers | Restore cleanup conditions or choose an assessed retention path |
| Cluster gone yet CLI returned error | Registration deletion and RBAC cleanup are separate steps | Determine state on both sides, finish missing part |
| Registration reappears | Git/secret controller/automation still declares it | Fix owning source; do not repeat live deletes |
| Application reappears | ApplicationSet, App of Apps, pipeline | Adjust parent source and lifecycle policy |
| Resources unexpectedly kept | Delete/Prune options, finalizers, operators | Identify owner, clean up or keep deliberately |
| Resources unexpectedly lost | Cascade, generator removal, namespace deletion | Halt further impact and restore from right source/backup |
| Cannot diff/sync after restoring Secret | Credentials, CA, server/name, project, or permissions changed | Reconcile full connection configuration and references |

If the cluster still exists and management must be restored, re-prepare the registration with the right identity, endpoint, CA, reference name, and valid credential. Before re-enabling reconciliation, check whether current desired state contains unassessed prune/delete operations or new revisions. Restoring connectivity can allow pending changes to execute immediately.

Restoring a Cluster Secret does not automatically restore deleted workloads, storage data, or cleaned-up cloud assets. Restoring an Application is also not a data rollback. Select appropriate manifest sources and backups and verify live results.

Do not strip finalizers merely because `Terminating` takes a while. Know what the finalizer guards and the consequences of skipping cleanup. If choosing to keep resources and manually drop management, document orphaned resources, the new owner, and remaining work. Never strip all finalizers across multiple Applications in a generic loop.

Decommissioning is complete when: workload retention/deletion matches the decision; Applications and recreation sources are handled; data and dependencies have handover or cleanup evidence; old registrations/credentials/RBAC retain no unintended permissions; inventory and monitoring are updated; and no stuck finalizers or unowned exceptions remain.

The sound order is usually assessing impact, controlling desired sources, handling Applications/workloads, verifying results, and only then revoking unneeded connections. During a credential compromise requiring immediate revocation, prioritize incident containment per procedure and record remaining cleanup to finish afterward. The ultimate goal is decommissioning with an explainable outcome, rather than merely making a cluster row vanish from the UI.