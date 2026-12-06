# Protecting Resources Requiring Confirmation or Exempt from Pruning and Deletion

An Application may be deleted while underlying data must stay. Conversely, a resource may be removed from Git while the Application continues to exist. These two situations follow different processing paths in Argo CD.

Proper protection begins with the question: **do you want to block pruning during sync, or block resource cleanup when deleting the Application?** Only then choose between intentional retention and requiring confirmation before proceeding.

This lesson belongs to the **Resource Lifecycle** chapter of the **DEVOPS_ARGO_CD** module. Content covers `Prune=false`, `Prune=confirm`, `Delete=false`, `Delete=confirm`, placing them into declarative sources, and verifying them before operating critical resources.

## 1. Distinguishing Two Paths That Remove Resources

### Pruning During a Sync

Suppose Git previously declared ConfigMap `catalog-settings`, the resource was deployed, and Argo CD still recognizes it as belonging to the Application. After a commit, that manifest is no longer in desired state.

A sync with prune enabled can clean up the corresponding extraneous resource. The Application still exists; what changed is the desired resource set.

### Resource Cleanup Upon Application Deletion

A person or controller requests deleting the Application. If cascading deletion is used, the application controller cleans up resources within the Application's deletion scope before finalizing Application deletion.

Argo CD uses finalizers for this mechanism. Non-cascading deletion is another option that keeps resources and removes only the Application under its corresponding behavior. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

| Situation | Option Group to Evaluate |
|---|---|
| Resource leaves desired state, sync has prune | Prune |
| Application deleted and controller cleans up resources | Delete |
| Someone calls API to delete resource directly | Not fully protected by these Argo CD options |
| Namespace containing resource gets deleted | Must evaluate namespace lifecycle and everything inside |
| An apply workflow may replace/recreate object | Must evaluate apply behavior and side effects separately |

Therefore, saying "it has a protection annotation" is insufficient. Specify the option name, operation path, and source triggering that operation.

## 2. Matrix for Choosing Retention or Confirmation

| Intent | Configuration on Resource | Result to Verify |
|---|---|---|
| Keep object when it would be pruned | Prune=false | Resource is not pruned via this path |
| Allow pruning after a confirmation decision | Prune=confirm | Operation waits for appropriate confirmation |
| Keep object during cascading Application deletion | Delete=false | Resource is skipped in Application cleanup step |
| Allow cleanup on Application deletion after confirmation | Delete=confirm | Cleanup waits for appropriate confirmation |
| Keep across both paths | Prune=false,Delete=false | Both scenarios tested separately |
| Require confirmation across both paths | Prune=confirm,Delete=confirm | Verify each operation type |

Names and usage of the four options are documented in [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/). Examples in this lesson place configuration in the resource annotation so impact scope is easy to read.

### Retention Differs from Waiting for One-Time Approval

`false` expresses a decision to skip cleanup along that path. Do not operate it as a "wait for approval then auto-run" step.

`confirm` indicates an action waiting for authorization to proceed. Reviewers must inspect the resource list and operation context before confirming.

Two needs typically lead to different workflows:

- A PVC that must outlive its Application may need retention and a receiving owner.
- A resource no longer needed after migration may need a confirmation gate once decommissioning conditions are met.

## 3. Declaring the Annotation on the Exact Resource

Example ConfigMap that must stay when leaving desired state and when the Application is deleted:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: durable-settings
  namespace: catalog-prod
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
data:
  lifecycle: retained-until-handover
```

A resource requiring review on both paths:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm,Delete=confirm
```

If the resource already carries another option in the same annotation, merge them into one syntactically valid value. Do not create duplicate `argocd.argoproj.io/sync-options` keys in YAML expecting both to be preserved.

Do not assign two conflicting values for the same option name simultaneously, such as `Prune=false,Prune=confirm`. Express one clear decision per operation path.

### Target Resource and Containing Application Are Different Objects

To keep a ConfigMap, place the option on the ConfigMap. An annotation on the Application may apply to the Application as a resource of an upper source; it is not automatically copied down to every child object.

