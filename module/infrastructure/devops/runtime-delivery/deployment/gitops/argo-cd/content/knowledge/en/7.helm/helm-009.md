# Comparing Rendered Manifests Before Upgrading a Chart Version

## Lesson Objectives

After this lesson, you will be able to render two chart versions with fixed inputs, distinguish old-vs-new configuration comparisons from desired-vs-live comparisons, and read diffs by resource impact. You will also know what a diff alone cannot prove prior to an upgrade.

This lesson belongs to the **Helm** chapter of the `DEVOPS_ARGO_CD` module. The focus is on preparing evidence for a chart upgrade decision; do not treat successful template execution or a small version bump as the sole criterion for deploying.

## 1. Upgrading a Chart Can Change the Entire Manifest Set

A new chart can modify:

- Images, arguments, environment variables, or default values.
- Resource names and namespaces.
- Labels, selectors, and cross-resource references.
- RBAC permissions, service accounts, and security contexts.
- PVCs, CRDs, hooks, or dependencies.
- Conditions causing resources to appear or disappear.

For example, Git may have only a one-line diff from `targetRevision: 1.4.2` to `1.4.3`, yet manifests may add a ClusterRole or rename a Service. Reviewing the source tells you **what was chosen**; reviewing manifests tells you **what configuration that choice generates**.

