# Handling Auto-Sync Before Argo CD History Rollback and Resyncing the Canonical Source

Rolling back from Argo CD deployment history can temporarily restore a previously deployed version. However, if the desired source still requests the faulty version, re-enabling automation can reintroduce the failure. Therefore, you must handle both the rollback operation and the GitOps control source.

The key workflow is: identify the known-good version, hold auto-syncing actors, effectively disable auto-sync, roll back to a verified history ID, verify runtime, return the canonical source to the good state, and only then restore automation.

This lesson focuses on rolling back from Argo CD history. It is not a Helm release rollback, not `kubectl rollout undo` on a Deployment, and not a full cluster or data backup.

## 1. Two different types of recovery

| Method | Primary Change | What to Understand |
|---|---|---|
| Revert/update GitOps source then sync | Canonical desired state is fixed first | Typically keeps Git and live aligned |
| Rollback from Argo CD history | Initiates an operation based on a prior deployment | Current desired source has not necessarily changed |

Example:

~~~text
Git main still requests B
Cluster is running B and failing

History rollback to A:
    live is restored to A
    Git main still requests B

If automation is re-enabled before fixing the source:
    the system may sync back to B
~~~

If you can update Git and deliver the good desired state to targets fast enough, you may not always need history rollback. However, when choosing history to restore runtime first, bringing the canonical source back into alignment is a mandatory part of the workflow, not optional cleanup.

## 2. Auto-sync must be effectively disabled

Argo CD documentation states rollbacks cannot execute while automated sync is enabled. In the referenced Argo CD `v3.6.0` server, the rollback API checks `IsAutomatedSyncEnabled` and rejects the call if enabled. [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/), [rollback server v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/application/application.go).

### Disabling selfHeal is not disabling auto-sync

Distinguish these states:

~~~yaml
automated:
  selfHeal: false
~~~

This configuration does not turn off automated sync. New Git changes can still be processed per policy.

In versions supporting the corresponding field:

~~~yaml
automated:
  enabled: false
  prune: false
  selfHeal: true
~~~

`enabled: false` disables automated sync per supported semantics even when the other flags retain values. Leaving `enabled` null/unset should not be assumed to mean disabled.

A common CLI approach for standalone Applications:

~~~bash
argocd app set payments-prod --sync-policy none
~~~

Afterward, read the live object back instead of relying solely on the command's success message. [app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/).

### Do not use fields unsupported by your CRD/controller

To use `automated.enabled`, verify your version and CRD first. Do not add an unsupported field and assume automation is disabled; the field may not be processed as expected. Conversely, an empty block `automated: {}` means something quite different from "off."

In runbooks, document the exact method tested on your running release along with post-change status evidence.

## 3. Disabling child auto-sync does not hold all actors

An Application may be governed by multiple control loops:

~~~mermaid
flowchart TD
    G["Git / declarative source"] --> P["Root Application or ApplicationSet"]
    P --> A["Application spec and sync policy"]
    R["RollingSync / pipeline / user"] --> O["Sync operation"]
    A --> C["Application controller"]
    O --> C
    C --> W["Workload"]
~~~

Check:

| Actor | Risk During Rollback |
|---|---|
| Application's own auto-sync | Server blocks rollback or automation applies faulty desired state |
| ApplicationSet | Overwrites child sync policy/source per template |
| Root App of Apps | Re-syncs child manifest and re-enables old policy |
| RollingSync | Can issue sync operations even if child autosync is disabled |
| Release pipeline | Sends operations or alters desired revisions |
| Other users | Trigger syncs, overrides, or config edits mid-incident |

Do not treat `automated.enabled=false` as a system-wide pause command. It does not cancel already-queued operations or block users with sync permissions.

### Standalone Applications

Record policy, source/destination, and operations. Disable autosync, hold pipeline/manual actions per incident process, and confirm live state stabilizes.

### ApplicationSet-managed Applications

Prefer updating the controlling source so the child keeps the needed state. You may need to adjust templates/inputs or apply a narrowly scoped exception when holding a single Application. Any field ignore/preserve mechanisms must be verified against your release's patch semantics.

