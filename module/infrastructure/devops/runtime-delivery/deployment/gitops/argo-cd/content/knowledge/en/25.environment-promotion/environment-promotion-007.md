# Permanent Rollback via Git Revert and Effective Configuration Verification

Permanent rollback in GitOps means returning the managed desired state to a chosen configuration and proving that Argo CD actually renders and applies it. A live patch or syncing an older revision can provide immediate mitigation, yet does not update the source that subsequent reconciliation cycles will continue using.

In the **DEVOPS_ARGO_CD** module, Git is the source of desired state and Argo CD reconciles it with Kubernetes. `git revert` creates a new commit reversing the effect of an earlier change while preserving reviewable history. However, reverting the right file is not enough if the Application pins a different SHA, Helm has a higher-precedence override, or another controller keeps overwriting the faulty source.

This lesson designs a verification workflow spanning Git to the effective Application, rendered manifests, operations, and live resources. The lab uses a Helm chart that creates only a ConfigMap in a dedicated namespace; the marker simulates good/bad configuration rather than testing database recovery or production service quality.

## 1. Distinguish immediate mitigation from permanent desired-state fixes

| Action | What It Changes | Follow-up Required |
|---|---|---|
| Patch live resource | Current Kubernetes state | Capture decision in desired source or document exception |
| Sync an old revision via Argo CD | A single operation at the requested revision | Inspect desired revision, parent sources, and override permissions |
| Rollback via Argo CD history | Deploys historical config per rollback mechanism | Does not update Git; must account for auto-sync and owning sources |
| Revert config commit in Git | Creates a new desired change with review history | Ensure Application picks up exact revision, then verify render/live |
| Roll forward in Git | A new configuration addressing the root cause | Test and review like any corresponding release change |

The goal is not to force every incident to wait on a long process. Immediate action may be needed under granted authority; however, the final state must match the managed source so the issue does not return on the next reconciliation cycle.