In Argo CD, Helm generates manifests for the system to compare and sync. Therefore, render output is a critical checkpoint between picking a version and changing the cluster. [Helm in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

## 2. There Are Three State Comparisons to Distinguish

```mermaid
flowchart LR
    O[Desired manifest from old version] --> S[Old-vs-new source comparison]
    N[Desired manifest from new version] --> S
    N --> D[Candidate-vs-live comparison]
    L[Current live resources] --> D
```

| Comparison | Question Answered |
| --- | --- |
| Old render vs new render | What does upgrading chart/values change in desired state? |
| Current desired vs live | Does the cluster have drift or unsynced changes? |
| Candidate render vs live | If the candidate is selected, what currently needs changing on the cluster? |

All three results can differ. Live state may contain API-added defaults, controller mutations, manual drift, or an older deployment not yet matching the spec's current target revision.

Do not attribute the entire live diff to the new chart. Nor should you take two identical render files as proof that live state matches or that the workload is healthy.

## 3. Record the Input Set Before Rendering

A useful comparison must specify:

| Input | What to Hold Constant or Record |
| --- | --- |
| Chart source | Exact repository/registry/Git path |
| Version/revision | Verified old baseline and candidate |
| Values | Files, file order, and their revisions |
| Overrides | `valuesObject`, `values`, `parameters`, and related inputs |
| Release name | Keep consistent unless intentionally renaming |
| Namespace | Render namespace and actual target namespace |
| Dependencies | Selected lock and dependency contents |
| Tools/context | Helm, plugins, and relevant Kubernetes/API capabilities |

First you can hold values constant to isolate the chart's own impact. If the new chart requires new values, perform a candidate render with adjusted values and provide a separate explanation for those changes.

```text
R(old chart, old values)
R(new chart, old values)  → observe chart impact when feasible
R(new chart, new values)  → actual candidate state intended for deployment
```

If old values are no longer valid, render/schema errors are also upgrade findings to resolve. Do not disable validation just to force a YAML file out for process compliance.

## 4. Confirm Which Baseline Is Actually the Old Version

Before comparing, inspect the Application, source, operations, and relevant history:

```bash
argocd app get catalog-lab --refresh
argocd app history catalog-lab
argocd app manifests catalog-lab
```

Names in the example must match a real Application. If the source tracks a branch or floating constraint, record the resolved version/commit. If the last successful sync differs from the current spec target, choose a clear baseline.

Example:

```text
Spec currently requests chart 1.4.3
Last successful deployment was 1.4.2
Candidate to review is 1.4.4
```

Here, "old version" could mean current desired `1.4.3` or deployed `1.4.2`. State explicitly what you are comparing rather than vaguely calling it "current".

History does not replace reading inputs beyond chart version. Values and Application configuration must also be checked for accurate reproduction.

## 5. Render Two Versions from a Helm Repository with Identical Inputs

Assume repository `platform` is registered in the check environment, has chart `catalog` with two real versions, and `environments/lab.yaml` has been reviewed. Create the `review` directory before writing outputs.

```bash
helm template catalog-lab platform/catalog --version 1.4.2 --namespace catalog-lab --values environments/lab.yaml --include-crds > review/catalog-1.4.2.yaml
helm template catalog-lab platform/catalog --version 1.4.3 --namespace catalog-lab --values environments/lab.yaml --include-crds > review/catalog-1.4.3.yaml
```

Repository, chart, and version names here are placeholders to replace with real sources. For private sources, configure read access through approved mechanisms; do not embed real credentials in illustrative commands.

`helm template` renders locally; `--include-crds` includes CRDs in output when appropriate. There is no apply step in these commands. Align options, tools, and API capabilities with the Argo CD environment so results stay meaningful. [helm template](https://helm.sh/docs/helm/helm_template/).

If the chart lives in Git, prepare the two selected source contents in separate directories, build dependencies per matching locks, and render with identical release/namespace/values. Do not render the same checkout twice under different filenames and call it comparing two versions.

Manifest files can contain Secret data. Store and share them using appropriate access controls; do not commit outputs containing secrets to public repositories or broad logs.

## 6. Diff the Two Rendered Files and Read by Resource

You can use Git to compare files on disk:

```bash
git diff --no-index -- review/catalog-1.4.2.yaml review/catalog-1.4.3.yaml
```

`--no-index` compares two paths even outside Git history. An exit code indicating differences does not mean rendering failed; distinguish content differences from tool errors. [git diff](https://git-scm.com/docs/git-diff).

A line diff is just the starting point. YAML document ordering, key order, comments, or formatting can add noise. Group resources by kind/group, namespace, and name, then inspect which resources:

1. Are added.
2. Are dropped from desired state.
3. Keep their identity but change fields.
4. May be recreated due to identity or immutable field changes.

Do not strip all labels/annotations just to shorten the diff. They can participate in selectors, tracking, rollout-triggering checksums, or integration configs. Reduce noise only when you understand the fields and preserve meaningful information.

## 7. View the Candidate Version via Argo CD's Render Mechanism

For a single-source Application, the CLI supports viewing manifests at a specific revision:

```bash
argocd app manifests catalog-lab --revision 1.4.2
argocd app manifests catalog-lab --revision 1.4.3
```

These two commands can supply two outputs to compare old vs new desired state in the Application's context. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Versions here are for the Helm repository source example. With a Git source, the revision must be a matching Git reference/commit. The command still uses the Application's existing config, so it does not automatically simulate values changes planned in a future PR.

To compare the candidate against live:

```bash
argocd app diff catalog-lab --revision 1.4.3
```

`diff` compares the selected target against live state; it is not a direct `1.4.2` vs `1.4.3` comparison and is not a sync command. Per command reference, Kubernetes Secrets are skipped in this diff; exit codes indicating differences must also be distinguished from general errors. [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

With multiple sources, use the CLI/version syntax to target the right source's revision. Do not pass a single revision to represent both chart and values repository. If values also change, prepare a preview/local render or candidate source containing that exact combination.

## 8. Review Identity Changes and Dropped Resources First

Example desired diff:

```diff
 kind: Service
 metadata:
-  name: catalog
+  name: catalog-api
```

This can be a brand-new Service with the old Service removed from desired state, not merely a display text edit. Check Ingresses, clients, DNS, endpoint references, and prune policy.

Questions to answer:

- Did name, namespace, or resource kind change?
- Are there fixed-name cluster-scoped resources that could conflict?
- Will old resources remain, be pruned, or be protected by configuration?
- Does another Application or controller manage the same object?
- Which references must switch simultaneously?

Prune governs how resources no longer in desired state are handled according to policy. A new render file does not prove old resources will be safely preserved or deleted as intended. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

In particular, if a namespace or shared resource changes lifecycle, blast radius can extend beyond a single workload.

## 9. Review Spec Changes by Operational Impact

| Change Group | What to Inspect |
| --- | --- |
| Workload | Image, command/args, env, probes, resources, and replicas |
| Selectors/labels | Do selectors match Pod templates? Did any immutable field change? |
| Networking | Service port/type, Ingress host/path/TLS, and NetworkPolicy |
| Permissions | ServiceAccount, Role/ClusterRole, bindings, and security context |
| Data | PVC, storageClass, access mode, mounts, and Secret references |
| CRDs/custom resources | Schema, API version, ordering, and controller compatibility |
| Hooks/Jobs | Operations with side effects, execution conditions, and idempotency |
| Dependencies | New subcharts, actual versions, and enable/disable conditions |

For example, a CPU request change can affect scheduling; a readiness probe change can drop Pods from service backends; a new RoleBinding can widen permissions. Explain the operational meaning instead of merely counting added/removed lines.

Some fields have Kubernetes update constraints. On Deployments, `spec.selector` cannot be changed arbitrarily after creation. [Deployment selector updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#label-selector-updates).

Do not treat Force/Replace as a standard step to bypass upgrade errors. If resource replacement is required, evaluate lifecycle, downtime, and data first.

## 10. Old Values Can Mask or Expose Default Changes

Suppose the old chart has a default:

```yaml
mode: passive
```

The new chart changes it to:

```yaml
mode: active
```

If the environment file does not set `mode`, manifests can change with the new default even though your team's values had no diff. If the environment file already overrode `mode`, the output may stay unchanged.

Conversely, a renamed values key may no longer be read by templates. If schema validation does not catch it, the old key can sit in the file with no effect. Therefore, check the schema, migration notes, and final manifests.

When adopting new values, present two parts: what the chart changed and what the team intentionally adjusted in configuration. Do not lump both change sources together as unavoidable side effects of the version bump.

## 11. Practice with Two ConfigMap-Only Charts

Create two chart contents in separate directories and one shared values file:

```text
lab/
├── old/catalog/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/configmap.yaml
├── new/catalog/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/configmap.yaml
├── values/lab.yaml
└── review/
```

Old `Chart.yaml`:

```yaml
apiVersion: v2
name: catalog
version: 0.1.0
type: application
```

The new version has the same name/type with version `0.2.0`. These are two self-created charts in the lab, not versions of a public package.

Old default values:

```yaml
message: Default from old chart
mode: passive
```

New default values:

```yaml
message: Default from new chart
mode: active
```

Shared file `lab/values/lab.yaml`:

```yaml
message: Configuration selected for lab
```

Old template:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-config
  namespace: {{ .Release.Namespace }}
data:
  message: {{ .Values.message | quote }}
  mode: {{ .Values.mode | quote }}
```

The new template matches the old one and adds one key under `data`:

```yaml
  schemaVersion: "2"
```

Indent the key cleanly alongside `message` and `mode`. The chart only generates a ConfigMap and no application consumes it; the exercise focuses on reading desired changes.

## 12. Render the Lab and Explain Each Difference

From the directory containing `lab`, run:

```bash
helm template catalog-lab ./lab/old/catalog --namespace catalog-lab --values ./lab/values/lab.yaml > ./lab/review/old.yaml
helm template catalog-lab ./lab/new/catalog --namespace catalog-lab --values ./lab/values/lab.yaml > ./lab/review/new.yaml
git diff --no-index -- ./lab/review/old.yaml ./lab/review/new.yaml
```

Expected data diff:

```diff
 data:
   message: "Configuration selected for lab"
-  mode: "passive"
+  mode: "active"
+  schemaVersion: "2"
```

Explain why:

- `message` did not change because the environment file overrides defaults in both charts.
- `mode` changed because the environment file omitted that key and the new chart default differs.
- `schemaVersion` appeared because the new template explicitly emits an extra field.
- ConfigMap identity remained unchanged because template name and namespace did not change.

Next, create a candidate values file adding `mode: passive`, render the new chart with it, and compare again. You intentionally changed inputs to preserve expected behavior; valid YAML alone still does not prove a real application supports the new schema.

Predict further: if the new template renames the resource to `{{ .Release.Name }}-v2-config`, how will the resource list change? Render only to observe; there is no need to apply or delete resources to finish the exercise.

## 13. Diffs Do Not Replace Compatibility Verification

Limits to understand:

| Evidence | Not Proven Automatically |
| --- | --- |
| Render succeeds | Kubernetes accepts all resources and permissions are adequate |
| Small diff | Small operational impact |
| Two identical renders | Live matches or the application serves properly |
| `app diff` shows no changes | Secrets and external data are all verified |
| Workload Healthy | Migrations, functionality, and user paths all work |

Local Helm rendering does not run full server-side validation; templates relying on API capabilities also need matching context. For charts with migrations/hooks, check behavior of your running Argo CD version and actual chart rather than assuming complete parity with the Helm CLI.

Depending on the change, supplement with schema/API checks, staging tests, migration checks, or appropriate functional testing. Depth of verification should match the impacts uncovered in review.

## 14. Turn Review Findings into a Traceable Upgrade Decision

A helpful change description should record:

```text
Chart: exact source, old version → new version
Values: revision and intentional changes
Dependencies: changed packages/versions
Manifests: added/removed resources and impactful fields
Verification: render results, diffs, appropriate compatibility/functional checks
Execution: sync policy, scope, and observation criteria
Recovery: selectable fallback chart/values combination and data limits
```

Apply the change in the authoritative source owning the Application or ApplicationSet data. With automated sync, accepting desired state changes can trigger deployment per policy; complete required previews/reviews beforehand.

Do not change a production target to the new version just to inspect a diff while hoping it won't sync yet. Use candidate inspection mechanisms or properly scoped test environments.

After authorized deployment completes, check operations, resource states, and functional checks. If irreversible data changes occurred, rolling back to the old chart does not guarantee data recovery.

## 15. Common Comparison Mistakes

| Mistake | Better Approach |
| --- | --- |
| Reviewing only the chart version line | Inspect manifests for both input combinations |
| Rendering old/new with different values without noting | Separate chart effects from intentional values edits |
| Changing `releaseName` in one command | Keep names/namespaces consistent or analyze identity changes separately |
| Lumping live drift into chart changes | Separate the three comparisons |
| Stripping labels/annotations wholesale | Understand each field group before reducing noise |
| Seeing no Secret in `app diff` and assuming unchanged | Use an appropriately authorized channel to verify Secrets |
| Seeing no diff and skipping migration review | Read release notes, hook behavior, and data impact |
| Using hard refresh to fix wrong values | Fix the faulty source/inputs, then re-render |

## 16. Self-Check

An Application currently has chart A deployed. Git requests chart B which has not synced yet, while the team wants to upgrade to C and modify values at the same time. Live state also has a manual edit on the Deployment.

Propose:

1. Which baselines should you choose to compare, and why?
2. How do you separate chart changes from values changes and drift?
3. Which inputs must stay fixed so renders are comparable?
4. What must you inspect when a Service changes name or a PVC disappears from desired state?
5. Why is an empty `app diff` insufficient to conclude all Secrets or migrations are safe?

You have completed the lesson when you can state **what different manifests the candidate generates, which differences have operational impact, and what evidence is still needed before applying it to the cluster**. Chart upgrade reviews then rest on concrete state rather than version string length.
