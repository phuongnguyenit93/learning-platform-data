# Using ref and $values Paths with the Right Scope

In a multi-source Application, `ref` assigns a reference name to a source so that a Helm source can read values from Git. The most important rule is that the path portion after `$values/` is resolved from **the root of the referenced Git repository**, at that source's revision. It is not resolved from the directory containing the Application or from the values source's `path`.

This lesson belongs to the **Multiple Sources** chapter of the **DEVOPS_ARGO_CD** module, focusing on tracing a values path back to the exact repository, revision, and file. You will configure a complete example, distinguish a values-only source from a source that also generates resources, and diagnose common scope errors.

## 1. ref is a source reference name

Example of a Git entry in `spec.sources`:

```yaml
- repoURL: https://git.example.com/team/environment-values.git
  targetRevision: refs/tags/config-2026.11.0
  ref: values
```

This entry establishes the relationship:

```text
$values
    → repository environment-values
    → revision refs/tags/config-2026.11.0
    → root of the source tree at that revision
```

The name `values` is chosen by the author. It is not a mandatory name of a repository or directory. If you declare `ref: configs`, the corresponding prefix is `$configs`.

| Component | Responsibility |
|---|---|
| `repoURL` | Selects the repository |
| `targetRevision` | Selects the Git branch, tag, or commit of the source |
| `ref` | Assigns a source reference name within the Application |
| `$values/...` | Uses the source with `ref: values` and selects a file from that source's root |
| `path` | Selects a directory to generate manifests when that source also participates in creating resources |

`ref` does not select a Git branch. Having `ref: values` does not mean Argo CD looks for a branch named `values`; the Git revision is still determined by `targetRevision`. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 2. Identifying the three path roots accurately

In one system, all three of the following can exist at the same time:

1. Root of the repository storing the `Application` manifest.
2. Chart directory or Helm source being rendered.
3. Root of the Git repository referenced by the `ref` entry.

These three locations can be completely different. `$values` here points to the third location.

Suppose the values repository has the directory tree:

```text
environment-values/
├── common/
│   └── payments.yaml
├── environments/
│   ├── staging/
│   │   └── payments.yaml
│   └── production/
│       └── payments.yaml
└── kubernetes/
    └── staging/
        └── extra-config.yaml
```

Correct mappings:

| Path in `helm.valueFiles` | File in values repository |
|---|---|
| `$values/common/payments.yaml` | `common/payments.yaml` |
| `$values/environments/staging/payments.yaml` | `environments/staging/payments.yaml` |
| `$values/environments/production/payments.yaml` | `environments/production/payments.yaml` |

