# Creating Drift Directly in the Cluster and Observing Reconciliation

One of Argo CD's core values is detecting when live state diverges from desired state. To understand this behavior, you can deliberately introduce a small change in a practice environment and observe how the system compares, reports status, and reconciles.

This lesson belongs to the **First Application** chapter. The lab scales a Deployment's replicas from one to two while leaving Git unchanged. The change has a clear scope, an easy-to-read diff, and a clean path back to baseline.

After this lesson, you will be able to:

- Create controlled drift on a resource managed by Argo CD.
- Distinguish spec changes in the cluster from runtime status changes.
- Observe revision, sync status, health, and the resource tree.
- Explain the differences among manual sync, auto-sync, and self-heal.
- Restore the practice state or promote a long-term decision into Git.
- Recognize controllers and diff rules that make results differ from expectations.

## 1. What Is Drift in This Lesson?

Suppose Git declares:

~~~yaml
spec:
  replicas: 1
~~~

The Deployment in Kubernetes also currently has one replica. Then the learner runs `kubectl` to set replicas to two without editing Git.

~~~text
Git desired:  Deployment/hello has 1 replica
Live spec:    Deployment/hello has 2 replicas
Git revision: unchanged
~~~

This is divergence in a managed configuration field, not a new release commit.

Argo CD compares live state against the desired manifests computed from the active source. If the `replicas` field is not ignored and observation conditions are normal, the difference will appear in the diff and sync status.

### Two Control Loops Seeing Two Different Desires

~~~mermaid
flowchart LR
    Git["Git: replicas = 1"]
    Argo["Argo CD reconciliation"]
    Dep["Live Deployment: replicas = 2"]
    Kube["Kubernetes controller"]
    Pods["Create and maintain 2 Pods"]
    User["kubectl scale"]
    Git --> Argo
    Dep -->|"state to compare"| Argo
    User -->|"modify live spec"| Dep
    Dep --> Kube
    Kube --> Pods
    Argo -.->|"restore if policy permits"| Dep
~~~

Kubernetes may create a second Pod because the live Deployment requests two replicas. At the same time, Argo CD may report `OutOfSync` because Git still requests one replica. These two observations do not contradict each other; they reside in two separate control loops.

## 2. Choose Practice Conditions That Are Easy to Explain

Use a dedicated dev Application, for example:

| Attribute | Illustrative Value |
|---|---|
| Application | `hello-dev` |
| Workload namespace | `gitops-lab` |
| Deployment | `hello` |
| Replicas in source | `1` |
| Replicas for drift | `2` |
| Source type | Single explicit Git source |
| First-part mode | Manual sync |
| HPA/operator managing replicas | None in this lesson |

The cluster name must be replaced with your assigned practice context. Do not run this exercise on a workload undergoing a real incident or where someone else is concurrently adjusting replicas.

### Prerequisites to Check

- The Application is `Synced` and the workload is operating normally.
- Rendered manifests actually contain `replicas: 1`.
- No HPA or operator is co-managing replicas.
- No `ignoreDifferences` rule skips the `replicas` field.
- The cluster has enough quota/resources for one additional Pod.
- The learner has permission to scale the Deployment and view status.
- The team permits practice changes in this namespace.
- Git receives no additional changes during the observation window.
- A path exists to reconcile back to baseline afterward.

If the environment does not meet these conditions, use another practice Application or adjust the exercise under the owner's supervision. The goal is to observe a clear single cause and effect.

## 3. Record Baseline Before Making Changes

### 3.1. Inspect Application Details

~~~powershell
argocd app get hello-dev --refresh
argocd app get hello-dev --show-operation
argocd app diff hello-dev
~~~

Record the repository, resolved revision, path, destination, sync policy, and relevant sync options.

If a diff already exists, understand and address it first. If an operation is currently running, wait or coordinate with the operator; do not mix an experiment into an ongoing release.

### 3.2. Inspect Deployment and HPA

~~~powershell
kubectl --context TRAINING_CONTEXT --namespace gitops-lab get deployment hello -o yaml
kubectl --context TRAINING_CONTEXT --namespace gitops-lab get hpa
kubectl --context TRAINING_CONTEXT --namespace gitops-lab get pod -l app.kubernetes.io/name=hello
~~~

`TRAINING_CONTEXT` is a placeholder that must be replaced with a real context.

Having no HPA in the namespace does not prove no other controller exists; check the application architecture and active automations if the `replicas` field appears to get overwritten.

### 3.3. Capture Key Fields in Memory

PowerShell example for a single-source Application:

~~~powershell
$labContext = 'TRAINING_CONTEXT'
$labNamespace = 'gitops-lab'
$labDeployment = 'hello'
$labApplication = 'hello-dev'

$applicationBefore = argocd app get $labApplication -o json | ConvertFrom-Json

$deploymentBefore = kubectl --context $labContext --namespace $labNamespace get deployment $labDeployment -o json | ConvertFrom-Json

$baselineRevision = $applicationBefore.status.sync.revision
$baselineReplicas = [int]$deploymentBefore.spec.replicas

if ($baselineReplicas -ne 1) {
    throw 'This lab requires a baseline of 1 replica.'
}

[pscustomobject]@{
    Application = $labApplication
    Revision = $baselineRevision
    Replicas = $baselineReplicas
    Sync = $applicationBefore.status.sync.status
    Health = $applicationBefore.status.health.status
}
~~~

Verify that the retrieval commands succeeded before using the variables. A native command error or invalid JSON must be handled rather than using empty values as a baseline.

This data helps with later comparison; it is not a full backup for restoring arbitrary kinds of changes.

## 4. Prepare Observation Terminals

You can open two terminals:

- One terminal to perform the change.
- One terminal to watch the Deployment and Application tree.

Example for watching the Deployment:

~~~text
kubectl --context TRAINING_CONTEXT --namespace gitops-lab get deployment hello --watch --output custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas
~~~

Or observe in the UI and re-run CLI commands at key milestones:

~~~powershell
argocd app resources hello-dev --output tree=detailed
~~~

With self-heal enabled, drift may be short-lived. Setting up observation before scaling helps you catch fast changes and prevents misinterpreting "too fast to see" as "the command had no effect."

Detection, queue processing, and sync timing depend on system configuration and state. Do not treat a fixed number of seconds as a guarantee across environments.

## 5. Create a Small Drift Using Scale

After confirming the right context and baseline:

~~~powershell
kubectl --context $labContext --namespace $labNamespace scale deployment $labDeployment --current-replicas=1 --replicas=2
~~~

`--current-replicas=1` sets a precondition on the current replica count. If the environment has already changed from that value, the command can reject rather than silently acting on a different baseline. [kubectl scale](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_scale/)

If the command reports a precondition mismatch, inspect the new state and find who changed it. Do not drop the precondition and loop scale repeatedly to fight a controller.

### Observe Live State Immediately

~~~powershell
kubectl --context $labContext --namespace $labNamespace get deployment $labDeployment

kubectl --context $labContext --namespace $labNamespace get pod -l app.kubernetes.io/name=hello
~~~

Output may progress through these milestones:

~~~text
Live spec changes from 1 to 2.
Kubernetes controller starts increasing Pod count.
New Pod is scheduled, pulls image, and starts.
Ready/available replicas update afterward.
~~~

These steps are not instantaneous. Live spec being two does not mean two Ready Pods already exist.

### What Does Not Change in This Action

The scale command creates no Git commit. Nor does it change the Pod template's image.

For a Deployment, changing only replicas does not create a new Pod template revision as changing the image does. Pod count can scale up on the ReplicaSet matching the current template. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

## 6. Observe Reconciliation in Argo CD

~~~powershell
argocd app get hello-dev --refresh
argocd app diff hello-dev
argocd app resources hello-dev --output tree=detailed
~~~

Under manual mode and lab conditions, expect:

| Data | Expected Result |
|---|---|
| Git revision | Remains at the baseline revision |
| Desired replicas | `1` |
| Live replicas | `2` |
| Diff | Shows difference in the `replicas` field |
| Sync status | May transition to `OutOfSync` once evaluated |
| Health | Depends on Pod scale-up progress and resource capacity |
| Resource tree | May include an additional Pod under the current template |

An illustrative diff, assuming minus is live and plus is desired:

~~~diff
 spec:
-  replicas: 2
+  replicas: 1
~~~

Read the diff tool's headers to verify the actual direction. The verbal statement should be: "the cluster currently has two replicas, while the desired source is still one."

### What Does an Unchanged Revision Prove?

It helps confirm this change originated in live state rather than a Git update in the scenario under study. However, check parameter overrides and active sources as well if the environment is not as simple as assumed.

Do not read only `targetRevision: main`; that is a branch name. The data to compare is the resolved commit at the corresponding state.

### Health May Still Be Good

Two normally running Pods do not make the application match Git. An Application can be `OutOfSync` because replicas differ, while resources still pass health evaluation.

Conversely, lacking resources to schedule the new Pod may keep the workload from reaching ready condition. In that case, distinguish a runtime issue from the drift cause.

