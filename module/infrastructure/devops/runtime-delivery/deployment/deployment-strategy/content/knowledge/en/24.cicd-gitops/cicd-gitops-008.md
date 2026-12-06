# Evaluating Whether Reconciliation Can Restore Old Configuration After Emergency Operations

> **Chapter:** CI/CD and GitOps  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** evaluate how the GitOps reconciliation loop responds to emergency cluster changes; determine when the controller overwrites a hotfix and when it can restore old configuration from the source of truth; perform reverts, pause/resume, inspect drift, and verify post-recovery state on Kubernetes/cloud.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain desired state, live state, drift, and the reconciliation loop in GitOps.
2. Distinguish emergency cluster operations from changes already recorded in the source of truth.
3. Evaluate whether the controller will restore old configuration or re-apply new configuration.
4. Identify the exact Git revision, Helm values, Kustomize overlay, or artifact holding the configuration to restore.
5. Recognize the roles of auto-sync, self-heal, prune, retries, sync policies, and suspended states.
6. Distinguish GitOps-managed fields from fields owned by HPA, operators, or other controllers.
7. Execute controlled emergency changes, update the source of truth, and safely resume reconciliation.
8. Verify configuration rollbacks do not cause side effects on databases, queues, secrets, or resources outside declarative state.
9. Build runbooks and rehearse configuration recovery after emergency operations.

## 2. What Is a Reconcile Loop?

GitOps manages infrastructure and applications via desired state stored in a declarative source, typically a Git repository, Helm chart repository, or OCI artifact. The controller watches this source and the live state on the cluster, then attempts to converge live state toward desired state.

Three concepts to distinguish:

- **Desired state:** configuration declared in the authoritative source, such as a Git commit, Helm values, or Kustomize overlay.
- **Live state:** actual resources existing on Kubernetes/cloud at the time of inspection.
- **Drift:** difference between desired state and live state.

The **reconcile loop** is the cycle of reading desired state, observing live state, computing differences, and applying actions to converge. This cycle can run on intervals, webhooks, events, or manual reconcile triggers.

~~~text
Source of truth (Git / Helm / OCI)
              |
              v
        Desired state
              |
              v
       GitOps controller
              |
      Compare desired/live
              |
        +-----+-----+
        |           |
      Same         Drift
        |           |
        v           v
      Observe    Apply / Sync
                    |
                    v
                Live cluster
                    |
                    +----> Observe again
~~~

The goal of reconciliation is to converge on the currently declared state. The controller does not inherently know which configuration is "best," "oldest," or "safest" unless the state source explicitly states it.

## 3. Does Reconciliation Automatically Restore Old Configuration?

The answer depends on the current desired state.

**Reconciliation does not automatically pick an older version.** It applies the desired state from the configured source. Therefore:

- If Git/the source of truth currently holds the old configuration and the controller manages that resource, reconciliation can restore the old configuration after live state was altered in an emergency.
- If Git/the source of truth still holds the new configuration, editing the live cluster to the old configuration may be overwritten back to the new configuration by the controller.
- If the controller is paused, lacks permissions, cannot reach the source, or the resource is outside managed scope, reconciliation may not execute.
- If the change caused side effects outside declarative resources, reconciliation does not automatically reverse those side effects.

| State | Configuration in Git | Emergency Cluster Operation | Reconciliation Outcome |
|---|---|---|---|
| A | Old config v2 | Live state edited to v3 | Controller can return live state to v2 |
| B | New config v3 | Live state edited to v2 | Controller can push live state back to v3 |
| C | Git reverted to v2 | Live state still v3 | Controller can apply v2 to cluster |
| D | Git keeps v3, controller suspended | Live state edited to v2 | Temporary change persists until reconcile is re-enabled |

What matters is establishing desired state before re-enabling the controller. Otherwise, emergency fixes can be reversed the moment reconciliation resumes.

### 3.1. Real-World Scenario Example

Git currently declares:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 5
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v3
          env:
            - name: PAYMENT_MODE
              value: "new"
~~~

During an incident, an operator uses `kubectl` to switch the image back to `v2` and change `PAYMENT_MODE` to `legacy` to restore transactions. The live cluster temporarily runs the `v2` configuration.

