# Bringing Incident-Mitigation Changes Back into the Authoritative Configuration Source

## 1. Why Must Cluster Hotfixes Be Brought Back into Git?

In the GitOps model, Git holds the desired state. Controllers read configuration from the repository, compare it with actual cluster state, and continuously converge the cluster toward the declared state. Consequently, an emergency change performed directly via `kubectl`, a cloud dashboard, or a provider CLI usually alters only live state.

If a hotfix is not recorded back into the repository, the next reconciliation cycle can overwrite it. An incident thought resolved can recur when:

- Argo CD automatically re-syncs the Application.
- Flux continues reconciling the Kustomization or HelmRelease.
- Another pipeline renders and applies manifests from the old Git branch.
- The cluster is recreated or workloads are replaced.
- Another operations team runs a deployment from the configuration source lacking the hotfix.

For example: during an incident, an engineer increases the `orders` API timeout from 2 seconds to 5 seconds by directly editing the Deployment. Error rates drop immediately. Yet the repository still declares 2 seconds. When the GitOps controller syncs again, the Deployment reverts to 2 seconds and errors reappear.

Bringing incident-mitigation changes back into the authoritative configuration source means turning the decision applied during the incident into a declarative change that can be reviewed, tested, audited, and reproduced. The live cluster must converge on an approved Git configuration.

## 2. Distinguishing Desired State, Live State, and Drift

| Concept | Meaning | Example |
| --- | --- | --- |
| Desired state | State declared in Git or the authoritative config source | Deployment with 4 replicas, 5-second timeout |
| Live state | State currently existing in the cluster | Deployment currently running with 5-second timeout |
| Drift | Difference between desired state and live state | Git declares 2 seconds while cluster runs 5 seconds |
| Reconciliation | Process where controller detects and handles differences | Argo CD/Flux updates cluster per Git |
| Hotfix | Emergency change to restore service | Increasing timeout, changing route, temporary scaling |
| Source of truth | Organization-recognized location of authoritative configuration | Git repository, Helm values, or Kustomize overlay |

Not every live-state difference is drift that belongs in Git. HPA may adjust replica counts under load; the scheduler assigns nodes; controllers add metadata; Pod status and EndpointSlices change constantly. Those are runtime states or controller-managed fields.

The goal is to bring the **long-term configuration intent** of the hotfix back to its proper owning source, rather than copying an entire `kubectl get` output into a new manifest.

## 3. When Are Direct Cluster Changes Reasonable?

Prefer making changes through Git while pipelines and controllers operate normally. Direct changes may be necessary when:

- Production is experiencing an outage and pipeline wait times exceed the incident budget.
- CI/CD or Git hosting is experiencing an outage.
- Blast radius must be reduced immediately—for example, scaling down a failing workload or blocking a route.
- Temporary investigative actions are authorized by the incident commander.
- An out-of-Git change is a break-glass step documented in a runbook.

Break-glass is controlled emergency privilege. The executor must record incident ID, approver, cluster/namespace/resource, timestamp, commands or actions, before/after values, and reason. These permissions must be bounded by RBAC, duration, and scope.

After the service stabilizes, convert decisions that remain in effect into Git changes. If an action is strictly a temporary mitigation, record its expiration, removal conditions, and owner to prevent workarounds from turning into permanent configuration.

## 4. Incident-to-Git Workflow

A safe workflow can be divided into steps:

1. **Stabilize:** restore the service with the smallest possible change and confirm its effect.
2. **Record:** log incident ID, timestamp, resource, operator, commands, and before/after values.
3. **Protect reconciliation:** identify which controller manages the resource; if needed, pause auto-reconciliation per authorized procedure.
4. **Capture delta:** diff live state against desired state and isolate the intentional changes.
5. **Classify:** separate durable configuration, runtime fields, sensitive data, and controller-generated changes.
6. **Codify:** edit the exact source file, chart values, or overlay that owns the configuration.
7. **Validate:** render, lint, run policy checks, test, and review the diff.
8. **Merge and reconcile:** merge through the approval process and let the controller synchronize.
9. **Verify:** confirm live state matches desired state and the service remains healthy.
10. **Close:** remove temporary pauses, record audits/postmortems, and update runbooks.

