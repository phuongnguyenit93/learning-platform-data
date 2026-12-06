# Handling Drift Through Traceable Declarative Changes

GitOps drift handling should bring the system to a desired state that is explained, reviewed, and traceable. A live fix that gets an application running again may be necessary during an incident, yet the work is incomplete if Git still declares the opposite or the next sync might wipe out that fix.

This lesson belongs to the **Reconciliation and Drift** chapter of the **DEVOPS_ARGO_CD** module, focusing on the workflow from detecting a diff to making a declarative change and verifying convergence. You will distinguish restoring live from Git, adopting a valid live change into configuration source, and adjusting field ownership when another controller should manage it.

## 1. The Goal Is Deciding the Right State, Not Just Clearing OutOfSync

For example, Git wants Deployment `payments` to have two replicas while live has four. There are at least three possible explanations:

- An out-of-band scaling action increased replicas without an approved need.
- An on-call responder increased replicas to relieve overload and that change should persist long-term.
- A legitimate HPA is adjusting replicas; Git is declaring inappropriate ownership.

The same diff requires three different responses. Syncing immediately fits the first case yet backfires in the other two. Copying live into Git is also not automatically right, because it might record an unreviewed change or a dynamic value that should not be pinned.

A drift remediation decision should record:

```text
What observation led to the decision?
What state is accepted as desired?
Which manager owns the field?
Where must the declarative source be updated?
Which revision and deployment outcome prove the decision took effect?
```

This is a recommended operational workflow to apply alongside your organization's change and incident policies.

## 2. First Know What Argo CD Is Comparing

Desired state is not always the most obvious YAML file in a repository. It may flow through Helm values, Kustomize overlays, Application parameters, or multiple sources.

Before making edits, gather read evidence:

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
argocd app history payments-staging
kubectl get application payments-staging -n argocd -o yaml
kubectl get deployment payments -n payments-staging -o yaml --show-managed-fields
```

Replace Application, namespace, and workload names with actual objects. These commands cross-reference sources, generated manifests, live objects, and deployment history; Argo CD history is part of the evidence, not a substitute for review records in Git. [argocd app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/).

Verify:

1. Are cluster, namespace, and resource identity correct?
2. Which branch, tag, commit, or chart version is the Application tracking?
3. Which override layers affect the field?
4. Are there error conditions preventing full observation of desired or live state?
5. Is the diff a genuine data difference or a valid API/controller transformation?
6. What actions do auto-sync, self-heal, and prune currently allow?

`Unknown` or render errors are not simply `OutOfSync` cases where you click sync. Restore state generation and observation before concluding configuration is valid.

## 3. Classify Drift to Choose the Remediation Path

| Evidence-Based Conclusion | What Desired State Should Be | Declarative or Deployment Action |
|---|---|---|
| Unapproved live change; Git remains correct | Keep Git configuration | Review diff, sync to restore, and record drift cause |
| Valid live fix that should stay long-term | New reviewed configuration | Update exact Git source, review, and deploy |
| Another controller legitimately owns dynamic field | Aligned ownership | Update declaration/ownership; add narrow exception when justified |
| API drops out-of-schema field | Valid declaration for active API | Fix template, field, API, or plan CRD upgrade |
| Render produces unstable data | Reproducible inputs and outputs | Fix chart/generator or how data is supplied |
| Unable to read source or cluster | Insufficient evidence | Fix connectivity, credentials, or render errors first |

Argo CD documents multiple causes of `OutOfSync` immediately after sync, including controller/webhook object edits, unpersisted fields, and random templates. Diff status must therefore be explained by its origin. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

```mermaid
flowchart TD
    A[Drift detected] --> B[Collect desired, live, and revision]
    B --> C[Identify root cause and owner]
    C --> D{Is current Git still right?}
    D -->|Yes| E[Review diff and restore from Git]
    D -->|No| F[Edit authoritative declarative source]
    F --> G[Review, render, and merge]
    G --> H[Argo CD receives exact revision]
    E --> I[Sync per policy]
    H --> I
    I --> J[Verify configuration and operations]
    J --> K[Link evidence and close handling]
