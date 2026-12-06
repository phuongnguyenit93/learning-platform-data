# Distinguishing auto-sync on source changes from selfHeal on cluster drift

When automated sync is enabled, Argo CD can deploy the desired configuration without requiring users to click Sync for every change. However, automatically deploying when the source changes and automatically fixing a direct change inside the cluster are two situations that must be distinguished. `selfHeal` governs important behavior in the second situation.

For example, Git requests a ConfigMap with `mode: git-b`. Argo CD successfully synced that revision, and then someone directly edits it to `mode: manual-drift`. Argo CD can detect OutOfSync without automatically reverting the value to Git if `selfHeal` is disabled. Conversely, a new commit that changes the desired state can trigger an automated sync and overwrite the value from the source, even while `selfHeal` remains disabled.

This lesson helps you identify the source of a change, read the effective policy, and observe the two mechanisms separately using a ConfigMap in a test environment.

## 1. Separating drift detection from corrective action

The operational flow can be broken down into sequential questions:

~~~text
Source is rendered into desired state
                 |
                 v
Compare desired against live state
                 |
                 v
Is there drift within the comparison scope?
                 |
                 v
Do current policy and conditions permit sync?
                 |
                 v
Execute operation and observe outcome
~~~

Detecting a difference does not automatically equate to fixing the difference. An Application in manual mode can still show OutOfSync; the user decides when to run an operation. When automation is enabled, the controller also evaluates policy, revision, source, prior results, constraints, and operation state.

Therefore, record separately:

| Evidence | What it indicates |
| --- | --- |
| Diff shows differing fields | A discrepancy is visible under the comparison rules |
| Application OutOfSync | Desired and live do not match within the evaluated scope |
| Automated policy enabled | Configuration exists allowing the controller to initiate automatically |
| Operation initiated | A sync action was actually requested |
| Live reverts to source value | A concrete outcome has been observed |

Do not view the `selfHeal` checkbox as an on/off switch for drift detection capability. It relates to handling drift via automated sync, not whether Argo CD can read the difference.

## 2. Two types of changes to distinguish

Suppose an Application has a Git source and is Synced at commit A.

**Source change:** The team merges commit B, changing `data.mode` in the ConfigMap from `git-a` to `git-b`. The branch tracked by the Application moves to B, the rendered manifest changes, and live still holds the old value. Automated sync can deploy B if other conditions permit.

**Live change:** Git and the Application configuration remain at B, but someone patches the ConfigMap in the cluster to `manual-drift`. After the successful sync of B, the desired state is still `git-b`. To automatically re-sync and correct that drift in the basic case, `selfHeal` is needed.

| Characteristic | Source change | Live change after sync |
| --- | --- | --- |
| Starting point | Git/chart/values or render configuration | Kubernetes API, operator, or another controller |
| Desired state | Can change | Remains unchanged in the controlled test case |
| Revision or source set | Can move to new inputs | Remains unchanged in the controlled test case |
| Sync purpose | Deploy the new desired state | Bring live back to the defined state |
| Role of selfHeal | Not a prerequisite for deploying source changes | Allows fixing drift via the corresponding automated mechanism |

This distinction is for observation, not a claim that every commit creates an operation. If a commit does not change the manifests or deployable state, the Application may remain Synced without needing a sync.

## 3. Reading `automated`, `enabled`, and `selfHeal` configuration

Illustrative configuration:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: false
      prune: false
~~~

Meaning:

- `automated` configures the automated sync policy.
- `enabled: true` enables automated sync in versions supporting this field.
- `selfHeal: false` has not enabled automatic drift correction via the self-heal mechanism.
- `prune: false` has not enabled automatic deletion of resources no longer in the desired state during automated sync.

Configuration enabling `selfHeal`:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
~~~

Do not place `selfHeal` at the same level as `automated`:

~~~yaml
# Wrong location for configuring automated sync self-heal
spec:
  syncPolicy:
    selfHeal: true