Current documentation also describes default options in `spec.syncPolicy.syncOptions` on the Application. If using that approach, verify version support and actual resource override rules. Do not assume older environments behave identically to recent stable docs; the lab uses per-resource annotations.

## 4. Propagate Protection Live Before Removing the Manifest

A common workflow mistake:

```text
Live resource does not yet have Prune=false
↓
One commit intends to add protection and delete the manifest file at once
↓
Desired state no longer has the object to apply the annotation
```

Intending "added annotation in the plan" does not mean the API received it.

For a managed resource, use two separate milestones:

1. Edit source to add protection, review, and sync this configuration.
2. Read live state to confirm exact annotation; only then review removing the manifest or deleting the Application.

A targeted metadata read snippet:

```powershell
$resourceState = kubectl --context workload-prod get configmap durable-settings `
    -n catalog-prod -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read resource requiring protection' }
[PSCustomObject]@{
    Namespace = $resourceState.metadata.namespace
    Name = $resourceState.metadata.name
    UID = $resourceState.metadata.uid
    SyncOptions = $resourceState.metadata.annotations.'argocd.argoproj.io/sync-options'
    DeletionTimestamp = $resourceState.metadata.deletionTimestamp
}
```

Substitute verified context, resource kind, and name. Do not run a cluster-wide scan when verifying a specific set of objects.

### Why Read Both UID and deletionTimestamp?

UID helps detect if the object was replaced by another instance with the same name. `deletionTimestamp` indicates the API already accepted a delete request; adding an annotation at that point must not be treated as undoing that request.

A recovery plan must address what actually happened rather than reverting commits and expecting API history to rewind.

## 5. Understanding Status When Pruning Is Skipped or Pending Approval

A resource still live yet absent from desired state remains a difference needing explanation. With `Prune=false`, results may show pruning skipped while the Application stays `OutOfSync`.

With `Prune=confirm`, the operation may wait for pruning confirmation. Distinguish this from API errors, permission errors, or deletions already sent where the resource retains a Kubernetes finalizer.

The current engine has dedicated branches to detect prune-disabled and prune-confirmation from corresponding annotations/defaults. [Prune handling in sync engine](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

| Observation | What to Read Next |
|---|---|
| Pruning skipped | Is the `false` option intentional and present live? |
| Waiting for pruning confirmation | List of resources pending approval in current operation |
| Resource has deletionTimestamp | API accepted delete; inspect relevant controller/finalizer |
| Forbidden | Execution permissions; do not misinterpret as retention |
| App OutOfSync while resource kept | Are desired/live state and retention reason documented? |

### Do Not Use Green Status to Replace Lifecycle Decisions

`IgnoreExtraneous` is a compare option affecting how sync status is calculated for extraneous resources. It is not a retention option or a deletion approval. Health may still influence application health. [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

If used to reduce noise for an intentionally retained resource, you still need an owner profile, consumer list, and decommissioning criteria. In the lab, keep the diff signal visible to clearly observe behavior.

## 6. Confirmation Lives on the Application and Binds to Operation Time

The documented mechanism uses this annotation on the Application:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/deletion-approved: "2026-12-01T09:30:00Z"
```

The timestamp above only illustrates structure; do not reuse the sample value as a decision for a real operation.

In current code, the check function requires a valid RFC3339 timestamp not earlier than the passed-in reference time. Sync passes the operation start time; Application deletion passes the time the Application was requested for deletion. [Approval timestamp in API](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/types.go), [Sync confirmation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync.go).

Operational consequences:

- An old annotation is not blanket approval for all future operations.
- Putting the annotation on the resource to clean up does not substitute for approving on the Application.
- Do not fabricate a far-future timestamp to bypass future reviews.
- Do not hardcode a static approval timestamp into a Git template forever.

### Approval Decisions Must Have a Reviewed Scope

Before confirming, record the Application, target cluster, revision or configuration source, pending operation, and all involved resources. An Application-level annotation does not encode a per-object UID list.

