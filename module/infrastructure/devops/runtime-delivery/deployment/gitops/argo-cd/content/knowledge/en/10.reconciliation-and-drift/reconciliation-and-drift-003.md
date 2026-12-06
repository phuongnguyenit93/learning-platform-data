# Reading Diffs Between Desired Manifests and Running Objects

## Lesson Objectives

After this lesson, you will be able to identify target and live in a diff, read changes by resource and field, and distinguish pending source changes from cluster drift. You will also know when to check controllers, defaults, ignore rules, or render errors before deciding on remediation.

This lesson belongs to the **Reconciliation and Drift** chapter of the `DEVOPS_ARGO_CD` module. A diff is evidence of a difference at the time of observation; it does not by itself explain who made the change or which direction the system should be reconciled.

## 1. Diff Places Desired and Live Side by Side

**Desired/target** is the manifest Argo CD generates from the source and Application configuration under review. **Live** is the object currently present in the target cluster according to the system's observation data.

```mermaid
flowchart TD
    G[Source, revision, and render inputs] --> D[Desired manifest]
    K[Kubernetes API and live resources] --> L[Observed state]
    D --> C[Compare via Argo CD engine]
    L --> C
    C --> F[Diff and sync status]
```

For example, Git requires a ConfigMap with `featureMode` set to `passive`, while live is `active`. The diff shows the two values do not match. To conclude whether this was a direct cluster edit or a recent desired change, you also need source revisions, history, and operational audit trails.

You must also read the right object. An Application may manage a Deployment, while Pods created by its controller have additional metadata/spec fields. Do not substitute an arbitrary Pod for the target Deployment and call every difference source drift.

## 2. Start from Application Context and Revision

Observation commands:

```bash
argocd app get catalog-diff-lab --refresh
argocd app get catalog-diff-lab --show-operation
argocd app history catalog-diff-lab
argocd app diff catalog-diff-lab
```

Record the Application, cluster/namespace, source, actual revision being compared, and most recent operation. For multiple sources, record the combination of revisions from each source rather than a single SHA.

A branch head reaching a new commit does not mean that commit has been deployed. Manual sync can intentionally leave a new desired state different from live. Conversely, an unchanged source with a changed live state points toward a drift investigation.

