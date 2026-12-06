# Using the Git File Generator with Configuration Data Files

The Git file generator creates parameters for an ApplicationSet from the contents of JSON or YAML files in Git. As a result, the shared deployment template can remain stable, while each application or environment registration is managed as data with its own review history.

What must be distinguished is **the generator's input data file** versus **the Application's workload manifest source**. The generator reads the file to know which Applications to generate; Argo CD then uses each Application's source to render and reconcile the application against the cluster.

This lesson belongs to the **Generators** chapter of the **DEVOPS_ARGO_CD** module, covering how to design data files, select files, reference parameters, test changes, and operate the Git file generator.

## 1. Processing flow from data file to workload

Example repository containing two groups of content:

```text
registrations/
  dev/
    catalog.json
  stage/
    catalog.json
workloads/
  catalog/
    dev/
      configmap.yaml
    stage/
      configmap.yaml
```

`registrations` describes the applications to register. `workloads` contains the Kubernetes resources deployed by the corresponding apps.

```mermaid
flowchart LR
    A[JSON or YAML file in Git] --> B[Git file generator selects and reads file]
    B --> C[Data and path parameter set]
    C --> D[ApplicationSet template]
    D --> E[Specific Application]
    E --> F[Read workload source]
    F --> G[Render and sync to cluster]
```

### Data files do not have to be Kubernetes manifests

A file with keys `application`, `environment`, and `target` can serve as input without `apiVersion` or `kind`. It is not applied to the cluster like a ConfigMap just because it has a JSON/YAML extension.

Conversely, a Kubernetes manifest mistakenly matched by a glob can be read by the generator as data that does not fit the template. Directories and patterns must therefore be cleanly separated.

### In this lesson, one object file corresponds to one registration

The lab design uses one file per object containing enough data to generate one Application. This is the example's contract to make counts and ownership easy to check.

Do not split required fields of the same registration across multiple files expecting the generator to merge them automatically. Independently selected files do not become override layers for the same object.

## 2. Designing the data contract before writing the template

File `registrations/dev/catalog.json`:

```json
{
  "application": {
    "name": "catalog",
    "path": "workloads/catalog/dev",
    "revision": "main"
  },
  "environment": "dev",
  "target": {
    "namespace": "file-lab-dev"
  },
  "owner": "platform-lab"
}
```

File `registrations/stage/catalog.json`:

```json
{
  "application": {
    "name": "catalog",
    "path": "workloads/catalog/stage",
    "revision": "main"
  },
  "environment": "stage",
  "target": {
    "namespace": "file-lab-stage"
  },
  "owner": "platform-lab"
}
```

Sample contract:

| Field | Meaning | Required checks |
|---|---|---|
| application.name | Logical name of the application | Valid format and belongs to an authorized registration |
| application.path | Workload path in source repo | Exists and matches app/environment |
| application.revision | Workload revision | Exists and eligible for use |
| environment | Declared environment | Allowed value, matches path/target |
| target.namespace | Workload namespace | Provisioned and within project scope |
| owner | Owner for tracking | Governed according to organization rules |

### Being valid JSON does not mean the data is business-valid

The template may find `application.path`, yet that path points to a different application. A syntactically valid namespace may still not be provisioned.

Schema/CI must verify required fields, types, unknown fields, and relationships such as `dev` pairing with a `dev` namespace/path. The Git file generator does not automatically understand this full business contract.

### YAML can represent the same data

If choosing YAML instead of JSON, the equivalent structure is:

```yaml
application:
  name: catalog
  path: workloads/catalog/dev
  revision: main
environment: dev
target:
  namespace: file-lab-dev
owner: platform-lab
```

The pattern must select the exact extension in use. If both JSON and YAML are kept for a registration and both are selected, check whether they produce duplicate results.

Do not place Secrets, bearer tokens, or kubeconfigs in these configuration files. Source/deployment credentials are governed through the installation's dedicated mechanism.

## 3. Complete ApplicationSet using Git file generator