## 7. Distinguish Drift Detection from Self-Healing

| Policy | Result to Expect |
|---|---|
| Manual sync | System detects differences; requires authorized operation to reconcile |
| Auto-sync with self-heal | System can automatically restore live state back to source per policy |
| Auto-sync without self-heal | Do not assume every live edit at the same revision triggers sync |
| Another source change or operation occurs | A new sync may run and also affect the drifted field |
| Replicas ignored in diff | Difference may not change sync status as in the sample lesson |

Argo CD describes self-heal as the mechanism enabling auto-sync when the live cluster drifts from source. Auto-sync has rules tied to revisions and parameters; it does not mean every live edit is immediately reverted in every mode. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

### Disabling Self-Heal Is Not a Guarantee That Manual Edits Will Persist

A manual sync or a new source change can still reapply the Git configuration. For multi-source Applications, a change in another source can also trigger auto-sync.

Therefore, any manual edit that needs to persist long-term must go into the appropriate management source. Do not use "it has not been reverted yet" as proof that a change is approved.

### Refresh Is Not Manual Sync

Refresh makes the system re-evaluate data. In manual mode, it does not automatically become an apply command just because drift was detected.

In auto-sync mode, a fresh evaluation may lead to a sync decision per policy. When observing an experiment, read the policy before interpreting results.

## 8. Reconcile the Manual Lab Back to Git

After collecting evidence, return the environment to the chosen state. For the sample lesson, the desired outcome is one replica.

### Re-Check Before Syncing

~~~powershell
argocd app get $labApplication --refresh
argocd app diff $labApplication
~~~

Confirm:

- The source is still the baseline revision or an approved revision.
- The diff consists only of the lab change and understood changes.
- No other operation or actor is intervening.
- Sync options introduce no unexpected behavior.
- Desired replicas is still one.

If other commits or configuration changes occurred during the exercise, re-evaluate instead of forcing an old revision sync just to match your notes.

### Sync the Verified Revision

In the scenario where source is unchanged and baseline remains the approved decision:

~~~powershell
argocd app sync $labApplication --revision $baselineRevision
argocd app wait $labApplication --sync --health --timeout 180
~~~

A sync command can affect resources across the operation scope, not just replicas. Therefore, read the diff and configuration before using it as a restoration step.

