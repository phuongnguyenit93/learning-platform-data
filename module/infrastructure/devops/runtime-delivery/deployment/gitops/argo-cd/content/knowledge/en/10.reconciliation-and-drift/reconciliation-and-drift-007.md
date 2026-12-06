# Distinguishing Comparison Ignores from RespectIgnoreDifferences During Sync

In Argo CD, a field ignored during diff calculation is not automatically preserved during sync. `ignoreDifferences` defines differences excluded from determining `Synced` versus `OutOfSync` status; `RespectIgnoreDifferences=true` instructs the sync phase to honor that ignore configuration for existing resources.

This lesson belongs to the **Reconciliation and Drift** chapter of the **DEVOPS_ARGO_CD** module, focusing on the boundary between observing drift and applying desired state. After this lesson, you will be able to configure both mechanisms properly, explain initial-creation limitations, and verify whether a sync preserves a field delegated to another actor.

## 1. An Example Showing Two Distinct Questions

Suppose Git declares Deployment `payments` with three replicas:

```yaml
spec:
  replicas: 3
```

An HPA manages the workload and has scaled live replicas to `7`. The operations team wants:

1. Legitimate replica variance from the autoscaler not to trigger unintended drift alerts.
2. When releasing a new image, Argo CD not to accidentally reset replicas to `3` while updating the Deployment.

The first goal belongs to reconciliation/comparison. The second goal belongs to sync behavior. Configuring only to hide the replica diff in the UI addresses only the first question.

