# Evaluating allowEmpty when a manifest set becomes empty

When an Application manages resources but the new render output contains no resources, automated sync with pruning faces the prospect of deleting all managed resources. `allowEmpty` is the option that permits this empty situation to pass through the corresponding safeguard of the automated policy.

The decision to enable this flag must be based on application lifecycle intent and evidence about the render inputs. An empty set can be the result of planned decommissioning, or it can come from an unintended change in values, filters, or overlays.

This lesson belongs to the **Automated Sync** chapter of the **DEVOPS_ARGO_CD** module, focusing on how to evaluate an empty desired state in a GitOps flow and verify impact before, during, and after permitting deployment.

## 1. "Empty" must be understood at the render output

Desired state is the set of Kubernetes resources that Argo CD produces from the Application's sources. The number of files remaining in the repository is not the number of desired resources.

| Observation in source | Can we immediately conclude desired is empty? |
|---|---|
| A directory no longer has a Deployment file | Not yet; Services or other sources may remain |
| Helm values disable the main feature | Not yet; the chart may still generate other resources |
| Kustomize no longer references resources | Must build with the exact configuration to confirm |
| One source only holds values for a chart | That source generating no resources on its own can be by design |
| Render tool returns an error with no stdout | Must not be treated as a successful render with an empty set |
| Render succeeds with zero Kubernetes objects | Evidence of an empty set; still must determine if intended |

Kustomize example:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources: []
```

The file still exists in Git, but this configuration places no resources into the output set. Conversely, a repository containing many YAML files does not guarantee the Application is reading the right path or that those YAMLs are still built into desired state.

### Separating two questions

```text
Did rendering succeed and return zero resources?
Does that zero-resource result match the intent of the change?
```

A syntactically valid result can still violate deployment intent. `allowEmpty` cannot answer the question of the author's intent by itself.

## 2. Configuration location and relationship to other flags

The relevant configuration snippet on the Application:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: false
      allowEmpty: false
```

The fields have distinct roles:

| Field | Question it controls |
|---|---|
| `enabled` | Should the controller initiate automated sync? |
| `prune` | Should resources no longer in desired be automatically deleted? |
| `selfHeal` | Should drift originating only in live be automatically corrected? |
| `allowEmpty` | Should an empty set be permitted in auto-prune? |

According to the documentation, `allowEmpty` defaults to `false`; to automatically delete all resources when desired is empty, it must be evaluated alongside automated prune. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Explicit declaration makes the choice visible to reviewers. The policy structure is part of the Application spec, not placed on a Deployment or arbitrary annotations. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### Conceptual decision table

The table below assumes desired rendered successfully with no remaining resources, live still holds resources within the Application scope, and no other operation is processing:

| Automated active? | Auto-prune? | allowEmpty? | How to read the policy |
|---|---|---|---|
| No | Any | Any | This policy is not used to initiate auto-sync |
| Yes | No | No or Yes | Automated deletion of extraneous resources is not permitted |
| Yes | Yes | No | Safeguard active to block an automated run that could delete everything |
| Yes | Yes | Yes | The empty case is permitted past that check |

This table indicates permission, not a guarantee that an operation will always start or every object will definitely be deleted. Other conditions must still be satisfied.

## 3. Where does the safeguard sit?

The flow can be understood as follows:

```mermaid
flowchart TD
    A[Read source and render] --> B{Render error?}
    B -- Yes --> C[Investigate source or tool error]
    B -- No --> D[Compare desired and live]
    D --> E{Eligible for auto-sync?}
    E -- Not yet --> F[Read status and waiting reason]
    E -- Yes --> G{Auto-prune could delete all?}
    G -- Yes --> H{allowEmpty permits?}
    H -- No --> I[Block initiation per empty check]
    H -- Yes --> J[Proceed to create operation]
    G -- No --> J
    J --> K[Execute per permissions and sync options]
```