The CLI provides `--revision` for sync, and `wait` lets you monitor requested conditions within a finite timeout. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/), [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

### Verify After Reconciliation

~~~powershell
kubectl --context $labContext --namespace $labNamespace get deployment $labDeployment

argocd app get $labApplication
argocd app diff $labApplication
~~~

Expect desired/live replicas to both be one, no lab diff remaining in the Application, and the workload operating normally. Kubernetes may take time to terminate the extra Pod.

Do not delete Pods directly just to make the tree look like before. Let the controller scale down according to the reconciled spec, unless there is a specific approved operational reason.

## 9. Additional Observation with Self-Heal

Perform this section only on a practice Application permitted for policy testing. Before changing anything, record the Application's management source and full initial sync policy.

### Required Configuration

Policy snippet:

~~~yaml
spec:
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
~~~

This is an illustrative snippet, not a complete manifest. Modify only what is needed through the source managing the Application; preserve unrelated options.

If your version has a separate auto-sync enable/disable field, verify the effective state actually permits automated sync. Do not look only at `selfHeal: true` while overlooking a setting that disables auto-sync.

If the Application is managed by an ApplicationSet or parent Application, edit at the appropriate generating source. Direct edits to a child object may be overwritten.

### Repeat from Baseline

1. Confirm Git and live both have one replica.
2. Ensure there is no other diff or active operation.
3. Open observation terminals first.
4. Scale to two using the same `--current-replicas=1` precondition.
5. Observe live spec, diff, operation, and replicas returning to source.
6. Confirm no new workload commit changed desired replicas.
7. Record actual timing and outcomes.

Expect the system to automatically correct replicas from two back to one. The second Pod might not even become Ready—or might not be fully created—before live desired replicas is restored to one.

### Do Not Try to Force Drift with a Scale Loop

If scale keeps getting reverted, that is observation data to explain. Repeatedly writing two replicas can create controller contention, generate load, and make results hard to analyze.

Conclude the optional section by restoring the sync policy to the original decision if the lab only permitted a temporary change, then verify the management source and live Application agree.

## 10. If You Want to Keep Two Replicas Long-Term

This is a different decision from creating drift to observe it.

How to record the decision in Git:

~~~diff
 spec:
-  replicas: 1
+  replicas: 2
~~~

If using Helm/Kustomize, edit the effective values or patch and inspect the rendered output. After review and merge, Argo CD will compare against the new desired state.

Two cases:

| State Before Merge | Outcome to Understand |
|---|---|
| Live is still two | New desired state may match live without changing Pod count |
| Live was already self-healed back to one | New source produces a managed change from one to two |

The distinction is where the decision is stored and how it was approved, not merely the final replica count.

Do not commit a full YAML export from the cluster just to preserve replicas. Change only the intended configuration, avoiding introducing `status` and system metadata into source.

## 11. Why Might You Not See OutOfSync as Expected?

| Observation | What to Check |
|---|---|
| Replicas revert to one very quickly | Self-heal or another controller is writing |
| Live is two, yet diff does not show replicas | Does desired actually declare one? Is `ignoreDifferences` set? |
| CLI cannot read object | Context, namespace, name, and permissions |
| Application still shows old status | Has it refreshed yet, or are there observation/cache errors? |
| HPA sets replicas to a different value | Multiple actors own the field |
| Git revision changed during test | Another release occurred concurrently |
| Diff shows many fields besides replicas | Dirty baseline, changed source/overrides, or mutations |
| Sync fails during restoration | Inspect operation, hooks, permissions, and API errors |
| Extra Pod fails with Pending/ImagePullBackOff | Scheduling or registry conditions, not proof of a broken diff |
| Replicas match, yet health has not passed | Workload still transitioning or runtime error |

### Diff Rules Can Change What Gets Reported

Argo CD allows ignoring fields via JSON pointers or other mechanisms. For example, ignoring `/spec/replicas` causes a replica test to behave differently from an Application without exceptions.

Read the Application and system diff configuration. Do not remove a valid rule for an HPA-managed workload just to make an experiment show a different color. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

A field being ignored during diff also does not guarantee it is untouched during sync. Inspect apply behavior and related sync options, such as `RespectIgnoreDifferences`. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

## 12. Distinguish from Deleting a Pod

Another common test is deleting a Pod and watching it get recreated. That demonstrates Kubernetes self-recovery, but does not necessarily demonstrate drift of manifests directly managed by Argo CD.

For a Deployment declared in Git:

~~~text
Git still has Deployment with replicas = 1.
Live Deployment still has replicas = 1.
A child Pod is lost.
Kubernetes controller creates a replacement Pod.
~~~

Here, the parent resource's spec still matches source. Health may change during recovery, whereas sync status does not necessarily flip to `OutOfSync` the way the scale exercise did.

This is why editing a declared spec field was chosen to observe drift. It cleanly separates Argo CD's configuration comparison role from Kubernetes's loop maintaining child resources.

You do not need to delete a Pod to complete this lesson; you can analyze the scenario using the diagram and available observed states.

## 13. Record Evidence and Close Out the Experiment

A result table you can use:

| Milestone | Git Revision | Desired Replicas | Live Replicas | Sync | Health | Notes |
|---|---|---:|---:|---|---|---|
| Baseline | Recorded revision | 1 | 1 | Synced | Per actual | No other operations |
| After scale | Unchanged | 1 | 2 | Pending evaluation/OutOfSync | Per actual | Scale command succeeded |
| After comparison | Unchanged | 1 | Per actual | Per actual | Per actual | Diff read |
| After reconciliation | Confirmed revision | 1 | 1 | Synced if matched | Meets criteria | No test changes remaining |

Cells are a recording structure, not assumed outcomes. If self-heal is too fast to catch a milestone, record that accurately and supplement with relevant events/operations or Deployment observations.

### Completion Criteria

- Deployment has returned to the chosen state.
- No unexplained diff remains from the experiment.
- Workload is serving normally.
- Sync policy and Application management source match the long-term decision.
- No controller contention caused by practice changes.
- No leftover scale-loop automation or unnecessary watch terminals.
- Notes clearly state who changed what, where it was changed, and which mechanism reconciled it.

You do not need to delete the Application, namespace, or repository just because the drift exercise ended.

## 14. Connection to Real Operational Interventions

During an incident, a manual edit may be necessary to mitigate impact. However, Argo CD does not automatically understand the "emergency" intent behind a `kubectl` command.

Operational procedures need to define:

1. Who is authorized to intervene directly.
2. Which source and controller manage the field about to be edited.
3. Which policy could revert the intervention.
4. Who approves the long-term decision.
5. How to feed that decision back into Git or the authoritative source.
6. Who restores reconciliation and verifies the service post-incident.

The lab is complete when you can explain why live state changed while Git did not, why the system only alerts in one mode and auto-remediates in another, and how to return the environment to a state with clear ownership.
