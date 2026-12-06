# Distinguishing full-Application sync from selective sync

## 1. With the same revision, deployment scope can still differ

A single commit can simultaneously modify an application's Deployment, Service, and ConfigMap. When Argo CD detects these differences, an operator can request syncing the entire Application or select only specific resources. Those two choices create different operation scopes, even though both use the same source revision.

Suppose commit B changes both ConfigMaps `frontend-settings` and `backend-settings`. If only `frontend-settings` is synced, the cluster can end up in a mixed state: frontend follows B while backend still follows A. The selective operation can succeed within its scope, while the Application remains `OutOfSync` because backend has not been updated.

This is the key point to grasp before using selective sync: operation outcome and application-wide sync completeness answer two different questions. A completed operation does not prove all manifests from that commit have been deployed.

After this lesson, you should know how to choose the right scope, read post-operation status, distinguish resource selection from `ApplyOutOfSyncOnly`, and bring an Application back to a consistent state after a limited sync.

## 2. What scope does “full Application” cover?

Syncing the full Application means requesting Argo CD to process the Application's target state set without restricting the operation to a selected list of resources. By default, Argo CD applies the objects belonging to the application; sync options, hooks, and prune policies continue to affect how the operation runs.

This scope is not the entire cluster or the entire namespace. Nor does it inherently include every object created by Kubernetes controllers. For example, if target manifests contain a Deployment, the ReplicaSets and Pods created by the Deployment controller are related resources in the observation tree, not standalone manifests selected by the operator to deploy from Git.

| Scope level | Example | Distinction to keep in mind |
|---|---|---|
| Argo CD server | Where many Applications are managed | Syncing one Application by name does not sync all Applications |
| Application | `shop-lab` | This is the operation boundary under discussion |
| Direct resources in target set | Deployment, ConfigMap, Service | Can be selected for selective sync |
| Controller-generated resources | Pods of a Deployment | Selecting a Pod in the tree is not equivalent to selecting the Deployment manifest |
| Child Application | An Application managed by a parent Application | Applying the child Application object does not mean its inner workloads finished syncing |

If an Application has multiple sources, the target set is generated from those sources according to the Application's configuration. “Full Application” does not mean only a single repository. Conversely, selecting resources does not become a per-source deployment mechanism; you must inspect the final rendered resources and their actual identities.

A full sync also does not mean forcing every Pod to restart. Which fields actually change and how Kubernetes controllers behave determine the impact on workloads.

## 3. Selective sync selects resources for a single operation

Selective sync lets an operator pick a subset of resources via the UI or CLI. Unselected resources may continue differing from desired state, even though they belong to the same commit.