Do not disable it on the child only for the set to write `automated` right back. `applicationsSync: create-update` still permits updates and is not a child-freezing policy.

If RollingSync is active, hold the operation scheduler separately. A `maxUpdate: 0` step does not cancel pending operations or block all manual syncs. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### App of Apps-managed Applications

Update the desired child manifest or follow a controlled temporary procedure on the parent. Stopping root autosync also does not stop existing child workload operations. Inspect both parent and child.

If competing writers or schedulers cannot be held, do not assume a history rollback will last long enough to recover. Prioritize fixing the canonical source or establishing rehearsed hold layers.

## 4. Understand deployment history before picking an ID

Inspect history:

~~~bash
argocd app history payments-prod
~~~

A History ID identifies a deployment entry in the history of **that specific Application**. It is not a Git SHA, not an image version number, and holds no cross-Application meaning.

Read related details:

~~~bash
argocd app get payments-prod -o json |
  jq '{
    uid: .metadata.uid,
    source: .spec.source,
    sources: .spec.sources,
    destination: .spec.destination,
    project: .spec.project,
    syncPolicy: .spec.syncPolicy,
    history: .status.history,
    operation: .operation,
    operationState: .status.operationState
  }'
~~~

Application/history sources and values may contain sensitive details if injected there. Store evidence in protected channels and avoid pasting full objects into public tickets.

Choose a good version using evidence:

- Did it actually deploy successfully before?
- Does it match the current environment and target?
- What are the source revision, chart/values, and image artifact?
- Is that version compatible with the current data/schema?
- Are the old artifact and repository still reachable?
- Did destination, project, or sync options change after that deployment?

Never blindly pick "the previous ID." The preceding entry might also have failed or merely been a retry that does not represent the intended good state.

### History is not a complete snapshot

In the `v3.6.0` implementation, rollback creates a Sync operation using the Source/Sources and Revision/Revisions recorded in history. It does not revert the entire Application spec to an old snapshot; sync options come from current configuration along that code path.

In particular, never assume history rollback restores an earlier destination or project. If the current destination changed, carefully check which target the operation will use.

History also does not hold full copies of databases, volumes, or image bytes. Mutable image tags or chart dependencies can cause re-fetched contents to differ even when history/revisions remain.

## 5. Pre-rollback checks

Before executing the operation:

| Category | Checks |
|---|---|
| Scope | Exact Application, control namespace, UID, target, and environment |
| Permissions | Right Argo CD API action and target authorization |
| Automation | Autosync effectively off; other schedulers/writers held |
| Operations | No unprocessed competing operations active |
| History | History ID and Source(s)/Revision(s) match the good version |
| Reproducibility | Git/chart/image/dependencies remain available and fetchable |
| Compatibility | APIs, schemas, admission, and data compatible with old version |
| Resource deletion | Understand prune impact and resources unique to faulty version |
| Observation | Runtime evidence and service criteria post-recovery |
| Canonical source | Plan in place to return Git/root/set to the good state |

If the Application is currently deleting, address that lifecycle first. Never treat rollback as a way to clear deletion timestamps or avoid investigating finalizers.

### Rollback permissions may depend on release/config

In the referenced `v3.6.0` server path, permission checks may enforce either the `sync` action or a dedicated `rollback` action depending on `server.rbac.rollback.enforce.enable`.

Therefore, do not claim every system only ever requires an `applications, sync` rule. Check your effective policy and version, along with sync policy update permissions if needed. Never open wildcards just to bypass permission errors.

### Active operations

Disabling autosync does not cancel an operation already in progress. Inspect phase, revision, and resource results. If incident procedures call for terminating the operation, use the appropriate mechanism and verify.

~~~bash
argocd app terminate-op payments-prod
~~~