~~~mermaid
flowchart TD
    A[Production incident] --> B[Stabilize service]
    B --> C[Record hotfix and owner]
    C --> D{Could GitOps reconcile immediately?}
    D -->|Risk of overwrite| E[Controlled pause or disable auto-reconcile]
    D -->|No| F[Capture live diff]
    E --> F
    F --> G[Classify intended config delta]
    G --> H[Update source in branch]
    H --> I[Render, validate, test, review]
    I --> J[Merge approved change]
    J --> K[Resume / sync controller]
    K --> L[Verify health and zero unintended drift]
    L --> M[Close incident and audit]
~~~

Never skip identifying the resource owner. If a Deployment is generated from a `HelmRelease`, `Kustomization`, or another `Application`, edit the highest-level source managing it. Editing child manifests directly can be overwritten on the next render.

## 5. Recording Hotfixes Immediately Upon Execution

During incidents, operators focus on restoring service and may forget exactly what changed. Record minimum information:

| Field | Content to Record |
| --- | --- |
| Incident | ID, severity, start time, and incident commander |
| Environment | Cluster, region, namespace, account/project |
| Resource | Kind, name, owner/controller, and expected Git path |
| Before/after | Values before and after the change |
| Action | Command/API/dashboard action and executing identity |
| Reason | Symptoms, hypothesis, and rationale for workaround |
| Scope | Single Pod, workload, region, or entire fleet |
| Expiry | When to re-evaluate or remove temporary changes |
| Verification | Metrics/logs/tests proving service recovery |

Example incident note:

~~~text
Incident: INC-2026-0412
Service: orders
Cluster/namespace: prod-hcm / commerce
Resource: Deployment/orders-api
Change: requestTimeout 2s -> 5s
Reason: downstream inventory latency spike caused request timeout
Applied by: on-call engineer, 10:42 UTC
Verification: 5xx fell from 8% to 0.7%, p95 returned below SLO
Git owner: environments/prod-hcm/orders/values.yaml
Follow-up: validate dependency timeout budget and codify before resume
~~~

Never write tokens, passwords, private keys, cookies, raw secrets, or customer data into incident notes, PRs, or Git commits.

## 6. Capturing Live Diffs Without Copying Runtime Noise

### 6.1. Inspecting Current State

`kubectl` can be used to inspect resources:

~~~bash
kubectl get deployment orders-api -n commerce -o yaml
kubectl diff -k environments/prod-hcm
kubectl get deployment orders-api -n commerce -o json
~~~

These commands are examples; Kustomize paths and resource names must match the environment. `kubectl get` shows the live object. `kubectl diff` compares configuration rendered from local sources against live objects when manifests and context are accurate. Verify the current context/cluster before running any production commands.

### 6.2. Fields That Should Not Enter Git from Live Output

Typically do not copy verbatim:

- `status` and status fields updated by controllers/kubelet.
- `metadata.creationTimestamp`, `resourceVersion`, `uid`, `generation`.
- `metadata.managedFields` and server-side apply metadata.
- Pod IPs, `nodeName`, container runtime IDs, and restart counts.
- Auto-generated `ownerReferences` or annotations, unless intentionally configured.
- Tokens or data mounted into Secrets.

Some annotations/labels carry operational meaning and must be retained if they belong to desired state. Understand the origin of every field before omitting or committing it.

### 6.3. Distinguishing Desired Config from Controller-Driven Values

For example, a Deployment has `replicas = 6` in live state while HPA owns the scale target. If `replicas = 6` is committed to Git, the controller or apply process may contend with HPA. Identify which fields HPA manages and how the GitOps controller handles those fields.

