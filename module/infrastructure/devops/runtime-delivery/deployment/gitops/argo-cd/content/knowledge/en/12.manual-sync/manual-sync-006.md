# Evaluating pruning scope before a sync

Pruning is the part of a sync that allows deleting live resources managed by the Application that are no longer part of the desired state. Before enabling this option, an operator must be able to explain every object about to be deleted, why it disappeared from desired, and which components could be impacted next.

This lesson belongs to the **Manual Sync** chapter of module **DEVOPS_ARGO_CD**. The focus is evaluating deletion scope before manual sync in a GitOps workflow: using Git to identify intent, rendered manifests to determine the desired set, and cluster data to verify actual impact.

## 1. Start from resources, not from the count of deleted files

A commit deleting one file does not necessarily delete one Kubernetes object. A file can contain multiple YAML documents, be Helm values, or be a Kustomize generator configuration. Conversely, deleting zero files can still cause many resources to disappear from the rendered output.

Changes that commonly alter the desired set:

| Source change | Possible effect on final manifests |
|---|---|
| Deleting a YAML resource | That object is no longer declared |
| Changing `metadata.name` | A new-named object is created; the old name may become a prune candidate |
| Changing a resource's namespace | Identities in the old and new namespaces differ |
| Disabling a Helm feature via values | Conditional templates may no longer appear |
| Switching Kustomize overlay or dropping a base | A group of objects disappears from desired |
| Changing a hashed ConfigMap generator's content | A new ConfigMap name appears; the previous name becomes extraneous |
| Pointing the Application to a different path | The resource set can change much more broadly than a typical app commit |

Therefore, reviewing the Git diff must go hand in hand with reviewing rendered manifests. Saying “just edited values” does not adequately describe deletion scope.

### Rename example

```diff
 kind: Service
 metadata:
-  name: inventory-api
+  name: inventory-public
```

This is not changing a display label on the same object. If clients use the old Service name, creating the new Service and deleting the old Service requires planning traffic paths and transition timing.

## 2. Understanding the prune candidate set vs. what is actually deleted

You can use this conceptual model:

```text
L = live resources tracked by Argo CD for the Application
D = desired resources at the exact source/revision being evaluated
C = resources present in L with no matching identity in D
```

`C` is the starting point for reviewing pruning. It is not yet a guarantee that every element will be deleted during the operation. Resource selection scope, permissions, sync options, confirmation requirements, phases/waves, and runtime state can all affect the outcome.

Record identities completely:

```text
cluster + API group + kind + namespace + name
```

Cluster-scoped resources have no namespace. API versions can be converted between versions of the same API; do not rely solely on visually comparing YAML strings to conclude an object changed identity.

```mermaid
flowchart TD
    A[Correct Application and revision] --> B[Render desired set]
    B --> C[Compare against managed live resources]
    C --> D[List prune candidates]
    D --> E[Check dependencies and data]
    E --> F[Check operation scope and options]
    F --> G[Preview and deployment decision]
    G --> H[Monitor actual deletion results]
```

A good evaluation explains both why an object is in the candidate set and why it is safe to delete it this time.

## 3. Confirming which objects the Application actually manages

Not every object in the target namespace belongs to the Application. A namespace can hold resources managed by other teams, operators, human operators, or other Applications.

Argo CD provides tracking methods using annotations or labels. The active instance configuration determines which metadata identifies ownership; merely seeing a label resembling the app name is not enough to conclude ownership. When multiple Argo CD instances manage a cluster, installation details also matter. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Illustrative read commands:

```bash
argocd app get inventory-staging --refresh
argocd app get inventory-staging -o tree
kubectl get service inventory-api -n inventory-staging -o yaml
```

Inspect tracking metadata on the live object and cross-check the instance configuration. Do not alter or strip tracking metadata just to make the prune list look shorter; doing so can mask an incomplete ownership handover.

### Distinguishing direct resources from child resources

A Deployment may be declared directly by the Application, while ReplicaSets and Pods are created by Kubernetes controllers. Deleting the Deployment can lead to deleting those child resources even though they do not appear as independent prune candidates.

Conversely, an object copied or generated by another tool is not automatically something Argo CD is allowed to prune. The resource tree helps visualize relationships; still verify the managing source rather than treating the entire tree as a deletion list.

## 4. Locking down the exact version to be synced

Pruning scope must be tied to a concrete set of inputs. Record at minimum:

- Argo CD instance, Application name/namespace, and project.
- Cluster and target namespace.
- Repository, path, or chart.
- Resolved revision, values, and influential overrides.
- For multiple sources: each source's revision by exact position or source name.
- Whether scope is a full sync or a subset of resources.

Example for a single-source Git Application:

```bash
argocd app manifests inventory-staging --revision REPLACE_WITH_COMMIT_SHA
argocd app diff inventory-staging --revision REPLACE_WITH_COMMIT_SHA
```

Replace the placeholder with a real commit. `app manifests` lets you view manifests at a specific revision; with multiple sources, select the corresponding revision set rather than assuming one SHA represents every source. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

`app diff` compares live against the requested revision. When scripting, handle exit codes according to the command's semantics; differences found and execution errors should not be collapsed into the same conclusion. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

### The gap between review and sync

If you review `main` and more commits are merged before sync, the desired set may have changed. If the cluster undergoes live changes, impact data may also change even while the Git SHA stays the same.

Record the review timestamp and re-check close to execution time. When source/revision, scope, or options change materially, update the earlier review results for the new inputs.

## 5. Building an explainable candidate list

Do not just write “will prune 4 resources”. A short table helps the operator and handover recipient understand exact intent:

| Group/kind | Namespace/name | Why no longer desired? | Who still uses it? | Decision |
|---|---|---|---|---|
| core/ConfigMap | inventory-staging/old-flags | Feature removed | No verified references left | Safe to delete |
| core/Service | inventory-staging/inventory-api | Endpoint renamed | Old clients not yet migrated | Defer |
| networking.k8s.io/Ingress | inventory-staging/legacy | Route retired | DNS and clients need confirmation | Hold for verification |
| core/PersistentVolumeClaim | inventory-staging/cache-data | Dropped accidentally from overlay | Workload still needs data | Fix desired |

This is an analytical example, not a deletion list for a real system. Columns should clarify the reason for disappearance, impacted parties, and recovery conditions.

### Two different questions

“Git no longer has this object” answers declaration state. “No one needs this object anymore” answers operational impact. An object can satisfy the first question while failing the second.

If you cannot explain why a Namespace, PVC, or CRD appears in the list, stop evaluating at that object and fix the root cause before choosing to prune the whole Application.

## 6. Checking impact beyond the direct list

Impact scope is often larger than the number of prune lines. Evaluate across three layers:

1. Objects Argo CD requests to delete.
2. Child resources or related controller-managed resources.
3. Users, data, or out-of-cluster resources affected.

| Resource group | Practical question before deleting |
|---|---|
| Deployment, StatefulSet, DaemonSet | Which workloads stop, and is a replacement serving path available? |
| Service, Ingress, Gateway, or route | Which clients, DNS records, and traffic paths depend on it? |
| ConfigMap, Secret | Do running workloads or their next restart still reference them? |
| Role, RoleBinding, ServiceAccount | Which controllers or Jobs might lose permissions? |
| Namespace | Which teams or Applications still use resources inside it? |
| CRD or custom resource | What do the deletion handler and managed resources do? |
| PVC, PV, or storage custom resource | Is data retained, deleted, or handed over by policy? |
| Operator-provisioned resources | Are databases, DNS, cloud resources, or external assets involved? |

A mounted ConfigMap might not show an obvious error right when deleted, whereas starting a new Pod will fail. Therefore, do not look only at requests currently succeeding at evaluation time.

### Specifically for storage data

For PVCs/PVs, read the binding, reclaim policy, protection mechanisms, and actual backups. A PV's reclaim policy determines how the volume is handled once the claim is released; you cannot assume all PVC deletions either preserve data or lose data. [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Being able to recreate YAML is not the same as recovering data. Review records should distinguish API object recovery from application content recovery.

## 7. Previewing a manual sync with pruning

For a single-source Application, after inspecting manifests/diff at the chosen revision:

```bash
argocd app sync inventory-staging --revision REPLACE_WITH_COMMIT_SHA --prune --dry-run
```

`--prune` allows deleting extraneous resources during the operation; `--dry-run` previews it. The CLI also has `--preview-changes` to show differences and wait for confirmation before syncing. Check exact support in your installed version. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Distinguish clearly:

```text
diff                  → view desired/live differences
sync --dry-run        → preview operation processing
sync --prune          → request sync actually allowing pruning
```