The example uses one repository for both registration data and workloads to keep the lab concise:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: file-generator-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/training/file-generator-labs.git
        revision: main
        requeueAfterSeconds: 180
        files:
          - path: registrations/*/*.json
  template:
    metadata:
      name: 'file-{{.application.name}}-{{.environment}}'
      labels:
        lesson: git-file-generator
        environment: '{{.environment}}'
        owner-team: '{{.owner}}'
      annotations:
        example.com/registration-file: '{{.path.path}}/{{.path.filename}}'
    spec:
      project: file-generator-lab
      source:
        repoURL: https://git.example.com/training/file-generator-labs.git
        targetRevision: '{{.application.revision}}'
        path: '{{.application.path}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.target.namespace}}'
```

Replace URLs with real repositories; prepare the project/namespaces and appropriate credentials. The lab does not enable automated sync so Application generation stays separate from workload deployment.

Git file generator supports reading JSON/YAML content from selected files in a repository. [Git Generator — Files](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-generator-files).

### Two revisions even within one repository

| Field | Source it controls |
|---|---|
| `generators.git.revision: main` | Revision to find and read `registrations` files |
| `template.spec.source.targetRevision` | Revision for the Application to read workloads |

The two values do not automatically stay in sync with each other. A registration file on `main` can request a workload at another specific commit.

If traceability or reproducibility is needed, record both the generator data revision and the workload revision. Simply stating "deployed main" does not distinguish the two layers.

### Project/repo/server are intentionally fixed

The example lets data choose path, revision, and namespace within a lab scope. It does not accept arbitrary projects or repos from individual files.

If a dynamic project is needed, evaluate governance permissions on the generator source, credentials, and version API limits. Do not turn `project` into self-service data merely by adding a template expression.

## 4. Reading nested parameters with Go template

In the example, `application` is an object. With Go template, read it via:

```gotemplate
{{.application.name}}
{{.application.path}}
{{.target.namespace}}
```

Do not assume you must create a literal JSON key named `application.name`. A nested object and a key containing a dot are two different data structures.

Upstream tests show the Go template branch preserves nested objects alongside path metadata; the fasttemplate branch uses a different flattened-key representation. [Git generator parameter tests](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/git_test.go).

### Enable missing key checks

```yaml
goTemplate: true
goTemplateOptions:
  - missingkey=error
```

If a registration omits `target.namespace` while the template looks up that field, fix the data per the contract. Do not turn off the check to proceed with an unintended empty destination.

For truly optional fields, use a lookup with an appropriate fallback, such as `dig`, and clearly define the meaning of the default value. Limits and usage are described in [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### Data types must still match Application fields

A number or boolean value in JSON does not automatically suit every usage site. Labels/annotations require string values; boolean Application fields do not accept a string expression simply because the input data is boolean.

When conditional lists or objects are needed, use an appropriate templating mechanism such as `templatePatch` and verify the final Application. There is no need to add that mechanism for lab data that only maps string fields.

### Avoid key names colliding with generator metadata

In the contract, do not use `path` as custom business data because the generator provides `path` metadata. Use a clear name such as `application.path` as in the example.

Likewise, if using `git.values` or `pathParamPrefix`, standardize names so file data does not compete in the same parameter namespace with metadata/extra values.

## 5. Path metadata shows which file generated the app

For the file:

```text
registrations/dev/catalog.json
```

common Go template expressions:

| Expression | Value for the example |
|---|---|
| `.path.path` | `registrations/dev` |
| `.path.basename` | `dev` |
| `.path.filename` | `catalog.json` |
| `index .path.segments 0` | `registrations` |
| `index .path.segments 1` | `dev` |
| `.path.basenameNormalized` | `dev` |
| `.path.filenameNormalized` | `catalog.json` per supported normalization rules |

`basename` is the name of the final directory containing the file; `filename` is the file name. Do not use `basename` expecting `catalog` when the file resides in directory `dev`.

### Data path is not automatically the workload source path

If you set:

```yaml
source:
  path: '{{.path.path}}'
```

the Application will point to `registrations/dev` in the example, where registration data lives. It will not automatically locate `workloads/catalog/dev`.

The lesson uses `.application.path` to point to the workload and uses `.path.path`/`.path.filename` for the traceability annotation. The two roles are expressed separately.

### pathParamPrefix shifts the path metadata namespace

If the Git generator has:

```yaml
pathParamPrefix: registration
```

then with Go template, path metadata is read via:

```gotemplate
{{.registration.path.path}}
{{.registration.path.basename}}
{{.registration.path.filename}}
```

The `application`/`environment` fields inside file contents are still used per their contract. The prefix is useful when combining multiple Git generators to avoid colliding path metadata; there is no need to add it when there is only one source and no collision.

### git.values provides extra data under the values prefix

Example adding the environment directory name:

```yaml
git:
  repoURL: https://git.example.com/training/file-generator-labs.git
  revision: main
  files:
    - path: registrations/*/*.json
  values:
    directoryEnvironment: '{{.path.basename}}'
