# Comparing Local `kustomize build` Output with Argo CD Rendered Manifests

## Lesson Objectives

After this lesson, you will be able to collect local build outputs and Application desired manifests, compare them resource by resource, and explain discrepancies via revision, path, overrides, and tooling environment. You will also distinguish rendering differences from cluster drift.

This lesson belongs to the **Kustomize** chapter of the `DEVOPS_ARGO_CD` module. The goal is reproducing a verifiable build, not editing YAML or ignoring fields merely to make two outputs look identical.

## 1. Same Repository Does Not Guarantee the Same Build

A local command typically looks like:

```bash
kustomize build apps/catalog/overlays/lab
```

Argo CD may use the same path on a different commit, include `source.kustomize` overrides, select a different binary, or apply platform-managed build options. Thus, two different outputs can both accurately reflect different inputs.

A build can be expressed as:

```text
Output = specific source
       + build entrypoint
       + Application overrides
       + tool/options
       + relevant external inputs
```

Before concluding there is a Kustomize or Argo CD bug, verify each piece. Having the right repository open on an operator's laptop satisfies only one condition.

## 2. Select the Right Two Outputs to Compare

Three kinds of data are easily mixed up:

| Data | Observation Source | Question Answered |
| --- | --- | --- |
| Local build | `kustomize build` or `kubectl kustomize` | What does the local checkout generate? |
| Application target manifests | `argocd app manifests` | What desired state does Argo CD generate? |
| Live resources | Kubernetes API or `--source live` mode | What currently exists in the cluster? |

The core exercise compares the first two rows. Bringing in live state as the reference introduces factors like API defaults, runtime metadata, controllers, and direct cluster edits.

```mermaid
flowchart TD
    L[Local source and local tool] --> B[Local manifests]
    A[Application source/overrides] --> R[Argo CD target manifests]
    B --> C[Compare builds]
    R --> C
    R --> D[Compare desired vs. live]
    K[Cluster state] --> D
```

`argocd app diff` primarily answers how target differs from live; it does not directly replace comparing two rendered local and target files.

## 3. Collect Application Source and Overrides

Start with read commands:

```bash
argocd app get catalog-compare-lab --refresh
argocd app get catalog-compare-lab -o yaml
argocd app get catalog-compare-lab --show-params
```

Record at minimum:

- `repoURL`, `targetRevision`, and the actual resolved commit.
- `path` and the manifest generation tool in use.
- The `source.kustomize` block, including namespace, name changes, images, replicas, or relevant patches.
- Destination and additional settings affecting the build.
- Whether the Application is single-source or multiple-source.

