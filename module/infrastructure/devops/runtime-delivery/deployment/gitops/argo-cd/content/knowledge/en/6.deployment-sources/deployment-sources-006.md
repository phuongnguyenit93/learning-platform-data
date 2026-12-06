# Generating Resources from a YAML Directory and Controlling Recursion Scope

Directory source is how Argo CD reads Kubernetes manifests declared directly in Git. You choose the repository, revision, and directory; Argo CD selects matching files, reads the resources, and uses that resource set to reconcile against the cluster.

What needs control is not only syntactically valid YAML, but also **the exact set of files belonging to an application**. Enabling recursion on an overly broad directory can pull test resources or other environments into the Application. This lesson covers `recurse`, `include`, `exclude`, and a lab to verify the resource set before syncing.

## 1. How Does a Directory Source Process Inputs?

With plain manifests, each file already describes Kubernetes resources such as a ConfigMap, Deployment, or Service. A directory source does not automatically fill Helm variables, does not run Kustomize overlays, and does not substitute `${ENVIRONMENT}` strings with your local machine settings.

Conceptual flow:

```text
Repository + revision
        -> source.path
        -> traverse files per recurse
        -> filter files by extension and include/exclude
        -> read manifests
        -> desired resource set
        -> diff/sync with target cluster
```

A single file can contain multiple YAML documents separated by `---`, so file count does not necessarily equal resource count. Resources are identified by API group/version, kind, namespace, and name, not by filename. Renaming a file while keeping object identity intact does not create a resource with a new name.

Argo CD can auto-detect Helm when a directory contains `Chart.yaml`, Kustomize when it contains a kustomization file, or use directory when no other config/tool is selected. When declaring `source.directory` explicitly, you are choosing directory processing—not asking it to inspect subdirectories individually and automatically build each chart/overlay. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/)

If the actual source is a chart or overlay, pick the right renderer. Do not try to fix a Helm template error by turning on `directory.recurse` to search for more YAML.

## 2. Choose a Narrow `path` Before Thinking About Recursion

Example lab repository layout:

```text
gitops-demo/
├── applications/
│   └── directory-lab.yaml
└── apps/
    └── directory-demo/
        ├── configmap.yaml
        ├── service.yaml
        ├── workloads/
        │   └── deployment.yaml
        ├── examples/
        │   └── demo-configmap.yaml
        └── docs/
            └── README.md
```

The Application will select `path: apps/directory-demo`. The Application file sits outside the source directory so it does not accidentally become a child resource when scanning the directory.

Do not pick `path: .` at the repository root just to find all manifests. If the root contains `apps/dev`, `apps/prod`, platform manifests, and Applications from many teams, flipping recurse on can drastically alter the management scope.

The source path is relative to the root of the Git repository at the selected revision, not a path on your laptop. Only content committed and pushed to the ref Argo CD reads takes effect. When a file exists locally but is not yet on the remote, toggling recursion flags will not make Argo CD see that file.

## 3. Preparing the Lab Manifests

The lab uses four resource files: three intended to be deployed together and one example ConfigMap to exclude. The workload namespace `gitops-demo` is already provisioned. The manifests below omit `namespace` so the Application injects the destination namespace for namespaced resources.

### 3.1. `apps/directory-demo/configmap.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo-page
data:
  index.html: |
    <html><body><h1>Directory source lab</h1></body></html>
```

### 3.2. `apps/directory-demo/service.yaml`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: directory-demo
spec:
  selector:
    app: directory-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

### 3.3. `apps/directory-demo/workloads/deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: directory-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: directory-demo
  template:
    metadata:
      labels:
        app: directory-demo
    spec:
      containers:
        - name: web
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: page
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: page
          configMap:
            name: directory-demo-page
```

The image tag here only illustrates a workload for the lab. Before an actual sync, replace it with an image/tag or digest accepted by your environment. Reading manifests in this lesson does not verify image pulling or container startup.

### 3.4. `apps/directory-demo/examples/demo-configmap.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo-example
data:
  purpose: "Example only; exclude this resource from the application"