By default, Argo CD uses `ignoreDifferences` for computing diffs, while sync applies the desired state. `RespectIgnoreDifferences` alters how desired state is prepared for the sync step. [Sync Options Documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

## 2. Three Layers to Inspect Separately

```mermaid
flowchart TD
    G[Git and render tool] --> D[Desired manifest]
    L[Live resource] --> C[Compare]
    D --> C
    I[ignoreDifferences] --> C
    C --> R[Sync status]
    R --> Q{Sync request or policy?}
    Q -->|Yes| P[Prepare target for apply]
    D --> P
    L --> P
    X[RespectIgnoreDifferences] --> P
    P --> A[Apply and re-observe]
```

You can ask three questions in order:

- **Render:** What manifests does the current source produce?
- **Compare:** Which parts of the manifests and live state are evaluated for differences?
- **Sync:** When deploying, how is the target processed before being sent to Kubernetes?

A field absent from the diff does not prove it is absent from the rendered manifest. Likewise, a manifest containing a value does not prove a sync with respect enabled will overwrite that value on an existing resource.

## 3. ignoreDifferences Modifies Comparison

A narrow rule for the example Deployment:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /spec/replicas
```

When only replicas differ and the rule applies, this variance is not treated as a normal diff marking the Application `OutOfSync`. Other fields such as image, env, or resource limits are still evaluated.

`group` is the API group, so use `apps`, not `apps/v1`. `name` and `namespace` scope the exception to the exact object. Omitting them can broaden scope to multiple Deployments in the Application. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### Rules Must Match Rendered Output

An original name in a source file can differ from the final name after Kustomize prefix/suffix or Helm templating. Namespaces can also be added during build. Always verify group, kind, name, namespace, and field paths against rendered manifests and live resources.

A syntactically valid rule targeting the wrong namespace fails its purpose. Do not broaden the exception to all of `spec` to avoid diagnosing a mismatch.

### Ignoring Differences Does Not Change Git

If Git still contains `replicas: 3`, the rule does not edit Git to `7` or record `7` as a newly released value. It only alters how comparison interprets differences under the configured rule.

`Synced` status then means the evaluated parts match. It does not mean every field in Git equals every live field.

## 4. RespectIgnoreDifferences Alters Sync Preparation

To honor the rule when syncing an existing resource:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
```

Both parts have distinct responsibilities:

| Configuration | Question It Answers |
|---|---|
| `spec.ignoreDifferences` | Which differences are excluded from comparison? |
| `spec.syncPolicy.syncOptions` containing `RespectIgnoreDifferences=true` | Should ignore rules be honored during the sync phase? |

Argo CD computes and pre-patches the desired state before applying so the ignored parts of the existing live resource are respected. It does not modify source manifests in Git. [RespectIgnoreDifferences Mechanism](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Do not describe this option as guaranteeing that every request strips the ignored field completely or that Kubernetes locks the field against Argo CD. Understand it as target preparation for the sync operation based on ignore rules and current live state.

### What Happens When the Image Changes

Assuming the resource already exists:

| Field | Git | Live Before Sync | Goal with Ignore and Respect Configured |
|---|---|---|---|
| `spec.replicas` | `3` | `7` | Respect the delegated live value |
| Image | B | A | Update per Git to B |

A Deployment still gets synced because its image differs, even though replicas do not appear in the diff. This exact scenario must be tested to confirm respect behavior rather than merely seeing `Synced` when live replicas change.

## 5. Comparing Ignore-Only vs. Ignore Plus Respect

| Scenario | ignoreDifferences Only | With RespectIgnoreDifferences Added |
|---|---|---|
| Only ignored field differs | Difference may not produce OutOfSync | Comparison still ignores as before |
| Resource synced due to another field | Compare rule must not be assumed to preserve live field | Sync handles ignored part per respect configuration |
| No matching rule | No exception for that field | Respect option does not create ignore scope on its own |
| Resource does not yet exist | Created fresh from desired | Still created fresh from desired |
| Ignored field edited in Git | May not produce a diff | Do not expect that change to overwrite existing live via normal sync |

The last row highlights an important consequence: once a field is intentionally delegated, a commit editing only that field may no longer be the way to update it. If Git needs ownership back, adjust the management agreement and ignore configuration accordingly.

## 6. Initial Creation Is a Crucial Limitation

The respect option takes effect only when the resource already exists in the cluster. If there is no live state yet, Argo CD applies desired as declared to create the resource. [Non-Existent Resource Limitation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Example desired ConfigMap:

```yaml
data:
  managed: git-v1
  delegated: bootstrap-value
```

If the object does not exist yet, `delegated` is created with `bootstrap-value` even if `/data/delegated` is ignored and respect is enabled. There is no existing live value to preserve during initial creation.

Cases that must be treated as new creation include:

- First installation of an Application before resources exist.
- A resource was deleted and needs restoration.
- Changing name or namespace alters resource identity.
- A deployment workflow deletes and recreates the object.

Respect does not store a durable backup of live fields to restore after object loss. Designs must specify bootstrap values and which component takes over the field after creation.

## 7. Distinguishing from Field Ownership and Controllers

Kubernetes Server-Side Apply has field managers, ownership, and conflicts. `RespectIgnoreDifferences` does not replace that entire mechanism and does not transfer Kubernetes field ownership as a complete plan. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Nor does it lock other controllers between the time live state is read and when the API server processes the request. If a field changes continuously, observe actual convergence rather than treating pre-patching as a field-locking transaction.

For HPA, determine the scaling design first. Kubernetes recommends omitting `.spec.replicas` from Deployment manifests when HPA manages that field. Transitioning a running Deployment to a new management model requires considering the apply method and existing ownership. [Deployment replicas](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#replicas).

A field management agreement should document:

1. Who owns the dynamic field.
2. Which value takes effect on resource initialization.
3. Which fields Argo CD continues to manage.
4. Who monitors valid bounds for the delegated field.
5. How to reclaim management ownership if needed.

Do not combine ignore and respect merely to make a dashboard green without resolving two controllers with conflicting intents.

## 8. Related Options That Do Not Replace Respect

### ApplyOutOfSyncOnly Selects Resources, Not Fields

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ApplyOutOfSyncOnly=true
```

This option applies only resources currently `OutOfSync`. If an image makes the Deployment `OutOfSync`, the whole resource is selected; the option does not restrict the request to just the image field. [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only).

Do not treat a `Synced` resource being skipped on a first attempt as proof its fields will stay preserved in all future syncs.

### Auto-Sync and Self-Heal Do Not Define Ignore Scope

Auto-sync governs automatically requesting deployment when conditions are met. Self-heal enables auto-syncing to remediate live drift per policy. They do not replace comparison rules or the respect option.

Specifically, an ignored difference may not mark the Application `OutOfSync` to trigger auto-sync. However, a new image or other source change can still trigger syncing the resource containing the ignored field. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### Prune and Delete Govern Resource Lifecycle

Ignoring a field does not shield the entire resource from pruning or deletion. If Git removes a Secret or PVC from desired state, review resource lifecycle policies; a field-level rule is not an object-retention mechanism.

`IgnoreExtraneous` is likewise a compare option for extraneous resources, not a way to express ownership of a field within a Deployment. [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

### Apply, Replace, and Recreate Must Be Evaluated Separately

This lesson illustrates standard sync flows. If `Replace`, `Force`, Server-Side Apply, or custom operation flags are used, include them in your verification matrix. Do not turn on an alternate write mode to bypass conflicts and assume live-preservation guarantees still hold.

Especially if the object ceases to exist, the initial-creation limitation still applies.

## 9. Writing Narrow, Readable Exceptions

### JSON Pointer for a Specific Key

If label `platform.example.com/owner` is legitimately managed by another component:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /metadata/labels/platform.example.com~1owner
```

In JSON Pointer, `/` inside a key name is escaped as `~1`. Do not write the path so `platform.example.com` and `owner` are parsed as two nested object levels. [JSON Pointer and diff configuration](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### Select List Items by Content When Needed

Container indices can shift when templates add sidecars. JQ path expressions can select elements by name instead of assuming the first container is always `api`.

However, ignoring an entire container element can also mask its image, command, and resources. Select only what the management agreement authorizes, then verify sync behavior.

### Managers May Own Broad Scopes

`managedFieldsManagers` ignores fields belonging to a manager. One manager often owns more fields than the one under investigation. Inspect live `managedFields` before using it and avoid broad application-wide wildcards when only one field on one object needs ignoring.

This lesson uses `spec.ignoreDifferences` for explicit scope. If the installation also has platform-level rules or version-specific mechanisms, inventory them when evaluating results; do not draw conclusions from an Application manifest excerpt alone.

## 10. Lab: Verifying Behavior with a ConfigMap

The lab uses public data to simulate an externally owned field. It lets you observe compare and sync directly without spinning up an autoscaler.

Practice in a repository and namespace you control. The URLs below are examples; replace them with real sources.

### 10.1. Desired Resource in Git

Place the manifest in `labs/ignore-differences`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: delegated-settings
  namespace: gitops-ignore-lab
data:
  managed: git-v1
  delegated: bootstrap-value
```

Convention:

- `data.managed` is controlled by Git.
- `data.delegated` is modified outside Git to simulate another owner.

This is a mechanism-testing model, not a recommendation to manually edit production ConfigMaps.

### 10.2. Application with Ignore Only

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: ignore-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/ignore-differences
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-ignore-lab
  ignoreDifferences:
    - group: ""
      kind: ConfigMap
      name: delegated-settings
      namespace: gitops-ignore-lab
      jsonPointers:
        - /data/delegated
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

`group: ""` indicates the core API group for ConfigMap. Confirm Argo CD/CRD supports the configuration and check project, repository, and namespace permissions. Keep automated sync off in the lab so you can read diffs before deciding to sync.

After creating the Application from the manifest:

```bash
argocd app get ignore-lab --refresh
argocd app sync ignore-lab
kubectl get configmap delegated-settings -n gitops-ignore-lab -o yaml
```

The new ConfigMap should hold both values from Git. This creation step also demonstrates that ignore does not prevent bootstrap declarations from being applied.

### 10.3. Round A: Test Compare Only

Intentionally change the live `delegated` field:

```bash
kubectl patch configmap delegated-settings -n gitops-ignore-lab --type merge -p '{"data":{"delegated":"external-v1"}}'
argocd app get ignore-lab --refresh
argocd app diff ignore-lab
```

If the rule matches and there are no other diffs, the `delegated` field alone does not trigger `OutOfSync` under this lab setup. Note that this is only evidence of comparison.

### 10.4. Round B: Sync Triggered by Another Field

Change `data.managed` in Git from `git-v1` to `git-v2`, keeping `delegated: bootstrap-value`. After Argo CD picks up the new revision:

```bash
argocd app get ignore-lab --refresh
argocd app diff ignore-lab
argocd app sync ignore-lab
kubectl get configmap delegated-settings -n gitops-ignore-lab -o yaml
```

`managed` should update per Git. Without respect enabled, do not treat the ignore rule as a guarantee keeping `external-v1`; desired may still reset `delegated` to the Git value under standard apply behavior.

Record before/after values and the sync method. If the outcome differs from expectations, inspect options, global config, and other actors rather than dismissing the evidence.

### 10.5. Round C: Add Respect and Retest

Add the option to the managed Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
      - RespectIgnoreDifferences=true
```

Keep the ignore rule and confirm the live Application picked up the option. Reset the live value:

```bash
kubectl patch configmap delegated-settings -n gitops-ignore-lab --type merge -p '{"data":{"delegated":"external-v2"}}'
```

Change `data.managed` in Git to `git-v3`, then refresh, inspect diff, and sync:

```bash
argocd app get ignore-lab --refresh
argocd app diff ignore-lab
argocd app sync ignore-lab
kubectl get configmap delegated-settings -n gitops-ignore-lab -o yaml
```

With an existing resource and no competing actors, the verified outcome should be:

```yaml
data:
  managed: git-v3
  delegated: external-v2
```

This round proves the Git-owned part updates while the ignored live part is honored during the sync phase.

## 11. Verification Matrix Covering Required Conditions

| Test Case | Configuration | Signal to Observe |
|---|---|---|
| Only `delegated` differs | Ignore | No diff from `delegated` alone |
| `managed` changes | Ignore only | Do not infer `delegated` is preserved |
| `managed` changes, resource exists | Ignore + respect | `managed` updates and live `delegated` is honored |
| Resource does not exist yet | Ignore + respect | Resource created from desired, including bootstrap value |
| Rule has wrong namespace | Respect enabled | Rule misses; ignore goal not met |
| Git edits `delegated` itself | Ignore + respect | Do not expect that commit to overwrite existing object's delegated field |

You do not need to stage every case by deleting the lab object. You can create a fresh lab resource to verify bootstrap behavior. What matters is clear evidence of whether the resource existed prior to the operation.

## 12. Reading Effective Configuration and Explaining Results

Helpful read commands:

```bash
kubectl get application ignore-lab -n argocd -o yaml
argocd app get ignore-lab --refresh
argocd app manifests ignore-lab
kubectl get configmap delegated-settings -n gitops-ignore-lab -o yaml --show-managed-fields
```

Check in order:

1. Does the active Application have the expected rule and sync option?
2. Does the rule match group/kind/name/namespace and pointer?
3. Did the resource exist before the sync?
4. Did another change cause the resource to be synced in this test?
5. Did a controller or another user overwrite the field after sync?
6. Are there any apply/replace/recreate flags or other operation overrides?

The base manifest from `app manifests` may still show `bootstrap-value` in the `delegated` field. That does not prove respect failed: the rendered source is not edited simply because a sync target is pre-patched. Cross-reference effective configuration, the operation, and live state afterward.

`managedFields` helps inspect which workflows manage fields, but it is not a complete log of every write. If a field keeps changing, use appropriate logs/audits to distinguish Argo CD from other components.

For Applications managed by an ApplicationSet or parent app, edit the template/manifest that owns the long-term configuration. Modifying a child object directly may be reverted and cause your verification to use a different policy than expected.

## 13. Reclaiming Ownership via Git

When you want Git to resume managing a previously ignored field:

1. Confirm who currently owns the field and adjust that control loop under the new design.
2. Declare the desired Git value and evaluate operational impact.
3. Narrow or remove the corresponding ignore rule in the handover plan.
4. Inspect the resulting diff, check apply ownership, and review sync options.
5. Perform controlled sync, observe convergence, and record the new owner.

Removing only respect while keeping the compare rule can create hard-to-observe behavior: the field remains hidden in diffs yet can be affected whenever the resource syncs for another reason.

If you remove the ignore rule, the respect option also ceases to maintain an exception for that field. Review both settings alongside management intent rather than toggling flags without operational meaning.

## 14. Misconceptions to Avoid

| Misconception | Proper Verification |
|---|---|
| "Synced means ignored fields are protected during sync" | Test syncing when another field changes |
| "Enabling respect alone is enough without an ignore rule" | Verify a matching rule targets the exact resource and field |
| "Respect preserves the old value after the resource is deleted" | Review the missing-live-state limitation on creation |
| "ApplyOutOfSyncOnly only sends differing fields" | It selects resources, not fields |
| "An ignore rule transfers SSA ownership" | Check field managers and ownership transfer separately |
| "Ignoring replicas finishes autoscaling integration" | Check manifests, HPA, bootstrap, and apply behavior |
| "Ignoring the entire spec makes operations easier" | It also hides critical configuration changes |
| "Desired manifest still shows Git value so respect failed" | Check sync target and live state after the operation |

A sustainable long-term exception documents resource, field, owner, reason for ignoring, bootstrap value, and verification method. Compare answers which differences should be reported; `RespectIgnoreDifferences` ensures sync honors delegated parts when the resource exists. Only by verifying both stages do you know the setup reduces noise while upholding the application's state-management contract.