If Git still contains `v3` and the controller has auto-sync/self-heal enabled, the controller can detect drift and re-apply `v3`. The emergency fix vanishes right after the operator saw the service recover.

If the decision is to keep `v2`, update the source of truth with a revert commit or change manifests/values to `v2` and let the controller reconcile. Once Git declares `v2`, reconciliation becomes the mechanism converging the cluster to the recovery configuration.

### 3.2. Reconciliation Is Not Version History

Controllers do not by default save and select "last known good" like a backup system. Git history, Helm release history, or artifact repositories can help locate prior configurations, yet operators must choose the revision and update desired state.

To restore properly, identify:

- Which commit/release revision was known good.
- Which image digest ran with that revision.
- Which ConfigMap/Secret references and feature flag versions accompanied it.
- Whether schemas/databases remain compatible with the old version.
- Which resources belong to GitOps and which are managed by other controllers.

## 4. Authoritative Sources of State

A cluster can have multiple configuration layers. Never assume a single YAML file is the final source.

| Source | Role | What to Check |
|---|---|---|
| Git repository | Stores manifests, overlays, policies, and revisions | Branch, commit, path, reviews/approvals |
| Kustomize | Combines base with per-environment overlays | Patches, image transforms, generators, and namespaces |
| Helm | Templates resources from charts and values | Chart version, values files, release revision |
| OCI artifact | Packages charts/manifests/configs | Digest, provenance, registry access |
| External secret manager | Supplies secret values/versions | Secret references, rotation state, sync status |
| Cluster live state | Current state after apply/controllers | Managed fields, annotations, drift |
| Other operators/controllers | Manage specialized fields or resources | Ownership, reconciliation priority, and conflicts |

With Kustomize, production configuration may result from a base plus multiple overlays/patches. With Helm, effective values may derive from chart defaults, values files, `--set`, or controller-specific values. Reverting just one file may not return effective configuration to the old version.

Before concluding GitOps can restore configuration, verify the exact revision and pipeline generating the effective desired state.

## 5. Conditions Required for Reconciliation to Restore Old Configuration

A reconciliation loop can restore old configuration only when key conditions hold:

1. **Old configuration revision exists:** the old commit, chart, values, or manifest remains accessible.
2. **Desired state points to the old version:** the source of truth has been reverted or pointed to the old revision.
3. **Resource is within managed scope:** the controller tracks the resource and fields needing restoration.
4. **Controller is active:** reconciliation is not suspended/paused, source is reachable, and controller has sufficient permissions.
5. **No other controller overwrites in conflict:** HPA, operators, admission mutations, or other automation do not repeatedly alter the same fields.
6. **Artifacts still exist:** images/charts/packages referenced by the old config can still be pulled.
7. **Dependencies are compatible:** current schemas, secrets, APIs, and data still support the old configuration.
8. **Policies allow syncing:** sync windows, approvals, health gates, and prune policies do not block or alter the action.
9. **No side effects require separate recovery:** database migrations, queue messages, payments, or data outside resource manifests have dedicated runbooks.

Missing any condition can prevent reconciliation from running, cause partial execution, or apply manifests while the application still fails to work.

## 6. How Auto-Sync, Self-Heal, and Prune Affect Behavior

GitOps controllers have varying names and settings, yet three behaviors must be distinguished.

### 6.1. Auto-Sync

Auto-sync allows the controller to automatically apply desired state when a source revision changes or when policy allows. If Git was reverted to `v2`, auto-sync can deploy `v2` automatically without manual sync commands.

If Git remains at `v3`, auto-sync can push `v3` back after an operator patches live state to `v2`.

### 6.2. Self-Heal

Self-heal is the behavior of correcting live cluster drift to match desired state. This is the mechanism that commonly overwrites direct emergency patches.

Depending on controller and configuration, self-heal can:

- Detect fields differing from desired state.
- Reset fields to declared values.
- Re-apply managed resources or resource sections.
- Retry when apply fails.

Not every field in an object is necessarily managed or self-healed; inspect diffs, ignore rules, and ownership.

### 6.3. Prune