```

This file is a valid manifest, so there is no reason for Argo CD to know it is only an example unless you constrain the scope. The text in `data.purpose` is not an automatic skip directive.

`docs/README.md` only holds human notes. Do not put CI config files or Helm values into the deploy directory just for illustration: a file with a YAML extension does not automatically become a valid Kubernetes manifest.

## 4. By Default Only the Top Level of the Source Path Is Read

After committing and pushing the files, create a manual Application. Assume Argo CD is installed in `argocd`, the repository is readable, project `default` allows the source/destination, and the local cluster manages the lab namespace.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: directory-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/directory-demo
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
```

Replace `your-org` in the URL with your repository. `recurse: false` is written explicitly to show intent; this is also the default behavior when recursion is not enabled. With the lab directory, only the two top-level files `configmap.yaml` and `service.yaml` are selected. The Deployment in `workloads/` is not yet in the source set.

Directory sources accept supported manifest formats, among which `.yaml`, `.yml`, and `.json` are used for plain manifests. This lesson uses YAML only. By default, only files directly under `source.path` are considered; enabling recurse traverses into subdirectories. [Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/)

If you synced right now, the source would contain only the ConfigMap and Service, without the lab's Deployment. Therefore **do not sync yet**: first inspect the scope via rendered manifests.

On the cluster context where Argo CD is installed, save the Application file as `applications/directory-lab.yaml`, validate, and apply:

```bash
kubectl config current-context
kubectl apply --dry-run=server -f applications/directory-lab.yaml
kubectl apply -f applications/directory-lab.yaml
argocd app get directory-lab --app-namespace argocd --refresh
argocd app manifests directory-lab --app-namespace argocd
```

Kubernetes dry-run here validates the Application object, without running the full Git render flow. `app manifests` shows you the source output Argo CD generated. Across the lab steps, keep the same Git commit so changes in resource count reflect directory configuration changes without mixing in unintended new commits. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

## 5. Enabling `recurse` Expands the Traversal Scope

Change the directory section to:

```yaml
directory:
  recurse: true
```

Save via the source managing the Application and re-read manifests. With the lab files, the expected output is four resources: the page ConfigMap, Service, Deployment, and example ConfigMap. README is not picked up under the default manifest extension filter.

The key takeaway is that the Deployment was found **alongside** the unwanted example resource. Recurse simply means “descend into subdirectories”; it does not know which directory is production, which is examples, or who owns them.

There is no specific recursion depth number in the boolean `recurse`. If you need only one branch or file set, narrow `path` or add explicit patterns; do not assume a name like `workloads` automatically takes priority over `examples`.

In a directly managed lab model, the CLI equivalent can be:

```bash
argocd app set directory-lab --app-namespace argocd --directory-recurse
```

To turn it off, use `--directory-recurse=false`. If the Application is managed by Git or an ApplicationSet, edit the source file/template instead of letting CLI and controller overwrite each other. [argocd app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/)

## 6. Using `include` and `exclude` to Select the File Set

### 6.1. Patterns Are Relative to the Source Path

With `path: apps/directory-demo`, the Deployment has the relative path `workloads/deployment.yaml`. When writing filters, start from that location; do not prepend the `apps/directory-demo/` prefix again.

An explicit configuration for the lab:

```yaml
directory:
  recurse: true
  include: '{configmap.yaml,service.yaml,workloads/*.yaml}'
```

This is a single glob string with multiple choices inside `{...}`, not a YAML list. It selects the two top-level files and YAML under the workloads branch, without selecting the ConfigMap in examples.

Patterns do not automatically enable recursion. If `recurse: false` remains, a pattern with `workloads/*.yaml` will not make Argo CD automatically descend into workloads. You need both traversal scope and matching file selection criteria.

### 6.2. Excluding Non-Application Branches

Another configuration fitting the current lab tree:

```yaml
directory:
  recurse: true
  include: '*.yaml'
  exclude: 'examples/*'
```

