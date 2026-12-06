# Checking auto-sync impact during incident response or rollback

## 1. Emergency changes remain inside a reconciliation loop

During incident response, operators may want to edit a field directly in the cluster, redeploy a prior revision, or temporarily hold a state for investigation. If auto-sync remains active and the declarative source has not changed, Argo CD can continue bringing the application back to the state Git describes.

For example, Git asks for `release-b`, yet the on-call engineer edits the live ConfigMap to `emergency-a`. With appropriate self-heal, Argo CD can overwrite it back to `release-b`. Operators see their change "vanish on its own," while the controller is simply enforcing its configured policy.

Therefore, before a recovery action, determine both the target state to achieve and which controllers have write authority over that state. A successful call against the Kubernetes API does not guarantee the change will persist long-term.

This lesson focuses on inspecting auto-sync, pausing at the right scope when needed, handling running operations, choosing a recovery option, and bringing the declarative source to an appropriate state before re-enabling automation.

## 2. Separating three states to cross-check

| Information layer | Example | Meaning during investigation |
|---|---|---|
| Application source configuration | Tracks `main` branch, Helm chart, values, overrides | Identifies the inputs the system continues using |
| Operation revision and result | Most recent sync used commit B | Shows what the operation attempted to deploy |
| Live state and functionality | ConfigMap B, Deployment rolling out, service failing | Shows what actually exists and functions |

These three layers may not align. The branch may have moved to C while operation B is still running. Live workloads may contain partial changes from B even if the operation failed. A rollback may deploy A while the Application remains configured to track the branch holding B.

Do not use the phrase "rolled back" when the only evidence is that a request was accepted. Point to the selected revision, modified resources, and post-recovery checks.

With multiple sources, record each relevant revision/chart/values. A single commit from a values repository is not a complete identifier for images, charts, and other sources.

## 3. Checking policy and operations before acting

Examples use Application `recovery-lab`, Argo CD context `lab-argocd`, and Kubernetes context `lab-cluster`. These are illustrative names and must be replaced with real environment values before acting.

```sh
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
argocd app get recovery-lab --argocd-context lab-argocd -o yaml
argocd app get recovery-lab --argocd-context lab-argocd --show-params
```

Read the Application, project, repository/path/chart, destination, revision, and overrides. Then check:

- Is auto-sync actually enabled or disabled?
- What values do `selfHeal`, `prune`, and `allowEmpty` have?
- Is an operation running, waiting on hooks, waiting on prune, or retrying?
- Does retry permit fetching a new revision?
- Do sync options or resource annotations change apply/delete behavior?