Argo CD documentation notes that rollbacks cannot be executed while automated sync is enabled. Read the effective policy and adjust per proper workflow instead of retrying rollback commands. With App of Apps or ApplicationSets, patching a live child can also be overwritten by the parent source. See [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

A configuration deployed using Helm through Argo CD is also not operated as a Helm release via `helm rollback`: Argo CD uses Helm to render manifests and manages syncs itself. Act through the system that actually owns the deployment lifecycle.

## 2. Git revert creates a new commit rather than rewinding history

Suppose history looks like:

```text
A: good configuration
  └─ B: change causing incident
      └─ C: independent change to retain
          └─ R: revert of B's effect
```

R is a new commit. It can restore fields changed by B while preserving C's changes. Therefore, do not say the entire repo "went back to SHA A" when HEAD is actually R or a merge commit containing R.

`git revert` suits shared history because it records a reviewable inverse change. It does not automatically pick the right commit or verify application compatibility. Git documentation describes revert as recording new commits that reverse the effect of selected commits, requiring an appropriate working tree state. See [git-revert](https://git-scm.com/docs/git-revert).

Do not use reset or force-push as the default method for rolling back shared environment branches. The objective here is creating a new desired change while preserving evidence of the faulty commit, recovery commit, and decision-maker.

For merge commits, Git requires specifying the mainline parent when reverting. Never assume parent 1 is always right; inspect the graph, merge contents, and impact on later merges. Reverting a merge also affects changes Git considers already excluded from integrated history. This requires careful evaluation, not blindly adding `-m 1` to make the command run.

## 3. Choose the right place to revert

A release can span multiple sources:

| Source | Example | Why Reverting Another Source May Not Solve It |
|---|---|---|
| Application source repo | Logic or build recipe change | Production still points to the previously built image digest |
| Environment config repo | Image digest, values, production overlay | Application still pins a SHA without the revert |
| Application source spec | `targetRevision`, Helm parameters, destination | Values files overridden by Application spec |
| ApplicationSet/root app | Template or Application generation values | Child gets overwritten back to faulty config |
| External chart/dependencies | Chart version, remote base, image | External content still changes outside the reverted commit |
| Secret/config provider | Credentials or runtime config data | Git holds only references, not actual data versions |

Before writing a revert PR, identify which fields caused impact and which flow governs them. If a release PR only bumped an image digest in the environment repo, permanent rollback usually means restoring the desired digest in that repo; reverting application source code will not change the digest production currently uses.

If an Application pins `targetRevision: BAD_SHA`, reverting `main` creates a new commit while the Application keeps using `BAD_SHA`. Update the Application-managing source to the reviewed recovery revision. If tracking a branch, check the actual branch, new commits, and the revision Argo CD resolved.

With multiple sources, record the revision of each involved source. Reverting a values repo does not revert a chart version or another overlay source. The full list of sources and revisions is part of the effective configuration to verify.

## 4. Effective configuration is the result of the full input chain

```mermaid
flowchart LR
    G[Repo and actual revision] --> A[Application source and effective overrides]
    A --> T[Helm, Kustomize, or plugin render]
    T --> M[Final desired manifest]
    M --> O[Sync operation]
    O --> L[Live resources and running workload]
```

Effective configuration is not merely one file opened in an IDE. It encompasses source/path/revision, values/patch/parameter layers, the render tool, and the final resources Argo CD decides to apply.

| Check Layer | Question |
|---|---|
| Git | Has the recovery commit landed in the exact environment source? |
| Application | Which source, revision, and overrides does the live spec actually use? |
| Parent source | Is a root app or ApplicationSet enforcing a different desired spec? |
| Render | Do the fields to roll back have the right values in the final manifest? |
| Operation | Which sync applied which revision/config, and did it succeed completely or partially? |
| Live | Have actual resources and workloads reached the target recovery state? |

A local render command is only valid for comparison if it uses the same inputs and tooling matching repo-server. Running Helm with one values file while ignoring an Application's `valuesObject` or `parameters` can look right locally while rendering wrong in Argo CD.

Do not paste entire Secrets or manifests containing sensitive data into tickets just to prove checks ran. Pick non-sensitive fields, hashes, or verification evidence appropriate to the data classification.

## 5. Check Helm precedence and overrides

Per Argo CD documentation, precedence from lowest to highest is:

```text
chart values.yaml
  < valueFiles in order, later files override earlier ones
  < values
  < valuesObject
  < parameters
```

For example, both chart defaults and `values-prod.yaml` have `releaseMarker: good-v1`, yet the Application specifies:

```yaml
spec:
  source:
    helm:
      valuesObject:
        releaseMarker: bad-override
```

The final manifest still gets `bad-override`. Reverting `values-prod.yaml` to the good value will not beat `valuesObject`. If `parameters` also sets the same key, `parameters` can ultimately take precedence. See [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Look for `valueFiles`, inline `values`, `valuesObject`, `parameters`, and overrides modified via CLI or external tools in the live Application. Do not treat the UI parameters panel as a complete inventory of all render inputs across every version.

Argo CD also supports `.argocd-source.yaml` and per-Application override files inside repositories. Those files can alter source fields used during rendering; image updaters or write-back flows may modify them. Check for them if your environment uses them, rather than assuming no overrides exist just because one values file looks right. See [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/#store-overrides-in-git).

If an operator temporarily changed an override during an incident, decide whether to codify it in Git, remove it from the owning source, or track a time-bound exception. Reverting a lower-precedence file while leaving a bad override alive creates a "Git looks right, system stays broken" state.

## 6. Kustomize, multiple sources, and external dependencies

With Kustomize, inspect bases, overlays, patches, images, replicas, components, and the Application's `spec.source.kustomize` fields. Reverting a base may not beat a patch in the production overlay. Image overrides in the Application spec or elsewhere can keep rendering an unwanted image. See [Kustomize in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

With multiple sources, each source is rendered and then combined. If multiple sources produce the same group/kind/name/namespace, a later source can win and Argo CD emits a `RepeatedResourceWarning`. Inspect the combined manifest, not just the output of the reverted source. See [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

A Git commit does not make all external dependencies immutable. An overwritten image tag, unpinned chart dependency, or branch-tracking remote base can cause the same commit to render differently later. For rollback plans, keep artifact/dependency identities stable enough and know which render tooling is used.

Secret providers can also return new data for the same reference. If an incident stems from runtime secrets/config, handle data versions and re-provisioning per provider mechanics rather than reverting a single reference line in Git and assuming old values came back.

## 7. Prepare a reviewable revert change

Before acting, record the Application, Argo CD instance, destination, failing revision, affected resources, and intended baseline. Check active operations, sync windows, and required permissions. If automation might re-promote the bad build, pause or scope that source within your authority.

Example Git workflow in a clean checkout; replace `BAD_CONFIG_SHA` with the identified config commit:

```bash
git status --short
git fetch origin
git switch -c rollback/checkout-release origin/main
git show --stat BAD_CONFIG_SHA
git revert --no-edit BAD_CONFIG_SHA
git show --stat --oneline HEAD
git diff HEAD~1 HEAD -- chart/values-prod.yaml
git push -u origin rollback/checkout-release
```

Do not perform a revert on a working tree containing unexplained changes. Use a clean checkout or branch rather than wiping or overwriting someone else's work. If conflicts occur, read and resolve them toward the intended desired state; then `git add` resolved files and `git revert --continue`. To cancel the revert operation, run `git revert --abort`.

For multiple commits, determine dependencies and intended outcomes before choosing revert order. Do not revert a wide range simply wanting to "go back to yesterday"; that may undo independent changes that should stay or cause config/data conflicts.

A revert PR should state the root cause, fields/artifacts being restored, other changes preserved, render evidence, data plan, and post-sync verification steps. Merge through the environment's protected path; post-merge, record the actual commit on the branch, which may differ from the revert commit SHA on your working branch.

## 8. Lab: Helm chart creating a single ConfigMap

Use a dedicated lab repo and namespace `rollback-lab` on a test cluster. Context `management` in the examples points to the cluster hosting Argo CD, which is also the local target cluster. Prepare repo credentials and ConfigMap read/write permissions within lab scope.

Repo structure:

```text
rollback-lab/
├── chart/
│   ├── Chart.yaml
│   ├── values.yaml
│   ├── values-prod.yaml
│   └── templates/configmap.yaml
└── argocd/
    ├── project.yaml
    └── application.yaml
```

`chart/Chart.yaml`:

```yaml
apiVersion: v2
name: rollback-probe
version: 0.1.0
type: application
```

`chart/values.yaml`:

```yaml
releaseMarker: chart-default
```

`chart/values-prod.yaml` at good baseline A:

```yaml
releaseMarker: good-v1
```

`chart/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-rollback-settings
data:
  releaseMarker: {{ .Values.releaseMarker | quote }}
```

Project `argocd/project.yaml`, after replacing the repo URL:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rollback-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/commerce/rollback-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rollback-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Application `argocd/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: checkout-rollback-lab
  namespace: argocd
spec:
  project: rollback-lab
  source:
    repoURL: https://git.example.com/commerce/rollback-lab.git
    targetRevision: main
    path: chart
    helm:
      valueFiles:
        - values-prod.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: rollback-lab
```

The Application tracks `main` so new revert commits are picked up clearly. The baseline has no parameters, valuesObject, `.argocd-source`, or parent sources; sync is manual. Both control files in `argocd/` are applied intentionally by the operator, not owned by a root app or ApplicationSet overwriting specs.

Commit baseline files and make sure `main` holds the good configuration. Create the namespace if missing, then apply project and Application:

```bash
kubectl --context management create namespace rollback-lab
kubectl --context management apply -f argocd/project.yaml
kubectl --context management apply -f argocd/application.yaml
argocd app get checkout-rollback-lab --refresh
argocd app diff checkout-rollback-lab
argocd app sync checkout-rollback-lab
kubectl --context management -n rollback-lab get configmap checkout-rollback-settings \
  -o jsonpath='{.data.releaseMarker}'
```

Expect `good-v1`. If the namespace already exists, confirm it belongs to the lab and skip creation. Record the Application's resolved revision and ConfigMap UID; do not introduce real data resources into the test.

## 9. Lab: intentionally release a bad configuration

Create change B editing only `chart/values-prod.yaml`:

```yaml
releaseMarker: bad-v2
```

Commit/merge per lab repo flow and record SHA B. This marker merely simulates an undesired value without breaking a real service. Once the Application detects the new revision, check desired manifests and diff:

```bash
argocd app get checkout-rollback-lab --refresh
argocd app manifests checkout-rollback-lab --source git
argocd app diff checkout-rollback-lab
argocd app sync checkout-rollback-lab
kubectl --context management -n rollback-lab get configmap checkout-rollback-settings \
  -o jsonpath='{.data.releaseMarker}'
```

Expect live to show `bad-v2`. Argo CD can show Synced even when operators view the marker as bad, because live matches current desired state. That is why Synced alone never measures whether a configuration meets operational goals.

Record commit B, resolved revision, faulty field, and baseline `good-v1`. Never pick a random historical commit just because its timestamp preceded the failure; identify the exact commit that altered the field in question.

## 10. Lab: revert B, merge, and verify render before sync

From a clean checkout of the lab repo, create a revert branch from the latest environment branch. Follow section 7 with real SHA B, open a PR, and merge the recovery commit. If the lab repo has no PR platform, still create a new revert commit and inspect the diff before bringing it onto the branch tracked by the Application.

Check the file and render locally using the exact values file:

```bash
helm template checkout-rollback-lab ./chart -f ./chart/values-prod.yaml
```

Expected ConfigMap output contains `releaseMarker: good-v1`. That checks only local inputs; next verify Argo CD's rendered output from the actual revision:

```bash
argocd app get checkout-rollback-lab --refresh
argocd app manifests checkout-rollback-lab --source git
argocd app diff checkout-rollback-lab
```

If Argo CD still renders `bad-v2`, do not sync yet. Check the resolved branch/revision, verify the Git source contains the revert, and inspect all overrides. If there is reason to suspect stale manifest cache, run:

```bash
argocd app get checkout-rollback-lab --hard-refresh
```

Hard refresh refreshes target manifest cache/data; it does not change branches, pinned SHAs, or remove overrides. Never repeat hard refresh instead of reading the effective configuration. See [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/) and [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Once the desired manifest is right, sync and read live:

```bash
argocd app sync checkout-rollback-lab
argocd app wait checkout-rollback-lab --sync --timeout 120
kubectl --context management -n rollback-lab get configmap checkout-rollback-settings \
  -o jsonpath='{.data.releaseMarker}'
```

Expect `good-v1`. The resolved revision should be the new recovery/merge commit containing the revert, not necessarily SHA A. The ConfigMap UID should remain unchanged during this same-name/same-namespace update; if it differs, investigate what deleted and recreated the resource.

## 11. Lab: file reverted yet valuesObject still wins

After the successful rollback baseline, create a second scenario in the lab Application source. Intentionally add an override and commit/apply the Application file per lab ownership:

```yaml
spec:
  source:
    helm:
      valueFiles:
        - values-prod.yaml
      valuesObject:
        releaseMarker: bad-override
```

This is a fragment merged into the full Application, not a standalone manifest. After reading the diff and syncing, live will contain `bad-override` even though `values-prod.yaml` remains `good-v1`.

To rehearse an ineffective file revert, create a separate commit D changing only the values file to `temporary-file-value`, then revert D back to `good-v1`. Across both file edits, `valuesObject` continues dictating the final field as `bad-override`.

Compare the two local commands for the lab's scalar key:

```bash
helm template checkout-rollback-lab ./chart -f ./chart/values-prod.yaml
helm template checkout-rollback-lab ./chart -f ./chart/values-prod.yaml \
  --set-string releaseMarker=bad-override
```

The first outputs `good-v1`; the second illustrates the effect of a higher-precedence override for that key. With complex values structures, reproduce the full `valuesObject`/`parameters` and merge rules instead of generalizing from a single scalar.

Read the live Application and Argo CD manifest:

```bash
kubectl --context management -n argocd get application checkout-rollback-lab -o yaml
argocd app manifests checkout-rollback-lab --source git
```

Expect to see `valuesObject` in the spec and `bad-override` in the final manifest. Anyone who inspects only the reverted Git file and declares rollback successful will catch that oversight through this test.

To fix permanently, remove or change the override in the **Application's owning source** per desired-state decision. In this standalone lab, update `argocd/application.yaml` in Git and re-apply that full file. In real environments using a root app or ApplicationSet, update the parent source or template rather than patching only the child.

Once deployed, confirm the live spec no longer carries the bad override, render shows `good-v1`, then sync and check the ConfigMap. Reverting the values file, fixing the override source, and deploying the Application source are separate steps; do not treat a merged commit as proof every layer received the change.

## 12. Verify revision, operation, and live resource

Inspect key fields of the single-source lab Application:

```bash
kubectl --context management -n argocd get application checkout-rollback-lab \
  -o jsonpath='{.spec.source.targetRevision}{"\n"}{.status.sync.revision}{"\n"}{.status.operationState.syncResult.revision}{"\n"}{.status.operationState.phase}'
```

Separate the meanings:

| Field / Evidence | What It Tells You |
|---|---|
| `spec.source.targetRevision` | Declared desired ref/SHA; `main` is not yet a resolved SHA |
| `status.sync.revision` | Revision associated with current comparison result where applicable |
| `status.operationState.syncResult.revision` | Revision of the most recently recorded operation |
| Operation phase/message/time | Whether the operation succeeded, failed, or is running, and when |
| Final desired manifest | Rendered fields incorporating all effective inputs |
| Live resource | Actual values stored by the target API after the operation |

An older Succeeded operation does not prove the new revert commit deployed. Check timestamps and associated revisions. With multiple sources, inspect the corresponding `revisions`/`sources` fields per source instead of forcing the whole release into a nonexistent single-source SHA.

For the lab ConfigMap, reading the live marker directly confirms configuration. For real Deployments, also inspect the Pod template, rollout status, updated/available replicas, controller-observed generation, and running Pods. A changed spec image does not mean all Pods have transitioned to that image.

When using digests, compare desired image and container `image`/`imageID` per runtime/registry conventions, especially with multi-architecture manifests. Never compare differently formatted strings blindly and misreport an artifact mismatch.

Applications may consume ConfigMaps via volumes, environment variables, or custom mechanisms. Updating a ConfigMap does not guarantee existing processes reload values in every consumption mode. Service runbooks must specify how config is consumed and when rollouts/reloads are required.

## 13. Check the next reconciliation cycle and self-updating sources

Once the good marker/config is live, verify source durability. If an image updater or promotion bot still holds rules selecting the faulty build, it can open a new commit or override and reintroduce the failure.

| Potential Subsequent Writer | What to Confirm |
|---|---|
| Root Application | Child revision/overrides in parent source are right |
| ApplicationSet | Templates/generators will not regenerate the faulty spec |
| Image updater/write-back | Rules/inputs will not immediately re-select the rejected artifact |
| CI promotion bot | Faulty candidate is not continuously re-promoted |
| Secret/config controller | Runtime data version aligns with recovery decision |
| Human/operator live edits | Exceptions codified in source or given explicit expiration |

You do not always need to disable all system-wide automation. Identify the exact source controlling the field and coordinate pausing or fixing rules within granted scope. Post-incident, restore calibrated automation with a clear owner.

Observe through an additional reconciliation cycle or controlled refresh/change long enough to prove the new desired state holds. Timing and verification depend on installation poll/webhook settings; simply sleeping for a fixed period and seeing no change is insufficient if the parent source has not reconciled.

For auto-sync Applications, inspect the real policy and its owning source. Patching only the child to disable auto-sync while an ApplicationSet overwrites the old policy creates no reliable control window.

Conclude live exceptions with a clear decision: codify in Git, remove temporary overrides, or record a time-bound exception with an owner. Never let a successful emergency fix via out-of-band parameters become an undocumented production state.

## 14. Limits of revert regarding data and resource lifecycle

Git revert reverses a configuration change, not actions already executed while that configuration ran. Database migrations, outbound data jobs, storage deletions, or cloud resource changes may require separate procedures.

Questions before production rollback:

- Can the older application version read the current schema and data?
- Which resources were pruned or cascade-deleted; are backups and credentials ready for recovery?
- Will revert recreate resources with the same name but a new UID, affecting references or data?
- Are old secrets/certificates still valid and safe to use?
- Will external dependencies accept the old configuration?
- Should we roll forward instead of reverting the entire change?

If B deleted a resource, revert may restore the manifest and create a new object; that does not restore data in the old object or storage. If B ran a migration Job, reverting the Job file does not run a reverse database migration automatically.

Revert can also restore permissions or security settings that were intentionally revoked. Review the recovery diff against current state rather than treating "ran fine before" as sufficient justification for every field reverting to the past.

In emergencies, document temporary actions, the final desired-state source, and verification criteria. You may need a roll-forward commit combining kept data changes instead of mechanically reverting an entire release commit.

## 15. Diagnostics and completion criteria for permanent rollback

| Symptom | Priority Check | What Not to Conclude Prematurely |
|---|---|---|
| Revert merged yet desired unchanged | Branch/SHA pin, Application source, refresh/reconcile | That Argo CD definitely has a broken cache |
| Values file right yet render wrong | Later `valueFiles`, `valuesObject`, `parameters`, source overrides | That Git revert doesn't work in general |
| Local render right, Argo CD render differs | Inputs, live Application, render tooling, dependencies | That both sides are rendering the same config |
| Render right yet live wrong | Operation, permissions, windows, partial apply, other writers | That checking Git alone means recovery finished |
| Resource right yet service still failing | Rollout/reload, data, runtime dependencies | That Synced/Healthy means business logic is fine |
| Good value gets reverted back | Parent source, bot/write-back, automation, overrides | That repeated live patching creates durable state |
| Application Terminating or missing resources | Prune/finalizers/parent lifecycle | That revert automatically restores all data |

A result record should link: the faulty commit, revert/merge commit, effective source revision, verified render output, applied operation, live resource values, and service observation results. Store only non-sensitive evidence or keep sensitive data in protected storage.

The lab is complete when `good-v1` is restored via a new revert commit, Argo CD uses the exact revision, the `valuesObject`-masking scenario is explained and resolved in the right source, the live ConfigMap is right, and the next reconciliation cycle does not bring back the faulty marker.

In real environments, add data, health, and service-signal criteria. Permanent rollback is achieved when Git and every effective configuration layer describe the selected state and the system continues reconciling toward it, rather than a one-off live patch merely looking like the old version.