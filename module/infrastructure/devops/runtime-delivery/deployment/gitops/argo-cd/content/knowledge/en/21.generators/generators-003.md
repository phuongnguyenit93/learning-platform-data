# Using the Git Directory Generator Based on Directory Structure

The Git directory generator turns a directory convention into a list of Applications. When each deployment directory represents an application or an environment, you can add an application through a reviewed Git change instead of copying many nearly identical Application manifests.

This approach works well when repository structure has a stable meaning. If globs are too broad or directory names are used loosely, even a repository cleanup can alter the Application list. This lesson focuses on selecting the right directories, reading `.path` parameters correctly, previewing output, and observing the impact of adding, modifying, or renaming paths.

## 1. The generator selects directories; Applications deploy their contents

The Git directory generator performs discovery: it reads a repository at a revision, finds directories matching the `directories` configuration, creates a parameter set for each selected directory, and feeds them into the ApplicationSet template. The Git file generator is a different mechanism: it reads the contents of data files to produce parameters. [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

Example convention:

```text
applications/
  dev/
    catalog/
      configmap.yaml
    checkout/
      configmap.yaml
    examples/
      README.md
```

With include `applications/dev/*` and exclude `applications/dev/examples`, the expected output is two Applications: one for catalog and one for checkout.

```mermaid
flowchart LR
    Git[Repository at revision] --> Match[Select directories and exclude]
    Match --> Params[Path parameters for each directory]
    Params --> Template[ApplicationSet template]
    Template --> Apps[catalog and checkout Applications]
    Apps --> Render[Application controller renders and syncs workloads]
```

Three outcomes must be distinguished:

- **Selected:** a directory produces generator parameters.
- **Generated:** the template produces a valid Application object and the controller manages it.
- **Deployed:** the Application has rendered its source into Kubernetes resources and synced successfully.

A directory containing only a README can still match the pattern. That does not prove the directory contains valid deployment manifests. Conversely, a directory with valid manifests that is excluded will not generate an Application from this generator.

The directory generator also does not automatically interpret `enabled: false` in an arbitrary file. If you want decisions driven by data fields such as team, cluster, or `enabled` in YAML/JSON, consider the Git file generator or an appropriate combined design. Choose the directory generator when paths alone sufficiently represent the units to generate.

## 2. Reading path parameters with Go template

This lesson uses:

```yaml
goTemplate: true
goTemplateOptions: ["missingkey=error"]
```

When Go template is enabled, `.path` is an object. The source path requires `{{ .path.path }}`; do not use `{{ .path }}` as if it were a string. `missingkey=error` surfaces errors when referencing non-existent keys; it does not check uniqueness or workload manifest contents. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

For directory `applications/dev/checkout`, meaningful parameters include:

| Expression | Example value | Common use |
| --- | --- | --- |
| `{{ .path.path }}` | `applications/dev/checkout` | `spec.source.path` |
| `{{ .path.basename }}` | `checkout` | Final directory name |
| `{{ .path.basenameNormalized }}` | `checkout` | Name segment with unsupported characters replaced |
| `{{ index .path.segments 0 }}` | `applications` | First path segment |
| `{{ index .path.segments 1 }}` | `dev` | Second path segment |
| `{{ index .path.segments 2 }}` | `checkout` | Third path segment |

Indices start at zero. If the structure changes to `platform/applications/dev/checkout`, the meaning of those indices changes too. A template using fixed segments must be paired with a depth convention and output verification.

`basenameNormalized` converts names like `order_api` into a form better suited for resource names, but does not guarantee uniqueness. Two directories `order_api` and `order-api` can produce the same normalized result. Two directories across two environments can also share the basename `checkout`.

Therefore, Application names should include stable components that sufficiently distinguish scope, such as `dirdemo-dev-checkout`. For namespaces and label values, check their specific length limits; an acceptable Application name does not mean the same string is valid in every metadata field.

Shared strings can be added via `generators.git.values`:

```yaml
generators:
  - git:
      repoURL: https://git.example.com/platform/gitops-training.git
      revision: main
      directories:
        - path: applications/dev/*
      values:
        environment: dev
        deliveryOwner: platform-delivery
```

In the template, reference them via `{{ .values.environment }}` and `{{ .values.deliveryOwner }}`. These are values supplied by generator configuration, not contents automatically read from files in each directory. If combining multiple Git generators later, `pathParamPrefix` prevents collisions among path parameter groups; it is not needed in this single-generator lab.

## 3. Choosing the right depth and understanding exclude

### 3.1. Patterns are matched against repository paths

Generator paths are relative paths inside Git using `/` separators, not filesystem paths on the machine running the CLI. `H:\repo\applications\dev\*` is not a valid configuration for the lab's Git repository.

Directory patterns follow `path.Match` rules; `*` matches any sequence of non-`/` characters, and `?` matches a single non-`/` character. The pattern must match the entire path. Do not assume `**` means recursive traversal as in some shells or other glob tools. [Go path.Match](https://pkg.go.dev/path#Match).

Example with the directories below:

```text
applications/dev/catalog
applications/dev/checkout
applications/dev/checkout/assets
applications/prod/catalog
applications/shared/base
```

| Pattern | Relevant result |
| --- | --- |
| `applications/dev/*` | Selects catalog and checkout at exactly one level under dev |
| `applications/*/catalog` | Selects catalog under dev and prod if those paths exist |
| `applications/*/*` | Selects directories at exactly two levels under applications, including shared/base |
| `applications/dev/*/assets` | Selects checkout/assets if it exists |

Broad patterns have no concept of "this is just a shared directory." If `applications/shared/base` matches an include, it can become a unit generating an Application even if the author intended it only as a base.

### 3.2. Exclude wins over include, regardless of order

Configuration:

```yaml
directories:
  - path: applications/dev/*
  - path: applications/dev/examples
    exclude: true
```

The `examples` directory is excluded even though it matches the include. Adding an exact include for `examples` at the end of the list will not re-select it. One matching exclude is enough to drop a directory; this is not a "last line wins" rule. Directories starting with a dot are also automatically excluded by directory generator behavior. [Git Generator: Directories](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-generator-directories).

Do not use a single-level exclude and infer that it excludes all nested subdirectories at every depth. If you change an include to a deeper pattern, revisit the corresponding exclude patterns. The lab only selects one exact level under `applications/dev`, so an exact exclude for `examples` suffices for that scope.

In reviews, write down the expected path list rather than merely stating "added exclude." A syntactically valid rule can still select the wrong group or select nothing.

## 4. Repository conventions must be treated as an interface

A small convention for the lab:

| Component | Convention |
| --- | --- |
| Deployment directory | `applications/dev/<app-key>` |
| App key | Lowercase letters, digits, hyphens; short and stable |
| Contents | Direct ConfigMap manifest inside the directory |
| Application name | `dirdemo-dev-<app-key>` |
| Workload namespace | Same string `dirdemo-dev-<app-key>` |
| Example directory | `applications/dev/examples`, always excluded |
| Governance configs | Placed outside the discovered directory tree |

Adding, renaming, or moving directories is therefore a change to the generator's input API. Reviewers need to know the before/after Application count, names, and generated destinations, not just the file content diff.

Git does not send directories that only exist in the working tree to the controller. Committed files are needed in the tree of the revision read by the generator. A newly created local directory with no tracked files will not appear as a deployment unit in the remote repository. Use `git ls-tree` to inspect a commit's tree instead of only looking at a file manager. [git-ls-tree](https://git-scm.com/docs/git-ls-tree).

There are two revisions to distinguish:

- `generators.git.revision`: revision used to discover the directory list.
- `template.spec.source.targetRevision`: revision each Application uses to render workloads.

They can both be `main`, but do not form a single atomic snapshot across all reconciliations. If a branch advances between steps, discovery time and workload render time can differ. When strict reproducibility is required, pin both to an approved commit and advance revisions intentionally through process; record actual revisions rather than inferring from branch names.

## 5. Lab: generating Applications from two directories

### 5.1. Preconditions and scope

Use a dedicated lab cluster with Argo CD, ApplicationSet controller, and appropriate admin permissions. You need Git, `kubectl`, a server-compatible `argocd` CLI, and `jq` to inspect JSON. Shell commands below use Bash; PowerShell requires adapting variable assignment and line continuation syntax.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Confirm both contexts point to the right management cluster and Argo CD installation. Destination `https://kubernetes.default.svc` is the installation's internal cluster. Do not infer it from the current Kubernetes context in your terminal.

Create a lab repository with structure:

```text
bootstrap/
  dirdemo-project.yaml
  dirdemo-appset.yaml
applications/
  dev/
    catalog/
      configmap.yaml
    checkout/
      configmap.yaml
      assets/
        README.md
    examples/
      README.md
```

The README contents only need to explain this is lab documentation. `checkout/assets` is a deeper directory used to test the pattern and contains no Kubernetes manifests.

Replace every `git.example.com` URL with a real repository readable by Argo CD. For private repositories, administrators prepare credentials via the environment's Secret management mechanism. Do not put tokens in the ApplicationSet manifest or commit them to Git.

Prepare three dedicated lab namespaces, including the namespace for the app added in a later step:

```bash
kubectl --context "$KUBE_CONTEXT" create namespace dirdemo-dev-catalog
kubectl --context "$KUBE_CONTEXT" create namespace dirdemo-dev-checkout
kubectl --context "$KUBE_CONTEXT" create namespace dirdemo-dev-notifications
```

If any name already exists, stop to check namespace ownership. Likewise, confirm the `dirdemo-dev` set and Applications with the same prefix do not already belong to another owner; do not overwrite as a way to restart the lab.

### 5.2. Project scoping lab workloads

File `bootstrap/dirdemo-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: dirdemo
  namespace: argocd
spec:
  description: Directory generator lab with ConfigMaps only
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: dirdemo-dev-catalog
    - server: https://kubernetes.default.svc
      namespace: dirdemo-dev-checkout
    - server: https://kubernetes.default.svc
      namespace: dirdemo-dev-notifications
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

The project does not grant namespace creation permissions. Namespaces are prepared outside the Application and there is no `CreateNamespace=true` in the template. This clarifies what is bootstrap responsibility versus what is discovered workload.

### 5.3. Two workload directories

File `applications/dev/catalog/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo
  labels:
    training.example.com/lab: directory-generator
    training.example.com/component: catalog
data:
  component: catalog
  message: catalog-v1
```

File `applications/dev/checkout/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo
  labels:
    training.example.com/lab: directory-generator
    training.example.com/component: checkout
data:
  component: checkout
  message: checkout-v1
```

Two identically named ConfigMaps will live in two separate namespaces. Do not hardcode a namespace in the workload manifests so the Application's destination expresses the target environment.

### 5.4. Directory generator ApplicationSet

File `bootstrap/dirdemo-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: dirdemo-dev
  namespace: argocd
  labels:
    training.example.com/lab: directory-generator
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - git:
        repoURL: https://git.example.com/platform/gitops-training.git
        revision: main
        requeueAfterSeconds: 180
        directories:
          - path: applications/dev/*
          - path: applications/dev/examples
            exclude: true
        values:
          environment: dev
          deliveryOwner: platform-delivery
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'dirdemo-{{ .values.environment }}-{{ .path.basenameNormalized }}'
      labels:
        training.example.com/lab: directory-generator
        governance.example.com/environment: '{{ .values.environment }}'
        governance.example.com/delivery-owner: '{{ .values.deliveryOwner }}'
        governance.example.com/set-key: dirdemo-dev
      annotations:
        governance.example.com/source-directory: '{{ .path.path }}'
    spec:
      project: dirdemo
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: '{{ .path.path }}'
        directory:
          recurse: false
      destination:
        server: https://kubernetes.default.svc
        namespace: 'dirdemo-{{ .values.environment }}-{{ .path.basenameNormalized }}'
      syncPolicy: {}
```

`source.directory.recurse: false` tells the Application to render manifests in the source directory as a plain directory without recursively scanning workloads. It is independent of the generator's discovery pattern. When using Helm or Kustomize, configure the source accordingly rather than keeping the lab's plain directory configuration. [Directory applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Child Applications do not enable auto-sync. The set is still allowed to generate Applications; deploying the ConfigMaps is a separate step. `preserveResourcesOnDeletion: true` is used for the lab's new resources so deletion finalizers are not attached via the set's mechanism; it is not a policy for keeping Applications when generator output changes.

### 5.5. Push data to the revision the generator actually reads

Commit the files, open a PR, review, and merge into `main` of the lab repository before previewing a configuration pointing to `main`. Creating directories locally does not alter the Git tree Argo CD sees.

From a checkout updated to the merged commit, inspect the tree:

```bash
git ls-tree -r --name-only HEAD -- applications/dev
```

You should see files for `catalog`, `checkout`, and `examples`. This verifies committed data in the checkout, not proof that the Argo CD server has read the remote revision. Continue checking repository URL, branch, and server-side preview.

An administrator creates the reviewed project:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/dirdemo-project.yaml
```

### 5.6. Preview paths and Applications before creating the set

```bash
argocd appset generate bootstrap/dirdemo-appset.yaml \
  -o yaml --argocd-context "$ARGO_CONTEXT"
```

This command renders the template from generator data; it does not read uncommitted directories in your working tree. Output must satisfy:

| Application | Source path | Destination namespace |
| --- | --- | --- |
| `dirdemo-dev-catalog` | `applications/dev/catalog` | `dirdemo-dev-catalog` |
| `dirdemo-dev-checkout` | `applications/dev/checkout` | `dirdemo-dev-checkout` |

There is no Application for `examples` or `checkout/assets`. Both use project `dirdemo`, the expected repository, and no auto-sync. Check the `source-directory` annotation to see the raw path instead of inferring from the Application name.

You can also inspect the resource list via current dry-run:

```bash
if ! argocd appset create bootstrap/dirdemo-appset.yaml \
  --dry-run -o json --argocd-context "$ARGO_CONTEXT" > dirdemo-preview.json; then
  printf '%s\n' 'STOP: preview failed; do not apply'
  exit 1
fi

jq '.status.resources | map(.name) as $names |
    {total: ($names | length), names: $names,
     duplicates: ($names | group_by(.) | map(select(length > 1) | .[0]))}' \
  dirdemo-preview.json
```

Total must be two, names must match, and duplicates must be empty. If your version's output lacks `status.resources`, check documentation and actual output before adjusting the JSON inspection step; do not assume a missing field is a valid result. See [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/) and [argocd appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Store temporary output outside workload directories. Do not apply the preview Application YAML as a set of human-managed resources in parallel; ApplicationSet will be the owner of the generated Applications.

### 5.7. Create the set and observe before syncing workloads

Only when preview is accurate and names do not conflict:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/dirdemo-appset.yaml

kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset dirdemo-dev -o yaml
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=dirdemo-dev \
  -o custom-columns='NAME:.metadata.name,PROJECT:.spec.project,PATH:.spec.source.path,DEST:.spec.destination.namespace'
```

Wait for controller reconciliation and inspect conditions if both Applications do not appear yet. Do not use a single read immediately after apply to conclude the generator failed.

The lab uses `apply` to bootstrap the set manifest stored in Git. If your environment uses a management Application to deploy ApplicationSets, edit and sync through that owner rather than maintaining two independent write paths. The generator watches data in `applications/dev`; it does not re-read `bootstrap/dirdemo-appset.yaml` to update the running set's own configuration.

Inspect a generated Application:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application dirdemo-dev-checkout -o json \
  | jq '{name: .metadata.name, uid: .metadata.uid,
         sourceDirectory: .metadata.annotations["governance.example.com/source-directory"],
         ownerReferences: .metadata.ownerReferences,
         project: .spec.project, source: .spec.source,
         destination: .spec.destination, syncPolicy: .spec.syncPolicy}'
```

The owner reference must point to ApplicationSet `dirdemo-dev` with the current set's UID. The source path is the real path `applications/dev/checkout`; name and namespace use the normalized form. Do not replace source path with `basenameNormalized`, because Git still stores the original path.

At this point Applications may be OutOfSync because the ConfigMaps have not been created yet. This is the expected result of a manual-sync lab, not a directory discovery error.

### 5.8. Sync both workload Applications

```bash
argocd app get dirdemo-dev-catalog --refresh --argocd-context "$ARGO_CONTEXT"
argocd app get dirdemo-dev-checkout --refresh --argocd-context "$ARGO_CONTEXT"

argocd app sync dirdemo-dev-catalog --argocd-context "$ARGO_CONTEXT"
argocd app sync dirdemo-dev-checkout --argocd-context "$ARGO_CONTEXT"

argocd app wait dirdemo-dev-catalog --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait dirdemo-dev-checkout --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n dirdemo-dev-catalog \
  get configmap directory-demo -o yaml
kubectl --context "$KUBE_CONTEXT" -n dirdemo-dev-checkout \
  get configmap directory-demo -o yaml
```

The expected result is the catalog ConfigMap containing `catalog-v1` and the checkout ConfigMap containing `checkout-v1`, in the two exact namespaces. Record each Application's synced revision if reproducibility is needed.

## 6. Adding an application via a new directory

Create `applications/dev/notifications/configmap.yaml` in the lab repository:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo
  labels:
    training.example.com/lab: directory-generator
    training.example.com/component: notifications
data:
  component: notifications
  message: notifications-v1
```

Open a PR and describe the expected impact: add exactly one Application `dirdemo-dev-notifications`; keep names, sources, and destinations of the two existing Applications unchanged. The namespace and project destination for notifications were already prepared in the lab, so no permission expansion is needed at this step.

To preview before merging, the generator must be able to read the commit on the remote. You can create a separate preview config file in a temporary location outside deployment directories, pin `generators.git.revision` and `template.spec.source.targetRevision` to the PR's pushed SHA, and run `appset generate` on that copy. Do not apply the preview copy to the cluster. Previewing with `revision: main` will not see a directory that only exists on the PR branch.

After merging into `main`, re-preview the main configuration. There must be exactly three Applications with three corresponding source paths. Do not edit the template just to add notifications since it already follows the same directory convention.

The controller discovers changes periodically. To request a refresh in the lab:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd annotate applicationset dirdemo-dev \
  argocd.argoproj.io/application-set-refresh=true --overwrite

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=dirdemo-dev \
  -o custom-columns='NAME:.metadata.name,PATH:.spec.source.path,DEST:.spec.destination.namespace'
```

The ApplicationSet refresh annotation is removed by the controller after reconciliation; it differs from refreshing a workload Application. In versions supporting the described behavior, this annotation instructs resolving the Git reference directly, bypassing revision cache. [Git Generator: refresh annotation](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#the-argocdargoprojioapplication-set-refresh-annotation).

Once the new Application has the right spec, inspect and sync it individually:

```bash
argocd app get dirdemo-dev-notifications --refresh \
  --argocd-context "$ARGO_CONTEXT"
argocd app sync dirdemo-dev-notifications --argocd-context "$ARGO_CONTEXT"
argocd app wait dirdemo-dev-notifications --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n dirdemo-dev-notifications \
  get configmap directory-demo -o yaml
```

There is no need to re-sync all Applications just because one directory was added. However, still verify that the two existing Applications were not altered unintentionally during this reconciliation.

## 7. Distinguishing content edits, path changes, and directory deletions

| Git change | Expected generator output | What to check |
| --- | --- | --- |
| Edit `checkout/configmap.yaml` | Still one checkout Application with same source path | Diff and workload revision |
| Add `notifications/configmap.yaml` | Adds notifications Application | Name, namespace, and destination permissions |
| Rename `checkout` to `checkout-v2` | Name derived from basename may change | Old/new Applications and workload lifecycle |
| Move `applications/dev/checkout` outside pattern | Checkout is no longer selected | Application deletion policy and remaining resources |
| Add exclude for catalog | Catalog no longer in output | Effect equivalent to removal from desired set |
| Rename parent directory while keeping basename | May keep Application name while changing source path | Spec, new manifest source, and managed resources |

### 7.1. Content edits do not require generating a new identity

Try changing `checkout-v1` to `checkout-v2` in ConfigMap data, review, and merge. The list of three Applications must remain unchanged. Source path does not change either; the checkout Application may go OutOfSync after refresh because desired workload contents changed.

Inspect the diff and sync checkout using the lab workflow to update the ConfigMap to the new value. The generator does not need a new parameter to reflect every file content change. Reading workload contents is the Application's responsibility, not the directory generator's.

### 7.2. Rename is a lifecycle change when Application name depends on path

Do this only as a preview exercise on a separate branch—do not merge or apply the rename change in this section: suppose you rename the `checkout` directory to `checkout-v2`. Previewing against the pushed branch commit yields the name `dirdemo-dev-checkout-v2` and a new namespace per the template; the old name disappears from the generated set.

This is not a label-change operation. Depending on the active policy, ApplicationSet may create the new Application and delete the old Application. The new namespace is also not yet permitted by the lab project. Do not widen the project or sync just to make a rename "work"; first design the identity and workload handoff.

`applicationsSync: create-update` can prevent deleting Applications when generator output changes, though the controller's `--policy` flag may take precedence. It also does not automatically handle migrating workloads or deleting the set. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

With a policy that keeps the old Application, manage the remainder explicitly: the object may persist and continue tracking a source path that no longer exists. Not deleting does not prove the system transitioned successfully.

### 7.3. Deleting or excluding is more than repository cleanup

Generated Applications carry an owner reference to the set. If an Application is deleted and has Argo CD's deletion finalizer, related workloads can be deleted as well. `preserveResourcesOnDeletion` affects adding that finalizer; it does not keep every Application in the generated set and does not replace checking live state. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

In this lesson, do not test directory deletion on a set currently managing workloads. Use preview to show objects disappearing from the desired set; practice explicit cleanup at the end. In production, decide whether to keep, hand over, or delete workloads before merging changes that shrink the directory set.

## 8. Scaling to multiple environments while keeping identities clear

When the structure becomes `applications/<environment>/<app-key>`, you can select exactly two levels:

```yaml
directories:
  - path: applications/*/*
  - path: applications/*/examples
    exclude: true
  - path: applications/shared/*
    exclude: true
```

This is a design illustration; do not drop it directly into the lab set. The template must then derive environment from the path or corresponding data rather than keeping `values.environment: dev` for all directories.

Example name:

```yaml
metadata:
  name: 'dirdemo-{{ index .path.segments 1 }}-{{ .path.basenameNormalized }}'
```

For `applications/prod/catalog`, the expected name is `dirdemo-prod-catalog`. Source path still uses `.path.path`. Destination and project must be designed so `prod` does not accidentally land in a `dev` namespace or use another environment's permissions.

A glob selecting multiple environments does not automatically select multiple clusters. If the destination server is fixed, every Application still targets that cluster. To deploy across app/cluster combinations, design appropriate data and generators rather than inferring clusters from having a directory named `prod`.

If environments have differing review, permission, and lifecycle requirements, splitting ApplicationSets or repositories along governance boundaries can be easier to control than an overly broad shared glob. Whichever approach is chosen, check for duplicate names after normalization and check workload destinations; differently named Applications can still point to the same target resource.

## 9. Diagnosing step by step along the data flow

### 9.1. No Applications generated

Check in order:

1. Are the URL and revision pointing to the expected repository/commit?
2. Are the files committed and present on that remote revision?
3. Are the path depth, `/` separators, case sensitivity, and excludes right?
4. Can credentials read the repository, and can controller/repo-server reach Git?
5. Does the template have missing fields, non-existent segments, or invalid names?
6. Do the set's conditions report errors, and does the effective policy allow creation?

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset dirdemo-dev -o json \
  | jq '{generation: .metadata.generation, conditions: .status.conditions}'
```

Do not treat an empty preview set as success when two or three Applications are expected. If the generator reports an error, do not infer it calculated a valid empty set either; inspect the error and live inventory separately.

### 9.2. Merged but controller has not seen the new directory yet

Git generator polls by default around three minutes, adjustable via controller configuration or `requeueAfterSeconds`. Repo-server revision cache also affects when commits become visible. Webhooks can reduce latency without replacing revision verification; the ApplicationSet webhook endpoint differs from the Argo CD API server webhook endpoint. [Git Polling Interval](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-polling-interval).

Cross-check the remote revision, try refreshing that specific ApplicationSet, then inspect conditions and relevant logs per your environment's runbook. Do not keep lowering the polling interval to mask credential, branch, or cache configuration errors.

### 9.3. Application exists but render/sync fails

Focus on that Application's source:

| Symptom | Investigation direction |
| --- | --- |
| Source path does not exist | Do generator `revision` and workload `targetRevision` differ? |
| Expected manifests missing | Directory has only docs, uncommitted files, or misconfigured renderer |
| Project rejects destination | Namespace was created but not added to project's `destinations` |
| Resource cannot be created | Resource allowlist and controller/credential Kubernetes permissions |
| Helm/Kustomize renders wrong | Template forces the lab's `source.directory` onto a source using another tool |
| Multiple directories produce same name | Duplicate basenames or normalization collapses distinction |

A valid source path does not prove rendering succeeds, and successful rendering does not prove sync has sufficient permissions. Keep separate evidence for each layer instead of changing the glob when the bug lies in the project or manifest.

### 9.4. Controlling who can add directories

With the directory generator, anyone who can add a path matching the pattern can increase the Application count. Proper review permissions and source/destination scoping are required, especially if replacing `project` with a template expression. This lesson keeps `project` fixed and does not derive `project` from directory names. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Directory rules are an engineering contract; CI checks or reviews should catch duplicate basenames, invalid app keys, out-of-scope directories, and unexpected count increases before merge.

## 10. Cleaning up the lab by inventory

Before cleaning up, record the actual Application count: two if you skipped the notifications section, three if you completed adding that application. If the set manifest is tracked by an external management Application, remove it from that management source or coordinate stopping recreation before deleting; deleting live while Git still demands its existence can cause the set to be recreated.

Delete the set in orphan mode to keep child Applications temporarily and inspect each object:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset dirdemo-dev --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=dirdemo-dev -o yaml
```

Wait for orphan deletion to finish, inspect `ownerReferences`/`finalizers`, and confirm only the expected lab Applications remain. When intentionally deleting lab ConfigMaps as well, request cascade on each Application:

```bash
argocd app delete dirdemo-dev-catalog --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
argocd app delete dirdemo-dev-checkout --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
```

If `notifications` was created, delete it separately after confirming the exact object:

```bash
argocd app delete dirdemo-dev-notifications --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
```

`--cascade=true` explicitly requests deleting resources managed by the Application; the CLI may add a finalizer to carry out the request, even if the initial set was configured to preserve workloads. Do not use this flag when intending to keep workloads. [argocd app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

Verify that ConfigMap `directory-demo` is gone from every namespace used. Namespaces and the project can be left for evidence review; only remove them when certain no other resources or Applications depend on them. Do not delete a namespace as a shortcut past an object stuck on a finalizer.

## 11. Self-check questions

**1. Does pattern `applications/dev/*` create an Application for `applications/dev/checkout/assets`?**

Not at this pattern's depth. `*` does not cross `/`; `assets` is one level deeper.

**2. Does placing an exact include after an exclude re-select the directory?**

No. A matching exclude takes precedence over include regardless of declaration order.

**3. Is a directory with a README and no manifests automatically skipped by the generator?**

Do not assume so. The generator selects by path; deployment contents and Application output must be checked separately.

**4. Why does source path use `.path.path`, while the name uses basename or basenameNormalized?**

Source needs the exact full Git path. The name only needs an identifying segment, usually combined with environment; normalization handles characters but still requires collision checking.

**5. Does preview see a newly created local directory that has not been pushed?**

No. The Git generator reads the revision in a repository accessible to the server, not the local working tree of the person running the CLI.

**6. Does editing the ConfigMap require renaming the Application?**

No. With the same source path and identity convention, the Application list stays the same; content changes are handled through workload diff and sync.

**7. Why must renaming a directory be reviewed as a lifecycle change?**

If Application name or destination depends on path, renaming can generate a new object and cause the old object to leave the desired set. Policies, owner references, finalizers, and target resources must be checked.

The directory generator turns Git structure into operational input. Choosing clear depth, keeping app keys stable, previewing against the right remote revision, and verifying Application generation separately from workload sync make directory conventions scalable and easy to diagnose.