If scope changed since review, re-read before generating approval. Do not assume clicking one resource in the UI always means every mechanism touches only that single resource.

Permission to edit the annotation on the Application is part of the authorization flow to proceed. Separate review accountability and operational execution permissions per organizational model when needed; a comment in a ticket is not proof the system received approval.

## 7. Delete=false and Delete=confirm in Cascading Deletion

When an Application is cascade-deleted, the controller decides which resources enter the cleanup list and which require confirmation. `Delete=false` is processed on this path, distinct from a sync operation's prune option. [Application deletion controller](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

Example resource carrying only:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
```

Do not conclude it will be kept if the Application is deleted. If lifecycle requires retention across both paths, express both `Prune=false` and `Delete=false`, and verify each separately.

Similarly, having only `Delete=false` is no reason to allow a prune without assessing impact.

### UI Confirmation and Resource Confirmation Can Be Two Steps

A dialog asking whether to delete the Application does not prove resources carrying `Delete=confirm` were approved under the required mechanism. Inspect Application/controller state and the pending resource list after submitting the delete request.

Do not remove the Application's finalizer just because it has not disappeared immediately. The Application may be waiting on the exact condition operators intentionally configured.

To switch from cascading to keeping resources, evaluate current state, already-sent delete requests, and subsequent ownership. Stripping the finalizer does not restore lost objects and does not automatically create a new management adoption plan.

## 8. Limits to Account for When Designing Protection

The options in this lesson represent policies for corresponding Argo CD processing paths. They do not cover every way an object can be lost or modified.

### Namespaces and Owner/Dependent

A ConfigMap with `Delete=false` still sits inside the lifecycle of its containing namespace. Do not design data retention assuming the namespace can be wiped arbitrarily.

OwnerReference and garbage collection relationships must also be checked per resource type. Kubernetes has its own dependent cleanup mechanisms; Argo CD annotations do not alter definitions of those relationships. [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

### Direct API and Other Writers

An account with direct resource delete permissions, an operator, or another tool does not necessarily read Argo CD policies. If the goal is preventing arbitrary deletion by anyone, design matching API permissions and policies rather than relying solely on annotations.

### Apply and Object Replacement

Do not assume prune/deletion exemption means every apply preserves data or UIDs. Replace, force, hook cleanup, or specialized controllers must be evaluated by their own behavior.

### Keeping a PVC Does Not Mean All Data Is Protected

An existing PVC does not itself prove usable backups exist. When evaluating decommissioning, also check the PV, StorageClass/reclaim policy, storage backend, and real restore procedures. [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Retention at the GitOps layer is one component of data lifecycle. It does not replace restore verification and does not override underlying storage policies.

## 9. Lab: Comparing Four Policies Using ConfigMaps

The lab uses ConfigMaps for easy observation without needing real storage. Preparation:

- Dedicated target namespace `lifecycle-guard-lab` already exists for practice.
- Argo CD and CLI have appropriate permissions; context/target cluster are verified.
- Lab repository is learner-managed; the lesson's Application is created directly, not recreated by an ApplicationSet or parent app.
- The target namespace is not included in the same manifest set for cleanup in this exercise.

Examples assume Argo CD in namespace `argocd` and an in-cluster destination. If your environment differs, replace server and context with registered/verified values.

### 9.1. Dedicated Project and Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: lifecycle-guard-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: lifecycle-guard-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: lifecycle-guard-lab
  namespace: argocd
spec:
  project: lifecycle-guard-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/lifecycle-guards
  destination:
    server: https://kubernetes.default.svc
    namespace: lifecycle-guard-lab
```

Substitute the real repository source, create the project/Application per lab procedures. Leave automated sync disabled to observe each operation. Do not set `IgnoreExtraneous` in this exercise.

### 9.2. Declare Four ConfigMaps in the Source Path

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-exempt
  namespace: lifecycle-guard-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  role: observe-prune-retention
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-review
  namespace: lifecycle-guard-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm
data:
  role: observe-prune-confirmation
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: delete-exempt
  namespace: lifecycle-guard-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