CLI output supports viewing operations, YAML, and parameter overrides per the [`argocd app get` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Verify the right Argo CD server and destination before acting. The CLI's Argo CD context typically selects the management server; Kubernetes context selects the cluster for `kubectl` commands. Switching one context does not automatically change the Application's destination configuration.

## 4. Do not disable only self-heal and assume the system is frozen

Self-heal controls reactions to cluster drift per the corresponding policy. Disabling self-heal may prevent certain overwrites of live state, yet it does not equal disabling all automated sync.

If the source gets a new revision, an automated operation can still be initiated per Application conditions and reapply relevant fields. With multiple sources, a change in one source can lead to an operation affecting resources from another source. The [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) documentation notes that disabling self-heal does not guarantee live changes are preserved in multi-source Applications.

Nor should disabling prune be viewed as pausing deployments. Prune pertains to deleting resources no longer in the target set; creates/updates are separate actions. Conversely, disabling auto-sync is not a policy forbidding manual syncs or direct Kubernetes operations.

Before holding a hotfix in place for investigation, identify what exactly must be stopped: new operations, running operations, retries, or another controller. Each mechanism needs appropriate handling and cannot be inferred from a single checkbox.

## 5. Pausing auto-sync with explicit configuration

Per the current schema, disabled auto-sync can be expressed as follows:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: false
      prune: false
      selfHeal: true
      allowEmpty: false
```

`enabled: false` is what disables it in this example. `selfHeal: true` is kept to illustrate that options may still exist while automated sync is disabled by the `enabled` field. Do not remove the `enabled` field assuming it stays off; `automated: {}` or an unset `enabled` value can be interpreted as enabled under the current schema/mechanism.

For a directly managed standalone Application, the CLI also offers:

```sh
argocd app set recovery-lab --argocd-context lab-argocd --sync-policy manual
```

Policy syntax is described in the [`argocd app set` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/). After changing, re-read the Application YAML to know the actual configuration; do not assume all old options were preserved exactly as in the snippet above.

This action affects deployments and must follow the environment's incident response procedure. Scope it strictly to the target Application and record timestamp, reason, owner, and re-enable conditions. Do not stop the Argo CD controller system-wide simply because one application requires separate control.

On older versions, check the CRD and matching docs instead of applying a new field and assuming it took effect.

## 6. Finding the exact place managing the Application

An Application can be created directly, generated by an ApplicationSet, or managed by a parent Application from Git. In those cases, changes on the child object may be overwritten by the upstream manager.

| Managing source | Where to consider changing policy |
|---|---|
| Directly managed standalone Application | Application config and current update workflow |
| Application declared in Git | The file/source managing that Application |
| ApplicationSet generating Application | Template/generator or a designed temporary-override mechanism |
| Parent Application managing child Application | Child manifest and parent's sync behavior |

For ApplicationSet, documentation provides the `ignoreApplicationDifferences` mechanism to allow certain fields of generated Applications to be changed temporarily. This allowance must be designed for the exact field and scope; do not add a broad ignore across all Applications when handling just one application. See [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

If the system lacks a dedicated pause mechanism, edit the appropriate managing source and confirm the live Application is not re-enabled after reconciliation. Do not rely on one successful edit and stop observing.

Disabling automated sync on a parent Application does not necessarily disable automated sync configured inside a child Application. Check each control layer involved with the workload under recovery.

## 7. Auto-sync off does not prove the current operation has stopped

An already-initiated operation can continue applying resources, waiting for health, or running retries per its stored strategy. After changing policy, read the running operation and decide whether to let it finish or actively terminate it.

```sh
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
```

If a specific operation causing unintended impact must be stopped, Argo CD provides:

```sh
argocd app terminate-op recovery-lab --argocd-context lab-argocd
```

See the [terminate-op reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/) and inspect the exact operation before using it. After the request, monitor status until the stop result is clear; do not conclude solely because the CLI returned.

Terminate does not undo already-updated resources, created Pods, or calls sent to external systems. Kubernetes controllers may still continue processing existing objects per their logic.

Similarly, editing the Application's retry policy must not be used as proof that an already-started retry sequence will immediately vanish. Read the operation's actual strategy and phase. Do not delete status or internal fields to make running indicators disappear from the UI.

## 8. HPA, operators, and other writers still operate

Argo CD is only one component capable of writing to the cluster. Pausing auto-sync does not stop the Deployment controller, HPA, operators, Job controller, or other deployment tools.

For example, editing replicas on a workload managed by an HPA can be adjusted again by the HPA. Editing a Deployment owned by a custom resource can be reconciled back by an operator from the CR configuration. In those cases, the live field reverting is not necessarily Argo CD's doing.

Investigate by ownership relationships and evidence: events, `managedFields`, `ownerReferences`, controller status, and related logs. Do not attribute every automated change to one system merely because the Application uses GitOps.

If an emergency change is needed, choose the right declarative level for the field. Keep HPA policies in the HPA, operator settings in the appropriate CR, and application settings in the managed source. Avoid creating two control loops fighting over one field and repeatedly overwriting each other.

Pausing one reconciliation loop does not freeze the entire system. A recovery plan must explicitly list components that remain active and side effects already dispatched earlier.

## 9. Choosing recovery via Git or an operation rollback

Two common paths must be distinguished:

| Handling path | What it achieves | What still must be done |
|---|---|---|
| Create a recovery/fix source commit | Declarative source describes desired long-term state | Render, review diff, deploy, and verify data/functionality |
| Rollback to deployment history | Redeploys inputs of a selected historical record | Check current source, automation, data, and remaining changes |

Per Argo CD documentation, rollback cannot be executed while automated sync is enabled. Therefore, if choosing the rollback mechanism, verify auto-sync is actually disabled alongside current operations before issuing the request.

Inspect history:

```sh
argocd app history recovery-lab --argocd-context lab-argocd
```

Select by content and revision, do not guess ID numbers:

```sh
argocd app rollback recovery-lab VERIFIED_HISTORY_ID --argocd-context lab-argocd
```

Replace the placeholder with a real History ID. History and rollback commands are described in the [history reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/) and [rollback reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/).

Rollback does not automatically create a revert commit in Git. If the source still describes the incident-causing state, a future operation after re-enabling automation can deploy that state under current conditions. You must return the source configuration to an acceptable target or select a controlled input.

Redeploying old manifests also does not guarantee reversing database migrations, restoring deleted data, or undoing effects on external services. Evaluate data compatibility before choosing a rollback path.

## 10. Checking change scope before recovering

A previous revision might restore an image while simultaneously deleting newly created resources, changing schemas, or requiring configurations that are no longer compatible. Therefore, inspect manifests and diff at the revision you intend to deploy.

```sh
argocd app manifests recovery-lab --argocd-context lab-argocd
argocd app diff recovery-lab --argocd-context lab-argocd
```

Without a revision flag, these two commands inspect according to the current source configuration. If intending to deploy a different revision, use version-appropriate flags to inspect that exact input; do not review the current branch's diff and then deploy a different commit unexamined.

Read the entire set of expected creates/updates/deletes, sync options, hooks, and prune actions. Do not add force, replace, or prune just to make the recovery command finish easily. Those options can alter resource lifecycles and data impact. See [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

With multi-source Applications, you need a compatible input set rather than downgrading only a chart version while keeping unverified new values. With sources tracking moving branches or tags, record the actual resolved revisions.

If a resource was deleted, recreating it with the same name does not mean the same UID identity or the same data. Check references, credentials, storage, and related services per the application contract.

## 11. Hands-on lab: hotfix overwritten by self-heal then recovered via Git

### Preparation conditions

Use standalone Application `recovery-lab`, pointing to Git directory `labs/recovery` on a dedicated lab branch. Destination namespace `recovery-lab` already exists. The Application manages only the illustrative ConfigMap in this exercise, with no hooks, storage resources, or shared services.

Argo CD context `lab-argocd` and Kubernetes context `lab-cluster` are illustrative names. Replace them only with confirmed lab contexts. The exercise includes editing a live ConfigMap to observe drift; the values "bad" and "emergency" are merely data strings and do not cause a real application outage.

The Application's policy is managed at a separate known location. If using Git to manage the Application, the policy file must not be accidentally placed inside the workload directory and create an improperly scoped self-managing Application.

### Step 1: deploy state A

Set the automated policy:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
```

In the workload source, create `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: recovery-demo
data:
  release: stable-a
```

Commit/push A and wait for automated sync. Confirm the operation succeeded and the live ConfigMap has `stable-a`:

```sh
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n recovery-lab get configmap recovery-demo -o yaml
```

The manifest does not set a namespace, so verify the Application places the resource into the lab namespace as expected.

### Step 2: advance source to state B

Change `data.release` to `bad-b`, commit/push B, and wait for automated sync. Record the operation revision and read the live ConfigMap to confirm B.

Here "bad" merely marks the state to recover from in the exercise. There is no Deployment or business check, so do not conclude health is detecting a real incident from this string.

### Step 3: edit live while self-heal remains enabled

Create a local file `emergency-patch.json` containing:

```json
{"data":{"release":"emergency-a"}}
```

Apply the patch to the exact lab ConfigMap:

```sh
kubectl --context lab-cluster -n recovery-lab patch configmap recovery-demo --type merge --patch-file emergency-patch.json
kubectl --context lab-cluster -n recovery-lab get configmap recovery-demo -o yaml
```

After Argo CD detects drift and handles it per policy, re-read the ConfigMap and operation. Expect the data to revert to `bad-b` from the source. Timing depends on system configuration; do not treat a fixed number of seconds as a guarantee.

If the value does not revert, check actual policy, reconciliation status, permissions, ignore rules, and operations. Do not automatically infer self-heal is broken.

### Step 4: pause the right Application and confirm status

Update the policy via the managing source to `automated.enabled: false`, keeping other options as intended. With a directly managed standalone Application, you can use the CLI manual policy path introduced earlier, then inspect the actual YAML.

```sh
argocd app get recovery-lab --argocd-context lab-argocd -o yaml
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
```

Proceed in the lab only when auto-sync is actually off and no applying/retrying operation remains that could overwrite the ConfigMap. Do not blindly terminate an operation you do not understand; in a small lab, confirm the background operation finished before the next step.

### Step 5: create a temporary live change within controlled scope

Reuse the patch file:

```sh
kubectl --context lab-cluster -n recovery-lab patch configmap recovery-demo --type merge --patch-file emergency-patch.json
argocd app get recovery-lab --argocd-context lab-argocd --refresh
kubectl --context lab-cluster -n recovery-lab get configmap recovery-demo -o yaml
```

Expect live to be `emergency-a` while source remains `bad-b`, so the Application may report `OutOfSync`. This is a known temporary state, not a final state to hide.

The observation proves only what occurs under current lab conditions. It does not guarantee another person or controller will not change the resource afterward.

### Step 6: bring the recovered state into Git

Edit source `configmap.yaml` to:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: recovery-demo
data:
  release: emergency-a
```

Commit/push C and clearly record the recovery reason. While auto-sync remains off, refresh so Argo CD receives the new input, then inspect manifests/diff:

```sh
argocd app get recovery-lab --argocd-context lab-argocd --refresh
argocd app manifests recovery-lab --argocd-context lab-argocd
argocd app diff recovery-lab --argocd-context lab-argocd
```

Confirm the target set describes `emergency-a` at revision C. Because live already matches, the data diff may be empty; what matters is that Git and live no longer describe two conflicting targets.

In the lab, you can send a full-Application manual sync to the verified input C to confirm the deployment flow and operation result:

```sh
argocd app sync recovery-lab --argocd-context lab-argocd
argocd app get recovery-lab --argocd-context lab-argocd --show-operation
```

Do not use C's diff to approve an operation if the branch has already received additional changes. When deterministic identification is needed, select the specific revision matching your CLI version and inspect that exact revision.

### Step 7: re-enable automation once the source is right

Before enabling, confirm the authoritative policy source, that the desired state to keep is C, and that no unexpected resource deletions/updates remain. Then restore the automated policy per the lab's goal:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
```

Re-read the Application, operation, and live ConfigMap after the policy takes effect. Expect it not to revert to `bad-b` because the current source already describes `emergency-a`.

The exercise does not require deleting the namespace or Application. Record the final policy, revision C, and observed outcomes so the next person does not think automation is still paused.

## 12. If choosing history-based rollback in a separate test run

The main exercise uses recovery commit C. If you want to practice the rollback mechanism, use a separate run with two confirmed deployment histories A/B, disable auto-sync at the right place, and confirm no operation is running before choosing A's History ID.

After rollback, read the live ConfigMap and operation to confirm input A was applied. Then inspect the current source configuration. If the source still contains B, explicitly record that the cluster is at A while Git's target may be B.

Do not immediately re-enable automation in that conflicting state. Bring target A or an appropriate fix to the source, or update source configuration to a controlled input, then re-verify before continuing.

Do not use `kubectl rollout undo` on a Deployment as proof that the GitOps Application was updated. That is an action at a different layer; sources, dependent resources, and subsequent operations still need verification.

With real data, verify whether running old code against the current schema/data is supported. A successful Kubernetes rollback can still produce business errors if compatibility assumptions no longer hold.

## 13. Preconditions for re-enabling and subsequent verification

Before re-enabling, evidence is needed for the following points:

1. The declarative source and render inputs describe the state to preserve.
2. No poorly understood old operation/retry remains that could continue producing side effects.
3. Live resources, health, and functional checks match recovery goals.
4. Prune, self-heal, retry, and sync options have been reviewed.
5. The source managing the Application will not overwrite with an unintended policy.
6. Emergency out-of-Git changes have been reconciled or have a clear handling plan.

After enabling, observe long enough to see the policy applied and the source received. Check comparison revision alongside operation revision, not just an aggregate color in the UI.

`Synced` is a comparison outcome under Argo CD rules; `Healthy` is a health assessment of resources per configured mechanisms. Both signals must be supplemented by traffic, data, and functional checks in a real incident.

Sync windows can also affect new and running operations depending on version configuration, including `overrun` options on supporting systems. Do not treat time windows as a general guarantee that all writes have stopped. See [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

## 14. Documenting the incident to prevent redeploying the old cause

The record must state the Application/destination, initial policy, incident-causing revision, running operations during intervention, pause actions, modified live state, recovery plan, and final policy.

A brief example for the lab:

> B was auto-synced and self-heal overwrote the edited live value. Disabled auto-sync on the standalone Application, confirmed the old operation finished, and set live to `emergency-a`. Commit C placed the same state into the source. Verified target/live C and re-enabled auto-sync; the ConfigMap keeps `emergency-a` per the new source.

This record explains why the initial hotfix did not stick and why re-enabling automation did not redeploy B to the cluster. Saying "rollback done" does not provide enough information.

If not yet re-enabled, clearly record the reason, missing conditions, and responsible owner. Do not leave auto-sync disabled indefinitely merely because incident symptoms subsided; as source and live continue changing independently, future releases become harder to control.

## 15. Self-check questions

1. Why can editing a live resource be overwritten by Argo CD when self-heal is active?
2. How does disabling `selfHeal` differ from disabling automated sync, especially with multiple sources?
3. After changing policy to turn off auto-sync, what information proves the old operation finished?
4. If an ApplicationSet manages an Application, why is editing the child object once insufficient?
5. Does rolling back by history automatically create a commit fixing the source?
6. When can re-enabling auto-sync bring back the incident-causing state?
7. What can HPAs/operators still do after Argo CD auto-sync is turned off?
8. Why must source, operation revision, and live state be recorded separately in a recovery log?

Incident response under auto-sync requires controlling both declarative intent and executing operations. A recovery is truly stable only when state is verified, the managing source is aligned, and automation continues operating toward an accepted target.