Prune handles resources managed by GitOps that are no longer present in the desired source. If prune is enabled, the controller can delete tracked resources removed from source.

During emergency response, be careful when deleting/moving manifests: a resource removed from Git may be pruned on sync. Prune does not mean the controller will delete every manual object in the cluster; behavior depends on controller tracking/ownership and policies.

### 6.4. Sync Policies and Retries

Syncing can be constrained by:

- Manual sync or approvals.
- Sync windows.
- Health checks.
- Retry/backoff.
- Resource hooks/waves.
- Permissions/RBAC.
- Admission policies.
- Source repository/registry outages.

Therefore, "Git was reverted" does not mean the live cluster has recovered. Monitor sync status, applied revision, and post-apply health.

## 7. Distinguishing Emergency Actions from Durable Changes

During an incident, modifying the live cluster immediately may be necessary to reduce impact. This action can be reasonable, yet you must know whether it is temporary or becomes the new desired state.

### 7.1. Direct Emergency Patches

Example:

~~~bash
kubectl patch deployment checkout-api -n production --type=merge -p '{"spec":{"template":{"spec":{"containers":[{"name":"api","image":"registry.example.com/checkout-api:v2"}]}}}}'
~~~

This example illustrates swapping the image in a live Deployment. With GitOps, the change can be reconciled back if the desired source still holds `v3`. Moreover, merge patches on container lists can have schema-dependent semantics; in practice, use verified manifests/patches and inspect diffs before applying.

### 7.2. Durable Changes via the Source of Truth

If deciding to keep `v2`:

1. Identify the commit/manifest/Helm values containing `v3`.
2. Create a revert commit or update desired values to `v2`.
3. Review the diff and verify the right environment.
4. Check artifact/config/schema compatibility.
5. Merge via incident/break-glass procedures.
6. Let GitOps reconcile.
7. Verify the applied revision and healthy workloads.

This keeps the cluster and source of truth consistent after an incident.

### 7.3. When an Emergency Patch Must Be Kept Temporarily

If the source of truth cannot be updated immediately:

- Identify which controller could overwrite the patch.
- Temporarily pause/suspend reconciliation within exact scope if supported.
- Record the patch, timestamp, operator, and reason.
- Assign an owner and deadline to update Git.
- Do not pause the entire cluster when only one application/resource is affected.
- Once source is updated, resume/reconcile and verify.

Pausing is a temporary coordination measure, not a way to complete a rollback. Leaving reconciliation paused long-term lets drift accumulate and disables automated safeguards.

## 8. Controlled Emergency Change Procedure

### Step 1 — Identify Scope and Current State

Gather:

- Kube context, cluster, namespace, and application.
- Associated GitOps Application/Kustomization/HelmRelease.
- Desired source revision and live revision.
- Sync status, health status, and drift diff.
- Fields requiring changes.
- Other controllers potentially managing the same fields.
- Blast radius and data impact.

Do not run mutating commands before confirming you are targeting the exact cluster and namespace.

### Step 2 — Define the Emergency Goal

Explicitly record:

- Must we restore an old version/config or apply a new hotfix?
- Is the change temporary or durable?
- Which configuration is the target post-incident state?
- Does the controller need pausing prior to patching?
- What conditions govern resuming reconciliation?
- Who approves and who monitors?

Do not use "rollback" as a catch-all word without identifying which image, config, routing, secret, and schema will change.

### Step 3 — Preserve Evidence

Save:

- Desired revision prior to the incident.
- Live manifest/diff prior to patching.
- Commands or patches executed.
- Resource versions and timestamps.
- Related events, logs, traces, and metrics.
- Operator and approvals.

Do not store raw secrets in configuration snapshots or tickets. Redact sensitive data before saving.

### Step 4 — Execute the Emergency Operation

If live state must change immediately, use the minimal verifiable action. If the controller will overwrite it within minutes, pause/suspend the exact target per platform runbook, or update the source of truth right away if already decided.

Do not change multiple unrelated resources simultaneously without understanding dependencies. Prefer a single narrowly scoped change, verify its effect, and then proceed.

### Step 5 — Synchronize the Source of Truth