data:
  role: observe-application-deletion-retention
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: delete-review
  namespace: lifecycle-guard-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=confirm
data:
  role: observe-application-deletion-confirmation
```

Confirm these names are not owned by another tool in the lab namespace. Commit/push, then review and deploy:

```bash
argocd app diff lifecycle-guard-lab
argocd app sync lifecycle-guard-lab
argocd app get lifecycle-guard-lab --refresh
kubectl get configmaps -n lifecycle-guard-lab
```

Before the next step, read annotations and record UIDs for all four ConfigMaps. If live objects have not received the exact options, stop here to resolve the discrepancy; do not practice deletion yet.

### 9.3. Remove the Two Prune-Group Resources from Git

Edit the source so only `delete-exempt` and `delete-review` remain. Do not delete them from the API via `kubectl`. Commit/push the source change, inspect diff and resource list.

Once scope is confirmed to involve only lab ConfigMaps, trigger sync with prune:

```bash
argocd app sync lifecycle-guard-lab --prune
```

The operation may pause waiting for confirmation and the CLI may not return a final result yet. Use another terminal session or the UI to read:

```bash
argocd app get lifecycle-guard-lab --show-operation
kubectl get application lifecycle-guard-lab -n argocd -o yaml
kubectl get configmaps -n lifecycle-guard-lab
```

Record:

| Resource | Expected Behavior to Verify |
|---|---|
| prune-exempt | Not pruned under `false` policy |
| prune-review | Waits for proper confirmation before pruning |
| delete-exempt | Still in desired state |
| delete-review | Still in desired state |

Do not issue a new sync command in place of approving the pending operation. Read the revision, result, and message of the current operation itself.

### 9.4. Approve Only the Lab's Pruning Operation

You can use UI/CLI according to your running version. Example setting the annotation directly after reviewing the full lab scope:

```powershell
$approvalTime = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss.fffffffZ')
kubectl annotate application lifecycle-guard-lab -n argocd `
    "argocd.argoproj.io/deletion-approved=$approvalTime" --overwrite
if ($LASTEXITCODE -ne 0) { throw 'Failed to record approval for lab operation' }
```

This step permits continuation; perform it only after seeing the operation needing approval. Read status afterward:

```bash
argocd app get lifecycle-guard-lab --refresh --show-operation
kubectl get configmaps -n lifecycle-guard-lab
```

Verify `prune-review` was cleaned up, `prune-exempt` remains, and the two deletion-group resources still exist. The Application may remain OutOfSync because `prune-exempt` is live yet no longer desired.

Do not add the timestamp to Git source to auto-approve future runs. This prune timestamp must also not be treated as approval for the subsequent Application deletion step.

### 9.5. Request Cascading Application Deletion

Proceed only after the pruning operation completes and results are recorded. The command below targets the newly created lab Application:

```bash
argocd app delete lifecycle-guard-lab --cascade
```

Read the CLI prompt and confirm the exact lab name/scope. After this request, inspect the Application via `kubectl` in another session if needed:

```bash
kubectl get application lifecycle-guard-lab -n argocd -o yaml
kubectl get configmaps -n lifecycle-guard-lab
```

Inspect `deletionTimestamp`, finalizer, status/resources requiring confirmation, and relevant controller logs. Do not use the Application still existing as a reason to manually strip its finalizer.

Resource `delete-review` is used to observe the confirmation condition on the deletion path. After checking exact scope and confirming the lab can be cleaned up, create **a current approval for this delete request**, following the same annotation command format from the previous step.

### 9.6. Verify Final Results

After Application cleanup finishes:

| Resource | Lab Scenario Outcome |
|---|---|
| prune-review | Pruned in the earlier operation |
| prune-exempt | Can be cleaned up on Application deletion because it only had `Prune=false` |
| delete-review | Cleaned up after appropriate approval for deletion |
| delete-exempt | Retained under `Delete=false` |

Verify via API, not just UI screenshots. Record the UID/data of the remaining `delete-exempt` and the fact that the Application was deleted.