Dry-run does not perform actual deletions in the prune execution path, so preview results cannot prove controllers cleaned up dependencies or external data successfully. [Prune mechanism in the sync engine](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

### Reading the preview with concrete questions

- Are there any objects outside the evaluated table?
- Are names and namespaces right?
- Are there combined create-new and delete-old actions caused by identity changes?
- Which resources are skipped or awaiting confirmation?
- Do any render, discovery, or validation errors make the preview untrustworthy?

If the command fails to read/render valid desired state, do not interpret output missing resources as a confirmed deletion plan.

### Monitoring in the UI

Open the Application on the right instance, read the revision, diff, and resource list on the sync screen. Verify the state of the prune option and the selected resource set before executing. Panel positions or names may change by version; the items to confirm remain source, identity, scope, and impact.

## 8. Options that change how pruning happens

Configurations commonly requiring review:

| Setting | Brief effect |
|---|---|
| `Prune=false` | Skip pruning |
| `Prune=confirm` | Require confirmation before pruning |
| `PruneLast=true` | Place pruning in an implicit final wave after earlier steps succeed and become healthy |
| `PrunePropagationPolicy` | Choose foreground, background, or orphan |
| `Delete=false` | Retain resource on Application deletion; different from pruning during sync |

Example resource to preserve from pruning:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
```

Example ordering configuration on an Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
      - PrunePropagationPolicy=foreground
```

Skipping prune can leave the Application OutOfSync. Pruning confirmation can happen via UI/CLI or an approval annotation on the Application. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

### Apply protection before the object disappears from desired

For per-object protection settings, verify the annotation actually exists on live. Adding the annotation to a file and deleting that same file in the same commit does not guarantee the live object ever received the new setting.

A clean workflow is to update the protection declaration, sync and verify live, and only then make the change that removes the object from desired in a separate traceable step. Splitting steps lets reviewers see when protection took effect.

### Do not use protection settings to avoid ownership decisions

If you want to keep a resource long-term while handing management to another tool, create a handover plan. Simply leaving an extraneous object around does not state who will update, monitor, or own it afterward.

## 9. Distinguishing deletion order, cascading effects, and finalizers

Propagation policy and sync ordering address different aspects. Conceptually:

```text
Sync ordering: when does Argo CD start the prune step?
Propagation: how does Kubernetes handle owner/dependent relationships?
Finalizers: what cleanup condition still holds the object before deletion completes?
```

In foreground deletion, an owner may remain visible while waiting for dependents to be processed; background deletion handles dependents asynchronously in the background; orphan keeps dependents instead of deleting them with the owner. These are Kubernetes mechanisms, not guarantees that workloads or data recover automatically. [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

For objects with finalizers, the API may have accepted the deletion request and set `deletionTimestamp` while the object stays present until cleanup conditions are satisfied. Do not assume every Terminating state means Argo CD has not sent the delete request. [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Illustrative read commands:

```bash
kubectl get configmap old-flags -n inventory-staging -o yaml
kubectl get events -n inventory-staging --sort-by=.metadata.creationTimestamp
```

For an object pending deletion, inspect finalizers, owner references, and related controllers. Switching to orphan or stripping finalizers just to stop the operation from waiting can leave unintended resources behind; address the cleanup blocker according to ownership.

## 10. Mechanisms easily mistaken for prune protection

### IgnoreExtraneous and ignoreDifferences

`IgnoreExtraneous` affects how sync status is computed for extraneous resources; it is not by itself a rule protecting an object from pruning. The compare options documentation also distinguishes comparison behavior from prune choices. [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

Similarly, ignoring a field during comparison does not mean keeping an object if that object is no longer desired. Pruning review must happen at the resource identity/set level alongside field-level diff review.

### Automated sync policy

`automated.prune` and `allowEmpty` belong to automated sync policy. Argo CD documentation notes that manual sync can request pruning separately. Do not rely on automated prune being off or automation's empty-set safeguard to assume a manual action cannot delete many resources. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Desired state suddenly becoming empty is a signal to verify path, values, filters, and source. Distinguish a render failure from a valid yet unintended empty set.

### Application deletion vs. pruning during sync

Application deletion has its own cascade/finalizer mechanisms. Do not assume Application lifecycle options equal pruning options of a single sync. When the object about to be pruned is itself a child Application, also evaluate the child Application's deletion behavior and the resources it manages. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

### Even without prune, still inspect other actions

An operation can involve hooks, replace, or force depending on configuration. Evaluation should not count only prune lines, but review every action that could replace or delete/recreate resources during that deployment.

## 11. Making decisions from concrete evaluation results

Review outcomes can be categorized into these actions:

| Situation | Action to take |
|---|---|
| Every candidate has a clear reason and dependencies have migrated | Proceed per the environment's deployment workflow |
| Resource disappeared due to incorrect render configuration | Fix source/values/path before syncing |
| Object to keep still has active users | Split migration steps or defer deletion |
| Ownership across multiple Applications is unclear | Clarify handover first |
| Data impact not yet evaluated | Check storage lifecycle and recovery capability |
| Candidate list changed since review | Re-render/re-compare and update the decision |

Minimal record:

```text
Application and environment:
Evaluated revision / revision set:
Timestamp of live read:
Resource set allowed to prune:
Reason each resource left desired:
Related dependencies and data:
Active sync/prune options:
Monitoring and recovery conditions:
Change ticket and accountable owner:
```

This list should be concrete enough that someone else would notice if an unexpected resource showed up in the final preview.

## 12. Lab: removing a ConfigMap and comparing with vs. without pruning

This lab uses a dedicated Application, a single Git source, and an existing namespace `gitops-prune-lab`. Do not use data-bearing or shared resources for this exercise.

### 12.1. Creating the initial state

In the lab repository, create directory `labs/prune-review` with two ConfigMaps:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-keep
  namespace: gitops-prune-lab
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-retire
  namespace: gitops-prune-lab
data:
  purpose: retired-feature
```

Illustrative Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: prune-review-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/prune-review
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-prune-lab
```

Replace the repository with real Git, check project/permissions, and create the Application as allowed by your lab. Do not enable automated sync in this exercise.

Commit the initial state, record the SHA, and sync it:

```bash
argocd app sync prune-review-lab --revision REPLACE_WITH_BASE_SHA
kubectl get configmaps -n gitops-prune-lab
```

Verify both `prune-keep` and `prune-retire` exist with appropriate tracking metadata.

### 12.2. Creating a commit removing an object from desired

In Git, delete only the YAML document for `prune-retire`, keep `prune-keep`, and change its `release` value to `lab-v2`. Commit and record the new SHA.

Two types of actions are expected:

```text
prune-keep    → data update
prune-retire  → live object no longer desired
```

Inspect at the exact new SHA:

```bash
argocd app manifests prune-review-lab --revision REPLACE_WITH_NEW_SHA
argocd app diff prune-review-lab --revision REPLACE_WITH_NEW_SHA
argocd app sync prune-review-lab --revision REPLACE_WITH_NEW_SHA --prune --dry-run
```

Record the candidate's identity and why it is safe to delete. In this lab, `prune-retire` is unused by any workload; that is an assumption you must verify yourself in real systems.

### 12.3. Syncing before allowing prune

```bash
argocd app sync prune-review-lab --revision REPLACE_WITH_NEW_SHA
argocd app get prune-review-lab --show-operation
kubectl get configmaps -n gitops-prune-lab
```

Observe the value of `prune-keep`, the continued existence of `prune-retire`, messages, and sync status. If the old resource was not deleted, explain the result via the operation's scope/options rather than assuming the Git commit was not read.

Do not insist the Application must turn green before understanding the remaining extraneous object. The goal of this pass is seeing that applying changes and deleting extraneous resources are two parts to read separately.

### 12.4. Executing the reviewed prune scope

Re-check the diff, revision, and that only the expected candidate is present, then run:

```bash
argocd app sync prune-review-lab --revision REPLACE_WITH_NEW_SHA --prune
argocd app get prune-review-lab --show-operation
kubectl get configmap prune-keep -n gitops-prune-lab -o yaml
kubectl get configmap prune-retire -n gitops-prune-lab
```

For the deleted ConfigMap, reading the old name should return NotFound. Confirm the right context/namespace and read permissions before treating a read error as proof the object is gone.

Report the result with the revision, updated resources, deleted resources, and final operation state. `--revision` chooses the version for the action; still check which source the Application will continue tracking after the lab.

### 12.5. Testing an intentional rename scenario

In a separate practice run, rename `prune-keep` to `prune-next` in Git. Before syncing, predict the count of newly created objects and prune candidates. Compare your prediction against manifests/diff.

This exercise shows how a rename in code review can cause two actions on the cluster. If instead of a ConfigMap it were an endpoint or data resource, the migration plan would require corresponding safeguards.

## 13. Monitoring after pruning starts

Even a sound plan must be verified by execution results:

- Did the operation finish, and which resources were Pruned, PruneSkipped, or failed?
- Is the object gone or does it still have `deletionTimestamp`?
- Were child resources and related assets handled as expected?
- Are remaining workloads ready and serving paths working?
- Are there extraneous resources requiring handover or handling in another change?

If a wrong candidate is spotted before deletion, fix the plan/source and execution scope per process. Once a deletion request has been sent, stopping the operation is not a data undo; determine what already happened and execute an appropriate recovery plan.

For post-prune incidents, gather messages, events, related controller logs, and the deployed revision before running more operations. Reverting Git can restore the manifest, but the new object will not automatically have the same UID, addresses, state, or data as the old object.

## 14. Required outcome before a sync with pruning

An operator should be able to answer three questions: which resource set will no longer be kept in the Application, why that removal matches intent, and what impact extends beyond the direct list.

When those answers are tied to the exact revision, resource identities, dependencies, and active options, enabling prune becomes an explainable deployment action. Afterward, operation results and cluster checks confirm how far the plan executed, rather than relying solely on Sync having been clicked.