- If keeping old configuration: revert source to a known-good revision.
- If a hotfix is needed: commit the hotfix and corresponding manifests.
- If temporary: record an exception/temporary overlay with an owner and expiry.
- If deciding not to keep the patch: restore current desired source and let the controller re-apply.

Review the final diff before letting the controller sync.

### Step 6 — Resume and Reconcile

Once desired state is accurate:

1. Resume the controller or re-enable auto-sync per policy.
2. Trigger reconcile/sync if needed.
3. Monitor controller apply and retries.
4. Inspect resource status and managed fields for conflicts.
5. Check Pod startup/readiness, service endpoints, and routing.
6. Run smoke tests across real access paths.
7. Reconcile live state against expected source revision.

### Step 7 — Close the Incident and Eliminate Drift

- Confirm the applied source revision.
- Confirm no unrecorded emergency patches remain.
- Verify controllers are no longer repeatedly overwriting fields.
- Remove temporary pauses/suspends.
- Remove temporary overlays/exceptions once expired.
- Document root cause and improve workflows so future changes happen faster via source of truth.

## 9. Pausing and Resuming Reconciliation

Sometimes a controller must be paused during an incident to stop it from overwriting an emergency fix. The method depends on the tool.

### 9.1. Flux

Flux provides suspend/resume for reconciliation resources like `Kustomization` or `HelmRelease`. You can use the corresponding CLI or edit the `suspend` field per governance processes.

Illustrative commands:

~~~bash
flux get kustomizations -A
flux suspend kustomization checkout-api -n flux-system
# Perform emergency operation and update source per runbook
flux resume kustomization checkout-api -n flux-system
flux reconcile kustomization checkout-api -n flux-system
~~~

Resource names and namespaces must match the cluster. Suspending one `Kustomization` does not necessarily stop every controller or child resource; check related `HelmRelease`s, source controllers, and operators.

### 9.2. Argo CD

Argo CD has sync policies and automated sync/self-heal modes manageable per `Application`. During an incident, verify whether auto-sync/self-heal is enabled and which applications will be affected if policy changes.

Do not disable automated sync across an entire project/cluster when only one app needs an emergency patch. Use organization-standardized pause/disable-sync mechanisms, log before/after policies, and re-enable after updating the source of truth.

### 9.3. Do Not Pause and Forget to Resume

Every suspend requires:

- Reason and incident/ticket ID.
- Resource scope.
- Owner.
- Start timestamp.
- Deadline or resume conditions.
- Desired revision to apply upon resume.
- Post-reconcile verification steps.

Set alerts for controllers/applications suspended longer than thresholds. Pausing without an owner or expiration easily becomes prolonged drift.

## 10. Inspecting Diffs Before Reconciling

Before letting the controller apply state, know exactly which changes will occur.

### 10.1. Diff Items to Check

- Image tags/digests.
- Replica counts and autoscaling settings.
- Environment/config references.
- Secret versions/references.
- Services, Ingress/Gateways, and routing.
- Service accounts, RBAC, and security contexts.
- Resource requests/limits.
- Probes and termination settings.
- PVCs, storage, and network policies.
- Custom resource/operator settings.
- Resources added, modified, or pruned.

Do not inspect only the image field. A revert commit might simultaneously revert configs, routing, or access permissions.

### 10.2. Observation Tools

These commands are read-only:

~~~bash
kubectl get deployment checkout-api -n production -o yaml
kubectl describe deployment checkout-api -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl get pods -n production -l app=checkout-api -o wide
~~~

With GitOps tools, use corresponding `get`/`status`/`diff` commands to view source revision, sync status, and diff. For example, Argo CD can inspect Applications and app diffs; Flux can inspect `Kustomization`/`HelmRelease` status and reconcile conditions.

Diff commands must run in the right context/namespace and avoid exposing secrets. Some tools rendering manifests may display sensitive data if secrets are rendered inline; save only redacted output.

### 10.3. Inspecting Managed Fields

Kubernetes can display field managers in `metadata.managedFields`. This is a helpful signal for seeing which manager updated a field, especially with Server-Side Apply.

However:

- `managedFields` does not replace system ownership documentation.
- Field ownership can change across applies.
- Different controllers/operators can manage different fields on the same resource.
- Conflicts can arise when two managers apply the same field.
- Never blindly force ownership during an incident.