Similarly, do not hardcode the current Pod count in Git just because replicas scaled up during an incident. If `minReplicas`/`maxReplicas` need adjustment, update the HPA configuration at its owning source.

### 6.4. Resources Generated by Charts/Operators

If a Deployment is generated by a Helm chart or custom operator:

- Identify the root `HelmRelease`/Helm values or custom resource.
- Edit supported values/CR fields.
- Re-render the chart or let the operator generate the resource.
- Avoid patching child Deployments directly if the next reconciliation re-renders from the parent.

Editing at the proper ownership layer ensures the change survives subsequent reconciliations and upgrades.

## 7. Classifying Changes Before Codifying

| Change Group | Example | How to Return to Source |
| --- | --- | --- |
| Durable application config | Timeouts, default feature flags, env vars, resource requests/limits | Update manifests/Helm values/Kustomize overlays |
| Routing/network policies | Ingress routes, service weights, NetworkPolicies | Update chart or manifest owning the route/policy |
| Scaling policies | HPA min/max, KEDA triggers, worker concurrency | Update root scaling resource |
| Image/version | Image tag or digest | Update release values with verified immutable digest |
| Runtime-only state | Pod IP, status, restart count, EndpointSlice | Do not commit |
| Autoscaled values | Replica count adjusted by HPA | Adjust HPA policy if needed; do not freeze runtime value |
| Secret material | Passwords, API tokens, private keys | Update secret manager/external secret references; never commit plaintext |
| Data-plane side effects | Database updates, queue purges, cache invalidations | Create separate migrations/runbooks/audits; Git manifests do not undo side effects |
| Temporary workarounds | Disabling a feature for 30 minutes, blocking a route | Codify if still active; record expiry and removal plan |

One incident action may span multiple groups. For instance, changing an image and raising memory limits are both desired configs; HPA scaling replicas may simply be a runtime response.

## 8. Putting Hotfixes on a Branch and Editing the Right Source

### 8.1. Start from the Currently Deployed Revision

Record the Git commit/revision the controller is currently deploying. Create a branch from the appropriate source branch and confirm no newer commits modified the same resource. If the repository has advanced, update the branch and resolve conflicts deliberately.

Do not generate a new manifest from the entire live object and replace the old file. Doing so can wipe out templates, anchors, values, policies, or environment variables of other workloads.

### 8.2. Edit the Right Configuration Layer

For a repository structured by base and environment overlays:

~~~text
deploy/
  base/
    orders/
      deployment.yaml
      service.yaml
      kustomization.yaml
  overlays/
    staging/
      orders/
        kustomization.yaml
        patch.yaml
    prod-hcm/
      orders/
        kustomization.yaml
        patch.yaml
~~~

If the hotfix applies only to `prod-hcm`, change the `prod-hcm` overlay. If it is a common config verified for all environments, consider editing `base` and verifying impact across staging/other production clusters.

For Helm, update values files or chart templates per repository ownership. For `ApplicationSet`/Flux `Kustomization`, edit the generator/parent source if that is the true declarative origin.

### 8.3. Prefer Small, Explainable Changes

A good PR:

- Alters only the fields needed to address the incident.
- Documents rationale and evidence.
- Includes the incident ID in the PR/commit.
- States clearly whether the change is permanent or temporary.
- Records expiry/owner if it is a workaround.
- Includes verification and rollback methods.

Do not bundle refactors, file renames, or unrelated version bumps into the hotfix PR. Small changes help reviewers evaluate blast radius and reduce conflict risk.

### 8.4. Use Image Digests Instead of Mutable Tags

If a hotfix is an image rollback, prefer verified immutable digests rather than tags like `latest`. Clearly record image registry, digest, and provenance. If tags are used, ensure consistent tag pinning/resolution so the controller does not deploy a different image when the tag updates.

## 9. Secrets and Sensitive Data

Never pull a live Secret and commit its YAML contents to Git. Secret manifests may use base64, yet base64 is not encryption.