~~~

Before using the `enabled` field, confirm the running CRD and server support it. With `automated: {}`, or `automated` present with `enabled` omitted/null in versions supporting these semantics, automated sync is treated as enabled. Only `enabled: false` expresses explicit disabling via that field. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Read the effective YAML of the Application instead of only looking at an unapplied file. A correct change in Git that has not reached the Application does not change controller behavior immediately.

## 4. Basic behavior matrix

The following table assumes the source renders successfully, permissions are sufficient, no sync window blocks it, no other operation is running, and no ignore rule hides the tested field:

| Effective automated | selfHeal | Scenario | Behavior to understand |
| --- | --- | --- | --- |
| Disabled | Any | Desired changes or live drifts | Does not auto-start sync under this automated policy |
| Enabled | Disabled | New desired creates difference needing deployment | Can initiate automated sync |
| Enabled | Disabled | Live drifts after successful sync of same inputs | Detects OutOfSync but generally does not auto-sync solely for that drift |
| Enabled | Enabled | Live drifts after successful sync of same inputs | Can initiate self-heal to bring live back to desired |
| Enabled | Enabled | Application Synced but health error | Do not infer it will fix health errors when there is no drift to apply |
| Enabled | Enabled | Source fails to render | No valid manifest for self-heal to rely on |

The word "can" reminds you that policy does not replace execution conditions. A permission error, unreachable source, or running operation still needs handling.

Disabling `selfHeal` is not a mechanism that allows users to keep direct edits permanently. Any appropriate future sync can still reapply the desired state.

## 5. Prune is a separate decision

Distinguish three situations:

| Resource state | Relevant handling direction |
| --- | --- |
| Resource still in desired, deleted from live | May need to recreate the missing resource |
| Resource in both desired and live, fields differ | May need to update the resource |
| Tracked resource exists in live, no longer in desired | May need to prune |

`selfHeal` does not mean `prune`. You can enable `selfHeal` while keeping `prune` disabled. In that configuration, a resource still in the source but deleted directly can be recreated by self-heal, whereas a resource removed from the source is not automatically pruned solely because `selfHeal` is enabled.

Example:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
~~~

This configuration does not mean "everything in the namespace is forced to match Git." Argo CD scopes resource management to the Application; an arbitrary ConfigMap created by another team does not automatically become a deletion target.

When considering prune, read further on tracking relationships, per-resource options, and applied safeguards. Do not enable prune just to verify the `selfHeal` lesson; the lab below does not require deleting resources from Git.

## 6. Why the same revision is not always synced repeatedly

If an Application remains OutOfSync after an operation, endlessly auto-syncing the same inputs could create a loop. For example, only leftover resources remain while prune is disabled; reapplying the same manifests continuously would not resolve the cause.

Argo CD therefore considers information from the previous attempt with the same revision and source/parameter configuration. In the basic case, once an input set has synced successfully, `selfHeal` allows re-running to handle drift occurring afterward. If the previous attempt failed, do not infer that `selfHeal` turns it into an infinite retry loop.

Distinguish:

| Concept | Purpose |
| --- | --- |
| Automated sync | Initiates deployment per policy when state requires reconciliation |
| Self-heal | Handles drift when inputs have already been deployed successfully |
| Operation retry | Retries a failed operation according to limits/backoff |
| Refresh | Updates evaluation data; does not turn an error into success |

To understand an actual operation, read its phase, retry count, revision, and message. Do not edit an unrelated Git line just to create a new commit and treat that as a sustainable fix. If the manifest-producing source does not change and optimization detects no relevant change, such a commit may not have the expected effect either.