In the controller, the relevant check runs before scheduling an automated operation; when auto-prune is enabled and `allowEmpty` does not allow it, the controller checks the resources to prune and can record an error condition instead of starting a new operation. [autoSync processing path](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

This explains a confusing observation: the Application has read the new revision and is OutOfSync, yet the operation state still describes the previous deployment. Having no new delete operation does not mean the controller has not seen the commit.

Read conditions, messages, source revision, and resource states together. Do not look only at the most recent sync result line.

## 4. Distinguishing an empty render from a render error

The two cases have different handling paths:

| Case | Signals to verify | Handling |
|---|---|---|
| Repository access error | Auth, TLS, network, or revision error | Fix access and source |
| Invalid path | Directory not found or wrong source configuration | Fix Application/owning source |
| Helm/Kustomize/plugin failure | Error exit code and tool message | Fix build cause |
| Render succeeds with 0 objects | Valid output and no objects | Evaluate empty set intent |
| Script captures only stdout and ignores errors | Looks empty but lacks execution result | Fix observation step before deciding |

Do not enable `allowEmpty` to fix repository, YAML, or plugin errors. This flag does not turn a failed render into a valid application configuration.

### Example reading manifests with command error checking

For a single-source Git Application:

```powershell
$rendered = argocd app manifests empty-review-lab --revision REPLACE_WITH_COMMIT_SHA
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read manifests at the revision under review'
}
$rendered
```

Replace the SHA with a real commit. The command supports fetching manifests at a selected revision; for multiple sources, use the appropriate revision set. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

An advanced check script should parse YAML into objects and verify execution status. Counting stdout lines or `---` separators easily confuses comments, empty documents, and real objects.

### Local rendering aids investigation; Argo CD's output must still be read

Local builds help pinpoint causes quickly, but tool versions, options, values, and source access permissions must be accounted for. A local command succeeding with different inputs does not prove repo-server renders the same output.

Record actual inputs rather than sending a screenshot of a terminal with empty output.

## 5. Identifying why the desired set became empty

Causes that can produce a valid yet unintended empty set:

- Values disable all conditional template groups.
- An overlay accidentally drops the base/resources during refactoring.
- Directory or plugin filters exclude all resources.
- The Application points to the wrong environment/path that still happens to be valid.
- A chart or generator changes how conditions are structured.
- A render script handles input errors by outputting an empty result.

There are also valid goals:

- Retiring a preview environment that has reached end of life.
- Decommissioning an application after fully migrating to another system.
- Retaining the Application to represent a temporary state with no workloads.
- A lifecycle workflow designed to transition between having resources and having none.

The flag value must follow the end goal, not a desire to silence a current warning.

### Cause records should be specific

```text
Insufficient: "manifest empty so enable allowEmpty".

More specific:
"Preview environment PR-248 closed. Revision X removes all resources
for this environment after verifying no active users or data
need retention. The Application is kept to trace the decommissioning process."
```

The example above illustrates how to describe intent. For data or shared environments, decommissioning conditions must reflect actual ownership.

## 6. Important limitation: this is not a deletion count threshold

`allowEmpty: false` does not mean every change deleting many resources is blocked. If desired still retains a subset of resources, deleting the rest is evaluated under normal pruning scope.

Conceptual example:

```text
Before: 40 resources
After:  1 ConfigMap still remains in desired
```

The desired set is not empty, even though critical workloads may have disappeared. Therefore, do not use this flag as the sole rule to detect abnormal drops in resource count.

Additional useful checks in the source pipeline:

| Check | What to detect |
|---|---|
| Pre/post-render resource list | Which resources disappeared, not just the total count |
| Required resource kinds per environment | Workloads/routes that must exist but were dropped |
| Namespace and cluster scope | Content moved to the wrong location |
| Large percentage drop | A refactor dropping most of desired |
| Recorded decommissioning intent | Whether an empty set is an intentional choice |

These are check design suggestions, not built-in behaviors automatically provided by `allowEmpty`.

### Do not add "placeholder" resources to bypass checks

If the goal is to decommission the entire application, keeping a ConfigMap solely to keep desired non-empty makes intent harder to understand. If a retained resource serves a real function, describe that function and evaluate the remaining deletions separately.

## 7. Evaluating the final set when an Application has multiple sources

A multi-source Application renders and combines content from its sources. One source generating zero resources does not automatically mean the Application's overall desired set is empty. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Example:

```text
Source A: application chart       → 8 resources
Source B: values repository       → 0 resources generated directly
Source C: extra manifests         → 1 resource
Final set                         → still has resources
```

A values source does not need to generate objects directly to participate in rendering the chart. Conversely, if the chart stops generating workloads while the extra source still has one ConfigMap, the application may lose its primary function even though the final set is non-empty.

When investigating:

1. Record the revision set per source.
2. Inspect the Application's render output.
3. Identify which source caused resources to disappear.
4. Evaluate the final resource set and remaining functionality.

Do not substitute source count, repository count, or values file count for evidence of desired state.

## 8. Permitting empty still requires evaluating actual deletion feasibility

After allowing the empty case, deletion still depends on cluster permissions, sync options, confirmation requirements, and Kubernetes mechanisms.

For example, `Prune=false` can retain an object, `Prune=confirm` requires confirmation, and propagation choices affect dependent handling. These are separate mechanisms from `allowEmpty`. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Impact assessment table:

| Object in removed set | What must be known |
|---|---|
| Deployment or StatefulSet | Which workloads will stop, and is traffic handover complete? |
| Service/Ingress/route | Are clients, DNS, and endpoints still in use? |
| Secret/ConfigMap | Do other workloads or systems still reference them? |
| PVC/PV | What data must be kept, and what are reclaim policy and recovery? |
| Namespace | Are there other resources or owners inside? |
| Custom resource | Does a controller clean up external resources? |
| Child Application | Which resources will the child Application's deletion affect? |

For PVC/PV, whether storage is retained or deleted depends on the corresponding configuration and lifecycle. Recreating manifests does not automatically recover deleted data. [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

### Deletion pending completion

An object may have received a delete request yet still hold a finalizer. `deletionTimestamp` and the controller responsible for cleanup help explain that state. [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Do not treat any object still appearing in the API as proof that `allowEmpty` is not working. Determine whether the operation started, requested deletion, or is blocked at a specific step.

## 9. Distinguishing three operations with different lifecycles

| Situation | Directly controlled target |
|---|---|
| Desired of an existing Application becomes empty | Workload resource set belonging to that Application |
| Deleting the Application object | Application lifecycle and cascade/finalizer mechanism |
| ApplicationSet stops generating an Application | Application lifecycle managed by generator/controller |

`allowEmpty` in an Application's automated policy is not a switch protecting against an ApplicationSet deleting that Application. ApplicationSet has its own ownership and resource deletion mechanisms that must be evaluated. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Similarly, a manual sync requesting pruning is a separate action. Do not use `allowEmpty: false` as proof that all manual deletion paths are locked; the CLI allows requesting prune within an operation scope. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

When reporting "protected against wiping everything," state clearly which path was checked and which paths still require corresponding controls.

## 10. Decision workflow before enabling allowEmpty

A review sequence you can use:

1. Lock down the Application, environment, and revision/revision set to evaluate.
2. Confirm read/render succeeded and record the final desired set.
3. Explain the cause of the empty set and match it against the change goal.
4. List managed live resources and impact upon removal.
5. Confirm ownership, dependencies, data, and receiving parties if any.
6. Read the full policy/options along with current operation state.
7. Edit at the policy-owning source and monitor impact after applying.

Decision record:

```text
Application/instance/environment:
Sources and revisions checked:
Evidence of successful render with empty set:
Goal of the empty state:
Affected resources and data:
Handover or decommissioning conditions:
Policy values before/after:
Observed outcome after applying:
Plan to return application to required state if an incident occurs:
```

### Edit at the true owning source of the Application

If the Application is managed by an ApplicationSet or parent Application, edit the template/source generating the Application. A direct patch reverted by a parent layer can make the flag value flip back and forth and confuse observation.

If using the flag for a specific decommissioning event, describe the policy afterward: keep empty capability long-term or return configuration to the default choice. Do not let a change made for a single event become a setting nobody remembers the reason for.

## 11. Lab: observing empty-set protection with Kustomize

The lab uses two ConfigMaps, a single-source Git Application, and an existing `gitops-empty-lab` namespace. This namespace is created outside the Application and is not a resource in the lab's desired state.

The goal is to see the difference between an empty set blocked by policy and an empty set permitted for decommissioning. Do not use PVCs, shared Namespaces, or data resources for the exercise.

### 11.1. Create the initial source

Lab repository structure:

```text
labs/empty-review/
  kustomization.yaml
  configmaps.yaml
```

`kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: gitops-empty-lab
resources:
  - configmaps.yaml
```

`configmaps.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: empty-review-a
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: empty-review-b
data:
  release: lab-v1
```

Argo CD supports rendering Kustomize directories based on configuration at the source path. Verify the environment's exact version/options when reproducing. [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

### 11.2. Declare the Application with empty-set protection

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: empty-review-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/empty-review
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-empty-lab
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: false
      allowEmpty: false
```

Replace the repository with the real source, and check project/permissions and schema version support. The Application file is managed outside the workload directory so it does not become a resource keeping the lab's own desired set non-empty.

Commit the initial source, create the Application per the lab workflow, and observe automated deployment:

```bash
argocd app get empty-review-lab --refresh --show-operation
kubectl get configmap empty-review-a empty-review-b -n gitops-empty-lab
```

Proceed only when both ConfigMaps are deployed, have proper tracking, and no operation is running.

### 11.3. Create an intentional empty desired set

Edit `kustomization.yaml` in Git to:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: gitops-empty-lab
resources: []
```

You can keep `configmaps.yaml` in the repository; because it is no longer referenced in this build, it does not belong to the render set. This practice clarifies the difference between a file still existing and a resource still desired.

Commit, push, and record the new SHA. Check the exact revision:

```bash
argocd app manifests empty-review-lab --revision REPLACE_WITH_EMPTY_SHA
argocd app get empty-review-lab --refresh --show-operation
argocd app diff empty-review-lab
kubectl get configmap empty-review-a empty-review-b -n gitops-empty-lab
```

Confirm manifests are read successfully and are empty. Read conditions/messages to recognize the protection decision. The two live ConfigMaps should be monitored for actual status; do not issue manual sync with prune in this run because it changes the path under test.

Questions to answer:

- Has the controller read the empty revision yet?
- Is the desired set genuinely empty or did the render command error?
- Is there a new delete operation or only a blocking condition?
- Does the displayed operation state belong to the previous revision?
- Do the two ConfigMaps still exist?

### 11.4. Evaluate and allow decommissioning in the lab

Re-read the candidate list and confirm only the two lab ConfigMaps are present, with no users or data requiring retention. Then edit the Application policy source:

```diff
     automated:
       enabled: true
       prune: true
       selfHeal: false
-      allowEmpty: false
+      allowEmpty: true
```

Apply through the Application-managing source per the lab model. Once the new policy takes effect and conditions are met, the operation may start immediately; prepare observation beforehand.

```bash
argocd app get empty-review-lab --refresh --show-operation
kubectl get configmap empty-review-a -n gitops-empty-lab
kubectl get configmap empty-review-b -n gitops-empty-lab
```

After deletion completes, commands reading those names are expected to return `NotFound`. Distinguish `NotFound` from permission errors, network errors, or reading the wrong context.

Confirm the Application object and the externally created namespace remain, then read sync status and operation result. Do not use the status of those two objects outside the desired set to conclude the workload set is non-empty.

### 11.5. Return the lab to a resource-bearing state

Restore the `configmaps.yaml` reference via a new commit, confirm desired has two ConfigMaps, and return the policy to the intended post-lab setting. Observe the resources being recreated from Git.

Recreated resources are new objects; recreating ConfigMaps in the lab does not demonstrate restoring deleted data of a stateful application.

## 12. Investigating unexpected results

| Symptom | Hypothesis to check |
|---|---|
| No manifest output | Command error or genuinely empty render? |
| `allowEmpty: false` yet many resources deleted | Does desired still contain resources, or was the operation manual? |
| `allowEmpty: true` yet no new operation | Is automated active, and has the controller read the revision/policy? |
| Newly changed policy reverts to old | Which values is the parent layer/ApplicationSet managing? |
| Operation ran yet resources retained | Sync options, confirmation, permissions, or scope |
| Resource stuck in Terminating | Finalizer, cleanup controller, or dependencies |
| One source empty yet app non-empty | Which resources do the other sources still generate? |
| History lacks new delete run | May be blocked before initiation; check conditions |
| App Synced yet service stopped | Empty desired state may have been executed as configured; check intent |

The last item is especially important: a successful sync status describes matching the declaration. If the declaration permitted decommissioning the entire application, the system no longer serving may match the declaration yet violate the original business goal.

## 13. Responding when an empty set is unintended

First record the revision, live policy, message, and current operation. Determine which of three milestones the system is at:

```text
A. No delete operation yet
B. Operation already sent partial delete requests
C. Resources have been completely decommissioned
```

At milestone A, fixing the source causing emptiness or the policy per ownership can avoid an unintended operation. At milestones B/C, inspect what occurred and execute the corresponding recovery plan.

Disabling automated sync or setting `allowEmpty` to `false` does not undo delete requests already sent. A Git revert can redeclare objects, while data, external assets, and object identities must be evaluated separately.

After remediation, add checks at the point where intent was lost: values, overlays, render pipeline, Application paths, or decommissioning workflow. A fix with a specific cause makes future decisions to use `allowEmpty` more accurate.

## 14. Expected outcomes when evaluating allowEmpty

You should be able to explain how the empty desired set was produced, why that state is valid or invalid, which resources are affected, and which policy is in effect.

Choose `allowEmpty` based on a documented application lifecycle. When combining render evidence, pruning scope, and execution outcomes, operators can distinguish an intentional decommissioning from a source configuration that accidentally makes the application disappear.