If HPA manages replica counts, GitOps should not continuously force `replicas` to a fixed number. If cert-manager manages a certificate Secret, do not let GitOps overwrite contents issued by cert-manager.

## 11. Resources Managed by Multiple Controllers

A Kubernetes cluster typically runs multiple active controllers:

| Controller | Example Managed Scope | Reconciliation Risk |
|---|---|---|
| GitOps controller | Tracked manifests/Helm/Kustomize | Reverts fields to desired source |
| HPA | Replica counts by metrics | Conflicts if GitOps forces replicas |
| Operator | Custom resources and child resources | Recreates/updates per CR spec |
| cert-manager | Certificates and related Secrets | Secrets may be reissued/overwritten |
| External Secrets | Syncs Secrets from secret manager | Secret values may revert to external source |
| Cloud controller | Load balancers, routes, volumes | Live patches may be readjusted by controller |
| Admission webhook | Mutation/validation at create/update | Live objects differ from initial manifests |

Before editing a resource, identify the true field owner. If an emergency patch edits a Secret managed by External Secrets, the controller can sync the old value back from the secret manager. In that case, update the secret manager source or version reference, not just the Kubernetes Secret.

## 12. Prune, Delete, and Resource Restoration

Reconciliation can recreate manually deleted resources if the resource remains in the desired source and the controller has management permissions. Distinguish three cases:

1. Resource deleted from live cluster yet present in Git: the controller can recreate it.
2. Resource deleted from Git with prune enabled: the controller can delete the tracked cluster resource.
3. Resource created manually and not tracked by the controller: you cannot assume GitOps will manage, delete, or recreate it.

Pruning can be dangerous if an emergency change removes manifests for stateful resources like PVCs, database objects, or queues. Check protection policies and finalizers before syncing.

### 12.1. Reconciliation Is Not Backup/Restore

Controllers can recreate Deployments, Services, or ConfigMaps from manifests. They do not restore lost data inside PVCs/databases, reverse migrations, or replay emitted payments/events.

For stateful resources, dedicated backup/restore or recovery procedures are required. Declarative manifests describe resource configuration; they do not hold full data state.

## 13. Verifying Whether Old Configuration Is Still Safe

An old manifest might apply successfully yet no longer fit current system state.

Before reverting, verify:

- The old image remains in the registry and can be pulled.
- Old config keys still exist.
- Old secrets/certificates remain valid or have compatible alternatives.
- Database schemas remain backward-compatible.
- New event/queue payloads will not crash old workers.
- API contracts and feature flags will not cause erroneous side effects.
- CRDs/API versions are still supported by the Kubernetes cluster.
- Old IAM/RBAC and network policies remain appropriate.
- Persistent data can be read/written by the old version.
- Dependent resources have not been deleted or renamed.

If the old configuration is incompatible, do not let reconciliation apply an old manifest expecting the service to recover on its own. You may need roll-forward, adapters, compensating migrations, or data recovery.

## 14. Sample Scenario: Emergency Rollback Overwritten by Reconciliation

**Context:** `checkout-api v3` causes payment errors. An operator runs a command switching the live image back to `v2`. The GitOps application has auto-sync and self-heal enabled; Git still contains `v3`.

### Progression

1. The live cluster switches the image from `v3` back to `v2`.
2. The controller detects live state diverges from desired state.
3. The controller applies the `v3` manifest from Git.
4. `v3` Pods are recreated and payment errors return.

### Remediation

1. Keep the incident active and confirm the current image/diff.
2. Identify that the Git revision still contains `v3`.
3. Choose the known-good `v2` revision and verify schema/config compatibility.
4. Create a revert commit or update desired image/config to `v2`.
5. Review the diff to ensure only needed changes occur.
6. Let GitOps sync/reconcile.
7. Verify the controller applied the new revision and live state is `v2`.
8. Run payment sandbox smoke tests and monitor business metrics.
9. Verify no other controller writes `v3` back.
10. Document the timeline and close the incident once business behavior stabilizes.

### Invalid Inferences to Avoid