```

The template reads `.values.directoryEnvironment`. This is not automatically Helm values; it is only generator data mapped where needed.

If file data also has `environment`, verify the two sources match. Do not blindly prioritize directory name and mask a file recording the wrong environment.

## 6. Selecting files with patterns and exclude

In the lab:

```yaml
files:
  - path: registrations/*/*.json
```

the intent is to select registration files under environment directories. However, you must verify actual glob behavior for your running version/configuration.

### Legacy globbing can match deeper than expected

Documentation notes that legacy globbing is greedy: a pattern with `*` may pick up files at deeper levels than the author intended. Newer globbing uses doublestar and is controlled by an ApplicationSet controller parameter. Do not assume the same default across all installations. [Git File Generator Globbing](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git-File-Globbing/).

Therefore, adding an archive file or nested config can alter app counts if it gets picked up. Check the file/output set, especially when changing patterns or upgrading globbing configuration.

### Start with explicit paths if you need to narrow scope

In a lab with only two registrations, you can declare explicitly:

```yaml
files:
  - path: registrations/dev/catalog.json
  - path: registrations/stage/catalog.json
```

This makes the initial selection easy to evaluate. When expanding to patterns, preview the diff before using on active apps.

### Exclude must be read as an input set change

Example excluding the stage registration:

```yaml
files:
  - path: registrations/*/*.json
  - path: registrations/stage/catalog.json
    exclude: true
```

Verify that stage is gone from the selection result per your installation. Do not use `exclude` to "hide" an app from the UI while forgetting it may leave the desired Application set.

Keeping draft/archive configs outside the directory scanned by the generator is usually clearer than a web of overlapping include/exclude patterns.

## 7. Data files are not automatic merge layers

Suppose the repository contains:

```text
registrations/dev/catalog.json
registrations/dev/catalog-overrides.json
```

If both are selected, do not infer that the second file supplements fields for the first file. In this lesson's model, each registration object must have complete data per contract; a file containing only a few override fields can break the template or create an unwanted identity.

### If defaults are needed, use an explicit mechanism

You can place stable values in the template, use fallbacks for optional fields, or design a data source / combining generator suited to the need. Choose one mechanism and verify the output; do not rely on filename ordering as an override application order.

Do not treat `catalog-01.json` and `catalog-02.json` as a two-step deployment workflow.

### Check Application names across the entire set

Two differently named files can both contain:

```json
{
  "application": {
    "name": "catalog"
  },
  "environment": "dev"
}
```

If the naming formula uses app/environment, they will try to generate the same Application. The generator does not automatically make names unique by appending the filename.

Conversely, if the app name depends on filename or directory, renaming a file can change Application identity. Lock in a stable naming formula and assess impact before reorganizing the repository.

### Also check workload identities

Two differently named Applications can still point to the same source and namespace, both rendering the same ConfigMap/Deployment. Check rendered resource identities to avoid multiple sources trying to manage one object.

File metadata and owner labels aid investigation, not as a conflict-prevention lock.

## 8. Change detection: revision, polling, cache, and webhooks

The generator reads files at the configured `git.revision`. If `revision` is a fixed commit, new commits on `main` do not automatically become generator data until the `revision` configuration changes.

If tracking a branch, changes must be pushed/merged to that exact branch. A new file in a local working tree or on another PR branch is not yet input to the running ApplicationSet.

### Polling is not a deployment latency SLA

The Git generator has a requeue interval and uses repo-server to fetch file lists/contents. Documentation describes a typical default of three minutes, configurable globally or via `requeueAfterSeconds`; revision resolution cache also affects when changes become visible.

`180` in the example only sets the configured check interval; it does not guarantee workloads will update in exactly 180 seconds. There are still app generation, workload source fetching, sync conditions, and system load.

Git generator requeue code is in [Git generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/git.go).

### Refreshing ApplicationSet differs from refreshing an Application

When an intentional refresh is needed in the lab:

```bash
kubectl annotate applicationset file-generator-lab -n argocd argocd.argoproj.io/application-set-refresh=true --overwrite
```

The ApplicationSet refresh annotation triggers refreshing the generator per documented behavior; the controller removes the annotation after reconciliation. It is not a workload sync command.

Refreshing/hard-refreshing a child Application serves that app's processing loop; it does not replace checking the file scope read by the ApplicationSet.

### ApplicationSet webhooks have separate configuration

You can configure webhooks for the generator to reduce polling wait. The ApplicationSet webhook endpoint/service must be evaluated separately from the API server webhook used for Applications.

Do not see a Git provider report successful event delivery and conclude the right controller received it, the right revision was read, and the workload synced. Connect evidence step by step across the flow.

## 9. Preparing permissions and project for the lab

Use a dedicated hands-on Argo CD instance with a compatible ApplicationSet controller and CLI/CRD. Prepare namespaces `file-lab-dev` and `file-lab-stage` beforehand; do not put real user-facing sources into the lab.

Sample project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: file-generator-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/file-generator-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: file-lab-dev
    - server: https://kubernetes.default.svc
      namespace: file-lab-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace URLs consistently with the generator and Application sources. The project allows the resource kind used by the lab, not arbitrary manifests.

### Repository read credentials are a separate precondition

If using private repositories, configure read access via Argo CD's credential management mechanism. In a model where the generator repository and workload repository differ, verify both read paths.

A valid template does not create credentials. A readable repo also does not prove the Application is permitted by the project to use that source/destination.

### Permission to edit files can impact deployments

Anyone editing `registrations` can change path, revision, or namespace depending on the contract/template. Govern Git permissions and reviews according to the impact level of the exposed fields.

Keep project/repo/cluster fixed when there is no need for them to vary. Documentation emphasizes controlling sources consumed by ApplicationSet generators. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 10. Lab: from two registration files to two ConfigMaps

### 10.1. Prepare workloads

File `workloads/catalog/dev/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: file-lab-dev
data:
  environment: dev
  release: v1