```

## 4. When Git Is Right: Traceable Live Restoration

If a live change has no approved justification, do not create a dummy commit just to mark that someone clicked sync. Keep the current desired state, inspect the full relevant diff, and run sync through your operational workflow.

For example, Git has approved image A while live was changed to B outside process. The handling record can state:

```text
Application: payments-staging
Resource: apps/Deployment payments-staging/payments
Field: spec.template.spec.containers[name=api].image
Desired: image A from approved revision
Live: image B
Decision: restore image A
Evidence: pre-sync diff, operation, and post-sync state
Cause: out-of-process image change request; link audit if available
```

A restorative sync should be linked to the incident or an accountable change record. Traceability comes from the decision chain, desired revision, and execution evidence—not from forcing every action to generate an empty-diff commit.

After restoration, investigate why drift occurred. If another automated system keeps writing image B, repeated syncs only create contention between two control loops.

## 5. When Live Is Valid: Update the Exact Git Source

Suppose the application team confirms four replicas should be the long-term fixed configuration. The right update location could be:

### Direct Manifests

```diff
 spec:
-  replicas: 2
+  replicas: 4
```

### Kustomize Overlay

```diff
 replicas:
   - name: payments
-    count: 2
+    count: 4
```

### Helm Values

```diff
-replicaCount: 2
+replicaCount: 4
```

These three examples are alternatives depending on source structure, not a requirement to edit all three. Edit the field actually consumed by the chart or overlay.

Rule out higher-precedence overrides. For example, editing `replicaCount` in a file while the Application has a parameter setting `replicaCount=2` may not change manifests. Manually editing a rendered output file in Git also fails to fix a template source that keeps generating the old configuration.

Argo CD supports parameter overrides, though they can scatter desired state between Git sources and override settings. For long-term traceability, clarify where the effective declaration lives. [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/).

### Do Not Export a Full Live Object and Commit It Verbatim

Live read outputs can contain:

- `status`, UID, `resourceVersion`, and cluster-allocated fields.
- Managed fields and management-tool annotations.
- Secrets or sensitive settings.
- Fields owned by webhooks or other controllers.
- Default values not reflecting newly reviewed intent.

Use live state as evidence to craft an intentional declarative change. Review each field being adopted rather than turning an entire snapshot into the new configuration source.

## 6. Edit the Right Configuration Ownership Layer

| Observation | Where to Inspect / Fix |
|---|---|
| Helm values are right yet Deployment renders wrong | Templates, schema, and override layers of the exact chart version |
| Staging overlay is ignored | `Application.spec.source.path` and active `kustomization` |
| Application reverts to old revision | Application source manifest or ApplicationSet template |
| New values source has no effect | Revision of the `ref` source entry, path, and file ordering |
| Image resets outside Git | Parameters, external automation, or image-owning controller |
| Diff is masked yet sync still alters field | Compare settings and `RespectIgnoreDifferences` separately |

With ApplicationSet, the controller maintains Applications per its template and configured modification policy. Editing a child Application directly may not persist long-term; update the authoritative source accordingly. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

If Argo CD self-manages its own configuration, changing Application policy may also belong to another GitOps loop. Map the ownership chain before pausing or re-enabling auto-sync to avoid unintended reversion.

## 7. What Should a Drift-Remediation Pull Request Include?

A good PR helps someone outside the incident understand why the new state is valid. Suggested concise summary:

```text
Problem:
Live replicas were scaled up during incident INC-204; Git still declares 2, so the next sync risks under-provisioning capacity.

Change:
Set staging replicas to 4 in the overlay used by the Application.

Rationale for keeping change:
Load test results and resource limits support this level; the application team confirmed the new fixed setting.

Verification:
Overlay render yields replicas 4, with image and selectors matching the current release config. Diff check covers only approved scope.

Rollout and recovery:
Follows staging sync policy. If criteria are not met, submit a change returning replicas to the agreed baseline after load review.
```

This is an example record format, not a mandatory Argo CD template.

Do not write just "fix drift" or "make Synced." State the resource, field, rationale, and expected impact. Link the incident, verification evidence, and owning person/team per organizational process; avoid placing tokens or Secret payloads in PRs.

A commit should also have a clear, explainable scope. Do not bundle a replica drift fix with a chart upgrade, namespace change, and full overlay refactor unless they belong to one necessary goal.

## 8. Merging Does Not Guarantee the Application Picked Up the Change

After merging, trace the chain:

```text
PR approved
    → specific commit or artifact bundle
    → Application source reference
    → new desired manifests
    → deployment operation
    → live state and application behavior