- Do not conclude GitOps "automatically rolled back to `v2`" merely because it has self-heal.
- Do not conclude rollback is complete merely because the Deployment image changed.
- Do not assume databases, secrets, or routing returned to compatible states.
- Do not ignore that the source of truth may still hold the faulty configuration.

## 15. Sample Scenario: Reconciliation Restores Old Configuration After an Emergency Patch

**Context:** Git was reverted to commit `v2` containing the known-good old image/config. During incident response, the live cluster was still running `v3` from an earlier operation.

### Conditions

- The application is tracked by the GitOps controller.
- Commit `v2` is the current desired revision.
- The controller is resumed and has apply permissions.
- The `v2` image/config still exists.
- Schemas and dependencies are compatible.

### Expected Progression

1. The controller reads commit `v2`.
2. It compares live `v3` with desired `v2`.
3. It generates a diff showing required image/config changes.
4. It applies `v2` to managed Deployments/ConfigMaps/routes.
5. Kubelet rolls out new Pods.
6. Readiness and health gates confirm Pods can serve.
7. Smoke tests through the Gateway confirm the exact release.
8. The controller continues watching with no remaining relevant drift.

In this case, reconciliation is the mechanism bringing the cluster to the declared `v2` state. If Git did not contain `v2` or the controller did not manage the resource, the outcome would differ.

## 16. Runbook: Evaluating and Recovering After Emergency Operations

### Phase A — Observe Before Changing

1. Confirm cluster/context/namespace.
2. Identify the GitOps Application/Kustomization/HelmRelease.
3. Fetch desired revision and live state.
4. Check sync status, health, diffs, and recent events.
5. Identify which controller owns each field/resource.
6. Check whether the controller has auto-sync, self-heal, and prune enabled.

### Phase B — Choose Target State

1. Decide whether to keep the emergency fix, revert to an old revision, or roll forward.
2. Verify artifact/config/schema compatibility.
3. Record target release ID, commit, and config version.
4. Determine whether to pause the controller to prevent overwrites during handling.
5. Record owner, approvals, expiration, and resume conditions.

### Phase C — Update and Reconcile

1. Perform minimal emergency patching if needed.
2. Update source of truth via revert/hotfix/temporary overlay.
3. Review diff and prune impact.
4. Resume the controller.
5. Trigger sync/reconcile per tool.
6. Monitor apply results and retries/conflicts.

### Phase D — Verify

1. Desired revision matches the decision.
2. Live resources match GitOps-owned fields.
3. No fields are unexpectedly overwritten by HPA/operators.
4. Pods are Ready/Available without abnormal restarts.
5. Service/Ingress/Gateway routes are accurate.
6. Smoke tests and business metrics pass.
7. No side effects/data inconsistencies require separate handling.

### Phase E — Close Incident

1. Re-enable any temporarily paused sync policies.
2. Remove temporary patches/overlays no longer needed.
3. Confirm no unexplained drift remains.
4. Save commits, revisions, diffs, audits, and approvers.
5. Update runbooks/automation so future changes go through the source of truth faster.

## 17. Hands-On Exercise: Verifying Whether Reconciliation Restores Old Configuration

**Context:** A checkout application is managed via GitOps. Commit `v10` deploys image `v2` and legacy payment config. Commit `v11` upgrades to image `v3` and enables a new payment mode. After rollout, payment errors rise. An operator uses `kubectl` to patch the live Deployment back to image `v2`, while GitOps still tracks commit `v11`.

### Tasks

1. Diagram desired state and live state before patching.
2. Explain why self-heal can push live state back to `v3`.
3. Identify resources/fields belonging to GitOps, HPA, External Secrets, and other operators.
4. Locate revision `v10` and verify old image/config artifacts still exist.
5. Verify whether database schemas and payment contracts are compatible with `v2`.
6. Create a revert commit or update desired source to `v10`.
7. Inspect diffs before syncing and identify resources at risk of pruning.
8. Execute reconciliation in a staging environment and record controller conditions.
9. Verify live state matches desired revision `v10`.
10. Run health checks, smoke tests, and payment sandbox tests.
11. Simulate the controller being suspended; explain why Git reverted yet the cluster did not change.
12. Simulate HPA continuing to manage replica counts; distinguish HPA-owned vs. GitOps-owned fields.
13. Simulate External Secrets re-writing an old secret; update the secret manager source properly.
14. Write a runbook for emergency patches, source updates, resuming, and post-incident checks.