```

File `workloads/catalog/stage/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: file-lab-stage
data:
  environment: stage
  release: v1
```

Commit/push workloads alongside the two registration JSON files from section 2 to the revision tracked by the generator. Lab workload directories are plain YAML; no Kustomize file is needed.

### 10.2. Preview the ApplicationSet

Save the manifest from section 3 to a lab file, e.g. `file-generator-lab.yaml`. With a supported version, connection, and permissions:

```bash
argocd appset generate file-generator-lab.yaml -o yaml
```

The command renders Application output from the template; do not assume it is an offline renderer independent of API or credentials. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Results to verify:

| Application | Source path | Destination | File annotation |
|---|---|---|---|
| file-catalog-dev | workloads/catalog/dev | file-lab-dev | registrations/dev/catalog.json |
| file-catalog-stage | workloads/catalog/stage | file-lab-stage | registrations/stage/catalog.json |

Both use project `file-generator-lab` and the workload repo with the real URL substituted. No apps come from draft files or unintended directories.

### 10.3. Create and inspect actual Applications

Deliver the ApplicationSet into the cluster via the assigned lab governance source. After reconciliation, read:

```bash
kubectl get applicationset file-generator-lab -n argocd -o yaml
kubectl get application file-catalog-dev -n argocd -o yaml
kubectl get application file-catalog-stage -n argocd -o yaml
```

Check conditions, final specs, file-source annotations, and `ownerReferences`. Do not manually create child Applications to mask a generator that has not produced them properly.

### 10.4. Intentionally sync the baseline

With a suitably scoped identity, inspect source/diff before syncing:

```bash
argocd app get file-catalog-dev --refresh
argocd app sync file-catalog-dev
argocd app wait file-catalog-dev --sync --health --timeout 180
argocd app get file-catalog-stage --refresh
argocd app sync file-catalog-stage
argocd app wait file-catalog-stage --sync --health --timeout 180
```

Inspect the ConfigMaps with appropriate Kubernetes permissions:

```bash
kubectl get configmap catalog-settings -n file-lab-dev -o yaml
kubectl get configmap catalog-settings -n file-lab-stage -o yaml
```

Cross-check `environment`, `release`, and tracking metadata. Two identically named objects in different namespaces remain two distinct resource identities.

If `wait` times out, read the actual error instead of treating a timeout as proof the generator did or did not work.

## 11. Lab: changing data and verifying the file set

### 11.1. Change workload revision in one file

Create a new workload commit and record the real SHA. Edit `application.revision` on only the dev registration to that SHA and merge into the tracked data branch.

After the generator picks up the change, Application names and destinations must stay unchanged, while the dev source revision changes as intended. Stage must not automatically adopt the same SHA just because it shares the template.

Because the lab uses manual sync, the Application having an updated revision does not mean the live ConfigMap has changed. Sync intentionally to complete the verification loop.

### 11.2. Add a billing/dev registration

Prepare `workloads/billing/dev` with ConfigMap `billing-settings` in `file-lab-dev`, then add `registrations/dev/billing.json` following the same contract:

```json
{
  "application": {
    "name": "billing",
    "path": "workloads/billing/dev",
    "revision": "main"
  },
  "environment": "dev",
  "target": {
    "namespace": "file-lab-dev"
  },
  "owner": "platform-lab"
}
```

If using pattern `registrations/*/*.json`, the expected set grows to three apps with `file-billing-dev`. If using two explicit paths, the new file is not yet in the selection set; the scope must be expanded intentionally.

Compare both situations in preview to see that both data and file selection mechanism determine input.

### 11.3. Test errors outside the baseline

Use an unapplied test branch/file to test invalid JSON syntax, missing required fields, and duplicate Application names. Save results per layer: parse, render, or identity-set validation.

Test a nested file in an unintended location in a preview environment to verify glob behavior. Do not add test data to a branch actively watched by the controller if it could create real apps outside lab scope.

### 11.4. Renaming and deleting files need separate review

The current naming formula uses the contents `application.name`/`environment`, not directly the filename. Renaming within the selected scope while keeping contents unchanged can preserve app name; however, the file-source annotation changes.

If a rename moves the file outside the pattern, or the naming formula uses path/filename, impact can differ. Compare before/after sets instead of assuming directory reorganization does not affect deployments.

## 12. Deleting files, exclude, and Application lifecycle

A file disappearing from the generator's revision/scope can cause an Application to leave the desired set. Whether the controller deletes/updates the Application depends on the ApplicationSet's policy.

Whether workloads are preserved or cleaned up when an Application/ApplicationSet is deleted also involves `ownerReferences`, finalizers, and deletion method. Manual sync or `prune: false` does not automatically guarantee protecting all resources across those deletion paths. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Do not delete a registration to pause an app

If you want to stop syncing, use a sync mechanism appropriate to the management source. Deleting a file changes the registration set, not an equivalent pause action.

Also do not use `exclude` to hide a broken app from the list without reviewing lifecycle effects.

### Retire by inventoried identity

Before dropping a registration, record its Application, workloads/data, consumers, and owner. Choose cleanup/preservation actions per requirements and confirm the source does not recreate the app unintentionally.

Restoring a file does not automatically restore deleted data or undo workload side effects. Application data needs its own recovery plan when appropriate.

## 13. Troubleshooting step by step along the flow

| Observation | What to check |
|---|---|
| New file not discovered | Pushed to right revision, pattern/exclude, globbing, polling/cache |
| Repo unreadable | URL, credential permissions, connectivity, and appropriate project scope |
| JSON/YAML parse error | Actual file content at controller-read revision and expected schema |
| Missing key during render | Nested structure, field names, Go template, and each registration's data |
| App points to registration directory | Was path metadata used instead of workload path? |
| Two files produce same app name | `metadata.name` formula and full parameter sets |
| Unintended files picked up | Legacy/new globbing, nested directories, and include/exclude scope |
| File annotation right but namespace wrong | `target` in data and workload's actual namespace |
| Application exists but workload unchanged | Final revision/source, manual/auto-sync, policy, and operation |
| Webhook succeeds but app unchanged | Event reached right ApplicationSet webhook, ref, pattern, and reconcile |
| Deleting/renaming file makes app vanish | Resulting set and lifecycle policy |

### Do not draw conclusions from an unrelated layer's error

A credential error does not prove the pattern excluded a file properly. An AppProject blocking sync does not prove generator data is wrong. An unsynced Application does not prove the file was not read.

Pick one registration and trace Git revision → selected file → data → Application spec → rendered workload → live resource. Keep evidence at the right layer to fix the true root cause.

### Do not print sensitive data in debug output

Even though registration files do not contain Secrets by design, related logs/manifests can contain internal details or source contents. Collect only what is needed and apply appropriate access controls to investigation artifacts.

Do not fix issues by broadly loosening project/repo/destination wildcards before understanding the error.

## 14. Expected outcomes

You must be able to show which files were selected by the generator, which keys come from file contents, which keys are path metadata, and which Application fields consume them. You must also distinguish the data revision from the workload revision and verify both the count and identities of generated apps.

The Git file generator is effective when configuration data follows a clear contract, patterns have verified scope, templates are easy to read, and changes go through permission-appropriate review. When adding, editing, renaming, or deleting files, evaluate the final Application set and the lifecycle of workloads that set manages.