```

If the Application tracks `main`, a new commit on that branch can become the desired revision once picked up. If the Application pins an old tag or SHA, editing `main` will not move its revision. Update the release reference per your environment workflow. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

With a Helm repository and separate Git values, record both chart version and the Git revision holding values. A PR merged into the values repo will remain unseen by an application pinned to an older tag.

Do not move release tags or mutate published artifacts just to avoid updating a reference. Stable reference names help traceability only when the content they represent stays immutable.

Argo CD can auto-sync upon detecting new desired state if automated policy is enabled and conditions pass. Merge can therefore double as deployment authorization in the team's workflow; reviewers need visibility into that policy. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 9. Handling Emergency Out-of-Git Changes

During an incident, a runbook may authorize direct edits to restore service. To keep that change traceable and prevent long-term drift, plan reconciliation from the moment the edit happens.

Suggested record:

1. Recovery goal and scope of resources/fields modified.
2. Before/after values and timestamps.
3. Executing person or system, linked to the incident.
4. Expected interaction with auto-sync, self-heal, and other controllers.
5. Deadline to bring the system back to an approved declarative state.

### Do Not Assume Disabling Self-Heal Preserves Every Live Edit

Self-heal governs auto-remediating live drift, yet a sync triggered by another desired change can still affect the resource. Argo CD documentation notes that for multi-source Applications, disabling self-heal does not guarantee a live edit survives if another source triggers auto-sync. [Automatic Self-Healing](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automatic-self-healing).

If a runbook requires temporarily adjusting auto-sync, apply it at the policy owner, recording original settings and restoration criteria. Disabling policy is a traceable operational change, not a permanent workaround for leaving drift unresolved.

### Close Emergency Edits with One Clear Decision

| Decision | How to Conclude |
|---|---|
| Live edit was temporary | Restore to confirmed desired state and verify outcome |
| Live edit becomes standard configuration | PR updating the exact source and deploying that revision |
| Live edit belongs to a controller's dynamic field | Design appropriate ownership and exceptions with observability criteria |

Restore auto-sync policy only after confirming target state and proper convergence. Re-enabling it too early while Git still holds the old config can repeat the incident condition.

## 10. When Drift Reflects a Contract Between Controllers

Some differences should not be solved by copying current live values into Git. Examples include HPA scaling replicas under load, or an operator generating a Secret from a Custom Resource.

Declarative handling must specify:

- Which controller inputs Git declares.
- Which fields or output resources the controller is allowed to own.
- What Argo CD continues managing.
- Which diffs must be excluded to reflect the agreement accurately.
- Whether ignored parts must be respected during sync.

`ignoreDifferences` belongs to comparison by default; `RespectIgnoreDifferences=true` governs honoring ignores when syncing existing resources. Hiding a diff alone does not prove a live field survives unrelated deployments. [Respect ignore differences configs](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Exceptions are also impactful declarative changes: they narrow what GitOps observes or enforces. Review resource/field scope, rationale, and owner as part of the PR rather than adding wildcards to make an app temporarily `Synced`.

## 11. Pre-Sync and Post-Sync Verification

### Before Deployment

Render/build with tools and flags matching Argo CD. For a Kustomize lab:

```bash
kustomize build apps/payments/overlays/staging
```

For Helm, supply the exact chart revision and values. Then inspect manifests generated by Argo CD, as Application overrides or secondary sources absent locally may apply:

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Review newly created, renamed, namespace-changed, and prunable resources. A seemingly single-field change can pull in broader diffs if a revision or dependency shifted simultaneously.

### After Deployment

Verify across two layers:

| Layer | Evidence |
|---|---|
| Configuration | Right revision, expected operation, desired/live match within managed scope |
| Operations | Health, rollout, error rates, serving capability, and business criteria |

An Application that is `Synced` while its workload is `Degraded` has not finished recovery. A workload that still serves traffic while desired/live remain unintentionally diverged has also not finished configuration handling.

Observe across subsequent reconciliation cycles to catch another controller overwriting the field. Do not treat a single immediate post-sync snapshot as sole proof of lasting convergence.

## 12. Recovering via Declarative Change

If a new change fails criteria, submit a change bringing configuration back to a known-good state suited to current conditions. `git revert` works for self-contained commits, but if a commit spans multiple parts or later commits landed on top, review the revert carefully so valid work is not dropped.

Example:

```diff
 images:
   - name: payments-api