If an incident required rotating credentials:

1. Rotate credentials in the secret manager or approved secret management system.
2. Update the `ExternalSecret`, `SecretStore`, CSI reference, or appropriate reference mechanism.
3. Put the new version/reference into Git.
4. Verify workloads receive the new version and connect successfully.
5. Revoke old credentials after confirming all consumers migrated.

If a credential leaked, treat it as an independent security incident: revoke/rotate immediately per procedure, restrict access, and preserve audits. Do not wait for a PR to finish before revoking a compromised secret.

## 10. Validating Before Merge

### 10.1. Render Configurations

With Kustomize:

~~~bash
kubectl kustomize environments/prod-hcm
~~~

With Helm:

~~~bash
helm template orders ./charts/orders -f environments/prod-hcm/orders-values.yaml
~~~

Rendering must use the exact chart, plugin, and values versions as the pipeline. Rendered output must be inspected to confirm the hotfix appears in the right resource, namespace, and environment.

### 10.2. Syntax and Policy Checks

Run repository-mandated checks:

- YAML/schema validation.
- Kustomize/Helm rendering.
- Kubernetes schema and API version compatibility.
- Policy-as-code: security context, privileges, image registries, resource limits.
- Secret scanning and policies banning plaintext secrets.
- Unit/integration/smoke tests relevant to the change.
- Diff review to catch unintended deletions or replacements.

Do not treat a render command as proof the change is safe. Read the diff and understand its impact on live resources.

### 10.3. Server-Side Dry Run and Diff

Rendered manifests can be checked against the API server:

~~~bash
kubectl diff -f rendered-orders.yaml
kubectl apply --server-side --dry-run=server -f rendered-orders.yaml
~~~

This is a supplementary check and does not replace the GitOps controller. Server-side dry-run catches schema/admission errors, yet does not prove the rollout will stay healthy or that all controllers handle fields identically.

### 10.4. Impact Check

Before merging, answer:

- Which resources will change?
- Will any resources be pruned/deleted?
- Are selectors, immutable fields, or service identities changing?
- Is there an impact on HPAs, PDBs, autoscalers, service meshes, or ingresses?
- Are there schema/database changes requiring deployment ordering?
- Are stable capacity and rollback targets still available?

## 11. Pull Requests, Reviews, and Audits

The PR should show reviewers the connection between the incident and the desired-state change:

~~~text
Title: [INC-2026-0412] Persist orders API timeout hotfix

Context:
Inventory latency spike caused orders API requests to time out.
The emergency mitigation increased request timeout from 2s to 5s.

Change:
Persist the approved timeout in the prod-hcm orders overlay.

Validation:
- Rendered production overlay
- Reviewed live-vs-rendered diff
- Schema and policy checks passed
- Smoke test and 5xx/p95 verification passed

Risk and recovery:
- Confirm downstream timeout budget remains bounded
- Revert this overlay change if the mitigation causes resource exhaustion

Follow-up:
- Revisit inventory latency and timeout budget after incident
~~~

Require review proportional to risk. Production hotfixes may use an emergency approval path yet still require accountable people, audit trails, and post-incident review. Never use shared admin identities or unattributed commits.

After merge, record commit SHA, PR URL/ID, reviewers, pipeline run, and controller sync revision in the incident record.

## 12. Coordinating with Argo CD

### 12.1. Argo CD Application Management

Argo CD compares desired manifests from Git/Helm/Kustomize against live objects. Automated sync lets Argo CD automatically apply source changes. Self-heal lets the controller correct live drift even when Git has not changed. Prune deletes resources no longer in source if enabled by policy.

This means direct cluster hotfixes can be overwritten by self-heal. If source lacks the hotfix, understand sync policies and coordinate to avoid races between incident actions and the controller.

### 12.2. Controlled Suspension of Automated Sync