### Scenario Matrix

| Git Desired State | Live State After Emergency Op | Controller | Expected Outcome |
|---|---|---|---|
| `v2` | `v3` | Active, resource tracked | Reconcile brings live to `v2` |
| `v3` | `v2` | Active, self-heal on | Reconcile pushes live to `v3` |
| `v2` | `v3` | Suspended | Live does not auto-change until resumed |
| `v2` | `v3` | Source unreachable | Sync success cannot be confirmed |
| `v2` | `v3` | Resource untracked | Cannot assume controller will fix it |
| `v2` | `v3` | HPA owns replicas | GitOps should not force replicas when ownership is split properly |
| `v2` | `v3` | Schema incompatible with `v2` | Manifest may apply yet app does not recover safely |
| `v2` | `v3` | Image `v2` missing from registry | Apply may succeed yet Pods fail to pull image |

### Self-Check Questions

1. **Does reconciliation automatically pick the oldest configuration?**  
   *No. It applies the current desired state from the configured source of truth.*

2. **Why can an emergency patch disappear after a few minutes?**  
   *The controller detects drift and self-heals toward the configuration still declared in the Git/Helm source.*

3. **What must be done to keep old configuration long-term?**  
   *Update the source of truth via a revert or old manifests/values, then reconcile and verify.*

4. **Does pausing the controller complete a rollback?**  
   *No. Pausing only halts reconciliation temporarily; desired state must be updated and resumed.*

5. **Does reconciliation restore database data altered by a destructive migration?**  
   *No. Data and side effects require separate backup/restore, compensating migrations, or compensation.*

6. **Git has been reverted yet the live cluster has not changed—what should you check?**  
   *Whether the controller is active, whether the source revision was received, whether the resource is tracked, whether sync has errors/RBAC conflicts, and whether policies block syncing.*

## 18. Checklist for Evaluating Recovery via Reconciliation

**Source of Truth**

- [ ] Correct repository/branch/path/chart/OCI source identified.
- [ ] Known-good revision holding old configuration identified.
- [ ] Effective config from base/overlays/values verified.
- [ ] Image digests, config versions, and secret references still exist.
- [ ] Review/approval obtained for revert or hotfix.

**Controller and Ownership**

- [ ] Controller managing the resource identified.
- [ ] Auto-sync, self-heal, prune, retry, and sync windows checked.
- [ ] Suspend/pause state and resume procedure understood.
- [ ] Fields owned by HPA/operators/cert-manager/External Secrets identified.
- [ ] Field ownership is not forced without understanding conflicts.
- [ ] Permissions exist for source, registry, and cluster to reconcile.

**Emergency Operations**

- [ ] Incident ID, owner, approvals, and timestamps exist.
- [ ] Live patches recorded and reconcilable.
- [ ] Pauses scoped narrowly only when needed.
- [ ] Post-incident desired state clearly decided.
- [ ] Diff and prune impacts reviewed prior to sync.
- [ ] Temporary patches or pauses are not left indefinitely.

**Recovery and Verification**

- [ ] Controller applied the exact source revision.
- [ ] Live state matches GitOps-owned fields.
- [ ] Old artifacts pull cleanly and configs are compatible.
- [ ] Databases/events/secrets/routing verified separately.
- [ ] Pod health, smoke tests, and business metrics pass.
- [ ] No unexplained drift remains.
- [ ] Audits and runbooks updated.

**Conclusion:** reconciliation can restore old configuration after emergency operations when the old configuration has been reinstated as desired state in the source of truth and the controller still manages, reaches, and applies that resource. If Git still declares the new configuration, self-heal can overwrite emergency rollbacks and reintroduce the failure. Therefore, distinguish temporary live patches from durable changes via Git/Helm, verify diffs and ownership prior to resuming, and verify both workloads and data/side effects. Reconciliation converges declarative resources to desired state; it does not replace backups, data recovery, or off-cluster business recovery workflows.