-    newTag: "2026.11.1"
+    newTag: "2026.11.0"
```

Rolling back an image requires checking compatibility with ConfigMaps, data schemas, and migrations already applied. `git revert` does not automatically undo database changes or external side effects.

Argo CD provides history/rollback features, yet rollback has limitations when automated sync is enabled per system semantics. A durable Git change ensures the target configuration continues explaining which version should run on subsequent reconciliations. [Automated Sync Semantics](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automated-sync-semantics).

Avoid leaving the cluster in a recovered state while the source Argo CD still tracks keeps demanding a return to the broken config.

## 13. Lab: Accepting or Eliminating Drift with Evidence

The lab uses a ConfigMap with public data, a dedicated namespace, and manual sync. URLs below are examples; replace them with a repository you manage.

### Desired Resource in Repository

Place the file at `labs/traceable-drift/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: drift-decision
  namespace: gitops-trace-lab
data:
  mode: standard
```

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: traceable-drift-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/traceable-drift
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-trace-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Verify permissions and project, create the Application per the lab workflow, and perform baseline sync:

```bash
argocd app sync traceable-drift-lab
argocd app get traceable-drift-lab --refresh
```

### Scenario A: Unapproved Drift

Intentionally change live:

```bash
kubectl patch configmap drift-decision -n gitops-trace-lab --type merge -p '{"data":{"mode":"temporary"}}'
argocd app get traceable-drift-lab --refresh
argocd app diff traceable-drift-lab
```

Suppose the lab decision is that `standard` remains correct. Record the diff, revision, and restoration rationale, then sync:

```bash
argocd app sync traceable-drift-lab
kubectl get configmap drift-decision -n gitops-trace-lab -o jsonpath='{.data.mode}'
```

The expected value is `standard`. You do not need to create a commit changing `standard` to `standard`; retain the operation record and remediation decision.

### Scenario B: Live Change That Should Be Adopted

Set live to a new lab value:

```bash
kubectl patch configmap drift-decision -n gitops-trace-lab --type merge -p '{"data":{"mode":"enhanced"}}'
```

Suppose the application team confirms `enhanced` is the new standard configuration. Open a PR updating the exact source file:

```diff
 data:
-  mode: standard
+  mode: enhanced
```

In the PR, state that this adopts the new configuration, along with rationale and scope. After review/merge, verify the Application picked up the commit containing the change:

```bash
argocd app get traceable-drift-lab --refresh
argocd app manifests traceable-drift-lab
argocd app diff traceable-drift-lab
```

The diff may already be empty since live is already `enhanced`; this is a valid outcome when the newly accepted desired state matches live. Still, record the exact revision and verify the value comes from the real declarative source rather than a forgotten override.

This lab does not require touching production, committing Secrets, or toggling shared-system automation.

## 14. Evidence Bundle for Completing Remediation

Suggested compact record for each case:

| Information | Required Content |
|---|---|
| Scope | Application, cluster, namespace, resource, and field |
| Observation | Desired/live before remediation, revision, and timestamp |
| Cause | Verified actor or config layer; remaining uncertainty if any |
| Decision | Keep Git, adopt new change, or delegate field ownership |
| Declaration | PR/commit, revision, or selected artifact bundle |
| Execution | Operation/sync and related policies |
| Outcome | Converged configuration and operational criteria met |
| Follow-up | Restore temporary policies, investigate drift source, or preventive items |

Do not mark "resolved" merely because a refresh shows `Synced`. If status was achieved through a new exception, evidence must explain that exception and its sync impact. If achieved through direct edits, prove desired state was updated or the previous config was restored as decided.

## 15. Habits That Reduce Recurring Drift

Argo CD recommends structuring deployment configurations for reviewable, traceable changes, while ensuring render tools and configuration sources are properly managed. [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

From an operational standpoint, maintain these habits:

- Establish clear ownership for images, replicas, values, and Application templates.
- Keep changes small enough to explain with a single goal.
- Review rendered manifests and deployment behavior, not only source diffs.
- Attach a deadline to emergency fixes for returning to an approved configuration.
- Keep artifact references immutable and sufficient for reproducibility.
- Investigate actors repeatedly editing live state instead of re-syncing or broadening ignores without justification.

Drift remediation is complete when someone else can trace evidence from the initial divergence to the decision, declarative source, revision, and final operational state. That chain ensures Git continues explaining what configuration the cluster is converging toward and why.