Two important characteristics are stated explicitly in the official documentation: hooks do not run during selective sync, and that sync is not recorded as a deployment history entry to roll back to that exact partial state. See [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Do not interpret the absence of a deployment history entry as meaning there is no trace at all. Current/most recent operation state, resource results, and logs or audits per configuration remain other observation sources. Deployment history serves its own purpose; it is not a complete copy of every operational action.

Resource selection does not edit commits, remove resources from the Application, or change the long-term desired target. When subsequent reconciliation runs, Argo CD still evaluates the full manifest set from the source configuration. If unselected resources still differ, the Application may still require syncing.

Therefore, selective sync fits a task with a clear scope and rationale, accompanied by a plan to handle the remainder. It does not turn a large release into multiple independently verified releases.

## 4. Three mechanisms often lumped together as “syncing only part”

Separate three questions: which Application does the operation target, did the operator select specific resources, and does Argo CD skip objects that are already in sync?

| Approach | How resource scope is determined | Hooks and deployment history |
|---|---|---|
| Normal full-Application sync | No resource list passed to restrict the operation | Uses normal configured sync flow; can record history on success |
| Resource-based selective sync | Operator selects specific resources | Subject to the selective sync limitations noted earlier |
| Full Application with `ApplyOutOfSyncOnly=true` | Argo CD skips re-applying objects already in sync per comparison result | Per current documentation, hooks still run and sync is still recorded in history |

`ApplyOutOfSyncOnly` uses comparison results to reduce how many objects must be applied, which helps with large Applications. It is not an operator-picked resource list. The [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only) documentation clearly distinguishes this behavior from selective sync.

Example configuration on an Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ApplyOutOfSyncOnly=true
```

This is a fragment of Application configuration, not a full manifest. When using it, preserve existing fields and update through whatever actually manages the Application. If the Application is generated by an ApplicationSet or managed by a parent Application, editing the generated object directly may be overwritten by its manager.

Enabling this option does not mean enabling automated sync. “When to start an operation” and “which objects the operation applies” are two separate decisions. Automated sync configuration is described separately in [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

In the current CLI, you can also request applying only out-of-sync resources for a single sync:

```sh
argocd app sync shop-lab --argocd-context lab-argocd --apply-out-of-sync-only
```

If you also add resource filters at the same time, do not use `ApplyOutOfSyncOnly`'s properties to conclude that the operation became a full-Application sync. Check the actual request and test against the exact version you operate.

## 5. Syncing the full Application via CLI and UI

Minimal example for an Application:

```sh
argocd app sync shop-lab --argocd-context lab-argocd
```

Before this command, verify the server, Application, destination, revision, diff, and sync options. `lab-argocd` is an illustrative logged-in context name; it selects the Argo CD server for normal CLI mode, not the destination namespace.

In the UI, open the right Application, inspect the diff, then open the Sync panel. Check the resource set included in the operation. To perform a full-Application flow, ensure no leftover selection filter from a previous action remains active. Checkbox names and positions can differ across versions, so read the resource list and options rather than relying on button placement memory.

Prune is a separate decision. The minimal command does not pass a `--prune` flag to allow pruning. However, read both Application configuration and resource annotations to understand operation behavior; do not infer from command length alone.

In the normal flow, hooks can coordinate pre-deployment checks, main actions, and post-deployment checks. For instance, a failing PreSync can block applying main manifests; a PostSync can run a test once required conditions are met. Phases and waves are described in [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

A full sync is still not an atomic transaction. If part applied and another part failed, determine the actual state of processed resources. Do not assume everything reverted automatically.

## 6. Selecting exact resources with the CLI

The `--resource` flag accepts the format `GROUP:KIND:NAME`. For the core API group, leave the group empty while keeping the leading colon. Namespace can be included in the name portion when needed to distinguish resources with the same name across namespaces.

```sh
argocd app sync shop-lab --argocd-context lab-argocd --resource :ConfigMap:frontend-settings
```

Example selecting two resources:

```sh
argocd app sync shop-lab --argocd-context lab-argocd --resource :ConfigMap:frontend-settings --resource apps:Deployment:frontend
```

Example specifying the resource's namespace:

```sh
argocd app sync shop-lab --argocd-context lab-argocd --resource :ConfigMap:shop-lab/frontend-settings
```

`apps` in the Deployment example is the API group, not `apps/v1`. Kind must match the resource. Take identities from the rendered manifests and Application state rather than guessing from Git filenames. Filter syntax and namespace examples are in the [`argocd app sync` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

The CLI also supports wildcards, exclusion expressions, and resource label filters. Those can broaden or narrow the selection more than expected. When not needed, using explicit names makes operation review easier.

Do not confuse `-l/--selector`, which selects Applications by label, with `--label`, which filters resources inside a sync command. A small slip here can turn an action on one resource into an action across multiple Applications.

If the Application resides outside the default Argo CD namespace, use `--app-namespace` per system configuration to specify the namespace containing the Application object. That flag does not replace the resource namespace and does not alter `spec.destination.namespace`.

## 7. Look closely even when “all resources were selected”

Do not simply count selected resources and conclude the operation is equivalent to a normal sync. How the request is represented can also affect behavior.

In the Argo CD v3.6.3 source code, a sync request with a non-empty resource list causes the execution flow to skip hooks; recording revision history for a successful operation also requires that list to be empty. Therefore, a CLI command that explicitly passes filters matching every current resource must still be treated as a request with resource selection rather than inferring equivalence from the matched count. See [controller/sync.go at v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/controller/sync.go).

This detail is not guidance to rely on internal implementation details for daily operations. It explains why you should use the proper workflow for your intended goal. When you need a full-Application sync with hooks, use the full-Application sync flow and check the active sync strategy and options.

With the UI, do not guess the payload solely from the words “Select all”. A UI version may optimize how the request is sent. When a workflow depends on hooks/history behavior, verify against documentation and testing on your actual system version, along with observed operation results.

## 8. Impact on dependencies and release consistency

Suppose a release consists of three related changes:

- ConfigMap adds a new-version configuration field.
- Deployment uses a new image that requires that field.
- Service changes its port to match the new image.

If only the Deployment is deployed, Pods may run new code while configuration and traffic routing remain in the old state. If only the Service is deployed, traffic may be routed under assumptions not yet valid for the running workload. These are dependencies by application design; being in the same commit does not create a synchronized transaction across them.

Waves can only coordinate what is actually inside the operation's scope, per Argo CD's mechanism. A resource omitted from selection is not automatically added back just because another resource depends on it. Therefore, before selective sync, write down the dependent resources that must be synced together and how compatibility with unchanged parts will be verified.

Also distinguish a resource existing from its effect on the application. A new ConfigMap in the API does not guarantee all running processes have picked up the new configuration. How the application reads configuration requires separate verification.

If a team routinely has to pick the same subset of resources to deploy independently, re-evaluate Application boundaries and release lifecycles. An overly broad Application can force operators into using filters as a recurring release process without the traceability and controls required.

## 9. Operation succeeded, Application still OutOfSync

After selective sync, read state at two levels:

| Question | Observation source |
|---|---|
| Were the selected resources processed successfully? | Operation details and per-resource results |
| Do any resources still differ from the target set? | Comparison and sync status of the whole Application |
| Do workloads meet health conditions? | Resource health and controller statuses |
| Does user functionality work properly? | Functional checks, logs, metrics, and related data |

Basic observation commands:

```sh
argocd app get shop-lab --argocd-context lab-argocd --show-operation
argocd app get shop-lab --argocd-context lab-argocd --refresh
argocd app diff shop-lab --argocd-context lab-argocd
```

The first shows the recent operation. Refresh updates observation data; it does not submit another selective sync. Flags for inspecting operations and refreshing are described in the [`argocd app get` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Do not use a `Healthy` status to dismiss an `OutOfSync` state. Running resources may be healthy under health checks yet still not match the desired release. Conversely, an application may have synced manifests while workloads are not yet healthy.

If you run `app wait --sync` for the whole Application after intentionally leaving a resource unsynced, the wait condition may not be satisfied. That outcome accurately reflects partial state, not a reason to automatically retry the old operation. Check the remaining parts before deciding the next step. Refer to [`argocd app wait` conditions](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

## 10. History and recovery planning

Deployment history should be read alongside the revisions and timestamps of corresponding operations:

```sh
argocd app history shop-lab --argocd-context lab-argocd
```

This command shows Application deployment history, per the [`argocd app history` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/). Do not treat it as a snapshot of the entire cluster or database.

Suppose the last full sync was at commit A, while a selective sync just moved only the ConfigMap to B. You must not record that the entire Application deployed B simply because the selective operation succeeded. The mixed state must be described directly in the record.

If recovery is needed after a selective sync, you may need to update Git to re-declare the desired state or use an appropriate redeployment process. An old full-sync entry remains meaningful for its own scope, but that does not mean a separate rollback entry exists for the mixed state just created.

Before any recovery action, read current state, identify which resources changed, and evaluate data impact. Redeploying old YAML does not automatically reverse migrations, effects on external systems, or data written by the application.

The goal is to bring the system to an understood, traceable desired state while addressing why a partial deployment was needed—not merely turning an aggregate status indicator green.

## 11. Selective sync does not replace prune policy or permissions

Omitting a resource from the current operation is not a long-term retention policy for that resource. Subsequent syncs, automation, or deleting the Application still follow their respective configurations and permissions.

Similarly, selecting a resource does not implicitly authorize deleting it. Prune must be evaluated separately along with lifecycle, ownership, and options like `Prune=false` or confirmation requirements. Do not bundle `--prune` into a selective sync command just to clean up an unrelated discrepancy.

Resource filtering is also not an authorization boundary. It expresses the intent of the requested operation, without reducing the user's or Argo CD's permissions on the destination cluster. Access restrictions must be enforced through RBAC, AppProject, and appropriate Kubernetes authorization.

If automated sync is enabled, resources intentionally left unselected may be reconciled to the target set by a later automatic operation. To observe partial state in a lab, use an Application with a manual policy and no other automation deploying changes. Do not turn off automation on a shared system just to try out the lesson.

## 12. Practice lab: two ConfigMaps and one scoped sync

### Environment setup

Use a lab Application named `selective-sync-lab`, pointing to Git directory `labs/selective-sync`, with destination namespace `selective-sync-lab`. The namespace and Application have been pre-created. The Application uses manual sync, has no hooks, does not enable `ApplyOutOfSyncOnly`, and has no other controller continuously applying these ConfigMaps.

Your account is logged into Argo CD context `lab-argocd`; Kubernetes context `lab-cluster` points to the destination cluster for checking results. Replace both illustrative context names with real lab values. The Sync commands below write to the cluster when run; only execute within a confirmed lab scope.

This exercise needs no Deployments, images, or secrets. Two independent ConfigMaps make operation scope easy to see. They are not used to demonstrate whether hooks run; hook behavior must be verified separately if real deployment workflows rely on hooks.

### Step 1: deploy full state A

Create `frontend.yaml` in the source directory:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: frontend-settings
data:
  release: release-a
```

Create `backend.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: backend-settings
data:
  release: release-a
```

The manifests omit namespaces; the Application must place them into the prepared destination namespace. Commit and push this state, and record commit A. After refreshing, check the rendered manifests and confirm the resource set contains exactly these two ConfigMaps.

Run the initial full sync:

```sh
argocd app get selective-sync-lab --argocd-context lab-argocd --refresh
argocd app diff selective-sync-lab --argocd-context lab-argocd
argocd app sync selective-sync-lab --argocd-context lab-argocd
```

Inspect the operation and both ConfigMaps:

```sh
argocd app get selective-sync-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n selective-sync-lab get configmap frontend-settings backend-settings -o yaml
argocd app history selective-sync-lab --argocd-context lab-argocd
```

Both ConfigMaps should have `release-a`. Record the initial history if the system retains deployment history; history limit settings may prevent older entries from being kept. Do not depend on a fixed ID number.

### Step 2: change both ConfigMaps in Git

Change `data.release` in both files to `release-b`, commit, and push. Record commit B. Do not change names, namespaces, or resource kinds. Refresh the Application, check the diff, and read the live ConfigMaps:

```sh
argocd app get selective-sync-lab --argocd-context lab-argocd --refresh
argocd app diff selective-sync-lab --argocd-context lab-argocd
kubectl --context lab-cluster -n selective-sync-lab get configmap frontend-settings backend-settings -o yaml
```

Expect both targets to be B while both live values remain A. If live has changed, check sync policy and other actors before continuing. Keep the branch free of new commits during practice to avoid comparing two operations using different revisions.

### Step 3: sync only frontend

Check the Application, revision, and diff once more, then submit a request selecting only that ConfigMap:

```sh
argocd app sync selective-sync-lab --argocd-context lab-argocd --resource :ConfigMap:selective-sync-lab/frontend-settings
```

In the UI, the equivalent action is selecting only `frontend-settings` for the operation and verifying `backend-settings` is not in the selection. Use only one path—UI or CLI—for this step.

Read back afterward:

```sh
argocd app get selective-sync-lab --argocd-context lab-argocd --show-operation
argocd app get selective-sync-lab --argocd-context lab-argocd --refresh
kubectl --context lab-cluster -n selective-sync-lab get configmap frontend-settings backend-settings -o yaml
argocd app history selective-sync-lab --argocd-context lab-argocd
```

Observe each output rather than assuming command success is enough. Expect frontend to have `release-b`, backend still `release-a`, and backend's difference to persist when comparing the whole Application.

### Step 4: explain the intermediate state

| Resource or indicator | After state A | After selective sync of frontend at B |
|---|---|---|
| Target frontend | `release-a` | `release-b` |
| Live frontend | `release-a` | `release-b` |
| Target backend | `release-a` | `release-b` |
| Live backend | `release-a` | `release-a` |
| Whole Application | Matched A after reconcile | Still differs on backend |

In the record, write “synced frontend to B; backend remains at A”. Do not write “fully deployed release B”. If a feature requires both values to be B together, compatibility must be verified before creating such an intermediate state in a real system.

No new deployment history entry appearing for the partial state matches the mechanism learned. Do not use the missing entry to conclude the operation did not run; live resources and operation details show the change occurred.

### Step 5: sync the full Application to B

Verify the source revision is still commit B, then drop the resource filter:

```sh
argocd app diff selective-sync-lab --argocd-context lab-argocd
argocd app sync selective-sync-lab --argocd-context lab-argocd
argocd app get selective-sync-lab --argocd-context lab-argocd --show-operation
argocd app get selective-sync-lab --argocd-context lab-argocd --refresh
kubectl --context lab-cluster -n selective-sync-lab get configmap frontend-settings backend-settings -o yaml
argocd app history selective-sync-lab --argocd-context lab-argocd
```

Expect both live ConfigMaps to have `release-b` and no lab data differences remaining after reconciliation updates. Check the actual operation revision and per-resource results. If history is retained, compare the full deployment entry for B against the intermediate state from the previous step.

This lesson does not require deleting the namespace or Application. Clean up the environment per your chosen lab lifecycle process and understand deletion/prune policies before doing so.

## 13. Choosing the mechanism by purpose

| Purpose | Direction to choose |
|---|---|
| Releasing a change with multiple interdependent resources | Inspect the entire diff and use the full sync flow with designed verification steps |
| Reducing API load on a very large Application | Evaluate `ApplyOutOfSyncOnly` and actual impact, measuring in a suitable environment |
| Handling a single resource separately in a well-understood situation | Selective sync may fit if dependencies, traceability, and a plan to reconcile the rest are established |
| Wanting to bypass a failing hook | Investigate the root cause and contract of the hook before altering the workflow |
| A group of resources must release independently on a regular basis | Revisit Application boundaries and release structure |

There is no minimum resource count that makes selective sync automatically safe. Even a single ConfigMap can be shared configuration for multiple workloads. Conversely, an Application containing only independent lab objects lets you test the mechanism without introducing hard-to-assess data coupling.

Before selective sync, have concrete answers to: why select only this subset, what state is the rest in, how will success be verified, and when will the application return to a state fully described in the source.

## 14. Misconceptions to correct

**“Operation succeeded means the entire release was deployed.”** Conclusions must be tied to operation scope. Check whole-Application status and the remaining live resources.

**“Selecting all resources via multiple flags is definitely identical to the unfiltered command.”** Check how the request is represented and version behavior. Use the proper workflow for full-deployment goals.

**“Applying only OutOfSync objects also always skips pre/post steps.”** Do not infer that from object count. Distinguish comparison-based optimization from resource selection.

**“Not selecting a resource means protecting it from all future changes.”** The current selector does not replace lifecycle configuration, permissions, or policies of later operations.

**“No history entry means the resource did not change.”** Read live state and operation details, not just a single observation source.

**“Selective sync is a long-term fix for an oversized Application.”** If used repeatedly as a routine release workflow, redesign scope and change traceability.

## 15. Self-check questions

1. Git modifies two ConfigMaps, but the operation selects only one. Can the operation succeed while the Application stays `OutOfSync`? Describe the target/live values of each ConfigMap.
2. Why must you distinguish the resource list in the request from the count of objects applied successfully?
3. How does `--selector` selecting Applications differ from `--resource` selecting manifests inside an Application?
4. What purpose does `ApplyOutOfSyncOnly` address, and why should the word “selective” not be used loosely for both mechanisms?
5. If a new Deployment requires a new ConfigMap yet only the Deployment is selected, which application contract must you verify?
6. After a selective sync, what should be recorded so the next on-call operator understands the current state?
7. When a subset of resources frequently needs independent releases, which architectural decision should be revisited?

A good answer states the operation scope, the unsynced portion, the actual revision inputs, and the plan to complete or recover. Using the right button or syntax is only one part of a verifiable deployment action.