Argo CD does not use Flux Kustomization's suspend mechanism. You can temporarily disable an Application's automated sync policy through approved operational workflows, or use your organization's rollout governance mechanisms. Do not manually edit layered Application/ApplicationSet objects without knowing what generates them.

Example status inspection:

~~~bash
argocd app get orders-prod
argocd app diff orders-prod
~~~

Disabling automated sync must be logged with an owner and time limit. After the PR merges and the source revision contains the hotfix, re-enable policy or sync per runbook.

### 12.3. Syncing After Git Contains the Hotfix

Before syncing:

- Confirm the Application points to the right repository, path, target revision, and destination.
- Confirm rendered desired state contains the hotfix.
- Inspect the diff, especially resources slated for pruning or replacement.
- Check sync waves/hooks and dependency ordering.
- Ensure no newer commits overwrite the change.

After syncing, confirm the Application is Synced/Healthy, workloads are Ready, and metrics have recovered. Synced status only indicates desired/live convergence per Argo CD comparison; it does not automatically prove business behavior is right.

### 12.4. Automated Sync, Self-Heal, and Prune

These three settings have distinct effects:

- Automated sync: auto-applies when a new Git revision needs syncing.
- Self-heal: corrects drift caused by live edits when source has not changed.
- Prune: deletes live resources no longer declared in source during sync.

Do not disable prune arbitrarily if leaving orphaned resources creates risk; nor enable prune during a hotfix without reviewing resource deletions. Evaluate actual policies on the Application and running Argo CD version.

## 13. Coordinating with Flux

### 13.1. Kustomization and HelmRelease

Flux typically uses a source controller to fetch artifacts from Git/Helm repositories, after which the Kustomize controller or Helm controller reconciles resources. If live resources are edited directly, the next reconciliation can revert them to the Git configuration.

### 13.2. Intentional Suspend/Resume

Flux supports suspending and resuming reconciliation for `Kustomization` or `HelmRelease`. Example:

~~~bash
flux get kustomizations -A
flux suspend kustomization orders-prod -n flux-system
flux resume kustomization orders-prod -n flux-system
~~~

For `HelmRelease`, use the corresponding suspend/resume commands for that resource. Names and namespaces must match the cluster. Suspend should be used only for the necessary break-glass window; record owner, reason, and resume timestamp.

### 13.3. Safe Resume Sequence

1. Codify the hotfix in the Git path that the `Kustomization`/`HelmRelease` actually watches.
2. Verify the source controller fetched the revision containing the new commit.
3. Render and review the diff.
4. Resume reconciliation.
5. Monitor Kustomize/Helm controller status and workload health.
6. Confirm drift is eliminated and no unintended resources were pruned.

If source lacks the hotfix upon resume, Flux can immediately revert live state to the old configuration. Do not resume merely because the incident was marked resolved.

## 14. Handling Conflicts and Concurrent Changes

During incidents, multiple people might modify live resources or the repository simultaneously. Before merging:

- Compare the commit running in the cluster with the latest HEAD of the target branch.
- Check if other PRs edit the same fields/resources.
- Rebase/merge the branch and resolve conflicts by understanding each change's intent.
- Re-render the entire environment after resolving.
- Never force-push or reset shared branches to erase others' commits.
- If a hotfix is already obsolete due to a newer fix, update the PR rather than forcing the old patch through.

If two incidents simultaneously alter timeouts, replicas, or routes, merge them into one desired state with clear ownership and rationale. Avoid having two controllers/pipelines own the same resource.

## 15. Post-Reconciliation Verification

After the controller syncs, verify across multiple layers:

1. **Source:** commit SHA and rendered manifests match the approved PR.
2. **Controller:** Argo CD Synced/Healthy or Flux Ready/Reconciled per resource status.
3. **Kubernetes:** Deployment rollout complete, Pods Ready, no abnormal restart spikes.
4. **Traffic:** Service/Ingress/Gateway routes to the right backends and endpoints.
5. **Application:** smoke tests over real request paths.
6. **SLOs:** error rate, p95/p99, throughput, and saturation return to acceptable levels.
7. **Drift:** subsequent diffs show no out-of-Git hotfix or unintended discrepancies.
8. **Audit:** incident record holds PR, commit, sync revision, and approvers.