This requests operation termination, not a transactional rollback. Already-created resources or Jobs and external side effects may still need separate handling. [terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

## 6. Previews must use accurate historical inputs

Inspecting manifests at a revision can help:

~~~bash
argocd app manifests payments-prod --revision "<GOOD_REVISION>"
~~~

However, this renders using the source configuration currently passed to the command. If history had a different path, chart values, parameters, or Sources than current config, swapping only one revision does not fully reproduce historical inputs.

Cross-check Source/Sources in the chosen entry. When needed, render with the historical source/options set in an appropriate verification environment. With multiple sources, examine the entire revision vector and source mapping rather than just the first revision.

You can check diff by revision when source configurations align:

~~~bash
argocd app diff payments-prod --revision "<GOOD_REVISION>"
~~~

Inspect both exit code and output; an exit code indicating diffs does not mean the command failed to reach sources. [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

In the referenced `v3.6.0` CLI, `app rollback` lacks a `--dry-run` flag even though the internal API exposes a related field. Do not invent unsupported CLI flags or treat previews as proof that all runtime actions will succeed.

## 7. Execute rollback using an explicit history ID

Example:

~~~bash
argocd app rollback payments-prod <GOOD_HISTORY_ID> --timeout 180
~~~

Substitute the ID with the verified entry. The CLI also supports falling back to the previous entry when no ID is passed depending on release, yet incident runbooks should pass it explicitly to avoid mistakes.

`--prune` permits deleting resources absent from the operation's desired set. Do not enable it reflexively just for a "clean rollback."

~~~bash
argocd app rollback payments-prod <GOOD_HISTORY_ID> \
  --prune --timeout 180
~~~

Use the prune variant only after knowing exactly which resources will be deleted and approving the impact. Without prune, resources introduced only in the faulty release may remain; inventory and handle them separately.

### This is not a Helm rollback hook

Argo CD renders Helm and manages resources using Argo CD's own mechanics. Argo CD history differs from Helm release history.

In `v3.6.0` as referenced, server rollback creates an Apply sync strategy; the controller translates that apply path into skipping sync hooks in the engine. Never assume PreSync/migration hooks or Helm rollback hooks will run like a business rollback workflow.

If data recovery requires reverse migrations or external tasks, maintain a separate verified plan. [Rollback server](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/application/application.go), [controller sync](https://github.com/argoproj/argo-cd/blob/v3.6.0/controller/sync.go), [sync engine](https://github.com/argoproj/argo-cd/blob/v3.6.0/gitops-engine/pkg/sync/sync_context.go).

## 8. Post-rollback: wait for operation and runtime, not Synced yet

While the canonical source still requests B and rollback applied A:

~~~text
desired: B
live: A
auto-sync: off
sync status: likely OutOfSync
runtime: may already be restored as intended
~~~

Do not automatically treat this OutOfSync as a failed rollback. Conversely, do not click normal Sync just to turn it green: that operation may reapply B.

Wait for operation completion and health appropriately:

~~~bash
argocd app wait payments-prod --operation --health --timeout 180
~~~

Do not use `--sync` as the completion gate while desired still differs from live. Once the canonical source is fixed, Synced becomes the right gate for final convergence.

Inspect evidence:

~~~bash
argocd app get payments-prod -o json |
  jq '{
    desired: .spec.source,
    desiredSources: .spec.sources,
    comparedRevision: .status.sync.revision,
    syncStatus: .status.sync.status,
    health: .status.health,
    operationPhase: .status.operationState.phase,
    operationResult: .status.operationState.syncResult
  }'
~~~

`status.sync.revision` indicates the comparison revision, not a snapshot of bytes running inside every Pod. Compare the operation result, then verify live resources, images/runtime, and service behavior.

An operation Succeeded status does not automatically prove data or business operations recovered.

## 9. Return the canonical source to the good state

After temporary restoration, execute an intentional GitOps update:

- Revert the faulty commit or fix the environment's exact release/config fields.
- For revision-pinned Applications, update the pin in the Application-managing source.
- For root apps/ApplicationSets, update the corresponding templates, inputs, or child manifests.
- For multiple sources, restore the full set of charts, values, and dependencies to good versions.
- Keep policy temporarily off until live source and controlling sources align.

You do not need to force-push branches back to an old commit. A new recovery commit typically expresses intent clearly and preserves audit history.

Example:

~~~text
R1: good manifest A
R2: faulty manifest B
R3: recovery commit, manifest equivalent to A

History rollback operation applied R1.
Canonical source after remediation is R3.
~~~

R3 does not need the exact same Git SHA as R1 to yield the same desired output. The goal is accurate approved content and artifacts, not forcing every indicator to display an old SHA.

When using `git revert`, inspect the diff and subsequent commits; reverting a commit touching multiple environments can affect areas beyond the incident scope. Bring only the evaluated recovery changes into the canonical source.

## 10. Converge first, then restore automation

Once the source fix is merged/published:

~~~bash
argocd app get payments-prod --refresh
argocd app diff payments-prod
~~~

Verify the resolved source matches the recovery commit and outputs look right. If artifacts, values, or options still differ, resolve them before re-enabling.

You can run a normal sync once desired state is right:

~~~bash
argocd app sync payments-prod
argocd app wait payments-prod --sync --health --timeout 180
~~~

A converging sync might touch zero resources if rollback already brought live to the identical content. It still requires verifying sources, diffs, and final state.

Only afterward restore approved policies and schedulers in a clear order. Re-read child, root, and set configs to ensure no stale source re-enables the faulty release.

Never re-enable autosync first and open the recovery PR afterward. That gap can be enough for automation to push B back in.

## 11. Lab: history rollback and canonical Git recovery

The lab uses a ConfigMap containing no critical data and avoids intentionally breaking a real app. "Bad" is a conventional content value for observing the flow; a ConfigMap can still leave an Application Healthy despite wrong business content.

### 11.1. Prerequisites

You need:

- A lab Argo CD instance with compatible CLI/server/CRDs.
- A standalone Application not managed by root/set/RollingSync.
- No competing pipelines or manual actors.
- A test repo with branch `main`.
- Namespace `rollback-lab`, appropriate project, and ConfigMap permissions.
- Deployment history retained; do not use settings that disable history.
- No `ignoreDifferences` hiding the test field.
- Only fixed lab resources, no prune needed yet.

Repo:

~~~text
workload/
└── configmap.yaml
~~~

Initial good content:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rollback-proof
data:
  release: "good-a"
~~~

Commit/push and record SHA R1.

### 11.2. Application with autosync

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: rollback-lab
  namespace: argocd
spec:
  project: rollback-lab
  revisionHistoryLimit: 10
  source:
    repoURL: https://github.com/example/rollback-lab-config.git
    targetRevision: main
    path: workload
  destination:
    server: https://kubernetes.default.svc
    namespace: rollback-lab
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
~~~

Replace the repo before applying. The lab assumes your release supports `automated.enabled` and has been verified. Record this policy so you restore it accurately after practice.

Once the Application syncs R1, inspect:

~~~bash
argocd app history rollback-lab

kubectl --context=target-lab -n rollback-lab \
  get configmap rollback-proof -o jsonpath='{.data.release}'
~~~

Expect `good-a`. Record R1's history ID from real output rather than assuming it is always 0.

### 11.3. Create version B

Update Git:

~~~yaml
data:
  release: "bad-b"
~~~

Commit/push as R2, wait for autosync to actually apply it. Confirm the ConfigMap holds `bad-b` and a corresponding record appears in history.

This represents a technically successful sync that is wrong per lab intent. Do not create broken resources/images or touch production data to simulate it.

Calling history rollback while autosync remains enabled will be rejected by the referenced server release. The main workflow does not need to deliberately run an invalid command just to prove that check.

### 11.4. Disable autosync and inspect live

For the standalone lab Application:

~~~bash
argocd app set rollback-lab --sync-policy none

kubectl --context=argocd-lab -n argocd \
  get application rollback-lab -o json |
  jq '{
    automated: .spec.syncPolicy.automated,
    ownerReferences: .metadata.ownerReferences,
    operation: .operation,
    lastOperation: .status.operationState
  }'
~~~

Confirm the Application's own automation is off, no competing operations exist, and no parent source will overwrite the policy. Git workload remains at R2.

If conditions are not met, pause the rollback step and resolve the controlling source instead of retrying blindly.

### 11.5. Roll back to entry R1

Select the exact R1 history ID:

~~~bash
argocd app history rollback-lab

argocd app rollback rollback-lab <GOOD_HISTORY_ID> --timeout 120

argocd app wait rollback-lab --operation --health --timeout 120
~~~

Do not enable prune in the lab since only data on a fixed ConfigMap changes.

Verify:

~~~bash
kubectl --context=target-lab -n rollback-lab \
  get configmap rollback-proof -o jsonpath='{.data.release}'

argocd app get rollback-lab --refresh
~~~

Expect live to show `good-a`, while source still tracks `main` containing `bad-b`. The Application may show OutOfSync. That is an intentional temporary state created to practice canonical source recovery.

Do not click normal Sync and do not re-enable autosync at this point.

### 11.6. Create recovery commit R3

In Git, restore the ConfigMap to `good-a` via an appropriate revert or reviewed change. Commit/push as R3.

Verify the Git diff contains only the recovery intent. Do not patch the live ConfigMap instead of committing.

Once Argo CD picks up R3:

~~~bash
argocd app get rollback-lab --refresh
argocd app diff rollback-lab

argocd app sync rollback-lab
argocd app wait rollback-lab --sync --health --timeout 120
~~~

Expect both desired and live to show `good-a`. The source revision may show R3 rather than R1; this is correct because R3 is the new recovery commit.

### 11.7. Restore policy after desired state is good

On a lab release supporting the field, restore the exact recorded block:

~~~bash
kubectl --context=argocd-lab -n argocd \
  patch application rollback-lab --type=merge \
  -p '{"spec":{"syncPolicy":{"automated":{"enabled":true,"prune":false,"selfHeal":true,"allowEmpty":false}}}}'
~~~

In systems where a declarative source manages the Application, restore it in that source and apply via the proper workflow; the patch command is only for the verified standalone lab Application.

Re-read policy, source, and runtime:

~~~bash
argocd app get rollback-lab --refresh

kubectl --context=target-lab -n rollback-lab \
  get configmap rollback-proof -o jsonpath='{.data.release}'
~~~

Wait through appropriate reconciliation cycles and confirm `bad-b` does not return. Never treat a single read immediately after patching as sufficient proof of post-recovery automation stability.

### 11.8. Evidence table

| Stage | Canonical Source | Live | Auto-Sync | Meaning |
|---|---|---|---|---|
| Initial | R1/good-a | good-a | On | Good baseline |
| After lab error | R2/bad-b | bad-b | On | Faulty desired applied |
| Hold pre-rollback | R2/bad-b | bad-b | Off | Prevents competing autosync |
| History rollback | R2/bad-b | good-a | Off | Temporary runtime recovery, may be OutOfSync |
| Source recovery | R3/good-a | good-a | Off | Desired/live aligned |
| Final | R3/good-a | good-a | On per policy | Stable convergence post-incident |

The lab passes when you have all of these evidences, not merely one rollback operation reporting Succeeded.

## 12. ApplicationSet, RollingSync, and root apps require dedicated runbooks

When applying this workflow to generated Applications:

1. Locate owner/tracking and the source managing policy/source.
2. Document blast radius if editing a shared template.
3. Hold rollout schedulers/pipelines, not just child autosync.
4. Apply temporary changes able to survive multiple reconciliation cycles.
5. Confirm live child automation is not re-enabled.
6. Roll back and verify runtime.
7. Update the child's canonical desired source.
8. Close exceptions and restore each scheduler with verification.

A field-ignore exception that preserves live changes is not an approval or ACL. Users with permissions to alter sets/roots/inputs can still change other settings; appropriate permissions and auditing are required.

Never delete an ApplicationSet or root app to "stop the controller" without understanding owner references, tracking, and finalizers. Doing so may trigger deletions instead of preserving Applications.

If rolling an entire template back to a good revision, evaluate which other children will receive the change. An incident in one environment does not automatically approve rolling back every cluster.

## 13. Limitations of history rollback

| Limitation | Consequence |
|---|---|
| History truncated/pruned | Needed entry may no longer exist |
| Application recreated with same name | Old UID/history are not automatically restored |
| Old repo/chart/image missing | Rollback may fail to render or pull |
| Mutable artifacts | Same reference may no longer match old contents |
| Source/options differ from history | Checking one SHA is not enough to preview |
| Current destination/project changed | Never treat history as a full-spec snapshot |
| Current sync options have strong effects | Must inspect before operating |
| Data/schema changed | Old workload may be incompatible |
| Hooks do not run as expected | Migration plans must be verified separately |
| Live retains resources from B without prune | Must inventory rather than assuming clean state |
| External schedulers still active | Can reapply B even with child autosync off |

With multiple sources, read both `sources` and `revisions` kept in the entry. Never generalize that every rollback uses a single Git SHA or every version supports the same set of history fields.

If history is insufficient, use a verified desired-source/manifest recovery workflow; never hand-edit `status.history` to fabricate an entry.

## 14. Quick diagnostics

| Symptom | Checks |
|---|---|
| Rollback reports autosync enabled | Live policy, enabled/null semantics, parent overwriting |
| Disabled yet B still gets applied | RollingSync, pipeline, manual operation, or in-flight operation |
| Permission denied | Rollback/sync action per config, policy update and project permissions |
| History ID not found | Exact app/namespace/UID, history limit, and actual ID |
| Rollback succeeded yet OutOfSync | Desired source may still be B; verify runtime first |
| Clicked Sync and B came back | Git/source has not been restored |
| Git reverted yet still B | Which revision Argo reads, overrides/values, parent pins, or cache |
| Good source yet B's objects remain | Not pruned or different resource lifecycle |
| Re-enabled autosync and failure returned | Old controlling source or overrides were not fixed |
| Old Pod running yet service failing | Schema, secrets, dependencies, or different artifact |

Never resolve issues by disabling all diffs or adding broad ignore rules just to turn the dashboard green. Correct state must be proven through sources, operations, and runtime.

## 15. Incident resolution completion criteria

An incident recovery is complete when:

- Runtime reached the recovery target and was verified.
- Git/root/set/promotion sources reflect the selected good state.
- The Application no longer holds an unmanaged desired/live divergence.
- Leftover resources or prune impacts were handled intentionally.
- Automation was restored per proper policy and sequence.
- No scheduler or writer is inadvertently applying the faulty release.
- Temporary exceptions are closed or carry clear owners and deadlines.
- Records capture history ID, revision/artifact, target, actions, outcomes, and data constraints.
- Improvements are planned at the source or release gates to prevent recurrence.

When cleaning up the lab, inventory Applications/resources and finalizers, and clean up target namespaces per chosen lifecycle. Never delete cluster registrations or the Argo CD namespace to end an exercise.

## 16. Self-check questions

1. Why is disabling `selfHeal` insufficient for calling history rollback?
2. Does disabling auto-sync prevent RollingSync or pipelines from sending operations?
3. How does a History ID differ from a Git SHA and an image version?
4. Why is history not a snapshot of the entire Application spec or cluster?
5. When the destination has changed, what must be confirmed before rolling back?
6. Why shouldn't you wait for Synced immediately after rollback while Git still holds the faulty version?
7. Can a new commit R3 with a different SHA from R1 represent the right recovery state?
8. Why shouldn't autosync be re-enabled before fixing the canonical source?
9. How do hooks/migrations and data require separate planning?
10. What evidence is needed to conclude B will not return once automation is restored?

## References

- [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): autosync conditions and rollbacks.
- [argocd app rollback](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/), [app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/): history and operations.
- [app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/), [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/), [terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/): controlling and inspecting Applications.
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): ApplicationSet child management policies.
- [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/): parent/child relationships in App of Apps.
- [Rollback server v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/application/application.go), [CLI v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/cmd/argocd/commands/app.go): verifying preconditions, history sources, and flags.
- [Controller sync v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/controller/sync.go), [sync engine](https://github.com/argoproj/argo-cd/blob/v3.6.0/gitops-engine/pkg/sync/sync_context.go): referenced apply/skip-hooks operation paths.