If results differ, save current state, inspect exact version, live annotations, and owning source; do not repeat bulk delete commands to force results to match the table.

The lab intentionally leaves one resource behind. Record its owner and separate decommissioning decision. Clean up only the exact lab object once observation concludes; do not default to deleting the Namespace because namespaces may hold other resources.

## 10. When ApplicationSet or a Parent App Manages the Application

An Application may be created by an ApplicationSet or reside in a parent Application's source. Multiple lifecycles are then involved:

```text
Upper source → Application CR → application resources → dependents or external assets
```

If the goal is keeping resources when an Application generated by ApplicationSet is retired, check both ApplicationSet-layer policies and resource-level retention. `preserveResourcesOnDeletion` belongs to the ApplicationSet layer, not another name for `Prune=false` on a ConfigMap. [ApplicationSet Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Do not edit an auto-generated Application while ignoring its template/generator. The upper source may recreate the Application or restore policies, causing a workflow thought stopped to resume issuing operations.

When reviewing, clearly record which object is removed from which object's source. Removing a child Application from a parent app's desired state can be pruning at the parent layer, triggering deletion at the child Application layer depending on mechanisms/finalizers.

## 11. Retiring an Intentional Exception

A long-lived retained resource needs a lifecycle record, not just an annotation sitting indefinitely:

| Item | Question Requiring an Answer |
|---|---|
| Owner | Who takes accountability after the Application disappears? |
| Consumers | Which workloads or systems still need the resource? |
| Config source | Still managed by GitOps or moved to another workflow? |
| Preserved value | What data, identity, endpoint, or history matters? |
| Recovery | How has restore been verified? |
| Retirement | What conditions allow cleanup and who executes it? |

When wanting to remove `Prune=false`, the desired source might no longer contain that object. Thus you cannot simply "edit the line in a deleted file" and assume live state changed.

Prepare a scoped transition step: bring the resource back into an appropriate source to update policy, or apply a controlled live change process. Then read metadata and review the decommissioning operation. Avoid combining ownership transfer, policy change, and deletion into a single unobservable step.

If transferring the resource to another Application, ensure the old source stops writing/pruning and the new source's adoption path has been tested. Retention only carries an object past a cleanup path; it does not complete ownership handover.

## 12. Investigating Unexpected Behavior

| Observation | Check Before Fixing |
|---|---|
| `Prune=false` in Git, yet resource was pruned | Was the annotation ever synced down to the exact live object? |
| Only `Delete=false` set, yet lost after a prune | Were pruning and Application deletion paths confused? |
| Only `Prune=false` set, yet lost when app deleted | Was deletion policy declared and verified separately? |
| `confirm` waiting despite setting annotation | Is approval on the Application, in the right format/time, and on the right instance? |
| Application stuck `Terminating` | Is it waiting on approval, API, finalizer, hook, or which controller? |
| Approval recorded yet does not proceed | Check messages/logs, permissions, clock, and current operation state |
| Resource kept, yet workload lost | Were Namespace, owner/dependent, or off-resource assets cleaned up? |
| Policy reverts to old value | Which Helm/Kustomize/ApplicationSet source or workflow is reconciling? |
| Same-named object exists, yet data/UID differs | Was there a delete/recreate path or another active writer? |

### Do Not Turn Intended Waiting into an Error to Force Past

An operation waiting on valid confirmation is designed behavior. Before stripping annotations, removing finalizers, or forcing termination, identify who placed the condition and its purpose.

Conversely, a resource with a `deletionTimestamp` held back by another finalizer is not proof Argo CD blocked the delete request. Inspect the mechanism actually waiting, then address that condition's owner.

## 13. Desired Outcomes

You should be able to choose the right Prune/Delete pair for each operation path, propagate protection live before lifecycle changes, and distinguish "retained" from "pending confirmation."

Good retention decisions always accompany an owner and a retirement plan. Good confirmation decisions rest on re-checked operation, revision, resource list, and real consequences. The four options express those decisions in GitOps, while data preservation and accountability handover must be verified across the entire relevant lifecycle.