Do not stop at Pods Ready. A Deployment can look healthy at the process level while routing, dependencies, or business behavior remain broken.

## 16. Rollback, Roll-Forward, and Data Changes

### 16.1. Configuration Rollback

If a hotfix causes side effects, standard GitOps rollback is usually a revert commit or config fix commit reconciled by the controller. This preserves history and audits. Do not edit live state back to the old value while Git keeps the new value, because the controller will re-apply desired state.

### 16.2. When Reverting Is Unsafe

Not every change is reversible:

- Database migrations may have deleted or transformed data.
- Published messages may already have been processed by consumers.
- Old secrets may already have been revoked.
- New clients may have written data unreadable by old code.
- Traffic may have shifted regions or external side effects occurred.

In these cases, roll-forward with a new fix commit, compatibility window, or compensating migration may be necessary. Data compatibility must be established before rolling back the application.

### 16.3. Separating Application Rollback from Data Rollback

Reverting manifests does not automatically undo data. Explicitly document:

- Which config/image is being restored?
- Is the database schema compatible with the old code?
- Are backfills/compensations needed?
- Do queue consumers need pausing or replaying?
- Can old secrets/certificates be reused?
- Are there external side effects requiring reconciliation?

Do not bundle destructive data rollbacks into the same configuration sync step without approvals and a backup/restore plan.

## 17. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Live hotfix forgotten from Git | Reconciliation overwrites, incident recurs | Incident-to-Git checklist and owner |
| Resuming controller before source updates | Hotfix immediately reverted | Resume only after commit is fetched/rendered |
| Copying raw `kubectl get` YAML | Commits status, UID, `managedFields`, or secrets | Capture diffs and filter fields by ownership |
| Editing child resources generated by Helm/operators | Next render erases changes | Edit root chart values or custom resource |
| Committing plaintext/base64 Secrets | Credential exposure | Use secret managers and references |
| Hardcoding HPA-managed replica counts | Git and autoscaler fight for control | Edit HPA/KEDA policy at proper owner |
| Merging patches without rendering/testing | Wrong namespace, schema, or resource deletions | Render, validate, inspect diff |
| Reverting Git without checking data | Old code incompatible with new data | Compatibility checks and roll-forward plans |
| Disabling auto-sync and forgetting to re-enable | Long-lived drift, reconciliation lost | Time limits, owners, and resume verification |
| Not saving incident ID/commit SHA | Audit lost, hard to investigate | Link incident, PR, commit, and sync revision |

## 18. Runbook: Bringing Emergency Changes Back into Git

### During the Incident

1. Identify incident commander and hotfix executor.
2. Record cluster/context, namespace, resource, and current desired revision.
3. Make the minimal approved change.
4. Verify impact using metrics and smoke tests.
5. Record before/after, action, timestamp, owner, and expiry.
6. Check whether auto-sync/self-heal or Flux reconciliation could overwrite the live fix.

### After Stabilization

1. Identify root config source and exact Git path.
2. Capture live-vs-desired diff.
3. Strip runtime fields, managed fields, and secret material.
4. Move durable changes into a branch/PR.
5. Render, validate, review, and include the incident ID.
6. Merge and confirm the controller fetched the exact revision.
7. Resume/sync per controller procedure.
8. Verify health, SLOs, routes, and drift.
9. Remove temporary pauses/overrides, close audits, and postmortem.

### If the Controller Already Overwrote the Hotfix

1. Do not blindly repeat the direct edit.
2. Identify why source was not updated or why self-heal acted.
3. If the incident is still active, re-apply mitigation per break-glass policy.
4. Prioritize codifying and merging the change as soon as possible.
5. Temporarily suspend/disable reconciliation only with an owner and clear resume plan.