The `app diff` command compares target against live and can invoke an external diff tool per CLI configuration. The Command Reference also distinguishes exit codes indicating a diff from general errors. [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Do not let pipelines treat every non-zero exit code as a render error, or treat every diff as an automatic requirement to sync immediately.

## 3. Read Diff Direction Before Reading Plus/Minus Signs

In the following example, the lesson **uses the convention of live on the old side and desired on the new side**:

```diff
--- live
+++ desired
 data:
-  featureMode: active
+  featureMode: passive
```

The reading is: to bring live to desired in this example, the `featureMode` field changes from `active` to `passive`.

Do not say "Git just added passive" merely because you see a plus sign. This is a comparison between two states, not necessarily a Git commit diff. Desired may have existed all along while live was recently edited.

In real UI/CLI screens, confirm the Live/Desired labels, headers, and conventions of the tool you are using. Do not assume red is always the running state or that the left column is always Git across every view.

If you swap the tool via external diff configuration, formatting can differ. The invariant to understand is which value each side holds for which field, not colors or line numbers.

## 4. Read by Resource Identity Before Reading Individual Fields

For each resource, identify:

```text
Target cluster
Group / kind
Namespace (if namespaced)
Name
```

Then classify:

| Situation | Meaning to Check |
| --- | --- |
| In desired, not in live | Resource needs to be created or has not been observed at the right target |
| In live, no longer in desired | Resource is outside the current desired set within tracking scope |
| Same identity, differing fields | Values and field owner must be read |
| Renamed or namespace changed | May represent separate new and old objects |

Renaming a ConfigMap from `catalog-config` to `catalog-settings` is not an in-place rename on a Kubernetes object. Check consumers/references and the policy handling the old object.

An extraneous resource in an Application also does not mean every other object in the namespace belongs to the Application and may be deleted. Tracking, ownership source, and permission scope must be determined separately.

## 5. Prioritize Fields with Behavioral and Lifecycle Impact

| Category | Examples to Inspect |
| --- | --- |
| Workload | Image, replicas, args, env, resources, and probes |
| Binding | Selectors, Pod labels, Secret/ConfigMap names, service accounts |
| Networking | Service ports/types, Ingress host/path/TLS, NetworkPolicy |
| Permissions | Role/ClusterRole, bindings, and security context |
| Data | PVCs, storageClass, mounts, and application config fields |
| Lifecycle | Added/removed resources, hooks, finalizers, and identity changes |

A single-line diff can be critical: a different image digest, a RoleBinding granting extra permissions, or a reference switching to a different Secret.

Conversely, many lines of metadata may just be runtime data if you compare raw YAML. Line count is not a measure of risk; explain what impact the differing field has.

If you see a resource removed from desired, review prune and retention policies before syncing. A diff does not prove deletion is intended or will not affect data.

## 6. Distinguish Unsynced New Desired State from Live Drift

### Reviewed Source Change

```text
Previous successful sync: featureMode passive
New Git desired:          featureMode active
Live remains:             passive
```

This may be an intended change awaiting deployment. Do not blame a manual live edit without evidence.

### Unchanged Source, Changed Live State

```text
Git still requires: passive
Live was modified:  active
```

This is a form of drift requiring investigation if the change does not belong to an intentionally designed controller mechanism.

To distinguish them, cross-reference revisions, operations/history, PRs, and relevant audit/events. A diff alone does not record the full history leading to the two current values.

When a direct edit was an approved incident mitigation, you must still decide on the durable desired state in the authoritative source. Do not assume every live value should be copied into Git, nor that every case should immediately overwrite live.

## 7. Defaults and Controllers Can Make Live Differ from Raw Source

The Kubernetes API and controllers can add, default, or adjust fields. Admission webhooks or operators can also participate. A YAML file from Git and `kubectl get -o yaml` output therefore rarely match byte for byte.

Fields such as `uid`, `resourceVersion`, `managedFields`, and `status` have runtime/field-management meaning. Do not copy all of them into source just to eliminate raw diffs.

Argo CD documentation lists diff causes such as invalid fields stripped by the API, template data changing between renders, and controllers reordering lists. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

However, do not dismiss every controller-caused difference as ignorable noise. Verify which controller has authority over the field, whether the behavior matches design, and whether the source configuration is competing with it.

For example, replicas managed by HPA need an appropriate ownership policy; hiding `replicas` from the diff without evaluating sync behavior may simply mask an unresolved conflict.

## 8. Argo CD Diff Is Not Just Comparing Two YAML Strings

Argo CD has strategies and processing steps for computing differences. Depending on configuration and version, comparison can use previously applied state or predict state via server-side dry-run. [Diff Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/diff-strategies/).

Therefore:

- Differences between two raw files do not mean Argo CD will necessarily report `OutOfSync` for those lines.
- An Argo CD diff does not display every runtime metadata field like raw live YAML does.
- You need to know the active comparison strategy and configuration before concluding the tool missed a field.

Server-side diff is a prediction/comparison mechanism, distinct from an actual sync operation. Whether defaults, validation, or mutations participate depends on active mechanisms and options; do not assume every webhook is always fully reflected in every comparison.

This lesson does not ask you to change the diff strategy. The first goal is to read the comparison the system is already performing accurately.

## 9. Ignore Rules Limit What You Can Conclude

An Application or system configuration may ignore certain fields when computing diffs. Illustrative example:

```yaml
ignoreDifferences:
  - group: apps
    kind: Deployment
    name: catalog
    namespace: catalog-lab
    jsonPointers:
      - /spec/replicas
```

When an appropriate rule is active, `Synced` status does not by itself prove live replicas equal the source value. Check which fields policy ignores and why.

By default, `ignoreDifferences` governs comparison; respecting ignored fields during sync is a separate matter involving `RespectIgnoreDifferences` and its supported conditions. [Respect Ignore Differences](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Do not add broad ignores simply because a diff feels noisy. Before adding a rule, identify the field, manager/controller, resource scope, and required sync behavior.

Similarly, `IgnoreExtraneous` relates to the status impact of extraneous resources, not a policy protecting resources from pruning. Do not infer lifecycle protection simply because the UI stopped reporting a difference.

## 10. Secrets and Masked Data Need Appropriate Verification Channels

The `app diff` Command Reference notes that Kubernetes Secrets are skipped in diff output. Other views/tools may also redact sensitive values via their own mechanisms.

Therefore, "no Secret changes shown" is insufficient to conclude Secrets are equal, credentials are still valid, or workloads received the new value. Verify through authorized channels with minimal exposure for the investigation.

Do not print or decode real Secrets into broad logs just to illustrate a diff. When saving manifests locally or using tools that may output plaintext data, apply appropriate access protections.

The lab below uses only a ConfigMap containing non-sensitive strings so you can inspect both sides without handling credentials.

## 11. Preparing the ConfigMap Lab with Manual Sync

In the practice repository, file `apps/catalog-diff/lab/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-diff-demo
  namespace: catalog-lab
data:
  featureMode: passive
  logLevel: info
```

Example Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-diff-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog-diff/lab
    directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Replace the URL with a real source, prepare the project/permissions/namespace, and confirm no other Application manages this ConfigMap. Automated sync is not enabled in this example; check the actual policy if the Application is generated/managed by another controller.

Register the configuration in Argo CD per your lab process, review the manifests/diff, and perform the initial sync when permitted. Inspect the operation and the ConfigMap in the target cluster. Record the source revision and the `passive` value as the baseline.

## 12. Creating Intentional Drift and Reading the Evidence

This step is only for the prepared lab ConfigMap and a verified real context. Replace `lab-cluster` with your target kubeconfig context; do not run on production resources:

```bash
kubectl --context lab-cluster -n catalog-lab patch configmap catalog-diff-demo --type merge -p '{"data":{"featureMode":"active"}}'
```

This command modifies live in the test without changing the Git file. If an unexpected auto-remediation policy is enabled, the change may be quickly reconciled back; inspect the policy rather than concluding diff does not work.

Observe:

```bash
argocd app get catalog-diff-lab --refresh
argocd app manifests catalog-diff-lab --source git
argocd app manifests catalog-diff-lab --source live
argocd app diff catalog-diff-lab
```

The `manifests` CLI supports selecting targets from source and live. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

The facts to explain are that target remains `passive`, live is `active`, `logLevel` is unchanged, and the baseline Git revision has no related change. The lab has no workload reading the ConfigMap, so do not infer application behavior from the ConfigMap changing.

## 13. Restoring the Lab and Comparing with a New Desired State

After recording the diff, bring the lab resource back to desired through the permitted sync process:

```bash
argocd app sync catalog-diff-lab
```

Read the operation, refresh, and confirm live `featureMode` returns to `passive`. Submitting a sync request once is not enough; verify the actual outcome and confirm there are no apply/permission errors.

Next, you can review a **Git** change making desired `active` while manual sync has not yet run. Then live remains `passive` and target is `active`. The diff has a different origin from the patched-live scenario despite involving the same field and the same two values.

Across both rounds, record clearly:

```text
Did revision/desired change?
Which known operation changed live?
What did the sync operation execute?
Which fields currently still differ?
```

Refresh updates observation; sync can modify the cluster. Do not use the two actions as interchangeable names. Automated sync and `selfHeal` are policies that govern actions based on conditions, not automatic consequences just because a diff exists. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 14. Synced, OutOfSync, and Health Answer Different Questions

| Status / Result | What Can Be Inferred |
| --- | --- |
| OutOfSync | A difference calculated by the system as diverging from target exists |
| Synced | Compared fields/resources match under current rules |
| Healthy/Degraded | Resource health evaluation via supported mechanisms |
| Operation Succeeded/Failed | Outcome of a specific executed operation |
| Functional check passed | Separate evidence of application behavior that must be verified |

An `OutOfSync` application can still serve the previous version reliably while awaiting release. A `Synced` application can have failing Pods or invalid business configuration. Health also does not replace full functional checks. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Do not report "service recovered" simply because the diff disappeared. State accurately what evidence was verified and what still requires observation.

## 15. Diff-Reading Workflow to Decide Next Steps

A practical sequence:

1. Confirm Application, destination, and revision/revision set being compared.
2. Read labels on both sides to determine diff direction.
3. Identify the resource and classify as added, removed, identity-changed, or field-changed.
4. Read functional fields and impactful references.
5. Check new sources, operation history, and live field owners.
6. Cross-check defaults, strategy, ignore rules, and masked data.
7. Choose to fix source, sync, adjust field ownership, or investigate controllers based on root cause.
8. Verify the resulting resource and workload appropriately after authorized action.

Decisions to avoid include deleting live resources just to clear a diff, force-replacing without understanding immutable fields, copying all live metadata into Git, or ignoring an entire `spec` with a broad rule.

A concise note might be: "Deployment catalog in lab namespace differs in image between live and target commit B; this is a reviewed release awaiting sync with no evidence of manual drift; proceed according to release policy and verify rollout." This is far more useful than just writing "Application is red."

## 16. Self-Check

An Application is currently `OutOfSync`. The diff shows differing `replicas` and `image`; HPA manages `replicas`, the source image was just merged, and a system ignore rule was added previously. Pods are still serving the old version.

Explain:

1. How should you confirm the diff direction and revision?
2. Why cannot all differences be called unauthorized live edits?
3. What owner and policy must be checked for the `replicas` field?
4. How does the ignore rule affect `Synced` conclusions and sync behavior?
5. After the diff clears, what evidence is needed to state that the workload received the new version and is working properly?

You have completed this lesson when you can read **which resource differs, which field differs, what each side means, and what cause is backed by evidence**, then choose an appropriate action instead of automatically syncing every visible difference.