An empty `include` imposes no additional include filter; `exclude` drops matching files. If a file matches both, it is excluded. Directory patterns use Argo CD's glob syntax, not regex or Git pathspec; wildcards can match across directory separators. Therefore, do not assume `*.yaml` only matches the top level the way your shell might expand it.

Filter order and relative paths are reflected in the repo-server source code; use rendered manifest output as evidence for the version in operation. [Directory file selection in repo-server](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/reposerver/repository/repository.go)

If multiple excludes are needed, you can write:

```yaml
directory:
  recurse: true
  include: '{*.yaml,*.yml}'
  exclude: '{examples/*,scratch/*}'
```

This example does not imply `scratch` already exists in the lab; it illustrates excluding multiple branches. When adding new directories, check whether they will automatically be picked up into the source set under current patterns.

### 6.3. Always Quote Patterns in the CLI

For a directly managed lab Application:

```bash
argocd app set directory-lab --app-namespace argocd --directory-recurse --directory-include '*.yaml' --directory-exclude 'examples/*'
```

Quoting preserves the pattern for Argo CD to process, preventing the shell from expanding it into filenames on the machine running the CLI. Directory flags are also available in the Application creation command; if using the UI, select Directory and configure the corresponding fields, then read back the saved YAML. [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)

Do not mix multiple management methods on one Application at the same time unless you have established which source is authoritative.

## 7. Lab Result Prediction Table

Each lab resource file contains exactly one object, so you can predict outcomes as follows:

| Directory config | Page ConfigMap | Service | Deployment | Example ConfigMap |
| --- | --- | --- | --- | --- |
| `recurse: false`, no extra filters | Yes | Yes | No | No |
| `recurse: true`, no extra filters | Yes | Yes | Yes | Yes |
| `recurse: true`, include three chosen paths | Yes | Yes | Yes | No |
| `recurse: true`, include YAML, exclude `examples/*` | Yes | Yes | Yes | No |
| `recurse: false`, include three chosen paths | Yes | Yes | No | No |
| Three-resource config plus exclude `workloads/*` | Yes | Yes | No | No |

Before saving each change, predict the resource set yourself, then compare with `argocd app manifests`. Count by kind/name rather than just line count or filename. For multi-document manifests or resource lists, inspect each object in the output.

In the final state of the lesson, you should have exactly three intended resources: `ConfigMap/directory-demo-page`, `Service/directory-demo`, `Deployment/directory-demo`. Without `ConfigMap/directory-demo-example`.

## 8. Ways of Ignoring Files That Must Be Understood Correctly

### 8.1. `.gitignore` Does Not Replace Directory Filters

Gitignore makes Git ignore untracked files per Git's rules. It does not automatically remove already-committed files from history/commits and is not a directive telling Argo CD to skip a manifest already present in the source. If a file is already tracked, adding its name to `.gitignore` does not remove it from the remote ref. [gitignore documentation](https://git-scm.com/docs/gitignore)

To exclude files from the source set, use repository structure, source path, or verified include/exclude filters. If a file needs to be removed from Git, that is a source content change whose impact on resources must be reviewed.

### 8.2. Custom File Extensions Require Corresponding Support

Do not rename a manifest to `.yaml.example` and expect it to be read automatically. The default extension filter drops non-standard extensions before include patterns even have a chance to select them.

Current documentation describes `directory.disableExtensionFilter` for handling custom extensions in supported versions. If enabled, you must restrict include/exclude explicitly enough; it is not a flag to enable just to “read everything”. The lab uses standard `.yaml` and does not need this option. When using a new field, check the CRD/server/CLI of your installed version rather than looking solely at the latest stable docs.

### 8.3. Per-File Skip Rendering Directive

Argo CD also has a comment directive in supported versions:

```yaml
# +argocd:skip-file-rendering
apiVersion: v1
kind: ConfigMap
metadata:
  name: example-not-for-deploy
```