## 19. Hands-On Exercise: Bringing the `orders` API Hotfix Back to GitOps

**Context:** The `orders` API in Kubernetes production experiences elevated 5xx due to slow `inventory` service responses. On-call raised request timeout from 2 seconds to 5 seconds directly on the Deployment. Argo CD has automated sync and self-heal enabled. The repository still declares 2 seconds.

### Part A – Identify Drift and Ownership

1. Identify the Argo CD Application managing the Deployment.
2. Record the currently deployed Git revision and sync policy.
3. Compare the live Deployment against rendered manifests/values.
4. Locate which file declares the timeout field.
5. Distinguish HPA/controller-managed fields from the hotfix field.

**Output to record:** incident record, ownership map, and minimal diff.

### Part B – Codify the Change

1. Create a branch from the appropriate revision.
2. Edit the right production overlay or Helm values.
3. Do not copy `status`, `managedFields`, UIDs, or Secrets from live YAML.
4. Include the incident ID and reason in the PR.
5. Render manifests, run schema/policy checks, and review the diff.

**Output to record:** PR/commit containing desired state matching the hotfix.

### Part C – Controlled Reconciliation

1. Verify whether Argo CD self-heal would overwrite the live change.
2. If needed, temporarily disable automated sync per procedure and record owner/expiry.
3. Merge the PR and confirm the Application reads the exact new revision.
4. Sync/resume per procedure.
5. Confirm timeout remains 5 seconds after the next reconciliation cycle.

**Output to record:** sync revision, Application health, and live diff.

### Part D – Verify and Close Incident

1. Run smoke tests through ingress/service.
2. Monitor 5xx, p95/p99, and the inventory dependency.
3. Confirm no unintended drift exists.
4. Re-enable automated sync if temporarily disabled.
5. Record PR, commit SHA, sync result, and follow-up decision regarding timeout budget.

**Completion criteria:** learners can explain why live hotfixes get overwritten by GitOps; locate the exact source owner; move the exact delta back to Git; validate and review; reconcile without losing the mitigation; and prove live state converges with desired state.

## 20. Checklist for Bringing Incident Changes Back to the Source of Truth

### Incident and Ownership

- [ ] Incident ID, owner, approver, and timestamp recorded.
- [ ] Before/after values and hotfix reason recorded.
- [ ] GitOps controller and config source owning the resource identified.
- [ ] Hotfix classified as permanent or temporary, with expiry if needed.

### Capture and Codify

- [ ] Live state compared against rendered desired state.
- [ ] Status, `managedFields`, UIDs, `resourceVersion`, and runtime noise stripped.
- [ ] No plaintext secrets or sensitive data committed.
- [ ] Exact base/overlay/Helm values/parent resource edited.
- [ ] HPA/operator ownership and immutable fields checked.

### Validate and Review

- [ ] Rendered using exact chart/tool/version.
- [ ] Schema, policy, and secret scans passed.
- [ ] Diff inspected for prune/delete/replace impacts.
- [ ] PR includes incident ID, validation, risks, and recovery plan.
- [ ] Reviewed/approved per production policy.

### Reconcile and Verify

- [ ] Source revision contains the hotfix prior to resume/sync.
- [ ] Argo CD/Flux watches the right repository/path/revision.
- [ ] Automated sync/self-heal/suspend state managed with an owner.
- [ ] Controller reconciled successfully.
- [ ] Workloads, routes, smoke tests, and SLOs all pass.
- [ ] Live state shows no unintended drift.
- [ ] Temporary pauses/overrides removed and audit record updated.

**Key takeaway:** a hotfix restoring service in a live cluster is only an incident-mitigation step. For the change to survive reconciliation, restarts, or cluster recreation, bring the exact desired-state delta back into the authoritative configuration source, review and validate through Git, and only then let Argo CD/Flux synchronize. Never commit runtime noise or secrets; after syncing, verify controller health, application behavior, and zero drift.