A path with only `$values/payments.yaml` looks for `payments.yaml` at the root. It does not infer staging from the Application name or destination namespace. [Helm values from external Git repository](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

```mermaid
flowchart LR
    A[helm.valueFiles] --> B[Prefix $values]
    B --> C[Entry ref: values]
    C --> D[repoURL and targetRevision]
    D --> E[Repository root at that revision]
    E --> F[environments/staging/payments.yaml]
    F --> G[Input for Helm render]
```

## 3. Complete Application example

Suppose the `payments-api` chart is published in a Helm repository. The application team keeps values in Git following the structure in the previous section.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  sources:
    - repoURL: https://charts.example.com/platform
      chart: payments-api
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $values/common/payments.yaml
          - $values/environments/staging/payments.yaml
    - repoURL: https://git.example.com/team/environment-values.git
      targetRevision: refs/tags/config-2026.11.0
      ref: values
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

URLs, charts, and versions are illustrative data. When practicing, use real sources, an Argo CD version and CRDs supporting multiple sources, valid credentials, and a project allowing the involved repositories.

Contents of `common/payments.yaml`:

```yaml
replicaCount: 2
image:
  repository: registry.example.com/team/payments-api
```

Contents of `environments/staging/payments.yaml`:

```yaml
replicaCount: 3
image:
  tag: "2026.11.0"
```

Assuming the chart supports these keys and there are no higher-priority overrides, the final `replicaCount` is `3`. The image configuration gets `repository` from the common file and `tag` from the staging file.

Do not confuse the two revision types:

- `"1.4.2"` is the chart version of the Helm repository source.
- `refs/tags/config-2026.11.0` is the Git revision of the values repository.

The values files must exist at the declared Git revision, not merely on the repository's default branch.

## 4. path does not change the root of $values

This is the most common scope misunderstanding. Consider this Git source:

```yaml
- repoURL: https://git.example.com/team/environment-values.git
  targetRevision: refs/tags/config-2026.11.0
  ref: values
  path: kubernetes/staging
```

When `path` is present, Argo CD also attempts to generate manifests from `kubernetes/staging`. However, `$values` still points to the repository root, not shifting to `kubernetes/staging`.

| Source configuration with `ref: values` | Where does `$values/environments/staging/payments.yaml` point? |
|---|---|
| Without `path` | Root + `environments/staging/payments.yaml` |
| `path: kubernetes/staging` | Still root + `environments/staging/payments.yaml` |
| `path: environments/staging` | Still root + `environments/staging/payments.yaml` |

The last case can create an extra problem: if the directory contains only values YAML, Argo CD is now being instructed to treat that directory as a manifest source. A values file such as `replicaCount: 3` is not a Kubernetes resource just because it has a `.yaml` extension.

Argo CD documentation states explicitly: a source with `ref` and no `path` only supplies values; adding `path` makes the source participate in resource generation, while `$values` paths are still resolved from the root. [Rules for ref and path](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

### Choosing source roles intentionally

File-supplying source only:

```yaml
- repoURL: https://git.example.com/team/environment-values.git
  targetRevision: refs/tags/config-2026.11.0
  ref: values
```

Source both supplying files and generating supplementary resources:

```yaml
- repoURL: https://git.example.com/team/environment-values.git
  targetRevision: refs/tags/config-2026.11.0
  ref: values
  path: kubernetes/staging
```

In the second approach, the `kubernetes/staging` directory must be a valid manifest source and the generated resources must fall within the Application's operational scope. Do not add `path` just to shorten values paths.

## 5. The prefix must match ref exactly and stand at the start of the path

The following forms have different meanings:

```yaml
# Correct when the Git source declares ref: values
valueFiles:
  - $values/environments/staging/payments.yaml
```

```yaml
# Correct if the alias is renamed to configs on the Git source entry
valueFiles:
  - $configs/environments/staging/payments.yaml
```

```yaml
# Wrong scope: alias is not at the start
valueFiles:
  - environments/$values/staging/payments.yaml
```

```yaml
# Does not express the example's alias
valueFiles:
  - ${values}/environments/staging/payments.yaml
```

The source-referencing syntax is `$` plus the `ref` name at the start of the path. Do not treat it as a general template expression that can be interpolated in the middle of a path. [Values reference variable scope](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

If the prefix is omitted:

```yaml
valueFiles:
  - environments/staging/payments.yaml
```

Argo CD does not automatically look for that file in the separate values repository. The path falls back to the context of the Helm source being used; it may fail as not found or read a different file if the chart happens to contain a matching path. Therefore, "no error reported" is not enough to prove the right file was used.

Use `/` for paths in repository declarations and preserve exact filename casing. Repositories are processed in the repo-server environment; how a laptop's filesystem treats differently cased names does not guarantee the same behavior.

## 6. Multiple refs in the same Application

Different aliases can be used to clarify data ownership. For example, one repository for baseline configuration and one for environment configuration:

```yaml
spec:
  sources:
    - repoURL: https://charts.example.com/platform
      chart: payments-api
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $common/payments/base.yaml
          - $values/environments/staging/payments.yaml
    - repoURL: https://git.example.com/platform/shared-values.git
      targetRevision: refs/tags/common-2026.11.0
      ref: common
    - repoURL: https://git.example.com/team/environment-values.git
      targetRevision: refs/tags/config-2026.11.0
      ref: values
```

This is a `sources` snippet, not a full Application. Read each path in two steps:

1. `$common` or `$values` selects the source.
2. The remainder selects the file from that source's root.

Do not resolve `$values/...` relative to the file just read via `$common/...`. The two files come from two independent repository trees.

### Aliases must be unique

Do not declare two sources with the same `ref: values` in one Application. Argo CD validates uniqueness to prevent one prefix from pointing ambiguously to multiple sources. In the current stable codebase, ref names accept letters, digits, `_`, and `-`; keeping names short, readable, and consistent reduces operator errors. [ref validation in Argo CD](https://github.com/argoproj/argo-cd/blob/stable/util/argo/argo.go).

`values` and `Values` should not be used interchangeably. Keep the exact alias casing between the source entry and every path referencing it.

## 7. Values file order and sources order are two different things

Suppose:

```yaml
helm:
  valueFiles:
    - $common/payments/base.yaml
    - $values/environments/staging/payments.yaml
```

When merging Helm values, later files take higher precedence for overlapping keys. Whether the `ref: values` source appears before or after the `ref: common` source in the `sources` array does not replace the file order in `valueFiles`. [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Example:

| File | `replicaCount` |
|---|---|
| `$common/payments/base.yaml` | `2` |
| `$values/environments/staging/payments.yaml` | `3` |

With the declaration order above, the value from the staging file is `3`. If there is also a parameter `replicaCount=5`, that parameter can determine the final result even when both file paths are correct.

When diagnosing "the file was read, but the value is not as intended," separate two questions:

- Which file was selected from which source?
- After the file was read, is there a higher-priority override layer?

Fixing an alias will not resolve a value overridden by `valuesObject` or `parameters`.

## 8. Alias scope exists only within the matching source declaration

`ref` does not create a global repository name across all Applications. Another Application wanting to use `$values` needs its own corresponding source configuration.

These concepts are also not interchangeable:

| Concept | Is this `$values` in this lesson? |
|---|---|
| `.Values` inside Helm templates | No; that is the values object Helm uses after loading configuration |
| Shell environment variable `values` | No |
| Alias created by `helm repo add` on a laptop | No |
| Repository display name in Argo CD Settings | Does not automatically create this prefix |
| `ref: values` in a `spec.sources` entry | Yes; this is the required alias declaration |

A `ref` source used to supply values cannot also declare `chart` as another packaged chart source. The supported model here is referencing files from a Git source. [ref source limitations](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

Do not use `../` or repo-server filesystem paths to try traversing into another source. To read another repository, declare a source and an explicit alias; read permissions for that source must also be properly configured.

## 9. Preserving $values through Application generation pipelines

The path must reach the Argo CD API with the `$` character intact:

```yaml
valueFiles:
  - '$values/environments/staging/payments.yaml'
```

Single quotes here are valid YAML syntax for representing a string. They do not create a special Argo CD escaping mechanism; the same unquoted content can also be a valid YAML scalar.

Issues often arise before the YAML reaches Argo CD. For example, a pipeline running variable substitution across an entire template might see `$values` and replace it with an empty environment variable or another value. In that case, the pipeline's rendered file no longer contains the valid source alias.

Recommended workflow:

1. Substitute only variables the pipeline actually owns, using an allowlist if the tool supports it.
2. Inspect the final manifest sent to Kubernetes or Argo CD, not just the raw template.
3. Confirm the string `$values/...` remains intact under `helm.valueFiles`.
4. Do not change it to `\$values/...` in YAML to work around a preprocessing bug without understanding the tool; the `\` character can become an unwanted part of the path.

YAML quotes do not necessarily protect content from a preprocessor reading the file as plain text. Control must be applied at the exact layer performing substitution.

## 10. Missing files, unreadable sources, and disallowed sources

Three situations must be distinguished:

### Valid alias, but file does not exist

The repository and revision are right, but the remaining path is wrong or the file does not yet exist at that revision. By default, a nonexistent values file causes rendering to fail.

`ignoreMissingValueFiles: true` can skip a missing file when an optional override model is intentionally designed. It is not a fix for a misspelled path to a mandatory production file. [Values Files in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#values-files).

### Repository or Git revision inaccessible

`ref` does not supply credentials and does not create Git tags. Repository access must be configured in Argo CD; being able to clone on a personal laptop does not prove the repo-server can read the same source. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

### Project does not permit the source

The Application needs project permission for the involved repositories, including values-only sources. Registering valid credentials does not bypass project policy. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Do not lump all three failures together as "wrong `$values`." Only edit the path after confirming the right source is selected and accessible.

## 11. How to verify from alias to manifest

### Step 1: inspect the active Application

Check the Application currently managed by Argo CD directly:

```bash
kubectl get application payments-staging -n argocd -o yaml
```

Locate `spec.sources`, the entry with `ref: values`, that entry's Git revision, and the Helm source's `valueFiles` list. If the Application is generated by an ApplicationSet, the source template may be the long-term place to edit; still inspect the actual child object during troubleshooting.

### Step 2: build a path resolution table

For each file, record:

| Declared path | Alias | Git revision | File from root |
|---|---|---|---|
| `$values/common/payments.yaml` | `values` | `config-2026.11.0` | `common/payments.yaml` |
| `$values/environments/staging/payments.yaml` | `values` | `config-2026.11.0` | `environments/staging/payments.yaml` |

This table should be sufficient for someone else to locate the exact same file without guessing the repo-server's working directory.

### Step 3: verify the file at the exact revision

From a checkout of the values repository, you can list files at the tag:

```bash
git ls-tree -r --name-only refs/tags/config-2026.11.0
```

Do not simply open the file in the working tree of `main` and conclude it exists at an older tag. When errors involve filenames, check both extension and letter casing.

### Step 4: verify output from Argo CD

```bash
argocd app get payments-staging --hard-refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Compare an easily observable value, such as Deployment replicas and image. `argocd app manifests` checks rendered output; merely seeing the right path in the Application does not prove the value survived all override layers as expected. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

When saving evidence, store it according to the sensitivity of the manifests. Values can cause a chart to render Secrets, so rendered output is not automatically public data.

## 12. Scope troubleshooting table

| Symptom | Possible cause | Where to check or fix? |
|---|---|---|
| Cannot find source `$values` | Missing `ref`, wrong alias name, or template stripped `$` | `spec.sources` and final manifest after pipeline |
| File missing despite being visible in Git | Checking a branch different from the declared revision | File tree at the `ref` source's `targetRevision` |
| Added `path` but path is still wrong | Mistaking `path` for the `$values` root | Recalculate from repository root |
| Values YAML reports missing resource kind | Values-only source has `path` generating manifests | Remove `path` if source only supplies data |
| Staging path reads wrong configuration | Path lacks alias or points to wrong directory | Locate exact file from root and compare observed values |
| Renamed `ref: configs` and render failed | `valueFiles` still uses `$values` | Update all references in the same change |
| Two sources use the same `ref` | Non-unique alias | Give each source a distinct alias |
| Edited file but manifest did not change | Right file, but overridden by higher-precedence layer | `valuesObject`, `parameters`, and `valueFiles` order |
| Enabling ignore-missing makes app build | Mandatory file was skipped | Restore path or redesign optionality |
| Repo readable from laptop but Argo CD fails | Different credentials, TLS, network, or project permissions | Argo CD-side configuration and logs |

Exact error messages may vary by version. Troubleshooting via the source–revision–file–render chain keeps your approach independent of any single error string.

## 13. Conventions to avoid path mistakes

Recommended conventions for an operations team:

- Use simple aliases such as `values`, `common`, `configs` and document each alias's role.
- Write paths completely from root without relying on readers knowing the current `path`.
- For values-only sources, omit `path`.
- Review alias changes together with every place that uses them.
- When restructuring directories, update paths and the revision containing the new structure in the same deployment plan.
- For releases, record both the chart version and the revision of every values source.

For example, moving `environments/staging/payments.yaml` to `apps/payments/staging.yaml` requires simultaneously identifying which Git revision contains the file. Updating only the path in the Application while still pinned to an old tag will not see the new directory tree.

## 14. Hands-on exercise

Using a lab chart and an appropriate public or internal values repository:

1. Create two files—common and staging—in different directories in the values repository.
2. Declare `ref: values` and read both files using root-relative paths.
3. Predict the final replica count, then inspect the manifest rendered by Argo CD.
4. Rename the alias to `configs`, observe which references need updating, and update them consistently.
5. Keep `$configs/environments/staging/payments.yaml` and add `path` pointing to a valid lab manifest directory. Verify that the values reference root does not change and additional resources from `path` are added as designed.
6. Remove `path` again so the source is values-only, then inspect the diff before handling supplementary resources according to prune policy.
7. Test an older tag that lacks the file to distinguish wrong revision from wrong path.

You have mastered scope when you can explain any reference with four concrete facts: **which alias, which repository, which revision, and which file from root**. From there, verify the final values in manifests and cluster state rather than relying on YAML declarations merely looking valid.