This is a mechanism to skip processing a **file**, not just one document inside a multi-document YAML file. If used, recheck render output and document the skip reason in the source workflow. The lab prefers branch-based exclusion so reviewers can see the scope from the Application.

Do not confuse this with a `Skip` hook annotation on a resource: skipping a file from the source and having a resource interpreted by sync behavior occur at two different stages.

## 9. Changing Source Scope Can Change Which Resources Need Pruning

A file that is excluded or falls outside `recurse`/`path` scope will no longer contribute objects to the desired state. If that resource was previously managed and deployed by the Application, it may appear as a resource needing to be pruned. Removing it from a filter does not mean “safely keep the resource and stop tracking it”.

Pruning during sync can delete resources no longer present in the source. If automated sync with prune is enabled, a filter change can trigger automatic deletion per policy; if not pruned, the old resource may remain live and the application will still show a difference. Review the diff and policy before narrowing the source set. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

For example, if you had synced the lab Deployment and then set `recurse` back to false, the Deployment in the subdirectory is no longer in the desired set. That is an operationally significant change, even though not a single character of the deployment file in Git was deleted.

In a render-only lab, you can compare source sets without creating or deleting workloads. For real applications, evaluate live state, ownership, stateful/data resources, and sync options before changing scope.

## 10. Verifying the Final Configuration Before Deployment

Choose a final configuration, for example:

```yaml
directory:
  recurse: true
  include: '{configmap.yaml,service.yaml,workloads/*.yaml}'
```

Save it in the Application's authoritative source, confirm the workload's Git revision, and re-read:

```bash
argocd app get directory-lab --app-namespace argocd --refresh
argocd app manifests directory-lab --app-namespace argocd
argocd app diff directory-lab --app-namespace argocd
```

Diff compares target and live states, helping you spot added, changed, or potentially removed resources. A non-zero exit code from `diff` can indicate differences exist, so read the output/message before concluding rendering failed. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/)

Record evidence:

- Repository, verified commit/ref, and `source.path`.
- Actual `recurse`, `include`, and `exclude` values on the Application.
- Expected kind/namespace/name set and Argo CD output set.
- Resources added or potentially needing prune relative to live.
- Current policy and conclusion on whether it is ready to sync or still has errors.

If proceeding to sync the lab, do so only after confirming the exact three resources, right cluster/namespace, and environment-appropriate manifests. After syncing, check the operation, workload, and service availability; rendering the right scope is only one part of deployment verification.

Prefixing filenames like `00-configmap.yaml` can help humans read the repository, but is not a way to declare dependencies or sync ordering. When staged orchestration is needed, use appropriate phases/waves instead of relying on file traversal order or directory layout. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

## 11. Isolating Errors by Symptom

| Symptom | Direction to check |
| --- | --- |
| Deployment missing from output | Is it inside a subdirectory while `recurse` is still false? |
| Enabled recurse yet file still missing | Include/exclude, file extension, relative path, skip directive, and remote commit |
| Extra example resources rendered | Path scope too broad or missing explicit exclude/include |
| Pattern does not match | Mistakenly used regex/Git pathspec, added `source.path` prefix, or shell expanded glob |
| File matches include yet does not appear | Check whether it matches exclude and is actually traversed |
| Error scanning YAML files | Syntax, manifest structure, non-Kubernetes YAML, or unfiltered files |
| Helm/Kustomize errors inside directory | Pick the right renderer and review directory scope |
| File exists on laptop but Argo CD misses it | Commit/push, tracked ref, path, and refresh |
| Live resource becomes pending prune | Did the new filter/path/recurse drop a previously managed resource? |
| Configuration changed then reverted | Application is managed by Git/ApplicationSet or another tool |

You should be able to explain why the same Git tree can yield a set of 2, 3, or 4 resources when directory settings change, and why narrowing a filter can lead to deleting already-deployed resources. By choosing a narrow scope, predicting the file set, and verifying actual manifests, you can use directory sources clearly and keep recursion impacts under control.