Decision branches for OutOfSync, prior attempts, and selfHeal can be referenced in the [application-controller code](https://github.com/argoproj/argo-cd/blob/master/controller/appcontroller.go).

## 7. SelfHeal is not a mechanism to fix every runtime error

Suppose a Deployment manifest in both Git and the cluster specifies image `catalog:2.0`. The container fails due to missing configuration from an external system. The Application may be Synced yet Degraded or Progressing.

Reapplying the same manifest does not fix image bugs, create valid credentials, or open blocked network paths. SelfHeal focuses on bringing live state to desired state; if the desired state contains a flaw, it may continue maintaining that flawed configuration.

Cases to distinguish:

| Event | Component usually primarily responsible |
| --- | --- |
| Container exits and is restarted | Kubelet with restart policy |
| Pod belonging to Deployment is deleted and replaced | Workload controller |
| Replicas edited away from Git and overwritten by Argo CD | Could be sync/self-heal; operation evidence needed |
| Operator recreates child resources | Operator per custom resource spec |
| ConfigMap patched then reverts to desired | Could be Argo CD or another component; verify |

Seeing a Pod reappear automatically is not sufficient proof that Argo CD selfHeal is operating. Read Application status, operations, and resource change history.

SelfHeal also does not write live changes back to Git. To persist an adjustment long-term, put that intent into the authoritative configuration source rather than waiting for Argo CD to commit on your behalf.

## 8. Identifying the policy-managing source

An Application can be managed by a standalone manifest, Helm, ApplicationSet, or parent Application. Editing a child spec directly can be reverted by another controller.

Before changing `selfHeal`, determine:

- Who creates and updates the Application?
- Which file or template holds the policy?
- Does any automated source overwrite `spec.syncPolicy`?
- Is there a mechanism allowing temporary edits on the child Application?
- What evidence shows the new configuration has taken effect?

With ApplicationSet, check the template and modification management rules of the installation. Do not consider a successful `app set` command sufficient if a few seconds later the controller overwrites the old value.

The CLI can configure automated sync and self-heal, but this lesson uses YAML to make the contract clear. If using the CLI to test a standalone Application, record that change and put the final configuration into the proper managing source.

## 9. Conditions for clear lab observation

The lab uses a ConfigMap because its data changes are easy to read and do not require simulating failures on a serving workload.

Preparation:

~~~text
Application: autosync-lab
Application namespace: argocd
Workload namespace: autosync-lab
Source: a dedicated test Git repository and branch
Path: autosync-lab
Primary resource: ConfigMap drift-demo
~~~

Assume no HPA, operator, or other task modifies the ConfigMap; no ignore rule covers `data.mode`; and no concurrent pipeline triggers syncs. Only one person or one exercise session modifies the branch.

The repository below is a sample address and must be replaced with a real source and appropriate access permissions. Target project and cluster must also be verified:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: autosync-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/argocd-labs.git
    targetRevision: lab-autosync
    path: autosync-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: autosync-lab
  syncPolicy:
    automated:
      enabled: true
      selfHeal: false
      prune: false
    syncOptions:
      - CreateNamespace=true
~~~

Create the Application via the environment's management source. If the namespace is pre-provisioned, review the need for `CreateNamespace=true` per team policy. Do not add force, replace, prune, or hooks for the basic exercise.

Place the Application definition file outside the manifest directory that this Application itself reads, to avoid turning the lab into a nested Application management exercise.

## 10. Creating a synced baseline

In the `autosync-lab` directory of the Git source, create:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: drift-demo
  namespace: autosync-lab
data:
  mode: git-a
  marker: release-a
~~~

Commit and push to the test branch. Record the full commit as A. After the Application is created, observe:

~~~shell
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation
argocd app wait autosync-lab --app-namespace argocd --sync --operation --timeout 180
kubectl -n autosync-lab get configmap drift-demo -o yaml
~~~

Do not rely solely on the wait result to assert A has deployed. Read `operationState`, revision, and ConfigMap data. With a resource like ConfigMap, the lesson focuses on configuration values and sync; do not use empty or default health as proof an application is serving users.

Only begin drift cases after the baseline has synced successfully, no operation is running, and live has `mode: git-a`. If the baseline is wrong, subsequent changes will mix initial deployment with drift correction.

## 11. Case A: source changes while selfHeal is disabled

Edit in Git:

~~~yaml
data:
  mode: git-b
  marker: release-b
~~~

Commit and push as B; do not run `argocd app sync` manually. The goal is to observe the controller initiating automated sync.

Re-read the Application and ConfigMap:

~~~shell
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation -o yaml
kubectl -n autosync-lab get configmap drift-demo -o yaml
~~~

Observe the evidence:

1. The tracked branch has resolved to B.
2. Desired manifest contains `mode: git-b`.
3. There is a corresponding automated operation, if the installation displays `initiatedBy` details.
4. The operation finished successfully.
5. Live contains `mode: git-b` and `marker: release-b`.

If using wait, first confirm the comparison has seen revision B. Calling wait while the Application is still Synced at A may complete based on the old state before the controller observes the new commit.

The conclusion of this case is that automated sync can deploy a new desired state even when `selfHeal` is disabled. Do not call this proof of self-heal merely because no human clicked the Sync button.

## 12. Case B: live drift after successful sync of B

Keep the source and policy unchanged. Confirm B synced successfully, no operation is active, and no new commits exist on the branch.

Create a local patch file `live-drift.json` outside the source directory rendered by Argo CD:

~~~json
{
  "data": {
    "mode": "manual-drift"
  }
}
~~~

Patch the lab ConfigMap directly:

~~~shell
kubectl -n autosync-lab patch configmap drift-demo --type merge --patch-file ./live-drift.json
~~~

This is an intentional live change inside the test namespace. Do not place the patch file under the application path and commit it as a Kubernetes manifest.

Request a comparison update:

~~~shell
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation
argocd app diff autosync-lab --app-namespace argocd
kubectl -n autosync-lab get configmap drift-demo -o yaml
~~~

Under the controlled conditions of the exercise, expected observations:

| Data | Value to verify |
| --- | --- |
| Desired | `mode: git-b` |
| Live | `mode: manual-drift` |
| Revision | Still B |
| Sync status | OutOfSync after detection |
| Effective selfHeal | false |
| New operation solely for this drift | Not expected by default |

Record timestamps and operations before and after. If the value reverts to Git on its own, check whether a manual sync, new commit, policy change, or another component wrote to the ConfigMap. A final snapshot alone does not identify which mechanism fixed it.

Do not conclude "live will stay forever" from seeing no change during an observation window. This case demonstrates current behavior under the policy, not permanent ownership for manual edits.

## 13. Case C: a subsequent source change can overwrite drift

Keep `selfHeal` disabled and live at `manual-drift`. Edit Git so desired still specifies `mode: git-b` while changing marker:

~~~yaml
data:
  mode: git-b
  marker: release-c
~~~

Commit and push as C. The target ConfigMap now has a real source change on the same resource. Observe automated sync and the resulting data.

When operation C applies the ConfigMap under the lab configuration, live can revert to:

~~~yaml
data:
  mode: git-b
  marker: release-c
~~~

This explains why disabling `selfHeal` does not guarantee manual edits are preserved. A sync triggered by a source change still applies the resource's desired state, including the drifted field in this example.

If the environment has `ignoreDifferences`, `RespectIgnoreDifferences`, or different apply options, read those rules before predicting specific fields. The basic case intentionally omits them.

In a multi-resource Application, apply scope may also depend on options to apply only OutOfSync resources or other settings. Making the change on the same ConfigMap gives the lab clearer causality rather than expecting every unchanged resource to be reapplied.

## 14. Case D: enable selfHeal and create new drift

After Case C, bring the baseline back to a matched state: live has exact Git values, operation C succeeded, and no operation is running.

In the source managing the Application, change:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
~~~

Read the effective Application YAML to confirm. If updating the policy also moves a source revision, wait for a stable state and record the new baseline before introducing drift. Do not use drift that already existed while changing the policy as the sole proof, since multiple inputs changed simultaneously.

Once the new baseline is Synced, patch the same ConfigMap again using `live-drift.json`. Keep Git and parameters unchanged during observation:

~~~shell
kubectl -n autosync-lab patch configmap drift-demo --type merge --patch-file ./live-drift.json
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation
~~~

Observe until the value returns to desired. You can use:

~~~shell
argocd app wait autosync-lab --app-namespace argocd --sync --operation --timeout 180
kubectl -n autosync-lab get configmap drift-demo -o yaml
argocd app get autosync-lab --app-namespace argocd --show-operation -o yaml
~~~

Self-heal evidence to record:

- Effective policy has `selfHeal=true` and `automated` enabled.
- Drift was created on live.
- Relevant source/revision and parameters did not change during the test case.
- Corresponding reconciliation behavior occurred and the operation was read in context.
- Live was restored to the desired value.

Sync status can transition very quickly, so OutOfSync is not always caught on screen. Successful patch output, timestamps, operation details, and the value returning to Git help reconstruct the sequence.

## 15. Bonus case: missing resource vs. extra resource

If you want to extend within the same lab namespace, you can test recreating a ConfigMap that is still in desired. Only perform this after finishing the earlier cases and understanding this deletes the lab resource:

~~~shell
kubectl -n autosync-lab delete configmap drift-demo
~~~

With `selfHeal` enabled and other conditions permitting, observe the resource being recreated from the source. Check UID and data to distinguish a recreated object from a stale read.

Do not apply this deletion case to PVCs, business Secrets, or custom resources with external side effects. The bonus goal is solely to understand the "desired present, live missing" direction.

Conversely, removing the ConfigMap from Git is the "live present, desired gone" direction. With `prune=false`, do not expect `selfHeal` to delete it automatically just because it is enabled. These two cases operate in opposite directions and require separate policies.

You do not need to run the bonus case to complete the main lesson; the first four cases suffice to distinguish deploying a new source, uncorrected drift, and self-heal.

## 16. Reconciliation speed is not an instant guarantee

Between a change and an action there can be detection time, cache updates, revision resolution, backoff waits, and operation processing. Git webhooks help notify source changes; cluster resource events are a separate observation stream.

A refresh requests an evaluation update but does not bypass permissions, sync windows, or operation conditions. Do not treat a fixed number of seconds in a document as a guarantee that every drift must be corrected within that exact time.

If measurement is needed, record milestones:

| Milestone | Evidence example |
| --- | --- |
| Change started | Commit pushed or live patch succeeded |
| Argo CD observed | Comparison revision or OutOfSync status |
| Operation started | `startedAt`, `initiatedBy`, `revision` |
| Apply completed | Resource result and live data |
| State stabilized | Sync status and expected resources |

A sync window can block automated sync even with `selfHeal` enabled; read window and project status when diagnosing. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

If the source receives new commits very rapidly or multiple systems write to the resource, an isolated environment is needed to measure the mechanism accurately. Increasing timeouts does not resolve input ambiguity.

## 17. Important exception with multiple sources

An Application can combine a chart from a first source with values from a second source. When one source changes, the entire desired manifest set can be re-rendered and an automated sync may be initiated.

Suppose:

~~~text
Source 1: chart version 3.2.0
Source 2: values commit V1
Live: a field was manually edited
selfHeal: false
~~~

Then values move to V2 and change the manifests. A sync for the new source set can overwrite the manual edit on the corresponding resource, even though the chart remains 3.2.0.

Therefore, do not treat "the source containing this file did not change" as a guarantee that resources from it are untouched. The combined revision set and render output are the inputs to track. Record sources, revisions, and parameters from the same comparison or operation, without mixing lists from different timestamps.

Disabling `selfHeal` is not a reliable pause solution for a multi-source Application while other sources continue releasing. If you need to prevent automated deployments during an intervention, manage the automated policy appropriately and verify at the source controlling the Application.

## 18. Dividing ownership with other controllers

Some discrepancies are valid results of another controller. For example, an HPA adjusts replicas based on load demand; an operator updates a field it is responsible for managing.

If Git continuously requests one value while another controller continuously writes another, enabling `selfHeal` can create a contention loop instead of stabilizing the system. An HPA is a controller that scales workloads according to configured metrics. [Kubernetes Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)

Before ignoring drift, determine:

- Which fields belong to Git management?
- Which fields are legitimately adjusted by another controller?
- Does Git need to declare that field?
- Does diff need to ignore a narrow scope?
- Does sync need to respect ignored fields when the resource already exists?

Argo CD allows ignoring differences by path or manager. Ignoring during diff and preserving during sync are two distinct decisions; `RespectIgnoreDifferences` is intended to handle the sync phase for existing resources. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/), [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

If a drifted field is excluded from comparison, it may not cause the Application to become OutOfSync. In that case, do not use "`selfHeal` did not fix it" to conclude the controller is broken; first check whether that field falls within the chosen management scope.

Avoid ignoring the entire `spec` just to stop contention on one field. Doing so can mask changes that Git genuinely needs to control.

## 19. Diagnosing unexpected outcomes

| Symptom | What to check |
| --- | --- |
| Source changes but no auto-sync | Tracked revision, whether manifests changed, whether automated is effective |
| Drift does not show OutOfSync | Diff rules, ignored fields, correct Application/resource |
| OutOfSync but does not self-fix | `selfHeal`, previous sync result, sync window, running operation |
| `selfHeal=false` yet live reverts to Git | New source/parameter, manual sync, CI, or another controller |
| `selfHeal=true` yet source fails | Rendering, repository permissions, dependencies, comparison message |
| Newly changed policy reverts | ApplicationSet, parent Application, or source managing spec |
| Resource written back and forth | Two controllers managing the same field |
| Pod failing yet no new sync | Configuration drift vs. health/runtime error only |
| Only extra resources remain | Whether prune is disabled or restricted |

Common read commands:

~~~shell
argocd app get autosync-lab --app-namespace argocd --refresh --show-operation -o yaml
argocd app diff autosync-lab --app-namespace argocd
argocd app resources autosync-lab --app-namespace argocd
kubectl -n autosync-lab get configmap drift-demo -o yaml
~~~

Verify kube-context before running `kubectl`. The Argo CD client context and Kubernetes client context are two separate configurations.

If an operation fails, address the specific error rather than enabling `selfHeal` and waiting indefinitely. If live changed due to another system, identify the writer before changing GitOps policy.

## 20. Completion criteria

After the exercise, build an actual results table:

| Case | Policy | Source changed? | Live drift? | Observed operation | Live result |
| --- | --- | --- | --- | --- | --- |
| Source A to B | Auto on, heal off | Yes | Live had prior version | Record revision and timestamp | Value B |
| Patch after B | Auto on, heal off | No | Yes | Record yes/no with reason | Observed value |
| Source to C | Auto on, heal off | Yes | Present from prior case | Record revision C | Value from desired C |
| Patch new baseline | Auto on, heal on | No | Yes | Record reconciliation evidence with same inputs | Reverted to desired |

Completed when you can explain the evidence for each case, especially why `selfHeal` disabled can still overwrite manual edits when a subsequent sync occurs.

Self-check questions:

- Is drift detected by comparison or by the `selfHeal` flag?
- Git did not change yet replicas were overwritten: is it definitely Argo CD?
- Why might Synced yet Degraded not trigger a self-heal?
- Why should `selfHeal` and `prune` be treated as two separate options?
- With multiple sources, which revisions must be kept to explain an operation?
- During an emergency intervention, why is disabling `selfHeal` alone insufficient to preserve live state?

The right understanding is identifying where the change originated, what the desired state was at that time, and which policy permitted the operation. Once those three points are clear, you can enable appropriate automation and diagnose drift without confusing it with runtime failures or a release from a new source.