The Command Reference distinguishes refreshing Application state from hard refreshing, which includes the manifest cache. [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Do not treat a branch name as proof both sides share the same commit. If the Application tracking `main` has advanced to B while your laptop sits at A, align revisions before analyzing template diffs.

## 4. Check the Local Checkout, Including Uncommitted Files

In the local repository:

```bash
git rev-parse HEAD
git status --short
git diff -- apps/catalog
```

`git status` identifies staged/unstaged changes and untracked files per display configuration. [git status](https://git-scm.com/docs/git-status).

An uncommitted local patch file is still read by Kustomize locally. Conversely, Argo CD reads only source content at the fetched revision alongside supported overrides, unaware of the working tree on your laptop.

When reproducing a specific commit, use a separate checkout or your team's workflow; keep existing uncommitted work intact. This lesson does not require resetting or deleting edits just to obtain a clean workspace.

Also verify letter casing and relative paths. A layout may work on one filesystem yet behave differently in `repo-server`'s Linux environment if a file reference has mismatched casing.

## 5. Confirm the Exact Build Entrypoint

Example structure:

```text
apps/catalog/
├── base/
│   ├── kustomization.yaml
│   └── configmap.yaml
└── overlays/lab/
    └── kustomization.yaml
```

If the Application points to the overlay, the local command must also build the overlay:

```bash
kustomize build apps/catalog/overlays/lab
```

Building the base instead of the overlay can omit namespaces, patches, or renaming transforms. That is differing inputs, not a tool executing the same configuration incorrectly.

Referenced `resources`, `patches`, `envs`, generator inputs, and `components` must also align. Paths resolve according to Kustomization configuration, not whichever directory an operator happens to have in mind.

Argo CD detects Kustomize in directories containing the corresponding Kustomization file; check the tool block if it is forced to another tool. [Kustomize source](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

## 6. Compare Binaries and Build Options

Locally you may use standalone Kustomize or the version embedded in `kubectl`:

```bash
kustomize version
kubectl version --client -o yaml
```

Record the exact tool used for the build, not just the Kubernetes server version. `kubectl kustomize` builds manifests from the kustomization in the chosen directory; it is not an apply command. [kubectl kustomize](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_kustomize/).

On the Argo CD side, inspect the version selected in the Application and the installation's actual binaries and options. Documentation allows administrators to register additional Kustomize versions and configure global or per-version build options. [Custom Kustomize versions](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

`argocd version` alone does not prove local Kustomize matches the rendering binary. If default settings not shown on the Application are needed, check installation configuration or consult platform administrators.

Do not alter system-wide build options or disable file-loading restrictions just to make a local exercise pass. Identify which differences are actually needed and the blast radius of changing them first.

## 7. `source.kustomize` Is Part of the Inputs

Example:

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: apps/catalog/overlays/lab
  kustomize:
    nameSuffix: -argo
    commonAnnotations:
      example.com/render-input: application
```

Running `kustomize build` directly against Git does not automatically know about this Application block. You may see different names or annotations even at the exact same commit and overlay.

When reproducing locally, use a scratch copy or preview space to apply the corresponding inputs, or use your system's preview mechanism. Never edit production sources simply to simulate an override locally.

If Argo CD parameter override files exist, examine those too. System-supported files or values can alter effective source settings; reading an old Application YAML in docs is not enough. [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/).

Configuration should have clear ownership. When multiple layers set a value, verify the rules of your active version and inspect the final output.

## 8. Export Both Outputs with Clear Scope

Prepare a `review` directory in your test environment. For a single source:

```bash
kustomize build apps/catalog/overlays/lab > review/local.yaml
argocd app manifests catalog-compare-lab --source git > review/argocd-target.yaml
```

In the CLI, `--source git` selects target manifests generated from the source, as opposed to `--source live`; the option name does not imply the command applies only to Git sources in all cases. The Command Reference also supports specifying a revision when needed. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Ensure both commands succeed and files contain manifests rather than empty outputs or stderr errors mixed into stdout. When a source is moving, record the observed revision or specify the exact revision via supported flags to avoid capturing two different points in time.

Manifests can contain Secrets or internal data. Store and share files according to appropriate confidentiality levels; do not push unvetted outputs to Git or external diff services.

With multiple sources, an Application's target may be an aggregated result. Know whether you are comparing one individual source or the combined output, rather than letting a single local build stand in for every source.

## 9. Line Diff Is Only the First Step; Resource Comparison Is the Conclusion

```bash
git diff --no-index -- review/local.yaml review/argocd-target.yaml
```

`--no-index` compares arbitrary filesystem paths. Distinguish an exit code indicating differences from file generation or tool errors. [git diff](https://git-scm.com/docs/git-diff).

After reading the diff, group by kind/group, namespace, and name to answer:

1. Do both sides contain the same set of resources?
2. Are there semantically equivalent resources whose identities changed?
3. For identical identities, which `spec`/`data`/`metadata` fields differ?
4. Do references still point to the right resources after name transformations?

Formatting, key order, and document order can create noise. You can use an appropriate YAML tool to inspect structure while preserving data types and meaningful fields.

Do not strip all `labels`/`annotations` or `namespace` from both outputs just to force an empty diff. Those fields can govern selectors, resource scope, tracking, or integration configuration.

## 10. Lab Creating an Intentional Difference

Prepare the base in your practice repository.

File `apps/catalog/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
data:
  environment: lab
```

File `apps/catalog/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

File `apps/catalog/overlays/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: catalog-lab
namePrefix: lab-
```

A direct local build is expected to generate ConfigMap `lab-catalog-settings` in namespace `catalog-lab`.

Next, prepare the lab Application with a source override:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-compare-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog/overlays/lab
    kustomize:
      nameSuffix: -argo
      commonAnnotations:
        example.com/render-input: application
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Replace the placeholder URL with a real repository. You need a working Argo CD instance, a project allowing the source/destination, a prepared lab namespace, and no other controller managing the same resource. Automated sync is not enabled; you can inspect manifests without applying the ConfigMap.

## 11. Explain the Lab Diff Using Inputs

Once files exist at the revision the Application uses, fetch target manifests and compare against local output.

| Field | Direct Local | Target with Application Override |
| --- | --- | --- |
| ConfigMap name | `lab-catalog-settings` | `lab-catalog-settings-argo` |
| Namespace | `catalog-lab` | `catalog-lab` |
| `data.environment` | `lab` | `lab` |
| Annotation `example.com/render-input` | Not declared in overlay | `application` |

Both differences are intentional: the suffix and annotation come from the Application. Do not alter Kustomize or tracking to erase them.

To reproduce locally, create a preview copy of the relevant structure and add to the entrypoint Kustomization:

```yaml
nameSuffix: -argo
commonAnnotations:
  example.com/render-input: application
```

Keep `namePrefix`/`namespace`/`resources` intact and build the preview copy. This simulates these two specific example overrides; for other patches, labels, or components, reproduce their specific behavior rather than assuming every Application field copies straight into a Kustomization identically.

Once inputs are equivalent, the functional fields of the ConfigMap should be accounted for. If differences remain, keep inspecting revision, tool, and metadata processing steps instead of hand-editing rendered outputs.

## 12. Read Namespaces, Tracking, and Live Metadata by Layer

Certain differences require careful classification:

| Field / Field Group | Where It Can Originate |
| --- | --- |
| `namespace` | Kustomization, `source.kustomize`, `destination`, or declared manifest |
| Labels/annotations added by Application | `source.kustomize` or integration configuration |
| Tracking annotation/label | Argo CD resource tracking mechanism |
| `uid`, `resourceVersion`, `status` | Runtime state when reading live resources |
| Defaults or controller-managed fields | Kubernetes API/controllers in cluster |

Do not assume tracking metadata appears at the same stage in every output. Identify whether you are inspecting source manifests, Argo CD output, or live resources, and correlate with your system's mechanism. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Destination namespace does not overwrite every `metadata.namespace` already generated by Kustomize. If local output shows a different namespace than target, trace where the value comes from before dismissing it as noise.

Also do not strip a label assuming it is only for tracking if it participates in a selector. Inspect fields using the label and actual consumer resources.

## 13. Different Generator Hashes Signal Input Investigation

For ConfigMap/Secret generators, both sides might produce different hash suffixes. When this occurs, compare generator data and related inputs first:

- Do files, envs, and literals have identical content?
- Are there uncommitted local files, different line endings, or key mappings?
- Does the overlay perform different merges, replacements, or overrides?
- Are generator options and tools equivalent?
- Do output resource references point to the generated names?

Never manually alter hashes or disable `nameSuffixHash` just to make two files match. A hash name is a result of the build; understand what caused the difference and its impact on references and rollouts.

For Secrets, compare through authorized channels while minimizing value exposure. A redacted diff or tool skipping Secrets does not prove both sides hold identical content.

If a remote base tracks a mutable branch, matching primary repo commits still do not guarantee identical inputs. Determine the remote revision, network, and credentials each environment actually uses.

## 14. Refresh Only After Confirming the Source

Once source and inputs are verified but observation needs updating:

```bash
argocd app get catalog-compare-lab --refresh
```

If there is reason to believe the manifest cache also needs refreshing, you can use:

```bash
argocd app get catalog-compare-lab --hard-refresh
```

Hard refresh will not fix a broken patch, install a missing plugin, supply uncommitted files, or make two different binary versions behave alike. Read generation errors if manifest creation fails before continuing file comparisons.

Do not restart `repo-server` or change global settings simply because an unclassified local–target diff exists. A difference explained by an Application override usually needs no infrastructure changes at all.

## 15. When to Move to Desired–Live Investigation?

Only after explaining local vs. target should you use target–live comparison to assess cluster state:

```bash
argocd app diff catalog-compare-lab
```

If target is right while live differs, possibilities include pending sync, failed operations, drift, or controllers managing those fields. That is a separate investigation branch from "Kustomize built wrong."

| Finding | Next Step |
| --- | --- |
| Local differs from target due to different inputs | Align inputs or record intentional differences |
| Identical inputs but generation errors | Read errors, tool/options, and source data |
| Local/target match while live differs | Inspect sync, operations, permissions, and controllers |
| Desired/live match while application fails | Inspect workload and application behavior |

A useful investigation record states the revision, path, tool, overrides, differing resources/fields, and verified cause. If anything remains unclear, write down the specific question lacking evidence rather than concluding "Argo CD's cache is broken."

## 16. Self-Check

A laptop builds the `lab` overlay at commit A using `kubectl`. Argo CD tracking `main` has resolved commit B, uses a separately registered Kustomize version, and defines `source.kustomize.nameSuffix`. An operator pulls the live ConfigMap to compare and sees that the name, annotations, and `resourceVersion` all differ.

Propose an investigation order:

1. Which pair of outputs should be fetched to compare the build itself?
2. How should revision and path be aligned?
3. Why does the Application's suffix not appear in the local command output?
4. Which fields can originate from live runtime or tracking?
5. When is a hard refresh meaningful, and when should sync be investigated separately?

You have completed this lesson when you can explain **what inputs each build received, which resources/fields differ, and which layer introduced each difference**. The comparison then serves as evidence to fix the right source rather than an unexplained list of differing YAML lines.